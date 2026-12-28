import type { EngineInterface } from 'claude-code'

// brain.config.json: the one file every PM Brain mod reads (docs/mods.md).
// One copy: core/mods/shared/brain-config.ts. Plugins cannot import each other, so
// core/scripts/sync_shared.py copies it into hooks/shared/ of every mod whose
// hooks/shared.list names it; `sync_shared.py --check` (a selftest step) fails
// on a copy that differs. Edit core/mods/shared/, never a mod's copy.
//
// Where it is looked for, first hit wins:
//   1. PM_BRAIN_CONFIG in the environment, a path to the file
//   2. BRAIN_CONFIG in the environment, a path to the file
//   3. brain.config.json in the session's folder or any folder above it
//   4. pm-brain.json, a pointer `{ "brainConfig": "<path>" }` that
//      `core/scripts/make_config.py --register` writes, for sessions started outside the brain.
//      Looked for in this order (pointerFiles): PM_BRAIN_HOME/.claude when set, else
//      CLAUDE_CONFIG_DIR, else ~/.claude; then ~/.claude, where make_config.py writes it
//      and where a pointer from before CLAUDE_CONFIG_DIR was read still sits.
// A variable that names a missing file is skipped. `brainRoot` in the file is
// absolute, or relative to the file's folder.
//
// No file found, or one that does not parse: the mod passes every call and
// shows one hint to run core/scripts/make_config.py.
//
// Scope: a mod that changes how a session behaves (the gate's session checks,
// the context mod's fan-out notes, reply-check) acts only when the session folder
// is inside brainRoot (`inScope`), unless the file sets "scope": "global". So the
// --register pointer alone never changes other projects. Checks keyed on a brain
// file's own path (the rules loader, the INDEX guard, draft receipts) act on those
// paths from any session.
//
// Home folder: USERPROFILE first on Windows, HOME first elsewhere, the same
// order Python's expanduser and make_config.py --register use.

type $ = Pick<EngineInterface, 'env' | 'fs' | 'session'>

export const CONFIG_NAME = 'brain.config.json'
export const POINTER = '.claude/pm-brain.json'
export const POINTER_NAME = 'pm-brain.json'

/** The parsed file. Known keys are typed; any other key reads as unknown. */
export type BrainConfig = {
  [key: string]: unknown
  brainRoot?: string
  owner?: { name?: string; chatHandle?: string }
  people?: string[]
  agentTypes?: string[]
  writeGates?: { ask?: string[]; deny?: string[] }
  ticketTool?: { connectorPrefix?: string; bulletMarker?: string; noDates?: boolean; noAssignees?: boolean }
  chat?: { connectorPrefix?: string; sendTools?: string[] }
  writing?: {
    emDashes?: string; bareLines?: boolean; bulletPeriods?: string; bulletCeiling?: number; floorPercent?: number
    emoji?: string; exclamation?: string; prdHeaders?: string; neverWords?: string[]
  }
  index?: { maxBytes?: number; maxLines?: number }
  fanOut?: { threshold?: number; block?: boolean }
  draftsDir?: string
  receiptsDir?: string
  /** "global": the session-wide gates act in every project, not only inside brainRoot. */
  scope?: string
  // Keys make_config.py writes from the person and company layers.
  // Typed loosely here: each mod reads its own with `section`, `strings`, `int`.
  layers?: unknown
  rulesRoots?: string[]
  rulesIndex?: string
  agentLines?: unknown
  replyExamples?: unknown
  titles?: { rulesFile?: string; examplesKept?: number; [key: string]: unknown }
  paths?: Record<string, unknown>
  repos?: Record<string, unknown>
  private?: unknown
  generatedFiles?: unknown
  locks?: unknown
  testAccounts?: unknown
  machines?: Record<string, unknown>
  deniedAgentTypes?: string[]
  /** Ticket team keys: a list, or `{ teamKeys, projectPrefix, maxDigits }` (shared/tickets.ts). */
  ticketPrefixes?: unknown
  templates?: Record<string, unknown>
  /** One row per check id: `checks.<id>.rule` is "<rules file> § <section>". */
  checks?: Record<string, { rule?: string; [key: string]: unknown }>
  fires?: unknown
}

