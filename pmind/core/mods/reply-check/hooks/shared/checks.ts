import type { EngineInterface } from 'claude-code'

// The check library's TS reader: checks.json rows in, hits out (core/scripts/checks/SCHEMA.md).
// One copy: core/mods/shared/checks.ts, copied into each mod that lists it in hooks/shared.list.
// core/scripts/checks/lib.py is the Python twin; core/scripts/checks/parity.py runs both on one fixture
// and fails on any difference. Hooks read patterns here; they never shell out to Python for one.
//
//   const l = await loadOrHint($, MOD)                        // ./brain-config
//   const rows = checksFor(await loadChecks($, l), 'reply')
//   for (const h of runChecks(rows, answer, { place: 'reply', prompt, tools, config: l.config }))
//     await fire($, { mod: MOD, check: h.id, answer: fireAnswer(h.answer), rule: h.rule })
//
// No runtime import: node can run this file as is (type stripping), which the parity test does.

type $ = Pick<EngineInterface, 'fs'>

export type Place = 'reply' | 'ask' | 'ship' | 'send'
export type Answer = 'block' | 'ask' | 'warn' | 'report'
export type Scope = 'text' | 'nocode' | 'prose' | 'plain' | 'bullets'

export type CheckRow = {
  id: string
  group?: string
  tiers: Partial<Record<Place, Answer>>
  match: 'pattern' | 'words' | 'absent' | 'logic' | 'code'
  patterns?: string[]
  words?: string[]
  configWords?: string
  logic?: string
  params?: Record<string, unknown>
  in?: string
  flags?: string
  scope?: Scope
  unlessLine?: string
  whenPrompt?: string
  unlessPrompt?: string
  whenTool?: string
  unlessTool?: string
  minWords?: number
  whenConfig?: Record<string, string[]>
  unlessConfig?: Record<string, string[]>
  message: string
  rule: string | null
  noHome?: string
  source: string
  layer?: string
  [key: string]: unknown
}

export type CheckHit = {
  id: string
  group: string
  place: Place
  answer: Answer
  line: number
  match: string
  message: string
  rule: string | null
}

export type RunOpts = {
  place: Place
  prompt?: string
  tools?: readonly string[]
  config?: Record<string, unknown>
}

export const CHECKS_NAME = 'checks.json'
const PLACES: Record<string, readonly string[]> = {
  reply: ['block', 'warn'],
  ask: ['warn'],
  ship: ['block', 'warn', 'report'],
  send: ['block', 'ask', 'warn'],
}
const MATCHES = ['pattern', 'words', 'absent', 'logic', 'code']
const SCOPES = ['text', 'nocode', 'prose', 'plain', 'bullets']
const LOGIC_NAMES = ['bulletWords']
const REGEX_FIELDS = ['unlessLine', 'whenPrompt', 'unlessPrompt', 'whenTool', 'unlessTool'] as const
const MATCH_CUT = 80

const FENCE_OPEN = /^[ \t]*(`{3,}|~{3,})/
const INLINE_CODE = /`[^`\n]*`/g
const QUOTE_LINE = /^[ \t]*>/
const DOUBLE_QUOTED = /"[^"\n]*"|“[^”\n]*”/g
const SINGLE_QUOTED = /(^|[ \t\r\f\v(])'[^'\n]+'(?=[ \t\r\f\v.,;:!?)]|$)/g
const BULLET = /^[ \t]*(?:[*+\u2022\u25e6-]|[0-9]+[.)])[ \t]+/
const WORD = /[^ \t\n\r\f\v]+/g

export class RowError extends Error {}

const rxCache = new Map<string, RegExp>()
export function compileRx(src: string, flags = ''): RegExp {
  const f = [...new Set(flags.split(''))].filter(c => c === 'i' || c === 'u').sort().join('')
  const key = `${f}/${src}`
  let rx = rxCache.get(key)
  if (rx === undefined) {
    rx = new RegExp(src, f)
    rxCache.set(key, rx)
  }
  return rx
}

export const escapeRx = (word: string): string => word.replace(/([\\^$.|?*+()[\]{}])/g, '\\$1')
export const wordPattern = (word: string): string => `(?<![A-Za-z0-9])${escapeRx(word)}(?![A-Za-z0-9])`

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

