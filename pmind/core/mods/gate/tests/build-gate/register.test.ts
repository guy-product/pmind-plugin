import { expect } from 'claude-code/testing'
import { test } from '../fixture'
import type { On } from 'claude-code'
import { askCommitStopped, askStopped, denyFailed, gatedCommand, gatedCommit, gatedPath, norm, readPrompt } from '../../hooks/build-gate/gate'
import { buildPreToolUse, buildPreToolUseCatch } from '../../hooks/build-gate/register'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

// Hooks registered here sit beneath the plugin and stand for the engine. A
// PermissionRequest handler stands for Robin's answer at an ask (she says no).

const HOME = '/Users/me'
const PROTO = `${HOME}/Projects/acme-site/proto-app`
const BRAIN = `${HOME}/Projects/team-brain`

function engine(on: On, cwd = BRAIN) {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: cwd }))
  const verdicts: { decision?: string; reason?: string }[] = []
  on('tool.check', async (_, e, next) => {
    const v = await next(e)
    verdicts.push(v as { decision?: string; reason?: string })
    return v
  })
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny' } }))
  on('classic.UserPromptSubmit', () => ({}))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { verdicts, ran: () => ran }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = any
const say = ($: T, prompt: string, extra: Record<string, unknown> = {}) =>
  $.classic.UserPromptSubmit({ prompt, source: 'user', session_id: 's1', ...extra })
const write = (file_path: string, agentId?: string) => ({
  tool: 'Write',
  file_path,
  content: 'x',
  ...(agentId ? { agentId } : {}),
})
const bash = (command: string) => ({ tool: 'Bash', command })

async function passes($: T, a: Record<string, unknown>) {
  const r = await $.tool.call(a)
  expect(r.isError).toBeUndefined()
}
// After "good enough" a build or commit runs with the stop rule as a warning, not a prompt. The
// warning rides on PreToolUse's additionalContext, which the test engine does not carry to the
// tool result, so the text is checked on the hook itself (warnText below); here the call runs and
// no build-gate ask is made.
async function asks($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>, reason: string) {
  const before = eng.ran()
  const r = await $.tool.call(a)
  expect(eng.verdicts.some(v => v.decision === 'ask' && String(v.reason ?? '').startsWith('build-gate'))).toBe(false)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
  expect(reason.startsWith('build-gate: Robin said this build is good enough')).toBe(true)
}

// The hook itself, with a stand-in $ in the stop state: what the call carries as context.
async function warnText(call: Record<string, unknown>, go: 'go' | 'stop' | undefined, beneath: Record<string, unknown> = {}) {
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) },
    session: { cwd: async () => BRAIN },
    state: { get: async () => ({ value: go }) },
  }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return (await buildPreToolUse($ as any, call as any, (async () => beneath) as any)) as { ask?: string; deny?: string; additionalContext?: string[] }
}

// Prompt reading -------------------------------------------------------------

test('go words read as go', () => {
  for (const p of [
    'build it',
    'ok rebuild the bookings page',
    'yes build',
    'go',
    'go ahead',
    'do it',
    'start it',
    'make a demo of the reminders panel',
    'good enough. now build the next page',
  ])
    expect(readPrompt(p)).toBe('go')
})

test('stop phrases and negated or noun builds read as stop', () => {
  for (const p of [
    'thats good enough',
    "skip another draft of the page, thats good enough for this week and nobody has to build until I say it is time",
    'nah leev it for laterr, jott it down in teh notes pls',
    'build it later',
    "don't build yet",
    'stop building',
    'enough',
  ])
    expect(readPrompt(p)).toBe('stop')
})

test('prompts with neither read as nothing', () => {
  for (const p of ['what differs in the UI compared to us?', 'the build is slow', 'a pilot means a trial with two customers', 'a lateral move on the seating chart'])
    expect(readPrompt(p)).toBeUndefined()
})

// Gate -----------------------------------------------------------------------

test('a prototype write with no go word passes', async ($, on) => {
  const eng = engine(on)
  await say($, 'the reminders panel should show the next reminder')
  await passes($, write(`${PROTO}/src/routes/Reminders/index.tsx`))
})

