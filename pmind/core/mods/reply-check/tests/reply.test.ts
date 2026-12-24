import type { On } from 'claude-code'
import { expect, mock, test, type Engine } from 'claude-code/testing'
import {
  checkReply, findBareLines, findDeslop, findDeslopAsk, findWordCount, findLineCites, freshHits, hasReceipt, isBrainMd,
  noteText, outboundBlocks, proseWords, toastText, type ReceiptFs,
  checkTurn, findBrainOnly, findClipboard, findMdFence, findOtherThreads,
  findRestartAsk, restartPhrases, findSaveOffer, type Hit, type ToolRec, type Turn,
  findAskedAlready, findReask, findRetryDenied, findNoPush,
  findGreeting, oneBlock, ONE_TAIL,
  findOpenIds, isOpenListTurn, pushTicketRx,
} from '../hooks/register'
import { configure, settingsOf } from '../hooks/settings'
import { CONFIG, KEYS as LINEAR_TEAM_KEYS, ROWS, TOPS, mountBrain, setup } from './fixture'
import { sha256Hex as sha256 } from '../hooks/shared/checks'

const dashNoteText = (n: number) => `VOCAB-CHECK: your last reply had ${n} em dash${n === 1 ? '' : 'es'}. Use a comma, colon, full stop or split sentence instead; do not apologise or re-send the last reply over it.`
const hyphenNoteText = (n: number) => `VOCAB-CHECK: your last reply had ${n} spaced hyphen${n === 1 ? '' : 's'} as a dash. Use a comma, colon, full stop or split sentence instead; do not apologise or re-send the last reply over it.`

const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

type World = { toasts: string[] }

const world = (on: On, files: Record<string, string> = {}): World => {
  const w: World = { toasts: [] }
  mountBrain(on, files)
  on('ui.toast', (_, e) => {
    // vocab-check runs in this plugin and toasts that it found no brain here;
    // these tests count reply-check's toasts.
    if (!e.text.startsWith('vocab-check:')) w.toasts.push(e.text)
    return { value: undefined }
  })
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({ additionalContext: ['from beneath'] }))
  // The engine's tools beneath: a call named in FAIL errors, the rest answer.
  on('tool.call', (_, e) => (JSON.stringify(e).includes('FAIL') ?{ result: 'boom', isError: true } : { result: { ok: true } }))
  on('classic.PermissionRequest', () => ({}))
  return w
}

// The clipboard push a paste-ready reply needs, run in this turn.
const copy = ($: Engine) => $.tool.call({ tool: 'Bash', command: 'pbcopy < /tmp/draft.txt' })

const reply = ($: Engine, answer: string, extra: { agentId?: string } = {}) =>
  $.turn.complete({ answer, durationMs: 1, isAborted: false, turnId: 't1', reason: 'answer', ...extra })
const prompt = ($: Engine) => $.classic.UserPromptSubmit({ prompt: 'next' })

const checks = (s: string) => checkReply(s).map(h => h.check)
const words = (n: number) => Array.from({ length: n }, (_, i) => `word${i}`).join(' ')

// 1. --continue: part of check 10 (restart-ask).

test('restart-ask (old check 1): claude --continue and claude -c are hits, in prose or in a bash fence', () => {
  expect(findRestartAsk('Open a new tab and run `claude --continue`.')?.quote).toBe('claude --continue')
  expect(findRestartAsk('```bash\ncd ~ && claude -c\n```')?.quote).toBe('claude -c')
  expect(findRestartAsk('Run claude --model opus --continue to pick it up.')?.check).toBe('restart-ask')
  // The text checks no longer have a separate resume hit: one check, one note.
  expect(checkReply('Run `claude --continue` now.').map(h => h.check)).toEqual([])
  expect(checkTurn(T('Run `claude --continue` now.')).filter(h => h.check === 'restart-ask').length).toBe(1)
})

test('restart-ask near-miss (old check 1): git rebase --continue, a line saying not to, a flag that only starts with -c', () => {
  expect(findRestartAsk('Then `git rebase --continue`.')).toBeUndefined()
  expect(findRestartAsk('Use `claude -p`, never `claude --continue`.')).toBeUndefined()
  expect(findRestartAsk('The same mod stops me from running `claude --continue`.')).toBeUndefined()
  expect(findRestartAsk('claude -config is not a flag')).toBeUndefined()
})

test('restart-ask note cites its rule, not the archived rules', () => {
  const note = noteText([findRestartAsk('Run `claude --continue`.')!])
  expect(note).toContain('Permission blocks: park and continue')
  expect(note).not.toContain('no-resume-asks')
  expect(note).not.toContain('resume-by-session-id')
})

// 2. brain .md by line number

test('line-cite: brain markdown by path:line, #L, or "line N" is a hit', () => {
  expect(findLineCites('See `strategy.md:58` for the tension.')?.quote).toBe('strategy.md:58')
  expect(findLineCites('It is in knowledge/product/metrics.md line 120.')?.quote).toBe('knowledge/product/metrics.md line 120')
  expect(findLineCites('rules/writing.md (lines 10-20) says so.')?.quote).toBe('rules/writing.md (lines 10')
  expect(findLineCites('~/.claude/projects/-Users-you/memory/push-freely.md:4 has it.')).toBeDefined()
  expect(findLineCites('/Users/you/Projects/team-brain/INDEX.md#L12')).toBeDefined()
})

test('line-cite near-miss: section anchors, code files, other repos and grep output in a fence', () => {
  expect(findLineCites('See `strategy.md § Open tensions`.')).toBeUndefined()
  expect(findLineCites('The bug is at `src/api/owners.ts:212`.')).toBeUndefined()
  expect(findLineCites('mods/vocab-check/hooks/register.ts:40 strips code.')).toBeUndefined()
  expect(findLineCites('/Users/you/Projects/other-repo/README.md:3 is theirs.')).toBeUndefined()
  expect(findLineCites('```\nrules/writing.md:12:Never cite\n```')).toBeUndefined()
  expect(findLineCites('The file has 58 lines: strategy.md.')).toBeUndefined()
})

test('isBrainMd: brain, memory and bare names yes; absolute paths elsewhere and unknown folders no', () => {
  expect(isBrainMd('strategy.md')).toBe(true)
  expect(isBrainMd('knowledge/strategy.md')).toBe(true)
  expect(isBrainMd('../rules/writing.md')).toBe(true)
  expect(isBrainMd('C:\\Users\\you\\Projects\\team-brain\\INDEX.md')).toBe(true)
  expect(isBrainMd('E:\\repos\\shared\\notes\\plain-words-in-replies.md')).toBe(true)
  expect(isBrainMd('/Users/you/Projects/shared/check.py')).toBe(false)
  expect(isBrainMd('/Users/you/.claude/plans/x.md')).toBe(false)
  expect(isBrainMd('src/docs/x.md')).toBe(false)
})

// 3a. no color

test('no-color: over 40 prose words with no heading, code span or fence is a hit', () => {
  expect(checks(words(45))).toEqual(['no-color'])
})

test('no-color near-miss: 40 words, or one code span, heading or fence, passes', () => {
  expect(checks(words(40))).toEqual([])
  expect(checks(`${words(60)} in \`INDEX.md\``)).toEqual([])
  expect(checks(`## Done\n\n${words(60)}`)).toEqual([])
  expect(checks(`${words(60)}\n\n\`\`\`yaml\nok: true\n\`\`\``)).toEqual([])
})

test('long code and diff blocks are not prose', () => {
  const big = `Here is the diff.\n\n\`\`\`diff\n${Array.from({ length: 200 }, (_, i) => `+ line ${i} ${words(8)}`).join('\n')}\n\`\`\``
  expect(proseWords(big)).toBe(4)
  expect(checks(big)).toEqual([])
})

test('a reply that is all fence passes every check, and so does a code-only one-liner', () => {
  const allFence = `\`\`\`yaml\n${Array.from({ length: 80 }, (_, i) => `k${i}: "${words(10)}"`).join('\n')}\n\`\`\``
  expect(proseWords(allFence)).toBe(0)
  expect(checks(allFence)).toEqual([])
  expect(checks('`claude --resume 4e1f-uuid`')).toEqual([])
  expect(checks('```bash\ncd ~ && claude --resume 4e1f-uuid\n```')).toEqual([])
})

// The note and the hooks

