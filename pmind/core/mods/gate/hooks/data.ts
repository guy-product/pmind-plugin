// The gate's data: every path, repo, test account, name and rule the checks read, built from
// brain.config.json (core/scripts/make_config.py) and nowhere else. No owner or company value lives in
// this mod's code: a value with no config key is listed in the engine's report for the config
// owner to add, never written here.
//
// Each hook entry calls prime($) once (hooks/register.ts); prime reads the config through
// shared/brain-config.ts and sets the data every module reads through the functions below. No
// config found: prime returns undefined and the gate passes every call, with one hint.
//
// Config keys read: owner.name, brainRoot, repos.{shared,history,readOnly,pushLocked,codeStaging,
// prototypeFolders,prototypeSource}, private.{brain,personalData,personalDataWords},
// generatedFiles, testAccounts, locks, machines, agentTypes, deniedAgentTypes, index, checks,
// writeGates, ticketTool, chat, receiptsDir, draftsDir, templates.prd, and `gate` (the gate's own values: see GateKeys).

import { loadOrHint, section, strings, type BrainConfig } from './shared/brain-config'
import { escapeRx as esc } from './shared/checks'
import { acts } from './shared/scope'

type $ = Parameters<typeof loadOrHint>[0]

/** The gate's own config section, `gate`. Every key is optional: a missing one turns its check off. */
export type GateKeys = {
  /** false turns git-discard off (the Hard blocks gate, core/installer/gates.json); unset is on. */
  gitDiscard?: boolean
  /** Brain-relative files that ask before a change (strategy-edit, strategy-bash). */
  strategyFiles?: string[]
  /** The mods marketplace: its file (brain-relative) and its name (mod-remove, marketplace-drop). */
  mods?: { marketplace?: string; marketplaceFile?: string; dir?: string }
  /** owner/repo names of the engineering repos gh writes are denied on (eng-gh). */
  engRepos?: string[]
  /** Words that mark a production cluster (prod-cluster). */
  prodWords?: string[]
  /** The code staging runner's script, whose commands are exempt (its root comes from PM_BRAIN_STAGING_ROOT). */
  staging?: { exempt?: string }
  /** The repo that keeps the git copy of the memory index (memory-index). */
  memoryMirror?: string
  /** Brain-relative folders that hold skill playbooks (playbook-shape). */
  skillDirs?: string[]
  /** MCP servers (name fragments) whose writes stay manual in the decider; reads pass. */
  manualServers?: string[]
  /** Team names a meeting summary must not group its points under (meeting-summary). */
  teams?: string[]
  /** Shared data files (data-handoff). sourceBreaks (make_config: company/data.md § Data source
   *  breaks): a CSV whose path holds `files` (case-blind) must not have rows both before and on or
   *  after `date` (YYYY-MM-DD); `note` says what changed. Unset: that check is off. */
  data?: { sourceBreaks?: { date: string; files: string; note?: string }[] }
  /** A quote per check id, shown with its deny or warn. */
  quotes?: Record<string, string>
  /** Send tools beyond the chat's (chat.sendTools): exact names or `prefix*` (the send door). */
  sendTools?: string[]
  /** Docs tool connector prefixes (make_config: COMPANY.md § Work tools, the Docs and specs row): a
   *  page create or update under one is a publish at the send door (receipt, then the write yes). */
  docsPrefixes?: string[]
  /** The PRD check beyond the template's headings (config templates.prd): optional and banned
   *  section names, the optional ones with a fixed place after the template's, a section that
   *  must follow another, aliases, the milestone name pattern and banned names, the platform
   *  names a research milestone lists, and per-ticket wording rows. */
  prd?: {
    optional?: string[]
    banned?: string[]
    ordered?: string[]
    rightAfter?: Record<string, string>
    alias?: Record<string, string>
    milestoneName?: string
    milestoneBanned?: string[]
    platforms?: string[]
    /** A regex the last USER STORY step must match; unset turns that check off. */
    storyEnd?: string
    wording?: { target?: string; pattern?: string; flags?: string; strip?: string; skip?: string; message?: string }[]
  }
}

export type Generated = {
  id: string
  /** The repo folder name the file is in. */
  tree: string
  /** Its path inside that tree. */
  file: string
  /** What writes it. */
  by: string
  /** deny: a hand edit is refused; warn: it runs with a note (the gate warns). */
  action: 'deny' | 'warn'
}

export type TestAccount = { name: string; id: string; match: RegExp }