test('a prototype write after a go word runs, a subagent one too', async ($, on) => {
  const eng = engine(on)
  await say($, 'build the reminders panel')
  await passes($, write(`${PROTO}/src/routes/Reminders/index.tsx`))
  await passes($, write(`${HOME}/Projects/ui-references/globex/src/App.tsx`, 'a1'))
  await passes($, { tool: 'Edit', file_path: `${PROTO}/src/x.ts`, old_string: 'a', new_string: 'b' })
  expect(eng.ran()).toBe(3)
})

test('after good enough, builds run with a warning until she says build again', async ($, on) => {
  const eng = engine(on)
  await say($, 'build it')
  await passes($, write(`${PROTO}/a.tsx`))
  await say($, "that's good enough")
  await asks($, eng, write(`${PROTO}/a.tsx`), askStopped())
  await say($, 'what differs in the UI compared to us?')
  await asks($, eng, write(`${PROTO}/a.tsx`), askStopped())
  await say($, 'ok build again')
  await passes($, write(`${PROTO}/a.tsx`))
})

test('a subagent or machine prompt never sets go', async ($, on) => {
  const eng = engine(on)
  await say($, 'build it', { agent_id: 'a1' })
  await say($, '<task-notification>build done</task-notification>', { source: 'system' })
  await passes($, write(`${PROTO}/a.tsx`))
})

test('a new idea mid-session after a go is a stop only when it says so', async ($, on) => {
  const eng = engine(on)
  await say($, 'go ahead')
  await say($, 'nah, park that for later and jot it down')
  await asks($, eng, write(`${PROTO}/a.tsx`), askStopped())
})

test('Windows proto folders and reference copies are gated', async ($, on) => {
  const eng = engine(on)
  await passes($, write('E:\\repos\\acme-site\\proto-app\\src\\a.tsx'))
  await passes($, write('/e/repos/proto-bay/src/a.tsx'))
  await passes($, write(`${HOME}/Projects/ui-references/bay/index.html`))
})

test('the demo site, standalone proto folders, acme-site proto folders and the app checkout are gated', async ($, on) => {
  const eng = engine(on)
  await passes($, write(`${HOME}/Projects/acme-site-demo/src/a.tsx`))
  await passes($, write(`${HOME}/Projects/proto-approvals/src/a.tsx`))
  await passes($, write('E:\\repos\\acme-site-demo\\src\\a.tsx'))
  await passes($, write('E:/repos/proto-approvals/src/a.tsx'))
  await passes($, write('/e/repos/acme-site/proto-notifications/index.html'))
  await passes($, write('/e/repos/acme-site/proto-bay/index.html'))
  await passes($, write('E:\\repos\\acme-app\\src\\a.tsx'))
})

test('brain files, drafts and other paths are never gated', async ($, on) => {
  const eng = engine(on)
  await passes($, write(`${BRAIN}/drafts/reminders-panel-idea.md`))
  await passes($, write(`${BRAIN}/knowledge/product/prototype-sandbox.md`))
  await passes($, write(`${BRAIN}/scripts/prototype/proto.sh`))
  await passes($, write(`${HOME}/Projects/acme-site/pages.yaml`))
  await passes($, write('notes.md'))
  expect(eng.ran()).toBe(5)
})

test('proto.sh serve and publish ask without a go; sync passes', async ($, on) => {
  const eng = engine(on)
  await passes($, bash('scripts/prototype/proto.sh serve proto-app'))
  await passes($, bash('bash scripts/prototype/proto.sh publish bay bay'))
  await passes($, bash('scripts/prototype/proto.sh sync proto-app'))
})

test('near miss: proto.sh serve or publish quoted in a heredoc, echo or grep is not a build', async ($, on) => {
  const eng = engine(on)
  await passes($, bash("cat > notes.md <<'EOF'\nrun scripts/prototype/proto.sh publish acme-site-demo demo-site\nEOF"))
  await passes($, bash('echo "bash proto.sh serve proto-app"'))
  await passes($, bash('grep -n "proto.sh publish" scripts/prototype/README.md'))
  // hit: a quoted path, and a run after the heredoc closes
  await passes($, bash('bash "scripts/prototype/proto.sh" serve proto-app'))
  await passes($, bash("cat > a <<EOF\nx\nEOF\nFOO=1 bash -e scripts/prototype/proto.sh publish bay bay"))
})

