import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import type {} from '../types'
import { config } from './data'
import { locks } from './rule-locks/locks'
import { homeOf, isReadTool, section, strings } from './shared/brain-config'
import { isOwnerPromptStrict } from './shared/prompt'
import { gateOf, gatePrefixes, isTicketTool, namesConnector, prefixOf, saysGo, serverWord, spokenNames } from './send/tools'

// How far the owner's yes to a write reaches: config writeGates.yesCovers.session, which
// make_config.py reads from the "One yes covers" row in COMPANY.md § Write gates.
//   []              (default, or no key) a yes covers the write it was given for
//   ["*"]           a yes covers later writes to the same tool in this session
//   ["ticketTool"]  only the ticket tool's yes covers the session; a connector prefix names another
//                   tool the same way. Every tool not listed asks for each write.
// In every mode:
//   retry           a write the owner approved that then failed runs again without a second ask, as
//                   long as it is the same call; once it runs, the yes is used up
//   owner's prompt  one that names the tool with a go word is a yes: for the session where the row
//                   says so, else for the next write to that tool, until the owner's next prompt. A
//                   chat send takes its yes only from its own dialog
//   deletes         ask every time
// One place holds this for the ticket tool, Google Sheets (its lock row) and every other
// writeGates.ask connector.

type $ = Pick<EngineInterface, 'env' | 'fs' | 'session'>
type $S = $ & Pick<EngineInterface, 'state'>
type ToolCall = HookOf<'tool.call'>
type Prompt = HookOf<'classic.UserPromptSubmit'>
type Failure = HookOf<'classic.PostToolUseFailure'>

const yesKey = { plugin: 'gate', key: 'yes' } as const
const askedKey = { plugin: 'gate', key: 'asked' } as const
export const MAX_ASKED = 200
const MAX_HELD = 100

// Engine fields, not the tool's input.
const RESERVED = new Set(['tool', 'tool_use_id', 'agentId', 'requestMeta', 'consent'])

/** The same call seen at PreToolUse (where an ask is made), at tool.call (where it ran) and at a
 *  permission dialog: the tool and its input with keys sorted, engine fields left out. */
export const askKey = (call: Record<string, unknown>): string => {
  const input: Record<string, unknown> = {}
  for (const k of Object.keys(call).sort()) if (!RESERVED.has(k)) input[k] = call[k]
  return `${String(call.tool)} ${JSON.stringify(input)}`
}

/** The call a permission dialog or a failed run is for, in the shape PreToolUse saw it. */
export function callOf(e: { tool_name?: unknown; tool_input?: unknown }): Record<string, unknown> {
  const input = e.tool_input && typeof e.tool_input === 'object' && !Array.isArray(e.tool_input) ? (e.tool_input as Record<string, unknown>) : {}
  return { ...input, tool: String(e.tool_name ?? '') }
}

// ---------------------------------------------------------------------------------------------
// Which yes a write needs.

export const TICKET = 'ticket'
export const SHEETS = 'sheets'
export const SHEETS_WRITE = /^mcp__.+Google_Sheets__(?!(get|list|search|read|batch_get)_)\w+$/
export const isSheetsYes = (prompt: string): boolean => /\b(?:g?sheets?|spreadsheets?)\b/i.test(prompt) && saysGo(prompt)
export const isTicketYes = (prompt: string): boolean => namesConnector(prompt, spokenNames(prefixOf('ticketTool'), 'jira')) && saysGo(prompt)
export const isDelete = (tool: string): boolean => /delete|trash/i.test(tool)

const familyOfPrefix = (p: string): string => (serverWord(p) === 'sheets' ? SHEETS : p)

/** The writeGates.ask prefix this write needs a yes for (the ticket tool has its own), or undefined. */
export function needsYes(tool: string): string | undefined {
  const p = gateOf(tool, 'ask')
  if (!p || isReadTool(tool, p)) return undefined
  if (isTicketTool(tool)) return undefined
  // A lock row that asks on this tool makes the ask (sheets-write: rule-locks/register.ts).
  if (locks().some(l => l.action === 'ask' && !l.when && l.tool?.test(tool))) return undefined
  return p
}

/** What a yes to this write is kept under: the ticket tool, Sheets, or its writeGates.ask prefix. */
export function yesFamily(tool: string): string | undefined {
  if (!tool.startsWith('mcp__')) return undefined
  if (isTicketTool(tool)) return isReadTool(tool) ? undefined : TICKET
  if (SHEETS_WRITE.test(tool) && locks().some(l => l.id === 'sheets-write')) return SHEETS
  const p = needsYes(tool)
  return p && familyOfPrefix(p)
}

/** True when the owner's row lets one yes to this tool cover the session. */
export function coversSession(family: string): boolean {
  const v = section(section(config(), 'writeGates'), 'yesCovers').session
  const ticket = prefixOf('ticketTool').toLowerCase()
  return strings(v).some(s => {
    if (s === '*') return true
    if (family === TICKET) return s === 'ticketTool' || (ticket !== '' && s.toLowerCase() === ticket)
    return familyOfPrefix(s).toLowerCase() === family.toLowerCase()
  })
}

