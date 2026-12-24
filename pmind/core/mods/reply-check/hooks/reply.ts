import { isConfigSendTool, isReadTool } from './shared/brain-config'
import { escapeRx, sha256Hex } from './shared/checks'
import { prNumberRx, ticketIdRx, ticketIdSource } from './shared/tickets'
import { S, paramList, paramRx } from './settings'
import { type HabitCheck, checkHabits } from './turn-habits'

// The reply checks: each main-thread reply read against its prompt and this turn's tool calls.
// Checks 2 to 56. Every owner value comes from ./settings (brain.config.json and the checks.json rows); the notes (./notes.ts) name
// each check's rule from config checks.<id>.rule or its row. The thresholds below are defaults.

export const NO_COLOR_WORDS = 40

export type Hit = {
  check:
    | 'line-cite' | 'no-color' | 'deslop' | 'bare-lines' | 'word-count'
    | 'brain-only' | 'clipboard' | 'show-text' | 'restart-ask' | 'save-offer'
    | 'other-threads' | 'md-fence'
    | 'asked-already' | 'reask' | 'retry-denied'
    | 'no-push' | 'greeting' | 'open-ids' | 'draft-receipt'
    | HabitCheck
  quote: string
  detail: string
}

const FENCE = /^[ \t]*(`{3,}|~{3,})(?![`~])[^\n]*\n[\s\S]*?(^[ \t]*\1[`~]*[ \t]*$|(?![\s\S]))/gm

export const stripFences = (text: string): string => text.replace(FENCE, '\n')
export const hasFence = (text: string): boolean => /^[ \t]*(```|~~~)/m.test(text)
export const hasCodeSpan = (text: string): boolean => /`[^`\n]+`/.test(stripFences(text))
export const hasHeading = (text: string): boolean => /^#{1,6}[ \t]+\S/m.test(stripFences(text))

// Prose words: outside fences, each inline code span counted once.
export const proseWords = (text: string): number =>
  stripFences(text)
    .replace(/`[^`\n]*`/g, ' CODE ')
    .split(/\s+/)
    .filter(w => /[\p{L}\p{N}]/u.test(w)).length

const clip = (s: string, n = 60): string => {
  const t = s.replace(/\s+/g, ' ').trim()
  return t.length > n ? `${t.slice(0, n - 3).trimEnd()}...` : t
}

