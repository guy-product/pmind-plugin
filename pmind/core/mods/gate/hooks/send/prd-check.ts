// The PRD checks on ticket project saves. The template's sections, in order, are the `## ` headings of the file config
// templates.prd names; optional, banned and ordered extras, aliases and the milestone and wording
// rules come from config gate.prd. No template file, and the header checks are off.
//   prd-headers    the template's sections in order, in config writing.prdHeaders case (template:
//                  any case; all caps; title case), never a banned name; under 3
//                  template headers asks (it may be the owner's verbatim text)
//   prd-content    an empty section, ticket ids or staffing in OPEN QUESTIONS, a share in
//                  SUCCESS METRIC, a persona USER STORY, or one whose last step misses config
//                  gate.prd.storyEnd (a regex; unset, that check is off)
//   prd-milestone  milestone names and size, platform lists
//   prd-wording    per-ticket wording rows (gate.prd.wording)
//   prd-verify     a full PRD save with no source-check, review or stress agent this session asks
//   meeting-summary  a summary saved to the ticket tool with over 3 points or grouped by team
// Every format and wording check warns; hard blocks are kept for sends, writes and private
// files. Only a check that cannot run denies, in prdPreToolUseCatch.
import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { strings } from '../shared/brain-config'
import { escapeRx as esc, fenceStep } from '../shared/checks'
import { config, data, gateKeys, owner, owners, quoteNote, ruleNote } from '../data'
import { ticketIdRx, ticketTable } from '../shared/tickets'
import { ticketRx } from './tools'

export const TAG = 'prd-check'
const msg = (id: string, text: string) => `${TAG} [${id}]: ${text}`

// ---------------------------------------------------------------------------------------------
// The template and its extras.

export type Template = { sections: string[]; optional: string[]; banned: string[]; order: string[]; rightAfter: Record<string, string>; alias: Record<string, string> }

/** The `## ` headings of a template file, upper case, in order. */
export function templateSections(text: string): string[] {
  const out: string[] = []
  let open: string | undefined
  let mark = false
  for (const line of text.split(/\r?\n/)) {
    ;[open, mark] = fenceStep(line, open)
    if (!mark && open === undefined) {
      const m = /^##\s+(.+?)\s*#*\s*$/.exec(line)
      if (m) out.push(m[1]!.trim().toUpperCase())
    }
  }
  return [...new Set(out)]
}

export function templateOf(sections: string[]): Template {
  const prd = gateKeys().prd ?? {}
  const up = (xs: unknown) => strings(xs).map(s => s.toUpperCase())
  const obj = (v: unknown): Record<string, string> =>
    v && typeof v === 'object' && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v as Record<string, unknown>).filter(([, x]) => typeof x === 'string').map(([k, x]) => [k.toUpperCase(), (x as string).toUpperCase()]))
      : {}
  const optional = up(prd.optional).filter(o => !sections.includes(o))
  const order = [...sections, ...up(prd.ordered).filter(o => !sections.includes(o))]
  return { sections, optional, banned: up(prd.banned), order, rightAfter: obj(prd.rightAfter), alias: obj(prd.alias) }
}

const TEMPLATES = new Map<string, string[]>()

/** The template's sections from config templates.prd, read once per file; [] when unset or unreadable. */
export async function loadTemplate($: Pick<EngineInterface, 'fs'>): Promise<Template> {
  const rel = typeof (config().templates as Record<string, unknown> | undefined)?.prd === 'string' ? ((config().templates as Record<string, string>).prd ?? '') : ''
  if (!rel) return templateOf([])
  const root = data().brainRoot
  const file = /^(?:[A-Za-z]:)?\//.test(rel) || !root ? rel : `${root}/${rel.replace(/^\/+/, '')}`
  let s = TEMPLATES.get(file)
  if (!s) {
    try {
      s = (await $.fs.exists(file)) ? templateSections(await $.fs.read(file)) : []
    } catch {
      s = []
    }
    TEMPLATES.set(file, s)
  }
  return templateOf(s)
}

export const MIN_TEMPLATE_HEADERS = 3

export type Header = { line: number; raw: string; upper: string; unknown?: boolean }

// A markdown heading (#, ##, ###) or a bold-only line: header markup, so its text must be a name.
export function isMarkedHeader(line: string): boolean {
  const t = line.trim()
  return /^#{1,3}\s+\S/.test(t) || /^(\*\*|__)(.+?)\1\s*:?\s*$/.test(t)
}

