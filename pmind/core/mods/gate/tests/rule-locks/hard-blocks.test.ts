import { expect, test as plain } from 'claude-code/testing'
import type { On } from 'claude-code'
import { FIXTURE, testAnywhere as test } from '../fixture'
import { useConfig } from '../../hooks/data'
import { gitDiscard, typeDenied } from '../../hooks/rule-locks/hard-blocks'

useConfig(FIXTURE)

// The hard blocks (git discard, fix worktree, machine denies, no message after a write), through the whole plugin. The hooks here
// sit beneath it and stand for the engine. The config is the made-up acme fixture.

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const CODE = 'E:/repos/acme-app' // repos.pushLocked: writes and builds run, history and pushes do not
const OTHER = '/tmp/repo' // a repo the config does not name

type Opts = { cwd?: string; platform?: string; env?: Record<string, string> }

function engine(on: On, o: Opts = {}) {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : o.env?.[String(e.name)] }))
  on('session.cwd', () => ({ value: o.cwd ?? BRAIN }))
  on('session.info', () => ({ value: { platform: o.platform ?? 'darwin', isHosted: false } as never }))
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ deny: 'ENOENT' }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  // An ask beneath goes to a stand-in owner who says no.
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny', message: 'no' } }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { ran: () => ran }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = any
const bash = (command: string) => ({ tool: 'Bash', command })

async function deniedWith($: T, eng: ReturnType<typeof engine>, call: Record<string, unknown>, tag: string) {
  const r = await $.tool.call(call)
  expect(r.isError).toBe(true)
  expect(r.text).toContain(tag)
  expect(eng.ran()).toBe(0)
}
async function notDeniedWith($: T, call: Record<string, unknown>, tag: string) {
  const r = await $.tool.call(call)
  expect(String(r.text ?? '')).not.toContain(tag)
}

// git-discard: each git command, in the brain tree and in a code tree, denied; in a repo the config
// does not name, no git-discard deny. -----------------------------------------------------------------

const GAP10 = [
  'git stash',
  'git reset --hard',
  'git reset HEAD~1',
  'git checkout -- drafts/x.md',
  'git restore drafts/x.md',
  'git commit -a -m wip',
  'git commit -am wip',
  'git add -A',
  'git add .',
  'git commit -m "save"',
]
for (const command of GAP10) {
  test(`git-discard: ${command} in the brain tree is denied`, async ($, on) => {
    await deniedWith($, engine(on), bash(command), 'gate [git-discard]')
  })
  test(`git-discard: ${command} in a code tree is denied`, async ($, on) => {
    await deniedWith($, engine(on, { cwd: CODE }), bash(command), 'gate [git-discard]')
  })
  test(`git-discard: ${command} in a repo the config does not name has no git-discard deny`, async ($, on) => {
    engine(on, { cwd: OTHER })
    await notDeniedWith($, bash(command), 'gate [git-discard]')
  })
}

test('git-discard: the brain named by -C or a cd is denied from any folder; PowerShell too', async ($, on) => {
  const eng = engine(on, { cwd: OTHER })
  await deniedWith($, eng, bash(`git -C ${BRAIN} stash`), 'gate [git-discard]')
  await deniedWith($, eng, bash(`cd ~/Projects/team-brain && git add -A`), 'gate [git-discard]')
  await deniedWith($, eng, { tool: 'PowerShell', command: 'git -C E:/repos/team-brain restore x.md' }, 'gate [git-discard]')
})

test('git-discard: the deny says why and what to do instead', async ($, on) => {
  engine(on)
  const r = await $.tool.call(bash('git stash'))
  expect(r.text).toContain('other agents share this working tree')
  expect(r.text).toContain('git commit -m "..." -- <paths>')
  expect(r.text).toContain('(rule rules/general/agents § Shared repos)')
})

test('git-discard near misses in the brain: a commit by path, a stash list, a soft reset, a staged restore, a branch switch', async ($, on) => {
  engine(on)
  for (const command of [
    'git commit -m "save" -- notes/a.md knowledge/b.md',
    'git stash list',
    'git stash show -p',
    'git reset --soft HEAD~1',
    'git restore --staged drafts/x.md',
    'git checkout main',
    'git add drafts/x.md',
    'git status',
    'echo "git stash"',
  ])
    await notDeniedWith($, bash(command), 'gate [git-discard]')
})

test('gitDiscard reads each command', () => {
  expect(gitDiscard('commit', ['-m', 'x'])).toBe('git commit with no paths')
  expect(gitDiscard('commit', ['-m', 'x', '--'])).toBe('git commit with no paths')
  expect(gitDiscard('commit', ['-m', 'x', '--', 'a.md'])).toBeUndefined()
  expect(gitDiscard('commit', ['-F', 'msg.txt', 'a.md'])).toBeUndefined()
  expect(gitDiscard('commit', ['--amend', '--no-edit'])).toBe('git commit with no paths')
  expect(gitDiscard('add', ['-u'])).toBe('git add -u')
  expect(gitDiscard('add', [':/'])).toBe('git add :/')
  expect(gitDiscard('checkout', ['-b', 'x'])).toBeUndefined()
  expect(gitDiscard('stash', ['list'])).toBeUndefined()
})

