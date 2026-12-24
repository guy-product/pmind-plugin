// One ticket id table for every check that reads ids: a bare ticket id in a reply, open ids, a
// push ask, a question's ids. One copy: core/mods/shared/tickets.ts, copied into each mod by
// core/scripts/sync_shared.py. The team keys come from brain.config.json `ticketPrefixes`.
//
// Ids count only under a real team key, so UTF-8, SHA-256, GPT-4 and ISO-8601 never fire. A
// project id counts with its team key (P-ACM-21) or without one (P-7). Each check keeps its
// own exclusions (links, code, quotes, Source: lines) and blanks them before matching.
//
// `ticketPrefixes` in the config is the shape core/scripts/make_config.py writes from COMPANY
// § Ticket prefixes, `{ "projects": ["P-ABC-"], "issues": ["ABC-"] }`: each issue prefix is a team
// key, and each project prefix adds its team key and gives the project prefix (the first one
// wins). Two older shapes still read: a list of team keys, and
// `{ "teamKeys": [...], "projectPrefix": "P", "maxDigits": 6 }`. No keys: no id ever matches.

export type TicketTable = {
  teamKeys: readonly string[]
  /** A project id's prefix: P-ACM-21, P-7. */
  projectPrefix: string
  /** Digits after the key, at most. */
  maxDigits: number
  /** A PR number: #123 (two digits or more, so a "#1" rank passes), PR 123, PR #123, PRs 12,
   *  pull request 123. */
  prNumber: string
}

export const PR_NUMBER = String.raw`(?<![\w&/#])#\d{2,6}(?![\w-])|\bPRs?\s*#?\d{1,6}\b|\b[Pp]ull requests?\s*#?\d{1,6}\b`
export const DEFAULT_PROJECT_PREFIX = 'P'
export const DEFAULT_MAX_DIGITS = 6

const KEY = /^[A-Z][A-Z0-9]{0,9}$/

const keysOf = (v: unknown): string[] =>
  Array.isArray(v) ? [...new Set(v.filter((k): k is string => typeof k === 'string').map(k => k.trim().toUpperCase()).filter(k => KEY.test(k)))] : []

const stringsOf = (v: unknown): string[] => (Array.isArray(v) ? v.filter((k): k is string => typeof k === 'string') : [])

/** make_config's `{projects, issues}`: "ABC-" is team key ABC; "P-ABC-" is project prefix P
 *  and team key ABC. */
function prefixesOf(r: Record<string, unknown>): { teamKeys: string[]; projectPrefix?: string } {
  const keys: string[] = stringsOf(r.issues).map(p => p.trim().replace(/-+$/, ''))
  let projectPrefix: string | undefined
  for (const p of stringsOf(r.projects)) {
    const m = /^([A-Za-z][A-Za-z0-9]*)-([A-Za-z][A-Za-z0-9]*)-?$/.exec(p.trim())
    if (!m) continue
    if (projectPrefix === undefined && KEY.test(m[1]!.toUpperCase())) projectPrefix = m[1]!.toUpperCase()
    keys.push(m[2]!)
  }
  return { teamKeys: keysOf(keys), projectPrefix }
}

/** The table from a config (the whole brain.config.json object) or its `ticketPrefixes` value. */
export function ticketTable(config: unknown): TicketTable {
  const obj = config !== null && typeof config === 'object' && !Array.isArray(config) ? (config as Record<string, unknown>) : undefined
  // The whole config holds `ticketPrefixes`; a bare table holds `issues` and `projects`, or
  // `teamKeys` (or `keys`).
  const bare = obj && ['teamKeys', 'keys', 'issues', 'projects'].some(k => k in obj)
  const raw = obj && !bare ? obj.ticketPrefixes : config
  let teamKeys: string[] = []
  let projectPrefix = DEFAULT_PROJECT_PREFIX
  let maxDigits = DEFAULT_MAX_DIGITS
  if (Array.isArray(raw)) teamKeys = keysOf(raw)
  else if (raw !== null && typeof raw === 'object') {
    const r = raw as Record<string, unknown>
    if ('issues' in r || 'projects' in r) {
      const p = prefixesOf(r)
      teamKeys = keysOf([...p.teamKeys, ...keysOf(r.teamKeys ?? r.keys)])
      if (p.projectPrefix) projectPrefix = p.projectPrefix
    } else teamKeys = keysOf(r.teamKeys ?? r.keys)
    if (typeof r.projectPrefix === 'string' && KEY.test(r.projectPrefix.trim())) projectPrefix = r.projectPrefix.trim()
    if (typeof r.maxDigits === 'number' && Number.isInteger(r.maxDigits) && r.maxDigits > 0) maxDigits = r.maxDigits
  }
  return { teamKeys, projectPrefix, maxDigits, prNumber: PR_NUMBER }
}

/** The id itself, unanchored, for embedding in a larger pattern. Never matches with no keys. */
export function ticketIdSource(t: TicketTable): string {
  if (t.teamKeys.length === 0) return '(?!)'
  const keys = t.teamKeys.join('|')
  const p = t.projectPrefix
  return `(?:${p}-(?:(?:${keys})-)?|(?:${keys})-)\\d{1,${t.maxDigits}}`
}

/** A standalone id: not inside a word, path, URL fragment or longer dashed name. */
export const ticketIdRx = (t: TicketTable, flags = ''): RegExp => new RegExp(`(?<![\\w/#.-])${ticketIdSource(t)}(?![\\w-])`, flags)

/** A PR number, as `PR_NUMBER`. */
export const prNumberRx = (flags = ''): RegExp => new RegExp(PR_NUMBER, flags)
