// Pure checks for build-gate. Rules: build only on the owner's go word, and
// core/skills/prototype/SKILL § Steps.
import { brainName, owner, prototypeFolders, prototypeSource, ruleNote } from '../data'
import { norm as foldPath } from '../shared/brain-config'
import { cdStays, forkPlace, movePlace, parse, PerGroup, placeAt, resolve, unwrap } from '../shared/shell'

export type Go = 'go' | 'stop'

// Go words from the rule: build (rebuild, build it, yes build), go (go ahead,
// go for it, a bare "go"), do it, start it; demos get built when the owner asks
// (make or create a demo or prototype).
const GO = [
  // Not a hyphenated name: "build-gate", "build-only-on-their-word", "build-check".
  /\b(re)?build(ing)?\b(?!-)/g,
  /\bgo\s+(ahead|for\s+it)\b/g,
  /^\s*go\b/g,
  /\bgo\s*[.!]*\s*$/g,
  /\bdo\s+it\b/g,
  /\bstart\s+it\b/g,
  /\b(make|create)\s+(me\s+)?(a|the)?\s*(demo|prototype)\b/g,
]

// Stop phrases: good enough, enough, stop building, no more rounds, don't
// build, until I say so, forget the new version, later, hold off.
const STOP = [
  /\bgood\s+enough\b/g,
  /\b(that'?s|thats|is)\s+enough\b/g,
  /^\s*enough\b/g,
  /\bstop\s+(the\s+)?(build|building|builds|there|here|now)\b/g,
  /^\s*stop\b/g,
  /\bno\s+more\s+(builds?|rounds?|versions?)\b/g,
  /\b(don'?t|dont|do\s+not|no\s+need\s+to|never)\s+(need\s+to\s+)?(re)?build\b/g,
  /\buntil\s+i\s+say\b/g,
  /\bforget\s+(creating|building|making|the\s+new\s+version|a\s+new\s+version)\b/g,
  /\blater(?!al)/g, // keeps typos like "laterr", skips "lateral"
  /\bhold\s+off\b/g,
]

// A go word read as a noun ("the build", "this build") or under a negation is
// not a go.
const NOT_GO_BEFORE = /(\b(the|this|that|last|previous|each|every)\s+|\b(don'?t|dont|do\s+not|not|never|no\s+need\s+to|without)\s+(need\s+to\s+)?)$/

function lastEnd(text: string, patterns: RegExp[], skip?: (start: number) => boolean): number {
  let end = -1
  for (const p of patterns) {
    p.lastIndex = 0
    for (const m of text.matchAll(p)) {
      if (skip?.(m.index!)) continue
      end = Math.max(end, m.index! + m[0].length)
    }
  }
  return end
}

// What one prompt of the owner's says: 'go', 'stop', or undefined for neither. When
// both appear, the later one wins; a tie goes to stop.
export function readPrompt(prompt: string): Go | undefined {
  const t = prompt.toLowerCase().replace(/[‘’]/g, "'")
  const stop = lastEnd(t, STOP)
  const go = lastEnd(t, GO, start => NOT_GO_BEFORE.test(t.slice(Math.max(0, start - 30), start)))
  if (go < 0 && stop < 0) return undefined
  return go > stop ? 'go' : 'stop'
}

// Prototype and demo folders: the ones company/prototype.md lists (config
// repos.prototypeFolders). Matched on a lower-cased path with forward slashes.
/** The gated folders (config repos.prototypeFolders). */
export const gated = (): string[] => prototypeFolders()

/** The brain's own folder, as a path fragment: never gated. */
const brainPart = () => `/${brainName().toLowerCase()}/`

export function norm(p: string, cwd: string | null, home: string): string {
  let s = p.replace(/\\/g, '/')
  if (s.startsWith('~/')) s = home + s.slice(1)
  else if (s.startsWith('$HOME/')) s = home + s.slice(5)
  else if (!/^([a-z]:)?\//i.test(s) && cwd) s = `${cwd}/${s}`
  s = s.replace(/\/+/g, '/')
  return (foldPath(s, null, '') ?? s).toLowerCase()
}

// The folders a command works in, resolved: each cd or pushd target (followed one after another,
// inside the subshell it sits in) and each --prefix, -C, --dir or --cwd value.
function workFolders(command: string, cwd: string | null, home: string): string[] {
  const out: string[] = []
  const places = new PerGroup(placeAt(cwd), forkPlace)
  for (const s of parse(command)) {
    const at = places.of(s)
    const w = unwrap(s.words)
    const go = (t: string | undefined) => {
      const d = t && !/[$*?`]/.test(t) ? resolve(t, at.dir, home) : null
      if (d) out.push(d.toLowerCase())
      return d
    }
    if (w[0] === 'cd' || w[0] === 'pushd' || w[0] === 'popd') {
      const d = w[0] === 'popd' ? null : go(w.slice(1).find(a => !a.startsWith('-')) ?? '~')
      if (cdStays(s)) movePlace(at, w[0], d)
      continue
    }
    w.forEach((a, i) => {
      const m = /^(?:--prefix|-C|--dir|--cwd)(?:=(.+))?$/.exec(a)
      if (m) go(m[1] ?? w[i + 1])
    })
  }
  return out
}

export function gatedPath(p: string): boolean {
  const s = p.endsWith('/') ? p : `${p}/`
  if (s.includes(brainPart())) return false
  return gated().some(g => s.includes(g))
}

// proto.sh serve and publish are builds wherever they run. npm, pnpm, yarn
// build, dev, serve, preview and start, and vite, are builds only when the
// command or the working folder is a gated path.
const PROTO = /\bproto\.sh['"]?\s+(serve|publish)\b/
// Options may come first: `npm --prefix <dir> run build`, `pnpm -C <dir> dev`.
const BUILD = /\b(npm|pnpm|yarn)\b(\s+(-[^\s;&|]+(\s+(?!run\b|build\b|dev\b|serve\b|preview\b|start\b)[^\s;&|-][^\s;&|]*)?))*\s+(run\s+)?(build(:[\w-]+)?|dev|serve|preview|start)(?![\w-])|(^|[;&|(]\s*|\bnpx\s+)vite\b/

// A command's text, lower-cased with forward slashes, ~ and $HOME expanded,
// and a / closing every word: `--prefix the push-locked checkout` must match '/repos/acme-app/'.
function commandText(command: string, home: string, cwd: string | null): string {
  const h = home.toLowerCase()
  const text = command.replace(/\\/g, '/').toLowerCase().replace(/(^|[^\w/.-])~\//g, `$1${h}/`).replace(/\$home\//g, `${h}/`).replace(/\/+/g, '/')
  return `${[text, ...workFolders(command, cwd, home)].join(' ')} `.replace(/(?<!\/)(?=["'\s;&|)])/g, '/')
}

// The simple commands a shell line runs, heredoc bodies left out, so `proto.sh publish` quoted in a
// heredoc, an echo or a grep is not a build. Leading NAME=value words, timeout or nohup, and a
// bash, sh or exec in front are dropped. Same helper as proto-live-check's commandStarts.
export function commandStarts(command: string): string[] {
  const out: string[] = []
  let heredoc: string | undefined
  for (const line of command.split(/\r?\n/)) {
    if (heredoc !== undefined) {
      if (line.replace(/^\t+/, '').trim() === heredoc) heredoc = undefined
      continue
    }
    for (let seg of line.split(/&&|\|\||[;|&]/)) {
      seg = seg.trim().replace(/^(\(|\{)\s*/, '')
      while (/^[A-Za-z_][A-Za-z0-9_]*=\S*\s+/.test(seg)) seg = seg.replace(/^\S+\s+/, '')
      seg = seg.replace(/^(?:(?:timeout\s+\S+|nohup|time)\s+)+/, '')
      seg = seg.replace(/^(?:(?:\S*\/)?(?:bash|sh|zsh|exec)(?:\.exe)?\s+(?:-\w+\s+)*)/, '')
      if (seg) out.push(seg)
    }
    const h = /<<-?\s*(['"]?)([A-Za-z_][\w-]*)\1/.exec(line)
    if (h) heredoc = h[2]
  }
  return out
}
const PROTO_START = /^['"]?(?:\S*[\\/])?proto\.sh['"]?\s+(serve|publish)\b/

export function gatedCommand(command: string, cwd: string | null, home: string): boolean {
  if (PROTO.test(command) && commandStarts(command).some(s => PROTO_START.test(s))) return true
  if (!BUILD.test(command)) return false
  const text = commandText(command, home, cwd)
  if (gated().some(g => text.includes(g))) return true
  return cwd !== null && gatedPath(norm(cwd, null, home))
}

// A commit in a prototype or demo folder (rule build-only-on-their-word: "On
// enough, leave build agents' partial edits uncommitted in their worktree;
// never commit them"). Gated like a build: the command names a gated path
// (git -C <path> commit, cd <path> && git commit) or the working folder is one.
const COMMIT = /\bgit\b(?:\s+-[Cc]\s+(?:"[^"]*"|'[^']*'|\S+))*\s+commit\b/

export function gatedCommit(command: string, cwd: string | null, home: string): boolean {
  if (!COMMIT.test(command)) return false
  const text = commandText(command, home, cwd)
  if (gated().some(g => text.includes(g)) && !text.includes(brainPart())) return true
  return cwd !== null && gatedPath(norm(cwd, null, home))
}

export const askCommitStopped = (): string =>
  `build-gate: ${owner()} said this build is good enough. Leave the build agents' partial edits uncommitted in their worktree; commit only on their word.${ruleNote('build-go')}`

export const askStopped = (): string =>
  `build-gate: ${owner()} said this build is good enough. No new build round until they say build again; save the idea to the brain and ask them.${ruleNote('build-go')}`
// Fails closed (core/mods/README.md: guards deny when they fail): an ask would let auto-approve pass
// every build through a broken check.
export const denyFailed = (): string => `build-gate: the build check could not run, so this call is denied (fail closed). Build only after ${owner()} says build.`

// Design-system warn. Rules: core/skills/prototype/SKILL § QA checklist and the design
// rulings file (no hardcoded colours: theme tokens only; a cut grid column is
// hide: true, never suppressColumnsToolPanel). Warn only, never a deny or ask.
// It looks only at prototype source (config repos.prototypeSource); reference
// copies and other code in the prototype folders are left out.
const protoSrc = (): string[] => prototypeSource()

// Source files a colour can be written into. .md and the rest are skipped.
const SOURCE_EXT = /\.(tsx?|jsx?|mjs|cjs|css|scss|sass|less|html?|vue|svelte)$/

// Files that define the colours (tokens.css, theme.ts,
// tableTheme.ts, themes.ts, colors.ts, chartColors.ts, palette.ts, a
// theme/ or tokens/ folder), built output and generated assets.
const DEFINITION_DIR = /\/(themes?|tokens|design-tokens|dist|build|node_modules|generated)\//
const DEFINITION_NAME =
  /(^|[-_.])themes?([-_.]|$)|theme\.[a-z]+$|^(colou?rs?|palette|tokens?|design-?tokens|variables|vars|chart-?colou?rs)\.[a-z]+$/

export function designCheckedPath(p: string): boolean {
  if (p.includes(brainPart()) || !protoSrc().some(g => p.includes(g))) return false
  const name = p.slice(p.lastIndexOf('/') + 1)
  if (!SOURCE_EXT.test(name)) return false
  return !DEFINITION_DIR.test(p) && !DEFINITION_NAME.test(name)
}

// Hex colours (#fff, #1a2b3c, with or without alpha) and rgb(), rgba(),
// hsl(), hsla() with a number in them. rgba(var(--x), 0.5) is a token use and
// passes. An HTML entity (&#123;) or a hash inside a word is not a colour.
const COLOUR = /(?<![\w&#])#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})(?![\w-])|\b(?:rgba?|hsla?)\(\s*-?[\d.]+[^)]*\)/gi
const PANEL = /\bsuppressColumnsToolPanel\b/g

function count(text: string, rx: RegExp): Map<string, number> {
  const m = new Map<string, number>()
  for (const hit of text.matchAll(rx)) {
    const k = hit[0].toLowerCase().replace(/\s+/g, ' ')
    m.set(k, (m.get(k) ?? 0) + 1)
  }
  return m
}

// What `after` adds over `before`, by count: an edit that keeps a colour
// already there adds nothing.
function added(before: string, after: string, rx: RegExp): string[] {
  const had = count(before, rx)
  const out: string[] = []
  for (const [k, n] of count(after, rx)) if (n > (had.get(k) ?? 0)) out.push(k)
  return out
}

export type Change = { before: string; after: string }

// The text a Write, Edit or MultiEdit call puts in, beside what it replaces.
// For a Write, `current` is the file as it is now ('' for a new file).
export function changes(call: Record<string, unknown>, current = ''): Change[] {
  const s = (v: unknown) => (typeof v === 'string' ? v : '')
  if (call.tool === 'Write') return [{ before: current, after: s(call.content) }]
  if (call.tool === 'Edit') return [{ before: s(call.old_string), after: s(call.new_string) }]
  if (call.tool === 'MultiEdit' && Array.isArray(call.edits))
    return call.edits.map(x => {
      const r = (x ?? {}) as Record<string, unknown>
      return { before: s(r.old_string), after: s(r.new_string) }
    })
  return []
}

export function designWarning(path: string, list: Change[]): string | undefined {
  const colours = new Set<string>()
  let panel = false
  for (const c of list) {
    for (const k of added(c.before, c.after, COLOUR)) colours.add(k)
    if (added(c.before, c.after, PANEL).length) panel = true
  }
  const notes: string[] = []
  if (colours.size) {
    const shown = [...colours].slice(0, 5)
    const more = colours.size > shown.length ? ` and ${colours.size - shown.length} more` : ''
    notes.push(
      `hardcoded colour ${shown.join(', ')}${more}. Use a design system token (var(--...) or the theme object) instead${ruleNote('design-system')}`,
    )
  }
  if (panel)
    notes.push(
      `suppressColumnsToolPanel takes a column out of the Columns panel. To cut a column, set hide: true and leave it selectable${ruleNote('design-system')}`,
    )
  if (!notes.length) return undefined
  const name = path.slice(path.lastIndexOf('/') + 1)
  return `build-gate design check, warn only, ${name}: ${notes.join('; ')}. If ${owner()} asked for a page that looks like a competitor's, or the column data is garbage, say so in the report and keep it.`
}
