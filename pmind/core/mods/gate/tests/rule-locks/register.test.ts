import { expect } from 'claude-code/testing'
import { testAnywhere as test } from '../fixture'
import type { On } from 'claude-code'
import { lockPreToolUse } from '../../hooks/rule-locks/register'
import { hardBlocksPreToolUse } from '../../hooks/rule-locks/hard-blocks'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'
import { resetConfigCache } from '../../hooks/shared/brain-config'

useConfig(FIXTURE)

// The hooks registered here sit beneath the plugin and stand for the engine.
// Each lock gets a blocked case and a near miss that passes.

const HOME = '/Users/user'
const CODE = `${HOME}/Projects/acme-app`
const BRAIN = `${HOME}/Projects/team-brain`

type Opts = {
  cwd?: string
  files?: Record<string, string>
  failCwd?: boolean
  prompt?: 'allow' | 'deny'
  // More environment, beside HOME (OS, PM_BRAIN_STAGING_ROOT).
  env?: Record<string, string>
}

// A verdict from the guards merged in from open-guards (guards.ts): its rule tags, or its
// fail-closed line. No rule-locks row uses these tags.
const GUARD_VERDICT = /^rule-locks( \[(open-files|stale-tree-read|self-private|commit-cite|resume-session)\]|: a guard check failed)/

function engine(on: On, o: Opts = {}) {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : o.env?.[String(e.name)] }))
  on('process.run', () => {
    throw new Error('no process runs in these tests')
  })
  on('session.cwd', () => {
    if (o.failCwd) throw new Error('no cwd')
    return { value: o.cwd ?? BRAIN }
  })
  // The engine hands fs.read and fs.exists native paths (D:\Users\you on
  // Windows), so compare with slashes and no drive letter.
  const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')
  const byPath = new Map(Object.entries(o.files ?? {}).map(([p, text]) => [norm(p), text]))
  on('fs.read', (_, e) => {
    const text = byPath.get(norm(String(e.path)))
    if (text === undefined) throw new Error('ENOENT')
    return { value: text }
  })
  const have = new Set(byPath.keys())
  on('fs.exists', (_, e) => ({ value: have.has(norm(String(e.path))) }))
  // Pass the verdict through, so PreToolUse's ask reaches the permission
  // request the way a session's dialog would get it. `asks` keeps each ask's
  // reason; `prompts` counts the dialogs Robin would see.
  const asks: string[] = []
  let prompts = 0
  on('tool.check', async (_, e, next) => {
    const v = await next(e)
    // open-guards runs in this plugin; its verdicts pass here, uncounted, so
    // these tests check rule-locks' own.
    if (GUARD_VERDICT.test(String((v as { reason?: unknown }).reason ?? ''))) return { decision: 'allow' } as never
    if (v.decision === 'ask') asks.push(String((v as { reason?: unknown }).reason ?? ''))
    return v
  })
  on('classic.PermissionRequest', () => {
    prompts++
    return { decision: { behavior: o.prompt ?? 'deny', message: 'Robin said no' } }
  })
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { asked: asks, prompts: () => prompts, ran: () => ran }
}

// Shorthands: a call that must be denied, asked, or pass untouched.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = { tool: { call: (a: any) => Promise<{ isError?: boolean; text?: string }> } }
async function denied($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>, rule: string) {
  const r = await $.tool.call(a)
  expect(r.isError).toBe(true)
  expect(r.text).toContain(`rule-locks [${rule}]`)
  expect(eng.asked).toHaveLength(0)
  expect(eng.ran()).toBe(0)
}
async function asked($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>, rule: string) {
  const r = await $.tool.call(a)
  expect(eng.asked).toHaveLength(1)
  expect(eng.asked[0]).toContain(`rule-locks [${rule}]`)
  expect(eng.prompts()).toBe(1)
  expect(r.isError).toBe(true) // the prompt said no
  expect(eng.ran()).toBe(0)
}
async function passes($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>) {
  const r = await $.tool.call(a)
  // open-guards runs beneath rule-locks in this plugin and denies some of these
  // calls itself (a stale Acme tree read, a brain search with no self/ exclude). rule-locks is
  // outermost, so a rule-locks deny would come first: a guard deny (GUARD_VERDICT) means the locks passed it.
  if (r.isError && GUARD_VERDICT.test(r.text ?? '')) {
    expect(eng.asked).toHaveLength(0)
    return
  }
  expect(r.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(0)
  expect(eng.ran()).toBe(1)
}

// A warn row (hard blocks only for sends, writes and private files):
// the hook itself returns no deny and carries the rule as additionalContext (the test engine does
// not carry that to the tool result), and the whole call runs once any ask from another row is
// allowed.
function hookWith(o: Opts = {}) {
  const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')
  const byPath = new Map(Object.entries(o.files ?? {}).map(([p, text]) => [norm(p), text]))
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : o.env?.[n]) },
    session: { cwd: async () => o.cwd ?? BRAIN },
    fs: {
      read: async (p: string) => {
        const text = byPath.get(norm(String(p)))
        if (text === undefined) throw new Error('ENOENT')
        return text
      },
      exists: async (p: string) => byPath.has(norm(String(p))),
    },
    process: {
      run: async () => {
        throw new Error('no process runs in these tests')
      },
    },
  }
  return (e: Record<string, unknown>) =>
    lockPreToolUse($ as never, e as never, (async () => ({})) as never) as unknown as Promise<{ deny?: string; ask?: string; additionalContext?: string[] }>
}
async function warned($: T, on: On, a: Record<string, unknown>, rule: string, o: Opts = {}, says?: string) {
  const h = await hookWith(o)(a)
  expect(h.deny).toBeUndefined()
  const text = (h.additionalContext ?? []).join('\n')
  expect(text).toContain(`rule-locks [${rule}]`)
  if (says) expect(text).toContain(says)
  expect(text).not.toContain('\u2014')
  const eng = engine(on, { ...o, prompt: 'allow' })
  const r = await $.tool.call(a)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
}

// Sends ----------------------------------------------------------

// The brain never sends in Slack, so a Slack write is
// denied, not asked.
test('a Slack send is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Slack__slack_send_message', channel_id: 'D1', message: 'hi' }, 'rules/operating § Off-limits')
})
test('a Slack send is denied even when Robin would approve a prompt', async ($, on) => {
  const eng = engine(on, { prompt: 'allow' })
  const r = await $.tool.call({ tool: 'mcp__plugin_product-management_slack__slack_schedule_message', channel_id: 'C1', message: 'x' })
  expect(eng.asked).toHaveLength(0)
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
})
test('a Slack draft passes', async ($, on) => {
  await passes($, engine(on), { tool: 'mcp__claude_ai_Slack__slack_send_message_draft', channel_id: 'D1', message: 'hi' })
})
test('a Slack canvas update is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Slack__slack_update_canvas', canvas_id: 'F1', content: 'x' }, 'rules/operating § Off-limits')
})
test('an ask yields to a deny beneath it', async ($, on) => {
  const eng = engine(on)
  on('classic.PreToolUse', () => ({ deny: 'beneath: artifact gate' }))
  const r = await $.tool.call({ tool: 'Artifact', file_path: '/work/page.html' })
  expect(r.isError).toBe(true)
  expect(r.text).toContain('beneath: artifact gate')
  expect(eng.asked).toHaveLength(0)
})
test('an ask outranks an allow beneath it', async ($, on) => {
  const eng = engine(on)
  on('classic.PreToolUse', () => ({ allow: true }))
  await asked($, eng, { tool: 'mcp__claude_ai_Linear__save_comment', issueId: 'ENG-1', body: 'x' }, 'CLAUDE § Never store or send')
})
test('a ticket comment asks; a ticket read passes', async ($, on) => {
  const eng = engine(on)
  await asked($, eng, { tool: 'mcp__claude_ai_Linear__save_comment', issueId: 'ENG-1', body: 'x' }, 'CLAUDE § Never store or send')
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Linear__get_issue', id: 'ENG-1' })
  expect(r.isError).toBeUndefined()
})
test('an Artifact publish asks', async ($, on) => {
  await asked($, engine(on), { tool: 'Artifact', file_path: '/work/page.html' }, 'CLAUDE § Never store or send')
})
test('a first publish of a new page asks', async ($, on) => {
  const eng = engine(on)
  await asked($, eng, { tool: 'mcp__claude-artifacts__publish_version', title: 'Plan', content: '<!DOCTYPE html>' }, 'CLAUDE § Never store or send')
  expect(eng.asked[0]).toContain('first publish: publish_version with no slug makes a new page')
})
test('a republish to a page that exists passes', async ($, on) => {
  await passes($, engine(on), { tool: 'mcp__claude-artifacts__publish_version', slug: 'abc', base_version: 'v1', content: '<!DOCTYPE html>' })
})
test('create_from_type asks: it makes a new page', async ($, on) => {
  await asked($, engine(on), { tool: 'mcp__claude-artifacts__create_from_type', slug: 'type-1' }, 'CLAUDE § Never store or send')
})
test('an Artifact read passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Artifact', action: 'read', url: 'https://claude.ai/artifact/x' })
})
test('a calendar invite asks; a calendar read passes', async ($, on) => {
  const eng = engine(on)
  await asked($, eng, { tool: 'mcp__claude_ai_Google_Calendar__create_event', summary: 'x' }, 'CLAUDE § Never store or send')
  const r = await $.tool.call({ tool: 'mcp__claude_ai_Google_Calendar__list_events' })
  expect(r.isError).toBeUndefined()
})

// rules/general/gmail.md ---------------------------------------------------

test('a Gmail send is denied, not asked', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Gmail__send_message', to: 'a@b.c', body: 'x' }, 'rules/general/gmail.md')
})
test('a Gmail archive is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Gmail__unlabel_thread', thread_id: 't', labels: ['INBOX'] }, 'rules/general/gmail.md')
})
test('a Gmail draft passes', async ($, on) => {
  await passes($, engine(on), { tool: 'mcp__claude_ai_Gmail__create_draft', to: 'a@b.c', body: 'x' })
})
test('a Gmail search passes', async ($, on) => {
  await passes($, engine(on), { tool: 'mcp__claude_ai_Gmail__search_threads', query: 'in:inbox' })
})

// rules/general/code-repos.md ---------------------------------------------------

test('a Write into the Acme repo is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Write', file_path: `${CODE}/app/x.py`, content: 'x' }, 'rules/general/code-repos.md')
})
test('an Edit through .. into the Acme repo is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Edit', file_path: `${BRAIN}/../acme-app/README.md`, old_string: 'a', new_string: 'b' }, 'rules/general/code-repos.md')
})
test('a Write into acme-app-wiki (a sibling, not the repo) passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Write', file_path: `${HOME}/Projects/acme-app-wiki/x.md`, content: 'x' })
})

const engBashDenied = [
  `cd ~/Projects/acme-app && git commit -am wip`,
  `git -C ${CODE} checkout -b mine`,
  `git -C ~/Projects/acme-app push origin main`,
  `git -C $HOME/Projects/acme-app reset --hard origin/main`,
  `git -C ~/Projects/acme-app pull`,
  `git -C ~/Projects/acme-app worktree add /tmp/wt`,
  `rm -rf ~/Projects/acme-app/node_modules`,
  `mv ${CODE}/a ${CODE}/b`,
  `echo hi > ~/Projects/acme-app/notes.txt`,
  `cd ~/Projects/acme-app; git log --oneline > out.txt`,
  `cp /tmp/x.py ~/Projects/acme-app/app/`,
  `sed -i '' 's/a/b/' ${CODE}/app/x.py`,
  `cd ~/Projects/acme-app && make test`,
  `bash -c "cd ~/Projects/acme-app && git stash"`,
  `ls | xargs rm -f ~/Projects/acme-app/tmp`,
]
for (const command of engBashDenied)
  test(`Bash denied: ${command}`, async ($, on) => {
    await denied($, engine(on), { tool: 'Bash', command }, 'rules/general/code-repos.md')
  })

const engBashPasses = [
  `git -C ~/Projects/acme-app log --oneline -5`,
  `git -C ~/Projects/acme-app show origin/main:README.md > /tmp/readme.md`,
  `git -C ~/Projects/acme-app grep -n owner origin/main -- app | head`,
  `git -C ~/Projects/acme-app fetch origin`,
  `cd ~/Projects/acme-app && git branch -a --contains abc123`,
  `cp ~/Projects/acme-app/README.md /tmp/`,
  `cat ~/Projects/acme-app/README.md | grep -i owner > /tmp/hits.txt`,
  `cd ~/Projects/team-brain && git commit -m save -- notes/a.md`,
  `cat > /tmp/note.md <<'EOF'\nrm -rf ~/Projects/acme-app\ngit -C ~/Projects/acme-app push\nEOF`,
  `git -C ~/Projects/acme-app-wiki commit -am x`,
]
for (const command of engBashPasses)
  test(`Bash passes: ${command.split('\n')[0]}`, async ($, on) => {
    await passes($, engine(on), { tool: 'Bash', command })
  })

