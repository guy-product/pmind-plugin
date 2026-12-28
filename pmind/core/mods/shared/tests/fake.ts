// A small stand-in for a mod's `$`, for unit tests of the shared files. A plugin test has no real
// file system: `files` is the disk, keyed by forward-slash path. HOME and USERPROFILE point at a
// temp folder unless a test gives them, so nothing reads or writes a real home.
export const TEMP_HOME = '/tmp/pm-brain-test/home'

export type Fake = {
  files: Map<string, string>
  env: Record<string, string | undefined>
  now: number
  platform: string | undefined
  cwd: string | null
  /** The session's own folder when the shell has moved; `cwd` unless set. */
  root: string | null
  runs: string[][]
  logs: string[]
  toasts: string[]
  failWrites: boolean
  run?: (argv: string[]) => { exitCode: number; stdout: string; stderr?: string }
  $: any
}

export function fake(opts: Partial<Pick<Fake, 'env' | 'now' | 'platform' | 'cwd' | 'root' | 'run'>> = {}): Fake {
  const f: Fake = {
    files: new Map(),
    env: { HOME: TEMP_HOME, USERPROFILE: TEMP_HOME, ...(opts.env ?? {}) },
    now: opts.now ?? Date.UTC(2026, 10, 29, 10, 0, 0),
    platform: 'platform' in opts ? opts.platform : 'linux',
    cwd: opts.cwd ?? null,
    root: opts.root ?? null,
    runs: [],
    logs: [],
    toasts: [],
    failWrites: false,
    run: opts.run,
    $: undefined,
  }
  const slash = (p: string) => p.replace(/\\/g, '/')
  f.$ = {
    env: { get: async (n: string) => f.env[n] },
    fs: {
      exists: async (p: string) => f.files.has(slash(p)),
      read: async (p: string) => {
        const v = f.files.get(slash(p))
        if (v === undefined) throw new Error(`ENOENT: ${p}`)
        return v
      },
      // The text itself stands in for the version: ifVersion lands only on the text that was read.
      stat: async (p: string) => {
        const v = f.files.get(slash(p))
        if (v === undefined) throw new Error(`ENOENT: ${p}`)
        return { kind: 'file', size: v.length, mtimeMs: 1, isLink: false, version: v }
      },
      write: async (p: string, text: string, o?: { ifVersion: unknown }) => {
        if (f.failWrites) throw new Error('EACCES')
        if (o && (f.files.get(slash(p)) ?? 0) !== o.ifVersion) return { isSet: false, version: 0 }
        f.files.set(slash(p), text)
        return o ? { isSet: true, version: 0 } : undefined
      },
    },
    clock: { now: async () => f.now },
    session: {
      info: async () => (f.platform === undefined ? {} : { platform: f.platform }),
      id: async () => 'session-1',
      cwd: async () => f.cwd,
      root: async () => f.root ?? f.cwd,
    },
    process: {
      run: async (argv: string[]) => {
        f.runs.push(argv)
        if (!f.run) throw new Error('ENOENT')
        const r = f.run(argv)
        return { stderr: '', ...r }
      },
    },
    ui: {
      log: (t: string) => void f.logs.push(t),
      toast: (t: string) => void f.toasts.push(t),
    },
  }
  return f
}
