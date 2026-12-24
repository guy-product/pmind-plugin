// Two link and naming checks (the linking rules live in this hook; .claude/rules/source-preservation
// § Keep the original first).
// - In knowledge/ and decisions/, a new link to a brain-absolute path, and a
//   new relative link that does not resolve, get a warning (hard blocks only for sends,
//   writes and private files).
// - A new source/ markdown file off `source/<kind>/YYYY-MM-DD-<slug>.md` asks.
//   A file in a dated folder (source/adhoc/2026-10-15-x/1-a.md), INDEX.md and
//   README.md pass.

import { linkTargets } from './source-links'
import { norm } from './paths'

// A link target inside a brain root, written as an absolute path.
export function brainAbsolute(t: string, roots: string[], home: string): boolean {
  if (!/^(\/|~|[A-Za-z]:)/.test(t)) return false
  const p = norm(t, null, home)?.toLowerCase()
  return !!p && roots.some(r => {
    const root = r.toLowerCase().replace(/\/+$/, '')
    return p === root || p.startsWith(`${root}/`)
  })
}

export function linkDenial(rel: string, links: string[]): string {
  const list = [...new Set(links)].map(t => `  - ${t}`).join('\n')
  return (
    `source-links: links in the brain are relative, never brain-absolute. This change to ${rel} adds:\n${list}\n` +
    'Write the path relative to the file\'s own folder, counting the ../ depth. Rule: brain-guard links.ts (cut from .claude/rules/linking-and-citing.md 2026-11-28).'
  )
}

export function linkWarning(rel: string, links: string[]): string {
  const list = [...new Set(links)].map(t => `  - ${t}`).join('\n')
  return (
    `source-links: these new links in ${rel} do not resolve from its folder:\n${list}\n` +
    'Check the ../ depth and the file name, and fix the link if it is wrong. Rule: brain-guard links.ts (cut from .claude/rules/linking-and-citing.md 2026-11-28).'
  )
}

// The verdict on the links a change to `rel` adds (in `after`, not in `before`).
export async function linkCheck(
  rel: string,
  before: string,
  after: string,
  file: string,
  roots: string[],
  home: string,
  exists: (p: string) => Promise<boolean>,
): Promise<{ warn?: string }> {
  const old = linkTargets(before)
  const fresh = [...new Set(linkTargets(after))].filter(t => !old.includes(t))
  const absolute = fresh.filter(t => brainAbsolute(t, roots, home))
  if (absolute.length) return { warn: linkDenial(rel, absolute) }
  const dir = file.slice(0, file.lastIndexOf('/'))
  const broken: string[] = []
  for (const t of fresh) {
    if (/^(\/|~|[A-Za-z]:)/.test(t)) continue
    let path = t
    try {
      path = decodeURI(t)
    } catch {
      // keep it as written
    }
    const target = norm(path, dir, home)
    if (target && !(await exists(target))) broken.push(t)
  }
  return broken.length ? { warn: linkWarning(rel, broken) } : {}
}

const DATED = /^\d{4}-\d{2}-\d{2}-[^/]+$/
const DATED_DIR = /^\d{4}-\d{2}-\d{2}(-|$)/

// True when a source/ path (source/kind/name.md) is off the dated pattern.
export function offPattern(rel: string): boolean {
  const segs = rel.split('/')
  const name = segs[segs.length - 1] ?? ''
  if (/^(INDEX|README)\.md$/i.test(name)) return false
  if (segs.slice(1, -1).some(s => DATED_DIR.test(s))) return false
  return !(segs.length >= 3 && DATED.test(name))
}

export function namingAsk(rel: string): string {
  return (
    `source-links: ${rel} is a new source/ file off the name pattern source/<kind>/YYYY-MM-DD-<slug>.md. ` +
    'Rename it to fit, unless it belongs in a dated folder. Rule: .claude/rules/source-preservation.md.'
  )
}
