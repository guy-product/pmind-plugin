// The context mod's hooks on a real disk, under plain `node` (24 or newer: it loads the .ts hooks as is).
// `claude plugin test` runs hooks with no disk, so the checks that must read a brain's live rules
// files (the loader tests, the fixture per rules folder) run the mod's own register() here, with
// a `$` whose fs, env and process are the machine's. HOME and USERPROFILE point at a temp folder
// the caller makes, so nothing reads or writes a real home.
//
//   node core/mods/context/tests/disk.mjs --config <brain.config.json> [--scratch <dir>]   the fixture per rules folder
//
// Plain JavaScript, not a *.test.ts file: `claude plugin test` and validate never load it.
import { registerHooks } from 'node:module'
import * as fs from 'node:fs'
import * as path from 'node:path'
import { spawnSync } from 'node:child_process'
import { fileURLToPath, pathToFileURL } from 'node:url'

// The mod imports './shared/brain-config' with no suffix, as the engine allows; node needs one.
registerHooks({
  resolve(specifier, context, nextResolve) {
    if (/^\.\.?\//.test(specifier) && !/\.[cm]?[jt]sx?$/.test(specifier) && context.parentURL?.startsWith('file:')) {
      const base = path.resolve(path.dirname(fileURLToPath(context.parentURL)), specifier)
      for (const ext of ['.ts', '.tsx', '/index.ts']) if (fs.existsSync(base + ext)) return nextResolve(pathToFileURL(base + ext).href, context)
    }
    return nextResolve(specifier, context)
  },
})

const HOOKS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../hooks')
const mod = await import(pathToFileURL(path.join(HOOKS, 'register.ts')).href)
const loader = await import(pathToFileURL(path.join(HOOKS, 'loader.ts')).href)

const slash = (p) => p.replace(/\\/g, '/')

/** A `$` on the real disk, and the mod's hooks registered against it.
 *  w: { cwd: the session's folder, home: the temp HOME and USERPROFILE, env?: more variables } */
export function session(w) {
  const env = { HOME: w.home, USERPROFILE: w.home, ...(w.env ?? {}) }
  const store = new Map()
  const toasts = []
  const $ = {
    env: { get: async (name) => env[name] },
    session: {
      cwd: async() => w.cwd,
      root: async() => w.cwd,
      info: async() => ({ platform: process.platform === 'win32' ? 'windows' : process.platform, isHosted: false }),
      id: async() => 'disk-session',
    },
    clock: { now: async() => Date.now() },
    ui: { toast: (text) => void toasts.push(text) },
    agent: { list: async() => [] },
    fs: {
      exists: async (p) => fs.existsSync(p),
      read: async (p) => fs.readFileSync(p, 'utf8'),
      write: async (p, text) => {
        fs.mkdirSync(path.dirname(p), { recursive: true })
        fs.writeFileSync(p, text)
      },
      stat: async (p) => {
        const s = fs.statSync(p)
        return { kind: s.isDirectory() ? 'dir' : s.isFile() ? 'file' : 'other', size: s.size, mtimeMs: s.mtimeMs, isLink: false }
      },
      list: async (p) =>
        fs.readdirSync(p, { withFileTypes: true }).map(d => {
          const kind = d.isDirectory() ? 'dir' : d.isFile() ? 'file' : 'other'
          const s = kind === 'file' ? fs.statSync(path.join(p, d.name)) : undefined
          return { name: d.name, kind, size: s?.size ?? 0, mtimeMs: s?.mtimeMs ?? 0, isLink: false }
        }),
    },
    process: {
      run: async (argv, o) => {
        const r = spawnSync(argv[0], argv.slice(1), { encoding: 'utf8', timeout: o?.timeoutMs })
        if (r.error) throw r.error
        return { exitCode: r.status ?? 1, stdout: r.stdout ?? '', stderr: r.stderr ?? '' }
      },
    },
    state: {
      get: async (ref) => {
        const v = store.get(`${ref.plugin}/${ref.key}`)
        return { value: v?.value, version: v?.version ?? 0 }
      },
      set: async (ref, value, o) => {
        const k = `${ref.plugin}/${ref.key}`
        const version = store.get(k)?.version ?? 0
        if (o?.ifVersion !== undefined && o.ifVersion !== version) return { isSet: false, version }
        store.set(k, { value, version: version + 1 })
        return { isSet: true, version: version + 1 }
      },
    },
  }
  const hooks = new Map()
  const on = (event, a, b) => {
    hooks.set(event, (typeof a === 'function' ? a : b))
    return { catch: () => undefined }
  }
  mod.register(on, {})
  const run = (event, e, answer) => {
    const hook = hooks.get(event)
    if (!hook) throw new Error(`context registers no ${event} hook`)
    return hook($, Object.freeze(e), async() => answer)
  }
  return {
    $,
    toasts,
    /** One tool call; the tool itself answers ok. Answers what the model reads after it. */
    tool: async (call) => [...((await run('tool.call', call, { result: 'ok' })).context ?? [])],
    /** The SessionStart hook; answers its context lines. */
    sessionStart: async (e) => [...((await run('classic.SessionStart', e, {})).additionalContext ?? [])],
    subagentStart: async (e) => [...((await run('classic.SubagentStart', e, {})).additionalContext ?? [])],
  }
}

