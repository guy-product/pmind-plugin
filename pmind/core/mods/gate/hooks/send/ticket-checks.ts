// The ticket guard's pure checks. ticket.ts feeds
// them session state: the owner's prompts, the live text read this session, the lines of drafts
// with a ship.py receipt. Every owner name, tool name and rule comes from config (data.ts,
// tools.ts); a quote the owner gave rides along from gate.quotes.<id>.
//   ticket-fields       a save that sets or clears a priority, a date, an owner, a status, a cycle or
//                       an estimate asks; a status update always asks
//   ticket-create       a create with no ticket, issue or project word from the owner asks
//   ticket-title        a create titled "Reply to", "Answer" or "Send ... the" warns
//   ticket-owner-lines    a save that changes or drops a live line no receipted draft holds asks
//   ticket-target-date  save_project with an empty or "null" targetDate is denied: the API cannot clear it
//   ticket-retitle      a new title with no rename word from the owner asks
//   ticket-readd        a save that adds back a line removed in the tool since an earlier read asks
//   no-ticket           a reply claiming "no ticket" with no search both ways: a note for the next prompt
//   deck-sync           a project saved this turn whose name is in a deck read this session, with no
//                       slide edit: a note for the next prompt
import { config, owner, owners, quoteNote, ruleNote } from '../data'
import { section } from '../shared/brain-config'
import { ticketName, ticketRx } from './tools'

export const TAG = 'ticket-guard'
export const msg = (id: string, text: string): string => `${TAG} [${id}]: ${text}`

export const CREATE_WORD = /\b(?:tickets?|issues?|projects?)\b/i
export const BAD_TITLE = /^\s*(?:Reply to|Answer|Send .* the)\b/i

// The id an update names: Linear's id, Jira's issueIdOrKey. A call with none creates.
const ID_KEYS = ['id', 'issueIdOrKey'] as const
const hasId = (call: Record<string, unknown>) => ID_KEYS.some(k => typeof call[k] === 'string' && (call[k] as string).trim() !== '')

// warns ride on additionalContext: the call runs and the model gets the fix text.
export type Verdict = { deny: string } | { ask: string; warns?: string[] } | { warns: string[] } | undefined

// --- Fields -----------------------------------------------------------------------------

const OWNER_KEYS = ['assignee', 'assigneeId', 'assignee_account_id', 'lead', 'leadId', 'owner', 'ownerId', 'leadTeam']
const OTHER_KEYS = ['state', 'stateId', 'status', 'statusId', 'stage', 'stageId', 'health', 'cycle', 'cycleId', 'estimate', 'sprint']
const DATE_KEY = /(Date|At)$|(^|_)date$|^duedate$/
// Jira's createJiraIssue and editJiraIssue carry the issue's fields one level down.
const NESTED = ['fields', 'additional_fields']

/** The call's own keys plus those under fields and additional_fields, one level down. */
function fieldBag(call: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = { ...call }
  for (const n of NESTED) {
    const v = call[n]
    if (v && typeof v === 'object' && !Array.isArray(v)) Object.assign(out, v)
  }
  return out
}

/** ticket-fields: what this save changes that the owner decides, or undefined. Config
 *  ticketTool.noDates and noAssignees turn the date and owner keys on; status, priority, cycle
 *  and estimate always count. A create with priority 0, null or "" sets none. */
export function fieldChanges(tool: string, call: Record<string, unknown>): string[] | undefined {
  const rx = ticketRx()
  if (rx.statusUpdate.test(tool)) return ['a status update posts a health status']
  if (rx.transition.test(tool)) return ['a transition moves the status']
  if (!rx.guarded.test(tool)) return undefined
  const t = section(config(), 'ticketTool')
  const bag = fieldBag(call)
  const has = (k: string) => Object.prototype.hasOwnProperty.call(bag, k)
  const out: string[] = []
  const p = bag.priority
  const update = ID_KEYS.some(k => Object.prototype.hasOwnProperty.call(call, k))
  if (update ? has('priority') : p !== undefined && p !== null && String(p) !== '0' && p !== '') out.push('priority')
  if (t.noAssignees !== false) for (const k of OWNER_KEYS) if (has(k)) out.push(k)
  for (const k of OTHER_KEYS) if (has(k)) out.push(k)
  if (t.noDates !== false) for (const k of Object.keys(bag)) if (DATE_KEY.test(k) && !['tool'].includes(k)) out.push(k)
  return out.length ? out : undefined
}

