import type { On } from 'claude-code'
import { expect, test, type Engine } from 'claude-code/testing'
import { checksFor, runChecks } from '../hooks/shared/checks'
import { S } from '../hooks/settings'
import { findBareTicket, findMemoryName, findUnknown, rowHits, slugRx, stripCode, stripParkedTitle } from '../hooks/vocab'
import { DESLOP_ASK } from '../hooks/register'
import { mountBrain, setup } from './fixture'

// The word lists are checks.json rows (tests/fixtures/rows.ts, names made up), so the cases run
// through rowHits, the reader the Stop check uses. The AI-voice phrase and measured rows have no
// reply tier (ship only), so they are not tested here.

const ids = (s: string, prompt?: string) => rowHits(s, prompt, []).map(h => (h.group ? `${h.id}/${h.group}` : h.id))
const word = (s: string) => rowHits(s, undefined, []).filter(h => h.id === 'vocab-ruled-out').map(h => h.group)
const lineHits = (s: string, id: string, group: string) =>
  runChecks(checksFor(S.rows, 'reply').filter(r => r.id === id && (r.group ?? '') === group), stripParkedTitle(s), { place: 'reply' }).length

test('hits: banned words in prose; code, paths, links and slugs pass', () => {
  expect(word('The spine ties it together.')).toEqual(['spine'])
  expect(word('The registry mints an invoice.')).toEqual(['mint'])
  for (const s of ['Open `spine` in the old notes.', 'Run it:\n```\ngrep -i spine notes.md\n```\nDone.', 'WaitlistSlotMint stays.'])
    expect(word(s)).toEqual([])
})

test('stripCode drops fenced and inline code, keeps prose', () => {
  expect(stripCode('a `b` c\n```ts\nd\n```\ne').replace(/\s+/g, ' ').trim()).toBe('a c e')
  expect(stripCode('x\n~~~\nunclosed spine').includes('spine')).toBe(false)
  // a longer fence, one closed by a longer one, and a CRLF fence each end where they close
  for (const s of ['````\n```\nd\n```\n````\ne', '```\nd\n````\ne', '```\r\nd\r\n```\r\ne']) expect(stripCode(s).trim()).toBe('e')
})

test('em dashes: in prose, not in code, not en dashes or hyphens', () => {
  expect(lineHits('The gate runs — then the post goes out — on Friday.', 'em-dash', 'reply')).toBe(1)
  for (const s of ['Run it:\n```\necho "a — b"\n```\nDone.', 'Open `a—b` in the old notes.', 'Sprints 12–13 run Monday to Monday.', 'A plain well-known word.'])
    expect(lineHits(s, 'em-dash', 'reply')).toBe(0)
})

test('spaced hyphens: between words in prose and in bullet text; bullets, code, flags, ranges, tables and quotes pass', () => {
  for (const s of ['The gate runs - then the post goes out.', 'Atlas - shipped - on Friday.', '- Atlas - shipped', 'The flag (on) - set it.'])
    expect(lineHits(s, 'em-dash', 'spaced-hyphen')).toBeGreaterThan(0)
  for (const s of [
    '- one bullet\n- two bullets\n  - nested bullet\n* star bullet',
    'Run `ls - a` first.',
    'Run it:\n```\nMeeting summary - topic - date\n```\nDone.',
    'Use git log -n 5 or grep --count -i word.',
    'Sprints 2 - 3 run Monday, and pages 10 - 12.',
    '| Team | Owner - backup |\n|---|---|\n| Ledger | Robin - Taylor |',
    'The title is "Meeting summary - Next cycle - Nov 1".',
    '> Meeting summary - Next cycle',
    'A well-known word, an en dash 12–13, and a minus -3.',
  ])
    expect(lineHits(s, 'em-dash', 'spaced-hyphen')).toBe(0)
})

