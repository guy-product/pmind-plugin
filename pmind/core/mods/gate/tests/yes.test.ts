import { expect } from 'claude-code/testing'
import type { On } from 'claude-code'
import { FIXTURE, testWith } from './fixture'
import type { BrainConfig } from '../hooks/shared/brain-config'
import { useConfig } from '../hooks/data'

// How far one yes reaches (hooks/yes.ts), in each reading of the "One yes covers" row, for the ticket
// tool, a chat tool, Google Sheets with and without its lock row, and another gated tool. The hooks
// registered here sit beneath the plugin: the PermissionRequest one is the dialog Robin sees.

useConfig(FIXTURE)

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')

const LINEAR = 'mcp__claude_ai_Linear__'
const SLACK = 'mcp__claude_ai_Slack__'
const SHEETS = 'mcp__claude_ai_Google_Sheets__'
const SLIDES = 'mcp__claude_ai_Google_Slides__'
type Lock = { id?: string; tool?: string }
const conf = (yesCovers: unknown, sheetLock = true): BrainConfig => ({
  ...FIXTURE,
  writeGates: { ask: [LINEAR, SLACK, SHEETS, SLIDES], deny: [], ...(yesCovers === undefined ? {} : { yesCovers }) } as BrainConfig['writeGates'],
  locks: (FIXTURE.locks as Lock[]).filter(l => !/slack/i.test(String(l.tool ?? '')) && (sheetLock || l.id !== 'sheets-write')),
})