/** The rule a check names, from `checks.<id>.rule`, or undefined when the config has none. */
export function checkRule(config: Record<string, unknown> | undefined, id: string): string | undefined {
  if (!config) return undefined
  const row = section(section(config, 'checks'), id)
  return typeof row.rule === 'string' && row.rule.trim() !== '' ? row.rule.trim() : undefined
}

export type Loaded = {
  /** The parsed file. `raw` is the same object. */
  config: BrainConfig
  raw: BrainConfig
  /** The config file, absolute, forward slashes. `path` is the same string. */
  file: string
  path: string
  /** The config file's folder. */
  dir: string
  /** The brain root, absolute, forward slashes, no trailing slash. */
  brainRoot: string
  /** The shell's folder, absolute, forward slashes, or null when unknown: for relative paths. A `cd` moves it. */
  cwd: string | null
  /** The session's own folder, for scope: where it started, or where `/cd` or a worktree move took it. */
  root: string | null
  /** The home folder, forward slashes ('' when unknown). */
  home: string
  /** True when the engine runs on Windows. */
  win: boolean
  /** True when the session-wide gates act here (see `inScope`). */
  inScope: boolean
}

export type LoadedOrHint = Loaded | { config: undefined; hint: string }

/** Backslashes to slashes, trailing slashes dropped. */
export const slash = (p: string): string => p.replace(/\\/g, '/').replace(/\/+$/, '')

/** On Windows (`win`), a Git Bash path `/c/x` as `C:/x`. */
const fromGitBash = (x: string, win: boolean): string =>
  win ? x.replace(/^\/([A-Za-z])(?=\/|$)/, (_m, d: string) => `${d.toUpperCase()}:`) : x

/** Forward slashes, `~` expanded, `.` and `..` folded; relative paths join `base`.
 *  On Windows (`win`), Git Bash `/c/x` reads as `C:/x`. A UNC path keeps its
 *  leading `//`. */
export function norm(p: string, base: string | null, home: string, win = false): string | null {
  let x = p.replace(/\\/g, '/')
  if (x === '~' || x.startsWith('~/')) x = home.replace(/\\/g, '/') + x.slice(1)
  x = fromGitBash(x, win)
  const b = base ? fromGitBash(base.replace(/\\/g, '/'), win) : null
  const abs = x.startsWith('/') || /^[A-Za-z]:(?:\/|$)/.test(x) ? x : b ? `${b}/${x}` : null
  if (!abs) return null
  const unc = /^\/\/[^/]/.test(abs)
  const parts: string[] = []
  for (const seg of abs.split('/')) {
    if (seg === '' || seg === '.') continue
    if (seg === '..') parts.pop()
    else parts.push(seg)
  }
  if (/^[A-Za-z]:$/.test(parts[0] ?? '')) return parts.join('/')
  return `${unc ? '//' : '/'}${parts.join('/')}`
}

/** Each folder from `dir` up to the root, as prefixes to append `/name` to
 *  (`C:` for the root of drive C, `` for `/`). */
export function ancestors(dir: string): string[] {
  const out: string[] = []
  let d = dir.replace(/\/+$/, '')
  while (true) {
    out.push(d)
    const i = d.lastIndexOf('/')
    if (i < 0) break
    d = d.slice(0, i)
  }
  return out
}

type Env$ = Pick<EngineInterface, 'env' | 'session'>

// The platform never changes in a process: read once.
let winCache: boolean | undefined

/** True when the engine runs on Windows: the session's platform, else OS=Windows_NT. */
export async function windowsOf($: Env$): Promise<boolean> {
  if (winCache !== undefined) return winCache
  try {
    const p = (await $.session.info())?.platform
    if (p !== undefined) return (winCache = p === 'windows')
  } catch {
    // no platform: ask the environment
  }
  try {
    return (winCache = (await $.env.get('OS')) === 'Windows_NT')
  } catch {
    return false
  }
}

/** The home folder: USERPROFILE first on Windows, HOME first elsewhere. */
export async function homeOf($: Env$, win?: boolean): Promise<string> {
  const w = win ?? (await windowsOf($))
  // $.env.get takes a literal name, so each variable is read by name.
  const profile = (await $.env.get('USERPROFILE')) || ''
  const posix = (await $.env.get('HOME')) || ''
  const v = w ? profile || posix : posix || profile
  return fromGitBash(v.replace(/\\/g, '/').replace(/\/+$/, ''), w)
}

