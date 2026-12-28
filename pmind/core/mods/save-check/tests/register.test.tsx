import { expect, mock, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { changedPaths, normalize, pluginOf, readOptions, shellPlugins, versionOf } from '../hooks/register'

// Every repo here is a made-up folder under TMP: the test kit runs no real
// git, so each git call is answered by the `process.run` hook below. The
// module's variables (the repo-root cache, the version record) live across
// tests, so each test uses its own folder names.
const TMP = '/tmp/save-check-test'

const BAND = {
  plugin: 'save-check',
  component: 'AbovePrompt',
  requestId: 'above-prompt',
  props: {
    hasSurvey: false,
    isCollapsed: false,
    isWorking: false,
    maxRows: 10,
    bodyColumns: 100,
    scroll: { offset: 0, bodyRows: 10 },
    view: {},
  },
} as const

const SURFACES = ['terminal', 'desktop'] as const

// The engine may hand fs calls native paths: on Windows /tmp/x can arrive as
// D:\tmp\x. Compare in one form.
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

type Repo = { porcelain: string; ahead?: number; status?: number }

/** The engine beneath the plugin. `repos` maps a full repo path to what git
 *  answers there; `cwd` is the session's folder, and the repo whose path it
 *  starts with is its git root. `dirs` are extra folders that exist. */
function engine(
  on: On,
  repos: Record<string, Repo>,
  opts: { cwd?: string; dirs?: string[]; gitMissing?: boolean; calls?: string[][]; files?: Record<string, string> } = {},
) {
  const cwd = opts.cwd ?? Object.keys(repos)[0] ?? `${TMP}/none`
  mock.env(on, {})
  const clock = mock.clock(on, { now: 0 })
  on('session.cwd', () => ({ value: cwd }))
  on('command.register', (_, e) => ({ value: { command: e.name } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  // The engine's own band content, which the plugin keeps above its line.
  on('ui.render', { component: 'AbovePrompt' }, ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text>engine band</Text>
  })
  on('fs.stat', (_, e) => {
    const path = norm(e.path)
    if (!(path in repos) && !(opts.dirs ?? []).includes(path)) return { deny: 'ENOENT' }

    return { value: { kind: 'dir', size: 0, mtimeMs: 0, isLink: false } }
  })
  const files = opts.files ?? {}
  on('fs.read', (_, e) => {
    const t = files[norm(e.path)]
    if (t === undefined) throw new Error('ENOENT')
    return { value: t }
  })
  on('process.run', (_, e) => {
    opts.calls?.push([...e.argv])
    if (opts.gitMissing) return { deny: 'spawn git ENOENT' }
    const path = norm(e.argv[3] ?? '')
    const out = (exitCode: number, stdout: string) => ({
      value: { exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false },
    })
    if (e.argv[4] === 'rev-parse') {
      const root = Object.keys(repos).find(r => path === r || path.startsWith(`${r}/`))
      return root ? out(0, `${root}\n`) : out(128, '')
    }
    const repo = repos[path]
    if (!repo) return out(128, '')
    if (e.argv[4] === 'status') return out(repo.status ?? 0, repo.porcelain)
    // rev-list: no `ahead` means no upstream, which git answers with 128.
    return repo.ahead === undefined ? out(128, '') : out(0, `${repo.ahead}\n`)
  })

  return { clock, files }
}

const start = ($: Engine) => $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
const band = async ($: Engine, surface: (typeof SURFACES)[number] = 'terminal') => {
  const ui = await $.ui.mount({ ...BAND, surface })
  const text = (await ui.find({ key: 'save-check' }))?.text
  await ui.unmount()
  return text
}

// ------------------------------------------------------------ default config

test('by default only the working directory repo is shown', async ($, on) => {
  const app = `${TMP}/d1/app`
  const calls: string[][] = []
  engine(on, { [app]: { porcelain: ' M a.ts\n', ahead: 1 }, [`${TMP}/d1/other`]: { porcelain: ' M b\n' } }, { cwd: `${app}/src`, calls })
  await start($)
  expect(await band($)).toBe('app 1 unsaved, 1 unpushed')
  expect(calls.some(argv => argv.includes(`${TMP}/d1/other`))).toBe(false)
})

test('all clean shows one green line, kept under the engine band', async ($, on) => {
  engine(on, { [`${TMP}/d2/app`]: { porcelain: '', ahead: 0 } })
  await start($)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...BAND, surface })
    const line = await ui.find({ type: 'Text', text: /saved/ })
    expect(line?.text).toBe('all saved, safe to close')
    expect(line?.props.color).toBe('success')
    expect(line?.props.dimColor).toBe(true)
    expect((await ui.find({ type: 'Text', text: 'engine band' }))?.text).toBe('engine band')
    await ui.unmount()
  }
})