/** The rows of a layer or merged checks.json, checked against the schema. Throws RowError. */
export function parseRows(data: unknown): CheckRow[] {
  const rows = isObj(data) ? data.checks : data
  if (!Array.isArray(rows)) throw new RowError('checks.json: no checks list')
  const seen = new Set<string>()
  rows.forEach((row: unknown, n) => {
    const where = `row ${n} (${isObj(row) ? String(row.id) : '?'})`
    if (!isObj(row)) throw new RowError(`${where}: not an object`)
    if (typeof row.id !== 'string' || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(row.id)) throw new RowError(`${where}: id must be lower-kebab`)
    const key = `${row.id}\u0000${typeof row.group === 'string' ? row.group : ''}`
    if (seen.has(key)) throw new RowError(`${where}: id and group twice`)
    seen.add(key)
    if (!isObj(row.tiers) || Object.keys(row.tiers).length === 0) throw new RowError(`${where}: tiers missing`)
    for (const [place, answer] of Object.entries(row.tiers))
      if (!(place in PLACES) || !PLACES[place]!.includes(String(answer))) throw new RowError(`${where}: tier ${place}: ${answer} not allowed`)
    if (!MATCHES.includes(String(row.match))) throw new RowError(`${where}: match ${row.match} not allowed`)
    const flags = row.flags ?? ''
    if (typeof flags !== 'string' || /[^iu]/.test(flags)) throw new RowError(`${where}: flags may be i and u only`)
    if (row.match === 'pattern' || row.match === 'absent') {
      const pats = row.patterns
      if (!Array.isArray(pats) || pats.length === 0 || !pats.every(p => typeof p === 'string' && p !== ''))
        throw new RowError(`${where}: patterns missing`)
      for (const p of pats as string[]) {
        try {
          compileRx(p, flags)
        } catch (err) {
          throw new RowError(`${where}: pattern ${p}: ${(err as Error).message}`)
        }
      }
    }
    if (row.match === 'words' && !(Array.isArray(row.words) && row.words.length > 0) && typeof row.configWords !== 'string')
      throw new RowError(`${where}: words or configWords missing`)
    if (row.match === 'logic' && !LOGIC_NAMES.includes(String(row.logic))) throw new RowError(`${where}: logic ${row.logic} unknown`)
    if (row.match === 'code' && typeof row.in !== 'string') throw new RowError(`${where}: code row names no mod or script in \`in\``)
    if (!SCOPES.includes(String(row.scope ?? 'prose'))) throw new RowError(`${where}: scope ${row.scope} not allowed`)
    for (const field of REGEX_FIELDS) {
      if (!(field in row)) continue
      try {
        compileRx(String(row[field]), flags)
      } catch (err) {
        throw new RowError(`${where}: ${field}: ${(err as Error).message}`)
      }
    }
    if ('minWords' in row && !Number.isInteger(row.minWords)) throw new RowError(`${where}: minWords must be an int`)
    for (const field of ['whenConfig', 'unlessConfig']) {
      if (!(field in row)) continue
      const wc = row[field]
      if (!isObj(wc) || Object.keys(wc).length === 0 || !Object.entries(wc).every(([k, v]) =>
        k !== '' && Array.isArray(v) && v.length > 0 && v.every(x => typeof x === 'string')))
        throw new RowError(`${where}: ${field} maps a dotted config key to a list of values`)
    }
    for (const field of ['message', 'source'])
      if (typeof row[field] !== 'string' || (row[field] as string).trim() === '') throw new RowError(`${where}: ${field} missing`)
    if (row.rule !== null && row.rule !== undefined && typeof row.rule !== 'string') throw new RowError(`${where}: rule must be a string or null`)
    if ((row.rule === null || row.rule === undefined) && typeof row.noHome !== 'string')
      throw new RowError(`${where}: a row with no rule says why in noHome`)
  })
  return rows as CheckRow[]
}

const loaded = new Map<string, CheckRow[]>()

/** The merged checks.json next to brain.config.json (`l.dir`, from ./brain-config loadOrHint).
 *  [] when it is missing or does not parse: a hook with no rows checks nothing. */
export async function loadChecks($: $, l: { dir?: string } | undefined): Promise<CheckRow[]> {
  if (!l || typeof l.dir !== 'string') return []
  const file = `${l.dir.replace(/\\/g, '/').replace(/\/+$/, '')}/${CHECKS_NAME}`
  const cached = loaded.get(file)
  if (cached) return cached
  try {
    if (!(await $.fs.exists(file))) return []
    const rows = parseRows(JSON.parse(await $.fs.read(file)))
    loaded.set(file, rows)
    return rows
  } catch {
    return []
  }
}

/** Why no row check runs when the merged file is missing or does not parse, for one hint; '' when it is fine. */
export async function checksHint($: $, l: { dir?: string }, mod: string): Promise<string> {
  const file = `${String(l.dir).replace(/\\/g, '/').replace(/\/+$/, '')}/${CHECKS_NAME}`
  try {
    if (await $.fs.exists(file)) {
      parseRows(JSON.parse(await $.fs.read(file)))
      return ''
    }
  } catch {
    return `${mod}: ${file} does not parse, so its checks are off. Run core/scripts/make_config.py.`
  }
  return `${mod}: no ${CHECKS_NAME} next to brain.config.json, so its checks are off. Run core/scripts/make_config.py.`
}

