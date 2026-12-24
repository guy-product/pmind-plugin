import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { chain } from '../shared/combine'
import { homeOf } from '../shared/brain-config'
import { isOwnerPromptStrict } from '../shared/prompt'
import { receiptFor, sha256Hex } from '../shared/checks'
import { config, data, owner, owners, ruleNote } from '../data'
import {
  TEXT_FIELDS, type BeforeAfter, MAX_DECKS, MAX_DECK_CHARS, type Searches, beforeAfterPairs, changedLines, createVerdict, deckBlock, deckHits,
  deckText, fieldVerdict, ownerLinesVerdict, lineSet, msg, nextRemoved, noTicketBlock, normLine, readdVerdict, retitleVerdict, searchOf,
  targetDateVerdict, titleOf, unlistedChanges,
} from './ticket-checks'
import { prdPreToolUse, prdPreToolUseCatch } from './prd-check'
import { ticketName, ticketRx } from './tools'
import { askKey, isTicketYes, yesFor } from '../yes'

// The ticket guard: the ticket tool's write door (field asks in ticket-checks.ts fieldVerdict). Every tool name comes
// from config ticketTool.connectorPrefix, any connector whose server name ends with its word, any
// case.
//   saves that set a date, owner, status, priority, cycle or estimate -> ask (ticket-fields); after
//                      the owner's yes they still ask
//   a save that replaces a whole text (description, content) -> denied unless this session read
//                      that id live since its last save (ticket-read-first); a patch or a
//                      field-only update passes
//   the owner's yes (ticket-yes, yes.ts) -> on a save it covers, the guard's own asks ride along as
//                      notes: later saves this session when the "One yes covers" row says so, else
//                      the one save it was given for
//   the create, title, owner-lines, retitle, re-add and target-date checks (ticket-checks.ts) and the
//   PRD checks (prd-check.ts)
//   no-ticket and deck-sync -> notes for the next prompt, never a Stop block
// State: ~/.claude/state/gate/ticket-<name>-<session>.json, shared by the main thread and its
// subagents ($.session.id() is the session's in both). Any state failure on an update denies it.

export { askKey, isTicketYes }

type $ = Pick<EngineInterface, 'env' | 'fs' | 'session'>
type Verdict = { deny: string } | { ask: string } | undefined
type Checked = { deny: string } | { ask: string; warns?: string[] } | { warns: string[] } | undefined

export const readFirstReason = (id: string) =>
  msg(
    'ticket-read-first',
    `this save replaces the whole text of ${id}, and this session has not read ${id} since its last save to it, so it could overwrite what is in ${ticketName()} now${ruleNote('ticket-read-first')}. Send the change as a patch (old_string, new_string), which needs no read, or read ${id} live first (get_issue, get_project, get_document, get_milestone, or a list_* that returns it) and save again. No need to ask ${owner()}.`,
  )

// A save that replaces a whole text field. Only these can overwrite an edit made in the tool since
// the last read; a patch and plain fields cannot.
export const replacesText = (call: Record<string, unknown>) => TEXT_FIELDS.some(f => typeof call[f] === 'string')

const ID_KEYS = ['id', 'uuid', 'identifier', 'slugId', 'slug'] as const
const key = (s: string) => s.trim().toLowerCase()

// A tool response as the connector gives it: [{type:'text', text:'<json>'}], a JSON string, or the
// object itself. Undefined when it is not JSON.
function parseResponse(resp: unknown): unknown {
  if (typeof resp === 'string') {
    try {
      return JSON.parse(resp)
    } catch {
      return undefined
    }
  }
  if (Array.isArray(resp) && resp.every(b => b && typeof b === 'object' && (b as { type?: unknown }).type === 'text')) {
    return parseResponse(resp.map(b => String((b as { text?: unknown }).text ?? '')).join(''))
  }
  if (resp && typeof resp === 'object' && 'content' in resp) return parseResponse((resp as { content: unknown }).content)
  return resp
}

