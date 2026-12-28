import type { EngineInterface } from 'claude-code'
import { loadConfig, norm } from './brain-config'

// The fire log: one JSON line per check that fired, so a monthly report can say which checks
// fire, on which machine, and with what answer. One copy: core/mods/shared/fires.ts, copied into
// each mod by core/scripts/sync_shared.py (it needs ./brain-config.ts, which the sync copies with it).
//
//   await fire($, { mod: 'gate', check: 'git-history', answer: 'block', rule: checkRule(config, 'git-history') })
//
// appends to <fires dir>/<YYYY-MM>.jsonl (the month of the fire, UTC; <YYYY-MM>-2.jsonl past 3 MiB), where the fires dir is
// the one core/scripts/ship.py and core/scripts/artifact_gate.py write to (ship.py resolve_fires):
// config fires.dir (a relative one is read from the brain root, `~/` from home), else
// <brain>/.pm-brain/mod-fires. No brain.config.json found: no fire log.
//
//   {"date":"2026-11-29T10:00:00.000Z","machine":"<host or platform>","platform":"windows",
//    "mod":"gate","check":"git-history","answer":"block","rule":"<file> § <section>"}
//
// Never throws, and a failed write changes no answer: a hook can await it and go on. Lines from
// one process are written one at a time (parallel subagent hooks), never interleaved. The roll
// after 90 days and the monthly report are runner passes, not this file's.

type $ = Pick<EngineInterface, 'env' | 'fs' | 'clock' | 'session'>

export type FireAnswer = 'block' | 'ask' | 'warn' | 'allow'
export const FIRE_ANSWERS: readonly FireAnswer[] = ['block', 'ask', 'warn', 'allow']

export type Fire = {
  mod: string
  check: string
  answer: FireAnswer
  /** "<rules file> § <section>", from config `checks.<id>.rule`; undefined when it has none. */
  rule?: string
  /** Optional: a short note, such as the tool or the matched word. Cut to 200 characters. */
  detail?: string
}

export type FireLine = Fire & { date: string; machine: string; platform: string; session?: string }

/** The default fires dir, relative to the brain root; the same as ship.py FIRES_DEFAULT. */
export const FIRES_DEFAULT = '.pm-brain/mod-fires'

/** The fires dir for a loaded config: config fires.dir (relative to the brain root, `~/` from
 *  home), else <brainRoot>/.pm-brain/mod-fires. Absolute, forward slashes; undefined when unusable. */
export function firesDir(l: { config: Record<string, unknown>; brainRoot: string; home: string; win?: boolean }): string | undefined {
  const f = l.config.fires
  const raw = f && typeof f === 'object' && !Array.isArray(f) ? (f as Record<string, unknown>).dir : undefined
  const d = typeof raw === 'string' && raw.trim() !== '' ? raw.trim() : FIRES_DEFAULT
  if (/^~(?:[/\\]|$)/.test(d) && !l.home) return undefined
  return norm(d, l.brainRoot, l.home, l.win) ?? undefined
}

/** The log file for a date in a fires dir: <dir>/<YYYY-MM>.jsonl (UTC month). */
export const fireFile = (dir: string, date: Date): string => `${dir.replace(/\/+$/, '')}/${date.toISOString().slice(0, 7)}.jsonl`

let queue: Promise<unknown> = Promise.resolve()
const serial = <T>(work: () => Promise<T>): Promise<T> => {
  const run = queue.then(work, work)
  queue = run.catch(() => undefined)
  return run
}

async function safe<T>(f: () => Promise<T> | T, fallback: T): Promise<T> {
  try {
    return await f()
  } catch {
    return fallback
  }
}

// $.fs.read rejects a file over 4 MiB, so a month past this size goes on in <YYYY-MM>-2.jsonl, then -3.
const PART_BYTES = 3 * 1024 * 1024
const TRIES = 5

/** One try at adding text to the log: false when another session's mod wrote it first, so read again.
 *  Two sessions' mods take turns (ifVersion); ship.py's own append can still land between the two. */
async function append($: $, path: string, text: string): Promise<boolean> {
  let to = path
  let at = await safe(() => $.fs.stat(to), undefined)
  for (let n = 2; at && at.size >= PART_BYTES; n++) {
    to = path.replace(/\.jsonl$/, `-${n}.jsonl`)
    at = await safe(() => $.fs.stat(to), undefined)
  }
  // A log that is there but cannot be read now is left alone, by the throw: writing would drop its lines.
  const old = at || (await safe(() => $.fs.exists(to), false)) ? String(await $.fs.read(to)) : ''
  const next = `${old}${old === '' || old.endsWith('\n') ? '' : '\n'}${text}`
  if (!at && old !== '') {
    await $.fs.write(to, next)
    return true
  }
  return (await $.fs.write(to, next, { ifVersion: at?.version ?? 0 }))?.isSet !== false
}

/** Appends one fire line. Resolves true when the line was written, false otherwise; never throws. */
export function fire($: $, f: Fire): Promise<boolean> {
  return serial(async () => {
    try {
      if (!f || typeof f.mod !== 'string' || typeof f.check !== 'string' || !FIRE_ANSWERS.includes(f.answer)) return false
      const l = await safe(() => loadConfig($), undefined)
      if (!l) return false
      const dir = firesDir(l)
      if (!dir) return false
      const win = l.win
      const now = new Date(await safe(() => $.clock.now(), Date.now()))
      const platform = (await safe(async () => (await $.session.info())?.platform, undefined)) ?? (win ? 'windows' : 'unknown')
      const host = (await safe(() => $.env.get('COMPUTERNAME'), undefined)) || (await safe(() => $.env.get('HOSTNAME'), undefined)) || ''
      const session = await safe(async () => (await $.session.id()) ?? undefined, undefined)
      const line: FireLine = {
        date: now.toISOString(),
        machine: host.trim() || String(platform),
        platform: String(platform),
        mod: f.mod,
        check: f.check,
        answer: f.answer,
        ...(f.rule ? { rule: f.rule } : {}),
        ...(f.detail ? { detail: String(f.detail).replace(/\s+/g, ' ').slice(0, 200) } : {}),
        ...(typeof session === 'string' && session ? { session } : {}),
      }
      for (let i = 0; i < TRIES; i++) if (await append($, fireFile(dir, now), `${JSON.stringify(line)}\n`)) return true
      return false
    } catch {
      return false
    }
  })
}
