// The word checks on a reply. The patterns are checks.json rows (em dash, spaced hyphen, words
// ruled out, bullet ceiling, joined bullets, the reply rules, the turn-habit pattern notes):
// runChecks in ./shared/checks reads them, the same
// way ship.py does. What stays code here: the bare ticket id (a title given once lets the id
// stand), memory file names, two names for one thing (a brain script, from its row) and the
// vocab-unknown warn.
import type { EngineInterface } from 'claude-code'
import { type CheckHit, checksFor, runChecks } from './shared/checks'
import { prNumberRx, ticketIdRx, ticketIdSource } from './shared/tickets'
import { runPython } from './shared/python'
import { S, params, paramList, ruleFor } from './settings'
import { strings } from './shared/brain-config'

// Code blocks and inline code are code, which the word rules exempt.
export function stripCode(text: string): string {
  return text.replace(/^[ \t]*(`{3,}|~{3,})(?![`~])[^\n]*\n[\s\S]*?(^[ \t]*\1[`~]*[ \t]*$|(?![\s\S]))/gm, ' ').replace(/`[^`\n]*`/g, ' ')
}

// Quoted text and blockquotes, blanked in place so line numbers hold.
export function stripQuotes(text: string): string {
  return text
    .replace(/^[ \t]*>.*$/gm, '')
    .replace(/"[^"\n]*"|“[^”\n]*”/g, ' ')
    .replace(/(^|[\s(])'[^'\n]+'(?=[\s.,;:!?)]|$)/gm, '$1 ')
}

// The "Parked on permission" block a permission-block rule asks for, and the places the word "parked" is a
// status or a block of parked steps, blank the word so a "parked" word row does not fire on them
// Other words on the line stay.
const PARK_WORD = /(?<![\w/.`\[#-])park(?:ed|ing)(?![\w/`\]-]|\.\w)/gi
const PERMISSION_WORD = /\b(?:permission|denied|denials?|blocked|auto mode|prompts?|approv\w*)\b/i
const PARKED_BLOCK_HEAD = /\bparked\s+(?:steps?|commands?|jobs?|calls?)\b/i
const STATUS_PARKED =
  /^[\s>*_#-]*(?:\d+[.)]\s*)?(?:\*\*|\[)?parked\b|\b(?:closed|done|open|resolved)\s+or\s+parked\b|\bparked\s+or\s+(?:closed|done|open|resolved)\b|\(parked\)|\bstatus:?\s*parked\b|\bmarked\s+(?:as\s+)?parked\b/i
const WAITING_LIST =
  /\bwaiting(?:[- ]on[- ](?:me|you)|[- ]list)\b|\byour list\b|\bopen items?\b|\bon hold\b|\bwhat'?s open\b|\bparked\s+(?:items?|calls?|threads?|asks?|picks?|list)\b|\bpark(?:ed|ing)\s+(?:on\s+|since\s+)?(?:\d{4}-)?\d{1,2}-\d{1,2}\b|\[[^\]\n]{4,}\]/i
const SAVE_POINT_WORD = /\bsave point\b|\bsave (?:it |this |everything )?for (?:later|now)\b|\b\/save\b/i
const BLOCK_END = /^\s*(?:$|#|\*\*[^*]+\*\*\s*$)/

export const stripParkedTitle = (text: string): string => {
  let inBlock = false
  return text
    .replace(/^.*\bparked on permission\b.*$/gim, '')
    .split('\n')
    .map(line => {
      const parked = /\bpark(?:ed|ing)\b/i.test(line)
      const opens = parked && (PERMISSION_WORD.test(line) || PARKED_BLOCK_HEAD.test(line) || SAVE_POINT_WORD.test(line))
      if (opens || (!parked && SAVE_POINT_WORD.test(line))) inBlock = true
      else if (inBlock && BLOCK_END.test(line)) inBlock = false
      if (!parked) return line
      return opens || inBlock || STATUS_PARKED.test(line) || WAITING_LIST.test(line) ? line.replace(PARK_WORD, ' ') : line
    })
    .join('\n')
}

/** Only these place-reply ids may block (./tiers.ts holds the full list and its test). */
export const BLOCK_ROWS: ReadonlySet<string> = new Set(['em-dash', 'never-words', 'vocab-ruled-out', 'bare-ticket-id', 'draft-receipt'])

/** The reply-tier pattern rows on one reply, first hit per row. A row's block answer stands only
 *  for an id in BLOCK_ROWS; any other id warns. */
export function rowHits(answer: string, prompt: string | undefined, tools: readonly string[], skip: ReadonlySet<string> = new Set()): CheckHit[] {
  const rows = checksFor(S.rows, 'reply').filter(r => r.match !== 'code' && !skip.has(r.id))
  const text = stripParkedTitle(answer)
  const seen = new Set<string>()
  const out: CheckHit[] = []
  for (const h of runChecks(rows, text, { place: 'reply', prompt, tools, config: S.config })) {
    const k = `${h.id}\u0000${h.group}`
    if (seen.has(k)) continue
    seen.add(k)
    out.push(h.answer === 'block' && !BLOCK_ROWS.has(h.id) ? { ...h, answer: 'warn' } : h)
  }
  return out
}

// The bare ticket id: code, quotes and blockquotes are skipped,
// and links, URLs and parenthesised spans pass ("title first, id in parentheses"). An id given with
// its title once may stand bare after that.
const TITLE_BEFORE = /[\p{L}][\p{L}\p{N}'’-]*["”*_]*\s*$/u
const TITLE_WORDS_BEFORE = /[\p{L}\p{N}'’-]+\s+[\p{L}\p{N}'’"”*_-]+\s*$/u
export function titledIds(line: string): Map<string, number> {
  const out = new Map<string, number>()
  const id = ticketIdSource(S.tickets)
  const put = (x: string, at: number) => {
    if (!out.has(x) || out.get(x)! > at) out.set(x, at)
  }
  for (const m of line.matchAll(/\[([^\]\n]*)\]\(([^)\n]*)\)/g))
    if (/\p{L}{3,}/u.test(m[1]!.replace(ticketIdRx(S.tickets, 'g'), '')))
      for (const x of `${m[1]} ${m[2]}`.matchAll(new RegExp(`${id}(?![\\w-])`, 'g'))) put(x[0], m.index!)
  for (const m of line.matchAll(/\(([^()\n]*)\)/g)) {
    const before = line.slice(0, m.index!)
    if (TITLE_BEFORE.test(before) && TITLE_WORDS_BEFORE.test(before)) for (const x of m[1]!.matchAll(ticketIdRx(S.tickets, 'g'))) put(x[0], m.index!)
  }
  for (const m of line.matchAll(new RegExp(`(?<![\\w/#.-])(${id})(?![\\w-])\\s*(?::|,)?\\s+["“]?[A-Z][\\w'-]*\\s+[\\w'-]+`, 'g')))
    if (/[:,"“]/.test(m[0])) put(m[1]!, m.index!)
  return out
}

const blankRefs = (text: string): string =>
  text
    .replace(/!?\[[^\]\n]*\]\([^)\n]*\)/g, m => ' '.repeat(m.length))
    .replace(/<?https?:\/\/[^\s>)]+>?/g, m => ' '.repeat(m.length))
    .replace(/\([^()\n]*\)/g, m => ' '.repeat(m.length))

export function findBareTicket(answer: string): string | undefined {
  const voice = stripQuotes(stripCode(answer))
  const rx = ticketIdRx(S.tickets, 'g')
  const seen = new Set<string>()
  for (const l of voice.split('\n')) {
    const here = titledIds(l)
    const bare = [...blankRefs(l).matchAll(rx)].find(m => !seen.has(m[0]) && !(here.has(m[0]) && here.get(m[0])! <= m.index!))
    if (bare) return bare[0].trim()
    for (const x of here.keys()) seen.add(x)
  }
  return undefined
}

// Memory file names: kebab-case names only, outside code, quotes, paths and links.
export const slugRx = (names: readonly string[]): RegExp | undefined => {
  const slugs = [...new Set(names.filter(n => /^[a-z0-9]+(?:-[a-z0-9]+)+\.md$/.test(n)).map(n => n.slice(0, -3)))]
  if (slugs.length === 0) return undefined
  slugs.sort((a, b) => b.length - a.length)
  return new RegExp(`(?<![\\w/.-])(?:${slugs.join('|')})(?:\\.md)?(?![\\w-])`)
}

export const findMemoryName = (answer: string, rx: RegExp | undefined): string | undefined =>
  rx === undefined ? undefined : rx.exec(stripQuotes(stripCode(answer)))?.[0]

// vocab-unknown (warns): a hyphenated or mid-sentence capitalized term the owner
// would not know. Skipped:
// code spans and blocks, quotes, tables, links, paths and file names, ticket and PR ids, the
// people in config `people`, a term found in the known text (the owner's messages this session,
// the terms file at config paths.productTerms, the text the turn's tools read or wrote) written
// with a hyphen, a space or joined, and a term whose every word the owner used this session. The
// vocab-unknown row's params.known adds words always known.
const COMMON_PREFIX = /^(?:re|non|pre|post|co|self|multi|sub|cross|well|one|two|three|four|five|ten|half|full|high|low|long|short|in|out|on|off|up|down|over|under|by|de|un|e|x|anti|auto|semi|mid|ex|all|end|top|first|last|real|third|read|write|follow|opt|log|sign|check|set|run|built|hand|back|front)$/i
const HYPHEN = /(?<![\w/.@#-])[A-Za-z][a-z]*(?:-[A-Za-z][a-z]*)+(?![\w/.-]*[\w/])/g
const MID_CAP = /(?<=[a-z,;] )(?:[A-Z][a-z]+)(?: [A-Z][a-z]+)+\b/g
// A path or file name, as one whitespace-free token: a slash or backslash in it, or a file
// extension at its end.
const PATHISH = /[^\s"'`()<>[\]]*[\\/][^\s"'`()<>[\]]*|[^\s"'`()<>[\]]+\.[A-Za-z][A-Za-z0-9]{0,4}\b(?![\w-])/g
const WORD = /[\p{L}\p{N}']+/gu

/** A word with a plural or past or -ing ending cut, so "checked" reads as "check". */
const stem = (w: string): string => w.replace(/(?:'s|ing|ed|es|s)$/, '')

/** The lower-case words of a text and their stems, for "every word the owner used". */
export const wordsOf = (text: string): Set<string> => {
  const out = new Set<string>()
  for (const w of text.toLowerCase().match(WORD) ?? []) {
    out.add(w)
    out.add(stem(w))
  }
  return out
}

/** The unknown terms in a reply, at most 3. `known`: every text that makes a term known;
 *  `owner`: the owner's own messages this session, whose words each count. */
export function findUnknown(answer: string, known: string, owner = ''): string[] {
  const k = known.toLowerCase()
  const kJoined = k.replace(/[\s-]+/g, '')
  const always = new Set(paramList('vocab-unknown', 'known').map(w => w.toLowerCase()))
  const said = wordsOf(owner)
  const people = new Set(strings(S.config.people).flatMap(p => [...wordsOf(p)]))
  const blank = (rx: RegExp) => (l: string) => l.replace(rx, m => ' '.repeat(m.length))
  const plain = stripQuotes(stripCode(answer))
    .split('\n')
    .filter(l => !/^\s*\|/.test(l))
    .map(l => l.replace(/\]\([^)\n]*\)/g, '] ').replace(/<?https?:\/\/[^\s>)]+>?/g, ' '))
    .map(blank(ticketIdRx(S.tickets, 'g')))
    .map(blank(prNumberRx('g')))
    .map(blank(PATHISH))
    .join('\n')
  const out: string[] = []
  const add = (w: string) => {
    const lw = w.toLowerCase()
    if (out.includes(w) || always.has(lw)) return
    const parts = lw.split(/[\s-]+/)
    if (k.includes(lw) || k.includes(parts.join(' ')) || k.includes(parts.join('-')) || kJoined.includes(parts.join(''))) return
    if (parts.every(p => said.has(p) || said.has(stem(p)) || people.has(p))) return
    out.push(w)
  }
  for (const m of plain.matchAll(HYPHEN)) {
    const parts = m[0].split('-')
    if (parts.some(p => p.length < 2) || COMMON_PREFIX.test(parts[0]!)) continue
    add(m[0])
  }
  for (const m of plain.matchAll(MID_CAP)) add(m[0])
  return out.slice(0, 3)
}

// Two names for one thing: the two-names row's params.script (brain-relative) reads the reply on
// stdin, exit 2 with the warning on stdout. No row or no script: off.
export async function twoNames($: EngineInterface, answer: string): Promise<string | undefined> {
  const script = params('two-names').script
  if (typeof script !== 'string' || script === '' || S.brainRoot === '') return undefined
  try {
    const r = await runPython($, [`${S.brainRoot}/${script}`, '-'], { stdin: answer, timeoutMs: 20_000 })
    if (r.exitCode !== 2 || r.stdout.trim() === '') return undefined
    return r.stdout
      .trim()
      .split('\n')
      .map(l => l.replace(/^<stdin>: /, '').trim())
      .filter(Boolean)
      .join(' ')
  } catch {
    return undefined
  }
}

/** One reply's word notes, split by tier, with the hits for the fire log. */
export type VocabHit = { id: string; group: string; answer: 'block' | 'warn'; text: string }

export function rowNote(h: CheckHit): VocabHit {
  return { id: h.id, group: h.group, answer: h.answer === 'block' ? 'block' : 'warn', text: `${h.message.replace(/\.$/, '')}${h.rule ? ` (rule ${h.rule})` : ''}` }
}

export const codeNote = (id: string, answer: 'block' | 'warn', text: string): VocabHit => {
  const r = ruleFor(id)
  return { id, group: '', answer, text: `${text.replace(/\.$/, '')}${r ? ` (rule ${r})` : ''}` }
}

export const vocabNoteText = (hits: readonly VocabHit[]): string =>
  `VOCAB-CHECK: your last reply had ${hits.map((h, i) => `(${i + 1}) ${h.text}`).join('; ')}. ` +
  'Write it the plain way from now on; do not apologise or re-send the last reply over it.'

export { prNumberRx }
