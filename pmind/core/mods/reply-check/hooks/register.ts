import type { EngineInterface, Register } from 'claude-code'
import { type Loaded, hintOnce, loadOrHint, norm, section } from './shared/brain-config'
import { CLIPBOARD, checkTurn, checkReply, clipboardBlocks, findBareLines, findDeslop, findDeslopAsk, findDraftReceipt, findWordCount, freshHits, hasReceipt, key, lastQuestion, optionLines, restartPhrases, type Hit, type ReceiptFs, type ToolRec, type Turn } from './reply'
import { noteText, rowIdOf, toastText } from './notes'
import { BLOCK_TIER, blocks, stopBlockText, stopCheck, tierIdOf } from './tiers'
import { type VocabHit, codeNote, findBareTicket, findMemoryName, findUnknown, rowHits, rowNote, slugRx, twoNames, vocabNoteText } from './vocab'
import { noteLog, questionsOf, shapeWarns, WARN_FAILED, warnFor, writesLog } from './ask'
import { MOD, S, configure, rowOf, settingsOf } from './settings'
import { type CheckRow, checksFor, checksHint, configAllows, loadChecks } from './shared/checks'
import { fire } from './shared/fires'
import { isMachinePrompt, isOwnerPrompt } from './shared/prompt'

export { BLOCK_TIER }

// reply-check: the Stop check on each main-thread reply, and the question checks on each
// AskUserQuestion, on the check library (core/scripts/checks/SCHEMA.md): pattern checks are
// checks.json rows, the rest is code in ./reply.ts, ./turn-habits.ts, ./vocab.ts and ./ask.ts.
//
// At Stop the finished reply is checked once; a block-tier hit (./tiers.ts BLOCK_TIER) blocks the
// stop with the fix list so the corrected reply goes out the same turn. Every other hit warns: its
// note joins the context of the owner's next prompt. The corrected reply after a block is checked
// too, never blocked again. Each hit logs one fire (./shared/fires.ts) with its rule.
// No brain.config.json: nothing is checked and one hint is shown. Acts only in a session inside
// brainRoot unless the config sets "scope": "global". Subagent turns pass.

const TURN_SOURCES = new Set([undefined, 'user', 'sdk', 'loop_wakeup', 'schedule_wakeup'])
const RESERVED = new Set(['tool', 'tool_use_id', 'agentId', 'requestMeta', 'consent'])
const inputOf = (e: object): Record<string, unknown> => Object.fromEntries(Object.entries(e).filter(([k]) => !RESERVED.has(k)))
const commandOf = (r: ToolRec): string => (typeof r.input.command === 'string' ? r.input.command : '')
export const DESLOP_ASK = /\bde-?slop\w*|\bdelsop\w*/i
export const MAX_TOOLS = 2000
const SEEN_CAP = 400_000

// Per module load.
let pending: string[] = []
let stopBlocked = false
let copiedEarlier = false
let lastPrompt: string | undefined
let previous = new Set<string>()
let prevAsk: string | undefined
let prevOptions: string[] = []
let tools: ToolRec[] = []
let turnOpen = false
let queued: { prompt?: string } | undefined
// The text the owner wrote this session and the turn's tools read or wrote, for vocab-unknown.
let ownerText = ''
let toolText = ''
// The question checks: a question answered, the log written, a note owed, the last dialog's size.
let answered = false
let logged = false
let owed = false
let lastAskCount: number | undefined

const noteCopies = (ts: readonly ToolRec[]) => {
  if (ts.some(r => r.ok && r.agentId === undefined && /^(Bash|PowerShell)$/.test(r.tool) && CLIPBOARD.test(commandOf(r)))) copiedEarlier = true
}
const endTurn = () => {
  turnOpen = false
  if (queued === undefined) return
  lastPrompt = queued.prompt
  queued = undefined
  stopCheck.ran = false
  stopBlocked = false
}

const toast = ($: Pick<EngineInterface, 'ui'>, text: string) => {
  try {
    $.ui.toast(text)
  } catch {
    // a toast that fails changes nothing
  }
}

const receiptFs = ($: EngineInterface): ReceiptFs => ({
  read: p => $.fs.read(p).then(t => (typeof t === 'string' ? t : undefined), () => undefined),
  list: p => $.fs.list(p).then(es => es.map(e => ({ name: e.name, mtimeMs: e.mtimeMs ?? 0 })), () => []),
})

const brainTops = new Map<string, string[]>()
const memoryRx = new Map<string, RegExp | undefined>()
const termsText = new Map<string, string>()

