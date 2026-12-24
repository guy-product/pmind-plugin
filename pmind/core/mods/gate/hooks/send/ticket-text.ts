// Ticket text warns that need no draft or receipt. Pure; every one warns, and the save goes on.
//   ticket-raw-url       a raw https:// URL outside a [name](url) link
//   ticket-remove-where  "remove" within about 40 characters of a page element (button, field, tab,
//                        filter, menu, ...) with no word on what replaces it
//   customer-need-maybe  a customer need that says "weak" or "maybe", or reads as a question
//   owner-label          "(<owner>):" labels Claude's text as the owner's
//   design-ticket        a design handoff (first line "Prototype: [") with banned sections, a home
//                        link, over 100 words, over 4 flows or code names
//   cleanup-remove       a Write or Edit of a cleanup plan file that marks a row REMOVE with no
//                        word on what replaces it
import { owner, owners, ruleNote } from '../data'
import { escapeRx as esc } from '../shared/checks'
import { ticketName } from './tools'

export const TAG = 'ticket-text'
const msg = (id: string, text: string) => `${TAG} [${id}]: ${text}`

// Prose fields per ticket save, by tool suffix.
export const PROSE_FIELDS: Record<string, readonly string[]> = {
  save_milestone: ['name', 'description'],
  save_initiative: ['name', 'summary', 'description'],
  save_release_note: ['title', 'content'],
  save_customer_need: ['body'],
  save_status_update: ['body'],
  save_document: ['title', 'content'],
  save_project: ['name', 'summary', 'description'],
  save_comment: ['body'],
  save_issue: ['title', 'description'],
}

export function proseFields(tool: string, call: Record<string, unknown>): [string, string][] {
  const m = /__(save_\w+)$/i.exec(tool)
  const fields = m ? PROSE_FIELDS[m[1]!.toLowerCase()] : undefined
  if (!fields) return []
  const out: [string, string][] = []
  for (const f of fields) {
    const v = call[f]
    if (typeof v === 'string' && v.trim() !== '') out.push([f, v])
  }
  if (Array.isArray(call.patch))
    call.patch.forEach((op, i) => {
      const o = (op ?? {}) as Record<string, unknown>
      const t = typeof o.new_string === 'string' ? o.new_string : typeof o.text === 'string' ? o.text : ''
      if (t.trim() !== '') out.push([`patch[${i}]`, t])
    })
  return out
}

// Code fences and code spans hold literal text; named links and <url> autolinks are fine.
const stripCode = (t: string) => t.replace(/(`{3,})[\s\S]*?\1/g, ' ').replace(/`[^`\n]*`/g, ' ')
const stripLinks = (t: string) => t.replace(/\[[^\]\n]*\]\([^)\s]*\)/g, ' ').replace(/<https?:\/\/[^>\s]+>/g, ' ')

export function rawUrls(text: string): string[] {
  return [...stripLinks(stripCode(text)).matchAll(/https?:\/\/[^\s)>\]]+/g)].map(m => m[0])
}

const ELEMENT = String.raw`\b(?:buttons?|fields?|tabs?|filters?|links?|menus?|sections?|columns?|tiles?|options?|toggles?)\b`
export const REMOVE_ELEMENT = new RegExp(String.raw`\bremov\w*\b[^\n]{0,40}?${ELEMENT}|${ELEMENT}[^\n]{0,40}?\bremov\w*\b`, 'i')
// Words that say what takes the removed element's place.
export const REPLACED = /\b(?:instead|replac\w*|in its place|moves? to|moved to)\b/i
export const MAYBE = /\b(?:weak|maybe)\b/i

/** "What (Robin):", "(Robin):": Claude's words labelled as the owner's. */
export const ownerLabel = (): RegExp | undefined => (owner() === 'the owner' ? undefined : new RegExp(String.raw`[^\n]{0,30}\(${esc(owner())}\)\s*:`, 'i'))

// A need whose text is a question: its last non-empty line ends with "?".
export function readsAsQuestion(text: string): boolean {
  const lines = text.split(/\r?\n/).map(l => l.trim()).filter(Boolean)
  return lines.length > 0 && lines[lines.length - 1]!.endsWith('?')
}

