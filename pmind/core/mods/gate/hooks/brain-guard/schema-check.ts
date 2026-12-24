import type { CatchHandler, EngineInterface, HookOf, Register } from 'claude-code'
import { homeOf } from '../shared/brain-config'
import { toLf } from './edits'
import { noteShapeWarn } from './schema-notes'
import { brainRoots, decisionRel, isBrainMd, nativePath, norm, playbookRel } from './paths'
export { brainRoots, decisionRel, playbookRel, slash } from './paths'

// decisions/_SCHEMA.md, as a warning before each Write, Edit or MultiEdit of a decision file
// under <brain>/decisions/ (archive/ too). Never blocks. The provenance hook
// (.claude/hooks/validate_brain_file.py) blocks after the write on the title, State, When and
// source tags; this adds the one schema section it does not check: `## Reopen if`.
// INDEX.md, _SCHEMA.md and README.md in decisions/ are skipped.

export const TOOLS = /^(?:Write|Edit|MultiEdit)$/

export function problems(text: string): string[] {
  return /^## Reopen if[ \t]*$/m.test(text) ? [] : ['no `## Reopen if` section']
}

export function note(rel: string, list: string[]): string {
  return (
    `schema-check: ${rel} does not match decisions/_SCHEMA.md (.claude/rules/schemas-and-index.md):\n` +
    `${list.map(p => `  - ${p}`).join('\n')}\n` +
    'Fix it in this turn: say what would reopen the decision.'
  )
}

// Skills and slash commands are playbooks (core/mods/README § Skills are playbooks: "numbered
// steps, the exact commands and paths, agent brief templates to copy, the
// checks, and a table of what went wrong before with its fix"). After a Write,
// Edit or MultiEdit of <brain>/core/skills/<s>/SKILL.md (or a gate.skillDirs folder) or
// <brain>/.claude/commands/<c>.md (worktrees of the brain too), warn on:
// - no numbered steps (`## 1` headings or `1. ` lines);
// - no code fence;
// - no "What went wrong" table (a heading naming it with a `|` row under it,
//   or a table whose header names it);
// - under 60 lines.
// INDEX.md and README.md in commands/ are skipped. Never blocks.
export const MIN_LINES = 60

export function hasWentWrongTable(text: string): boolean {
  if (/^\|.*what went wrong/im.test(text)) return true
  const lines = text.split('\n')
  for (let i = 0; i < lines.length; i++) {
    const h = /^(#+) .*what went wrong/i.exec(lines[i]!)
    if (!h) continue
    for (let j = i + 1; j < lines.length; j++) {
      const k = /^(#+) /.exec(lines[j]!)
      if (k && k[1]!.length <= h[1]!.length) break
      if (/^\s*\|/.test(lines[j]!)) return true
    }
  }
  return false
}

// A playbook that launches agents carries the brief to copy
// (core/mods/README § Skills are playbooks: "agent brief templates to copy"). Launching:
// launch, spawn or fan out naming an agent, or a background, build or round
// agent. A template: a code fence or quote block within 3 lines after a line
// that says brief or prompt, or a heading that names a brief or template.
const LAUNCH = /\b(launch(es|ed|ing)?|spawn(s|ed|ing)?|fan(s|ned|ning)?\s+out|dispatch(es|ed)?)\b[^.\n]{0,40}\bagents?\b|\b(background|build|round|sub)[- ]?agents?\b/i
export const launchesAgents = (text: string): boolean => LAUNCH.test(text)
export function hasBriefTemplate(text: string): boolean {
  const lines = text.split('\n')
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i]!
    if (/^#+ .*\b(brief|template)s?\b/i.test(l)) return true
    if (!/\b(brief|prompt)s?\b/i.test(l)) continue
    // A pointer to the skill that holds the briefs counts ("point related skills at it").
    if (/skills\/[\w-]+\/SKILL\.md/.test(l)) return true
    for (let j = i + 1; j <= i + 3 && j < lines.length; j++) if (/^\s*(```|~~~|>)/.test(lines[j]!)) return true
  }
  return false
}

export function playbookProblems(text: string): string[] {
  const out: string[] = []
  if (launchesAgents(text) && !hasBriefTemplate(text)) out.push('launches agents but has no brief template to copy (a fence or quote under a brief or prompt line)')
  if (!/^## \d|^\d+\. /m.test(text)) out.push('no numbered steps (`## 1` headings or `1. ` lines)')
  if (!/^\s*(```|~~~)/m.test(text)) out.push('no code fence with the exact commands')
  if (!hasWentWrongTable(text)) out.push('no "What went wrong" table (what broke before, and its fix)')
  const n = text.replace(/\n$/, '').split('\n').length
  if (n < MIN_LINES) out.push(`${n} lines, under about ${MIN_LINES}: a playbook, not a summary`)
  return out
}

export function playbookNote(rel: string, list: string[]): string {
  return (
    `schema-check: ${rel} is not shaped as a playbook (mods/README § Skills are playbooks):\n` +
    `${list.map(p => `  - ${p}`).join('\n')}\n` +
    'Fix it in this turn: numbered steps, exact commands in a fence, a What went wrong table with each fix.'
  )
}

/** The file's text as the Write, Edit or MultiEdit will leave it: the current text with each edit
 *  applied (an edit that does not apply is skipped), in LF: an LF old_string matches a CRLF file. */
export async function textAfter($: EngineInterface, call: Record<string, unknown>, fp: string): Promise<string | undefined> {
  if (call.tool === 'Write') return typeof call.content === 'string' ? call.content : ''
  // An edit of a file that is not there, or cannot be read, is not checked: it never blocks.
  let t: string
  try {
    if (!(await $.fs.exists(fp))) return undefined
    t = toLf(await $.fs.read(fp))
  } catch {
    return undefined
  }
  const edits = (call.tool === 'MultiEdit' && Array.isArray(call.edits) ? call.edits : [call]) as Record<string, unknown>[]
  for (const ed of edits) {
    const o = typeof ed.old_string === 'string' ? toLf(ed.old_string) : ''
    const n = typeof ed.new_string === 'string' ? toLf(ed.new_string) : ''
    if (!o) continue
    t = ed.replace_all === true ? t.split(o).join(n) : t.replace(o, () => n)
  }
  return t
}

// Before a Write, Edit or MultiEdit (no warnings after a write): the warn rides along with
// the call's result. Never blocks.
export async function schemaPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const input = e as unknown as Record<string, unknown>
  if (!/^(Write|Edit|MultiEdit)$/.test(String(input.tool)) || typeof input.file_path !== 'string') return next(e)
  const home = await homeOf($)
  const fp = nativePath(norm(input.file_path, (await $.session.cwd()) ?? '/', home) ?? input.file_path)
  let warn: string | undefined
  const play = playbookRel(fp)
  if (play) {
    const text = await textAfter($, input, fp)
    const list = text === undefined ? [] : playbookProblems(text)
    if (list.length) warn = playbookNote(play.rel, list)
  } else {
    const rel = decisionRel(fp, brainRoots(home))
    if (rel) {
      const text = await textAfter($, input, fp)
      const list = text === undefined ? [] : problems(text)
      if (list.length) warn = note(rel, list)
    } else if (isBrainMd(fp)) {
      // The note-shape checks are brain files only: no read of every other .md written anywhere.
      const text = await textAfter($, input, fp)
      warn = text === undefined ? undefined : noteShapeWarn(fp, input, text)
    }
  }
  const r = await next(e)
  return warn && r.deny === undefined ? { ...r, additionalContext: [...(r.additionalContext ?? []), warn] } : r
}
export function schemaPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return next(e)
}