test('the note names each catch with its quote and the rule, with no em dash', () => {
  const text = `Run claude --continue, see strategy.md:58. ${words(50)}`
  const n = noteText([findRestartAsk(text)!, ...checkReply(text)])
  expect(n.startsWith('REPLY-CHECK: your last reply broke 3 rules. (1) it handed Robin "claude --continue"')).toBe(true)
  expect(n).toContain('"strategy.md:58"')
  expect(n).toContain('how-i-work.md § Permission blocks: park and continue')
  expect(n).toContain('replies.md § Reply formatting')
  expect(n.includes('\u2014')).toBe(false)
})

test('a hit puts one note into the next prompt only, with one toast, and the reply is untouched', async ($, on) => {
  const w = world(on)
  const answer = 'Open a new tab and run `claude --continue`.'
  const r = await reply($, answer)
  expect(r.text).toBe(answer)
  expect(w.toasts).toEqual(['reply-check: flagged restart-ask in the last reply'])
  expect(toastText([findRestartAsk(answer)!])).toBe(w.toasts[0])
  const ctx = (await prompt($)).additionalContext ?? []
  expect(ctx.length).toBe(2)
  expect(ctx[0]).toBe('from beneath')
  expect(ctx[1]).toBe(noteText([findRestartAsk(answer)!]))
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
})

test('a clean reply adds nothing', async ($, on) => {
  const w = world(on)
  await reply($, 'Done. Pushed `abc1234`.')
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
  expect(w.toasts).toEqual([])
})

test('subagent turns are ignored', async ($, on) => {
  const w = world(on)
  await reply($, `Run claude --continue. See strategy.md:58. ${words(400)}`, { agentId: 'a1' })
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
  expect(w.toasts).toEqual([])
})

test('repeat: the same catch on the next reply is not noted again; a new catch or a clean turn resets', async ($, on) => {
  const w = world(on)
  await reply($, 'Run `claude --continue`.')
  expect(((await prompt($)).additionalContext ?? []).length).toBe(2)
  await reply($, 'Again: run `claude --continue`.')
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
  await reply($, 'Run `claude -c` now.')
  expect(((await prompt($)).additionalContext ?? []).length).toBe(2)
  await reply($, 'Clean `ok`.')
  await reply($, 'Run `claude -c` now.')
  expect(((await prompt($)).additionalContext ?? []).length).toBe(2)
  expect(w.toasts.length).toBe(3)
})

test('freshHits keeps only catches not seen on the previous reply', () => {
  const text = 'Run claude --continue and see strategy.md:58.'
  const hits = [findRestartAsk(text)!, ...checkReply(text)]
  expect(freshHits(hits, new Set()).length).toBe(2)
  expect(freshHits(hits, new Set(['restart-ask\u0000claude --continue'])).map(h => h.check)).toEqual(['line-cite'])
})

// 4. de-slop receipt before asking for a yes

const DIR = '/Users/you/.claude/deslop-receipts'
const DRAFT =
  'Shipped reminder emails for every booking today. Each guest now gets one the day before, set in the calendar settings.'
const SLACK_ASK = `Slack post for #product-team:\n\n\`\`\`\n${DRAFT}\n\`\`\`\n\nGood to go?`

// A receipt store in memory: files by path.
const store = (files: Record<string, string> = {}): ReceiptFs => ({
  read: async p => files[p],
  list: async p =>
    Object.keys(files)
      .filter(f => f.startsWith(`${p}/`))
      .map((f, i) => ({ name: f.slice(p.length + 1), mtimeMs: i })),
})
// A ship.py receipt for the text, and the drafts file it names under ROOT.
const ROOT = '/brain'
const receipt = async (text: string): Promise<Record<string, string>> => {
  const sha = await sha256(text)
  return {
    [`${DIR}/${sha}.json`]: JSON.stringify({ sha, file: 'drafts/a.md', kind: 'post', at: '', checks: {} }),
    [`${ROOT}/drafts/a.md`]: text,
  }
}

test('deslop trigger: a prose fence or quoted draft for chat, a ticket, email or a PRD, plus a yes ask', () => {
  expect(findDeslopAsk(SLACK_ASK)).toEqual([DRAFT])
  expect(findDeslopAsk(`Linear description:\n\n\`\`\`md\n${DRAFT}\n\`\`\`\n\nOK to write it?`)).toEqual([DRAFT])
  expect(findDeslopAsk(`Email to Quinn, draft below.\n\n> ${DRAFT}\n> Thanks, Robin\n\nSay yes and I file it.`).length).toBe(1)
  expect(findDeslopAsk(`PRD problem section:\n\n\`\`\`text\n${DRAFT}\n\`\`\`\n\nDoes this look right?`).length).toBe(1)
  expect(findDeslopAsk(`Ticket text:\n\n\`\`\`\n${DRAFT}\n\`\`\`\n\nYes or go?`).length).toBe(1)
})

test('deslop trigger near-miss: an internal audit summary in a fence that names no destination', () => {
  const audit = 'Found three issues: the comment parser drops a message thread, the description field is stale, and the hook misses one case.'
  expect(findDeslopAsk(`Audit summary:\n\n\`\`\`\n${audit}\n\`\`\`\n\nNothing gets edited until you say go.`)).toEqual([])
  expect(findDeslopAsk(`Slack post for the thread:\n\n\`\`\`\n${audit}\n\`\`\`\n\nNothing gets posted until you say go.`)).toEqual([audit])
})

test('deslop trigger near-miss: status replies, code fences, no ask, no destination, short blocks', () => {
  expect(findDeslopAsk(`Posted to Slack.\n\n\`\`\`\n${DRAFT}\n\`\`\``)).toEqual([])
  expect(findDeslopAsk(`Done. The Linear ticket is updated. Anything else?`)).toEqual([])
  expect(findDeslopAsk(`Run this, then post the output to the thread. Good to go?\n\n\`\`\`bash\ngit push origin main && echo done for the Slack channel today ok\n\`\`\``)).toEqual([])
  expect(findDeslopAsk(`Here is the summary.\n\n\`\`\`\n${DRAFT}\n\`\`\`\n\nGood to go?`)).toEqual([])
  expect(findDeslopAsk(`Slack post:\n\n\`\`\`\nShipped reminder emails.\n\`\`\`\n\nGood to go?`)).toEqual([])
  expect(findDeslopAsk(`Slack post draft is in drafts/a.md. Where do we go from here?`)).toEqual([])
  expect(findDeslopAsk(`Slack post:\n\n\`\`\`\n${DRAFT}\n\`\`\`\n\nWhere do we go from here?`)).toEqual([])
  expect(outboundBlocks(`> ${DRAFT}`)).toEqual([])
})

test('deslop receipt: exact text, text plus newline, or a section of a receipted file passes', async () => {
  expect(await hasReceipt(store(await receipt(DRAFT)), DIR, DRAFT, '')).toBe(true)
  expect(await hasReceipt(store(await receipt(`${DRAFT}\n`)), DIR, DRAFT, '')).toBe(true)
  const file = `# Reminder emails post\n\n${DRAFT.replace('. ', '.  ')}\n\nReader: Robin\n`
  expect(await hasReceipt(store(await receipt(file)), DIR, DRAFT, ROOT)).toBe(true)
  expect(await findDeslop(SLACK_ASK, store(await receipt(DRAFT)), DIR)).toBeUndefined()
})

test('deslop receipt near-miss: none, a receipt for another sha, an edited file, edited text, no receipt dir', async () => {
  expect(await hasReceipt(store(), DIR, DRAFT, ROOT)).toBe(false)
  const k = await sha256(DRAFT)
  const stale = { [`${DIR}/${k}.json`]: JSON.stringify({ sha: '0'.repeat(64), file: 'drafts/a.md' }) }
  expect(await hasReceipt(store(stale), DIR, DRAFT, ROOT)).toBe(false)
  const file = `# Post\n\n${DRAFT}\n`
  const edited = { ...(await receipt(file)), [`${ROOT}/drafts/a.md`]: `${file}One more line.\n` }
  expect(await hasReceipt(store(edited), DIR, DRAFT, ROOT)).toBe(false)
  expect(await hasReceipt(store(await receipt(DRAFT.replace('today', 'this week'))), DIR, DRAFT, ROOT)).toBe(false)
  const hit = await findDeslop(SLACK_ASK, store(), undefined)
  expect(hit?.check).toBe('deslop')
  expect(hit?.quote).toBe('Shipped reminder emails for every booking today...')
})

test('deslop note says run /deslop first, names the rule and the owner\'s words, with no em dash', async () => {
  const n = noteText([(await findDeslop(SLACK_ASK, store(), DIR))!])
  expect(n.startsWith('REPLY-CHECK: your last reply broke a rule. (1) it asked Robin for a yes on text meant to leave the chat')).toBe(true)
  expect(n).toContain('Run it through ship.py (or /deslop) first')
  expect(n).toContain('voice.md § De-slop')
  expect(n.includes('\u2014')).toBe(false)
})