export const resetChecksCache = (): void => {
  loaded.clear()
}

export const checksFor = (rows: readonly CheckRow[], place: Place): CheckRow[] => rows.filter(r => isObj(r.tiers) && place in r.tiers)

export function ruleOf(row: Pick<CheckRow, 'id' | 'rule'>, config?: Record<string, unknown>): string | null {
  const checks = config && isObj(config.checks) ? config.checks : {}
  const c = checks[row.id]
  const rule = isObj(c) ? c.rule : undefined
  if (typeof rule === 'string' && rule.trim() !== '') return rule.trim()
  return row.rule ?? null
}

export const fireAnswer = (answer: Answer): 'block' | 'ask' | 'warn' | 'allow' => (answer === 'report' ? 'allow' : answer)

/** The fence mark open after this line, undefined outside a fence; and whether the line is a fence line. */
export function fenceStep(line: string, open: string | undefined): [string | undefined, boolean] {
  if (open === undefined) {
    const m = FENCE_OPEN.exec(line)
    return m ? [m[1], true] : [undefined, false]
  }
  // a fence closes on the same mark, as long as the opening one or longer (a CRLF file keeps its CR)
  return new RegExp(`^[ \\t]*${escapeRx(open)}${escapeRx(open[0]!)}*[ \\t]*\\r?$`).test(line) ? [undefined, true] : [open, false]
}

function blankFences(lines: string[]): string[] {
  let open: string | undefined
  return lines.map(line => {
    const [next, mark] = fenceStep(line, open)
    const code = mark || open !== undefined
    open = next
    return code ? '' : line
  })
}

/** The text's lines for a scope, one per original line; a removed line is ''. */
export function scopedLines(text: string, scope: Scope = 'prose'): string[] {
  let lines = text.split('\n')
  if (scope === 'text') return lines
  lines = blankFences(lines).map(l => l.replace(INLINE_CODE, ' '))
  if (scope === 'nocode') return lines
  lines = lines.map(l => (QUOTE_LINE.test(l) ? '' : l))
  if (scope === 'plain') lines = lines.map(l => l.replace(DOUBLE_QUOTED, ' ').replace(SINGLE_QUOTED, '$1 '))
  if (scope === 'bullets') lines = lines.map(l => (BULLET.test(l) ? l : ''))
  return lines
}

export const wordCount = (lines: readonly string[]): number => lines.reduce((n, l) => n + (l.match(WORD) ?? []).length, 0)

const anyLine = (rx: RegExp, lines: readonly string[]): boolean => lines.some(l => rx.test(l))

function configPath(config: Record<string, unknown> | undefined, dotted: string): string[] {
  let cur: unknown[] = [config ?? {}]
  for (const part of dotted.split('.')) {
    const next: unknown[] = []
    for (const c of cur) {
      if (Array.isArray(c)) next.push(...c.filter(isObj).map(x => x[part]))
      else if (isObj(c)) next.push(c[part])
    }
    cur = next
  }
  const out: string[] = []
  for (const c of cur) {
    if (Array.isArray(c)) out.push(...c.filter((x): x is string => typeof x === 'string' && x !== ''))
    else if (typeof c === 'string' && c !== '') out.push(c)
  }
  return out
}

/** The config value at a dotted key as a lower-case string ("true"/"false" for a bool), or undefined. */
export function configValue(config: Record<string, unknown> | undefined, dotted: string): string | undefined {
  let cur: unknown = config ?? {}
  for (const part of dotted.split('.')) {
    if (!isObj(cur)) return undefined
    cur = cur[part]
  }
  if (typeof cur === 'boolean') return cur ? 'true' : 'false'
  if (typeof cur === 'number') return String(cur)
  return typeof cur === 'string' && cur.trim() !== '' ? cur.trim().toLowerCase() : undefined
}

/** False when the row's whenConfig names a value the config does not hold (a missing value never
 *  matches), or its unlessConfig names one it does hold (a missing value never matches either). */
export function configAllows(row: Pick<CheckRow, 'whenConfig' | 'unlessConfig'>, config?: Record<string, unknown>): boolean {
  for (const [key, values] of Object.entries(row.whenConfig ?? {})) {
    const v = configValue(config, key)
    if (v === undefined || !values.map(x => x.toLowerCase()).includes(v)) return false
  }
  for (const [key, values] of Object.entries(row.unlessConfig ?? {})) {
    const v = configValue(config, key)
    if (v !== undefined && values.map(x => x.toLowerCase()).includes(v)) return false
  }
  return true
}

