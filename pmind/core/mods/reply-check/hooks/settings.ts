// Every value reply-check reads from the brain: brain.config.json and the merged checks.json
// rows. No owner, team or company value sits in this mod's code: names, team keys, tool
// prefixes, folders and the owner-specific words of each turn check come from here. The hooks
// set it once per reply (configure); the pure checks read `S`. Defaults are empty: a check with
// no value to read does not fire.
import { type CheckRow, ruleOf } from './shared/checks'
import { checkRule, section, strings } from './shared/brain-config'
import { type TicketTable, ticketTable } from './shared/tickets'

export const MOD = 'reply-check'

export type Settings = {
  /** config owner.name; who the notes call the reader. */
  owner: string
  /** The brain root, absolute, forward slashes; '' when unknown. */
  brainRoot: string
  /** The brain root's top folders, for a relative markdown path (line-cite). */
  brainTop: ReadonlySet<string>
  /** config draftsDir. */
  draftsDir: string
  /** The ticket and PR id table, from config ticketPrefixes. */
  tickets: TicketTable
  /** config ticketTool.connectorPrefix. */
  ticketPrefix: string
  /** config chat.connectorPrefix. */
  chatPrefix: string
  /** The whole config, for isConfigSendTool and ruleOf. */
  config: Record<string, unknown>
  /** checks.json rows, merged. */
  rows: readonly CheckRow[]
  /** paths.recommendationLog, brain-relative. */
  recommendationLog: string
}

export const DEFAULTS: Settings = {
  owner: 'the owner',
  brainRoot: '',
  brainTop: new Set(),
  draftsDir: 'drafts',
  tickets: ticketTable([]),
  ticketPrefix: '',
  chatPrefix: '',
  config: {},
  rows: [],
  recommendationLog: '',
}

export let S: Settings = DEFAULTS

/** Sets the values the checks read. Tests call it with a made-up config. */
export function configure(over: Partial<Settings>): Settings {
  S = { ...DEFAULTS, ...over }
  return S
}

const clean = (v: unknown): string => (typeof v === 'string' && !v.includes('<') ? v.trim() : '')

/** The settings for one config and its rows. `brainTop`: the brain root's top folder names. */
export function settingsOf(
  config: Record<string, unknown>,
  rows: readonly CheckRow[],
  brainRoot: string,
  brainTop: readonly string[] = [],
): Settings {
  const owner = clean(section(config, 'owner').name) || DEFAULTS.owner
  return {
    owner,
    brainRoot: brainRoot.replace(/\\/g, '/').replace(/\/+$/, ''),
    brainTop: new Set(brainTop),
    draftsDir: clean(config.draftsDir).replace(/^\/+|\/+$/g, '') || 'drafts',
    tickets: ticketTable(config),
    ticketPrefix: clean(section(config, 'ticketTool').connectorPrefix),
    chatPrefix: clean(section(config, 'chat').connectorPrefix),
    config,
    rows,
    recommendationLog: clean(section(config, 'paths').recommendationLog),
  }
}

/** The first row of a check id, or undefined. */
export const rowOf = (id: string, group?: string): CheckRow | undefined =>
  S.rows.find(r => r.id === id && (group === undefined || (r.group ?? '') === group))

/** A check's rule home: config checks.<id>.rule, else its row's rule. */
export function ruleFor(id: string): string | undefined {
  const row = rowOf(id)
  if (row) return ruleOf(row, S.config) ?? undefined
  return checkRule(S.config, id)
}

/** A code row's params, merged over the rows of that id (first one wins per key). */
export function params(id: string): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const r of S.rows)
    if (r.id === id && r.params && typeof r.params === 'object')
      for (const [k, v] of Object.entries(r.params)) if (!(k in out)) out[k] = v
  return out
}

const rxCache = new Map<string, RegExp | null>()

/** A param read as a regex (a string, or a list of alternatives), or undefined when unset or bad. */
export function paramRx(id: string, key: string, flags = 'i'): RegExp | undefined {
  const v = params(id)[key]
  const src = typeof v === 'string' ? v : Array.isArray(v) ? strings(v).map(s => `(?:${s})`).join('|') : ''
  if (src === '') return undefined
  const k = `${flags}/${src}`
  if (!rxCache.has(k)) {
    try {
      rxCache.set(k, new RegExp(src, flags))
    } catch {
      rxCache.set(k, null)
    }
  }
  return rxCache.get(k) ?? undefined
}

/** A param read as a list of strings. */
export const paramList = (id: string, key: string): string[] => strings(params(id)[key])

/** "(rule: <file> § <section>)" for a note, or '' when the check has no rule home. */
export const ruleTag = (id: string): string => {
  const r = ruleFor(id)
  return r ? ` (rule ${r})` : ''
}