/** Loads config and rows into ./settings. Undefined: this session is not checked. */
async function ready($: EngineInterface): Promise<{ receiptsDir?: string } | undefined> {
  const l = await loadOrHint($, MOD)
  if (l.config === undefined) {
    hintOnce($, l.hint)
    return undefined
  }
  if (!l.inScope) return undefined
  const rows = await loadChecks($, l)
  const off = rows.length === 0 ? await checksHint($, l, MOD) : ''
  if (off) hintOnce($, off)
  const root = l.brainRoot
  if (!brainTops.has(root)) {
    const tops = await $.fs.list(root).then(es => es.filter(e => e.kind === 'dir' && !e.name.startsWith('.')).map(e => e.name), () => [] as string[])
    brainTops.set(root, tops)
  }
  configure(settingsOf(l.config, rows, root, brainTops.get(root)))
  // Unset: ship.py's default store.
  const rd = (typeof l.config.receiptsDir === 'string' ? l.config.receiptsDir.trim() : '') || '~/.claude/deslop-receipts'
  const receiptsDir = norm(rd, root, l.home, l.win) ?? rd
  if (!memoryRx.has(root)) memoryRx.set(root, slugRx(await memoryNames($, l)))
  if (!termsText.has(root)) {
    const t = section(l.config, 'paths').productTerms
    termsText.set(root, typeof t === 'string' && t !== '' ? await $.fs.read(`${root}/${t}`).then(String, () => '') : '')
  }
  return { receiptsDir }
}

// The names in the memory folders (the home folder's, the brain root's and the session folder's
// project), else a copy the memory-name row's params.copies names.
async function memoryNames($: EngineInterface, l: Loaded): Promise<string[]> {
  const list = async (d: string): Promise<string[]> => {
    try {
      return (await $.fs.list(d)).filter(f => f.kind === 'file' || f.isLink).map(f => f.name)
    } catch {
      return [] // not on this machine
    }
  }
  const names: string[] = []
  if (l.home !== '')
    for (const slug of new Set([l.home, l.brainRoot, l.cwd ?? ''].filter(p => p !== '').map(p => p.replace(/[^A-Za-z0-9]/g, '-'))))
      names.push(...(await list(`${l.home}/.claude/projects/${slug}/memory`)))
  if (names.length > 0) return names
  for (const c of checksFor(S.rows, 'reply').filter(r => r.id === 'memory-name').flatMap(r => (Array.isArray(r.params?.copies) ? (r.params!.copies as unknown[]) : []))) {
    const d = typeof c === 'string' && c !== '' ? norm(c, S.brainRoot, l.home, l.win) : null
    const copy = d === null ? [] : await list(d)
    if (copy.length > 0) return copy
  }
  return []
}

const deslopTurn = (prompt: string | undefined, ts: readonly ToolRec[]): boolean =>
  DESLOP_ASK.test(prompt ?? '') || ts.some(r => r.tool === 'Skill' && /deslop/i.test(String(r.input.skill ?? '')))

// The clipboard check asks for a copy only for text a receipt covers.
async function receiptedBlocks($: EngineInterface, answer: string, dir: string | undefined): Promise<Set<string>> {
  const out = new Set<string>()
  const bs = clipboardBlocks(answer)
  if (bs.length === 0 || dir === undefined) return out
  for (const b of bs) if (await hasReceipt(receiptFs($), dir, b)) out.add(b)
  return out
}

/** Whether a code check runs: its checks.json row (the brain's or the owner's layer) has a tier at
 *  this place and its whenConfig and unlessConfig allow the config, as for a pattern row. The engine
 *  imposes no reply habit; a brain turns each one on with its row. */
export const codeOn = (id: string, place: 'reply' | 'ask' = 'reply'): boolean =>
  S.rows.some(r => r.id === id && r.tiers?.[place] !== undefined && configAllows(r, S.config))

/** Whether a code check that is on may block: a row of its id sets the reply tier to block. */
const rowBlocks = (id: string): boolean => S.rows.some(r => r.id === id && r.tiers?.reply === 'block' && configAllows(r, S.config))

/** Every code check on one reply whose row is on (codeOn). */
export async function collectHits($: EngineInterface, base: Turn, dir: string | undefined): Promise<Hit[]> {
  return (await collectAll($, base, dir)).filter(h => codeOn(rowIdOf(h)))
}