test('outside a git repo, with no repos set, the band stays hidden', async ($, on) => {
  engine(on, {}, { cwd: `${TMP}/d3/not-a-repo` })
  await start($)
  expect(await band($)).toBeUndefined()
  const ran = await $.command.run({ command: 'saved', args: '' } as never)
  expect(ran).toMatchObject({ text: expect.stringMatching(/^Could not check/) })
})

// ------------------------------------------------------------- repos option

const R = `${TMP}/r`

test('the repos option lists repos in order, with counts in yellow', { options: { repos: [`${R}1/web`, `${R}1/api`, `${R}1/docs`] } }, async ($, on) => {
  engine(on, {
    [`${R}1/web`]: { porcelain: ' M INDEX.md\n?? notes/new.md\n', ahead: 2 },
    [`${R}1/api`]: { porcelain: '', ahead: 0 },
    [`${R}1/docs`]: { porcelain: '', ahead: 3 },
  }, { cwd: `${TMP}/elsewhere` })
  await start($)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...BAND, surface })
    expect((await ui.find({ key: 'save-check' }))?.text).toBe('web 2 unsaved, 2 unpushed · api saved · docs 3 unpushed')
    const colors = (await ui.findAll({ type: 'Text' }))
      .filter(t => /^(saved|\d+ un)/.test(t.text))
      .map(t => [t.text, t.props.color])
    expect(colors).toEqual([
      ['2 unsaved, 2 unpushed', 'warning'],
      ['saved', 'success'],
      ['3 unpushed', 'warning'],
    ])
    await ui.unmount()
  }
})

test('relative repo paths start at the working directory; missing ones are skipped', { options: { repos: ['../api', 'gone', './'] } }, async ($, on) => {
  const calls: string[][] = []
  engine(on, {
    [`${R}2/web`]: { porcelain: '' },
    [`${R}2/api`]: { porcelain: '?? a.md\n' },
  }, { cwd: `${R}2/web`, calls })
  await start($)
  expect(await band($)).toBe('api 1 unsaved · web saved')
  expect(calls.some(argv => norm(argv[3] ?? '').endsWith('/gone'))).toBe(false)
  // A configured list replaces the default: no rev-parse to find the cwd repo.
  expect(calls.some(argv => argv.includes('rev-parse'))).toBe(false)
})

test('readOptions fills defaults and drops blank entries', () => {
  expect(readOptions(undefined)).toEqual({ repos: [], versionCheck: true, pluginsFolder: 'core/mods' })
  expect(readOptions({ repos: [' a ', '', 'b'], versionCheck: false, pluginsFolder: ' ' })).toEqual({ repos: ['a', 'b'], versionCheck: false, pluginsFolder: 'core/mods' })
  expect(readOptions({ repos: 'a, b' }).repos).toEqual(['a', 'b'])
})

// ------------------------------------------------------------ git behaviour

test('every git call is read-only and skips optional locks', async ($, on) => {
  const calls: string[][] = []
  engine(on, { [`${TMP}/g1/app`]: { porcelain: ' M x', ahead: 1 } }, { calls })
  await start($)
  await band($)
  expect(calls.some(argv => argv.includes('status'))).toBe(true)
  expect(calls.some(argv => argv.includes('rev-list'))).toBe(true)
  for (const argv of calls) {
    expect(argv.slice(0, 2)).toEqual(['git', '--no-optional-locks'])
    expect(['status', 'rev-list', 'rev-parse']).toContain(argv[4])
  }
})

