// brain-guard's paths: which files each guard covers, in one table (PATH_RULES), and the path
// helpers the six former mods each kept a copy of (four brainRoots, two norm, two slash and the
// notes, schema and memory brain-folder patterns), one copy each.
// Every predicate is the former mod's own, byte for byte, unless a comment says otherwise.

import { brainName, brainRoots as dataBrainRoots, gateKeys, isGenerated } from '../data'
import { norm, strings } from '../shared/brain-config'
import { escapeRx as esc } from '../shared/checks'

export const slash = (p: string) => p.replace(/\\/g, '/')

// Git Bash drive paths (/e/repos/x, /c/Users) as native Windows paths (E:/repos/x): what native git
// and the engine's fs calls can open there.
export const nativePath = (p: string) => slash(p).replace(/^\/([a-zA-Z])(?=\/|$)/, (_, d: string) => `${d.toUpperCase()}:`)

// Mac ~/Projects/the brain, Windows E:/repos/the brain (also /e/repos/... from Git Bash).
export const brainRoots = dataBrainRoots

// Any clone of the brain, any machine, any worktree of it: what a path is "in the brain" by name
// alone (notes-append, schema-check's playbooks).
export const brainTree = (): string => String.raw`${esc(brainName())}(?:\/\.claude\/worktrees\/[^/]+)?`
const brainSeg = (): RegExp => new RegExp(`/${esc(brainName())}/`, 'i')

// An absolute, normalised path: ~ expanded, relative paths against cwd, . and .. resolved.
export { norm }

// --- Archives ---------------------------------------------------------------------------------
// Archives live under one top-level archive/ folder, drafts in archive/drafts/YYYY-MM/<slug>/.
// The older drafts-archive/ folder still counts, so links and moves written before keep passing.

/** Path segments (lowercase) that are an archive: drafts-archive, or anything under archive/. */
export function isArchivePath(path: string): boolean {
  const s = slash(path).toLowerCase().split('/')
  return s.includes('drafts-archive') || s.includes('archive')
}

/** A link or path into live drafts/: a `drafts` segment with no archive/ before it. */
export function isLiveDraftsPath(path: string): boolean {
  const s = slash(path).toLowerCase().split('/')
  const i = s.indexOf('drafts')
  return i >= 0 && !s.slice(0, i).includes('archive')
}

// --- The predicates, one per path rule ---------------------------------------------------------

/** index-guard: the brain's root INDEX.md. */
export function isBrainIndex(abs: string | null, roots: string[]): boolean {
  if (!abs) return false
  const p = abs.toLowerCase()
  return roots.some(r => p === `${r.toLowerCase().replace(/\/+$/, '')}/index.md`)
}

/** index-guard: ~/.claude/projects/<project>/memory/MEMORY.md, and its git copy the memory mirror repo/memory/MEMORY.md
 */
export function isMemoryIndex(abs: string, home: string): boolean {
  const p = abs.toLowerCase()
  const h = home.toLowerCase().replace(/\/+$/, '')
  if (h && p.startsWith(`${h}/.claude/projects/`) && /^[^/]+\/memory\/memory\.md$/.test(p.slice(h.length + 18))) return true
  const mirror = gateKeys().memoryMirror
  if (typeof mirror !== 'string' || !mirror) return false
  return new RegExp(String.raw`\/${esc(mirror.toLowerCase())}\/(?:\.claude\/worktrees\/[^/]+\/)?memory\/memory\.md$`).test(p)
}

/** schema-check: the path under the brain (e.g. "decisions/2026-11-04-x.md") when it is a decision file. */
export function decisionRel(path: string, roots: string[]): string | undefined {
  const p = slash(path)
  const low = p.toLowerCase()
  for (const r of roots) {
    const root = r.toLowerCase()
    if (!low.startsWith(`${root}/decisions/`) || !low.endsWith('.md')) continue
    const rel = p.slice(root.length + 1)
    const base = rel.split('/').pop()!.toLowerCase()
    return ['index.md', '_schema.md', 'readme.md'].includes(base) ? undefined : rel
  }
  return undefined
}

/** schema-check: a brain skill's SKILL.md or a .claude/commands/ playbook. */
export function playbookRel(path: string): { rel: string; kind: 'skill' | 'command' } | undefined {
  const dirs = [...strings(gateKeys().skillDirs), 'core/skills', 'skills'].map(d => esc(d.replace(/^\/+|\/+$/g, '')))
  const m = new RegExp(String.raw`\/${esc(brainName())}\/(?:\.claude\/worktrees\/[^/]+\/)?((?:${dirs.join('|')})\/[^/]+\/SKILL\.md|(\.claude\/commands\/([^/]+\.md)))$`, 'i').exec(slash(path))
  if (!m) return undefined
  if (!m[2]) return { rel: m[1]!, kind: 'skill' }
  return /^(index|readme)\.md$/i.test(m[3]!) ? undefined : { rel: m[1]!, kind: 'command' }
}

/** schema-check note shapes: any .md in a brain clone. */
export const isBrainMd = (path: string): boolean => brainName() !== '' && /\.md$/i.test(path) && brainSeg().test(path)

