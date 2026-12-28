import type { On } from 'claude-code'
import { expect, test } from 'claude-code/testing'
import { parseProbe, readSettings, resetFacts, resetModes } from '../hooks/register'
import { RULES, SETUP_RULES, SET_CLIPBOARD_STDIN } from '../hooks/rules'
import { resetConfigCache } from '../hooks/shared/brain-config'

const MAC_PROBE = 'CF_OS=Darwin\nCF_PY3=1\nCF_TSAPP=1\nCF_BSDSED=1\n'

type World = { ran: string[]; probes: number; files: Record<string, string> }

// A brain with a config, under a made-up home. A plugin test has no disk; `files` is the disk.
const HOME = '/Users/me'
const BRAIN = `${HOME}/brain`
const key = (p: unknown) => String(p).replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')
let config: Record<string, unknown> | null = null
const withConfig = (c: Record<string, unknown> | null) => (config = c)

// Beneath the plugin: the shell probe answers `stdout`, Bash records the
// command it was handed and answers ok. `config` (set before with withConfig) is the
// brain.config.json in the session folder; null: none.
const world = (on: On, stdout: string, shell: string | undefined = '/bin/zsh', fail = false, platform = 'darwin'): World => {
  resetFacts(platform)
  resetModes()
  resetConfigCache()
  const files: Record<string, string> = {}
  if (config !== null) files[`${BRAIN}/brain.config.json`] = JSON.stringify(config)
  config = null
  const w: World = { ran: [], probes: 0, files }
  on('env.get', (_, e) => ({
    value: e.name === 'OS' ? (platform === 'win32' ? 'Windows_NT' : undefined) : e.name === 'HOME' ? HOME : e.name === 'SHELL' ? shell : undefined,
  }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.exists', (_, e) => ({ value: key(e.path) in files }))
  on('fs.read', (_, e) => {
    const t = files[key(e.path)]
    return t === undefined ? { deny: 'ENOENT' } : { value: t }
  })
  on('fs.write', (_, e) => {
    files[key(e.path)] = e.text
    return { value: undefined }
  })
  on('process.run', () => {
    w.probes += 1
    if (fail) throw new Error('no shell')
    return { value: { exitCode: 0, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  // Settings hooks beneath the classic events: none, so each answers nothing.
  on('classic.SessionStart', () => ({}))
  on('classic.UserPromptSubmit', () => ({}))
  on('classic.SubagentStart', () => ({}))
  on('tool.call', (_, e) => {
    if (e.tool === 'Bash') w.ran.push(e.command)
    return { result: 'ok' }
  })
  return w
}

test('mode not yet seen: a known-bad command is not run and the fixed command is handed back, so auto mode reviews it', async ($, on) => {
  const w = world(on, MAC_PROBE)
  const r = await $.tool.call({ tool: 'Bash', command: 'echo ====; python a.py' })
  expect(w.ran).toEqual([])
  expect(r.deny).toBe("command-fixes: not run. Send exactly this command instead, nothing else changed: echo '===='; python3 a.py [zsh-equals-word, mac-python3]")
})

test('the handed-back command runs as sent', async ($, on) => {
  const w = world(on, MAC_PROBE)
  const r = await $.tool.call({ tool: 'Bash', command: "echo '===='; python3 a.py" })
  expect(w.ran).toEqual(["echo '===='; python3 a.py"])
  expect(r.deny).toBeUndefined()
})

test('a clean command runs as written with no context', async ($, on) => {
  const w = world(on, MAC_PROBE)
  const r = await $.tool.call({ tool: 'Bash', command: 'ls -la' })
  expect(w.ran).toEqual(['ls -la'])
  expect(r.context).toBeUndefined()
})

test('the machine is probed once', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  await $.tool.call({ tool: 'Bash', command: 'echo ==' })
  await $.tool.call({ tool: 'Bash', command: 'python x' })
  expect(w.probes).toBe(1)
  expect(w.ran).toEqual(['ls'])
})

test('fails open: a probe that throws rewrites nothing', async ($, on) => {
  const w = world(on, MAC_PROBE, '/bin/zsh', true)
  const r = await $.tool.call({ tool: 'Bash', command: 'echo ====; python a.py' })
  expect(w.ran).toEqual(['echo ====; python a.py'])
  expect(r.context).toBeUndefined()
})

test('Git Bash on Windows: zsh and Mac rules stay off', async ($, on) => {
  const w = world(on, 'CF_OS=MINGW64_NT-10.0\nCF_PY=1\nCF_PY3=1\n', '/usr/bin/bash')
  await $.tool.call({ tool: 'Bash', command: 'echo ====; python a.py; grep -r x --include=*.md .' })
  expect(w.ran).toEqual(['echo ====; python a.py; grep -r x --include=*.md .'])
})

test('Git Bash on Windows, default mode: | clip runs as Set-Clipboard', async ($, on) => {
  const w = world(on, 'CF_OS=MINGW64_NT-10.0-26100\nCF_PY=1\n', '/usr/bin/bash')
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  const r = await $.tool.call({ tool: 'Bash', command: 'echo hi | clip' })
  expect(w.ran).toEqual([`echo hi | ${SET_CLIPBOARD_STDIN}`])
  expect(r.context).toEqual([`command-fixes: rewrote \`clip\` → \`${SET_CLIPBOARD_STDIN}\` before running [gitbash-clip-utf8]`])
})

test('Mac: | clip runs as written', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.tool.call({ tool: 'Bash', command: 'echo hi | clip' })
  expect(w.ran).toEqual(['echo hi | clip'])
})

test('no usable SHELL: nothing probed, nothing rewritten', async ($, on) => {
  const w = world(on, MAC_PROBE, '')
  await $.tool.call({ tool: 'Bash', command: 'echo ====' })
  expect(w.probes).toBe(0)
  expect(w.ran).toEqual(['echo ===='])
})

// The engine's own env on Windows: no SHELL, or a Windows path. Git Bash is probed; System32's bash.exe is WSL.
for (const [name, env, there, want] of [
  ['no SHELL', {}, true, 'C:/Program Files/Git/bin/bash.exe'],
  ['SHELL a Windows path', { SHELL: 'D:\\Git\\bin\\bash.exe' }, false, 'D:/Git/bin/bash.exe'],
  ['SHELL is WSL, no Git Bash', { SHELL: 'C:\\Windows\\System32\\bash.exe' }, false, undefined],
] as [string, Record<string, string>, boolean, string | undefined][])
  test(`Windows, ${name}: ${want ? 'Git Bash is probed and a variable is written out' : 'as written, with no note that names another cause'}`, async ($, on) => {
    const probed: string[] = []
    const ran: string[] = []
    on('env.get', (_, e) => ({ value: ({ OS: 'Windows_NT', ProgramFiles: 'C:\\Program Files', ...env } as Record<string, string>)[e.name] }))
    on('fs.exists', (_, e) => ({ value: there && String(e.path).replace(/\\/g, '/') === 'C:/Program Files/Git/bin/bash.exe' }))
    on('process.run', (_, e: any) => {
      probed.push(String(e.argv[0]).replace(/\\/g, '/'))
      return { value: { exitCode: 0, stdout: 'CF_OS=MINGW64_NT\nCF_PY3=1\nCF_ENV=PATH\n', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
    })
    on('classic.UserPromptSubmit', () => ({}))
    on('tool.call', (_, e: any) => (ran.push(e.command), { result: 'ok' }))
    await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
    const r = await $.tool.call({ tool: 'Bash', command: 'S=/x; ls $S' })
    expect(probed).toEqual(want ? [want] : [])
    expect(ran).toEqual([want ? 'ls /x' : 'S=/x; ls $S'])
    if (!want) expect(r.context).toBeUndefined()
  })

test('Windows with SHELL empty, default mode: | clip still runs as Set-Clipboard, nothing probed', async ($, on) => {
  const w = world(on, '', '', false, 'win32')
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  await $.tool.call({ tool: 'Bash', command: 'echo hi | clip' })
  expect(w.probes).toBe(0)
  expect(w.ran).toEqual([`echo hi | ${SET_CLIPBOARD_STDIN}`])
})

test('destructive commands pass untouched', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.tool.call({ tool: 'Bash', command: 'rm -rf x; echo ====' })
  expect(w.ran).toEqual(['rm -rf x; echo ===='])
})

test('parseProbe reads the markers', () => {
  expect(parseProbe(MAC_PROBE, '/bin/zsh')).toEqual({
    isDarwin: true,
    isWindows: false,
    isZsh: true,
    hasPython: false,
    hasPython3: true,
    isBsdSed: true,
    hasTailscaleCli: false,
    hasTailscaleApp: true,
    exported: new Set(),
  })
  expect(parseProbe('CF_OS=MINGW64_NT-10.0\n', '/usr/bin/bash').isWindows).toBe(true)
  expect(parseProbe('CF_OS=MSYS_NT-10.0\n', '/usr/bin/bash').isWindows).toBe(true)
  expect(parseProbe(MAC_PROBE, '/bin/zsh').isWindows).toBe(false)
  expect(parseProbe('noise from .zshrc\nCF_OS=Darwin\nCF_PY=1\n', '/opt/homebrew/bin/bash').isZsh).toBe(false)
})

test('a double commit across a cd runs as written, with a warning', async ($, on) => {
  const w = world(on, MAC_PROBE)
  const c = 'cd ~/a && git commit -m x && cd ~/b && git commit -m y'
  const r = await $.tool.call({ tool: 'Bash', command: c })
  expect(w.ran).toEqual([c])
  expect(r.context?.[0]).toContain('[two-repo-commit]')
})
test('a bare open on the Mac goes to the configured browser', async ($, on) => {
  withConfig({ brainRoot: '.', browser: { macApp: 'Google Chrome' } })
  const w = world(on, MAC_PROBE)
  const r = await $.tool.call({ tool: 'Bash', command: 'open dist/index.html' })
  expect(w.ran).toEqual([])
  expect(r.deny).toContain('/usr/bin/open -a "Google Chrome" dist/index.html [mac-open-browser]')
})

test('no browser.macApp in the config: a bare open runs as written', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  const r = await $.tool.call({ tool: 'Bash', command: 'open dist/index.html' })
  expect(w.ran).toEqual(['open dist/index.html'])
  expect(r.context).toBeUndefined()
})

test('auto mode: the fix is handed back on Windows too, never rewritten in place', async ($, on) => {
  const w = world(on, 'CF_OS=MINGW64_NT-10.0-26100\nCF_PY=1\n', '/usr/bin/bash')
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const r = await $.tool.call({ tool: 'Bash', command: 'echo hi | clip' })
  expect(w.ran).toEqual([])
  expect(r.deny).toBe(`command-fixes: not run. Send exactly this command instead, nothing else changed: echo hi | ${SET_CLIPBOARD_STDIN} [gitbash-clip-utf8]`)
})

test('Mac in default mode: rewritten in place, with one line of context', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.SessionStart({ source: 'startup', permission_mode: 'default' })
  const r = await $.tool.call({ tool: 'Bash', command: 'echo ====' })
  expect(w.ran).toEqual(["echo '===='"])
  expect(r.deny).toBeUndefined()
  expect(r.context?.[0]).toContain('[zsh-equals-word]')
})

test('a switch to auto mid-session stops in-place rewrites', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'acceptEdits' })
  await $.tool.call({ tool: 'Bash', command: 'echo ====' })
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const r = await $.tool.call({ tool: 'Bash', command: 'echo ====' })
  expect(w.ran).toEqual(["echo '===='"])
  expect(r.deny).toContain("echo '====' [zsh-equals-word]")
})