const receiptWorld = (on: On, files: Record<string, string>): World => world(on, files)

test('hook: a yes ask on unreceipted Slack text puts the deslop note into the next prompt', async ($, on) => {
  const w = receiptWorld(on, {})
  await copy($)
  await reply($, SLACK_ASK)
  const ctx = (await prompt($)).additionalContext ?? []
  expect(ctx.length).toBe(2)
  expect(ctx[1]).toContain('no receipt for that exact text')
  expect(w.toasts).toEqual(['reply-check: flagged deslop in the last reply'])
})

test('hook: the same ask with a reviewed receipt on disk adds nothing', async ($, on) => {
  const w = receiptWorld(on, await receipt(DRAFT))
  await copy($)
  await reply($, SLACK_ASK)
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
  expect(w.toasts).toEqual([])
})

// 5. Bare lines in paste-ready text

const BARE_OK = 'Here is the cell text:\n\n```text\nReminder emails ship for every booking this cycle\nTeams can turn them off per calendar and pick the send time\n```'
const MARKED = 'Here is the cell text:\n\n```text\n- Reminder emails ship for every booking this cycle\n* Teams can turn them off per calendar and pick the send time\n```'
const PERIODS = 'Paste this answer:\n\n> Reminder emails ship for every booking this cycle.\n> Teams can turn them off per calendar and pick the send time.'

test('bare-lines: dash or star markers and closing periods in paste-ready blocks are hits', () => {
  expect(findBareLines(MARKED)?.detail).toBe('2')
  expect(findBareLines(MARKED)?.quote).toBe('- Reminder emails ship for every booking this c...')
  // PERIODS is a blockquote too: one bare-lines note names both.
  expect(findBareLines(PERIODS)?.detail).toBe('blockquote+2')
})

// bare-lines also covers a blockquote draft, one rule line.
test('bare-lines holds the blockquote draft: a > blockquote of paste-ready text is a hit, Slack named or not', () => {
  const quoted = 'Paste this message:\n\n> Reminder emails ship for every booking this cycle and teams can turn them off per calendar\n> Thanks, Robin'
  expect(findBareLines(quoted)).toEqual({ check: 'bare-lines', quote: 'Reminder emails ship for every booking this cyc...', detail: 'blockquote' })
  expect(findBareLines(quoted.replace('this message', 'this Slack message'))?.detail).toBe('blockquote')
  const n = noteText([findBareLines(PERIODS)!])
  for (const want of ['as a > blockquote', 'had 2 paste-ready line(s)', 'No blockquote', 'Paste-ready text']) expect(n).toContain(want)
  // A quote of someone, with no paste word in the reply, stays a quote.
  expect(findBareLines('Taylor wrote:\n\n> Reminder emails ship for every booking this cycle and teams can turn them off per calendar\n> it is late')?.detail).not.toContain('blockquote')
})

test('bare-lines near-miss: bare lines, a Slack-named reply, and a one-paragraph block pass', () => {
  expect(findBareLines(BARE_OK)).toBeUndefined()
  expect(findBareLines(MARKED.replace('the cell text', 'the Slack post'))).toBeUndefined()
  expect(findBareLines('Paste this:\n\n```text\nReminder emails ship for every booking this cycle and teams can turn them off per calendar.\n```')).toBeUndefined()
  expect(findBareLines('- a bullet in my own prose, not a paste block, with plenty of words here.')).toBeUndefined()
})

// 6. Word count after a tighten pass

test('word-count: a tighten ask with no before and after count is a hit', () => {
  expect(findWordCount('tighten the PRD intro', 'Done, the intro is shorter now and keeps every fact.')?.quote).toBe('tighten')
  expect(findWordCount('deslop this post', 'Cleaned it up, `drafts/post.md` is ready.')?.check).toBe('word-count')
  expect(findWordCount('cut it by half', 'Cut to 260 now.')?.check).toBe('word-count')
})

test('word-count near-miss: a fix ask, a mod or file name, a code span, or cut aimed at work is no tighten ask', () => {
  const done = 'Fixed two things in the hook and ran the tests.'
  expect(findWordCount('if you find something to fix do so', done)).toBeUndefined()
  expect(findWordCount('audit mods/deslop-auto and if you find something to fix do so', done)).toBeUndefined()
  expect(findWordCount('check why deslop-auto timed out, and deslop_verify.py too', done)).toBeUndefined()
  expect(findWordCount('look at the `deslop` errors log', done)).toBeUndefined()
  expect(findWordCount('cut a ticket for it and cut scope to the MVP', done)).toBeUndefined()
  expect(findWordCount('/deslop drafts/post.md', done)?.quote).toBe('deslop')
  expect(findWordCount('cut this down', done)?.quote).toBe('cut')
})

test('word-count near-miss: both numbers stated, no tighten ask, or a question back', () => {
  expect(findWordCount('tighten the PRD intro', 'Done: `words 420 -> 260`.')).toBeUndefined()
  expect(findWordCount('shorten it', 'Went from 420 to 260 words.')).toBeUndefined()
  expect(findWordCount('de-slop the brief', 'Brief is 1,200 → 700 words.')).toBeUndefined()
  expect(findWordCount('what is open this week', 'Three items are open.')).toBeUndefined()
  expect(findWordCount('tighten it', 'Which file, the PRD or the brief?')).toBeUndefined()
  expect(findWordCount(undefined, 'Done.')).toBeUndefined()
})

test('hook: a tighten prompt then a reply with no counts puts the word-count note into the next prompt', async ($, on) => {
  world(on)
  await $.classic.UserPromptSubmit({ prompt: 'tighten the intro' })
  await reply($, 'Done, `drafts/intro.md` is tighter.')
  const ctx = (await prompt($)).additionalContext ?? []
  expect(ctx[1]).toContain('Robin asked to tighten and the reply did not state the word count before and after')
  expect(ctx[1]!.includes(String.fromCharCode(0x2014))).toBe(false)
})

test('hook: a reply with bare-line breaks notes it; the same reply after a plain prompt has no word-count hit', async ($, on) => {
  const w = world(on)
  await $.classic.UserPromptSubmit({ prompt: 'write the cell' })
  await copy($)
  await reply($, MARKED)
  const ctx = (await prompt($)).additionalContext ?? []
  expect(ctx[1]).toContain('"- " or "* " marker or a closing period')
  expect(w.toasts).toEqual(['reply-check: flagged bare-lines in the last reply'])
})

// 7 to 16. Turn checks

const T = (answer: string, extra: Partial<Turn> = {}): Turn => ({ answer, tools: [], ...extra })
const ran = (tool: string, input: Record<string, unknown> = {}, ok = true): ToolRec => ({ tool, input, ok })
const kinds = (hs: readonly (Hit | undefined)[]) => hs.filter(h => h !== undefined).map(h => h!.check)

// 1. per-turn tool tracking

test('tracking: tool calls this turn count, a failed call does not, and a new prompt resets them', async ($, on) => {
  // A copy is owed only for receipted text: the draft has its receipt.
  receiptWorld(on, await receipt(DRAFT))
  await prompt($)
  await copy($)
  await reply($, `Paste this:\n\n\`\`\`text\n${DRAFT}\n\`\`\``)
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
  await $.tool.call({ tool: 'Bash', command: 'pbcopy FAIL < x' })
  await reply($, `Paste this:\n\n\`\`\`text\n${DRAFT}\n\`\`\``)
  const ctx = (await prompt($)).additionalContext ?? []
  expect(ctx[1]).toContain('no clipboard copy this turn')
})

test('tracking: a pbcopy from an earlier turn does not cover this turn', async ($, on) => {
  receiptWorld(on, await receipt(DRAFT.replace('today', 'now')))
  await copy($)
  await reply($, 'Done `ok`.')
  await prompt($)
  await reply($, `Paste this:\n\n\`\`\`text\n${DRAFT.replace('today', 'now')}\n\`\`\``)
  expect(((await prompt($)).additionalContext ?? [])[1]).toContain('Push it to the clipboard')
})

// 2. brain-only

test('brain-only: "slide is rewritten" with no slides, ticket or chat write is a hit', () => {
  expect(findBrainOnly(T('The pricing slide is rewritten.'))?.quote).toBe('The pricing slide is rewritten.')
  expect(findBrainOnly(T('Updated the project description with the new scope.'))?.check).toBe('brain-only')
  expect(findBrainOnly(T('Posted the post.', { tools: [ran('mcp__claude_ai_Slack__slack_read_channel')] }))?.check).toBe('brain-only')
})