// Two read-only commands that write only to the session scratchpad.
const SCRATCH = '/private/tmp/claude-501/-Users-tester/0000beef/scratchpad'
const MEMORY = `${HOME}/.claude/projects/-Users-tester/memory`
const scratchExtract =
  `W=${SCRATCH}; mkdir -p $W/src && cd ~/Projects/acme-app && git archive origin/main services/slots | tar -x -C $W/src && cd $W && cat > $W/count.py <<'EOF'\n` +
  `import json\nrooms = []\nprint(json.dumps(rooms))\nEOF\n` +
  `python3 -I $W/count.py $W/src/services/slots > $W/rooms.json 2>$W/run.log; tail -5 $W/run.log`
const scratchSed =
  `W=${SCRATCH}; cd ~/Projects/acme-app; git grep -n "SLOT_MINUTES" origin/main -- services/slots/config/durations.py\n` +
  `sed -i '' 's/rooms.append(r.id)/rooms.append(slot_minutes_for_room(r))/' $W/count.py\n` +
  `cd $W && uv run --no-project -q --python 3.12 python -I $W/count.py $W/src/services/slots > $W/rooms.json 2>$W/run.log; tail -1 $W/run.log`
test('git archive | tar -x -C into the scratchpad passes', async ($, on) => {
  await passes($, engine(on, { cwd: MEMORY }), { tool: 'Bash', command: scratchExtract })
})
test('sed -i on a scratchpad file with cwd in the Acme repo passes', async ($, on) => {
  await passes($, engine(on, { cwd: MEMORY }), { tool: 'Bash', command: scratchSed })
})

// Reads out of the repo whose writes all land outside it, cwd in the repo.
const outsideWrites = [
  `git archive origin/main | tar -x -C /tmp/tt`,
  `git archive origin/main | tar -xf - -C /tmp/tt`,
  `git archive origin/main > /tmp/a.tar && cd /tmp/tt && tar -xf /tmp/a.tar`,
  `git archive -o /tmp/a.tar origin/main`,
  `git show origin/main:app/x.py > /tmp/x.py`,
  `sed -i '' 's/a/b/' /tmp/x.py`,
  `sed -i.bak -e 's/a/b/' /tmp/x.py`,
  `perl -pi -e 's/a/b/' /tmp/x.py`,
  `cp README.md /tmp/`,
  `cp -r app /tmp/app-copy`,
  `rm -f /tmp/x.json && touch /tmp/y`,
  `/bin/rm -f /tmp/x.json && /usr/bin/touch /tmp/y`,
  `echo hi >> /tmp/log.txt 2>&1`,
  `curl -sSo /tmp/page.html https://example.com`,
  `(cd /tmp/tt && tar -xzf /tmp/a.tgz)`,
  `T=/tmp/w; mkdir -p "$T" && git show origin/main:a.py > "$T/a.py"`,
  `export OUT=/tmp/o; git log -5 > $OUT/log.txt`,
  `find /tmp/tt -name '*.pyc' -delete`,
  `git grep -n owner origin/main | tee /tmp/hits.txt`,
]
for (const command of outsideWrites)
  test(`Bash passes, cwd in the Acme repo: ${command}`, async ($, on) => {
    await passes($, engine(on, { cwd: CODE }), { tool: 'Bash', command })
  })

// Still denied: the write lands in the repo, may land there, or cannot be placed.
const insideWrites: [string, string?][] = [
  [`sed -i '' 's/a/b/' app/x.py`, CODE],
  [`sed -i -e 's/a/b/' ${CODE}/app/x.py`],
  [`echo x > ~/Projects/acme-app/x`],
  [`echo x > x.txt`, CODE],
  [`cd ~/Projects/acme-app && git commit -m x`],
  [`cd ~/Projects/acme-app && git archive origin/main | tar -x`],
  [`tar -xf /tmp/a.tar`, CODE],
  [`tar xzf /tmp/a.tgz`, CODE],
  [`tar -x -C ~/Projects/acme-app/vendor -f /tmp/a.tar`],
  [`tar -x -C ~/Projects -f /tmp/a.tar`],
  [`(cd /tmp); tar -xf /tmp/a.tar`, CODE],
  [`git -C ~/Projects/acme-app archive -o ~/Projects/acme-app/x.tar HEAD`],
  [`git diff --output=app/x.diff`, CODE],
  [`S=$(mktemp -d); cd ~/Projects/acme-app; sed -i '' 's/a/b/' $S/f.py`],
  [`sed -i '' 's/a/b/' $UNSET/f.py`, CODE],
  [`find . -name '*.py' | xargs sed -i '' 's/a/b/'`, CODE],
  [`find ~/Projects/acme-app -name '*.py' -exec sed -i '' 's/a/b/' {} \;`],
  [`find /tmp -name x -exec cp {} ~/Projects/acme-app/ \;`],
  [`for f in a b; do rm -rf ~/Projects/acme-app/$f; done`],
  [`if true; then git -C ~/Projects/acme-app push; fi`],
  [`echo "$(rm -rf ~/Projects/acme-app/app)"`],
  [`rm -rf ~/Projects`],
  [`/bin/rm -f ~/Projects/acme-app/x.py`],
  [`/usr/bin/rmdir ~/Projects/acme-app/app`],
  [`/usr/bin/unlink ~/Projects/acme-app/x.py`],
  [`shred -u ~/Projects/acme-app/x.py`],
  [`shred.exe -u ~/Projects/acme-app/x.py`],
  [`/usr/bin/find ~/Projects/acme-app -delete`],
  [`find ~/Projects/acme-app -name x -exec /bin/rm {} +`],
  [`/bin/cp /tmp/x.py ~/Projects/acme-app/x.py`],
  [`~/Projects/acme-app/scripts/install /tmp/out`],
  [`ls | /usr/bin/xargs /bin/rm -f`, CODE],
  [`rm -f ~/Projects/acme-a*/README.md`],
  [`rm -rf ~/Projects/{acme-app,other}/build`],
  [`cp -r /tmp/acme-app ~/Projects/`],
  [`mv ~/Projects/acme-app /tmp/old-app`],
  [`unzip /tmp/a.zip`, CODE],
  [`curl -O https://example.com/x.py`, CODE],
  [`wget https://example.com/x.py`, CODE],
  [`patch -p1 < /tmp/x.diff`, CODE],
  [`gunzip data.gz`, CODE],
  [`git --git-dir=${CODE}/.git --work-tree=/tmp/w checkout main`],
  [`GIT_DIR=~/Projects/acme-app/.git git reset --hard`],
]
for (const [command, cwd] of insideWrites)
  test(`Bash denied${cwd ? ', cwd in the Acme repo' : ''}: ${command}`, async ($, on) => {
    await denied($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command }, 'rules/general/code-repos.md')
  })

// E:/repos/acme-app (the push-locked checkout): writes, git changes and builds pass;
// push and gh writes from there stay denied. ~/Projects/acme-app stays locked.
const WIN_CLONE = 'E:/repos/acme-app'
const winClonePasses: [string, string?][] = [
  [`sed -i '' 's/a/b/' E:/repos/acme-app/app/x.py`],
  [`echo x > /e/repos/acme-app/x`],
  [`echo x > /E/Repos/Acme/x`],
  [`npm run build`, WIN_CLONE],
  [`pnpm install && pnpm test`, WIN_CLONE],
  [`node scripts/x.js`, WIN_CLONE],
  [`cd E:/repos/acme-app && bun run build`],
  [`git checkout -b demo-build`, WIN_CLONE],
]
for (const [command, cwd] of winClonePasses)
  test(`Bash passes in E:/repos/acme-app${cwd ? ' (cwd)' : ''}: ${command}`, async ($, on) => {
    await passes($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command })
  })
test('a Write to E:/repos/acme-app/x.ts passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Write', file_path: 'E:/repos/acme-app/x.ts', content: 'x' })
})
test('an Edit to /e/repos/acme-app/app/x.ts passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Edit', file_path: '/e/repos/acme-app/app/x.ts', old_string: 'a', new_string: 'b' })
})
test('PowerShell Set-Content into E:/repos/acme-app passes', async ($, on) => {
  await passes($, engine(on), { tool: 'PowerShell', command: String.raw`Set-Content -Path E:\repos\acme-app\x.ts -Value x` })
})
test('a Write to ~/Projects/acme-app/x.ts is still denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Write', file_path: '~/Projects/acme-app/x.ts', content: 'x' }, 'rules/general/code-repos.md')
})
const winClonePushDenied: [string, string?][] = [
  [`git push origin demo-build`, WIN_CLONE],
  [`git push`, 'E:/repos/acme-app/app'],
  [`git -C /e/repos/acme-app push -u origin x`],
  [`cd E:/repos/acme-app && git push`],
  [`gh pr create --fill`, WIN_CLONE],
]
for (const [command, cwd] of winClonePushDenied)
  test(`Bash denied, push from E:/repos/acme-app${cwd ? ' (cwd)' : ''}: ${command}`, async ($, on) => {
    await denied($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command }, 'rules/general/code-repos.md')
  })
test('PowerShell git push from E:\\repos\\acme-app is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'PowerShell', command: String.raw`git -C E:\repos\acme-app push origin main` }, 'rules/general/code-repos.md')
})

// Every git command that changes the repo stays denied with cwd in the repo.
const gitWrites = [
  'commit -m x', 'checkout main', 'checkout -- app/x.py', 'reset --hard origin/main', 'merge origin/main', 'rebase origin/main',
  'stash', 'stash pop', 'push origin main', 'branch -D old', 'branch new', 'clean -fdx', 'add -A', 'apply /tmp/x.diff',
  'am /tmp/x.patch', 'pull', 'worktree add /tmp/wt', 'restore app/x.py', 'switch -c x', 'cherry-pick abc', 'tag v1', 'rm app/x.py',
]
for (const g of gitWrites)
  test(`Bash denied, cwd in the Acme repo: git ${g}`, async ($, on) => {
    await denied($, engine(on, { cwd: CODE }), { tool: 'Bash', command: `git ${g}` }, 'rules/general/code-repos.md')
  })

// Builds, installs and scripts run in the repo stay denied.
const runs: [string, string?][] = [
  [`make test`, CODE],
  [`npm install`, CODE],
  [`pip install -e .`, CODE],
  [`uv run pytest`, CODE],
  [`cd ~/Projects/acme-app && cargo build`],
  [`python3 ~/Projects/acme-app/scripts/migrate.py`],
  [`./scripts/setup.sh`, CODE],
  [`cd $UNKNOWN && make -C ~/Projects/acme-app`],
]
for (const [command, cwd] of runs)
  test(`Bash denied${cwd ? ', cwd in the Acme repo' : ''}: ${command}`, async ($, on) => {
    await denied($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command }, 'rules/general/code-repos.md')
  })

// Near misses outside the repo still pass.
const nearMisses = [
  `rm -rf ~/Projects/acme-app-wiki/build`,
  `cp notes.md ~/Projects/`,
  `for f in *.md; do sed -i '' 's/a/b/' "$f"; done`,
  `find . -name '*.md' | xargs sed -i '' 's/a/b/'`,
  `tar -xzf /tmp/a.tgz`,
]
for (const command of nearMisses)
  test(`Bash passes: ${command}`, async ($, on) => {
    await passes($, engine(on), { tool: 'Bash', command })
  })

test('npm in a session whose cwd is the Acme repo is denied', async ($, on) => {
  await denied($, engine(on, { cwd: CODE }), { tool: 'Bash', command: 'npm test' }, 'rules/general/code-repos.md')
})
test('git status in a session whose cwd is the Acme repo passes', async ($, on) => {
  await passes($, engine(on, { cwd: CODE }), { tool: 'Bash', command: 'git status && git log -3' })
})

// A cd that may have failed leaves the shell where it was: a relative write
// after it is judged in both folders. Session cwd in the Acme repo.
const cdMayFail = [
  `cd /tmp/x; sed -i '' s/a/b/ f.txt`,
  `cd /tmp/x\nrm f`,
  `cd /tmp/x || true; touch f`,
  `cd /tmp/a; cd /tmp/b; > f`,
  `cd /tmp/x || echo no; touch f`,
  `cd /tmp/x && echo ok; rm f`,
  `cd /tmp/x && echo ok || echo no; rm f`,
  `cd /tmp/x; npm install`,
  `cd /tmp/x; git commit -am x`,
  `pushd /tmp/x; touch f`,
  `cd /tmp/x | cat; touch f`,
  `set -e; if cd /tmp/x; then echo in; fi; touch f`,
  `set -e; set +e; cd /tmp/x; touch f`,
  `cd /tmp/x || (exit 1); touch f`,
  `cd /tmp/x; gh pr create --fill`,
]
for (const command of cdMayFail)
  test(`Bash denied, cwd in the Acme repo, cd may fail: ${command.replace('\n', ' \\n ')}`, async ($, on) => {
    await denied($, engine(on, { cwd: CODE }), { tool: 'Bash', command }, 'rules/general/code-repos.md')
  })
test('a deny after a cd that may have failed says so', async ($, on) => {
  engine(on, { cwd: CODE })
  const r = await $.tool.call({ tool: 'Bash', command: `cd /tmp/x; touch f` })
  expect(r.isError).toBe(true)
  expect(r.text).toContain('cd /tmp/x before it may have failed')
  expect(r.text).toContain('`cd /tmp/x && ...` or use an absolute path')
})

