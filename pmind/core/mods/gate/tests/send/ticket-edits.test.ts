import { expect } from 'claude-code/testing'
import { test, FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'
import { PRD_TEMPLATE } from '../send-fixture'
import { templateOf, templateSections } from '../../hooks/send/prd-check'

useConfig(FIXTURE)
const TPL = () => templateOf(templateSections(PRD_TEMPLATE))

import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { claimsNoTicket, deckHits, deckText, nextRemoved, searchOf } from '../../hooks/send/ticket-checks'

// Ticket edit checks: delete gate, retitle gate, re-added removed line, no-ticket claim at Stop, ticket and slide together at Stop.

const HOME = '/Users/user'
const SCRIPT = `${HOME}/Projects/team-brain/scripts/guard-hook.sh`
const STATE = `${HOME}/.claude/state/gate`
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')

const SAVE_ISSUE = 'mcp__claude_ai_Linear__save_issue'
const SAVE_PROJECT = 'mcp__claude_ai_Linear__save_project'
const GET_PROJECT = 'mcp__claude_ai_Linear__get_project'
const GET_ISSUE = 'mcp__claude_ai_Linear__get_issue'
const LIST_ISSUES = 'mcp__claude_ai_Linear__list_issues'
const DELETE_COMMENT = 'mcp__claude_ai_Linear__delete_comment'
const READ_DECK = 'mcp__claude_ai_Google_Slides__read_presentation'
const EDIT_DECK = 'mcp__claude_ai_Google_Slides__update_presentation'

function engine(on: On, opts: { answer?: 'allow' | 'deny' } = {}) {
  const files = new Map<string, string>()
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) || norm(e.path) === norm(SCRIPT) }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => (files.set(norm(e.path), e.text), { value: undefined }))
  on('fs.list', () => ({ value: [] }))
  on('session.id', () => ({ value: 's1' }))
  on('session.cwd', () => ({ value: `${HOME}/Projects/team-brain` }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('classic.PostToolUse', () => ({}))
  on('classic.UserPromptSubmit', () => ({}))
  on('classic.Stop', () => ({}))
  const asked: string[] = []
  on('tool.check', async (_, e, next) => {
    const v = (await next(e)) as { decision?: string; reason?: string }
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
const post = ($: Engine, tool_name: string, tool_input: Record<string, unknown>, body: unknown = {}) =>
  $.classic.PostToolUse({ tool_name, tool_input, tool_response: [{ type: 'text', text: JSON.stringify(body) }], tool_use_id: 'r' } as never)
const readProject = ($: Engine, name: string, description = 'line one') =>
  post($, GET_PROJECT, { query: 'P-1' }, { id: 'P-1', uuid: 'u-1', name, description })
const stop = ($: Engine, last: string, extra: Record<string, unknown> = {}) =>
  $.classic.Stop({ hook_event_name: 'Stop', session_id: 's1', transcript_path: '/t', cwd: '/work', stop_hook_active: false, last_assistant_message: last, ...extra } as never) as Promise<{ block?: string }>

// A. Delete gate --------------------------------------------------------------

// One ticket delete ask: rule-locks' delete rows combine into one ask.
test('hit: a ticket delete asks once, with the delete rule', async ($, on) => {
  const eng = engine(on)
  await say($, 'clean up the comments on the owner ticket')
  const r = await $.tool.call({ tool: DELETE_COMMENT, id: 'c1' })
  expect(r.isError).toBe(true)
  expect(eng.asked).toHaveLength(1)
  expect(eng.asked[0]).toContain('rule-locks [rules/general/cleanup § Personal data]')
  expect(eng.asked[0]).not.toContain('ticket-guard')
  expect(eng.ran()).toBe(0)
})

test('a ticket delete on any connector asks, even after Robin says remove it', async ($, on) => {
  const eng = engine(on)
  await say($, 'remove it')
  const a = await $.tool.call({ tool: 'mcp__plugin_x_linear__delete_attachment', id: 'x' })
  expect(a.isError).toBe(true)
  const b = await $.tool.call({ tool: DELETE_COMMENT, id: 'c1' })
  expect(b.isError).toBe(true)
  expect(eng.asked).toHaveLength(2)
  expect(eng.ran()).toBe(0)
})

// B. Retitle gate -------------------------------------------------------------

test('hit: a save_project with a new name asks', async ($, on) => {
  const eng = engine(on)
  await readProject($, 'Reminder rules')
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', name: 'Reminder map' })
  expect(r.isError).toBe(true)
  expect(eng.asked[0]).toContain('renames P-1 from "Reminder rules" to "Reminder map"')
})

test('near miss: same title trimmed, unknown title, or Robin said rename', async ($, on) => {
  const eng = engine(on)
  await readProject($, 'Reminder rules')
  expect((await $.tool.call({ tool: SAVE_PROJECT, id: 'u-1', name: '  Reminder rules ' })).isError).toBeUndefined()
  await post($, GET_ISSUE, { id: 'ENG-9' }, { id: 'ENG-9', description: 'x' })
  expect((await $.tool.call({ tool: SAVE_ISSUE, id: 'ENG-9', title: 'Anything' })).isError).toBeUndefined()
  await readProject($, 'Reminder rules')
  await say($, 'rename it to Reminder map')
  expect((await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', name: 'Reminder map' })).isError).toBeUndefined()
  expect(eng.asked).toHaveLength(0)
})

// C. Re-added removed line ----------------------------------------------------

test('hit: a line removed in the ticket tool between reads, added back by a save, asks', async ($, on) => {
  const eng = engine(on)
  await readProject($, 'Reminder rules', 'Keep this\nOld line')
  await readProject($, 'Reminder rules', 'Keep this')
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', patch: [{ op: 'append', text: '\n* Old line' }] })
  expect(r.isError).toBe(true)
  expect(eng.asked[0]).toContain('re-adds a line removed in Linear since an earlier read')
  expect(eng.asked[0]).toContain('Old line')
})

test("near miss: Claude's own save removing a line is not a removal in the ticket tool", async ($, on) => {
  const eng = engine(on, { answer: 'allow' })
  await readProject($, 'Reminder rules', 'Keep this\nNew line')
  // Claude's own patch, no line of the owner's touched: runs and clears held text.
  expect((await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', patch: [{ op: 'append', text: '\nMore' }] })).isError).toBeUndefined()
  await readProject($, 'Reminder rules', 'Keep this')
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', patch: [{ op: 'append', text: '\nNew line' }] })
  expect(r.isError).toBeUndefined()
  expect(eng.asked.some(a => a.includes('re-adds'))).toBe(false)
})

test('nextRemoved: a line put back in the ticket tool leaves the set', () => {
  expect(nextRemoved('a\nb', 'a', [])).toEqual(['b'])
  expect(nextRemoved('a', 'a\nb', ['b'])).toEqual([])
  expect(nextRemoved(undefined, 'a', [])).toEqual([])
})

// D. No-ticket claim ----------------------------------------------------------

test('claim finder: hits and near misses', () => {
  for (const t of ['There is no ticket for this.', 'there is no Linear issue for the owner page', "The ledger work doesn't have a ticket yet."])
    expect(claimsNoTicket(t)).toBe(true)
  for (const t of ['no issues found in the log', 'the ticket has no owner', 'Ticket ACM-1 covers it'])
    expect(claimsNoTicket(t)).toBe(false)
})

// The no-ticket and deck-sync checks never block the stop and never ask Robin. A hit goes to Claude
// as additionalContext on the next main-thread prompt, once, as reply-check queues its notes.
test('hit: a no-ticket claim with no search is a note on the next prompt, never a block', async ($, on) => {
  engine(on)
  await say($, 'is there a ticket for this?')
  await post($, LIST_ISSUES, { query: 'owner', team: 'Bookings' })
  const r = await stop($, 'There is no ticket for the owner page.')
  expect(r.block).toBeUndefined()
  expect((await stop($, 'There is no ticket for the owner page.')).block).toBeUndefined()
  expect((await stop($, 'There is no ticket.', { stop_hook_active: true })).block).toBeUndefined()
  // A subagent's prompt does not carry the note off.
  const sub = (await say($, 'go on', { agent_id: 'a1' })) as { additionalContext?: string[] }
  expect(sub.additionalContext).toBeUndefined()
  const next = (await say($, 'ok what next')) as { additionalContext?: string[] }
  expect(next.additionalContext).toHaveLength(1)
  expect(next.additionalContext![0]).toContain('search all teams by keyword and list the project')
  // Given once: the prompt after has none.
  expect(((await say($, 'and then?')) as { additionalContext?: string[] }).additionalContext).toBeUndefined()
})

test('near miss: both searches ran, a subagent stop, or no claim', async ($, on) => {
  engine(on)
  await say($, 'is there a ticket?')
  expect((await stop($, 'There is no ticket.', { agent_id: 'a1' })).block).toBeUndefined()
  expect((await stop($, 'The ticket has no owner.')).block).toBeUndefined()
  await post($, LIST_ISSUES, { query: 'owner' })
  await post($, LIST_ISSUES, { project: 'Reminder rules' })
  expect((await stop($, 'There is no ticket.')).block).toBeUndefined()
})

test('searchOf: team filter does not count as all teams', () => {
  expect(searchOf(LIST_ISSUES, { query: 'x', team: 'Bookings' })).toEqual({})
  expect(searchOf(LIST_ISSUES, { query: 'x' })).toEqual({ keywordAllTeams: true })
  expect(searchOf('mcp__x_linear__list_projects', { query: 'x' })).toEqual({})
})

// E. Ticket and slide together ------------------------------------------------

const DECK = { slides: [{ pageElements: [{ shape: { text: { textElements: [{ textRun: { content: 'Reminder rules ships in Q4' } }] } } }] }] }

test('hit: a saved project named on a read deck, no slide edit, blocks once', async ($, on) => {
  engine(on)
  await post($, READ_DECK, { presentationId: 'deck1' }, DECK)
  await say($, 'push the date to Linear')
  await readProject($, 'Reminder rules')
  await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', summary: 'new summary' })
  const r = await stop($, 'Done.')
  expect(r.block).toBeUndefined()
  expect((await stop($, 'Done.')).block).toBeUndefined()
  const next = (await say($, 'thanks')) as { additionalContext?: string[] }
  expect(next.additionalContext).toHaveLength(1)
  expect(next.additionalContext![0]).toContain('"Reminder rules"')
  expect(next.additionalContext![0]).toContain('deck1')
})

test('near miss: slide edited this turn, a new prompt, or a name not on the deck', async ($, on) => {
  engine(on)
  await post($, READ_DECK, { presentationId: 'deck1' }, DECK)
  await say($, 'go')
  await readProject($, 'Reminder rules')
  await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', summary: 's' })
  await post($, EDIT_DECK, { presentationId: 'deck1', requests: [] })
  expect((await stop($, 'Done.')).block).toBeUndefined()
  await readProject($, 'Reminder rules')
  await $.tool.call({ tool: SAVE_PROJECT, id: 'P-1', summary: 's2' })
  await say($, 'next thing')
  expect((await stop($, 'Done.')).block).toBeUndefined()
  await $.tool.call({ tool: SAVE_PROJECT, name: 'Billing export', team: 'Bookings' })
  expect((await stop($, 'Done.')).block).toBeUndefined()
})

test('deckText and deckHits', () => {
  expect(deckText([{ type: 'text', text: JSON.stringify(DECK) }])).toContain('Reminder rules ships')
  expect(deckHits(['Reminder rules', 'Rem'], { d: 'the reminder  RULES slide' })).toEqual([{ name: 'Reminder rules', deck: 'd' }])
})
