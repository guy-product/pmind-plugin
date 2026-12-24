import type { On } from 'claude-code'
import { expect, mock, test, type Engine } from 'claude-code/testing'
import { STOP_HEAD, STOP_TAIL, stopBlockText, stopLine } from '../hooks/tiers'
import { mountBrain } from './fixture'

// The reply and wording checks run once before a reply goes out. The Stop hook checks the finished
// reply and, on a block-tier hit, blocks the stop with the fix list; the next-prompt note is only
// the fallback.

const world = (on: On, beneath: { block?: string } = {}) => {
  // No brain here: the word lists do not load, the em dash and spaced hyphen counts still run.
  mountBrain(on)
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({ additionalContext: ['from beneath'] }))
  on('classic.Stop', () => beneath)
  on('tool.call', () => ({ result: { ok: true } }))
}

const CLEAN = '## Done\n\nThe pane now shows the `[short ask, who]` label.'
const RESUME = '## Next\n\nOpen a new tab and run `claude --continue`.'
// A block-tier break (BLOCK_TIER, hooks/tiers.ts): a bare ticket id. RESUME (restart-ask) only warns.
const BARE = '## Done\n\nPushed `x` to OPS-799 next.'
const DASH = `## Done

The pane is fixed ${String.fromCharCode(0x2014)} the label shows.`

const stop = ($: Engine, last: string | undefined, extra: Record<string, unknown> = {}) =>
  $.classic.Stop({
    hook_event_name: 'Stop',
    stop_hook_active: false,
    session_id: 's',
    transcript_path: '/t',
    cwd: '/c',
    ...(last === undefined ? {} : { last_assistant_message: last }),
    ...extra,
  } as never) as Promise<{ block?: string }>
const done = ($: Engine, answer: string) =>
  $.turn.complete({ answer, durationMs: 1, isAborted: false, turnId: 't1', reason: 'answer' })
const prompt = ($: Engine, text = 'next') => $.classic.UserPromptSubmit({ prompt: text })
const notes = (ctx: readonly string[] | undefined) => (ctx ?? []).filter(c => /^(REPLY|VOCAB)-CHECK/.test(c))

test('pass: a clean reply stops with no block and the next prompt carries no note', async ($, on) => {
  world(on)
  await prompt($, 'fix the pane')
  const r = await stop($, CLEAN)
  expect(r.block).toBeUndefined()
  await done($, CLEAN)
  const next = await prompt($)
  expect(next.additionalContext).toEqual(['from beneath'])
})

test('block: a reply that breaks a block-tier rule is sent back once with the fix list, and no next-prompt note', async ($, on) => {
  world(on)
  await prompt($, 'how do I pick it up later')
  const r = await stop($, BARE)
  expect(r.block).toBeDefined()
  expect(r.block!.startsWith(STOP_HEAD)).toBe(true)
  expect(r.block).toContain('VOCAB-CHECK: the reply you just wrote had')
  expect(r.block).toContain('OPS-799')
  expect(r.block!.endsWith(STOP_TAIL)).toBe(true)
  expect(r.block).not.toContain('from the next reply')
  // The corrected reply's Stop passes: the check runs once per turn.
  const again = await stop($, CLEAN, { stop_hook_active: true })
  expect(again.block).toBeUndefined()
  await done($, CLEAN)
  const next = await prompt($)
  expect(notes(next.additionalContext)).toEqual([])
  // A new turn is checked again.
  expect((await stop($, BARE)).block).toBeDefined()
})

// The corrected reply is checked too. Its
// hits never block (no Stop loop); they ride on the next prompt.
test('after a block, the corrected reply is checked: no second block, its hits go on the next prompt', async ($, on) => {
  world(on)
  await prompt($, 'how do I pick it up later')
  expect((await stop($, BARE)).block).toBeDefined()
  const again = await stop($, DASH, { stop_hook_active: true })
  expect(again.block).toBeUndefined()
  // A third Stop in the same turn is not checked again.
  expect((await stop($, RESUME, { stop_hook_active: true })).block).toBeUndefined()
  await done($, DASH)
  const next = await prompt($)
  const got = notes(next.additionalContext)
  expect(got).toHaveLength(1)
  expect(got[0]).toContain('VOCAB-CHECK: your last reply had')
  expect(next.additionalContext).toContain('from beneath')
  // The note goes out once.
  expect(notes((await prompt($)).additionalContext)).toEqual([])
})

test('after a block, a clean corrected reply leaves no note', async ($, on) => {
  world(on)
  await prompt($, 'how do I pick it up later')
  expect((await stop($, BARE)).block).toBeDefined()
  expect((await stop($, CLEAN, { stop_hook_active: true })).block).toBeUndefined()
  await done($, CLEAN)
  expect(notes((await prompt($)).additionalContext)).toEqual([])
})

test('a reply-check hit on the corrected reply goes on the next prompt too', async ($, on) => {
  world(on)
  await prompt($, 'fix the pane')
  expect((await stop($, DASH)).block).toBeDefined()
  expect((await stop($, RESUME, { stop_hook_active: true })).block).toBeUndefined()
  await done($, RESUME)
  expect(notes((await prompt($)).additionalContext).join('\n')).toContain('REPLY-CHECK: your last reply broke')
})

test('block: the wording check (em dash) is in the fix list too', async ($, on) => {
  world(on)
  await prompt($, 'fix the pane')
  const r = await stop($, DASH)
  expect(r.block).toContain('VOCAB-CHECK: the reply you just wrote had')
  expect(r.block).toContain('an em dash: rewrite the sentence without it (rule company/CLAUDE.md § Writing)')
})

