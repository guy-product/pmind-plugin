import type { On } from 'claude-code'
import type { Engine } from 'claude-code/testing'
import { expect, mock } from 'claude-code/testing'
import { test } from './fixture'

import { askRuleHit, askRulesOf, patternOf, recordPrompt } from '../hooks/permission-log'
import { resetConfigCache } from '../hooks/shared/brain-config'
import { FIXTURE } from './fixture'
import { useConfig } from '../hooks/data'

useConfig(FIXTURE)

// A fake home: every file lives in `files`, so the live ~/.claude/settings.json is never read or written.
const HOME = '/Users/you'
const LOG = `${HOME}/.claude/permission-watch/log.jsonl`
const SETTINGS = `${HOME}/.claude/settings.json`
// The Windows test engine hands fs handlers native paths; compare drive-less with forward slashes.
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

type World = { files: Record<string, string>; writes: string[]; decide?: boolean }

const world = (on: On, files: Record<string, string> = {}): World => {
  const w: World = { files: { ...files }, writes: [] }
  mock.env(on, { HOME })
  mock.clock(on)
  on('fs.read', (_, e) => {
    const path = norm(e.path)
    if (!path.startsWith(HOME)) throw new Error(`read outside the fake home: ${path}`)
    const text = w.files[path]
    if (text === undefined) throw new Error('ENOENT')
    return { value: text }
  })
  on('fs.write', (_, e) => {
    const path = norm(e.path)
    if (!path.startsWith(HOME)) throw new Error(`write outside the fake home: ${path}`)
    w.files[path] = e.text
    w.writes.push(path)
    return { value: undefined }
  })
  // No decision: the dialog Robin sees. With decide set, the hooks beneath allow it.
  on('classic.PermissionRequest', () => (w.decide ? { decision: { behavior: 'allow' as const } } : {}))
  on('classic.UserPromptSubmit', () => ({}))
  return w
}

const ask = ($: Engine, tool_name: string, tool_input: unknown, session_id = 's1', agent_id?: string) =>
  $.classic.PermissionRequest({ session_id, tool_name, tool_input, ...(agent_id ? { agent_id } : {}) })

const logLines = (w: World) => (w.files[LOG] ?? '').trim().split('\n').filter(Boolean).map(l => JSON.parse(l))
const allow = (w: World): string[] => JSON.parse(w.files[SETTINGS] ?? '{}').permissions?.allow ?? []

test('pattern normalization', () => {
  expect(patternOf('Bash', { command: 'git push origin main' })).toBe('Bash(git push:*)')
  expect(patternOf('Bash', { command: 'git -C /x status' })).toBe('Bash(git -C /x status:*)')
  expect(patternOf('Bash', { command: '/Applications/Termtool.app/Contents/Resources/bin/termtool set-status x' }))
    .toBe('Bash(/Applications/Termtool.app/Contents/Resources/bin/termtool:*)')
  expect(patternOf('Bash', { command: 'ls -la /tmp' })).toBe('Bash(ls:*)')
  expect(patternOf('Bash', { command: 'cd /repo && npm run build' })).toBe('Bash(npm run:*)')
  expect(patternOf('Bash', { command: 'FOO=1 BAR=2 python3 x.py' })).toBe('Bash(FOO=1 BAR=2 python3 x.py)')
  expect(patternOf('Bash', { command: 'rm -rf build' })).toBe('Bash(rm:*)')
  expect(patternOf('WebFetch', { url: 'https://Docs.Example.com/a?b=1' })).toBe('WebFetch(domain:docs.example.com)')
  expect(patternOf('mcp__claude_ai_Slack__slack_read_channel', {})).toBe('mcp__claude_ai_Slack__slack_read_channel')
  expect(patternOf('Write', { file_path: '/x' })).toBe('Write')
})

test('the prompt itself is passed through untouched', async ($, on) => {
  world(on)
  // A dialog the decider keeps for the owner (a delete) goes to what lies beneath, untouched.
  const r = await ask($, 'Bash', { command: 'rm a.txt' })
  expect(r.decision).toBeUndefined()
})

test('PowerShell prompts get a prefix rule, never the bare tool', () => {
  expect(patternOf('PowerShell', { command: 'Get-ChildItem C:/x' })).toBe('PowerShell(Get-ChildItem:*)')
  expect(patternOf('PowerShell', { command: 'Set-Location E:/repos; git status' })).toBe('PowerShell(git status:*)')
  expect(patternOf('PowerShell', { command: '' })).toBe('PowerShell')
})

