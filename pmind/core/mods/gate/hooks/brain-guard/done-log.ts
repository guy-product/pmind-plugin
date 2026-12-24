import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { warnBefore } from './warn'
import { generated, ruleNote } from '../data'
import { homeOf } from '../shared/brain-config'
import { isDoneLog, norm } from './paths'
import { bashTargets, psTargets } from './preserve'
export { isDoneLog } from './paths'

// The done log is built from git by a script, never by hand. So the file config generatedFiles names with id done-log is written only by the script its `by` names; with no such row the check is off.
// Warns on an Edit, Write or MultiEdit of it, and a Bash or PowerShell call that writes it
// (> and >> redirects, sed -i, perl -i, tee, truncate, rm, mv or cp onto it, Set-Content,
// Add-Content, Out-File and the rest psTargets reads). Reads (cat, grep, Read) pass, and so does
// running the script: it writes the file from inside python, which no shell reader sees.

/** The warn: rerun the script that writes the done log (config generatedFiles done-log). */
export const deny = (): string => {
  const g = generated('done-log')
  return `DONE-LOG: ${g?.file ?? 'the done log'} is written by ${g?.by || 'its script'}. Rerun it instead of editing the done log by hand.${ruleNote('done-log-by-script')}`
}

/** True when text names the done log's file (its last path part). */
const names = (text: string): boolean => {
  const f = generated('done-log')?.file.split('/').pop()
  return !!f && text.toLowerCase().includes(f.toLowerCase())
}

const FILE_TOOLS = new Set(['Edit', 'MultiEdit', 'Write'])

/** The done log paths a shell command writes (empty when it only reads it or runs the script). */
export function shellWrites(tool: 'Bash' | 'PowerShell', command: string, cwd: string | null, homeDir: string): string[] {
  const read = tool === 'Bash' ? bashTargets : psTargets
  return [...new Set(read(command, cwd, homeDir).map(t => t.p).filter(isDoneLog))]
}

// Registered by the merged register, chained with the other modules' hooks on 'classic.PreToolUse'.
export async function doneLogPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  if (tool === 'Bash' || tool === 'PowerShell') {
    if (typeof call.command !== 'string' || !names(call.command)) return next(e)
    const home = await homeOf($)
    const hits = shellWrites(tool, call.command, (await $.session.cwd()) ?? null, home)
    return hits.length ? warnBefore(e, next, deny()) : next(e)
  }
  if (!FILE_TOOLS.has(tool) || typeof call.file_path !== 'string') return next(e)
  if (!names(call.file_path)) return next(e)
  const home = await homeOf($)
  const abs = norm(call.file_path, (await $.session.cwd()) ?? null, home)
  return abs && isDoneLog(abs) ? warnBefore(e, next, deny()) : next(e)
}

// A warning only, so a check that fails lets the call go on.
export function doneLogPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return next(e)
}
