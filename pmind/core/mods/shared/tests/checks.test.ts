import { expect, test } from 'claude-code/testing'
import {
  checksFor, checksHint, fireAnswer, loadChecks, parseRows, receiptFor, resetChecksCache, ruleOf, runChecks, scopedLines, sha256Hex,
} from '../checks'
import { fake } from './fake'

// The parity with lib.py runs in scripts/checks/parity.py (node on this same file); these are the
// TS-only cases: loading through $.fs, receipts, and the schema errors.

const R = 'rules/writing.md § Writing'
const DASH = String.fromCharCode(0x2014)
const rows = parseRows({
  checks: [
    { id: 'dash', group: 'em', tiers: { reply: 'block', ship: 'block' }, match: 'pattern', patterns: [DASH], scope: 'nocode', message: 'dash {match}', rule: R, source: 't' },
    { id: 'banned', tiers: { ship: 'block' }, match: 'words', words: ['synergy'], message: 'banned {match}', rule: R, source: 't' },
    { id: 'test-account', tiers: { send: 'block' }, match: 'words', configWords: 'testAccounts.id', scope: 'text', message: 'test account {match}', rule: null, noHome: 'test', source: 't' },
    { id: 'counts', tiers: { reply: 'warn' }, match: 'absent', patterns: ['[0-9]+ -> [0-9]+'], whenPrompt: 'tighten', message: 'no counts', rule: R, source: 't' },
    { id: 'long', tiers: { ship: 'warn' }, match: 'logic', logic: 'bulletWords', params: { ceiling: 3 }, message: '{match}', rule: R, source: 't' },
    { id: 'coded', tiers: { reply: 'warn' }, match: 'code', in: 'mods/reply-check', message: 'x', rule: R, source: 't' },
  ],
})

test('runChecks: tiers per place, scopes, words from config, absent, logic, code rows skipped', () => {
  const text = `a ${DASH} b synergy\n\`\`\`\nsynergy ${DASH}\n\`\`\`\n- one two three four\n9f00-aa`
  const config = { testAccounts: [{ id: '9f00-aa' }], checks: { banned: { rule: 'rules/words.md § Banned' } } }
  const ship = runChecks(rows, text, { place: 'ship', config })
  expect(ship.map(h => [h.id, h.line])).toEqual([['dash', 1], ['banned', 1], ['long', 5]])
  expect(ship[1]!.rule).toBe('rules/words.md § Banned')
  expect(ship[2]!.match).toBe('4 words')
  expect(runChecks(rows, text, { place: 'send', config }).map(h => [h.id, h.line, h.rule])).toEqual([['test-account', 6, null]])
  expect(runChecks(rows, text, { place: 'reply', prompt: 'please tighten', config }).map(h => [h.id, h.line])).toEqual([['dash', 1], ['counts', 0]])
  expect(runChecks(rows, text, { place: 'reply' }).map(h => h.id)).toEqual(['dash'])
})

test('scopedLines keeps line numbers and blanks code, quotes and blockquotes', () => {
  expect(scopedLines('a `x` b\n> q\n"said" it', 'plain')).toEqual(['a   b', '', '  it'])
  expect(scopedLines('~~~\nx', 'nocode')).toEqual(['', ''])
})

test('parseRows refuses a bad row', () => {
  const base = { id: 'x', tiers: { reply: 'warn' }, match: 'pattern', patterns: ['a'], message: 'm', rule: R, source: 's' }
  expect(() => parseRows({ checks: [{ ...base, id: 'Bad Id' }] })).toThrow()
  expect(() => parseRows({ checks: [{ ...base, tiers: { reply: 'ask' } }] })).toThrow()
  expect(() => parseRows({ checks: [{ ...base, patterns: ['('] }] })).toThrow()
  expect(() => parseRows({ checks: [{ ...base, rule: null }] })).toThrow()
  expect(() => parseRows({ checks: [base, base] })).toThrow()
  expect(parseRows({ checks: [base, { ...base, group: 'b' }] })).toHaveLength(2)
})