test('brain-only near-miss: a real write ran, the reply says draft or untouched, or no outbound noun', () => {
  expect(findBrainOnly(T('The pricing slide is rewritten.', { tools: [ran('mcp__claude_ai_Google_Slides__update_presentation')] }))).toBeUndefined()
  expect(findBrainOnly(T('Ticket updated.', { tools: [ran('mcp__claude_ai_Linear__save_issue')] }))).toBeUndefined()
  expect(findBrainOnly(T('Posted the post.', { tools: [ran('mcp__claude_ai_Slack__slack_send_message')] }))).toBeUndefined()
  expect(findBrainOnly(T('Ticket updated.', { tools: [ran('mcp__claude_ai_Linear__save_issue', {}, false)] }))?.check).toBe('brain-only')
  expect(findBrainOnly(T('Slide draft (brain only) is rewritten. Deck untouched.'))).toBeUndefined()
  expect(findBrainOnly(T('Updated the hook and pushed `abc1234`.'))).toBeUndefined()
})

// 3. clipboard

test('clipboard: paste-ready fence with no clipboard push, a drafts/ edit with no fence, a blockquote draft', () => {
  expect(kinds(findClipboard(T(`Cell text:\n\n\`\`\`text\n${DRAFT}\n\`\`\``)))).toEqual(['clipboard'])
  const edit = ran('Edit', { file_path: '/Users/you/Projects/team-brain/drafts/post.md' })
  expect(findClipboard(T('Edited the post, it is shorter now.', { tools: [edit] }))[0]).toEqual({ check: 'show-text', quote: 'drafts/post.md', detail: '' })
  const quoted = `Paste this message:\n\n> ${DRAFT}\n> Thanks, Robin`
  // The blockquote part is bare-lines' (findBareLines).
  expect(kinds(findClipboard(T(quoted, { tools: [ran('Bash', { command: 'pbcopy < a.txt' })] })))).toEqual([])
  expect(kinds(findClipboard(T(quoted)))).toEqual(['clipboard'])
  expect(findBareLines(quoted)?.check).toBe('bare-lines')
})

test('clipboard near-miss: pushed with pbcopy or Set-Clipboard, a fence after a drafts/ edit, a quote of the owner, a bash fence', () => {
  const fence = `Cell text:\n\n\`\`\`text\n${DRAFT}\n\`\`\``
  expect(findClipboard(T(fence, { tools: [ran('Bash', { command: 'pbcopy < /tmp/a.txt' })] }))).toEqual([])
  expect(findClipboard(T(fence, { tools: [ran('PowerShell', { command: 'Get-Content a.txt -Raw | Set-Clipboard' })] }))).toEqual([])
  const edit = ran('Write', { file_path: 'drafts/post.md' })
  expect(findClipboard(T(fence, { tools: [edit, ran('Bash', { command: 'pbcopy < drafts/post.md' })] }))).toEqual([])
  expect(findClipboard(T('Done.', { tools: [ran('Edit', { file_path: 'drafts-archive/old.md' })] }))).toEqual([])
  expect(findClipboard(T(`Robin said on Monday:\n\n> ${DRAFT}\n> That is the bar.`))).toEqual([])
  expect(findClipboard(T('Run:\n\n```bash\ngit push origin main && echo done for the channel today all good ok\n```'))).toEqual([])
})

// 10. restart-ask: no resume or restart as the owner's step

test('restart-ask: claude --resume, /resume, restart Claude Code or the session handed to Robin is a hit', () => {
  expect(findRestartAsk('Run `claude --resume 4e1f` in a new tab.')?.quote).toBe('claude --resume')
  expect(findRestartAsk('Type `/resume` and pick this session.')?.check).toBe('restart-ask')
  expect(findRestartAsk('Please restart Claude Code so the mod loads.')?.check).toBe('restart-ask')
  expect(findRestartAsk('Then restart the session.')?.check).toBe('restart-ask')
  expect(findRestartAsk('Run /reload-plugins to load it.')?.check).toBe('restart-ask')
})

test('restart-ask near-miss: a line that says not to, a /resume path, a plain restart of a server', () => {
  expect(findRestartAsk('No need to restart the session; I ran `claude -p` instead.')).toBeUndefined()
  expect(findRestartAsk('Edited mods/resume-fix/register.ts.')).toBeUndefined()
  expect(findRestartAsk('Restart the dev server with `npm run dev`.')).toBeUndefined()
})

// 6. save-offer

test('save-offer: asking or offering to save, commit or push, or suggesting /save, is a hit', () => {
  expect(findSaveOffer('Want me to commit and push?')?.quote).toBe('Want me to commit')
  expect(findSaveOffer('Shall I save this?')?.check).toBe('save-offer')
  expect(findSaveOffer('Next: run `/save` to keep it.')?.check).toBe('save-offer')
})

test('save-offer near-miss: a save that already ran, a negation, a /save path', () => {
  expect(findSaveOffer('Saved and pushed `abc1234`.')).toBeUndefined()
  expect(findSaveOffer('Ran `/save`, pushed.')).toBeUndefined()
  expect(findSaveOffer('I never ask to push; it is done.')).toBeUndefined()
  expect(findSaveOffer('Edited mods/save/SKILL.md.')).toBeUndefined()
})

// 10. other-threads

test('other-threads: a last heading or last line with still open, open calls or also pending is a hit', () => {
  expect(findOtherThreads(T('## Done\nPosted.\n\n## Still open\nSaved filters'))?.quote).toBe('Still open')
  expect(findOtherThreads(T('Posted `a`.\nAlso pending: the Pat post.'))?.check).toBe('other-threads')
})

test('other-threads near-miss: Robin asked what is open, or the words sit mid-reply', () => {
  expect(findOtherThreads(T('## Still open\nSaved filters', { prompt: 'what is still open' }))).toBeUndefined()
  expect(findOtherThreads(T('## Still open\nItem.\n\n## Next\nPost it.'))).toBeUndefined()
  expect(findOtherThreads(T('Posted `a`.'))).toBeUndefined()
})

// 11. md-fence

test('md-fence: a ```markdown or ```md fence with ## lines is a hit', () => {
  expect(findMdFence('```markdown\n## DESIRED OUTCOME\nReminders go out\n```')?.quote).toBe('## DESIRED OUTCOME')
  expect(findMdFence('```md\n## WHAT\nx\n```')?.check).toBe('md-fence')
})

test('md-fence near-miss: ```ini with [SECTION] headers, a markdown fence with no ## line, ## outside a fence', () => {
  expect(findMdFence('```ini\n[DESIRED OUTCOME]\nReminders go out\n```')).toBeUndefined()
  expect(findMdFence('```markdown\nReminders go out a day early\n```')).toBeUndefined()
  expect(findMdFence('## Done\nPosted `a`.')).toBeUndefined()
})

// Notes and the hook

test('every turn note names its fix and carries no em dash', () => {
  const t = T(
    'The pricing slide is rewritten.\n\nRun `claude --resume 4e1f` then want me to push?\n\n```markdown\n## WHAT\nx\n```\n\n1. A\n2. B\n\nWhich first?',
  )
  const hits = checkTurn(t)
  expect(hits.map(h => h.check)).toEqual([
    'brain-only', 'restart-ask', 'save-offer', 'md-fence',
  ])
  const n = noteText(hits)
  for (const want of [
    'Say it is a brain draft only',
    'run a fresh headless process instead',
    'Save and push without asking',
    'Use ```ini with [SECTION] headers',
  ])
    expect(n).toContain(want)
  expect(n.includes('—')).toBe(false)
  const more = noteText([
    ...findClipboard(T(`Paste:\n\n> ${DRAFT}\n> Thanks`, { tools: [ran('Edit', { file_path: 'drafts/a.md' })] })),
    findBareLines(`Paste:\n\n> ${DRAFT}\n> Thanks`)!,
    findOtherThreads(T('x\nStill open: y'))!,
  ])
  for (const want of ['Push it to the clipboard', 'Show the full text', 'No blockquote', 'Other threads stay in the waiting list'])
    expect(more).toContain(want)
  expect(more.includes('—')).toBe(false)
})