const cdGated = [
  `cd /tmp/x && sed -i '' s/a/b/ f.txt`,
  `cd /tmp/x || exit 1; touch f`,
  `cd /tmp/x || return; touch f`,
  `cd /tmp/x || { echo no; exit 1; }; touch f`,
  `set -e; cd /tmp/x; touch f`,
  `set -euo pipefail\ncd /tmp/x\ntouch f`,
  `set -o errexit; cd /tmp/x; touch f`,
  `bash -ec 'cd /tmp/x; touch f'`,
  `cd /tmp/x; touch /tmp/x/f`,
  `pushd /tmp/x && touch f`,
  `cd /tmp/x && (touch a; touch b)`,
  `cd /tmp/x && make; echo done > /tmp/x/log`,
  scratchExtract,
  scratchSed,
]
for (const command of cdGated)
  test(`Bash passes, cwd in the Acme repo, cd gated: ${command.split('\n')[0]}`, async ($, on) => {
    await passes($, engine(on, { cwd: CODE }), { tool: 'Bash', command })
  })

test('cd to an outside folder, then a relative write, passes with the session outside the repo', async ($, on) => {
  await passes($, engine(on), { tool: 'Bash', command: `cd /tmp/x; touch f` })
})
test('cd into the repo, then a relative write, is denied with the session outside the repo', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: `cd ~/Projects/acme-app; touch f` }, 'rules/general/code-repos.md')
})

test('gh workflow run on acme-co/acme-app is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: 'gh workflow run deploy.yml -R acme-co/acme-app' }, 'rules/general/code-repos.md')
})
test('gh pr merge on billing-service is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: 'gh pr merge 12 --repo acme-co/billing-service --squash' }, 'rules/general/code-repos.md')
})
test('gh run list and gh api reads on acme-co/acme-app pass', async ($, on) => {
  await passes($, engine(on), { tool: 'Bash', command: 'gh run list -R acme-co/acme-app && gh api repos/acme-co/acme-app/pulls/5' })
})
test('gh pr create on acme-site passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Bash', command: 'gh pr create -R acme-co/acme-site --fill' })
})

test('kubectl delete against prod is denied; kubectl get passes', async ($, on) => {
  const eng = engine(on)
  await denied($, eng, { tool: 'Bash', command: 'kubectl --context acme-prod-cluster delete pod api-1' }, 'rules/general/code-repos.md')
  const r = await $.tool.call({ tool: 'Bash', command: 'kubectl --context acme-prod-cluster get pods' })
  expect(r.isError).toBeUndefined()
})
test('psql with a write statement is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: `psql "host=h dbname=app" -c "DELETE FROM issues WHERE id = 1"` }, 'rules/general/code-repos.md')
})
test('psql with a select passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Bash', command: `psql "host=h dbname=app" -c "select count(*) from issues where updated_at > now() - interval '1 day'"` })
})

// rules/general/pull-requests.md -------------------------------------------------------------------

test('gh pr comment is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: 'gh pr comment 42 --body "lgtm"' }, 'rules/general/pull-requests.md')
})
test('gh pr review is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: 'gh pr review 42 --approve' }, 'rules/general/pull-requests.md')
})
test('gh pr view passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Bash', command: 'gh pr view 42 --comments' })
})
test('gh api POST to PR comments is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: 'gh api repos/o/r/issues/42/comments -f body=hi' }, 'rules/general/pull-requests.md')
})
test('gh api graphql addComment is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: `gh api graphql -f query='mutation { addComment(input:{subjectId:"x", body:"y"}) { clientMutationId } }'` }, 'rules/general/pull-requests.md')
})
test('gh api GET of PR comments passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Bash', command: 'gh api repos/o/r/pulls/42/comments --paginate' })
})
test('a GitHub MCP comment tool is denied; its read passes', async ($, on) => {
  const eng = engine(on)
  await denied($, eng, { tool: 'mcp__github__add_issue_comment', owner: 'o', repo: 'r', issue_number: 1, body: 'x' }, 'rules/general/pull-requests.md')
  const r = await $.tool.call({ tool: 'mcp__github__get_pull_request_comments', owner: 'o', repo: 'r', pull_number: 1 })
  expect(r.isError).toBeUndefined()
})
test('a ticket diff comment is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Linear__save_diff_comment', diffId: 'd', body: 'x' }, 'rules/general/pull-requests.md')
})

// rules/general/notion.md -------------------------------------------------------------------

test('a Notion page create is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__plugin_product-management_notion__notion-create-pages', pages: [] }, 'rules/general/notion.md')
})
test('a Notion update on the claude.ai connector is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Notion__notion-update-page', page_id: 'p' }, 'rules/general/notion.md')
})
test('a Notion fetch passes', async ($, on) => {
  await passes($, engine(on), { tool: 'mcp__plugin_product-management_notion__notion-fetch', id: 'p' })
})

// rules/general/models.md -------------------------------------------------------------

test('an Agent on Fable asks', async ($, on) => {
  await asked($, engine(on), { tool: 'Agent', description: 'x', prompt: 'y', model: 'fable' }, 'rules/general/models.md')
})
test('an Agent on Opus passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Agent', description: 'x', prompt: 'y', model: 'opus' })
})
test('a Workflow script file naming Fable asks', async ($, on) => {
  const eng = engine(on, { files: { '/x/wf.js': "export const meta = {}\nawait agent('x', { model: 'fable' })" } })
  await asked($, eng, { tool: 'Workflow', scriptPath: '/x/wf.js' }, 'rules/general/models.md')
})
test('a Workflow script without Fable passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Workflow', script: "export const meta = {}\nawait agent('x', { model: 'sonnet' })" })
})

// subagents, and failure ---------------------------------------------------------------

test('a subagent Write into the Acme repo is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Write', file_path: `${CODE}/x`, content: 'x', agentId: 'a1' }, 'rules/general/code-repos.md')
})
test('a subagent Slack send is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Slack__slack_send_message', channel_id: 'D1', message: 'hi', agentId: 'a1' }, 'rules/operating § Off-limits')
})
test('a subagent Notion write is denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Notion__notion-create-pages', agentId: 'a1' }, 'rules/general/notion.md')
})
test('when the check itself fails, the call is denied (fail closed)', async ($, on) => {
  const eng = engine(on, { failCwd: true })
  const r = await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect(r.isError).toBe(true)
  expect(r.text).toContain('fail closed')
  expect(eng.ran()).toBe(0)
})
test('an unrelated tool never reads the session', async ($, on) => {
  await passes($, engine(on, { failCwd: true }), { tool: 'Read', file_path: `${CODE}/README.md` })
})

test('a deny is not loosened by an ask beneath it', async ($, on) => {
  const eng = engine(on, { prompt: 'allow' })
  on('classic.PreToolUse', () => ({ ask: 'beneath: confirm' }))
  await denied($, eng, { tool: 'mcp__claude_ai_Gmail__reply', thread_id: 't', body: 'x' }, 'rules/general/gmail.md')
})

// Sends: meeting, notes and release writes ------------------------

const sendAsks = [
  'mcp__claude_ai_Zoom_for_Claude__meeting_create',
  'mcp__claude_ai_Zoom_for_Claude__meeting_update',
  'mcp__claude_ai_Zoom_for_Claude__canvas_add_file_collaborators',
  'mcp__claude_ai_Zoom_for_Claude__canvas_modify_file_collaborator_role',
  'mcp__claude_ai_Zoom_for_Claude__capabilities_invoke_write',
  'mcp__claude_ai_Zoom_for_Claude__in_meeting_control',
  'mcp__claude_ai_Zoom_for_Claude__create_new_file_with_markdown',
  'mcp__claude_ai_Zoom_for_Claude__hub_create_file_from_content',
  'mcp__claude_ai_Granola__add_note_to_folder',
  'mcp__claude_ai_Granola__update_private_notes',
  'mcp__claude_ai_Granola__create_folder',
  'mcp__claude_ai_Granola__update_folder',
  'mcp__claude_ai_Linear__save_release_note',
  'mcp__claude_ai_Linear__save_release',
  'mcp__claude_ai_Linear__share_issue',
]
for (const tool of sendAsks)
  test(`asks: ${tool}`, async ($, on) => {
    // guard-hook.sh is there: the ticket guard reads it on save_release.
    await asked($, engine(on, { files: { [`${BRAIN}/scripts/guard-hook.sh`]: '' } }), { tool }, 'CLAUDE § Never store or send')
  })
const sendReads = [
  'mcp__claude_ai_Zoom_for_Claude__capabilities_invoke_read',
  'mcp__claude_ai_Zoom_for_Claude__search_meetings',
  'mcp__claude_ai_Granola__list_meeting_folders',
  'mcp__claude_ai_Granola__get_meetings',
  'mcp__claude_ai_Linear__get_release_note',
  'mcp__claude_ai_Linear__list_releases',
]
for (const tool of sendReads)
  test(`passes: ${tool}`, async ($, on) => {
    await passes($, engine(on), { tool })
  })

// rules/general/cleanup § Personal data: deletes ask --------------------------------------

const deleteAsks = [
  'mcp__claude_ai_Google_Drive__trash_file',
  'mcp__claude_ai_Linear__delete_attachment',
  'mcp__claude_ai_Linear__delete_comment',
  'mcp__claude_ai_Linear__delete_customer',
  'mcp__claude_ai_Linear__delete_customer_need',
  'mcp__claude_ai_Linear__delete_status_update',
  'mcp__claude_ai_Linear__retire_issue_label',
  'mcp__claude_ai_Linear__retire_project_label',
  'mcp__claude_ai_Linear__retire_initiative_label',
  'mcp__claude_ai_Claude_Docs__delete',
  'mcp__claude_ai_Granola__remove_note_from_folder',
  'mcp__claude_ai_Granola__sign_out',
  'mcp__claude_ai_Zoom_for_Claude__meeting_delete',
  'mcp__claude_ai_Zoom_for_Claude__canvas_remove_file_collaborator',
  // the catch-all
  'mcp__claude_ai_Figma__delete_node',
  'mcp__claude_ai_Slack__slack_delete_message',
  'mcp__some_server__trash_item',
]
for (const tool of deleteAsks)
  test(`delete asks: ${tool}`, async ($, on) => {
    await asked($, engine(on), { tool }, 'rules/general/cleanup § Personal data')
  })
const deletePasses = [
  'mcp__claude_ai_Google_Drive__copy_file',
  'mcp__claude_ai_Linear__restore_issue_label',
  'mcp__claude_ai_Claude_Docs__read',
  'mcp__claude_ai_Granola__list_meetings',
  'mcp__claude_ai_Figma__get_metadata',
  'mcp__claude_ai_Gmail__untrash_message',
  'mcp__claude_ai_Slack__slack_read_channel',
]
for (const tool of deletePasses)
  test(`delete near miss passes: ${tool}`, async ($, on) => {
    const eng = engine(on)
    const r = await $.tool.call({ tool })
    // Gmail untrash is denied by its own row; the rest pass untouched.
    if (tool.includes('Gmail')) expect(r.text).toContain('rules/general/gmail.md')
    else expect(r.isError).toBeUndefined()
    expect(eng.asked).toHaveLength(0)
  })
test('a row that names a delete tool keeps its own reason, not the catch-all', async ($, on) => {
  const eng = engine(on)
  await asked($, eng, { tool: 'mcp__claude_ai_Google_Calendar__delete_event' }, 'CLAUDE § Never store or send')
  expect(eng.asked[0]).not.toContain('rules/general/cleanup § Personal data')
})
test('the specific Drive trash row gives one reason', async ($, on) => {
  const eng = engine(on)
  await asked($, eng, { tool: 'mcp__claude_ai_Google_Drive__trash_file' }, 'rules/general/cleanup § Personal data')
  expect(eng.asked[0]?.split('\n')).toHaveLength(1)
})
test('a Gmail trash stays denied, not asked', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__claude_ai_Gmail__trash_thread' }, 'rules/general/gmail.md')
})
test('a Notion delete stays denied', async ($, on) => {
  await denied($, engine(on), { tool: 'mcp__plugin_product-management_notion__notion-delete-pages' }, 'rules/general/notion.md')
})
test('an Artifact delete asks; an Artifact list passes', async ($, on) => {
  const eng = engine(on)
  await asked($, eng, { tool: 'Artifact', action: 'delete', url: 'https://claude.ai/artifact/x' }, 'rules/general/cleanup § Personal data')
  const r = await $.tool.call({ tool: 'Artifact', action: 'list' })
  expect(r.isError).toBeUndefined()
})

// rules/general/history.md: history in any repo asks ---------------------------------------

