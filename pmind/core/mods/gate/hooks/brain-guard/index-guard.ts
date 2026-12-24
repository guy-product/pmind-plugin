import { config, ruleNote } from '../data'
import { homeOf, int, section } from '../shared/brain-config'
import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { brainRoots, isBrainIndex, isMemoryIndex, nativePath, norm } from './paths'
import { inLf, toLf } from './edits'
export { brainRoots, isBrainIndex, isMemoryIndex, norm } from './paths'

// The brain's root INDEX.md cap (INDEX.md header: "Ceiling: 15KB / 160 lines", and the cap
// mechanics comment in INDEX.md itself). Every check here warns, never denies,
// since 0.2.0 (hard blocks only for sends, writes and private files):
// - warn on a Write, Edit or MultiEdit that leaves INDEX.md over 15KB or 160
//   lines, unless the edit shrinks that measure (a prune of an over-cap file
//   passes quietly);
// - warn on one that leaves an emoji outside HTML comments and code spans (the
//   cap comment names the warning signs it bans, so comments are skipped);
// - warn on each line the edit adds under a `## ` section that
//   holds more than links joined by " · " (title plus link, nothing else).
// Only <brain>/INDEX.md. Folder INDEX files under knowledge/ or decisions/ are
// not capped by the rule.

export const TOOLS = new Set(['Write', 'Edit', 'MultiEdit'])
/** The caps from config index.maxBytes and index.maxLines (engine defaults 15360 and 160). */
export const maxBytes = (): number => int(section(config(), 'index'), 'maxBytes', 15 * 1024)
export const maxLines = (): number => int(section(config(), 'index'), 'maxLines', 160)
const capText = () => `${Math.round(maxBytes() / 1024)}KB / ${maxLines()} lines`

type Edit = { old_string: string; new_string: string; replace_all: boolean }

function str(v: unknown, name: string): string {
  if (typeof v !== 'string') throw new Error(`${name} is not a string`)
  return v
}

function edit(v: unknown, name: string): Edit {
  if (!v || typeof v !== 'object') throw new Error(`${name} is not an object`)
  const o = v as Record<string, unknown>
  return { old_string: str(o.old_string, `${name}.old_string`), new_string: str(o.new_string, `${name}.new_string`), replace_all: o.replace_all === true }
}

// On LF text: after() turns the file and each edit to LF first (edits.ts).
function apply(text: string, raw: Edit): string {
  const e = { ...raw, old_string: toLf(raw.old_string), new_string: toLf(raw.new_string) }
  if (e.old_string === '') return text === '' ? e.new_string : text
  const i = text.indexOf(e.old_string)
  if (i < 0) return text
  if (e.replace_all) return text.split(e.old_string).join(e.new_string)
  return text.slice(0, i) + e.new_string + text.slice(i + e.old_string.length)
}

// The text the call leaves in the file, in the file's own line ending.
export function after(call: Record<string, unknown>, current: string): string {
  if (call.tool === 'Write') return str(call.content, 'content')
  const edits =
    call.tool === 'Edit'
      ? [edit(call, 'edit')]
      : (() => {
          if (!Array.isArray(call.edits)) throw new Error('edits is not an array')
          return call.edits.map((x, i) => edit(x, `edits[${i}]`))
        })()
  return inLf(current, lf => edits.reduce(apply, lf))
}

export const bytes = (t: string) => new TextEncoder().encode(t).length
export const lines = (t: string) => (t === '' ? 0 : t.replace(/\n$/, '').split('\n').length)