test('a subagent in auto mode gets the fix handed back while main is in default', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  await $.classic.SubagentStart({ agent_id: 'a1', agent_type: 'fix', permission_mode: 'auto' })
  const r = await $.tool.call({ tool: 'Bash', command: 'echo ====', agentId: 'a1' })
  expect(w.ran).toEqual([])
  expect(r.deny).toContain("echo '===='")
})

test('the probe starts at session start and is not run again by the first Bash call', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.SessionStart({ session_id: 's1', source: 'startup', permission_mode: 'default' })
  for (let i = 0; i < 50; i++) await Promise.resolve() // the probe runs in the background
  expect(w.probes).toBe(1)
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect(w.probes).toBe(1)
  expect(w.ran).toEqual(['ls'])
})

// In auto mode the two allow-rule rewrites are
// skipped, so the command runs as written with no deny and no [setup-prefix] note.
test('auto mode: a one-off variable runs as written, not denied', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const c = 'D=~/Projects/notes/drafts/v; mkdir -p $D && ls $D'
  const r = await $.tool.call({ tool: 'Bash', command: c })
  expect(w.ran).toEqual([c])
  expect(r.deny).toBeUndefined()
  expect(r.context).toBeUndefined()
})

test('auto mode: a for loop runs as written, not denied', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const c = 'for c in a b; do echo $c; done'
  const r = await $.tool.call({ tool: 'Bash', command: c })
  expect(w.ran).toEqual([c])
  expect(r.deny).toBeUndefined()
  expect(r.context).toBeUndefined()
})