test('reply rules: each flags its own text', () => {
  const cases: [string, string[]][] = [
    ['deslop-mechanics/receipt', ['The receipt is saved.']],
    ['deslop-mechanics/reply', ['Two review rounds ran.', 'It passed stage 3.', 'A 38% cut.', 'Ran deslop_verify on it.', 'Two rejected review flags.']],
    ['another-tab/reply', ['That one is in another tab.', 'It runs in the other tab.']],
    ['which-channel/reply', ['Which channel should it go to?']],
    ['pick-vs-owner/reply', ['You went against my recommendation.', 'This week 4 of 5 matched.']],
  ]
  for (const [id, texts] of cases) for (const t of texts) expect(ids(t)).toContain(id)
  for (const t of ['P-ACM-21 is ready.', 'Push it to WEB-1203 next.', 'P-7 is next.', 'OPS-799 waits.']) expect(findBareTicket(t)).toBeDefined()
})

test('reply rules: near misses pass', () => {
  for (const s of [
    'words 420 -> 260',
    'Week view is ready (P-ACM-21).',
    'See [Week view](https://linear.app/acme/project/P-ACM-21).',
    'Run `deslop_verify` and check `WEB-1203`.',
    'It reads UTF-8 and SHA-256 and ships on GPT-4.',
    'MVP-2 scope and ABC-12 are no team keys.',
    'The Stage table has 6 rows.',
    'Open the tab on the left.',
    'Robin picks the channel.',
    'My pick was A; you picked B.',
    'Robin said "which channel" once.',
  ]) {
    expect(ids(s).filter(i => /^(deslop-mechanics|another-tab|which-channel|pick-vs-owner)/.test(i))).toEqual([])
    expect(findBareTicket(s)).toBeUndefined()
  }
})

test('memory file names: kebab-case .md names only, longest first, outside code and paths', () => {
  expect(slugRx(['MEMORY.md', 'plain.md', 'x.txt'])).toBeUndefined()
  const rx = slugRx(['one-yes-for-the-batch.md', 'plain-words-in-replies.md'])!
  expect(rx.source.includes('(?:plain-words-in-replies|one-yes-for-the-batch)')).toBe(true)
  expect(findMemoryName('Per plain-words-in-replies, cut it.', rx)).toBe('plain-words-in-replies')
  expect(findMemoryName('Read one-yes-for-the-batch.md first.', rx)).toBe('one-yes-for-the-batch.md')
  expect(findMemoryName('The file is shared/notes/plain-words-in-replies.md for now.', rx)).toBeUndefined()
  expect(findMemoryName('Run `plain-words-in-replies` now.', rx)).toBeUndefined()
})

test('the Parked on permission title is blanked with its line', () => {
  expect(stripParkedTitle('a\nParked on permission: x\nb')).toBe('a\n\nb')
  expect(word('**Parked on permission**\n- `git push`')).toEqual([])
  expect(word('I parked it.')).toEqual(['parked'])
})

test('"parked" passes as the waiting-list status and in a permission-block list of steps', () => {
  const passes = [
    '**Parked steps for you (two install steps, both denied by auto mode on 03-14)**\n```text\n1. Nightly export off\n```',
    'Parked steps:\n- Nightly export off, parked until you run it\n- the cron entry, parked too\n\nDone.',
    'Both were blocked by auto mode, so I parked them:\n- `git push`',
    '**Open items**\n- Nothing is open on your list. The last three were closed or parked today.',
    '- Parked today: the 4 review calls. My pick is A on each.',
    '1. [Reply to Casey, Casey] (parked)',
    'The review calls were parked 2026-03-18 and stay on hold.',
    'Save point: parked every thread and pushed `def5678`.',
    'Three parked calls are left on the waiting list.',
  ]
  for (const s of passes) expect(word(s)).not.toContain('parked')
  for (const s of ['I parked the billing item.', 'Parking it until Monday.', 'Parked steps:\n- `git push`\n\nI parked the billing item too.', '**Parked steps**\n- `git push`\n\n**Next**\nI parked the deck.'])
    expect(word(s)).toContain('parked')
})