const historyAsks: [string, string?][] = [
  [`git push --force origin main`],
  [`git push -f origin main`],
  [`git push -fu origin feat`],
  [`git push --force-with-lease origin main`],
  [`git push --force-with-lease=main:abc origin main`],
  [`git push origin +main`],
  [`git push origin --delete old`],
  [`git push origin :old`],
  [`git -C ~/Projects/team-brain push -f`],
  [`git reset --hard origin/main`, '/tmp/repo'],
  [`cd /tmp/repo && git reset --hard HEAD~1`],
  [`git branch -D old`],
  [`git branch --delete --force old`],
  [`git branch -d -f old`],
  [`git clean -fdx`],
  [`git clean -f`],
  [`git filter-branch --tree-filter 'rm x' HEAD`],
  [`git filter-repo --path secrets --invert-paths`],
  [`git reflog expire --expire=now --all`],
  [`git gc --prune=now`],
  [`git checkout -- .`, '/tmp/repo'],
  [`git checkout .`],
  [`git restore .`, '/tmp/repo'],
  [`git restore --worktree --staged :/`, '/tmp/repo'],
  [`git stash clear`, '/tmp/repo'],
  [`bash -c "git push --force"`],
  [`sudo git reset --hard`, '/tmp/repo'],
  [`echo start && git push -f && echo done`],
  [`rm -rf drafts`, BRAIN],
  [`rm -r ~/Projects/team-brain/drafts`],
  [`rm -rf ~/Projects/acme-site/sites`],
  [`rm -rf /e/repos/team-brain/notes`],
  [`rm -rf E:/repos/acme-site`],
  [`cd ~/Projects/team-brain && rm -rf drafts`, '/tmp'],
  [`find ~/Projects/team-brain/drafts -name '*.md' -delete`],
  [`ls | xargs rm -rf`, BRAIN],
  [`rm -rf $UNSET/x`, BRAIN],
  [`cat > /tmp/n.md <<EOF\n$(rm -rf ~/Projects/team-brain/drafts)\nEOF`],
  [`cat <<EOF\n\`/bin/rm -rf drafts\`\nEOF`, BRAIN],
  // A command by its path, its .exe name, a backslash or quotes is the same command.
  [`/bin/rm -rf drafts`, BRAIN],
  [`/usr/bin/rm -rf ~/Projects/team-brain/drafts`],
  [String.raw`\rm -rf drafts`, BRAIN],
  [String.raw`/bin/\rm -rf drafts`, BRAIN],
  [`rm.exe -rf drafts`, BRAIN],
  [`"/c/Program Files/Git/usr/bin/rm.exe" -rf drafts`, BRAIN],
  [`'C:\\Program Files\\Git\\usr\\bin\\rm.exe' -rf drafts`, BRAIN],
  [`sudo /bin/rm -rf drafts`, BRAIN],
  [`bash -c "/bin/rm -rf drafts"`, BRAIN],
  [`/usr/bin/find ~/Projects/team-brain/drafts -name '*.md' -delete`],
  [`ls | /usr/bin/xargs /bin/rm -rf`, BRAIN],
  // A here-doc or here-string that a shell reads as its script.
  [`bash <<'EOF'\nrm -rf drafts\nEOF`, BRAIN],
  [`cat <<EOF | sudo /bin/bash -s\nrm -rf drafts\nEOF`, BRAIN],
  [`cd ~/Projects/team-brain && sh -e <<'EOF'\nrm -rf drafts\nEOF`, '/tmp'],
  [`bash <<'EOF'\ncd ~/Projects/team-brain\nrm -rf drafts\nEOF`, '/tmp'],
  [`bash <<< 'git reset --hard'`, '/tmp/repo'],
  // rmdir and trash take a folder with no flag, as srm does.
  [`rmdir drafts/old`, BRAIN],
  [`/usr/bin/rmdir ~/Projects/team-brain/drafts/old`],
  [`cmd //c "rmdir /s /q E:\\repos\\team-brain\\notes"`],
  [`trash drafts`, BRAIN],
  [`/opt/bin/trash ~/Projects/acme-site/sites`],
  [`srm -r drafts`, BRAIN],
  [`ls | xargs shred -u`, BRAIN],
  [`ls | xargs /usr/bin/unlink`, BRAIN],
]
for (const [command, cwd] of historyAsks)
  test(`history asks${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    await asked($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command }, 'rules/general/history.md')
  })

const historyPasses: [string, string?][] = [
  [`git push origin main`],
  [`git push -u origin feat`],
  [`git commit -m "fix: push --force no longer needed"`, '/tmp/repo'],
  [`git commit -m 'git reset --hard is gone'`, '/tmp/repo'],
  [`echo "git push -f origin main"`],
  [`git log --grep "push --force"`],
  [`git reset HEAD~1`, '/tmp/repo'],
  [`git reset --soft HEAD~1`],
  [`git branch -d merged`],
  [`git clean -n`],
  [`git checkout main`],
  [`git checkout -- app/x.py`, '/tmp/repo'],
  [`git restore --staged .`, '/tmp/repo'],
  [`git restore notes/a.md`, '/tmp/repo'],
  [`git gc`],
  [`git reflog`],
  [`git stash list`],
  [`rm -rf /tmp/build`, BRAIN],
  [`/bin/rm -rf /tmp/build`, BRAIN],
  [`ls /bin/rm drafts`, BRAIN],
  [`echo /bin/rm -rf drafts`, BRAIN],
  [`/usr/bin/find drafts -name '*.md'`, BRAIN],
  [`rm -rf build`, '/tmp/x'],
  [`rm -rf ~/Projects/other-repo/node_modules`],
  [`cd /tmp/x && rm -rf out`, BRAIN],
  [`find ~/Projects/team-brain -name '*.md'`],
  [`mv drafts/x.md drafts-archive/`, BRAIN],
  [`cat > /tmp/n.md <<'EOF'\nrm -rf ~/Projects/team-brain\ngit push --force\nEOF`],
  [`cat > /tmp/n.md <<'EOF'\n$(rm -rf ~/Projects/team-brain/drafts)\nEOF`],
  [`cat > /tmp/n.md <<EOF\n\\$(rm -rf ~/Projects/team-brain/drafts) rm -rf ~/Projects/team-brain/drafts\nEOF`],
  // Only a shell with no script of its own reads its stdin as commands.
  [`bash x.sh <<'EOF'\nrm -rf drafts\nEOF`, BRAIN],
  [`bash -c 'cat' <<'EOF'\nrm -rf drafts\ngit reset --hard\nEOF`, BRAIN],
  [`cat > /tmp/x.sh <<'EOF'\nrm -rf drafts\nEOF`, BRAIN],
  [`python - <<'EOF'\n# rm -rf drafts\nEOF`, BRAIN],
  [`bash <<'EOF'\nrm -rf /tmp/build\nls drafts\nEOF`, BRAIN],
  [`rmdir /tmp/build`, BRAIN],
  [`trash /tmp/build`, BRAIN],
  [`echo trash drafts`, BRAIN],
  [`shred -u drafts/x.bin`, BRAIN],
  [`unlink drafts/link`, BRAIN],
]
for (const [command, cwd] of historyPasses)
  test(`history passes${cwd ? ` (cwd ${cwd})` : ''}: ${command.split('\n')[0]}`, async ($, on) => {
    await passes($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command })
  })

// drafts-and-archiving: a one-file rm or git rm of brain markdown asks.
const mdAsks: [string, string?][] = [
  [`rm -f drafts/x.md`, BRAIN],
  [`rm drafts/x.md`, BRAIN],
  [`rm ~/Projects/team-brain/knowledge/a.md`],
  [`rm /e/repos/team-brain/notes/a.MD`, '/tmp'],
  [`cd ~/Projects/team-brain && rm drafts/x.md`, '/tmp'],
  [`/bin/rm drafts/x.md`, BRAIN],
  [`rm.exe drafts/x.md`, BRAIN],
  [`unlink drafts/x.md`, BRAIN],
  [`/usr/bin/unlink ~/Projects/team-brain/knowledge/a.md`],
  [`shred -u -n 3 drafts/x.md`, BRAIN],
  [`/usr/bin/shred.exe -u drafts/x.md`, BRAIN],
  [`bash <<'EOF'\nrm drafts/x.md\nEOF`, BRAIN],
  [`/usr/bin/git rm drafts/x.md`, BRAIN],
  [`git rm drafts/x.md`, BRAIN],
  [`git rm -r drafts/old`, BRAIN],
]
for (const [command, cwd] of mdAsks)
  test(`brain md delete asks${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    await asked($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command }, 'drafts-and-archiving § Archive done work')
  })
const mdPasses: [string, string?][] = [
  [`rm drafts/x.txt`, BRAIN],
  [`rm /tmp/x.md`, BRAIN],
  [`/bin/rm /tmp/x.md`, BRAIN],
  [`unlink /tmp/x.md`, BRAIN],
  [`shred -u /tmp/x.md`, BRAIN],
  [`rm x.md`, '/tmp/x'],
  [`rm ~/Projects/acme-site/a.md`],
  [`git rm --cached drafts/x.md`, BRAIN],
  [`git mv drafts/x.md drafts-archive/x.md`, BRAIN],
]
for (const [command, cwd] of mdPasses)
  test(`brain md delete passes${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    await passes($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command })
  })
test('trash and srm of a brain .md ask under both rows', async () => {
  const x = { home: '/Users/user', cwd: BRAIN, engRoots: [], read: async () => '', exists: async () => false }
  for (const c of ['trash drafts/x.md', '/opt/bin/trash drafts/x.md', 'srm drafts/x.md'])
    expect([c, historyBash(c, x, 'rm') !== undefined, historyBash(c, x, 'md') !== undefined]).toEqual([c, true, true])
})
test('rm -r of a brain folder asks once, under the history row', async ($, on) => {
  await asked($, engine(on), { tool: 'Bash', command: 'rm -rf drafts/x.md' }, 'rules/general/history.md')
})

test('a history rewrite in the Acme repo stays denied', async ($, on) => {
  await denied($, engine(on), { tool: 'Bash', command: 'git -C ~/Projects/acme-app push --force origin main' }, 'rules/general/code-repos.md')
})
test('git reset --hard with cwd in the Acme repo stays denied', async ($, on) => {
  await denied($, engine(on, { cwd: CODE }), { tool: 'Bash', command: 'git reset --hard' }, 'rules/general/code-repos.md')
})

// rules/general/pdf.md --------------------------------------------------------------

test('a Write of a .pdf asks', async ($, on) => {
  await asked($, engine(on), { tool: 'Write', file_path: '/tmp/out/deck.PDF', content: 'x' }, 'rules/general/pdf.md')
})
test('an Edit of a .pdf asks', async ($, on) => {
  await asked($, engine(on), { tool: 'Edit', file_path: '/tmp/a.pdf', old_string: 'a', new_string: 'b' }, 'rules/general/pdf.md')
})
test('a Write of a .pdf.md passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Write', file_path: '/tmp/notes-on.pdf.md', content: 'x' })
})
test('a Read of a .pdf passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Read', file_path: '/tmp/a.pdf' })
})

const pdfAsks = [
  `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --print-to-pdf=/tmp/a.pdf file:///tmp/a.html`,
  `chromium --headless --print-to-pdf /tmp/a.html`,
  `wkhtmltopdf /tmp/a.html /tmp/a.pdf`,
  `weasyprint /tmp/a.html /tmp/a.pdf`,
  `pandoc notes.md -o /tmp/notes.pdf`,
  `pandoc notes.md --output=/tmp/notes.PDF`,
  `cupsfilter /tmp/a.html > /tmp/a.pdf`,
  `/usr/sbin/cupsfilter /tmp/a.txt > /tmp/a.pdf`,
  `pdflatex paper.tex`,
  `xelatex paper.tex`,
  `textutil -convert pdf /tmp/a.rtf`,
  `node -e "const p = await b.newPage(); await page.pdf({path: 'x.pdf'})"`,
  `python3 -c "await cdp.send('Page.printToPDF')"`,
  `python3 -c "from weasyprint import HTML; HTML('a.html').write_pdf('a.pdf')"`,
  `node <<'EOF'\nawait page.pdf({ path: '/tmp/a.pdf' })\nEOF`,
  `cd /tmp && bash -c "wkhtmltopdf a.html a.pdf"`,
]
for (const command of pdfAsks)
  test(`pdf asks: ${command.split('\n')[0]}`, async ($, on) => {
    await asked($, engine(on), { tool: 'Bash', command }, 'rules/general/pdf.md')
  })
const pdfPasses = [
  `pdftotext /tmp/a.pdf -`,
  `pdfinfo /tmp/a.pdf`,
  `open /tmp/a.pdf`,
  `pandoc notes.md -o /tmp/notes.html`,
  `textutil -convert html /tmp/a.rtf`,
  `node render.js`,
  `python3 -c "print(open('a.pdf','rb').read(4))"`,
  `git commit -m "drop wkhtmltopdf step" -- scripts/render.sh`,
  `grep -rn "page.pdf(" src`,
  `ls ~/Desktop/*.pdf`,
]
for (const command of pdfPasses)
  test(`pdf passes: ${command}`, async ($, on) => {
    await passes($, engine(on), { tool: 'Bash', command })
  })

// rules/general/pdf.md: dated names, no overwrites, no Desktop ----------------

const DECKS = `${BRAIN}/drafts/decks`
const OLD = `${DECKS}/2026-11-04-cycle-review.pdf`
const ON_DISK = { files: { [OLD]: '%PDF' } }
async function warnedSays($: T, on: On, o: Opts, a: Record<string, unknown>, says: string) {
  await warned($, on, a, 'rules/general/pdf.md', o, says)
}

