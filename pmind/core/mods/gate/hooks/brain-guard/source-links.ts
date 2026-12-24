import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { warnBefore } from './warn'
import { toLf } from './edits'
import { ruleNote } from '../data'
import { citeDenial, citeRel, newCites } from './cite'
import { bashTargets, preserveDenial, psTargets, retargetOnly, sourceAny } from './preserve'
import { linkCheck, namingAsk, offPattern } from './links'
import { homeOf } from '../shared/brain-config'
import { brainRoots, isLiveDraftsPath, movesIntoArchive, nativePath, norm, sourceRel } from './paths'
export { brainRoots, norm, sourceRel } from './paths'

// source/ must never cite drafts/ (.claude/rules/drafts-and-archiving.md § A draft a canonical
// file depends on is not a draft). Replaces the source/ check of the archived
// validator, as a PreToolUse check. Since 0.2.0 (hard blocks only for sends, writes and
// private files) a new drafts/ link
// warns, and so does an edit of an existing source/ file (warn.ts).
//
// Rules kept from the validator:
// - Markdown links only. source/ files are verbatim captures, so a bare
//   drafts/... path inside quoted text can be someone's own words.
// - Code fences and inline code spans are ignored.
// - http, https, mailto and tel links pass; template targets ({{ }}, <...>) pass.
// - A target matches when one of its path segments is exactly `drafts` with no
//   `archive` segment before it, so drafts-archive/ and archive/drafts/YYYY-MM/<slug>/ pass:
//   source/ may cite an archive.
// - .md files under <brain>/source/ only.
// Also here: cite.ts (cite by section, never by line, on
// knowledge/ and decisions/) and preserve.ts (no edits to existing source/
// files, Edit, Write and Bash, except a link retarget to the draft's archive path).
// New here: only links the edit adds are flagged (the 12 links already in
// source/ stay), reference definitions `[x]: path` count as links, and
// backslash paths are read as slashes.

export const TOOLS = new Set(['Write', 'Edit', 'MultiEdit'])

const FENCE = /^ {0,3}(`{3,}|~{3,})(?![`~])[^\n]*\n[\s\S]*?^ {0,3}\1[`~]*[ \t]*$/gm
const INLINE_CODE = /`[^`\n]*`/g
const INLINE_LINK = /\[([^\]]*)\]\(([^)]+)\)/g
const REF_DEF = /^ {0,3}\[[^\]]+\]:[ \t]*(\S+)/gm
const SKIP_SCHEME = /^(https?:|mailto:|tel:)/i

function clean(raw: string): string | undefined {
  let t = raw.trim()
  const angle = /^<([^<>]*)>/.exec(t)
  if (angle) t = angle[1]!
  else t = t.split(/\s+/)[0] ?? ''
  t = t.replace(/\\/g, '/').split('#', 1)[0]!.split('?', 1)[0]!.trim()
  if (!t || SKIP_SCHEME.test(t)) return undefined
  if (t.includes('{{') || /[<>]/.test(t)) return undefined
  return t
}

// Every markdown link target in the text, code left out.
export function linkTargets(text: string): string[] {
  const body = text.replace(FENCE, '').replace(INLINE_CODE, '')
  const out: string[] = []
  for (const re of [INLINE_LINK, REF_DEF]) {
    for (const m of body.matchAll(re)) {
      const t = clean(m[m.length - 1]!)
      if (t) out.push(t)
    }
  }
  return out
}

// Every markdown link target in the text that points into drafts/.
export function draftLinks(text: string): string[] {
  return linkTargets(text).filter(t => isLiveDraftsPath(t))
}

// Targets in `after` beyond their count in `before`.
export function added(before: string, after: string): string[] {
  const seen = new Map<string, number>()
  for (const t of draftLinks(before)) seen.set(t, (seen.get(t) ?? 0) + 1)
  const out: string[] = []
  for (const t of draftLinks(after)) {
    const n = seen.get(t) ?? 0
    if (n > 0) seen.set(t, n - 1)
    else out.push(t)
  }
  return out
}

// ---------------------------------------------------------------------------
// Paths. Mac ~/Projects/the brain, Windows E:/repos/the brain
// (also /e/repos/... from Git Bash).

// The path under source/ (e.g. "source/adhoc/x.md"), or undefined.

// ---------------------------------------------------------------------------
// The file's text after the call, as the links it adds.

type Edit = { old_string: string; new_string: string; replace_all: boolean }

function str(v: unknown, name: string): string {
  if (typeof v !== 'string') throw new Error(`${name} is not a string`)
  return v
}

function edit(v: unknown, name: string): Edit {
  if (!v || typeof v !== 'object') throw new Error(`${name} is not an object`)
  const o = v as Record<string, unknown>
  if (o.replace_all !== undefined && typeof o.replace_all !== 'boolean') throw new Error(`${name}.replace_all is not a boolean`)
  return { old_string: str(o.old_string, `${name}.old_string`), new_string: str(o.new_string, `${name}.new_string`), replace_all: o.replace_all === true }
}

// Applies one edit. When old_string is not in the text, the tool itself will
// fail; the edit's own new_string is still judged against its old_string.
// On LF text: newLinks turns the file and each edit to LF first (edits.ts).
function apply(text: string, raw: Edit, stray: string[]): string {
  const e = { ...raw, old_string: toLf(raw.old_string), new_string: toLf(raw.new_string) }
  if (e.old_string === '') return text === '' ? e.new_string : text
  const i = text.indexOf(e.old_string)
  if (i < 0) {
    stray.push(...added(e.old_string, e.new_string))
    return text
  }
  if (e.replace_all) return text.split(e.old_string).join(e.new_string)
  return text.slice(0, i) + e.new_string + text.slice(i + e.old_string.length)
}

