import { expect } from 'claude-code/testing'
import { test, FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'
import { PRD_TEMPLATE } from '../send-fixture'
import { templateOf, templateSections } from '../../hooks/send/prd-check'

useConfig(FIXTURE)
const TPL = () => templateOf(templateSections(PRD_TEMPLATE))
const judge = (call: Record<string, unknown>) => judgeWith(call, TPL())

import type { On } from 'claude-code'
import { ticketWorld } from './test-world'
import { ticketPreToolUse } from '../../hooks/send/ticket'
import { isFullPrd, judge as judgeWith, titleCase } from '../../hooks/send/prd-check'

// Nothing sits beneath the plugin: these hooks stand for the engine. A
// PermissionRequest handler stands for Robin's answer at an ask.

const TOOL = 'mcp__claude_ai_Linear__save_project'
const NL = String.fromCharCode(10)

function engine(on: On, answer: 'allow' | 'deny' = 'deny') {
  ticketWorld(on)
  const verdicts: unknown[] = []
  on('tool.check', async (_, e, next) => {
    const v = await next(e)
    verdicts.push(v)
    return v
  })
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: answer } }))
  let ran = 0
  on('tool.call', (_, e) => ((e as { tool?: string }).tool === 'Agent' || ran++, { result: { ok: true } }))
  return { verdicts, asked, ran: () => ran }
}

// A full PRD save asks unless a source-check, review or stress agent ran this session
// (every carried claim is checked), so the template tests launch one first. Not counted in ran().
const review = ($: { tool: { call: (c: never) => Promise<unknown> } }) =>
  $.tool.call({ tool: 'Agent', description: 'Source check the PRD', prompt: 'x' } as never)

const PRD = `## DESIRED OUTCOME

Time zones resolve for every booking.

## WHY

Part of the deal signed with the customer.

## WHAT

* Time zone field on the booking page

## HOW

Read the time zone from the browser.

## SUCCESS CRITERIA

Share of bookings with a time zone, read in the DB, checked 30 days after the product update.`