/** True when the session folder is inside the brain root, or the config sets "scope": "global". */
export function inScope(l: { config: BrainConfig; brainRoot: string; cwd: string | null }): boolean {
  if (typeof l.config.scope === 'string' && l.config.scope.trim().toLowerCase() === 'global') return true
  if (!l.cwd) return false
  const c = l.cwd.toLowerCase().replace(/\/+$/, '')
  const r = l.brainRoot.toLowerCase().replace(/\/+$/, '')
  return c === r || c.startsWith(`${r}/`)
}

/** The brain root the config gives: absolute, or relative to the config's folder. */
export function brainRootOf(l: { config: BrainConfig; dir: string }, home = '', win = false): string {
  const r = l.config.brainRoot
  const root = norm(typeof r === 'string' && r.trim() !== '' ? r.trim() : '.', l.dir, home, win)
  return root ? root.replace(/\/+$/, '') || '/' : l.dir
}

async function exists($: $, p: string): Promise<boolean> {
  try {
    return await $.fs.exists(p)
  } catch {
    return false
  }
}

type Parsed = { ok: true; value: Record<string, unknown> } | { ok: false; why: string }

async function readJson($: $, p: string): Promise<Parsed> {
  try {
    const v = JSON.parse(String(await $.fs.read(p)).replace(/^\uFEFF/, '')) as unknown
    if (v === null || typeof v !== 'object' || Array.isArray(v)) return { ok: false, why: 'not a JSON object' }
    return { ok: true, value: v as Record<string, unknown> }
  } catch (err) {
    return { ok: false, why: (err instanceof Error ? err.message : String(err)).replace(/\s+/g, ' ').slice(0, 160) }
  }
}

/** The config file path to use, or undefined. */
async function locate($: $, cwd: string | null, home: string, win: boolean): Promise<string | undefined> {
  // $.env.get takes a literal name, so each variable is read by name.
  for (const v of [await $.env.get('PM_BRAIN_CONFIG'), await $.env.get('BRAIN_CONFIG')]) {
    if (!v || !v.trim()) continue
    const p = norm(v.trim(), cwd, home, win)
    if (p && (await exists($, p))) return p
  }
  if (cwd) {
    for (const d of ancestors(cwd)) {
      const p = `${d}/${CONFIG_NAME}`
      if (await exists($, p)) return p
    }
  }
  for (const ptr of await pointerFiles($, cwd, home, win)) {
    const pointer = await readJson($, ptr)
    const target = pointer.ok && typeof pointer.value.brainConfig === 'string' ? norm(pointer.value.brainConfig, home, home, win) : null
    if (target && (await exists($, target))) return target
  }
  return undefined
}

/** Where the make_config.py --register pointer is looked for, in order:
 *  PM_BRAIN_HOME/.claude when set, else CLAUDE_CONFIG_DIR, else ~/.claude; then ~/.claude,
 *  the place a pointer from before CLAUDE_CONFIG_DIR was read sits. No duplicates. */
export async function pointerFiles($: Pick<EngineInterface, 'env'>, cwd: string | null, home: string, win: boolean): Promise<string[]> {
  const out: string[] = []
  const add = (p: string | null) => {
    if (p && !out.some(o => o.toLowerCase() === p.toLowerCase())) out.push(p)
  }
  // $.env.get takes a literal name, so each variable is read by name.
  const given = ((await $.env.get('PM_BRAIN_HOME')) || '').trim()
  const cfg = ((await $.env.get('CLAUDE_CONFIG_DIR')) || '').trim()
  if (given) {
    const h = norm(given, cwd, home, win)
    add(h ? `${h.replace(/\/+$/, '')}/${POINTER}` : null)
  } else if (cfg) {
    const d = norm(cfg, cwd, home, win)
    add(d ? `${d.replace(/\/+$/, '')}/${POINTER_NAME}` : null)
  }
  if (home) add(`${home}/${POINTER}`)
  return out
}

/** $.session.root(), which a shell `cd` does not move, or null when the engine has none. */
async function sessionRoot($: $, home: string, win: boolean): Promise<string | null> {
  try {
    return norm((await $.session.root()) ?? '', null, home, win) || null
  } catch {
    return null
  }
}

