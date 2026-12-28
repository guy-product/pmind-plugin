import { expect, test } from 'claude-code/testing'
import { fillOf, tokensOf, windowOf } from '../hooks/fill'
import { fillNote } from '../hooks/texts'
import { BRAIN, HOME, engine, key } from './world'

// context-fill: fake transcripts at 50, 61 and 71% of the 400k window. One note at warn (60%), one
// at critical (70%), each once per session; never on a subagent's prompt; back under 60% re-arms.

const T = `${HOME}/.claude/projects/p/s1.jsonl`
const assistant = (tokens: number, extra: Record<string, unknown> = {}) =>
  JSON.stringify({
    type: 'assistant',
    message: { model: 'claude-opus-5-5', usage: { input_tokens: 10, cache_creation_input_tokens: 1000, cache_read_input_tokens: tokens - 1010, output_tokens: 500 } },
    ...extra,
  })
const transcript = (...lines: string[]) => [JSON.stringify({ type: 'user', message: { content: 'hi' } }), ...lines].join('\n') + '\n'
const at = (pct: number) => transcript(assistant(10_000), assistant((400_000 * pct) / 100))
const prompt = (extra: Record<string, unknown> = {}) => ({ prompt: 'go on', session_id: 's1', transcript_path: T, ...extra })
const CONFIG = { brainRoot: '.' }

test('fillOf: the newest main-thread usage; sidechains, synthetic records and junk are skipped; a compaction since means 0', () => {
  expect(fillOf(at(61))).toEqual({ tokens: 244_000, model: 'claude-opus-5-5' })
  expect(fillOf(transcript(assistant(244_000), assistant(5_000, { isSidechain: true }), '{bad json "usage"'))).toMatchObject({ tokens: 244_000 })
  expect(fillOf(transcript(assistant(244_000), JSON.stringify({ type: 'system', subtype: 'compact_boundary' })))).toEqual({ tokens: 0, compacted: true })
  expect(fillOf('')).toEqual({ tokens: 0 })
})

test('the window: config, then CLAUDE_CODE_AUTO_COMPACT_WINDOW, then 200k on older models, else 400k', () => {
  expect(tokensOf('1M')).toBe(1_000_000)
  expect(tokensOf('500k')).toBe(500_000)
  expect(tokensOf('x')).toBeUndefined()
  expect(windowOf(300_000, '500k', 'claude-opus-5-5')).toBe(300_000)
  expect(windowOf(undefined, '500k', 'claude-opus-5-5')).toBe(500_000)
  expect(windowOf(undefined, undefined, 'claude-sonnet-4-6')).toBe(200_000)
  expect(windowOf(undefined, undefined, 'claude-opus-5-5')).toBe(400_000)
})

const MB = 1024 * 1024
const row = (bytes: number) => JSON.stringify({ type: 'user', message: { content: 'x'.repeat(bytes) } })
test('a transcript past 4 MiB still gets the note, also with a pasted image after the last usage', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: { [T]: transcript(row(5 * MB), assistant(244_000)) } })
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext?.[1]).toBe(fillNote(1, 61, 244_000, 400_000, false, undefined))
  w.files[key(T)] = transcript(row(5 * MB), assistant(284_000), row(3 * MB))
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext?.[1]).toMatch(/^CONTEXT CRITICAL: 71% full/)
  // A compaction since: the older usage before it is not read as today's fill.
  w.files[key(T)] = transcript(assistant(300_000), row(5 * MB), JSON.stringify({ type: 'system', subtype: 'compact_boundary' }), row(3 * MB))
  expect((await $.classic.UserPromptSubmit(prompt({ session_id: 's2' }))).additionalContext).toEqual(['from beneath'])
})