test('auto mode: setup that cannot be rewritten gets no [setup-prefix] note', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const c = 'cd ~/p && export PATH=~/n/bin:$PATH && pnpm build'
  const r = await $.tool.call({ tool: 'Bash', command: c })
  expect(w.ran).toEqual([c])
  expect(r.context).toBeUndefined()
})

test('auto mode: a real fix beside a loop is still handed back, with the loop kept', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const r = await $.tool.call({ tool: 'Bash', command: 'for c in a b; do echo $c; done; python a.py' })
  expect(w.ran).toEqual([])
  expect(r.deny).toBe('command-fixes: not run. Send exactly this command instead, nothing else changed: for c in a b; do echo $c; done; python3 a.py [mac-python3]')
})

test('a subagent in auto mode skips the loop rewrite while main in default unrolls it', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  await $.classic.SubagentStart({ agent_id: 'a1', agent_type: 'fix', permission_mode: 'auto' })
  await $.tool.call({ tool: 'Bash', command: 'for c in a b; do echo $c; done', agentId: 'a1' })
  await $.tool.call({ tool: 'Bash', command: 'for c in a b; do echo $c; done' })
  expect(w.ran).toEqual(['for c in a b; do echo $c; done', 'echo a; echo b'])
})

test('mode not yet seen: a one-off variable is still handed back written out', async ($, on) => {
  const w = world(on, MAC_PROBE)
  const r = await $.tool.call({ tool: 'Bash', command: 'D=~/Projects/notes/drafts/v; mkdir -p $D && ls $D' })
  expect(w.ran).toEqual([])
  expect(r.deny).toBe('command-fixes: not run. Send exactly this command instead, nothing else changed: mkdir -p /Users/me/Projects/notes/drafts/v && ls /Users/me/Projects/notes/drafts/v [inline-shell-var]')
})