function world(on: On) {
  const files = new Map<string, string>()
  const w = { answer: 'allow' as 'allow' | 'deny', fails: false, dialogs: 0, ran: 0, reasons: [] as string[], files }
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('session.id', () => ({ value: 's1' }))
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => (files.set(norm(e.path), e.text), { value: undefined }))
  on('fs.list', () => ({ value: [] }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('classic.PostToolUse', () => ({}))
  on('classic.PostToolUseFailure', () => ({}))
  on('classic.UserPromptSubmit', () => ({}))
  on('tool.check', async (_, e, next) => {
    const v = (await next(e)) as { decision?: string; reason?: string }
    if (v?.decision === 'ask') w.reasons.push(v.reason ?? '')
    return v as never
  })
  on('classic.PermissionRequest', () => (w.dialogs++, { decision: { behavior: w.answer } }))
  on('tool.call', () => (w.ran++, w.fails ? ({ isError: true, result: 'upstream timeout', text: 'upstream timeout' } as never) : { result: { ok: true } }))
  return w
}
type World = ReturnType<typeof world>
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Any = any

// Two different writes per tool. The ticket ones ask in the guard: a create Robin never named.
const TOOLS: Record<string, { one: Record<string, unknown>; two: Record<string, unknown>; says: string }> = {
  ticket: { one: { tool: `${LINEAR}save_issue`, title: 'Owner panel', team: 'Bookings' }, two: { tool: `${LINEAR}save_issue`, title: 'Guest panel', team: 'Bookings' }, says: 'yes, push it to linear' },
  chat: { one: { tool: `${SLACK}slack_send_message`, channel_id: 'C1', message: 'hi' }, two: { tool: `${SLACK}slack_send_message`, channel_id: 'C1', message: 'hello' }, says: 'yes, send it, push to slack' },
  sheets: { one: { tool: `${SHEETS}update_values`, spreadsheet_id: 's1', range: 'A1' }, two: { tool: `${SHEETS}append_values`, spreadsheet_id: 's1', range: 'B1' }, says: 'yes, update the sheet' },
  slides: { one: { tool: `${SLIDES}update_presentation`, presentationId: 'd1', requests: [] }, two: { tool: `${SLIDES}update_presentation`, presentationId: 'd1', requests: [{ a: 1 }] }, says: 'yes, update the slides' },
}
const MODES: { name: string; yesCovers: unknown; session: string[] }[] = [
  { name: 'that piece of work', yesCovers: { session: [] }, session: [] },
  { name: 'no yesCovers key', yesCovers: undefined, session: [] },
  { name: 'that tool for the session', yesCovers: { session: ['*'] }, session: ['ticket', 'chat', 'sheets', 'slides'] },
  { name: 'the ticket tool only', yesCovers: { session: ['ticketTool'] }, session: ['ticket'] },
  { name: 'a named tool only', yesCovers: { session: [SHEETS] }, session: ['sheets'] },
]
/** The calls run in turn; the dialogs each one raised. */
async function run($: Any, w: World, calls: Record<string, unknown>[]): Promise<number[]> {
  const out: number[] = []
  for (const c of calls) {
    const was = w.dialogs
    await $.tool.call({ ...c })
    out.push(w.dialogs - was)
  }
  return out
}

for (const m of MODES)
  for (const [name, t] of Object.entries(TOOLS))
    for (const lock of name === 'sheets' ? [true, false] : [true]) {
      const all = m.session.includes(name)
      const test = testWith(conf(m.yesCovers, lock))
      const label = `${m.name}: ${name}${name === 'sheets' ? (lock ? ' (lock row)' : ' (no lock row)') : ''}`
      test(`${label}: the next write ${all ? 'passes' : 'asks again'} after a yes, and so does the same one`, async ($, on) => {
        const w = world(on)
        expect(await run($, w, [t.one, t.two, t.one])).toEqual(all ? [1, 0, 0] : [1, 1, 1])
        expect(w.ran).toBe(3)
      })
      test(`${label}: an approved write that failed runs again with no second ask, once`, async ($, on) => {
        const w = world(on)
        w.fails = true
        expect(await run($, w, [t.one, t.one])).toEqual([1, 0])
        w.fails = false
        expect(await run($, w, [t.one])).toEqual([0])
        expect(w.ran).toBe(3)
        expect(await run($, w, [t.one])).toEqual([all ? 0 : 1])
      })
      test(`${label}: a refused write is no yes, for itself or the next`, async ($, on) => {
        const w = world(on)
        w.answer = 'deny'
        expect(await run($, w, [t.one, t.one, t.two])).toEqual([1, 1, 1])
        expect(w.ran).toBe(0)
      })
      test(`${label}: a prompt naming the tool with a go word`, async ($, on) => {
        const w = world(on)
        await $.classic.UserPromptSubmit({ prompt: t.says, source: 'user' } as never)
        // A chat send takes its yes from its own dialog only.
        const first = name === 'chat' ? 1 : 0
        expect(await run($, w, [t.one, t.two])).toEqual([first, all ? 0 : 1])
      })
    }

const strict = testWith(conf({ session: [] }))
const session = testWith(conf({ session: ['*'] }))
const linear = testWith(conf({ session: ['ticketTool'] }))

strict('a prompt yes covers one write, holds for its retry, and ends with the next prompt', async ($, on) => {
  const w = world(on)
  const { one, two, says } = TOOLS.slides!
  await $.classic.UserPromptSubmit({ prompt: says, source: 'user' } as never)
  w.fails = true
  expect(await run($, w, [one, one, two])).toEqual([0, 0, 1])
  w.fails = false
  await $.classic.UserPromptSubmit({ prompt: says, source: 'user' } as never)
  await $.classic.UserPromptSubmit({ prompt: 'what is on slide 3?', source: 'user' } as never)
  expect(await run($, w, [{ ...two, presentationId: 'd2' }])).toEqual([1])
})

strict('two writes at once cannot share one prompt yes', async ($, on) => {
  const w = world(on)
  const { one, two, says } = TOOLS.slides!
  await $.classic.UserPromptSubmit({ prompt: says, source: 'user' } as never)
  await Promise.all([$.tool.call({ ...one }), $.tool.call({ ...two })])
  expect(w.dialogs).toBe(1)
})

strict('a write a check denied gives the prompt yes back to the fixed one', async ($, on) => {
  const w = world(on)
  await $.classic.UserPromptSubmit({ prompt: 'yes, push it to linear', source: 'user' } as never)
  const bad = await $.tool.call({ tool: `${LINEAR}save_issue`, id: 'ENG-1', description: 'x' })
  expect([Boolean(bad.deny ?? bad.isError), w.ran]).toEqual([true, 0])
  expect(await run($, w, [TOOLS.ticket!.one, TOOLS.ticket!.two])).toEqual([0, 1])
})

// In a live session the dialog's answer may not come back through the decider: the failed run is the sign.
strict('the failure event alone marks an approved write; an interrupt or an unasked write does not', async ($, on) => {
  const w = world(on)
  w.answer = 'deny'
  const { one, two } = TOOLS.sheets!
  const fail = (c: Record<string, unknown>, extra = {}) => {
    const { tool, ...tool_input } = c
    return $.classic.PostToolUseFailure({ hook_event_name: 'PostToolUseFailure', session_id: 's1', transcript_path: '/t', cwd: BRAIN, tool_name: tool, tool_input, tool_use_id: 'u', error: 'timeout', ...extra } as never)
  }
  await fail(two)
  await run($, w, [one])
  await fail(one, { is_interrupt: true })
  expect(await run($, w, [one, two])).toEqual([1, 1])
  await fail(one)
  expect(await run($, w, [one])).toEqual([0])
})

for (const [name, test] of Object.entries({ strict, session, linear }))
  test(`a ticket field change asks each time, but not on its own retry (${name})`, async ($, on) => {
    const w = world(on)
    const p = (priority: number) => ({ tool: `${LINEAR}save_issue`, id: 'ENG-1', priority })
    expect(await run($, w, [p(2), p(3)])).toEqual([1, 1])
    w.fails = true
    expect(await run($, w, [p(1), p(1)])).toEqual([1, 0])
  })

session('a delete asks every time, whatever the yes', async ($, on) => {
  const w = world(on)
  await run($, w, [TOOLS.sheets!.one, TOOLS.ticket!.one])
  w.fails = true
  const del = { tool: `${SHEETS}delete_sheet`, spreadsheet_id: 's1', sheet_id: 1 }
  const c = { tool: `${LINEAR}delete_comment`, id: 'c1' }
  expect(await run($, w, [del, del, c, c])).toEqual([1, 1, 1, 1])
})

strict('the asks say one write; no text promises the session', async ($, on) => {
  const w = world(on)
  await run($, w, [TOOLS.slides!.one, TOOLS.sheets!.one, TOOLS.chat!.one])
  expect(w.reasons).toHaveLength(3)
  expect(w.reasons[0]).toContain('One yes covers this write only: the next slides write asks again.')
  expect(w.reasons[1]).toContain('One yes covers this write only: the next Sheets write asks again.')
  expect(w.reasons[2]).toContain('One yes covers this write only: the next slack write asks again.')
})
session('the asks say later writes this session when the row says so', async ($, on) => {
  const w = world(on)
  await run($, w, [TOOLS.slides!.one, TOOLS.sheets!.one])
  expect(w.reasons[0]).toContain('One yes covers later slides writes this session.')
  expect(w.reasons[1]).toContain('One yes covers later Sheets writes this session.')
})
