import { bare, cdStays, expand, forkPlace, headOf, movePlace, openRunner, parse, PerGroup, placeAt, resolve, SHELLS, under, unwrap, type Place, type Simple } from '../shared/shell'
import { toBash } from './powershell'
import {
  brainName, brainRoots, config, gateKeys, historyRoots, historyText, owner, owners, personalDataPath, personalDataRoots,
  sharedRoots, sharedText, stagingRoots as dataStagingRoots, stagingText, strategyFiles,
} from '../data'
import { strings } from '../shared/brain-config'
import { escapeRx as esc } from '../shared/checks'
import { publishKind } from '../shared/artifacts'

// The lock table. The rows come from config `locks` (COMPANY § Locks, built by
// make_config.py): which tool calls each covers (`tool`, a name pattern; `bash`, a pattern on a
// Bash command), its answer (deny refuses, ask puts the call to the owner as a permission prompt,
// warn runs it with the rule added), and the rule it enforces, quoted. A row marked `code` is
// narrowed by the check of the same id in WHEN below; a code row with no check here is skipped,
// never run on its bare tool pattern. A new rule is one more config row, plus a check here when
// a pattern is not enough.

export type Call = Record<string, unknown> & { tool: string }

export type Ctx = {
  home: string
  cwd: string | null
  // The read-only code repos on this machine (config repos.readOnly).
  engRoots: string[]
  // Code checkouts open for writes where publishing stays locked (config repos.pushLocked): git
  // push and gh writes from there are denied.
  pushRoots?: string[]
  read: (path: string) => Promise<string>
  exists: (path: string) => Promise<boolean>
  // engRoots are files, not folders (the strategy file reader).
  fileRoots?: boolean
  // The staging runner's root, from the env var config gate.staging.env names.
  stagingRoot?: string
}

export type Lock = {
  id: string
  // warn: the call runs, and the rule is added to what Claude reads after it.
  action: 'deny' | 'ask' | 'warn'
  rule: string
  quote: string
  tool?: RegExp
  bash?: RegExp
  // A detail string (or true) when the call is caught; false/undefined passes.
  when?: (call: Call, ctx: Ctx) => string | boolean | undefined | Promise<string | boolean | undefined>
}

type When = NonNullable<Lock['when']>
const cmdOf = (c: Call) => String(c.command ?? '')
const pathOf = (c: Call) => String(c.file_path ?? c.notebook_path ?? '')
const NOTION_READ =
  /^(fetch|search|get-|list-|query-|download-|read-|memory-search|wait-session|calendar-list-|show-advanced-analysis)/