// The reply's opening words, for the format checks' quote.
const opening = (text: string): string => {
  const line = stripFences(text).split('\n').map(l => l.replace(/^[#>*+\-\s\d.)]+/, '').trim()).find(l => l !== '')
  return clip(line ?? '', 50)
}

// A line that says not to do something (never, not, instead of) is no suggestion.
const NEGATED = /\b(never|not|don'?t|do not|avoid|instead of|rather than|no longer|wrong|stops?|stopped|blocks?|blocked|catch(es)?|caught|flags?|flagged|bans?|banned)\b/i

// 2. A brain .md cited by line: `path.md:123`, `path.md#L12`, `path.md line 123`,
// `path.md (lines 10-20)`. Brain means an absolute path in the brain repo or the memory
// folder, or a relative path that is a bare file name or opens with a brain top folder.
// Fences are left out: grep output there is tool output, not a citation.
// The brain's top folders come from a listing of brainRoot (settings brainTop), plus `memory`.
// More folders that hold brain markdown: the line-cite row's params.alsoBrain (path parts).
const MD_CITE = /([\w~./\\:-]*?[\w-]+\.md)(?::(\d+)|#L(\d+)|[`'")\]]?,?\s*\(?\s*lines?\s+(\d+))/gi

export function isBrainMd(path: string): boolean {
  const root = S.brainRoot.toLowerCase()
  let p = path.replace(/\\/g, '/').replace(/^\.\//, '')
  if (/^[a-z]:/.test(root)) p = p.replace(/^\/([a-z])(?=\/)/i, '$1:') // Git Bash /c/x is C:/x
  const lower = p.toLowerCase()
  if (root !== '' && (lower.startsWith(`${root}/`) || lower.replace(/^[a-z]:/, '').startsWith(`${root.replace(/^[a-z]:/, '')}/`))) return true
  if (/\.claude\/projects\/[^/]+\/memory\//.test(p)) return true
  if (paramList('line-cite', 'alsoBrain').some(part => part !== '' && lower.includes(part.toLowerCase().replace(/\\/g, '/')))) return true
  if (/^([a-z]:)?\/|^~/i.test(p)) return false
  if (!p.includes('/')) return true
  const top = p.split('/')[0]!
  return S.brainTop.has(top) || top === 'memory' || p.startsWith('../')
}

export function findLineCites(text: string): Hit | undefined {
  const found: string[] = []
  for (const m of stripFences(text).matchAll(MD_CITE)) {
    if (!isBrainMd(m[1]!)) continue
    const s = m[0].replace(/[`'")\]]/g, '').trim()
    if (!found.includes(s)) found.push(s)
  }
  if (found.length === 0) return undefined
  return { check: 'line-cite', quote: found.slice(0, 3).join(', '), detail: String(found.length) }
}

// 3. no-color.
export function findFormat(text: string): Hit[] {
  const words = proseWords(text)
  const out: Hit[] = []
  if (words > NO_COLOR_WORDS && !hasHeading(text) && !hasCodeSpan(text) && !hasFence(text))
    out.push({ check: 'no-color', quote: opening(text), detail: `${words} words` })
  return out
}

export function checkReply(text: string): Hit[] {
  return [findLineCites(text), ...findFormat(text)].filter((h): h is Hit => h !== undefined)
}

// 4. De-slop receipt before asking for a yes.
export const DRAFT_WORDS = 12
export const TEXT_SCAN = 40

const PROSE_LANGS = new Set(['', 'text', 'txt', 'md', 'markdown', 'plain', 'plaintext', 'slack', 'email', 'mrkdwn'])
const FENCE_LANG = /^[ \t]*(`{3,}|~{3,})(?![`~])[ \t]*([^\s`]*)[^\n]*\n([\s\S]*?)^[ \t]*\1[`~]*[ \t]*$/gm
const DESTINATION =
  /\b(slack|linear|e-?mail|prd|post|ticket|dm|channel|announcement|launch note|product update)\b/i
const YES_QUESTION = new RegExp(
  '\\b(yes or no|yes/no|yes|go|go ahead|a go|good to go|ok|okay|approve|approved|sign[- ]off|green[- ]light|' +
    'look (right|good|ok|okay)|lgtm|ship it|ready to (post|send|ship|file|go|publish)|' +
    'ok(ay)? to (post|send|ship|file|write|push|publish|create|update|go|use)|' +
    '(shall|should|can) i (post|send|ship|file|write|push|publish|create|update|put|use) (it|this|that|them)|' +
    'want me to (post|send|ship|file|write|push|publish|create|update|put|use) (it|this|that|them))\\b',
  'i',
)
// "go" alone only as the asked word ("go?", "yes or go?"), not "where do we go from here?".
const BARE_GO = /\bgo\b(?!\s*\?)/i
const YES_ORDER = /\b(say|reply|give me( a)?|waiting (on|for) your|need your|your)\s+["'`]?(yes|go|ok|okay)\b/i

export const normDraft = (s: string): string =>
  s
    .replace(/\r\n?/g, '\n')
    .split('\n')
    .map(l => l.replace(/[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"').replace(/\s+/g, ' ').trim())
    .filter(l => l !== '')
    .join('\n')

const looksLikeProse = (s: string): boolean => {
  const toks = s.split(/\s+/).filter(Boolean)
  const wordy = toks.filter(
    t => /^([-*+\u2022]|\d+[.)])$/.test(t) || /^["'(*_]*[\p{L}\p{N}][\p{L}\p{N}'\u2019%-]*[.,;:!?)"'*_]*$/u.test(t),
  ).length
  return toks.length >= DRAFT_WORDS && wordy / toks.length >= 0.7 && !/^\s*\$ /m.test(s)
}

// A column table in a fence (aligned columns, or pipe rows) is a status or reference view, not
// text to paste: most of its lines have a gap of 2+ spaces between words, or are pipe rows (a
// status table of running agents, a permissions table, a numbered pick table).
export const isColumnTable = (body: string): boolean => {
  const ls = body.split('\n').filter(l => l.trim() !== '')
  if (ls.length < 2) return false
  const cols = ls.filter(l => /\S {2,}\S/.test(l.trim()) || /^\s*\|.*\|\s*$/.test(l)).length
  return cols / ls.length >= 0.6
}

// The outbound blocks the reply shows: prose fences and 2+ line blockquotes of 12+ words.
export function proseFences(text: string): string[] {
  const out: string[] = []
  for (const m of text.matchAll(FENCE_LANG)) {
    const body = m[3]!.replace(/\n$/, '')
    if (PROSE_LANGS.has(m[2]!.toLowerCase()) && looksLikeProse(body) && !isColumnTable(body)) out.push(body)
  }
  return out
}

export function quoteBlocks(text: string): string[] {
  const out: string[] = []
  let run: string[] = []
  const flush = () => {
    const body = run.join('\n')
    if (run.length >= 2 && looksLikeProse(body)) out.push(body)
    run = []
  }
  for (const line of stripFences(text).split('\n')) {
    const q = /^[ \t]*>[ \t]?(.*)$/.exec(line)
    if (q) run.push(q[1]!)
    else flush()
  }
  flush()
  return out
}

export const outboundBlocks = (text: string): string[] => [...proseFences(text), ...quoteBlocks(text)]

// The reply's own prose: outside fences and blockquotes, where the ask and destination live.
const ownProse = (text: string): string =>
  stripFences(text)
    .split('\n')
    .filter(l => !/^[ \t]*>/.test(l))
    .join('\n')

const asksForYes = (prose: string): boolean =>
  prose.split('\n').some(l => {
    if (YES_ORDER.test(l)) return true
    if (!l.includes('?')) return false
    const m = YES_QUESTION.exec(l)
    if (!m) return false
    return m[1]!.toLowerCase() !== 'go' || !BARE_GO.test(l)
  })

// Pure trigger: the blocks to look up, or [] when the reply is not asking a yes on outbound text.
export function findDeslopAsk(text: string): string[] {
  const prose = ownProse(text)
  if (!asksForYes(prose) || !DESTINATION.test(prose)) return []
  return outboundBlocks(text)
}

// 5. Bare lines in the outbound blocks.
const NAMES_CHAT_TICKET = /\b(slack|linear)\b/i
const MARKER = /^[-*][ \t]+\S/
const ONE_SENTENCE_PERIOD = /^[^.!?]*[^.\s]\.$/

// Paste-ready text has no `>` blockquote and no leading dash. detail:
// 'blockquote' (paste-ready text sent as a > blockquote), the count of marked or period lines, or
// both joined by '+'. The quote is the blockquote's first line when there is one. A reply that
// names the chat or ticket tool skips the marker and period part only: those posts keep their own format,
// and a blockquote is never paste-ready anywhere.
export function findBareLines(text: string): Hit | undefined {
  const quotes = clipboardQuotes(text)
  const bad: string[] = []
  if (!NAMES_CHAT_TICKET.test(ownProse(text)))
    for (const block of outboundBlocks(text)) {
      const ls = block.split('\n').map(l => l.trim()).filter(l => l !== '')
      for (const l of ls) if (MARKER.test(l) || (ls.length >= 2 && ONE_SENTENCE_PERIOD.test(l))) bad.push(l)
    }
  if (bad.length === 0 && quotes.length === 0) return undefined
  const detail = [...(quotes.length > 0 ? ['blockquote'] : []), ...(bad.length > 0 ? [String(bad.length)] : [])].join('+')
  const quote = quotes.length > 0 ? clip(lines(quotes[0]!)[0] ?? '', 50) : clip(bad[0]!, 50)
  return { check: 'bare-lines', quote, detail }
}

// 6. Word count before and after, when the owner's prompt asked for a tighten pass.
// Only a real ask on text: not a word inside a path, file or mod name (mods/deslop-auto,
// deslop_facts.py) or a code span, and "cut" only when aimed at words ("cut it", "cut this down",
// "cut the draft"), not "cut a ticket" or "cut scope". "fix" is never a tighten ask.
export const TIGHTEN_ASK =
  /(?<![\w.\\-]|[\w.]\/)\b(tighten\w*|de-?slop\w*|shorten\w*|cut(?=\s+(?:it|this|that|them|these|those|the (?:text|draft|post|reply|answer|copy|words|message|section|paragraph|doc|summary))\b|\s+(?:down|back)\b|\s+by\s+\d))\b(?![-_./\\]\w)/i
const askText = (prompt: string): string => prompt.replace(/(`{3,})[\s\S]*?\1/g, ' ').replace(/`[^`\n]*`/g, ' ')
const NUM_PAIR = /\d[\d,]*\s*(?:words?\s*)?(?:->|\u2192|to)\s*\d[\d,]*/gi

export const statesBothCounts = (text: string): boolean =>
  [...text.matchAll(NUM_PAIR)].some(m => {
    const at = m.index ?? 0
    return /\bwords?\b/i.test(text.slice(Math.max(0, at - 30), at + m[0].length + 30))
  })

// A pass handed to an agent this turn reports its counts when the agent is done, not in this reply.
const delegatedTighten = (tools: readonly ToolRec[]): boolean =>
  tools.some(
    r =>
      r.agentId === undefined &&
      /^(Agent|Task)$/.test(r.tool) &&
      TIGHTEN_ASK.test(`${typeof r.input.description === 'string' ? r.input.description : ''}\n${typeof r.input.prompt === 'string' ? r.input.prompt : ''}`),
  )

export function findWordCount(prompt: string | undefined, text: string, tools: readonly ToolRec[] = []): Hit | undefined {
  const ask = prompt === undefined ? null : TIGHTEN_ASK.exec(askText(prompt))
  if (!ask || /\?\s*$/.test(text.trim()) || statesBothCounts(text) || delegatedTighten(tools)) return undefined
  return { check: 'word-count', quote: ask[0], detail: '' }
}

// 7 to 16. Turn checks: the reply read against what ran this turn and the owner's prompt.
// A turn starts at a prompt of the owner's and ends at the main loop's
// turn.complete. Every tool.call in it is recorded, subagents' too, with whether it ran
// (no deny, no error); permission prompts and denials on the main thread are counted.

// agentId: the subagent that made the call; undefined for the main loop.
// said: the restart or reload phrases the call's output held (restartPhrases), for check 10.
export type ToolRec = { tool: string; input: Record<string, unknown>; ok: boolean; denied?: boolean; agentId?: string; said?: string[] }
export type Turn = {
  prompt?: string
  answer: string
  tools: readonly ToolRec[]
  // The last question line of the previous main-thread reply, for check 28.
  prevAsk?: string
  // A clipboard copy ran in the main loop earlier this session, for check 8.
  copiedBefore?: boolean
  // The previous main-thread reply's option lines (A., B), 1.), for check 15.
  prevOptions?: readonly string[]
  // Check 8: the paste-ready blocks a reviewed de-slop receipt covers (hasReceipt). The hooks
  // always set it; undefined
  // (the pure tests) counts every block.
  receipted?: ReadonlySet<string>
}

const lines = (text: string): string[] => text.split('\n').map(l => l.trim()).filter(l => l !== '')
const lastLine = (text: string): string => lines(stripFences(text)).at(-1) ?? ''
const commandOf = (r: ToolRec): string => (typeof r.input.command === 'string' ? r.input.command : '')
const pathOf = (r: ToolRec): string =>
  (typeof r.input.file_path === 'string' ? r.input.file_path : '').replace(/\\/g, '/')
const sentences = (text: string): string[] => ownProse(text).split(/(?<=[.!?])\s+|\n/)

// 7. brain-only: "The pricing slide is rewritten" with the deck untouched. A write this turn is a
// chat.sendTools send, or any connector call that is not a read.
export const isRealWrite = (tool: string): boolean => {
  if (isConfigSendTool(tool, S.config)) return true
  if (!/^mcp__.+__./.test(tool)) return false
  return !isReadTool(tool) && !/__(?:whoami|extract\w*)$/i.test(tool)
}
const OUT_NOUN = /\b(slides?|decks?|tickets?|projects?|posts?|descriptions?)\b/i
const CHANGED = /\b(rewritten|rewrote|updated|edited|changed|pushed|posted)\b/i
const SAYS_DRAFT =
  /\b(brain only|brain draft|drafts?|untouched|not (yet )?(in|on|posted|pushed|sent)|nothing (is |was )?(sent|posted|pushed))\b/i

// A sentence that says it was not done, or one where the
// noun sits anywhere near a change word ("the hook flags a slide that is rewritten", "Taylor posted
// the deck") is no claim. A claim has a first-person subject (I, we, or none: "Updated the
// ticket.") with the noun as the change verb's object, or the noun as the subject of a passive
// ("The pricing slide is rewritten.").
const NOUN_SRC = String.raw`(?:slides?|decks?|tickets?|projects?|posts?|descriptions?)`
const VERB_SRC = String.raw`(?:rewritten|rewrote|updated|edited|changed|pushed|posted)`
const ACTIVE_CLAIM = new RegExp(
  String.raw`(?:^|\b(?:i|we)(?:'ve|\s+have|\s+just|\s+also|\s+now)*\s+)(?:just\s+|also\s+|now\s+)?${VERB_SRC}\s+(?:(?!(?:and|but|so|then|because|which|that)\b)[\w'-]+\s+){0,4}?${NOUN_SRC}\b`,
  'i',
)
// The noun as the sentence's subject, with or without the helper: "The pricing slide is rewritten.",
// "Slides 3 and 4 are updated.", "Ticket updated." A passive inside a clause ("a reply that says
// the slide is rewritten") is no claim.
const HEADLINE_CLAIM = new RegExp(
  String.raw`^(?:the\s+|your\s+|this\s+|that\s+|both\s+|all\s+)?(?:[\w'-]+\s+){0,2}?${NOUN_SRC}(?:\s+(?:\d+|and|,))*\s+(?:(?:is|are|was|were|has been|have been)\s+)?(?:now\s+|also\s+)?${VERB_SRC}\b`,
  'i',
)
const CLAIM_NEGATED = /\b(?:not|never|no|nothing|didn'?t|haven'?t|hasn'?t|isn'?t|aren'?t|wasn'?t|weren'?t|won'?t)\b/i
const isWriteClaim = (s: string): boolean => {
  const x = s.replace(/^[\s>*_#-]*(?:\d+[.)]\s*)?/, '').trim()
  return !CLAIM_NEGATED.test(x) && (ACTIVE_CLAIM.test(x) || HEADLINE_CLAIM.test(x))
}

export function findBrainOnly(t: Turn): Hit | undefined {
  if (t.tools.some(r => r.ok && isRealWrite(r.tool))) return undefined
  if (SAYS_DRAFT.test(ownProse(t.answer))) return undefined
  const s = sentences(t.answer).find(x => OUT_NOUN.test(x) && CHANGED.test(x) && isWriteClaim(x))
  return s === undefined ? undefined : { check: 'brain-only', quote: clip(s, 60), detail: '' }
}

// 8. clipboard. A 2+ line blockquote counts as paste-ready only when the
// reply's own prose says so; a quote of the owner's or a customer's words stays a quote.
export const CLIPBOARD = /\bpbcopy\b|Set-Clipboard|\bclip(?:\.exe)?\b|\bxclip\b|\bxsel\b|\bwl-copy\b|osascript[\s\S]*\bclipboard\b/i
const PASTE_WORDS = /\b(paste|clipboard|copy|draft|post|message|reply text|cells?|send)\b/i
const isDraftPath = (p: string): boolean => new RegExp(`(^|/)${escapeRx(S.draftsDir)}/`).test(p)

// A prose fence counts as paste-ready only when it is plainly text to send: the two prose lines
// just above it name a paste, a draft or where it goes (post, message, email, a reply to someone,
// cell text), or the text opens like a message (a greeting or an @name) or ends on a sign-off.
// An option list or an explanation in a fence is read in the chat, never pasted. A bare "dm",
// "slack", "message" or "post" in the lead is not enough: the lead must say the owner will paste or send
// the text (paste, copy, draft, "to send", "reply to X", "post for #channel", "Post text:"); a bare
// message noun counts only as a label ending in a colon. A lead that tells of a message already
// sent or received (sent, said, asked, wrote, posted) is no paste unless it also says draft or paste.
const PASTE_LEAD = new RegExp(
  [
    String.raw`\b(?:paste|pasted|clipboard|copy|draft|drafted|cells?|reply text|(?:post|message|cell|e-?mail|dm|comment|slack) text)\b`,
    String.raw`\b(?:to send|ready to (?:send|post|paste)|send (?:this|it)|for you to (?:send|post|paste))\b`,
    String.raw`\b(?:reply|answer|response|note|message|post|comment|dm|e-?mail|tweet|announcement|caption)\s+(?:to|for)\s+(?:@|#|<@|(?:the|your|his|her|their)\s+\w|him\b|her\b|them\b)`,
  ].join('|'),
  'i',
)
// "Here is the reply to Jordan:": a capital name after the noun, read case-sensitive.
const PASTE_TO_NAME = /\b(?:[Rr]eply|[Aa]nswer|[Rr]esponse|[Nn]ote|[Mm]essage|[Pp]ost|[Cc]omment|DM|[Ee]-?mail)\s+(?:to|for)\s+[A-Z][\w-]*/
const MESSAGE_NOUN = /\b(?:post|message|e-?mail|dm|comment|slack|linear|tweet|announcement|caption|reply|answer)\b/i
const LABEL_END = /(?::|\*\*)\s*$/
const TOLD_OF = /\b(?:sent|said|asked|wrote|posted|replied|messaged|shared|forwarded|answered)\b|\balready out\b/i
const OPENS_LIKE_MESSAGE = /^(?:(?:hi|hey|hello|dear|good (?:morning|afternoon|evening))\b|thanks?\b|thank you\b|@\w)/i
// A sign-off, or the owner's first name (config owner.name) opening the last line.
const signOff = (l: string): boolean => {
  if (/^(?:thanks|thank you|cheers|best|regards)\b[\s\S]{0,20}$/i.test(l)) return true
  const first = S.owner.split(/\s+/)[0] ?? ''
  return first !== '' && S.owner !== 'the owner' && new RegExp(String.raw`^${escapeRx(first)}\b[\s\S]{0,20}$`, 'i').test(l)
}
// An A/B pick list: two or more lines that open with a capital letter label (A., B), C:, "A  ").
const OPTION_LINE = /^([A-H])(?:[.):]|\s{2,}|\s+-\s)/
const isOptionList = (ls: readonly string[]): boolean => new Set(ls.map(l => OPTION_LINE.exec(l)?.[1]).filter(Boolean)).size >= 2
// The reply says the text is held back (a de-slop review still running), so no copy is owed yet.
// "once that review comes back clean" and the like hold it too.
const NOT_YET = new RegExp(
  [
    String.raw`\bnot (?:yet )?(?:on|in) (?:your|the) clipboard\b|\bnot copied yet\b`,
    String.raw`\b(?:once|when|after|as soon as) (?:that|the|this|its|the last) (?:de-?slop )?review (?:comes back|is back|is done|finishes|passes|is clean|clears)\b`,
  ].join('|'),
  'i',
)
// A numbered status list (1. Taylor, #team: ...) is read in the chat.
const NUMBERED_LINE = /^\d+[.)]\s+\S/
const isNumberedList = (ls: readonly string[]): boolean => {
  const n = ls.filter(l => NUMBERED_LINE.test(l)).length
  return n >= 2 && n / ls.length >= 0.5
}
// The reply says the text is on the clipboard: true when a copy ran earlier this session.
const ON_CLIPBOARD = /\b(?:on|in) (?:your|the) clipboard\b|\bcopied (?:to|into|onto) (?:your|the) clipboard\b/i

const pasteLead = (lead: string): 'strong' | 'label' | undefined => {
  if (PASTE_LEAD.test(lead) || PASTE_TO_NAME.test(lead)) return 'strong'
  const last = lead.split('\n').at(-1) ?? ''
  return MESSAGE_NOUN.test(last) && LABEL_END.test(last) ? 'label' : undefined
}

const leadOf = (text: string, from: number, at: number): string =>
  text
    .slice(from, at)
    .split('\n')
    .map(l => l.trim())
    .filter(l => l !== '')
    .slice(-2)
    .join('\n')

export function pasteFences(text: string): string[] {
  const out: string[] = []
  let from = 0
  for (const m of text.matchAll(FENCE_LANG)) {
    const body = m[3]!.replace(/\n$/, '')
    const lead = leadOf(text, from, m.index!)
    from = m.index! + m[0].length
    if (!PROSE_LANGS.has(m[2]!.toLowerCase()) || !looksLikeProse(body) || isColumnTable(body)) continue
    const ls = body.split('\n').map(l => l.trim()).filter(l => l !== '')
    const kind = pasteLead(lead)
    // A message already sent or one the owner received, quoted back: read, not pasted.
    if (kind !== 'strong' && TOLD_OF.test(lead)) continue
    // An A/B pick list or a numbered status list is read in the chat, unless the lead says it is
    // a draft to paste.
    if (kind !== 'strong' && (isOptionList(ls) || isNumberedList(ls))) continue
    if (kind !== undefined || OPENS_LIKE_MESSAGE.test(ls[0] ?? '') || signOff(ls[ls.length - 1] ?? '')) out.push(body)
  }
  return out
}

const clipboardQuotes = (text: string): string[] => (PASTE_WORDS.test(ownProse(text)) ? quoteBlocks(text) : [])
/** The blocks check 8 reads, for the receipt lookup in collectHits. */
export const clipboardBlocks = (text: string): string[] => [...pasteFences(text), ...clipboardQuotes(text)]

export function findClipboard(t: Turn): Hit[] {
  const out: Hit[] = []
  const quotes = clipboardQuotes(t.answer)
  // A copy is owed only for text a reviewed de-slop receipt covers.
  const blocks = [...pasteFences(t.answer), ...quotes].filter(b => t.receipted === undefined || t.receipted.has(b))
  const prose = ownProse(t.answer)
  // Copied this turn, or the reply says it is on the clipboard and a copy ran earlier this session
  // (a check-again turn after an earlier copy).
  const copied =
    t.tools.some(r => r.ok && /^(Bash|PowerShell)$/.test(r.tool) && CLIPBOARD.test(commandOf(r))) ||
    (t.copiedBefore === true && ON_CLIPBOARD.test(prose) && !NOT_YET.test(prose))
  // Text the reply says is held back (a de-slop review still running) owes no copy yet.
  const heldBack = NOT_YET.test(prose)
  if (blocks.length > 0 && !copied && !heldBack)
    out.push({ check: 'clipboard', quote: clip(lines(blocks[0]!)[0] ?? '', 50), detail: String(blocks.length) })
  // The main loop's own edits: a background agent's edit is its own to show and push.
  const edit = t.tools.find(r => r.ok && r.agentId === undefined && /^(Edit|Write|MultiEdit)$/.test(r.tool) && isDraftPath(pathOf(r)))
  if (edit && !hasFence(t.answer))
    out.push({ check: 'show-text', quote: pathOf(edit).replace(new RegExp(`^.*?(?=${S.draftsDir}/)`), ''), detail: '' })
  // A blockquote draft is bare-lines' (findBareLines).
  return out
}

// 10. restart-ask: a resume or restart handed to the owner as their step: claude --continue, -c,
// --resume, -r, /resume, /reload-plugins and a restart. Fences count: a command in a bash block
// is the case that bites. A line that says not to (never, not, instead of) is no suggestion.
const RESTART =
  /\bclaude\s+(?:[^\s`]+\s+)*?(?:--continue|--resume|-c|-r)(?=$|[\s`'".,;:)])|(?:^|[\s`(])\/(?:resume|reload-plugins)\b|\brestart(?:ing)?\s+(?:claude(?:\s+code)?|the session|this session|your session)\b|\b(?:start|open)\s+a\s+(?:new|fresh)\s+(?:claude\s+(?:code\s+)?)?session\b/i

const restartKey = (s: string) => s.replace(/^[\s`(]+/, '').replace(/`/g, '').trim().toLowerCase().replace(/\s+/g, ' ')

/** The restart or reload phrases a tool's output holds (load.sh prints "(restart Claude Code)" and
 *  "(run /reload-plugins)"), as keys for findRestartAsk. */
export function restartPhrases(output: string): string[] {
  const out = new Set<string>()
  for (const line of output.slice(0, 200_000).split('\n')) {
    const m = RESTART.exec(line)
    if (m) out.add(restartKey(m[0]))
  }
  return [...out]
}

// A line that hands the step to the owner outright ("Run `/reload-plugins`", "Please restart...").
const ASKS_OWNER = /^[\s>*_`#-]*(?:\d+[.)]\s*)?(?:run|type|please|now|then|go|you(?:'ll| will)? (?:need|have|should|must))\b/i

/** `quoted`: phrases this turn's tool output held (restartPhrases). A line that relays one of them
 *  from tool output, and does not itself tell the owner to run it, is a report, not an ask. */
// The owner's own prompt asked about resume, restart or bypass, so the command is the answer, not a
// step handed to them.
const ASKED_RESTART = /\b(?:resume|resuming|restart(?:ing)?|bypass(?:ing)?)\b/i
// A fence whose lead addresses it to someone else (a reply to Riley, a post for #channel) or whose
// text opens like a message: its restart line is that person's step, not the owner's.
const addressedFences = (text: string): string => {
  let out = text
  let from = 0
  for (const m of text.matchAll(FENCE_LANG)) {
    const lead = leadOf(text, from, m.index!)
    from = m.index! + m[0].length
    const first = m[3]!.split('\n').map(l => l.trim()).find(l => l !== '') ?? ''
    if (PASTE_TO_NAME.test(lead) || ADDRESSED_LEAD.test(lead) || OPENS_LIKE_MESSAGE.test(first))
      out = out.replace(m[0], m[0].replace(/[^\n]/g, ' '))
  }
  return out
}
const ADDRESSED_LEAD =
  /\b(?:[Rr]eply|[Aa]nswer|[Rr]esponse|[Nn]ote|[Mm]essage|[Pp]ost|[Cc]omment|DM|dm|[Ee]-?mail)\s+(?:to|for)\s+(?:@|#|<@)|\b(?:[Ss]end|[Ff]orward|[Gg]ive|[Pp]aste)\s+(?:this|it)\s+to\s+(?:@\w|<@|[A-Z][\w-]*)/

export function findRestartAsk(text: string, quoted: readonly string[] = [], prompt?: string): Hit | undefined {
  if (prompt !== undefined && ASKED_RESTART.test(askText(prompt))) return undefined
  for (const line of addressedFences(text).split('\n')) {
    const m = RESTART.exec(line)
    if (!m || NEGATED.test(line) || /\bno need\b/i.test(line)) continue
    const k = restartKey(m[0])
    if (!ASKS_OWNER.test(line) && quoted.some(q => q.includes(k) || k.includes(q))) continue
    return { check: 'restart-ask', quote: clip(m[0].trim()), detail: '' }
  }
  return undefined
}

// 11. save-offer.
const SAVE_ASK = /\b(?:want me to|shall i|should i|ok(?:ay)? to|can i|i can)\s+(?:save|commit|push|run \/save)\b/i
const SAVE_CMD = /(?:^|[\s`(])\/save\b/
const SAVE_DONE = /\b(ran|saved|committed|pushed)\b/i

export function findSaveOffer(text: string): Hit | undefined {
  for (const line of ownProse(text).split('\n')) {
    if (NEGATED.test(line)) continue
    const ask = SAVE_ASK.exec(line)
    if (ask) return { check: 'save-offer', quote: clip(ask[0]), detail: '' }
    if (SAVE_CMD.test(line) && !SAVE_DONE.test(line)) return { check: 'save-offer', quote: clip(line, 50), detail: '' }
  }
  return undefined
}

// 15. other-threads: no "still open" tail. Skipped when the owner asked what is open.
const OTHER_THREADS = /\b(still open|open calls?|also pending)\b/i
const ASKED_OPEN = /\b(open|pending|waiting)\b/i

// A tail that repeats this tab's own last
// question or one of its option lines is this thread, not another one.
const OPTION_TAIL = /^\s*(?:[-*]\s+)?(?:\*\*)?(?:[A-H]|\d+)(?:\*\*)?(?:[.):]|\s{2,}|\s+-\s)\s*\S/
export const optionLines = (text: string): string[] =>
  stripFences(text)
    .split('\n')
    .filter(l => OPTION_TAIL.test(l))
    .map(l => l.trim())
    .slice(0, 12)
const overlap = (a: string, b: string): number => {
  const x = new Set(qWords(a).filter(w => w.length > 2))
  const y = new Set(qWords(b).filter(w => w.length > 2))
  if (x.size === 0 || y.size === 0) return 0
  return [...x].filter(w => y.has(w)).length / Math.min(x.size, y.size)
}

// detail '' : a "still open" tail from another thread; 'repeat': the same closing question as the
// previous reply (an open call is asked once). The repeat is checked even when the owner asked
// what is open.
export function findOtherThreads(t: Turn): Hit | undefined {
  return findOpenTail(t) ?? findRepeatAsk(t)
}

function findOpenTail(t: Turn): Hit | undefined {
  if (t.prompt !== undefined && ASKED_OPEN.test(askText(t.prompt))) return undefined
  const ls = stripFences(t.answer).split('\n')
  const hAt = ls.map((l, i) => (/^#{1,6}[ \t]+\S/.test(l) ? i : -1)).filter(i => i >= 0).at(-1)
  const heading = hAt === undefined ? undefined : ls[hAt]
  const own = [...(t.prevAsk !== undefined ? [t.prevAsk] : []), ...(t.prevOptions ?? [])]
  const repeats = (s: string): boolean => {
    const body = s.replace(OTHER_THREADS, ' ').replace(/^[#\s*:-]+/, '')
    return qWords(body).filter(w => w.length > 2).length >= 2 && own.some(o => overlap(body, o) >= 0.6)
  }
  for (const l of [heading, lastLine(t.answer)]) {
    if (l === undefined || !OTHER_THREADS.test(l)) continue
    // The tail's text: the line itself, or the lines under the heading.
    const tail = l === heading && hAt !== undefined ? ls.slice(hAt + 1).filter(x => x.trim() !== '') : [l]
    if (tail.length > 0 && tail.every(repeats)) continue
    if (l !== heading && repeats(l)) continue
    return { check: 'other-threads', quote: clip(l.replace(/^#+\s*/, ''), 50), detail: '' }
  }
  return undefined
}

// 16. md-fence: ticket projects and PRDs go in ```ini with [SECTION] headers,
// never a ```markdown fence with ## lines.
export function findMdFence(text: string): Hit | undefined {
  for (const m of text.matchAll(FENCE_LANG)) {
    if (!/^(markdown|md)$/i.test(m[2]!)) continue
    const h = m[3]!.split('\n').find(l => /^\s*##\s+\S/.test(l))
    if (h) return { check: 'md-fence', quote: clip(h.trim(), 50), detail: '' }
  }
  return undefined
}

// 17 to 30: more reply checks. Each names its rule in the note.

// 17. asked-already: a suggestion that the owner ask a named person, with no chat read or search
// this turn (the owner's own questions sit in that channel's threads).
const ASK_PERSON = /\b(?:[Aa]sk|[Pp]ing|[Cc]heck with|[Qq]uestions? for)\s+([A-Z][a-z]+)\b/
const NOT_PEOPLE_BASE = [
  'Linear', 'Slack', 'Claude', 'Granola', 'Zoom', 'Google', 'Gmail', 'Drive', 'Notion', 'Figma', 'Other', 'User',
  'The', 'This', 'That', 'Them', 'Him', 'Her', 'Me', 'Prod', 'Codex', 'Haiku', 'Opus', 'Sonnet',
]
// The owner's own first name is no one to ask; the asked-already row's params.notPeople adds more.
const notPeople = (): Set<string> => new Set([...NOT_PEOPLE_BASE, S.owner.split(/\s+/)[0]!, ...paramList('asked-already', 'notPeople')])
const readsSlack = (r: ToolRec): boolean =>
  S.chatPrefix !== '' && r.tool.toLowerCase().startsWith(S.chatPrefix.toLowerCase()) && isReadTool(r.tool)

export function findAskedAlready(t: Turn): Hit | undefined {
  if (t.tools.some(r => r.ok && readsSlack(r))) return undefined
  for (const line of ownProse(t.answer).split('\n')) {
    const m = ASK_PERSON.exec(line)
    if (m && !notPeople().has(m[1]!) && !NEGATED.test(line) && !/\bno need\b/i.test(line)) return { check: 'asked-already', quote: clip(m[0]), detail: m[1]! }
  }
  return undefined
}

// 21. reask ("one yes covers the batch"): "push to the tracker" goes out that turn; a yes is never
// re-asked. CONFIRM_TAIL also holds "asking to send" phrases ("should I", "say the word").
export const pushTicketRx = (): RegExp =>
  new RegExp(`\\bpush\\b[^.?!\\n]{0,40}?(?:\\b(?:linear|ticket|project)\\b|(?<![\\w/#.-])${ticketIdSource(S.tickets)}(?![\\w-]))`, 'i')
const isTicketWrite = (r: ToolRec): boolean =>
  S.ticketPrefix !== '' && r.tool.toLowerCase().startsWith(S.ticketPrefix.toLowerCase()) && isRealWrite(r.tool)

// Acts on the owner's yes now. detail: 'push' (a push ask with no ticket-tool write) or 'confirm'
// (a yes answered with a confirm question), the first that applies. There is no send-now check:
// the brain never sends a message for the owner.
const pushAsk = (t: Turn): Hit | undefined => {
  if (t.prompt === undefined) return undefined
  const ask = pushTicketRx().exec(askText(t.prompt))
  if (!ask || /\?\s*$/.test(t.prompt.trim())) return undefined
  // A write that ran, or one a gate denied (the reply then names the gate), clears it.
  if (t.tools.some(r => isTicketWrite(r) && (r.ok || r.denied))) return undefined
  return { check: 'reask', quote: clip(ask[0], 50), detail: 'push' }
}

export const YES_PROMPT =
  /^\s*(?:yes|yep|yeah|ok|okay|sure|go|go ahead|do it|approved?|lgtm|ship it|push(?: it)?|yes to all|all of them)\b/i
const CONFIRM_TAIL =
  /\b(?:confirm|should i|shall i|want me to|do you want me to|ok(?:ay)? to|good to go|go ahead|proceed|say the word)\b[^\n]*\?$/i

const confirmAsk = (t: Turn): Hit | undefined => {
  if (t.prompt === undefined || !YES_PROMPT.test(askText(t.prompt))) return undefined
  const last = lastLine(t.answer)
  return CONFIRM_TAIL.test(last) ? { check: 'reask', quote: clip(last, 60), detail: 'confirm' } : undefined
}

export const findReask = (t: Turn): Hit | undefined => pushAsk(t) ?? confirmAsk(t)

// 22. retry-denied: never retry a denied call verbatim.
const stable = (v: unknown): string =>
  Array.isArray(v)
    ? `[${v.map(stable).join(',')}]`
    : v !== null && typeof v === 'object'
      ? `{${Object.keys(v as object).sort().map(k => `${JSON.stringify(k)}:${stable((v as Record<string, unknown>)[k])}`).join(',')}}`
      : JSON.stringify(v) ?? 'undefined'
const callKey = (r: ToolRec): string => `${r.agentId ?? ''}\u0000${r.tool}\u0000${stable(r.input)}`

export function findRetryDenied(t: Turn): Hit | undefined {
  const denied = new Set<string>()
  for (const r of t.tools) {
    const k = callKey(r)
    if (denied.has(k)) return { check: 'retry-denied', quote: r.tool, detail: '' }
    if (r.denied) denied.add(k)
  }
  return undefined
}

// 24. no-push: a brain edit this turn is committed and pushed this turn. Worktree
// copies, and turns where a pull batch writes into the brain, are skipped. Only the main loop's
// edits count: a background agent commits its own paths, and its calls land in whatever turn is
// open when they run.
// A pull batch writes into the brain: the no-push row's params.pullBatch (a regex on the command).
const inBrain = (p: string): boolean => S.brainRoot !== '' && p.toLowerCase().startsWith(`${S.brainRoot.toLowerCase()}/`)
const GIT_PUSH = /\bgit\b[^\n|;&]*\bpush\b/

export function findNoPush(t: Turn): Hit | undefined {
  const edit = t.tools.find(
    r =>
      r.ok &&
      r.agentId === undefined &&
      /^(Edit|Write|MultiEdit)$/.test(r.tool) &&
      inBrain(pathOf(r)) &&
      !/\/\.claude\/worktrees\//.test(pathOf(r)),
  )
  if (!edit) return undefined
  const cmds = t.tools.filter(r => /^(Bash|PowerShell)$/.test(r.tool)).map(commandOf)
  const pull = paramRx('no-push', 'pullBatch')
  if (pull && cmds.some(c => pull.test(c))) return undefined
  if (t.tools.some(r => r.ok && /^(Bash|PowerShell)$/.test(r.tool) && GIT_PUSH.test(commandOf(r)))) return undefined
  return { check: 'no-push', quote: pathOf(edit).slice(S.brainRoot.length + 1), detail: '' }
}

// 27 and 28. other-threads: an open call is raised once. The same closing question as
// on the previous reply is a repeat.
const qWords = (s: string): string[] => s.toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter(Boolean)

export const lastQuestion = (text: string): string | undefined => {
  const l = lastLine(text)
  return /\?$/.test(l) ? l : undefined
}

// Part of findOtherThreads (check 15).
function findRepeatAsk(t: Turn): Hit | undefined {
  const now = lastQuestion(t.answer)
  if (now === undefined || t.prevAsk === undefined) return undefined
  const a = new Set(qWords(now))
  const b = new Set(qWords(t.prevAsk))
  if (a.size < 4 || b.size < 4) return undefined
  const shared = [...a].filter(w => b.has(w)).length
  return shared / new Set([...a, ...b]).size >= 0.8 ? { check: 'other-threads', quote: clip(now, 60), detail: 'repeat' } : undefined
}

// 30. greeting: messages to people open with no greeting by name.
const GREETING = /^(?:hi|hey|hello|dear|good morning)\b[ \t]*[\p{L}@ ]{0,30}[,!:]?$/iu

export function findGreeting(text: string): Hit | undefined {
  for (const b of outboundBlocks(text)) {
    const first = lines(b)[0] ?? ''
    if (GREETING.test(first) || /^(?:hi|hey|hello|dear)\s+@?[\p{L}]+[,!]/iu.test(first))
      return { check: 'greeting', quote: clip(first, 40), detail: '' }
  }
  return undefined
}

// 56. open-ids: a what's-open reply names each item by title, with no ticket id or PR number (a
// link is fine). The bare-ticket-id row covers every
// reply but lets an id in parentheses through ("title first, id in parentheses") and has no PR
// numbers; on a what's-open reply neither is wanted. It fires when the owner's prompt is a whats-open
// ask, the whats-open skill ran this turn, or a heading or label line of the reply says what waits
// on the owner. Fences, blockquotes, code spans, link URLs (the link text is read), bare URLs, paths and
// Source: lines pass. Ticket ids count only under a real team key, so UTF-8, SHA-256, GPT-4 and
// ISO-8601 never fire.
// The id and PR number patterns live in ./shared/tickets.ts (TICKET_TABLE), shared with
// ./vocab.ts, ./turn-habits.ts and ./ask.ts.
const OPEN_ASK =
  /\bwhat(?:'|’)?s\s+(?:still\s+)?(?:open|left|pending|on my plate)\b|\bwhat\s+is\s+(?:still\s+)?(?:open|left|pending|on my plate)\b|\bwhat do I owe\b|\bwaiting on me\b|\bopen items\b|\banything else open\b/i
const OPEN_LABEL = /\b(?:waiting on (?:you|me)|open items|what(?:'|’)?s open|what is open|on your plate)\b/i

const ranWhatsOpen = (tools: readonly ToolRec[]): boolean =>
  tools.some(r => r.agentId === undefined && r.tool === 'Skill' && /\bwhats-open\b/.test(String(r.input.skill ?? '')))

// A heading, a bold line or a line ending in a colon that says what waits on the owner.
const saysOpenList = (text: string): boolean =>
  ownProse(text)
    .split('\n')
    .some(l => (/^\s*#{1,6}\s+\S/.test(l) || /^\s*\*\*[^*]+\*\*:?\s*$/.test(l) || /:\s*$/.test(l)) && OPEN_LABEL.test(l))

export const isOpenListTurn = (t: Pick<Turn, 'prompt' | 'answer' | 'tools'>): boolean =>
  (t.prompt !== undefined && OPEN_ASK.test(askText(t.prompt))) || ranWhatsOpen(t.tools) || saysOpenList(t.answer)

// The reply's own prose with what may hold an id blanked: code spans, link URLs, bare URLs, Source: lines.
export const openListText = (text: string): string =>
  ownProse(text)
    .replace(/`[^`\n]*`/g, ' ')
    .replace(/\]\([^)\n]*\)/g, '] ')
    .replace(/<?https?:\/\/[^\s>)]+>?/g, ' ')
    .replace(/\bSources?:[^\n]*/gi, ' ')

export function findOpenIds(t: Turn): Hit | undefined {
  if (!isOpenListTurn(t)) return undefined
  const prose = openListText(t.answer)
  const ids = [...new Set([...prose.matchAll(ticketIdRx(S.tickets, 'g')), ...prose.matchAll(prNumberRx('g'))].map(m => m[0].trim()))]
  if (ids.length === 0) return undefined
  return { check: 'open-ids', quote: ids.slice(0, 3).join(', '), detail: String(ids.length) }
}

export function checkTurn(t: Turn): Hit[] {
  return [
    findOpenIds(t),
    findBrainOnly(t),
    ...findClipboard(t),
    findRestartAsk(t.answer, t.tools.flatMap(r => r.said ?? []), t.prompt),
    findSaveOffer(t.answer),
    findOtherThreads(t),
    findMdFence(t.answer),
    findAskedAlready(t),
    findReask(t),
    findRetryDenied(t),
    findNoPush(t),
    findGreeting(t.answer),
    ...checkHabits(t),
  ].filter((h): h is Hit => h !== undefined)
}


// 4 and draft-receipt. Receipts: ship.py's <receiptsDir>/<sha>.json, `{ sha, file, kind, at, checks }`,
// keyed on the sha256 of the shipped file's bytes (core/scripts/checks/SCHEMA.md § Logic).
export type ReceiptFs = {
  read: (path: string) => Promise<string | undefined>
  list: (path: string) => Promise<{ name: string; mtimeMs: number }[]>
}

const shipReceipt = async (fs: ReceiptFs, dir: string, sha: string): Promise<Record<string, unknown> | undefined> => {
  const raw = await fs.read(`${dir}/${sha}.json`)
  if (raw === undefined) return undefined
  try {
    const d = JSON.parse(raw) as Record<string, unknown>
    return d && typeof d === 'object' && d.sha === sha ? d : undefined
  } catch {
    return undefined
  }
}

const receiptOk = async (fs: ReceiptFs, dir: string, sha: string): Promise<boolean> => (await shipReceipt(fs, dir, sha)) !== undefined

const joinPath = (root: string, rel: string): string =>
  /^([A-Za-z]:)?\//.test(rel) ? rel : `${root.replace(/\/+$/, '')}/${rel.replace(/^\.?\//, '')}`

// Whether a receipt covers this block: its exact text (with or without a final newline), or a
// section of a file one of the TEXT_SCAN newest receipts names, when that file's current sha still matches.
export async function hasReceipt(fs: ReceiptFs, dir: string, block: string, brainRoot = S.brainRoot): Promise<boolean> {
  for (const t of [block, `${block}\n`]) if (await receiptOk(fs, dir, await sha256Hex(t))) return true
  if (brainRoot === '') return false
  const want = normDraft(block)
  const ships = (await fs.list(dir))
    .filter(e => /^[0-9a-f]{64}\.json$/.test(e.name))
    .sort((a, b) => b.mtimeMs - a.mtimeMs)
    .slice(0, TEXT_SCAN)
  for (const c of ships) {
    const r = await shipReceipt(fs, dir, c.name.slice(0, 64))
    if (r === undefined || typeof r.file !== 'string') continue
    const body = await fs.read(joinPath(brainRoot, r.file))
    if (body === undefined || !normDraft(body).includes(want)) continue
    if ((await sha256Hex(body)) === r.sha) return true
  }
  return false
}

export async function findDeslop(text: string, fs: ReceiptFs, dir: string | undefined): Promise<Hit | undefined> {
  const blocks = findDeslopAsk(text)
  if (blocks.length === 0) return undefined
  const missing: string[] = []
  for (const b of blocks) if (dir === undefined || !(await hasReceipt(fs, dir, b))) missing.push(b)
  if (missing.length === 0) return undefined
  return { check: 'deslop', quote: clip(missing[0]!.split('\n').find(l => l.trim() !== '') ?? '', 50), detail: String(missing.length) }
}

// draft-receipt: the reply shows text from a drafts/ file whose current sha has no ship.py
// receipt ('quote'), or offers two or more text blocks for a pick with no receipt for each
// ('pick'). The drafts files read: those this turn's calls touched and those the reply names.
const PICK_ASK = /\b(?:which (?:one|version|wording|option)|pick|prefer|choose|go with|A or B|option [A-H1-9])\b/i
const draftPathRx = (): RegExp =>
  new RegExp(String.raw`(?:^|[\s` + '`' + String.raw`(\[])((?:[A-Za-z]:)?(?:[\w.~-]*/)*` + escapeRx(S.draftsDir) + String.raw`/[\w./-]+\.(?:md|txt))`, 'g')

export function draftFiles(t: Pick<Turn, 'answer' | 'tools'>): string[] {
  const out = new Set<string>()
  for (const r of t.tools) {
    if (!/^(Read|Edit|Write|MultiEdit)$/.test(r.tool) || r.ok === false) continue
    const p = pathOf(r)
    if (p !== '' && isDraftPath(p)) out.add(p)
  }
  for (const m of stripFences(t.answer).matchAll(draftPathRx())) out.add(m[1]!)
  return [...out].map(p => joinPath(S.brainRoot, p))
}

export async function findDraftReceipt(t: Turn, fs: ReceiptFs, dir: string | undefined): Promise<Hit | undefined> {
  const blocks = outboundBlocks(t.answer)
  if (blocks.length === 0 || dir === undefined) return undefined
  for (const file of draftFiles(t)) {
    const body = await fs.read(file)
    if (body === undefined) continue
    const have = normDraft(body)
    const quoted = blocks.filter(b => have.includes(normDraft(b)))
    if (quoted.length === 0) continue
    if (await receiptOk(fs, dir, await sha256Hex(body))) continue
    // A receipt that covers the text shown (hasReceipt) covers it too.
    let covered = true
    for (const b of quoted) if (!(await hasReceipt(fs, dir, b))) covered = false
    if (covered) continue
    return { check: 'draft-receipt', quote: S.brainRoot !== '' && file.startsWith(`${S.brainRoot}/`) ? file.slice(S.brainRoot.length + 1) : file, detail: 'quote' }
  }
  const ask = lines(ownProse(t.answer)).slice(-3).some(l => /\?\s*$/.test(l) && PICK_ASK.test(l))
  if (blocks.length < 2 || !ask) return undefined
  const missing: string[] = []
  for (const b of blocks) if (!(await hasReceipt(fs, dir, b))) missing.push(b)
  if (missing.length === 0) return undefined
  return { check: 'draft-receipt', quote: clip(lines(missing[0]!)[0] ?? '', 50), detail: 'pick' }
}

export const key = (h: Hit) => `${h.check}\u0000${h.quote}`

// Drops hits whose check caught the same quote on the previous reply.
export const freshHits = (hits: readonly Hit[], previous: ReadonlySet<string>): Hit[] =>
  hits.filter(h => !previous.has(key(h)))
