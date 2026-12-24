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
import { contentProblems, judge as judgeWith } from '../../hooks/send/prd-check'

// Section content and milestone checks.
// Every check warns: the call runs through the engine; warns ride on additionalContext,
// which the test engine does not carry to the result, so they are read from judge().

const TOOL = 'mcp__claude_ai_Linear__save_project'
const PLUGIN = 'mcp__plugin_productivity_linear__save_project'
const MS = 'mcp__claude_ai_Linear__save_milestone'

function engine(on: On) {
  ticketWorld(on)
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny' } }))
  let ran = 0
  on('tool.call', (_, e) => ((e as { tool?: string }).tool === 'Agent' || ran++, { result: { ok: true } }))
  return { ran: () => ran }
}

const PRD = `## DESIRED OUTCOME

A customer shares a booking page and an invitee books a slot with no email back and forth.

## WHY

Part of the deal signed with the customer.

## WHAT

* Time zone field on the booking page

## HOW

Read the time zone from the browser.

## SUCCESS CRITERIA

Every booking shows a time zone.`

const save = (description: string, extra: Record<string, unknown> = {}) => ({ tool: TOOL, id: 'P1', description, ...extra })

// These checks warn: the save runs and the fix text is read from judge().
const warnText = (call: Record<string, unknown>) => {
  const v = judge(call)
  return v && 'warns' in v ? (v.warns ?? []).join('\n') : ''
}
const review = ($: any) => $.tool.call({ tool: 'Agent', description: 'Source check the PRD', prompt: 'x' })
async function warnsAndRuns($: any, eng: ReturnType<typeof engine>, call: Record<string, unknown>, text: string) {
  const before = eng.ran()
  await review($)
  const r = await $.tool.call(call)
  expect(r.isError).toBeFalsy()
  expect(eng.ran()).toBe(before + 1)
  expect(warnText(call)).toContain(text)
}

test('an empty section warns; a filled one saves quietly', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, save(PRD.replace('Read the time zone from the browser.', '')), 'HOW is empty')
  await review($)
  const ok = await $.tool.call(save(PRD))
  expect(ok.isError).toBeUndefined()
  expect(judge(save(PRD))).toBeUndefined()
  expect(eng.ran()).toBe(2)
})

test('a section holding only a collapse marker is empty', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, save(`${PRD}\n\n## OUT OF SCOPE\n\n+++ More\n\n+++`), 'OUT OF SCOPE is empty')
})

test('OPEN QUESTIONS with a ticket id warns; a plain question saves quietly', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, save(`${PRD}\n\n## OPEN QUESTIONS\n\n* Does ACM-122 cover the vendor limit?`), 'ticket id ACM-122')
  expect(judge(save(`${PRD}\n\n## OPEN QUESTIONS\n\n* Does the vendor limit calls per minute?`))).toBeUndefined()
})