/** A temp home with the pointer to `config`, as `make_config.py --register` writes it. */
export function tempHome(parent, config) {
  fs.mkdirSync(parent, { recursive: true })
  const home = fs.mkdtempSync(path.join(parent, 'context-home-'))
  fs.mkdirSync(path.join(home, '.claude'), { recursive: true })
  fs.writeFileSync(path.join(home, '.claude', 'pm-brain.json'), JSON.stringify({ brainConfig: slash(path.resolve(config)) }))
  return slash(home)
}

/** The rules files a context note names. */
export const shown = (notes) =>
  notes.flatMap(n => {
    const m = /matches the rules file (\S+) \(loads_on|its rules file (\S+) is added/.exec(n)
    return m ? [m[1] ?? m[2] ] : []
  })

// ---------------------------------------------------------------------------
// The fixture per rules folder

const SKIP_WALK = new Set(['.git', 'node_modules', '.claude-plugin'])

/** Every file under the brain, brain-relative. */
function brainFiles(root) {
  const out = []
  const walk = (rel) => {
    let entries
    try {
      entries = fs.readdirSync(path.join(root, rel), { withFileTypes: true })
    } catch {
      return
    }
    for (const d of entries) {
      const child = rel ? `${rel}/${d.name}` : d.name
      if (d.isDirectory()) {
        if (!SKIP_WALK.has(d.name)) walk(child)
      } else if (d.isFile()) out.push(child)
    }
  }
  walk('')
  return out
}

/** Link targets in the rules index, brain-relative. */
function indexTargets(brainRoot, index) {
  const out = new Set()
  if (!index) return out
  let text = ''
  try {
    text = fs.readFileSync(path.join(brainRoot, index), 'utf8')
  } catch {
    return out
  }
  const dir = path.posix.dirname(index)
  for (const m of text.matchAll(/\]\(([^)\s#]+)(?:#[^)]*)?\)/g)) out.add(path.posix.normalize(path.posix.join(dir, m[1])))
  return out
}

/**
 * For every folder under each rules root (archive folders left out), one session per loading
 * file: a Read of an existing brain file that one of its globs matches must show that file. A
 * folder passes when at least one of its files loads that way, and every `index` file in it has
 * its rules-index line. A folder that never loads fails.
 */
export async function folderFixture(configFile, scratch) {
  const config = JSON.parse(fs.readFileSync(configFile, 'utf8').replace(/^﻿/, ''))
  const brainRoot = slash(path.resolve(path.dirname(configFile), typeof config.brainRoot === 'string' ? config.brainRoot : '.'))
  const home = tempHome(scratch, configFile)
  const fsOnly = session({ cwd: brainRoot, home }).$
  const rules = (await loader.loadRules(fsOnly, brainRoot, loader.rulesRootsOf(config)))
  const files = brainFiles(brainRoot)
  const index = indexTargets(brainRoot, typeof config.rulesIndex === 'string' ? config.rulesIndex : undefined)
  const folders = new Map()
  for (const r of rules) {
    const k = r.folder ? `${r.root}/${r.folder}` : r.root
    folders.set(k, [...(folders.get(k) ?? []), r])
  }
  // A folder under a root with no rules file at all is a folder that never loads.
  for (const root of loader.rulesRootsOf(config)) {
    const walk = (rel) => {
      let entries = []
      try {
        entries = fs.readdirSync(path.join(brainRoot, rel), { withFileTypes: true })
      } catch {
        return
      }
      // The rules index, and any folder's own INDEX.md, README.md, lessons.md or _SCHEMA.md (the
      // rules check's RULES_EXEMPT in scripts/selftest_checks.py), is no rules file: a folder that
      // holds only those (a root over its subfolders) has no rules of its own and is not listed.
      // One with a loads_on front matter is a rule like any other and is listed through `rules`.
      const isIndex = (name) =>
        (typeof config.rulesIndex === 'string' && `${rel}/${name}` === config.rulesIndex) || /^(index|readme|lessons|_schema)\.md$/i.test(name)
      // Files the rules index links to are reached through it: they need no loads_on.
      if (!folders.has(rel) && entries.some(d => d.isFile() && d.name.endsWith('.md') && !isIndex(d.name) && !index.has(`${rel}/${d.name}`))) folders.set(rel, [])
      for (const d of entries) if (d.isDirectory() && !loader.SKIP_DIRS.has(d.name.toLowerCase())) walk(`${rel}/${d.name}`)
    }
    walk(root)
  }
  const results = []
  for (const [folder, list] of [...folders.entries()].sort((a, b) => a[0].localeCompare(b[0]))) {
    const loaded = []
    const noFile = []
    const missingLine = []
    for (const r of list) {
      if (loader.isIndexOnly(r)) {
        // A `<name>.full.md` is its rule's full text, read on demand: the rule's own line covers it.
        const owner = r.path.replace(/\.full\.md$/i, '.md')
        if (!index.has(r.path) && !index.has(owner)) missingLine.push(r.path)
        continue
      }
      let ok = false
      for (const g of loader.pathGlobs(r)) {
        const re = loader.globRe(g)
        const target = files.find(f => re.test(f))
        if (!target) {
          noFile.push(`${r.path}: ${g}`)
          continue
        }
        // A fresh session per file: what an earlier file showed must not hide this one.
        // At the brain root .claude/rules is Claude Code's to load, so its files are read from a session
        // outside it.
        const s = session({ cwd: r.root === '.claude/rules' ? home : brainRoot, home })
        if (shown(await s.tool({ tool: 'Read', file_path: `${brainRoot}/${target}` })).includes(r.path)) ok = true
      }
      if (ok) loaded.push(r.path)
    }
    const pathFiles = list.filter(r => !loader.isIndexOnly(r)).length
    const ok = list.length > 0 && missingLine.length === 0 && (pathFiles === 0 || loaded.length > 0)
    const parts = [
      `${loaded.length}/${pathFiles} path files load`,
      `${list.length - pathFiles} index`,
      ...(missingLine.length ? [`no index line: ${missingLine.join(', ')}`] : []),
      ...(list.length === 0 ? ['no rules file with loads_on'] : []),
      ...(noFile.length ? [`globs matching no file: ${noFile.length}`] : []),
    ]
    results.push({ folder, ok, detail: parts.join('; ') })
  }
  return results
}

// CLI: the selftest `loader` row.
if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const args = process.argv.slice(2)
  const at = args.indexOf('--config')
  const config = at >= 0 ? args[at + 1] : undefined
  if (!config || !fs.existsSync(config)) {
    console.log(`loader: no brain.config.json given or found (${config ?? 'none'}); skipped`)
    process.exit(4)
  }
  const sAt = args.indexOf('--scratch')
  const scratch = fs.mkdtempSync(path.join(sAt >= 0 && args[sAt + 1] ? args[sAt + 1] : process.env.TMPDIR || process.env.TEMP || '/tmp', 'context-loader-'))
  const results = await folderFixture(config, scratch)
  for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'} ${r.folder}: ${r.detail}`)
  const failed = results.filter(r => !r.ok)
  if (!results.length) console.log('loader: no rules folders under the rules roots')
  else console.log(failed.length ? `loader: ${failed.length} of ${results.length} rules folders never load` : `loader: all ${results.length} rules folders load`)
  process.exitCode = failed.length ? 1 : 0
}
