import { expect } from 'claude-code/testing'
import { test, FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'
import { PRD_TEMPLATE } from '../send-fixture'
import { templateOf, templateSections } from '../../hooks/send/prd-check'

useConfig(FIXTURE)
const TPL = () => templateOf(templateSections(PRD_TEMPLATE))

import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { BAD_TITLE, changedLines, createVerdict, normLine } from '../../hooks/send/ticket-checks'
import { sha256Hex } from '../../hooks/shared/checks'


// Ticket create checks: create gate, the owner's lines, no date clear.
// No shell runs; process.run answers it has nothing to say.

const HOME = '/Users/user'
const SCRIPT = `${HOME}/Projects/team-brain/scripts/guard-hook.sh`
const STATE = `${HOME}/.claude/state/gate`
const RECEIPTS = `${HOME}/.claude/deslop-receipts`
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')

const SAVE_ISSUE = 'mcp__claude_ai_Linear__save_issue'
const SAVE_PROJECT = 'mcp__plugin_productivity_linear__save_project'
const GET_PROJECT = 'mcp__plugin_productivity_linear__get_project'

function engine(on: On, opts: { answer?: 'allow' | 'deny'; seed?: string[][] } = {}) {
  const files = new Map<string, string>()
  files.set(norm(`${STATE}/ticket-reads-s1.json`), JSON.stringify({ groups: opts.seed ?? [['p-1'], ['eng-1']] }))
  const dirs = () => {
    const out = new Map<string, Set<string>>()
    for (const p of files.keys()) {
      const i = p.lastIndexOf('/')
      const d = p.slice(0, i)
      if (!out.has(d)) out.set(d, new Set())
      out.get(d)!.add(p.slice(i + 1))
    }
    return out
  }
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) || dirs().has(norm(e.path)) || norm(e.path) === norm(SCRIPT) }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => (files.set(norm(e.path), e.text), { value: undefined }))
  on('fs.list', (_, e) => ({ value: [...(dirs().get(norm(e.path)) ?? [])].map(name => ({ name, kind: 'file' as const, size: 1, mtimeMs: 0, isLink: false })) }))
  on('session.id', () => ({ value: 's1' }))
  on('session.cwd', () => ({ value: `${HOME}/Projects/team-brain` }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('classic.PostToolUse', () => ({}))
  on('classic.UserPromptSubmit', () => ({}))
  const asked: string[] = []
  on('tool.check', async (_, e, next) => {
    const v = (await next(e)) as { decision?: string; reason?: string }
    // prd-check also asks on these PRD saves (template, source check). Its asks are allowed and
    // not counted: these tests check the ticket guard's own.
    if (v?.decision === 'ask' && (v.reason ?? '').startsWith('prd-check [')) return { decision: 'allow' } as never
    if (v?.decision === 'ask') asked.push(v.reason ?? '')
    return v as never
  })
  on('classic.PermissionRequest', () => ({ decision: { behavior: opts.answer ?? 'deny' } }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { files, asked, ran: () => ran }
}

const say = ($: Engine, prompt: string, extra: Record<string, unknown> = {}) =>
  $.classic.UserPromptSubmit({ prompt, ...extra } as never)

// Create gate -----------------------------------------------------------------

test('a create with no ticket word from Robin asks; issue and project alike', async ($, on) => {
  const eng = engine(on)
  await say($, 'what is left on the ledger work?')
  const a = await $.tool.call({ tool: SAVE_ISSUE, team: 'Bookings', title: 'Review the owner notes' })
  const b = await $.tool.call({ tool: SAVE_PROJECT, name: 'Reminder rules', team: 'Bookings' })
  expect(a.isError).toBe(true)
  expect(b.isError).toBe(true)
  expect(eng.asked).toHaveLength(2)
  expect(eng.asked[0]).toContain('none of Robin\'s messages this session says ticket, issue or project')
  expect(eng.asked[1]).toContain('new Linear project ("Reminder rules")')
  expect(eng.ran()).toBe(0)
})

test('Robin approving the create ask lets it run', async ($, on) => {
  const eng = engine(on, { answer: 'allow' })
  const r = await $.tool.call({ tool: SAVE_ISSUE, team: 'Bookings', title: 'Review the owner notes' })
  expect(eng.asked).toHaveLength(1)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('a create after Robin says ticket, issues or project runs without asking', async ($, on) => {
  const eng = engine(on)
  await say($, 'ok, make two issues for this')
  const r = await $.tool.call({ tool: SAVE_ISSUE, team: 'Bookings', title: 'Review the owner notes' })
  expect(eng.asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('"projection", a subagent brief or a task notification is not Robin asking', async ($, on) => {
  const eng = engine(on)
  await say($, 'what is the projection for Q4?')
  await say($, 'create a ticket for the notes', { agent_id: 'a1' })
  await say($, '<task-notification> create an issue')
  const r = await $.tool.call({ tool: SAVE_ISSUE, team: 'Bookings', title: 'Review the owner notes' })
  expect(r.isError).toBe(true)
  expect(eng.asked).toHaveLength(1)
})

test('an update (with an id) is not a create', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: SAVE_ISSUE, id: 'ENG-1', title: 'Review the owner notes' })
  expect(eng.asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
})

// The title rule warns:
// the create runs, and the fix text rides on additionalContext (read from createVerdict, since
// the test engine does not carry additionalContext to the result).
test('create titles naming the conversation warn and run after Robin asked', async ($, on) => {
  const eng = engine(on, { answer: 'allow' })
  await say($, 'make a ticket')
  for (const title of ['Reply to Lee on the owner page', 'Answer Jordan about hooks', 'Send Casey the deck']) {
    const r = await $.tool.call({ tool: SAVE_ISSUE, team: 'Bookings', title })
    expect(r.isError).toBeUndefined()
    const v = createVerdict(SAVE_ISSUE, { title }, ['make a ticket'])
    expect(v && 'warns' in v ? (v.warns ?? []).join('\n') : '').toContain('titles the conversation')
    expect(v && 'ask' in v).toBe(false)
  }
  expect(eng.asked).toHaveLength(0)
  expect(eng.ran()).toBe(3)
})

test('a conversation title with no ticket word from Robin still asks, and carries the warn', async ($, on) => {
  const eng = engine(on)
  await say($, 'look at the notes')
  const r = await $.tool.call({ tool: SAVE_ISSUE, team: 'Bookings', title: 'Reply to Lee on the owner page' })
  expect(r.isError).toBe(true)
  expect(eng.asked).toHaveLength(1)
  const v = createVerdict(SAVE_ISSUE, { title: 'Reply to Lee on the owner page' }, ['look at the notes'])
  expect(v && 'ask' in v ? v.ask : '').toContain('creates a new Linear issue')
  expect(v && 'warns' in v ? (v.warns ?? []).join('\n') : '').toContain('titles the conversation')
})

test('near-miss titles are not the conversation pattern', () => {
  for (const t of ['Answers page columns', 'Sender list cleanup', 'Create and measure Q4 metrics', 'Send all design handoffs'])
    expect(BAD_TITLE.test(t)).toBe(false)
  expect(BAD_TITLE.test('Send all design handoffs to the designer')).toBe(true)
})

// No date clear ---------------------------------------------------------------

test('save_project with targetDate "" or "null" is denied', async ($, on) => {
  const eng = engine(on, { answer: 'allow' })
  for (const targetDate of ['', 'null', null]) {
    const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', targetDate })
    expect(r.isError).toBe(true)
    expect(r.text).toContain('cannot clear a target date')
  }
  expect(eng.ran()).toBe(0)
})

// A real date is the field check's (a date change asks); Robin approves it here, and the no-clear deny does not fire.
test('a real targetDate is not this check', async ($, on) => {
  const eng = engine(on, { answer: 'allow' })
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', targetDate: '2026-12-01' })
  expect(r.isError).toBeUndefined()
  expect(eng.asked.join('\n')).not.toContain('cannot clear a target date')
  expect(eng.ran()).toBe(1)
})

// Robin's lines -----------------------------------------------------------------

const LIVE = '## WHY\n\nCustomers asked for a reminder before each booking\n\n## WHAT\n\n* Turn on reminders for chosen calendars'
const DRAFT = `${HOME}/Projects/team-brain/drafts/2026-11-12-p1/linear.md`

// A ship.py receipt (scripts/checks/SCHEMA.md): the draft holds the text, the receipt its sha.
async function receipt(eng: ReturnType<typeof engine>, path: string, text: string) {
  const sha = await sha256Hex(text)
  eng.files.set(norm(path), text)
  const rel = path.replace(`${HOME}/Projects/team-brain/`, '')
  eng.files.set(norm(`${RECEIPTS}/${sha}.json`), JSON.stringify({ sha, file: rel, kind: 'linear', at: '2026-11-29T00:00:00Z', checks: {} }))
}

const readLive = ($: Engine, description = LIVE) =>
  $.classic.PostToolUse({
    tool_name: GET_PROJECT,
    tool_input: { query: 'P-1' },
    tool_response: [{ type: 'text', text: JSON.stringify({ id: 'P-1', uuid: 'u-1', name: 'x', description }) }],
    tool_use_id: 'r1',
  } as never)

test('dropping a live line that is in no receipted draft asks, naming it', async ($, on) => {
  const eng = engine(on, { seed: [] })
  await readLive($)
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', description: LIVE.replace('Customers asked for a reminder before each booking', 'A new reason') })
  expect(r.isError).toBe(true)
  expect(eng.asked).toHaveLength(1)
  expect(eng.asked[0]).toContain('changes or drops 1 line(s)')
  expect(eng.asked[0]).toContain('Customers asked for a reminder before each booking')
})

test('the live text is found by any alias of the read (uuid here)', async ($, on) => {
  const eng = engine(on, { seed: [] })
  await readLive($)
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'u-1', description: '## WHY\n\nA new reason' })
  expect(r.isError).toBe(true)
  expect(eng.asked[0]).toContain('changes or drops 3 line(s)')
})

test('dropping a line from a receipted draft runs without asking', async ($, on) => {
  const eng = engine(on, { seed: [] })
  await receipt(eng, DRAFT, '* Customers asked for a reminder before each booking\n')
  await readLive($)
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', description: LIVE.replace('Customers asked for a reminder before each booking', 'A new reason') })
  expect(eng.asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('a receipt for a file outside drafts/ does not count', async ($, on) => {
  const eng = engine(on, { seed: [] })
  await receipt(eng, `${HOME}/Projects/team-brain/knowledge/x.md`, 'Customers asked for a reminder before each booking\n')
  await readLive($)
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', description: LIVE.replace('Customers asked for a reminder before each booking', 'A new reason') })
  expect(r.isError).toBe(true)
  expect(eng.asked).toHaveLength(1)
})

test("adding lines, or only re-marking a bullet, keeps the owner's lines and does not ask", async ($, on) => {
  const eng = engine(on, { seed: [] })
  await readLive($)
  const added = `${LIVE}\n* Show the reminder time on the booking card`
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', description: added })
  expect(r.isError).toBeUndefined()
  await readLive($)
  // A "- " bullet is denied in ticket text (ticket-bullet); "+ " re-marks it.
  const remarked = LIVE.replace('* Turn on', '+ Turn on')
  const r2 = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', description: remarked })
  expect(r2.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(0)
})

test('a patch replacing a line Claude did not write asks; an append does not', async ($, on) => {
  const eng = engine(on, { seed: [] })
  await readLive($)
  const bad = await $.tool.call({
    tool: SAVE_PROJECT,
    id: 'P-1',
    patch: [{ op: 'replace', old_string: 'Customers asked for a reminder before each booking', new_string: 'Customers want reminders' }],
  })
  expect(bad.isError).toBe(true)
  expect(eng.asked[0]).toContain('Customers asked for a reminder before each booking')
  await readLive($)
  const ok = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', patch: [{ op: 'append', text: '\n* Show the reminder time on the booking card' }] })
  expect(ok.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(1)
})

test('changedLines ignores blank and collapse-marker lines', () => {
  expect(changedLines({ description: 'a line' }, 'a line\n\n+++ Agent notes\n+++\n---')).toEqual([])
  expect(normLine('* **Bold** “quote”')).toBe('bold "quote"')
})

test('a save with no description or patch is not diffed', async ($, on) => {
  const eng = engine(on, { seed: [] })
  await readLive($)
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', summary: 'x' })
  expect(r.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(0)
})