test('a valid PRD saves', async ($, on) => {
  const eng = engine(on)
  await review($)
  const r = await $.tool.call({ tool: TOOL, id: 'P1', description: PRD })
  expect(r.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(0)
  expect(eng.ran()).toBe(1)
})

test('a valid PRD with bold headers, a dropped section and OUT OF SCOPE saves', async ($, on) => {
  const eng = engine(on)
  await review($)
  const text = '**DESIRED OUTCOME**\nx\n\n**WHY:**\ny\n\nWHAT\nz\n\n**SUCCESS CRITERIA**\nw\n\n### OUT OF SCOPE\nv'
  const r = await $.tool.call({ tool: TOOL, id: 'P1', description: text })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

// The template checks warn: the save runs (checked through the engine) and the fix text rides on additionalContext,
// which the test engine does not carry to the result, so it is read from judge().
const warnText = (call: Record<string, unknown>) => {
  const v = judge(call)
  return v && 'warns' in v ? (v.warns ?? []).join('\n') : ''
}
async function warnsAndRuns($: any, eng: ReturnType<typeof engine>, call: Record<string, unknown>, text: string) {
  const before = eng.ran()
  await review($)
  const r = await $.tool.call(call)
  expect(r.isError).toBeFalsy()
  expect(eng.ran()).toBe(before + 1)
  expect(warnText(call)).toContain(text)
}

test('headers out of order warn; the save runs', async ($, on) => {
  const eng = engine(on)
  const text = PRD.replace('## WHY', '## TMP').replace('## HOW', '## WHY').replace('## TMP', '## HOW')
  await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', description: text }, 'out of order')
  expect(eng.asked).toHaveLength(0)
})

test('a Risks section warns; the save runs', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', description: `${PRD}\n\n## Risks\n\nVendor API may change.` }, '"Risks" is not a PRD section')
})

test('SUCCESS METRIC after SUCCESS CRITERIA saves quietly; before it is out of order and warns', async ($, on) => {
  const eng = engine(on)
  await review($)
  const good = { tool: TOOL, id: 'P1', description: `${PRD}

## SUCCESS METRIC

Amount of reminders sent.` }
  const ok = await $.tool.call(good)
  expect(ok.isError).toBeUndefined()
  expect(judge(good)).toBeUndefined()
  await warnsAndRuns($, eng, {
    tool: TOOL,
    id: 'P1',
    description: PRD.replace('## SUCCESS CRITERIA', '## SUCCESS METRIC\n\nx\n\n## SUCCESS CRITERIA'),
  }, 'SUCCESS CRITERIA is out of order (after SUCCESS METRIC)')
  expect(eng.ran()).toBe(2)
})

test('a heading outside the template passes when ALL CAPS, lowercase warns', async ($, on) => {
  const eng = engine(on)
  const good = { tool: TOOL, id: 'P1', patch: [{ op: 'append', text: NL + NL + '## BACKGROUND' + NL + NL + 'x' }] }
  const ok = await $.tool.call(good)
  expect(ok.isError).toBeFalsy()
  expect(judge(good)).toBeUndefined()
  await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', patch: [{ op: 'append', text: NL + NL + '**Context**' + NL + NL + 'x' }] }, 'must be ALL CAPS')
  expect(eng.ran()).toBe(2)
})

test('header case follows config writing.prdHeaders: template (default) any case, title case', async ($, on) => {
  const eng = engine(on)
  const lower = { tool: TOOL, id: 'P1', description: PRD.replace('## WHY', '## Why').replace('## WHAT', '## what') }
  try {
    useConfig({ ...FIXTURE, writing: { ...(FIXTURE.writing as Record<string, unknown>), prdHeaders: 'template' } })
    expect(judge(lower)).toBeUndefined()
    useConfig({ ...FIXTURE, writing: { ...(FIXTURE.writing as Record<string, unknown>), prdHeaders: undefined } })
    expect(judge(lower)).toBeUndefined()
    useConfig({ ...FIXTURE, writing: { ...(FIXTURE.writing as Record<string, unknown>), prdHeaders: 'title case' } })
    const titled = { tool: TOOL, id: 'P1', description: PRD.replace(/^## (.+)$/gm, (_m, h: string) => `## ${titleCase(h)}`) }
    expect(judge(titled)).toBeUndefined()
    await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', description: titled.description.replace('## Why', '## WHY') }, 'must be Title Case: "Why"')
  } finally {
    useConfig(FIXTURE)
  }
})

test('Open question (singular), Metrics and KPI warn', async ($, on) => {
  const eng = engine(on)
  for (const h of ['## KPI', '**Open question**', 'Metrics'])
    await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', description: `${PRD}\n\n${h}\n\nx` }, 'is not a PRD section')
  expect(eng.ran()).toBe(3)
})

test('a lowercase "Why" header warns', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', description: PRD.replace('## WHY', '## Why') }, 'header "Why" must be ALL CAPS: "WHY"')
})

test('a tick-box list under WHAT saves', async ($, on) => {
  const eng = engine(on)
  await review($)
  const r = await $.tool.call({ tool: TOOL, id: 'P1', description: PRD.replace('* Time zone field on the booking page', '- [ ] item') })
  expect(r.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(0)
  expect(eng.ran()).toBe(1)
})

test('text with 2 template headers asks whether it is Robin\'s verbatim text', async ($, on) => {
  const eng = engine(on, 'deny')
  const text = 'Posted in #product:\n\n**WHY**\nCustomers asked.\n\n**WHAT**\nAn owner field.'
  const r = await $.tool.call({ tool: TOOL, id: 'P1', description: text })
  expect(eng.verdicts).toHaveLength(1)
  const v = eng.verdicts[0] as { decision: string; reason: string }
  expect(v.decision).toBe('ask')
  expect(v.reason).toContain("no PRD template found (template headers: WHY, WHAT); is this Robin's verbatim text?")
  expect(eng.asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

test('Robin approving the verbatim ask lets the save run', async ($, on) => {
  const eng = engine(on, 'allow')
  const r = await $.tool.call({ tool: TOOL, id: 'P1', description: 'Just what I sent, no headers.' })
  expect(eng.asked).toHaveLength(1)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

// The PRD checks pass a status-only update; the ticket guard's field check (a status change)
// asks, and Robin approves it here.
test('a status-only update passes the PRD checks', async ($, on) => {
  const eng = engine(on, 'allow')
  const r = await $.tool.call({ tool: TOOL, id: 'P1', state: 'In Progress' })
  expect(r.isError).toBeUndefined()
  const reasons = eng.verdicts.map(v => String((v as { reason?: unknown }).reason ?? ''))
  expect(reasons.some(x => x.includes('prd-check'))).toBe(false)
  expect(reasons.some(x => x.includes('ticket-guard [ticket-fields]'))).toBe(true)
  expect(eng.ran()).toBe(1)
})

test('other ticket tools are not checked', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ENG-1', description: '## Why\n- [ ] x' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('a patch adding a lowercase or banned header warns; a clean patch passes quietly', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', patch: [{ op: 'append', text: '\n\n## Risks\n\nx' }] }, '"Risks" is not a PRD section')
  await warnsAndRuns($, eng, {
    tool: TOOL,
    id: 'P1',
    patch: [{ op: 'replace', old_string: '## HOW', new_string: '## How' }],
  }, 'must be ALL CAPS')
  const good = { tool: TOOL, id: 'P1', patch: [{ op: 'append', text: '\n\n## OUT OF SCOPE\n\nBilling.' }] }
  const ok = await $.tool.call(good)
  expect(ok.isError).toBeUndefined()
  expect(judge(good)).toBeUndefined()
  expect(eng.ran()).toBe(3)
})

test('a malformed description fails closed', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: TOOL, id: 'P1', description: 42 } as any)
  expect(r.isError).toBe(true)
  expect(r.text).toContain('could not run')
  expect(eng.ran()).toBe(0)
})

test('OPEN QUESTIONS is allowed as the last section', async ($, on) => {
  const eng = engine(on)
  await review($)
  const r = await $.tool.call({ tool: TOOL, id: 'P1', description: `${PRD}\n\n## OPEN QUESTIONS\n\n* What hooks does the vendor give?` })
  expect(r.isError).toBeFalsy()
})

test('SUCCESS METRIC must sit right after SUCCESS CRITERIA', async ($, on) => {
  const eng = engine(on)
  await review($)
  await warnsAndRuns($, eng, {
    tool: TOOL,
    id: 'P1',
    description: `${PRD}\n\n## OUT OF SCOPE\n\nBilling.\n\n## SUCCESS METRIC\n\nAmount of reminders sent.`,
  }, 'SUCCESS METRIC must come right after SUCCESS CRITERIA')
  await review($)
  const good = {
    tool: TOOL,
    id: 'P1',
    description: `${PRD}\n\n## SUCCESS METRIC\n\nAmount of reminders sent.\n\n## OUT OF SCOPE\n\nBilling.\n\n## OPEN QUESTIONS\n\n* Which calendar provider first?`,
  }
  const after = await $.tool.call(good)
  expect(after.isError).toBeFalsy()
  expect(judge(good)).toBeUndefined()
  expect(eng.ran()).toBe(2)
})

test('the warn names SUCCESS METRIC in the rule text', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', description: `${PRD}\n\n## RISKS\n\nx` }, 'SUCCESS METRIC (right after SUCCESS CRITERIA)')
})

test('SCORING SUGGESTION passes as a section', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: TOOL, id: 'P1', patch: [{ op: 'replace', old_string: '## OPEN QUESTIONS', new_string: '## SCORING SUGGESTION' }] })
  expect(r.isError).toBeFalsy()
  expect(eng.ran()).toBe(1)
})

test('a new ALL CAPS section passes', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: TOOL, id: 'P1', patch: [{ op: 'insert_before', anchor: '>>> Old notes', text: '## SCORING AND RANKING' + NL + NL + '* Risk score' + NL }] })
  expect(r.isError).toBeFalsy()
  expect(eng.ran()).toBe(1)
})