export function headerText(line: string): string | undefined {
  let t = line.trim()
  const h = /^#{1,3}\s+(.*?)\s*#*\s*$/.exec(t)
  if (h) t = h[1]!
  const b = /^(\*\*|__)(.+?)\1\s*:?\s*$/.exec(t)
  if (b) t = b[2]!
  t = t.trim().replace(/\s*:\s*$/, '').replace(/\s+/g, ' ')
  return t.length > 0 ? t : undefined
}

// Headers whose text matches a known or banned name, case-blind, plus any other markdown heading
// or bold-only line (marked unknown). Lines inside fenced code blocks are skipped.
export function findHeaders(text: string, tpl: Template): Header[] {
  const known = new Set([...tpl.sections, ...tpl.optional])
  const banned = new Set(tpl.banned)
  const out: Header[] = []
  let open: string | undefined
  let mark = false
  text.split(/\r?\n/).forEach((line, i) => {
    ;[open, mark] = fenceStep(line, open)
    if (mark || open !== undefined) return
    const raw = headerText(line)
    if (raw === undefined) return
    const upper = raw.toUpperCase()
    if (known.has(upper) || banned.has(upper)) out.push({ line: i + 1, raw, upper })
    else if (isMarkedHeader(line)) out.push({ line: i + 1, raw, upper, unknown: true })
  })
  return out
}

export type Verdict = { ask: string } | { warns: string[] } | undefined

const ruleText = (tpl: Template) => {
  const last = tpl.order[tpl.order.length - 1]
  const opt = tpl.optional
    .filter(o => !tpl.alias[o])
    .map(o => (tpl.rightAfter[o] ? `${o} (right after ${tpl.rightAfter[o]})` : o === last ? `${o} (last)` : o))
  const style = headerCase()
  const caps = style === 'template' ? '' : `, ${CASE_NAME[style]}`
  return `PRD template: ${tpl.sections.join(', ')}, in order${caps}${opt.length ? `; ${opt.join(', ')} optional` : ''}; other sections are fine${caps}${tpl.banned.length ? `; never ${tpl.banned.join(', ')}` : ''}${ruleNote('prd-headers')}.`
}

// The header case: config writing.prdHeaders, from PERSONAL.md § Writing taste, PRD headers.
// template (the default): any case passes; all caps and title case: every header in that case.
export type HeaderCase = 'template' | 'all caps' | 'title case'
const CASE_NAME: Record<HeaderCase, string> = { template: 'as in the template', 'all caps': 'ALL CAPS', 'title case': 'Title Case' }
export function headerCase(): HeaderCase {
  const w = config().writing as Record<string, unknown> | undefined
  const v = typeof w?.prdHeaders === 'string' ? w.prdHeaders.trim().toLowerCase() : ''
  return v === 'all caps' || v === 'title case' ? v : 'template'
}
const SMALL = new Set(['a', 'an', 'and', 'as', 'at', 'by', 'for', 'in', 'of', 'on', 'or', 'the', 'to', 'vs'])
export const titleCase = (s: string): string =>
  s.split(' ').map((w, i) => (i > 0 && SMALL.has(w.toLowerCase()) ? w.toLowerCase() : w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())).join(' ')
const inCase = (raw: string, style: HeaderCase): string => (style === 'all caps' ? raw.toUpperCase() : style === 'title case' ? titleCase(raw) : raw)

// Banned names and wrong case. New sections are fine, in the configured case.
function headerProblems(headers: Header[], tpl: Template): string[] {
  const p: string[] = []
  const style = headerCase()
  for (const h of headers) {
    const want = inCase(h.raw, style)
    if (tpl.banned.includes(h.upper)) p.push(`line ${h.line}: "${h.raw}" is not a PRD section; never add one`)
    else if (h.raw !== want) p.push(`line ${h.line}: header "${h.raw}" must be ${CASE_NAME[style]}: "${want}"`)
  }
  return p
}

function orderProblems(headers: Header[], tpl: Template): string[] {
  const canon = (u: string) => tpl.alias[u] ?? u
  const idx = (u: string) => tpl.order.indexOf(canon(u))
  const p: string[] = []
  const seen = new Set<string>()
  let last = -1
  headers.forEach((h, i) => {
    const at = idx(h.upper)
    if (at < 0) return
    if (seen.has(h.upper)) p.push(`line ${h.line}: ${h.upper} appears twice`)
    else if (at < last) p.push(`line ${h.line}: ${h.upper} is out of order (after ${tpl.order[last]})`)
    const before = tpl.rightAfter[canon(h.upper)]
    if (before && canon(headers[i - 1]?.upper ?? '') !== before) p.push(`line ${h.line}: ${h.upper} must come right after ${before}`)
    seen.add(h.upper)
    last = Math.max(last, at)
  })
  return p
}