export type Data = {
  config: BrainConfig
  owner: string
  brainRoot: string
  brainName: string
  shared: string[]
  history: string[]
  readOnly: string[]
  pushLocked: string[]
  staging: string[]
  prototypeFolders: string[]
  prototypeSource: string[]
  privateDirs: string[]
  personalData: string[]
  personalWords: string[]
  generated: Generated[]
  testAccounts: TestAccount[]
  gate: GateKeys
}

const base = (p: string) => p.replace(/\\/g, '/').replace(/\/+$/, '').split('/').pop() ?? ''

/** A test account's name and id as one pattern: the name with flexible spacing (a CamelCase word
 *  splits too), the full id, or its first 8 characters as a word. */
export function accountMatch(name: string, id: string): RegExp {
  const words = name
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .split(/\s+/)
    .filter(Boolean)
    .map(esc)
  // \b only beside a word character: "Acme Inc." ends before a comma or the line end.
  const edge = (c: string | undefined) => (c && /\w/.test(c) ? '\\b' : '')
  const bare = name.trim()
  const parts = words.length ? [`${edge(bare[0])}${words.join('\\s*')}${edge(bare.at(-1))}`] : []
  if (id) parts.push(`\\b${esc(id)}\\b`, `\\b${esc(id.slice(0, 8))}`)
  return new RegExp(parts.join('|'), 'i')
}

const NO_DATA = (): Data => ({
  config: {},
  owner: 'the owner',
  brainRoot: '',
  brainName: '',
  shared: [],
  history: [],
  readOnly: [],
  pushLocked: [],
  staging: [],
  prototypeFolders: [],
  prototypeSource: [],
  privateDirs: [],
  personalData: [],
  personalWords: [],
  generated: [],
  testAccounts: [],
  gate: {},
})

/** The data a config gives. `brainRoot`: absolute, forward slashes. */
export function dataOf(config: BrainConfig, brainRoot: string): Data {
  const repos = section(config, 'repos')
  const priv = section(config, 'private')
  const owner = typeof config.owner?.name === 'string' && config.owner.name.trim() && !config.owner.name.includes('<') ? config.owner.name.trim() : 'the owner'
  const generated: Generated[] = (Array.isArray(config.generatedFiles) ? config.generatedFiles : []).flatMap(g => {
    const r = (g ?? {}) as Record<string, unknown>
    const s = (k: string) => (typeof r[k] === 'string' ? (r[k] as string).trim() : '')
    if (!s('id') || !s('file')) return []
    return [{ id: s('id'), tree: s('repo'), file: s('file').replace(/^\/+/, ''), by: s('by'), action: s('action') === 'warn' ? 'warn' : 'deny' }]
  })
  const testAccounts: TestAccount[] = (Array.isArray(config.testAccounts) ? config.testAccounts : []).flatMap(t => {
    const r = (t ?? {}) as Record<string, unknown>
    const name = typeof r.name === 'string' ? r.name.trim() : ''
    const id = typeof r.id === 'string' ? r.id.trim() : ''
    return name || id ? [{ name, id, match: accountMatch(name, id) }] : []
  })
  return {
    config,
    owner,
    brainRoot: brainRoot.replace(/\\/g, '/').replace(/\/+$/, ''),
    brainName: base(brainRoot),
    shared: strings(repos.shared),
    history: strings(repos.history),
    readOnly: strings(repos.readOnly),
    pushLocked: strings(repos.pushLocked),
    staging: strings(repos.codeStaging),
    prototypeFolders: strings(repos.prototypeFolders).map(p => p.toLowerCase()),
    prototypeSource: strings(repos.prototypeSource).map(p => p.toLowerCase()),
    privateDirs: strings(priv.brain).map(p => p.replace(/^\/+|\/+$/g, '')).filter(Boolean),
    personalData: strings(priv.personalData),
    personalWords: strings(priv.personalDataWords).map(w => w.toLowerCase()),
    generated,
    testAccounts,
    gate: section(config, 'gate') as GateKeys,
  }
}

let D: Data = NO_DATA()
let fixed: BrainConfig | undefined

/** For tests: use this config instead of looking for brain.config.json. Undefined goes back. */
export function useConfig(config: BrainConfig | undefined): void {
  fixed = config
  D = config ? dataOf(config, typeof config.brainRoot === 'string' ? config.brainRoot : '') : NO_DATA()
}

/** Reads the config and sets the data. Undefined when there is none: the gate is off. `acts` false:
 *  the session is outside the brain (shared/scope.ts), and every hook passes. */
