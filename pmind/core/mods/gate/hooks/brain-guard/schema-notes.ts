// Shape warns on brain notes: contributions, 1:1 agendas and meeting summaries. Never blocks.
// - knowledge/org/contributions § Contributions and retro input: knowledge/org/contributions.md lines say what the owner did; no who
//   asked, no which dev, few dates, verbs of doing.
// - rules/meetings § One-on-one agendas: a 1:1 agenda has three buckets: what I need from them, what they need
//   from me, my questions.
// - knowledge/org/meeting-summary-template § Meeting summaries: three flat lists, 2 to 3 points discussed, never grouped by team.

import { brainName, gateKeys, owner, quoteNote, ruleNote } from '../data'
import { strings } from '../shared/brain-config'
import { escapeRx as esc } from '../shared/checks'

const str = (v: unknown): string => (typeof v === 'string' ? v : '')
const inBrain = (p: string, tail = ''): boolean => brainName() !== '' && new RegExp(`/${esc(brainName())}/${tail}`, 'i').test(p)

export const isContributions = (p: string): boolean => /\/knowledge\/org\/contributions\.md$/i.test(p)
export const isOneOnOneAgenda = (p: string): boolean =>
  inBrain(p) && /agenda/i.test(p) && /1on1|1-on-1|one-on-one|(?<!\d)1-1(?!\d)/i.test(p) && /\.md$/i.test(p)

const WHO_ASKED = /\b[A-Z][a-z]+(?:'s)? (?:asks?|asked|requested)\b|\b(?:asked|requested) by [A-Z][a-z]+\b|\b[A-Z][a-z]+ pushed\b/
const TALK_VERB = /\b(set (?:the )?direction|told|advised|talked about|discussed)\b/i
const DATE = /\b\d{4}-\d{2}-\d{2}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}\b/g

// The text a write adds: Write content, Edit new_string, MultiEdit edits' new_string.
export const addedText = (input: Record<string, unknown>): string =>
  [input.content, input.new_string, ...(Array.isArray(input.edits) ? input.edits.map(e => (e as Record<string, unknown>).new_string) : [])]
    .map(str)
    .join('\n')

export function contributionsProblems(added: string): string[] {
  const out: string[] = []
  for (const line of added.split('\n')) {
    if (!/^\s*([*+-]|\d+[.)])\s+\S/.test(line)) continue
    const l = line.replace(/\[[^\]]*\]\([^)]*\)/g, ' ')
    const who = WHO_ASKED.exec(l)
    if (who) out.push(`"${who[0]}": drop who asked and which dev did it`)
    const talk = TALK_VERB.exec(l)
    if (talk) out.push(`"${talk[0]}": name what ${owner()} did (built, wrote, ran, cut, redesigned), not what they talked about or set`)
    const dates = l.match(DATE) ?? []
    if (dates.length >= 3) out.push(`${dates.length} dates on one line: keep the few that carry meaning; the trail goes to contributions-detail.md`)
  }
  return [...new Set(out)].slice(0, 6)
}

export function agendaProblems(text: string): string[] {
  const missing: string[] = []
  if (!/need from (them|him|her|\w+)\b/i.test(text)) missing.push('What I need from them')
  if (!/need from me\b|\bI owe\b|\bowed\b/i.test(text)) missing.push('What they need from me')
  if (!/\bquestions?\b/i.test(text)) missing.push('My questions')
  return missing.length ? [`missing bucket(s): ${missing.join(', ')}; a 1:1 agenda is exactly the three buckets, in order`] : []
}

export function summaryProblems(text: string): string[] {
  if (!/^\s*(?:#{1,6}\s*|\*\*)?points discussed/im.test(text)) return []
  const out: string[] = []
  const after = text.slice(text.search(/points discussed/i)).split('\n').slice(1)
  let bullets = 0
  for (const l of after) {
    if (/^\s*(#{1,6}\s|\*\*[^*]+\*\*\s*:?\s*$)/.test(l) || /^\s*(decisions made|action items)\b/i.test(l)) break
    if (/^\s*([*+-]|\d+[.)])\s+\S/.test(l)) bullets++
  }
  if (bullets > 3) out.push(`${bullets} points discussed: keep 2 to 3, only what shapes the work`)
  const teams = strings(gateKeys().teams).map(esc)
  const team = teams.length ? new RegExp(String.raw`^\s*(?:#{1,6}\s+|\*\*)(${teams.join('|')})\b[^\n]*$`, 'm').exec(text) : null
  if (team) out.push(`points grouped under "${team[1]}": three flat lists, never grouped by team`)
  return out
}

export function noteShapeWarn(path: string, input: Record<string, unknown>, after: string): string | undefined {
  const name = brainName() ? path.replace(new RegExp(`^.*${esc(brainName())}/`, 'i'), '') : path
  if (isContributions(path)) {
    const p = contributionsProblems(addedText(input))
    if (p.length) return `schema-check: ${name}: ${p.join('; ')}${ruleNote('contributions')}.`
  }
  if (isOneOnOneAgenda(path)) {
    const p = agendaProblems(after)
    if (p.length) return `schema-check: ${name}: ${p.join('; ')}${ruleNote('one-on-one-agenda')}.`
  }
  if (inBrain(path, '(drafts|knowledge)/')) {
    const p = summaryProblems(after)
    if (p.length) return `schema-check: ${name}: ${p.join('; ')}${ruleNote('meeting-summary')}${quoteNote('meeting-summary')}.`
  }
  return undefined
}