const warn = (problems: string[], tpl: Template): Verdict => ({ warns: [msg('prd-headers', `${problems.join('; ')}. ${ruleText(tpl)}`)] })

// Full description text.
export function checkDescription(text: string, tpl: Template): Verdict {
  if (text.trim() === '' || !tpl.sections.length) return undefined
  const headers = findHeaders(text, tpl)
  const sections = new Set(headers.map(h => h.upper).filter(u => tpl.sections.includes(u)))
  if (sections.size < MIN_TEMPLATE_HEADERS) {
    const found = sections.size === 0 ? 'none' : [...sections].join(', ')
    return { ask: msg('prd-headers', `no PRD template found (template headers: ${found}); is this ${owners()} verbatim text? If not, use ${tpl.sections.join(', ')}${ruleNote('prd-headers')}.`) }
  }
  const problems = [...orderProblems(headers, tpl), ...headerProblems(headers, tpl)].sort((a, b) => Number(/\d+/.exec(a)![0]) - Number(/\d+/.exec(b)![0]))
  return problems.length > 0 ? warn(problems, tpl) : undefined
}

type PatchOp = { op?: unknown; new_string?: unknown; text?: unknown }

// Patch edits: the current description is not in the call, so order and the template count
// cannot be judged. The inserted text is still checked for banned and non-ALL-CAPS headers.
export function checkPatch(patch: unknown, tpl: Template): Verdict {
  if (!Array.isArray(patch)) throw new Error('patch is not an array')
  const problems: string[] = []
  patch.forEach((op: PatchOp, i) => {
    const t = typeof op?.new_string === 'string' ? op.new_string : typeof op?.text === 'string' ? op.text : ''
    if (t === '') return
    for (const p of headerProblems(findHeaders(t, tpl), tpl)) problems.push(`patch ${i + 1}, ${p}`)
  })
  return problems.length > 0 ? warn(problems, tpl) : undefined
}

// ---------------------------------------------------------------------------------------------
// Section content.

export type Result = { problems: string[]; warns: string[] }

const MARKUP_ONLY = /^\s*(?:\+\+\+.*|---+|\*\*\*+)\s*$/

// Body lines under each known header, keyed by the header's ALL-CAPS name.
export function sectionBodies(text: string, tpl: Template): Map<string, { line: number; body: string[] }> {
  const lines = text.split(/\r?\n/)
  const headers = findHeaders(text, tpl)
  const out = new Map<string, { line: number; body: string[] }>()
  headers.forEach((h, i) => {
    if (h.unknown) return // a section of its own: it ends the one above and is not judged
    const end = i + 1 < headers.length ? headers[i + 1]!.line - 1 : lines.length
    const body = lines.slice(h.line, end).filter(l => l.trim() !== '' && !MARKUP_ONLY.test(l))
    const name = tpl.alias[h.upper] ?? h.upper
    if (!out.has(name)) out.set(name, { line: h.line, body })
  })
  return out
}


export const WHO_WORK = /\bwho (?:builds|runs|owns|researches)\b/i
/** Config gate.prd.storyEnd as a case-blind regex, or undefined when unset or bad. */
export function storyEnd(): RegExp | undefined {
  const src = gateKeys().prd?.storyEnd
  if (typeof src !== 'string' || !src.trim()) return undefined
  try { return new RegExp(src, 'i') } catch { return undefined }
}
const bare = (l: string) => l.replace(/^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?/, '').trim()