async function collectAll($: EngineInterface, base: Turn, dir: string | undefined): Promise<Hit[]> {
  const turn: Turn = { ...base, receipted: await receiptedBlocks($, base.answer, dir).catch(() => new Set<string>()) }
  const hits = checkReply(turn.answer)
  const bare = findBareLines(turn.answer)
  if (bare) hits.push(bare)
  const count = findWordCount(turn.prompt, turn.answer, turn.tools)
  if (count) hits.push(count)
  hits.push(...checkTurn(turn))
  const deslop = findDeslopAsk(turn.answer).length > 0 ? await findDeslop(turn.answer, receiptFs($), dir).catch(() => undefined) : undefined
  if (deslop) hits.push(deslop)
  else {
    const draft = await findDraftReceipt(turn, receiptFs($), dir).catch(() => undefined)
    if (draft) hits.push(draft)
  }
  return hits
}

/** Every word check on one reply: the checks.json rows plus the code word checks. */
export async function collectVocab($: EngineInterface, answer: string, o: { prompt?: string; tools: readonly ToolRec[]; skipTickets: boolean }): Promise<VocabHit[]> {
  const deslop = deslopTurn(o.prompt, o.tools)
  const names = o.tools.map(r => r.tool)
  const out = rowHits(answer, o.prompt, names, new Set(deslop ? ['deslop-mechanics'] : [])).map(rowNote)
  if (!o.skipTickets && codeOn('bare-ticket-id')) {
    const t = findBareTicket(answer)
    if (t !== undefined)
      out.push(codeNote('bare-ticket-id', blocks('bare ticket id') && rowBlocks('bare-ticket-id') ? 'block' : 'warn', `"${t}" (bare ticket id; title first, id in parentheses)`))
  }
  if (codeOn('memory-name')) {
    const m = findMemoryName(answer, memoryRx.get(S.brainRoot))
    if (m) out.push(codeNote('memory-name', 'warn', `"${m}" (a memory file name; say what the rule does in plain words)`))
  }
  if (codeOn('vocab-unknown')) {
    const known = `${ownerText}\n${toolText}\n${termsText.get(S.brainRoot) ?? ''}`
    const u = findUnknown(answer, known, ownerText)
    if (u.length > 0) out.push(codeNote('vocab-unknown', 'warn', `${u.map(w => `"${w}"`).join(', ')} (a term in none of ${S.owner}'s messages, the terms file or the sources read; use ${S.owner}'s word or the source's)`))
  }
  if (codeOn('two-names')) {
    const n = await twoNames($, answer)
    if (n) out.push(codeNote('two-names', 'warn', `one thing called by two names: ${n}`))
  }
  return out
}

/** The answer a code hit gets: block only for BLOCK_TIER, and only while its row says block. */
const answerOf = (h: Hit): 'block' | 'warn' => (blocks(h.check) && rowBlocks(rowIdOf(h)) ? 'block' : 'warn')
const vocabBlocks = (v: VocabHit): boolean => v.answer === 'block' && blocks(tierIdOf(v.id, v.group))

async function logFires($: EngineInterface, hits: readonly Hit[], vocab: readonly VocabHit[]) {
  for (const h of hits) {
    const id = rowIdOf(h)
    await fire($, { mod: MOD, check: id, answer: answerOf(h), rule: ruleOf(id), detail: h.check })
  }
  for (const v of vocab) await fire($, { mod: MOD, check: v.id, answer: vocabBlocks(v) ? 'block' : 'warn', rule: ruleOf(v.id), detail: v.group || undefined })
}
const ruleOf = (id: string): string | undefined => {
  const r = rowOf(id)
  const c = S.config.checks
  const fromConfig = c && typeof c === 'object' && !Array.isArray(c) ? (c as Record<string, { rule?: unknown }>)[id]?.rule : undefined
  return typeof fromConfig === 'string' ? fromConfig : (r?.rule ?? undefined)
}

type Notes = { block: string[]; warn: string[] }
function split(hits: readonly Hit[], vocab: readonly VocabHit[]): Notes {
  const hb = hits.filter(h => answerOf(h) === 'block')
  const hw = hits.filter(h => answerOf(h) === 'warn')
  const vb = vocab.filter(vocabBlocks)
  const vw = vocab.filter(v => !vocabBlocks(v))
  return {
    block: [...(hb.length > 0 ? [noteText(hb)] : []), ...(vb.length > 0 ? [vocabNoteText(vb)] : [])],
    warn: [...(hw.length > 0 ? [noteText(hw)] : []), ...(vw.length > 0 ? [vocabNoteText(vw)] : [])],
  }
}

const turnOf = (answer: string): Turn => ({ prompt: lastPrompt, answer, tools, prevAsk, prevOptions, copiedBefore: copiedEarlier })