const SP1 = '/private/tmp/claude-501/-Users-robin/11111111-1111-4111-8111-111111111111/scratchpad'
const SP2 = '/private/tmp/claude-501/-Users-robin/22222222-2222-4222-8222-222222222222/scratchpad'

test('setup segments are skipped: the rule comes from the real command', () => {
  expect(patternOf('Bash', { command: `S=${SP1}; mkdir -p $S/x` })).toBe('Bash(mkdir:*)')
  expect(patternOf('Bash', { command: `S=${SP1} && ls -la $S` })).toBe('Bash(ls:*)')
  expect(patternOf('Bash', { command: 'D=$(mktemp -d); mkdir -p $D/hooks $D/tests' })).toBe('Bash(mkdir:*)')
  expect(patternOf('Bash', { command: 'set -e; B=~/Projects/x; BK=~/.claude/backups/y; cp -R a "$BK"' })).toBe('Bash(cp:*)')
  expect(patternOf('Bash', { command: 'cd ~/p && export PATH=~/n/bin:$PATH && pnpm run build' })).toBe('Bash(pnpm run:*)')
  expect(patternOf('Bash', { command: 'TK=~/Projects/acme-app; git -C $TK fetch -q origin' })).toBe('Bash(git -C $TK fetch -q origin)')
  expect(patternOf('Bash', { command: 'f="a b.md"; cat "$f"' })).toBe('Bash(cat:*)')
  // A variable set in front of a command is part of what runs, so it stays in the rule.
  expect(patternOf('Bash', { command: 'FOO=1 python3 x.py' })).toBe('Bash(FOO=1 python3 x.py)')
})

// [command, rule]
const BASH: [string, string][] = [
  ['# Build the project\nnpm run build', 'Bash(npm run:*)'],
  ['npm test # then rm -rf dist', 'Bash(npm test:*)'],
  ['ls -la && npm publish', 'Bash(npm publish:*)'],
  ['for f in a b; do rm $f; done', 'Bash(rm:*)'],
  ['for ((i=0;i<3;i++)); do foo $i; done', 'Bash(foo:*)'],
  ['while read -r l; do curl $l; done < urls', 'Bash(curl:*)'],
  ['if [ -f x ]; then rm x; fi', 'Bash(rm:*)'],
  ['if [[ -f x && -f y ]]; then foo; fi', 'Bash(foo:*)'],
  ['case $1 in a) foo;; b) ls;; esac', 'Bash(foo:*)'],
  ['mkdir -p t && npm run build && rm -r t', 'Bash(rm:*)'],
  ['npm install && npm publish | tail -5', 'Bash(npm publish:*)'],
  ['timeout 60 npm test', 'Bash(npm test:*)'],
  ['ls && sudo -u me rm x', 'Bash(sudo -u me rm:*)'],
  ['ls | xargs rm', 'Bash(rm:*)'],
  ['ls | xargs -n1 rm', 'Bash(xargs -n1 rm:*)'],
  ['ls && find build -type f -delete', 'Bash(find build -type f -delete)'],
  // Text that is not a command never names a riskier rule than the command that ran.
  ['git commit -m "a; rm b && npm publish"', 'Bash(git commit:*)'],
  ["echo 'x | rm y'", 'Bash(echo:*)'],
  ['cat > a.md <<EOF\nrm x\nEOF', 'Bash(cat:*)'],
  // Never a rule that lets everything through.
  ['S=/tmp/x', 'Bash(S=/tmp/x)'],
  // git's own options stay in the rule, as written; one that can name a program needs the exact text.
  ['git -C "/my repo" status -s', 'Bash(git -C "/my repo" status -s)'],
  ['git --no-pager -C /x log -3', 'Bash(git --no-pager -C /x log:*)'],
  ['git -C /x push origin main && git status', 'Bash(git -C /x push:*)'],
  ["git -c alias.x='!sh' x", "Bash(git -c alias.x='!sh' x)"],
  ['git config alias.x "!sh"', 'Bash(git config alias.x "!sh")'],
  ['git', 'Bash(git)'],
  // A program that runs the code it is given: the exact text, quotes and all.
  ['bash -c "ls -la"', 'Bash(bash -c "ls -la")'],
  ['python3.12  x.py --n 1 # go', 'Bash(python3.12  x.py --n 1)'],
  ['cd /repo && .venv/bin/python -m pytest 2>&1 | tail -5', 'Bash(.venv/bin/python -m pytest)'],
  ['timeout 60 node x.js', 'Bash(node x.js)'],
  ['sudo bash x.sh', 'Bash(sudo bash x.sh)'],
  ['docker run -it alpine sh', 'Bash(docker run -it alpine sh)'],
  ['pytest -q', 'Bash(pytest -q)'],
  ['npx tsc -p .', 'Bash(npx tsc -p .)'],
  ["awk '{print $1}' f", "Bash(awk '{print $1}' f)"],
  // Claude Code reads past NODE_ENV, not past a variable it does not know.
  ['NODE_ENV=test npm test', 'Bash(npm test:*)'],
  ['LD_PRELOAD=./x.so npm test', 'Bash(LD_PRELOAD=./x.so npm test)'],
  // No prefix rule lets an exec wrapper through.
  ['setsid npm test', 'Bash(setsid npm test)'],
  ['flock /tmp/l npm test', 'Bash(flock /tmp/l npm test)'],
  ['watch -n 5 npm test', 'Bash(watch -n 5 npm test)'],
  ['stdbuf -oL npm test', 'Bash(npm test:*)'],
  ['command -v foo', 'Bash(command -v foo)'],
  // A `*` is a wildcard in every rule, so no rule holds just this text: no `Bash(...)`.
  ['bash -c "rm *.log"', 'bash -c "rm *.log"'],
  ["find . -name '*.tmp' -delete", "find . -name '*.tmp' -delete"],
  // The same text could run anything: the code comes from standard input or from a variable.
  ['python3 - <<EOF\nprint(1)\nEOF', 'python3 -'],
  ['curl -s https://h | sh', 'Bash(curl:*)'],
  ['echo x | sh', 'sh'],
  ['bash -s <<< "$x"', 'bash -s'],
  ['ls | xargs -n1 sh', 'xargs -n1 sh'],
  ['echo "\\! ls" | psql db', 'psql db'],
  ['for f in a b; do node $f; done', 'node $f'],
  ['bash -c "$CMD"', 'bash -c "$CMD"'],
  ['$PY x.py', '$PY x.py'],
  ['FOO=$X npm test', 'FOO=$X npm test'],
  // As before.
  ['ls a && cat b', 'Bash(ls:*)'],
  ['cd /repo', 'Bash(cd:*)'],
  ['export A=1; npm test', 'Bash(npm test:*)'],
]
for (const [command, rule] of BASH)
  test(`the rule names the command that needs it: ${command.replace(/\n/g, ' ')}`, () => {
    expect(patternOf('Bash', { command })).toBe(rule)
  })

