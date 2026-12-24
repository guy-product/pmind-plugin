import { expect } from 'claude-code/testing'
import type { On } from 'claude-code'
import { test, FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'
import { cleanupWarns, designTicketChecks, rawUrls, ticketTextWarns } from '../../hooks/send/ticket-text'

useConfig(FIXTURE)

// Ticket text warns with no draft, plus the design ticket and cleanup plan cases. Warns ride on additionalContext, which the test
// engine does not carry to the result, so they are read from ticketTextWarns(); saves run through
// the engine. Each save's id was read live (the ticket guard's read-first rule).

const HOME = '/Users/user'
const READS = `${HOME}/.claude/state/gate/ticket-reads-s1.json`
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')

function engine(on: On) {
  const files = new Map<string, string>([[norm(READS), JSON.stringify({ groups: [['x-1']] })]])
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => (norm(e.path) === norm(READS) || files.set(norm(e.path), e.text), { value: undefined }))
  on('fs.list', () => ({ value: [] }))
  on('session.id', () => ({ value: 's1' }))
  on('session.cwd', () => ({ value: `${HOME}/Projects/team-brain` }))
  on('classic.PostToolUse', () => ({}))
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'allow' } }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { ran: () => ran }
}

const NEED = 'mcp__claude_ai_Linear__save_customer_need'
const NEED_PLUGIN = 'mcp__plugin_productivity_linear__save_customer_need'
const ISSUE = 'mcp__claude_ai_Linear__save_issue'

test('a customer need saying "weak" or "maybe" warns and saves, both connectors', async ($, on) => {
  const eng = engine(on)
  for (const [tool, body] of [
    [NEED, 'Weak: asked how it works on a call'],
    [NEED_PLUGIN, 'Maybe wants recurring slots next year'],
  ]) {
    const r = await $.tool.call({ tool, customer: 'Acme', project: 'P1', body })
    expect(r.isError).toBeUndefined()
    expect(ticketTextWarns(tool!, { body }).join(' ')).toContain('ticket-text [customer-need-maybe]')
  }
  expect(eng.ran()).toBe(2)
})

test('a clear customer need saves; "weakness" is not "weak"', async ($, on) => {
  const eng = engine(on)
  const body = 'Asked to stop double bookings on shared calendars; named the weakness in their review'
  const r = await $.tool.call({ tool: NEED, customer: 'Acme', project: 'P1', body })
  expect(r.isError).toBeUndefined()
  expect(ticketTextWarns(NEED, { body })).toEqual([])
  expect(eng.ran()).toBe(1)
})

test('"maybe" in an issue is not the customer need check', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: ISSUE, id: 'X-1', description: 'Maybe later' })
  expect(r.isError).toBeUndefined()
  expect(ticketTextWarns(ISSUE, { id: 'X-1', description: 'Maybe later' })).toEqual([])
  expect(eng.ran()).toBe(1)
})

test('a raw URL warns; a named link, autolink or code span does not', () => {
  const hit = ticketTextWarns(ISSUE, { id: 'X-1', description: 'Prototype: https://example.com/demo#/calendar' })
  expect(hit.join('\n')).toContain('raw URL in Linear text (description: https://example.com/demo#/calendar)')
  for (const d of ['[Calendar prototype](https://example.com/demo#/calendar)', 'See <https://example.com/x>', 'Run `curl https://example.com/x`', '```\nhttps://example.com/x\n```'])
    expect(ticketTextWarns(ISSUE, { id: 'X-1', description: d })).toEqual([])
})

test('a raw URL in a patch insert warns', () => {
  expect(ticketTextWarns(ISSUE, { id: 'X-1', patch: [{ op: 'append', text: 'Docs: http://x.io/a' }] }).join('\n')).toContain('patch[0]: http://x.io/a')
})

test('rawUrls keeps a URL that follows a named link on the same line', () => {
  expect(rawUrls('[a](https://a.io) and https://b.io')).toEqual(['https://b.io'])
})

test('"remove" near a page element warns, either order; far apart, a named replacement or no element does not', () => {
  for (const d of ['Remove the Print button', 'Fields to remove: Fax number'])
    expect(ticketTextWarns(ISSUE, { id: 'X-1', description: d }).join('\n')).toContain('ticket-text [ticket-remove-where]')
  for (const d of ['Remove the Print button; Share > Download replaces it', 'Remove the welcome banner from the top of the start screen after the tour, and the Help menu stays', 'Remove the banner'])
    expect(ticketTextWarns(ISSUE, { id: 'X-1', description: d })).toEqual([])
})

test('a warn does not stop the save', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: ISSUE, id: 'X-1', description: 'Remove the Print button, see https://x.io' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('non-prose ticket saves and non-ticket tools are not checked', () => {
  expect(ticketTextWarns(ISSUE, { id: 'X-1', state: 'Done' })).toEqual([])
  expect(ticketTextWarns('mcp__claude_ai_Slack__slack_send_message', { message: 'https://x.io' })).toEqual([])
})

test('a "(Robin):" label on ticket text warns', () => {
  expect(ticketTextWarns(ISSUE, { id: 'X-1', description: 'What (Robin): ship it' }).join('\n')).toContain('ticket-text [owner-label]')
  expect(ticketTextWarns(ISSUE, { id: 'X-1', description: 'Robin asked for it' })).toEqual([])
})

test('a design ticket: banned sections, a home link, code names', () => {
  const d = designTicketChecks('Prototype: [Reminders](https://proto.example.com/)\n\n## Why\nx\n\n## Flows\n- a uses `reminderField`')
  expect(d.deny.join(' ')).toContain("home page")
  expect(d.deny.join(' ')).toContain('"## Why" section')
  expect(d.warns.join(' ')).toContain('code names')
  expect(designTicketChecks('Reminders page\n\n## Why\nx')).toEqual({ deny: [], warns: [] })
})

test('a cleanup plan edit marking REMOVE with no replacement warns; Keep, a named replacement or another file does not', () => {
  expect(cleanupWarns('Edit', { file_path: '/b/drafts/settings-cleanup.md', old_string: 'a', new_string: '| Fax number | REMOVE |' }).join(' ')).toContain('ticket-text [cleanup-remove]')
  expect(cleanupWarns('Edit', { file_path: '/b/drafts/settings-cleanup.md', old_string: 'a', new_string: '| Fax number | Keep |' })).toEqual([])
  expect(cleanupWarns('Edit', { file_path: '/b/drafts/settings-cleanup.md', old_string: 'a', new_string: '| Fax number | REMOVE | Email replaces it |' })).toEqual([])
  expect(cleanupWarns('Edit', { file_path: '/b/drafts/notes.md', old_string: 'a', new_string: '| Fax number | REMOVE |' })).toEqual([])
})