async function evaluate($: EngineInterface, answer: string, dir: string | undefined) {
  const all = await collectHits($, turnOf(answer), dir)
  const fresh = freshHits(all, previous)
  const vocab = await collectVocab($, answer, { prompt: lastPrompt, tools, skipTickets: all.some(h => h.check === 'open-ids') }).catch(() => [] as VocabHit[])
  return { all, fresh, vocab }
}

export const register: Register = on => {
  on('classic.UserPromptSubmit', async ($, e, next) => {
    const r = await next(e)
    const machine = isMachinePrompt(e.prompt ?? '')
    const own = isOwnerPrompt(e)
    if (e.agent_id === undefined && turnOpen) {
      queued = { prompt: own ? e.prompt : queued?.prompt }
    } else if (e.agent_id === undefined) {
      turnOpen = true
      if (TURN_SOURCES.has(e.source) && !machine) {
        noteCopies(tools)
        tools = []
        toolText = ''
      }
      stopCheck.ran = false
      stopBlocked = false
      lastPrompt = own ? e.prompt : undefined
    }
    if (own && typeof e.prompt === 'string') {
      ownerText = `${ownerText}\n${e.prompt}`.slice(-SEEN_CAP)
      lastAskCount = undefined
    }
    if (e.agent_id !== undefined) return r
    const log = owed && !logged
    answered = false
    logged = false
    owed = false
    const notes = [...pending, ...(log ? [noteLog()] : [])]
    pending = []
    if (notes.length === 0) return r
    return oneBlock({ ...r, additionalContext: [...(r.additionalContext ?? []), ...notes] })
  }).catch(($, e, next) => next(e))

  // Records every call, main loop and subagents, once it has run or been refused; runs the
  // question checks around AskUserQuestion.
  on('tool.call', async ($, e, next) => {
    const call = e as unknown as Record<string, unknown>
    const isAsk = String(call.tool) === 'AskUserQuestion'
    const isMain = e.agentId === undefined
    let shape: string[] = []
    if (isAsk) {
      try {
        const cfg = await ready($)
        if (cfg !== undefined) {
          const ws = shapeWarns(call, isMain, lastAskCount).filter(w => codeOn(w.id, 'ask'))
          for (const w of ws) await fire($, { mod: MOD, check: w.id, answer: 'warn', rule: ruleOf(w.id) })
          shape = ws.map(w => w.text)
        }
      } catch {
        shape = [WARN_FAILED]
      }
    }
    const r = await next(e)
    const said = typeof r.text === 'string' ? restartPhrases(r.text) : []
    if (tools.length < MAX_TOOLS)
      tools.push({
        tool: String(e.tool),
        input: inputOf(e),
        ok: r.deny === undefined && !r.isError,
        denied: r.deny !== undefined,
        ...(e.agentId !== undefined ? { agentId: String(e.agentId) } : {}),
        ...(said.length ? { said } : {}),
      })
    if (toolText.length < SEEN_CAP) toolText += `\n${JSON.stringify(inputOf(e)).slice(0, 20_000)}\n${typeof r.text === 'string' ? r.text.slice(0, 50_000) : ''}`
    if (r.deny !== undefined || r.isError) return r
    if (isMain && writesLog(call)) logged = true
    if (!isAsk) return r
    if (!isMain) return shape.length === 0 ? r : { ...r, context: [...(r.context ?? []), ...shape] }
    answered = true
    lastAskCount = questionsOf(call).length
    const asked = warnFor(call)
    const warn = asked !== undefined && codeOn(asked.id, 'ask') ? asked : undefined
    if (warn) await fire($, { mod: MOD, check: warn.id, answer: 'warn', rule: ruleOf(warn.id) })
    const warns = [...shape, ...(warn === undefined ? [] : [warn.text])]
    return warns.length === 0 ? r : { ...r, context: [...(r.context ?? []), ...warns] }
  }).catch(($, e, next) => next(e))

  on('classic.Stop', async ($, e, next) => {
    const r = await next(e)
    const ev = e as unknown as { agent_id?: unknown; last_assistant_message?: unknown }
    if (ev.agent_id !== undefined) return r
    if (answered && !logged && S.recommendationLog !== '' && codeOn('recommendation-log', 'ask')) {
      owed = true
      await fire($, { mod: MOD, check: 'recommendation-log', answer: 'warn', rule: ruleOf('recommendation-log') })
    }
    answered = false
    const answer = typeof ev.last_assistant_message === 'string' ? ev.last_assistant_message : ''
    if (answer.trim() === '') return r
    const cfg = await ready($)
    if (cfg === undefined) return r
    // The Stop after a block: the corrected reply is checked, never blocked; its notes ride on
    // the next prompt.
    if (stopCheck.ran) {
      if (!stopBlocked) return r
      stopBlocked = false
      const { fresh, vocab } = await evaluate($, answer, cfg.receiptsDir).catch(() => ({ fresh: [] as Hit[], vocab: [] as VocabHit[], all: [] }))
      const n = split(fresh, vocab)
      pending = [...pending, ...n.block, ...n.warn]
      await logFires($, fresh, vocab)
      return r
    }
    const { fresh, vocab } = await evaluate($, answer, cfg.receiptsDir)
    stopCheck.ran = true
    const n = split(fresh, vocab)
    await logFires($, fresh, vocab)
    if (n.block.length === 0) {
      if (n.warn.length === 0) return r
      pending = [...pending, ...n.warn]
      toast($, `reply-check: ${n.warn.length === 1 ? 'one note' : `${n.warn.length} notes`} for the next prompt`)
      return r
    }
    stopBlocked = true
    toast($, `reply-check: sent the reply back to fix ${n.block.length === 1 ? 'one note' : `${n.block.length} notes`} before ${S.owner} reads it`)
    const ours = stopBlockText(n.block)
    const theirs = (r as { block?: string }).block
    return { ...r, block: theirs ? `${theirs}\n\n${ours}` : ours }
  }).catch(($, e, next) => next(e))

  // The fallback when Stop did not run the check: the next prompt carries the notes.
  on('turn.complete', async ($, e, next) => {
    const r = await next(e)
    if (e.agentId !== undefined) return r
    const answer = e.answer
    const ran = stopCheck.ran
    const turn = turnOf(answer)
    noteCopies(tools)
    if (e.reason !== 'answer' || answer.trim() === '') {
      tools = []
      endTurn()
      return r
    }
    prevAsk = lastQuestion(answer)
    prevOptions = optionLines(answer)
    const cfg = await ready($)
    if (cfg === undefined) {
      tools = []
      lastPrompt = undefined
      endTurn()
      return r
    }
    const hits = await collectHits($, turn, cfg.receiptsDir).catch(() => [] as Hit[])
    const vocab = ran ? [] : await collectVocab($, answer, { prompt: turn.prompt, tools: turn.tools, skipTickets: hits.some(h => h.check === 'open-ids') }).catch(() => [] as VocabHit[])
    tools = []
    lastPrompt = undefined
    endTurn()
    const fresh = freshHits(hits, previous)
    previous = new Set(hits.map(key))
    if (ran) return r
    const n = split(fresh, vocab)
    const notes = [...n.block, ...n.warn]
    if (notes.length > 0) {
      await logFires($, fresh, vocab)
      pending = [...pending, ...notes]
      toast($, fresh.length > 0 ? toastText(fresh) : 'reply-check: word notes for the next prompt')
    }
    return r
  }).catch(($, e, next) => next(e))
}