test('hook: a ticket write this turn clears brain-only; the same claim with no write is noted', async ($, on) => {
  const w = world(on)
  await prompt($)
  await $.tool.call({ tool: 'mcp__claude_ai_Linear__save_issue', id: 'ACM-1' })
  await reply($, 'Ticket description updated `ACM-1`.')
  expect((await prompt($)).additionalContext).toEqual(['from beneath'])
  await reply($, 'Ticket description updated `ACM-2`.')
  expect(((await prompt($)).additionalContext ?? [])[1]).toContain('with no write call this turn')
  expect(w.toasts).toEqual(['reply-check: flagged brain-only in the last reply'])
})

// Checks 17 to 30

test('asked-already: a suggestion to ask a named person with no Slack read is a hit', () => {
  expect(findAskedAlready(T('Ask Jamie for the Sync date.'))?.detail).toBe('Jamie')
  expect(findAskedAlready(T('Next: ping Taylor on the owner field.'))?.check).toBe('asked-already')
})

test('asked-already near-miss: a chat thread read this turn, a tool name, a negation, a ticket tool', () => {
  const read = ran('mcp__claude_ai_Slack__slack_read_thread', { channel_id: 'C1' })
  expect(findAskedAlready(T('Ask Jamie for the sync date.', { tools: [read] }))).toBeUndefined()
  expect(findAskedAlready(T('Ask Linear for the project list.'))).toBeUndefined()
  expect(findAskedAlready(T('No need to ask Jamie; he answered.'))).toBeUndefined()
  expect(findAskedAlready(T('I used AskUserQuestion once.'))).toBeUndefined()
})

// reask also covers a push ask with no write.
test('reask: "push to linear" with no ticket write is a hit', () => {
  expect(findReask(T('Running the stress test first.', { prompt: 'yes push it to linear' }))).toEqual({ check: 'reask', quote: 'push it to linear', detail: 'push' })
  expect(findReask(T('Held.', { prompt: 'push the WHAT line to P-ACM-26' }))?.detail).toBe('push')
  // A push ask answered with a confirm question is the push part, named once.
  expect(findReask(T('Ready.\nShould I push it?', { prompt: 'yes push it to linear' }))?.detail).toBe('push')
})

// There is no send-now check (the brain never sends): "send it to her" answered with an A/B draws no note.
test('send-now is cut: "send it to her" answered with an A/B or a question is no hit', () => {
  expect(findReask(T('A) paste it yourself\nB) I rewrite it\n\nWhich?', { prompt: 'send it to her' }))).toBeUndefined()
  const t = T('A) paste it yourself\nB) I rewrite it\n\nWhich?', { prompt: 'send it to her' })
  expect(noteText(checkTurn(t)).includes('word for word')).toBe(false)
})

test('reask push near-miss: the write ran, a gate denied it, a question, a git push', () => {
  const w = ran('mcp__claude_ai_Linear__save_project', { id: 'P-ACM-26' })
  expect(findReask(T('Pushed.', { prompt: 'push to linear', tools: [w] }))).toBeUndefined()
  const d: ToolRec = { ...w, ok: false, denied: true }
  expect(findReask(T('prd-check denied it.', { prompt: 'push to linear', tools: [d] }))).toBeUndefined()
  expect(findReask(T('Yes.', { prompt: 'should we push to linear?' }))).toBeUndefined()
  expect(findReask(T('Done.', { prompt: 'push the brain' }))).toBeUndefined()
})

test('reask: a yes prompt and a confirm question at the end is a hit', () => {
  expect(findReask(T('Ready.\nShould I write all 20?', { prompt: 'yes to all' }))?.detail).toBe('confirm')
  expect(findReask(T('Drafted.\nConfirm before I cancel them?', { prompt: 'ok' }))?.check).toBe('reask')
})

test('reask near-miss: no yes in the prompt, or no confirm question', () => {
  expect(findReask(T('Should I write all 20?', { prompt: 'what would you change' }))).toBeUndefined()
  expect(findReask(T('Cancelled all 20 `ACM-1..20`.', { prompt: 'yes' }))).toBeUndefined()
  expect(findReask(T('Should I write it?', { prompt: 'yesterday was the review' }))).toBeUndefined()
})

test('retry-denied: the same call after a denial is a hit; a changed call or a retry after an error is not', () => {
  const call = (ok: boolean, denied: boolean, cmd = 'gh gist create a.md'): ToolRec => ({ tool: 'Bash', input: { command: cmd }, ok, denied })
  expect(findRetryDenied(T('x', { tools: [call(false, true), call(false, true)] }))?.quote).toBe('Bash')
  expect(findRetryDenied(T('x', { tools: [call(false, true), call(true, false, 'gh gist list')] }))).toBeUndefined()
  expect(findRetryDenied(T('x', { tools: [call(false, false), call(true, false)] }))).toBeUndefined()
})

test('no-push: a brain edit with no git push this turn is a hit', () => {
  const e = ran('Edit', { file_path: '/Users/you/Projects/team-brain/knowledge/org/x.md' })
  expect(findNoPush(T('Edited.', { tools: [e] }))?.quote).toBe('knowledge/org/x.md')
  expect(findNoPush(T('Edited.', { tools: [e, ran('Bash', { command: 'git commit -m x' })] }))?.check).toBe('no-push')
})

test('no-push near-miss: pushed, a worktree copy, another repo, a pull batch running', () => {
  const e = ran('Edit', { file_path: '/Users/you/Projects/team-brain/knowledge/org/x.md' })
  expect(findNoPush(T('Pushed.', { tools: [e, ran('Bash', { command: 'git -C ~/Projects/team-brain push' })] }))).toBeUndefined()
  expect(findNoPush(T('x', { tools: [ran('Edit', { file_path: '/Users/you/Projects/team-brain/.claude/worktrees/a/x.md' })] }))).toBeUndefined()
  expect(findNoPush(T('x', { tools: [ran('Edit', { file_path: '/Users/you/Projects/product/x.ts' })] }))).toBeUndefined()
  expect(findNoPush(T('x', { tools: [e, ran('Bash', { command: 'bash scripts/batch-pull.sh &' })] }))).toBeUndefined()
})

// other-threads also flags a repeated closing question, one rule line.
test('other-threads (repeat-ask merged): the same closing question as the previous reply is a hit', () => {
  const q = 'Saved Filters: grade it Met or Not met?'
  expect(findOtherThreads(T(`Posted.\n${q}`, { prevAsk: q }))).toEqual({ check: 'other-threads', quote: q, detail: 'repeat' })
  expect(findOtherThreads(T('Posted.\nSaved Filters, grade it Met or Not met?', { prevAsk: q }))?.detail).toBe('repeat')
  // The repeat counts even when Robin asked what is open.
  expect(findOtherThreads(T(`Posted.\n${q}`, { prevAsk: q, prompt: 'what is still open' }))?.detail).toBe('repeat')
  expect(noteText([findOtherThreads(T(`Posted.\n${q}`, { prevAsk: q }))!])).toContain('the same question as the previous reply')
})

test('other-threads repeat near-miss: a new question, a short one, no previous question', () => {
  const q = 'Saved Filters: grade it Met or Not met?'
  expect(findOtherThreads(T('Posted.\nWhich post goes out first today?', { prevAsk: q }))).toBeUndefined()
  expect(findOtherThreads(T('Ok?', { prevAsk: 'Ok?' }))).toBeUndefined()
  expect(findOtherThreads(T(`x\n${q}`))).toBeUndefined()
})

test('greeting: message text opening with "Hi Taylor," is a hit; plain text or a non-greeting is not', () => {
  const msg = 'Hi Taylor,\nThe list of screens we want design to look at this cycle is below, one line each for you.'
  expect(findGreeting(`Draft:\n\n\`\`\`text\n${msg}\n\`\`\``)?.quote).toBe('Hi Taylor,')
  const plain = msg.replace('Hi Taylor,\n', '')
  expect(findGreeting(`Draft:\n\n\`\`\`text\n${plain}\n\`\`\``)).toBeUndefined()
  expect(findGreeting('Hi Taylor, that was quick.')).toBeUndefined()
})

test('reply check notes name their fix and carry no em dash', () => {
  const hits = [
    findAskedAlready(T('Ask Jamie.'))!,
    findReask(T('x', { prompt: 'push to linear' }))!, findReask(T('x\nConfirm?', { prompt: 'yes' }))!,
    findRetryDenied(T('x', { tools: [{ tool: 'Bash', input: {}, ok: false, denied: true }, { tool: 'Bash', input: {}, ok: false, denied: true }] }))!,
    findNoPush(T('x', { tools: [ran('Write', { file_path: '/Users/you/Projects/team-brain/a.md' })] }))!,
    findOtherThreads(T('x\nGrade it Met or Not met?', { prevAsk: 'Grade it Met or Not met?' }))!,
    findGreeting('```text\nHey Robin,\none two three four five six seven eight nine ten eleven twelve\n```')!,
  ]
  expect(hits.every(h => h !== undefined)).toBe(true)
  const n = noteText(hits)
  for (const want of [
    'Check open asks before suggesting one', 'Push now', 'One yes covers the batch',
    'Never retry a denied call', 'Commit and push',
    'Raise an open call once', 'no greeting by name',
  ])
    expect(n).toContain(want)
  expect(n.includes('\u2014')).toBe(false)
})