test('git failing to run hides the band', async ($, on) => {
  engine(on, { [`${TMP}/g2/app`]: { porcelain: ' M x' } }, { gitMissing: true })
  await start($)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...BAND, surface })
    expect(await ui.find({ key: 'save-check' })).toBeUndefined()
    expect((await ui.find({ type: 'Text', text: 'engine band' }))?.text).toBe('engine band')
    await ui.unmount()
  }
  const ran = await $.command.run({ command: 'saved', args: '' } as never)
  expect(ran).toMatchObject({ text: expect.stringMatching(/^Could not check/) })
})

test('a survey takes the band', async ($, on) => {
  engine(on, { [`${TMP}/g3/app`]: { porcelain: '' } })
  await start($)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal', props: { ...BAND.props, hasSurvey: true } })
  expect(await ui.find({ key: 'save-check' })).toBeUndefined()
  await ui.unmount()
})

test('a finished main turn refreshes, a subagent turn does not', async ($, on) => {
  const app = `${TMP}/g4/app`
  const repos: Record<string, Repo> = { [app]: { porcelain: '' } }
  const calls: string[][] = []
  engine(on, repos, { calls })
  await start($)
  await band($)
  const before = calls.length
  repos[app] = { porcelain: ' M a\n' }
  await $.turn.complete({ agentId: 'sub-1', answer: 'x', durationMs: 1, isAborted: false, turnId: 't1', reason: 'answer' } as never)
  expect(calls.length).toBe(before)
  await $.turn.complete({ answer: 'x', durationMs: 1, isAborted: false, turnId: 't2', reason: 'answer' } as never)
  expect(await band($)).toBe('app 1 unsaved')
})

test('/saved lists counts and the first 5 unsaved paths', { options: { repos: [`${TMP}/g5/web`, `${TMP}/g5/api`] } }, async ($, on) => {
  const porcelain = ['a', 'b', 'c', 'd', 'e', 'f', 'g'].map(f => ` M ${f}.md`).join('\n')
  engine(on, {
    [`${TMP}/g5/web`]: { porcelain: porcelain + '\nR  old.md -> new.md\n', ahead: 1 },
    [`${TMP}/g5/api`]: { porcelain: '', ahead: 0 },
  })
  await start($)
  const ran = await $.command.run({ command: 'saved', args: '' } as never)
  expect(ran).toMatchObject({
    text: ['web: 8 unsaved, 1 unpushed', '  a.md', '  b.md', '  c.md', '  d.md', '  e.md', '  and 3 more', 'api: saved'].join('\n'),
  })
})

test('/saved says safe to close when everything is saved', async ($, on) => {
  engine(on, { [`${TMP}/g6/app`]: { porcelain: '', ahead: 0 } })
  await start($)
  const ran = await $.command.run({ command: 'saved', args: '' } as never)
  expect(ran).toMatchObject({ text: 'All saved, safe to close.\n\napp: saved' })
})

test('the band refreshes every 60 seconds', async ($, on) => {
  const app = `${TMP}/g7/app`
  const repos: Record<string, Repo> = { [app]: { porcelain: '' } }
  const { clock } = engine(on, repos)
  await start($)
  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.find({ key: 'save-check' }))?.text).toBe('all saved, safe to close')
  repos[app] = { porcelain: '?? x\n?? y\n' }
  await clock.advance(59_000)
  expect((await ui.find({ key: 'save-check' }))?.text).toBe('all saved, safe to close')
  await clock.advance(1_000)
  expect((await ui.find({ key: 'save-check' }))?.text).toBe('app 2 unsaved')
  await ui.unmount()
})

// ------------------------------------------------------- version-bump check

const manifest = (name: string, version: string) => JSON.stringify({ name, version })

/** A repo at `root` with a plugins folder `folder` (when `hasFolder`), the
 *  given plugin manifests, and tool calls that write the files they name. */
