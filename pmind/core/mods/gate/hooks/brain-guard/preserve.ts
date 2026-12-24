import { cdStays, forkPlace, headOf, movePlace, parse, PerGroup, placeAt, resolve, unwrap, type Place, type Simple } from '../shared/shell'
import { sourceAny } from './paths'
export { sourceAny } from './paths'

// Source preservation (.claude/rules/source-preservation.md): `source/` is never edited after creation, except a link
// retarget to the draft's archive path (`archive/drafts/`, or the older `drafts-archive/`). New files under source/ are allowed.
// - Edit, MultiEdit and Write of a file that already exists under
//   <brain>/source/ warn, any file type.
// - The one exception (.claude/rules/drafts-and-archiving.md): a .md change whose only difference is markdown link
//   targets moved from drafts/ to drafts-archive/, link target only. Each
//   changed target must equal its old one with one `drafts` segment renamed
//   `drafts-archive`; nothing else in the file may change.
// - Bash: sed -i, perl -i, redirects (> and >>), tee, truncate, mv (either
//   end), rm, unlink, shred, srm, trash, and cp, rsync, install or ditto onto a file that exists under
//   source/ warn. A glob under source/ in one of those commands counts
//   as existing. `git mv` and `git rm` count as mv and rm (since 0.5.3).
// - One more exception (.claude/rules/source-preservation.md):
//   a mv, git mv or Move-Item of a source/ file into the same brain's archive/ is allowed, since
//   a move keeps the bytes. rm, edits, and a move to anywhere else warn.

const INLINE_TARGET = /(\[[^\]]*\]\()([^)]+)(\))/g
const REF_TARGET = /^( {0,3}\[[^\]]+\]:[ \t]*)(\S+)()/gm

type Span = { start: number; end: number; target: string }

function targets(text: string): Span[] {
  const out: Span[] = []
  for (const re of [INLINE_TARGET, REF_TARGET])
    for (const m of text.matchAll(re)) {
      const start = (m.index ?? 0) + m[1]!.length
      out.push({ start, end: start + m[2]!.length, target: m[2]! })
    }
  return out.sort((a, b) => a.start - b.start)
}

function skeleton(text: string, spans: Span[]): string {
  let out = ''
  let at = 0
  for (const s of spans) {
    if (s.start < at) continue
    out += text.slice(at, s.start) + '\u0000'
    at = s.end
  }
  return out + text.slice(at)
}

// Whether `after` is `before` with one `drafts` path segment renamed to `drafts-archive`, or
// replaced by `archive/drafts` or `archive/drafts/YYYY-MM` (the archive layout).
function retarget(before: string, after: string): boolean {
  const b = before.split('/')
  const a = after.split('/')
  if (toArchive(b, a)) return true
  if (a.length !== b.length) return false
  let changed = 0
  for (let i = 0; i < b.length; i++) {
    if (a[i] === b[i]) continue
    if (b[i]!.toLowerCase() !== 'drafts' || a[i]!.toLowerCase() !== 'drafts-archive') return false
    changed++
  }
  return changed === 1
}

// drafts/<rest> -> archive/drafts/<rest> or archive/drafts/YYYY-MM/<rest>, the prefix unchanged.
function toArchive(b: string[], a: string[]): boolean {
  const i = b.findIndex(s => s.toLowerCase() === 'drafts')
  if (i < 0 || b.slice(0, i).some(s => s.toLowerCase() === 'archive')) return false
  const month = /^\d{4}-\d{2}$/.test(a[i + 2] ?? '') && a.length === b.length + 2 ? 1 : 0
  if (a.length !== b.length + 1 + month) return false
  const same = (x: string[], y: string[]) => x.length === y.length && x.every((s, k) => s === y[k])
  return (
    same(a.slice(0, i), b.slice(0, i)) &&
    a[i]!.toLowerCase() === 'archive' &&
    a[i + 1]!.toLowerCase() === 'drafts' &&
    same(a.slice(i + 2 + month), b.slice(i + 1))
  )
}

// True when the change is only drafts/ -> archive link retargets (archive/drafts/ or drafts-archive/).
export function retargetOnly(before: string, after: string): boolean {
  if (before === after) return false
  const sb = targets(before)
  const sa = targets(after)
  if (sb.length !== sa.length || skeleton(before, sb) !== skeleton(after, sa)) return false
  return sb.every((s, i) => s.target === sa[i]!.target || retarget(s.target, sa[i]!.target))
}

// The path under source/ (e.g. "source/adhoc/x.md"), any file type, or undefined.

