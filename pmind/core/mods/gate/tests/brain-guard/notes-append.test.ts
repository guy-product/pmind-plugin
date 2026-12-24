import { expect } from 'claude-code/testing'
import { testWith } from '../fixture'
import type { On } from 'claude-code'
import { isNotesFile, notesPreToolUse, shellRewrites } from '../../hooks/brain-guard/notes-append'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

const BRAIN = '/Users/me/Projects/team-brain'
// The session folder is the brain root: no HOME here, so the root is given in full.
const test = testWith({ ...FIXTURE, brainRoot: BRAIN })
const NOTES = `${BRAIN}/notes/2026-11-12.md`
const CURRENT = '# 2026-11-12\n\n- first line Robin said\n'

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = any

// The engine hands fs hooks the resolved path, on Windows C:\Users\me\..., so files are looked up
// by a normalised key rather than the literal POSIX string.
const key = (p: string) => p.replace(/\\/g, '/').replace(/^[a-zA-Z]:/, '')

function engine(on: On, given: Record<string, string> = { [NOTES]: CURRENT }) {
  // The other brain-guard modules (one plugin) read HOME to find the brain; none
  // here, so their brain-path checks stay out of this module's tests.
  on('env.get', () => ({ value: undefined }))
  const files = Object.fromEntries(Object.entries(given).map(([k, v]) => [key(k), v]))
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.exists', (_, e) => ({ value: key(e.path) in files }))
  on('fs.read', (_, e) => (key(e.path) in files ? { value: files[key(e.path)]! } : { deny: 'ENOENT' }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  RAN = () => ran
  FILES = files
  return { ran: () => ran }
}
let RAN = () => 0
let FILES: Record<string, string> = {}

const edit = (file_path: string, old_string: string, new_string: string) => ({ tool: 'Edit', file_path, old_string, new_string })

async function denied($: T, call: Record<string, unknown>, match: RegExp) {
  // This check warns before the write; the call runs, and the
  // module's own hook, called directly, carries the text (the test engine drops additionalContext).
  const before = RAN()
  const r = await $.tool.call(call)
  expect(r.isError).toBeUndefined()
  expect(RAN()).toBe(before + 1)
  const fake = { env: { get: async () => undefined }, session: { cwd: async () => BRAIN }, fs: { exists: async (p: string) => key(p) in FILES, read: async (p: string) => { if (!(key(p) in FILES)) throw new Error('ENOENT'); return FILES[key(p)]! } } }
  const d = await notesPreToolUse(fake as T, call as T, (async () => ({})) as T)
  expect(d.deny).toBeUndefined()
  expect((d.additionalContext ?? []).join('\n')).toMatch(match)
}
async function passes($: T, eng: ReturnType<typeof engine>, call: Record<string, unknown>) {
  const before = eng.ran()
  const r = await $.tool.call(call)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
}

test('notes paths: brain, worktree, Windows, relative; not other notes folders', () => {
  expect(isNotesFile(NOTES, null)).toBe(true)
  expect(isNotesFile(`${BRAIN}/.claude/worktrees/agent-1/notes/2026-11-12.md`, null)).toBe(true)
  expect(isNotesFile('E:\\repos\\team-brain\\notes\\2026-11-12.md', null)).toBe(true)
  expect(isNotesFile('notes/2026-11-12.md', BRAIN)).toBe(true)
  expect(isNotesFile(`${BRAIN}/knowledge/notes.md`, null)).toBe(false)
  expect(isNotesFile(`${BRAIN}/notes/sub/x.md`, null)).toBe(false)
  expect(isNotesFile('/Users/me/Projects/other/notes/a.md', null)).toBe(false)
  expect(isNotesFile('notes/a.md', '/Users/me/Projects/other')).toBe(false)
})

test('hit: an Edit that rewrites a notes line is denied', async ($, on) => {
  engine(on)
  await denied($, edit(NOTES, '- first line Robin said', '- first line, tidied'), /NOTES-APPEND: .*append only/)
})

test('hit: an Edit that deletes a notes line is denied', async ($, on) => {
  engine(on)
  await denied($, edit(NOTES, '- first line Robin said\n', ''), /NOTES-APPEND/)
})

test('near miss: an Edit that keeps old_string whole and adds after it passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, edit(NOTES, '- first line Robin said\n', '- first line Robin said\n- second line\n'))
})

test('near miss: adding before the kept text passes too', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, edit(NOTES, '# 2026-11-12', '# 2026-11-12\n\n## 10:00'))
})

test('hit: one bad edit in a MultiEdit denies the call', async ($, on) => {
  engine(on)
  await denied(
    $,
    {
      tool: 'MultiEdit',
      file_path: NOTES,
      edits: [
        { old_string: '# 2026-11-12', new_string: '# 2026-11-12\n' },
        { old_string: 'Robin said', new_string: 'Robin meant' },
      ],
    },
    /edit #2/,
  )
})

test('hit: a Write over an existing notes file that drops text is denied', async ($, on) => {
  engine(on)
  await denied($, { tool: 'Write', file_path: NOTES, content: '# 2026-11-12\n\n- new only\n' }, /already exists/)
})

