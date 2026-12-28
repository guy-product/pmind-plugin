import { expect, test } from 'claude-code/testing'
import { parseRows } from '../hooks/shared/checks'
import { configure, settingsOf } from '../hooks/settings'
import { codeOn } from '../hooks/register'
import { shapeWarns } from '../hooks/ask'
import { BRAIN, CONFIG, ROWS, setup, TOPS } from './fixture'

// The engine imposes no reply habit: a code check (colorful replies, A or B questions,
// bare lines and the rest) runs only when the brain's checks.json holds its row at that place.
// The fixture brain holds every row; a brain with the starter rows only holds none of these.

test('codeOn: a code check runs only with its row at the place', () => {
  setup()
  for (const id of ['colorful', 'bare-lines', 'greeting', 'save-offer']) expect(codeOn(id)).toBe(true)
  expect(codeOn('a-or-b', 'ask')).toBe(true)
  expect(codeOn('yes-no-ask', 'ask')).toBe(true)
  expect(codeOn('second-ask', 'reply')).toBe(false)

  const starter = parseRows({
    checks: [
      { id: 'draft-receipt', tiers: { reply: 'block' }, match: 'code', in: 'mods/reply-check', message: 'm', rule: 'CLAUDE.md § De-slop, the banlist', source: 't' },
    ],
  })
  configure(settingsOf({ ...CONFIG }, starter, BRAIN, TOPS))
  expect(codeOn('draft-receipt')).toBe(true)
  // A code row honours unlessConfig like a pattern row: De-slop on ask turns the receipt check off.
  const gated = parseRows({ checks: [{ ...starter[0], unlessConfig: { 'writing.deslop': ['on ask', 'on release'] } }] })
  for (const deslop of ['on ask', 'on release']) {
    configure(settingsOf({ ...CONFIG, writing: { deslop } }, gated, BRAIN, TOPS))
    expect([deslop, codeOn('draft-receipt')]).toEqual([deslop, false])
  }
  configure(settingsOf({ ...CONFIG, writing: { deslop: 'always' } }, gated, BRAIN, TOPS))
  expect(codeOn('draft-receipt')).toBe(true)
  configure(settingsOf({ ...CONFIG }, starter, BRAIN, TOPS))
  for (const id of ['colorful', 'bare-lines', 'greeting', 'save-offer']) expect(codeOn(id)).toBe(false)
  expect(codeOn('a-or-b', 'ask')).toBe(false)
  expect(codeOn('yes-no-ask', 'ask')).toBe(false)

  // The Other-line check and the Yes/No check turn on apart: a brain can hold one without the other.
  const otherOnly = parseRows({
    checks: [
      { id: 'a-or-b', tiers: { ask: 'warn' }, match: 'code', in: 'mods/reply-check', message: 'm', rule: 'CLAUDE.md § Questions', source: 't' },
    ],
  })
  configure(settingsOf({ ...CONFIG }, otherOnly, BRAIN, TOPS))
  expect(codeOn('a-or-b', 'ask')).toBe(true)
  expect(codeOn('yes-no-ask', 'ask')).toBe(false)
  const yesNo = { questions: [{ question: 'Push it?', options: [{ label: 'Yes' }, { label: 'No' }] }] }
  expect(shapeWarns(yesNo, true, undefined).map(w => w.id)).toEqual(['yes-no-ask', 'a-or-b'])
  expect(shapeWarns(yesNo, true, undefined).filter(w => codeOn(w.id, 'ask')).map(w => w.id)).toEqual(['a-or-b'])
  configure(settingsOf({ ...CONFIG }, ROWS, BRAIN, TOPS))
})
