import { expect } from 'claude-code/testing'
import { test } from '../fixture'
import { addedText, agendaProblems, contributionsProblems, isOneOnOneAgenda, summaryProblems, noteShapeWarn } from '../../hooks/brain-guard/schema-notes'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

const B = '/Users/me/Projects/team-brain'

test('contributions: who asked, which dev, talk verbs and date trails warn', () => {
  const p = contributionsProblems(
    "- Added waitlists for Hooli once Casey requested them\n- Jordan pushed the fix\n- Set direction on billing\n- Live 2026-03-01, then 2026-03-04, then 2026-03-09",
  )
  expect(p.join(' ')).toContain('Casey requested')
  expect(p.join(' ')).toContain('Jordan pushed')
  expect(p.join(' ')).toContain('Set direction')
  expect(p.join(' ')).toContain('3 dates')
})

test('contributions near-miss: what the owner did, one date, a link, prose lines', () => {
  expect(contributionsProblems('- Defined billing and took it to production, live in six days ([detail](x.md))')).toEqual([])
  expect(contributionsProblems('- Shipped room buffers between bookings, 2026-07-19')).toEqual([])
  expect(contributionsProblems('Casey requested items live in the detail file.')).toEqual([])
})

test('agenda: a 1:1 agenda missing a bucket warns; all three pass', () => {
  expect(isOneOnOneAgenda(`${B}/drafts/2026-11-12-sam-1on1-agenda.md`)).toBe(true)
  expect(isOneOnOneAgenda(`${B}/drafts/2026-11-12-ama-agenda.md`)).toBe(false)
  expect(agendaProblems('## What I need from Sam\n- x\n## Risks\n- y')[0]).toContain('What they need from me')
  expect(agendaProblems('## What I need from them\n## What they need from me\n## My questions')).toEqual([])
})

test('summary: 4 points discussed or a team heading warns', () => {
  expect(summaryProblems('## Points discussed\n- a\n- b\n- c\n- d\n## Decisions made\n- e')[0]).toContain('4 points')
  expect(summaryProblems('## Points discussed\n### Mobile\n- a').join(' ')).toContain('Mobile')
  expect(summaryProblems('## Points discussed\n- a\n- b\n## Decisions made\n- c\n- d\n- e\n- f')).toEqual([])
})

test('noteShapeWarn routes by path and reads the added text for contributions', () => {
  const c = noteShapeWarn(`${B}/knowledge/org/contributions.md`, { old_string: 'x', new_string: '- Jordan pushed it' }, 'whole file with Quinn asks')
  expect(c).toContain('Jordan pushed')
  expect(c).not.toContain('Casey requested')
  expect(noteShapeWarn(`${B}/knowledge/org/team.md`, { content: '- Quinn asks' }, '- Quinn asks')).toBeUndefined()
  expect(noteShapeWarn(`${B}/drafts/x.md`, {}, '## Points discussed\n- a\n- b\n- c\n- d')).toContain('knowledge/org/meeting-summary-template § Meeting summaries')
  expect(addedText({ edits: [{ new_string: 'a' }, { new_string: 'b' }] })).toBe('\n\na\nb')
})

test('noteShapeWarn reads the brain folder in any case, as Windows does', () => {
  const p = 'C:/Users/me/projects/Team-Brain/drafts/2026-11-12-sam-1on1-agenda.md'
  const w = noteShapeWarn(p, { content: 'x' }, '## What I need from Sam\n- x')
  expect(w).toContain('What they need from me')
  expect(w).not.toContain('C:/Users')
})
