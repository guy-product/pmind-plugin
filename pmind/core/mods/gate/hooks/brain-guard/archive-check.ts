import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { owners } from '../data'
import { homeOf } from '../shared/brain-config'
import { brainRoots, isArchivePath, nativePath, slash } from './paths'
import { psArgs } from './preserve'
export { brainRoots, nativePath, slash } from './paths'

// .claude/rules/drafts-and-archiving.md as warnings after a Bash or PowerShell call in the
// brain. Never blocks.
// - A `mv` or `git mv` from drafts/ to archive/drafts/ (or the older drafts-archive/;
//   any archive/ folder counts, isArchivePath in paths.ts): lists the brain files
//   that still name the moved file or folder, so cited facts get carried into
//   their canonical file and source/ links get retargeted (link target only).
// - A `git commit` in the brain whose new commit archives drafts (a rename
//   drafts/ -> archive/, or adds under archive/ with deletes
//   under drafts/) and does not touch archive/README.md: says to log the dated
//   line in its § Log. Only a commit made in the last 2 minutes is read, so a
//   failed commit never re-warns on an older one.

export const ARCHIVE_LOG = 'archive/README.md'
const RECENT_MS = 120_000


const words = (seg: string) => [...seg.matchAll(/"([^"]*)"|'([^']*)'|(\S+)/g)].map(m => m[1] ?? m[2] ?? m[3]!)
const segs = (p: string) => slash(p).toLowerCase().split('/')

// Each drafts/ path a mv or git mv in the command moves into an archive (archive/ or drafts-archive/).
export function archiveMoves(command: string): string[] {
  const out: string[] = []
  for (const seg of command.split(/&&|\|\||[;|\n]/)) {
    let w = words(seg.trim())
    if (w[0] === 'git') {
      w = w.slice(1)
      while (w[0] === '-C' || w[0] === '-c') w = w.slice(2)
    }
    // PowerShell moves too (Move-Item, its aliases, -Path and -Destination, `-Destination:x` too).
    const cmd = (w[0] ?? '').toLowerCase()
    if (!/^(?:mv|move-item|move|mi)$/.test(cmd)) continue
    let args = w.slice(1).filter(a => !a.startsWith('-'))
    if (cmd !== 'mv' || w.some(a => /^-(?:path|literalpath|lp|dest\w*)(?::|$)/i.test(a))) {
      const a = psArgs(w.slice(1))
      args = [...a.path, ...a.pos, ...a.dest]
    }
    if (args.length < 2) continue
    const dest = args[args.length - 1]!
    if (!isArchivePath(dest)) continue
    for (const s of args.slice(0, -1)) if (segs(s).includes('drafts') && !isArchivePath(s)) out.push(s)
  }
  return out
}