test('a Write over an existing dated PDF warns, with the next name', async ($, on) => {
  await warnedSays($, on, ON_DISK, { tool: 'Write', file_path: OLD, content: 'x' }, '2026-11-04-cycle-review-b.pdf')
})
test('a Write over an existing -b PDF suggests -c', async ($, on) => {
  const b = `${DECKS}/2026-11-04-cycle-review-b.pdf`
  await warnedSays($, on, { files: { [b]: '%PDF' } }, { tool: 'Write', file_path: b, content: 'x' }, '2026-11-04-cycle-review-c.pdf')
})
test('an Edit of a deliverable PDF warns', async ($, on) => {
  await warnedSays($, on, ON_DISK, { tool: 'Edit', file_path: OLD, old_string: 'a', new_string: 'b' }, 'new file')
})
test('a render onto an existing PDF warns', async ($, on) => {
  await warnedSays($, on, ON_DISK, { tool: 'Bash', command: `wkhtmltopdf deck.html ${OLD}` }, 'already exists')
})
test('a render to a relative existing PDF after cd warns', async ($, on) => {
  await warnedSays($, on, ON_DISK, { tool: 'Bash', command: `cd ${DECKS} && pandoc a.md -o 2026-11-04-cycle-review.pdf` }, 'already exists')
})
test('a cp onto an existing PDF warns', async ($, on) => {
  await warnedSays($, on, ON_DISK, { tool: 'Bash', command: `cp /tmp/new.pdf ${OLD}` }, 'already exists')
})
test('a new dated PDF asks, as before', async ($, on) => {
  await asked($, engine(on, ON_DISK), { tool: 'Write', file_path: `${DECKS}/2026-11-04-cycle-review-b.pdf`, content: 'x' }, 'rules/general/pdf.md')
})
test('a new dated render asks, as before', async ($, on) => {
  await asked($, engine(on, ON_DISK), { tool: 'Bash', command: `weasyprint deck.html ${DECKS}/2026-11-05-cycle-review.pdf` }, 'rules/general/pdf.md')
})

const undated = [
  { tool: 'Write', file_path: `${DECKS}/cycle-review.pdf`, content: 'x' },
  { tool: 'Write', file_path: `${DECKS}/2026-11-4-cycle-review.pdf`, content: 'x' },
  { tool: 'Write', file_path: `${DECKS}/2026-11-04.pdf`, content: 'x' },
  { tool: 'Bash', command: `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --print-to-pdf=${DECKS}/deck.pdf file:///tmp/a.html` },
  { tool: 'Bash', command: `pandoc notes.md -o ${BRAIN}/drafts/notes.pdf` },
  { tool: 'Bash', command: `cupsfilter a.html > ${HOME}/Projects/acme-site/out.pdf` },
  { tool: 'Bash', command: `cp /tmp/a.pdf ${DECKS}/` },
]
for (const a of undated)
  test(`an undated PDF deliverable warns: ${String(a.file_path ?? a.command)}`, async ($, on) => {
    await warnedSays($, on, {}, a, 'YYYY-MM-DD-slug.pdf')
  })

const desktop = [
  { tool: 'Write', file_path: `${HOME}/Desktop/2026-11-04-cycle-review.pdf`, content: 'x' },
  { tool: 'Write', file_path: '~/Desktop/plan.docx', content: 'x' },
  { tool: 'Bash', command: `cp ${OLD} ~/Desktop/` },
  { tool: 'Bash', command: `cp ${OLD} ~/Desktop` },
  { tool: 'Bash', command: 'mv deck.pptx $HOME/Desktop/deck.pptx' },
  { tool: 'Bash', command: 'cd ~/Desktop && wkhtmltopdf a.html 2026-11-04-a.pdf' },
]
for (const a of desktop)
  test(`a deliverable on the Desktop warns: ${String(a.file_path ?? a.command)}`, async ($, on) => {
    await warnedSays($, on, {}, a, 'is on the Desktop')
  })

// Scratch, temp and test folders, and files that are not deliverables, are
// left to the older rows.
const scratchAsks = [
  { tool: 'Write', file_path: `${SCRATCH}/deck.pdf`, content: 'x' },
  { tool: 'Write', file_path: `${BRAIN}/mods/x/tests/fixtures/a.pdf`, content: 'x' },
  { tool: 'Bash', command: `wkhtmltopdf a.html ${SCRATCH}/a.pdf` },
  { tool: 'Bash', command: `cd ${SCRATCH} && pandoc a.md -o out.pdf` },
]
for (const a of scratchAsks)
  test(`a scratch PDF only asks: ${String(a.file_path ?? a.command)}`, async ($, on) => {
    await asked($, engine(on, { files: { [`${SCRATCH}/deck.pdf`]: '%PDF', [`${SCRATCH}/a.pdf`]: '%PDF' } }), a, 'rules/general/pdf.md')
  })
const deliverablePasses = [
  { tool: 'Write', file_path: `${HOME}/Desktop/notes.txt`, content: 'x' },
  { tool: 'Write', file_path: `${DECKS}/cycle-review.html`, content: 'x' },
  { tool: 'Write', file_path: `${DECKS}/plan.docx`, content: 'x' },
  { tool: 'Bash', command: `cp ${OLD} /tmp/` },
  { tool: 'Bash', command: `ls ~/Desktop && cat ${HOME}/Desktop/a.pdf | head` },
  { tool: 'Bash', command: `pdftotext ${OLD} -` },
]
for (const a of deliverablePasses)
  test(`not a deliverable write, passes: ${String(a.file_path ?? a.command)}`, async ($, on) => {
    await passes($, engine(on, ON_DISK), a)
  })

// pdf-name leaves PDFs Claude did not make alone; the other rows still apply.
const DL = `${HOME}/Downloads/Vendor Contract.pdf`
const keptNames = [
  { tool: 'Write', file_path: `${HOME}/Downloads/invoice.pdf`, content: 'x' },
  { tool: 'Write', file_path: `${BRAIN}/source/vendors/acme-soc2-report.pdf`, content: 'x' },
  { tool: 'Bash', command: `cp "${DL}" ${BRAIN}/knowledge/market/` },
  { tool: 'Bash', command: `mv "${DL}" ${DECKS}/vendor-contract.pdf` },
  { tool: 'Bash', command: `cd ${HOME}/Downloads && rsync -a "Vendor Contract.pdf" ${DECKS}/` },
]
for (const a of keptNames)
  test(`a PDF Claude did not make keeps its name, not denied: ${String(a.file_path ?? a.command)}`, async ($, on) => {
    const eng = engine(on, { files: { [DL]: '%PDF' } })
    // A Write still meets the pdf-write ask; a copy of a file on disk passes.
    if (a.tool === 'Write') await asked($, eng, a, 'rules/general/pdf.md')
    else await passes($, eng, a)
  })
test('a cp of a PDF that is not on disk still warns on the name', async ($, on) => {
  await warnedSays($, on, {}, { tool: 'Bash', command: `cp ${HOME}/Downloads/gone.pdf ${DECKS}/` }, 'YYYY-MM-DD-slug.pdf')
})
test('a downloaded PDF copied to the Desktop still warns', async ($, on) => {
  await warnedSays($, on, { files: { [DL]: '%PDF' } }, { tool: 'Bash', command: `cp "${DL}" ~/Desktop/` }, 'is on the Desktop')
})
test('a downloaded PDF copied over an existing deliverable still warns', async ($, on) => {
  await warnedSays($, on, { files: { [DL]: '%PDF', [OLD]: '%PDF' } }, { tool: 'Bash', command: `cp "${DL}" ${OLD}` }, 'already exists')
})

// CLAUDE § Never store or send: sheet writes ask --------------------------------------

const SHEET_WRITES = ['append_values', 'batch_clear_values', 'copy_sheet_to_another_spreadsheet', 'insert_dimension', 'update_formulas', 'update_spreadsheet', 'update_values', 'delete_sheet']
for (const t of SHEET_WRITES)
  test(`a Google Sheets write asks: ${t}`, async ($, on) => {
    await asked($, engine(on), { tool: `mcp__claude_ai_Google_Sheets__${t}`, spreadsheet_id: 's1' }, 'rules/operating § Off-limits')
  })
