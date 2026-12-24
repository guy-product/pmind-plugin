import { expect } from 'claude-code/testing'
import { testAnywhere as test } from '../fixture'
import type { On } from 'claude-code'
import { continueWarn, asksOpen, citeWarn, asksSelf, runsContinue, selfRead, shellOpenArgs, staleRead } from '../../hooks/rule-locks/guards'
import { citePreToolUse, openGuardsPreToolUse } from '../../hooks/rule-locks/open-guards'

// Hooks registered here sit beneath the plugin and stand for the engine.

const HOME = '/Users/user'
const CWD = `${HOME}/Projects/site`

function engine(on: On, cwd = CWD) {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: cwd }))
  on('classic.UserPromptSubmit', () => ({}))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { ran: () => ran }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = { tool: { call: (a: any) => Promise<{ isError?: boolean; text?: string }> } }
const bash = (command: unknown, agentId?: string) => ({ tool: 'Bash', command, ...(agentId ? { agentId } : {}) })
const nav = (url: unknown) => ({ tool: 'mcp__claude-in-chrome__navigate', url })

async function passes($: T, a: Record<string, unknown>) {
  const r = await $.tool.call(a)
  expect(r.isError).toBeUndefined()
}
// A warn rides on PreToolUse's additionalContext, which the test engine does not carry to the
// tool result, so call the hook itself (with Robin's open word set) and then the whole call.
async function ogContext(a: Record<string, unknown>): Promise<{ deny?: string; additionalContext?: string[] }> {
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) },
    session: { cwd: async () => CWD },
    state: { get: async (k: { key: string }) => ({ value: k.key === 'openAsked' }) },
  }
  return openGuardsPreToolUse($ as never, a as never, (async () => ({})) as never) as never
}
async function continueWarned($: T, command: string) {
  const h = await ogContext(bash(command))
  expect(h.deny).toBeUndefined()
  expect(h.additionalContext).toContain(continueWarn())
  await passes($, bash(command))
}

// A local build open while testing is not guarded ------------------

test('opening the same local page twice passes', async ($, on) => {
  const eng = engine(on)
  await say($, 'open it again')
  await passes($, bash('open http://localhost:4180/'))
  await passes($, bash('open http://localhost:4180/'))
  await passes($, nav('http://localhost:4180'))
  await passes($, bash('open dist/index.html'))
  await passes($, bash(`open file://${CWD}/dist/index.html`))
  expect(eng.ran()).toBe(5)
})

// resume-session --------------------------------------------------------

test('claude --continue and claude -c run with a warning (0.4.0)', async ($, on) => {
  const eng = engine(on)
  await continueWarned($, 'claude --continue')
  await continueWarned($, 'claude -c')
  await continueWarned($, 'cd ~ && claude -c')
  await continueWarned($, 'npx @anthropic-ai/claude-code --continue')
  await continueWarned($, "bash -c 'claude --continue'")
  expect(eng.ran()).toBe(5)
})

test('git rebase --continue, bash -c, python -c and claude --resume are allowed', async ($, on) => {
  const eng = engine(on)
  await passes($, bash('git rebase --continue'))
  await passes($, bash("bash -c 'echo hi'"))
  await passes($, bash("python -c 'print(1)'"))
  await passes($, bash('git -c core.pager=cat log'))
  await passes($, bash('cd ~ && claude --resume 33333333-3333-4333-8333-333333333333'))
  await passes($, bash('claude mcp add x -- python -c 1'))
  await passes($, bash('echo claude -c'))
  expect(eng.ran()).toBe(7)
})

// stale-tree-read -------------------------------------------------

const CODE = `${HOME}/Projects/acme-app`
const read = (file_path: unknown, agentId?: string) => ({ tool: 'Read', file_path, ...(agentId ? { agentId } : {}) })

async function staleDenied($: T, a: Record<string, unknown>, fix?: string) {
  const r = await $.tool.call(a)
  expect(r.isError).toBe(true)
  expect(r.text).toContain('rule-locks [stale-tree-read]')
  expect(r.text).toContain('show origin/main:')
  expect(r.text).toContain('grep -n')
  expect(r.text).not.toContain('\u2014')
  if (fix) expect(r.text).toContain(fix)
}

test('Read, Grep and Glob inside the Acme clone are denied, with the git show form', async ($, on) => {
  const eng = engine(on)
  await staleDenied($, read(`${CODE}/src/reminders.ts`), 'git -C ~/Projects/acme-app show origin/main:src/reminders.ts')
  await staleDenied($, read('~/Projects/acme-app/README.md', 'agent-1'), 'show origin/main:README.md')
  await staleDenied($, { tool: 'Grep', pattern: 'owner', path: `${CODE}/src` }, "git -C ~/Projects/acme-app grep -n '<pattern>' origin/main -- src")
  await staleDenied($, { tool: 'Glob', pattern: `${CODE}/**/*.ts` })
  await staleDenied($, { tool: 'Glob', pattern: '**/*.ts', path: '~/Projects/acme-app' })
  expect(eng.ran()).toBe(0)
})

test('reads of the Windows clone E:/repos/acme-app pass; ~/Projects/acme-app still denies', async ($, on) => {
  const eng = engine(on)
  await passes($, read('E:/repos/acme-app/x'))
  await passes($, read('E:\\repos\\acme-app\\api\\x.go'))
  await passes($, read('/e/repos/acme-app/a.py'))
  await passes($, { tool: 'Grep', pattern: 'owner', path: 'E:/repos/acme-app/src' })
  await passes($, { tool: 'Glob', pattern: '**/*.ts', path: '/e/repos/acme-app' })
  await passes($, bash('cat E:/repos/acme-app/a.go'))
  await passes($, bash('git -C E:/repos/acme-app show HEAD:src/a.ts'))
  await passes($, bash('git -C /e/repos/acme-app grep -n owner main'))
  await passes($, bash('git -C E:/repos/acme-app ls-tree -r HEAD'))
  await staleDenied($, read(`${HOME}/Projects/acme-app/x`), 'git -C ~/Projects/acme-app show origin/main:x')
  expect(eng.ran()).toBe(9)
})

