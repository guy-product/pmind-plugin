import { expect } from 'claude-code/testing'
import { test } from './fixture'
import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { STAYS, callOf, gatePermissionRequestCatch, staysManual } from '../hooks/decide'
import { yesPromptSubmit } from '../hooks/yes'
import { testAccountRows } from '../hooks/data'
import { FIXTURE } from './fixture'
import { useConfig } from '../hooks/data'

useConfig(FIXTURE)

// The one permission decider. The hooks registered here sit
// beneath the plugin: the PermissionRequest one stands for the dialog Robin sees, and counts it.

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const YES = `${HOME}/.claude/state/gate/ticket-yes-s1.json`
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')

function engine(on: On) {
  const files = new Map<string, string>([[norm(`${BRAIN}/scripts/guard-hook.sh`), '']])
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('session.id', () => ({ value: 's1' }))
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => (files.set(norm(e.path), e.text), { value: undefined }))
  on('fs.list', () => ({ value: [] }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('classic.PostToolUse', () => ({}))
  on('classic.UserPromptSubmit', () => ({}))
  // Pass the verdict through, so a PreToolUse ask reaches the permission request as in a session.
  on('tool.check', async (_, e, next) => next(e))
  let dialogs = 0
  on('classic.PermissionRequest', () => (dialogs++, { decision: { behavior: 'deny', message: 'Robin said no' } }))
  on('tool.call', () => ({ result: { ok: true } }))
  return { files, dialogs: () => dialogs }
}

// A dialog for this call, as a session raises one; what the plugin answers.
const dialog = ($: Engine, call: Record<string, unknown>) => {
  const { tool, ...tool_input } = call
  return $.classic.PermissionRequest({ hook_event_name: 'PermissionRequest', session_id: 's1', transcript_path: '/t', cwd: BRAIN, tool_name: tool, tool_input } as never) as Promise<{ decision?: { behavior: string } }>
}

test('a dialog the gate did not ask for is allowed at once', async ($, on) => {
  const eng = engine(on)
  for (const call of [
    { tool: 'Bash', command: 'npm test' },
    { tool: 'Write', file_path: `${BRAIN}/drafts/x.md`, content: 'x' },
    { tool: 'WebFetch', url: 'https://example.com' },
    { tool: 'mcp__claude_ai_Google_Drive__search_files', query: 'x' },
  ]) {
    const r = await dialog($, call)
    expect(r.decision?.behavior).toBe('allow')
  }
  expect(eng.dialogs()).toBe(0)
})

test('a call the gate asked on keeps its dialog for Robin', async ($, on) => {
  const eng = engine(on)
  const call = { tool: 'mcp__claude_ai_Linear__save_comment', issueId: 'ENG-1', body: 'x' }
  const ran = await $.tool.call(call)
  expect(ran.isError).toBe(true) // asked; the stand-in Robin said no
  expect(eng.dialogs()).toBe(1)
  const r = await dialog($, call)
  expect(r.decision?.behavior).toBe('deny') // Robin's answer, not the decider's
  expect(eng.dialogs()).toBe(2)
})

test('the three former asks are warnings: their calls raise no dialog', async ($, on) => {
  const eng = engine(on)
  // open with no open word (open-guards), and a build after good enough (build-gate).
  await $.classic.UserPromptSubmit({ prompt: 'thats good enough', source: 'user' } as never)
  const open = await $.tool.call({ tool: 'Bash', command: 'open dist/index.html' })
  const build = await $.tool.call({ tool: 'Write', file_path: `${HOME}/Projects/acme-site/proto-app/a.tsx`, content: 'x' })
  expect([open.isError, build.isError]).toEqual([undefined, undefined])
  expect(eng.dialogs()).toBe(0)
})

test("Robin's own manual list stays: Slack, questions, deletes, Acme pushes, history drops anywhere", async ($, on) => {
  const eng = engine(on)
  for (const call of [
    { tool: 'mcp__claude_ai_Slack__slack_read_channel', channel_id: 'C1' },
    { tool: 'AskUserQuestion', questions: [] },
    { tool: 'ExitPlanMode', plan: 'x' },
    { tool: 'mcp__claude_ai_Figma__delete_node', id: 'n' },
    { tool: 'Bash', command: 'rm notes.txt' },
    { tool: 'Bash', command: 'cd ~/Projects/acme-app && git push origin main' },
    { tool: 'Bash', command: 'git -C ~/Projects/other stash' },
    { tool: 'Bash', command: 'git reset --hard HEAD~1' },
    { tool: 'ArtifactData', action: 'set', url: 'u' },
    { tool: 'mcp__claude_ai_Granola__update_meeting_title', id: 'm' },
  ]) {
    const r = await dialog($, call)
    expect([call.tool, r.decision?.behavior]).toEqual([call.tool, 'deny'])
  }
  expect(eng.dialogs()).toBe(10)
})

test('a delete by its path, .exe name, backslash, quotes or module prefix stays manual', async ($, on) => {
  engine(on)
  const answers = async (tool: string, commands: string[]) => {
    const out: unknown[] = []
    for (const command of commands) out.push([command, (await dialog($, { tool, command })).decision?.behavior])
    return out
  }
  const bash = [
    '/bin/rm notes.txt', '/usr/bin/rm -rf x', String.raw`\rm x`, 'rm.exe x', '"/usr/bin/rm" x', `'C:\\Git\\usr\\bin\\rm.exe' x`, '"rm" x',
    '/usr/bin/rmdir x', '/usr/bin/unlink x', '/usr/bin/find . -delete', 'sudo /bin/rm x', 'ls | xargs /bin/rm', 'bash -c "/bin/rm x"', 'find . -exec /bin/rm {} +', 'echo "$(/bin/rm x)"',
    'shred -u x', '/usr/bin/shred -u x', 'srm x', '/usr/bin/srm.exe x', 'trash x', '/opt/bin/trash x', "bash <<'EOF'\n/bin/rm x\nEOF", 'sh <<< "/bin/rm x"',
  ]
  const ps = [String.raw`Microsoft.PowerShell.Management\Remove-Item x`, String.raw`& 'C:\Git\usr\bin\rm.exe' x`, 'rm.exe x', '& "rm" x']
  expect(await answers('Bash', bash)).toEqual(bash.map(c => [c, 'deny']))
  expect(await answers('PowerShell', ps)).toEqual(ps.map(c => [c, 'deny']))
  const free = ['ls /bin/rm', 'echo "/usr/bin/rm"', 'cat docs/rm.exe.md', '/usr/bin/find . -name x', "cat <<'EOF'\n/bin/rm x\nEOF", 'ls trash', 'echo shred srm', "bash x.sh <<'EOF'\n/bin/rm x\nEOF"]
  expect(await answers('Bash', free)).toEqual(free.map(c => [c, 'allow']))
})

test('near miss: a push outside Acme, a soft reset, a stash list and a meeting-notes read are allowed', async ($, on) => {
  const eng = engine(on)
  for (const call of [
    { tool: 'Bash', command: 'git push origin main' },
    { tool: 'Bash', command: 'git reset --soft HEAD~1' },
    { tool: 'Bash', command: 'git stash list' },
    { tool: 'mcp__claude_ai_Granola__get_meetings', meeting_ids: [] },
  ]) {
    const r = await dialog($, call)
    expect(r.decision?.behavior).toBe('allow')
  }
  expect(eng.dialogs()).toBe(0)
})

test('a ticket write: kept for Robin until the ticket guard holds the session yes, then allowed', async ($, on) => {
  const eng = engine(on)
  const call = { tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', title: 'x' }
  expect((await dialog($, call)).decision?.behavior).toBe('deny')
  eng.files.set(norm(YES), JSON.stringify({ yes: true, asked: [] }))
  expect((await dialog($, call)).decision?.behavior).toBe('allow')
  expect(eng.dialogs()).toBe(1)
})

test('a ticket write: a dialog kept for Robin that she approves is the session yes', async ($, on) => {
  const eng = engine(on)
  const call = { tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', title: 'x' }
  await dialog($, call)
  expect(JSON.parse(eng.files.get(norm(YES)) ?? '{}').asked?.length).toBe(1)
})

test('a failed decider decides nothing: the dialog stays (fail closed)', () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  expect(gatePermissionRequestCatch({} as any, {} as any, (() => ({ decision: { behavior: 'allow' } })) as any)).toEqual({})
})

test('callOf: tool plus input, whatever the input holds', () => {
  expect(callOf({ tool_name: 'Bash', tool_input: { command: 'ls' } })).toEqual({ tool: 'Bash', command: 'ls' })
  expect(callOf({ tool_name: 'X', tool_input: 'nope' })).toEqual({ tool: 'X' })
  expect(STAYS.git.some(r => r.test('git checkout main'))).toBe(true)
})

// data.ts: every test account in the config matches by name and by its full customer_id.
test('every test account matches its name and its full customer_id', () => {
  expect(testAccountRows()).toHaveLength(7)
  for (const t of testAccountRows()) {
    expect(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(t.id)).toBe(true)
    expect(t.match.test(`row for ${t.name}`)).toBe(true)
    expect(t.match.test(`customer_id = '${t.id}'`)).toBe(true)
  }
})

test('the decider keeps deletes at the end of a pipe and by alias, and a commit that stages all', async ($, on) => {
  engine(on)
  for (const command of ['find . -name "*.log" | xargs rm', 'Get-ChildItem *.log | Remove-Item', 'ri x.txt', 'erase x.txt', 'git commit -qam x'])
    expect([command, (await dialog($, { tool: 'Bash', command })).decision?.behavior]).toEqual([command, 'deny'])
  for (const command of ['git commit -mupdate -- a.md', 'docker run --rm x', 'npm run format']) expect([command, (await dialog($, { tool: 'Bash', command })).decision?.behavior]).toEqual([command, 'allow'])
})

test('the decider: a ticket read raises no dialog; a plugin connector ticket write is kept', async ($, on) => {
  engine(on)
  expect((await dialog($, { tool: 'mcp__claude_ai_Linear__get_issue', id: 'ENG-1' })).decision?.behavior).toBe('allow')
  for (const s of ['plugin_linear_linear', 'linear-server']) expect([s, (await dialog($, { tool: `mcp__${s}__save_issue`, id: 'ENG-1' })).decision?.behavior]).toEqual([s, 'deny'])
})

test('the decider keeps a push from a code repo configured with ~/', async () => {
  try {
    useConfig({ ...FIXTURE, repos: { pushLocked: ['~/code/acme-web'] }, gate: {} })
    const $ = { env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) }, session: { cwd: async () => HOME }, fs: {} }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const push = (cwd: string) => staysManual($ as any, { tool: 'Bash', command: 'git push origin main' }, cwd)
    expect(await push(`${HOME}/code/acme-web`)).toBe(true)
    expect(await push(`${HOME}/code/other`)).toBe(false)
  } finally {
    useConfig(FIXTURE)
  }
})

test('the Sheets yes: only the owner\'s own prompt, and not one that holds back', async () => {
  const set: unknown[] = []
  const $ = { state: { get: async () => ({ value: undefined }), set: async (_k: unknown, v: unknown) => void set.push(v) } }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const say = async (prompt: string) => { set.length = 0; await yesPromptSubmit($ as any, { prompt, source: 'user' } as any, (async () => ({})) as any); return set.length }
  expect(await say('yes, update the sheet')).toBe(1)
  expect(await say('<task-notification>done. yes, update the sheet next</task-notification>')).toBe(0)
  expect(await say("don't push anything to the sheet yet")).toBe(0)
})

test("a yes held for a write that never ran ends with the owner's next prompt", async () => {
  const set: { claimed?: unknown[] }[] = []
  const held = { session: [], next: [], claimed: [{ family: 'sheets', key: 'k' }], approved: [] }
  const $ = { state: { get: async () => ({ value: held }), set: async (_k: unknown, v: never) => void set.push(v) } }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  await yesPromptSubmit($ as any, { prompt: 'stop, do not write anything', source: 'user' } as any, (async () => ({})) as any)
  expect(set.at(-1)?.claimed).toEqual([])
})