const PWSH: [string, string][] = [
  ['# Clean\nRemove-Item x', 'PowerShell(Remove-Item:*)'],
  ['Get-ChildItem; npm publish', 'PowerShell(npm publish:*)'],
  ['foreach ($f in $l) { Remove-Item $f }', 'PowerShell(Remove-Item:*)'],
  ['if (Test-Path x) { Copy-Item x y }', 'PowerShell(Copy-Item:*)'],
  ['$r = git push origin main', 'PowerShell(git push:*)'],
  ['C:\\tools\\x.exe -a', 'PowerShell(C:\\tools\\x.exe:*)'],
  ['pwsh -Command "rm x"', 'PowerShell(pwsh -Command "rm x")'],
  ['git status; python C:\\x\\a.py', 'PowerShell(python C:\\x\\a.py)'],
  ['iex "npm test"', 'PowerShell(iex "npm test")'],
  ['git -C C:\\repo status', 'PowerShell(git -C C:\\repo status:*)'],
  ['Write-Output "a; Remove-Item b"', 'PowerShell(Write-Output:*)'],
]
for (const [command, rule] of PWSH)
  test(`PowerShell, the same: ${command.replace(/\n/g, ' ')}`, () => {
    expect(patternOf('PowerShell', { command })).toBe(rule)
  })

test('a rule never holds a secret set in front of a command', () => {
  expect(patternOf('Bash', { command: 'GH_TOKEN=ghp_s3cret gh pr list' })).toBe('GH_TOKEN=... gh pr list')
  expect(patternOf('Bash', { command: 'API_KEY="a s3cret" python3 x.py' })).toBe('API_KEY=... python3 x.py')
  expect(patternOf('Bash', { command: "export DB_PASSWORD='s3cret'" })).not.toContain('s3cret')
  expect(patternOf('PowerShell', { command: '$env:GH_TOKEN=ghp_s3cret; git status' })).toBe('PowerShell(git status:*)')
  expect(patternOf('PowerShell', { command: '$env:GH_TOKEN="ghp_s3cret"; git status' })).toBe('PowerShell(git status:*)')
})