test('a field ask on a PRD save still runs the PRD checks, in one ask', async ($, on) => {
  const eng = engine(on)
  await $.tool.call({ tool: TOOL, id: 'P1', state: 'started', description: PRD.replace('## WHY', '## RISKS') })
  expect(eng.asked).toHaveLength(1)
  const reason = String((eng.verdicts.at(-1) as { reason?: string }).reason)
  expect(reason).toContain('ticket-guard [ticket-fields]')
  expect(reason).toContain('prd-check [prd-verify]')
})

test('after the session yes, a PRD save carries the PRD checks as notes', async () => {
  const yes = '/x/.claude/state/gate/ticket-yes-s1.json'
  const files = new Map([[yes, JSON.stringify({ yes: true, asked: [] })]])
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? '/x' : undefined) },
    session: { id: async () => 's1', cwd: async () => '/work' },
    fs: {
      exists: async (p: string) => files.has(p) || p.endsWith('prd-template.md'),
      read: async (p: string) => files.get(p) ?? PRD_TEMPLATE,
      write: async (p: string, t: string) => void files.set(p, t),
      list: async () => [],
    },
  }
  let ran = 0
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const r = (await ticketPreToolUse($ as any, { tool: TOOL, name: 'New project', description: PRD.replace('## WHY', '## RISKS') } as any, (async () => (ran++, {})) as any)) as any
  expect([ran, r.ask, r.deny]).toEqual([1, undefined, undefined])
  const notes = r.additionalContext.join('\n')
  expect(notes).toContain('ticket-guard [ticket-yes]')
  expect(notes).toContain('prd-check [prd-verify]')
})

test('a PRD in the template\'s own header case is a full PRD', () => {
  const titled = PRD.replace(/^## (.*)$/gm, (_, h: string) => `## ${titleCase(h)}`)
  expect(isFullPrd({ description: titled }, TPL())).toBe(true)
  expect(isFullPrd({ description: PRD }, TPL())).toBe(true)
  expect(isFullPrd({ description: '## Notes\nx' }, TPL())).toBe(false)
})