// fix-worktree: a fix agent on code gets its own worktree. ------------------------------------------

const agent = (prompt: string, extra: Record<string, unknown> = {}) => ({ tool: 'Agent', subagent_type: 'fix', description: 'fix x', prompt, ...extra })

test('fix-worktree: a fix agent naming a code repo with no worktree is denied with the relaunch line', async ($, on) => {
  const eng = engine(on)
  await deniedWith($, eng, agent(`Fix the build in ${CODE}/app and test it.`), 'gate [fix-worktree]')
  const r = await $.tool.call(agent('Fix the flag in ~/Projects/patch-queue/x/a.ts'))
  expect(r.text).toContain('isolation: "worktree"')
})

test('fix-worktree near misses: the same agent with a worktree, a fix agent on brain files, a research agent', async ($, on) => {
  engine(on)
  await notDeniedWith($, agent(`Fix the build in ${CODE}/app.`, { isolation: 'worktree' }), 'gate [fix-worktree]')
  await notDeniedWith($, agent(`Fix the link in ${BRAIN}/knowledge/a.md.`), 'gate [fix-worktree]')
  await notDeniedWith($, { ...agent(`Read ${CODE}/app/x.ts`), subagent_type: 'research' }, 'gate [fix-worktree]')
})

// machine denies: each Windows deny on a Windows fixture, none on a Mac fixture. ----------------------

const QUOTE = 'Database clients and cloud CLIs stay off this machine'
const INSTEAD = 'Instead, read the nightly export in data/exports.'
const MACHINE_DENIES: [string, Record<string, unknown>][] = [
  ['the prod-pull agent', { tool: 'Agent', subagent_type: 'prod-pull', description: 'pull', prompt: 'count rows' }],
  ['Bash running psql', bash('psql -h db -c "select 1"')],
  ['Bash running kubectl', bash('kubectl get pods')],
  ['Bash running gcloud', bash('gcloud auth list')],
  ['PowerShell running psql', { tool: 'PowerShell', command: 'psql -h db -c "select 1"' }],
  ['the reports export skill', { tool: 'Skill', skill: 'reports:export' }],
]
for (const [what, call] of MACHINE_DENIES) {
  test(`machine deny: ${what} is denied on Windows, with the owner's words and what to do instead`, async ($, on) => {
    const eng = engine(on, { platform: 'windows', cwd: OTHER })
    const r = await $.tool.call(call)
    expect(r.isError).toBe(true)
    expect(r.text).toContain('gate [machine-windows]')
    expect(r.text).toContain(QUOTE)
    expect(r.text).toContain(INSTEAD)
    expect(eng.ran()).toBe(0)
  })
  test(`machine deny: ${what} has no machine deny on a Mac`, async ($, on) => {
    engine(on, { platform: 'darwin', cwd: OTHER })
    const r = await $.tool.call(call)
    expect(String(r.text ?? '')).not.toContain('gate [machine-')
  })
}

test('machine deny near misses on Windows: the words in a grep or an echo, another agent type, another skill', async ($, on) => {
  engine(on, { platform: 'windows', cwd: OTHER })
  for (const call of [
    bash('grep -rn psql docs/'),
    bash('echo "run gcloud against the nightly export"'),
    { tool: 'Agent', subagent_type: 'research', description: 'r', prompt: 'read the measured data' },
    { tool: 'Skill', skill: 'deslop' },
  ])
    await notDeniedWith($, call, 'gate [machine-')
})

// Denied agent types (config deniedAgentTypes), at agent.spawn. ------------------------------

const spawn = ($: T, subagentType: string, extra: Record<string, unknown> = {}) =>
  $.agent.spawn({
    tool_use_id: `tu-${subagentType}`,
    prompt: 'do it',
    description: 'a task',
    subagentType,
    provider: { plugin: 'engine', tier: 'core' },
    parentModel: 'claude-opus-5-5',
    background: true,
    fork: false,
    ...extra,
  })

function spawner(on: On) {
  engine(on)
  const started: string[] = []
  on('agent.spawn', (_, e) => {
    started.push(e.subagentType)
    return { model: 'claude-opus-5-5', agentId: `id-${e.subagentType}` }
  })
  return started
}

for (const t of ['general-purpose', 'claude', '', 'worker-blue'])
  test(`a spawn typed "${t}" is denied and names the brain's agent types`, async ($, on) => {
    const started = spawner(on)
    const r = await spawn($, t)
    expect(r.deny).toContain('gate [agent-types]')
    expect(r.deny).toContain('audit, code-read, fix, prod-pull, research')
    expect(started).toEqual([])
  })

test('goal types, platform types and keep-their-type spawns pass', async ($, on) => {
  const started = spawner(on)
  for (const t of ['research', 'fix', 'Explore', 'claude-code-guide', 'fork']) expect((await spawn($, t)).deny).toBeUndefined()
  expect((await spawn($, 'general-purpose', { resume: { agentId: 'old' } })).deny).toBeUndefined()
  expect((await spawn($, 'claude', { isTeammate: true })).deny).toBeUndefined()
  expect((await spawn($, 'general-purpose', { workflow: { runId: 'w', agentIndex: 1 } })).deny).toBeUndefined()
  expect(started.length).toBe(8)
})