const aliasesOf = (o: unknown): string[] => {
  if (!o || typeof o !== 'object' || Array.isArray(o)) return []
  const r = o as Record<string, unknown>
  return ID_KEYS.map(k => r[k]).filter((v): v is string => typeof v === 'string' && v.trim() !== '').map(key)
}

// One alias group per entity the response returns: the top-level object, the items of a top-level
// array, or the items of arrays one level down ({ issues: [...] }). Nested references (an issue's
// project, team, parent) are not reads of those entities.
export function entityObjects(resp: unknown): Record<string, unknown>[] {
  const d = parseResponse(resp)
  const out: Record<string, unknown>[] = []
  const add = (o: unknown) => {
    if (aliasesOf(o).length) out.push(o as Record<string, unknown>)
  }
  if (Array.isArray(d)) d.forEach(add)
  else if (d && typeof d === 'object') {
    add(d)
    for (const v of Object.values(d as Record<string, unknown>)) if (Array.isArray(v)) v.forEach(add)
  }
  return out
}

export function entityGroups(resp: unknown): string[][] {
  return entityObjects(resp).map(o => [...new Set(aliasesOf(o))])
}

// The entity's long text as the read returned it (description or content).
export const liveTextOf = (o: Record<string, unknown>): string | undefined => TEXT_FIELDS.map(f => o[f]).find((v): v is string => typeof v === 'string')

export const MAX_GROUPS = 5000
export const MAX_PROMPTS = 200
export const MAX_LIVE = 400

type StateName = 'reads' | 'prompts' | 'live' | 'titles' | 'removed' | 'searches' | 'decks' | 'turn' | 'yes'

async function homeDir($: $): Promise<string> {
  const home = await homeOf($)
  if (!home) throw new Error('no HOME or USERPROFILE')
  return home
}

/** ~/.claude/state/gate/ticket-<name>-<session>.json (the yes file is send-door.ts's). */
export async function stateFile($: $, name: StateName): Promise<string> {
  const sid = await $.session.id()
  if (!/^[\w.-]+$/.test(sid)) throw new Error(`unusable session id ${JSON.stringify(sid)}`)
  return `${await homeDir($)}/.claude/state/gate/ticket-${name}-${sid}.json`
}

async function loadJson<T>($: $, file: string, fallback: T): Promise<T> {
  if (!(await $.fs.exists(file))) return fallback
  return JSON.parse(await $.fs.read(file)) as T
}

// Read-modify-write one at a time, so parallel reads and saves cannot drop each other's change.
let queue: Promise<unknown> = Promise.resolve()
const serial = <T>(work: () => Promise<T>): Promise<T> => {
  const run = queue.then(work, work)
  queue = run.catch(() => undefined)
  return run
}

const why = (err: unknown) => (err instanceof Error ? err.message : String(err))

async function loadReads($: $, file: string): Promise<string[][]> {
  if (!(await $.fs.exists(file))) return []
  const parsed = JSON.parse(await $.fs.read(file)) as { groups?: unknown }
  if (!Array.isArray(parsed?.groups)) throw new Error('state file has no groups list')
  return parsed.groups as string[][]
}
function saveReads($: $, file: string, groups: string[][]) {
  return $.fs.write(file, JSON.stringify({ groups: groups.slice(-MAX_GROUPS) }))
}

type Titles = { titles: Record<string, string> }
type Removed = { removed: Record<string, string[]> }
type Decks = { decks: Record<string, string> }
type Turn = { projects: string[]; slideEdit: boolean; deckBlocked: boolean; noTicketBlocked: boolean }
const NEW_TURN: Turn = { projects: [], slideEdit: false, deckBlocked: false, noTicketBlocked: false }
type Yes = { yes: boolean; asked: string[] }
const NO_YES: Yes = { yes: false, asked: [] }
export const MAX_ASKED = 200

