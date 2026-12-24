// Whether a prompt of the owner's is a multi-part ask, so the fan-out gate is worth its line.
// A plain text heuristic, no model call. A prompt counts as multi-part when it holds any of:
//   - 2+ asks: list items (numbered or bulleted lines), or sentences and lines that end in "?"
//     or open with an ask verb;
//   - 2+ distinct files named (a path or a file name with an extension);
//   - 2+ distinct pulls named (chat, tickets, meeting notes, video calls, Drive, mail, session
//     the prod DB, Notion, Figma, Sheets, calendar);
//   - one broad ask: an ask verb plus a scope word or a count of 3+ items (all, every, each,
//     whole, entire, across, everything, the brain, the memory, skills, customers, competitors;
//     "each" and "every" inside a question do not count).
// Narrow one-line asks stay quiet, so the gate does not ride on every prompt.

const ASK_VERB = new RegExp(
  '^(?:please\\s+|and\\s+|also\\s+|then\\s+|now\\s+)*(?:add|archive|audit|build|change|check|clean|compare|create|cut|deslop|draft|find|fix|look|list|make|merge|move|open|prep|prepare|publish|pull|push|read|redesign|remove|rename|research|review|rewrite|run|save|search|send|show|stress|summari[sz]e|test|tighten|update|write)\\b',
  'i',
)

const LIST_ITEM = /^\s*(?:\d+[.)]|[*+-])\s+\S/

// A path with a slash, or a bare name with a file extension.
const FILE = /(?:[\w.~-]+\/)+[\w.-]+|\b[\w-]+\.(?:md|ts|tsx|js|mjs|py|sh|ps1|json|jsonl|html?|csv|sql|ya?ml|txt|pdf|pptx|docx|xlsx)\b/gi

const PULLS: readonly [string, RegExp][] = [
  ['slack', /\bslack\b/i],
  ['linear', /\blinear\b/i],
  ['granola', /\bgranola\b/i],
  ['zoom', /\bzoom\b/i],
  ['drive', /\b(?:google\s+)?drive\b|\bgoogle\s+docs?\b/i],
  ['gmail', /\bg?mail\b|\binbox\b/i],
  ['prod', /\bprod(?:uction)?\s+(?:db|database)\b|\bpsql\b/i],
  ['notion', /\bnotion\b/i],
  ['figma', /\bfigma\b/i],
  ['sheets', /\bsheets?\b|\bspreadsheets?\b/i],
  ['calendar', /\bcalendar\b/i],
]

// URLs are neither files nor asks; drop them before counting.
const stripUrls = (s: string) => s.replace(/https?:\/\/\S+/g, ' ')

export function askCount(prompt: string): number {
  const lines = stripUrls(prompt).split('\n').map(l => l.trim()).filter(l => l !== '')
  let asks = 0
  for (const line of lines) {
    if (LIST_ITEM.test(line)) {
      asks++
      continue
    }
    const parts = line.split(/(?<=[.?!;])\s+/).map(p => p.trim()).filter(p => p !== '')
    for (const p of parts) if (/\?$/.test(p) || ASK_VERB.test(p)) asks++
  }
  return asks
}

export function fileCount(prompt: string): number {
  const found = new Set((stripUrls(prompt).match(FILE) ?? []).map(f => f.toLowerCase().replace(/[.,;:]+$/, '')))
  return found.size
}

export function pullCount(prompt: string): number {
  const text = stripUrls(prompt)
  return PULLS.filter(([, re]) => re.test(text)).length
}

// Any ask verb counts, not only sweep verbs: "fix every link" and "merge the 9 competitor files"
// split as well as "audit the brain".
const BROAD_VERB = /\b(?:add|archive|audit|build|change|check|clean\s*up|clean|clone|compare|convert|create|cut|deslop|draft|find|fix|go\s+(?:over|through)|look|list|make|merge|migrate|move|prep|prepare|publish|pull|read|redesign|remove|rename|research|review|rewrite|run|scan|search|stress|summari[sz]e|sweep|test|tighten|update|verify|write|analy[sz]e)\w*\b/i

const SCOPE = /\b(?:all|every|each|whole|entire|across|everything|everyone|one\s+by\s+one|the\s+brain|(?:the\s+)?memor(?:y|ies)|skills|mods|rules|customers|competitors|accounts|prospects|projects|tickets|issues|clones|prototypes|files|pages|slides|decks|transcripts|meetings|sources|links|findings)\b/i

// A count of 3 or more things ("the 9 drafts", "12 tickets"), or "these" / "those" before a
// plural, is a scope too. Time and size words ("in 10 minutes", "200 words") are not items.
const COUNT_SCOPE = /\b(?:[3-9]|\d{2,})\s+(?!(?:seconds?|minutes?|mins?|hours?|days?|weeks?|months?|years?|words?|lines?|chars?|characters?|percent|pm|am)\b)(?:[a-z][\w-]*\s+)?[a-z][\w-]*s\b|\b(?:these|those)\s+(?:[\w-]+\s+)?[a-z][\w-]*s\b/i

// "each" and "every" inside a question are not a broad ask ("did you check every skill?"). A question is a sentence ending in
// "?"; a request worded as one ("can you check every skill?") still counts.
const QUESTION_SCOPE = /\b(?:each|every)\b/gi
const REQUEST = /^(?:please\s+)?(?:can|could|would|will)\s+you\b/i

const scopeText = (text: string): string =>
  text
    .split('\n')
    .flatMap(l => l.split(/(?<=[.?!;])\s+/))
    .map(p => p.trim())
    .map(p => (/\?$/.test(p) && !REQUEST.test(p) ? p.replace(QUESTION_SCOPE, ' ') : p))
    .join('\n')

// One sentence that still splits into many parallel pieces ("audit the brain", "check every skill").
export function isBroad(prompt: string): boolean {
  const text = stripUrls(prompt)
  const scoped = scopeText(text)
  return BROAD_VERB.test(text) && (SCOPE.test(scoped) || COUNT_SCOPE.test(scoped))
}

export function isMultiPart(prompt: string): boolean {
  return askCount(prompt) >= 2 || fileCount(prompt) >= 2 || pullCount(prompt) >= 2 || isBroad(prompt)
}

// A prompt made only of plain questions ("what is open? who owns it?") asks for an answer, not
// work: no list item, no ask verb, no request worded as a question ("can you ...?"), no broad ask.
export function onlyQuestions(prompt: string): boolean {
  if (isBroad(prompt)) return false
  const lines = stripUrls(prompt).split('\n').map(l => l.trim()).filter(l => l !== '')
  let questions = 0
  for (const line of lines) {
    if (LIST_ITEM.test(line)) return false
    const parts = line.split(/(?<=[.?!;])\s+/).map(p => p.trim()).filter(p => p !== '')
    for (const p of parts) {
      if (ASK_VERB.test(p) || REQUEST.test(p)) return false
      if (/\?$/.test(p)) questions++
    }
  }
  return questions > 0
}

/** A multi-part ask that is work, so the fan-out note is worth its line. */
export const isMultiPartWork = (prompt: string): boolean => isMultiPart(prompt) && !onlyQuestions(prompt)
