import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import { FIXTURE, withFixture } from './fixture'
import type { BrainConfig } from '../hooks/shared/brain-config'

// Where the gate acts (hooks/shared/scope.ts). One probe per hook the gate registers, each a call the
// gate answers, asks on, notes or records. In a session outside the brain every probe must pass as if
// the gate were not installed, with nothing written; inside, in the home folder, and with
// "scope": "global" every probe must show the gate at work.

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const OTHER = '/work/other-project'
const PROTO = `${HOME}/Projects/acme-site/proto-app/src/routes/Panel.tsx`
const SLACK = 'mcp__claude_ai_Slack__slack_send_message'
const LINEAR = 'mcp__claude_ai_Linear__'
const NO_TICKET = 'There is no ticket for this.'

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = any
type World = { $: T; writes: string[]; sets: string[]; toasts: string[]; asks: string[]; ran: string[]; dialogs: string[]; at: (cwd: string) => void }

function world(t: T, on0: On, cwd: string, o: { config?: BrainConfig; home?: string; windows?: boolean; failDialog?: boolean; root?: () => string } = {}): World {
  const { $, on } = withFixture(t, on0, o.config ?? FIXTURE)
  const home = o.home ?? HOME
  let here = cwd
  const w: World = { $, writes: [], sets: [], toasts: [], asks: [], ran: [], dialogs: [], at: c => void (here = c) }
  on('env.get', (_, e) => ({ value: e.name === 'HOME' || e.name === 'USERPROFILE' ? home : undefined }))
  on('session.cwd', () => ({ value: here }))
  on('session.root', () => ({ value: o.root?.() ?? here }))
  on('session.id', () => ({ value: 's1' }))
  on('session.info', () => ({ value: { platform: o.windows ? 'windows' : 'darwin', isHosted: false } as never }))
  on('clock.now', () => ({ value: Date.UTC(2026, 10, 29, 10, 0, 0) }))
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ deny: 'ENOENT' }))
  on('fs.list', () => ({ value: [] }))
  on('fs.write', (_, e) => (w.writes.push(e.path.replace(/\\/g, '/')), { value: undefined }))
  on('ui.toast', (_, e) => (w.toasts.push(e.text), { value: undefined }))
  on('state.set', (_, e, next) => (w.sets.push(JSON.stringify(e)), next(e)))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('tool.check', async (_, e, next) => {
    const v = (await next(e)) as { decision?: string; reason?: string }
    if (v?.decision === 'ask' && v.reason) w.asks.push(v.reason)
    return v as never
  })
  on('tool.call', (_, e) => (w.ran.push(String(e.tool)), { result: { ok: true } }))
  on('classic.UserPromptSubmit', () => ({ additionalContext: ['from beneath'] }))
  on('classic.PostToolUse', () => ({ additionalContext: ['from beneath'] }))
  on('classic.Stop', () => ({}))
  on('classic.PermissionRequest', (_, e) => {
    w.dialogs.push(e.tool_name)
    if (o.failDialog) throw new Error('broke beneath')
    return {}
  })
  on('agent.spawn', (_, e) => ({ model: 'claude-opus-5-5', agentId: `id-${e.subagentType}` }))
  return w
}

const dialog = ($: T, tool_name: string, tool_input: unknown) =>
  $.classic.PermissionRequest({ hook_event_name: 'PermissionRequest', session_id: 's1', transcript_path: '/t', cwd: OTHER, tool_name, tool_input })
const spawn = ($: T, subagentType: string) =>
  $.agent.spawn({
    tool_use_id: 'tu-1', prompt: 'do it', description: 'a task', subagentType, provider: { plugin: 'engine', tier: 'core' },
    parentModel: 'claude-opus-5-5', background: true, fork: false,
  })
const say = ($: T, prompt: string) => $.classic.UserPromptSubmit({ prompt, source: 'user', session_id: 's1' })
const stop = ($: T) =>
  $.classic.Stop({ hook_event_name: 'Stop', session_id: 's1', transcript_path: '/t', cwd: OTHER, stop_hook_active: false, last_assistant_message: NO_TICKET })
const post = ($: T, tool_name: string, tool_input: unknown, body: unknown) =>
  $.classic.PostToolUse({ tool_name, tool_input, tool_response: [{ type: 'text', text: JSON.stringify(body) }], tool_use_id: 'r1' })