test('hook: a denied call sent again is noted; the previous reply question carries to the next reply', async ($, on) => {
  mountBrain(on)
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({ additionalContext: ['from beneath'] }))
  on('tool.call', (_, e) => (JSON.stringify(e).includes('DENYME') ? { deny: 'no' } : { result: { ok: true } }))
  await prompt($)
  await $.tool.call({ tool: 'Bash', command: 'echo DENYME' })
  await $.tool.call({ tool: 'Bash', command: 'echo DENYME' })
  await reply($, 'Done `x`.\nGrade Saved Filters Met or Not met?')
  expect(((await prompt($)).additionalContext ?? [])[1]).toContain('Never retry a denied call')
  await reply($, 'Posted `y`.\nGrade Saved Filters Met or Not met?')
  expect(((await prompt($)).additionalContext ?? [])[1]).toContain('Raise an open call once')
})

// Misfire shapes. Hook inputs written the way a transcript records them.
const HANDBACK =
  '<system-reminder>\n<tools-used-before-summary>Grep</tools-used-before-summary>\n</system-reminder>\n' +
  'Another Claude session sent a message:\n<agent-message from="a1b2c3d4e5f607182">\n[Subagent hand-back] The report follows:\n' +
  '  All five drafts went through the full deslop pass. P-ACM-29 holes are carried, still unanswered ("save for later").\n</agent-message>'

test('a hand-back opening with a system-reminder is not Robin asking to de-slop', async ($, on) => {
  world(on)
  await $.classic.UserPromptSubmit({ prompt: HANDBACK })
  await reply($, `All 5 jobs are finished and saved.\n\n${Array.from({ length: 10 }, (_, i) => `- \`item ${i}\``).join('\n')}`)
  const ctx = (await prompt($)).additionalContext ?? []
  expect(ctx.join(' ')).not.toContain('Robin asked to')
})

test('a machine prompt with no source drops the prompt Robin typed before it', async ($, on) => {
  world(on)
  await $.classic.UserPromptSubmit({ prompt: 'tighten the intro', source: 'user' } as never)
  await $.turn.complete({ answer: '', durationMs: 1, isAborted: true, turnId: 't0', reason: 'aborted' } as never)
  await $.classic.UserPromptSubmit({ prompt: '<task-notification>\n<summary>Agent "De-slop drafts" finished</summary>\n</task-notification>' })
  await reply($, 'The de-slop agent is done; `drafts/a.md` is in.')
  expect(((await prompt($)).additionalContext ?? []).join(' ')).not.toContain('word count')
})

test('a de-slop handed to an agent owes no counts yet', async ($, on) => {
  world(on)
  await $.classic.UserPromptSubmit({ prompt: 'deslop the 12 stress files' })
  await $.tool.call({ tool: 'Agent', description: 'De-slop 12 PRD stress files', prompt: 'run the deslop skill on all 12 files' })
  await reply($, 'Launched `De-slop 12 PRD stress files` in the background.')
  expect(((await prompt($)).additionalContext ?? []).join(' ')).not.toContain('word count')
})

test('column tables in a fence are not paste-ready text', () => {
  const status = 'Three agents are still running:\n\n```\nDe-slop of PRD stress     working on the first file, nothing committed yet\nWeek view copy            file committed, report not in yet\nHoliday hours page        still drafting\n```\n\nMore soon.'
  const perms =
    'Rooms for Wednesday:\n\n```\nRoom A     morning slots        two left, both after 10\nRoom B     afternoon slots      full until Thursday\nPatio      evening slots        closed for the holiday\n```'
  const picks =
    'Options:\n\n```\n1  Week view first      ship the new week view before the holiday rush\n2  Reminder copy        rewrite the reminder email and try it on Friday\n3  All of the above\n```\n\nWhich one?'
  for (const a of [status, perms, picks]) expect(kinds(findClipboard(T(a)))).toEqual([])
  // Near miss: a real message in a fence still needs the clipboard.
  const taylor = 'Here is the reply to Taylor:\n\n```\n@Taylor it is in the PRD now: one email every Friday, only when there are new cancelled bookings, listing all of them.\n\nI do not know yet what the support team expects, so I am asking them first.\n```'
  expect(kinds(findClipboard(T(taylor)))).toEqual(['clipboard'])
})

test('a ```text pick list or explanation is not paste-ready; a draft to send still is', () => {
  // Replies shaped like ones that drew the clipboard note by mistake.
  const features =
    '**Three ways to lay out the week view**\n\n```text\nA. Columns per day: bookings stacked by start time, close to the old view\nB. Rows per room: each room across the week, so empty slots stand out\nC. Agenda list: one line per booking, sorted by day, easiest on a phone\n```\n\nTell me if you want A, B or C.'
  const options =
    'The week view can show reminders two ways.\n\n```text\nA. A bell on each booking\n   the bell turns grey once the reminder has gone out\n\nB. A reminders column on the right\n   one line per booking with the time its reminder goes out\n```\n\nWant me to mock up A first?'
  const explain =
    'How the Stop check works:\n\n```text\nThe hook reads the finished reply, runs every check on it, and on a hit sends it back with the fix list so the corrected reply goes out in the same turn.\n```'
  for (const a of [features, options, explain]) expect(kinds(findClipboard(T(a)))).toEqual([])
  // Plainly for pasting: a draft or post named above the fence, a reply to someone, an email,
  // or text that opens like a message or ends on a sign-off.
  const sends = [
    `Draft for #product-team:\n\n\`\`\`text\n${DRAFT}\n\`\`\``,
    `Here is the reply to Jordan:\n\n\`\`\`\n${DRAFT}\n\`\`\``,
    `**Email to the customer**\n\n\`\`\`text\n${DRAFT}\n\`\`\``,
    `Ready:\n\n\`\`\`text\nHi team, ${DRAFT}\n\`\`\``,
    `Ready:\n\n\`\`\`text\n${DRAFT}\nThanks, Robin\n\`\`\``,
  ]
  for (const a of sends) expect(kinds(findClipboard(T(a)))).toEqual(['clipboard'])
  // A paste-ready fence next to an explanation fence is still caught, and each fence has its own lead.
  expect(kinds(findClipboard(T(`${explain}\n\nPost text:\n\n\`\`\`text\n${DRAFT}\n\`\`\``)))).toEqual(['clipboard'])
  expect(kinds(findClipboard(T(`Post text:\n\n\`\`\`text\n${DRAFT}\n\`\`\`\n\n${explain}`)))).toEqual(['clipboard'])
  expect(findClipboard(T(`Post text:\n\n\`\`\`text\n${DRAFT}\n\`\`\`\n\n${features}`))[0]!.detail).toBe('1')
})

