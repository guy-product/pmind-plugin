import { cdStays, forkPlace, movePlace, parse, PerGroup, placeAt, resolve, under, unwrap, type Simple } from '../shared/shell'
import { brainName, owner, owners, privateDirs, quoteNote, ruleNote, selfRoots as dataSelfRoots, engReadOnly } from '../data'
import { escapeRx } from '../shared/checks'
import { toBash } from './powershell'

// Pure checks, no engine calls. Every function here takes any input and never
// throws: what it cannot read yields no hit.

export type Call = Record<string, unknown> & { tool: string }

// Rule rules/general/sessions.md: never --continue, it can pick up another session. A new run
// is a fresh headless `claude -p`, never a resume or restart made the owner's step.
/** A --continue run: it can pick up another session (check resume-session). */
export const continueWarn = (): string =>
  `rule-locks [resume-session]: never claude --continue or claude -c; it can pick up another session. For a new run, start a fresh headless one with \`claude -p "<prompt>"\`, and never make a resume or restart ${owners()} step.${ruleNote('resume-session')}${quoteNote('resume-session')}`

export const SHELL_TOOL = /^(Bash|PowerShell)$/
/** A shell call's command as Bash text: a PowerShell one is rewritten, so its backslash paths are
 *  read as paths (the raw text when the rewrite fails). */
export function bashText(call: Call): string {
  const c = String(call.command ?? '')
  if (call.tool !== 'PowerShell') return c
  try {
    return toBash(c)
  } catch {
    return c
  }
}
export const CHROME_TOOL = /^mcp__.*claude-in-chrome__(navigate|tabs_create_mcp|browser_batch)$/

// ---------------------------------------------------------------------------
// Shell commands

const base = (w: string | undefined) =>
  (w ?? '').replace(/\\/g, '/').split('/').pop()?.toLowerCase().replace(/\.(exe|cmd|bat|ps1)$/, '') ?? ''

const SHELLS = new Set(['sh', 'bash', 'zsh', 'dash', 'fish'])
const POWERSHELL = new Set(['powershell', 'pwsh'])
// Programs that open a page in a browser.
const OPENER = new Set(['open', 'xdg-open', 'wslview', 'start', 'start-process', 'saps', 'explorer', 'gio'])
const BROWSER = /chrome|chromium|msedge|firefox|brave|safari/

/** The command strings a simple command hands to another shell:
 *  `bash -c '...'`, `cmd /c ...`, `powershell -Command ...`. */
function inner(w: string[]): string | undefined {
  const head = base(w[0])
  if (SHELLS.has(head)) {
    const i = w.findIndex((x, k) => k > 0 && /^-[a-z]*c[a-z]*$/i.test(x))
    return i > 0 ? w[i + 1] : undefined
  }
  if (head === 'cmd') {
    const i = w.findIndex((x, k) => k > 0 && /^\/{1,2}[ck]$/i.test(x)) // Git Bash writes //c
    return i > 0 ? w.slice(i + 1).join(' ') : undefined
  }
  if (POWERSHELL.has(head)) {
    const i = w.findIndex((x, k) => k > 0 && /^-(c|command)$/i.test(x))
    return i > 0 ? w.slice(i + 1).join(' ') : undefined
  }
  return undefined
}

// `input`, when given, gets each `< file` target with the folder it is read from: the parser's
// redirect, so a `<` inside quotes (a commit trailer's `<noreply@...>`, awk's `$1 < 507`) is no
// read, and a path after the command's own `cd` resolves from there.
function walk(
  cmd: unknown,
  visit: (w: string[], dir: string | null, s: Simple) => void,
  cwd: string | null,
  home: string,
  depth = 0,
  input?: (p: string, dir: string | null) => void,
) {
  if (typeof cmd !== 'string' || depth > 3) return
  const places = new PerGroup(placeAt(cwd), forkPlace)
  let simples: Simple[]
  try {
    simples = parse(cmd)
  } catch {
    return
  }
  for (const s of simples) {
    const place = places.of(s)
    const dir = place.dir
    if (input) for (const p of s.inputs ?? []) input(p, dir)
    const w = unwrap(s.words)
    if (!w.length) continue
    if (w[0] === 'cd' || w[0] === 'pushd' || w[0] === 'popd') {
      const to = w.slice(1).find(a => !a.startsWith('-'))
      const next = w[0] === 'popd' ? dir : to === undefined || to === '~' ? home || dir : resolve(to, dir, home) ?? dir
      if (cdStays(s)) movePlace(place, w[0], next)
      continue
    }
    const sub = inner(w)
    if (sub !== undefined) {
      walk(sub, visit, dir, home, depth + 1, input)
      continue
    }
    visit(w, dir, s)
  }
}

// ---------------------------------------------------------------------------
// Opening files

// Never open a raw markdown or notes file in the browser: open the rendered page instead.
export const MD_WARN = (what: string) =>
  `rule-locks [open-files]: never open raw markdown (${what}). Open the rendered page or the running UI, or put the text in the reply.${ruleNote('open-files')}${quoteNote('raw-markdown')}`
// Open nothing until the owner asks: no auto-open after a build, a serve or a publish.
export const OPEN_ASK = (what: string) =>
  `rule-locks [open-files]: ${owners()} latest prompt has no open, show or look word, so this open (${what}) needs their yes. Open nothing until they ask; give the URL or say "refresh".${ruleNote('open-files')}${quoteNote('open-files')}`

const OPEN_WORD = /\b(re)?open(s|ed|ing)?\b|\bshow(s|n|ed|ing)?\b|\blook(s|ed|ing)?\b/i
/** True when a prompt asks to open, show or look at something. */
export function asksOpen(prompt: unknown): boolean {
  return typeof prompt === 'string' && OPEN_WORD.test(prompt)
}