function patternsOf(row: CheckRow, config?: Record<string, unknown>): RegExp[] {
  if (row.match === 'words') {
    const words = [...(row.words ?? []), ...(row.configWords ? configPath(config, row.configWords) : [])]
    return words.map(w => compileRx(wordPattern(w), 'i'))
  }
  return (row.patterns ?? []).map(p => compileRx(p, row.flags ?? ''))
}

const cut = (s: string): string => (s.length <= MATCH_CUT ? s : `${s.slice(0, MATCH_CUT - 3)}...`)

type Found = [number, string]

function bulletWords(row: CheckRow, lines: readonly string[], config?: Record<string, unknown>): Found[] {
  let ceiling = row.params?.ceiling
  if (!Number.isInteger(ceiling)) {
    const w = config && isObj(config.writing) ? config.writing.bulletCeiling : undefined
    ceiling = Number.isInteger(w) ? w : 40
  }
  if ((ceiling as number) <= 0) return [] // 0 turns the ceiling off (PERSONAL.md § Tightening strength)
  const out: Found[] = []
  lines.forEach((l, i) => {
    if (!BULLET.test(l)) return
    const k = (l.replace(BULLET, '').match(WORD) ?? []).length
    if (k > (ceiling as number)) out.push([i + 1, `${k} words`])
  })
  return out
}

const LOGIC: Record<string, (row: CheckRow, lines: readonly string[], config?: Record<string, unknown>) => Found[]> = { bulletWords }

/** Hits for one text at one place, in row order, then line order (SCHEMA.md § Hit). */
export function runChecks(rows: readonly CheckRow[], text: string, opts: RunOpts): CheckHit[] {
  const { place, config } = opts
  const hits: CheckHit[] = []
  const promptLines = opts.prompt === undefined || opts.prompt === null ? undefined : scopedLines(opts.prompt, 'nocode')
  const tools = [...(opts.tools ?? [])]
  for (const row of rows) {
    const answer = row.tiers?.[place]
    if (answer === undefined || row.match === 'code') continue
    if (!configAllows(row, config)) continue
    const flags = row.flags ?? ''
    if (row.whenPrompt !== undefined && (promptLines === undefined || !anyLine(compileRx(row.whenPrompt, flags), promptLines))) continue
    if (row.unlessPrompt !== undefined && promptLines !== undefined && anyLine(compileRx(row.unlessPrompt, flags), promptLines)) continue
    if (row.whenTool !== undefined && !anyLine(compileRx(row.whenTool, flags), tools)) continue
    if (row.unlessTool !== undefined && anyLine(compileRx(row.unlessTool, flags), tools)) continue
    let lines = scopedLines(text, row.scope ?? 'prose')
    if (row.unlessLine !== undefined) {
      const skip = compileRx(row.unlessLine, flags)
      lines = lines.map(l => (skip.test(l) ? '' : l))
    }
    if (row.minWords !== undefined && wordCount(lines) <= row.minWords) continue
    let found: Found[] = []
    if (row.match === 'logic') {
      found = LOGIC[row.logic ?? '']?.(row, lines, config) ?? []
    } else {
      const pats = patternsOf(row, config)
      let anyHit = false
      lines.forEach((l, i) => {
        for (const rx of pats) {
          const m = rx.exec(l)
          if (m) {
            anyHit = true
            if (row.match !== 'absent') found.push([i + 1, m[0]])
            break
          }
        }
      })
      if (row.match === 'absent' && !anyHit) found = [[0, '']]
    }
    for (const [n, raw] of found) {
      const m = cut(raw)
      hits.push({
        id: row.id, group: row.group ?? '', place, answer, line: n, match: m,
        message: row.message.split('{match}').join(m), rule: ruleOf(row, config),
      })
    }
  }
  return hits
}

/** The sha256 of a text's UTF-8 bytes, hex: the key of a ship.py receipt. */
export async function sha256Hex(text: string): Promise<string> {
  const buf = await globalThis.crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('')
}

/** The ship.py receipt for a sha (SCHEMA.md § Logic), or undefined. `receiptsDir` already expanded. */
export async function receiptFor($: $, receiptsDir: string, sha: string): Promise<Record<string, unknown> | undefined> {
  if (!/^[0-9a-f]{64}$/.test(sha)) return undefined
  const file = `${receiptsDir.replace(/\\/g, '/').replace(/\/+$/, '')}/${sha}.json`
  try {
    if (!(await $.fs.exists(file))) return undefined
    const data = JSON.parse(await $.fs.read(file))
    return isObj(data) && data.sha === sha ? data : undefined
  } catch {
    return undefined
  }
}