function pluginWorld(
  on: On,
  root: string,
  manifests: Record<string, string>,
  opts: { folder?: string; hasFolder?: boolean; cwd?: string; deny?: () => boolean; dirty?: (dir: string) => string; git?: (argv: readonly string[]) => string } = {},
) {
  const folder = `${root}/${opts.folder ?? 'core/mods'}`
  const files: Record<string, string> = {}
  for (const [name, version] of Object.entries(manifests))
    files[`${folder}/${name}/.claude-plugin/plugin.json`] = manifest(name, version)
  mock.env(on, {})
  on('session.cwd', () => ({ value: opts.cwd ?? root }))
  on('fs.stat', (_, e) => {
    const p = norm(e.path)
    if (p === root || (opts.hasFolder !== false && p === folder)) return { value: { kind: 'dir', size: 0, mtimeMs: 0, isLink: false } }
    return { deny: 'ENOENT' }
  })
  on('fs.read', (_, e) => {
    const t = files[norm(e.path)]
    if (t === undefined) throw new Error('ENOENT')
    return { value: t }
  })
  on('process.run', (_, e) => {
    const dir = norm(String(e.argv[3] ?? ''))
    const out = (exitCode: number, stdout: string) => ({ value: { exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } })
    if (opts.git) return out(0, opts.git(e.argv))
    if (e.argv[4] === 'rev-parse') return dir === root || dir.startsWith(`${root}/`) ? out(0, `${root}\n`) : out(128, '')
    return out(0, opts.dirty?.(dir) ?? '')
  })
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  on('command.register', (_, e) => ({ value: { command: e.name } }))
  on('tool.call', (_, e) => {
    if (opts.deny?.()) return { deny: 'no' }
    const c = e as unknown as { tool: string; file_path: string; content?: string; new_string?: string }
    const path = c.file_path && (/^\//.test(c.file_path) ? c.file_path : `${opts.cwd ?? root}/${c.file_path}`)
    if (c.tool === 'Write') files[normalize(path)] = c.content ?? ''
    if (c.tool === 'Edit') files[normalize(path)] = c.new_string ?? ''
    return { result: { ok: true } }
  })
  return { folder, files }
}

const endTurn = ($: Engine, agentId?: string) =>
  $.turn.complete({ ...(agentId ? { agentId } : {}), answer: 'x', durationMs: 1, isAborted: false, turnId: 't', reason: 'answer' } as never)
const nextPrompt = async ($: Engine) =>
  ((await $.classic.UserPromptSubmit({ prompt: 'next' } as never)) as { additionalContext?: string[] }).additionalContext ?? []
const edit = ($: Engine, file_path: string) => $.tool.call({ tool: 'Edit', file_path, old_string: 'a', new_string: 'b' } as never)

test('a plugin edited with no version bump warns on the next prompt, once', async ($, on) => {
  const { folder } = pluginWorld(on, `${TMP}/v1`, { alpha: '0.1.0' })
  await edit($, `${folder}/alpha/hooks/register.ts`)
  await endTurn($)
  const note = (await nextPrompt($)).join('\n')
  expect(note).toContain('save-check: these plugins changed this session but kept their version')
  expect(note).toContain('  - alpha still 0.1.0')
  await endTurn($)
  expect(await nextPrompt($)).toEqual([])
})

test('a bumped plugin adds nothing, bump before or after the edit', async ($, on) => {
  const { folder } = pluginWorld(on, `${TMP}/v2`, { beta: '0.1.0', gamma: '1.0.0' })
  await edit($, `${folder}/beta/hooks/register.ts`)
  await $.tool.call({ tool: 'Write', file_path: `${folder}/beta/.claude-plugin/plugin.json`, content: manifest('beta', '0.1.1') } as never)
  await $.tool.call({ tool: 'Write', file_path: `${folder}/gamma/.claude-plugin/plugin.json`, content: manifest('gamma', '1.0.1') } as never)
  await edit($, `${folder}/gamma/README.md`)
  await endTurn($)
  expect(await nextPrompt($)).toEqual([])
})

test('a subagent turn does not warn; a new plugin and files outside a plugin are skipped', async ($, on) => {
  const root = `${TMP}/v3`
  const { folder } = pluginWorld(on, root, { delta: '0.1.0' })
  await edit($, `${folder}/delta/hooks/x.ts`)
  await endTurn($, 'sub-1')
  expect(await nextPrompt($)).toEqual([])
  await $.tool.call({ tool: 'Write', file_path: `${folder}/fresh/hooks/register.ts`, content: 'x' } as never)
  await edit($, `${folder}/README.md`)
  await edit($, `${root}/src/index.ts`)
  await endTurn($)
  const note = (await nextPrompt($)).join('\n')
  expect(note).toContain('delta still 0.1.0')
  expect(note).not.toContain('fresh')
  expect(note).not.toContain('README')
})

test('a relative path from a subfolder counts; /saved lists unbumped plugins', async ($, on) => {
  const root = `${TMP}/v4`
  pluginWorld(on, root, { eps: '2.0.0' }, { cwd: `${root}/core/mods` })
  await edit($, 'eps/hooks/x.ts')
  const ran = (await $.command.run({ command: 'saved', args: '' } as never)) as { text: string }
  expect(ran.text).toContain('eps still 2.0.0')
})

test('pluginsFolder option: a custom folder is watched', { options: { pluginsFolder: 'custom' } }, async ($, on) => {
  const { folder } = pluginWorld(on, `${TMP}/v5`, { theta: '0.2.0' }, { folder: 'custom' })
  await edit($, `${folder}/theta/hooks/x.ts`)
  await edit($, `${TMP}/v5/core/mods/iota/hooks/x.ts`)
  await endTurn($)
  const note = (await nextPrompt($)).join('\n')
  expect(note).toContain('theta still 0.2.0')
  expect(note).not.toContain('iota')
})

test('no plugins folder: the check stays off', async ($, on) => {
  const { folder } = pluginWorld(on, `${TMP}/v6`, { kappa: '0.1.0' }, { hasFolder: false })
  await edit($, `${folder}/kappa/hooks/x.ts`)
  await endTurn($)
  expect(await nextPrompt($)).toEqual([])
})

test('versionCheck false: the check stays off even with the folder', { options: { versionCheck: false } }, async ($, on) => {
  const { folder } = pluginWorld(on, `${TMP}/v7`, { lambda: '0.1.0' })
  await edit($, `${folder}/lambda/hooks/x.ts`)
  await endTurn($)
  expect(await nextPrompt($)).toEqual([])
})

test('a plugin changed through the shell warns too; a shell call that leaves it clean does not', async ($, on) => {
  const root = `${TMP}/v8`
  // zeta is clean before the command and changed after it; eta stays clean.
  let zetaCalls = 0
  pluginWorld(on, root, { zeta: '0.1.0', eta: '0.1.0' }, { dirty: dir => (dir.endsWith('/zeta') && zetaCalls++ > 0 ? ' M hooks/register.ts\n' : '') })
  await $.tool.call({ tool: 'Bash', command: "sed -i 's/x/y/' core/mods/zeta/hooks/register.ts && cat core/mods/eta/README.md" } as never)
  await endTurn($)
  const note = (await nextPrompt($)).join('\n')
  expect(note).toContain('zeta still 0.1.0')
  expect(note).not.toContain('- eta still')
})

test('pluginOf, shellPlugins and versionOf', () => {
  const P = `${TMP}/repo/plugins`
  expect(pluginOf('C:/x/plugins', 'c:\\X\\plugins\\send\\hooks\\h.ts')).toEqual({ dir: 'C:/x/plugins/send', name: 'send', rel: 'hooks/h.ts' })
  expect(pluginOf(P, `${P}/.claude-plugin/marketplace.json`)).toBeUndefined()
  expect(pluginOf(P, `${TMP}/other/plugins/x/a.ts`)).toBeUndefined()
  expect(shellPlugins('cat /c/x/plugins/open/hooks/x.ts', '/', 'C:/x/plugins', true).map(m => m.dir)).toEqual(['C:/x/plugins/open'])
  // Naming a folder is no warning by itself: the hook compares what git shows before and after.
  expect(shellPlugins('claude plugin test plugins/notes', `${TMP}/repo`, P).map(m => m.name)).toEqual(['notes'])
  expect(shellPlugins('sed -i x plugins/notes/hooks/a.ts', `${TMP}/repo`, P).map(m => m.name)).toEqual(['notes'])
  expect(shellPlugins('sed -i x ../plugins/notes/a.ts', `${TMP}/repo/src`, P).map(m => m.name)).toEqual(['notes'])
  expect(shellPlugins('ls ~/other', `${TMP}/repo`, P)).toEqual([])
  expect(versionOf('{')).toBeUndefined()
  expect(versionOf('{"version":"0.3.1"}')).toBe('0.3.1')
})


// ------------------------------------------------------- brain.config.json

/** A brain at `brain` with brain.config.json (unless `config` is null) and
 *  git answers per repo path, plus toasts recorded. */
function brainWorld(
  on: On,
  brain: string,
  repos: Record<string, Repo>,
  opts: { config?: Record<string, unknown> | null; cwd?: string; calls?: string[][]; dirs?: string[]; env?: Record<string, string> } = {},
) {
  const files: Record<string, string> = { [`${brain}/company/COMPANY.md`]: '# Company' }
  if (opts.config !== null) files[`${brain}/brain.config.json`] = JSON.stringify(opts.config ?? { brainRoot: '.' })
  const toasts: string[] = []
  mock.env(on, opts.env ?? {})
  mock.clock(on, { now: 0 })
  on('session.cwd', () => ({ value: opts.cwd ?? brain }))
  on('command.register', (_, e) => ({ value: { command: e.name } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  on('ui.toast', (_, e) => {
    toasts.push(e.text)
    return { value: undefined }
  })
  on('ui.render', { component: 'AbovePrompt' }, ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>engine band</Text>
  })
  on('fs.exists', (_, e) => ({ value: norm(e.path) in files }))
  on('fs.read', (_, e) => {
    const t = files[norm(e.path)]
    if (t === undefined) throw new Error('ENOENT')
    return { value: t }
  })
  on('fs.stat', (_, e) => {
    const path = norm(e.path)
    if (!(path in repos) && !(opts.dirs ?? []).includes(path)) return { deny: 'ENOENT' }
    return { value: { kind: 'dir', size: 0, mtimeMs: 0, isLink: false } }
  })
  on('process.run', (_, e) => {
    opts.calls?.push([...e.argv])
    const path = norm(e.argv[3] ?? '')
    const out = (exitCode: number, stdout: string) => ({
      value: { exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false },
    })
    if (e.argv[4] === 'rev-parse') {
      const root = Object.keys(repos).find(r => path === r || path.startsWith(`${r}/`))
      return root ? out(0, `${root}\n`) : out(128, '')
    }
    const repo = repos[path]
    if (!repo) return out(128, '')
    if (e.argv[4] === 'status') return out(repo.status ?? 0, repo.porcelain)
    return repo.ahead === undefined ? out(128, '') : out(0, `${repo.ahead}\n`)
  })
  return { toasts, files }
}

test('brainRoot from brain.config.json is the repo shown, from any folder', async ($, on) => {
  const brain = `${TMP}/b1/brain`
  const calls: string[][] = []
  brainWorld(on, brain, { [brain]: { porcelain: ' M INDEX.md\n', ahead: 0 }, [`${TMP}/b1/app`]: { porcelain: ' M x\n' } }, { cwd: `${brain}/knowledge`, calls })
  await start($)
  expect(await band($)).toBe('brain 1 unsaved')
  expect(calls.some(argv => argv.includes(`${TMP}/b1/app`))).toBe(false)
})

test('a brainRoot elsewhere is followed, and extra repos come after it', { options: { repos: [`${TMP}/b2/app`] } }, async ($, on) => {
  const holder = `${TMP}/b2/config-home`
  const brain = `${TMP}/b2/brain`
  brainWorld(on, holder, { [brain]: { porcelain: '', ahead: 2 }, [`${TMP}/b2/app`]: { porcelain: '', ahead: 0 } }, { config: { brainRoot: '../brain' } })
  await start($)
  expect(await band($)).toBe('brain 2 unpushed · app saved')
})

test('no brain.config.json inside a brain: one hint, the working directory repo shown', async ($, on) => {
  const brain = `${TMP}/b3/brain`
  const w = brainWorld(on, brain, { [brain]: { porcelain: '', ahead: 0 } }, { config: null })
  await start($)
  expect(w.toasts.length).toBe(1)
  expect(w.toasts[0]).toContain('save-check: no brain.config.json')
  expect(await band($)).toBe('all saved, safe to close')
})

test('the plugins folder is read from brainRoot', async ($, on) => {
  const brain = `${TMP}/b4/brain`
  const w = brainWorld(on, brain, { [brain]: { porcelain: '' } }, { cwd: `${TMP}/b4/elsewhere`, config: { brainRoot: '.' }, dirs: [`${brain}/core/mods`], env: { PM_BRAIN_CONFIG: `${brain}/brain.config.json` } })
  w.files[`${brain}/core/mods/mu/.claude-plugin/plugin.json`] = JSON.stringify({ name: 'mu', version: '0.1.0' })
  on('tool.call', () => ({ result: { ok: true } }))
  await edit($, `${brain}/core/mods/mu/hooks/x.ts`)
  await endTurn($)
  expect((await nextPrompt($)).join('\n')).toContain('mu still 0.1.0')
})
test('a shell call that only reads a folder with older uncommitted changes does not warn', async ($, on) => {
  const root = `${TMP}/v9`
  // eta had uncommitted changes before the session's command, and the command only reads it.
  pluginWorld(on, root, { eta: '0.1.0' }, { dirty: dir => (dir.endsWith('/eta') ? ' M hooks/register.ts\n' : '') })
  await $.tool.call({ tool: 'Bash', command: 'cat core/mods/eta/README.md' } as never)
  await endTurn($)
  const note = (await nextPrompt($)).join('\n')
  expect(note).not.toContain('eta still')
})

test('shellPlugins: quoted paths with a space, ~ paths, cd into a mod folder and paths after a cd', () => {
  const P = 'C:/Users/user name/brain/core/mods'
  const names = (command: string, cwd = 'C:/Users/user name/brain') => shellPlugins(command, cwd, P, true, 'C:/Users/user name').map(m => m.name)
  expect(names('echo z >> "C:/Users/user name/brain/core/mods/gate/hooks/r.ts"', 'C:/')).toEqual(['gate'])
  expect(names("sed -i x '/c/Users/user name/brain/core/mods/gate/hooks/r.ts'", 'C:/')).toEqual(['gate'])
  expect(names('sed -i x /c/Users/user\\ name/brain/core/mods/gate/r.ts', 'C:/')).toEqual(['gate'])
  expect(names('echo z >> ~/brain/core/mods/gate/x.ts', 'C:/')).toEqual(['gate'])
  expect(names('cd core/mods/gate && echo z >> hooks/r.ts')).toEqual(['gate'])
  expect(names('cd core/mods && echo z >> gate/r.ts')).toEqual(['gate'])
  expect(names('git -C core/mods/gate apply x.patch')).toEqual(['gate'])
})

test('an edit the same command commits still counts as a change', async ($, on) => {
  const root = `${TMP}/v10`
  const A = 'a'.repeat(40)
  let ran = false
  let statuses = 0
  // Clean before and after; only the diff against the commit before the call shows the edit. The
  // first status call is the one before the command.
  pluginWorld(on, root, { zeta: '0.1.0' }, {
    git: argv => {
      if (argv.includes('--show-toplevel')) return `${root}\n`
      if (argv[4] === 'rev-parse') return `${ran ? 'b'.repeat(40) : A}\n`
      if (argv[4] === 'status') {
        statuses += 1
        ran = statuses > 1
      }
      return argv[4] === 'diff' && ran && argv.includes(A) ? 'diff --git a/r.ts b/r.ts\n+z\n' : ''
    },
  })
  await $.tool.call({ tool: 'Bash', command: 'echo z >> core/mods/zeta/hooks/r.ts && git commit -qam x' } as never)
  await endTurn($)
  expect((await nextPrompt($)).join('\n')).toContain('zeta still 0.1.0')
})

test('a repo git cannot read is named, and nothing says all saved', { options: { repos: [`${TMP}/u1/app`] } }, async ($, on) => {
  const brain = `${TMP}/u1/brain`
  brainWorld(on, brain, { [brain]: { porcelain: '', status: 128 }, [`${TMP}/u1/app`]: { porcelain: '', ahead: 0 } })
  await start($)
  expect(await band($)).toBe('brain could not check · app saved')
  const ran = (await $.command.run({ command: 'saved', args: '' } as never)) as { text: string }
  expect(ran.text).toBe('brain: could not check\napp: saved')
})

test('on Windows a Git Bash /c/ path in the repos option is read as C:/', { options: { repos: ['/c/save-check-test/w1/app'] } }, async ($, on) => {
  engine(on, { '/save-check-test/w1/app': { porcelain: '', ahead: 0 } }, { cwd: `${TMP}/w1/none` })
  on('session.info', () => ({ value: { platform: 'windows', isHosted: false } }) as never)
  await start($)
  expect(await band($)).toBe('all saved, safe to close')
})

test('a denied edit makes no version warning; one that ran does', async ($, on) => {
  let deny = true
  const { folder } = pluginWorld(on, `${TMP}/v11`, { nu: '0.1.0' }, { deny: () => deny })
  await edit($, `${folder}/nu/hooks/x.ts`)
  await endTurn($)
  expect(await nextPrompt($)).toEqual([])
  deny = false
  await edit($, `${folder}/nu/hooks/x.ts`)
  await endTurn($)
  expect((await nextPrompt($)).join('\n')).toContain('nu still 0.1.0')
})

test('shellPlugins: a plugin folder named with no trailing slash counts', () => {
  const names = (command: string) => shellPlugins(command, `${TMP}/repo`, `${TMP}/repo/core/mods`).map(p => p.name)
  for (const c of ['cp x.md core/mods/foo', 'cp x.md "core/mods/foo"', "cp x.md 'core/mods/foo'", 'rm -r core/mods/foo', 'cd core/mods/foo && sed -i s/a/b/ x.md', 'git -C "core/mods/foo" apply p.diff'])
    expect([c, names(c)]).toEqual([c, ['foo']])
  expect(names('sed -i s/a/b/ core/mods/foo/x.md core/mods/bar/')).toEqual(['foo', 'bar'])
  expect(names('ls core/mods src/core/mods/foo other/foo')).toEqual([])
})

test('a copy into a plugin folder warns; a command that only names the folder does not', async ($, on) => {
  let copied = false
  pluginWorld(on, `${TMP}/v12`, { xi: '0.1.0' }, { dirty: dir => (dir.endsWith('/xi') && copied ? '?? x.md\n' : ''), deny: () => { copied = isCopy; return false } })
  let isCopy = false
  await $.tool.call({ tool: 'Bash', command: 'claude plugin test core/mods/xi' } as never)
  await endTurn($)
  expect(await nextPrompt($)).toEqual([])
  isCopy = true
  await $.tool.call({ tool: 'Bash', command: 'cp x.md core/mods/xi' } as never)
  await endTurn($)
  expect((await nextPrompt($)).join('\n')).toContain('xi still 0.1.0')
})

test('changedPaths: file names git quotes are shown as they are', () => {
  expect(changedPaths('?? "caf\\303\\251.txt"\n M "a b.md"\nR  old.md -> "\\327\\251 x.md"\n M "say \\"hi\\".md"\n M plain.md\n')).toEqual([
    'caf\u00e9.txt', 'a b.md', '\u05e9 x.md', 'say "hi".md', 'plain.md',
  ])
  // Bytes that are no UTF-8, and an escaped backslash before digits.
  expect(changedPaths('?? "bad\\377.txt"')).toEqual(['bad\\377.txt'])
  expect(changedPaths('?? "back\\\\303.txt"')).toEqual(['back\\303.txt'])
})

test("a helper agent's prompt leaves the version warning for the owner's next prompt", async ($, on) => {
  const { folder } = pluginWorld(on, `${TMP}/v13`, { omicron: '0.1.0' })
  await edit($, `${folder}/omicron/hooks/register.ts`)
  await endTurn($)
  const agent = (await $.classic.UserPromptSubmit({ prompt: 'brief', agent_id: 'a1' } as never)) as { additionalContext?: string[] }
  expect(agent.additionalContext ?? []).toEqual([])
  expect((await nextPrompt($)).join('\n')).toContain('omicron still 0.1.0')
})