// `full`: the text is the whole description, so an empty section is real.
export function contentProblems(text: string, full: boolean, tpl: Template): Result {
  const problems: string[] = []
  const warns: string[] = []
  const ticketId = ticketIdRx(ticketTable(config()))
  for (const [name, { line, body }] of sectionBodies(text, tpl)) {
    if (full && body.length === 0) problems.push(`line ${line}: ${name} is empty; drop the header or write the section`)
    if (name === 'OPEN QUESTIONS') {
      for (const l of body) {
        const id = ticketId.exec(l)
        if (id) problems.push(`OPEN QUESTIONS holds the ticket id ${id[0]} ("${l.trim()}"); no issue ids there`)
        if (WHO_WORK.test(l)) problems.push(`OPEN QUESTIONS asks who does the work ("${l.trim()}"); ask about the product or the build, not who staffs it`)
      }
    }
    if (name === 'SUCCESS METRIC') {
      for (const l of body) if (/%|\bshares?\b/i.test(l)) problems.push(`SUCCESS METRIC line "${l.trim()}" is a share or percent; write it as a count ("Number of <thing> per <period>")`)
    }
    if (name === 'USER STORY') {
      for (const l of body)
        if (/^as an?\b/i.test(bare(l))) problems.push(`USER STORY line "${l.trim()}" uses the "As a ..." persona template; write the steps one named customer took, ending at what the product does`)
      const last = body[body.length - 1]
      const end = storyEnd()
      if (end && last !== undefined && !end.test(last))
        warns.push(msg('prd-content', `the USER STORY's last step ("${last.trim()}") does not match the story end this company sets (${end.source}); end at that step, or with no such case on record, drop the section${ruleNote('prd-content')}.`))
    }
  }
  return { problems, warns }
}

/** gate.prd.wording rows for this ticket: one problem per line hit. `strip` (a regex) removes those
 *  names from the line before the match; `skip` (a regex, with the row's flags) skips a line that
 *  matches it. */
export function wordingProblems(target: string, text: string): string[] {
  const rows = (gateKeys().prd?.wording ?? []).filter(r => r && typeof r.pattern === 'string' && String(r.target ?? '').trim().toLowerCase() === target.trim().toLowerCase())
  const p: string[] = []
  text.split(/\r?\n/).forEach((l, i) => {
    for (const r of rows) {
      const flags = typeof r.flags === 'string' ? r.flags.replace(/[^imsu]/g, '') : 'i'
      try {
        if (typeof r.skip === 'string' && r.skip && new RegExp(r.skip, flags).test(l)) continue
        const line = typeof r.strip === 'string' && r.strip ? l.replace(new RegExp(r.strip, 'g'), '') : l
        if (new RegExp(r.pattern!, flags).test(line)) p.push(`line ${i + 1}: ${r.message ?? r.pattern}`)
      } catch {
        // a bad row checks nothing
      }
    }
  })
  return p
}
export const hasWording = (target: string): boolean =>
  (gateKeys().prd?.wording ?? []).some(r => String(r?.target ?? '').trim().toLowerCase() === target.trim().toLowerCase() && target.trim() !== '')

// [field, text] for each prose field and patch insert in the call.
function proseOf(call: Record<string, unknown>, fields: string[]): [string, string][] {
  const out: [string, string][] = []
  for (const f of fields) {
    const v = call[f]
    if (typeof v === 'string' && v.trim() !== '') out.push([f, v])
  }
  if (Array.isArray(call.patch))
    call.patch.forEach((op: PatchOp, i) => {
      const t = typeof op?.new_string === 'string' ? op.new_string : typeof op?.text === 'string' ? op.text : ''
      if (t !== '') out.push([`patch ${i + 1}`, t])
    })
  return out
}

// Milestones: names per gate.prd.milestoneName, never a banned name; text stands alone (no "the
// list", "above", "below" pointing into the project page).
export const POINTER = /\b(?:the list|above|below)\b/i
export function milestoneProblems(call: Record<string, unknown>): string[] {
  const prd = gateKeys().prd ?? {}
  const p: string[] = []
  const name = typeof call.name === 'string' ? call.name : undefined
  if (name !== undefined) {
    const banned = strings(prd.milestoneBanned).find(b => name.toLowerCase().includes(b.toLowerCase()))
    let pat: RegExp | undefined
    try {
      pat = typeof prd.milestoneName === 'string' && prd.milestoneName ? new RegExp(prd.milestoneName) : undefined
    } catch {
      pat = undefined
    }
    if (banned) p.push(`milestone name "${name}": never "${banned}"; use a name like "M1: <outcome>" in time order`)
    else if (pat && !pat.test(name)) p.push(`milestone name "${name}" must match ${pat.source} (for example "M1: Research")`)
  }
  for (const [field, t] of proseOf(call, ['name', 'description'])) {
    const m = POINTER.exec(t)
    if (m) p.push(`milestone ${field} says "${m[0]}"; a milestone line stands alone, so name the thing instead of pointing at the project page`)
  }
  return p
}

