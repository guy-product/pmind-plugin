import type { On } from 'claude-code'
import { expect, test, type Engine } from 'claude-code/testing'
import { BLOCK_TIER, blocks, tierIdOf } from '../hooks/tiers'
import { BLOCK_ROWS } from '../hooks/vocab'
import { ROW_ID } from '../hooks/notes'
import { findDraftReceipt, type ReceiptFs, type Turn } from '../hooks/reply'
import { sha256Hex as sha256 } from '../hooks/shared/checks'
import { BRAIN, HOME, ROWS, mountBrain } from './fixture'

// The block tier is exactly BLOCK_TIER (em dash, spaced hyphen, a word ruled out with blocks: true,
// a bare ticket id and its what's-open twin open-ids, the de-slop receipt before a yes) plus
// draft-receipt. Everything else warns.
// tests/tier_rows.py holds a brain's merged checks.json to the same list.

test('the block tier is exactly those five checks plus draft-receipt', () => {
  expect([...BLOCK_TIER].sort()).toEqual(['banned-word', 'bare ticket id', 'deslop', 'draft-receipt', 'em-dash', 'open-ids', 'spaced-hyphen'])
  expect([...BLOCK_ROWS].sort()).toEqual(['bare-ticket-id', 'draft-receipt', 'em-dash', 'never-words', 'vocab-ruled-out'])
})

test('every code check outside the tier warns, and the rows that block map into the tier', () => {
  const codeBlocks = Object.keys(ROW_ID).filter(blocks).sort()
  expect(codeBlocks).toEqual(['deslop', 'draft-receipt', 'open-ids'])
  for (const r of ROWS) {
    if (r.tiers.reply !== 'block') continue
    expect(BLOCK_ROWS.has(r.id)).toBe(true)
    expect(blocks(tierIdOf(r.id, r.group ?? ''))).toBe(true)
  }
  // A warn row of a block id stays a warn (vocab rows with blocks: false).
  expect(ROWS.some(r => r.id === 'vocab-ruled-out' && r.tiers.reply === 'warn')).toBe(true)
})

test("the template's never-words row blocks as a banned word, like its alias vocab-ruled-out", () => {
  expect(tierIdOf('never-words', '')).toBe('banned-word')
  expect(tierIdOf('vocab-ruled-out', '')).toBe('banned-word')
  expect(BLOCK_ROWS.has('never-words')).toBe(true)
})

// draft-receipt, keyed on ship.py receipts (<receiptsDir>/<sha>.json, scripts/checks/SCHEMA.md).
const DIR = `${HOME}/.claude/deslop-receipts`
const DRAFT_FILE = `${BRAIN}/drafts/2026-11-29-post.md`
const BODY = 'Reminder emails ship for every booking this cycle, and teams can turn them off.'
const LINE2 = 'Second line of the post for the team, with the date it goes out.'
const FILE_TEXT = `---\nkind: post\n---\n\n${BODY}\n${LINE2}\n`
const store = (files: Record<string, string>): ReceiptFs => ({
  read: async p => files[p],
  list: async d => Object.keys(files).filter(f => f.startsWith(`${d}/`) && !f.slice(d.length + 1).includes('/')).map(f => ({ name: f.slice(d.length + 1), mtimeMs: 1 })),
})
const shipReceipt = async (text: string, file: string) => {
  const sha = await sha256(text)
  return { [`${DIR}/${sha}.json`]: JSON.stringify({ sha, file, kind: 'post', at: '2026-11-29T10:00:00Z', checks: {} }) }
}
const T = (answer: string, extra: Partial<Turn> = {}): Turn => ({ answer, tools: [], ...extra })
const read = { tool: 'Read', input: { file_path: DRAFT_FILE }, ok: true }

test('draft-receipt: text quoted from a drafts file with no receipt for its current sha is a hit', async () => {
  const answer = `Here is the post:\n\n\`\`\`text\n${BODY}\n\`\`\``
  const h = await findDraftReceipt(T(answer, { tools: [read] }), store({ [DRAFT_FILE]: FILE_TEXT }), DIR)
  expect(h).toEqual({ check: 'draft-receipt', quote: 'drafts/2026-11-29-post.md', detail: 'quote' })
  // The reply names the file instead of a tool reading it.
  expect((await findDraftReceipt(T(`From drafts/2026-11-29-post.md:\n\n> ${BODY}\n> ${LINE2}`), store({ [DRAFT_FILE]: FILE_TEXT }), DIR))?.detail).toBe('quote')
})

