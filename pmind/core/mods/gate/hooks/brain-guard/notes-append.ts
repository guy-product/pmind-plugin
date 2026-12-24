import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { warnBefore } from './warn'
import { owners, ruleNote } from '../data'
import { homeOf } from '../shared/brain-config'
import { isNotesFile, nativePath, norm, slash } from './paths'
import { bashTargets, psTargets } from './preserve'
export { isNotesFile } from './paths'

// Note taking: the owner's words go verbatim into notes/YYYY-MM-DD.md; never change, de-slop,
// tighten, correct, summarize or reorder them. So a notes file only grows:
// an Edit must keep its old_string whole inside new_string (text added around it), a MultiEdit
// each of its edits, and a Write over an existing notes file must still hold all of its text.
// A new file passes. classic.PreToolUse fires for the main thread and every subagent.

const DENY_EDIT = (path: string, i?: number) =>
  `NOTES-APPEND: ${path} is a notes file and notes are append only (${owners()} words verbatim, never changed or reordered).${ruleNote('notes-append-only')}` +
  ` The ${i === undefined ? 'edit' : `edit #${i + 1}`} drops or rewrites existing text: its old_string is not kept whole in new_string.` +
  ' Append instead: put old_string unchanged in new_string and add the new lines after it.'
const DENY_WRITE = (path: string) =>
  `NOTES-APPEND: ${path} already exists and notes are append only ${ruleNote('notes-append-only')}. This Write does not keep the file's current text whole.` +
  ' Use Edit to append, or write the full current text first and add the new lines after it.'
export const DENY_FAILED =
  'NOTES-APPEND: the append-only check on a notes file could not read this edit. Append with Edit, keeping old_string whole in new_string.'

// A brain notes file: <brain>/notes/<name>.md (isNotesFile, paths.ts).

export const keptWhole = (oldString: string, newString: string): boolean => newString.includes(oldString)

// Line endings are not the owner's words: a CRLF notes file rewritten whole with LF still keeps every line.
const lf = (s: string) => s.replace(/\r\n/g, '\n')

type Edit = { old_string?: unknown; new_string?: unknown }

// Shell writes that replace or drop a notes file: every target preserve.ts reads (a redirect, sed -i,
// perl -i, tee, cp, mv, rm, git mv or rm, Set-Content, Clear-Content, Copy-Item and the rest), but
// those that append (>>, tee -a, Add-Content, Out-File -Append). A path under `cwd` comes relative.
const CMDLET = /\b(?:set|clear|out|copy|move|remove|rename|new|tee)-(?:content|file|item|object)\b/i
export function shellRewrites(command: string, cwd: string | null, home = '', tool = 'Bash'): string[] {
  const root = cwd ? `${slash(cwd).replace(/\/+$/, '')}/` : null
  const all = tool === 'PowerShell' ? psTargets(command, cwd, home) : [...bashTargets(command, cwd, home), ...(CMDLET.test(command) ? psTargets(command, cwd, home) : [])]
  const hits = all.filter(t => !t.appends && isNotesFile(t.p, null))
  return [...new Set(hits.map(t => (root && t.p.startsWith(root) ? t.p.slice(root.length) : t.p)))]
}
export const DENY_SHELL = (paths: string[]) =>
  `NOTES-APPEND: this command would rewrite, truncate or remove ${paths.join(', ')}, and notes are append only${ruleNote('notes-append-only')}.` +
  ' Append with >> or Add-Content, or use Edit keeping old_string whole in new_string.'

// Registered by the merged register, chained with the other module's hook on 'classic.PreToolUse'.
export async function notesPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  if ((tool === 'Bash' || tool === 'PowerShell') && typeof call.command === 'string') {
    if (!/notes[\\/]/i.test(call.command)) return next(e)
    const cwd = (await $.session.cwd()) ?? null
    const hits: string[] = []
    // A file that does not exist yet is a new notes file: creating it with > is fine.
    const home = await homeOf($)
    for (const p of shellRewrites(call.command, cwd, home, tool)) if (await $.fs.exists(nativePath(norm(p, cwd, home) ?? p))) hits.push(p)
    return hits.length ? warnBefore(e, next, DENY_SHELL(hits)) : next(e)
  }
  if (tool !== 'Edit' && tool !== 'MultiEdit' && tool !== 'Write') return next(e)
  if (typeof call.file_path !== 'string') return next(e)
  const cwd = (await $.session.cwd()) ?? null
  if (!isNotesFile(call.file_path, cwd)) return next(e)
  const path = call.file_path
  const file = nativePath(norm(path, cwd, await homeOf($)) ?? path)

  if (tool === 'Write') {
    if (!(await $.fs.exists(file))) return next(e)
    const current = await $.fs.read(file)
    const content = typeof call.content === 'string' ? call.content : ''
    return lf(content).includes(lf(current)) ? next(e) : warnBefore(e, next, DENY_WRITE(path))
  }
  const edits: Edit[] = tool === 'Edit' ? [call as Edit] : Array.isArray(call.edits) ? (call.edits as Edit[]) : []
  for (let i = 0; i < edits.length; i++) {
    const { old_string, new_string } = edits[i]!
    if (typeof old_string !== 'string' || typeof new_string !== 'string') return warnBefore(e, next, DENY_FAILED)
    if (!keptWhole(old_string, new_string)) return warnBefore(e, next, DENY_EDIT(path, tool === 'Edit' ? undefined : i))
  }
  return next(e)
}
export function notesPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return next(e)
}