// The moved copy itself: archive/drafts/<name> or archive/drafts/YYYY-MM/<name>.
export const inArchiveDrafts = (f: string, name: string): boolean =>
  f.startsWith(`archive/drafts/${name}`) || (/^archive\/drafts\/\d{4}-\d{2}\//.test(f) && f.split('/')[3]?.startsWith(name) === true)

export const isCommit = (command: string) => /\bgit\b[^|;&\n]*\bcommit\b/.test(command)

// The repo the commit ran in: `git -C <dir> commit`, else the last `cd <dir>` before it, else the session cwd.
export const commitDir = (cmd: string, cwd: string, home: string): string => {
  const unq = (s: string) => s.replace(/^["']|["']$/g, '')
  const tilde = (s: string) => (s === '~' || s.startsWith('~/') ? home + s.slice(1) : s)
  const at = cmd.search(/\bgit\b[^|;&]*\bcommit\b/)
  const before = at < 0 ? cmd : cmd.slice(0, at)
  const c = /\bgit\s+-C\s+("[^"]+"|'[^']+'|\S+)[^|;&]*\bcommit\b/.exec(cmd)
  if (c) return nativePath(tilde(unq(c[1]!)))
  const cds = [...before.matchAll(/(?:^|[;&|]\s*)(?:cd|Set-Location|sl)\s+(?:-Path\s+)?("[^"]+"|'[^']+'|[^\s;&|]+)/gi)]
  return nativePath(cds.length ? tilde(unq(cds[cds.length - 1]![1]!)) : cwd)
}

// From `git show --name-status -M --format=` output: the archived paths, and whether the archive log changed.
// A repo path in an archive: archive/ at the top, or the older drafts-archive/.
const isArchived = (p: string) => p.startsWith('archive/') || p.startsWith('drafts-archive/')

export function archivedInCommit(nameStatus: string): { archived: string[]; logged: boolean } {
  const archived: string[] = []
  const added: string[] = []
  let deleted = false
  let logged = false
  for (const line of nameStatus.split('\n')) {
    const f = line.split('\t').map(slash)
    if (f.some(p => p === ARCHIVE_LOG)) logged = true
    if (/^R/.test(f[0]!) && f[1]?.startsWith('drafts/') && f[2] !== undefined && isArchived(f[2])) archived.push(f[2])
    if (f[0] === 'A' && f[1] !== undefined && f[1] !== ARCHIVE_LOG && isArchived(f[1])) added.push(f[1])
    if (f[0] === 'D' && f[1]?.startsWith('drafts/')) deleted = true
  }
  if (deleted) archived.push(...added)
  return { archived, logged }
}

export function moveNote(hits: Map<string, string[]>): string {
  const parts = [...hits].map(([name, files]) => {
    const src = files.filter(f => f.startsWith('source/'))
    const rest = files.filter(f => !f.startsWith('source/'))
    return (
      `  ${name}:\n` +
      (rest.length ? `${rest.map(f => `    - ${f}`).join('\n')}\n` : '') +
      (src.length ? `${src.map(f => `    - ${f} (source/: retarget the link to archive/drafts/, link target only)`).join('\n')}\n` : '')
    )
  })
  return (
    'archive-check: these brain files still name the draft you archived (.claude/rules/drafts-and-archiving.md). ' +
    'Carry any fact they cite from it into its canonical file, and promote any number, date, ticket id or ' + owners() + ' words it alone holds:\n' +
    parts.join('')
  )
}

export function commitNote(archived: string[]): string {
  return (
    `archive-check: the last commit archived ${archived.length} draft path${archived.length === 1 ? '' : 's'} with no line in ${ARCHIVE_LOG} § Log. ` +
    'Log each archive move with one dated line there in the same commit: what moved, where it lives now (.claude/rules/drafts-and-archiving.md); add it now and commit:\n' +
    archived.slice(0, 10).map(p => `  - ${p}`).join('\n')
  )
}

// Registered by the merged register, chained with the other module's hook on 'classic.PostToolUse'.
export async function archivePostShell($: EngineInterface, e: Parameters<HookOf<'classic.PostToolUse'>>[1], next: Parameters<HookOf<'classic.PostToolUse'>>[2]) {
  const r = await next(e)
  const input = (e as { tool_input?: Record<string, unknown> }).tool_input ?? {}
  if (typeof input.command !== 'string') return r
  const command = input.command
  const moves = archiveMoves(command)
  const commit = isCommit(command)
  if (!moves.length && !commit) return r
  const home = await homeOf($)
  const git = (dir: string, args: string[]) => $.process.run(['git', '-C', dir, ...args], { timeoutMs: 10_000 })
  const notes: string[] = []

  let root: string | undefined
  for (const c of brainRoots(home)) {
    if (await $.fs.exists(`${c}/INDEX.md`)) {
      root = c
      break
    }
  }
  if (!root) return r

  if (moves.length) {
    const hits = new Map<string, string[]>()
    for (const m of moves) {
      const name = slash(m).replace(/\/+$/, '').split('/').pop()!
      const res = await git(root, ['grep', '-l', '-F', '-e', name, '--', '*.md'])
      const files = res.exitCode === 0 ? res.stdout.split('\n').map(s => slash(s.trim())).filter(f => f && !f.startsWith(`drafts-archive/${name}`) && !f.startsWith(`drafts/${name}`) && !inArchiveDrafts(f, name)) : []
      if (files.length) hits.set(name, files)
    }
    if (hits.size) notes.push(moveNote(hits))
  }

  if (commit) {
    const dir = commitDir(command, await $.session.cwd(), home)
    const top = await git(dir, ['rev-parse', '--show-toplevel'])
    const t = slash(top.stdout.trim()).toLowerCase()
    if (top.exitCode === 0 && brainRoots(home).some(b => b.toLowerCase() === t)) {
      const show = await git(dir, ['show', '-M', '--name-status', '--format=%ct', 'HEAD'])
      if (show.exitCode === 0) {
        const [ct, ...rest] = show.stdout.trim().split('\n')
        const age = (await $.clock.now()) - Number(ct) * 1000
        const { archived, logged } = archivedInCommit(rest.join('\n'))
        if (age >= 0 && age <= RECENT_MS && archived.length && !logged) notes.push(commitNote(archived))
      }
    }
  }

  return notes.length ? { ...r, additionalContext: [...(r.additionalContext ?? []), ...notes] } : r
}
export function archivePostShellCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PostToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PostToolUse'>>>[2]) {
  return next(e)
}
