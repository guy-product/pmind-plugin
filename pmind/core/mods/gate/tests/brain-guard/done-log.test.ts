import { expect } from 'claude-code/testing'
import { testWith } from '../fixture'
import type { On } from 'claude-code'
import { doneLogPreToolUse, isDoneLog, shellWrites } from '../../hooks/brain-guard/done-log'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

// The done log is built weekly by a script, never by hand.
const BRAIN = '/Users/me/Projects/team-brain'
// The session folder is the brain root: no HOME here, so the root is given in full.
const test = testWith({ ...FIXTURE, brainRoot: BRAIN })
const MAC = `${BRAIN}/knowledge/org/done-log.md`
const WIN = 'E:\\repos\\team-brain\\knowledge\\org\\done-log.md'
const GITBASH = '/e/repos/team-brain/knowledge/org/done-log.md'
const MSG = /is written by core\/scripts\/build-done-log\.py\. Rerun it instead of editing the done log by hand\./

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = any

function engine(on: On, cwd = BRAIN) {
  // No HOME: the other brain-guard modules' brain-path checks stay out of this module's tests.
  on('env.get', () => ({ value: undefined }))
  on('session.cwd', () => ({ value: cwd }))
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ deny: 'ENOENT' }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  RAN = () => ran
  CWD = cwd
  return { ran: () => ran }
}
let RAN = () => 0
let CWD = BRAIN

async function denied($: T, call: Record<string, unknown>) {
  // This check warns before the write; the call runs, and the
  // module's own hook, called directly, carries the text (the test engine drops additionalContext).
  const before = RAN()
  const r = await $.tool.call(call)
  expect(r.isError).toBeUndefined()
  expect(RAN()).toBe(before + 1)
  const fake = { env: { get: async () => undefined }, session: { cwd: async () => CWD }, fs: { exists: async () => false, read: async () => { throw new Error('ENOENT') } } }
  const d = await doneLogPreToolUse(fake as T, call as T, (async () => ({})) as T)
  expect(d.deny).toBeUndefined()
  expect((d.additionalContext ?? []).join('\n')).toMatch(MSG)
}
async function passes($: T, eng: ReturnType<typeof engine>, call: Record<string, unknown>) {
  const before = eng.ran()
  const r = await $.tool.call(call)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
}

test('done log paths: Mac, Windows, Git Bash, worktree; not other knowledge files', () => {
  expect(isDoneLog(MAC)).toBe(true)
  expect(isDoneLog(WIN)).toBe(true)
  expect(isDoneLog(GITBASH)).toBe(true)
  expect(isDoneLog(`${BRAIN}/.claude/worktrees/a1/knowledge/org/done-log.md`)).toBe(true)
  expect(isDoneLog(`${BRAIN}/knowledge/org/work-log.md`)).toBe(false)
  expect(isDoneLog(`${BRAIN}/knowledge/org/done-log.md.bak`)).toBe(false)
  expect(isDoneLog(`${BRAIN}/archive/knowledge/org/done-log-handwritten-to-2026-11-21.md`)).toBe(false)
})

test('hit: Edit, Write and MultiEdit of the done log are denied, Mac and Windows paths', async ($, on) => {
  engine(on)
  for (const file_path of [MAC, WIN, GITBASH, 'knowledge/org/done-log.md']) {
    await denied($, { tool: 'Edit', file_path, old_string: 'a', new_string: 'b' })
    await denied($, { tool: 'Write', file_path, content: '# Done log\n' })
    await denied($, { tool: 'MultiEdit', file_path, edits: [{ old_string: 'a', new_string: 'b' }] })
  }
})

test('subagent edits of the done log are denied too', async ($, on) => {
  engine(on)
  await denied($, { tool: 'Edit', file_path: MAC, old_string: 'a', new_string: 'b', agentId: 'a1' })
})

test('near miss: editing other knowledge files passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Edit', file_path: `${BRAIN}/knowledge/org/work-log.md`, old_string: 'a', new_string: 'b' })
  await passes($, eng, { tool: 'Write', file_path: 'E:\\repos\\team-brain\\knowledge\\org\\team.md', content: 'x' })
})

test('near miss: reading the done log passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Read', file_path: MAC })
})

test('shell: >, >>, sed -i, tee, cp onto it are caught; reads and the build script are not', () => {
  const hit = (c: string, cwd = BRAIN) => shellWrites('Bash', c, cwd, '/Users/me')
  expect(hit('echo x > knowledge/org/done-log.md')).toEqual([MAC])
  expect(hit('echo x >> knowledge/org/done-log.md')).toEqual([MAC])
  expect(hit("sed -i '' 's/a/b/' knowledge/org/done-log.md")).toEqual([MAC])
  expect(hit('echo x | tee -a knowledge/org/done-log.md')).toEqual([MAC])
  expect(hit('cp /tmp/x.md knowledge/org/done-log.md')).toEqual([MAC])
  expect(hit(`echo x >> '${WIN}'`)).toEqual(['E:/repos/team-brain/knowledge/org/done-log.md'])
  expect(hit(`echo x > ${GITBASH}`)).toEqual([GITBASH])
  expect(hit('cd knowledge/org && echo x >> done-log.md')).toEqual([MAC])
  expect(hit('cat knowledge/org/done-log.md')).toEqual([])
  expect(hit('grep -n Left knowledge/org/done-log.md')).toEqual([])
  expect(hit('cat knowledge/org/done-log.md > /tmp/copy.md')).toEqual([])
  expect(hit('python3 core/scripts/build-done-log.py --since 7d')).toEqual([])
  expect(hit('py -3 core/scripts/build-done-log.py --since 7d && git add knowledge/org/done-log.md')).toEqual([])
  expect(hit('echo x > knowledge/org/work-log.md')).toEqual([])
})

test('shell: PowerShell Set-Content and Add-Content of the Windows path are caught', () => {
  const hit = (c: string) => shellWrites('PowerShell', c, 'E:/repos/team-brain', 'C:/Users/me')
  expect(hit(`Set-Content -Path ${WIN} -Value x`).length).toBe(1)
  expect(hit('Add-Content knowledge\\org\\done-log.md x').length).toBe(1)
  expect(hit(`Get-Content ${WIN}`)).toEqual([])
})

test('shell end to end: a Bash write is denied; cat, grep and the build script pass', async ($, on) => {
  const eng = engine(on)
  await denied($, { tool: 'Bash', command: 'echo "- row" >> knowledge/org/done-log.md' })
  await denied($, { tool: 'Bash', command: `sed -i 's/a/b/' ${GITBASH}` })
  await passes($, eng, { tool: 'Bash', command: 'cat knowledge/org/done-log.md' })
  await passes($, eng, { tool: 'Bash', command: 'grep -n Left knowledge/org/done-log.md' })
  await passes($, eng, { tool: 'Bash', command: 'python3 core/scripts/build-done-log.py --since 7d' })
})