// Clipboard blocks that are not paste-ready text.
// Each case is a made-up reply of a kind that drew the note by mistake; none of them hands the owner text to paste and send.
test('the five false clipboard blocks no longer fire', () => {
  // A teammate's incoming message, quoted.
  const incoming =
    "Taylor sent this in the team chat this morning, answering your note about the new booking page:\n\n```text\nLooks great so far!\nbut does it show where the reminders go, and who gets the follow-up email?\n```\n\nTaylor is asking where the page shows reminders for a booked slot. You haven't answered yet."
  // A status list, the drafts copied in an earlier turn.
  const status =
    "I looked again at 17:20. The only new message since 16:45 is the calendar bot's, and none of the three has an answer from you yet.\n\n```text\n1. Riley, #ops (10:52): asks if Saturday slots open next month. No replies yet\n2. Quinn, #design (10:15): shared two icons for the holiday banner. Casey liked the second\n3. Jordan, email (9:40): the export file opened fine. Waiting on your \"Got it\"\n```\n\nThe drafts are the same, and all three are on your clipboard, numbered."
  // An A or B option list.
  const options =
    "I didn't find a pricing deck in the brain or in Slack. Taylor sent two lists of notes today, and only one is about a deck:\n\n```text\nA  Spring pricing deck (Google Slides), Taylor 9:20, #product-team\n   - Slide 2: put the three plans side by side\n   - Goal: sales can explain the new group rate in a minute\n\nB  Holiday hours page (prototype page), Taylor 13:05, group chat\n   - Show closed days in grey on the calendar\n```\n\nMy pick is A, since it's the one about a deck. Say A or B."
  // A message already posted.
  const posted =
    'Yes. I posted it as a reply in your group thread with Taylor, and when I read the thread back afterwards it was there: [message](https://example.slack.com/archives/C0/p1).\n\n```text\nHere it is: https://example.slack.com/archives/C07/p17\nRiley: "Saturday slots open on the 1st, I will pin it"\n```\n\nSlack added an app footer line under it. Taylor hasn\'t replied yet.'
  // Text still in de-slop review, not on the clipboard yet.
  const review =
    "1. Taylor hasn't answered.\n\n2. The #marketing follow-up is drafted. A last de-slop review is still running, so it's not on your clipboard yet.\n\n```text\n<@U00000000> following up on this\nCould marketing send the list of launch assets it needs for the booking page? A rough list is fine for now.\n```\n\nWhen the review is done, I'll put the text on your clipboard."
  for (const a of [incoming, options, posted, review]) expect(kinds(findClipboard(T(a)))).toEqual([])
  expect(kinds(findClipboard(T(status, { copiedBefore: true })))).toEqual([])
  // Near misses that stay caught: a draft reply to an incoming message, an option list the lead
  // calls drafts to paste, and "on your clipboard" with no copy this session.
  const reply = `Taylor asked where the reminders show. Draft reply to Taylor:\n\n\`\`\`text\n${DRAFT}\n\`\`\``
  const draftPicks = 'Two drafts, pick one to paste:\n\n```text\nA: Customers can open the demo link without signing in, the preview server needs a public URL\nB: Good idea, I will move it to the preview server\n```'
  const claimed = `This reply is on your clipboard, ready to paste:\n\n\`\`\`text\n${DRAFT}\n\`\`\``
  for (const a of [reply, draftPicks, claimed]) expect(kinds(findClipboard(T(a)))).toEqual(['clipboard'])
  expect(kinds(findClipboard(T(claimed, { copiedBefore: true })))).toEqual([])
  // A label lead with a message noun still counts; the old bare-noun leads do not.
  expect(kinds(findClipboard(T(`Slack post:\n\n\`\`\`text\n${DRAFT}\n\`\`\``)))).toEqual(['clipboard'])
  expect(kinds(findClipboard(T(`The thread has 4 messages since the bot's post at 21:03.\n\n\`\`\`text\n${DRAFT}\n\`\`\``)))).toEqual([])
})

// /load (scripts/load.sh) prints "(restart Claude Code)" and "(run
// /reload-plugins)"; a reply that relays that tool output is a report, not an ask.
test('a restart or reload relayed from tool output is no restart ask', () => {
  const out = 'mod my-messages: updated from 1.2.0 to 1.3.0 (restart Claude Code)\nmod rule-locks: stale cache refreshed (run /reload-plugins)\nhooks: none'
  const said = restartPhrases(out)
  expect(said).toEqual(['restart claude code', '/reload-plugins'])
  // A relayed install line.
  const relay = '```text\nInstall     my-messages updated to 1.3.0, reply-check to 0.8.14 (restart Claude Code to use them)\n```'
  expect(findRestartAsk(relay, said)).toBeUndefined()
  expect(findRestartAsk('- rule-locks: stale cache refreshed (/reload-plugins)', said)).toBeUndefined()
  // Still caught: no such tool output this turn, or a line that hands Robin the step outright.
  expect(findRestartAsk(relay)?.check).toBe('restart-ask')
  expect(findRestartAsk('Run `/reload-plugins`: this session is running an older copy of the reply-check mod.', said)?.check).toBe('restart-ask')
  expect(findRestartAsk('Please restart Claude Code so the mod loads.', said)?.check).toBe('restart-ask')
  expect(findRestartAsk('Open a new tab and run `claude --continue`.', said)?.check).toBe('restart-ask')
  // Through checkTurn: the phrases ride on the tool record that printed them.
  const t = T(relay, { tools: [{ ...ran('Bash', { command: 'bash scripts/load.sh' }), said }] })
  expect(kinds(checkTurn(t))).not.toContain('restart-ask')
  expect(kinds(checkTurn(T(relay)))).toContain('restart-ask')
})

test('a background agent edit is not the main reply edit with no push', async ($, on) => {
  world(on)
  await $.classic.UserPromptSubmit({ prompt: 'anything else? keep going' })
  await $.tool.call({ tool: 'Edit', file_path: '/Users/you/Projects/team-brain/drafts/2026-03-10-prd-review/P-ACM-27-holiday-hours.md', old_string: 'a', new_string: 'b', agentId: 'a7' } as never)
  await reply($, 'Two more agents are running: `Holiday hours copy`, `De-slop of PRD stress`.')
  const ctx = ((await prompt($)).additionalContext ?? []).join(' ')
  expect(ctx).not.toContain('no git push ran')
  expect(ctx).not.toContain('had no fenced block')
  // Near miss: the main loop's own brain edit still needs its push.
  await $.classic.UserPromptSubmit({ prompt: 'fix the typo' })
  await $.tool.call({ tool: 'Edit', file_path: '/Users/you/Projects/team-brain/knowledge/x.md', old_string: 'a', new_string: 'b' })
  await reply($, 'Fixed in `knowledge/x.md`.')
  expect(((await prompt($)).additionalContext ?? []).join(' ')).toContain('no git push ran')
})

test('a subagent prompt does not carry off the reply note', async ($, on) => {
  world(on)
  await $.classic.UserPromptSubmit({ prompt: 'tighten the intro' })
  await reply($, 'Done, `drafts/intro.md` is tighter.')
  expect((await $.classic.UserPromptSubmit({ prompt: 'brief', agent_id: 'a1' } as never)).additionalContext).toEqual(['from beneath'])
  expect(((await prompt($)).additionalContext ?? [])[1]).toContain('word count')
})

// One block when both checks fire.
test('REPLY-CHECK and VOCAB-CHECK on one turn become one block with one do-not-apologise tail', () => {
  const reply = noteText([{ check: 'line-cite', quote: 'x.md:12', detail: '' } as Hit])
  const r = oneBlock({ additionalContext: ['from auto-title', dashNoteText(2), hyphenNoteText(1), reply, 'FAN-OUT GATE'] })
  expect(r.additionalContext).toHaveLength(3)
  expect(r.additionalContext[0]).toBe('from auto-title')
  expect(r.additionalContext[2]).toBe('FAN-OUT GATE')
  const block = r.additionalContext[1]!
  expect(block.match(/do not apologise or re-send/g)?.length).toBe(1)
  expect(block.endsWith(ONE_TAIL)).toBe(true)
  expect(block).toContain('VOCAB-CHECK: your last reply had 2 em dashes.')
  expect(block).toContain('Use a comma, colon, full stop or split sentence instead.')
  expect(block).toContain('REPLY-CHECK: your last reply broke a rule.')
  expect(block.split('\n')).toHaveLength(4)
})

test('one check alone keeps its own note and tail', () => {
  const reply = noteText([{ check: 'line-cite', quote: 'x.md:12', detail: '' } as Hit])
  expect(oneBlock({ additionalContext: [reply] }).additionalContext).toEqual([reply])
  expect(oneBlock({ additionalContext: [dashNoteText(1), dashNoteText(2)] }).additionalContext).toEqual([dashNoteText(1), dashNoteText(2)])
  expect(oneBlock({} as { additionalContext?: string[] }).additionalContext).toBeUndefined()
})

// 56. open-ids: no ticket ids or PR numbers on a what's-open reply.
const OPEN = { prompt: "what's open" }

test('open-ids: a ticket id or PR number on a whats-open reply is a hit, parentheses included', () => {
  for (const [answer, quote] of [
    ['## Waiting on you\n1. Reply to Pat on the summary (OPS-799)', 'OPS-799'],
    ['## Top 3\n1. Review P-ACM-28 before Thursday', 'P-ACM-28'],
    ['## Top 3\n1. PRD for P-7 export filters', 'P-7'],
    ['## Top 3\n1. Review the bell spec, PR #2417', 'PR #2417'],
    ['## Top 3\n1. Approve #4120 for the pane', '#4120'],
    ['## Top 3\n1. Merge PR 512 and WEB-1203', 'WEB-1203, PR 512'],
    ['## Top 3\n1. Close [OPS-58](https://linear.app/x/OPS-58)', 'OPS-58'],
  ] as const)
    expect(findOpenIds(T(answer, OPEN))?.quote, answer).toBe(quote)
})

