import type { On } from 'claude-code'
import { resetConfigCache } from '../hooks/shared/brain-config'
import { resetChecksCache } from '../hooks/shared/checks'
import { resetSolo } from '../hooks/solo'
import { resetWatch } from '../hooks/register'

// Beneath the plugin in a `claude plugin test`: a made-up disk (`files`), env, session folder,
// process runs and the tool and classic answers. Made-up paths only; HOME and USERPROFILE are a
// temp folder. The host may hand fs calls native paths (a Windows host reads /x as D:\x), so
// files are keyed by their path after the drive.
export const key = (p: unknown) => String(p).replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '').replace(/\/+$/, '')

export const HOME = '/tmp/context-test/home'
export const BRAIN = '/work/brain'

export type World = {
  cwd?: string | (() => string)
  /** The session's own folder when the shell has moved; `cwd` unless set. */
  root?: string
  config?: Record<string, unknown> | string | null
  env?: Record<string, string>
  files?: Record<string, string>
  /** tool.call beneath: deny names a tool to refuse; error answers an error result with this text. */
  deny?: string[]
  error?: string
  /** Sees each tool call that reaches beneath the plugin. */
  onTool?: (e: Record<string, unknown>) => void
  /** Awaited in each tool call beneath the plugin, so a test can keep several in flight. */
  hold?: () => Promise<void>
  /** What `git log` answers, or an Error; `gitBy` answers per command (argv after `-C <root>`). */
  git?: { exitCode: number; stdout: string; stderr?: string } | Error
  gitBy?: (args: string[]) => { exitCode: number; stdout: string; stderr?: string } | Error | undefined
  /** What a program other than git answers (the whole argv), or an Error when it cannot start. */
  run?: (argv: string[]) => { exitCode: number; stdout: string; stderr?: string } | Error | undefined
  /** The session's platform; linux unless set. */
  platform?: string
  agents?: string[]
  reads?: string[]
  /** The answers beneath the classic prompt hook. */
  promptContext?: string[]
}