export async function prime($: $, mod = 'gate'): Promise<{ data: Data; acts: boolean } | { data: undefined; hint: string }> {
  if (fixed) return { data: D, acts: true }
  const l = await loadOrHint($, mod)
  if (l.config === undefined) return { data: undefined, hint: l.hint }
  D = dataOf(l.config, l.brainRoot)
  return { data: D, acts: acts(l) }
}

/** The data the last prime set. */
export const data = (): Data => D
export const config = (): BrainConfig => D.config
export const gateKeys = (): GateKeys => D.gate

/** The owner's name from config owner.name ("the owner" when unset). */
export const owner = (): string => D.owner
/** The owner's name with 's. */
export const owners = (): string => (D.owner === 'the owner' ? "the owner's" : `${D.owner}'s`)

/** `checks.<id>.rule`, or undefined. */
export function ruleOf(id: string): string | undefined {
  const row = section(section(D.config, 'checks'), id)
  return typeof row.rule === 'string' && row.rule.trim() ? row.rule.trim() : undefined
}
/** " (rule <rule>)" for a check whose rule the config names, else ''. */
export const ruleNote = (id: string): string => {
  const r = ruleOf(id)
  return r ? ` (rule ${r})` : ''
}
/** The quote config gives a check (`gate.quotes.<id>`), as ' <quote>', else ''. */
export const quoteNote = (id: string): string => {
  const q = D.gate.quotes?.[id]
  return typeof q === 'string' && q.trim() ? ` ${q.trim()}` : ''
}

// ---------------------------------------------------------------------------------------------
// Paths. A config path may start with ~ (the home folder). A drive path D:/x is also matched as
// Git Bash spells it, /d/x.

/** Every spelling of the config paths on this machine. */
export function expandAll(paths: readonly string[], home: string): string[] {
  const out: string[] = []
  for (const raw of paths) {
    let p = raw.replace(/\\/g, '/').replace(/\/+$/, '')
    if (p === '~' || p.startsWith('~/')) {
      if (!home) continue
      p = home.replace(/\/+$/, '') + p.slice(1)
    }
    out.push(p)
    const m = /^([A-Za-z]):(\/.*)?$/.exec(p)
    if (m) out.push(`/${m[1]!.toLowerCase()}${m[2] ?? ''}`)
  }
  return [...new Set(out)]
}

const named = (list: string[], name: string) => list.filter(p => base(p).toLowerCase() === name.toLowerCase())

/** The folder names of a path list, longest first, as one pattern that ends at a name boundary. */
function namesText(list: string[]): RegExp {
  const names = [...new Set(list.map(base).filter(Boolean))].sort((a, b) => b.length - a.length)
  return names.length ? new RegExp(`(${names.map(esc).join('|')})(?![\\w.-])`, 'i') : /(?!)/
}

/** The brain's folder name (the last part of brainRoot). */
export const brainName = (): string => D.brainName

/** The brain clones on every machine: the shared and history repos with the brain's name, and
 *  the brain root itself. */
export const brainRoots = (home: string): string[] =>
  [...new Set([...expandAll(named([...D.shared, ...D.history], D.brainName), home), ...(D.brainRoot ? expandAll([D.brainRoot], home) : [])])]

/** Trees whose history the owner keeps (repos.history). */
export const historyRoots = (home: string): string[] => expandAll(D.history, home)
export const historyText = (): RegExp => namesText(D.history)

/** Working trees parallel agents share (repos.shared). */
export const sharedRoots = (home: string): string[] => expandAll(D.shared, home)
export const sharedText = (): RegExp => namesText(D.shared)

/** The private folder names in the brain (private.brain, e.g. "self"). */
export const privateDirs = (): string[] => D.privateDirs
/** The brain's private folders, every clone. */
export const selfRoots = (home: string): string[] => brainRoots(home).flatMap(r => D.privateDirs.map(d => `${r}/${d}`))

/** The strategy files (gate.strategyFiles) in every brain clone. */
export const strategyFiles = (home: string): string[] =>
  brainRoots(home).flatMap(b => strings(D.gate.strategyFiles).map(f => `${b}/${f.replace(/^\/+/, '')}`))

/** The read-only code repos (repos.readOnly): edits, runs, pushes and local reads denied. */
export const engReadOnly = (home: string): string[] => expandAll(D.readOnly, home)
/** Code checkouts open for writes where git push and gh writes stay denied (repos.pushLocked). */
export const pushLocked = (home = ''): string[] => expandAll(D.pushLocked, home)

