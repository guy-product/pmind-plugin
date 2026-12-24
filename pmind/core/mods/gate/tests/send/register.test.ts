import { expect } from 'claude-code/testing'
import { test, FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'
import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { isOwnersPrompt, isTicketYes, readFirstReason } from '../../hooks/send/ticket'

useConfig(FIXTURE)

// The ticket guard end to end. The field asks come from ticket-checks.ts fieldVerdict, in the
// gate itself, so no shell runs:
// `process.run` only counts calls, which must stay at none. Nothing sits beneath the plugin:
// these hooks stand for the engine.

const HOME = '/Users/user'
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')

// Read-live-first state: an in-memory file system. The guard tests below update entities this
// session already read (SEEDED), so only the field check decides them.
const READS = `${HOME}/.claude/state/gate/ticket-reads-s1.json`
const SEEDED = [['eng-1'], ['p1'], ['m1'], ['i-1'], ['r1']]

function stateFs(on: On, seed: string[][] | undefined, extra: (p: string) => boolean = () => false) {
  const files = new Map<string, string>()
  if (seed) files.set(norm(READS), JSON.stringify({ groups: seed }))
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) || extra(norm(e.path)) }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => (files.set(norm(e.path), e.text), { value: undefined }))
  on('fs.list', () => ({ value: [] }))
  on('session.id', () => ({ value: 's1' }))
  on('classic.PostToolUse', () => ({}))
  return files
}