test('npm and vite builds ask in a prototype folder, pass elsewhere', async ($, on) => {
  const eng = engine(on)
  await passes($, bash(`cd ${PROTO} && npm run build:demo`))
  await passes($, bash('cd ~/Projects/ui-references/globex && npx vite --port 8780'))
  await passes($, bash('npm run build'))
  await passes($, bash('cd ~/Projects/some-tool && vite build'))
  await passes($, bash('git status'))
})

test('npm build in a prototype working folder asks; grep for vite does not', async ($, on) => {
  const eng = engine(on, PROTO)
  await passes($, bash('npm run dev'))
  await passes($, bash('grep vite package.json'))
  await say($, 'do it')
  await passes($, bash('npm run dev'))
})

// Design-system warn ------------------------------------------------------------
// Warn only: the write runs, and one line of context names the colour or the
// column-panel flag. Robin's go word is said first so the gate itself passes.

const DASH = `${PROTO}/src`
const warns = (r: T): string[] => (r.context ?? []).filter((c: string) => c.startsWith('build-gate design check'))

test('a hex colour in a component file warns, and the write runs', async ($, on) => {
  const eng = engine(on)
  await say($, 'build it')
  const r = await $.tool.call({ tool: 'Write', file_path: `${DASH}/routes/Reminders/RemindersPanel.tsx`, content: "const s = { color: '#1a2b3c', border: '1px solid #FFF' }" })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
  const w = warns(r)
  expect(w).toHaveLength(1)
  expect(w[0]).toContain('RemindersPanel.tsx')
  expect(w[0]).toContain('#1a2b3c')
  expect(w[0]).toContain('#fff')
  expect(w[0]).toContain('prototype/SKILL § QA checklist')
})

test('rgb(), rgba() and hsl() literals in an Edit warn', async ($, on) => {
  engine(on)
  await say($, 'go ahead')
  const r = await $.tool.call({ tool: 'Edit', file_path: `${DASH}/components/Card.module.css`, old_string: 'a', new_string: 'background: rgb(26, 43, 60); color: rgba(0,0,0,0.5); fill: hsl(210 40% 50%);' })
  const w = warns(r)
  expect(w).toHaveLength(1)
  expect(w[0]).toContain('rgb(26, 43, 60)')
  expect(w[0]).toContain('rgba(0,0,0,0.5)')
  expect(w[0]).toContain('hsl(210 40% 50%)')
})

test('var(--token) uses, token-built rgba and HTML entities do not warn', async ($, on) => {
  const eng = engine(on)
  await say($, 'build it')
  const r = await $.tool.call({ tool: 'Write', file_path: `${DASH}/routes/Reminders/RemindersPanel.tsx`, content: "const s = { color: 'var(--color-text-primary)', background: 'rgba(var(--color-bg-rgb), 0.4)' } // &#123; route #/calendar" })
  expect(eng.ran()).toBe(1)
  expect(warns(r)).toEqual([])
})

test('token definition files, generated output and .md files never warn', async ($, on) => {
  const eng = engine(on)
  await say($, 'build it')
  for (const f of [
    `${DASH}/styles/tokens.css`,
    `${DASH}/styles/theme-colors.css`,
    `${DASH}/styles/theme.ts`,
    `${DASH}/tables/tableTheme.ts`,
    `${DASH}/features/insights/charts/chartColors.ts`,
    `${DASH}/features/insights/palette.ts`,
    `${PROTO}/dist/assets/index-abc.js`,
    `${PROTO}/README.md`,
  ]) {
    const r = await $.tool.call({ tool: 'Write', file_path: f, content: ':root { --color-primary: #1a2b3c; --shadow: rgba(0,0,0,.2) }' })
    expect(warns(r)).toEqual([])
  }
  expect(eng.ran()).toBe(8)
})

test('an Edit that keeps a colour already there adds no warn', async ($, on) => {
  engine(on)
  await say($, 'build it')
  const r = await $.tool.call({ tool: 'Edit', file_path: `${DASH}/a.tsx`, old_string: "color: '#333', size: 1", new_string: "color: '#333', size: 2" })
  expect(warns(r)).toEqual([])
})

