// The question checks: each AskUserQuestion dialog read before it opens and after it is answered.
// Every AskUserQuestion is read before it reaches the owner and the warns ride after the answer
// (never a deny); after the owner answers, the recommendation log (config
// paths.recommendationLog) is owed in the same turn, else a note rides on the next prompt.
//   a-or-b       no "type your own in Other" line
//   yes-no-ask   every option starts with Yes or No
//   second-ask   a second dialog this turn after one with fewer than 4 questions
//   ask-names    file paths or bare ticket ids in the question text
//   recommendation-log  a question answered this turn and the log not written
import { ticketIdRx } from './shared/tickets'
import { escapeRx } from './shared/checks'
import { S, ruleTag } from './settings'

export const OTHER_LINE = /type your own[\s\S]*\bother\b/i
const YES_NO_LABEL = /^\s*(yes|no|yep|nope|yeah|nah|y|n)\b/i

type Question = { question?: unknown; header?: unknown; options?: unknown }
type Option = { label?: unknown }

export const questionsOf = (call: Record<string, unknown>): Question[] => (Array.isArray(call.questions) ? (call.questions as Question[]) : [])

export const isYesNo = (options: Option[]): boolean =>
  options.length > 0 && options.every(o => typeof o.label === 'string' && YES_NO_LABEL.test(o.label))

const PATH = /(?<![\w/:.])(?:~|\.{1,2})?\/?(?:[\w.-]+\/)+[\w.-]+\.[A-Za-z]{1,5}\b|\b[\w-]+\.(?:md|ts|tsx|js|mjs|py|sh|json|csv|sql|ya?ml|html|txt|xlsx)\b/g

export function findPaths(text: string): string[] {
  const noUrls = text.replace(/\bhttps?:\/\/\S+/g, ' ')
  return [...new Set([...noUrls.matchAll(PATH)].map(m => m[0]))]
}

// Bare: no title next to it. A quoted title within 40 characters either side counts as named.
export function findBareTickets(text: string): string[] {
  const out: string[] = []
  for (const m of text.matchAll(ticketIdRx(S.tickets, 'g'))) {
    const i = m.index ?? 0
    const around = text.slice(Math.max(0, i - 40), i + m[0].length + 40)
    if (/["“”]/.test(around)) continue
    if (!out.includes(m[0])) out.push(m[0])
  }
  return out
}

export type AskWarn = { id: string; text: string }

export const WARN_OTHER = (q: string): AskWarn => ({
  id: 'a-or-b',
  text: `ASK-CHECK: the question "${q.slice(0, 80)}" does not point ${S.owner} to free text. End it with "Or type your own in Other"${ruleTag('a-or-b')}.`,
})
export const WARN_YES_NO = (q: string): AskWarn => ({
  id: 'yes-no-ask',
  text: `ASK-CHECK: "${q.slice(0, 80)}" is a Yes/No question. Give two or more named options (A vs B), each saying what it does, with your pick${ruleTag('yes-no-ask')}.`,
})
export const WARN_NAMES = (bits: string[]): AskWarn => ({
  id: 'ask-names',
  text: `ASK-CHECK: the question text names ${bits.join(' and ')}. ${S.owner} reads the question cold: say what the thing is in plain words, and name tickets by title${ruleTag('ask-names')}.`,
})
export const WARN_SECOND = (): AskWarn => ({
  id: 'second-ask',
  text: `ASK-CHECK: a question dialog with fewer than 4 questions already ran this turn. Batch up to 4 per dialog at the end; apply your pick and keep working${ruleTag('second-ask')}.`,
})
export const WARN_FAILED = 'ASK-CHECK: the question check failed to run, so this dialog was not checked for the Other line, Yes/No options or a second dialog this turn.'
export const noteLog = (): string =>
  `ASK-CHECK: ${S.owner} answered a question last turn and ${S.recommendationLog || 'the recommendation log'} was not written. Add the row now: date, decision, what you recommended, what they chose, match Y/N, their reason in their words (empty if none). The log stays in its file; do not mention it in the reply${ruleTag('recommendation-log')}.`

/** The path and ticket warn for a question set, or undefined when the text is plain words. */
export function warnFor(call: Record<string, unknown>): AskWarn | undefined {
  const bits: string[] = []
  for (const q of questionsOf(call)) {
    const text = typeof q.question === 'string' ? q.question : ''
    const paths = findPaths(text)
    const tickets = findBareTickets(text)
    if (paths.length > 0) bits.push(`file paths (${paths.slice(0, 3).join(', ')})`)
    if (tickets.length > 0) bits.push(`bare ticket ids (${tickets.slice(0, 3).join(', ')})`)
  }
  return bits.length === 0 ? undefined : WARN_NAMES([...new Set(bits)])
}

export const isSecondAsk = (prevCount: number | undefined): boolean => prevCount !== undefined && prevCount < 4

export function shapeWarns(call: Record<string, unknown>, isMain: boolean, prevCount: number | undefined): AskWarn[] {
  const out: AskWarn[] = []
  if (isMain && isSecondAsk(prevCount)) out.push(WARN_SECOND())
  for (const q of questionsOf(call)) {
    const text = typeof q.question === 'string' ? q.question : ''
    const options = Array.isArray(q.options) ? (q.options as Option[]) : []
    if (isYesNo(options)) out.push(WARN_YES_NO(text))
    if (!OTHER_LINE.test(text)) out.push(WARN_OTHER(text))
  }
  return out
}


/** A Write, Edit or shell write into the recommendation log (config paths.recommendationLog). */
export const writesLog = (call: Record<string, unknown>): boolean => {
  if (S.recommendationLog === '') return false
  const base = S.recommendationLog.replace(/\\/g, '/').split('/').pop()!
  const tail = new RegExp(`${escapeRx(S.recommendationLog.replace(/\\/g, '/'))}$`)
  const tool = String(call.tool)
  if ((tool === 'Write' || tool === 'Edit' || tool === 'MultiEdit') && typeof call.file_path === 'string') return tail.test(call.file_path.replace(/\\/g, '/'))
  if ((tool === 'Bash' || tool === 'PowerShell') && typeof call.command === 'string') {
    const c = call.command
    const redirect = new RegExp(`(?:>>?|\\btee\\b(?:\\s+-a)?)\\s*["']?[^\\s|;&"']*${escapeRx(base)}`)
    const op = /\bsed\s+-i|\bpython3?\b|\bpy\s+-3\b|\bAdd-Content\b|\bSet-Content\b|\bOut-File\b|\bac\s/i
    return redirect.test(c) || (c.includes(base) && op.test(c))
  }
  return false
}
