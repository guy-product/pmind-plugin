import { expect, test } from 'claude-code/testing'
import * as tickets from '../tickets'

// The team keys come from config `ticketPrefixes`; these are made-up keys.
const KEYS = ['ACM', 'OPS', 'XY2']

test('ids count only under a configured team key; standard names pass', () => {
  const t = tickets.ticketTable({ ticketPrefixes: KEYS })
  const ids = (s: string) => s.match(tickets.ticketIdRx(t, 'g')) ?? []
  expect(ids('P-ACM-21, OPS-1203 and P-7; UTF-8, SHA-256, GPT-4, ISO-8601, CVE-2024, DEF-12')).toEqual(['P-ACM-21', 'OPS-1203', 'P-7'])
  expect(ids('see docs/OPS-12.md, https://x/#ACM-3, OPS-12-old and xOPS-4')).toEqual([])
  expect(ids('XY2-7')).toEqual(['XY2-7'])
})

test('PR numbers: #12 and up, PR 45, pull request 7; a #1 rank passes', () => {
  expect('see #123, PR 45 and pull request 7, rank #1'.match(tickets.prNumberRx('g'))).toEqual(['#123', 'PR 45', 'pull request 7'])
})

test('the table: a list, an object, a bare table; defaults; no keys never matches', () => {
  expect(tickets.ticketTable({ ticketPrefixes: ['acm', 'ACM', 'bad key', 7] })).toEqual({
    teamKeys: ['ACM'], projectPrefix: 'P', maxDigits: 6, prNumber: tickets.PR_NUMBER,
  })
  const obj = tickets.ticketTable({ ticketPrefixes: { teamKeys: ['ACM'], projectPrefix: 'PRJ', maxDigits: 3 } })
  expect(obj.projectPrefix).toBe('PRJ')
  expect('PRJ-ACM-12 ACM-1234 ACM-123'.match(tickets.ticketIdRx(obj, 'g'))).toEqual(['PRJ-ACM-12', 'ACM-123'])
  expect(tickets.ticketTable({ teamKeys: ['ACM'] }).teamKeys).toEqual(['ACM'])
  expect(tickets.ticketTable(KEYS).teamKeys).toEqual(KEYS)
  const none = tickets.ticketTable({})
  expect(none.teamKeys).toEqual([])
  expect('ACM-1 P-7'.match(tickets.ticketIdRx(none, 'g'))).toBe(null)
  expect(tickets.ticketIdSource(tickets.ticketTable({ ticketPrefixes: ['ACM'] }))).toBe(String.raw`(?:P-(?:(?:ACM)-)?|(?:ACM)-)\d{1,6}`)
})

test('the shape make_config writes: {projects, issues} gives the team keys and the project prefix', () => {
  const t = tickets.ticketTable({ ticketPrefixes: { projects: ['P-ACM-', 'P-XYZ-'], issues: ['ACM-', 'QRS-', 'bad key-'] } })
  expect([...t.teamKeys].sort()).toEqual(['ACM', 'QRS', 'XYZ'])
  expect(t.projectPrefix).toBe('P')
  expect(t.maxDigits).toBe(6)
  const ids = (s: string) => s.match(tickets.ticketIdRx(t, 'g')) ?? []
  expect(ids('ACM-12, P-XYZ-4, QRS-1 and P-9; UTF-8 and DEF-3 pass')).toEqual(['ACM-12', 'P-XYZ-4', 'QRS-1', 'P-9'])
  // The bare table reads the same; a project prefix other than P is taken from the first entry.
  expect(tickets.ticketTable({ issues: ['ACM-'] }).teamKeys).toEqual(['ACM'])
  const prj = tickets.ticketTable({ ticketPrefixes: { projects: ['PRJ-ACM-'], issues: [] } })
  expect(prj).toEqual({ teamKeys: ['ACM'], projectPrefix: 'PRJ', maxDigits: 6, prNumber: tickets.PR_NUMBER })
  // Only one half set still reads.
  expect(tickets.ticketTable({ ticketPrefixes: { issues: ['acm-'] } }).teamKeys).toEqual(['ACM'])
  expect(tickets.ticketTable({ ticketPrefixes: { projects: [], issues: [] } }).teamKeys).toEqual([])
})