test('loadChecks reads checks.json next to the config, [] when missing; helpers', async () => {
  resetChecksCache()
  const w = fake()
  expect(await loadChecks(w.$, { dir: '/brain' })).toEqual([])
  w.files.set('/brain/checks.json', JSON.stringify({ checks: [rows[0]] }))
  resetChecksCache()
  const got = await loadChecks(w.$, { dir: '/brain/' })
  expect(got.map(r => r.id)).toEqual(['dash'])
  expect(checksFor(rows, 'send').map(r => r.id)).toEqual(['test-account'])
  expect(ruleOf(rows[2]!, {})).toBe(null)
  expect(fireAnswer('report')).toBe('allow')
  expect(fireAnswer('ask')).toBe('ask')
})

test('receiptFor finds a receipt by the sha of the text', async () => {
  const w = fake()
  const sha = await sha256Hex('hello\n')
  expect(sha).toBe('5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03')
  expect(await receiptFor(w.$, '/r', sha)).toBeUndefined()
  w.files.set(`/x/${sha}.json`, JSON.stringify({ sha, file: 'drafts/x.md' }))
  expect((await receiptFor(w.$, '/x/', sha))?.file).toBe('drafts/x.md')
  w.files.set(`/x/${'0'.repeat(64)}.json`, JSON.stringify({ sha: 'other' }))
  expect(await receiptFor(w.$, '/r', '0'.repeat(64))).toBeUndefined()
  expect(await receiptFor(w.$, '/r', 'not-a-sha')).toBeUndefined()
})

test('whenConfig and unlessConfig gate a row on the owner settings; the em dash setting is one', () => {
  const gated = parseRows({
    checks: [
      { id: 'em-dash', group: 'emdash', tiers: { reply: 'block' }, match: 'pattern', patterns: [DASH], scope: 'nocode', whenConfig: { 'writing.emDashes': ['zero'] }, message: 'dash', rule: R, source: 't' },
      { id: 'em-dash', group: 'emdash-avoid', tiers: { reply: 'warn' }, match: 'pattern', patterns: [DASH], scope: 'nocode', whenConfig: { 'writing.emDashes': ['avoid'] }, message: 'dash', rule: R, source: 't' },
      { id: 'emoji', tiers: { reply: 'block' }, match: 'pattern', patterns: ['!'], unlessConfig: { 'writing.emoji': ['allowed'] }, message: 'e', rule: R, source: 't' },
    ],
  })
  const text = `a ${DASH} b!`
  const got = (writing?: Record<string, unknown>) =>
    runChecks(gated, text, { place: 'reply', config: writing === undefined ? undefined : { writing } }).map(h => `${h.group || h.id}:${h.answer}`)
  expect(got()).toEqual(['emoji:block'])
  expect(got({ emDashes: 'allowed' })).toEqual(['emoji:block'])
  expect(got({ emDashes: 'Avoid' })).toEqual(['emdash-avoid:warn', 'emoji:block'])
  expect(got({ emDashes: 'zero', emoji: 'allowed' })).toEqual(['emdash:block'])
  expect(() => parseRows({ checks: [{ ...gated[0], whenConfig: { 'writing.emDashes': [] } }] })).toThrow()
  expect(() => parseRows({ checks: [{ ...gated[2], unlessConfig: 'writing.emoji' }] })).toThrow()
})

test('checksHint: says when the merged file is missing or does not parse, and nothing when it is fine', async () => {
  const w = fake()
  expect(await checksHint(w.$, { dir: '/brain' }, 'm')).toContain('no checks.json')
  w.files.set('/brain/checks.json', '{')
  expect(await checksHint(w.$, { dir: '/brain' }, 'm')).toContain('does not parse')
  w.files.set('/brain/checks.json', JSON.stringify({ checks: [] }))
  expect(await checksHint(w.$, { dir: '/brain' }, 'm')).toBe('')
})