test('a block from a hook beneath goes out with the fix list', async ($, on) => {
  world(on, { block: 'ticket-guard: search all teams first' })
  await prompt($, 'is there a ticket')
  const r = await stop($, BARE)
  expect(r.block!.startsWith('ticket-guard: search all teams first\n\n' + STOP_HEAD)).toBe(true)
})

test('a subagent stop passes unchecked', async ($, on) => {
  world(on)
  const r = await stop($, RESUME, { agent_id: 'a1' })
  expect(r.block).toBeUndefined()
})

test('fallback: a Stop with no reply text runs no check, so the next prompt gets the note as before', async ($, on) => {
  world(on)
  await prompt($, 'how do I pick it up later')
  expect((await stop($, undefined)).block).toBeUndefined()
  await done($, RESUME)
  const next = await prompt($)
  expect(notes(next.additionalContext).join('\n')).toContain('REPLY-CHECK: your last reply broke')
})

test('stopLine rewords a next-prompt note for the reply just written', () => {
  expect(stopLine('VOCAB-CHECK: your last reply used "spine" (say: core). Use the plain word from now on; do not apologise or re-send the last reply over it.'))
    .toBe('VOCAB-CHECK: the reply you just wrote used "spine" (say: core). Use the plain word.')
  expect(stopBlockText(['REPLY-CHECK: your last reply broke a rule. (1) x. Do it right from the next reply; do not apologise or re-send the last reply over it.']))
    .toBe([STOP_HEAD, 'REPLY-CHECK: the reply you just wrote broke a rule. (1) x.', STOP_TAIL].join('\n'))
})

test('block: a whats-open reply with ids gets the open-ids note once, not VOCAB-CHECK bare ticket id too', async ($, on) => {
  world(on)
  await prompt($, "what's open")
  const r = await stop($, '## Waiting on you\n\n1. Reply to Pat on the summary, OPS-799, PR #2417')
  expect(r.block).toContain('Give the title instead of the id')
  expect(r.block).toContain('OPS-799')
  expect(r.block).not.toContain('bare ticket id')
})

test('block: outside a whats-open turn a bare id still gets VOCAB-CHECK bare ticket id', async ($, on) => {
  world(on)
  await prompt($, 'fix the pane')
  const r = await stop($, '## Done\n\nPushed `x` to OPS-799 next.')
  expect(r.block).toContain('bare ticket id')
  expect(r.block).not.toContain('Give the title instead of the id')
})

// A prompt the owner queues while the turn runs must not reset the turn, so the corrected reply
// after a block is not blocked again and the turn keeps the first prompt.
test('a prompt queued mid-turn keeps the turn state: no second block, the first prompt still read', async ($, on) => {
  world(on)
  await prompt($, 'how do I pick it up later')
  expect((await stop($, BARE)).block).toBeDefined()
  // Queued while the corrected reply is being written.
  await prompt($, 'also check the pane')
  const again = await stop($, BARE, { stop_hook_active: true })
  expect(again.block).toBeUndefined()
  await done($, BARE)
  // The turn's prompt was kept: a tighten ask queued mid-turn does not stand in for it. The
  // word-count check warns, so its note rides on the next prompt.
  await prompt($, 'tighten the intro')
  await prompt($, 'next')
  const r = await stop($, 'Tightened the intro in `drafts/a.md`.')
  expect(r.block).toBeUndefined()
  await done($, 'Tightened the intro in `drafts/a.md`.')
  // After the turn ends a new prompt is a new turn, checked again.
  const after = await prompt($, 'fix the pane')
  expect(notes(after.additionalContext).join('\n')).toContain('tighten')
  expect((await stop($, BARE)).block).toBeDefined()
})

// Warn tier: only BLOCK_TIER
// checks block the Stop; the rest go on the next prompt as context Claude reads.
const PLAIN = `The pane now shows the label. ${Array.from({ length: 45 }, () => 'pane').join(' ')}.`

test('warn: a no-color reply over 40 words does not block; its note rides on the next prompt', async ($, on) => {
  world(on)
  await prompt($, 'fix the pane')
  const r = await stop($, PLAIN)
  expect(r.block).toBeUndefined()
  await done($, PLAIN)
  const next = await prompt($)
  expect(notes(next.additionalContext).join('\n')).toContain('no heading, code span or fenced block')
  expect(next.additionalContext).toContain('from beneath')
  // Once only.
  expect(notes((await prompt($)).additionalContext)).toEqual([])
})

test('warn: a restart-ask (claude --continue) does not block; it is a next-prompt note', async ($, on) => {
  world(on)
  await prompt($, 'how do I pick it up later')
  expect((await stop($, RESUME)).block).toBeUndefined()
  await done($, RESUME)
  expect(notes((await prompt($)).additionalContext).join('\n')).toContain('REPLY-CHECK: your last reply broke')
})

test('block tier: an em dash still blocks the Stop', async ($, on) => {
  world(on)
  await prompt($, 'fix the pane')
  const r = await stop($, DASH)
  expect(r.block).toBeDefined()
  expect(r.block!.startsWith(STOP_HEAD)).toBe(true)
  expect(r.block).toContain('em dash')
})

// A warn note only adds context Claude reads: the owner's prompt is never blocked, asked or held.
test('warn: the next prompt carries the note as additionalContext only, never a block, decision or ask', async ($, on) => {
  world(on)
  await prompt($, 'fix the pane')
  expect((await stop($, PLAIN)).block).toBeUndefined()
  await done($, PLAIN)
  const next = (await prompt($, 'thanks, next one')) as Record<string, unknown>
  expect(notes(next.additionalContext as string[]).length).toBeGreaterThan(0)
  expect(Object.keys(next).sort()).toEqual(['additionalContext'])
})