export type Judged = { ask: string; warns?: string[] } | { warns: string[] } | undefined

export function judge(call: Record<string, unknown>, tpl: Template): Judged {
  const tool = String(call.tool)
  const rx = ticketRx()
  // A milestone's id is its own; the project it belongs to is `project`, so the wording rows key on that.
  const target = rx.milestone.test(tool)
    ? typeof call.project === 'string' ? call.project : ''
    : typeof call.id === 'string' ? call.id : typeof call.project === 'string' ? call.project : ''
  const wording = hasWording(target)
  if (rx.milestone.test(tool)) {
    const p = milestoneProblems(call).map(x => ['prd-milestone', x] as const)
    const w = wording ? proseOf(call, ['name', 'description']).flatMap(([f, t]) => wordingProblems(target, t).map(x => `${f} ${x}`)) : []
    const out = [...(p.length ? [msg('prd-milestone', `${p.map(x => x[1]).join('; ')}${ruleNote('prd-milestone')}.`)] : []), ...(w.length ? [msg('prd-wording', `${w.join('; ')}${ruleNote('prd-wording')}.`)] : [])]
    return out.length ? { warns: out } : undefined
  }
  const extra: string[] = []
  const wordHits: string[] = []
  const warns: string[] = []
  if (wording) for (const [f, t] of proseOf(call, ['name', 'summary', 'description'])) wordHits.push(...wordingProblems(target, t).map(x => `${f} ${x}`))
  let base: Verdict
  const d = call.description
  if (d !== undefined && d !== null) {
    if (typeof d !== 'string') throw new Error('description is not a string')
    base = checkDescription(d, tpl)
    const c = contentProblems(d, true, tpl)
    extra.push(...c.problems)
    warns.push(...c.warns)
  }
  if (!base && call.patch !== undefined && call.patch !== null) {
    base = checkPatch(call.patch, tpl)
    for (const [, t] of proseOf({ patch: call.patch }, [])) {
      const c = contentProblems(t, false, tpl)
      extra.push(...c.problems)
      warns.push(...c.warns)
    }
  }
  const all = [
    ...(base && 'warns' in base ? base.warns : []),
    ...(extra.length ? [msg('prd-content', `${extra.join('; ')}${ruleNote('prd-content')}.`)] : []),
    ...(wordHits.length ? [msg('prd-wording', `${wordHits.join('; ')}${ruleNote('prd-wording')}.`)] : []),
    ...warns,
  ]
  if (base && 'ask' in base) return all.length ? { ...base, warns: all } : base
  return all.length ? { warns: all } : undefined
}

// ---------------------------------------------------------------------------------------------
// Milestone size, meeting summaries, the source check before a full PRD save.

export const MILESTONE_WORDS = 60
export const MILESTONE_LINES = 6
export const VERIFY_AGENT = /\b(verif\w*|sources?|backed|fact[- ]?check\w*|stress\w*|adversarial|review\w*)\b/i

const str = (v: unknown): string => (typeof v === 'string' ? v : '')
const words = (s: string): number => s.split(/\s+/).filter(w => /[\p{L}\p{N}]/u.test(w)).length

export function milestoneWarns(call: Record<string, unknown>): string[] {
  const out: string[] = []
  const d = str(call.description)
  const n = d.split('\n').filter(l => l.trim() !== '').length
  if (words(d) > MILESTONE_WORDS || n > MILESTONE_LINES)
    out.push(msg('prd-milestone', `milestone text runs ${words(d)} words on ${n} lines. A few lines each, only what is sure true and relevant; no setup, use-case or how lists${ruleNote('prd-milestone')}.${quoteNote('prd-milestone')}`))
  const names = strings(gateKeys().prd?.platforms)
  if (names.length) {
    const rx = new RegExp(`\\b(${names.map(esc).join('|')})\\b`, 'g')
    const plats = new Set((d.match(rx) ?? []).map(p => p.toLowerCase()))
    if (plats.size >= 3)
      out.push(msg('prd-milestone', `milestone lists ${plats.size} platforms (${[...plats].join(', ')}). Ask one or two questions about the use case as a whole, not a separate one for each${ruleNote('prd-milestone')}.`))
  }
  return out
}

