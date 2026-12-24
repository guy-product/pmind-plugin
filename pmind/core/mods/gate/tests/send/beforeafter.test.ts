import { expect } from 'claude-code/testing'
import { test, FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'
import { PRD_TEMPLATE } from '../send-fixture'
import { templateOf, templateSections } from '../../hooks/send/prd-check'

useConfig(FIXTURE)
const TPL = () => templateOf(templateSections(PRD_TEMPLATE))

import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { beforeAfterPairs, unlistedChanges } from '../../hooks/send/ticket-checks'
import { sha256Hex } from '../../hooks/shared/checks'


// BEFORE/AFTER drafts.
// A live line listed under BEFORE in a draft written today, saved as its AFTER,
// passes the owner-lines check; anything else still asks.

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const SCRIPT = `${BRAIN}/scripts/guard-hook.sh`
const STATE = `${HOME}/.claude/state/gate`
const SAVE_PROJECT = 'mcp__plugin_productivity_linear__save_project'
const GET_PROJECT = 'mcp__plugin_productivity_linear__get_project'

const NOW = new Date(2026, 9, 22, 11, 30, 0).getTime()
const YESTERDAY = new Date(2026, 9, 21, 11, 30, 0).getTime()

function engine(on: On) {
  const files = new Map<string, { text: string; mtimeMs: number }>()
  files.set(`${STATE}/ticket-reads-s1.json`, { text: JSON.stringify({ groups: [] }), mtimeMs: NOW })
  // Every folder above a file, with its direct children.
  const children = (dir: string) => {
    const out = new Map<string, 'file' | 'dir'>()
    for (const p of files.keys()) {
      if (!p.startsWith(`${dir}/`)) continue
      const rest = p.slice(dir.length + 1)
      const i = rest.indexOf('/')
      out.set(i < 0 ? rest : rest.slice(0, i), i < 0 ? 'file' : 'dir')
    }
    return out
  }
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('clock.now', () => ({ value: NOW }))
  // The engine hands fs hooks native paths: on Windows a home path arrives as a drive path with
  // backslashes. Compare with slashes and no drive letter (same as register.test.ts).
  const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) || children(norm(e.path)).size > 0 || norm(e.path) === SCRIPT }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))!.text } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => (files.set(norm(e.path), { text: e.text, mtimeMs: NOW }), { value: undefined }))
  on('fs.list', (_, e) => ({
    value: [...children(norm(e.path))].map(([name, kind]) => ({
      name,
      kind,
      size: 1,
      mtimeMs: kind === 'file' ? files.get(`${norm(e.path)}/${name}`)!.mtimeMs : 0,
      isLink: false,
    })),
  }))
  on('session.id', () => ({ value: 's1' }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('classic.UserPromptSubmit', () => ({}))
  on('classic.PostToolUse', () => ({}))
  const asked: string[] = []
  on('tool.check', async (_, e, next) => {
    const v = (await next(e)) as { decision?: string; reason?: string }
    // prd-check also asks on these PRD saves (template, source check). Its asks are allowed and
    // not counted: these tests check the ticket guard's own.
    if (v?.decision === 'ask' && (v.reason ?? '').startsWith('prd-check [')) return { decision: 'allow' } as never
    if (v?.decision === 'ask') asked.push(v.reason ?? '')
    return v as never
  })
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny' } }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  // A draft with its ship.py receipt: the send door denies ticket text from a draft with none.
  const draft = async (path: string, text: string, mtimeMs = NOW) => {
    files.set(`${BRAIN}/drafts/${path}`, { text, mtimeMs })
    const sha = await sha256Hex(text)
    files.set(`${HOME}/.claude/deslop-receipts/${sha}.json`, { text: JSON.stringify({ sha, file: `drafts/${path}`, kind: 'linear', at: '', checks: {} }), mtimeMs })
  }
  return { asked, ran: () => ran, draft }
}

// A sample project's lines.
const OLD_WHAT = 'Each room keeps a fixed 10 minute gap after every booking.'
const NEW_WHAT = 'Each room owner picks a gap of 0, 5, 10 or 15 minutes after every booking.'
const OLD_SC = '* No room can be booked back to back'
const NEW_SC = '* No two bookings in one room sit closer than the gap its owner picked'
const LIVE = `## WHAT\n\n${OLD_WHAT}\n\n## SUCCESS CRITERIA\n\n${OLD_SC}\n* The gap shows grey on the room calendar`
const DRAFT = `# P-ACM-24 room buffers after the pilot feedback, 2026-10-22

## 1. Buffer length, WHAT and SUCCESS CRITERIA
BEFORE (WHAT)
${OLD_WHAT}
AFTER
${NEW_WHAT}

BEFORE (SUCCESS CRITERIA)
${OLD_SC}
AFTER
${NEW_SC}

## 3. Second milestone
BEFORE name: M2 Fixed buffer
BEFORE description: Every room blocks 10 minutes after each booking.
Pilot studios asked for shorter gaps on small rooms.
AFTER name: M2 Buffer picker per room
AFTER description: Room owners choose the gap from a menu on the room page.
`

const readLive = ($: Engine) =>
  $.classic.PostToolUse({
    tool_name: GET_PROJECT,
    tool_input: { query: 'P-ACM-24' },
    tool_response: [{ type: 'text', text: JSON.stringify({ id: 'P-ACM-24', uuid: 'u-24', name: 'Room buffers', description: LIVE }) }],
    tool_use_id: 'r1',
  } as never)

const patch = (pairs: [string, string][]) => ({
  tool: SAVE_PROJECT,
  id: 'P-ACM-24',
  patch: pairs.map(([old_string, new_string]) => ({ op: 'replace', old_string, new_string })),
})

test('a change listed in a BEFORE/AFTER draft from today runs without asking', async ($, on) => {
  const eng = engine(on)
  await eng.draft('2026-10-22-room-buffers-pilot/README.md', DRAFT)
  await readLive($)
  const r = await $.tool.call(patch([[OLD_WHAT, NEW_WHAT], [OLD_SC, NEW_SC]]) as never)
  expect(eng.asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('a full description save that matches the draft runs too', async ($, on) => {
  const eng = engine(on)
  await eng.draft('2026-10-22-room-buffers-pilot/README.md', DRAFT)
  await readLive($)
  const r = await $.tool.call({ tool: SAVE_PROJECT, id: 'P-ACM-24', description: LIVE.replace(OLD_WHAT, NEW_WHAT).replace(OLD_SC, NEW_SC) } as never)
  expect(eng.asked).toHaveLength(0)
  expect(r.isError).toBeUndefined()
})

test('a change in no draft still asks, naming the line', async ($, on) => {
  const eng = engine(on)
  await eng.draft('2026-10-22-room-buffers-pilot/README.md', DRAFT)
  await readLive($)
  const r = await $.tool.call(patch([['* The gap shows grey on the room calendar', '* The gap shows on the room calendar']]) as never)
  expect(r.isError).toBe(true)
  expect(eng.asked).toHaveLength(1)
  expect(eng.asked[0]).toContain('changes or drops 1 line(s)')
  expect(eng.asked[0]).toContain('The gap shows grey on the room calendar')
})

test('near misses still ask: other new text, one unlisted line, a draft from yesterday', async ($, on) => {
  const eng = engine(on)
  await eng.draft('2026-10-22-room-buffers-pilot/README.md', DRAFT)
  await readLive($)
  // BEFORE matches, but the save writes something other than the AFTER.
  const other = await $.tool.call(patch([[OLD_WHAT, 'Gaps are set per studio.']]) as never)
  expect(other.isError).toBe(true)
  // One listed change plus one unlisted change: the whole save asks.
  await readLive($)
  const mixed = await $.tool.call(patch([[OLD_WHAT, NEW_WHAT], ['* The gap shows grey on the room calendar', '* The gap shows']]) as never)
  expect(mixed.isError).toBe(true)
  expect(eng.asked).toHaveLength(2)
  expect(eng.asked[1]).toContain('changes or drops 2 line(s)')
})

test('a BEFORE/AFTER draft not written today does not count', async ($, on) => {
  const eng = engine(on)
  await eng.draft('2026-10-21-old/README.md', DRAFT, YESTERDAY)
  await readLive($)
  const r = await $.tool.call(patch([[OLD_WHAT, NEW_WHAT]]) as never)
  expect(r.isError).toBe(true)
  expect(eng.asked).toHaveLength(1)
})

test('beforeAfterPairs: block, labelled and inline markers pair by label', () => {
  const pairs = beforeAfterPairs(DRAFT)
  expect(pairs).toHaveLength(4)
  expect(pairs[0]).toEqual({ before: [OLD_WHAT], after: [NEW_WHAT] })
  expect(pairs[1]!.before).toEqual([OLD_SC.slice(2)])
  expect(pairs[2]).toEqual({ before: ['M2 Fixed buffer'], after: ['M2 Buffer picker per room'] })
  expect(pairs[3]!.before).toEqual(['Every room blocks 10 minutes after each booking.'])
  // Case and punctuation count: a near copy is not listed.
  const call = patch([[OLD_WHAT, NEW_WHAT]])
  expect(unlistedChanges([OLD_WHAT.toLowerCase()], call, pairs)).toEqual([OLD_WHAT.toLowerCase()])
  expect(unlistedChanges([OLD_WHAT], call, pairs)).toEqual([])
})