/** The config, or a hint that says why there is none. Never throws. */
export async function loadOrHint($: $, mod: string): Promise<LoadedOrHint> {
  let file: string | undefined
  try {
    const win = await windowsOf($)
    const home = await homeOf($, win)
    const cwd = norm((await $.session.cwd()) ?? '', null, home, win)
    const root = (await sessionRoot($, home, win)) ?? cwd
    file = (await locate($, root, home, win)) ?? (root === cwd ? undefined : await locate($, cwd, home, win))
    if (!file) {
      return {
        config: undefined,
        hint: `${mod}: no ${CONFIG_NAME} found, so this mod is off. Run core/scripts/make_config.py in the brain root.`,
      }
    }
    const parsed = await readJson($, file)
    if (!parsed.ok) {
      return { config: undefined, hint: `${mod}: could not read ${file} (${parsed.why}), so this mod is off. Run core/scripts/make_config.py again.` }
    }
    const config = parsed.value as BrainConfig
    const dir = file.slice(0, file.lastIndexOf('/')) || '/'
    const brainRoot = brainRootOf({ config, dir }, home, win)
    return { config, raw: config, file, path: file, dir, brainRoot, cwd, root, home, win, inScope: inScope({ config, brainRoot, cwd: root }) }
  } catch (err) {
    const why = (err instanceof Error ? err.message : String(err)).replace(/\s+/g, ' ').slice(0, 160)
    return { config: undefined, hint: `${mod}: could not read ${file ?? CONFIG_NAME} (${why}), so this mod is off.` }
  }
}

/** The config, or undefined when no readable brain.config.json is found. Never throws. */
export async function loadConfig($: $): Promise<Loaded | undefined> {
  const l = await loadOrHint($, '')
  return l.config === undefined ? undefined : l
}

/** The brain the session's folder sits in when it has no config, or undefined. */
export async function brainWithoutConfig($: $): Promise<string | undefined> {
  try {
    const win = await windowsOf($)
    const home = await homeOf($, win)
    const cwd = (await sessionRoot($, home, win)) ?? norm((await $.session.cwd()) ?? '', null, home, win)
    if (!cwd) return undefined
    for (const d of ancestors(cwd)) if (await exists($, `${d}/company/COMPANY.md`)) return d
  } catch {
    // no hint
  }
  return undefined
}

export function hintText(mod: string, root: string): string {
  return `${mod}: no ${CONFIG_NAME} for the brain at ${root}, so it checks nothing. Run core/scripts/make_config.py in the brain root (py -3 on Windows, python3 elsewhere).`
}

/** At session start: one toast when the session runs inside a brain that has no config. */
export async function hintIfMissing($: $ & Pick<EngineInterface, 'ui'>, mod: string): Promise<void> {
  try {
    if (await loadConfig($)) return
    const root = await brainWithoutConfig($)
    if (root) $.ui.toast(hintText(mod, root), { timeoutMs: 8000 })
  } catch {
    // a hint is never worth an error
  }
}

let hinted = false
/** Shows the hint once per process. A toast that fails changes nothing. */
export function hintOnce($: Pick<EngineInterface, 'ui'>, hint: string): void {
  if (hinted) return
  hinted = true
  try {
    $.ui.toast(hint)
  } catch {
    // no toast, no harm
  }
}

/** For tests: forget the hint. The config is read fresh on every call. */
export function resetConfigCache(): void {
  hinted = false
  winCache = undefined
}

/** A clean list of strings from a config value. */
export function strings(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value.filter((v): v is string => typeof v === 'string').map(v => v.trim()).filter(v => v !== '')
}

/** The object at `key`, or an empty one. */
export function section(config: Record<string, unknown>, key: string): Record<string, unknown> {
  const v = config[key]
  return v !== null && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : {}
}

/** A path relative to the brain root, or undefined when it sits outside it. Case-blind. */
export function relToBrain(abs: string | null, root: string): string | undefined {
  if (!abs) return undefined
  const r = root.toLowerCase().replace(/\/+$/, '')
  return abs.toLowerCase().startsWith(`${r}/`) ? abs.slice(r.length + 1) : undefined
}