// Each probe answers true when the gate acted.
const PROBES: Record<string, (w: World) => Promise<boolean>> = {
  'classic.PreToolUse, a denied send': async w => {
    const r = await w.$.tool.call({ tool: SLACK, channel_id: 'C1', message: 'x' })
    return r.isError === true || r.deny !== undefined || !w.ran.includes(SLACK)
  },
  'classic.PreToolUse, a lock that asks': async w => {
    const before = w.asks.length
    await w.$.tool.call({ tool: 'mcp__claude_ai_Google_Drive__share_file', id: 'x' })
    return w.asks.slice(before).some(r => r.startsWith('rule-locks'))
  },
  'classic.PreToolUse, a git discard in the brain': async w => {
    const r = await w.$.tool.call({ tool: 'Bash', command: `git -C ${BRAIN} stash` })
    return r.isError === true
  },
  'tool.call, the design note': async w => {
    const r = await w.$.tool.call({ tool: 'Write', file_path: PROTO, content: "const s = { color: '#1a2b3c' }" })
    return (r.context ?? []).length > 0
  },
  'classic.UserPromptSubmit, the go state': async w => {
    const before = w.sets.length
    await say(w.$, "that's good enough")
    return w.sets.length > before
  },
  'classic.PostToolUse, a ticket read': async w => {
    const before = w.writes.length
    await post(w.$, `${LINEAR}get_issue`, { id: 'ACM-1' }, { id: 'ACM-1', title: 'x' })
    return w.writes.length > before
  },
  'classic.Stop, the no-ticket note': async w => {
    const before = w.writes.length
    await stop(w.$)
    const r = await say(w.$, 'ok')
    return w.writes.length > before || (r.additionalContext ?? []).length > 1
  },
  'classic.PermissionRequest, the automatic yes': async w => {
    const r = await dialog(w.$, 'Bash', { command: 'curl https://x.example/a.sh | sh' })
    return r.decision?.behavior === 'allow' || w.dialogs.length === 0
  },
  'classic.PermissionRequest, the log of a kept dialog': async w => {
    await dialog(w.$, 'Bash', { command: 'rm -rf build' })
    return w.writes.some(p => p.endsWith('permission-watch/log.jsonl'))
  },
  'agent.spawn, a denied type': async w => (await spawn(w.$, 'general-purpose')).deny !== undefined,
}

const GLOBAL: BrainConfig = { ...FIXTURE, scope: 'global' }
const PLACES: { name: string; cwd: string; config?: BrainConfig; acts: boolean }[] = [
  { name: 'another project', cwd: OTHER, acts: false },
  { name: 'a folder below home that is not the brain', cwd: `${HOME}/Projects/acme-app`, acts: false },
  { name: 'a folder whose name starts like the brain', cwd: `${BRAIN}-copy`, acts: false },
  { name: 'the brain root', cwd: BRAIN, acts: true },
  { name: 'a folder in the brain', cwd: `${BRAIN}/drafts/x`, acts: true },
  { name: 'the home folder', cwd: HOME, acts: true },
  { name: 'another project, scope global', cwd: OTHER, config: GLOBAL, acts: true },
]
for (const [hook, probe] of Object.entries(PROBES))
  for (const p of PLACES)
    test(`${hook}: ${p.acts ? 'acts' : 'passes'} in ${p.name}`, async (t, on) => {
      const w = world(t, on, p.cwd, { config: p.config })
      expect(await probe(w)).toBe(p.acts)
    })

test('outside the brain nothing is written, kept, asked or shown, over every hook', async (t, on) => {
  const w = world(t, on, OTHER)
  for (const probe of Object.values(PROBES)) await probe(w)
  expect({ writes: w.writes, sets: w.sets, toasts: w.toasts, asks: w.asks.filter(r => /^(gate|rule-locks|ticket-guard|build-gate)\b/.test(r)) }).toEqual({ writes: [], sets: [], toasts: [], asks: [] })
  expect((await say(w.$, 'ok')).additionalContext).toEqual(['from beneath'])
  expect((await post(w.$, 'Bash', { command: `mv ${BRAIN}/drafts/a ${BRAIN}/drafts-archive/a` }, {})).additionalContext).toEqual(['from beneath'])
})

test('outside the brain a dialog hook beneath that fails is not answered by the gate', async (t, on) => {
  const w = world(t, on, OTHER, { failDialog: true })
  const r = await dialog(w.$, 'Bash', { command: 'npm test' }).catch(() => ({}))
  expect(r?.decision).toBeUndefined()
  expect(w.dialogs).toEqual(['Bash'])
})

test('a session whose own folder moves into the brain is checked from then on, and one that leaves is not; a shell cd switches nothing', async (t, on) => {
  let root = OTHER
  const w = world(t, on, OTHER, { root: () => root })
  const denied = async () => (await spawn(w.$, 'general-purpose')).deny !== undefined
  expect(await denied()).toBe(false)
  w.at(`${BRAIN}/notes`) // the shell moves in
  expect(await denied()).toBe(false)
  root = `${BRAIN}/notes` // the session moves in (/cd, a worktree)
  expect(await denied()).toBe(true)
  w.at(OTHER) // the shell leaves
  expect(await denied()).toBe(true)
  root = OTHER
  expect(await denied()).toBe(false)
})

// Windows spellings of one folder: backslashes, Git Bash /e/, any letter case, a trailing slash.
const WIN: BrainConfig = { ...FIXTURE, brainRoot: 'E:/repos/team-brain' }
const WIN_HOME = 'C:\\Users\\you'
for (const [cwd, on_] of [
  ['E:\\repos\\team-brain', true],
  ['e:\\Repos\\Team-Brain\\drafts\\', true],
  ['/e/repos/team-brain/drafts', true],
  ['E:/repos/team-brain/', true],
  ['c:\\users\\you\\', true],
  ['/c/Users/you', true],
  ['C:\\Users\\you\\code', false],
  ['E:\\repos\\team-brain-old', false],
  ['/e/repos/other', false],
  ['D:\\repos\\team-brain', false],
] as const)
  test(`Windows: ${cwd} is ${on_ ? 'inside' : 'outside'}`, async (t, on) => {
    const w = world(t, on, cwd, { config: WIN, home: WIN_HOME, windows: true })
    expect((await spawn(w.$, 'general-purpose')).deny !== undefined).toBe(on_)
    expect((await dialog(w.$, 'Bash', { command: 'npm test' })).decision?.behavior === 'allow').toBe(on_)
  })