async function loadState<T>($: $, name: StateName, fallback: T): Promise<T> {
  const f = await stateFile($, name)
  return serial(() => loadJson<T>($, f, fallback))
}
async function updateState<T>($: $, name: StateName, fallback: T, change: (v: T) => T): Promise<void> {
  const f = await stateFile($, name)
  await serial(async () => $.fs.write(f, JSON.stringify(change(await loadJson<T>($, f, fallback)))))
}
async function loadPrompts($: $): Promise<string[] | undefined> {
  try {
    return (await loadState<{ prompts: string[] }>($, 'prompts', { prompts: [] })).prompts
  } catch {
    return undefined
  }
}
/** The owner's prompts this session, newest last ([] when none or unreadable). */
export async function ownerPrompts($: $): Promise<string[]> {
  return (await loadPrompts($)) ?? []
}
/** The live text this session read for a ticket id (any alias), or undefined. */
export async function liveText($: $, id: string): Promise<string | undefined> {
  try {
    return (await loadState<{ texts: Record<string, string> }>($, 'live', { texts: {} })).texts[key(id)]
  } catch {
    return undefined
  }
}

export const SLIDES_READ = /^mcp__.*slides__read_(?:presentation|slide_page)$/i
export const SLIDES_EDIT = /^mcp__.*slides__update_presentation$/i

/** The owner typed it (shared/prompt.ts isOwnerPromptStrict: a hand-back is not, whatever its source). */
export const isOwnersPrompt = isOwnerPromptStrict

// ---------------------------------------------------------------------------------------------
// Drafted lines: the lines of every draft under draftsDir whose current text has a ship.py
// receipt (<receiptsDir>/<sha>.json, core/scripts/checks/SCHEMA.md). Read once per receipt and sha.

const receiptCache = new Map<string, string[]>()