export function ticketTextWarns(tool: string, call: Record<string, unknown>): string[] {
  const fields = proseFields(tool, call)
  const warns: string[] = []
  const need = /__save_customer_need$/i.test(tool)
  if (need)
    for (const [f, t] of fields) {
      const m = MAYBE.exec(t)
      if (m) {
        warns.push(msg('customer-need-maybe', `this customer need's ${f} says "${m[0]}". Link a customer need only for a clear ask; maybes stay in the brain record, never in ${ticketName()}${ruleNote('customer-need-maybe')}.`))
        break
      }
    }
  const label = ownerLabel()
  if (label)
    for (const [f, t] of fields) {
      const m = label.exec(stripCode(t))
      if (m) {
        warns.push(msg('owner-label', `${f} labels text as ${owners()} ("${m[0].trim()}"). Never label your words as theirs; drop the label${ruleNote('owner-label')}.`))
        break
      }
    }
  if (need) {
    const q = fields.filter(([, t]) => readsAsQuestion(t)).map(([f]) => f)
    if (q.length)
      warns.push(
        msg(
          'customer-need-maybe',
          `this customer need's ${q.join(', ')} reads as a question. A how-it-works question from a customer who wants the capability is a real ask; a bare question with no want behind it is a maybe and stays in the brain. Raise it with ${owner()}; never delete it unasked${ruleNote('customer-need-maybe')}.`,
        ),
      )
  }
  if (/__save_issue$/i.test(tool) && typeof call.description === 'string') {
    const d = designTicketChecks(call.description)
    if (d.deny.length) warns.push(msg('design-ticket', `design ticket (first line "Prototype:"): ${d.deny.join('; ')}${ruleNote('design-ticket')}.`))
    warns.push(...d.warns.map(w => msg('design-ticket', `design ticket: ${w}${ruleNote('design-ticket')}.`)))
  }
  const urls = fields.flatMap(([f, t]) => rawUrls(t).map(u => `${f}: ${u}`))
  if (urls.length)
    warns.push(msg('ticket-raw-url', `raw URL in ${ticketName()} text (${urls.slice(0, 3).join('; ')}). Write a named link, [what it is](url), not a bare URL${ruleNote('ticket-raw-url')}.`))
  const gone = fields.filter(([, t]) => REMOVE_ELEMENT.test(stripCode(t)) && !REPLACED.test(stripCode(t))).map(([f]) => f)
  if (gone.length)
    warns.push(msg('ticket-remove-where', `${gone.join(', ')} removes a page element and never says what replaces it. Say where users do that job now, or write "nothing replaces it"${ruleNote('ticket-remove-where')}.`))
  return warns
}

// --- Design tickets ---------------------------------------------------------------------------
// The key is a save_issue description whose first line starts "Prototype: [".