test('near miss: a Write that keeps the whole file and appends passes; a new notes file passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: NOTES, content: `${CURRENT}- appended\n` })
  await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/notes/2026-11-13.md`, content: '# new\n' })
})

test('near miss: rewriting a non-notes brain file is not this mod', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, edit(`${BRAIN}/knowledge/x.md`, 'a', 'b'))
})

test('subagent edits are checked too', async ($, on) => {
  engine(on)
  await denied($, { ...edit(NOTES, 'Robin said', 'Robin wrote'), agentId: 'a1' }, /NOTES-APPEND/)
})

test('near miss: a Write keeping a CRLF notes file whole in LF form passes; dropping a line still denies', async ($, on) => {
  const eng = engine(on, { [NOTES]: CURRENT.replace(/\n/g, '\r\n') })
  await passes($, eng, { tool: 'Write', file_path: NOTES, content: `${CURRENT}- appended\n` })
  await denied($, { tool: 'Write', file_path: NOTES, content: '# 2026-11-12\n' }, /already exists/)
})

test('shell: truncating, in-place and removing writes of a notes file are caught; appends and reads are not', () => {
  const hit = (c: string) => shellRewrites(c, BRAIN)
  expect(hit('echo hi > notes/2026-11-12.md')).toEqual(['notes/2026-11-12.md'])
  expect(hit("sed -i 's/a/b/' notes/2026-11-12.md")).toEqual(['notes/2026-11-12.md'])
  expect(hit('Set-Content -Path notes/2026-11-12.md -Value x')).toEqual(['notes/2026-11-12.md'])
  expect(hit(`rm ${NOTES}`)).toEqual(['notes/2026-11-12.md'])
  expect(hit('echo x | tee notes/2026-11-12.md')).toEqual(['notes/2026-11-12.md'])
  expect(hit('echo hi >> notes/2026-11-12.md')).toEqual([])
  expect(hit('echo x | tee -a notes/2026-11-12.md')).toEqual([])
  expect(hit('Add-Content notes/2026-11-12.md x')).toEqual([])
  expect(hit('cat notes/2026-11-12.md > /tmp/copy.md')).toEqual([])
  expect(hit('grep x notes/2026-11-12.md')).toEqual([])
  expect(hit('echo x > knowledge/notes/a.md')).toEqual([])
})

test('shell: a Bash rewrite of a notes file is denied end to end', async ($, on) => {
  engine(on)
  await denied($, { tool: 'Bash', command: 'echo new > notes/2026-11-12.md' }, /NOTES-APPEND: this command/)
})

test('shell: creating a new notes file with > passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Bash', command: 'echo "# 2026-11-13" > notes/2026-11-13.md' })
})

test('shell: every write preserve.ts reads counts, and only appends pass', () => {
  const N = 'notes/2026-11-12.md'
  const bash = (c: string) => shellRewrites(c, BRAIN)
  const ps = (c: string) => shellRewrites(c, BRAIN, '', 'PowerShell')
  for (const c of [`cp /tmp/x.md ${N}`, `perl -pi -e 's/a/b/' ${N}`, `git rm ${N}`, `cd notes && rm 2026-11-12.md`, `cd /tmp && echo x > ../Users/me/Projects/team-brain/${N}`]) expect([c, bash(c)]).toEqual([c, [N]])
  for (const c of [`Clear-Content ${N}`, `Copy-Item C:/tmp/x.md ${N}`, `'x' | Tee-Object ${N}`, `sc ${N} x`]) expect([c, ps(c)]).toEqual([c, [N]])
  for (const c of [`echo a >> ${N} && echo b >> ${N}`, `echo x | tee --append ${N}`]) expect([c, bash(c)]).toEqual([c, []])
  for (const c of [`'x' | Out-File ${N} -Append`, `'x' | Tee-Object ${N} -Append`, `ac ${N} x`, `'x' >> ${N}`]) expect([c, ps(c)]).toEqual([c, []])
})

test('a notes path with .. in it is still a notes file', () => {
  expect(isNotesFile(`${BRAIN}/drafts/../notes/2026-11-12.md`, null)).toBe(true)
  expect(isNotesFile('../notes/2026-11-12.md', `${BRAIN}/drafts`)).toBe(true)
  expect(isNotesFile(`${BRAIN}/notes/../drafts/2026-11-12.md`, null)).toBe(false)
})

test('a ~ or Git Bash notes path is opened as the real file', async () => {
  const seen: string[] = []
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? '/Users/me' : undefined) },
    session: { cwd: async () => BRAIN },
    fs: { exists: async (p: string) => (seen.push(p), true), read: async () => CURRENT },
  }
  for (const [file_path, want] of [[`~/Projects/team-brain/notes/2026-11-12.md`, NOTES], ['/e/repos/team-brain/notes/2026-11-12.md', 'E:/repos/team-brain/notes/2026-11-12.md']]) {
    seen.length = 0
    const r = (await notesPreToolUse($ as T, { tool: 'Write', file_path, content: 'gone' } as T, (async () => ({})) as T)) as T
    expect(seen).toEqual([want])
    expect((r.additionalContext ?? []).join('\n')).toContain('NOTES-APPEND')
  }
})