const MD = /\.(md|markdown)$/i
const WEB = /^https?:\/\//i
// A local markdown file: a path or file:// URL ending .md, query and hash off.
const localMd = (arg: string) => {
  const a = arg.replace(/[?#].*$/, '')
  return !WEB.test(a) && MD.test(a)
}

/** What a shell command opens: every opener's words, and the first local
 *  .md among them. osascript telling a browser to open a URL counts. */
export function shellOpenArgs(cmd: unknown, cwd: string | null = null, home = ''): { opens: string[]; md?: string } {
  const opens: string[] = []
  let md: string | undefined
  walk(
    cmd,
    w => {
      const head = base(w[0])
      const isPython = /^python(3(\.\d+)?)?$/.test(head) && w[1] === '-m' && w[2] === 'webbrowser'
      const script = w.slice(1).join(' ')
      const isOsa = head === 'osascript' && BROWSER.test(script.toLowerCase()) && /\bURL\b|open location/i.test(script)
      if (!OPENER.has(head) && !BROWSER.test(head) && !isPython && !isOsa) return
      opens.push(w.join(' '))
      const args = isOsa ? [...script.matchAll(/(?:file:\/\/)?[^\s"'{}]+\.(?:md|markdown)\b/gi)].map(m => m[0]) : w.slice(1)
      md ??= args.find(a => localMd(a))
    },
    cwd,
    home,
  )
  return { opens, md }
}

/** The URLs a claude-in-chrome call opens. */
export function chromeUrls(call: Call): string[] {
  const name = String(call.tool).replace(/^.*__/, '')
  const urls: unknown[] =
    name === 'browser_batch'
      ? (Array.isArray(call.actions) ? call.actions : []).flatMap(a => {
          if (!a || typeof a !== 'object') return []
          const { name: n, input } = a as { name?: unknown; input?: unknown }
          if (n !== 'navigate' && n !== 'tabs_create_mcp') return []
          return [input && typeof input === 'object' ? (input as { url?: unknown }).url : undefined]
        })
      : [call.url]
  return urls.filter((u): u is string => typeof u === 'string')
}

/** The first local .md a claude-in-chrome call would open. */
export function chromeMd(call: Call): string | undefined {
  return chromeUrls(call).find(u => localMd(u.trim()))
}

/** True when a shell command runs claude with --continue or -c. */
export function runsContinue(cmd: unknown): boolean {
  let hit = false
  walk(
    cmd,
    w => {
      let args = w
      const head = base(args[0])
      // npx @anthropic-ai/claude-code, bunx, pnpm dlx
      if (head === 'npx' || head === 'bunx' || (head === 'pnpm' && args[1] === 'dlx')) {
        args = args.slice(head === 'pnpm' ? 2 : 1)
        while (args.length && (args[0] ?? '').startsWith('-')) args = args.slice(1)
        if (!/^@anthropic-ai\/claude-code(@.*)?$/.test(args[0] ?? '')) return
      } else if (head !== 'claude') return
      for (const a of args.slice(1)) {
        if (a === '--') break
        if (a === '-c' || a === '--continue' || a.startsWith('--continue=')) hit = true
      }
    },
    null,
    '',
  )
  return hit
}

// ---------------------------------------------------------------------------
// company working tree reads

// Rule code-repo-read-origin-main.md: "Never read the working tree; never
// checkout or pull there." The local main in the read-only repo sits at
// an old commit; origin/main is current. Writes there are rule-locks'
// (rules/general/code-repos.md); this only stops reads. Reads of the push-locked
// checkout (config repos.pushLocked) pass, because builds run there.

export const READ_TOOL = /^(Read|Grep|Glob)$/

/** The company clone whose reads are denied: the Mac path under HOME only.
 *  the push-locked checkout, /e/repos/acme-app and E:\repos\acme-app reads pass (rule-locks still
 *  lists both clones for writes). */
export const engRoots = engReadOnly

type Hit = { what: string; root: string; rel: string }

const shown = (root: string, home: string) => (home && root.toLowerCase().startsWith(`${home.toLowerCase()}/`) ? `~${root.slice(home.length)}` : root)

export function staleDeny(h: Hit, home: string): string {
  const r = shown(h.root, home)
  const at = h.rel || '<path>'
  return (
    `rule-locks [stale-tree-read]: ${h.what} reads the local working tree of a read-only repo at ${r}, which can be months behind origin/main, so it is denied. ` +
    `Read origin/main through git instead. One file: git -C ${r} show origin/main:${at}. ` +
    `Search: git -C ${r} grep -n '<pattern>' origin/main -- ${h.rel || '<dir>'}. ` +
    `List files: git -C ${r} ls-tree -r --name-only origin/main${h.rel ? ` ${h.rel}` : ''}. ` +
    `Run git -C ${r} fetch first, and name the commit you read (git -C ${r} rev-parse --short origin/main).${ruleNote('stale-tree-read')}${quoteNote('stale-tree-read')}`
  )
}

/** Where `path` sits in a company clone, or undefined when it is outside. */
function inReadOnly(path: string | null, roots: string[]): { root: string; rel: string } | undefined {
  if (!path) return undefined
  for (const root of roots) {
    if (under(path, [root])) return { root, rel: path.slice(root.length).replace(/^\/+/, '') }
  }
  return undefined
}

const str = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : undefined)

/** Read, Grep or Glob on a path in a company clone. Grep and Glob with no path
 *  search the cwd. */
function toolHit(call: Call, cwd: string | null, home: string, roots: string[]): Hit | undefined {
  const tool = String(call.tool)
  const at = (p: string | undefined, dir: string | null) => (p === undefined ? dir : resolve(p, dir, home))
  if (tool === 'Read') {
    const p = str(call.file_path)
    const t = p === undefined ? undefined : inReadOnly(resolve(p, cwd, home), roots)
    return t && { what: `Read on ${p}`, ...t }
  }
  const p = str(call.path)
  const dir = at(p, cwd)
  const t = inReadOnly(dir, roots)
  if (t) return { what: `${tool} in ${p ?? dir}`, ...t }
  if (tool === 'Glob') {
    const g = str(call.pattern)
    const tg = g === undefined ? undefined : inReadOnly(resolve(g.replace(/[*?[{].*$/, '') || '.', dir, home), roots)
    if (tg) return { what: `Glob ${g}`, ...tg }
  }
  return undefined
}

// Shell commands that read files. `script`: the first positional word is a
// pattern or program, not a file, unless one of `scriptOpts` gave it.
// `cwd`: with no path, it reads the cwd ('always'), only when recursive
// ('recursive') or when nothing is piped in ('unpiped'). `values`: options
// whose value is the next word.
type Reader = { script?: boolean; scriptOpts?: string[]; cwd?: 'always' | 'recursive' | 'unpiped'; values?: string[]; stopAtOption?: boolean }
const GREP: Reader = { script: true, scriptOpts: ['-e', '-f', '--regexp', '--file'], cwd: 'recursive', values: ['-e', '-f', '-A', '-B', '-C', '-m', '-d', '-D', '--regexp', '--file', '--include', '--exclude', '--exclude-dir'] }
const RG: Reader = {
  script: true,
  scriptOpts: ['-e', '-f', '--regexp', '--file', '--files'],
  cwd: 'unpiped',
  values: ['-e', '-f', '-g', '-t', '-T', '-A', '-B', '-C', '-m', '-M', '-j', '-d', '--regexp', '--file', '--glob', '--iglob', '--type', '--type-not', '--max-depth', '--max-count', '--threads'],
}
const FILES: Reader = {}
const LIST: Reader = { cwd: 'always' }
const READERS: Record<string, Reader> = {
  cat: FILES, tac: FILES, less: FILES, more: FILES, bat: { values: ['-l', '--language', '-r', '--line-range'] }, nl: FILES, wc: FILES, strings: FILES, xxd: FILES, od: FILES, hexdump: FILES,
  head: { values: ['-n', '-c'] },
  tail: { values: ['-n', '-c'] },
  sed: { script: true, scriptOpts: ['-e', '-f', '--expression', '--file'], values: ['-e', '-f', '--expression', '--file'] },
  awk: { script: true, scriptOpts: ['-f'], values: ['-F', '-v', '-f'] },
  gawk: { script: true, scriptOpts: ['-f'], values: ['-F', '-v', '-f'] },
  grep: GREP, egrep: GREP, fgrep: GREP,
  rg: RG, ag: { ...RG, scriptOpts: [] }, ack: { ...RG, scriptOpts: [] },
  find: { cwd: 'always', stopAtOption: true },
  fd: { script: true, cwd: 'always', values: ['-e', '-t', '-E', '-d', '--extension', '--type', '--exclude', '--max-depth'] },
  ls: LIST, tree: LIST,
  // PowerShell, for the Windows clone
  'get-content': FILES, gc: FILES, 'select-string': FILES, sls: FILES, 'get-childitem': LIST, gci: LIST, dir: LIST,
}

/** The paths a reader command reads; the cwd stands in when it reads it with
 *  no path named. */
function readPaths(w: string[], s: Simple, r: Reader): string[] {
  const pos: string[] = []
  let scriptGiven = false
  let recursive = false
  for (let i = 1; i < w.length; i++) {
    const a = w[i] ?? ''
    if (a === '--') {
      pos.push(...w.slice(i + 1))
      break
    }
    if (a.startsWith('-') && a.length > 1) {
      if (r.stopAtOption) break
      const name = a.startsWith('--') ? a.replace(/=.*$/, '') : a.slice(0, 2)
      if (r.scriptOpts?.includes(name)) scriptGiven = true
      if (a === '--recursive' || a === '--dereference-recursive' || (/^-[a-zA-Z]+$/.test(a) && /[rR]/.test(a))) recursive = true
      if (r.values?.includes(a)) i++
      continue
    }
    if (a !== '') pos.push(a)
  }
  if (r.script && !scriptGiven) pos.shift()
  if (pos.length) return pos
  const piped = s.before.includes('|')
  if (r.cwd === 'always' || (r.cwd === 'recursive' && recursive) || (r.cwd === 'unpiped' && !piped)) return ['.']
  return []
}

// Local refs that sit at the stale local main. A rev is tested on its base
// (HEAD~2 and main^ count as HEAD and main).
const STALE_REV = /^(HEAD|@|main|master)?([~^].*)?$/i
const staleRev = (rev: string) => STALE_REV.test(rev)

/** A git call in a company clone that reads the stale local tree, index or
 *  branch: git grep with no origin/main or commit (or with --cached,
 *  --untracked, --no-index), git show or cat-file of HEAD:, main: or :path,
 *  git ls-tree of HEAD or main, git ls-files. git fetch, git log and git diff
 *  pass. */
function gitStale(w: string[], dir: string | null, home: string): string | undefined {
  let i = 1
  let repo = dir
  for (; i < w.length; i++) {
    const a = w[i] ?? ''
    if (a === '-C') repo = resolve(w[++i] ?? '', repo, home)
    else if (a === '-c' || a === '--git-dir' || a === '--work-tree') i++
    else if (!a.startsWith('-')) break
  }
  const sub = w[i] ?? ''
  const rest = w.slice(i + 1)
  const opts = rest.filter(a => a.startsWith('-'))
  const pos = (values: string[]) => {
    const out: string[] = []
    for (let k = 0; k < rest.length; k++) {
      const a = rest[k] ?? ''
      if (a === '--') break
      if (a.startsWith('-')) {
        if (values.includes(a)) k++
        continue
      }
      out.push(a)
    }
    return out
  }
  const at = (detail: string) => ({ detail, repo })
  let hit: { detail: string; repo: string | null } | undefined
  if (sub === 'grep') {
    if (opts.some(o => /^--(cached|untracked|no-index)$/.test(o))) hit = at('git grep on the index or files')
    else {
      const p = pos(['-e', '-f', '-A', '-B', '-C', '-m', '--max-depth', '--threads', '-O', '--open-files-in-pager'])
      const revs = opts.some(o => o === '-e' || o === '-f' || o.startsWith('--regexp') || o.startsWith('--file')) ? p : p.slice(1)
      if (!revs.length) hit = at('git grep with no origin/main or commit')
      else if (revs.some(staleRev)) hit = at(`git grep on ${revs.find(staleRev)}`)
    }
  } else if (sub === 'show' || sub === 'cat-file') {
    const bad = pos([]).find(a => a.includes(':') && staleRev(a.slice(0, a.indexOf(':'))))
    if (bad) hit = at(`git ${sub} ${bad}`)
  } else if (sub === 'ls-tree') {
    const t = pos([])[0]
    if (t !== undefined && staleRev(t)) hit = at(`git ls-tree ${t}`)
  } else if (sub === 'ls-files') hit = at('git ls-files')
  return hit && hit.repo !== null ? `${hit.detail}\u0000${hit.repo}` : undefined
}

/** Every stale company read in a shell command. */
function shellHits(cmd: string, cwd: string | null, home: string, roots: string[]): Hit[] {
  const hits: Hit[] = []
  walk(
    cmd,
    (w, dir, s) => {
      const head = base(w[0])
      if (head === 'git') {
        const g = gitStale(w, dir, home)
        if (!g) return
        const [what, repo] = g.split('\u0000')
        const t = inReadOnly(repo ?? null, roots)
        if (t) hits.push({ what: what ?? 'git', root: t.root, rel: '' })
        return
      }
      const r = READERS[head]
      if (!r) return
      for (const p of readPaths(w, s, r)) {
        const t = inReadOnly(p === '.' ? dir : resolve(p, dir, home), roots)
        if (t) hits.push({ what: p === '.' ? `${head} in ${dir}` : `${head} ${p}`, ...t })
      }
    },
    cwd,
    home,
    0,
    (p, dir) => {
      const t = inReadOnly(resolve(p, dir, home), roots)
      if (t) hits.push({ what: `< ${p}`, ...t })
    },
  )
  return hits
}

/** The deny text for a call that reads a company working tree, or undefined.
 *  Never throws; an error inside denies. */
export function staleRead(call: Call, cwd: string | null, home: string): string | undefined {
  try {
    const roots = engRoots(home)
    const c = cwd ? cwd.replace(/\\/g, '/') : null
    const tool = String(call.tool)
    let hit: Hit | undefined
    if (READ_TOOL.test(tool)) hit = toolHit(call, c, home, roots)
    else if (SHELL_TOOL.test(tool) && typeof call.command === 'string') hit = shellHits(bashText(call), c, home, roots)[0]
    return hit && staleDeny(hit, home)
  } catch {
    return "rule-locks [stale-tree-read]: the read-only repo read check failed, so this call is denied (fail closed). Read that code only through git -C <repo> show origin/main:<path> or git -C <repo> grep -n '<pattern>' origin/main."
  }
}

// ---------------------------------------------------------------------------
// The brain's private self/ folder

// Brain CLAUDE § Never store or send: "The self/ area (PM self-improvement) is
// private: never surface it in session-start orientation, 'open brain'
// summaries or any roll-up. Load and discuss it only when I explicitly ask
// about PM self-improvement." Reads of
// self/ are denied until one of their main-thread prompts in the session asks
// about it. Writes pass.

/** The self/ folders of the brain clones: the Mac path under HOME and the
 *  Windows clone in both spellings. */
export const selfRoots = dataSelfRoots

// The private folders by name (config private.brain), "self/" where a text names them.
const dirs = (): string[] => privateDirs()
const named = (join = ' and '): string => dirs().map(d => `${d}/`).join(join) || 'self/'
const folders = (): string => `${named()} folder${dirs().length > 1 ? 's' : ''}`
// The private folder a root is, relative to its brain.
const dirOf = (root: string): string => dirs().find(d => root.toLowerCase().endsWith(`/${d.toLowerCase()}`)) ?? root.split('/').pop() ?? ''
const last = (d: string): string => d.split('/').pop() ?? d
const quoted = (s: string): string => (/^[\w./-]+$/.test(s) ? s : `'${s}'`)
// One glob over every private folder, `head` before each name (a Grep call can hold only one glob).
const oneGlob = (head: string): string => `!${head}${dirs().length > 1 ? `{${dirs().join(',')}}` : dirs()[0] ?? 'self'}/**`

// Words in the owner's prompt that open self/ for the rest of the session.
const SELF_ASK = /\bself[-\s]?improvement\b|(^|[\s/~'"`(])self\/|\bmy\s+growth\b|\bpm\s+growth\b|\bcoach\s+me\b/i

/** True when a prompt asks about PM self-improvement. */
export function asksSelf(prompt: unknown): boolean {
  return typeof prompt === 'string' && SELF_ASK.test(prompt.replace(/[\u2018\u2019]/g, "'"))
}

const selfTail = () => `${named()} open${dirs().length > 1 ? '' : 's'} only when ${owner()} asks about PM self-improvement in this session.${ruleNote('self-private')} Do not mention or summarize it.`

export const selfDeny = (what: string) =>
  `rule-locks [self-private]: ${what} reads the brain's ${folders()}, which ${dirs().length > 1 ? 'are' : 'is'} private, so it is denied. ${selfTail()}`

export const selfWideDeny = (what: string, how: string) =>
  `rule-locks [self-private]: ${what} searches a folder that holds the brain's private ${folders()}, so it is denied. ${how} ${selfTail()}`

const GREP_HOW = () => `Add an exclude: glob '${oneGlob('')}' on Grep, or set path to a folder outside ${named()}.`
const GLOB_HOW = () => `Glob has no exclude, so narrow it: set path or the pattern to a folder outside ${named()} (for example knowledge/**/*.md), or use Grep with glob '${oneGlob('')}'.`
const SHELL_HOW = () => {
  const each = (f: (d: string) => string) => dirs().map(f).join(' ')
  return `Add an exclude: ${each(d => `--exclude-dir=${quoted(last(d))}`)} on grep, ${each(d => `-g '!${d}/**'`)} on rg, ${each(d => `-E ${quoted(d)}`)} on fd, ${each(d => `-not -path '*/${d}/*'`)} on find, ${each(d => `':!${d}'`)} on git grep, or name a folder outside ${named()}.`
}

/** Where a path sits against the private folders: 'in' inside one, 'over' a
 *  folder that holds the ones in `roots`, undefined elsewhere. */
function selfPlace(path: string | null, roots: string[]): { at: 'in' | 'over'; roots: string[] } | undefined {
  if (!path) return undefined
  const inside = roots.find(root => under(path, [root]))
  if (inside) return { at: 'in', roots: [inside] }
  const held = roots.filter(root => under(root, [path]))
  return held.length ? { at: 'over', roots: held } : undefined
}

const relSegs = (from: string, root: string) => root.slice(from.replace(/\/+$/, '').length).split('/').filter(Boolean)

function segRe(seg: string): RegExp {
  let out = ''
  for (let i = 0; i < seg.length; i++) {
    const c = seg[i] ?? ''
    if (c === '*') out += '[^/]*'
    else if (c === '?') out += '[^/]'
    else if (c === '{') out += '('
    else if (c === '}') out += ')'
    else if (c === ',' && out.includes('(')) out += '|'
    else if (c === '[') {
      const j = seg.indexOf(']', i + 1)
      if (j > i) {
        out += `[${seg.slice(i + 1, j).replace(/^!/, '^').replace(/\\/g, '\\\\')}]`
        i = j
      } else out += '\\['
    } else out += c.replace(/[.+^$()|\\]/g, '\\$&')
  }
  return new RegExp(`^${out}$`, 'i')
}

/** True when the glob segments, read from a folder that holds self/, can
 *  match a file inside self/. */
function globReaches(pat: string[], rel: string[]): boolean {
  if (!pat.length) return false
  if (pat[0] === '**') return true
  if (!rel.length) return true
  let ok: boolean
  try {
    ok = segRe(pat[0] ?? '').test(rel[0] ?? '')
  } catch {
    ok = true
  }
  return ok && globReaches(pat.slice(1), rel.slice(1))
}

/** True when an exclude's value names the private folder `dir`, by its path or its last part. */
const mentions = (s: string | undefined, dir: string): boolean =>
  new RegExp(String.raw`(^|[/!*{,=:)^])(${[...new Set([dir, last(dir)])].map(escapeRx).join('|')})(\/|\*|,|\}|$)`, 'i').test(s ?? '')

/** True when a recursive shell search leaves the private folder `dir` out. */
function shellExcludes(head: string, w: string[], dir: string): boolean {
  const mentionsSelf = (s: string | undefined) => mentions(s, dir)
  const findLike = w.some(a => a === '-prune' || a === '-not' || a === '!')
  for (let i = 1; i < w.length; i++) {
    const a = w[i] ?? ''
    const next = w[i + 1]
    if (/^--(exclude-dir|exclude|ignore-dir|ignore)=/.test(a) && mentionsSelf(a.replace(/^[^=]*=/, ''))) return true
    if (/^(--exclude-dir|--exclude|--ignore-dir|--ignore)$/.test(a) && mentionsSelf(next)) return true
    // -E is an exclude for fd only; for grep and rg it takes no exclude (grep -E is a pattern type).
    if (head === 'fd' && ((a === '-E' && mentionsSelf(next)) || (/^-E./.test(a) && mentionsSelf(a.slice(2))))) return true
    if (/^(--glob|--iglob)=!/.test(a) && mentionsSelf(a.replace(/^[^=]*=!/, ''))) return true
    if (/^(-g|--glob|--iglob)$/.test(a) && (next ?? '').startsWith('!') && mentionsSelf((next ?? '').slice(1))) return true
    if (/^-g!/.test(a) && mentionsSelf(a.slice(3))) return true
    if (findLike && /^-(i?path|i?wholename|i?name)$/.test(a) && mentionsSelf(next)) return true
  }
  return false
}

/** How deep a recursive search goes, in find's -maxdepth terms (1 = the start folder's own
 *  entries), or undefined when it sets no limit. find -maxdepth, fd and rg -d / --max-depth,
 *  tree -L, Get-ChildItem -Depth (0 there = the folder's own entries). */
function searchDepth(head: string, w: string[]): number | undefined {
  let depth: number | undefined
  for (let i = 1; i < w.length; i++) {
    const a = w[i] ?? ''
    const eq = /^(--max-?depth)=(\d+)$/.exec(a)
    const n = (v: string | undefined) => (v !== undefined && /^\d+$/.test(v) ? Number(v) : undefined)
    let d: number | undefined
    if (head === 'find' && a === '-maxdepth') d = n(w[i + 1])
    else if ((head === 'fd' || head === 'rg') && eq) d = Number(eq[2])
    else if ((head === 'fd' || head === 'rg') && (a === '-d' || a === '--max-depth' || a === '--maxdepth')) d = n(w[i + 1])
    else if (head === 'tree' && a === '-L') d = n(w[i + 1])
    else if ((head === 'get-childitem' || head === 'gci' || head === 'dir') && /^-depth$/i.test(a)) {
      const v = n(w[i + 1])
      d = v === undefined ? undefined : v + 1
    }
    if (d !== undefined) depth = depth === undefined ? d : Math.min(depth, d)
  }
  return depth
}

const RECURSIVE_ALWAYS = new Set(['rg', 'ag', 'ack', 'find', 'fd', 'tree'])
function recursive(head: string, w: string[]): boolean {
  if (RECURSIVE_ALWAYS.has(head)) return true
  const flags = w.slice(1).filter(a => a.startsWith('-'))
  if (head === 'grep' || head === 'egrep' || head === 'fgrep') return flags.some(a => a === '--recursive' || a === '--dereference-recursive' || (/^-[a-zA-Z]+$/.test(a) && /[rR]/.test(a)))
  if (head === 'ls') return flags.some(a => /^-[a-zA-Z]*R/.test(a) || a === '--recursive')
  if (head === 'get-childitem' || head === 'gci' || head === 'dir') return flags.some(a => /^-r(ecurse)?$/i.test(a))
  return false
}

/** A git call that reads self/: git grep over it with no ':!self' pathspec,
 *  or git show / cat-file of <rev>:self/... */
function gitSelf(w: string[], dir: string | null, home: string, roots: string[]): string | undefined {
  let i = 1
  let repo = dir
  for (; i < w.length; i++) {
    const a = w[i] ?? ''
    if (a === '-C') repo = resolve(w[++i] ?? '', repo, home)
    else if (a === '-c' || a === '--git-dir' || a === '--work-tree') i++
    else if (!a.startsWith('-')) break
  }
  const sub = w[i] ?? ''
  const rest = w.slice(i + 1)
  if (sub === 'grep') {
    const dd = rest.indexOf('--')
    const specs = dd >= 0 ? rest.slice(dd + 1) : []
    const left = roots.filter(r => !specs.some(s => new RegExp(String.raw`^:(!|\^|\(exclude\))\/?${escapeRx(dirOf(r))}(\/|$)`, 'i').test(s)))
    if (!left.length) return undefined
    // Excludes alone search the whole folder.
    const named = specs.filter(s => !/^:(!|\^|\(exclude\))/i.test(s))
    const scopes = named.length ? named.map(s => resolve(s.replace(/^:\(top\)|^:\//, ''), repo, home)) : [repo]
    for (const sc of scopes) {
      const place = selfPlace(sc, left)
      if (place?.at === 'in') return selfDeny(`git grep in ${sc}`)
      if (place?.at === 'over') return selfWideDeny(`git grep in ${sc}`, SHELL_HOW())
    }
    return undefined
  }
  if (sub === 'show' || sub === 'cat-file') {
    for (const a of rest) {
      if (a.startsWith('-') || !a.includes(':')) continue
      const path = a.slice(a.indexOf(':') + 1)
      const brain = roots.map(r => r.slice(0, -dirOf(r).length - 1)).find(b => repo && under(repo, [b]))
      if (!brain) continue
      const abs = /^\.\.?\//.test(path) ? resolve(path, repo, home) : resolve(path, brain, home)
      if (selfPlace(abs, roots)?.at === 'in') return selfDeny(`git ${sub} ${a}`)
    }
  }
  return undefined
}

/** The deny text for a Read, Grep or Glob call on self/. */
function selfToolHit(call: Call, cwd: string | null, home: string, roots: string[]): string | undefined {
  const tool = String(call.tool)
  if (tool === 'Read') {
    const p = str(call.file_path)
    return p !== undefined && selfPlace(resolve(p, cwd, home), roots)?.at === 'in' ? selfDeny(`Read on ${p}`) : undefined
  }
  const p = str(call.path)
  const dir = p === undefined ? cwd : resolve(p, cwd, home)
  if (tool === 'Grep') {
    const place = selfPlace(dir, roots)
    if (place?.at === 'in') return selfDeny(`Grep in ${p ?? dir}`)
    if (place?.at === 'over') {
      const g = str(call.glob)
      if (g && g.startsWith('!') && place.roots.every(r => mentions(g.slice(1), dirOf(r)))) return undefined
      return selfWideDeny(`Grep in ${p ?? dir}`, GREP_HOW())
    }
    return undefined
  }
  const g = str(call.pattern)
  if (g === undefined) {
    return selfPlace(dir, roots)?.at === 'in' ? selfDeny(`Glob in ${p ?? dir}`) : undefined
  }
  const segs = g.replace(/\\/g, '/').split('/')
  const lit: string[] = []
  while (segs.length > 1 && !/[*?[{]/.test(segs[0] ?? '')) lit.push(segs.shift() ?? '')
  if (segs.length === 1 && !/[*?[{]/.test(segs[0] ?? '')) lit.push(segs.shift() ?? '')
  const litPath = lit.join('/')
  const baseDir = litPath === '' ? dir : litPath.startsWith('/') || /^[A-Za-z]:/.test(litPath) || litPath.startsWith('~') || /^\$\{?HOME/.test(litPath) ? resolve(litPath, null, home) : resolve(litPath, dir, home)
  const place = selfPlace(baseDir, roots)
  if (place?.at === 'in') return selfDeny(`Glob ${g}`)
  if (place?.at === 'over' && baseDir && place.roots.some(r => globReaches(segs, relSegs(baseDir, r)))) return selfWideDeny(`Glob ${g}${p ? ` in ${p}` : ''}`, GLOB_HOW())
  return undefined
}

/** The deny text for a shell command that reads self/. */
function selfShellHit(cmd: string, cwd: string | null, home: string, roots: string[]): string | undefined {
  let hit: string | undefined
  walk(
    cmd,
    (w, dir, s) => {
      if (hit) return
      const head = base(w[0])
      if (head === 'git') {
        hit = gitSelf(w, dir, home, roots)
        return
      }
      const r = READERS[head]
      if (!r) return
      if (head === 'sed' && w.some(a => /^-[a-zA-Z]*i/.test(a) || a.startsWith('--in-place'))) return
      const deep = recursive(head, w)
      for (const p of readPaths(w, s, r)) {
        const abs = p === '.' ? dir : resolve(p, dir, home)
        const place = selfPlace(abs, roots)
        const what = p === '.' ? `${head} in ${dir}` : `${head} ${p}`
        // A depth limit that stops at or above the self/ folder's own entry reads nothing inside it
        // (`find / -maxdepth 0` reads nothing inside it).
        const limit = place?.at === 'over' && abs ? searchDepth(head, w) : undefined
        const reached = (root: string) => !(limit !== undefined && abs !== null && limit <= relSegs(abs, root).length) && !shellExcludes(head, w, dirOf(root))
        if (place?.at === 'in') hit = selfDeny(what)
        else if (place?.at === 'over' && deep && place.roots.some(reached)) hit = selfWideDeny(what, SHELL_HOW())
        if (hit) return
      }
    },
    cwd,
    home,
    0,
    (p, dir) => {
      if (!hit && selfPlace(resolve(p, dir, home), roots)?.at === 'in') hit = selfDeny(`< ${p}`)
    },
  )
  return hit
}

/** The deny text for a call that reads the brain's self/ folder, or
 *  undefined. Writes pass. Never throws; an error inside denies. */
export function selfRead(call: Call, cwd: string | null, home: string): string | undefined {
  try {
    const roots = selfRoots(home)
    const c = cwd ? cwd.replace(/\\/g, '/') : null
    const tool = String(call.tool)
    if (READ_TOOL.test(tool)) return selfToolHit(call, c, home, roots)
    if (SHELL_TOOL.test(tool) && typeof call.command === 'string') return selfShellHit(bashText(call), c, home, roots)
    return undefined
  } catch {
    return `rule-locks [self-private]: the ${named()} read check failed, so this call is denied (fail closed). ${selfTail()}`
  }
}

// code-repo-read-origin-main: "Name the commit read in every code citation."
// After a Write, Edit or MultiEdit of a brain .md under knowledge/, decisions/
// or drafts/ whose new text cites code (path/file.ext:line, company code, not
// brain paths), warn when the file names no commit (a 7 to 40 character hex
// sha with a letter and a digit). Warn only, never a deny.
const CITE = /(?<![\w./-])((?:[\w.-]+\/)+[\w.-]+\.(?:tsx?|jsx?|mjs|py|go|sql|java|kt|rb|rs|cs|php)):\d+/g
const BRAIN_PATH = /^(?:\.\/|\.\.\/)*(?:core|mods|\.claude|scripts|knowledge|decisions|drafts|rules|source|notes)\//
const SHA = /\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b/

/** A brain .md under knowledge/, decisions/ or drafts/, any clone or worktree. */
export const citeDoc = (path: string): boolean => {
  const n = escapeRx(brainName())
  return n !== '' && new RegExp(String.raw`/${n}/(?:\.claude/worktrees/[^/]+/)?(?:knowledge|decisions|drafts)/.+\.md$`, 'i').test(path)
}

/** company code citations in a text, brain paths left out. */
export function codeCitations(text: string): string[] {
  return [...text.matchAll(CITE)].map(m => m[0]).filter(c => !BRAIN_PATH.test(c))
}

/** The warn for a written brain file: its new text cites code and the file
 *  names no commit; else undefined. */
export function citeWarn(path: string, added: string, file: string): string | undefined {
  if (!citeDoc(path.replace(/\\/g, '/'))) return undefined
  const cites = codeCitations(added)
  if (cites.length === 0 || SHA.test(file)) return undefined
  const name = path.replace(/^.*[\\/]/, '')
  return `rule-locks [commit-cite]: ${name} cites code (${cites.slice(0, 3).join(', ')}) but names no commit. Add the origin/main commit read, e.g. "read at origin/main abc1234".${ruleNote('commit-cite')}`
}

// ---------------------------------------------------------------------------
// self/ exclude rewrite: searches that would hit a private folder (config private.brain; self/ in
// the examples, one exclude per folder) get the exclude added instead
// of being denied. A brain-wide search with no self/ exclude gets
// the exclude added: Grep with no glob gets glob '!**/self/**'; a Bash grep -r gets --exclude-dir=self,
// rg gets -g '!**/self/**', fd gets -E self, find gets -not -path '*/self/*' after its start folders.
// A find with -o gets -path '*/self' -prune -o in front instead. Every search head in a pipeline
// or list gets its exclude; a grep fed by a pipe reads stdin and is left alone. Glob has no exclude, a Grep that already has a glob can hold only one, and git grep,
// ag, ack, tree, ls -R and PowerShell keep the deny. The rewrite counts only when the rewritten
// call passes selfRead; a direct read of self/ is never rewritten.
// ---------------------------------------------------------------------------

const SEARCH_HEAD = /(^|[\s;|&(`])(grep|egrep|fgrep|rg|fd|find)(?=\s|$)/g
/** The excludes to add after a search head, one per private folder; undefined for find. */
function shellExclude(head: string): string | undefined {
  const each = (f: (d: string) => string) => dirs().map(f).join('')
  if (/^[ef]?grep$/.test(head)) return each(d => ` --exclude-dir=${quoted(last(d))}`)
  if (head === 'rg') return each(d => ` -g '!**/${d}/**'`)
  return head === 'fd' ? each(d => ` -E ${quoted(d)}`) : undefined
}
// Words that may stand before a search head in its own command: wrappers, keywords, VAR=value.
const HEAD_PREFIX = /^(sudo|env|command|nohup|time|exec|nice|builtin|xargs|do|then|else|elif|if|while|until|!|\{|[A-Za-z_][A-Za-z0-9_]*=\S*|-\S*)$/
const FIND_ACTION = /(^|\s)-(print0?|printf|fprint0?|fprintf|exec|execdir|ok|okdir|delete|ls|fls|quit)(\s|$)/

/** Per character of a command: true where it sits inside quotes or after a backslash. */
function quotedMask(cmd: string): boolean[] {
  const q: boolean[] = new Array(cmd.length).fill(false)
  let i = 0
  while (i < cmd.length) {
    const c = cmd[i]
    if (c === '\\') {
      q[i] = q[i + 1] = true
      i += 2
    } else if (c === "'" || c === '"') {
      const j = cmd.indexOf(c, i + 1)
      const e = j < 0 ? cmd.length - 1 : j
      for (let k = i; k <= e; k++) q[k] = true
      i = e + 1
    } else if (c === '#' && (i === 0 || /[\s;|&()]/.test(cmd[i - 1] ?? ''))) {
      // A comment holds no command, and a quote in it opens nothing.
      while (i < cmd.length && cmd[i] !== '\n') q[i++] = true
    } else if (c === '<' && cmd[i + 1] === '<' && cmd[i + 2] !== '<') {
      // A here-doc body is text, not commands: mask it up to its delimiter line.
      const m = /^<<-?\s*(['"]?)([^\s'";|&<>]+)\1/.exec(cmd.slice(i))
      const nl = cmd.indexOf('\n', i)
      if (!m || nl < 0) {
        i += 2
        continue
      }
      let k = nl + 1
      while (k < cmd.length) {
        const e = cmd.indexOf('\n', k)
        const line = cmd.slice(k, e < 0 ? cmd.length : e)
        const stop = e < 0 ? cmd.length : e + 1
        for (let x = k; x < stop; x++) q[x] = true
        k = stop
        if (line.replace(/^\t+/, '').trim() === m[2]) break
      }
      i += m[0].length
    } else i++
  }
  return q
}

/** Where the simple command around `at` starts and ends, and the operator before it. */
function segment(cmd: string, q: boolean[], at: number): { start: number; end: number; op: string } {
  const isOp = (k: number) => !q[k] && /[;|&()\n`]/.test(cmd[k] ?? '')
  let start = at
  while (start > 0 && !isOp(start - 1)) start--
  let end = at
  while (end < cmd.length && !isOp(end)) end++
  let k = start - 1
  let op = ''
  while (k >= 0 && isOp(k) && op.length < 2) op = cmd[k--] + op
  return { start, end, op }
}

type Edit = { at: number; text: string }

/** The edits that add the self/ exclude to one search head, or undefined when it has no safe one. */
function headEdits(cmd: string, head: string, end: number, segEnd: number): Edit[] | undefined {
  const add = shellExclude(head)
  if (add !== undefined) return [{ at: end, text: add }]
  // find: start folders are the words before the first one that opens the expression.
  const rest = cmd.slice(end, segEnd)
  const paths = /^(?:\s+(?![-(!])[^\s'"`;|&()<>]+)*/.exec(rest)?.[0] ?? ''
  const after = rest.slice(paths.length)
  if (after !== '' && !/^\s/.test(after)) return undefined
  const at = end + paths.length
  if (!/(^|\s)(-o|-or)(\s|$)/.test(after)) return [{ at, text: dirs().map(d => ` -not -path '*/${d}/*'`).join('') }]
  // With -o a trailing -not -path binds to the last branch only, so prune self/ in front.
  // The expression goes in parens so self/'s own entry is not printed; -print is added only when
  // the expression has no action of its own (find would add it around the whole).
  const tail = after.replace(/\s+$/, '')
  const print = FIND_ACTION.test(tail) ? '' : ' -print'
  const own = dirs().map(d => `-path '*/${d}'`).join(' -o ')
  return [
    { at, text: ` ${dirs().length > 1 ? `\\( ${own} \\)` : own} -prune -o \\(` },
    { at: at + tail.length, text: ` \\)${print}` },
  ]
}

/** Rewrites of a command with the self/ exclude added to each search head, most likely first:
 *  heads fed by a pipe left alone, then every head. The caller keeps the first that passes. */
function shellRewrites(cmd: string): string[] {
  const q = quotedMask(cmd)
  const heads: { head: string; end: number; seg: ReturnType<typeof segment> }[] = []
  for (const m of cmd.matchAll(SEARCH_HEAD)) {
    const headAt = (m.index ?? 0) + (m[1] ?? '').length
    if (q[headAt]) continue
    const seg = segment(cmd, q, headAt)
    const before = cmd.slice(seg.start, headAt).trim()
    if (before !== '' && !before.split(/\s+/).every(w => HEAD_PREFIX.test(w))) continue
    heads.push({ head: m[2]!, end: (m.index ?? 0) + m[0].length, seg: { ...seg, op: before.split(/\s+/).includes('xargs') ? '' : seg.op } })
  }
  if (!heads.length) return []
  const build = (skipPiped: boolean): string | undefined => {
    const edits: Edit[] = []
    for (const h of heads) {
      if (skipPiped && h.seg.op.endsWith('|') && !h.seg.op.endsWith('||')) continue
      const e = headEdits(cmd, h.head, h.end, h.seg.end)
      if (!e) return undefined
      edits.push(...e)
    }
    if (!edits.length) return undefined
    let out = cmd
    for (const e of edits.sort((a, b) => b.at - a.at)) out = out.slice(0, e.at) + e.text + out.slice(e.at)
    return out
  }
  return [build(true), build(false)].filter((c, i, a): c is string => c !== undefined && a.indexOf(c) === i)
}

/** The call with the self/ exclude added, or undefined when no safe rewrite exists. Only for a
 *  call selfRead denies as a wide search (never one that reads inside self/). */
export function selfExcludeRewrite(call: Call, cwd: string | null, home: string): Record<string, unknown> | undefined {
  try {
    const denied = selfRead(call, cwd, home)
    if (!denied || !denied.includes('searches a folder that holds')) return undefined
    const tool = String(call.tool)
    let patch: Record<string, unknown> | undefined
    if (tool === 'Grep' && str(call.glob) === undefined) patch = { glob: oneGlob('**/') }
    else if (tool === 'Bash' && typeof call.command === 'string') {
      for (const command of shellRewrites(call.command))
        if (selfRead({ ...call, command }, cwd, home) === undefined) return { command }
      return undefined
    }
    if (patch === undefined) return undefined
    return selfRead({ ...call, ...patch }, cwd, home) === undefined ? patch : undefined
  } catch {
    return undefined
  }
}

/** The deny tail naming the exact rewritten call, for a mode where it cannot be rewritten in place. */
export const selfRetry = (call: Call, patch: Record<string, unknown>): string =>
  typeof patch.command === 'string'
    ? ` Send exactly this instead: ${patch.command}`
    : ` Send the same ${String(call.tool)} call with glob '${oneGlob('**/')}'.`

/** The note on a search the gate added the exclude to. */
export const SELF_REWRITE_NOTE = (what: string) =>
  `rule-locks [self-private]: added the ${named()} exclude to this search (${what}); ${named()} ${dirs().length > 1 ? 'are' : 'is'} private.`
/** What the gate says it added, on a refusal of the rewritten call. */
export const selfAdded = (): string => `had added the ${named()} exclude`