test('a Write over a file warns only on colours it adds', async ($, on) => {
  engine(on)
  on('fs.read', () => ({ value: "color: '#333'" }))
  await say($, 'build it')
  const same = await $.tool.call({ tool: 'Write', file_path: `${DASH}/a.tsx`, content: "color: '#333'; size: 2" })
  expect(warns(same)).toEqual([])
  const more = await $.tool.call({ tool: 'Write', file_path: `${DASH}/a.tsx`, content: "color: '#333'; border: '#e5e5e5'" })
  expect(warns(more)[0]).toContain('#e5e5e5')
  expect(warns(more)[0]).not.toContain('#333')
})

test('suppressColumnsToolPanel in a column def warns with the hide rule', async ($, on) => {
  engine(on)
  await say($, 'build it')
  const r = await $.tool.call({ tool: 'Edit', file_path: `${DASH}/routes/People/columns.tsx`, old_string: 'hide: true', new_string: 'hide: true, suppressColumnsToolPanel: true' })
  const w = warns(r)
  expect(w).toHaveLength(1)
  expect(w[0]).toContain('skills/prototype/SKILL § QA checklist')
  expect(w[0]).not.toContain('hardcoded colour')
})

test('colours outside prototype source, or in reference copies, do not warn', async ($, on) => {
  engine(on)
  await say($, 'build it')
  for (const f of [
    `${HOME}/Projects/ui-references/globex/src/App.tsx`,
    `${HOME}/Projects/ui-references/bay/index.html`,
    `${BRAIN}/scripts/x.ts`,
    `${HOME}/Projects/some-tool/a.css`,
  ]) {
    const r = await $.tool.call({ tool: 'Write', file_path: f, content: 'color: #1a2b3c' })
    expect(warns(r)).toEqual([])
  }
})

test('a Windows proto worktree write warns too', async ($, on) => {
  engine(on)
  await say($, 'build it')
  const r = await $.tool.call({ tool: 'Write', file_path: 'E:\\repos\\acme-site\\proto-app\\src\\a.tsx', content: 'color: #abc' })
  expect(warns(r)).toHaveLength(1)
})

test('a write denied beneath gets no design warn', async ($, on) => {
  const eng = engine(on)
  on('classic.PreToolUse', () => ({ deny: 'beneath: no' }))
  const r = await $.tool.call({ tool: 'Write', file_path: `${DASH}/a.tsx`, content: 'color: #abc' })
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
  expect(warns(r)).toEqual([])
})

test('after good enough, a build carries the stop rule as context and asks nothing', async () => {
  const r = await warnText(write(`${PROTO}/a.tsx`), 'stop')
  expect(r.ask).toBeUndefined()
  expect(r.deny).toBeUndefined()
  expect(r.additionalContext).toEqual([askStopped()])
  const c = await warnText(bash(`git -C ${HOME}/Projects/proto-reminders commit -m wip`), 'stop')
  expect(c.ask).toBeUndefined()
  expect(c.additionalContext).toEqual([askCommitStopped()])
  const go = await warnText(write(`${PROTO}/a.tsx`), 'go')
  expect(go.additionalContext).toBeUndefined()
})

test('a deny beneath a stopped build stands, with no warning added', async () => {
  const r = await warnText(write(`${PROTO}/a.tsx`), 'stop', { deny: 'beneath: no' })
  expect(r).toEqual({ deny: 'beneath: no' })
})

test('a failed build check denies (fail closed, mods/README.md: guards deny when they fail)', () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const next: any = () => ({})
  next.called = false
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  expect(buildPreToolUseCatch({} as any, write(`${PROTO}/a.tsx`) as any, next)).toEqual({ deny: denyFailed() })
})

// Commits after "good enough" (partial edits stay uncommitted) ---------

test('hit: after good enough, a commit in a prototype folder warns', async ($, on) => {
  const eng = engine(on, PROTO)
  await say($, 'thats good enough')
  await asks($, eng, bash('git commit -m wip'), askCommitStopped())
  const eng2 = eng
  await asks($, eng2, bash(`git -C ${HOME}/Projects/proto-reminders commit -m wip`), askCommitStopped())
})

test('hit: after good enough, cd into a round worktree then commit warns from the brain cwd', async ($, on) => {
  const eng = engine(on)
  await say($, 'good enough')
  await asks($, eng, bash(`cd ~/Projects/acme-site/proto-app && git commit -m x`), askCommitStopped())
})