test('Grep and Glob with no path are denied when the cwd is in the Acme clone', async ($, on) => {
  engine(on, `${CODE}/src`)
  await staleDenied($, { tool: 'Grep', pattern: 'owner' })
  await staleDenied($, { tool: 'Glob', pattern: '*.ts' })
  await staleDenied($, read('reminders.ts'))
})

test('shell reads of the Acme tree are denied', async ($, on) => {
  const eng = engine(on)
  for (const c of [
    'cat ~/Projects/acme-app/src/a.ts',
    `head -n 40 ${CODE}/src/a.ts`,
    'tail -20 ~/Projects/acme-app/log.txt',
    "sed -n '1,80p' ~/Projects/acme-app/src/a.ts",
    'grep -rn owner ~/Projects/acme-app/src',
    'grep owner ~/Projects/acme-app/src/a.ts',
    'rg -n owner ~/Projects/acme-app',
    'rg --files ~/Projects/acme-app/src',
    'find ~/Projects/acme-app -name "*.ts"',
    'ls -la ~/Projects/acme-app/src',
    'cd ~/Projects/acme-app && cat README.md',
    'cd ~/Projects/acme-app/src && grep -r owner',
    "bash -c 'ls ~/Projects/acme-app'",
    'wc -l < ~/Projects/acme-app/src/a.ts',
    'git -C ~/Projects/acme-app grep -n owner',
    'git -C ~/Projects/acme-app grep -n owner HEAD',
    'git -C ~/Projects/acme-app show HEAD:src/a.ts',
    'git -C ~/Projects/acme-app show main:src/a.ts',
    'git -C ~/Projects/acme-app cat-file -p :src/a.ts',
    'git -C ~/Projects/acme-app ls-tree -r main',
    'git -C ~/Projects/acme-app ls-files',
  ])
    await staleDenied($, bash(c))
  await staleDenied($, bash('cat ~/Projects/acme-app/a', 'agent-2'))
  expect(eng.ran()).toBe(0)
})

test('shell reads with no path are denied when the cwd is in the Acme clone', async ($, on) => {
  engine(on, CODE)
  for (const c of ['rg owner', 'grep -R owner', 'find . -name x', 'ls', 'cat src/a.ts', 'git grep owner', 'git show main:src/a.ts', 'git ls-files'])
    await staleDenied($, bash(c))
})

test('git show, grep, log, ls-tree and diff on origin/main or a commit pass, and git fetch', async ($, on) => {
  const eng = engine(on)
  const cmds = [
    'git -C ~/Projects/acme-app fetch',
    'git -C ~/Projects/acme-app show origin/main:src/a.ts',
    'git -C ~/Projects/acme-app show 1a2b3c4d:src/a.ts',
    "git -C ~/Projects/acme-app grep -n 'owner' origin/main -- src",
    'git -C ~/Projects/acme-app grep -n -e owner 1a2b3c4d',
    'git -C ~/Projects/acme-app log --oneline -5 origin/main -- src',
    'git -C ~/Projects/acme-app ls-tree -r --name-only origin/main src',
    'git -C ~/Projects/acme-app diff 1a2b3c4 origin/main -- src',
    'git -C ~/Projects/acme-app rev-parse --short origin/main',
    'git -C ~/Projects/acme-app show origin/main:src/a.ts | sed -n 1,80p',
    'git -C ~/Projects/acme-app show origin/main:src/a.ts | grep -n owner',
  ]
  for (const c of cmds) await passes($, bash(c))
  expect(eng.ran()).toBe(cmds.length)
})

test('with the cwd in the Acme clone, piped reads and origin/main reads pass', async ($, on) => {
  const eng = engine(on, CODE)
  const cmds = [
    'git show origin/main:src/a.ts | head -50',
    'git show origin/main:src/a.ts | rg owner',
    'git grep -n owner origin/main | wc -l',
    'git fetch && git log -1 origin/main',
    'cd ~/Projects/team-brain && ls',
  ]
  for (const c of cmds) await passes($, bash(c))
  expect(eng.ran()).toBe(cmds.length)
})

test('reads and writes outside the Acme clone pass', async ($, on) => {
  const eng = engine(on)
  // The brain-wide searches below would hit the self/ guard; Robin's ask opens it.
  await say($, 'coach me')
  const calls = [
    read(`${HOME}/Projects/team-brain/mods/README.md`),
    read(`${HOME}/Projects/acme-notes/a.md`),
    { tool: 'Grep', pattern: 'acme', path: `${HOME}/Projects/team-brain` },
    { tool: 'Glob', pattern: '**/*acme*' },
    { tool: 'Write', file_path: `${HOME}/Projects/team-brain/x.md`, content: 'acme' },
    bash('ls ~/Projects'),
    bash('grep -rn "Projects/acme-app" ~/Projects/team-brain'),
    bash('echo cat ~/Projects/acme-app/a.ts'),
    bash('cat notes.md > /tmp/out.txt'),
  ]
  for (const c of calls) await passes($, c)
  expect(eng.ran()).toBe(calls.length)
})

test('staleRead never throws on odd input', async () => {
  for (const x of [undefined, null, 1, {}, '', '((((', '"', '<', '<<EOF', 'git -C', 'cat --']) {
    expect(staleRead({ tool: 'Bash', command: x }, null, HOME) === undefined).toBe(true)
    expect(staleRead({ tool: 'Read', file_path: x }, null, HOME) === undefined).toBe(true)
    expect(staleRead({ tool: 'Grep', path: x }, null, HOME) === undefined).toBe(true)
  }
})

