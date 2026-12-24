import { expect } from 'claude-code/testing'
import { test } from '../fixture'
import type { On } from 'claude-code'
import { archiveMoves, archivedInCommit, commitDir, inArchiveDrafts } from '../../hooks/brain-guard/archive-check'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const NOW = Date.parse('2026-11-04T12:00:00Z')

type Opts = { grep?: string; show?: string; commitAt?: number; top?: string }

function world(on: On, o: Opts = {}) {
  const runs: string[][] = []
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.exists', (_, e) => ({ value: String(e.path).replace(/\\/g, '/').endsWith(`${BRAIN}/INDEX.md`) }))
  on('clock.now', () => ({ value: NOW }))
  on('process.run', (_, e) => {
    runs.push([...e.argv])
    const a = e.argv
    let stdout = ''
    if (a.includes('grep')) stdout = o.grep ?? ''
    if (a.includes('rev-parse')) stdout = `${o.top ?? BRAIN}\n`
    if (a.includes('show')) stdout = `${Math.floor((o.commitAt ?? NOW - 5_000) / 1000)}\n\n${o.show ?? ''}`
    return { value: { exitCode: a.includes('grep') && !o.grep ? 1 : 0, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('classic.PostToolUse', () => ({ additionalContext: ['from beneath'] }))
  return runs
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const bash = ($: any, command: string) => $.classic.PostToolUse({ tool_name: 'Bash', tool_input: { command }, tool_response: {}, tool_use_id: 't1' })

test('archiveMoves finds mv and git mv into drafts-archive/', () => {
  expect(archiveMoves('git mv drafts/2026-10-01-x.md drafts-archive/2026-10/')).toEqual(['drafts/2026-10-01-x.md'])
  expect(archiveMoves('cd /e/repos/team-brain && mv -v "drafts/a b" drafts/c drafts-archive/')).toEqual(['drafts/a b', 'drafts/c'])
  expect(archiveMoves('git -C /e/repos/team-brain mv drafts/x drafts-archive/x')).toEqual(['drafts/x'])
  expect(archiveMoves('mv drafts-archive/x drafts/x')).toEqual([])
  expect(archiveMoves('mv drafts/x drafts/y')).toEqual([])
})

test('a draft move lists files that still name it, source/ ones with the retarget note', async ($, on) => {
  world(on, { grep: 'INDEX.md\nsource/adhoc/2026-10-02-a.md\ndrafts-archive/2026-10-01-x/README.md\n' })
  const r = await bash($, 'git mv drafts/2026-10-01-x drafts-archive/2026-10-01-x')
  expect(r.additionalContext).toHaveLength(2)
  const n = r.additionalContext[1] as string
  expect(n).toContain('archive-check: these brain files still name the draft you archived')
  expect(n).toContain('    - INDEX.md\n')
  // Archives live in archive/drafts/, so the note names that path.
  expect(n).toContain('source/adhoc/2026-10-02-a.md (source/: retarget the link to archive/drafts/, link target only)')
  expect(n).not.toContain('drafts-archive/2026-10-01-x/README.md')
  expect(n).not.toContain('—')
})

test('a draft move nothing links to adds nothing', async ($, on) => {
  world(on)
  expect((await bash($, 'mv drafts/x.md drafts-archive/x.md')).additionalContext).toEqual(['from beneath'])
})

test('a recent commit that archives with no archive log line warns', async ($, on) => {
  world(on, { show: 'R100\tdrafts/x.md\tdrafts-archive/x.md\nM\tINDEX.md' })
  const r = await bash($, 'git commit -m "archive x"')
  expect(r.additionalContext[1]).toContain('archive-check: the last commit archived 1 draft path with no line in archive/README.md § Log')
  expect(r.additionalContext[1]).toContain('  - drafts-archive/x.md')
})

const QUIET: [string, Opts][] = [
  ['with the archive log line', { show: 'R100\tdrafts/x.md\tdrafts-archive/x.md\nM\tarchive/README.md' }],
  ['an hour old', { show: 'R100\tdrafts/x.md\tdrafts-archive/x.md', commitAt: NOW - 3_600_000 }],
  ['with no archive', { show: 'M\tINDEX.md' }],
  ['in another repo', { show: 'R100\tdrafts/x.md\tdrafts-archive/x.md', top: '/Users/user/Projects/acme-site' }],
]
for (const [name, o] of QUIET) {
  test(`a commit ${name} adds nothing`, async ($, on) => {
    const runs = world(on, o)
    expect((await bash($, 'git commit -m x')).additionalContext).toEqual(['from beneath'])
    expect(runs.length).toBeGreaterThan(0)
  })
}

test('add plus delete counts as an archive', () => {
  expect(archivedInCommit('A\tdrafts-archive/y.md\nD\tdrafts/y.md')).toEqual({ archived: ['drafts-archive/y.md'], logged: false })
  expect(archivedInCommit('A\tdrafts-archive/y.md')).toEqual({ archived: [], logged: false })
})

test('other Bash commands run nothing', async ($, on) => {
  const runs = world(on)
  expect((await bash($, 'ls drafts')).additionalContext).toEqual(['from beneath'])
  expect(runs).toHaveLength(0)
})

test('a cd into a Git Bash drive path runs native git at the Windows path', async ($, on) => {
  expect(commitDir('cd /e/repos/team-brain && git commit -m x', 'C:/x', '')).toBe('E:/repos/team-brain')
  expect(commitDir('git -C /c/Users/you/repo commit -m x', 'C:/x', '')).toBe('C:/Users/you/repo')
  expect(commitDir('Set-Location E:/repos/b; git commit -m x', 'C:/x', '')).toBe('E:/repos/b')
  const runs = world(on, { show: 'R100\tdrafts/x.md\tdrafts-archive/x.md' })
  const r = await bash($, 'cd /e/repos/team-brain && git commit -m x')
  expect(runs.find(a => a.includes('rev-parse'))).toContain('E:/repos/team-brain')
  expect(r.additionalContext).toHaveLength(2)
})

test('PowerShell git mv and git commit warn like Bash', async ($, on) => {
  world(on, { grep: 'INDEX.md\n', show: 'R100\tdrafts/x.md\tdrafts-archive/x.md' })
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const ps = (command: string) => ($ as any).classic.PostToolUse({ tool_name: 'PowerShell', tool_input: { command }, tool_response: {}, tool_use_id: 't2' })
  const m = await ps('git mv drafts/x.md drafts-archive/x.md')
  expect(m.additionalContext[1]).toContain('still name the draft you archived')
  const c = await ps('git commit -m "archive x"')
  expect(c.additionalContext[1]).toContain('the last commit archived 1 draft path')
})

test('moves into archive/drafts/ count like drafts-archive/ (archive layout)', () => {
  expect(archiveMoves('git mv drafts/2026-11-01-x archive/drafts/2026-11/2026-11-01-x')).toEqual(['drafts/2026-11-01-x'])
  expect(archiveMoves('mv drafts/a.md archive/drafts/2026-11/')).toEqual(['drafts/a.md'])
  expect(archiveMoves('Move-Item -Path drafts\\x -Destination archive\\drafts\\2026-11\\')).toEqual(['drafts\\x'])
  expect(archiveMoves('mv archive/drafts/2026-11/x drafts/x')).toEqual([])
  expect(archiveMoves('mv drafts/x drafts/y')).toEqual([])
  expect(archivedInCommit('R100\tdrafts/x.md\tarchive/drafts/2026-11/x.md')).toEqual({ archived: ['archive/drafts/2026-11/x.md'], logged: false })
  expect(archivedInCommit('A\tarchive/drafts/2026-11/y.md\nD\tdrafts/y.md')).toEqual({ archived: ['archive/drafts/2026-11/y.md'], logged: false })
  expect(inArchiveDrafts('archive/drafts/2026-11/2026-11-01-x/README.md', '2026-11-01-x')).toBe(true)
  expect(inArchiveDrafts('knowledge/x.md', '2026-11-01-x')).toBe(false)
})

test('a move into archive/drafts/ lists the files that still name it, not the moved copy', async ($, on) => {
  world(on, { grep: 'INDEX.md\nsource/adhoc/2026-10-02-a.md\narchive/drafts/2026-10/2026-10-01-x/README.md\n' })
  const r = await bash($, 'git mv drafts/2026-10-01-x archive/drafts/2026-10/2026-10-01-x')
  const n = r.additionalContext[1] as string
  expect(n).toContain('    - INDEX.md\n')
  expect(n).toContain('(source/: retarget the link to archive/drafts/, link target only)')
  expect(n).not.toContain('archive/drafts/2026-10/2026-10-01-x/README.md')
})

test('PowerShell moves into drafts-archive count too', () => {
  expect(archiveMoves('Move-Item drafts/2026-11-01-x.md drafts-archive/')).toEqual(['drafts/2026-11-01-x.md'])
  expect(archiveMoves('Move-Item -Path drafts\\2026-11-01-x -Destination drafts-archive\\')).toEqual(['drafts\\2026-11-01-x'])
  expect(archiveMoves('mi -Destination drafts-archive/ -Path drafts/a.md')).toEqual(['drafts/a.md'])
  expect(archiveMoves('Move-Item drafts/a.md drafts/b.md')).toEqual([])
})

test('archiveMoves reads the named and joined parameters of Move-Item', () => {
  const D = 'drafts/2026-10-01-x.md'
  for (const c of [
    `Move-Item -Path ${D} -Destination drafts-archive/`,
    `Move-Item -Destination drafts-archive/ -LiteralPath ${D} -Force`,
    `Move-Item -Path:${D} -Destination:drafts-archive/`,
    `mi ${D} -Dest drafts-archive/`,
    `Move-Item ${D} drafts-archive/ -ErrorAction Stop`,
  ]) expect([c, archiveMoves(c)]).toEqual([c, [D]])
})