/** notes-append: <brain>/notes/<name>.md (any machine, any worktree); relative paths against cwd. */
export function isNotesFile(filePath: string, cwd: string | null): boolean {
  const s = filePath.replace(/\\/g, '/')
  if (cwd === null && !/^([a-zA-Z]:)?\//.test(s) && !s.startsWith('~')) return false
  // ~ stays a folder name here: only the tail of the path is matched.
  const p = norm(s.replace(/^~/, '/~'), cwd, '')
  if (p === null) return false
  const m = /^(.*)\/notes\/[^/]+\.md$/i.exec(p)
  if (!m) return false
  return brainName() !== '' && new RegExp(String.raw`(^|\/)${brainTree()}$`, 'i').test(m[1]!)
}

/** done-log: the file config generatedFiles names with id done-log, written only by the script its `by` names (any machine, any clone). No such row: no done log, no check. */
export const isDoneLog = (path: string): boolean => isGenerated('done-log', slash(path))

/** source-links: the path under source/ of a .md (e.g. "source/adhoc/x.md"). */
export function sourceRel(path: string | null, roots: string[]): string | undefined {
  if (!path || !path.toLowerCase().endsWith('.md')) return undefined
  const p = path.toLowerCase()
  for (const r of roots) {
    const root = r.toLowerCase().replace(/\/+$/, '')
    if (p.startsWith(`${root}/source/`)) return path.slice(root.length + 1)
  }
  return undefined
}

/** source-links: the path under source/, any file type, or source/ itself. */
export function sourceAny(path: string | null, roots: string[]): string | undefined {
  if (!path) return undefined
  const p = path.toLowerCase()
  for (const r of roots) {
    const root = r.toLowerCase().replace(/\/+$/, '')
    if (p === `${root}/source` || p.startsWith(`${root}/source/`)) return path.slice(root.length + 1)
  }
  return undefined
}

/** source-preserved: whether a move of `from` (<brain>/source/ or a path under it) lands `to` under the same
 *  brain's archive/ (a move keeps the bytes; .claude/rules/source-preservation § Files already in source/). */
export function movesIntoArchive(from: string, to: string | undefined, roots: string[]): boolean {
  if (!to) return false
  const f = from.toLowerCase()
  const t = to.toLowerCase()
  return roots.some(r => {
    const root = r.toLowerCase().replace(/\/+$/, '')
    return (f === `${root}/source` || f.startsWith(`${root}/source/`)) && t.startsWith(`${root}/archive/`)
  })
}

/** source-links: the brain-relative path of a .md under knowledge/ or decisions/. */
export function citeRel(path: string | null, roots: string[]): string | undefined {
  if (!path || !path.toLowerCase().endsWith('.md')) return undefined
  const p = path.toLowerCase()
  for (const r of roots) {
    const root = r.toLowerCase().replace(/\/+$/, '')
    if (p.startsWith(`${root}/knowledge/`) || p.startsWith(`${root}/decisions/`)) return path.slice(root.length + 1)
  }
  return undefined
}

/** data-handoff: a shared data folder. */
export const DATA_DIR = /(^|\/)knowledge\/product\/(shared-data-files-[^/]+)\//i

export type Kind = 'csv' | 'sql' | 'readme' | 'xlsx'
/** data-handoff: a csv, sql, README.md or .xlsx in a shared data folder. */
export function kindOf(path: string): { kind: Kind; root: string; top: boolean } | undefined {
  const p = path.replace(/\\/g, '/')
  const m = DATA_DIR.exec(p)
  if (!m) return undefined
  const root = p.slice(0, m.index + m[0].length)
  const name = p.slice(p.lastIndexOf('/') + 1)
  const top = p === `${root}${name}`
  if (/\.xlsx$/i.test(name)) return { kind: 'xlsx', root, top }
  if (/\.csv$/i.test(name)) return { kind: 'csv', root, top }
  if (/\.sql$/i.test(name)) return { kind: 'sql', root, top }
  if (/^readme\.md$/i.test(name)) return { kind: 'readme', root, top }
  return undefined
}

// --- The table ---------------------------------------------------------------------------------
// One row per guard: the module that runs it, what it does, the files it covers, and a sample
// path it covers plus one it does not (paths.test.ts checks both, on the Mac and Windows roots).
// `covers` takes an absolute path with forward slashes and the roots of brainRoots(home).

export type PathRule = {
  rule: string
  module: 'source-links' | 'index-guard' | 'archive-check' | 'schema-check' | 'data-handoff' | 'notes-append' | 'done-log'
  does: string
  paths: string
  covers: (abs: string, roots: string[], home: string) => boolean
  sample: string
  nearMiss: string
}

export const PATH_RULES: readonly PathRule[] = [
  {
    rule: 'no-drafts-links',
    module: 'source-links',
    does: 'warns on a new markdown link into live drafts/ (archive/drafts/ and drafts-archive/ pass)',
    paths: '<brain>/source/**/*.md',
    covers: (p, roots) => sourceRel(p, roots) !== undefined,
    sample: 'source/calls/2026-10-01-acme.md',
    nearMiss: 'knowledge/product/x.md',
  },
  {
    rule: 'source-preserved',
    module: 'source-links',
    does: 'warns on an edit, rm or move of an existing source/ file, except a drafts/ link retarget to its archive path and a move into the brain archive/',
    paths: '<brain>/source/**',
    covers: (p, roots) => sourceAny(p, roots) !== undefined,
    sample: 'source/calls/2026-10-01-acme.csv',
    nearMiss: 'drafts/source/x.md',
  },
  {
    rule: 'cite-by-section, relative-links',
    module: 'source-links',
    does: 'warns on line-number citations, brain-absolute links and relative links that do not resolve',
    paths: '<brain>/knowledge/**/*.md, <brain>/decisions/**/*.md',
    covers: (p, roots) => citeRel(p, roots) !== undefined,
    sample: 'decisions/2026-11-04-x.md',
    nearMiss: 'drafts/2026-11-04-x/README.md',
  },
  {
    rule: 'INDEX.md header (ceiling)',
    module: 'index-guard',
    does: 'warns on INDEX.md over 15KB or 160 lines, with an emoji, or with wordy lines',
    paths: '<brain>/INDEX.md',
    covers: (p, roots) => isBrainIndex(p, roots),
    sample: 'INDEX.md',
    nearMiss: 'knowledge/INDEX.md',
  },
  {
    rule: 'memory-index',
    module: 'index-guard',
    does: 'warns on two rules on one MEMORY.md line and on links to rule files that do not exist',
    paths: '~/.claude/projects/*/memory/MEMORY.md, <gate.memoryMirror>/memory/MEMORY.md (a sibling of <brain>)',
    covers: (p, _roots, home) => isMemoryIndex(p, home),
    get sample() {
      return `../${gateKeys().memoryMirror ?? 'memory-mirror'}/memory/MEMORY.md`
    },
    get nearMiss() {
      return `../${gateKeys().memoryMirror ?? 'memory-mirror'}/memory/a-rule.md`
    },
  },
  {
    rule: 'archive-links, archive-log',
    module: 'archive-check',
    does: 'after a move of drafts/ into archive/drafts/ (or drafts-archive/), lists brain files that still name it; after an archiving commit, asks for the dated line in archive/README.md § Log',
    paths: 'a mv, git mv or Move-Item from <brain>/drafts/ into <brain>/archive/',
    covers: p => isArchivePath(p),
    sample: 'archive/drafts/2026-11/2026-11-01-x/README.md',
    nearMiss: 'drafts/2026-11-01-x/README.md',
  },
  {
    rule: 'decision-schema',
    module: 'schema-check',
    does: 'warns on a decision file with no Reopen if section (the provenance hook blocks on State, When and source tags)',
    paths: '<brain>/decisions/**/*.md (not INDEX.md, _SCHEMA.md, README.md)',
    covers: (p, roots) => decisionRel(p, roots) !== undefined,
    sample: 'decisions/2026-11-04-x.md',
    nearMiss: 'decisions/_SCHEMA.md',
  },
  {
    rule: 'playbook-shape',
    module: 'schema-check',
    does: 'warns on a skill or command that is not a playbook: numbered steps, a fence, a What went wrong table',
    paths: '<brain>/core/skills/*/SKILL.md (plus config gate.skillDirs), <brain>/.claude/commands/*.md',
    covers: p => playbookRel(p) !== undefined,
    sample: '.claude/commands/load.md',
    nearMiss: '.claude/commands/README.md',
  },
  {
    rule: 'note-shapes',
    module: 'schema-check',
    does: 'warns on 1:1 agendas, contributions and summaries off their shape',
    paths: '<brain>/**/*.md',
    covers: p => isBrainMd(p),
    sample: 'drafts/2026-11-20-sam-1on1-agenda.md',
    nearMiss: 'scripts/deslop.py',
  },
  {
    rule: 'shared-data-files',
    module: 'data-handoff',
    does: 'denies PII and test account rows; warns on .xlsx, a README with no Known errors or SQL fence, and the other format rules',
    paths: '<brain>/knowledge/product/shared-data-files-*/ (csv, sql, README.md, xlsx)',
    covers: p => kindOf(p) !== undefined,
    sample: 'knowledge/product/shared-data-files-owners/README.md',
    nearMiss: 'knowledge/product/owners/README.md',
  },
  {
    rule: 'notes-append-only',
    module: 'notes-append',
    does: 'warns on an edit, Write or shell call that drops or rewrites text in a notes file',
    paths: '<brain>/notes/*.md',
    covers: p => isNotesFile(p, null),
    sample: 'notes/2026-11-21.md',
    nearMiss: 'notes/2026-11/x.md',
  },
  {
    rule: 'done-log-by-script',
    module: 'done-log',
    does: 'warns on an Edit, Write or shell write of the done log; the script config generatedFiles names writes it (off with no done-log row)',
    paths: '<brain>/knowledge/org/done-log.md',
    covers: p => isDoneLog(p),
    sample: 'knowledge/org/done-log.md',
    nearMiss: 'knowledge/org/work-log.md',
  },
]
