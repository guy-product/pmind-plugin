import type { EngineInterface } from 'claude-code'
import { gatePicker } from './texts'
import { slash } from './shared/brain-config'

// The gate picker on first turn-on: at session start and on each prompt the owner sends, ask
// `core/scripts/gates.py next --json` for the first unanswered gate. When it names one, the model
// gets that gate's question (`gates.py ask-text <id>`) and is told to ask it before other work,
// wait for on, off or later, and save it with `gates.py set`. One gate per prompt; nothing once
// every gate is answered. "later" gates wait for /load (`next --include-later`), never here.
//
// gates.py is looked for, first hit wins: PM_BRAIN_ENGINE in the environment, the brain root
// (an installed brain carries the engine's core/scripts/), then the engine the install recorded in
// <brain>/.pm-brain/install.json. In each, core/scripts/gates.py first, then scripts/gates.py for a
// brain or engine from before the engine folders moved into core/. A missing script, a python that does not start, a non-zero
// exit or output that does not parse adds nothing. Never throws, never blocks.

type $ = Pick<EngineInterface, 'env' | 'fs' | 'process'>

export const GATES_SCRIPT = 'core/scripts/gates.py'
const OLD_GATES_SCRIPT = 'scripts/gates.py'
export const GATES_STEP_MS = 5_000

/** Interpreters tried in order until one starts. On Windows the py launcher comes first: `python`
 *  and `python3` can be the Store alias, which exits 9009 or 49 with "Python was not found". */
export const pythons = (win: boolean): string[] => (win ? ['py', 'python', 'python3'] : ['python3', 'python'])

const NOT_FOUND = /Python was not found|Microsoft Store/i


async function exists($: $, p: string): Promise<boolean> {
  try {
    return await $.fs.exists(p)
  } catch {
    return false
  }
}

/** The gates.py path to run, or undefined. */
export async function gatesScript($: $, brainRoot: string): Promise<string | undefined> {
  const roots: string[] = []
  try {
    const env = await $.env.get('PM_BRAIN_ENGINE')
    if (env && env.trim()) roots.push(slash(env.trim()))
  } catch {
    // no variable
  }
  roots.push(slash(brainRoot))
  try {
    const rec = JSON.parse(String(await $.fs.read(`${slash(brainRoot)}/.pm-brain/install.json`)).replace(/^﻿/, '')) as { engine?: unknown }
    if (typeof rec.engine === 'string' && rec.engine.trim()) roots.push(slash(rec.engine.trim()))
  } catch {
    // no install record
  }
  for (const r of roots) {
    for (const rel of [GATES_SCRIPT, OLD_GATES_SCRIPT]) {
      const p = `${r}/${rel}`
      if (await exists($, p)) return p
    }
  }
  return undefined
}

type Ran = { python: string; stdout: string }

/** Runs gates.py with each interpreter until one starts; undefined unless it exits 0. */
async function runGates($: $, script: string, args: string[], win: boolean, python?: string): Promise<Ran | undefined> {
  for (const py of python ? [python] : pythons(win)) {
    let r: { exitCode: number; stdout?: string; stderr?: string }
    try {
      r = await $.process.run([py, script, ...args], { timeoutMs: GATES_STEP_MS })
    } catch {
      continue // this interpreter did not start
    }
    if (r.exitCode === 9009 || (r.exitCode !== 0 && NOT_FOUND.test(`${r.stderr ?? ''}${r.stdout ?? ''}`))) continue
    return r.exitCode === 0 ? { python: py, stdout: r.stdout ?? '' } : undefined
  }
  return undefined
}

/** The gate id `next --json` names, or undefined for none or output it cannot read. */
export function nextId(stdout: string): string | undefined {
  const t = stdout.trim()
  if (t === '') return undefined
  try {
    let v = JSON.parse(t) as unknown
    if (Array.isArray(v)) v = v[0]
    if (v && typeof v === 'object' && 'gate' in v && (v as { gate?: unknown }).gate && typeof (v as { gate: unknown }).gate === 'object') v = (v as { gate: unknown }).gate
    const id = v && typeof v === 'object' ? (v as { id?: unknown }).id : undefined
    return typeof id === 'string' && /^[\w.-]+$/.test(id) ? id : undefined
  } catch {
    return undefined
  }
}

/** The picker's note for the next unanswered gate, or undefined. Never throws. */
export async function gatePickerContext($: $, brainRoot: string, win: boolean): Promise<{ id: string; text: string } | undefined> {
  try {
    const script = await gatesScript($, brainRoot)
    if (!script) return undefined
    const next = await runGates($, script, ['next', '--json'], win)
    const id = next ? nextId(next.stdout) : undefined
    if (!next || !id) return undefined
    const ask = await runGates($, script, ['ask-text', id], win, next.python)
    const question = ask?.stdout.trim()
    if (!question) return undefined
    const cmd = `${next.python} ${script.includes(' ') ? `"${script}"` : script}`
    return { id, text: gatePicker(id, question, cmd) }
  } catch {
    return undefined
  }
}
