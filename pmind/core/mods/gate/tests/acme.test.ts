import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import { ACME } from './acme-config'
import { testWith, withFixture } from './fixture'

// The acme config run: the gate on a brain whose config has
// no Repos, Locks, Machines, Private paths or test accounts. The gate loads, passes ordinary calls,
// keeps the git-discard denies for the brain root itself, and denies nothing a missing row would name.

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/acme-notes`

function engine(on: On, platform = 'windows', cwd = BRAIN) {
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: cwd }))
  on('session.info', () => ({ value: { platform, isHosted: false } as never }))
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ deny: 'ENOENT' }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { ran: () => ran }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const acme = (name: string, fn: ($: any, on: On) => Promise<void>) =>
  test(name, async ($, on) => {
    const w = withFixture($, on, ACME)
    await fn(w.$, w.on)
  })

acme('acme: ordinary calls run', async ($, on) => {
  const eng = engine(on)
  for (const call of [
    { tool: 'Bash', command: 'ls -la' },
    { tool: 'Bash', command: 'git commit -m x -- notes/a.md' },
    { tool: 'Read', file_path: `${BRAIN}/knowledge/a.md` },
    { tool: 'Write', file_path: `${BRAIN}/drafts/a.md`, content: 'x' },
    { tool: 'Bash', command: 'psql -c "select 1"' },
    { tool: 'Agent', subagent_type: 'prod-pull', description: 'd', prompt: 'p' },
  ]) {
    const r = await $.tool.call(call)
    expect([call.tool, r.isError]).toEqual([call.tool, undefined])
  }
  expect(eng.ran()).toBe(6)
})

acme('acme: git-discard still guards the brain root', async ($, on) => {
  const eng = engine(on)
  for (const command of ['git stash', 'git add -A', 'git commit -am wip', 'git commit -m "save"']) {
    const r = await $.tool.call({ tool: 'Bash', command })
    expect(r.isError).toBe(true)
    expect(r.text).toContain('gate [git-discard]')
  }
  expect(eng.ran()).toBe(0)
})

test('acme: the Hard blocks gate turned off turns git-discard off', async (t, on) => {
  const w = withFixture(t, on, { ...ACME, gate: { ...(ACME.gate as object), gitDiscard: false } })
  const eng = engine(w.on)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const $ = w.$ as any
  for (const command of ['git stash', 'git add -A', 'git commit -m "save"']) {
    const r = await $.tool.call({ tool: 'Bash', command })
    expect(String(r.text ?? '')).not.toContain('gate [git-discard]')
  }
  expect(eng.ran()).toBe(3)
})

testWith({ ...ACME, scope: 'global' })('acme: a repo outside the brain has no git-discard deny', async ($, on) => {
  engine(on, 'darwin', '/tmp/repo')
  const r = await $.tool.call({ tool: 'Bash', command: 'git stash' })
  expect(String(r.text ?? '')).not.toContain('gate [git-discard]')
})