const FABLE_IN_SCRIPT = /model\s*:\s*['"`][^'"`]*fable/i

/** The checks behind the config rows marked `code`, by row id. */
export const WHEN: Record<string, When> = {
  // A first publish or a sharing change; a republish to a page that exists passes (../shared/artifacts.ts).
  'artifact-publish': c => publishKind(c),
  'artifact-comment-reply': c => c.action === 'reply',
  'artifact-delete': c => c.action === 'delete',
  // Catch-all after the specific rows: a tool another row already names gets only that row's reason.
  'mcp-delete-any': c => !namedElsewhere(c.tool, 'mcp-delete-any'),
  // Deleting history needs the owner, in any repo. The read-only repo rows deny first.
  'git-history': (c, x) => historyBash(cmdOf(c), x, 'git'),
  'rm-brain': (c, x) => historyBash(cmdOf(c), x, 'rm'),
  // Archive verbatim, never delete: a one-file rm or git rm of a brain .md asks too.
  'rm-brain-md': (c, x) => historyBash(cmdOf(c), x, 'md'),
  // Parallel agents share the shared trees: a stash, a path checkout or restore, or a reset there.
  'shared-repo-discard': (c, x) => sharedRepoDiscard(cmdOf(c), x),
  // Uninstalling or disabling one of the owner's mods, or moving core/mods/<name> into core/mods/archive.
  'mod-remove': (c, x) => modRemove(cmdOf(c), x),
  // Writing or rendering a PDF asks; a PDF deliverable is never overwritten, always dated, never on the Desktop.
  'pdf-write': c => /\.pdf$/i.test(String(c.file_path ?? '').trim()) && `${c.tool} on ${String(c.file_path)}`,
  'pdf-render': c => pdfBash(cmdOf(c)),
  'pdf-overwrite': (c, x) => pdfOverwrite(c, x),
  'pdf-name': (c, x) => pdfName(c, x),
  'desktop-deliverable': (c, x) => desktopWrite(c, x),
  // Changing a strategy file (config gate.strategyFiles) asks, by Write or Edit or by a Bash write.
  'strategy-edit': (c, x) => under(resolve(pathOf(c), x.cwd, x.home), strategyFiles(x.home)) && `${c.tool} on ${pathOf(c)}`,
  'strategy-bash': (c, x) => strategyBash(cmdOf(c), x),
  // The read-only code repos (config repos.readOnly).
  'eng-edit': (c, x) => under(resolve(pathOf(c), x.cwd, x.home), x.engRoots) && `${c.tool} on ${pathOf(c)}`,
  'eng-bash': (c, x) => engBash(cmdOf(c), x),
  'eng-gh': (c, x) => ghEngWrite(cmdOf(c), x),
  'prod-cluster': c => clusterWrite(cmdOf(c)),
  'prod-sql-write': c => psqlWrite(cmdOf(c)),
  // No comments on pull requests through the API (gh api writes to comment paths, graphql comment mutations).
  'gh-api-pr-comment': c => ghApiComment(cmdOf(c)),
  // A Bash call that runs a command this machine denies (config machines.<os>.deniedCommands)
  // is denied in hard-blocks.ts, from config machines.
  'notion-write': c => !NOTION_READ.test(c.tool.replace(/^.*__notion-/i, '')),
  // Fable only when the owner names it for the task, so ask.
  'fable-agent': c => /fable/i.test(String(c.model ?? '')) && `Agent model: ${String(c.model)}`,
  'fable-workflow': async (c, x) => {
    let text = typeof c.script === 'string' ? c.script : ''
    if (typeof c.scriptPath === 'string') {
      try {
        text += `\n${await x.read(c.scriptPath)}`
      } catch {
        return `could not read ${c.scriptPath} to check for a Fable model`
      }
    }
    return FABLE_IN_SCRIPT.test(text) && 'workflow script sets a Fable model'
  },
  // Never delete personal data (config private.personalData, private.personalDataWords).
  'personal-data-delete': (c, x) => personalDelete(cmdOf(c), x),
  'gist-create': c => gistCreate(cmdOf(c)),
  // Stage only the relevant files in the history trees.
  'stage-all': (c, x) => stageAll(cmdOf(c), x),
  'gh-workflow-scope': c => workflowScope(cmdOf(c)),
  // A Write or Edit of the mods marketplace file that drops a plugin "name" asks.
  'marketplace-drop': (c, x) => marketplaceDrop(c, x),
  'npm-proxy': c => npmProxy(cmdOf(c)),
  // No code handoff: writes under the staging folders, git format-patch or git am ask. The
  // staging runner's own commands are exempt (config gate.staging.exempt).
  'staging-write': (c, x) =>
    under(resolve(pathOf(c), x.cwd, x.home), stagingRoots(x)) && `${c.tool} on ${pathOf(c)}; no code handoff, ${owner()} must ask for PR code`,
  'staging-bash': (c, x) => stagingBash(cmdOf(c), x),
}

const rx = (src: unknown, flags: unknown): RegExp | undefined => {
  if (typeof src !== 'string' || !src) return undefined
  try {
    return new RegExp(src, typeof flags === 'string' ? flags : '')
  } catch {
    return undefined
  }
}

let built: { from: unknown; locks: Lock[]; candidate: RegExp } | undefined

function table() {
  const rows = config().locks
  if (built && built.from === rows) return built
  const out: Lock[] = []
  for (const r of Array.isArray(rows) ? rows : []) {
    const row = (r ?? {}) as Record<string, unknown>
    const id = typeof row.id === 'string' ? row.id : ''
    const action = row.answer === 'deny' || row.answer === 'ask' || row.answer === 'warn' ? row.answer : undefined
    if (!id || !action) continue
    const tool = rx(row.tool, row.flags)
    const bash = rx(row.bash, row.flags)
    if (!tool && !bash) continue
    const when = row.code === true ? WHEN[id] : undefined
    if (row.code === true && !when) continue
    out.push({ id, action, rule: String(row.rule ?? ''), quote: String(row.quote ?? ''), ...(tool ? { tool } : {}), ...(bash ? { bash } : {}), ...(when ? { when } : {}) })
  }
  // Fast filter: tools no lock can touch skip all work. PowerShell is a shell tool too: every Bash
  // row reads its command.
  const candidate = new RegExp([...out.map(l => (l.tool ?? /^Bash$/).source), '^PowerShell$'].join('|'), 'i')
  built = { from: rows, locks: out, candidate }
  return built
}

/** The lock table from config `locks`. A row with a bad pattern, or a code row with no check, is skipped. */
export const locks = (): Lock[] => table().locks

/** True when a lock can touch this tool. */
export const candidate = (tool: string): boolean => table().candidate.test(tool)

export async function check(call: Call, ctx: () => Promise<Ctx>): Promise<{ lock: Lock; detail?: string }[]> {
  // A PowerShell call is checked as the Bash line it amounts to. A rewrite
  // that throws leaves the raw text, which the Bash parser reads fail-closed.
  if (call.tool === 'PowerShell') {
    let command = String(call.command ?? '')
    try {
      command = toBash(command)
    } catch {}
    call = { ...call, tool: 'Bash', command, shell: 'PowerShell', psCommand: String(call.command ?? '') }
  }
  const hits: { lock: Lock; detail?: string }[] = []
  let x: Ctx | undefined
  for (const lock of locks()) {
    if (lock.bash) {
      if (call.tool !== 'Bash' || !lock.bash.test(String(call.command ?? ''))) continue
    } else if (!lock.tool?.test(call.tool)) continue
    if (lock.when) {
      x ??= await ctx()
      const r = await lock.when(call, x)
      if (!r) continue
      hits.push({ lock, detail: typeof r === 'string' ? r : undefined })
    } else hits.push({ lock })
  }
  return hits
}

// Each reason line the lock table gave, with its row id: the line names the row's rule, and rows
// share rules, so the fire log reads the id here (lockIdOf). Kept small: the newest 200 lines.
const LINE_IDS = new Map<string, string>()
export function reason(hits: { lock: Lock; detail?: string }[]): string {
  return hits
    .map(({ lock, detail }) => {
      const line = `rule-locks [${lock.rule}]: "${lock.quote}"${detail ? ` (${detail})` : ''}`
      LINE_IDS.delete(line)
      LINE_IDS.set(line, lock.id)
      if (LINE_IDS.size > 200) LINE_IDS.delete(LINE_IDS.keys().next().value as string)
      return line
    })
    .join('\n')
}
/** The lock row id behind a reason line (or the first line of a text), or undefined. */
export const lockIdOf = (text: string): string | undefined => LINE_IDS.get(text) ?? LINE_IDS.get(text.split('\n')[0] ?? '')
// ---------------------------------------------------------------------------
// Bash readers. Each returns a short detail when the command is caught.

const GIT_READ = new Set([
  'show', 'grep', 'log', 'fetch', 'diff', 'status', 'ls-files', 'ls-tree', 'ls-remote', 'rev-parse', 'rev-list',
  'blame', 'annotate', 'cat-file', 'describe', 'shortlog', 'for-each-ref', 'show-ref', 'name-rev', 'merge-base',
  'whatchanged', 'count-objects', 'var', 'help', 'version', 'cherry', 'range-diff', 'check-ignore', 'check-attr',
  'show-branch', 'difftool', 'archive',
])
const BRANCH_WRITE = /^(-d|-D|-m|-M|-c|-C|-f|-u|--delete|--move|--copy|--force|--set-upstream-to.*|--unset-upstream|--edit-description|--track|--no-track|--create-reflog)$/
const BRANCH_TAKES_ARG = new Set(['--contains', '--no-contains', '--merged', '--no-merged', '--points-at', '--sort', '--format', '-l', '--list'])

function gitIsRead(sub: string, rest: string[]): boolean {
  if (GIT_READ.has(sub)) return true
  const first = rest[0]
  switch (sub) {
    case 'branch': {
      if (rest.some(a => BRANCH_WRITE.test(a))) return false
      // A bare name creates a branch, unless it is a filter's argument.
      return rest.every((a, i) => a.startsWith('-') || BRANCH_TAKES_ARG.has(rest[i - 1] ?? '') || /^(-l|--list)$/.test(rest[0] ?? ''))
    }
    case 'remote': return !first || first === '-v' || first === 'show' || first === 'get-url'
    case 'config': return rest.some(a => /^(--get|--get-all|--get-regexp|--list|-l)$/.test(a))
    case 'stash': return first === 'list' || first === 'show'
    case 'worktree': return first === 'list'
    case 'tag': return !first || first === '-l' || first === '--list'
    case 'reflog': return !first || first === 'show'
    case 'notes': return first === 'list' || first === 'show'
    case 'submodule': return first === 'status'
    default: return false
  }
}

// rules/general/code-repos.md, Bash side. A command passes when every file it
// writes lands outside the read-only repo, wherever the shell's cwd is. Caught:
// a write whose target is in the repo (or may be: a glob that can match it, a
// recursive write on a folder above it), a git command that changes the repo,
// and builds, installs and scripts run in it. A target the reader cannot place
// (an unknown $VAR, files fed by xargs) is caught when the command touches the
// repo at all: the session cwd is in it, or the command names it.
//
// The cwd after a cd is a set, not one folder. A cd whose success gates what
// follows (`cd X && ...`, `cd X || exit`, `cd X || { ...; exit; }`, or a plain
// cd under `set -e`) moves the whole set. Any other cd (`cd X; ...`, a newline,
// `cd X || true`, a cd in a pipeline or an if) may have failed, so the set
// keeps the folders it was in. A gated cd's old folders come back, weak, once
// its && chain ends or hits a || that does not exit: an earlier step failing
// skips the rest of the chain. Writes and git are judged in every folder of
// the set, builds and scripts run (EXEC) in the strong ones only.

// Where a path lands. 'above': a folder the repo sits inside.
type Land = 'in' | 'above' | 'out' | 'doubt'
// A write. deep: it reaches everything under the path. into: the sources a
// copy puts inside it. contents: the copy puts the sources' contents there.
type Target = { p: string; deep?: boolean; into?: string[]; contents?: boolean }
// Where the shell may be. dir: where it is if every cd so far worked. alt: the
// other places a failed or skipped cd leaves it; weak ones only through an &&
// chain cut short. fall: the folders a gated cd left, pending the chain's end.
type Alt = { d: string | null; weak: boolean }
type Cwd = { dir: string | null; alt: Alt[]; fall: (string | null)[]; errexit: boolean; lastCd?: string }
type Scope = Cwd & { vars: Record<string, string> }

const TERM = new Set([';', '\n', '&'])
const EXITS = /^(exit|return)$/
const COND = /^(if|while|until|elif|!)$/

// Whether the || after command k leads only to exit or return: `|| exit 1`,
// `|| { echo no; exit 1; }`. A subshell `|| (exit 1)` does not count.
function exitBranch(ss: Simple[], k: number): boolean {
  const after = ss[k]?.after ?? []
  if (after[0] !== '||') return false
  const rest = after.slice(1)
  const next = ss[k + 1]
  if (!next) return false
  if (!rest.length) return EXITS.test(unwrap(next.words)[0] ?? '')
  if (rest.length !== 1 || rest[0] !== '{') return false
  let depth = 1
  for (let j = k + 1; j < ss.length; j++) {
    for (const t of ss[j]?.after ?? []) {
      if (t === '{') depth++
      if (t === '}' && --depth === 0) return EXITS.test(unwrap(ss[j]?.words ?? [])[0] ?? '')
    }
  }
  return false
}

// Whether cd k's success gates what follows. 'gated': only the rest of its
// && chain; 'certain': everything after; 'unsure': nothing.
function cdMode(ss: Simple[], k: number, st: Cwd): 'certain' | 'gated' | 'unsure' {
  const s = ss[k]
  const before = s?.before.at(-1) ?? ''
  const after = s?.after[0] ?? ''
  if (before === '|' || before === '||' || after === '|' || after === '&') return 'unsure'
  if (COND.test(s?.words[0] ?? '')) return 'unsure'
  if (after === '&&') return 'gated'
  if (after === '||') return exitBranch(ss, k) ? 'certain' : 'unsure'
  return st.errexit && before !== '&&' ? 'certain' : 'unsure'
}

function dedupe(st: Cwd, alts: Alt[]): Alt[] {
  const out: Alt[] = []
  for (const a of alts) {
    if (a.d === st.dir) continue
    const seen = out.find(o => o.d === a.d)
    if (seen) seen.weak &&= a.weak
    else out.push({ ...a })
  }
  return out
}

// Before command k runs: a gated cd's chain that ended brings its old
// folders back, weak; a || that exits drops them.
function settle(ss: Simple[], k: number, st: Cwd) {
  if (!st.fall.length) return
  const before = ss[k]?.before ?? []
  if (!before.some(t => TERM.has(t)) && before[0] !== '||') return
  const fall = st.fall
  st.fall = []
  if (!before.some(t => TERM.has(t)) && exitBranch(ss, k - 1)) return
  st.alt = dedupe(st, [...st.alt, ...fall.map(d => ({ d, weak: true }))])
}

// A cd, pushd or popd at command k, `to` giving where it lands from a folder.
function cdStep(ss: Simple[], k: number, st: Cwd, to: (from: string | null) => string | null, target: string) {
  const old: Alt[] = [{ d: st.dir, weak: false }, ...st.alt]
  const moved = old.map(o => ({ d: to(o.d), weak: o.weak }))
  const mode = cdMode(ss, k, st)
  st.dir = moved[0]?.d ?? null
  st.alt = dedupe(st, mode === 'unsure' ? [...moved.slice(1), ...old] : moved.slice(1))
  if (mode === 'gated') st.fall.push(...old.map(o => o.d))
  st.lastCd = target
}

// set -e, set -o errexit, and their + forms.
function setOpts(args: string[], st: Cwd) {
  for (let i = 0; i < args.length; i++) {
    const a = args[i] ?? ''
    if (/^[-+]o$/.test(a)) {
      if (args[i + 1] === 'errexit') st.errexit = a === '-o'
      i++
    } else if (/^[-+][a-zA-Z]*e/.test(a)) st.errexit = a.startsWith('-')
  }
}

function mayFail(st: Cwd, d: string | null): string {
  const cd = st.lastCd ? `cd ${st.lastCd}` : 'cd'
  return `the ${cd} before it may have failed or been skipped, leaving the shell in ${d ?? 'a folder the reader cannot place'}; write \`${cd} && ...\` or use an absolute path`
}

// The first catch over every folder the shell may be in.
function inEach(sc: Scope, weakToo: boolean, fn: (sc: Scope) => string | undefined): string | undefined {
  const r = fn(sc)
  if (r) return r
  for (const a of sc.alt) {
    if (a.weak && !weakToo) continue
    const ra = fn({ ...sc, dir: a.d })
    if (ra) return `${ra}; ${mayFail(sc, a.d)}`
  }
  return undefined
}

const DOUBT = '$?' // a target the command writes but does not name
const VAR_REF = /\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)/g
// The read-only repos' folder names, as text a command may hold (config repos.readOnly).
const engText = (x: Ctx): RegExp => namesOf(x.engRoots)
// Variables set from a command's output or appended to: their value is unknown.
const UNSURE_SET = /([A-Za-z_][A-Za-z0-9_]*)(?:\+=|=["']?(?:\$\(|`))/g

function subst(p: string, vars: Record<string, string>): string {
  return p.replace(VAR_REF, (m, a?: string, b?: string) => vars[a ?? b ?? ''] ?? m)
}

function globRe(seg: string): RegExp {
  if (!/[*?[{]/.test(seg)) return new RegExp(`^${esc(seg)}$`)
  let out = ''
  for (let i = 0; i < seg.length; i++) {
    const c = seg[i] ?? ''
    const close = c === '[' ? seg.indexOf(']', i + 2) : c === '{' ? seg.indexOf('}', i + 1) : -1
    if (c === '*') out += '.*'
    else if (c === '?') out += '.'
    else if (c === '[' && close > 0) out += `[${seg.slice(i + 1, close).replace(/^!/, '^').replace(/\\/g, '\\\\')}]`
    else if (c === '{' && close > 0) out += `(${seg.slice(i + 1, close).split(',').map(esc).join('|')})`
    else out += esc(c)
    if (close > 0 && (c === '[' || c === '{')) i = close
  }
  try {
    return new RegExp(`^${out}$`)
  } catch {
    return /^/ // unreadable: it may match anything
  }
}

function land(p: string, sc: Scope, x: Ctx): Land {
  const v = expand(subst(p, sc.vars), x.home)
  if (/[$`]/.test(v)) return 'doubt'
  const abs = /^(\/|[A-Za-z]:\/)/.test(v) ? v : sc.dir === null ? null : `${sc.dir}/${v}`
  const r = abs === null ? null : resolve(abs, null, x.home)
  if (r === null) return 'doubt'
  const segs = r.toLowerCase().split('/')
  for (const root of x.engRoots) {
    const rs = root.toLowerCase().replace(/\/+$/, '').split('/')
    let match = true
    for (let k = 0; match && k < Math.min(segs.length, rs.length); k++) {
      if (segs[k] === '**') return 'in'
      match = globRe(segs[k] ?? '').test(rs[k] ?? '')
    }
    if (match) return segs.length >= rs.length ? 'in' : 'above'
  }
  return 'out'
}

function dirOf(p: string, sc: Scope, x: Ctx): string | null {
  const v = expand(subst(p, sc.vars), x.home)
  if (/[$`*?[{]/.test(v)) return null
  return resolve(v, sc.dir, x.home)
}

function bad(t: Target, sc: Scope, x: Ctx, risky: boolean): boolean {
  if (t.p === '-' || /^\/dev\/(null|stdout|stderr|tty|fd\/\d+)$/.test(t.p)) return false
  const l = land(t.p, sc, x)
  if (l === 'in') return true
  if (l === 'doubt') return risky
  if (l !== 'above') return false
  // A single-file root (strategy.md): a recursive write on a folder above it
  // is left to the rm -r ask; a copy that lands a file on it still counts.
  if ((t.deep || t.contents) && !x.fileRoots) return true
  if (!t.into) return false
  // A copy into a folder above the repo: each source lands at folder/name.
  return !t.into.length || t.into.some(s => /\/$/.test(s) || land(`${t.p}/${s.split('/').pop() ?? ''}`, sc, x) !== 'out')
}

// Operands, with flag values skipped. `keep` flags' values are returned too.
function operands(args: string[], takes?: RegExp, keep?: RegExp): { ops: string[]; kept: [string, string][] } {
  const ops: string[] = []
  const kept: [string, string][] = []
  for (let i = 0; i < args.length; i++) {
    const a = args[i] ?? ''
    if (a === '--') {
      ops.push(...args.slice(i + 1))
      break
    }
    if (a.startsWith('--') && a.includes('=')) {
      const k = a.slice(0, a.indexOf('='))
      if (keep?.test(k)) kept.push([k, a.slice(a.indexOf('=') + 1)])
      continue
    }
    if (a.startsWith('-') && a !== '-') {
      if (keep?.test(a)) kept.push([a, args[++i] ?? DOUBT])
      else if (takes?.test(a)) i++
      continue
    }
    ops.push(a)
  }
  return { ops, kept }
}

const recursive = (args: string[]) => args.some(a => /^-[a-zA-Z]*[rR]/.test(a) || a === '--recursive')

const DEST_TAKES: Record<string, RegExp> = {
  cp: /^(-S|--suffix)$/,
  mv: /^(-S|--suffix)$/,
  ln: /^(-S|--suffix)$/,
  install: /^(-[gmoSBfM]|--(group|mode|owner|suffix))$/,
  ditto: /^--arch$/,
  scp: /^-[cFiJloPSDX]$/,
  rsync: /^(-[efBM]|--(rsh|rsync-path|exclude|include|filter|exclude-from|include-from|files-from|chmod|chown|usermap|groupmap|log-file-format|suffix|compare-dest|copy-dest|link-dest|password-file|port|timeout|contimeout|bwlimit|max-size|min-size|max-delete|modify-window|block-size|out-format|info|debug|iconv|checksum-choice|compress-choice|compress-level|remote-option|sockopts|outbuf|stop-after|stop-at|read-batch))$/,
}
const DEST_DIR = /^(-t|--target-directory)$/
const RSYNC_WRITES = /^(-T|--(temp-dir|log-file|backup-dir|partial-dir|write-batch|only-write-batch))$/
const REMOTE = /^[\w.@-]{2,}:/ // host:path, not a drive letter

function destTargets(cmd: string, args: string[]): Target[] {
  const keep = cmd === 'rsync' ? RSYNC_WRITES : DEST_DIR
  const { ops, kept } = operands(args, DEST_TAKES[cmd], keep)
  const out: Target[] = []
  const tdirs = cmd === 'rsync' ? [] : kept.map(k => k[1])
  if (cmd === 'rsync') out.push(...kept.map(k => ({ p: k[1] })))
  if (cmd === 'install' && args.includes('-d')) return [...out, ...ops.map(p => ({ p }))]
  let dests: string[]
  let sources: string[]
  if (tdirs.length) [dests, sources] = [tdirs, ops]
  else if (cmd === 'ln' && ops.length === 1) [dests, sources] = [['.'], ops]
  else [dests, sources] = [ops.slice(-1), ops.slice(0, -1)]
  if (cmd === 'mv' || (cmd === 'rsync' && args.includes('--remove-source-files'))) out.push(...sources.map(p => ({ p, deep: true })))
  const contents = cmd === 'ditto'
  for (const d of dests) if (!REMOTE.test(d)) out.push({ p: d, into: sources, contents })
  return out
}

function sedFiles(args: string[]): Target[] | undefined {
  let inPlace = false
  let script = false
  const files: string[] = []
  for (let i = 0; i < args.length; i++) {
    const a = args[i] ?? ''
    if (a === '--') {
      files.push(...args.slice(i + 1))
      break
    }
    if (a === '--in-place' || a.startsWith('--in-place=')) inPlace = true
    else if (a === '--expression' || a === '--file') {
      script = true
      i++
    }
    else if (a.startsWith('--expression=') || a.startsWith('--file=')) script = true
    else if (a === '--line-length') i++
    else if (a.startsWith('--')) continue
    else if (a.startsWith('-') && a.length > 1) {
      for (let j = 1; j < a.length; j++) {
        const ch = a[j]
        const last = j === a.length - 1
        if (ch === 'i' || ch === 'I') {
          inPlace = true
          // BSD: `-i ''` or `-i .bak` gives the backup suffix as its own word.
          if (last && (args[i + 1] === '' || /^\.[\w.~-]*$/.test(args[i + 1] ?? ''))) i++
          break
        }
        if (ch === 'e' || ch === 'f') {
          script = true
          if (last) i++
          break
        }
        if (ch === 'l') {
          if (last) i++
          break
        }
      }
    } else files.push(a)
  }
  if (!inPlace) return undefined
  if (!script) files.shift()
  return files.map(p => ({ p }))
}

function perlFiles(args: string[]): Target[] | undefined {
  let inPlace = false
  let code = false
  const ops: string[] = []
  for (let i = 0; i < args.length; i++) {
    const a = args[i] ?? ''
    if (a === '--') {
      ops.push(...args.slice(i + 1))
      break
    }
    if (a.startsWith('-') && a.length > 1) {
      for (let j = 1; j < a.length; j++) {
        const ch = a[j] ?? ''
        if (ch === 'i') {
          inPlace = true
          break
        }
        if (ch === 'e' || ch === 'E') {
          code = true
          if (j === a.length - 1) i++
          break
        }
        if ('MmIdDxlC0'.includes(ch)) break
      }
    } else ops.push(a)
  }
  if (!inPlace) return undefined
  if (!code) ops.shift()
  return ops.map(p => ({ p }))
}

function findTargets(args: string[]): Target[] | undefined {
  let i = 0
  while (/^-[HLPEXdsx]$/.test(args[i] ?? '')) i++
  const starts: string[] = []
  while (i < args.length && !/^[-(!]/.test(args[i] ?? '')) starts.push(args[i++] ?? '')
  if (!starts.length) starts.push('.')
  const out: Target[] = []
  let deep = false
  for (; i < args.length; i++) {
    const a = args[i] ?? ''
    if (a === '-delete') deep = true
    else if (/^-(fprint|fprint0|fprintf|fls)$/.test(a)) out.push({ p: args[++i] ?? DOUBT })
    else if (/^-(exec|execdir|ok|okdir)$/.test(a)) {
      let j = i + 1
      const sub: string[] = []
      while (j < args.length && args[j] !== ';' && args[j] !== '+') sub.push(args[j++] ?? '')
      const w = unwrap(sub)
      const cmd = w[0] ?? ''
      const inner = writes(cmd, w.slice(1).filter(s => s !== '{}'))
      if (inner) out.push(...inner)
      if (inner || EXEC.has(headOf(cmd)) || cmd.includes('/')) deep = true
      i = j
    }
  }
  if (deep) out.push(...starts.map(p => ({ p, deep: true })))
  return out.length ? out : undefined
}

const TAR_LONG_ARG = /^--(exclude|transform|xform|owner|group|mode|mtime|newer|newer-mtime|files-from|exclude-from|use-compress-program|strip-components|format|label|blocking-factor|record-size)$/

function tarTargets(args: string[]): Target[] {
  const a = args.slice()
  if (a[0] && !a[0].startsWith('-')) a[0] = `-${a[0]}` // old style: tar xzf x.tgz
  let extract = false
  let create = false
  let abs = false
  let stdout = false
  let file: string | undefined
  const dirs: string[] = []
  for (let i = 0; i < a.length; i++) {
    const w = a[i] ?? ''
    if (w.startsWith('--')) {
      const eq = w.indexOf('=')
      const k = eq < 0 ? w : w.slice(0, eq)
      const v = eq < 0 ? undefined : w.slice(eq + 1)
      if (k === '--extract' || k === '--get') extract = true
      else if (/^--(create|append|update|concatenate|catenate|delete)$/.test(k)) create = true
      else if (k === '--absolute-names') abs = true
      else if (k === '--to-stdout') stdout = true
      else if (k === '--to-command') {
        stdout = true
        if (v === undefined) i++
      }
      else if (k === '--directory') dirs.push(v ?? a[++i] ?? DOUBT)
      else if (k === '--file') file = v ?? a[++i]
      else if (TAR_LONG_ARG.test(k) && v === undefined) i++
      continue
    }
    if (!w.startsWith('-') || w.length < 2) continue
    const letters = w.slice(1)
    if (letters.includes('x')) extract = true
    if (/[cruA]/.test(letters)) create = true
    if (letters.includes('P')) abs = true
    if (letters.includes('O')) stdout = true
    if (letters === 'C') dirs.push(a[++i] ?? DOUBT)
    else if (letters.includes('C')) dirs.push(DOUBT) // -C inside a cluster: unread
    const fi = letters.indexOf('f')
    if (fi >= 0) file = fi < letters.length - 1 ? letters.slice(fi + 1) : a[++i]
    else if (/[bTXKNgHLVFsI]/.test(letters) && letters !== 'C') i++
  }
  const out: Target[] = []
  if (extract && !stdout) {
    if (abs) out.push({ p: DOUBT, deep: true })
    let cur = '.'
    for (const d of dirs) {
      cur = /^([/~$]|[A-Za-z]:\/)/.test(d) ? d : `${cur}/${d}`
      out.push({ p: cur, deep: true })
    }
    if (!dirs.length) out.push({ p: '.', deep: true })
  }
  if (create && file && file !== '-') out.push({ p: file })
  return out
}

function unzipTargets(args: string[]): Target[] {
  if (args.some(a => /^-[a-zA-Z]*[lpcZtvz]/.test(a) && !a.startsWith('-d'))) return []
  const di = args.indexOf('-d')
  const inline = args.find(a => /^-d./.test(a))
  return [{ p: di >= 0 ? args[di + 1] ?? DOUBT : inline ? inline.slice(2) : '.', deep: true }]
}

function patchTargets(args: string[]): Target[] {
  if (args.some(a => a === '--dry-run' || a === '--check' || a === '-C')) return []
  const { ops, kept } = operands(
    args,
    /^(-[ipFzVDY]|--(input|strip|fuzz|suffix|version-control|ifdef))$/,
    /^(-[doBr]|--(directory|output|reject-file|prefix|basename-prefix))$/,
  )
  const val = (re: RegExp) => kept.filter(k => re.test(k[0])).map(k => k[1])
  const out: Target[] = [...val(/^(-[rB]|--(reject-file|prefix|basename-prefix))$/)].map(p => ({ p }))
  const o = val(/^(-o|--output)$/)
  if (o.length) return [...out, ...o.map(p => ({ p }))]
  const d = val(/^(-d|--directory)$/).at(-1)
  out.push({ p: d ?? '.', deep: true })
  if (ops[0]) out.push({ p: d && !/^[/~$]/.test(ops[0]) ? `${d}/${ops[0]}` : ops[0] })
  return out
}

const CURL_FILE = /^--(output|dump-header|cookie-jar|trace|trace-ascii|stderr|etag-save|hsts|alt-svc|libcurl)$/
const CURL_ARG = 'AbCdeEFHKmPQrTuUwxXyYzt'

function curlTargets(args: string[]): Target[] {
  const out: string[] = []
  let remote = false
  let odir: string | undefined
  for (let i = 0; i < args.length; i++) {
    const a = args[i] ?? ''
    const m = /^(--[a-z-]+)=(.*)$/s.exec(a)
    const k = m ? m[1] ?? '' : a
    const v = () => (m ? m[2] ?? '' : args[++i] ?? DOUBT)
    if (CURL_FILE.test(k)) out.push(v())
    else if (k === '--output-dir') odir = v()
    else if (/^--remote-(name|name-all|header-name)$/.test(k)) remote = true
    else if (k.startsWith('--')) continue
    else if (/^-[a-zA-Z0-9#:]+$/.test(a)) {
      for (let j = 1; j < a.length; j++) {
        const ch = a[j] ?? ''
        if (ch === 'O' || ch === 'J') remote = true
        else if (ch === 'o' || ch === 'D' || ch === 'c') {
          out.push(j < a.length - 1 ? a.slice(j + 1) : args[++i] ?? DOUBT)
          break
        } else if (CURL_ARG.includes(ch)) {
          if (j === a.length - 1) i++
          break
        }
      }
    }
  }
  if (remote) out.push(odir ?? '.')
  return out.map(p => ({ p }))
}

const WGET_ARG = 'eoaiBtOTwQlARDIXPU'

function wgetTargets(args: string[]): Target[] {
  const out: string[] = []
  let doc: string | undefined
  let prefix: string | undefined
  let spider = false
  for (let i = 0; i < args.length; i++) {
    const a = args[i] ?? ''
    const m = /^(--[a-z-]+)=(.*)$/s.exec(a)
    const k = m ? m[1] ?? '' : a
    const v = () => (m ? m[2] ?? '' : args[++i] ?? DOUBT)
    if (k === '--output-document') doc = v()
    else if (k === '--directory-prefix') prefix = v()
    else if (k === '--output-file' || k === '--append-output') out.push(v())
    else if (k === '--spider') spider = true
    else if (k.startsWith('--')) continue
    else if (/^-[a-zA-Z0-9]+$/.test(a)) {
      for (let j = 1; j < a.length; j++) {
        const ch = a[j] ?? ''
        if (!WGET_ARG.includes(ch)) continue
        const val = j < a.length - 1 ? a.slice(j + 1) : args[++i] ?? DOUBT
        if (ch === 'O') doc = val
        else if (ch === 'P') prefix = val
        else if (ch === 'o' || ch === 'a') out.push(val)
        break
      }
    }
  }
  if (!spider) out.push(doc !== undefined ? doc : prefix ?? '.')
  return out.map(p => ({ p }))
}

const PACKERS = new Set(['gzip', 'gunzip', 'bzip2', 'bunzip2', 'xz', 'unxz', 'zstd', 'unzstd', 'lz4', 'compress', 'uncompress'])

function packTargets(args: string[]): Target[] {
  if (args.some(a => /^-[a-zA-Z0-9]*[clt]/.test(a) || /^--(stdout|to-stdout|list|test)$/.test(a))) return []
  const { ops, kept } = operands(args, /^(-S|--suffix)$/, /^(-o|--output)$/)
  const deep = recursive(args)
  return [...kept.map(k => ({ p: k[1] })), ...ops.map(p => ({ p, deep }))]
}

const REWRITE = new Set(['rmdir', 'unlink', 'touch', 'mkdir', 'truncate', 'shred', 'tee'])
const REWRITE_TAKES: Record<string, RegExp> = { touch: /^-[rtdA]$/, mkdir: /^-m$/, truncate: /^-[sr]$/, shred: /^-[ns]$/ }

// The files a command writes; undefined when it is not a writer. `/bin/rm` and `rm.exe` are `rm`.
export function writes(word: string, args: string[]): Target[] | undefined {
  const cmd = headOf(word)
  if (cmd === 'rm' || cmd === 'trash' || cmd === 'srm') {
    const deep = cmd !== 'rm' || recursive(args)
    return operands(args).ops.map(p => ({ p, deep }))
  }
  if (REWRITE.has(cmd)) return operands(args, REWRITE_TAKES[cmd]).ops.map(p => ({ p }))
  if (cmd === 'chmod' || cmd === 'chown' || cmd === 'chgrp') {
    const ops = cmd === 'chmod' ? args.filter(a => !/^-[RfvhHLPc]+$/.test(a) && !a.startsWith('--')) : operands(args).ops
    if (!args.some(a => a.startsWith('--reference'))) ops.shift() // the mode or owner
    const deep = args.some(a => /^-[a-zA-Z]*R/.test(a) || a === '--recursive')
    return ops.map(p => ({ p, deep }))
  }
  if (cmd === 'dd') return args.filter(a => a.startsWith('of=')).map(a => ({ p: a.slice(3) }))
  if (cmd in DEST_TAKES) return destTargets(cmd, args)
  if (cmd === 'sed' || cmd === 'gsed') return sedFiles(args)
  if (cmd === 'perl') return perlFiles(args)
  if (cmd === 'find') return findTargets(args)
  if (cmd === 'tar' || cmd === 'gtar' || cmd === 'bsdtar') return tarTargets(args)
  if (cmd === 'unzip') return unzipTargets(args)
  if (cmd === 'patch') return patchTargets(args)
  if (cmd === 'curl') return curlTargets(args)
  if (cmd === 'wget') return wgetTargets(args)
  if (PACKERS.has(cmd)) return packTargets(args)
  return undefined
}

const EXEC = new Set([
  'make', 'gmake', 'npm', 'npx', 'yarn', 'pnpm', 'bun', 'node', 'deno', 'tsx', 'ts-node', 'python', 'python3', 'pip', 'pip3',
  'uv', 'uvx', 'poetry', 'pytest', 'tox', 'go', 'cargo', 'docker', 'docker-compose', 'terraform', 'ruby', 'java', 'mvn',
  'gradle', 'just', 'task', 'pre-commit', 'alembic', 'bash', 'sh', 'zsh',
])

function nonFlags(args: string[]): string[] {
  return args.filter(a => !a.startsWith('-'))
}

// gh's flags that take the next word: before a group and verb, and in a gh api call.
const GH_TAKES = /^(-R|--repo|--hostname)$/
const GH_API_TAKES = /^(-[XHfFqtp]|--(method|header|raw-field|field|input|jq|template|hostname|cache|preview))$/

// A gh command's group, its verb (or a gh api call's endpoint) and the repo a -R or --repo names.
function ghCall(w: string[]): { group: string; verb: string; repo: string } {
  const { ops, kept } = operands(w.slice(1), undefined, GH_TAKES)
  const group = ops[0] ?? ''
  const attached = w.find(a => /^-R./.test(a))
  const repo = kept.find(k => k[0] !== '--hostname')?.[1] ?? attached?.slice(2).replace(/^=/, '') ?? ''
  if (group !== 'api') return { group, verb: ops[1] ?? '', repo }
  return { group, verb: operands(w.slice(w.indexOf('api') + 1), GH_API_TAKES).ops[0] ?? '', repo }
}

export function engBash(command: string, x: Ctx, text: RegExp = engText(x)): string | undefined {
  const risky = x.cwd === null || under(x.cwd, x.engRoots) || text.test(command)
  const unsure = new Set([...command.matchAll(UNSURE_SET)].map(m => m[1] ?? ''))
  return engBashIn(command, x, { ...fresh(x.cwd), vars: { HOME: x.home } }, risky, unsure, 0)
}

function fresh(dir: string | null, alt: Alt[] = [], errexit = false): Cwd {
  return { dir, alt: alt.map(a => ({ ...a })), fall: [], errexit }
}

function engBashIn(command: string, x: Ctx, top: Scope, risky: boolean, unsure: Set<string>, depth: number): string | undefined {
  if (depth > 10) return risky ? 'a command nested too deep to read' : undefined
  const scopes = new Map<string, Scope>([['', top]])
  // A subshell starts where its parent is; $( ) and backticks drop set -e.
  const scopeOf = (g: string, opener = ''): Scope => {
    const known = scopes.get(g)
    if (known) return known
    const parent: Scope = g === '?' ? { ...fresh(null), vars: {} } : scopeOf(g.includes('.') ? g.slice(0, g.lastIndexOf('.')) : '')
    const sc = { ...fresh(parent.dir, parent.alt, parent.errexit && opener !== '$(' && opener !== '`'), vars: { ...parent.vars } }
    scopes.set(g, sc)
    return sc
  }
  const setVar = (sc: Scope, k: string, v: string) => {
    const val = subst(v, sc.vars)
    if (unsure.has(k) || /[$`]/.test(val)) delete sc.vars[k]
    else sc.vars[k] = expand(val, x.home)
  }

  const ss = parse(command)
  for (let k = 0; k < ss.length; k++) {
    const s = ss[k] as Simple
    const sc = scopeOf(s.group, s.before.at(-1))
    settle(ss, k, sc)
    const redirect = inEach(sc, true, c => {
      for (const r of s.redirects) if (bad({ p: r }, c, x, risky)) return `redirect into ${r}`
      return undefined
    })
    if (redirect) return redirect
    for (const inner of s.subs) {
      const r = engBashIn(inner, x, { ...fresh(sc.dir, sc.alt), vars: { ...sc.vars } }, risky, unsure, depth + 1)
      if (r) return r
    }
    if (!s.words.length) {
      for (const [k, v] of Object.entries(s.assigns)) setVar(sc, k, v)
      continue
    }
    const words = unwrap(s.words)
    const cmd = words[0] ?? ''
    const args = words.slice(1)
    if (!cmd) continue
    if (/^(export|declare|typeset|local|readonly)$/.test(cmd)) {
      for (const a of args) {
        const m = /^([A-Za-z_][A-Za-z0-9_]*)=([\s\S]*)$/.exec(a)
        if (m) setVar(sc, m[1] ?? '', m[2] ?? '')
      }
      continue
    }
    if (cmd === 'for' || cmd === 'select') {
      delete sc.vars[args[0] ?? '']
      continue
    }
    if (cmd === 'read' || cmd === 'getopts' || cmd === 'unset' || cmd === 'mapfile' || cmd === 'readarray') {
      for (const a of nonFlags(args)) delete sc.vars[a]
      continue
    }
    if (cmd === 'set') {
      setOpts(args, sc)
      continue
    }
    if (cmd === 'cd' || cmd === 'pushd') {
      const target = args.find(a => !a.startsWith('-'))
      const to = (d: string | null) => (target !== undefined ? dirOf(target, { ...sc, dir: d }, x) : args.includes('-') ? null : x.home)
      cdStep(ss, k, sc, to, target ?? '')
      continue
    }
    if (cmd === 'popd') {
      cdStep(ss, k, sc, () => null, '')
      continue
    }
    for (const line of linesOf(words)) {
      const r = engBashIn(line, x, { ...fresh(sc.dir, sc.alt), vars: { ...sc.vars } }, risky, unsure, depth + 1)
      if (r) return r
    }
    if (headOf(cmd) === 'git') {
      const r = inEach(sc, true, c => gitInReadOnly(args, s.assigns, c, x, risky))
      if (r) return r
      continue
    }
    if (SHELLS.has(headOf(cmd))) {
      const ci = args.findIndex(a => /^-[a-z]*c$/.test(a))
      if (ci >= 0) {
        const ex = args.slice(0, ci + 1).some(a => /^-[a-z]*e/.test(a))
        const r = engBashIn(args[ci + 1] ?? '', x, { ...fresh(sc.dir, sc.alt, ex), vars: { ...sc.vars } }, risky, unsure, depth + 1)
        if (r) return r
        continue
      }
    }
    if (cmd === 'eval') {
      const r = engBashIn(args.join(' '), x, sc, risky, unsure, depth + 1)
      if (r) return r
      continue
    }
    const targets = writes(cmd, args)
    if (targets) {
      // xargs adds operands from stdin: the reader cannot see them.
      if (s.words.slice(0, s.words.length - words.length).some(a => headOf(a) === 'xargs')) targets.push({ p: DOUBT, deep: true })
      const r = inEach(sc, true, c => {
        for (const t of targets) if (bad(t, c, x, risky)) return `${cmd} writes ${t.p === DOUBT ? 'files it does not name' : t.p} (read-only repo)`
        return undefined
      })
      if (r) return r
      if (!cmd.includes('/')) continue // one with a path may also be a script in the repo
    }
    const r = inEach(sc, false, c => {
      if (cmd.includes('/') && land(cmd, c, x) === 'in') return `running ${cmd} from the read-only repo`
      if ((cmd === 'source' || cmd === '.') && land(args[0] ?? '', c, x) === 'in') return `${cmd} of a read-only repo script`
      if (EXEC.has(headOf(cmd))) {
        const here = c.dir === null ? risky : under(c.dir, x.engRoots)
        if (here || args.some(a => !a.startsWith('-') && land(a, c, x) === 'in')) return `${cmd} run in the read-only repo`
      }
      return undefined
    })
    if (r) return r
  }
  return undefined
}

function gitInReadOnly(args: string[], assigns: Record<string, string>, sc: Scope, x: Ctx, risky: boolean): string | undefined {
  let base = sc.dir
  const dirs: (string | null)[] = []
  for (const k of ['GIT_DIR', 'GIT_WORK_TREE']) if (assigns[k] !== undefined) dirs.push(dirOf(assigns[k] ?? '', sc, x))
  let i = 0
  while (i < args.length && (args[i] ?? '').startsWith('-')) {
    const a = args[i] ?? ''
    if (a === '-C') {
      base = dirOf(args[i + 1] ?? '', { ...sc, dir: base }, x)
      i += 2
    } else if (a === '-c') i += 2
    else if (/^--(git-dir|work-tree)=/.test(a)) {
      dirs.push(dirOf(a.replace(/^--[a-z-]+=/, ''), { ...sc, dir: base }, x))
      i++
    } else if (a === '--git-dir' || a === '--work-tree') {
      dirs.push(dirOf(args[i + 1] ?? '', { ...sc, dir: base }, x))
      i += 2
    } else i++
  }
  dirs.push(base)
  const sub = bare(args[i] ?? '')
  const rest = gitRest(args.slice(i + 1))
  const gsc = { ...sc, dir: base }
  if (sub === 'clone') {
    const dest = nonFlags(rest)[1]
    if (nonFlags(rest).some(a => land(a, gsc, x) === 'in') || (dest !== undefined && bad({ p: dest }, gsc, x, risky))) return 'git clone into the read-only repo'
    return undefined
  }
  const viaUrl = rest.some(a => engRepo().test(a.replace(/\/?$/, '/')))
  const inRepo = dirs.some(d => (d === null ? risky : under(d, x.engRoots)))
  if ((inRepo || viaUrl) && sub && !gitIsRead(sub, rest)) return `git ${sub} in the read-only repo`
  const push = x.pushRoots ?? []
  if (sub === 'push' && push.length && dirs.some(d => (d === null ? risky || under(x.cwd, push) : under(d, push))))
    return `git push from ${x.pushRoots?.[0] ?? 'a push-locked checkout'} (pushing this code waits for ${owner()})`
  // Reads that write a file: git archive -o, git diff --output=.
  for (let k = 0; k < rest.length; k++) {
    const a = rest[k] ?? ''
    const out = a.startsWith('--output=') ? a.slice(9) : a === '--output' || (sub === 'archive' && a === '-o') ? rest[k + 1] ?? DOUBT : undefined
    if (out !== undefined && bad({ p: out }, gsc, x, risky)) return `git ${sub} writes ${out} (read-only repo)`
  }
  return undefined
}

// gh writes against the engineering repos or the infra repo: PRs, workflow runs,
// releases, repo settings, API writes.
const GH_ENG_WRITE: Record<string, RegExp> = {
  pr: /^(create|merge|close|reopen|edit|ready|checkout|revert|update-branch|lock|unlock)$/,
  workflow: /^(run|enable|disable)$/,
  run: /^(rerun|cancel|delete)$/,
  release: /^(create|edit|delete|delete-asset|upload)$/,
  repo: /^(edit|delete|archive|unarchive|rename|sync|deploy-key|autolink)$/,
  label: /^(create|edit|delete|clone)$/,
  secret: /^(set|delete|remove)$/,
  variable: /^(set|delete|remove)$/,
  cache: /^delete$/,
  ruleset: /./,
}
// The engineering repos gh writes are denied on (config gate.engRepos, owner/repo).
const engNames = () => strings(gateKeys().engRepos)
const engRepo = (): RegExp => {
  const n = engNames().map(esc)
  return n.length ? new RegExp(`(^|[/\\s:])(${n.join('|')})(\\.git)?(\\/|$)`, 'i') : /(?!)/
}
const engShort = (): RegExp => {
  const n = engNames().map(r => esc(r.split('/').pop() ?? r))
  return n.length ? new RegExp(`^(${n.join('|')})$`, 'i') : /(?!)/
}

export function ghEngWrite(command: string, x: Ctx): string | undefined {
  const folders = new PerGroup<Cwd>(fresh(x.cwd), p => fresh(p.dir, p.alt, p.errexit))
  const ss = parse(command)
  for (let k = 0; k < ss.length; k++) {
    const s = ss[k] as Simple
    const st = folders.of(s)
    settle(ss, k, st)
    const w = unwrap(s.words)
    if (w[0] === 'set') setOpts(w.slice(1), st)
    if (w[0] === 'cd' || w[0] === 'pushd' || w[0] === 'popd') {
      const t = w[0] === 'popd' ? undefined : w.slice(1).find(a => !a.startsWith('-'))
      cdStep(ss, k, st, d => (w[0] === 'popd' ? null : t === undefined ? x.home : resolve(t, d, x.home)), t ?? '')
      continue
    }
    if (headOf(w[0]) !== 'gh') continue
    const { group, verb, repo } = ghCall(w)
    const dirs = [st.dir, ...st.alt.map(a => a.d)]
    const targetsEng = repo ? engRepo().test(repo) || engShort().test(repo) : dirs.some(d => under(d, [...x.engRoots, ...(x.pushRoots ?? [])]))
    if (group === 'api') {
      if (engRepo().test(verb.replace(/^\/?repos\//, '/')) && apiWrites(w)) return `gh api write to ${verb}`
      continue
    }
    if (targetsEng && GH_ENG_WRITE[group]?.test(verb)) return `gh ${group} ${verb} on an engineering repo (${engNames().join(', ')})`
  }
  return undefined
}

function apiWrites(w: string[]): boolean {
  const mi = w.findIndex(a => a === '-X' || a === '--method')
  const method = (mi >= 0 ? w[mi + 1] : (w.find(a => /^(-X|--method=)/.test(a)) ?? '').replace(/^(-X|--method=)/, '')) || ''
  if (method) return method.toUpperCase() !== 'GET'
  return w.some(a => /^(-f|-F|--field|--raw-field|--input)$/.test(a) || /^(--field|--raw-field|--input)=/.test(a) || /^-[fF]./.test(a))
}

const COMMENT_PATH = /(^|\/)(pulls|issues)\/(\d+|comments)\/?(comments|reviews|replies)?|\/reviews\/\d+\/(events|comments)|\/comments\/\d+\/replies/
const COMMENT_MUTATION = /mutation[\s\S]*\b(addComment|addPullRequestReview|addPullRequestReviewComment|addPullRequestReviewThread|addPullRequestReviewThreadReply|submitPullRequestReview|updatePullRequestReviewComment)\b/

export function ghApiComment(command: string): string | undefined {
  for (const s of parse(command)) {
    const w = unwrap(s.words)
    if (headOf(w[0]) !== 'gh') continue
    const { group, verb: path } = ghCall(w)
    if (group !== 'api') continue
    if (path === 'graphql') {
      if (COMMENT_MUTATION.test(command)) return 'gh api graphql comment or review mutation'
      continue
    }
    const m = COMMENT_PATH.exec(path)
    if (m && /comments|reviews|replies/.test(path) && apiWrites(w)) return `gh api write to ${path}`
  }
  return undefined
}

// kubectl / helm / terraform / pulumi writes that name prod or the infra repo.
const CLUSTER_READ: Record<string, RegExp> = {
  kubectl: /^(get|describe|logs|top|explain|api-resources|api-versions|version|config|auth|diff|events|cluster-info)$/,
  helm: /^(list|ls|status|get|history|show|search|template|lint|version|repo|env|diff)$/,
  terraform: /^(plan|show|output|validate|fmt|version|providers|graph|state|init|workspace|console)$/,
  pulumi: /^(preview|stack|config|whoami|version|about|logs)$/,
  eksctl: /^(get|info|version|utils)$/,
}

const CLUSTER_VALUE_FLAGS = new Set(['--context', '--kube-context', '-n', '--namespace', '--kubeconfig', '--cluster', '--user', '-s', '--server', '--profile', '--region', '-chdir', '--stack', '-s'])

export function clusterWrite(command: string): string | undefined {
  for (const s of parse(command)) {
    const w = unwrap(s.words)
    const tool = headOf(w[0])
    const read = CLUSTER_READ[tool]
    if (!read) continue
    if (!prodWords().test(w.join(' '))) continue
    let verb = ''
    for (let i = 1; i < w.length; i++) {
      const a = w[i] ?? ''
      if (CLUSTER_VALUE_FLAGS.has(a)) i++
      else if (!a.startsWith('-')) { verb = a; break }
    }
    if (tool === 'terraform' && verb === 'state' && /\b(rm|mv|push|replace-provider)\b/.test(w.join(' '))) return `terraform state write against ${prodLabel()}`
    if (!read.test(verb)) return `${tool} ${verb} against ${prodLabel()}`
  }
  return undefined
}

// A machine's denied commands (hard-blocks.ts machineHit) take two tests: runsDataTool, the data tool is a
// command the line runs, not a word in quoted text, a heredoc or a grep pattern; then dataWord.
const DATA_SHELLS = new Set(['bash', 'sh', 'zsh', 'dash', 'ksh', 'pwsh', 'powershell', 'cmd'])
// Line by line: a command word after the start of a line, whitespace, a separator, a subshell,
// a path slash (either way) or a quote.
export const dataWord = (tools: string[]): RegExp =>
  new RegExp(`(^|[\\s;&|({\`/\\\\"'])(${tools.map(esc).join('|')})(\\.(exe|cmd|bat))?([\\s;&|)}"'\`]|$)`, 'im')

/** The script a shell wrapper runs: the word after -c (or a cluster holding c, such as -lc),
 *  -Command, or cmd's /c (//c in Git Bash). Undefined when the wrapper runs no inline script. */
function inlineScript(words: string[]): string | undefined {
  for (let i = 1; i < words.length; i++) {
    const w = words[i] ?? ''
    if (/^-[A-Za-z]*c$/.test(w) || /^-command$/i.test(w) || /^\/{1,2}c$/i.test(w)) return words[i + 1]
    if (!w.startsWith('-') && !w.startsWith('/')) return undefined // a script file: not read here
  }
  return undefined
}

/** True when a denied data tool (psql, kubectl, gcloud) is a command the shell line runs: at the start of a
 *  simple command (after ; && || | & newlines, in ( ), $( ) or backticks, after sudo, env,
 *  timeout and the like), or inside bash -c / sh -c / pwsh -c. A word in quotes, a heredoc
 *  body no shell reads as its script, or a grep pattern is not a command. */
export function runsDataTool(command: string, tools: readonly string[], depth = 0): boolean {
  for (const simple of parse(command)) {
    const words = unwrap(simple.words)
    const head = headOf(words[0] ?? '')
    if (tools.includes(head)) return true
    if (DATA_SHELLS.has(head) && depth < 4) {
      const script = inlineScript(words)
      if (script !== undefined && runsDataTool(script, tools, depth + 1)) return true
    }
  }
  return false
}

const WRITE_SQL =/\b(insert\s+into|update\s+[\w."]+\s+set|delete\s+from|drop\s+(table|schema|database|index|view|materialized|function|role|user|extension)|alter\s+(table|schema|database|role|user|system|index|view)|truncate\b|create\s+(table|schema|database|index|view|materialized|function|role|user|extension)|grant\s|revoke\s|copy\s+[\w."]+\s+from|vacuum\b|reindex\b)/i

export function psqlWrite(command: string): string | undefined {
  const runsPsql = parse(command).some((s: Simple) => headOf(unwrap(s.words)[0]) === 'psql')
  return runsPsql && WRITE_SQL.test(command) ? 'psql with a write statement' : undefined
}

// ---------------------------------------------------------------------------
// Deletes, history and PDFs.

// Whether a row other than `self` names this tool outright (a tool pattern
// with no further check), so a catch-all row can step aside for it.
function namedElsewhere(tool: string, self: string): boolean {
  return locks().some(l => l.id !== self && !l.bash && !l.when && l.tool !== undefined && l.tool.source !== '^Bash$' && l.tool.test(tool))
}

const quoted = (w: string[]) => w.map(a => `'${a.replace(/'/g, `'\\''`)}'`).join(' ')

// The command lines a command (wrappers off) hands to something else to run: `flock f -c "x"`, `find
// -exec x \;`, `watch x`, `trap x EXIT`, `cmd /c x`, `pwsh -Command x`, `iex x`, `git rebase -x "x"`.
// A shell's -c and eval are read where they are met, since they keep the shell's own state.
function linesOf(w: string[]): string[] {
  const o = openRunner(w)
  if (o) return [...o.texts, ...[...o.commands, o.rest].filter(c => c.length).map(quoted)]
  const args = w.slice(1)
  const after = (re: RegExp) => {
    const i = args.findIndex(a => re.test(a))
    return i < 0 ? [] : args.slice(i + 1)
  }
  const ps = (words: string[]): string[] => {
    if (!words.length) return []
    try {
      return [toBash(words.join(' '))]
    } catch {
      return [words.join(' ')]
    }
  }
  switch (headOf(w[0])) {
    case 'trap': return [(args[0] === '--' ? args[1] : args[0]) ?? '']
    case 'cmd': {
      const run = after(/^\/{1,2}[ck]$/i)
      // One quoted word is a command line of its own, its backslashes path separators.
      return run.length === 1 ? [(run[0] ?? '').replace(/\\/g, '/')] : run.length ? [quoted(run)] : []
    }
    case 'pwsh':
    case 'powershell': return ps(after(/^-(c|command)$/i))
    case 'iex':
    case 'invoke-expression': return ps(args.filter(a => !/^-c(ommand)?$/i.test(a)))
    case 'saps':
    case 'start-process':
      return [args.filter(a => !/^-(FilePath|ArgumentList|Args|NoNewWindow|Wait|PassThru)$/i.test(a)).join(' ').replace(/,/g, ' ')]
    case 'git': {
      const { sub, rest } = gitSub(args)
      if (sub === 'submodule' && rest.includes('foreach')) {
        const run = rest.slice(rest.indexOf('foreach') + 1)
        const at = run.findIndex(a => !a.startsWith('-'))
        return at < 0 ? [] : [run.slice(at).join(' ')]
      }
      if (sub === 'bisect') return rest[0] === 'run' ? [rest.slice(1).join(' ')] : []
      if (sub !== 'rebase') return []
      return rest.flatMap((a, i) => (a === '-x' || a === '--exec' ? [rest[i + 1] ?? ''] : (/^(?:-x|--exec=)([\s\S]+)$/.exec(a)?.slice(1) ?? [])))
    }
    default: return []
  }
}

// Every simple command a Bash line runs, wrappers off, including those inside
// `bash -c`, `eval`, a runner's command line (linesOf) and $( ) or backticks, quoted or not. `fn` gets the words, the Simple, the command list it
// sits in and its state: `top`, copied by `fork` for each subshell, so what a cd
// in one changes ends with it (an eval runs in the shell it is in). A string
// from `fn` ends the walk.
function eachState<T>(
  command: string,
  top: T,
  fork: (parent: T, opener: string) => T,
  fn: (w: string[], s: Simple, ss: Simple[], k: number, st: T) => string | undefined,
  depth = 0,
): string | undefined {
  if (depth > 10) return undefined
  const ss = parse(command)
  const states = new PerGroup(top, fork)
  for (let k = 0; k < ss.length; k++) {
    const s = ss[k] as Simple
    const st = states.of(s)
    for (const inner of s.subs) {
      const r = eachState(inner, fork(st, '$('), fork, fn, depth + 1)
      if (r) return r
    }
    const w = unwrap(s.words)
    const cmd = w[0] ?? ''
    if (SHELLS.has(headOf(cmd))) {
      const ci = w.slice(1).findIndex(a => /^-[a-z]*c$/.test(a))
      if (ci >= 0) {
        const r = eachState(w[ci + 2] ?? '', fork(st, '('), fork, fn, depth + 1)
        if (r) return r
        continue
      }
    }
    if (cmd === 'eval') {
      const r = eachState(w.slice(1).join(' '), st, fork, fn, depth + 1)
      if (r) return r
      continue
    }
    for (const line of linesOf(w)) {
      const r = eachState(line, fork(st, '('), fork, fn, depth + 1)
      if (r) return r
    }
    const r = fn(w, s, ss, k, st)
    if (r) return r
  }
  return undefined
}
const eachCommand = (command: string, fn: (w: string[], s: Simple, ss: Simple[], k: number) => string | undefined): string | undefined =>
  eachState(command, undefined, () => undefined, fn)
// The same with the folder each command runs in: cd, pushd and popd are followed, never past the
// subshell or pipeline part they sit in.
function eachPlace(
  command: string,
  dir: string | null,
  home: string,
  fn: (w: string[], place: Place, s: Simple, ss: Simple[], k: number) => string | undefined,
): string | undefined {
  return eachState(command, placeAt(dir), forkPlace, (w, s, ss, k, place) => {
    const cmd = w[0] ?? ''
    if (!isCd(cmd)) return fn(w, place, s, ss, k)
    if (cdStays(s)) movePlace(place, cmd, cdTo(w, place.dir, home))
    return undefined
  })
}

// The words after git's subcommand. A flag or an action with a substitution joined to it is read
// without it: `-f$(x)` is `-f`.
const gitRest = (args: string[]): string[] => args.map((a, i) => (i === 0 || a.startsWith('-') ? bare(a) || a : a))

// git's subcommand and its arguments, global options skipped.
function gitSub(args: string[]): { sub: string; rest: string[] } {
  let i = 0
  while (i < args.length && (args[i] ?? '').startsWith('-')) {
    const a = args[i] ?? ''
    i += /^(-C|-c|--git-dir|--work-tree|--namespace|--super-prefix|--config-env)$/.test(a) ? 2 : 1
  }
  return { sub: bare(args[i] ?? ''), rest: gitRest(args.slice(i + 1)) }
}

const PUSH_TAKES = /^(-o|--push-option|--repo|--receive-pack|--exec)$/
const WHOLE_TREE = new Set(['.', './', ':/', ':/*', '*', ':(top)'])

// A git command that rewrites or drops history or uncommitted work.
export function gitHistory(args: string[]): string | undefined {
  const { sub, rest } = gitSub(args)
  const flags = rest.filter(a => a.startsWith('-'))
  const has = (re: RegExp) => flags.some(a => re.test(a))
  switch (sub) {
    case 'push': {
      if (has(/^(--force|--force-with-lease(=.*)?|--mirror|--prune|--delete)$/) || has(/^-[a-zA-Z]*[fd][a-zA-Z]*$/))
        return `git push ${flags.join(' ')}`.trim()
      const ops: string[] = []
      for (let i = 0; i < rest.length; i++) {
        const a = rest[i] ?? ''
        if (PUSH_TAKES.test(a)) i++
        else if (!a.startsWith('-')) ops.push(a)
      }
      const ref = ops.slice(1).find(o => o.startsWith('+') || o.startsWith(':'))
      return ref ? `git push ${ref.startsWith('+') ? 'with a forced refspec' : 'deleting a remote ref'} ${ref}` : undefined
    }
    case 'reset': return has(/^--hard$/) ? 'git reset --hard' : undefined
    case 'branch':
      if (has(/^-[a-zA-Z]*D/)) return 'git branch -D'
      return has(/^(-[a-zA-Z]*d[a-zA-Z]*|--delete)$/) && has(/^(-[a-zA-Z]*f[a-zA-Z]*|--force)$/) ? 'git branch --delete --force' : undefined
    case 'clean': return has(/^(-[a-zA-Z]*f[a-zA-Z]*|--force)$/) ? `git clean ${flags.join(' ')}` : undefined
    case 'filter-branch':
    case 'filter-repo':
      return `git ${sub}`
    case 'reflog': return rest[0] === 'expire' || rest[0] === 'delete' ? `git reflog ${rest[0]}` : undefined
    case 'gc': return has(/^--prune=(now|all)$/) || (rest.includes('--prune') && /^(now|all)$/.test(rest[rest.indexOf('--prune') + 1] ?? '')) ? 'git gc --prune=now' : undefined
    case 'prune': return has(/^(-n|--dry-run)$/) ? undefined : 'git prune'
    case 'stash': return rest[0] === 'clear' || rest[0] === 'drop' ? `git stash ${rest[0]}` : undefined
    case 'checkout':
    case 'restore': {
      if (sub === 'restore' && has(/^(-S|--staged)$/) && !has(/^(-W|--worktree)$/)) return undefined
      const dd = rest.indexOf('--')
      const paths = dd >= 0 ? rest.slice(dd + 1) : rest.filter(a => !a.startsWith('-'))
      const whole = paths.find(p => WHOLE_TREE.has(p))
      return whole ? `git ${sub} ${whole} (every file)` : undefined
    }
    default: return undefined
  }
}

// The folders whose history the owner keeps (config repos.history).
const workRoots = historyRoots
const brainOnly = (roots: string[]) => roots.filter(r => (r.split('/').pop() ?? '').toLowerCase() === brainName().toLowerCase())

// The trees parallel agents share: the brain, the workspace repo and the
// prototype flags repo (rules/general/agents § Shared repos).
// sharedRoots and SHARED_TEXT: hooks/data.ts.

const DELETE_WORDS = new Set(['rm', 'rmdir', 'unlink', 'shred', 'srm', 'trash', 'del', 'erase', 'rd', 'ri', 'remove-item'])
/** Whether a shell line runs a delete, by the name of its program: `/bin/rm`, `rm.exe`, `"rm"`,
 *  `Microsoft.PowerShell.Management\Remove-Item` or `find -delete`. One only named in text is none. */
export const runsDelete = (tool: string, command: string): boolean =>
  eachCommand(tool === 'PowerShell' ? toBash(command) : command, w => {
    const cmd = headOf(w[0])
    return DELETE_WORDS.has(cmd) || (cmd === 'find' && w.includes('-delete')) ? cmd : undefined
  }) !== undefined

const FILE_DELETES = new Set(['rm', 'srm', 'trash', 'unlink', 'shred'])

// rm -r / find -delete on a path in (or above) the brain or the workspace repo, or a rmdir, trash or
// srm there (each takes a folder with no flag), with the cwd followed through cd the way the company
// reader does; or a git command that drops history, in any repo. unlink and shred take one file at a
// time, so like a plain rm they count for a brain .md ('md') or when xargs names their files.
export function historyBash(command: string, x: Ctx, kind: 'git' | 'rm' | 'md'): string | undefined {
  if (kind === 'git') return eachCommand(command, w => (headOf(w[0]) === 'git' ? gitHistory(w.slice(1)) : undefined))
  const roots = kind === 'md' ? brainOnly(workRoots(x.home)) : workRoots(x.home)
  const wx: Ctx = { ...x, engRoots: roots, pushRoots: [] }
  const risky = x.cwd === null || under(x.cwd, roots) || historyText().test(command)
  const top: Scope = { ...fresh(x.cwd), vars: { HOME: x.home } }
  const fork = (p: Scope, opener: string): Scope => ({ ...fresh(p.dir, p.alt, p.errexit && opener !== '$(' && opener !== '`'), vars: { ...p.vars } })
  return eachState(command, top, fork, (w, s, ss, k, sc) => {
    settle(ss, k, sc)
    if (!s.words.length) {
      for (const [n, v] of Object.entries(s.assigns)) {
        const val = subst(v, sc.vars)
        if (/[$`]/.test(val)) delete sc.vars[n]
        else sc.vars[n] = expand(val, x.home)
      }
      return undefined
    }
    const cmd = headOf(w[0])
    const args = w.slice(1)
    if (cmd === 'set') setOpts(args, sc)
    if (cmd === 'cd' || cmd === 'pushd' || cmd === 'popd') {
      const t = cmd === 'popd' ? undefined : args.find(a => !a.startsWith('-'))
      const to = (d: string | null) => (cmd === 'popd' || args.includes('-') ? null : t === undefined ? x.home : dirOf(t, { ...sc, dir: d }, x))
      cdStep(ss, k, sc, to, t ?? '')
      return undefined
    }
    let targets: Target[] = []
    if (kind === 'md') {
      // rm -r is the rm-brain row; git rm -r of a folder counts here.
      if (FILE_DELETES.has(cmd)) targets = recursive(args) ? [] : (writes(cmd, args) ?? []).filter(t => /\.md$/i.test(t.p))
      else if (cmd !== 'git') return undefined
      return inEach(sc, true, c => {
        let at = c
        if (cmd === 'git') {
          const g = gitAt(args.map(a => subst(a, c.vars)), c.dir, x.home)
          if (g.sub !== 'rm' || g.rest.includes('--cached')) return undefined
          at = { ...c, dir: g.dir }
          targets = operands(g.rest).ops.filter(p => /\.md$/i.test(p) || recursive(g.rest)).map(p => ({ p }))
        }
        const t = targets.find(t => land(t.p, at, wx) === 'in')
        return t && `${cmd === 'git' ? 'git rm' : cmd} of ${t.p} (brain)`
      })
    }
    if (cmd === 'rmdir') targets = (writes(cmd, args) ?? []).map(t => ({ ...t, deep: true }))
    else if (FILE_DELETES.has(cmd)) targets = (writes(cmd, args) ?? []).filter(t => t.deep)
    else if (cmd === 'find' && args.includes('-delete')) targets = (findTargets(args) ?? []).filter(t => t.deep)
    else return undefined
    if (s.words.slice(0, s.words.length - w.length).some(a => headOf(a) === 'xargs')) targets.push({ p: DOUBT, deep: true })
    return inEach(sc, true, c => {
      for (const t of targets) {
        const l = land(t.p, c, wx)
        if (l === 'in' || l === 'above' || (l === 'doubt' && risky))
          return `${cmd}${cmd === 'find' ? ' -delete' : cmd === 'rm' ? ' -r' : ''} on ${t.p === DOUBT ? 'files it does not name' : t.p} (a history tree)`
      }
      return undefined
    })
  })
}

// The folder a cd, pushd or popd leaves the shell in; null when unknown.
function cdTo(w: string[], dir: string | null, home: string): string | null {
  const cmd = w[0] ?? ''
  // cmd.exe writes `cd /d D:\x`.
  const t = cmd === 'popd' ? '-' : w.slice(1).find((a, i, all) => !a.startsWith('-') && !(/^\/d$/i.test(a) && i < all.length - 1)) ?? '~'
  const d = t === '-' ? null : resolve(t, dir, home)
  return d && /[$*?`]/.test(d) ? null : d
}
const isCd = (cmd: string) => cmd === 'cd' || cmd === 'pushd' || cmd === 'popd'

// git's subcommand, its arguments and the folder it runs in (-C,
// --git-dir and --work-tree followed).
export function gitAt(args: string[], dir: string | null, home: string): { sub: string; rest: string[]; dir: string | null } {
  let d = dir
  let i = 0
  while (i < args.length && (args[i] ?? '').startsWith('-')) {
    const a = args[i] ?? ''
    if (a === '-C' || a === '--git-dir' || a === '--work-tree') {
      d = resolve(args[i + 1] ?? '', d, home)
      i += 2
    } else if (/^--(git-dir|work-tree)=/.test(a)) {
      d = resolve(a.replace(/^--[a-z-]+=/, ''), d, home)
      i++
    } else i += /^(-c|--namespace|--super-prefix|--config-env)$/.test(a) ? 2 : 1
  }
  return { sub: bare(args[i] ?? ''), rest: gitRest(args.slice(i + 1)), dir: d && /[$*?`]/.test(d) ? null : d }
}

const CHECKOUT_BRANCH = /^(-b|-B|--orphan|--detach)$/
const CHECKOUT_TAKES = /^(--conflict|--pathspec-from-file|-t|--track)$/
const PATHSPEC = /[*?[]|^:|^\.\/?$/

// rules/general/agents § Shared repos: a git command in the brain or the workspace repo
// that takes uncommitted work out of the shared tree. Caught: git stash
// (all but list and show), git checkout of paths (`-- <path>`, `<ref>
// <path>`, `.`, a file on disk, -p) or a forced checkout, git switch
// --discard-changes, git restore, git reset --hard. A bare `git checkout
// <name>` is a branch switch unless <name> is a file or folder on disk.
// When the folder is unknown, it counts when the command names the brain or
// the workspace repo.
export async function sharedRepoDiscard(command: string, x: Ctx): Promise<string | undefined> {
  const roots = sharedRoots(x.home)
  const found: { what: string; dir: string | null; path?: string }[] = []
  eachPlace(command, x.cwd, x.home, (w, { dir }) => {
    if (headOf(w[0]) !== 'git') return undefined
    const g = gitAt(w.slice(1), dir, x.home)
    const { sub, rest } = g
    const flags = rest.filter(a => a.startsWith('-'))
    const has = (re: RegExp) => flags.some(a => re.test(a))
    if (sub === 'stash') {
      if (rest[0] !== 'list' && rest[0] !== 'show') found.push({ what: `git stash${rest[0] && !rest[0].startsWith('-') ? ` ${rest[0]}` : ''}`, dir: g.dir })
    } else if (sub === 'restore') found.push({ what: 'git restore', dir: g.dir })
    else if (sub === 'reset') {
      // Every reset but --soft changes the index or the tree: --hard, --mixed
      // (also the default, bare or with a ref), --keep, --merge, -p, paths.
      const ops = rest.filter(a => !a.startsWith('-'))
      if (has(/^--hard$/)) found.push({ what: 'git reset --hard', dir: g.dir })
      else if (!has(/^--soft$/)) {
        const mode = flags.find(a => /^--(mixed|keep|merge)$/.test(a)) ?? (has(/^(-p|--patch)$/) ? '-p' : '')
        found.push({ what: `git reset${mode ? ` ${mode}` : ''}${ops.length ? ` ${ops.join(' ')}` : ''}`.trim(), dir: g.dir })
      }
    } else if (sub === 'switch') {
      if (has(/^(-f|--force|--discard-changes)$/)) found.push({ what: 'git switch --discard-changes', dir: g.dir })
    } else if (sub === 'checkout') {
      if (rest.includes('--')) found.push({ what: 'git checkout -- <path>', dir: g.dir })
      else if (has(/^(-p|--patch|--pathspec-from-file=.*|--pathspec-from-file)$/)) found.push({ what: 'git checkout -p', dir: g.dir })
      else if (has(/^(-f|--force)$/)) found.push({ what: 'git checkout --force', dir: g.dir })
      else if (!has(CHECKOUT_BRANCH)) {
        const ops: string[] = []
        for (let i = 0; i < rest.length; i++) {
          const a = rest[i] ?? ''
          if (CHECKOUT_TAKES.test(a) && a !== '--track') i++
          else if (!a.startsWith('-')) ops.push(a)
        }
        if (ops.length >= 2) found.push({ what: `git checkout ${ops[0]} <path>`, dir: g.dir })
        else if (ops.length === 1 && PATHSPEC.test(ops[0] ?? '')) found.push({ what: `git checkout ${ops[0]}`, dir: g.dir })
        else if (ops.length === 1 && ops[0] !== '-') found.push({ what: `git checkout ${ops[0]}`, dir: g.dir, path: ops[0] })
      }
    }
    return undefined
  })
  for (const f of found) {
    const inRepo = f.dir === null ? sharedText().test(command) : under(f.dir, roots)
    if (!inRepo) continue
    // One operand: a path only when it is on disk; otherwise a branch.
    if (f.path !== undefined) {
      const p = resolve(f.path, f.dir, x.home)
      if (!p || !(await x.exists(p))) continue
    }
    return `${f.what} in ${f.dir ?? 'a shared tree'}, a working tree other agents share; read with git show <rev>:<path> or git diff <rev> instead`
  }
  return undefined
}

const PLUGIN_TAKES = /^(-s|--scope)$/

// The plugin specs of a `claude plugin <verb>` command, or undefined.
function pluginCmd(w: string[]): { verb: string; specs: string[] } | undefined {
  if (base(w[0] ?? '').replace(/\.(exe|cmd)$/i, '') !== 'claude') return undefined
  const ops: string[] = []
  for (let i = 1; i < w.length; i++) {
    const a = w[i] ?? ''
    if (PLUGIN_TAKES.test(a)) i++
    else if (!a.startsWith('-')) ops.push(a)
  }
  if (ops[0] !== 'plugin' && ops[0] !== 'plugins') return undefined
  return { verb: ops[1] ?? '', specs: ops.slice(2) }
}

// A mod spec from the mods marketplace: name@<marketplace>, or a bare name the CLI resolves itself.
const marketplaceName = () => (typeof gateKeys().mods?.marketplace === 'string' ? gateKeys().mods!.marketplace! : '')
const ownerMod = (spec: string) => (marketplaceName() !== '' && spec.toLowerCase().endsWith(`@${marketplaceName().toLowerCase()}`)) || !spec.includes('@')

// core/mods/README § Merged from mods-never-removed-without-owner: `claude plugin uninstall|disable` of a
// mods marketplace mod, or a mv or git mv of core/mods/<name> into core/mods/archive. /load
// step 3 passes in its two shapes: an uninstall whose next command installs
// the same mod (the stale-cache refresh), and an uninstall run only when
// `grep -qx "$m"` finds the mod missing from marketplace.json (`grep -qx
// "$m" || { claude plugin uninstall "$m@the mods marketplace" ...`).
export function modRemove(command: string, x: Ctx): string | undefined {
  return eachPlace(command, x.cwd, x.home, (w, { dir }, s, ss, k) => {
    const cmd = headOf(w[0])
    const p = pluginCmd(w)
    if (p && /^(uninstall|remove|disable)$/.test(p.verb)) {
      const specs = p.specs.filter(ownerMod)
      if (!specs.length) return undefined
      if (p.verb !== 'disable') {
        // The stale-cache refresh: the next command reinstalls the same mod.
        const next = ss[k + 1]
        const link = s.after.filter(t => t !== '{' && t !== '}')
        const np = next && !link.some(t => t === '|' || t === '||' || t === '&') ? pluginCmd(unwrap(next.words)) : undefined
        if (np?.verb === 'install' && specs.every(sp => np.specs.includes(sp))) return undefined
        // The marketplace.json drop: run only when grep -qx "$m" misses.
        const prev = ss[k - 1]
        const pw = prev ? unwrap(prev.words) : []
        const name = pw[0] === 'grep' && pw.includes('-qx') ? pw.at(-1) : undefined
        if (name && /^\$\w+$/.test(name) && s.before[0] === '||' && specs.every(sp => sp.toLowerCase() === `${name}@${marketplaceName().toLowerCase()}`)) return undefined
      }
      return `claude plugin ${p.verb} ${specs.join(' ')}`
    }
    if (cmd === 'mv') return archiveMove(operands(w.slice(1), DEST_TAKES.mv).ops, dir, x.home, 'mv')
    if (cmd !== 'git') return undefined
    const g = gitAt(w.slice(1), dir, x.home)
    return g.sub === 'mv' ? archiveMove(operands(g.rest).ops, g.dir, x.home, 'git mv') : undefined
  })
}

// A move whose last operand lands in core/mods/archive and one of whose sources is
// a core/mods/<name> folder.
function archiveMove(ops: string[], dir: string | null, home: string, label: string): string | undefined {
  if (ops.length < 2) return undefined
  const place = (p: string) => (resolve(p, dir, home) ?? expand(p, home)).replace(/\/+$/, '')
  const dest = place(ops.at(-1) ?? '')
  const d = esc(modsDir())
  if (!new RegExp(`(^|\\/)${d}\\/archive(\\/|$)`, 'i').test(dest)) return undefined
  const src = ops.slice(0, -1).find(p => new RegExp(`(^|\\/)${d}\\/(?!archive$)[^/]+$`, 'i').test(place(p)))
  return src && `${label} ${src} into ${ops.at(-1)}`
}

// knowledge/strategy.md in the brain, on the Mac and on Windows.
// strategyFiles: hooks/data.ts.
const strategyText = (): RegExp => namesOf(strings(gateKeys().strategyFiles))

// A Bash write onto knowledge/strategy.md: the company reader, pointed at the
// file instead of the repo. A target it cannot place asks when the command
// names strategy.md.
export function strategyBash(command: string, x: Ctx): string | undefined {
  const files = strategyFiles(x.home)
  if (!files.length) return undefined
  return engBash(command, { ...x, engRoots: files, pushRoots: [], fileRoots: true }, strategyText())?.replace(/read-only repo/g, strings(gateKeys().strategyFiles).join(', '))
}

const PDF_TOOLS = new Set(['wkhtmltopdf', 'weasyprint', 'cupsfilter', 'pdflatex', 'xelatex', 'lualatex'])
const INTERP = /^(node|nodejs|bun|deno|tsx|ts-node|python|python3(\.\d+)?|py)$/
const PDF_CODE = /printToPDF|\bpage\.pdf\(|\.write_pdf\(|pdfkit\.from_/

// A Bash command that renders a PDF.
export function pdfBash(command: string): string | undefined {
  return eachCommand(command, w => {
    const cmd = (w[0] ?? '').split('/').pop() ?? ''
    const args = w.slice(1)
    if (args.some(a => /^--print-to-pdf(=|$)/.test(a))) return `${cmd} --print-to-pdf`
    if (PDF_TOOLS.has(cmd)) return cmd
    if (cmd === 'latexmk' && args.some(a => /^-(pdf|pdfxe|pdflua|lualatex|xelatex)$/.test(a))) return 'latexmk -pdf'
    if (cmd === 'textutil') {
      const i = args.indexOf('-convert')
      if (i >= 0 && /^pdf$/i.test(args[i + 1] ?? '')) return 'textutil -convert pdf'
    }
    if (cmd === 'pandoc') {
      for (let i = 0; i < args.length; i++) {
        const a = args[i] ?? ''
        const out = a === '-o' || a === '--output' ? args[i + 1] ?? '' : /^(-o|--output=)./.test(a) ? a.replace(/^(-o|--output=)/, '') : ''
        if (/\.pdf$/i.test(out)) return `pandoc -o ${out}`
        if ((a === '-t' || a === '--to') && /^pdf$/i.test(args[i + 1] ?? '')) return 'pandoc -t pdf'
      }
    }
    if (INTERP.test(cmd)) {
      const code = args.find(a => PDF_CODE.test(a))
      if (code) return `${cmd} code that prints a PDF`
      // Code fed on stdin (a here-doc): the parser skips its body.
      const inline = args.some(a => /^-[a-zA-Z]*[ec]$/.test(a) || a === '--eval')
      const script = args.some(a => !a.startsWith('-'))
      if (!inline && !script && PDF_CODE.test(command)) return `${cmd} reading code that prints a PDF`
    }
    return undefined
  })
}

// ---------------------------------------------------------------------------
// PDF deliverables: where a call writes one, its name, and the Desktop.

const DELIVERABLE = /\.(pdf|pptx|docx|xlsx|key|pages|numbers)$/i
const DATED_PDF = /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])-[A-Za-z0-9]+([-_.][A-Za-z0-9]+)*\.pdf$/i
// Temp, scratch and test folders hold no deliverables.
const SCRATCH_ROOTS = ['/tmp', '/private/tmp', '/var/folders', '/private/var/folders']
const SCRATCH_SEG = /^(tmp|temp|scratch|scratchpad|tests?|__tests__|fixtures?|node_modules|caches?|\.cache)$/i
const COPIERS = new Set(['cp', 'mv', 'ditto', 'rsync', 'install', 'scp'])

const base = (p: string) => p.split('/').pop() ?? p
const isPdf = (p: string) => /\.pdf$/i.test(p)

function scratch(p: string): boolean {
  return under(p, SCRATCH_ROOTS) || p.split('/').slice(0, -1).some(seg => SCRATCH_SEG.test(seg))
}

// The files a Bash command writes that look like deliverables, as written
// (relative paths resolved against the cwd, followed through cd). Inline
// script code is not read; the pdf-render ask covers it.
type Out = { p: string; src?: string } // src: the file a cp or mv copies
function bashOutputs(command: string, x: Ctx): Out[] {
  const out: Out[] = []
  let dir: string | null = null
  const add = (p: string | undefined, from?: string) => {
    if (!p || !DELIVERABLE.test(p)) return
    const r = resolve(p, dir, x.home)
    const src = from ? resolve(from, dir, x.home) ?? undefined : undefined
    if (r && !/[$*?`]/.test(r)) out.push(src ? { p: r, src } : { p: r })
  }
  eachPlace(command, x.cwd, x.home, (w, place, s) => {
    dir = place.dir
    const cmd = base(w[0] ?? '')
    const args = w.slice(1)
    for (const r of s.redirects) add(r)
    for (const a of args) {
      const m = /^--print-to-pdf=(.+)$/.exec(a)
      if (m) add(m[1])
    }
    const pos = args.filter(a => !a.startsWith('-'))
    if (cmd === 'wkhtmltopdf' || cmd === 'weasyprint') add(pos[pos.length - 1])
    for (let i = 0; i < args.length; i++) {
      const a = args[i] ?? ''
      if ((cmd === 'pandoc' && (a === '-o' || a === '--output')) || (cmd === 'textutil' && a === '-output')) add(args[i + 1])
      else if (cmd === 'pandoc' && /^(-o|--output=)./.test(a)) add(a.replace(/^(-o|--output=)/, ''))
    }
    if (COPIERS.has(cmd) && pos.length >= 2) {
      const dest = pos[pos.length - 1] ?? ''
      const srcs = pos.slice(0, -1)
      if (DELIVERABLE.test(dest)) add(dest, srcs.length === 1 ? srcs[0] : undefined)
      else if (dest.endsWith('/') || !base(dest).includes('.'))
        for (const src of srcs) if (DELIVERABLE.test(src)) add(`${dest.replace(/\/+$/, '')}/${base(src)}`, src)
    }
    return undefined
  })
  return out
}

// Every deliverable-looking file the call writes, as an absolute path.
function outputsOf(c: Call, x: Ctx): Out[] {
  if (c.tool === 'Bash') return bashOutputs(String(c.command ?? ''), x)
  const p = String(c.file_path ?? '').trim()
  const r = DELIVERABLE.test(p) ? resolve(p, x.cwd, x.home) : null
  return r ? [{ p: r }] : []
}
function writesOf(c: Call, x: Ctx): string[] {
  return outputsOf(c, x).map(o => o.p)
}

// PDFs Claude did not make keep their own names: downloads, and the brain's
// source/ folder, where customer and vendor files are saved verbatim.
function keptAsIs(home: string): string[] {
  return [...(home ? [`${home}/Downloads`] : []), ...brainRoots(home).map(b => `${b}/source`)]
}

function desktops(home: string): string[] {
  return home ? [`${home}/Desktop`, `${home}/OneDrive/Desktop`] : []
}

// The next free same-day name: report.pdf -> report-b.pdf, x-b.pdf -> x-c.pdf.
function nextName(p: string): string {
  const m = /^(.*?)(?:-([b-y]))?\.pdf$/i.exec(base(p))
  const stem = m?.[1] ?? base(p).replace(/\.pdf$/i, '')
  const letter = m?.[2] ? String.fromCharCode(m[2].toLowerCase().charCodeAt(0) + 1) : 'b'
  return `${stem}-${letter}.pdf`
}

export async function pdfOverwrite(c: Call, x: Ctx): Promise<string | undefined> {
  for (const p of writesOf(c, x)) {
    if (!isPdf(p) || scratch(p)) continue
    if (c.tool !== 'Bash' && c.tool !== 'Write') return `${c.tool} on ${p} changes a finished PDF. Save the revision as a new file, such as ${nextName(p)}`
    if (await x.exists(p)) return `${p} already exists. Do not overwrite it; save the revision under a new dated name, such as ${nextName(p)}`
  }
  return undefined
}

function today(): string {
  const d = new Date()
  const n = (v: number) => String(v).padStart(2, '0')
  return `${d.getFullYear()}-${n(d.getMonth() + 1)}-${n(d.getDate())}`
}

export async function pdfName(c: Call, x: Ctx): Promise<string | undefined> {
  for (const { p, src } of outputsOf(c, x)) {
    if (!isPdf(p) || scratch(p) || DATED_PDF.test(base(p)) || under(p, keptAsIs(x.home))) continue
    // A cp or mv of a PDF already on disk (a download) keeps its name.
    if (src && isPdf(src) && (await x.exists(src))) continue
    const slug = base(p).replace(/\.pdf$/i, '').replace(/^\d{4}-\d{2}-\d{2}-?/, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'slug'
    return `${base(p)} is not named YYYY-MM-DD-slug.pdf. Name it like ${today()}-${slug}.pdf, and add -b, -c for later versions the same day`
  }
  return undefined
}

export function desktopWrite(c: Call, x: Ctx): string | undefined {
  const p = writesOf(c, x).find(w => under(w, desktops(x.home)))
  return p && `${p} is on the Desktop. Save deliverables in the brain or the project folder instead`
}

// ---------------------------------------------------------------------------
// Readers for the one-row locks below.

const cmdBase = headOf
// A Git Bash drive path (/d/Private) as Windows writes it (D:/Private).
const winPath = (p: string) => p.replace(/\\/g, '/').replace(/^\/([a-zA-Z])(?=\/|$)/, (_, d: string) => `${d.toUpperCase()}:`)

// Each simple command with the folder it runs in: cd, pushd and popd are followed.
export function eachIn(command: string, x: Ctx, fn: (w: string[], dir: string | null, s: Simple) => string | undefined): string | undefined {
  return eachPlace(command, x.cwd, x.home, (w, place, s) => fn(w, place.dir, s))
}

// The old and new text of a Write, Edit or MultiEdit: the whole file when it
// reads and every edit applies, else the edited fragments.
async function beforeAfter(c: Call, path: string, x: Ctx): Promise<{ before: string; after: string }> {
  let old = ''
  let read = false
  try {
    old = await x.read(path)
    read = true
  } catch {}
  if (c.tool === 'Write') return { before: old, after: String(c.content ?? '') }
  const edits = (c.tool === 'MultiEdit' && Array.isArray(c.edits) ? c.edits : [c]) as Record<string, unknown>[]
  let after = old
  let whole = read
  for (const e of edits) {
    const o = String(e.old_string ?? '')
    const n = String(e.new_string ?? '')
    if (whole && o && after.includes(o)) after = e.replace_all === true ? after.split(o).join(n) : after.replace(o, () => n)
    else whole = false
  }
  if (whole) return { before: old, after }
  return { before: edits.map(e => String(e.old_string ?? '')).join('\n'), after: edits.map(e => String(e.new_string ?? '')).join('\n') }
}

// rules/general/cleanup § Personal data ----------------------------------------

const DELETERS = new Set(['rm', 'rmdir', 'unlink', 'srm', 'shred', 'trash', 'del', 'erase', 'rd', 'remove-item', 'ri'])

// The personal folders themselves, so a recursive delete of a folder that
// holds one (rm -rf D:/Private, ~/Library/Application Support/Google) counts.
function personalRoots(home: string): string[] {
  return personalDataRoots(home ? winPath(home) : '')
}
// Where a mv sends a thing away: the trash or a temp folder.
function trashPlaces(home: string): string[] {
  const h = home ? winPath(home) : ''
  return [...(h ? [`${h}/.Trash`, `${h}/AppData/Local/Temp`] : []), '/tmp', '/private/tmp', '/var/folders', '/private/var/folders', '/dev/null'].map(r => r.toLowerCase())
}

export function personalDelete(command: string, x: Ctx): string | undefined {
  const roots = personalRoots(x.home)
  const place = (p: string, dir: string | null) => winPath(resolve(p, dir, x.home) ?? expand(p, x.home))
  const holds = (t: string) => {
    const l = t.toLowerCase().replace(/\/+$/, '')
    return roots.some(r => (l === '' ? r.startsWith('/') : r.startsWith(`${l}/`)))
  }
  const caught = (p: string, dir: string | null, deep: boolean) => {
    const t = place(p, dir)
    return personalDataPath(x.home ? winPath(x.home) : '').test(t) || (deep && holds(t)) ? t : undefined
  }
  return eachIn(command, x, (w, dir) => {
    const cmd = cmdBase(w[0])
    const args = w.slice(1)
    let targets: { p: string; deep: boolean }[] = []
    let label = cmd
    if (DELETERS.has(cmd)) {
      const deep = (cmd !== 'rm' && cmd !== 'rmdir' && cmd !== 'unlink') || recursive(args)
      targets = args.filter(a => !a.startsWith('-') && !/^\/{1,2}[a-zA-Z]$/.test(a)).map(p => ({ p, deep }))
    } else if (cmd === 'find') {
      if (!args.includes('-delete') && !args.some(a => /^-(exec|execdir|ok|okdir)$/.test(a))) return undefined
      targets = (findTargets(args) ?? []).filter(t => t.deep).map(t => ({ p: t.p, deep: true }))
      label = 'find -delete'
    } else if (cmd === 'mv') {
      const { ops } = operands(args, DEST_TAKES.mv)
      const dest = ops.at(-1)
      if (ops.length < 2 || dest === undefined) return undefined
      const d = place(dest, dir).toLowerCase()
      const away = /\$recycle\.bin/i.test(d) || trashPlaces(x.home).some(t => d === t || d.startsWith(`${t}/`))
      if (!away) return undefined
      targets = ops.slice(0, -1).map(p => ({ p, deep: true }))
      label = `mv into ${dest}`
    } else return undefined
    for (const t of targets) {
      const hit = caught(t.p, dir, t.deep)
      if (hit) return `${label} on ${hit}, ${owners()} personal data; report what it is and let them decide`
    }
    return undefined
  })
}

// rules/general/publishing § Sharing HTML ----------------------------------------------------------

const POSTS = /^(-d|--data|--data-raw|--data-binary|--data-urlencode|-F|--form|--json|--post-data|--post-file|POST)(=.*)?$/
export function gistCreate(command: string): string | undefined {
  return eachCommand(command, w => {
    const head = cmdBase(w[0])
    if (head === 'gh') {
      if (w[1] === 'gist' && /^(create|new)$/.test(w[2] ?? '')) return `gh gist ${w[2]}`
      if (w[1] === 'api' && w.slice(2).some(a => /^\/?gists\/?$/.test(a)) && apiWrites(w)) return 'gh api write to gists'
      return undefined
    }
    if (/^(curl|wget|http|xh)$/.test(head) && w.some(a => /api\.github\.com\/gists\/?$/.test(a)) && w.some(a => POSTS.test(a) || /^-d./.test(a) || /^(-X|--request=?)POST$/i.test(a)))
      return `${head} POST to api.github.com/gists`
    return undefined
  })
}

// rules/general/git § Stage by name ----------------------------------------------------------------

const COMMIT_LONG_TAKES = /^--(message|file|reuse-message|reedit-message|author|date|template|fixup|squash|trailer|cleanup|pathspec-from-file)$/
/** What git commit's words say: the flag that commits every changed file, and the paths named. A
 *  short-flag cluster ends at a letter that takes a value (-m, -F, -C, -c, -t: the rest of the word,
 *  else the next one; -u, -S: the rest of the word only). */
export function commitArgs(rest: string[]): { all?: string; paths: string[] } {
  const paths: string[] = []
  let all: string | undefined
  for (let i = 0; i < rest.length; i++) {
    const a = rest[i] ?? ''
    if (a === '--') return { all, paths: [...paths, ...rest.slice(i + 1)] }
    if (!a.startsWith('-') || a === '-') paths.push(a)
    else if (a.startsWith('--')) {
      if (a === '--all') all ??= a
      else if (COMMIT_LONG_TAKES.test(a)) i++
    } else {
      const m = /^-([^mFCctuS]*)(.?)(.*)$/s.exec(a)
      if (m?.[1]?.includes('a')) all ??= a
      if (m?.[2] && !m[3] && !/[uS]/.test(m[2])) i++
    }
  }
  return { all, paths }
}

export function stageAll(command: string, x: Ctx): string | undefined {
  const roots = workRoots(x.home)
  return eachIn(command, x, (w, dir) => {
    if (cmdBase(w[0]) !== 'git') return undefined
    const g = gitAt(w.slice(1), dir, x.home)
    const flags = g.rest.filter(a => a.startsWith('-') && a !== '--')
    let what: string | undefined
    if (g.sub === 'add') {
      const dd = g.rest.indexOf('--')
      const ops = dd >= 0 ? g.rest.slice(dd + 1) : g.rest.filter(a => !a.startsWith('-'))
      const flag = flags.find(a => /^--(all|update|no-ignore-removal)$/.test(a) || /^-[a-zA-Z]*[Au][a-zA-Z]*$/.test(a))
      const whole = ops.find(p => WHOLE_TREE.has(p))
      what = flag ? `git add ${flag}` : whole ? `git add ${whole}` : undefined
    } else if (g.sub === 'commit') {
      const { all } = commitArgs(g.rest)
      what = all && `git commit ${all}`
    }
    if (!what) return undefined
    const inRepo = g.dir === null ? historyText().test(command) : under(g.dir, roots)
    return inRepo ? `${what} in ${g.dir ?? 'a history tree'} stages every changed file; name the files this step changed` : undefined
  })
}

export function workflowScope(command: string): string | undefined {
  return eachCommand(command, w => {
    if (cmdBase(w[0]) !== 'gh' || w[1] !== 'auth' || !/^(refresh|login)$/.test(w[2] ?? '')) return undefined
    const scopes: string[] = []
    for (let i = 3; i < w.length; i++) {
      const a = w[i] ?? ''
      if (a === '-s' || a === '--scopes') scopes.push(w[++i] ?? '')
      else if (a.startsWith('--scopes=')) scopes.push(a.slice(9))
      else if (/^-s./.test(a)) scopes.push(a.slice(2).replace(/^=/, ''))
    }
    return scopes.flatMap(s => s.split(/[,\s]+/)).some(s => s.toLowerCase() === 'workflow') ? `gh auth ${w[2]} with the workflow scope` : undefined
  })
}

// core/mods/README § Merged from mods-never-removed-without-owner ----------------------------------------------

const marketplaceFile = () => (typeof gateKeys().mods?.marketplaceFile === 'string' ? gateKeys().mods!.marketplaceFile! : '')
const modsDir = () => (typeof gateKeys().mods?.dir === 'string' && gateKeys().mods!.dir ? gateKeys().mods!.dir! : 'core/mods')

// The plugin names on both sides, read the same way: plugins[].name when
// both parse as JSON, else every "name" field.
function names(before: string, after: string): [string[], string[]] {
  const plugins = (t: string) => {
    try {
      const j = JSON.parse(t) as { plugins?: unknown }
      return Array.isArray(j.plugins) ? j.plugins.map(p => String((p as { name?: unknown })?.name ?? '')).filter(Boolean) : undefined
    } catch {
      return undefined
    }
  }
  const b = plugins(before)
  const a = plugins(after)
  if (b && a) return [b, a]
  const all = (t: string) => [...t.matchAll(/"name"\s*:\s*"([^"]+)"/g)].map(m => m[1] ?? '')
  return [all(before), all(after)]
}

export async function marketplaceDrop(c: Call, x: Ctx): Promise<string | undefined> {
  const p = resolve(String(c.file_path ?? ''), x.cwd, x.home)
  const f = marketplaceFile()
  if (!p || !f || !new RegExp(`(^|/)${esc(f)}$`, 'i').test(p)) return undefined
  const { before, after } = await beforeAfter(c, p, x)
  const [b, a] = names(before, after)
  const dropped = [...new Set(b.filter(n => !a.includes(n)))]
  return dropped.length ? `${c.tool} drops ${dropped.join(', ')} from ${marketplaceFile()}; a mod stays until ${owner()} names it` : undefined
}

// rules/general/machine § Package installs --------------------------------------

export function npmProxy(command: string): string | undefined {
  return eachCommand(command, w => {
    if (cmdBase(w[0]) !== 'npm') return undefined
    const sub = w.slice(1).find(a => !a.startsWith('-'))
    if (sub === undefined) return undefined
    for (let i = 1; i < w.length; i++) {
      const a = w[i] ?? ''
      const v = /^--(https-)?proxy$/.test(a) ? w[i + 1] ?? DOUBT : /^--(https-)?proxy=/.test(a) ? a.slice(a.indexOf('=') + 1) : undefined
      // An empty value turns the proxy off.
      if (v !== undefined && v !== '') return `npm ${sub} ${a}${a.includes('=') ? '' : ` ${v}`}`
    }
    return undefined
  })
}

// No code handoff: the code staging folders (config repos.codeStaging) -----------------------------------

function stagingRoots(x: Ctx): string[] {
  return dataStagingRoots(x.home, x.stagingRoot)
}

// A run of the staging runner script (config gate.staging.exempt), to the end of its simple command:
// python <script> ..., py <script> ..., or <script> itself.
const stagingRun = (): RegExp | undefined => {
  const script = gateKeys().staging?.exempt
  if (typeof script !== 'string' || !script) return undefined
  return new RegExp(String.raw`(^|[;&|(\n])(\s*)(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*(?:(?:\S*[/\\])?(?:python3?(?:\.\d+)?|py)(?:\.exe)?\s+(?:-\S+\s+)*)?["']?[^\s"';&|]*` + esc(script) + String.raw`["']?(?=[\s;&|)]|$)[^;&|\n]*`, 'g')
}

export function stagingBash(command: string, x: Ctx): string | undefined {
  // The staging runner (config gate.staging.exempt) is exempt.
  const run = stagingRun()
  const rest = run ? command.replace(run, '$1$2true') : command
  const patch = eachCommand(rest, w => {
    if (cmdBase(w[0]) !== 'git') return undefined
    const { sub } = gitSub(w.slice(1))
    return sub === 'format-patch' || sub === 'am' ? `git ${sub}` : undefined
  })
  if (patch) return `${patch}; no code handoff, ${owner()} must ask for PR code (staging runner commands are exempt)`
  const r = engBash(rest, { ...x, engRoots: stagingRoots(x), pushRoots: [] }, stagingText())
  return r && `${r.replace(/read-only repo/g, 'a code staging folder')}; no code handoff, ${owner()} must ask for PR code`
}

// ---------------------------------------------------------------------------
// Config helpers.

/** Folder names of a path list, as text a command may hold: after a path separator, a space, a
 *  quote or =, ending at a name boundary. */
function namesOf(paths: readonly string[]): RegExp {
  const names = [...new Set(paths.map(p => p.replace(/\/+$/, '').split('/').pop() ?? '').filter(Boolean))].sort((a, b) => b.length - a.length)
  return names.length ? new RegExp(String.raw`(?:^|[\\/\s'"=])(?:${names.map(esc).join('|')})(?![\w.-])`, 'i') : /(?!)/
}
/** Words that mark production (config gate.prodWords). */
const prodWords = (): RegExp => {
  const w = strings(gateKeys().prodWords)
  return w.length ? new RegExp(w.map(esc).join('|'), 'i') : /(?!)/
}
const prodLabel = () => strings(gateKeys().prodWords).join('/') || 'production'