export * from './reply'
export { noteText, toastText, rowIdOf, ROW_ID } from './notes'

// When the REPLY-CHECK and VOCAB-CHECK notes both ride on one prompt, they become one block with
// one "do not apologise" tail. Other entries keep their places.
const TAIL = /\s*(?:Do it right from the next reply)?[;,.]?\s*do not apologise or re-send the last reply over it\.\s*$/i
export const ONE_TAIL = 'Do it right from the next reply; do not apologise or re-send the last reply over it.'
const isCheckNote = (c: string) => c.startsWith('REPLY-CHECK:') || c.startsWith('VOCAB-CHECK:')

export function oneBlock<R extends { additionalContext?: readonly string[] }>(r: R): R {
  const ctx = r.additionalContext
  if (ctx === undefined) return r
  const notes = ctx.filter(isCheckNote)
  if (!notes.some(c => c.startsWith('REPLY-CHECK:')) || !notes.some(c => c.startsWith('VOCAB-CHECK:'))) return r
  const body = notes.map(c => {
    const cut = c.replace(TAIL, '').trimEnd()
    return /[.!?)]$/.test(cut) ? cut : `${cut}.`
  })
  const block = [...body, ONE_TAIL].join('\n')
  const at = ctx.findIndex(isCheckNote)
  const rest = ctx.filter(c => !isCheckNote(c))
  return { ...r, additionalContext: [...rest.slice(0, at), block, ...rest.slice(at)] }
}