export function fieldVerdict(tool: string, call: Record<string, unknown>): Verdict {
  const what = fieldChanges(tool, call)
  if (!what) return undefined
  return {
    ask: msg(
      'ticket-fields',
      `no status, date, priority, assignee, cycle or estimate change in ${ticketName()} without ${owners()} explicit instruction (this call: ${what.join(', ')})${ruleNote('ticket-fields')}.${quoteNote('ticket-fields')}`,
    ),
  }
}

// --- Create gate ---------------------------------------------------------------------------

export function createVerdict(tool: string, call: Record<string, unknown>, prompts: readonly string[] | undefined): Verdict {
  if (!ticketRx().create.test(tool) || hasId(call)) return undefined
  const kind = ticketRx().issue.test(tool) ? 'issue' : 'project'
  const title = String((kind === 'issue' ? call.title ?? call.summary : call.name) ?? '')
  const warns = BAD_TITLE.test(title)
    ? [msg('ticket-title', `"${title}" titles the conversation, not the work. Name what gets built or decided${ruleNote('ticket-title')}.${quoteNote('ticket-title')}`)]
    : []
  if (prompts?.some(p => CREATE_WORD.test(p))) return warns.length ? { warns } : undefined
  return {
    ...(warns.length ? { warns } : {}),
    ask: msg(
      'ticket-create',
      `this creates a new ${ticketName()} ${kind}${title ? ` ("${title}")` : ''}, and none of ${owners()} messages this session says ticket, issue or project. ${owner()} decides what becomes ${ticketName()} work; never invent work under their name${ruleNote('ticket-create')}. Approve only if they asked for it.`,
    ),
  }
}

export function targetDateVerdict(tool: string, call: Record<string, unknown>): Verdict {
  if (!ticketRx().project.test(tool) || !('targetDate' in call)) return undefined
  const v = call.targetDate
  if (v === null || (typeof v === 'string' && (v.trim() === '' || v.trim().toLowerCase() === 'null')))
    return {
      deny: msg(
        'ticket-target-date',
        `save_project cannot clear a target date (an empty string does nothing, "null" returns 400). Ask ${owner()} to clear it in the ${ticketName()} UI, or set a real date they gave${ruleNote('ticket-target-date')}.`,
      ),
    }
  return undefined
}

// --- Owner lines -----------------------------------------------------------------------------

/** One line as a send would carry it: no list, quote, heading or checkbox marker, no markdown
 *  marks, straight quotes, one space. Case is kept. */
