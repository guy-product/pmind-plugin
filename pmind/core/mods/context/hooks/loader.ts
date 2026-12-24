import type { EngineInterface } from 'claude-code'

// The loader: rules files carry `loads_on:` globs in their front matter (`paths:` is read the
// same way, for a brain whose rules sit in .claude/rules/). When a Read, Edit, Write, MultiEdit,
// Grep or Glob touches a path under brainRoot, every rules file whose glob matches the
// brain-relative path is added as context after the tool result: once per rule per agent loop
// (the main thread and each subagent apart), and again after a /clear or a compaction of that
// loop. `loads_on: index` never path-loads: the rules index line for that file is always on.
//
// It acts in every session, the brain's own included: Claude Code loads .claude/rules/ by itself
// in a session started at the brain root, but never the rulesRoots folders, so there the tool.call
// side (register.ts) leaves .claude/rules/ out; elsewhere it loads it. It never blocks; an error
// adds nothing. Only type imports here, so a plain `node` run of the disk checks
// (tests/disk.mjs) can load this file as it is.

type Fs$ = Pick<EngineInterface, 'fs'>
type State$ = Pick<EngineInterface, 'state'>

export const TOOLS: ReadonlySet<string> = new Set(['Read', 'Edit', 'Write', 'MultiEdit', 'Grep', 'Glob'])
export const INDEX = 'index'
/** Rules roots when the config names none: a brain that keeps its rules in .claude/rules/. */
export const DEFAULT_ROOTS: readonly string[] = ['.claude/rules']
/** Folders under a rules root that hold retired text, never live rules. */
export const SKIP_DIRS: ReadonlySet<string> = new Set(['archive', 'node_modules', '.git'])
const injectedRef = { plugin: 'context', key: 'injected' } as const

export type Rule = {
  /** Brain-relative path of the rules file, e.g. `rules/writing/voice.md`. */
  path: string
  /** The rules root it sits in, brain-relative. */
  root: string
  /** Its folder under that root (`writing`), or '' for a file at the root. */
  folder: string
  /** Every `loads_on:` (or `paths:`) value, `index` included. */
  globs: string[]
  body: string
}

// ---------------------------------------------------------------------------
// Front matter and globs

/** Split on the commas outside braces: `a/**, *.{ts,tsx}` is two values. */
function splitTop(s: string): string[] {
  const out = ['']
  let depth = 0
  for (const c of s) {
    if (c === '{') depth++
    else if (c === '}') depth = Math.max(0, depth - 1)
    if (c === ',' && depth === 0) out.push('')
    else out[out.length - 1] += c
  }
  return out
}