/** config receiptsDir (unset: ship.py's ~/.claude/deslop-receipts), ~ expanded, relative to the brain root. */
export async function receiptsDir($: $): Promise<string> {
  const raw = typeof config().receiptsDir === 'string' && (config().receiptsDir as string).trim() ? (config().receiptsDir as string).trim() : '~/.claude/deslop-receipts'
  const r = raw.replace(/\\/g, '/')
  if (r === '~' || r.startsWith('~/')) return `${await homeDir($)}${r.slice(1)}`.replace(/\/+$/, '')
  if (/^(?:[A-Za-z]:)?\//.test(r)) return r.replace(/\/+$/, '')
  return `${data().brainRoot}/${r}`.replace(/\/+$/, '')
}
/** config draftsDir under the brain root. */
export const draftsRoot = (): string => {
  const d = typeof config().draftsDir === 'string' && (config().draftsDir as string).trim() ? (config().draftsDir as string).trim() : 'drafts'
  return `${data().brainRoot}/${d.replace(/^\/+|\/+$/g, '')}`
}
const draftsRel = (): string => draftsRoot().slice(data().brainRoot.length + 1)

async function draftedLines($: $): Promise<Set<string>> {
  const dir = await receiptsDir($)
  const out = new Set<string>()
  if (!(await $.fs.exists(dir))) return out
  for (const f of await $.fs.list(dir)) {
    if (f.kind !== 'file' || !/^[0-9a-f]{64}\.json$/.test(f.name)) continue
    let lines = receiptCache.get(f.name)
    if (!lines) {
      lines = []
      const r = await receiptFor($, dir, f.name.slice(0, 64))
      const rel = typeof r?.file === 'string' ? r.file.replace(/\\/g, '/').replace(/^\/+/, '') : ''
      if (rel && (rel.startsWith(`${draftsRel()}/`) || /(^|\/)drafts[^/]*\//.test(rel))) {
        const path = `${data().brainRoot}/${rel}`
        try {
          if (await $.fs.exists(path)) {
            const text = await $.fs.read(path)
            // A BEFORE block quotes the live text it changes: those lines are not Claude's.
            const quoted = new Set(beforeAfterPairs(text).flatMap(p => p.before.map(normLine)))
            if ((await sha256Hex(text)) === r!.sha) lines = [...lineSet(text)].filter(l => !quoted.has(l))
          }
        } catch {
          lines = []
        }
      }
      receiptCache.set(f.name, lines)
    }
    for (const l of lines) out.add(l)
  }
  return out
}

// BEFORE/AFTER pairs from every draft written today, local time. Throws on a read failure; the
// caller then asks.
async function todaysPairs($: EngineInterface): Promise<BeforeAfter[]> {
  const root = draftsRoot()
  if (!data().brainRoot || !(await $.fs.exists(root))) return []
  const start = new Date(await $.clock.now())
  start.setHours(0, 0, 0, 0)
  const out: BeforeAfter[] = []
  const walk = async (dir: string, depth: number): Promise<void> => {
    for (const f of await $.fs.list(dir)) {
      if (f.name.startsWith('.')) continue
      const p = `${dir}/${f.name}`
      if (f.kind === 'dir' && depth < 6) await walk(p, depth + 1)
      else if (f.kind === 'file' && /\.(?:md|txt)$/i.test(f.name) && (f.mtimeMs ?? 0) >= start.getTime() && (f.size ?? 0) <= 1_000_000) {
        const text = await $.fs.read(p)
        if (/\b(?:BEFORE)\b/.test(text)) out.push(...beforeAfterPairs(text))
      }
    }
  }
  await walk(root, 0)
  return out
}

// ---------------------------------------------------------------------------------------------
// The guard's own checks before the field check. A state failure asks, never passes silently.

async function ownChecks($: EngineInterface, call: Record<string, unknown>): Promise<Checked> {
  const tool = String(call.tool)
  if (!ticketRx().save.test(tool)) return undefined
  const date = targetDateVerdict(tool, call)
  if (date) return date
  const asks: string[] = []
  const warns: string[] = []
  if (ticketRx().create.test(tool) && !(typeof call.id === 'string' && call.id.trim() !== '')) {
    const v = createVerdict(tool, call, await loadPrompts($))
    if (v && 'deny' in v) return v
    if (v && 'warns' in v) warns.push(...(v.warns ?? []))
    if (v && 'ask' in v) asks.push(v.ask)
  }
  const id = typeof call.id === 'string' ? call.id.trim() : ''
  if (id && (TEXT_FIELDS.some(k => typeof call[k] === 'string') || Array.isArray(call.patch))) {
    try {
      const live = (await loadState<{ texts: Record<string, string> }>($, 'live', { texts: {} })).texts[key(id)]
      const changed = changedLines(call, live)
      if (changed.length) {
        const drafted = await draftedLines($)
        const theirs = changed.filter(l => !drafted.has(normLine(l)))
        // All or nothing: one unlisted line keeps the whole ask.
        const listed = theirs.length > 0 && unlistedChanges(theirs, call, await todaysPairs($)).length === 0
        const v = listed ? undefined : ownerLinesVerdict(id, changed, drafted)
        if (v && 'ask' in v) asks.push(v.ask)
      }
    } catch (err) {
      asks.push(msg('ticket-owner-lines', `the check for ${owners()} lines in ${id} could not run (${why(err)}). Approve only if this edit keeps their text byte for byte.`))
    }
  }
  if (id) {
    try {
      const k = key(id)
      const titles = (await loadState<Titles>($, 'titles', { titles: {} })).titles
      const rt = retitleVerdict(tool, call, titles[k], titles[k] === undefined ? [] : await loadPrompts($))
      if (rt && 'ask' in rt) asks.push(rt.ask)
      const removed = (await loadState<Removed>($, 'removed', { removed: {} })).removed[k]
      const ra = readdVerdict(id, call, removed)
      if (ra && 'ask' in ra) asks.push(ra.ask)
    } catch (err) {
      asks.push(msg('ticket-retitle', `the title and removed-line checks for ${id} could not run (${why(err)}). Approve only if this save keeps the title and adds back no removed line.`))
    }
  }
  if (asks.length) return warns.length ? { ask: asks.join('\n\n'), warns } : { ask: asks.join('\n\n') }
  return warns.length ? { warns } : undefined
}

// A project this turn's save touched, by its new name or the title read live.
async function noteProjectSave($: $, call: Record<string, unknown>): Promise<void> {
  if (!ticketRx().project.test(String(call.tool))) return
  let name = typeof call.name === 'string' ? call.name.trim() : ''
  if (!name && typeof call.id === 'string') name = (await loadState<Titles>($, 'titles', { titles: {} })).titles[key(call.id)] ?? ''
  if (name) await updateState<Turn>($, 'turn', NEW_TURN, t => ({ ...t, projects: [...new Set([...t.projects, name])] }))
}

// ---------------------------------------------------------------------------------------------
// The owner's yes (yes.ts holds it and its reach). On a save it covers, an ask is a note, bar the
// field asks (dates, owners, status): those go only on a retry of the save the owner approved.

// Calls the field check asked on.
// Per module load.
const fieldAsks = new Set<string>()

type PreOut = { ask?: string; deny?: string; additionalContext?: string[] } & Record<string, unknown>
type Pre = HookOf<'classic.PreToolUse'>

export async function oneYes($: EngineInterface, e: Parameters<Pre>[1], next: Parameters<Pre>[2], r: PreOut, nextCalled: boolean): Promise<PreOut> {
  const call = e as unknown as Record<string, unknown>
  if (!ticketRx().save.test(String(call.tool)) || nextCalled || !r || r.deny !== undefined || typeof r.ask !== 'string') return r
  const field = fieldAsks.delete(askKey(call))
  const yes = await yesFor($, call)
  if (!yes || (field && yes !== 'retry')) {
    await updateState<Yes>($, 'yes', NO_YES, v => ({ ...v, asked: [...v.asked, askKey(call)].slice(-MAX_ASKED) })).catch(() => undefined)
    return r
  }
  const below = (await next(e)) as PreOut
  if (below.deny !== undefined) return below
  const said = yes === 'session' ? `${ticketName()} work this session, and one yes covers later ${ticketName()} writes in it` : 'this write'
  const note = msg('ticket-yes', `${owner()} said yes to ${said}, so this check is a note, not an ask${ruleNote('ticket-yes')}. Keep to it:\n${r.ask}`)
  return { ...below, additionalContext: [...(below.additionalContext ?? []), ...(r.additionalContext ?? []), note] }
}

// ---------------------------------------------------------------------------------------------
// Hooks.

export async function ticketToolCall($: EngineInterface, e: Parameters<HookOf<'tool.call'>>[1], next: Parameters<HookOf<'tool.call'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  if (!ticketRx().save.test(String(call.tool))) return next(e)
  const raw = call.id
  if (typeof raw !== 'string' || raw.trim() === '') {
    const made = await next(e) // create
    if (made.deny === undefined && !made.isError) {
      await noteProjectSave($, call).catch(() => undefined)
    }
    return made
  }
  const id = key(raw)
  let file: string
  try {
    const f = await stateFile($, 'reads')
    // Only a full-text replace needs the read; a patch or field-only update passes.
    if (replacesText(call)) {
      const groups = await serial(() => loadReads($, f))
      if (!groups.some(g => g.includes(id))) return { deny: readFirstReason(raw.trim()) }
    }
    file = f
  } catch (err) {
    return { deny: msg('ticket-read-first', `the read-live-first check broke (${why(err)}), so this update is denied. Fix ~/.claude/state/gate/ or the gate mod.`) }
  }
  const r = await next(e)
  if (r.deny !== undefined || r.isError) return r // no save happened: the read still stands
  const done = new Set([id, ...entityGroups(r.result).flat()])
  await serial(async () => {
    const groups = await loadReads($, file)
    for (const g of groups) if (g.some(a => done.has(a))) g.forEach(a => done.add(a))
    await saveReads($, file, groups.filter(g => !g.some(a => done.has(a))))
  }).catch(() => undefined)
  // Claude's own save: drop the held live text, so the next read does not count Claude's edits as
  // lines removed in the tool.
  await updateState<{ texts: Record<string, string> }>($, 'live', { texts: {} }, v => {
    for (const a of done) delete v.texts[a]
    return v
  }).catch(() => undefined)
  await noteProjectSave($, call).catch(() => undefined)
  return r
}
export function ticketToolCallCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'tool.call'>>>[1], next: Parameters<CatchHandler<HookOf<'tool.call'>>>[2]) {
  return next.called ? next(e) : { deny: msg('ticket-read-first', `the read-live-first check broke (${why(next.error)}), so this update is denied.`) }
}

export async function ticketCheckPreToolUse($: EngineInterface, e: Parameters<Pre>[1], next: Parameters<Pre>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  const own0 = await ownChecks($, call)
  if (own0 && 'deny' in own0) return own0
  const warns = [...(own0?.warns ?? [])]
  const asks = own0 && 'ask' in own0 ? [own0.ask] : []
  const own: Verdict = asks.length ? { ask: asks.join('\n\n') } : undefined
  const done = async (v: Verdict): Promise<Awaited<ReturnType<typeof next>>> => {
    if (v && 'deny' in v) return v
    if (v) return warns.length ? { ...v, additionalContext: warns } : v
    if (!warns.length) return next(e)
    const below = await next(e)
    if (below.deny !== undefined) return below
    return { ...below, additionalContext: [...(below.additionalContext ?? []), ...warns] }
  }
  const field = fieldVerdict(tool, call)
  if (!field) return done(own)
  if ('ask' in field) fieldAsks.add(askKey(call))
  if (own && 'ask' in field) return done({ ask: `${own.ask}\n\n${field.ask}` })
  return done((own ?? field) as Verdict)
}
export function ticketCheckPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<Pre>>[1], next: Parameters<CatchHandler<Pre>>[2]) {
  if (next.called) return next(e)
  const tool = String((e as unknown as Record<string, unknown>).tool)
  if (!ticketRx().any.test(tool)) return next(e)
  return { deny: msg('ticket-fields', 'the ticket guard could not run, so this call is denied.') }
}