test('default mode: the loop is unrolled in place', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  const r = await $.tool.call({ tool: 'Bash', command: 'for c in a b; do echo $c; done' })
  expect(w.ran).toEqual(['echo a; echo b'])
  expect(r.context?.[0]).toContain('[unroll-for-loop]')
})

test('setup that cannot be rewritten runs as written, with the reason', async ($, on) => {
  const w = world(on, MAC_PROBE)
  const c = 'cd ~/p && export PATH=~/n/bin:$PATH && pnpm build'
  const r = await $.tool.call({ tool: 'Bash', command: c })
  expect(w.ran).toEqual([c])
  expect(r.context?.[0]).toContain('[setup-prefix]')
})

const SCRATCH = '/private/tmp/claude-501/-Users-me/0a1b/scratchpad'
test('an rm in the scratchpad runs as written, with the scratch-rm note', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const c = `rm -rf ${SCRATCH}/thumbs`
  const r = await $.tool.call({ tool: 'Bash', command: c })
  expect(w.ran).toEqual([c])
  expect(r.deny).toBeUndefined()
  expect(r.context).toEqual([`command-fixes: do not delete in the scratchpad; write each run into a new subfolder (\`mktemp -d "${SCRATCH}/run.XXXX"\`) and leave old ones, and put temp files in the scratchpad, not in repos or home: every rm asks the user [scratch-rm]`])
})