/** What the ask tells the owner about how far their yes reaches. */
export const reachText = (family: string, name: string): string =>
  coversSession(family)
    ? `One yes covers later ${name} writes this session.`
    : `One yes covers this write only: the next ${name} write asks again.`

// ---------------------------------------------------------------------------------------------
// The yeses held. The ticket tool's session yes is a file, ~/.claude/state/gate/ticket-yes-<session>.json
// { yes, asked }, which send/ticket.ts writes too; `asked` holds the ticket calls the decider kept
// for the owner. The rest is plugin state (types/index.d.ts Yes).

type TicketFile = { yes: boolean; asked: string[] }

async function yesFile($: $): Promise<string> {
  const home = await homeOf($)
  if (!home) throw new Error('no HOME or USERPROFILE')
  const id = await $.session.id()
  if (!/^[\w.-]+$/.test(id)) throw new Error(`unusable session id ${JSON.stringify(id)}`)
  return `${home}/.claude/state/gate/ticket-yes-${id}.json`
}
async function loadTicket($: $): Promise<TicketFile> {
  const f = await yesFile($)
  if (!(await $.fs.exists(f))) return { yes: false, asked: [] }
  const v = JSON.parse(await $.fs.read(f)) as Partial<TicketFile>
  return { yes: v.yes === true, asked: Array.isArray(v.asked) ? v.asked : [] }
}

/** The decider kept a ticket-tool call for the owner: record it as asked. */
export async function noteTicketKept($: $, call: Record<string, unknown>): Promise<void> {
  if (!isTicketTool(String(call.tool))) return
  const v = await loadTicket($)
  if (v.yes && coversSession(TICKET)) return
  await $.fs.write(await yesFile($), JSON.stringify({ ...v, asked: [...v.asked, askKey(call)].slice(-MAX_ASKED) }))
}

type Held = { session: string[]; next: string[]; claimed: { family: string; key: string }[]; approved: string[] }
const NONE: Held = { session: [], next: [], claimed: [], approved: [] }

async function held($: Pick<EngineInterface, 'state'>): Promise<Held> {
  return { ...NONE, ...((await $.state.get(yesKey)).value ?? {}) }
}

// Which call took each family's prompt yes. Two calls running at once each read the state as it was
// when they started, so this check in memory is what keeps them from sharing one yes.
const taken = new Map<string, string>()

// Read-modify-write one at a time.
let queue: Promise<unknown> = Promise.resolve()
function change<T>($: Pick<EngineInterface, 'state'>, work: (v: Held) => { v: Held; out: T }): Promise<T> {
  const step = async () => {
    const was = await held($)
    const { v, out } = work(was)
    if (v !== was) await $.state.set(yesKey, v)
    return out
  }
  const run = queue.then(step, step)
  queue = run.catch(() => undefined)
  return run
}

/** The session yes for this tool, where the owner's row lets one yes cover the session. */
export async function sessionYes($: $S, family: string): Promise<boolean> {
  if (!coversSession(family)) return false
  try {
    return family === TICKET ? (await loadTicket($)).yes : (await held($)).session.includes(family)
  } catch {
    return false
  }
}

/** This exact call was approved by the owner and has not run yet: a retry. */
export async function isRetry($: Pick<EngineInterface, 'state'>, call: Record<string, unknown>): Promise<boolean> {
  return !isDelete(String(call.tool)) && (await held($).catch(() => NONE)).approved.includes(askKey(call))
}

export type Yes = 'session' | 'retry' | 'prompt'
/** The owner's yes this write rides on, or undefined: ask. A yes given in a prompt is held for this
 *  call from here on; releaseYes gives it back when a check then denies the call. */
export async function yesFor($: $S, call: Record<string, unknown>): Promise<Yes | undefined> {
  const tool = String(call.tool)
  const family = yesFamily(tool)
  if (!family || isDelete(tool)) return undefined
  if (await isRetry($, call)) return 'retry'
  if (await sessionYes($, family)) return 'session'
  const key = askKey(call)
  return change<Yes | undefined>($, v => {
    if (v.claimed.some(c => c.key === key)) return { v, out: 'prompt' }
    if (!v.next.includes(family) || (taken.get(family) ?? key) !== key) return { v, out: undefined }
    taken.set(family, key)
    return { v: { ...v, next: v.next.filter(f => f !== family), claimed: [...v.claimed, { family, key }].slice(-MAX_HELD) }, out: 'prompt' }
  }).catch(() => undefined)
}