test('a Google Sheets delete gives the sheet reason only', async ($, on) => {
  const eng = engine(on)
  await asked($, eng, { tool: 'mcp__claude_ai_Google_Sheets__delete_sheet' }, 'rules/operating § Off-limits')
  expect(eng.asked[0]).not.toContain('rules/general/cleanup § Personal data')
})
// One yes per session for sheets. Once Robin approves one
// sheet write the gate asked on, the next sheet writes this session do not ask.
test('a Google Sheets write asks once per session: after Robin approves one, the next pass', async ($, on) => {
  const eng = engine(on, { prompt: 'allow' })
  const a = await $.tool.call({ tool: 'mcp__claude_ai_Google_Sheets__update_values', spreadsheet_id: 's1', range: 'A1', values: [['x']] })
  expect(a.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(1)
  expect(eng.asked[0]).toContain('rule-locks [rules/operating § Off-limits]')
  const b = await $.tool.call({ tool: 'mcp__claude_ai_Google_Sheets__append_values', spreadsheet_id: 's2', range: 'A1', values: [['y']] })
  expect(b.isError).toBeUndefined()
  expect(eng.asked).toHaveLength(1)
  expect(eng.ran()).toBe(2)
})
test('a refused Google Sheets write keeps the ask for the next one', async ($, on) => {
  const eng = engine(on)
  await asked($, eng, { tool: 'mcp__claude_ai_Google_Sheets__update_values', spreadsheet_id: 's1' }, 'rules/operating § Off-limits')
  const b = await $.tool.call({ tool: 'mcp__claude_ai_Google_Sheets__update_values', spreadsheet_id: 's1', range: 'B2' })
  expect(b.isError).toBe(true)
  expect(eng.asked).toHaveLength(2)
})
test('Robin naming the sheet with a go word is the sheets yes', async ($, on) => {
  const eng = engine(on)
  on('classic.UserPromptSubmit', () => ({}))
  await $.classic.UserPromptSubmit({ prompt: 'yes, update the sheet', source: 'user' } as never)
  await passes($, eng, { tool: 'mcp__claude_ai_Google_Sheets__update_values', spreadsheet_id: 's1' })
})
for (const t of ['get_values', 'get_spreadsheet'])
  test(`a Google Sheets read passes: ${t}`, async ($, on) => {
    await passes($, engine(on), { tool: `mcp__claude_ai_Google_Sheets__${t}`, spreadsheet_id: 's1' })
  })
test('a Google Drive file read passes', async ($, on) => {
  await passes($, engine(on), { tool: 'mcp__claude_ai_Google_Drive__read_file_content', file_id: 'f1' })
})

// CLAUDE § Never store or send: changing knowledge/strategy.md asks --------------------

const STRAT = `${BRAIN}/knowledge/strategy.md`
const strategyAsks: [Record<string, unknown>, string?][] = [
  [{ tool: 'Write', file_path: STRAT, content: 'x' }],
  [{ tool: 'Edit', file_path: STRAT, old_string: 'a', new_string: 'b' }],
  [{ tool: 'MultiEdit', file_path: '~/Projects/team-brain/knowledge/strategy.md', edits: [] }],
  [{ tool: 'Edit', file_path: 'knowledge/strategy.md', old_string: 'a', new_string: 'b' }, BRAIN],
  [{ tool: 'Edit', file_path: `${BRAIN}/knowledge/../knowledge/strategy.md`, old_string: 'a', new_string: 'b' }],
  [{ tool: 'Write', file_path: 'E:\\repos\\team-brain\\knowledge\\strategy.md', content: 'x' }],
  [{ tool: 'Write', file_path: 'E:/repos/team-brain/knowledge/Strategy.md', content: 'x' }],
  [{ tool: 'Edit', file_path: '/e/repos/team-brain/knowledge/strategy.md', old_string: 'a', new_string: 'b' }],
  [{ tool: 'Bash', command: `echo x >> ${STRAT}` }],
  [{ tool: 'Bash', command: `echo x > knowledge/strategy.md` }, BRAIN],
  [{ tool: 'Bash', command: `cd knowledge && printf x > strategy.md` }, BRAIN],
  [{ tool: 'Bash', command: `sed -i '' 's/a/b/' knowledge/strategy.md` }, BRAIN],
  [{ tool: 'Bash', command: `sed -i 's/a/b/' /e/repos/team-brain/knowledge/strategy.md` }],
  [{ tool: 'Bash', command: `perl -pi -e 's/a/b/' ${STRAT}` }],
  [{ tool: 'Bash', command: `mv /tmp/new.md ${STRAT}` }],
  [{ tool: 'Bash', command: `cp /tmp/new.md ~/Projects/team-brain/knowledge/strategy.md` }],
  [{ tool: 'Bash', command: `cp /tmp/strategy.md knowledge/` }, BRAIN],
  [{ tool: 'Bash', command: `mv knowledge/strategy.md /tmp/` }, BRAIN],
  [{ tool: 'Bash', command: `rm knowledge/strategy.md` }, BRAIN],
  [{ tool: 'Bash', command: `cat /tmp/n.md | tee ${STRAT}` }],
  [{ tool: 'Bash', command: `bash -c "echo x > ${STRAT}"` }],
  [{ tool: 'Bash', command: `F=${STRAT}; echo x > $F` }],
]
for (const [a, cwd] of strategyAsks)
  test(`a strategy.md change asks${cwd ? ` (cwd ${cwd})` : ''}: ${String(a.file_path ?? a.command)}`, async ($, on) => {
    await asked($, engine(on, cwd ? { cwd } : {}), a, 'CLAUDE § Never store or send')
  })

const strategyPasses: [Record<string, unknown>, string?][] = [
  [{ tool: 'Read', file_path: STRAT }],
  [{ tool: 'Write', file_path: `${BRAIN}/knowledge/strategy-notes.md`, content: 'x' }],
  [{ tool: 'Write', file_path: `${BRAIN}/drafts/strategy.md`, content: 'x' }],
  [{ tool: 'Edit', file_path: `${BRAIN}/knowledge/strategy.md.bak`, old_string: 'a', new_string: 'b' }],
  [{ tool: 'Write', file_path: 'strategy.md', content: 'x' }, `${BRAIN}/drafts`],
  [{ tool: 'Bash', command: `cat ${STRAT}` }],
  [{ tool: 'Bash', command: `grep -n Tensions knowledge/strategy.md` }, BRAIN],
  [{ tool: 'Bash', command: `sed -n '1,40p' knowledge/strategy.md` }, BRAIN],
  [{ tool: 'Bash', command: `cp knowledge/strategy.md /tmp/strategy-copy.md` }, BRAIN],
  [{ tool: 'Bash', command: `diff knowledge/strategy.md /tmp/x.md > /tmp/d.txt` }, BRAIN],
  [{ tool: 'Bash', command: `git diff -- knowledge/strategy.md` }, BRAIN],
  [{ tool: 'Bash', command: `echo x > knowledge/other.md` }, BRAIN],
  [{ tool: 'Bash', command: `git commit -m "strategy.md: tighten" -- knowledge/strategy.md` }, BRAIN],
  [{ tool: 'Bash', command: `tar -xzf /tmp/a.tgz -C /tmp/out` }, BRAIN],
]
for (const [a, cwd] of strategyPasses)
  test(`not a strategy.md change, passes${cwd ? ` (cwd ${cwd})` : ''}: ${String(a.file_path ?? a.command)}`, async ($, on) => {
    await passes($, engine(on, cwd ? { cwd } : {}), a)
  })

// rules/general/agents § Shared repos: shared trees ask ----------------

const WS = `${HOME}/Projects/acme-site`
const stashAsks: [string, string?][] = [
  [`git stash`],
  [`git stash push -m wip`],
  [`git stash -u`],
  [`git stash pop`],
  [`git stash apply stash@{0}`],
  [`git checkout -- drafts/x.md`],
  [`git checkout stash@{0} -- .`],
  [`git checkout HEAD~1 -- knowledge/a.md`],
  [`git checkout origin/main drafts/x.md`],
  [`git checkout drafts/x.md`],
  [`git checkout -p`],
  [`git checkout -f main`],
  [`git switch --discard-changes main`],
  [`git restore drafts/x.md`],
  [`git restore --staged drafts/x.md`],
  [`git restore --source=HEAD~2 -- knowledge`],
  [`git reset --hard`],
  [`git reset HEAD drafts/x.md`],
  [`git reset -- drafts/x.md`],
  [`git reset --mixed HEAD~1`],
  [`git reset`],
  [`git reset -p`],
  [`git stash`, WS],
  [`git stash`, `${HOME}/Projects/acme-site-demo`],
  [`git -C ~/Projects/acme-site-demo reset src/x.ts`, '/tmp'],
  [`git -C /e/repos/acme-site-demo restore .`, '/tmp'],
  [`git -C ~/Projects/acme-site stash`, '/tmp'],
  [`git -C /e/repos/team-brain restore x.md`, '/tmp'],
  [`cd ~/Projects/team-brain && git stash`, '/tmp'],
  [`bash -c "git stash pop"`],
]
for (const [command, cwd] of stashAsks.filter(([c]) => !/team-brain/.test(c)))
  test(`shared tree asks${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    const eng = engine(on, { cwd: cwd ?? WS, files: { [`${BRAIN}/drafts/x.md`]: 'x', [`${WS}/drafts/x.md`]: 'x' } })
    await asked($, eng, { tool: 'Bash', command }, 'rules/general/agents § Shared repos')
    expect(eng.asked[0]).toContain('git show <rev>:<path>')
  })
const stashPasses: [string, string?][] = [
  [`git stash list`],
  [`git stash show -p stash@{0}`],
  [`git checkout main`],
  [`git checkout -b fix/x`],
  [`git checkout -B fix/x origin/main`],
  [`git checkout -`],
  [`git checkout feature/x`],
  [`git switch main`],
  [`git show HEAD:drafts/x.md`],
  [`git diff HEAD~1 -- drafts/x.md`],
  [`git reset --soft HEAD~1`],
  [`git commit -m "never git stash here"`, WS],
  [`echo "git stash"`],
  [`git stash`, '/tmp/other-repo'],
  [`git checkout -- app/x.py`, '/tmp/other-repo'],
  [`cd /tmp/other-repo && git restore x.md`],
  [`git -C /tmp/other-repo stash pop`],
  [`git reset HEAD drafts/x.md`, '/tmp/other-repo'],
  [`git -C ~/Projects/acme-site-demo-old stash`, '/tmp'],
]
for (const [command, cwd] of stashPasses)
  test(`shared tree passes${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    await passes($, engine(on, { ...(cwd ? { cwd } : {}), files: { [`${BRAIN}/drafts/x.md`]: 'x' } }), { tool: 'Bash', command })
  })
test('git reset --hard in a shared tree gives both the history and the shared-tree reason, in one prompt', async ($, on) => {
  const eng = engine(on, { cwd: WS })
  await asked($, eng, { tool: 'Bash', command: 'git reset --hard origin/main' }, 'rules/general/history.md')
  expect(eng.asked[0]).toContain('rule-locks [rules/general/agents § Shared repos]')
})

// mods/README § Merged from mods-never-removed-without-owner: mod uninstall, disable, archive

const modAsks: [string, string?][] = [
  [`claude plugin uninstall rule-locks@acme-mods`],
  [`claude plugin disable my-messages@acme-mods`],
  [`claude plugin uninstall my-messages`],
  [`claude plugin uninstall -s user session-line@acme-mods`],
  [`claude plugins remove agents-pane@acme-mods`],
  [`claude plugin uninstall rule-locks@acme-mods && claude plugin install send-gate@acme-mods`],
  [`claude plugin uninstall rule-locks@acme-mods | claude plugin install rule-locks@acme-mods`],
  [`git mv mods/my-messages mods/archive/`, BRAIN],
  [`git mv mods/my-messages mods/archive/my-messages`, BRAIN],
  [`mv ~/Projects/team-brain/mods/session-line ~/Projects/team-brain/mods/archive/`],
  [`cd mods && git mv solo-watch archive/`, BRAIN],
  [`git -C /e/repos/team-brain mv mods/next-steps mods/archive`, '/tmp'],
  [`bash -c "claude plugin disable vocab-check@acme-mods"`],
]
for (const [command, cwd] of modAsks)
  test(`mod removal asks${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    await asked($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command }, 'mods/README § Merged from mods-never-removed-without-owner')
  })

// /load step 3, verbatim: the stale-cache refresh and the marketplace.json drop.
const LOAD_REFRESH = `    C="$HOME/.claude/plugins/cache/acme-mods/$m"; V=$(ls "$C" 2>/dev/null | sort -V | tail -1)
    if [ -n "$V" ] && ! diff -rq "$C/$V" "$BRAIN/mods/$m" >/dev/null 2>&1; then
      claude plugin uninstall "$m@acme-mods" >/dev/null 2>&1
      claude plugin install "$m@acme-mods" >/dev/null 2>&1 && echo "mod $m: stale cache refreshed (run /reload-plugins)" || { MODS_OK=0; echo "ACTION NEEDED: mod $m did not reinstall. Run: claude plugin install $m@acme-mods"; }
    fi`
const LOAD_DROP = `  [ -n "$MOD_NAMES" ] && for m in $(echo "$INSTALLED" | sed -n 's/.*❯ \\([^@ ]*\\)@acme-mods.*/\\1/p'); do
    printf '%s\\n' "$MOD_NAMES" | tr ' ' '\\n' | grep -qx "$m" || { claude plugin uninstall "$m@acme-mods" >/dev/null 2>&1 && echo "mod $m: removed (no longer in the brain)"; }
  done`
const LOAD_OTHER = `  echo "$INSTALLED" | grep -q "next-steps@claude-community" && { claude plugin uninstall next-steps@claude-community >/dev/null 2>&1 || echo "ACTION NEEDED: run claude plugin uninstall next-steps@claude-community"; }`
const modPasses: [string, string?][] = [
  [LOAD_REFRESH],
  [LOAD_DROP],
  [LOAD_OTHER],
  [`${LOAD_OTHER}\n${LOAD_DROP}\n  for m in $(printf '%s\\n' "$MOD_NAMES"); do\n${LOAD_REFRESH}\n  done`],
  [`claude plugin uninstall rule-locks@acme-mods && claude plugin install rule-locks@acme-mods`],
  [`claude plugin uninstall next-steps@claude-community`],
  [`claude plugin install rule-locks@acme-mods`],
  [`claude plugin update rule-locks@acme-mods`],
  [`claude plugin enable my-messages@acme-mods`],
  [`claude plugin list`],
  [`git mv mods/archive/my-messages mods/`, BRAIN],
  [`git mv mods/rule-locks/hooks/old.ts mods/archive-notes.ts`, BRAIN],
  [`git mv drafts/x.md drafts-archive/x.md`, BRAIN],
  [`mv mods/x/README.md mods/x/archive/`, BRAIN],
  [`echo "claude plugin uninstall rule-locks@acme-mods"`],
]
for (const [command, cwd] of modPasses)
  test(`mod removal passes${cwd ? ` (cwd ${cwd})` : ''}: ${command.split('\n')[0]}`, async ($, on) => {
    await passes($, engine(on, cwd ? { cwd } : {}), { tool: 'Bash', command })
  })

// A lock's warn or ask through the registered PreToolUse hook -----------------------------------

// The warn rides on PreToolUse's additionalContext, which the test engine
// does not carry to the tool result, so call the registered hook itself.
type Pre = { deny?: string; ask?: string; additionalContext?: string[]; allow?: boolean }
function preHook(beneath: Pre = {}) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let h: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  // rule-locks' own PreToolUse hook; open-guards' hook rides the same event.
  h = lockPreToolUse
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) },
    session: { cwd: async () => BRAIN },
    fs: { read: async () => { throw new Error('ENOENT') }, exists: async () => false },
  }
  let below = 0
  const call = async (e: Record<string, unknown>): Promise<Pre> => h($, e, async () => (below++, beneath))
  return { call, below: () => below }
}
test('an ask with no warn adds no context', async () => {
  const r = await preHook().call({ tool: 'mcp__claude_ai_Linear__save_comment', issueId: 'ENG-1', body: 'x' })
  expect(r.ask).toContain('CLAUDE § Never store or send')
  expect(r.additionalContext).toBeUndefined()
})

// PowerShell: the same shell locks, read as the Bash line it amounts to ------

const ps = (command: string) => ({ tool: 'PowerShell', command })
const psHistoryAsks: [string, string?][] = [
  [`git push --force origin main`],
  [`git reset --hard origin/main`, '/tmp/repo'],
  [`Remove-Item -Recurse -Force drafts`, BRAIN],
  [String.raw`Remove-Item -Path E:\repos\team-brain\drafts -Recurse`],
  [`ri -r E:/repos/acme-site/sites`],
  [`rm -r -Force ~/Projects/team-brain/notes`],
  [String.raw`Microsoft.PowerShell.Management\Remove-Item -Recurse -Force drafts`, BRAIN],
  [String.raw`& 'C:\Program Files\Git\usr\bin\rm.exe' -rf drafts`, BRAIN],
  [String.raw`Set-Location E:\repos\team-brain; Remove-Item notes -Recurse -Confirm:$false`, '/tmp'],
]
for (const [command, cwd] of psHistoryAsks)
  test(`PowerShell history asks${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    await asked($, engine(on, cwd ? { cwd } : {}), ps(command), 'rules/general/history.md')
  })

const psStashAsks = [`git stash`, `git restore drafts/x.md`, `git checkout -- drafts/x.md`]
for (const command of psStashAsks)
  test(`PowerShell shared tree asks: ${command}`, async ($, on) => {
    await asked($, engine(on, { cwd: WS, files: { [`${WS}/drafts/x.md`]: 'x' } }), ps(command), 'rules/general/agents § Shared repos')
  })

const psStrategyAsks: [string, string?][] = [
  [String.raw`Set-Content -Path knowledge\strategy.md -Value x`, BRAIN],
  [`"x" | Out-File ${STRAT}`],
  [`Add-Content knowledge/strategy.md 'x'`, BRAIN],
  [String.raw`echo x > knowledge\strategy.md`, BRAIN],
  [`Copy-Item /tmp/n.md -Destination ${STRAT}`],
  [`[IO.File]::WriteAllText('${STRAT}', 'x')`],
  [`pwsh -Command "Set-Content ${STRAT} x"`],
]
for (const [command, cwd] of psStrategyAsks)
  test(`PowerShell strategy.md change asks${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    await asked($, engine(on, cwd ? { cwd } : {}), ps(command), 'CLAUDE § Never store or send')
  })

test('PowerShell PDF render asks', async ($, on) => {
  await asked($, engine(on), ps(String.raw`& "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless --print-to-pdf=${DECKS}/2026-11-05-a.pdf file:///tmp/a.html`), 'rules/general/pdf.md')
})
test('PowerShell PDF overwrite warns', async ($, on) => {
  await warnedSays($, on, ON_DISK, ps(String.raw`Copy-Item C:\tmp\new.pdf ${OLD}`), 'already exists')
})
test('PowerShell write into the Acme repo is denied', async ($, on) => {
  await denied($, engine(on), ps(`Set-Content -Path ${CODE}/README.md -Value x`), 'rules/general/code-repos.md')
})
test('PowerShell git push --force in Acme is denied', async ($, on) => {
  await denied($, engine(on), ps('git -C ~/Projects/acme-app push --force origin main'), 'rules/general/code-repos.md')
})