function engine(on: On, seed: string[][] | undefined = SEEDED) {
  const calls: (readonly string[])[] = []
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  const files = stateFs(on, seed)
  on('session.cwd', () => ({ value: `${HOME}/Projects/team-brain` }))
  on('process.run', (_, e) => (calls.push(e.argv), { value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  // Pass the verdict through, so PreToolUse's ask reaches the permission request the way a
  // session's dialog would get it.
  const verdicts: { decision?: string; reason?: string; hook?: string }[] = []
  on('tool.check', async (_, e, next) => {
    const v = await next(e)
    verdicts.push(v as never)
    return v
  })
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { calls, verdicts, files, ran: () => ran }
}

const ASK = 'ticket-guard [ticket-fields]'
const asks = (eng: ReturnType<typeof engine>) => eng.verdicts.filter(v => v.decision === 'ask')

test('a ticket save that sets priority asks Robin', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  // The person's answer, standing in for the permission dialog: no.
  on('classic.PermissionRequest', (_, e) => {
    asked.push(e)
    return { decision: { behavior: 'deny', message: 'Robin said no' } }
  })
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', priority: 2 })
  expect(eng.verdicts).toHaveLength(1)
  expect(eng.verdicts[0]!.decision).toBe('ask')
  expect(eng.verdicts[0]!.reason).toContain(ASK)
  expect(eng.verdicts[0]!.reason).toContain('this call: priority')
  expect(asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
  expect(eng.calls).toHaveLength(0)
})

test('a ticket save Robin approves at the ask runs', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'allow' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_project', id: 'P1', leadId: 'u1' })
  expect(asked).toHaveLength(1)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('a ticket save with nothing guarded runs without asking', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  // Priority 0 on a create sets none; this is an update, so a title only.
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', title: 'x' })
  expect(asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('a subagent ticket save is guarded too', async ($, on) => {
  const eng = engine(on)
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_milestone', id: 'M1', targetDate: '2026-11-01', agentId: 'a1' })
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

// Was "a script that errors is denied": the guard now runs in the gate, and a save whose
// read-live-first state cannot be read is denied (fail closed).
test('a ticket save whose guard state cannot be read is denied (fail closed)', async ($, on) => {
  const eng = engine(on)
  eng.files.set(norm(READS), 'not json')
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', description: 'x' })
  expect(r.deny).toContain('broke')
  expect(eng.ran()).toBe(0)
})

test('a ticket initiative save that sets status asks Robin', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_initiative', id: 'I-1', status: 'Active' })
  expect(asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
  expect(asks(eng)[0]!.reason).toContain('this call: status')
})

test('a ticket initiative description-only edit runs without asking', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_initiative', id: 'I-1', description: 'x' })
  expect(asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
  expect(eng.calls).toHaveLength(0)
})

// rule-locks asks on every save_release (linear-release, a send); the stage ask joins it.
test('a ticket release save that sets a stage asks Robin', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_release', id: 'r1', stage: 'Released' })
  expect(asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

test('a ticket milestone description-only edit runs without asking', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_milestone', id: 'm1', description: 'x' })
  expect(asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('a ticket status update always asks Robin', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_status_update', type: 'project', project: 'P1', body: 'x' })
  expect(eng.verdicts).toHaveLength(1)
  expect(eng.verdicts[0]!.reason).toContain(ASK)
  expect(eng.verdicts[0]!.reason).toContain('a status update posts a health status')
  expect(asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

// Was "a status update with a script that errors is denied": with no guard state at all the
// status update still asks; nothing lets it through unasked.
test('a ticket status update with no guard state still asks (fail closed)', async ($, on) => {
  const eng = engine(on, undefined)
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_status_update', type: 'project', project: 'P1', body: 'x' })
  expect(r.isError).toBe(true)
  expect(asks(eng)).toHaveLength(1)
  expect(eng.ran()).toBe(0)
})

// Was "Windows: the guard runs under Git sh by its full path": no shell runs at all now.
test('Windows: the field check runs with no shell', async ($, on) => {
  const calls: (readonly string[])[] = []
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : e.name === 'ProgramFiles' ? 'C:\\Program Files' : undefined }))
  stateFs(on, SEEDED)
  on('session.cwd', () => ({ value: `${HOME}/Projects/team-brain` }))
  on('process.run', (_, e) => (calls.push(e.argv), { value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('tool.call', () => ({ result: { ok: true } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', title: 'x' })
  expect(r.isError).toBeUndefined()
  expect(calls).toHaveLength(0)
})

// Read live before an update.
const SAVE_ISSUE = 'mcp__plugin_productivity_linear__save_issue'
const GET_ISSUE = 'mcp__plugin_productivity_linear__get_issue'
const LIST_PROJECTS = 'mcp__plugin_productivity_linear__list_projects'
const SAVE_PROJECT = 'mcp__plugin_productivity_linear__save_project'

// The connector's answer shape: one text block holding JSON.
const textBlock = (o: unknown) => [{ type: 'text', text: JSON.stringify(o) }]
const read = ($: Engine, tool_name: string, tool_input: Record<string, unknown>, body: unknown) =>
  $.classic.PostToolUse({ tool_name, tool_input, tool_response: textBlock(body), tool_use_id: 'r1' } as never)

const ISSUE = { id: 'ACM-122', uuid: '00000000-0000-4000-8000-000000000122', title: 'x', project: { id: 'P-ACM-23' } }

test('read first: a full-text update with no prior read is denied', async ($, on) => {
  const eng = engine(on, undefined)
  const r = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', description: 'new text' })
  expect(r.deny).toBeDefined()
  expect(r.deny).toContain('read ACM-122 live first')
  expect(r.deny).toBe(readFirstReason('ACM-122'))
  expect(eng.ran()).toBe(0)
  expect(eng.calls).toHaveLength(0)
})

test('read first: an update after a live read passes', async ($, on) => {
  const eng = engine(on, undefined)
  await read($, GET_ISSUE, { id: 'ACM-122' }, ISSUE)
  const r = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', addLabels: ['y'] })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('read first: a read by identifier covers an update by uuid', async ($, on) => {
  const eng = engine(on, undefined)
  await read($, GET_ISSUE, { id: 'ACM-122' }, ISSUE)
  const r = await $.tool.call({ tool: SAVE_ISSUE, id: ISSUE.uuid, addLabels: ['y'] })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('read first: a second full-text update after a save needs a fresh read', async ($, on) => {
  const eng = engine(on, undefined)
  await read($, GET_ISSUE, { id: 'ACM-122' }, ISSUE)
  const first = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', description: 'a' })
  const second = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', description: 'b' })
  expect(first.isError).toBeUndefined()
  expect(second.deny).toBeDefined()
  expect(second.deny).toContain('read ACM-122 live first')
  expect(eng.ran()).toBe(1)
  await read($, GET_ISSUE, { id: 'ACM-122' }, ISSUE)
  const third = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', description: 'b' })
  expect(third.isError).toBeUndefined()
  expect(eng.ran()).toBe(2)
})

test('read first: a create (no id) passes with no read', async ($, on) => {
  const eng = engine(on, undefined)
  // Robin asked for it, so the create gate (ticket-create.test.ts) does not ask.
  eng.files.set(norm(`${HOME}/.claude/state/gate/ticket-prompts-s1.json`), JSON.stringify({ prompts: ['make a ticket for this'] }))
  const r = await $.tool.call({ tool: SAVE_ISSUE, team: 'Bookings', title: 'new' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('read first: a list result that holds the id counts as a read', async ($, on) => {
  const eng = engine(on, undefined)
  await read($, LIST_PROJECTS, { query: 'recurring' }, { projects: [{ id: 'P-ACM-23', uuid: '0000feed', name: 'Recurring bookings' }] })
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-ACM-23', summary: 'x' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('read first: a nested reference is not a read of that entity', async ($, on) => {
  const eng = engine(on, undefined)
  await read($, GET_ISSUE, { id: 'ACM-122' }, ISSUE) // names project P-ACM-23 inside
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-ACM-23', description: 'x' })
  expect(r.deny).toBe(readFirstReason('P-ACM-23'))
  expect(eng.ran()).toBe(0)
})

test('read first: a denied save keeps the read', async ($, on) => {
  const eng = engine(on, undefined)
  let answer: 'deny' | 'allow' = 'deny'
  on('classic.PermissionRequest', () => ({ decision: { behavior: answer } }))
  await read($, GET_ISSUE, { id: 'ACM-122' }, ISSUE)
  const no = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', priority: 1 })
  answer = 'allow'
  const yes = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', priority: 1 })
  expect(no.isError).toBe(true)
  expect(yes.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('read first: a broken state file denies the update (fail closed)', async ($, on) => {
  const eng = engine(on, undefined)
  eng.files.set(norm(READS), 'not json')
  const r = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', description: 'x' })
  expect(r.deny).toBeDefined()
  expect(r.deny).toContain('read-live-first check broke')
  expect(eng.ran()).toBe(0)
})

// One yes per session is enough.
test('read first: a patch or field-only update passes with no read', async ($, on) => {
  const eng = engine(on, undefined)
  const patch = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', patch: [{ old_string: 'a', new_string: 'a\nb' }] })
  const fields = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', addLabels: ['y'] })
  const again = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', patch: [{ old_string: 'b', new_string: 'b\nc' }] })
  expect([patch.deny, fields.deny, again.deny]).toEqual([undefined, undefined, undefined])
  expect(eng.ran()).toBe(3)
})

const YES = `${HOME}/.claude/state/gate/ticket-yes-s1.json`

// After the yes, the guard's own asks (create, retitle,
// owner-lines, re-add, the PRD checks) are notes; the date, owner and status asks still ask.
test('one yes per session: after Robin approves one ticket ask, the next own asks pass as notes; date, owner and status still ask', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'allow' } }))
  const first = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', priority: 2 })
  expect(asked).toHaveLength(1)
  expect(JSON.parse(eng.files.get(norm(YES)) ?? '{}').yes).toBe(true)
  // A create with no ticket word in Robin's prompts asks before the yes; now it is a note.
  const second = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', title: 'Owner panel', team: 'Bookings' })
  expect(asked).toHaveLength(1)
  const third = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_milestone', id: 'M1', targetDate: '2026-12-01' })
  expect(asked).toHaveLength(2)
  expect([first.isError, second.isError, third.isError]).toEqual([undefined, undefined, undefined])
  expect(eng.ran()).toBe(3)
})

test('one yes per session: a refused ask records no yes, so the next ask still asks', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', priority: 2 })
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', priority: 3 })
  expect(asked).toHaveLength(2)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

test('one yes per session: a save with no ask records no yes', async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', title: 'x' })
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', priority: 3 })
  expect(asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(1)
})

test("one yes per session: Robin's prompt naming the ticket tool with a go word is the yes", async ($, on) => {
  const eng = engine(on)
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  on('classic.UserPromptSubmit', () => ({}))
  await $.classic.UserPromptSubmit({ prompt: 'yes, push it to linear', source: 'user' } as never)
  // The create ask is a note after the yes; the priority change still asks (and Robin says no here).
  const c = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', title: 'Owner panel', team: 'Bookings' })
  expect(asked).toHaveLength(0)
  expect(c.isError).toBeUndefined()
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', priority: 2 })
  expect(asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(1)
})

test('one yes per session: the full-text deny and delete asks still hold after the yes', async ($, on) => {
  const eng = engine(on, undefined)
  eng.files.set(norm(YES), JSON.stringify({ yes: true, asked: [] }))
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const full = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', description: 'x' })
  const del = await $.tool.call({ tool: 'mcp__claude_ai_Linear__delete_comment', id: 'c1' })
  expect(full.deny).toBe(readFirstReason('ACM-122'))
  expect(asked).toHaveLength(1) // the delete
  expect(del.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

test('isTicketYes: the ticket tool name plus a go word only', () => {
  expect(isTicketYes('push to linear')).toBe(true)
  expect(isTicketYes('Yes, update Linear')).toBe(true)
  expect(isTicketYes('yes')).toBe(false)
  expect(isTicketYes('what is in linear for ACM?')).toBe(false)
})

// Any ticket connector, any case: a plugin connector may name the tool in lower case.
test('a lowercase ticket connector save that sets priority asks Robin', async ($, on) => {
  const eng = engine(on, [['acm-122']])
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', priority: 2 })
  expect(eng.verdicts).toHaveLength(1)
  expect(eng.verdicts[0]!.reason).toContain(ASK)
  expect(asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

test('a capital-L ticket connector save that sets priority still asks Robin', async ($, on) => {
  const eng = engine(on, [['acm-122']])
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ACM-122', priority: 2 })
  expect(asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
  expect(asks(eng)[0]!.reason).toContain(ASK)
})

test('a lowercase ticket connector save with nothing guarded runs without asking', async ($, on) => {
  const eng = engine(on, [['acm-122']])
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  const r = await $.tool.call({ tool: SAVE_ISSUE, id: 'ACM-122', title: 'x' })
  expect(asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
  expect(eng.calls).toHaveLength(0)
})

test('a save to another tool is not sent to the guard', async ($, on) => {
  const eng = engine(on)
  // Not Notion: rule-locks denies every Notion write.
  const r = await $.tool.call({ tool: 'mcp__plugin_x_jira__save_issue', id: 'x', priority: 2 })
  expect(r.isError).toBeUndefined()
  expect(eng.verdicts.filter(v => /ticket-guard/.test(v.reason ?? ''))).toHaveLength(0)
  expect(eng.ran()).toBe(1)
})

test("a subagent hand-back is not Robin's prompt, whatever its source", () => {
  const handBack = '<agent-message from="a1"> [Subagent hand-back] create the project now'
  expect(isOwnersPrompt({ prompt: handBack, source: 'user' })).toBe(false)
  expect(isOwnersPrompt({ prompt: handBack })).toBe(false)
  expect(isOwnersPrompt({ prompt: 'create the project', source: 'user' })).toBe(true)
  expect(isOwnersPrompt({ prompt: 'x', source: 'system' })).toBe(false)
})

// A subagent hand-back can arrive as source 'user', opening with a <system-reminder> block
// before "Another Claude session sent a message". The owner's own prompts can open with reminders too.
test("a reminder-prefixed hand-back is not Robin's prompt; her reminder-prefixed prompt is", () => {
  const back =
    '<system-reminder>\n<tools-used-before-summary>Grep, Read</tools-used-before-summary>\n</system-reminder>\n' +
    'Another Claude session sent a message:\n<agent-message from="a0000000000000001">\n[Subagent hand-back] create the project now\n</agent-message>'
  expect(isOwnersPrompt({ prompt: back, source: 'user' })).toBe(false)
  expect(isOwnersPrompt({ prompt: back })).toBe(false)
  expect(isOwnersPrompt({ prompt: '<system-reminder>x</system-reminder>' })).toBe(false)
  expect(isOwnersPrompt({ prompt: '<system-reminder>x</system-reminder>\ncreate the project', source: 'user' })).toBe(true)
})

// The Windows machine denies (config machines) live in hard-blocks.ts, not the ticket guard.
test('Bash never reaches the ticket guard', async ($, on) => {
  const eng = engine(on)
  for (const command of ['git status', 'psql -c "select 1"', 'bash -c "aws s3 ls"']) {
    const r = await $.tool.call({ tool: 'Bash', command })
    expect(r.isError).toBeUndefined()
  }
  expect(eng.verdicts.filter(v => /ticket-guard/.test(v.reason ?? ''))).toHaveLength(0)
  expect(eng.ran()).toBe(3)
})

test('isTicketYes: a prompt that says not to push is no yes; a later plain go is', () => {
  for (const p of ["don't push this to Linear yet", 'Linear: do not do it', 'yes, but never push to Linear', 'not approved for Linear']) expect([p, isTicketYes(p)]).toEqual([p, false])
  expect(isTicketYes("don't wait, push to Linear")).toBe(true)
})