type Post = HookOf<'classic.PostToolUse'>
type Prompt = HookOf<'classic.UserPromptSubmit'>
type Stop = HookOf<'classic.Stop'>

// Live reads. Never blocks and adds no message: a read that fails to record only means the next
// update is denied, the closed side.
export async function ticketPostToolUse($: EngineInterface, e: Parameters<Post>[1], next: Parameters<Post>[2]) {
  const ev = e as unknown as { tool_name?: unknown; tool_input?: Record<string, unknown>; tool_response?: unknown }
  const tool = String(ev.tool_name)
  if (SLIDES_READ.test(tool) || SLIDES_EDIT.test(tool)) {
    const r = await next(e)
    try {
      if (SLIDES_EDIT.test(tool)) await updateState<Turn>($, 'turn', NEW_TURN, t => ({ ...t, slideEdit: true }))
      else {
        const deck = String(ev.tool_input?.presentationId ?? '').trim()
        const text = deckText(ev.tool_response)
        if (deck && text)
          await updateState<Decks>($, 'decks', { decks: {} }, v => {
            const prev = v.decks[deck] ?? ''
            delete v.decks[deck]
            v.decks[deck] = (prev.includes(text) ? prev : `${prev}\n${text}`).slice(-MAX_DECK_CHARS)
            return { decks: Object.fromEntries(Object.entries(v.decks).slice(-MAX_DECKS)) }
          })
      }
    } catch {
      // nothing recorded
    }
    return r
  }
  if (!ticketRx().read.test(tool)) return next(e)
  const r = await next(e)
  try {
    const found = searchOf(tool, ev.tool_input)
    if (Object.keys(found).length) await updateState<Searches>($, 'searches', { keywordAllTeams: false, projectListed: false }, v => ({ ...v, ...found }))
  } catch {
    // nothing recorded
  }
  try {
    const objs = entityObjects(ev.tool_response)
    const groups = objs.map(o => [...new Set(aliasesOf(o))])
    if (/__get_\w+$/i.test(tool)) {
      const asked = [ev.tool_input?.id, ev.tool_input?.query].filter((v): v is string => typeof v === 'string' && v.trim() !== '')
      if (asked.length) {
        // The id it was asked by is an alias of the entity it returned.
        if (groups.length === 1) groups[0] = [...new Set([...groups[0]!, ...asked.map(key)])]
        else groups.push([...new Set(asked.map(key))])
      }
    }
    if (!groups.length) return r
    const named = objs.flatMap((o, i) => {
      const t = titleOf(o)
      return t === undefined || !groups[i] ? [] : [[groups[i]!, t] as const]
    })
    if (named.length)
      await updateState<Titles>($, 'titles', { titles: {} }, v => {
        for (const [aliases, t] of named) for (const a of aliases) v.titles[a] = t
        return { titles: Object.fromEntries(Object.entries(v.titles).slice(-MAX_LIVE)) }
      })
    const f = await stateFile($, 'reads')
    await serial(async () => saveReads($, f, [...(await loadReads($, f)), ...groups]))
    const texts = objs.flatMap((o, i) => {
      const t = liveTextOf(o)
      return t === undefined || !groups[i] ? [] : [[groups[i]!, t] as const]
    })
    if (texts.length) {
      const lf = await stateFile($, 'live')
      const rf = await stateFile($, 'removed')
      await serial(async () => {
        const held = (await loadJson<{ texts: Record<string, string> }>($, lf, { texts: {} })).texts
        // Lines dropped in the tool since the earlier read, before the held text is replaced.
        const rem = (await loadJson<Removed>($, rf, { removed: {} })).removed
        for (const [aliases, t] of texts) {
          const prev = aliases.map(a => held[a]).find(v => v !== undefined)
          const before = [...new Set(aliases.flatMap(a => rem[a] ?? []))]
          const after = nextRemoved(prev, t, before)
          for (const a of aliases) {
            if (after.length) rem[a] = after
            else delete rem[a]
          }
        }
        await $.fs.write(rf, JSON.stringify({ removed: Object.fromEntries(Object.entries(rem).slice(-MAX_LIVE)) }))
        for (const [aliases, t] of texts)
          for (const a of aliases) {
            delete held[a] // re-insert, so the newest read is last and survives the cap
            held[a] = t
          }
        await $.fs.write(lf, JSON.stringify({ texts: Object.fromEntries(Object.entries(held).slice(-MAX_LIVE)) }))
      })
    }
  } catch {
    // nothing recorded
  }
  return r
}
export function ticketPostToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<Post>>[1], next: Parameters<CatchHandler<Post>>[2]) {
  return next(e)
}