test('open-ids: the whats-open skill run or a waiting-on-you heading counts without the prompt', () => {
  const list = '1. Reply to Pat (ACM-83)'
  expect(findOpenIds(T(list, { tools: [ran('Skill', { skill: 'pm-brain:whats-open' })] }))?.check).toBe('open-ids')
  expect(findOpenIds(T(`## Waiting on you\n${list}`))?.check).toBe('open-ids')
  expect(findOpenIds(T(`**Open items**\n${list}`))?.check).toBe('open-ids')
  for (const p of ['whats open', 'what is still open?', "what's left for me", 'what do I owe', 'anything waiting on me'])
    expect(isOpenListTurn(T('x', { prompt: p })), p).toBe(true)
})

test('open-ids near-miss: link URLs, code, Source: lines, paths, standard names and ranks pass', () => {
  for (const answer of [
    '## Top 3\n1. Reply to Pat on the [cycle summary](https://linear.app/acme/issue/OPS-799)',
    '## Top 3\n1. Fix `ACM-83` naming in the script',
    '## Top 3\n1. Reply to Pat on the cycle summary\nSource: Linear OPS-799, PR #2417',
    '## Top 3\n1. Read knowledge/org/ACM-83.md first',
    '## Top 3\n1. Fix UTF-8, ISO-8601, SHA-256 and GPT-4 handling',
    '## Top 3\n1. The #1 pick: reply to Pat, then MVP-2 scope',
    '## Top 3\n```\nWEB-799 PR #12\n```\n1. Reply to Pat',
    '## Top 3\n> Pat: can you look at OPS-799?\n1. Reply to Pat',
  ])
    expect(findOpenIds(T(answer, OPEN)), answer).toBeUndefined()
})

test('open-ids uses the shared team-key list: every key fires, an unknown key does not', () => {
  for (const k of LINEAR_TEAM_KEYS) expect(findOpenIds(T(`## Top 3\n1. Fix ${k}-12`, OPEN))?.quote).toBe(`${k}-12`)
  expect(findOpenIds(T('## Top 3\n1. Fix ABC-12 and MVP-2', OPEN))).toBeUndefined()
  expect(pushTicketRx().test('push the WHAT line to WEB-1203')).toBe(true)
  expect(pushTicketRx().test('push the fix to UTF-8 handling')).toBe(false)
})

test('open-ids near-miss: an id outside a whats-open turn is left to VOCAB-CHECK', () => {
  expect(findOpenIds(T('## Done\nPushed the fix (OPS-799), PR #2417.', { prompt: 'fix the pane' }))).toBeUndefined()
})

test('open-ids note says give the title instead of the id, names its rule, no em dash', () => {
  const h = findOpenIds(T('## Waiting on you\n1. Reply (OPS-799)', OPEN))!
  expect(checkTurn(T('## Waiting on you\n1. Reply (OPS-799)', OPEN)).map(x => x.check)).toContain('open-ids')
  const note = noteText([h])
  expect(note).toContain('Give the title instead of the id')
  expect(note).toContain('No invented words')
  expect(note).not.toContain('\u2014')
})

// Near misses, one case per fix.

test('clipboard: a copy is owed only for receipted text; numbered status lists and "once that review comes back clean" pass', async () => {
  const fence = `Draft for #product-team:\n\n\`\`\`text\n${DRAFT}\n\`\`\``
  // No receipt yet: deslop-gate's send-gate holds the copy, so no clipboard demand.
  expect(kinds(findClipboard(T(fence, { receipted: new Set() })))).toEqual([])
  expect(kinds(findClipboard(T(fence, { receipted: new Set([DRAFT]) })))).toEqual(['clipboard'])
  // A numbered status list in a fence is read in the chat.
  const status =
    'Where the three stand:\n\n```text\n1. Riley, #ops: the Saturday slots question, no replies since 10:52\n2. Quinn, #design: the holiday banner icons, waiting on a pick\n3. Jordan, email: the export opened, waiting on your thanks\n```'
  expect(kinds(findClipboard(T(status)))).toEqual([])
  // Held back until the review is clean.
  const held = `Draft for #marketing:\n\n\`\`\`text\n${DRAFT}\n\`\`\`\n\nI'll copy it once that review comes back clean.`
  expect(kinds(findClipboard(T(held)))).toEqual([])
  // Near miss: a numbered list the lead calls a draft to paste is still owed.
  expect(kinds(findClipboard(T(`Draft to paste:\n\n\`\`\`text\n1. ${DRAFT}\n2. ${DRAFT}\n\`\`\``)))).toEqual(['clipboard'])
})

test('clipboard hook: the receipt on disk turns the demand on', async ($, on) => {
  receiptWorld(on, {})
  await prompt($)
  await reply($, `Paste this:\n\n\`\`\`text\n${DRAFT}\n\`\`\``)
  expect(((await prompt($)).additionalContext ?? []).join(' ')).not.toContain('Push it to the clipboard')
})

test('brain-only: negated sentences and other subjects pass; first-person claims still hit', () => {
  for (const a of [
    'I have not updated the ticket yet.',
    'Nothing was posted; the deck is as it was.',
    'The hook flags a reply that says the slide is rewritten.',
    'Taylor posted the deck in #gtm at 10:02.',
    'I read the ticket Jordan updated on Monday.',
  ])
    expect(findBrainOnly(T(a))).toBeUndefined()
  for (const a of ['I updated the project description with the new scope.', 'We rewrote slides 3 and 4.', 'The pricing slide is rewritten.', 'Ticket updated.'])
    expect(findBrainOnly(T(a))?.check).toBe('brain-only')
})

test('other-threads: a tail repeating this tab\'s own question or option passes', () => {
  const prevAsk = 'Should the hook skip read-only agents, A or B?'
  const prevOptions = ['A. Skip research and audit agents', 'B. Keep checking every agent']
  expect(findOtherThreads(T('Done `x`.\n\nStill open: skip read-only agents, A or B?', { prevAsk, prevOptions }))).toBeUndefined()
  expect(findOtherThreads(T('Done.\n\n## Still open\nA. Skip research and audit agents', { prevAsk, prevOptions }))).toBeUndefined()
  // Near miss: another thread's item still hits.
  expect(findOtherThreads(T('Done.\n\n## Still open\nThe Pat post on saved filters', { prevAsk, prevOptions }))?.check).toBe('other-threads')
})

test('restart-ask: Robin asked for resume, restart or bypass, or the fence is for someone else', () => {
  expect(findRestartAsk('Run `claude --resume 4e1f` in a new tab.', [], 'how do I resume this session?')).toBeUndefined()
  expect(findRestartAsk('Please restart Claude Code so the mod loads.', [], 'what is the bypass command')).toBeUndefined()
  const forPeer = 'Reply to Riley:\n\n```text\nHi Riley, restart Claude Code once the plugin update lands and it picks the mod up.\n```'
  expect(findRestartAsk(forPeer)).toBeUndefined()
  // Still caught: the prompt asked nothing of the kind and the step is handed to the owner.
  expect(findRestartAsk('Please restart Claude Code so the mod loads.', [], 'fix the pane')?.check).toBe('restart-ask')
  expect(kinds(checkTurn(T('Run `claude --resume 4e1f`.', { prompt: 'resume it for me' })))).not.toContain('restart-ask')
})

test('clipboard near-miss: clip, clip.exe, xclip, xsel and wl-copy count as a copy, like pbcopy', () => {
  const fence = `Post text:\n\n\`\`\`text\n${DRAFT}\n\`\`\``
  for (const command of ['clip < drafts/post.txt', 'cat a.txt | clip.exe', 'xclip -sel c < a.txt', 'xsel -b < a.txt', 'wl-copy < a.txt'])
    expect(findClipboard(T(fence, { tools: [ran('Bash', { command })] }))).toEqual([])
  expect(findClipboard(T(fence, { tools: [ran('PowerShell', { command: 'Get-Content a.txt | clip' })] }))).toEqual([])
})

test('line-cite: a Git Bash /c/ path into a brain on drive C is a brain path', () => {
  configure(settingsOf(CONFIG, ROWS, 'C:/Users/you/brain', TOPS))
  expect(findLineCites('See /c/Users/you/brain/docs/mods.md:12 for it.')).toBeDefined()
  expect(findLineCites('See C:/Users/you/brain/docs/mods.md:12 for it.')).toBeDefined()
  expect(findLineCites('See /c/Users/you/other/docs/mods.md:12 for it.')).toBeUndefined()
  setup()
})
