import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { gateKeys, ruleNote, testAccountRows } from '../data'
import { homeOf } from '../shared/brain-config'
import { fenceStep } from '../shared/checks'
import { DATA_DIR, kindOf, nativePath, norm, type Kind } from './paths'
import { toLf } from './edits'
export { DATA_DIR, kindOf, type Kind } from './paths'

// Shared data files (knowledge/product/shared-data-files-*/) carry history, its SQL and its known
// errors, and nothing personal. Rules: core/rules/data § Data files carry history and
// company/data.md § Test accounts to exclude. Checked on Write, Edit and MultiEdit of .csv, .sql and
// README.md under such a folder, on the file as it would be after the write:
//
// 1. No .xlsx there at all (Write of one, or a Bash command that names one there). CSV + README.md
//    is the format: "CSV + README.md with SQL".
// 2. The top README.md: a "Known errors" section,
//    and SQL only inside fenced blocks, so a reader can copy it whole.
// 3. A .csv or .sql needs the folder's top README.md to exist first.
// 4. No PII: emails, IPv4 addresses, 12-digit
//    AWS account ids, ARNs with an account number, phone numbers.
// 5. No data row names a test account from config testAccounts (company/data.md § Test accounts to
//    exclude). Rows are CSV lines and README table rows; SQL and prose may name them, since the SQL
//    must exclude them. No accounts configured: this check is off.
// 6. One folder per topic: a .csv or .sql sits in a topic folder, never at the top of the data folder.
// 7. Every README.md has a table (the contents table: "a README.md with the contents table").
// 8. The top README opens with what the data gives a newcomer and its insights, each with a number
//    and a file: a heading that names what it gives,
//    shows, its value or insights, before Known errors; each bullet under an insights or "shows"
//    heading carries a number and a file reference (1/01, or a .csv name). Exactly one Known errors
//    section, in the top README only. No "no SQL needed" as value.
// 9. A CSV never spans a data source break from config gate.data.sourceBreaks (company/data.md
//    § Data source breaks): when its path holds the break's files word, its rows' first dates sit
//    all before or all on or after the break's date. No breaks configured: this check is off.
//
// Emails inside a fenced ```sql block, and in a .sql file, are SQL filter literals (system@example.org),
// not PII, so the email check skips them; the other PII checks still read SQL.
//
// Denies on a PII or test account hit (checks 4 and 5); every other hit warns since 0.2.0. A check
// that fails to run denies (core/mods/README.md: guards fail closed), since it may have missed PII.

// One list, in hooks/data.ts (config testAccounts), so it cannot drift from company/data.md.
export const accountRows = (): ReadonlyArray<readonly [string, RegExp]> => testAccountRows().map(t => [t.name, t.match] as const)

const PII: ReadonlyArray<readonly [string, RegExp]> = [
  ['email address', /(?<![A-Za-z0-9._%+-])[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}/],
  ['ARN with an account number', /\barn:aws[a-z-]*:[a-z0-9-]+:[a-z0-9-]*:\d{12}:/i],
  ['AWS account id (12 digits)', /(?<![\w.-])\d{12}(?![\w.-])/],
  ['IPv4 address', /(?<![\d.])(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}(?![\d.])/],
  ['phone number', /(?<![\w-])(\+\d{1,3}[\s.-]?)?\(?\d{2,3}\)?[\s.-]\d{3,4}[\s.-]\d{4}(?![\w-])|(?<![\w-])\+\d{7,14}(?![\w-])/],
]