// Notes for the next main-thread prompt: the Stop checks are notes, never blocks.
let pending: string[] = []

// The owner's prompts, for the create, retitle and send checks, and the Stop notes for the next prompt.
export async function ticketPromptSubmit($: EngineInterface, e: Parameters<Prompt>[1], next: Parameters<Prompt>[2]) {
  const ev = e as unknown as { prompt?: unknown; source?: unknown; agent_id?: unknown }
  if (isOwnersPrompt(ev)) {
    const f = await stateFile($, 'prompts')
    await serial(async () => {
      const held = (await loadJson<{ prompts: string[] }>($, f, { prompts: [] })).prompts
      await $.fs.write(f, JSON.stringify({ prompts: [...held, ev.prompt as string].slice(-MAX_PROMPTS) }))
    })
    await updateState<Turn>($, 'turn', NEW_TURN, () => NEW_TURN)
  }
  const r = await next(e)
  if (ev.agent_id !== undefined || pending.length === 0) return r
  const notes = pending
  pending = []
  return { ...r, additionalContext: [...(r.additionalContext ?? []), ...notes] }
}
export function ticketPromptSubmitCatch($: EngineInterface, e: Parameters<CatchHandler<Prompt>>[1], next: Parameters<CatchHandler<Prompt>>[2]) {
  return next(e)
}