/** A positive integer at `obj[key]`, else `fallback`. */
export function int(obj: unknown, key: string, fallback: number): number {
  const v = obj && typeof obj === 'object' ? (obj as Record<string, unknown>)[key] : undefined
  return typeof v === 'number' && Number.isFinite(v) && v > 0 ? Math.floor(v) : fallback
}

// --- Tool names ---------------------------------------------------------------
// Shared by every mod that sorts tool calls, so they all agree on what a send
// and what a read is.

/** True when `tool` is a send tool from `chat.sendTools`: an exact name, a
 *  `prefix*`, `connectorPrefix` plus a bare name, or a bare name after any
 *  connector prefix (`mcp__<server>__<name>`). */
export function isSendTool(tool: string, sendTools: readonly string[], connectorPrefix = ''): boolean {
  return sendTools.some(p => {
    if (p.endsWith('*')) return p.length > 1 && tool.startsWith(p.slice(0, -1))
    if (tool === p) return true
    if (connectorPrefix !== '' && tool === `${connectorPrefix}${p}`) return true
    return !p.startsWith('mcp__') && tool.startsWith('mcp__') && tool.endsWith(`__${p}`)
  })
}

/** `isSendTool` on the config's `chat.sendTools` and `chat.connectorPrefix`. */
export function isConfigSendTool(tool: string, config: Record<string, unknown>): boolean {
  const chat = section(config, 'chat')
  const prefix = typeof chat.connectorPrefix === 'string' && !chat.connectorPrefix.includes('<') ? chat.connectorPrefix.trim() : ''
  return isSendTool(tool, strings(chat.sendTools).filter(s => !s.includes('<')), prefix)
}

/** The tool name after its connector prefix (mcp__server__name -> name). */
export function toolSuffix(tool: string, prefix?: string): string {
  if (prefix && tool.toLowerCase().startsWith(prefix.toLowerCase())) return tool.slice(prefix.length)
  const m = /^mcp__.+?__(.+)$/.exec(tool)
  return m ? m[1]! : tool
}

/** The lower-case words of a tool name: split on `_`, `-`, `.` and camelCase. */
export function toolWords(name: string): string[] {
  return name
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .replace(/([A-Z]+)([A-Z][a-z])/g, '$1 $2')
    .split(/[^A-Za-z0-9]+/)
    .filter(w => w !== '')
    .map(w => w.toLowerCase())
}

export const READ_WORDS: ReadonlySet<string> = new Set([
  'get', 'list', 'search', 'read', 'fetch', 'query', 'find', 'view', 'show', 'describe', 'whoami',
  'extract', 'lookup', 'browse', 'count', 'download', 'export', 'preview', 'inspect', 'info', 'wait', 'suggest',
])
export const WRITE_WORDS: ReadonlySet<string> = new Set([
  'send', 'post', 'create', 'save', 'update', 'delete', 'remove', 'add', 'edit', 'set', 'write', 'schedule',
  'upload', 'move', 'merge', 'share', 'unshare', 'mark', 'unmark', 'apply', 'label', 'unlabel', 'trash', 'untrash',
  'reply', 'forward', 'complete', 'cancel', 'restore', 'retire', 'resolve', 'submit', 'duplicate', 'convert', 'link',
  'spawn', 'stop', 'transition', 'assign', 'comment', 'react', 'invite', 'archive', 'close', 'new', 'put', 'patch',
  'publish', 'approve', 'rename', 'copy', 'insert', 'append', 'clear', 'start', 'run', 'respond', 'prepare', 'give',
  'sign', 'modify', 'register', 'import', 'generate', 'open', 'file',
])

/** The first read or write verb among the tool name's words, or undefined. */
export function toolVerb(tool: string, prefix?: string): string | undefined {
  return toolWords(toolSuffix(tool, prefix)).find(w => READ_WORDS.has(w) || WRITE_WORDS.has(w))
}

/** True when the tool reads: its first verb word, anywhere in the name
 *  (`chat_read_channel`, `docs-search`, `getTicketIssue`), is a read verb.
 *  A name with no known verb is not a read. */
export function isReadTool(tool: string, prefix?: string): boolean {
  const v = toolVerb(tool, prefix)
  return v !== undefined && READ_WORDS.has(v)
}