const LIST_ROW = /\btest\b|\bexclud|\binternal\b|\bfilter|\bminus\b|\bwithout\b|\bexcept\b|\bremoved?\b|\bdropp?(ed)?\b/i
// The lines outside fenced blocks, fence lines out too, line count kept: ``` inside ```` stays code.
const outsideFences = (lines: string[]): string[] => {
  let open: string | undefined
  return lines.map(l => {
    const was = open
    let mark: boolean
    ;[open, mark] = fenceStep(l, open)
    return mark || was !== undefined ? '' : l
  })
}
const SQL_LINE = /^\s*(select\s|with\s+\w+\s+as\s*\(|from\s+\w|where\s|(left\s+|inner\s+)?join\s+\w|group\s+by\s|order\s+by\s|insert\s+into\s|update\s+\w+\s+set\s)/i

// A row that describes the exclusion itself ("2 test accounts: AcmeSandbox ...") is not data. The
// account's own name ("Calendar Sync Test") and a status cell ("removed") say nothing about that.
const describesExclusion = (row: string): boolean => {
  const bare = accountRows().reduce((t, [, re]) => t.replace(new RegExp(re.source, 'gi'), ' '), row)
  const [first = '', ...rest] = bare.trim().replace(/^\|/, '').split('|').map(c => c.trim())
  return LIST_ROW.test([first, ...rest.filter(c => !/^\w+$/.test(c))].join(' | '))
}

type Hit = string

// The text with every fenced ```sql (or ~~~sql) block blanked, line count kept.
export const withoutSqlFences = (text: string): string => {
  let fence: string | undefined
  return text
    .split(/\r?\n/)
    .map(l => {
      const f = /^[ \t]*(`{3,}|~{3,})\s*(\S*)/.exec(l)
      if (fence === undefined) {
        if (f && /^sql$/i.test(f[2]!)) fence = f[1]
        return l
      }
      if (f && f[1]!.startsWith(fence) && f[2] === '') fence = undefined
      return fence === undefined ? l : ''
    })
    .join('\n')
}

export const findPii = (text: string, sql = false): Hit[] => {
  const out: Hit[] = []
  for (const [name, re] of PII) {
    const m = re.exec(name === 'email address' ? (sql ? '' : withoutSqlFences(text)) : text)
    if (m) out.push(`${name} ("${m[0].trim()}")`)
  }
  return out
}

// Data rows: every line of a CSV but its header; in markdown, table rows outside fences.
export const dataRows = (text: string, kind: 'csv' | 'md'): string[] => {
  const lines = text.split(/\r?\n/)
  if (kind === 'csv') return lines.slice(1).filter(l => l.trim() !== '')
  const rows: string[] = []
  for (const l of outsideFences(lines)) {
    if (/^\s*\|/.test(l) && !/^\s*\|[\s|:-]+\|?\s*$/.test(l) && !describesExclusion(l)) rows.push(l)
  }
  return rows
}

export const findTestAccounts = (rows: string[]): Hit[] => {
  const out: Hit[] = []
  for (const [name, re] of accountRows()) {
    const row = rows.find(r => re.test(r))
    if (row) out.push(`${name} (row: "${row.trim().slice(0, 80)}")`)
  }
  return out
}

export const unfencedSql = (text: string): string | undefined => {
  for (const l of outsideFences(text.split(/\r?\n/))) {
    if (SQL_LINE.test(l)) return l.trim().slice(0, 80)
  }
  return undefined
}

const KNOWN_ERRORS = /^#{1,6}[ \t]+known errors\b/gim

// Markdown headings outside fences, with their line index.
const headings = (lines: string[]): { i: number; level: number; text: string }[] => {
  const out: { i: number; level: number; text: string }[] = []
  outsideFences(lines).forEach((l, i) => {
    const h = /^(#{1,6})[ \t]+(.*)$/.exec(l)
    if (h) out.push({ i, level: h[1]!.length, text: h[2]!.trim() })
  })
  return out
}

const withoutFences = (text: string): string => outsideFences(text.split(/\r?\n/)).join('\n')

const OPENER = /\b(gives?|value|insights?|shows?|learnings?)\b/i
const INSIGHTS = /\b(insights?|shows?|learnings?)\b/i
const FILE_REF = /\b\d{1,2}\/\d{2}\b|\b\d{2} [^,()|\n]*?\.csv\b/g
export const NO_SQL_VALUE = /\bno\s+(sql|quer(y|ies))\s+(needed|required)\b/i

// What the top README lacks at its opening: a "what it gives" heading before Known errors, and a
// number plus a file reference on each insight bullet.
export function openerProblems(text: string): string[] {
  const lines = text.split(/\r?\n/)
  const hs = headings(lines)
  const ke = hs.find(h => /^known errors\b/i.test(h.text))
  const before = hs.filter(h => !ke || h.i < ke.i)
  const out: string[] = []
  if (!before.some(h => OPENER.test(h.text)))
    out.push('the top README does not open with what the data gives a newcomer and its insights (a "What this data gives you" or "What it shows" heading before Known errors)')
  for (const h of before.filter(h => INSIGHTS.test(h.text))) {
    const end = hs.find(n => n.i > h.i && n.level <= h.level)?.i ?? lines.length
    for (const l of lines.slice(h.i + 1, end)) {
      if (!/^\s*[-*] /.test(l)) continue
      const refs = l.match(FILE_REF) ?? []
      const rest = l.replace(FILE_REF, '').replace(/\b20\d\d-\d\d-\d\d\b/g, '')
      if (refs.length === 0 || !/\d/.test(rest)) out.push(`insight with no ${refs.length === 0 ? 'file reference (1/01 or a .csv name)' : 'number'}: "${l.trim().slice(0, 80)}"`)
    }
  }
  return out
}

/** A data source break (config gate.data.sourceBreaks): rows before `date` and rows on or after it
 *  come from different sources, so one series must not span it. `files`: a word the CSV's path
 *  holds (case-blind); `note`: what changed. */
export type SourceBreak = { date: string; files: string; note: string }

/** The configured breaks with a YYYY-MM-DD date and a files word; none set, the check is off. */
export function sourceBreaks(): SourceBreak[] {
  const raw = gateKeys().data?.sourceBreaks
  if (!Array.isArray(raw)) return []
  return raw.flatMap(b => {
    const r = (b ?? {}) as Record<string, unknown>
    const s = (k: string) => (typeof r[k] === 'string' ? (r[k] as string).trim() : '')
    return /^\d{4}-\d\d-\d\d$/.test(s('date')) && s('files') ? [{ date: s('date'), files: s('files'), note: s('note') }] : []
  })
}

// The first and last first-date of a CSV's rows when they span the break date.
export function spansBreak(text: string, date: string): [string, string] | undefined {
  const dates: string[] = []
  for (const r of dataRows(text, 'csv')) {
    const m = /\b\d{4}-\d\d-\d\d\b/.exec(r)
    if (m) dates.push(m[0])
  }
  if (dates.length === 0) return undefined
  dates.sort()
  return dates[0]! < date && dates[dates.length - 1]! >= date ? [dates[0]!, dates[dates.length - 1]!] : undefined
}

// Problems with a file's text after the write. `top`: the folder's top README, the one that holds
// the "Known errors" section (memory: 'One "Known errors" section in the top README').
export function check(kind: Exclude<Kind, 'xlsx'>, text: string, top = true, path = ''): Hit[] {
  const out: Hit[] = []
  const pii = findPii(text, kind === 'sql')
  if (pii.length > 0) out.push(`PII: ${pii.join(', ')}. Use a non-personal form (role, domain, "<Customer> user 1")`)
  if (kind !== 'sql') {
    const accounts = findTestAccounts(dataRows(text, kind === 'csv' ? 'csv' : 'md'))
    if (accounts.length > 0) out.push(`test account rows: ${accounts.join(', ')}. Filter the test accounts listed in company/data.md § Test accounts to exclude out of the data`)
  }
  if (kind !== 'readme' && top) out.push('a .csv or .sql sits at the top of the data folder; put it in its topic folder (one folder per topic)')
  if (kind === 'csv') {
    for (const br of sourceBreaks()) {
      if (!path.toLowerCase().includes(br.files.toLowerCase())) continue
      const span = spansBreak(text, br.date)
      if (span) out.push(`rows span the ${br.date} data source break${br.note ? ` (${br.note})` : ''}: ${span[0]} to ${span[1]}; start the series on ${br.date} or split it (company/data.md § Data source breaks)`)
    }
  }
  if (kind === 'readme') {
    const ke = (text.match(KNOWN_ERRORS) ?? []).length
    if (top && ke === 0) out.push('README.md has no "Known errors" section: what is wrong, which files, how to correct for it')
    if (top && ke > 1) out.push(`${ke} "Known errors" sections; keep one in the top README`)
    if (!top && ke > 0) out.push('a "Known errors" section in a topic README; the one Known errors section lives in the top README')
    if (top) out.push(...openerProblems(text))
    if (!/^\s*\|.*\|/m.test(withoutFences(text))) out.push('README.md has no table; list the files in a contents table')
    const nosql = NO_SQL_VALUE.exec(text)
    if (nosql) out.push(`"${nosql[0]}" is not value; say what the files give that a fresh SQL query cannot (past values, traps, why numbers moved)`)
    const sql = unfencedSql(text)
    if (sql !== undefined) out.push(`SQL outside a fenced block ("${sql}"); put every query in a \`\`\`sql block`)
  }
  return out
}

const deny = (path: string, hits: Hit[]) =>
  `DATA-HANDOFF: ${path} is a shared data file${ruleNote('shared-data-files')}. Fix before writing:\n- ${hits.join('\n- ')}`
const warning = (path: string, hits: Hit[]) =>
  `DATA-HANDOFF: ${path} is a shared data file${ruleNote('shared-data-files')}. The write ran; fix these in this run:\n- ${hits.join('\n- ')}`

// Since 0.2.0 (hard blocks only for sends, writes and private files) only PII
// and test account rows deny; every format hit (checks 1, 2, 3, 6, 7, 8 and 9 above) warns.
export const isPrivateHit = (h: Hit): boolean => h.startsWith('PII:') || h.startsWith('test account rows:')

// A result with warnings added to its additionalContext; a deny from below stays as it is.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const withWarns = (below: any, warns: string[]) =>
  !warns.length || below.deny !== undefined ? below : { ...below, additionalContext: [...(below.additionalContext ?? []), ...warns] }
export const DENY_XLSX = (path: string) =>
  `DATA-HANDOFF: no .xlsx in shared data files (${path}). The format is CSV per table plus README.md with the SQL in fenced blocks${ruleNote('shared-data-files')}.`
export const DENY_FAILED = 'DATA-HANDOFF: the shared data file check failed to run, so the write is denied.'

type Edit = { old_string?: unknown; new_string?: unknown; replace_all?: unknown }
// Matched in LF, as the Edit tool matches an LF old_string on a CRLF file (edits.ts).
const applyEdits = (text: string, edits: Edit[]): string => {
  let t = toLf(text)
  for (const ed of edits) {
    if (typeof ed.old_string !== 'string' || typeof ed.new_string !== 'string') throw new Error('edit is not strings')
    const from = toLf(ed.old_string)
    const to = toLf(ed.new_string)
    t = ed.replace_all === true ? t.split(from).join(to) : t.replace(from, () => to)
  }
  return t
}

const BASH_XLSX = /knowledge\/product\/shared-data-files-[^\s'"]*\.xlsx\b/i

// Registered by the merged register, chained with the other module's hook on 'classic.PreToolUse'.
export async function dataPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  if (tool === 'Bash' || tool === 'PowerShell') {
    const cmd = typeof call.command === 'string' ? call.command.replace(/\\/g, '/') : ''
    const m = BASH_XLSX.exec(cmd)
    return m ? withWarns(await next(e), [DENY_XLSX(m[0])]) : next(e)
  }
  if (tool !== 'Write' && tool !== 'Edit' && tool !== 'MultiEdit') return next(e)
  if (typeof call.file_path !== 'string') return next(e)
  const path = nativePath(norm(call.file_path, (await $.session.cwd()) ?? '/', await homeOf($)) ?? call.file_path)
  const k = kindOf(path)
  if (!k) return next(e)
  if (k.kind === 'xlsx') return withWarns(await next(e), [DENY_XLSX(call.file_path)])

  let text: string
  if (tool === 'Write') text = typeof call.content === 'string' ? call.content : ''
  else {
    const current = await $.fs.read(path)
    text = applyEdits(current, tool === 'Edit' ? [call as Edit] : ((call.edits as Edit[]) ?? []))
  }
  const hits = check(k.kind, text, k.top, path)
  if (k.kind !== 'readme' && !(await $.fs.exists(`${k.root}README.md`)))
    hits.push(`no README.md in ${k.root} yet; write it first (what the data gives a newcomer, Known errors, SQL in fenced blocks)`)
  const priv = hits.filter(isPrivateHit)
  if (priv.length) return { deny: deny(call.file_path, priv) }
  return withWarns(await next(e), hits.length ? [warning(call.file_path, hits)] : [])
}
export function dataPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return (next.called ? next(e) : { deny: DENY_FAILED })
}