export function newLinks(call: Record<string, unknown>, current: string): string[] {
  if (call.tool === 'Write') return added(current, str(call.content, 'content'))
  const edits: Edit[] =
    call.tool === 'Edit'
      ? [edit(call, 'edit')]
      : (() => {
          if (!Array.isArray(call.edits)) throw new Error('edits is not an array')
          return call.edits.map((x, i) => edit(x, `edits[${i}]`))
        })()
  const stray: string[] = []
  let text = toLf(current)
  for (const e of edits) text = apply(text, e, stray)
  return [...added(toLf(current), text), ...stray]
}

export function denial(rel: string, links: string[]): string {
  const list = [...new Set(links)].map(t => `  - ${t}`).join('\n')
  return (
    `source-links: \`source/\` must never cite \`drafts/\`. This ${links.length === 1 ? 'link' : 'change'} in ${rel} adds:\n${list}\n` +
    'Point the anchor at its canonical `knowledge/` home, or copy what it needs into the anchor body ' +
    `(a draft a canonical file depends on is not a draft${ruleNote('source-links')}). Links already in the file are not affected.`
  )
}

// The text a Write, Edit or MultiEdit leaves in the file, in LF (compare it with toLf(current)).
export function after(call: Record<string, unknown>, current: string): string {
  if (call.tool === 'Write') return toLf(str(call.content, 'content'))
  const edits: Edit[] =
    call.tool === 'Edit'
      ? [edit(call, 'edit')]
      : (() => {
          if (!Array.isArray(call.edits)) throw new Error('edits is not an array')
          return call.edits.map((x, i) => edit(x, `edits[${i}]`))
        })()
  return edits.reduce((t, e) => apply(t, e, []), toLf(current))
}

const GLOB = /[*?[]/
const SHELLS = new Set(['Bash', 'PowerShell'])

// Registered by the merged register, chained with the other module's hook on 'classic.PreToolUse'.
// Filters by name itself: a matcher on classic.PreToolUse trips TS2589 (see rule-locks).
export async function srcPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Record<string, unknown>
  if (SHELLS.has(String(call.tool))) {
    // Source preservation, Bash and PowerShell side.
    const command = str(call.command, 'command')
    const home = await homeOf($)
    const roots = brainRoots(home)
    const read = call.tool === 'Bash' ? bashTargets : psTargets
    for (const { p, how, to } of read(command, await $.session.cwd(), home)) {
      const rel = sourceAny(p, roots)
      if (!rel) continue
      // A move into the brain's archive/ keeps the bytes (source-preservation.md).
      if (movesIntoArchive(p, to, roots)) continue
      if (GLOB.test(rel) || (await $.fs.exists(nativePath(p)))) return warnBefore(e, next, preserveDenial(rel, `This command (${how})`))
    }
    return next(e)
  }
  if (!TOOLS.has(String(call.tool))) return next(e)
  const given = str(call.file_path, 'file_path')
  const home = await homeOf($)
  const roots = brainRoots(home)
  const abs = norm(given, await $.session.cwd(), home)
  const fp = nativePath(abs ?? given)
  // Cite by section, never by line number: a .md under knowledge/ or decisions/.
  // Since 0.2.0 (hard blocks only for sends, writes and private files) line
  // citations and brain-absolute links warn: the call runs and the fix text rides along.
  const crel = citeRel(abs, roots)
  if (crel) {
    const warns: string[] = []
    const cites = await newCites(call, async () => ((await $.fs.exists(fp)) ? await $.fs.read(fp) : ''))
    if (cites.length) warns.push(citeDenial(crel, cites))
    // Links the call adds: brain-absolute ones, and relative ones that do not resolve from the
    // file's folder, get a warning.
    const current = (await $.fs.exists(fp)) ? await $.fs.read(fp) : ''
    const v = await linkCheck(crel, toLf(current), after(call, current), abs!, roots, home, p => $.fs.exists(nativePath(p)))
    if (v.warn) warns.push(v.warn)
    return withWarns(await next(e), warns)
  }
  const any = sourceAny(abs, roots)
  if (!any) return next(e)
  const exists = await $.fs.exists(fp)
  const rel = sourceRel(abs, roots)
  if (rel) {
    // A missing file is empty (a new file); any other read failure throws, and the call passes.
    const current = exists ? await $.fs.read(fp) : ''
    // A new drafts/ link warns, and so does an edit of an existing source/ file.
    const links = newLinks(call, current)
    const warns = links.length ? [denial(rel, links)] : []
    if (exists && !retargetOnly(toLf(current), after(call, current)))
      return warnBefore(e, next, [preserveDenial(rel, `This ${String(call.tool)}`), ...warns].join('\n\n'))
    // A new source/ file off the dated name pattern asks.
    if (exists || !offPattern(rel)) return withWarns(await next(e), warns)
    const below = await next(e)
    if (below.deny !== undefined) return below
    const context = [...(below.additionalContext ?? []), ...warns]
    return {
      ask: namingAsk(rel),
      ...(below.updatedInput ? { updatedInput: below.updatedInput } : {}),
      ...(context.length ? { additionalContext: context } : {}),
    }
  }
  // Not markdown: no link retarget can apply.
  return exists ? warnBefore(e, next, preserveDenial(any, `This ${String(call.tool)}`)) : next(e)
}

// A result with warnings added to its additionalContext; a deny from below stays as it is.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function withWarns(below: any, warns: string[]) {
  if (!warns.length || below.deny !== undefined) return below
  return { ...below, additionalContext: [...(below.additionalContext ?? []), ...warns] }
}
// Warnings only, so a check that fails lets the call go on.
export function srcPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return next(e)
}
