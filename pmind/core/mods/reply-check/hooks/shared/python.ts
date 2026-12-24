import type { EngineInterface, ProcessRunResult } from 'claude-code'
import { homeOf } from './brain-config'

// Finding and running python for a mod's hooks. One copy: core/mods/shared/python.ts, copied into
// each mod by core/scripts/sync_shared.py.
//
// Why: on Windows `python3` and `python` are often the Microsoft Store stubs under
// %LOCALAPPDATA%\Microsoft\WindowsApps. They start, print an install pitch and exit 9009, so a
// loop that keeps the first python that launches keeps a stub, and a check that needs python goes
// silent. The real interpreter is the `py` launcher.
//   - Candidates in order: `py -3`, `python`, `python3`.
//   - Each is proved by running a probe that prints sys.executable. A non-zero exit (9009 is the
//     stub), no path, or a path under WindowsApps fails it and the next is tried.
//   - The proved interpreter's full path is kept per module load and used for every run, so a
//     stub can never be picked later.
//   - None works: NoPythonError, and reportNoPython puts a visible line in the transcript, a
//     toast, and a line in ~/.claude/<mod>/errors.jsonl (written without python).

type $ = Pick<EngineInterface, 'process'>
type Report$ = Pick<EngineInterface, 'env' | 'session' | 'fs' | 'clock' | 'ui'>

export const CANDIDATES: readonly (readonly string[])[] = [['py', '-3'], ['python'], ['python3']]
export const STUB_EXIT = 9009
export const PROBE = 'import sys; sys.exit(3) if sys.version_info[0] != 3 else print(sys.executable)'
const PROBE_MS = 5_000

export const isStorePath = (p: string): boolean => /[\\/]WindowsApps[\\/]/i.test(p)

// A thrown value's own text: Error.message, a string as is, any other value as JSON, so a
// message never reads [object Object].
export function errText(err: unknown): string {
  if (err instanceof Error) return err.message || err.name
  if (typeof err === 'string') return err
  try {
    const json = JSON.stringify(err)
    if (json !== undefined) return json
  } catch {
    // a cycle or a BigInt: name the keys instead
  }
  if (typeof err === 'object' && err !== null) {
    const keys = Object.keys(err)
    return keys.length > 0 ? `object with keys ${keys.join(', ')}` : 'empty object'
  }
  return String(err)
}

const short = (err: unknown): string => errText(err).replace(/\s+/g, ' ').slice(0, 200)

export class NoPythonError extends Error {
  readonly tried: readonly string[]
  constructor(tried: readonly string[]) {
    super(`no working python 3 (tried ${tried.join('; ')})`)
    this.name = 'NoPythonError'
    this.tried = tried
  }
}

// The proved interpreter, per module load.
let exe: string | undefined

/** For tests: forget the proved interpreter. */
export function resetPythonCache(): void {
  exe = undefined
}

export async function findPython($: $, timeoutMs = PROBE_MS): Promise<string> {
  if (exe !== undefined) return exe
  const tried: string[] = []
  for (const c of CANDIDATES) {
    const name = c.join(' ')
    try {
      const r = await $.process.run([...c, '-c', PROBE], { timeoutMs: Math.min(timeoutMs, PROBE_MS) })
      const path = r.stdout.trim().split(/\r?\n/).at(-1)?.trim() ?? ''
      if (r.exitCode !== 0) tried.push(`${name}: exit ${r.exitCode}${r.exitCode === STUB_EXIT ? ' (Microsoft Store stub)' : ''}`)
      else if (path === '') tried.push(`${name}: printed no interpreter path`)
      else if (isStorePath(path)) tried.push(`${name}: ${path} is under WindowsApps, skipped`)
      else return (exe = path)
    } catch (err) {
      tried.push(`${name}: did not start (${short(err)})`)
    }
  }
  throw new NoPythonError(tried)
}

// Runs the proved python with `args`. Resolves with any exit code the script itself gives (the
// caller decides what its exit codes mean); rejects with NoPythonError when no python works.
export async function runPython(
  $: $,
  args: readonly string[],
  init: { stdin?: string; timeoutMs?: number } = {},
): Promise<ProcessRunResult> {
  const py = await findPython($, init.timeoutMs)
  try {
    const r = await $.process.run([py, ...args], init)
    if (r.exitCode === STUB_EXIT) throw new NoPythonError([`${py}: exit ${STUB_EXIT}`])
    return r
  } catch (err) {
    exe = undefined // prove again next time
    throw err
  }
}

export async function home($: Pick<EngineInterface, 'env' | 'session'>): Promise<string | undefined> {
  return (await homeOf($)) || undefined
}

// Appends without python, which may be what is missing. Read then write, so not safe for parallel
// writers: kept for rare lines such as failures.
export async function appendText($: Pick<EngineInterface, 'fs'>, path: string, text: string): Promise<void> {
  const old = await $.fs.read(path).catch(async err => {
    if (await $.fs.exists(path).catch(() => false)) throw err // there but not readable now: never overwrite it
    return ''
  })
  await $.fs.write(path, old + text)
}

// Makes a missing python loud: a transcript line the owner sees, a toast, and a line in
// ~/.claude/<mod>/errors.jsonl ({ date, ...fields, error }). Returns the text, for a hook that
// also hands it to the model.
export async function reportNoPython(
  $: Report$,
  mod: string,
  what: string,
  err: NoPythonError,
  fields: Record<string, string> = { what },
): Promise<string> {
  const text = `${mod}: ${what} did not run: ${err.message}. Install Python 3 or the py launcher.`
  try {
    $.ui.log(text)
  } catch {
    // keep going: the toast and the log still apply
  }
  try {
    $.ui.toast(`${mod}: no working python, ${what} did not run`)
  } catch {
    // a toast that fails changes nothing
  }
  try {
    const h = await home($)
    if (h !== undefined) {
      const date = new Date(await $.clock.now()).toISOString()
      await appendText($, `${h}/.claude/${mod}/errors.jsonl`, `${JSON.stringify({ date, ...fields, error: err.message })}\n`)
    }
  } catch (e) {
    $.ui.log(`${mod}: errors.jsonl not written: ${short(e)}`, { to: 'debug' })
  }
  return text
}