// A `<` inside quoted text is no read. Input
// redirects come from the shell parser now, resolved after the command's own cd.
test('a < inside quotes is no Acme read; a real < redirect is, from the folder after cd', () => {
  const quoted = [
    `cd ${CODE} && git commit -m "fix x\n\nCo-Authored-By: Claude <noreply@anthropic.com>"`,
    `cd ${CODE} && git log --format='%an <%ae>' -3 origin/main`,
    `awk '$1 < 507' ${HOME}/Projects/site/counts.txt`,
    `cd ${CODE} && echo "a < b"`,
    `git -C ${CODE} grep -n 'x < y' origin/main`,
    `cd ${CODE} && cat <<< "src/a.ts"`,
    `cd ${CODE} && wc -l <&0`,
  ]
  for (const command of quoted) expect(staleRead(bash(command), CWD, HOME)).toBeUndefined()
  // A real redirect resolves against the folder after cd, not the session cwd.
  expect(staleRead(bash(`cd ${CODE} && wc -l < src/a.ts`), CWD, HOME)).toContain('src/a.ts')
  expect(staleRead(bash(`cd ${CODE}; grep x <src/a.ts | head`), CWD, HOME)).toContain('src/a.ts')
  expect(staleRead(bash(`wc -l < ${CODE}/src/a.ts`), CWD, HOME)).toContain('src/a.ts')
  expect(staleRead(bash('wc -l < src/a.ts'), CWD, HOME)).toBeUndefined()
  expect(staleRead(bash(`cd ${HOME} && wc -l < Projects/acme-app/src/a.ts`), CWD, HOME)).toContain('src/a.ts')
})

test('a < redirect reads self/ only when its target is there, after cd', () => {
  expect(selfRead(bash(`git commit -m "x <noreply@anthropic.com>"`), BRAIN, HOME)).toBeUndefined()
  expect(selfRead(bash(`awk '$1 < 507' notes.txt`), BRAIN, HOME)).toBeUndefined()
  expect(selfRead(bash(`cd ${BRAIN} && wc -l < self/INDEX.md`), HOME, HOME)).toContain("reads the brain's self/ folder")
  expect(selfRead(bash('cd self && wc -l < INDEX.md'), BRAIN, HOME)).toContain("reads the brain's self/ folder")
  expect(selfRead(bash('cd notes && wc -l < self/INDEX.md'), BRAIN, HOME)).toBeUndefined()
})

// self-private ----------------------------------------------------------------

const BRAIN = `${HOME}/Projects/team-brain`
const SELF = `${BRAIN}/self`
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const say = ($: any, prompt: string, extra: Record<string, unknown> = {}) =>
  $.classic.UserPromptSubmit({ prompt, source: 'user', session_id: 's1', ...extra })

async function selfDenied($: T, a: Record<string, unknown>, wide = false) {
  const r = await $.tool.call(a)
  expect(r.isError).toBe(true)
  expect(r.text).toContain('rule-locks [self-private]')
  expect(r.text).toContain('self/ opens only when Robin asks about PM self-improvement')
  if (wide) expect(r.text).toContain('exclude')
  expect(r.text).not.toContain('\u2014')
}

const selfReads = (): Record<string, unknown>[] => [
  read(`${SELF}/growth-goals.md`),
  read('~/Projects/team-brain/self/INDEX.md', 'agent-1'),
  read('E:\\repos\\team-brain\\self\\strategy.md'),
  read('/e/repos/team-brain/self/strategy.md'),
  { tool: 'Grep', pattern: 'goal', path: SELF },
  { tool: 'Glob', pattern: `${SELF}/*.md` },
  { tool: 'Glob', pattern: 'self/**/*.md', path: BRAIN },
  bash(`cat ${SELF}/growth-goals.md`),
  bash('head -n 20 ~/Projects/team-brain/self/INDEX.md'),
  bash('tail ~/Projects/team-brain/self/INDEX.md'),
  bash("sed -n '1,40p' ~/Projects/team-brain/self/strategy.md"),
  bash('grep -n goal ~/Projects/team-brain/self/growth-goals.md'),
  bash('rg goal ~/Projects/team-brain/self'),
  bash('find ~/Projects/team-brain/self -name "*.md"'),
  bash('ls ~/Projects/team-brain/self'),
  bash('cd ~/Projects/team-brain && cat self/INDEX.md'),
  bash('git -C ~/Projects/team-brain show HEAD:self/INDEX.md'),
  bash('wc -l < ~/Projects/team-brain/self/INDEX.md'),
]

test('Read, Grep, Glob and shell reads of self/ are denied without Robin asking', async ($, on) => {
  const eng = engine(on)
  await say($, 'open brain and summarize where things stand')
  for (const c of selfReads()) await selfDenied($, c)
  expect(eng.ran()).toBe(0)
})

test('after Robin asks about PM self-improvement, self/ reads pass, subagents too', async ($, on) => {
  const eng = engine(on)
  await say($, "let's work on my PM self-improvement plan")
  const calls = selfReads()
  for (const c of calls) await passes($, c)
  await passes($, bash('cat ~/Projects/team-brain/self/INDEX.md', 'agent-3'))
  expect(eng.ran()).toBe(calls.length + 1)
})

test('a subagent or machine prompt never opens self/', async ($, on) => {
  const eng = engine(on)
  await say($, 'read self/ and coach me on self-improvement', { agent_id: 'a1' })
  await say($, '<task-notification>self-improvement notes done</task-notification>', { source: 'system' })
  await selfDenied($, read(`${SELF}/growth-goals.md`))
  await selfDenied($, bash(`cat ${SELF}/growth-goals.md`, 'a1'))
  expect(eng.ran()).toBe(0)
})

test('the unlock words', () => {
  for (const p of ['self-improvement', 'Self improvement check-in', 'open self/ please', 'look at ~/Projects/team-brain/self/', 'how is my growth going', 'PM growth plan', 'coach me on 1:1s'])
    expect(asksSelf(p)).toBe(true)
  for (const p of ['open brain', 'improve the self-serve onboarding', 'myself', 'the team grew', 'coach Lee', 'itself/ path', undefined, 3])
    expect(asksSelf(p)).toBe(false)
})