test('fast lane: passes as a name, quoted, in code or in a path; bare still hits', () => {
  for (const s of [
    'The Fast Lane page is live.',
    'Fast Lanes open on Monday.',
    'The Linear project "Ship fast lane" is in review.',
    'Open `fast lane` in the notes.',
    'The flag sits at web/fast lane for now.',
    'Read fast lane.md first.',
    'Tag it #fast lane in the tracker.',
  ])
    expect(word(s)).not.toContain('fast lane')
  expect(word('Ship fast lane first.')).toContain('fast lane')
})

test('Demo build: only as a role or column', () => {
  for (const s of ['The demo build is live on the prototypes site.', 'I ran the demo build and it passed.'])
    expect(word(s)).not.toContain('Demo build')
  for (const s of ['| Taylor | Demo build | Spring |', 'Role: Demo build', 'Add a Demo build column to the plan.', 'Demo build: Taylor'])
    expect(word(s)).toContain('Demo build')
})

test('bare ticket id: passes once its title appeared with it; a new bare id still hits', () => {
  expect(findBareTicket('Shared notebooks page (P-ACM-21) is in review.\n\nP-ZED-419 ships Monday.')).toBeUndefined()
  expect(findBareTicket('P-ACM-21: Shared notebooks page is in review.\nThen P-ACM-21 ships.')).toBeUndefined()
  expect(findBareTicket('[Shared notebooks page](https://linear.app/x/issue/P-ACM-21) is in review. P-ACM-21 ships Monday.')).toBeUndefined()
  expect(findBareTicket('Shared notebooks page (P-ACM-21) is in review. WEB-1203 waits.')).toBe('WEB-1203')
  expect(findBareTicket('P-ACM-21 ships Monday. Shared notebooks page (P-ACM-21) is in review.')).toBe('P-ACM-21')
})

test('receipt: passes on a de-slop prompt, hits otherwise', () => {
  expect(ids('The receipt is saved, so the post can go.', 'was this deslopped?')).not.toContain('deslop-mechanics/receipt')
  expect(ids('The receipt is saved, so the post can go.', 'fix the pane')).toContain('deslop-mechanics/receipt')
  expect(ids('Two review rounds ran.', 'run /deslop on it')).toContain('deslop-mechanics/reply')
  expect(DESLOP_ASK.test('was this deslopped?')).toBe(true)
  expect(DESLOP_ASK.test('fix the pane')).toBe(false)
})

test('vocab-unknown: a hyphenated or capitalized term in no message, terms file or source warns', () => {
  expect(findUnknown('We ship the gate-tier next week.', 'fix the pane')).toEqual(['gate-tier'])
  expect(findUnknown('We ship the gate-tier next week.', 'what is the gate-tier?')).toEqual([])
  expect(findUnknown('Then the Reply Gate runs.', '')).toEqual(['Reply Gate'])
  for (const s of ['A well-known re-run and a one-off.', 'Run `gate-tier` now.', 'Taylor said "gate-tier" once.', 'See drafts/gate-tier.md.'])
    expect(findUnknown(s, '')).toEqual([])
})

test('vocab-unknown skips paths, ticket ids, people, the known text in any spelling and every word the owner used', () => {
  // Paths and file names, a ticket id and a PR number.
  for (const s of ['See mods/gate-tier and gate-tier.md.', 'Shipped in ACM-12, then P-ACM-4 and PR 45.', String.raw`Open C:\x\gate-tier now.`])
    expect(findUnknown(s, '')).toEqual([])
  // The known text in another spelling: spaced, hyphenated or joined.
  expect(findUnknown('We ship the gate-tier next week.', 'the gate tier is set')).toEqual([])
  expect(findUnknown('We ship the gate-tier next week.', 'the gatetier is set')).toEqual([])
  expect(findUnknown('Then the Reply Gate runs.', 'reply-gate')).toEqual([])
  // Every word the owner used this session, stems included; a word only in tool text is not enough.
  expect(findUnknown('A made-up gate-tier.', 'tool text: made', 'it was made up, the gate has tiers')).toEqual([])
  expect(findUnknown('A made-up gate-tier.', 'made up gate', 'nothing')).toEqual(['gate-tier'])
  expect(findUnknown('Then the Reply Gate runs.', '', 'the reply hit the gate')).toEqual([])
  // People from config people.
  setup({ people: ['Ana Lopez', 'GTM (sales)'] })
  try {
    expect(findUnknown('Ask them, then Ana Lopez reviews it.', '')).toEqual([])
    expect(findUnknown('Ask them, then Ana Gomez reviews it.', '')).toEqual(['Ana Gomez'])
  } finally {
    setup()
  }
})

