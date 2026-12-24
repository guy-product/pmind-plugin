import { expect } from 'claude-code/testing'
import { test, FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'
import { PRD_TEMPLATE } from '../send-fixture'
import { templateOf, templateSections } from '../../hooks/send/prd-check'

useConfig(FIXTURE)
const TPL = () => templateOf(templateSections(PRD_TEMPLATE))
const prdVerifyAsk = (call: Record<string, unknown>, verified: boolean) => verifyWith(call, verified, TPL())

import type { On } from 'claude-code'
import { ticketWorld } from './test-world'
import { milestoneSummaryWarns, milestoneWarns, prdVerifyAsk as verifyWith, summaryWarns } from '../../hooks/send/prd-check'

const MS = 'mcp__claude_ai_Linear__save_milestone'
const DOC = 'mcp__claude_ai_Linear__save_document'
const PROJ = 'mcp__claude_ai_Linear__save_project'
const PRD = '## DESIRED OUTCOME\nx\n\n## WHY\ny\n\n## WHAT\n* z\n\n## SUCCESS CRITERIA\nw'

test('milestone: over 60 words or 6 lines warns; a short one passes', () => {
  const long = Array.from({ length: 70 }, (_, i) => `w${i}`).join(' ')
  expect(milestoneWarns({ tool: MS, name: 'M1: Research', description: long })[0]).toContain('70 words')
  expect(milestoneWarns({ tool: MS, name: 'M1: Research', description: 'a\nb\nc\nd\ne\nf\ng' })[0]).toContain('7 lines')
  expect(milestoneWarns({ tool: MS, name: 'M1: Time zone field', description: 'Time zone shows on the booking page.' })).toEqual([])
})

test('milestone: a per-platform research list warns', () => {
  const plats = milestoneWarns({ tool: MS, name: 'M1: Research', description: 'Outlook users, Slack users, Zoom users' })
  expect(plats.join(' ')).toContain('3 platforms')
  expect(milestoneWarns({ tool: MS, name: 'M1: Research', description: 'How teams set pricing' })).toEqual([])
})

test('summary: over 3 points discussed or a team heading warns; a flat short one passes', () => {
  const many = '## Points discussed\n* a\n* b\n* c\n* d\n## Decisions made\n* e'
  expect(summaryWarns(many)[0]).toContain('4 points discussed')
  expect(summaryWarns('## Points discussed\n### Payments\n* a').join(' ')).toContain('"Payments"')
  expect(summaryWarns('## Points discussed\n* a\n* b\n## Decisions made\n* c\n* d\n* e\n* f')).toEqual([])
  expect(summaryWarns('## Payments\nnot a summary')).toEqual([])
})

test('PRD verify: a full PRD save with no checking agent gives an ask reason; with one, or a short patch, none', () => {
  const why = prdVerifyAsk({ description: PRD }, false)
  expect(why).toContain('no source check, review or stress agent ran this session')
  expect(why).toContain('prd-check [prd-verify]')
  expect(prdVerifyAsk({ description: PRD }, true)).toBeUndefined()
  expect(prdVerifyAsk({ description: 'one line' }, false)).toBeUndefined()
})

test('milestoneSummaryWarns routes by tool', () => {
  expect(milestoneSummaryWarns({ tool: DOC, content: '## Points discussed\n* a\n* b\n* c\n* d' })).toHaveLength(1)
  expect(milestoneSummaryWarns({ tool: 'mcp__claude_ai_Linear__save_issue', description: PRD })).toEqual([])
  expect(milestoneSummaryWarns({ tool: PROJ, description: PRD })).toEqual([])
})

test('hook: a document save with summary warns still runs; a source-check agent launch is recorded', async ($, on: On) => {
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'allow' } }))
  // rule-locks reads the environment on an Agent call (its Fable rows).
  on('env.get', () => ({ value: undefined }))
  on('session.cwd', () => ({ value: '/Projects/team-brain' })) // the brain root when no home is known
  const r = await $.tool.call({ tool: DOC, content: '## Points discussed\n* a\n* b\n* c\n* d' } as never)
  expect(r.deny).toBeUndefined()
  await $.tool.call({ tool: 'Agent', description: 'Source check the PRD', prompt: 'x' } as never)
  expect(ran).toBe(2)
})