export function preserveDenial(rel: string, how: string): string {
  return (
    `source-links: \`source/\` files are never edited after creation. ${how} changes ${rel}, which already exists. ` +
    'Save new material as a new file under `source/`, and put edits in the canonical file that cites it. ' +
    'The exceptions: retargeting a `drafts/` link to its `archive/drafts/` path (or `drafts-archive/`), link target only; ' +
    'and a verbatim move (mv or git mv) into `archive/source/<same path>`.'
  )
}

// ---------------------------------------------------------------------------
// Bash.

const SHELLS = new Set(['bash', 'sh', 'zsh'])
const COPIERS = new Set(['cp', 'rsync', 'install', 'ditto'])
const base = (p: string) => p.split('/').pop() ?? p

// Command substitutions left inside quoted words: "$(...)" and `...`.
export function substitutions(w: string): string[] {
  const out: string[] = []
  for (let i = 0; i < w.length; i++) {
    if (w[i] === '$' && w[i + 1] === '(') {
      let d = 1
      let j = i + 2
      for (; j < w.length && d; j++) d += w[j] === '(' ? 1 : w[j] === ')' ? -1 : 0
      out.push(w.slice(i + 2, d ? j : j - 1))
      i = j - 1
    } else if (w[i] === '`') {
      const j = w.indexOf('`', i + 1)
      out.push(w.slice(i + 1, j < 0 ? w.length : j))
      i = j < 0 ? w.length : j
    }
  }
  return out
}