// Hooks: the word notes on the Stop check and the next prompt.
const world = (on: On) => {
  mountBrain(on)
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({ additionalContext: ['from beneath'] }))
  on('classic.Stop', () => ({}))
  on('tool.call', () => ({ result: { ok: true } }))
}
const reply = ($: Engine, answer: string, extra: { agentId?: string } = {}) =>
  $.turn.complete({ answer, durationMs: 1, isAborted: false, turnId: 't1', reason: 'answer', ...extra })
const prompt = ($: Engine) => $.classic.UserPromptSubmit({ prompt: 'next' })
const stopNow = ($: Engine, last: string) =>
  $.classic.Stop({ hook_event_name: 'Stop', stop_hook_active: false, session_id: 's', transcript_path: '/t', cwd: '/c', last_assistant_message: last } as never) as Promise<{ block?: string }>

test('an em dash in prose puts one note into the next prompt only, and the reply is untouched', async ($, on) => {
  world(on)
  const answer = '## Done\n\nThe gate runs — then the post goes out.'
  const r = await reply($, answer)
  expect(r.text).toBe(answer)
  const ctx = (await prompt($)).additionalContext ?? []
  expect(ctx.join(' ')).toContain('an em dash: rewrite the sentence without it')
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
})

test('an em dash inside a code fence or an en dash adds nothing', async ($, on) => {
  world(on)
  await reply($, '## Done\n\n```\necho "a — b"\n```')
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
  await reply($, '## Done\n\nSprints 12–13 run Monday.')
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
})

test('a subagent answer is ignored, and a subagent prompt does not carry off the main reply note', async ($, on) => {
  world(on)
  await reply($, '## Done\n\nThe gate runs — then the post goes out.', { agentId: 'a1' })
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
  await reply($, '## Done\n\nThe gate runs — then the post goes out.')
  const sub = await $.classic.UserPromptSubmit({ prompt: 'brief', agent_id: 'a1' } as never)
  expect(sub.additionalContext).toEqual(['from beneath'])
  expect(((await prompt($)).additionalContext ?? []).length).toBeGreaterThan(1)
})

test('tiers: a warn word (mint) does not block the Stop; it becomes a next-prompt note', async ($, on) => {
  world(on)
  await $.classic.UserPromptSubmit({ prompt: 'fix the pane' })
  const answer = '## Done\n\nThe registry mints an invoice.'
  expect((await stopNow($, answer)).block).toBeUndefined()
  await reply($, answer)
  const next = (await prompt($)) as Record<string, unknown>
  expect((next.additionalContext as string[]).join('\n')).toContain('"mints" is a word the owner ruled out')
  expect(Object.keys(next)).toEqual(['additionalContext'])
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
})

test('tiers: a block word (spine) blocks the Stop; a warn word beside it does not join the block', async ($, on) => {
  world(on)
  await $.classic.UserPromptSubmit({ prompt: 'fix the pane' })
  const r = await stopNow($, '## Done\n\nThe spine ties it together and the registry mints an invoice.')
  expect(r.block).toBeDefined()
  expect(r.block).toContain('"spine"')
  expect(r.block).not.toContain('"mints"')
})

test('memory names are read from the memory folder and noted as a warn', async ($, on) => {
  const files = mountBrain(on, { '/Users/you/.claude/projects/-Users-you/memory/one-yes-covers-the-batch.md': 'x' })
  void files
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({ additionalContext: ['from beneath'] }))
  const answer = '## Done\n\nPer one-yes-covers-the-batch, I pushed it. Which channel?'
  await reply($, answer)
  const ctx = ((await prompt($)).additionalContext ?? []).join(' ')
  expect(ctx).toContain('"one-yes-covers-the-batch" (a memory file name')
  expect(ctx).toContain('"Which channel"')
})