export function sentLine(s: string): string {
  return s
    .replace(/^\s*(?:(?:[-*+>]|•|#{1,6}|\d+[.)])\s+)*(?:\[[ xX]\]\s+)?/, '')
    .replace(/[*_`~>#|]+/g, ' ')
    .replace(/’/g, "'")
    .replace(/[“”]/g, '"')
    .replace(/\s+/g, ' ')
    .trim()
}

/** The same line with case folded, for the ticket guard's own line compares. */
export const normLine = (s: string): string => sentLine(s).toLowerCase()

const MARKUP_ONLY = /^(?:\+\+\+.*|-{3,}|\*{3,}|\[[ x]\])$/i

export function lineSet(text: string): Set<string> {
  const out = new Set<string>()
  for (const raw of text.split(/\r?\n/)) {
    const n = normLine(raw)
    if (n !== '' && !MARKUP_ONLY.test(n)) out.add(n)
  }
  return out
}

// Lines of `before` that are not in `after`, in order, original spelling.
export function droppedLines(before: string, after: string): string[] {
  const keep = lineSet(after)
  const seen = new Set<string>()
  const out: string[] = []
  for (const raw of before.split(/\r?\n/)) {
    const n = normLine(raw)
    if (n === '' || MARKUP_ONLY.test(n) || keep.has(n) || seen.has(n)) continue
    seen.add(n)
    out.push(raw.trim())
  }
  return out
}

export const TEXT_FIELDS = ['description', 'content'] as const

// Lines this save changes or drops: a full text against the live text read this session, and
// each patch op's old_string against its new_string. No live text skips the full-text diff.
export function changedLines(call: Record<string, unknown>, live: string | undefined): string[] {
  const out: string[] = []
  if (live !== undefined)
    for (const f of TEXT_FIELDS) {
      const v = call[f]
      if (typeof v === 'string') out.push(...droppedLines(live, v))
    }
  if (Array.isArray(call.patch))
    for (const op of call.patch) {
      const o = (op ?? {}) as Record<string, unknown>
      if (typeof o.old_string !== 'string') continue
      const next = typeof o.new_string === 'string' ? o.new_string : ''
      out.push(...droppedLines(o.old_string, next))
    }
  return [...new Set(out)]
}

export function ownerLinesVerdict(id: string, changed: string[], drafted: Set<string>): Verdict {
  const theirs = changed.filter(l => !drafted.has(normLine(l)))
  if (!theirs.length) return undefined
  const shown = theirs.slice(0, 5).map(l => `  ${l}`).join('\n')
  return {
    ask: msg(
      'ticket-owner-lines',
      `this save to ${id} changes or drops ${theirs.length} line(s) of the live text that are in no shipped draft, so Claude did not write them (${owners()} or a teammate's text stays byte for byte${ruleNote('ticket-owner-lines')}). Approve only if ${owner()} asked for this exact edit:\n${shown}${theirs.length > 5 ? `\n  ... and ${theirs.length - 5} more` : ''}`,
    ),
  }
}

// --- Rename, re-add, no-ticket, deck sync ----------------------------------------------------

export const RENAME_WORD = /\b(?:renam\w*|retitl\w*|titles?)\b/i

export const titleOf = (o: Record<string, unknown>): string | undefined => {
  const t = o.title ?? o.name
  return typeof t === 'string' && t.trim() !== '' ? t.trim() : undefined
}

// The new title a save sets: save_issue title, save_project name.
export function newTitle(tool: string, call: Record<string, unknown>): string | undefined {
  const field = ticketRx().issue.test(tool) ? 'title' : ticketRx().project.test(tool) ? 'name' : undefined
  if (!field) return undefined
  const v = call[field] ?? (field === 'title' ? fieldBag(call).summary : undefined)
  return typeof v === 'string' ? v.trim() : undefined
}

export function retitleVerdict(tool: string, call: Record<string, unknown>, stored: string | undefined, prompts: readonly string[] | undefined): Verdict {
  const id = typeof call.id === 'string' ? call.id.trim() : ''
  const next = newTitle(tool, call)
  if (!id || next === undefined || stored === undefined || next === stored.trim()) return undefined
  if (prompts?.some(p => RENAME_WORD.test(p))) return undefined
  return {
    ask: msg(
      'ticket-retitle',
      `this save renames ${id} from "${stored.trim()}" to "${next}", and none of ${owners()} messages this session says rename, retitle or title. Titles are theirs${ruleNote('ticket-retitle')}. Approve only if they asked for the new title.`,
    ),
  }
}

// Removed lines held per entity: on a new read, lines the previous read had and this one lacks
// join the set; lines this read has leave it.
export function nextRemoved(prevHeld: string | undefined, liveNow: string, removed: readonly string[]): string[] {
  const now = lineSet(liveNow)
  const out = removed.filter(l => !now.has(normLine(l)))
  if (prevHeld !== undefined) for (const l of droppedLines(prevHeld, liveNow)) if (!out.some(o => normLine(o) === normLine(l))) out.push(l)
  return out
}

// Lines a save writes: full text fields, and each patch op's new text.
export function addedText(call: Record<string, unknown>): string[] {
  const out: string[] = []
  for (const f of TEXT_FIELDS) if (typeof call[f] === 'string') out.push(call[f] as string)
  if (Array.isArray(call.patch))
    for (const op of call.patch) {
      const o = (op ?? {}) as Record<string, unknown>
      for (const k of ['new_string', 'text', 'content']) if (typeof o[k] === 'string') out.push(o[k] as string)
    }
  return out
}

export function readdVerdict(id: string, call: Record<string, unknown>, removed: readonly string[] | undefined): Verdict {
  if (!removed?.length) return undefined
  const written = new Set<string>()
  for (const t of addedText(call)) for (const l of lineSet(t)) written.add(l)
  const back = removed.filter(l => written.has(normLine(l)))
  if (!back.length) return undefined
  return {
    ask: msg(
      'ticket-readd',
      `this save to ${id} re-adds a line removed in ${ticketName()} since an earlier read. Someone took it out; take out means delete${ruleNote('ticket-readd')}. Approve only if ${owner()} asked to restore it:\n${back
        .slice(0, 5)
        .map(l => `  ${l}`)
        .join('\n')}`,
    ),
  }
}

// No-ticket claims. Hits: "no ticket", "there is no <ticket tool> issue", "doesn't have a ticket".
// The configured ticket tool name is read as the word tickettool before the patterns run.
// Near misses: "no issues found", "the ticket has no owner".
const NO_TICKET = [
  /\bno\s+(?:(?:existing|matching|open|such|separate|tickettool)\s+)*(?:tickets?|issue|tickettool\s+issues)\b/i,
  /\b(?:does\s*n[o']?t|do\s*n[o']?t|has\s*n[o']?t|have\s*n[o']?t|never)\s+(?:yet\s+)?(?:have|has|had|got)\s+(?:a|an|any)\s+(?:(?:existing|tickettool|open)\s+)*(?:tickets?|issues?)\b/i,
  /\b(?:is|are)\s*(?:n['o]?t|no)\s+(?:a|an|any)\s+(?:(?:existing|tickettool|open)\s+)*(?:tickets?|issue)\s+(?:for|on|about|yet)\b/i,
]
export const claimsNoTicket = (text: string): boolean => {
  const name = ticketName().toLowerCase()
  const t = name ? text.replace(new RegExp(`\\b${name}\\b`, 'gi'), 'tickettool') : text
  return NO_TICKET.some(r => r.test(t))
}

export type Searches = { keywordAllTeams: boolean; projectListed: boolean }
export function searchOf(tool: string, input: Record<string, unknown> | undefined): Partial<Searches> {
  if (!/__list_issues$/i.test(tool) || !ticketRx().read.test(tool) || !input) return {}
  const set = (k: string) => (typeof input[k] === 'string' ? (input[k] as string).trim() !== '' : input[k] !== undefined && input[k] !== null)
  const out: Partial<Searches> = {}
  if (set('query') && !set('team')) out.keywordAllTeams = true
  if (set('project')) out.projectListed = true
  return out
}

export const noTicketNote = (): string =>
  msg(
    'no-ticket',
    `the reply says there is no ticket, but this session has not searched ${ticketName()} both ways: search all teams by keyword and list the project's issues, then name where you looked (list_issues with a query and no team, and list_issues with the project)${ruleNote('no-ticket')}.`,
  )

export function noTicketBlock(last: string, s: Searches): string | undefined {
  if (!claimsNoTicket(last)) return undefined
  if (s.keywordAllTeams && s.projectListed) return undefined
  return noTicketNote()
}

// Deck text from a Slides read: every "content" string (text runs), else the raw response text.
export const MAX_DECKS = 10
export const MAX_DECK_CHARS = 200_000
export function deckText(resp: unknown): string {
  const parts: string[] = []
  const walk = (v: unknown, k?: string) => {
    if (typeof v === 'string') {
      if (k === 'content') parts.push(v)
      else if (k === 'text' && /^\s*[[{]/.test(v)) {
        try {
          walk(JSON.parse(v))
        } catch {
          parts.push(v)
        }
      } else if (k === 'text') parts.push(v)
    } else if (Array.isArray(v)) v.forEach(x => walk(x, k === 'content' ? undefined : k))
    else if (v && typeof v === 'object') for (const [kk, vv] of Object.entries(v)) walk(vv, kk)
  }
  if (typeof resp === 'string') {
    try {
      walk(JSON.parse(resp))
    } catch {
      parts.push(resp)
    }
  } else walk(resp)
  return parts.join('\n')
}

const squash = (s: string) => s.replace(/\s+/g, ' ').trim().toLowerCase()

// Project names saved this turn that appear in a held deck, with the deck id.
export function deckHits(projects: readonly string[], decks: Record<string, string>): { name: string; deck: string }[] {
  const out: { name: string; deck: string }[] = []
  for (const name of new Set(projects)) {
    const n = squash(name)
    if (n.length < 4) continue
    for (const [deck, text] of Object.entries(decks))
      if (squash(text).includes(n)) {
        out.push({ name, deck })
        break
      }
  }
  return out
}

export const deckBlock = (hits: { name: string; deck: string }[]) =>
  msg(
    'deck-sync',
    `this turn saved ${ticketName()} project ${hits.map(h => `"${h.name}"`).join(', ')}, which is in a deck read this session (${[...new Set(hits.map(h => h.deck))].join(', ')}), and no slide was edited that turn. Change the slide now, or say why it stays${ruleNote('deck-sync')}.`,
  )

// --- BEFORE/AFTER drafts -------------------------------------------------------------------
// A changed or dropped live line passes the owner-lines check when a brain draft (under draftsDir,
// written today) lists it under a BEFORE marker and the save writes the paired AFTER text. Every
// changed line must be listed, or the guard asks as before. Markers: a line "BEFORE",
// "BEFORE (WHAT)" or "BEFORE name" opens a block that runs to the next marker or heading;
// "BEFORE: text" or "BEFORE description: text" holds its one line. Each AFTER pairs with the
// open BEFORE of the same label, else the oldest open one.

export type BeforeAfter = { before: string[]; after: string[] }

// Verbatim, bar the bullet marker, spacing and curly quotes: case and punctuation count.
export const exactLine = (s: string) =>
  s
    .replace(/^\s*(?:[-*+]|\d+[.)])\s+/, '')
    .replace(/’/g, "'")
    .replace(/[“”]/g, '"')
    .replace(/\s+/g, ' ')
    .trim()

const MARKER = /^\s*(?:#{1,6}\s+)?(?:[-*+]\s+)?(?:\*\*)?(BEFORE|AFTER)(?:\s*\(([^)]{0,40})\)|\s+([A-Za-z][\w ]{0,30}?))?(?:\*\*)?\s*(?::\s*(.*?))?\s*$/
const HEADING = /^\s*#{1,6}\s/

export function beforeAfterPairs(text: string): BeforeAfter[] {
  const pairs: BeforeAfter[] = []
  const open: { label: string; lines: string[] }[] = []
  let into: string[] | undefined
  for (const raw of text.split(/\r?\n/)) {
    const m = MARKER.exec(raw)
    if (m) {
      const label = (m[2] ?? m[3] ?? '').trim().toLowerCase()
      const lines = m[4] ? [m[4]] : []
      into = m[4] ? undefined : lines
      if (m[1] === 'BEFORE') open.push({ label, lines })
      else {
        const i = Math.max(0, open.findIndex(b => b.label === label))
        const b = open.splice(i, 1)[0]
        if (b) pairs.push({ before: b.lines, after: lines })
      }
      continue
    }
    if (HEADING.test(raw)) into = undefined
    else if (into && raw.trim() !== '') into.push(raw)
  }
  return pairs.map(p => ({
    before: p.before.map(exactLine).filter(Boolean),
    after: p.after.map(exactLine).filter(l => l && !MARKUP_ONLY.test(l)),
  }))
}

// The changed lines no BEFORE/AFTER pair covers: a pair covers a line when its BEFORE has the
// line and the save writes every AFTER line (a line in both BEFORE and AFTER that the save does
// not drop is context it may leave alone).
export function unlistedChanges(changed: readonly string[], call: Record<string, unknown>, pairs: readonly BeforeAfter[]): string[] {
  const written = new Set(addedText(call).flatMap(t => t.split(/\r?\n/)).map(exactLine))
  const dropped = new Set(changed.map(exactLine))
  const kept = (p: BeforeAfter, l: string) => p.before.includes(l) && !dropped.has(l)
  const writes = (p: BeforeAfter) => p.after.length > 0 && p.after.every(l => written.has(l) || kept(p, l))
  return changed.filter(l => !pairs.some(p => p.before.includes(exactLine(l)) && writes(p)))
}