export function summaryWarns(text: string): string[] {
  if (!/points discussed/i.test(text)) return []
  const out: string[] = []
  const after = text.slice(text.search(/points discussed/i)).split('\n').slice(1)
  let bullets = 0
  for (const l of after) {
    if (/^\s*(#{1,6}\s|\*\*[^*]+\*\*\s*$)/.test(l) || /^\s*(decisions made|action items)\b/i.test(l)) break
    if (/^\s*([*+-]|\d+[.)])\s+\S/.test(l)) bullets++
  }
  if (bullets > 3)
    out.push(msg('meeting-summary', `the summary has ${bullets} points discussed. Keep 2 to 3, only what shapes the work; design details and small UI calls are cut${ruleNote('meeting-summary')}.`))
  const teams = strings(gateKeys().teams).map(esc)
  const team = teams.length ? new RegExp(String.raw`^\s*(?:#{1,6}\s+|\*\*)(${teams.join('|')})\b[^\n]*$`, 'm').exec(text) : null
  if (team) out.push(msg('meeting-summary', `the summary groups points under "${team[1]}". Meeting summaries are three flat lists, never grouped by team${ruleNote('meeting-summary')}.${quoteNote('meeting-summary')}`))
  return out
}

/** A full PRD: a description holding at least 3 template sections (a patch or a short edit is not). */
export function isFullPrd(call: Record<string, unknown>, tpl: Template): boolean {
  if (!tpl.sections.length) return false
  const rx = new RegExp(String.raw`^\s*(?:#{1,3}\s*|\*\*)?(${tpl.sections.map(esc).join('|')})\b`, 'gim')
  return (str(call.description).match(rx) ?? []).length >= 3
}

export function prdVerifyAsk(call: Record<string, unknown>, verified: boolean, tpl: Template): string | undefined {
  if (verified || !isFullPrd(call, tpl)) return undefined
  return msg(
    'prd-verify',
    `no source check, review or stress agent ran this session for this PRD (one check covers one full PRD save), so no line of this PRD has been checked against its source. Save it anyway?${ruleNote('prd-verify')}${quoteNote('prd-verify')}`,
  )
}

export function milestoneSummaryWarns(call: Record<string, unknown>): string[] {
  const tool = String(call.tool)
  const rx = ticketRx()
  if (rx.milestone.test(tool)) return milestoneWarns(call)
  if (rx.doc.test(tool)) return summaryWarns(str(call.content))
  if (rx.project.test(tool)) return summaryWarns(str(call.description))
  return []
}

// Per module load: a source-check agent launched since the last full PRD save. The unlock resets
// after each full PRD save that runs, so each PRD needs its own check.
let verified = false

export async function prdToolCall($: EngineInterface, e: Parameters<HookOf<'tool.call'>>[1], next: Parameters<HookOf<'tool.call'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  if (/^(Agent|Task)$/.test(String(call.tool)) && VERIFY_AGENT.test(`${String(call.description ?? '')} ${String(call.subagent_type ?? '')}`)) verified = true
  if (!ticketRx().project.test(String(call.tool))) return next(e)
  const tpl = await loadTemplate($)
  if (!isFullPrd(call, tpl)) return next(e)
  const r = await next(e)
  // A denied or failed save keeps the unlock; a full PRD save that ran uses it up.
  if (r.deny === undefined && !r.isError) verified = false
  return r
}
export function prdToolCallCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'tool.call'>>>[1], next: Parameters<CatchHandler<HookOf<'tool.call'>>>[2]) {
  return next(e)
}

export async function prdPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  const rx = ticketRx()
  const doc = rx.doc.test(tool)
  const project = rx.project.test(tool)
  if (!project && !rx.milestone.test(tool) && !doc) return next(e)
  const tpl = await loadTemplate($)
  const v = doc ? undefined : judge(call, tpl)
  const warns = [...(v && 'warns' in v ? v.warns ?? [] : []), ...milestoneSummaryWarns(call)]
  const unverified = project ? prdVerifyAsk(call, verified, tpl) : undefined
  const ask = [v && 'ask' in v ? v.ask : undefined, unverified].filter((x): x is string => !!x).join(' ')
  if (ask) return warns.length ? { ask, additionalContext: warns } : { ask }
  if (!warns.length) return next(e)
  const below = await next(e)
  if (below.deny !== undefined) return below
  return { ...below, additionalContext: [...(below.additionalContext ?? []), ...warns] }
}
export function prdPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  if (next.called) return next(e)
  return { deny: msg('prd-headers', 'the PRD check could not run on this description, so the save is denied.') }
}