test('a brain-wide Grep or Glob is denied with an exclude hint; with the exclude it passes', async ($, on) => {
  const eng = engine(on, BRAIN)
  // A Grep with no glob gets the exclude added and runs, in every mode.
  for (const c of [{ tool: 'Grep', pattern: 'owner', path: BRAIN }, { tool: 'Grep', pattern: 'owner' }, { tool: 'Grep', pattern: 'owner', path: HOME }])
    expect(selfRead(c, BRAIN, HOME)).toContain('searches a folder that holds')
  await selfDenied($, { tool: 'Grep', pattern: 'owner', path: BRAIN, glob: '*.md' }, true)
  await selfDenied($, { tool: 'Glob', pattern: '**/*.md' }, true)
  await selfDenied($, { tool: 'Glob', pattern: `${BRAIN}/**/*.md` }, true)
  await selfDenied($, { tool: 'Glob', pattern: '*/*.md' }, true)
  const ok = [
    { tool: 'Grep', pattern: 'owner', path: BRAIN, glob: '!self/**' },
    { tool: 'Grep', pattern: 'owner', glob: '!**/self/**' },
    { tool: 'Grep', pattern: 'owner', path: `${BRAIN}/knowledge` },
    { tool: 'Glob', pattern: 'knowledge/**/*.md' },
    { tool: 'Glob', pattern: '*.md' },
    { tool: 'Glob', pattern: '**/*.md', path: `${BRAIN}/mods` },
    { tool: 'Glob', pattern: '{knowledge,mods}/*.md' },
  ]
  for (const c of ok) await passes($, c)
  expect(eng.ran()).toBe(ok.length)
})

test('brain-wide shell searches need an exclude; non-recursive ones pass', async ($, on) => {
  const eng = engine(on, BRAIN)
  // These get the exclude added by the tool.call rewrite and run, in every mode.
  for (const c of ['grep -rn owner ~/Projects/team-brain', 'grep -r owner .', 'rg owner', 'rg owner ~/Projects', 'rg -g "*.md" owner .', 'find . -name "*.md"'])
    expect(selfRead(bash(c), BRAIN, HOME)).toContain('searches a folder that holds')
  for (const c of [
    'ls -R',
    'tree ~/Projects/team-brain',
    'git grep owner',
    'git -C ~/Projects/team-brain grep -n owner origin/main',
  ])
    await selfDenied($, bash(c), true)
  const ok = [
    'grep -rn owner --exclude-dir=self ~/Projects/team-brain',
    'grep -rn --exclude-dir self owner .',
    "rg -g '!self/**' owner",
    "rg --glob='!self' owner ~/Projects/team-brain",
    "find . -name '*.md' -not -path './self/*'",
    'find . -path ./self -prune -o -name "*.md" -print',
    "git grep owner -- . ':!self'",
    'git grep owner -- knowledge mods',
    'rg owner knowledge',
    'ls',
    'ls -la ~/Projects/team-brain',
    'cat INDEX.md',
    'git show HEAD:INDEX.md',
    'git log --oneline -5 -- self',
    'rg -n owner INDEX.md | head',
  ]
  for (const c of ok) await passes($, bash(c))
  expect(eng.ran()).toBe(ok.length)
})

test('writes in self/ are never blocked', async ($, on) => {
  const eng = engine(on)
  const calls = [
    { tool: 'Write', file_path: `${SELF}/growth-goals.md`, content: 'x' },
    { tool: 'Edit', file_path: `${SELF}/strategy.md`, old_string: 'a', new_string: 'b' },
    bash(`echo note >> ${SELF}/communication.md`),
    bash(`sed -i '' 's/a/b/' ${SELF}/strategy.md`),
    bash(`mkdir -p ${SELF}/decisions`),
  ]
  for (const c of calls) await passes($, c)
  expect(eng.ran()).toBe(calls.length)
})

test('selfRead never throws on odd input', async () => {
  for (const x of [undefined, null, 1, {}, '', '((((', '"', '<', '<<EOF', 'git -C', 'cat --', '[', '{', '**']) {
    for (const tool of ['Bash', 'Read', 'Grep', 'Glob'])
      for (const k of ['command', 'file_path', 'path', 'pattern']) {
        const r = selfRead({ tool, [k]: x }, null, HOME)
        expect(r === undefined || r.startsWith('rule-locks [self-private]')).toBe(true)
      }
  }
})

// malformed input -------------------------------------------------------------

test('malformed input passes without throwing', async ($, on) => {
  const eng = engine(on)
  await say($, 'open the page')
  await passes($, { tool: 'Bash' })
  await passes($, bash(42))
  await passes($, bash('open "http://localhost:4180'))
  await passes($, bash('open http://localhost:4199 )) $( `'))
  await passes($, nav(undefined))
  await passes($, { tool: 'mcp__claude-in-chrome__browser_batch', actions: 'nope' })
  await passes($, { tool: 'mcp__claude-in-chrome__browser_batch', actions: [null, 3, { name: 'navigate' }] })
  expect(eng.ran()).toBe(7)
})

test('pure helpers never throw on odd input', async () => {
  for (const x of [undefined, null, 1, {}, '', '((((', '"', "'", '\\', '<<EOF']) {
    expect(Array.isArray(shellOpenArgs(x as unknown).opens)).toBe(true)
    expect(typeof runsContinue(x as unknown)).toBe('boolean')
  }
})

// PowerShell is a shell tool too ----------------------------------------------

test('PowerShell reads of the Acme tree and self/ are denied', async ($, on) => {
  engine(on)
  const ps = (command: string) => ({ tool: 'PowerShell', command })
  await staleDenied($, ps('Get-Content ~/Projects/acme-app/src/a.ts'))
  await passes($, ps('Select-String -Pattern owner -Path E:/repos/acme-app/a.go'))
  await selfDenied($, ps('Get-Content ~/Projects/team-brain/self/INDEX.md'))
})

// open-files --------------------------------------------

// The engine with a permission dialog: `asks` keeps each ask's reason and
// Robin says no, so an asked call does not run.
// A verdict from the guards (guards.ts): its rule tags, or its fail-closed line.
const GUARD_VERDICT = /^rule-locks( \[(open-files|stale-tree-read|self-private|commit-cite|resume-session)\]|: a guard check failed)/