test('draft-receipt: a receipt for the current sha passes; one for an older text does not', async () => {
  const answer = `Here is the post:\n\n\`\`\`text\n${BODY}\n\`\`\``
  const ok = await shipReceipt(FILE_TEXT, 'drafts/2026-11-29-post.md')
  expect(await findDraftReceipt(T(answer, { tools: [read] }), store({ [DRAFT_FILE]: FILE_TEXT, ...ok }), DIR)).toBeUndefined()
  const old = await shipReceipt(FILE_TEXT.replace('this cycle', 'next cycle'), 'drafts/2026-11-29-post.md')
  expect((await findDraftReceipt(T(answer, { tools: [read] }), store({ [DRAFT_FILE]: FILE_TEXT, ...old }), DIR))?.detail).toBe('quote')
})

test('draft-receipt: two text options offered for a pick need a receipt each', async () => {
  const A = 'Option one says reminder emails ship for every booking this cycle for every team.'
  const B = 'Option two says teams can turn reminders off per calendar and pick the send time.'
  const answer = `\`\`\`text\n${A}\n\`\`\`\n\n\`\`\`text\n${B}\n\`\`\`\n\nWhich one do you prefer?`
  expect((await findDraftReceipt(T(answer), store({}), DIR))?.detail).toBe('pick')
  const both = { ...(await shipReceipt(A, 'x')), ...(await shipReceipt(B, 'x')) }
  expect(await findDraftReceipt(T(answer), store(both), DIR)).toBeUndefined()
  // No pick asked, or one block only: no hit.
  expect(await findDraftReceipt(T(answer.replace('Which one do you prefer?', 'Both are in the brain.')), store({}), DIR)).toBeUndefined()
})

test('draft-receipt: a drafts file the reply does not quote, or no outbound text, is no hit', async () => {
  expect(await findDraftReceipt(T('Edited `drafts/2026-11-29-post.md`.', { tools: [read] }), store({ [DRAFT_FILE]: FILE_TEXT }), DIR)).toBeUndefined()
  const other = 'A different paragraph about the pricing page that is not in the draft at all, for sure.'
  expect(await findDraftReceipt(T(`\`\`\`text\n${other}\n\`\`\``, { tools: [read] }), store({ [DRAFT_FILE]: FILE_TEXT }), DIR)).toBeUndefined()
})

// The Stop hook: draft-receipt blocks once; the corrected reply is never blocked again.
const world = (on: On, files: Record<string, string>) => {
  mountBrain(on, files)
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({ additionalContext: ['from beneath'] }))
  on('classic.Stop', () => ({}))
  on('tool.call', () => ({ result: { ok: true } }))
}
const stop = ($: Engine, last: string) =>
  $.classic.Stop({ hook_event_name: 'Stop', stop_hook_active: false, session_id: 's', transcript_path: '/t', cwd: '/c', last_assistant_message: last } as never) as Promise<{ block?: string }>

test('hook: draft text with no receipt blocks the Stop once and logs a block fire with its rule', async ($, on) => {
  const files: Record<string, string> = { [DRAFT_FILE]: FILE_TEXT }
  world(on, files)
  await $.classic.UserPromptSubmit({ prompt: 'show me the post' })
  await $.tool.call({ tool: 'Read', file_path: DRAFT_FILE } as never)
  const answer = `## Post\n\n\`\`\`text\n${BODY}\n\`\`\``
  const r = await stop($, answer)
  expect(r.block).toContain('no ship.py receipt for its current text')
  expect((await stop($, answer)).block).toBeUndefined()
  const log = files[`${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`]!.trim().split('\n').map(l => JSON.parse(l))
  expect(log.find(l => l.check === 'draft-receipt')).toMatchObject({ mod: 'reply-check', answer: 'block', rule: 'person/rules/writing/voice.md § De-slop' })
})

test('hook: a warn-tier hit never blocks the Stop and logs a warn fire', async ($, on) => {
  const files: Record<string, string> = {}
  world(on, files)
  await $.classic.UserPromptSubmit({ prompt: 'what is next' })
  expect((await stop($, 'Done. Want me to push it?')).block).toBeUndefined()
  const log = files[`${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`]!.trim().split('\n').map(l => JSON.parse(l))
  expect(log.find(l => l.check === 'save-offer')).toMatchObject({ answer: 'warn', rule: 'person/rules/general/how-i-work.md § Commit without asking' })
})