// `top` is the folder the command starts in; a cd, pushd or popd is followed inside the subshell or
// pipeline part it sits in, never past it.
function eachCommand(command: string, top: Place, home: string, fn: (w: string[], s: Simple, dir: string | null) => void, depth = 0): void {
  if (depth > 10) return
  const places = new PerGroup(top, forkPlace)
  for (const s of parse(command)) {
    const at = places.of(s)
    for (const inner of s.subs) eachCommand(inner, forkPlace(at), home, fn, depth + 1)
    const w = unwrap(s.words)
    const cmd = headOf(w[0])
    if (SHELLS.has(cmd)) {
      const ci = w.slice(1).findIndex(a => /^-[a-z]*c$/.test(a))
      if (ci >= 0) {
        eachCommand(w[ci + 2] ?? '', forkPlace(at), home, fn, depth + 1)
        continue
      }
    }
    if (cmd === 'eval') {
      eachCommand(w.slice(1).join(' '), at, home, fn, depth + 1)
      continue
    }
    if (cmd === 'cd' || cmd === 'pushd' || cmd === 'popd') {
      const t = cmd === 'popd' ? '-' : w.slice(1).find(a => !a.startsWith('-')) ?? '~'
      const d = t === '-' ? null : resolve(t, at.dir, home)
      if (cdStays(s)) movePlace(at, cmd, d && /[$*?`]/.test(d) ? null : d)
      continue
    }
    fn(w, s, at.dir)
  }
}

const inPlace = (args: string[]) => args.some(a => /^--in-place/.test(a) || /^-[a-zA-Z]*i/.test(a))

// Every path a Bash command changes, deletes or overwrites, with the command
// that does it. Relative paths follow cd; unresolvable ones are dropped.
// A mv source carries `to`: where it lands, resolved, when the destination resolves. `appends`
// marks a write that keeps what the file holds (>>, tee -a, Add-Content).
export type Target = { p: string; how: string; to?: string; appends?: boolean }
type Add = (raw: string | undefined, how: string, dir: string | null, o?: { to?: string; appends?: boolean }) => void

// `git [-C dir] [-c k=v] mv|rm ...` as ['mv' | 'rm', args, dir], else undefined.
function gitMoveOrRm(w: string[], dir: string | null, home: string): { cmd: string; args: string[]; dir: string | null } | undefined {
  if (headOf(w[0]) !== 'git') return undefined
  let i = 1
  let d = dir
  while (i < w.length && (w[i] === '-C' || w[i] === '-c' || /^--(?:git-dir|work-tree)=/.test(w[i]!) || w[i] === '--no-pager')) {
    if (w[i] === '-C') d = resolve(w[i + 1] ?? '', d, home)
    i += w[i] === '-C' || w[i] === '-c' ? 2 : 1
  }
  const sub = w[i]
  return sub === 'mv' || sub === 'rm' ? { cmd: sub, args: w.slice(i + 1), dir: d } : undefined
}

export function bashTargets(command: string, cwd: string | null, home: string): Target[] {
  const out: Target[] = []
  const add = adder(out, home, p => p)
  eachCommand(command, placeAt(cwd ? cwd.replace(/\\/g, '/') : null), home, (w, s, dir) => {
    for (const r of s.redirects) add(r, 'A redirect', dir, { appends: s.appends.includes(r) })
    posixTargets(w, dir, home, add)
  })
  return out
}

const adder = (out: Target[], home: string, read: (p: string) => string): Add => (raw, how, dir, o = {}) => {
  if (!raw || /^[<>]\(/.test(raw)) return // >( ) is a command, not a file
  const p = resolve(read(raw), dir, home)
  const to = o.to ? resolve(read(o.to), dir, home) : null
  if (p) out.push({ p, how, ...(to ? { to } : {}), ...(o.appends ? { appends: true } : {}) })
}

// The files a Unix command or a git mv or rm changes, redirects left out.
function posixTargets(w0: string[], at: string | null, home: string, push: Add): void {
  const git = gitMoveOrRm(w0, at, home)
  const w = git ? [git.cmd, ...git.args] : w0
  const dir = git ? git.dir : at
  const add = (raw: string | undefined, how: string, to?: string, appends?: boolean) => push(raw, how, dir, { to, appends })
  {
    const cmd = headOf(w[0])
    const args = w.slice(1)
    const pos = args.filter(a => !a.startsWith('-'))
    const how = git ? `git ${git.cmd}` : cmd
    const appends = cmd === 'tee' && args.some(a => /^-[a-zA-Z]*a/.test(a) || a === '--append')
    if (((cmd === 'sed' || cmd === 'gsed' || cmd === 'perl') && inPlace(args)) || cmd === 'tee' || cmd === 'truncate' || cmd === 'rm' || cmd === 'unlink' || cmd === 'shred' || cmd === 'srm' || cmd === 'trash')
      for (const a of pos) add(a, cmd === 'sed' || cmd === 'gsed' || cmd === 'perl' ? `${cmd} -i` : how, undefined, appends)
    if ((cmd === 'mv' || COPIERS.has(cmd)) && pos.length >= 2) {
      const dest = pos[pos.length - 1]!
      const srcs = pos.slice(0, -1)
      // A folder destination (trailing slash or no extension) receives each source by name.
      const folder = dest.endsWith('/') || !base(dest).includes('.')
      const landing = (src: string) => (folder ? `${dest.replace(/\/+$/, '')}/${base(src)}` : dest)
      // mv takes its sources away, so each one counts as changed; `to` says where it went.
      if (cmd === 'mv') for (const a of srcs) add(a, how, landing(a))
      if (folder) for (const src of srcs) add(landing(src), how)
      else add(dest, how)
    } else if (cmd === 'mv') for (const a of pos) add(a, how)
  }
}

// ---------------------------------------------------------------------------
// PowerShell. The same Bash reader splits the command (PowerShell shares ; |
// && || quotes and > >> redirects), after three PowerShell-only rewrites:
// backslashes become slashes (PowerShell never escapes with them), a backtick
// escape keeps its character (a backtick newline joins lines), and a leading
// $HOME or $env:USERPROFILE becomes ~. Set-Content, Add-Content, Out-File,
// Clear-Content, Remove-Item, Move-Item (either end), Copy-Item and
// Rename-Item (either name) and Tee-Object onto a file under source/ count, with redirects, and so
// do the Unix commands and git mv or rm (Git for Windows puts them on PATH).

const PS_ALIAS: Record<string, string> = {
  sc: 'set-content', ac: 'add-content', clc: 'clear-content',
  del: 'remove-item', erase: 'remove-item', rd: 'remove-item', ri: 'remove-item', rm: 'remove-item', rmdir: 'remove-item',
  mi: 'move-item', move: 'move-item', mv: 'move-item',
  cpi: 'copy-item', copy: 'copy-item', cp: 'copy-item',
  rni: 'rename-item', ren: 'rename-item',
  sl: 'set-location', cd: 'set-location', chdir: 'set-location', pushd: 'push-location', popd: 'pop-location',
  tee: 'tee-object',
}
const PS_NAME: Record<string, string> = {
  'set-content': 'Set-Content', 'add-content': 'Add-Content', 'out-file': 'Out-File', 'clear-content': 'Clear-Content',
  'remove-item': 'Remove-Item', 'move-item': 'Move-Item', 'copy-item': 'Copy-Item', 'rename-item': 'Rename-Item',
  'tee-object': 'Tee-Object',
}
const PS_SWITCH = new Set([
  'force', 'recurse', 'nonewline', 'append', 'noclobber', 'confirm', 'whatif', 'passthru', 'asbytestream',
  'container', 'verbose', 'debug', 'usetransaction', 'stream',
])

function psParam(n: string): 'path' | 'dest' | 'newname' | undefined {
  if (n.length < 2) return undefined
  if (n === 'lp' || n === 'pspath' || 'literalpath'.startsWith(n) || 'path'.startsWith(n) || 'filepath'.startsWith(n)) return 'path'
  if ('destination'.startsWith(n) && n !== 'de') return 'dest'
  if ('newname'.startsWith(n)) return 'newname'
  return undefined
}

// Named -Path / -LiteralPath / -FilePath, -Destination and -NewName values,
// and the positional words; switches take no value, other named params one.
export function psArgs(words: string[]): { path: string[]; dest: string[]; newname: string[]; pos: string[] } {
  const o = { path: [] as string[], dest: [] as string[], newname: [] as string[], pos: [] as string[] }
  const list = (v: string) => v.split(',').filter(Boolean)
  for (let i = 0; i < words.length; i++) {
    const w = words[i]!
    const m = /^-([A-Za-z]+)(?::(.*))?$/.exec(w)
    if (!m) {
      o.pos.push(...list(w))
      continue
    }
    const n = m[1]!.toLowerCase()
    if (PS_SWITCH.has(n) && m[2] === undefined) continue
    const v = m[2] !== undefined ? m[2] : words[++i]
    const k = psParam(n)
    if (k && v !== undefined) o[k].push(...list(v))
  }
  return o
}

const homeVar = (w: string) => w.replace(/^(?:\$env:(?:HOME|USERPROFILE)|\$HOME|\$\{env:(?:HOME|USERPROFILE)\})(?=\/|$)/i, '~')
const parent = (p: string) => (p.includes('/') ? p.slice(0, p.lastIndexOf('/')) : '.')

// Every path a PowerShell command changes, deletes or overwrites, with the
// cmdlet that does it. Relative paths follow Set-Location; unresolvable ones are dropped.
export function psTargets(command: string, cwd: string | null, home: string): Target[] {
  const out: Target[] = []
  const push = adder(out, home, homeVar)
  const places = new PerGroup(placeAt(cwd ? cwd.replace(/\\/g, '/') : null), forkPlace)
  const text = command.replace(/\\/g, '/').replace(/`(\r?\n|.)/g, (_, c: string) => (/^[\r\n]/.test(c) ? ' ' : c))
  for (const s of parse(text)) {
    const place = places.of(s)
    const { dir } = place
    const add = (raw: string | undefined, how: string, to?: string, appends?: boolean) => push(raw, how, dir, { to, appends })
    for (const r of s.redirects) add(r, 'A redirect', undefined, s.appends.includes(r))
    const w = s.words.map(homeVar)
    const head = headOf(w[0])
    const cmd = PS_ALIAS[head] ?? head
    const a = psArgs(w.slice(1))
    const paths = a.path.length ? a.path : a.pos.slice(0, 1)
    if (cmd === 'set-location' || cmd === 'push-location' || cmd === 'pop-location') {
      const t = paths[0]
      const d = t ? resolve(homeVar(t), dir, home) : null
      movePlace(place, cmd === 'push-location' ? 'pushd' : cmd === 'pop-location' ? 'popd' : 'cd', d && /[$*?]/.test(d) ? null : d)
      continue
    }
    const how = PS_NAME[cmd]
    if (!how) {
      posixTargets(w, dir, home, push)
      continue
    }
    if (cmd === 'move-item' || cmd === 'copy-item') {
      const rest = a.path.length ? a.pos : a.pos.slice(1)
      const dest = a.dest[0] ?? rest[0]
      const folder = dest !== undefined && (dest.endsWith('/') || !base(dest).includes('.'))
      const landing = (p: string) => (dest === undefined ? undefined : folder ? `${dest.replace(/\/+$/, '')}/${base(p)}` : dest)
      if (cmd === 'move-item') for (const p of paths) add(p, how, landing(p))
      if (!dest) continue
      if (folder) for (const p of paths) add(landing(p), how)
      else add(dest, how)
      continue
    }
    if (cmd === 'rename-item') {
      const rest = a.path.length ? a.pos : a.pos.slice(1)
      const nn = a.newname[0] ?? rest[0]
      for (const p of paths) {
        add(p, how)
        if (nn) add(nn.includes('/') ? nn : `${parent(p)}/${nn}`, how)
      }
      continue
    }
    const appends = cmd === 'add-content' || w.some(a => /^-ap?p?e?n?d?$/i.test(a))
    for (const p of paths) add(p, how, undefined, appends)
  }
  return out
}