/** A check denied this call: a prompt's yes held for it goes back to the next write. */
export async function releaseYes($: Pick<EngineInterface, 'state'>, call: Record<string, unknown>): Promise<void> {
  if (!yesFamily(String(call.tool))) return
  const key = askKey(call)
  await change($, v => {
    const c = v.claimed.find(x => x.key === key)
    if (c && taken.get(c.family) === key) taken.delete(c.family)
    return c ? { v: { ...v, next: [...new Set([...v.next, c.family])], claimed: v.claimed.filter(x => x !== c) }, out: undefined } : { v, out: undefined }
  })
}

/** The owner approved this call: a session yes where the row says so, and its own retry in any mode. */
export async function approveYes($: $S, call: Record<string, unknown>): Promise<void> {
  const tool = String(call.tool)
  const family = yesFamily(tool)
  if (!family || isDelete(tool)) return
  await grantSession($, family)
  const key = askKey(call)
  await change($, v => (v.approved.includes(key) ? { v, out: undefined } : { v: { ...v, approved: [...v.approved, key].slice(-MAX_HELD) }, out: undefined }))
}

async function grantSession($: $S, family: string): Promise<void> {
  if (!coversSession(family)) return
  if (family === TICKET) await $.fs.write(await yesFile($), JSON.stringify({ yes: true, asked: [] }))
  else await change($, v => (v.session.includes(family) ? { v, out: undefined } : { v: { ...v, session: [...v.session, family] }, out: undefined }))
}

async function wasAsked($: $S, call: Record<string, unknown>): Promise<boolean> {
  const key = askKey(call)
  if (((await $.state.get(askedKey)).value ?? []).includes(key)) return true
  return isTicketTool(String(call.tool)) && (await loadTicket($)).asked.includes(key)
}

// ---------------------------------------------------------------------------------------------
// Hooks, called from hooks/register.ts.

// A write the owner was asked about ran: they said yes. That yes is used up, or covers the session.
export async function yesToolCall($: EngineInterface, e: Parameters<ToolCall>[1], next: Parameters<ToolCall>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  const family = yesFamily(tool)
  if (!family) return next(e)
  const r = await next(e)
  if (r.deny !== undefined || r.isError) return r
  try {
    if (!isDelete(tool) && (await wasAsked($, call))) await grantSession($, family)
    const key = askKey(call)
    await change($, v =>
      v.approved.includes(key) || v.claimed.some(c => c.key === key)
        ? { v: { ...v, approved: v.approved.filter(k => k !== key), claimed: v.claimed.filter(c => c.key !== key) }, out: undefined }
        : { v, out: undefined },
    )
  } catch {
    // nothing recorded: the next write asks
  }
  return r
}
export function yesToolCallCatch($: EngineInterface, e: Parameters<CatchHandler<ToolCall>>[1], next: Parameters<CatchHandler<ToolCall>>[2]) {
  return next(e)
}

// The engine raises this only for a call that was let through and then failed; a refused one never
// ran. So a failed write the owner was asked about was approved, and its retry needs no second yes.
// One the owner stopped (is_interrupt) is no yes.
export async function yesPostFailure($: EngineInterface, e: Parameters<Failure>[1], next: Parameters<Failure>[2]) {
  const r = await next(e)
  const ev = e as unknown as { tool_name?: unknown; tool_input?: unknown; is_interrupt?: unknown }
  const call = callOf(ev)
  if (ev.is_interrupt === true || !yesFamily(String(call.tool))) return r
  try {
    if (await wasAsked($, call)) await approveYes($, call)
  } catch {
    // nothing recorded: the retry asks
  }
  return r
}

export async function yesPromptSubmit($: EngineInterface, e: Parameters<Prompt>[1], next: Parameters<Prompt>[2]) {
  const ev = e as unknown as { prompt?: unknown; source?: unknown; agent_id?: unknown }
  if (isOwnerPromptStrict(ev)) {
    const p = String(ev.prompt)
    const named = new Set<string>()
    if (isTicketYes(p)) named.add(TICKET)
    if (isSheetsYes(p)) named.add(SHEETS)
    if (saysGo(p))
      for (const prefix of gatePrefixes('ask')) {
        if (serverWord(prefix) === serverWord(prefixOf('chat'))) continue
        // On the ticket tool's own connector only its docs half (Confluence) has a yes here.
        const names = spokenNames(prefix, 'confluence')
        const own = prefix.toLowerCase() === prefixOf('ticketTool').toLowerCase() ? names.filter(n => n === 'confluence') : names
        if (namesConnector(p, own)) named.add(familyOfPrefix(prefix))
      }
    taken.clear()
    for (const f of named) await grantSession($, f).catch(() => undefined)
    const once = [...named].filter(f => !coversSession(f))
    await change($, v => (once.length || v.next.length || v.claimed.length ? { v: { ...v, next: once, claimed: [] }, out: undefined } : { v, out: undefined })).catch(() => undefined)
  }
  return next(e)
}
export function yesPromptSubmitCatch($: EngineInterface, e: Parameters<CatchHandler<Prompt>>[1], next: Parameters<CatchHandler<Prompt>>[2]) {
  return next(e)
}