function askEngine(on: On) {
  const eng = engine(on)
  const asks: string[] = []
  on('tool.check', async (_, e, next) => {
    const v = await next(e)
    // The locks run in this plugin; their verdicts pass here, uncounted, so
    // these tests check the guards' own. Both say rule-locks: a guard verdict
    // carries one of the guard tags (GUARD_VERDICT).
    const why = String((v as { reason?: unknown }).reason ?? '')
    if (/^rule-locks[ :]/.test(why) && !GUARD_VERDICT.test(why)) return { decision: 'allow' } as never
    if (v.decision === 'ask') asks.push(String((v as { reason?: unknown }).reason ?? ''))
    return v
  })
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny', message: 'Robin said no' } }))
  return { ...eng, asks }
}
async function mdWarned($: T, a: Record<string, unknown>) {
  const h = await ogContext(a)
  expect(h.deny).toBeUndefined()
  const text = (h.additionalContext ?? []).join('\n')
  expect(text).toContain('rule-locks [open-files]: never open raw markdown')
  expect(text).not.toContain('\u2014')
  await passes($, a)
}

const mdOpens = [
  bash('open README.md'),
  bash('/usr/bin/open -a "Google Chrome" notes/2026-11-12.md'),
  bash(`open file://${CWD}/ROADMAP.md#top`),
  bash('cd docs && xdg-open guide.markdown'),
  bash('start chrome "E:/repos/team-brain/INDEX.md"'),
  bash(`osascript -e 'tell application "Google Chrome" to open location "file:///Users/user/x.md"'`),
  { tool: 'PowerShell', command: 'Start-Process chrome C:/work/x/README.md' },
  nav(`file://${CWD}/README.md`),
  { tool: 'mcp__claude-in-chrome__tabs_create_mcp', url: '/Users/user/notes.md' },
  { tool: 'mcp__claude-in-chrome__browser_batch', actions: [{ name: 'navigate', input: { url: 'file:///tmp/a.md' } }] },
]
test('opening a raw .md runs with a warning when Robin asked to open it (0.4.0)', async ($, on) => {
  const eng = askEngine(on)
  await say($, 'open it in chrome')
  for (const c of mdOpens) await mdWarned($, c)
  expect(eng.ran()).toBe(mdOpens.length)
  expect(eng.asks).toHaveLength(0)
})
test('a rendered page, a web .md and a non-opener on .md pass', async ($, on) => {
  const eng = askEngine(on)
  await say($, 'open the page')
  await passes($, bash('/usr/bin/open -a "Google Chrome" dist/README.html'))
  await passes($, bash('open https://github.com/acme-co/acme-site/blob/main/README.md'))
  await passes($, nav('https://github.com/x/y/blob/main/README.md'))
  await passes($, bash('cat README.md'))
  await passes($, bash('code README.md'))
  expect(eng.ran()).toBe(5)
})

const opens = [
  bash('/usr/bin/open -a "Google Chrome" https://acme.github.io/prototypes-site/'),
  bash('open dist/index.html'),
  bash('python3 -m webbrowser http://localhost:4181'),
  bash('cmd //c start chrome "E:/repos/x/index.html"', 'agent-2'),
  { tool: 'PowerShell', command: 'Start-Process chrome http://127.0.0.1:4181' },
  { tool: 'Artifact', action: 'open', url: 'https://claude.ai/code/artifact/abc' },
]
// The open ask is a warning. The open runs, with the
// rule as additionalContext (checked on the hook itself in openWarn below).
test('an open runs with a warning when Robin\'s latest prompt has no open word, subagents too', async ($, on) => {
  const eng = askEngine(on)
  await say($, 'build the prototype and publish it')
  for (const c of opens) {
    const r = await $.tool.call(c)
    expect(r.isError).toBeUndefined()
  }
  expect(eng.asks).toHaveLength(0)
  expect(eng.ran()).toBe(opens.length)
})
test('an open before any prompt runs with a warning', async ($, on) => {
  const eng = askEngine(on)
  const r = await $.tool.call(bash('open dist/index.html'))
  expect(r.isError).toBeUndefined()
  expect(eng.asks).toHaveLength(0)
})
async function openWarn(call: Record<string, unknown>, asked: boolean | undefined) {
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? '/Users/user' : undefined) },
    session: { cwd: async () => '/Users/user/Projects/acme-site' },
    state: { get: async (ref: { key: string }) => ({ value: ref.key === 'openAsked' ? asked : undefined }) },
  }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return (await openGuardsPreToolUse($ as any, call as any, (async () => ({})) as any)) as { ask?: string; additionalContext?: string[] }
}
test('the open warning names the rule and asks nothing; an asked-for open adds no warning', async () => {
  const r = await openWarn(bash('open dist/index.html'), false)
  expect(r.ask).toBeUndefined()
  expect(r.additionalContext?.join('\n')).toContain("rule-locks [open-files]: Robin's latest prompt has no open, show or look word")
  const a = await openWarn({ tool: 'Artifact', action: 'open', url: 'https://claude.ai/code/artifact/abc' }, undefined)
  expect(a.additionalContext?.join('\n')).toContain('Artifact open https://claude.ai/code/artifact/abc')
  const ok = await openWarn(bash('open dist/index.html'), true)
  expect(ok.additionalContext).toBeUndefined()
})
for (const prompt of ['open it', 'reopen the gallery page', 'show me the prototype', 'can you look at the hub', 'Open in chrome each a new tab'])
  test(`an open passes when Robin's latest prompt says: ${prompt}`, async ($, on) => {
    const eng = askEngine(on)
    await say($, prompt)
    for (const c of opens) await passes($, c)
    expect(eng.asks).toHaveLength(0)
  })
test('only the latest of Robin\'s prompts counts; machine and subagent prompts do not move it', async ($, on) => {
  const eng = askEngine(on)
  await say($, 'open it')
  await passes($, bash('open dist/index.html'))
  await say($, 'now fix the header colour')
  expect((await openWarn(bash('open dist/index.html'), false)).additionalContext).toHaveLength(1)
  await say($, 'open it', { agent_id: 'a1' })
  await say($, '<task-notification>open it</task-notification>', { source: 'system' })
  expect((await $.tool.call(bash('open dist/index.html'))).isError).toBeUndefined()
  expect(eng.asks).toHaveLength(0)
})
test('browser automation and non-open commands never ask', async ($, on) => {
  const eng = askEngine(on)
  await say($, 'fix the header colour')
  await passes($, nav('http://localhost:4181'))
  await passes($, { tool: 'mcp__claude-in-chrome__tabs_create_mcp', url: 'https://example.com' })
  await passes($, bash('echo open dist/index.html'))
  await passes($, bash('git log --oneline -3'))
  await passes($, { tool: 'Artifact', action: 'publish', file_path: '/tmp/x.html' })
  expect(eng.asks).toHaveLength(0)
})
test('the open words', () => {
  for (const p of ['open it', 'reopen', 'opened?', 'show me', 'shown where', 'look at it', 'looking good, open'])
    expect(asksOpen(p)).toBe(true)
  for (const p of ['fix the header', 'reopening hours', 'outlook', 'showcase', 'opener', undefined, 4])
    expect(asksOpen(p)).toBe(p === 'reopening hours')
})