const COMMENT = /<!--[\s\S]*?-->/g
const CODE = /`[^`\n]*`/g
const EMOJI = /\p{Extended_Pictographic}/u

// Emojis outside HTML comments and code spans; (c), (r) and TM signs pass.
export function emojis(t: string): string[] {
  const body = t.replace(COMMENT, '').replace(CODE, '')
  return [...new Set([...body].filter(ch => EMOJI.test(ch) && !'\u00a9\u00ae\u2122'.includes(ch)))]
}

const LINK = /\[[^\]]*\]\([^)]*\)/g

// Lines the edit adds under a `## ` section that hold more than links joined by " · ".
export function wordyLines(before: string, next: string): string[] {
  const had = new Set(before.split('\n'))
  const out: string[] = []
  let inSection = false
  for (const line of next.replace(COMMENT, m => m.replace(/[^\n]/g, '')).split('\n')) {
    if (/^## /.test(line)) inSection = true
    if (!inSection || /^#/.test(line) || line.trim() === '' || had.has(line)) continue
    const rest = line.replace(LINK, '').replace(/\u00b7/g, '').trim()
    if (rest !== '' || !LINK.test(line)) out.push(line)
    LINK.lastIndex = 0
  }
  return out
}

export function denial(problems: string[]): string {
  return (
    `index-guard: this change to INDEX.md breaks the INDEX rules. Fix it in this run:\n${problems.map(p => `  - ${p}`).join('\n')}\n` +
    `INDEX ceiling is ${capText()},` + ' one line per thread, no emojis (INDEX.md header). ' +
    'Prune first: move done threads verbatim to INDEX-archive.md, warnings go to knowledge/do-not-quote.md.'
  )
}

export function warning(wordy: string[]): string {
  return (
    'index-guard: INDEX.md lines hold a title plus its canonical link, nothing else (INDEX.md header). ' +
    `These added lines carry more; move the extra words into the canonical file:\n${wordy.map(l => `  - ${l}`).join('\n')}`
  )
}

export function verdict(current: string, next: string): { warn?: string } {
  const problems: string[] = []
  const b = bytes(next)
  if (b > maxBytes() && b >= bytes(current)) problems.push(`${b} bytes, over the ${maxBytes()} byte cap`)
  const n = lines(next)
  if (n > maxLines() && n >= lines(current)) problems.push(`${n} lines, over the ${maxLines()} line cap`)
  const em = emojis(next)
  if (em.length) problems.push(`emojis: ${em.join(' ')}`)
  const wordy = wordyLines(current, next)
  const warns = [...(problems.length ? [denial(problems)] : []), ...(wordy.length ? [warning(wordy)] : [])]
  return warns.length ? { warn: warns.join('\n\n') } : {}
}

// A Bash or PowerShell command can write INDEX.md past the PreToolUse check
// (sed -i, >, Set-Content, Out-File, cp). After any such command that names
// INDEX.md, the brain INDEX.md is measured as it now stands, and an over-cap
// file gets a prune instruction as a warning (a PostToolUse block until 0.2.0).
export const NAMES_INDEX = /(?:^|[\s'"\\/=:>(])INDEX\.md(?![\w.-])/i

export function overCap(text: string): string[] {
  const problems: string[] = []
  const b = bytes(text)
  if (b > maxBytes()) problems.push(`${b} bytes, over the ${maxBytes()} byte cap`)
  const n = lines(text)
  if (n > maxLines()) problems.push(`${n} lines, over the ${maxLines()} line cap`)
  return problems
}

export function shellBlock(problems: string[]): string {
  return (
    `index-guard: that command left INDEX.md over its cap.\n${problems.map(p => `  - ${p}`).join('\n')}\n` +
    'Prune it now, before anything else: move done threads verbatim to INDEX-archive.md, warnings go to knowledge/do-not-quote.md. ' +
    `INDEX ceiling is ${capText()},` + ' one line per thread (INDEX.md header).'
  )
}

// The memory indexes: the live auto-memory MEMORY.md under
// ~/.claude/projects/<project>/memory/ and its git copy the memory mirror repo/memory/MEMORY.md
// (the index stays one line per rule; never pair two rules on one line).
// - warn on a Write, Edit or MultiEdit that adds a "- [" line with 2 or more
//   ".md)" links (a deny until 0.2.0);
// - warn on each linked .md file that does not exist beside
//   MEMORY.md. A check error here fails open (memory is not INDEX.md).

const MD_LINK = /\]\(([^)\s]+\.md)\)/g
const RULE_LINE = /^\s*- \[/

// Lines the edit adds that start "- [" and carry 2 or more .md links.
export function pairedLines(before: string, next: string): string[] {
  const had = new Set(before.split('\n'))
  return next.split('\n').filter(l => RULE_LINE.test(l) && !had.has(l) && (l.match(MD_LINK) ?? []).length >= 2)
}

// Each relative .md link target on a "- [" line, once.
export function linkTargets(text: string): string[] {
  const out = new Set<string>()
  for (const line of text.split('\n')) {
    if (!RULE_LINE.test(line)) continue
    for (const m of line.matchAll(MD_LINK)) if (!/^[a-z][a-z0-9+.-]*:/i.test(m[1]!)) out.add(m[1]!)
  }
  return [...out]
}

export function pairedDenial(lines: string[]): string {
  return (
    'index-guard: this MEMORY.md change pairs rules on one line. Split it in this run:\n' +
    `${lines.map(l => `  - ${l}`).join('\n')}\n` +
    `The index stays one line per rule${ruleNote('index-guard')}. Merge the rules into one file, or give each its own line.`
  )
}

export function missingWarning(missing: string[]): string {
  return (
    'index-guard: MEMORY.md links to rule files that do not exist beside it:\n' +
    `${missing.map(m => `  - ${m}`).join('\n')}\n` +
    `Fix the link or the file in this run${ruleNote('index-guard')}.`
  )
}

// Registered by the merged register, chained with the other module's hook on 'classic.PreToolUse'.
// No engine matcher: a matcher on classic.PreToolUse trips TS2589 (see rule-locks).
export async function indexPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  if (!TOOLS.has(String(call.tool))) return next(e)
  const given = str(call.file_path, 'file_path')
  const home = await homeOf($)
  const abs = norm(given, await $.session.cwd(), home)
  const fp = nativePath(abs ?? given)
  if (abs && isMemoryIndex(abs, home)) {
    const before = (await $.fs.exists(fp)) ? await $.fs.read(fp) : ''
    const text = after(call, before)
    const paired = pairedLines(before, text)
    const warns = paired.length ? [pairedDenial(paired)] : []
    const dir = abs.replace(/\/[^/]+$/, '')
    const missing: string[] = []
    for (const t of linkTargets(text)) {
      const target = norm(t, dir, home)
      if (target && !(await $.fs.exists(nativePath(target)))) missing.push(t)
    }
    if (missing.length) warns.push(missingWarning(missing))
    if (!warns.length) return next(e)
    const below = await next(e)
    if (below.deny !== undefined) return below
    return { ...below, additionalContext: [...(below.additionalContext ?? []), ...warns] }
  }
  if (!isBrainIndex(abs, brainRoots(home))) return next(e)
  const current = (await $.fs.exists(fp)) ? await $.fs.read(fp) : ''
  const v = verdict(current, after(call, current))
  if (!v.warn) return next(e)
  const below = await next(e)
  if (below.deny !== undefined) return below
  return { ...below, additionalContext: [...(below.additionalContext ?? []), v.warn] }
}
// The cap only warns since 0.2.0, so a check error fails open: the call runs with a note.
export const capCheckFailed = (): string =>
  `index-guard: the INDEX.md cap check could not run on this call. Check INDEX.md is under ${capText()}` + ' with no emojis (wc -c -l), and prune if not. See the debug log for the error.'
export async function indexPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  if (next.called) return next(e)
  const call = e as unknown as Record<string, unknown>
  if (!TOOLS.has(String(call.tool))) return next(e)
  if (typeof call.file_path === 'string' && !/(^|[\\/])INDEX\.md$/i.test(call.file_path)) return next(e)
  const below = await next(e)
  if (below.deny !== undefined) return below
  return { ...below, additionalContext: [...(below.additionalContext ?? []), capCheckFailed()] }
}

// Registered by the merged register, chained with the other module's hook on 'classic.PostToolUse'.
export async function indexPostShell($: EngineInterface, e: Parameters<HookOf<'classic.PostToolUse'>>[1], next: Parameters<HookOf<'classic.PostToolUse'>>[2]) {
  const input = (e as { tool_input?: { command?: unknown } }).tool_input
  const command = typeof input?.command === 'string' ? input.command : JSON.stringify(input?.command ?? '')
  if (!NAMES_INDEX.test(command)) return next(e)
  const ran = await next(e)
  const home = await homeOf($)
  for (const root of brainRoots(home)) {
    const fp = `${root}/INDEX.md`
    if (!(await $.fs.exists(fp))) continue
    const problems = overCap(await $.fs.read(fp))
    return problems.length ? { ...ran, additionalContext: [...(ran.additionalContext ?? []), shellBlock(problems)] } : ran
  }
  return ran
}
export function indexPostShellCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PostToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PostToolUse'>>>[2]) {
  return next.called
      ? next(e)
      : { additionalContext: [`index-guard: the INDEX.md cap check could not run after that command. Check INDEX.md is under ${capText()} with wc -c -l, and prune if not.`] }
}