function engine(on: On) {
  ticketWorld(on)
  const verdicts: { decision?: string; reason?: string }[] = []
  on('tool.check', async (_, e, next) => {
    const v = await next(e)
    verdicts.push(v as never)
    return v
  })
  const asked: unknown[] = []
  on('classic.PermissionRequest', (_, e) => (asked.push(e), { decision: { behavior: 'deny' } }))
  let ran = 0
  on('tool.call', (_, e) => ((e as { tool?: string }).tool === 'Agent' || ran++, { result: { ok: true } }))
  return { verdicts, asked, ran: () => ran }
}

test('hook: a full PRD save with no checking agent asks Robin, naming what is missing', async ($, on: On) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: PROJ, id: 'P1', description: PRD } as never)
  const v = eng.verdicts.at(-1)!
  expect(v.decision).toBe('ask')
  expect(v.reason).toContain('no source check, review or stress agent ran this session')
  expect(eng.asked).toHaveLength(1)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

test('hook: a partial patch save with no checking agent does not ask', async ($, on: On) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: PROJ, id: 'P1', patch: [{ op: 'append', text: '\n\nOne more line.' }] } as never)
  expect(eng.asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('hook: after a source-check, review or stress agent, the full PRD save does not ask', async ($, on: On) => {
  const eng = engine(on)
  await $.tool.call({ tool: 'Agent', description: 'Stress test the PRD', prompt: 'x' } as never)
  const r = await $.tool.call({ tool: PROJ, id: 'P1', description: PRD } as never)
  expect(eng.asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

// One check unlocks one full PRD save; the next PRD needs its own.
test('hook: the unlock from a checking agent resets after each full PRD save', async ($, on: On) => {
  const eng = engine(on)
  await $.tool.call({ tool: 'Agent', description: 'Source check the PRD', prompt: 'x' } as never)
  const first = await $.tool.call({ tool: PROJ, id: 'P1', description: PRD } as never)
  expect(first.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(0)
  // A second PRD with no new check asks again.
  const second = await $.tool.call({ tool: PROJ, id: 'P2', description: PRD } as never)
  expect(eng.asked).toHaveLength(1)
  expect(second.isError).toBe(true)
  expect(eng.verdicts.at(-1)!.reason).toContain('no source check, review or stress agent ran this session')
  // A partial patch between them neither asks nor uses up a fresh check.
  await $.tool.call({ tool: 'Agent', description: 'Review the PRD', prompt: 'x' } as never)
  await $.tool.call({ tool: PROJ, id: 'P2', patch: [{ op: 'append', text: '\n\nOne more line.' }] } as never)
  const third = await $.tool.call({ tool: PROJ, id: 'P2', description: PRD } as never)
  expect(third.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(1)
  expect(eng.ran()).toBe(3)
})

// A RISKS header only warns, so the denied save here is one to an id not read live.
test('hook: a full PRD save that is denied keeps the unlock', async ($, on: On) => {
  const eng = engine(on)
  await $.tool.call({ tool: 'Agent', description: 'Stress test the PRD', prompt: 'x' } as never)
  const bad = await $.tool.call({ tool: PROJ, id: 'P9', description: PRD } as never)
  expect(bad.deny).toContain('read P9 live first')
  expect(eng.ran()).toBe(0)
  const good = await $.tool.call({ tool: PROJ, id: 'P1', description: PRD } as never)
  expect(good.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(0)
})

test('hook: a full PRD save with a RISKS header warns, runs and uses up the unlock', async ($, on: On) => {
  const eng = engine(on)
  await $.tool.call({ tool: 'Agent', description: 'Stress test the PRD', prompt: 'x' } as never)
  const warned = await $.tool.call({ tool: PROJ, id: 'P1', description: `${PRD}\n\n## RISKS\nx` } as never)
  expect(warned.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
  const next = await $.tool.call({ tool: PROJ, id: 'P1', description: PRD } as never)
  expect(next.isError).toBe(true)
  expect(eng.asked).toHaveLength(1)
})