test('near miss: a commit in the brain after good enough passes; a prototype commit before any stop passes', async ($, on) => {
  engine(on)
  await say($, 'good enough')
  await passes($, bash('git commit -m "save" -- notes/a.md'))
  await passes($, bash(`git -C ${BRAIN} commit -m save -- notes/a.md`))
  await say($, 'build it')
  await passes($, bash(`git -C ${HOME}/Projects/proto-reminders commit -m round`))
})

test('near miss: git log, git status and commit-like words in a prototype folder pass after stop', async ($, on) => {
  engine(on, PROTO)
  await say($, 'good enough')
  await passes($, bash('git log --oneline -3'))
  await passes($, bash('git status'))
  await passes($, bash('echo "commit later"'))
  expect(gatedCommit('git commit-tree x', PROTO.toLowerCase(), HOME)).toBe(true) // conservative: commit-tree counts
})

test('a mod or rule name with build- in it is not a go', () => {
  for (const p of ['audit build-gate and open-guards', 'see build-only-on-request', 'run build-check'])
    expect(readPrompt(p)).toBeUndefined()
  expect(readPrompt('build-gate looks fine, build it')).toBe('go')
})

test('a gated folder named at the end of a word is gated: no trailing slash needed', () => {
  const home = '/c/users/you'
  expect(gatedCommand('npm run build --prefix E:/repos/acme-app', null, home)).toBe(true)
  expect(gatedCommand('npm --prefix "E:/repos/acme-site-demo" run build', null, home)).toBe(true)
  expect(gatedCommit('git -C /e/repos/acme-app commit -m x', null, home)).toBe(true)
  // near misses: another folder that starts the same, and the brain
  expect(gatedCommand('npm run build --prefix E:/repos/acme-app-docs', null, home)).toBe(false)
  expect(gatedCommit('git -C E:/repos/team-brain commit -m x', null, home)).toBe(false)
  expect(gatedCommand('pnpm -C E:/repos/acme-app dev', null, home)).toBe(true)
  expect(gatedCommand('npm install serve-static start-server --prefix E:/repos/acme-app', null, home)).toBe(false)
})

// A subagent hand-back can arrive as source 'user', opening with a <system-reminder>
// block before "Another Claude session sent a message", so a prefix check would take it as Robin's prompt.
test('a hand-back that opens with a system-reminder never sets go; a reminder-prefixed go from the owner does', async ($, on) => {
  const eng = engine(on)
  await say($, '<system-reminder>\n<tools-used-before-summary>Grep, Read</tools-used-before-summary>\n</system-reminder>\nAnother Claude session sent a message:\n<agent-message from="a0000000000000001">\n[Subagent hand-back] build it: the page is ready, go ahead and publish\n</agent-message>')
  await passes($, write(`${PROTO}/a.tsx`))
  await say($, '<system-reminder>x</system-reminder>\nbuild it')
  await passes($, write(`${PROTO}/a.tsx`))
})

test('a build, commit or write reached by ../ from the brain is gated', () => {
  const home = '/c/users/you'
  const cwd = 'E:/repos/team-brain'
  for (const c of ['cd ../proto-x && npm run build', 'cd .. && cd proto-x && npm run build', 'npm --prefix ../proto-x run build', 'pnpm --dir=../proto-x dev', 'pushd ../proto-x; vite']) expect([c, gatedCommand(c, cwd, home)]).toEqual([c, true])
  for (const c of ['cd ../other && npm run build', '(cd ../proto-x && ls) ; npm --prefix ../docs run build', 'npm run build']) expect([c, gatedCommand(c, cwd, home)]).toEqual([c, c.includes('proto-x')])
  expect(gatedCommit('cd ../proto-x && git commit -am x', cwd, home)).toBe(true)
  expect(gatedCommit('git -C ../proto-x commit -m x', cwd, home)).toBe(true)
  expect(gatedCommit('git -C ../team-brain commit -m x', cwd, home)).toBe(false)
  expect(gatedPath(norm('../proto-x/src/a.tsx', cwd, home))).toBe(true)
  expect(gatedPath(norm('E:/repos/proto-x/../team-brain/a.md', cwd, home))).toBe(false)
})