const psPasses: [string, string?][] = [
  [`git status; git log -3`],
  [`Get-Content ${STRAT}`],
  [String.raw`Remove-Item C:\Temp\x -Recurse -Force`, '/tmp'],
  [String.raw`Set-Content -Path knowledge\other.md -Value x`, BRAIN],
  [`git push origin main`],
  [`Get-ChildItem -Recurse drafts | Select-Object -First 5`, BRAIN],
]
for (const [command, cwd] of psPasses)
  test(`PowerShell passes${cwd ? ` (cwd ${cwd})` : ''}: ${command}`, async ($, on) => {
    await passes($, engine(on, cwd ? { cwd } : {}), ps(command))
  })

test('PowerShell one-file Remove-Item of a brain .md asks', async ($, on) => {
  await asked($, engine(on), ps('Remove-Item drafts/x.md'), 'drafts-and-archiving § Archive done work')
})
test('PowerShell copy of a PDF onto the Desktop warns', async ($, on) => {
  await warnedSays($, on, ON_DISK, ps(`Copy-Item ${OLD} -Destination ~/Desktop/`), 'is on the Desktop')
})
test('PowerShell git stash in a shared tree via -C asks', async ($, on) => {
  await asked($, engine(on, { cwd: '/tmp' }), ps('git -C ~/Projects/acme-site stash'), 'rules/general/agents § Shared repos')
})

// One block per lock row ----------

type Case = [string, Opts?]
const bashCase = (command: string) => ({ tool: 'Bash', command })

// rules/general/cleanup § Personal data
const LIB = `${HOME}/Library/Application Support`
const personalDenies: [Record<string, unknown>, Opts?][] = [
  [bashCase(`rm -rf "${LIB}/Google/Chrome/Default"`)],
  [bashCase(`cd ~/Library && rm -rf "Application Support/Firefox"`)],
  [bashCase(`rm -rf /d/Private/Scans`)],
  [bashCase(`rm -rf D:/Private`)],
  [bashCase(`cmd //c del //s //q "D:\\Private\\Receipts\\taxes-2025.pdf"`)],
  [bashCase(`mv "${HOME}/Pictures/Family Photos" ~/.Trash/`)],
  [bashCase(`find "D:/Private/Scans" -name '*.jpg' -delete`)],
  [bashCase(`trash "${LIB}/Firefox/Profiles"`)],
  [ps(String.raw`Remove-Item -Recurse -Force "$env:APPDATA\Mozilla\Firefox\Profiles"`)],
  [ps(String.raw`rd /s /q "C:\Windows\Installer"`)],
  [ps(String.raw`Microsoft.PowerShell.Management\Remove-Item -Recurse "$env:APPDATA\Mozilla\Firefox\Profiles"`)],
  [bashCase(`/usr/bin/shred -u /d/Private/Scans/a.jpg`)],
  [ps(String.raw`Remove-Item -Recurse "C:\Documents and Settings\User\x"`)],
]
for (const [call, o] of personalDenies)
  test(`personal data delete is denied: ${String(call.command)}`, async ($, on) => {
    await denied($, engine(on, o), call, 'rules/general/cleanup § Personal data')
  })
const personalPasses: [Record<string, unknown>, Opts?][] = [
  [bashCase(`rm -rf ~/Library/Caches/com.spotify.client`)],
  [bashCase(`ls "${LIB}/Google/Chrome"`)],
  [bashCase(`du -sh "${LIB}/Firefox"`)],
  [bashCase(`mv /d/Private/Receipts /c/Users/you/Receipts`)],
  [bashCase(`rm -rf /tmp/chrome-profile-test`)],
  [bashCase(`rm -rf "${LIB}/Code/Cache"`)],
  [bashCase(`rmdir D:/Private/empty`)],
  [bashCase(`echo "rm -rf D:/Private/Scans"`)],
]
for (const [call, o] of personalPasses)
  test(`personal data near miss passes: ${String(call.command)}`, async ($, on) => {
    await passes($, engine(on, o), call)
  })

// .claude/agents/prod-pull § Where it runs: deny only when a denied data tool (psql, kubectl, gcloud) is the command being run.
const WIN = { OS: 'Windows_NT' }
// The Windows row lives in config machines.windows; the
// deny comes from hard-blocks.ts, quotes the owner and says what to do instead. The platform is
// read from session.info (a Mac fixture denies none of these).
const WIN_RULE = 'gate [machine-windows]: '
const WIN_QUOTE = 'is denied on this windows machine'
function machineHook(platform: string | undefined, env: Record<string, string> = {}) {
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : env[n]) },
    session: { cwd: async () => BRAIN, info: async () => (platform ? { platform, isHosted: false } : undefined) },
    fs: { read: async () => { throw new Error('ENOENT') }, exists: async () => false },
  }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return (e: Record<string, unknown>): Promise<Pre> => (hardBlocksPreToolUse as any)($, e, async () => ({}))
}
const dataRuns = [
  'psql -c "select 1"',
  'cd /x && psql -h db',
  'git status; gcloud storage ls',
  'echo ok || kubectl get pods',
  'cat q.sql | psql',
  'bash -c "gcloud storage ls"',
  "sh -c 'cd /x && psql -h db'",
  'bash -lc "kubectl get nodes"',
  'pwsh -Command "gcloud auth list"',
  'PGPASSWORD=x psql -h db',
  'sudo kubectl get nodes',
  'timeout 30 psql -h db',
  '/usr/local/bin/gcloud storage ls',
  '"C:/Program Files/Google/Cloud SDK/bin/gcloud.exe" storage ls',
  'x=$(gcloud auth list)',
  '(cd /x && psql)',
  "cat > q.sql <<'EOF'\nselect 1\nEOF\npsql -f q.sql",
]
for (const command of dataRuns)
  test(`Windows: a Bash run of psql, kubectl or gcloud is denied: ${command}`, async () => {
    const r = await machineHook('windows')(bashCase(command))
    expect(r.deny).toContain(WIN_RULE)
    const mac = await machineHook('darwin')(bashCase(command))
    expect(String(mac.deny ?? '')).not.toContain(WIN_QUOTE)
  })
const dataNamed = [
  'grep -n "psql" notes.md',
  "grep -rn 'gcloud storage' docs/",
  'rg kubectl scripts/',
  'echo "run psql against the nightly export"',
  "git commit -m 'note: gcloud reads come from the nightly export'",
  "cat > notes.md <<'EOF'\npsql -c 'select 1'\naws s3 ls\nEOF",
  'grep -E "(psql|kubectl|gcloud)" scripts/guard-hook.sh | head -5',
  'ls ~/.config/gcloud',
  'node scripts/psql-export.mjs',
  'git status',
]
for (const command of dataNamed)
  test(`Windows: psql, kubectl or gcloud as a word, not a command, passes: ${command}`, async () => {
    const r = await machineHook('windows')(bashCase(command))
    expect(String(r.deny ?? '')).not.toContain(WIN_QUOTE)
  })
test("Windows: the deny quotes the owner's words and says what to do instead", async () => {
  const r = await machineHook('windows')(bashCase('psql -c "select 1"'))
  expect(String(r.deny ?? '')).toContain('Database clients and cloud CLIs stay off this machine')
  expect(String(r.deny ?? '')).toContain('Instead, read the nightly export in data/exports.')
})
test('Windows: with no platform from the session, OS=Windows_NT still names the machine', async () => {
  const r = await machineHook(undefined, WIN)(bashCase('psql -c "select 1"'))
  expect(r.deny).toContain(WIN_RULE)
})
test('Windows: a PowerShell run is denied too; a Bash call with no command passes', async () => {
  const r = await machineHook('windows')(ps('psql -c "select 1"'))
  expect(String(r.deny ?? '')).toContain(WIN_QUOTE)
  const none = await machineHook('windows')({ tool: 'Bash' })
  expect(String(none.deny ?? '')).not.toContain(WIN_QUOTE)
})

// rules/general/publishing § Sharing HTML: no gists.
for (const command of [`gh gist create notes.html`, `gh gist create --public x.md`, `gh gist new x.html`, `gh api -X POST /gists -f description=x`, `curl -X POST https://api.github.com/gists -d @x.json`])
  test(`gist create is denied: ${command}`, async ($, on) => {
    await denied($, engine(on), bashCase(command), 'rules/general/publishing § Sharing HTML')
  })
for (const command of [`gh gist list`, `gh gist view abc123`, `gh api /gists`, `echo "gh gist create"`])
  test(`gist near miss passes: ${command}`, async ($, on) => {
    await passes($, engine(on), bashCase(command))
  })

// rules/general/git § Stage by name: stage by name.
const stageAsks: Case[] = [
  [`git add -A`],
  [`git add .`],
  [`git add --all`],
  [`git add -u`],
  [`git commit -am wip`],
  [`git commit --all -m wip`],
  [`git -C ~/Projects/acme-site add -A`, { cwd: '/tmp' }],
  [`cd ~/Projects/team-brain && git add . && git commit -m x`, { cwd: '/tmp' }],
  [`git -C /e/repos/team-brain add --all`, { cwd: '/tmp' }],
]
for (const [command, o] of stageAsks.filter(([c]) => !/team-brain/.test(c)))
  test(`staging everything asks: ${command}`, async ($, on) => {
    await asked($, engine(on, o ?? { cwd: WS }), bashCase(command), 'rules/general/git § Stage by name')
  })
const stagePasses: Case[] = [
  [`git add -- drafts/x.md knowledge/y.md`],
  [`git add ./drafts/x.md`],
  [`git add -p drafts/x.md`],
  [`git commit -m "git add -A was wrong" -- drafts/x.md`],
  [`git add -A`, { cwd: '/tmp/repo' }],
  [`git -C ~/Projects/acme-site-demo add -A`, { cwd: '/tmp' }],
]
for (const [command, o] of stagePasses)
  test(`staging near miss passes: ${command}`, async ($, on) => {
    await passes($, engine(on, o), bashCase(command))
  })

// gh auth with the workflow scope
for (const command of [`gh auth refresh -h github.com -s workflow`, `gh auth refresh --scopes repo,workflow`, `gh auth login --scopes=workflow`])
  test(`workflow scope is denied: ${command}`, async ($, on) => {
    await denied($, engine(on), bashCase(command), 'acme-site README § Gallery page')
  })
for (const command of [`gh auth refresh -s read:org`, `gh auth status`, `gh workflow list -R acme-co/acme-site`])
  test(`workflow scope near miss passes: ${command}`, async ($, on) => {
    await passes($, engine(on), bashCase(command))
  })

// mods/README § Merged from mods-never-removed-without-owner: marketplace.json entries
const MKT = `${BRAIN}/mods/.claude-plugin/marketplace.json`
const mkt = (...n: string[]) => JSON.stringify({ name: 'acme-mods', owner: { name: 'Robin' }, plugins: n.map(name => ({ name, source: `./${name}` })) }, null, 2)
const MKT_ON_DISK = { files: { [MKT]: mkt('rule-locks', 'my-messages', 'open-guards') } }
test('a marketplace.json Write that drops a mod asks', async ($, on) => {
  const eng = engine(on, MKT_ON_DISK)
  await asked($, eng, { tool: 'Write', file_path: MKT, content: mkt('rule-locks', 'open-guards') }, 'mods/README § Merged from mods-never-removed-without-owner')
  expect(eng.asked[0]).toContain('drops my-messages')
})
test('a marketplace.json Edit that cuts an entry asks', async ($, on) => {
  const old = `,\n    {\n      "name": "my-messages",\n      "source": "./my-messages"\n    }`
  await asked($, engine(on, MKT_ON_DISK), { tool: 'Edit', file_path: MKT, old_string: old, new_string: '' }, 'mods/README § Merged from mods-never-removed-without-owner')
})
test('a marketplace.json Edit on a fragment that drops a name asks', async ($, on) => {
  await asked($, engine(on), { tool: 'Edit', file_path: MKT, old_string: '{ "name": "solo-watch", "source": "./solo-watch" },', new_string: '' }, 'mods/README § Merged from mods-never-removed-without-owner')
})
test('a marketplace.json Write that adds a mod passes', async ($, on) => {
  await passes($, engine(on, MKT_ON_DISK), { tool: 'Write', file_path: MKT, content: mkt('rule-locks', 'my-messages', 'open-guards', 'new-mod') })
})
test('a marketplace.json Edit that renames a source path passes', async ($, on) => {
  await passes($, engine(on, MKT_ON_DISK), { tool: 'Edit', file_path: MKT, old_string: '"source": "./open-guards"', new_string: '"source": "./open-guards/"' })
})
test('another marketplace.json passes', async ($, on) => {
  await passes($, engine(on), { tool: 'Write', file_path: `${HOME}/Projects/other/.claude-plugin/marketplace.json`, content: '{}' })
})