// recordPrompt itself, since the decider answers most dialogs before one is logged. `settings`: by path.
async function logged(command: string, settings: Record<string, unknown>, cwd?: string) {
  const files: Record<string, string> = Object.fromEntries(Object.entries(settings).map(([p, permissions]) => [p, JSON.stringify({ permissions })]))
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) },
    session: { info: async () => ({ platform: 'linux' }), cwd: async () => cwd },
    clock: { now: async () => 0 },
    fs: {
      read: async (p: string) => {
        const text = files[norm(p)]
        if (text === undefined) throw new Error('ENOENT')
        return text
      },
      exists: async (p: string) => norm(p) in files,
      write: async (p: string, text: string) => void (files[norm(p)] = text),
    },
  }
  resetConfigCache()
  try {
    await recordPrompt($ as never, { session_id: 's', tool_name: 'Bash', tool_input: { command } })
  } finally {
    resetConfigCache()
  }
  const { pattern, detail } = JSON.parse(files[LOG] ?? '{}')
  return [pattern, detail]
}

test('a command the settings already allow is not logged as the one that prompts', async () => {
  const s = { [SETTINGS]: { allow: ['Bash(rm *)', 'Bash(bash -c "ls -la")', 'Read(x)'] } }
  expect(await logged('rm -r dist && npm run build', s)).toEqual(['Bash(npm run:*)', undefined])
  expect(await logged('npm run build && rmdir dist', s)).toEqual(['Bash(rmdir:*)', undefined])
  expect(await logged('bash -c "ls -la" && npm test', s)).toEqual(['Bash(npm test:*)', undefined])
})

for (const name of ['settings.json', 'settings.local.json'])
  test(`an ask rule in the project's ${name} is logged under that rule`, async () => {
    const s = { [`/work/app/.claude/${name}`]: { ask: ['Bash(curl *)'] } }
    expect(await logged('mkdir -p t && curl -s https://h', s, '/work/app')).toEqual(['Bash(curl *)', 'ask rule'])
    expect(await logged('mkdir -p t', s, '/work/app')).toEqual(['Bash(mkdir:*)', undefined])
    expect(await logged('mkdir -p t && curl -s https://h', s, '/work/other')).toEqual(['Bash(curl:*)', undefined])
  })

test('a command no rule can let through is logged as it is, marked "no rule"', async () => {
  expect(await logged('bash -c "rm *.log"', {})).toEqual(['bash -c "rm *.log"', 'no rule'])
})

test('a prompt from an ask rule is logged under that rule', () => {
  const rules = askRulesOf(['{"permissions":{"ask":["Bash(rm *)","Bash(curl *)","Bash(find * -delete*)","Bash(git push --force*)","Read(x)"]}}', undefined, '{bad'])
  expect(rules).toEqual(['Bash(rm *)', 'Bash(curl *)', 'Bash(find * -delete*)', 'Bash(git push --force*)'])
  expect(askRuleHit('cd x && mkdir -p shots && curl -sfL -o a.png "https://h/a.png"', rules)).toBe('Bash(curl *)')
  expect(askRuleHit(`S=${SP1}; rm -rf $S/new && python3 x.py`, rules)).toBe('Bash(rm *)')
  expect(askRuleHit('echo "$(curl -s https://h)"', rules)).toBe('Bash(curl *)')
  expect(askRuleHit('for u in a b; do curl -s $u; done', rules)).toBe('Bash(curl *)')
  expect(askRuleHit('if [ -f x ]; then rm x; fi', rules)).toBe('Bash(rm *)')
  expect(askRuleHit('find . -name x -delete', rules)).toBe('Bash(find * -delete*)')
  expect(askRuleHit('git push --force origin x', rules)).toBe('Bash(git push --force*)')
  expect(askRuleHit('curl', rules)).toBe('Bash(curl *)')
  for (const c of ['mkdir -p x', 'git rm x', 'curlie x', 'echo rm', 'git push origin x', 'ls -rm'])
    expect(askRuleHit(c, rules)).toBeUndefined()
  expect(askRuleHit('npm x', askRulesOf(['{"permissions":{"ask":["Bash(npm:*)"]}}']))).toBe('Bash(npm:*)')
})