test('50% nothing; 61% the warn note once; 71% the critical note once; a subagent prompt never', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: { [T]: at(50) } })
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext).toEqual(['from beneath'])

  w.files[key(T)] = at(61)
  const warn = (await $.classic.UserPromptSubmit(prompt())).additionalContext ?? []
  expect(warn).toEqual(['from beneath', fillNote(1, 61, 244_000, 400_000, false, undefined)])
  expect(warn[1]).toContain('/save, then /clear')
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext).toEqual(['from beneath'])

  w.files[key(T)] = at(71)
  expect((await $.classic.UserPromptSubmit(prompt({ agent_id: 'a1' }))).additionalContext).toEqual(['from beneath'])
  const crit = (await $.classic.UserPromptSubmit(prompt())).additionalContext ?? []
  expect(crit[1]).toMatch(/^CONTEXT CRITICAL: 71% full \(284k of 400k tokens\)/)
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext).toEqual(['from beneath'])

  expect(w.fires().filter(f => f.check === 'context-fill').map(f => [f.answer, f.detail])).toEqual([
    ['warn', '61% of 400000 tokens'],
    ['warn', '71% of 400000 tokens, critical'],
  ])
  expect(w.toasts).toEqual(['context 61% full: /save, then /clear', 'context 71% full (critical): /save, then /clear'])
})

test('a jump from 50 to 71% gives the critical note alone; a compaction re-arms; a new session counts apart', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: { [T]: at(71) } })
  const one = (await $.classic.UserPromptSubmit(prompt())).additionalContext ?? []
  expect(one.length).toBe(2)
  expect(one[1]).toMatch(/^CONTEXT CRITICAL/)
  w.files[key(T)] = at(71) + JSON.stringify({ type: 'system', subtype: 'compact_boundary' }) + '\n'
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext).toEqual(['from beneath'])
  w.files[key(T)] = at(61)
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext?.[1]).toMatch(/^CONTEXT: 61%/)
  expect((await $.classic.UserPromptSubmit(prompt({ session_id: 's2' }))).additionalContext?.[1]).toMatch(/^CONTEXT: 61%/)
})

test('with /catchup in the brain the note names it; checks.context-fill.warn and .window from the config', async ($, on) => {
  const config = { brainRoot: '.', checks: { 'context-fill': { warn: '50', critical: '90', window: '1M', rule: 'AGENTS.md § Context' } } }
  const w = engine(on, { config, files: { [T]: transcript(assistant(550_000)), [`${BRAIN}/.claude/commands/catchup.md`]: '# /catchup' } })
  const n = (await $.classic.UserPromptSubmit(prompt())).additionalContext?.[1]
  expect(n).toBe(fillNote(1, 55, 550_000, 1_000_000, true, 'AGENTS.md § Context'))
  expect(n).toContain('/save (it writes the handoff note), /clear, then /catchup, not /compact. Rules: AGENTS.md § Context.')
  expect(w.toasts).toEqual(['context 55% full: /save, /clear, /catchup'])
})

test('log mode: one allow fire and no note', async ($, on) => {
  const lw = engine(on, { config: { brainRoot: '.', checks: { 'context-fill': { mode: 'log' } } }, files: { [T]: at(71) } })
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext).toEqual(['from beneath'])
  expect(lw.fires().map(f => [f.check, f.answer])).toEqual([['context-fill', 'allow']])
})

test('off mode: nothing, no fire', async ($, on) => {
  const ow = engine(on, { config: { brainRoot: '.', checks: { 'context-fill': { mode: 'off' } } }, files: { [T]: at(71) } })
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext).toEqual(['from beneath'])
  expect(ow.fires()).toEqual([])
})

test('no transcript or an unreadable one adds nothing and never throws', async ($, on) => {
  engine(on, { config: CONFIG })
  expect((await $.classic.UserPromptSubmit({ prompt: 'go on' })).additionalContext).toEqual(['from beneath'])
  expect((await $.classic.UserPromptSubmit(prompt())).additionalContext).toEqual(['from beneath'])
})

test('the notes stay short: under 230 characters each, the cost of the one prompt they ride', () => {
  for (const level of [1, 2] as const) for (const c of [true, false]) expect(fillNote(level, 71, 284_000, 400_000, c, undefined).length).toBeLessThan(230)
})

test('the window: the dated Opus 4 and Sonnet 4 ids are 200k models', () => {
  for (const m of ['claude-opus-4-20250514', 'claude-sonnet-4-20250514', 'claude-opus-4-1-20250805', 'claude-sonnet-4-6'])
    expect([m, windowOf(undefined, undefined, m)]).toEqual([m, 200_000])
  for (const m of ['claude-opus-4-7', 'claude-opus-5-6', 'claude-sonnet-5-6']) expect([m, windowOf(undefined, undefined, m)]).toEqual([m, 400_000])
})