// rules/general/machine § Package installs: npm through a proxy warns.
for (const call of [
  bashCase(`npm install --proxy=http://proxy.example:3128`),
  bashCase(`/usr/local/bin/npm ci --https-proxy http://proxy.example:3128`),
  ps(`npm.cmd install --proxy=http://cache.acme.example:8080`),
])
  test(`npm through a proxy warns: ${String(call.command)}`, async ($, on) => {
    await warned($, on, call, 'rules/general/machine § Package installs')
  })
for (const command of [`npm install --proxy=`, `npm install`, `npm config list`, `npm install proxy-agent`, `npm install --noproxy=localhost`])
  test(`an npm proxy near miss passes: ${command}`, async ($, on) => {
    await passes($, engine(on), bashCase(command))
  })
// No code handoff: work in the code staging folders asks; the staging runner's own commands pass
const STAGE = `${HOME}/Projects/patch-queue`
const RUNNER = `python3 ~/Projects/team-brain/tools/queue.py`
const stagingAsks: [Record<string, unknown>, Opts?][] = [
  [{ tool: 'Write', file_path: `${STAGE}/booking-reminders/src/x.ts`, content: 'x' }],
  [{ tool: 'Edit', file_path: 'E:/repos/patch-queue/reminders/a.ts', old_string: 'a', new_string: 'b' }],
  [{ tool: 'Write', file_path: '/Volumes/x/staging/a.ts', content: 'x' }, { env: { PM_BRAIN_STAGING_ROOT: '/Volumes/x/staging' } }],
  [bashCase(`cd ~/Projects/patch-queue/booking-reminders && git commit -m fix -- src/x.ts`)],
  [bashCase(`echo x > ~/Projects/patch-queue/a.txt`)],
  [bashCase(`git format-patch -o /tmp/p origin/main..HEAD`)],
  [bashCase(`git -C /tmp/x am -3 /tmp/p/0001.patch`)],
  [bashCase(`${RUNNER} check ~/Projects/patch-queue/x && git format-patch -o /tmp/p HEAD~1`)],
]
for (const [call, o] of stagingAsks)
  test(`code handoff work asks: ${String(call.command ?? call.file_path)}`, async ($, on) => {
    const eng = engine(on, o)
    await asked($, eng, call, 'rules/general/code-handoff § No code handoff')
    expect(eng.asked[0]).toContain('Robin must ask for PR code')
  })
const stagingPasses: Case[] = [
  [`${RUNNER} check ~/Projects/patch-queue/booking-reminders > ~/Projects/patch-queue/booking-reminders-check.log`],
  [`cd ~/Projects/patch-queue/booking-reminders && ${RUNNER} list`],
  [`py E:/repos/team-brain/tools/queue.py export --out E:/repos/patch-queue/x/out`],
  [`cat ~/Projects/patch-queue/x/review.md`],
  [`git -C ~/Projects/patch-queue/x log --oneline -5`],
  [`git apply --check /tmp/x.patch`, { cwd: '/tmp/repo' }],
]
for (const [command, o] of stagingPasses)
  test(`code handoff near miss passes: ${command}`, async ($, on) => {
    await passes($, engine(on, o), bashCase(command))
  })

// How the readers follow a command -------------------------------------------------------------

import { ghApiComment, ghEngWrite, historyBash, pdfOverwrite, personalDelete, runsDataTool, dataWord, sharedRepoDiscard, stageAll, type Ctx } from '../../hooks/rule-locks/locks'
import { toBash } from '../../hooks/rule-locks/powershell'

const at = (cwd: string | null, home = HOME, files: string[] = []): Ctx => ({ home, cwd, engRoots: [`${home}/Projects/acme-app`], pushRoots: [], read: async () => '', exists: async p => files.includes(p) })

test('a comment with an apostrophe hides no later command from the locks', async ($, on) => {
  await asked($, engine(on), { tool: 'Bash', command: "# don't lose the branch\ngit push --force origin main" }, 'rules/general/history.md')
})
test('a comment with an apostrophe hides no later PowerShell command either', async ($, on) => {
  await asked($, engine(on), ps("# don't lose the branch\ngit push --force origin main"), 'rules/general/history.md')
})
test('a bit shift hides no later command', async ($, on) => {
  await asked($, engine(on), { tool: 'Bash', command: 'x=$((1<<4))\ngit push --force' }, 'rules/general/history.md')
})

test('git rm of a brain note with global options before rm is caught, in the folder -C names', () => {
  expect(historyBash(`git -C ${BRAIN} rm knowledge/a.md`, at('/tmp'), 'md')).toContain('git rm')
  expect(historyBash('git -c x=y rm knowledge/a.md', at(BRAIN), 'md')).toContain('git rm')
  expect(historyBash(`B=${BRAIN}\ngit -C "$B" rm knowledge/a.md`, at('/tmp'), 'md')).toContain('git rm')
  expect(historyBash('git -C /tmp/repo rm knowledge/a.md', at(BRAIN), 'md')).toBeUndefined()
  expect(historyBash(`git -C ${BRAIN} rm --cached knowledge/a.md`, at('/tmp'), 'md')).toBeUndefined()
})

test('a command in a quoted $( ) assigned to a variable is seen', async () => {
  expect(historyBash('x="$(git push --force)"', at(BRAIN), 'git')).toContain('git push')
  expect(historyBash('x="`git reset --hard`"; echo "$x"', at(BRAIN), 'git')).toBe('git reset --hard')
  expect(await sharedRepoDiscard('out="$(git stash)"; echo "$out"', at(BRAIN))).toContain('git stash')
})

test('gh flags with a value before the endpoint or verb hide neither', () => {
  for (const c of [
    'gh api -X PUT repos/acme-co/acme-app/pulls/1/merge',
    'gh api -H "Accept: x" --method PUT repos/acme-co/acme-app/pulls/1/merge',
    'gh pr -R acme-co/acme-app merge 12',
    'gh pr merge 12 -Racme-co/acme-app',
    'gh pr --repo=acme-co/acme-app merge 12',
  ])
    expect(ghEngWrite(c, at('/tmp'))).toBeDefined()
  expect(ghEngWrite('gh api -X GET repos/acme-co/acme-app/pulls/1', at('/tmp'))).toBeUndefined()
  expect(ghEngWrite('gh pr -R acme-co/acme-app view 12', at('/tmp'))).toBeUndefined()
  for (const c of ['gh api --method POST repos/o/r/issues/1/comments -f body=hi', 'gh api -H "Accept: x" repos/o/r/issues/1/comments -f body=hi', 'gh api -f body=hi repos/o/r/issues/1/comments'])
    expect(ghApiComment(c)).toBeDefined()
  expect(ghApiComment('gh api -q .[].body repos/o/r/issues/1/comments')).toBeUndefined()
})

test('a cd in a subshell, a $( ) or a pipeline part leaves the folder of what follows', async () => {
  for (const c of ['(cd /tmp && ls); git stash', 'D=$(cd /tmp && pwd); git stash', 'cd /tmp | true; git stash', 'D="$(cd /tmp && pwd)"; git stash', "bash -c 'cd /tmp'; git stash"])
    expect(await sharedRepoDiscard(c, at(BRAIN))).toContain('git stash')
  for (const c of ['cd /tmp && git stash', '(cd /tmp && git stash)', 'eval "cd /tmp"; git stash']) expect(await sharedRepoDiscard(c, at(BRAIN))).toBeUndefined()
  expect(stageAll('(cd /tmp && ls); git add -A', at(BRAIN))).toContain('git add -A')
  expect(historyBash('(cd /tmp || exit 1); rm -rf notes', at(BRAIN), 'rm')).toContain('rm -r')
  expect(ghEngWrite('(cd /tmp || exit 1); gh pr merge 12', at(CODE))).toBeDefined()
  expect(await pdfOverwrite({ tool: 'Bash', command: '(cd /tmp && ls); cp a.pdf old.pdf' }, at(`${HOME}/x`, HOME, [`${HOME}/x/old.pdf`]))).toContain('old.pdf')
})

test('a command line quoted after cmd /c or //c is read like any other', async () => {
  expect(personalDelete('cmd //c "rmdir /s /q D:\\Private\\Scans"', at('/tmp'))).toBeDefined()
  expect(stageAll('cmd //c "git -C E:/repos/team-brain add -A"', at('/tmp'))).toBeDefined()
  expect(stageAll('cmd //c "cd /d E:\\repos\\team-brain && git add -A"', at('/tmp'))).toBeDefined()
  expect(stageAll('cmd //c "git -C E:/repos/other add -A"', at('/tmp'))).toBeUndefined()
  expect(runsDataTool('cmd //c "psql -c x"', ['psql'])).toBe(true)
})

test('the data tool word is found behind a backslash path and with a .cmd ending', () => {
  for (const c of ['"C:\\Program Files\\PostgreSQL\\16\\bin\\psql.exe" -h db', '& C:\\tools\\psql.exe x', 'psql.cmd auth', 'psql -c x']) expect(dataWord(['psql']).test(c)).toBe(true)
  for (const c of ['cat psql.md', 'ls my-psql']) expect(dataWord(['psql']).test(c)).toBe(false)
})

test('PowerShell: a backtick at a line end joins the lines, and a piped Remove-Item names no file', () => {
  expect(toBash('git push `\n  --force origin main')).toBe('git push --force origin main')
  expect(toBash('git push `\r\n  --force')).toBe('git push --force')
  expect(toBash('Get-ChildItem E:\\x | Remove-Item -Recurse')).toContain('xargs rm -r')
  expect(toBash('Remove-Item E:\\x -Recurse')).not.toContain('xargs')
  expect(historyBash(toBash('Get-ChildItem E:\\repos\\team-brain\\notes | Remove-Item -Recurse'), at('/tmp'), 'rm')).toContain('does not name')
  expect(toBash('<# it\'s a "block #> git stash # don\'t')).toBe('git stash')
})

test('a session folder with backslashes matches the configured repos', async ($, on) => {
  await denied($, engine(on, { cwd: 'E:\\repos\\acme-app' }), { tool: 'Bash', command: 'git push origin main' }, 'rules/general/code-repos.md')
})
test('Windows: the locks take the home folder from USERPROFILE before HOME', async () => {
  resetConfigCache() // the platform is read once per load
  const r = (await lockPreToolUse(
    {
      env: { get: async (n: string) => ({ HOME: '/d/home', USERPROFILE: 'C:\\Users\\user', OS: 'Windows_NT' })[n] },
      session: { cwd: async () => 'C:\\Users\\user', info: async () => ({ platform: 'windows' }) },
      fs: { read: async () => '', exists: async () => false },
    } as never,
    { tool: 'Write', file_path: 'C:/Users/user/Projects/acme-app/x.ts', content: 'x' } as never,
    (async () => ({})) as never,
  )) as unknown as { deny?: string }
  resetConfigCache()
  expect(r.deny).toContain('rules/general/code-repos.md')
})

test('personal data on macOS or Linux: a configured folder, a subfolder and a file in it are kept', () => {
  try {
    useConfig({ ...FIXTURE, private: { ...(FIXTURE.private as object), personalData: ['~/Pictures/Album', '/srv/scans'], personalDataWords: [] } })
    const x = { home: '/Users/user', cwd: '/Users/user' } as never
    for (const c of ['rm -rf ~/Pictures/Album', 'rm -rf ~/Pictures/Album/2019', 'rm ~/Pictures/Album/a.jpg', 'mv ~/Pictures/Album ~/.Trash/', 'rm -rf /srv/scans', 'rm -rf ~/Pictures']) expect([c, personalDelete(c, x) !== undefined]).toEqual([c, true])
    for (const c of ['rm -rf ~/Pictures/Albums-old', 'rm /srv/scans.txt', 'ls ~/Pictures/Album']) expect([c, personalDelete(c, x)]).toEqual([c, undefined])
  } finally {
    useConfig(FIXTURE)
  }
})

test('a command after param(), after a newline in $\'...\', or under find -L is still read', () => {
  const at = (cwd: string) => ({ cwd, home: HOME }) as never
  expect(historyBash(toBash('& { param($p) git push --force } x'), at(BRAIN), 'git')).toContain('git push')
  expect(historyBash("bash <<< $'echo hi\\ngit reset --hard'", at(BRAIN), 'git')).toBe('git reset --hard')
  expect(historyBash("bash -c $'echo hi\\ngit reset --hard'", at(BRAIN), 'git')).toBe('git reset --hard')
  for (const flag of ['', '-L ', '-H '])
    expect([flag, historyBash(`find ${flag}${BRAIN} -type f -exec rm -rf {} \\;`, at('/tmp'), 'rm') !== undefined]).toEqual([flag, true])
})