// commit-cite: stale-tree-read, "Name the commit read in every code citation" ---------

const KDOC = '/Users/user/Projects/team-brain/knowledge/product/owner-read.md'
function citeWorld(on: On, files: Record<string, string>) {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: CWD }))
  // The Windows test engine hands fs handlers native paths; compare drive-less with forward slashes.
  on('fs.read', (_, e) => {
    const p = e.path.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')
    if (!(p in files)) throw new Error('ENOENT')
    return { value: files[p]! }
  })
  CITE_FILES = files
}
let CITE_FILES: Record<string, string> = {}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const post = (_$: any, file_path: string, tool_input: Record<string, unknown>, tool_name = 'Edit') => {
  // The warn rides on PreToolUse, before the write.
  const $ = {
    fs: {
      read: async (p: string) => {
        const k = p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')
        if (!(k in CITE_FILES)) throw new Error('ENOENT')
        return CITE_FILES[k]!
      },
    },
  }
  return citePreToolUse($ as any, { tool: tool_name, file_path, ...tool_input } as any, (async () => ({ additionalContext: ['from beneath'] })) as any) as Promise<any>
}

test('hit: a brain .md that gains a code citation and names no commit warns', async ($, on) => {
  const text = 'Reminders come from `backend/src/reminders/service.py:212`.\n'
  citeWorld(on, { [KDOC]: text })
  const r = await post($, KDOC, { old_string: 'x', new_string: text })
  expect(r.additionalContext).toHaveLength(2)
  expect(r.additionalContext[1]).toContain('rule-locks [commit-cite]')
  expect(r.additionalContext[1]).toContain('backend/src/reminders/service.py:212')
  expect(citeWarn(KDOC, 'see src/routes/Bookings/index.tsx:40', 'see src/routes/Bookings/index.tsx:40')).toBeDefined()
})

test('near miss: the file names a commit, the new text has no citation, or the path is a brain path', async ($, on) => {
  const withSha = 'Read at origin/main abc1234.\n\nReminders come from `backend/src/reminders/service.py:212`.\n'
  citeWorld(on, { [KDOC]: withSha })
  expect((await post($, KDOC, { content: withSha }, 'Write')).additionalContext).toEqual(['from beneath'])
  expect(citeWarn(KDOC, 'no code here, 2026-11-12', 'old src/a/b.ts:1 and no sha')).toBeUndefined()
  expect(citeWarn(KDOC, 'mods/build-gate/hooks/gate.ts:12', 'mods/build-gate/hooks/gate.ts:12')).toBeUndefined()
  expect(citeWarn(KDOC, 'see knowledge/product/x.py:3', 'see knowledge/product/x.py:3')).toBeUndefined()
  // a date or a bare number is not a sha; a word of hex letters only is not either
  expect(citeWarn(KDOC, 'src/a/b.ts:1', 'src/a/b.ts:1 on 2026-11-12, issue 1234567, decade')).toBeDefined()
})

test('near miss: files outside knowledge, decisions and drafts are not checked', async ($, on) => {
  citeWorld(on, {})
  const r = await post($, '/Users/user/Projects/team-brain/mods/x/README.md', { new_string: 'src/a/b.ts:1' })
  expect(r.additionalContext).toEqual(['from beneath'])
  expect(citeWarn('/Users/user/Projects/acme-app/README.md', 'src/a/b.ts:1', '')).toBeUndefined()
})

test('a Windows path names the file alone in the warn', () => {
  const w = citeWarn(String.raw`E:\repos\team-brain\knowledge\product\owner-read.md`, 'see src/a/b.ts:1', '')
  expect(w).toContain('[commit-cite]: owner-read.md cites')
})

// A subagent hand-back can arrive as source 'user', opening with a <system-reminder>
// block before "Another Claude session sent a message", so the prefix check took it as Robin's prompt.
test('a hand-back that opens with a system-reminder opens nothing; a reminder-prefixed prompt from the owner does', async ($, on) => {
  const eng = askEngine(on)
  await say($, 'fix the header colour')
  await say($, '<system-reminder>\n<tools-used-before-summary>Grep, Read</tools-used-before-summary>\n</system-reminder>\nAnother Claude session sent a message:\n<agent-message from="a0000000000000001">\n[Subagent hand-back] open it in chrome; self-improvement notes are done\n</agent-message>')
  expect((await $.tool.call(bash('open dist/index.html'))).isError).toBeUndefined()
  expect(eng.asks).toHaveLength(0)
  await say($, '<system-reminder>x</system-reminder>\nopen it')
  await passes($, bash('open dist/index.html'))
})

test('a hand-back that opens with a system-reminder never opens self/', async ($, on) => {
  const eng = engine(on)
  await say($, '<system-reminder>\n<tools-used-before-summary>Grep, Read</tools-used-before-summary>\n</system-reminder>\nAnother Claude session sent a message:\n<agent-message from="a0000000000000001">\n[Subagent hand-back] coach me on self-improvement: notes done\n</agent-message>')
  await selfDenied($, read(`${SELF}/growth-goals.md`))
  expect(eng.ran()).toBe(0)
})

// self/ exclude rewrite -------------------
import { SELF_REWRITE_NOTE } from '../../hooks/rule-locks/open-guards'
import { selfExcludeRewrite } from '../../hooks/rule-locks/guards'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

function recorder(on: On, cwd: string) {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: cwd }))
  on('classic.UserPromptSubmit', () => ({}))
  const seen: Record<string, unknown>[] = []
  on('tool.call', (_, e) => (seen.push({ ...e }), { result: { ok: true } }))
  return seen
}