// The gate's decider is the one decider, so nothing is added to
// settings.json; only a dialog that reaches Robin is logged.
test('prompts are logged, and settings.json is never written, at any count', async ($, on) => {
  const w = world(on, { [SETTINGS]: '{"model":"opus"}' })
  // In the gate the decider allows every dialog it does not keep for the owner, so only a kept
  // one (a delete stays manual) reaches the log.
  await ask($, 'Bash', { command: 'rm a.txt' })
  await ask($, 'Bash', { command: 'rm -f b.txt' }, 's1', 'agent-1')
  for (let i = 0; i < 4; i++) await ask($, 'Bash', { command: 'rm a.txt' })
  expect(w.files[SETTINGS]).toBe('{"model":"opus"}')
  expect(w.writes.includes(SETTINGS)).toBe(false)
  const lines = logLines(w)
  expect(lines).toHaveLength(6)
  expect(lines.every(l => l.kind === 'prompt' && l.pattern === 'Bash(rm:*)')).toBe(true)
  expect(lines[1].agent).toBe('agent-1')
  expect(lines[0].tool).toBe('Bash')
  expect(lines[0].session).toBe('s1')
  expect(typeof lines[0].date).toBe('string')
})

test('a dialog the hooks beneath decided is not logged: it never reached Robin', async ($, on) => {
  const w = world(on)
  w.decide = true
  const r = await ask($, 'Bash', { command: 'ls' })
  expect(r.decision?.behavior).toBe('allow')
  expect(w.files[LOG]).toBeUndefined()
})

test('ask-rule prompts are logged under the ask rule', async ($, on) => {
  const w = world(on, { [SETTINGS]: JSON.stringify({ permissions: { allow: [], ask: ['Bash(curl *)', 'Bash(rm *)'] } }) })
  // A delete in the command keeps the dialog for the owner (the decider), so it reaches the log.
  await ask($, 'Bash', { command: `d=${SP2}; mkdir -p $d/t && cd $d/t && curl -s -o a.png "https://h/1" && rm -f old.png` })
  const lines = logLines(w)
  expect(lines).toHaveLength(1)
  expect(lines.every(l => l.kind === 'prompt' && l.pattern === 'Bash(curl *)' && l.detail === 'ask rule')).toBe(true)
  expect(allow(w)).toEqual([])
})

test('a log that is there but cannot be read is not overwritten', async ($, on) => {
  const w = world(on)
  const written: string[] = []
  Object.defineProperty(w.files, LOG, {
    get: () => {
      throw new Error('EBUSY')
    },
    set: (text: string) => void written.push(text),
  })
  on('fs.exists', (_, e) => ({ value: norm(e.path) in w.files }))
  await ask($, 'Bash', { command: 'ls -la /tmp' })
  expect(written).toEqual([])
})

test('PowerShell assignments are setup: the pattern names the command and holds no value', () => {
  const p = (command: string) => patternOf('PowerShell', { command })
  expect(p('$env:GH_TOKEN="ghp_s3cret"; git push --force origin main')).toBe('PowerShell(git push:*)')
  expect(p("$env:GH_TOKEN = 'ghp s3cret'; git push")).toBe('PowerShell(git push:*)')
  expect(p('$env:GH_TOKEN=ghp_s3cret; git push')).toBe('PowerShell(git push:*)')
  expect(p('$out = git push origin main')).toBe('PowerShell(git push:*)')
  expect(p('$env:GH_TOKEN="ghp_s3cret"')).not.toContain('s3cret')
  expect(askRuleHit('$x="1"; git push', ['PowerShell(git push:*)'])).toBe('PowerShell(git push:*)')
})

test('the log goes to the Windows home when HOME is another folder', async () => {
  const seen: string[] = []
  const env: Record<string, string> = { HOME: 'D:/home', USERPROFILE: 'C:\\Users\\you', OS: 'Windows_NT' }
  resetConfigCache()
  try {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    await recordPrompt({ env: { get: async (n: string) => env[n] }, session: { info: async () => ({ platform: 'windows' }) }, clock: { now: async () => 0 }, fs: { read: async () => '', write: async (p: string) => void seen.push(p) } } as any, { session_id: 's', tool_name: 'Bash', tool_input: { command: 'rm x' } })
  } finally {
    resetConfigCache()
  }
  expect(seen).toEqual(['C:/Users/you/.claude/permission-watch/log.jsonl'])
})