test('an rm of a temp file in a repo gets the note with the scratchpad seen earlier; a brain file gets none', async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.tool.call({ tool: 'Bash', command: `ls ${SCRATCH}` })
  const r = await $.tool.call({ tool: 'Bash', command: 'cd ~/Projects/app && rm ./x.tmp.mjs' })
  expect(r.context?.[0]).toContain(`mktemp -d "${SCRATCH}/run.XXXX"`)
  const b = await $.tool.call({ tool: 'Bash', command: 'rm ~/Projects/notes/knowledge/org/foo.md' })
  expect(b.context).toBeUndefined()
  expect(w.ran).toEqual([`ls ${SCRATCH}`, 'cd ~/Projects/app && rm ./x.tmp.mjs', 'rm ~/Projects/notes/knowledge/org/foo.md'])
})

// ---- brain.config.json: the owner and the rule the note names, and one fire per check
const RM_RULE = 'person/rules/general/agent-lines.md § Agents'
const fires = (w: World) =>
  Object.entries(w.files)
    .filter(([k]) => k.includes('/.pm-brain/mod-fires/'))
    .flatMap(([, v]) => v.trim().split('\n').map(l => JSON.parse(l)))

test('with a config: the scratch-rm note names the owner and its rule, and logs one warn fire', async ($, on) => {
  withConfig({ brainRoot: '.', owner: { name: 'Ana' }, checks: { 'scratch-rm': { rule: RM_RULE } } })
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const c = `rm -rf ${SCRATCH}/thumbs`
  const r = await $.tool.call({ tool: 'Bash', command: c })
  expect(w.ran).toEqual([c])
  expect(r.context?.[0]).toContain(`every rm asks Ana (rule: ${RM_RULE}) [scratch-rm]`)
  expect(fires(w)).toHaveLength(1)
  expect(fires(w)[0]).toMatchObject({ mod: 'command-fixes', check: 'scratch-rm', answer: 'warn', rule: RM_RULE })
})

test('auto mode hand-back: the fix is denied with the command to send, and each rule logs one block fire', async ($, on) => {
  withConfig({ brainRoot: '.', checks: { 'mac-python3': { rule: 'rules/shell.md § Python' } } })
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const r = await $.tool.call({ tool: 'Bash', command: 'echo ====; python a.py' })
  expect(w.ran).toEqual([])
  expect(r.deny).toBe("command-fixes: not run. Send exactly this command instead, nothing else changed: echo '===='; python3 a.py [zsh-equals-word, mac-python3]")
  const log = fires(w)
  expect(log.map(l => [l.check, l.answer])).toEqual([['zsh-equals-word', 'block'], ['mac-python3', 'block']])
  expect(log[0].rule).toBeUndefined()
  expect(log[1].rule).toBe('rules/shell.md § Python')
  // The handed-back command then runs as sent, and logs nothing.
  const again = await $.tool.call({ tool: 'Bash', command: "echo '===='; python3 a.py" })
  expect(again.deny).toBeUndefined()
  expect(w.ran).toEqual(["echo '===='; python3 a.py"])
  expect(fires(w)).toHaveLength(2)
})

test('default mode: an in-place rewrite logs an allow fire', async ($, on) => {
  withConfig({ brainRoot: '.' })
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  await $.tool.call({ tool: 'Bash', command: 'echo ====' })
  expect(w.ran).toEqual(["echo '===='"])
  expect(fires(w).map(l => [l.check, l.answer])).toEqual([['zsh-equals-word', 'allow']])
})