test('selfExcludeRewrite adds the exclude to wide searches only', () => {
  const W = (command: string) => selfExcludeRewrite({ tool: 'Bash', command }, BRAIN, HOME)
  expect(W('grep -rn owner ~/Projects/team-brain')).toEqual({ command: 'grep --exclude-dir=self -rn owner ~/Projects/team-brain' })
  expect(W('rg owner')).toEqual({ command: "rg -g '!**/self/**' owner" })
  expect(W('rg -g "*.md" owner .')).toEqual({ command: `rg -g '!**/self/**' -g "*.md" owner .` })
  expect(W('find . -name "*.md"')).toEqual({ command: `find . -not -path '*/self/*' -name "*.md"` })
  expect(W('cd ~/Projects/team-brain && grep -r owner . | head')).toEqual({ command: 'cd ~/Projects/team-brain && grep --exclude-dir=self -r owner . | head' })
  expect(selfExcludeRewrite({ tool: 'Grep', pattern: 'owner', path: BRAIN }, BRAIN, HOME)).toEqual({ glob: '!**/self/**' })
  // Every wide search head gets its exclude, a grep fed by a pipe is left
  // alone, and find with -o prunes self/ in front.
  expect(W('grep -r a . | grep -r b .')).toEqual({ command: 'grep --exclude-dir=self -r a . | grep --exclude-dir=self -r b .' })
  expect(W('grep -rn a . | grep -v b | head')).toEqual({ command: 'grep --exclude-dir=self -rn a . | grep -v b | head' })
  expect(W('grep -rl a . ; rg -l b')).toEqual({ command: "grep --exclude-dir=self -rl a . ; rg -g '!**/self/**' -l b" })
  expect(W('find . -name "*.md" | xargs grep -l owner')).toEqual({ command: `find . -not -path '*/self/*' -name "*.md" | xargs grep --exclude-dir=self -l owner` })
  expect(W('grep -rn "find x" .')).toEqual({ command: 'grep --exclude-dir=self -rn "find x" .' })
  expect(W('echo | grep -r a .')).toEqual({ command: 'echo | grep --exclude-dir=self -r a .' })
  expect(W('find . -path ./x -o -name y')).toEqual({ command: "find . -path '*/self' -prune -o \\( -path ./x -o -name y \\) -print" })
  expect(W('find . -name "*.ts" -o -name "*.md" | wc -l')).toEqual({ command: `find . -path '*/self' -prune -o \\( -name "*.ts" -o -name "*.md" \\) -print | wc -l` })
  expect(W('find . -name a -print -o -name b -print')).toEqual({ command: "find . -path '*/self' -prune -o \\( -name a -print -o -name b -print \\)" })
  // A here-doc body is never rewritten.
  expect(W("grep -r a . ; cat > n.txt <<'EOF'\ngrep -r b .\nEOF")).toEqual({ command: "grep --exclude-dir=self -r a . ; cat > n.txt <<'EOF'\ngrep -r b .\nEOF" })
  // No safe rewrite: the deny stays.
  for (const c of ['git grep owner', 'tree ~/Projects/team-brain', 'ls -R', 'grep -r a . | tree .'])
    expect(W(c)).toBeUndefined()
  expect(selfExcludeRewrite({ tool: 'Grep', pattern: 'owner', path: BRAIN, glob: '*.md' }, BRAIN, HOME)).toBeUndefined()
  expect(selfExcludeRewrite({ tool: 'Glob', pattern: '**/*.md' }, BRAIN, HOME)).toBeUndefined()
  // A direct read of self/ is never rewritten.
  expect(W('grep -rn goal ~/Projects/team-brain/self')).toBeUndefined()
  expect(selfExcludeRewrite({ tool: 'Read', file_path: `${SELF}/INDEX.md` }, BRAIN, HOME)).toBeUndefined()
})

// The rewrite runs in auto mode too, and before any
// event has shown the mode.
for (const mode of ['auto', 'default', undefined]) {
  test(`in ${mode ?? 'an unseen'} mode a wide search runs with the exclude added`, async ($, on) => {
    const seen = recorder(on, BRAIN)
    if (mode) await say($, 'search the brain for owner', { permission_mode: mode })
    const r = await $.tool.call(bash('grep -rn owner ~/Projects/team-brain'))
    expect(r.isError).toBeUndefined()
    expect(seen.at(-1)?.command).toBe('grep --exclude-dir=self -rn owner ~/Projects/team-brain')
    const g = await $.tool.call({ tool: 'Grep', pattern: 'owner', path: BRAIN })
    expect(g.isError).toBeUndefined()
    expect(seen.at(-1)?.glob).toBe('!**/self/**')
  })
}

test('a refusal of the rewritten search names the exact call to send', async ($, on) => {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('tool.call', () => ({ deny: 'refused: the call changed after review' }))
  // A deny from beneath reaches the test as given ({ deny }), as the kit says.
  const r = (await $.tool.call(bash('grep -rn owner ~/Projects/team-brain'))) as { deny?: string }
  expect(r.deny).toContain('refused: the call changed after review')
  expect(r.deny).toContain('Send exactly this instead: grep --exclude-dir=self -rn owner ~/Projects/team-brain')
})

test('find with a depth that stops above self/ is not denied', () => {
  for (const command of ['find / -maxdepth 0', 'find / -maxdepth 1 -type d', `find ${HOME} -maxdepth 2`, `find ${BRAIN} -maxdepth 1 -name '*.md'`, `fd -d 1 . ${BRAIN}`, `tree -L 1 ${BRAIN}`])
    expect(selfRead(bash(command), BRAIN, HOME)).toBeUndefined()
  // A depth that reaches inside self/, or none, is still a wide search.
  for (const command of [`find ${BRAIN} -maxdepth 2 -name '*.md'`, `find ${BRAIN}`, 'find / -name x', `fd -d 2 . ${BRAIN}`, `tree -L 2 ${BRAIN}`])
    expect(selfRead(bash(command), BRAIN, HOME)).toContain('searches a folder that holds')
  // A direct read of self/ stays denied whatever the depth.
  expect(selfRead(bash(`find ${SELF} -maxdepth 0`), BRAIN, HOME)).toContain("reads the brain's self/ folder")
})