// Stop, main thread: the no-ticket claim and the deck left behind, each noted once per turn.
export async function ticketStop($: EngineInterface, e: Parameters<Stop>[1], next: Parameters<Stop>[2]) {
  const ev = e as unknown as { agent_id?: unknown; last_assistant_message?: unknown }
  if (ev.agent_id !== undefined) return next(e)
  const turn = await loadState<Turn>($, 'turn', NEW_TURN)
  const last = typeof ev.last_assistant_message === 'string' ? ev.last_assistant_message : ''
  if (!turn.noTicketBlocked && last) {
    const s = await loadState<Searches>($, 'searches', { keywordAllTeams: false, projectListed: false })
    const note = noTicketBlock(last, s)
    if (note) {
      await updateState<Turn>($, 'turn', NEW_TURN, t => ({ ...t, noTicketBlocked: true }))
      pending = [...pending, note]
    }
  }
  if (!turn.deckBlocked && !turn.slideEdit && turn.projects.length) {
    const hits = deckHits(turn.projects, (await loadState<Decks>($, 'decks', { decks: {} })).decks)
    if (hits.length) {
      await updateState<Turn>($, 'turn', NEW_TURN, t => ({ ...t, deckBlocked: true }))
      pending = [...pending, deckBlock(hits)]
    }
  }
  return next(e)
}
export function ticketStopCatch($: EngineInterface, e: Parameters<CatchHandler<Stop>>[1], next: Parameters<CatchHandler<Stop>>[2]) {
  return next(e)
}