export const DESIGN_KEY = /^prototype:\s*\[/i
export const isDesignTicket = (text: string) => DESIGN_KEY.test(text.split(/\r?\n/).find(l => l.trim() !== '')?.trim() ?? '')

// Sections a design handoff never has.
export const BANNED_SECTIONS = [
  'real data', 'not in scope', 'out of scope', 'scope', 'in scope', 'what the screen shows', 'screen contents', 'fixed', 'what design decides',
  'design decides', 'why', 'outcome', 'empty and edge',
]
export const MAX_WORDS = 100
export const MAX_FLOWS = 4

const headerOf = (line: string) =>
  line.trim().replace(/^#{1,6}\s+/, '').replace(/^(\*\*|__)(.*)\1$/, '$2').replace(/\s*:\s*$/, '').trim().toLowerCase()

const BULLET = /^\s*(?:[-*+]|\d+[.)])\s/

// The part Claude writes: everything above the Figma section the design team adds, with user tags
// and embeds taken out.
export function handoffBody(text: string): string {
  const lines = text.split(/\r?\n/)
  const at = lines.findIndex(l => /^#{1,6}\s.*figma/i.test(l.trim()))
  return (at < 0 ? lines : lines.slice(0, at))
    .join('\n')
    .replace(/<linear-embed[\s\S]*?<\/linear-embed>/g, ' ')
    .replace(/<user [^>]*\/>/g, ' ')
}

const noUrls = (t: string) => stripLinks(t).replace(/https?:\/\/\S+/g, ' ')
export const wordCount = (text: string) => noUrls(text).split(/\s+/).filter(w => /[a-z0-9]/i.test(w)).length

// The prototype's home page: no route and at most one path segment.
export function isHomeLink(url: string): boolean {
  let u: URL
  try {
    u = new URL(url)
  } catch {
    return false
  }
  const route = u.hash.replace(/^#\/?/, '')
  return route === '' && u.pathname.split('/').filter(Boolean).length <= 1
}

// Code names: code spans, SCREAMING_SNAKE, snake_case, camelCase, file names.
export const CODE_NAME = /`[^`\n]+`|\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b|\b[a-z]+(?:_[a-z0-9]+)+\b|\b[a-z]+[A-Z][A-Za-z0-9]*\b|\b[\w-]+\.(?:tsx?|jsx?|py|json|ya?ml)\b/

// `deny` holds the stricter handoff rules; they warn too, in one line ahead of the softer `warns`.
export function designTicketChecks(text: string): { deny: string[]; warns: string[] } {
  const deny: string[] = []
  const warns: string[] = []
  if (!isDesignTicket(text)) return { deny, warns }
  const lines = handoffBody(text).split(/\r?\n/)
  const first = lines.find(l => l.trim() !== '') ?? ''
  const url = /\]\(<?(https?:\/\/[^)>\s]+)/.exec(first)?.[1] ?? /https?:\/\/[^\s\])>]+/.exec(first)?.[0]
  if (url && isHomeLink(url)) deny.push(`the prototype link ${url} opens the prototype's home page; link straight to the page it changes`)
  for (const l of lines) {
    if (!BULLET.test(l) && BANNED_SECTIONS.includes(headerOf(l))) deny.push(`a "${l.trim()}" section; a handoff is the prototype link, the flows and the guidelines ${owner()} names`)
    if (/\bdesign system\b/i.test(l)) deny.push(`"${l.trim()}" tells design what it already knows; cut it`)
  }
  const words = wordCount(lines.join('\n'))
  if (words > MAX_WORDS) warns.push(`${words} words; a design ticket is under ${MAX_WORDS}, one line per flow`)
  const fi = lines.findIndex(l => headerOf(l) === 'flows')
  if (fi >= 0) {
    let flows = 0
    for (const l of lines.slice(fi + 1)) {
      if (/^[-*+]\s/.test(l)) flows++
      else if (/^\S/.test(l)) break // next section; nested bullets are indented
    }
    if (flows > MAX_FLOWS) warns.push(`${flows} flows; at most ${MAX_FLOWS}, the customer scenarios that matter`)
  }
  const code = [...new Set(lines.map(l => CODE_NAME.exec(noUrls(l))?.[0]).filter((m): m is string => !!m))]
  if (code.length) warns.push(`code names (${code.slice(0, 3).join(', ')}); say what the customer sees`)
  return { deny, warns }
}

// --- Cleanup plan files ------------------------------------------------------------------------

export const CLEANUP_PATH = /cleanup[^\\/]*(?:[\\/].*)?\.md$/i
export const REMOVE_CELL = /\|\s*remove\s*\|/i

// Text a Write, Edit or MultiEdit adds.
export function addedText(call: Record<string, unknown>): string {
  const parts: string[] = []
  for (const k of ['content', 'new_string']) if (typeof call[k] === 'string') parts.push(call[k] as string)
  if (Array.isArray(call.edits))
    for (const e of call.edits) {
      const n = (e ?? {}) as Record<string, unknown>
      if (typeof n.new_string === 'string') parts.push(n.new_string)
    }
  return parts.join('\n')
}

export function cleanupWarns(tool: string, call: Record<string, unknown>): string[] {
  if (!/^(?:Write|Edit|MultiEdit)$/.test(tool)) return []
  const fp = typeof call.file_path === 'string' ? call.file_path : ''
  if (!CLEANUP_PATH.test(fp)) return []
  const rows = stripCode(addedText(call))
    .split(/\r?\n/)
    .filter(l => (REMOVE_CELL.test(l) || REMOVE_ELEMENT.test(l)) && !REPLACED.test(l))
  if (!rows.length) return []
  return [
    msg(
      'cleanup-remove',
      `this cleanup plan edit marks ${rows.length === 1 ? 'a row' : `${rows.length} rows`} REMOVE with no word on what replaces it. Each removed item says where users do that job now, or "nothing replaces it"${ruleNote('cleanup-remove')}.`,
    ),
  ]
}