test('typeDenied reads exact names, prefix stars and untyped', () => {
  const d = ['untyped', 'general-purpose', 'claude', 'worker-*']
  expect(typeDenied('', d)).toBe(true)
  expect(typeDenied('worker-red', d)).toBe(true)
  expect(typeDenied('claude-code-guide', d)).toBe(false)
  expect(typeDenied('fix', d)).toBe(false)
})

// No PostToolUse message after a Write. ----------------------------------------------

test('no PostToolUse message after a Write, Edit or MultiEdit of any checked brain file', async ($, on) => {
  engine(on)
  on('classic.PostToolUse', () => ({ additionalContext: ['from beneath'] }))
  for (const [tool_name, file_path, tool_input] of [
    ['Write', `${BRAIN}/decisions/2026-11-29-x.md`, { content: 'no sections' }],
    ['Write', `${BRAIN}/knowledge/product/a.md`, { content: 'see src/a/b.ts:12' }],
    ['Edit', `${BRAIN}/INDEX.md`, { old_string: 'a', new_string: 'x'.repeat(20000) }],
    ['Write', `${BRAIN}/skills/demo/SKILL.md`, { content: '# Demo' }],
    ['MultiEdit', `${BRAIN}/notes/2026-11-29.md`, { edits: [{ old_string: 'a', new_string: 'b' }] }],
  ] as const) {
    const r = await $.classic.PostToolUse({ tool_name, tool_input: { file_path, ...tool_input }, tool_response: {}, tool_use_id: 't1' } as never)
    expect([tool_name, file_path, r.additionalContext]).toEqual([tool_name, file_path, ['from beneath']])
  }
})

// The fire log: one line per check that answered. -------------------------------------------

test('a deny logs one fire line to ~/.claude/mod-fires/<month>.jsonl', async ($, on) => {
  const files: Record<string, string> = {}
  const key = (p: unknown) => String(p).replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('session.info', () => ({ value: { platform: 'darwin', isHosted: false } as never }))
  on('clock.now', () => ({ value: Date.UTC(2026, 10, 29, 10, 0, 0) }))
  on('fs.exists', (_, e) => ({ value: key(e.path) in files }))
  on('fs.read', (_, e) => (key(e.path) in files ? { value: files[key(e.path)]! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => ((files[key(e.path)] = e.text), { value: undefined }))
  on('tool.call', () => ({ result: { ok: true } }))
  const r = await $.tool.call(bash('git stash'))
  expect(r.isError).toBe(true)
  const lines = (files[`${HOME}/.claude/mod-fires/2026-11.jsonl`] ?? '').trim().split('\n').filter(Boolean).map(l => JSON.parse(l))
  expect(lines).toHaveLength(1)
  expect(lines[0]).toMatchObject({ mod: 'gate', check: 'git-discard', answer: 'block', rule: 'rules/general/agents § Shared repos' })
})

// No config: the gate is off and says so once. ---------------------------------------------

plain('no brain.config.json: the gate passes every call', async ($, on) => {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: OTHER }))
  on('session.info', () => ({ value: { platform: 'windows', isHosted: false } as never }))
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ deny: 'ENOENT' }))
  const toasts: string[] = []
  on('ui.toast', (_, e) => (toasts.push(e.text), { value: undefined }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  for (const call of [bash('git stash'), { tool: 'mcp__claude_ai_Slack__slack_send_message', channel_id: 'C', message: 'x' }]) {
    const r = await $.tool.call(call as never)
    expect(r.isError).toBeUndefined()
  }
  expect(ran).toBe(2)
  expect(toasts.length).toBeLessThanOrEqual(1)
})

test('gitDiscard reads short-flag clusters, and -S takes no next word', () => {
  for (const m of [['-qm', 'x'], ['-sm', 'x'], ['-S', '-m', 'save'], ['--gpg-sign', '-m', 'save'], ['-mupdate'], ['-SKEY', '-m', 'x']]) expect(gitDiscard('commit', m)).toBe('git commit with no paths')
  for (const m of [['-mupdate', '--', 'a.md'], ['-S', 'notes.md', '-m', 'x'], ['-qm', 'x', 'a.md'], ['-Ftmp/all.txt', 'a.md'], ['-uall', '-m', 'x', 'a.md']]) expect(gitDiscard('commit', m)).toBeUndefined()
  expect(gitDiscard('commit', ['-qam', 'x'])).toBe('git commit -qam')
})

const WRAPPED = ["# it's stale\ngit reset --hard HEAD~1", 'timeout 60 git reset --hard HEAD~1', 'sudo -u me git stash', 'out="$(git stash)"; echo "$out"', '(cd /tmp && ls); git stash', 'cd /tmp | true; git add -A', 'cmd //c "git stash"']
for (const command of WRAPPED)
  test(`git-discard: ${JSON.stringify(command)} in the brain is denied`, async ($, on) => {
    await deniedWith($, engine(on), bash(command), 'gate [git-discard]')
  })