export function engine(on: On, w: World = {}) {
  resetConfigCache()
  resetChecksCache()
  resetSolo()
  resetWatch()
  const files: Record<string, string> = {}
  const config = w.config === undefined ? { brainRoot: '.' } : w.config
  if (config !== null) files[`${BRAIN}/brain.config.json`] = typeof config === 'string' ? config : JSON.stringify(config)
  for (const [p, t] of Object.entries(w.files ?? {})) files[key(p)] = t
  const toasts: string[] = []
  const runs: string[][] = []
  const timeouts: number[] = []
  const env: Record<string, string> = { HOME, USERPROFILE: HOME, ...(w.env ?? {}) }
  on('env.get', (_, e) => ({ value: env[e.name] }))
  const cwd = () => (typeof w.cwd === 'function' ? w.cwd() : w.cwd) ?? BRAIN
  on('session.cwd', () => ({ value: cwd() }))
  on('session.root', () => ({ value: w.root ?? cwd() }))
  on('session.info', () => ({ value: { platform: w.platform ?? 'linux', isHosted: false } as never }))
  on('session.start', (_, e) => ({ cwd: e.cwd }) as never)
  on('clock.now', () => ({ value: Date.UTC(2026, 10, 29, 10, 0, 0) }))
  on('ui.toast', (_, e) => {
    toasts.push(e.text)
    return { value: undefined }
  })
  on('fs.exists', (_, e) => {
    const k = key(e.path)
    return { value: k in files || Object.keys(files).some(p => p.startsWith(`${k}/`)) }
  })
  on('fs.list', (_, e) => {
    const dir = key(e.path)
    const names = new Map<string, 'file' | 'dir'>()
    for (const p of Object.keys(files)) {
      if (!p.startsWith(`${dir}/`)) continue
      const rest = p.slice(dir.length + 1)
      const i = rest.indexOf('/')
      names.set(i < 0 ? rest : rest.slice(0, i), i < 0 ? 'file' : 'dir')
    }
    if (!names.size) return { deny: 'ENOENT' }
    return { value: [...names].map(([name, kind]) => ({ name, kind, size: 1, mtimeMs: kind === 'file' ? 5 : 0, isLink: false })) }
  })
  // As the engine does: an answer over 4 MiB rejects, a range is cut to its bytes (ASCII files here).
  on('fs.read', (_, e: any) => {
    w.reads?.push(key(e.path))
    let t = files[key(e.path)]
    if (t === undefined) return { deny: 'ENOENT' }
    if (e.offset !== undefined || e.length !== undefined) t = t.slice(e.offset ?? 0, (e.offset ?? 0) + (e.length ?? t.length))
    return t.length > 4 * 1024 * 1024 ? { deny: 'over 4 MiB' } : { value: t }
  })
  on('fs.stat', (_, e) => {
    const t = files[key(e.path)]
    return t === undefined ? { deny: 'ENOENT' } : { value: { kind: 'file', size: t.length, mtimeMs: 5, isLink: false, version: 1 } as never }
  })
  on('fs.write', (_, e) => {
    files[key(e.path)] = e.text
    return { value: undefined }
  })
  on('process.run', (_, e) => {
    runs.push([...e.argv])
    timeouts.push((e.init as { timeoutMs?: number } | undefined)?.timeoutMs ?? 0)
    const argv = [...e.argv]
    if (argv[0] !== 'git') {
      // Any other program (python for gates.py): the test's answer, else it does not start.
      const p = w.run?.(argv) ?? new Error(`spawn ${argv[0]} ENOENT`)
      if (p instanceof Error) return { deny: p.message }
      return { value: { exitCode: p.exitCode, stdout: p.stdout, stderr: p.stderr ?? '', isStdoutTruncated: false, isStderrTruncated: false } }
    }
    const at = argv.indexOf('-C')
    const args = at >= 0 ? argv.slice(at + 2) : argv.slice(1)
    // A clean tree on main with an origin remote, current, unless the test answers otherwise.
    const pullDefault = (): { exitCode: number; stdout: string; stderr?: string } | undefined =>
      args[0] === 'status' ? { exitCode: 0, stdout: '' }
      : args[0] === 'remote' ? { exitCode: 0, stdout: 'https://example.invalid/brain.git\n' }
      : args[0] === 'rev-parse' ? { exitCode: 0, stdout: 'main\n' }
      : args[0] === 'fetch' ? { exitCode: 0, stdout: '' }
      : args[0] === 'rev-list' ? { exitCode: 0, stdout: '0\t0\n' }
      : undefined
    const g = w.gitBy?.(args) ?? (args[0] === 'log' ? w.git : pullDefault()) ?? w.git ?? { exitCode: 0, stdout: '' }
    if (g instanceof Error) return { deny: g.message }
    return { value: { exitCode: g.exitCode, stdout: g.stdout, stderr: g.stderr ?? '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('agent.list', () => ({ value: (w.agents ?? []).map((status, i) => ({ id: `a${i}`, description: `job ${i}`, type: 'fix', status })) as never }))
  on('tool.call', async (_, e) => {
    w.onTool?.(e as unknown as Record<string, unknown>)
    await w.hold?.()
    if ((w.deny ?? []).includes(String(e.tool))) return { deny: 'no' }
    if (w.error !== undefined) return { isError: true, result: w.error, text: w.error } as never
    return { result: 'ok' }
  })
  on('classic.PreToolUse', () => ({}))
  on('classic.UserPromptSubmit', () => ({ additionalContext: w.promptContext ?? ['from beneath'] }))
  on('classic.SessionStart', () => ({}))
  on('classic.SubagentStart', () => ({}))
  on('classic.Stop', () => ({}))
  return { files, toasts, runs, timeouts, fires: () => Object.entries(files).filter(([p]) => p.includes('/mod-fires/')).flatMap(([, t]) => t.trim().split('\n').map(l => JSON.parse(l))) }
}

/** The rules files a context note names. */
export const shown = (notes: readonly string[] | undefined): string[] =>
  (notes ?? []).flatMap(n => {
    const m = /matches the rules file (\S+) \(loads_on|its rules file (\S+) is added/.exec(n)
    return m ? [m[1] ?? m[2]!] : []
  })

/** A rules file's text. */
export const rule = (globs: string[], body: string) => `---\nloads_on:\n${globs.map(g => `  - "${g}"`).join('\n')}\nlayer: person\n---\n\n${body}\n`