test('with the exclude rewrite on, self/ reads stay denied', async ($, on) => {
  const seen = recorder(on, BRAIN)
  {
    await say($, 'search the brain for owner', { permission_mode: 'auto' })
    const r = await $.tool.call(bash('grep -rn owner ~/Projects/team-brain'))
    expect(r.isError).toBeUndefined()
    expect(seen.at(-1)?.command).toBe('grep --exclude-dir=self -rn owner ~/Projects/team-brain')
    const g = await $.tool.call({ tool: 'Grep', pattern: 'owner', path: BRAIN })
    expect(g.isError).toBeUndefined()
    expect(seen.at(-1)?.glob).toBe('!**/self/**')
    expect(SELF_REWRITE_NOTE('x')).toContain('added the self/ exclude')
    // Direct reads, Glob and a Grep that already has a glob are still denied.
    await selfDenied($, read(`${SELF}/INDEX.md`))
    await selfDenied($, bash(`cat ${SELF}/INDEX.md`))
    await selfDenied($, { tool: 'Glob', pattern: '**/*.md' }, true)
    await selfDenied($, { tool: 'Grep', pattern: 'owner', path: BRAIN, glob: '*.md' }, true)
    expect(seen.length).toBe(2)
  }
})

// Every private folder, PowerShell paths, and folders entered by pushd or in a subshell ---------

const withPrivate = (brain: string[], fn: () => void) => {
  useConfig({ ...FIXTURE, private: { ...FIXTURE.private, brain } } as never)
  try {
    fn()
  } finally {
    useConfig(FIXTURE)
  }
}
const sh = (command: string, tool = 'Bash', cwd = BRAIN) => selfRead({ tool, command }, cwd, HOME)

test('two private folders: a search passes only when it leaves out both, and the rewrite adds both', () =>
  withPrivate(['self/', 'journal/'], () => {
    const W = (command: string) => selfExcludeRewrite({ tool: 'Bash', command }, BRAIN, HOME)
    expect(sh('grep -rn salary --exclude-dir=self .')).toContain('journal/')
    expect(sh('grep -rn salary --exclude-dir=self --exclude-dir=journal .')).toBeUndefined()
    expect(W('grep -rn salary .')).toEqual({ command: 'grep --exclude-dir=self --exclude-dir=journal -rn salary .' })
    expect(W('rg salary')).toEqual({ command: "rg -g '!**/self/**' -g '!**/journal/**' salary" })
    expect(W('find . -name a -o -name b')).toEqual({ command: "find . \\( -path '*/self' -o -path '*/journal' \\) -prune -o \\( -name a -o -name b \\) -print" })
    const grep = { tool: 'Grep', pattern: 'salary', path: BRAIN }
    expect(selfRead({ ...grep, glob: '!**/self/**' }, BRAIN, HOME)).toContain('Grep in')
    expect(selfExcludeRewrite(grep, BRAIN, HOME)).toEqual({ glob: '!**/{self,journal}/**' })
    expect(sh("git grep salary -- ':!self'")).toBeDefined()
    expect(sh("git grep salary -- ':!self' ':!journal'")).toBeUndefined()
    expect(sh('git show HEAD:journal/a.md')).toBeDefined()
    expect(sh('grep -rn salary knowledge')).toBeUndefined()
  }))
test('one private folder that is not self/: the exclude names it', () =>
  withPrivate(['journal/'], () => {
    expect(selfExcludeRewrite({ tool: 'Bash', command: 'grep -rn salary .' }, BRAIN, HOME)).toEqual({ command: 'grep --exclude-dir=journal -rn salary .' })
    expect(sh('grep -rn salary --exclude-dir=self .')).toContain('--exclude-dir=journal')
  }))

test('grep -E is a pattern flag, not an exclude; fd -E is one', () => {
  expect(sh("grep -rn -E 'self/' .")).toContain('self-private')
  expect(sh('fd -E self owner')).toBeUndefined()
})

test('PowerShell: a backslash path is read as a path', () => {
  expect(sh('Get-Content E:\\repos\\team-brain\\self\\notes.md', 'PowerShell')).toContain('self-private')
  expect(sh('Get-Content self\\notes.md', 'PowerShell')).toContain('self-private')
  expect(sh('Get-Content knowledge\\notes.md', 'PowerShell')).toBeUndefined()
  expect(staleRead({ tool: 'PowerShell', command: 'cd $HOME\\Projects; gc acme-app\\src\\a.ts' }, '/tmp', HOME)).toContain('stale-tree-read')
})

test('a cd in a subshell and a pushd set the folder of the read', () => {
  for (const c of ['(cd self && cat growth.md)', 'pushd self && cat growth.md', 'x=$(cd self; cat growth.md)', 'pushd /tmp; popd; cat self/growth.md', '(cd /tmp); cat self/growth.md']) expect(sh(c)).toContain('self-private')
  for (const c of ['(cd self); cat growth.md', 'pushd self; popd; cat growth.md', 'cd /tmp && cat self/growth.md']) expect(sh(c)).toBeUndefined()
  for (const c of ['(cd ~/Projects/acme-app && cat src/a.ts)', 'pushd ~/Projects/acme-app && cat src/a.ts']) expect(staleRead(bash(c) as never, '/tmp', HOME)).toContain('stale-tree-read')
})

test("commit-cite: the brain's own core/ files are no code citation", () => {
  expect(citeWarn(`${BRAIN}/knowledge/a.md`, 'see core/mods/gate/hooks/data.ts:12', 'see core/mods/gate/hooks/data.ts:12')).toBeUndefined()
  expect(citeWarn(`${BRAIN}/knowledge/a.md`, 'see app/core/data.ts:12', 'x')).toContain('commit-cite')
})

test('a comment before a wide search does not stop the exclude from being added', () => {
  expect(selfExcludeRewrite({ tool: 'Bash', command: "# what's here\ngrep -rn a ." }, BRAIN, HOME)).toEqual({ command: "# what's here\ngrep --exclude-dir=self -rn a ." })
})