test('a ticket id outside OPEN QUESTIONS is not this check', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call(save(PRD.replace('Part of the deal', 'ACM-122 shows it is part of the deal')))
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('OPEN QUESTIONS asking who builds, runs, owns or researches warns', async ($, on) => {
  const eng = engine(on)
  for (const q of ['Who builds the sandbox?', 'Who runs the research?', 'who owns the rollout?', 'Who researches the API?'])
    await warnsAndRuns($, eng, save(`${PRD}\n\n## OPEN QUESTIONS\n\n* ${q}`), 'who does the work')
})

test('OPEN QUESTIONS with "who" about the product saves', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call(save(`${PRD}\n\n## OPEN QUESTIONS\n\n* Who sees the booking in the log?`))
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('SUCCESS METRIC with a percent or share warns; an amount saves quietly', async ($, on) => {
  const eng = engine(on)
  for (const m of ['80% of bookings show a time zone', 'Share of bookings with a time zone'])
    await warnsAndRuns($, eng, save(`${PRD}\n\n## SUCCESS METRIC\n\n${m}`), 'share or percent')
  expect(judge(save(`${PRD}\n\n## SUCCESS METRIC\n\nAmount of ledger sync actions across all customers`))).toBeUndefined()
})

test('"share" in SUCCESS CRITERIA is not the metric check', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call(save(PRD.replace('Every booking shows a time zone.', 'Owners can share the page.')))
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

const withStory = (story: string) =>
  PRD.replace('## WHY', `## USER STORY\n\n${story}\n\n## WHY`)

test('a USER STORY line starting "As a" or "As an" warns', async ($, on) => {
  const eng = engine(on)
  for (const s of ['As a team lead, I want to share my calendar', '* As an admin I add a teammate'])
    await warnsAndRuns($, eng, save(withStory(s)), '"As a ..." persona template')
})

test('a USER STORY step that only mentions "as a" mid-line saves', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call(save(withStory('1. The customer shares the page as a test\n2. The invitee books a slot')))
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('a USER STORY whose last step misses config gate.prd.storyEnd warns; one that matches is quiet', () => {
  const warned = judge(save(withStory('1. The customer shares the page\n2. The invitee opens it\n3. The log shows it')))
  expect(warned && 'warns' in warned ? warned.warns?.join('\n') : '').toContain('does not match the story end')
  for (const last of ['The invitee books a slot', 'Acme confirms the time', 'The calendar sends the invite'])
    expect(judge(save(withStory(`1. The customer shares the page\n2. ${last}`)))).toBeUndefined()
})

test('with no gate.prd.storyEnd the story end check is off', () => {
  const gate = FIXTURE.gate as { prd?: Record<string, unknown> } & Record<string, unknown>
  const prd: Record<string, unknown> = { ...gate.prd }
  delete prd.storyEnd
  useConfig({ ...FIXTURE, gate: { ...gate, prd } } as typeof FIXTURE)
  try {
    expect(judge(save(withStory('1. The customer shares the page\n2. The log shows it')))).toBeUndefined()
  } finally {
    useConfig(FIXTURE)
  }
})

test('a USER STORY warn does not stop the save', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call(save(withStory('1. The customer shares the page\n2. The log shows it')))
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('content checks run on a patch, with no empty-section check', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, { tool: TOOL, id: 'P1', patch: [{ op: 'append', text: '\n\n## OPEN QUESTIONS\n\n* Who builds it?' }] }, 'who does the work')
  const quiet = { tool: TOOL, id: 'P1', patch: [{ op: 'append', text: '\n\n## OUT OF SCOPE\n' }] }
  const ok = await $.tool.call(quiet)
  expect(ok.isError).toBeUndefined()
  expect(judge(quiet)).toBeUndefined()
  expect(eng.ran()).toBe(2)
})

test('the plugin connector save_project is checked too', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, { tool: PLUGIN, id: 'P1', description: `${PRD}\n\n## OPEN QUESTIONS\n\n* Who runs it?` }, 'who does the work')
})

// Milestones ---------------------------------------------------------------

test('milestone named "Future Milestone" or without "M<n>: " warns', async ($, on) => {
  const eng = engine(on)
  for (const name of ['Future Milestone: Sync', 'Research', 'M1 Research', 'm1: Research'])
    await warnsAndRuns($, eng, { tool: MS, project: 'P1', name }, 'milestone name')
  const ok = await $.tool.call({ tool: MS, project: 'P1', name: 'M2: Outlook' })
  expect(ok.isError).toBeUndefined()
  expect(judge({ tool: MS, project: 'P1', name: 'M2: Outlook' })).toBeUndefined()
  expect(eng.ran()).toBe(5)
})

test('milestone text pointing at "the list", "above" or "below" warns', async ($, on) => {
  const eng = engine(on)
  for (const d of ['Check each calendar against the list', 'Ship the options above', 'See below'])
    await warnsAndRuns($, eng, { tool: MS, project: 'P1', id: 'm1', description: d }, 'stands alone')
  const ok = await $.tool.call({ tool: MS, project: 'P1', id: 'm1', description: 'Check each calendar against the approved provider list' })
  expect(ok.isError).toBeUndefined()
  expect(eng.ran()).toBe(4)
})

test('a date-only milestone update passes', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: MS, project: 'P1', id: 'm1', targetDate: '2026-12-01' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

// P-ACM-22 ----------------------------------------------------------------

test('P-ACM-22: appointments, bare Stripe and delete alone warn', async ($, on) => {
  const eng = engine(on)
  const cases: [string, string][] = [
    ['Unlike clinic appointments, this holds a seat', '"appointment"'],
    ['Same for Stripe', '"Stripe"'],
    ['Delete stale waitlist spots', '"delete" alone'],
  ]
  for (const [line, needle] of cases) await warnsAndRuns($, eng, { tool: TOOL, id: 'P-ACM-22', summary: line }, needle)
  expect(eng.ran()).toBe(3)
})

test('P-ACM-22: exact vendor product names and cancel-with-delete save', async ($, on) => {
  const eng = engine(on)
  for (const line of [
    'Take the deposit through Stripe Checkout',
    'Send the refund link from the Stripe Billing Portal',
    'Cancel a waitlist spot (the app calls it delete)',
    'M2: Payment provider',
  ]) {
    const r = await $.tool.call({ tool: TOOL, id: 'p-acm-22', summary: line })
    expect(r.isError).toBeUndefined()
  }
  expect(eng.ran()).toBe(4)
})

test('P-ACM-22 terms pass on other projects', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: TOOL, id: 'P-ACM-25', summary: 'Clinic appointments paid by Stripe; delete the slot' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('P-ACM-22 milestones get the terms check', async ($, on) => {
  const eng = engine(on)
  await warnsAndRuns($, eng, { tool: MS, project: 'P-ACM-22', name: 'M2: Stripe' }, 'payment provider')
})

test('a P-ACM-22 milestone update that names both its id and the project gets the vendor wording check', () => {
  const v = judge({ tool: 'mcp__claude_ai_Linear__save_milestone', id: 'M1: Discovery', project: 'P-ACM-22', description: 'Map the appointments per vendor' })
  expect(v && 'warns' in v ? (v.warns ?? []).join('\n') : '').toContain('"appointment" in waitlist text')
  expect(judge({ tool: 'mcp__claude_ai_Linear__save_milestone', id: 'M1: Discovery', project: 'P-ACM-25', description: 'Map the appointments per vendor' })).toBeUndefined()
})

const contentProblemsOf = (text: string) => contentProblems(text, false, TPL()).problems

test('a section that is not in the template ends the one above it', () => {
  const p = contentProblemsOf('## OPEN QUESTIONS\n- a?\n\n## Rollout\n- ACM-12 ships first')
  expect(p).toEqual([])
  expect(contentProblemsOf('## OPEN QUESTIONS\n- is ACM-12 first?').join()).toContain('ACM-12')
})

test('OPEN QUESTIONS: a product or standard name is no ticket id', () => {
  expect(contentProblemsOf('## OPEN QUESTIONS\n- Does GPT-4 or SHA-256 matter?')).toEqual([])
})