/** The front matter's list values by key, and the text after it; undefined with no front matter. */
export function frontMatter(text: string): { fields: Record<string, string[]>; body: string } | undefined {
  const t = text.replace(/^﻿/, '').replace(/\r\n/g, '\n')
  const m = /^---\n([\s\S]*?)\n---[ \t]*(?:\n|$)/.exec(t)
  if (!m) return undefined
  const fields: Record<string, string[]> = {}
  let at: string | undefined
  const unquote = (v: string) => v.trim().replace(/^["']|["']$/g, '').trim()
  for (const line of (m[1] ?? '').split('\n')) {
    const key = /^(\w[\w-]*):\s*(.*)$/.exec(line)
    if (key) {
      at = key[1]!
      const list: string[] = (fields[at] = [])
      const inline = (key[2] ?? '').trim()
      if (inline) {
        // key: "a/**"  or  key: ["a/**", "b/**"]
        for (const v of splitTop(inline.replace(/^\[|\]$/g, ''))) if (unquote(v)) list.push(unquote(v))
      }
      continue
    }
    const item = /^\s*-\s*(.+?)\s*$/.exec(line)
    if (at && item && unquote(item[1] ?? '')) fields[at]!.push(unquote(item[1] ?? ''))
  }
  return { fields, body: t.slice(m[0].length).trim() }
}

/** The text with its front matter cut off. */
export const bodyOf = (text: string): string => frontMatter(text)?.body ?? text.replace(/^﻿/, '').replace(/\r\n/g, '\n').trim()

/** A rules file from its text, or undefined when it has no `loads_on:` or `paths:` values. */
export function parseRule(path: string, root: string, text: string): Rule | undefined {
  const fm = frontMatter(text)
  if (!fm) return undefined
  const globs = [...(fm.fields.loads_on ?? []), ...(fm.fields.paths ?? [])]
  if (!globs.length) return undefined
  const under = path.slice(root.length + 1)
  const folder = under.includes('/') ? under.slice(0, under.lastIndexOf('/')) : ''
  return { path, root, folder, globs, body: fm.body }
}

/** The globs a rule path-loads on: every value but `index`. */
export const pathGlobs = (rule: Rule): string[] => rule.globs.filter(g => g.toLowerCase() !== INDEX)
export const isIndexOnly = (rule: Rule): boolean => pathGlobs(rule).length === 0

// A gitignore-style glob over a brain-relative path: `**` spans folders, `*` and `?` stay inside
// one, `{a,b}` is either. Case-blind (macOS and Windows disks are). Globs are written for the
// repo root, the way check_cites reads them.
export function globRe(glob: string): RegExp {
  let re = ''
  const g = glob.replace(/\\/g, '/').replace(/^\.?\//, '')
  let brace = 0
  for (let i = 0; i < g.length; i++) {
    const c = g[i]!
    if (c === '*' && g[i + 1] === '*') {
      if (g[i + 2] === '/') {
        re += '(?:.*/)?'
        i += 2
      } else {
        re += '.*'
        i += 1
      }
    } else if (c === '*') re += '[^/]*'
    else if (c === '?') re += '[^/]'
    else if (c === '{') {
      brace++
      re += '(?:'
    } else if (c === '}' && brace > 0) {
      brace--
      re += ')'
    } else if (c === ',' && brace > 0) re += '|'
    else re += c.replace(/[.+^${}()|[\]\\]/g, '\\$&')
  }
  try {
    return new RegExp(`^${re}$`, 'i')
  } catch {
    return /(?!)/ // a glob that does not parse matches nothing, and stops no other rule
  }
}

const reCache = new Map<string, RegExp>()
const reOf = (g: string): RegExp => {
  let r = reCache.get(g)
  if (!r) reCache.set(g, (r = globRe(g)))
  return r
}

export const matches = (rule: Rule, rel: string): boolean => pathGlobs(rule).some(g => reOf(g).test(rel))

/** File names the last part of a glob could match: `*.{ts,tsx}` gives x.ts and x.tsx. */
export function sampleNames(glob: string): string[] {
  const last = glob.replace(/\\/g, '/').split('/').pop() ?? ''
  const m = /^(.*?)\{([^{}]*)\}(.*)$/.exec(last)
  if (m) return m[2]!.split(',').flatMap(a => sampleNames(`${m[1]}${a}${m[3]}`))
  return [last.replace(/[*?]+/g, 'x')]
}

/** True when a Grep or Glob on the folder `rel` covers files the rule is for. `search` is the
 *  call's own file glob: when it names a file type, only that type counts. With none, a rule's
 *  glob counts by its own file type, unless it opens on a wildcard (`**\/*.sql` names no folder). */
export function matchesFolder(rule: Rule, rel: string, search: unknown): boolean {
  if (matches(rule, rel) || matches(rule, `${rel}/x.md`)) return true
  const asked = typeof search === 'string' && !search.startsWith('!') ? sampleNames(search).filter(n => !/^(?:x(?:\.x)?)?$/.test(n)) : []
  if (asked.length) return asked.some(n => matches(rule, `${rel}/${n}`))
  return pathGlobs(rule).some(g => /^[^*?].*\*[^/]*$/.test(g) && sampleNames(g).some(n => reOf(g).test(`${rel}/${n}`)))
}

/** The context text for one rule. */
export function note(rule: Rule, rel: string, brainRoot: string): string {
  const dir = rule.path.includes('/') ? rule.path.slice(0, rule.path.lastIndexOf('/')) : ''
  return (
    `context: ${rel} matches the rules file ${rule.path} (loads_on: ${pathGlobs(rule).join(', ')}). ` +
    `Follow it for this and every later touch of those paths in this agent loop; it is shown once. ` +
    `Relative links in it resolve from ${brainRoot}/${dir}/.\n\n${rule.body}`
  )
}

/** The text a whole rules folder adds, for an agent brief that names it. */
export function folderNote(rule: Rule, folder: string, brainRoot: string): string {
  const dir = rule.path.includes('/') ? rule.path.slice(0, rule.path.lastIndexOf('/')) : ''
  return (
    `context: the agent brief names ${folder}/, so its rules file ${rule.path} is added. ` +
    `Relative links in it resolve from ${brainRoot}/${dir}/.\n\n${rule.body}`
  )
}

// ---------------------------------------------------------------------------
// Reading the rules folders

/** The rules roots, brain-relative: config `rulesRoots`, else DEFAULT_ROOTS. */
export function rulesRootsOf(config: Record<string, unknown>): string[] {
  const v = config.rulesRoots
  const roots = Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string' && x.trim() !== '').map(x => x.trim().replace(/\\/g, '/').replace(/^\.\/|\/+$/g, '')) : []
  return roots.length ? roots : [...DEFAULT_ROOTS]
}

// Rule files parsed so far, by absolute path, with the mtime they were read at.
const parsed = new Map<string, { mtimeMs: number; rule: Rule | undefined }>()

/** Every rules file under the roots, recursively (archive folders left out), sorted by path. */
export async function loadRules($: Fs$, brainRoot: string, roots: readonly string[]): Promise<Rule[]> {
  const rules: Rule[] = []
  const walk = async (rel: string, root: string, depth: number): Promise<void> => {
    if (depth > 6) return
    let entries
    try {
      entries = await $.fs.list(`${brainRoot}/${rel}`)
    } catch {
      return
    }
    for (const f of entries) {
      const child = `${rel}/${f.name}`
      if (f.kind === 'dir') {
        if (!SKIP_DIRS.has(f.name.toLowerCase())) await walk(child, root, depth + 1)
        continue
      }
      if (f.kind !== 'file' || !f.name.toLowerCase().endsWith('.md')) continue
      const abs = `${brainRoot}/${child}`
      const cached = parsed.get(abs)
      let r: Rule | undefined
      if (cached !== undefined && f.mtimeMs && cached.mtimeMs === f.mtimeMs) r = cached.rule
      else {
        try {
          r = parseRule(child, root, String(await $.fs.read(abs)))
        } catch {
          r = undefined
        }
        parsed.set(abs, { mtimeMs: f.mtimeMs ?? 0, rule: r })
      }
      if (r) rules.push(r)
    }
  }
  for (const root of roots) await walk(root, root, 0)
  return rules.sort((a, b) => a.path.localeCompare(b.path))
}

// ---------------------------------------------------------------------------
// Once per rule per agent loop

export const seenKey = (loop: string, rulePath: string) => `${loop}:${rulePath}`
export const loopOf = (agentId: unknown): string => (typeof agentId === 'string' && agentId !== '' ? agentId : 'main')

/** Marks the rules shown in `loop`; answers the ones not shown there before. Race-safe. */
export async function reserve<T extends { path: string }>($: State$, loop: string, hit: readonly T[]): Promise<T[]> {
  for (let attempt = 0; attempt < 8; attempt++) {
    const held = await $.state.get(injectedRef)
    const seen: string[] = held.value ?? []
    const fresh = hit.filter(r => !seen.includes(seenKey(loop, r.path)))
    if (!fresh.length) return []
    const set = await $.state.set(injectedRef, [...seen, ...fresh.map(r => seenKey(loop, r.path))], { ifVersion: held.version })
    if (set.isSet) return fresh
  }
  return []
}

/** Forgets what `loop` was shown (a compaction of it), or everything (`undefined`: a /clear). */
export async function forget($: State$, loop?: string): Promise<void> {
  for (let attempt = 0; attempt < 8; attempt++) {
    const held = await $.state.get(injectedRef)
    const seen: string[] = held.value ?? []
    const kept = loop === undefined ? [] : seen.filter(k => !k.startsWith(`${loop}:`))
    if (kept.length === seen.length && loop !== undefined) return
    if ((await $.state.set(injectedRef, kept, { ifVersion: held.version })).isSet) return
  }
}

/** The path a tool call touches: file_path for the file tools, path for Grep and Glob. */
export function touchedPath(call: Record<string, unknown>): string | undefined {
  const tool = String(call.tool)
  if (!TOOLS.has(tool)) return undefined
  const p = tool === 'Grep' || tool === 'Glob' ? call.path : call.file_path
  return typeof p === 'string' && p.trim() !== '' ? p : undefined
}

/** For a Glob with no path, the brain-relative part of its pattern before any wildcard. */
export function globBase(pattern: unknown): string | undefined {
  if (typeof pattern !== 'string') return undefined
  const cut = pattern.replace(/\\/g, '/').split(/[*?{[]/)[0] ?? ''
  return cut.replace(/\/+$/, '') || undefined
}