// The guard and the PRD checks on classic.PreToolUse, then the one-yes pass on their ask.
export async function ticketPreToolUse($: EngineInterface, e: Parameters<Pre>[1], next: Parameters<Pre>[2]) {
  let nextCalled = false
  let prdRan = false
  const tracked = new Proxy(next, { apply: (target, self, args) => ((nextCalled = true), Reflect.apply(target, self, args)) })
  const prd = { run: (x: typeof e, n: typeof next) => ((prdRan = true), prdPreToolUse($, x, n)), onError: (x: typeof e, n: typeof next) => prdPreToolUseCatch($, x, n as never) }
  let r = (await chain(e, tracked, [
    { run: (x, n) => ticketCheckPreToolUse($, x, n), onError: (x, n) => ticketCheckPreToolUseCatch($, x, n) },
    prd as never,
  ])) as PreOut
  // The guard's ask goes back without the call's next: the PRD checks run here, and join it.
  if (!prdRan && typeof r.ask === 'string') {
    const own = (await chain(e, (async () => ({})) as never, [prd as never])) as PreOut
    if (own.deny !== undefined) return own
    const context = [...(r.additionalContext ?? []), ...(own.additionalContext ?? [])]
    r = { ...r, ask: [r.ask, own.ask].filter(Boolean).join('\n\n'), ...(context.length ? { additionalContext: context } : {}) }
  }
  try {
    return await oneYes($, e, next, r, nextCalled)
  } catch {
    return r
  }
}
export function ticketPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<Pre>>[1], next: Parameters<CatchHandler<Pre>>[2]) {
  return ticketCheckPreToolUseCatch($, e, next)
}