/** Code staging folders (repos.codeStaging), plus the staging runner's root when its env var is set. */
export const stagingRoots = (home: string, stagingRoot?: string): string[] => [
  ...expandAll(D.staging, home),
  ...(stagingRoot ? [stagingRoot.replace(/\\/g, '/')] : []),
]
export const stagingText = (): RegExp => namesText(D.staging)

/** Prototype folders (repos.prototypeFolders), lower-case path fragments. */
export const prototypeFolders = (): string[] => D.prototypeFolders
/** Prototype source only (repos.prototypeSource), for the design-system warn. */
export const prototypeSource = (): string[] => D.prototypeSource

// ---------------------------------------------------------------------------------------------
// Personal data (private.personalData, private.personalDataWords): never deleted or trashed.

/** A path that is personal data: one of the words anywhere, or under one of the configured paths. */
export function personalDataPath(home = ''): RegExp {
  const parts = D.personalWords.map(w => `${esc(w)}(\\/|$)`)
  for (const p of expandAll(D.personalData, home)) {
    if (/^(?:[A-Za-z]:)?\/./.test(p)) parts.push(`^${esc(p.toLowerCase())}(\\/|$)`)
  }
  return parts.length ? new RegExp(parts.join('|'), 'i') : /(?!)/
}

/** The personal folders themselves, lower case, so a recursive delete of a folder holding one counts. */
export const personalDataRoots = (winHome: string): string[] => expandAll(D.personalData, winHome).filter(p => !/^\/[a-z](\/|$)/.test(p)).map(r => r.toLowerCase())

// ---------------------------------------------------------------------------------------------
// Generated files (generatedFiles): written by a script, never by hand.

export const generated = (id: string): Generated | undefined => D.generated.find(g => g.id === id)

/** A path, in any clone or worktree, that is this generated file (by its tail). */
export const isGenerated = (id: string, path: string): boolean => {
  const g = generated(id)
  if (!g) return false
  return new RegExp(`(^|/)${esc(g.file)}$`, 'i').test(path.replace(/\\/g, '/'))
}

// ---------------------------------------------------------------------------------------------
// Test accounts (testAccounts): a shared data file holding one is denied (data-handoff).

export const testAccountRows = (): readonly TestAccount[] => D.testAccounts

// ---------------------------------------------------------------------------------------------
// Machines (config machines): what one machine denies.

export type Machine = { key: string; deniedAgentTypes: string[]; deniedCommands: string[]; deniedSkills: string[]; instead: string; quote: string }

const OS_ALIAS: Record<string, string> = { win32: 'windows', windows: 'windows', darwin: 'mac', mac: 'mac', macos: 'mac', linux: 'linux' }

/** The config row for a platform name (session.info().platform, or process.platform spelling). */
export function machineFor(platform: string | undefined): Machine | undefined {
  const want = OS_ALIAS[(platform ?? '').toLowerCase()]
  if (!want) return undefined
  const all = section(D.config, 'machines')
  for (const [key, v] of Object.entries(all)) {
    const r = (v ?? {}) as Record<string, unknown>
    const os = OS_ALIAS[String(r.platform ?? '').toLowerCase()] ?? OS_ALIAS[key.toLowerCase()]
    if (os !== want) continue
    return {
      key,
      deniedAgentTypes: strings(r.deniedAgentTypes),
      deniedCommands: strings(r.deniedCommands),
      deniedSkills: strings(r.deniedSkills),
      instead: typeof r.instead === 'string' ? r.instead.trim() : '',
      quote: typeof r.quote === 'string' ? r.quote.trim() : '',
    }
  }
  return undefined
}

/** The machine this session runs on: session.info().platform, else OS=Windows_NT. */
export async function machineOf($: Pick<Parameters<typeof loadOrHint>[0], 'session' | 'env'>): Promise<Machine | undefined> {
  let platform: string | undefined
  try {
    platform = (await $.session.info())?.platform
  } catch {
    platform = undefined
  }
  if (!platform) {
    try {
      if ((await $.env.get('OS')) === 'Windows_NT') platform = 'windows'
    } catch {
      // unknown machine
    }
  }
  return machineFor(platform)
}

/** The deny text for something a machine does not allow. */
export const machineDeny = (m: Machine, what: string): string =>
  `gate [machine-${m.key}]: ${what} is denied on this ${m.key} machine.${m.quote ? ` ${m.quote}` : ''}${m.instead ? ` Instead, ${m.instead}.` : ''}`