test('Windows scratchpad: an rm there gets the note, as C:/, /c/ and backslash paths', async ($, on) => {
  const w = world(on, 'CF_OS=MINGW64_NT-10.0-26100\nCF_PY=1\n', '/usr/bin/bash')
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'auto' })
  const sp = 'C:/Users/me/AppData/Local/Temp/claude/ab12/0a1b-2c3d/scratchpad'
  const r1 = await $.tool.call({ tool: 'Bash', command: `rm -rf ${sp}/run1` })
  expect(r1.context?.[0]).toContain(`mktemp -d "${sp}/run.XXXX"`)
  const r2 = await $.tool.call({ tool: 'Bash', command: 'rm -rf /c/Users/me/AppData/Local/Temp/claude/ab12/0a1b-2c3d/scratchpad/run1' })
  expect(r2.context?.[0]).toContain('[scratch-rm]')
  const r3 = await $.tool.call({ tool: 'Bash', command: "rm -rf 'C:\\Users\\me\\AppData\\Local\\Temp\\claude\\ab12\\0a1b-2c3d\\scratchpad\\run1'" })
  expect(r3.context?.[0]).toContain(`mktemp -d "${sp}/run.XXXX"`)
  const r4 = await $.tool.call({ tool: 'Bash', command: 'rm C:/Users/me/notes/knowledge/a.md' })
  expect(r4.context).toBeUndefined()
  expect(w.ran).toHaveLength(4)
})

// ---------------------------------------------------------------- options (ported from a mods repo)

test('readSettings: defaults on, every switch read from booleans or text', () => {
  const d = readSettings(undefined)
  expect([d.rewriteInPlace, d.warnTwoRepoCommit, d.fireLog, d.disabled.size, d.rules.length]).toEqual([true, true, true, 0, RULES.length])
  expect([...d.setupRules]).toEqual([...SETUP_RULES])
  const o = readSettings({ disabledRules: ' zsh-equals-word, unroll-for-loop ', rewriteInPlace: 'off', warnTwoRepoCommit: false, fire_log: 'no' })
  expect([o.rewriteInPlace, o.warnTwoRepoCommit, o.fireLog]).toEqual([false, false, false])
  expect(o.rules.map(r => r.name)).not.toContain('zsh-equals-word')
  expect(o.rules).toHaveLength(RULES.length - 1)
  expect([...o.setupRules]).toEqual(['inline-shell-var'])
})

test('disabledRules: a turned-off rule is not applied, the others still are', { options: { disabledRules: ['zsh-equals-word'] } }, async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  const r = await $.tool.call({ tool: 'Bash', command: 'echo ====; python a.py' })
  expect(w.ran).toEqual(['echo ====; python3 a.py'])
  expect(r.context?.[0]).toContain('[mac-python3]')
})

test('disabledRules: a setup rewrite and a note tag can be turned off', { options: { disabledRules: ['unroll-for-loop', 'scratch-rm'] } }, async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  const loop = 'for c in a b; do echo $c; done'
  const r = await $.tool.call({ tool: 'Bash', command: loop })
  expect(w.ran).toEqual([loop])
  expect(r.context?.[0]).toContain('[setup-prefix]')
  const rm = `rm -rf ${SCRATCH}/thumbs`
  const r2 = await $.tool.call({ tool: 'Bash', command: rm })
  expect(r2.context).toBeUndefined()
})

test('rewriteInPlace off: the fix is handed back even in default mode', { options: { rewriteInPlace: false } }, async ($, on) => {
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  const r = await $.tool.call({ tool: 'Bash', command: 'echo ====' })
  expect(w.ran).toEqual([])
  expect(r.deny).toContain("echo '====' [zsh-equals-word]")
})

test('warnTwoRepoCommit off: a double commit across a cd runs with no note', { options: { warnTwoRepoCommit: false } }, async ($, on) => {
  const w = world(on, MAC_PROBE)
  const c = 'cd ~/a && git commit -m x && cd ~/b && git commit -m y'
  const r = await $.tool.call({ tool: 'Bash', command: c })
  expect(w.ran).toEqual([c])
  expect(r.context).toBeUndefined()
})

test('fire_log off: a rewrite logs no fire', { options: { fire_log: false } }, async ($, on) => {
  withConfig({ brainRoot: '.' })
  const w = world(on, MAC_PROBE)
  await $.classic.UserPromptSubmit({ prompt: 'go', permission_mode: 'default' })
  await $.tool.call({ tool: 'Bash', command: 'echo ====' })
  expect(w.ran).toEqual(["echo '===='"])
  expect(fires(w)).toEqual([])
})
