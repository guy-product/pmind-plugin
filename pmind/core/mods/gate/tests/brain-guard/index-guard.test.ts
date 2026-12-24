import { expect } from 'claude-code/testing'
import { test } from '../fixture'
import type { On } from 'claude-code'
import { after, capCheckFailed, NAMES_INDEX, emojis, indexPreToolUse, indexPreToolUseCatch, isMemoryIndex, linkTargets, pairedLines, wordyLines } from '../../hooks/brain-guard/index-guard'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const INDEX = `${BRAIN}/INDEX.md`

const OLD = [
  '# PM Brain - Master Index',
  '',
  '<!-- Every \u26a0 / \u26d4 goes in knowledge/do-not-quote.md -->',
  '',
  '## Product',
  '',
  '[Codebase truth](knowledge/product/codebase-truth.md)',
  '[A](a.md) \u00b7 [B](b.md)',
  '',
].join('\n')

// The host may resolve test paths (a Windows host reads /Users/<name>/... as C:/Users/<name>/...),
// so files are looked up by their path after the drive or prefix.
const key = (p: unknown) => String(p).replace(/\\/g, '/').replace(/^.*?(?=\/(Users|work)\/)/, '')

function engine(on: On, raw: Record<string, string> = { [INDEX]: OLD }) {
  const files = Object.fromEntries(Object.entries(raw).map(([k, v]) => [key(k), v]))
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.exists', (_, e) => ({ value: key(e.path) in files }))
  on('fs.read', (_, e) => {
    const t = files[key(e.path)]
    if (t === undefined) throw new Error('ENOENT')
    return { value: t }
  })
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { ran: () => ran }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = any

const big = (n: number) => Array.from({ length: n }, (_, i) => `[t${i}](k/${i}.md)`).join('\n')

// Since 0.2.0 (hard blocks only for sends, writes and private files) the cap,
// the emoji rule and MEMORY.md pairing warn: the call runs, and the module's hook carries the text.
async function warns($: T, eng: ReturnType<typeof engine>, files: Record<string, string>, a: Record<string, unknown>, ...want: string[]) {
  const before = eng.ran()
  const r = await $.tool.call(a)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
  const d = await preHook(files)(a)
  expect(d.deny).toBeUndefined()
  const text = (d.additionalContext ?? []).join('\n')
  for (const w of want) expect(text).toContain(w)
  expect(text).not.toContain('denied')
}

test('a Write over 160 lines warns and runs', async ($, on) => {
  const eng = engine(on)
  await warns($, eng, { [INDEX]: OLD }, { tool: 'Write', file_path: INDEX, content: `## S\n${big(170)}\n` }, '171 lines, over the 160 line cap', 'Prune first')
})

test('an Edit that pushes INDEX over 15KB warns and runs', async ($, on) => {
  const eng = engine(on)
  await warns($, eng, { [INDEX]: OLD }, { tool: 'Edit', file_path: INDEX, old_string: '## Product', new_string: `## Product\n[${'x'.repeat(16000)}](a.md)` }, 'over the 15360 byte cap')
})

test('an edit that shrinks an over-cap INDEX passes', async ($, on) => {
  const long = `## S\n${big(200)}\n`
  const eng = engine(on, { [INDEX]: long })
  const r = await $.tool.call({ tool: 'Edit', file_path: INDEX, old_string: '[t199](k/199.md)\n', new_string: '' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('an added emoji warns and runs; emojis in the cap comment pass', async ($, on) => {
  const eng = engine(on)
  await warns($, eng, { [INDEX]: OLD }, { tool: 'Edit', file_path: INDEX, old_string: '[A](a.md)', new_string: '\u26a0 [A](a.md)' }, 'emojis: \u26a0')
  expect(emojis(OLD)).toEqual([])
})

test('an added line with more than title plus link passes with a warning', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: 'Edit', file_path: INDEX, old_string: '[A](a.md)', new_string: '[New](n.md), 3 accounts asked\n[A](a.md)' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
  expect(wordyLines(OLD, OLD.replace('[A](a.md)', '[New](n.md), 3 accounts asked\n[A](a.md)'))).toEqual(['[New](n.md), 3 accounts asked'])
})

test('a plain title plus link line, and links joined by a dot, add no warning', () => {
  expect(wordyLines(OLD, `${OLD}[C](c.md)\n[D](d.md) \u00b7 [E](e.md)\n`)).toEqual([])
})

test('other files and tools pass untouched', async ($, on) => {
  const eng = engine(on)
  for (const a of [
    { tool: 'Write', file_path: `${BRAIN}/knowledge/gtm/INDEX.md`, content: `\u26d4\n${big(300)}` },
    { tool: 'Read', file_path: INDEX },
  ]) {
    const r = await $.tool.call(a)
    expect(r.isError).toBeUndefined()
  }
  expect(eng.ran()).toBe(2)
})

test('a Windows path to INDEX is checked', async ($, on) => {
  const W = 'E:\\repos\\team-brain\\INDEX.md'
  const eng = engine(on, { [W]: OLD })
  await warns($, eng, { [W]: OLD }, { tool: 'Write', file_path: W, content: '\u2705 done\n' }, 'emojis: \u2705')
})

test('malformed input on INDEX passes with a note (the cap only warns, so it fails open)', async ($, on) => {
  const eng = engine(on)
  const r = await $.tool.call({ tool: 'Write', file_path: INDEX })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
  const d = await indexPreToolUseCatch({} as never, { tool: 'Write', file_path: INDEX } as never, Object.assign(async () => ({}), { called: false }) as never)
  expect(d.deny).toBeUndefined()
  expect(d.additionalContext).toEqual([capCheckFailed()])
})

// Bash and PowerShell writes, checked after the command runs.

function post(on: On, raw: Record<string, string>) {
  engine(on, raw)
  on('classic.PostToolUse', () => ({}))
}
const shell = (tool_name: string, command: unknown) => ({ tool_name, tool_input: { command }, tool_response: {}, tool_use_id: 't1' })

test('a Bash or PowerShell command that leaves INDEX over the cap warns, not blocks', async ($, on) => {
  post(on, { [INDEX]: `## S\n${big(170)}\n` })
  for (const [tool, cmd] of [
    ['Bash', `sed -i 's/a/b/' ${INDEX}`],
    ['Bash', 'cat extra.md >> INDEX.md'],
    ['PowerShell', `Add-Content -Path "${INDEX}" -Value x`],
    ['PowerShell', "Get-Content new.md | Out-File .\\INDEX.md"],
  ] as const) {
    const r = await $.classic.PostToolUse(shell(tool, cmd))
    expect(r.block).toBeUndefined()
    expect(r.additionalContext.join('\n')).toContain('171 lines, over the 160 line cap')
    expect(r.additionalContext.join('\n')).toContain('Prune it now')
  }
})

test('a command naming INDEX that leaves it under the cap, or not naming it, passes', async ($, on) => {
  post(on, { [INDEX]: OLD, [`${BRAIN}/notes.md`]: big(300) })
  for (const [tool, cmd] of [
    ['Bash', `echo '[C](c.md)' >> ${INDEX}`],
    ['PowerShell', 'Set-Content notes.md x'],
    ['Bash', 'git mv INDEX-archive.md old.md'],
  ] as const) {
    const r = await $.classic.PostToolUse(shell(tool, cmd))
    expect(r.block).toBeUndefined()
  }
})

test('NAMES_INDEX reads INDEX.md as a path, not INDEX-archive.md', () => {
  expect(NAMES_INDEX.test('wc -l INDEX.md')).toBe(true)
  expect(NAMES_INDEX.test("Set-Content -Path 'E:\\repos\\team-brain\\INDEX.md'")).toBe(true)
  expect(NAMES_INDEX.test('cat INDEX-archive.md')).toBe(false)
  expect(NAMES_INDEX.test('cat MYINDEX.md')).toBe(false)
})

// Memory indexes: one rule per line, links resolve.

const LIVE = `${HOME}/.claude/projects/-Users-tester/memory/MEMORY.md`
const SYNC = `${HOME}/Projects/notes-sync`
const PREFS = `${SYNC}/memory/MEMORY.md`
const MEM = '# Memory Index\n## Writing\n- [Keep their text](keep.md) \u2014 Byte for byte\n'

function mem(on: On, path: string, extra: Record<string, string> = {}) {
  const dir = path.replace(/\/[^/]+$/, '')
  return engine(on, { [path]: MEM, [`${dir}/keep.md`]: 'x', [`${dir}/new.md`]: 'x', [`${dir}/two.md`]: 'x', ...extra })
}

const memAt = (path: string) => {
  const dir = path.replace(/\/[^/]+$/, '')
  return { [path]: MEM, [`${dir}/keep.md`]: 'x', [`${dir}/new.md`]: 'x', [`${dir}/two.md`]: 'x' }
}

test('a MEMORY.md line pairing two rules warns and runs, live copy', async ($, on) => {
  const eng = mem(on, LIVE)
  await warns($, eng, memAt(LIVE), { tool: 'Edit', file_path: LIVE, old_string: '## Writing\n', new_string: '## Writing\n- [New](new.md) and [Two](two.md) \u2014 both\n' }, 'one line per rule')
})

test('a MEMORY.md line pairing two rules warns and runs, notes-sync copy', async ($, on) => {
  const eng = mem(on, PREFS)
  await warns($, eng, memAt(PREFS), { tool: 'Write', file_path: PREFS, content: `${MEM}- [New](new.md) · [Two](two.md)\n` }, 'pairs rules on one line')
})

test('one link per line passes; an old paired line the edit does not add passes', async ($, on) => {
  const eng = mem(on, LIVE, { [LIVE]: `${MEM}- [Old](keep.md) see [also](two.md)\n` })
  const r = await $.tool.call({ tool: 'Edit', file_path: LIVE, old_string: '## Writing\n', new_string: '## Writing\n- [New](new.md) \u2014 one rule\n' })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

// The warn rides on PreToolUse's additionalContext, which the test engine does
// not carry to the tool result, so call the registered hook itself (as rule-locks does).
type Pre = { deny?: string; additionalContext?: string[] }
function preHook(files: Record<string, string>) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let h: any
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  // index-guard's own PreToolUse hook; brain-guard chains it with the other modules'.
  h = indexPreToolUse
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) },
    session: { cwd: async () => BRAIN },
    fs: { read: async (p: string) => files[p] ?? '', exists: async (p: string) => p in files },
  }
  return (e: Record<string, unknown>): Promise<Pre> => h($, e, async () => ({}))
}
const memFiles = { [PREFS]: MEM, [`${SYNC}/memory/keep.md`]: 'x', [`${SYNC}/memory/new.md`]: 'x' }

test('a link to a missing rule file warns but passes', async () => {
  const r = await preHook(memFiles)({ tool: 'Write', file_path: PREFS, content: `${MEM}- [Gone](gone.md) missing\n` })
  expect(r.deny).toBeUndefined()
  expect(r.additionalContext?.join('\n')).toContain('  - gone.md')
  expect(r.additionalContext?.join('\n')).not.toContain('keep.md')
})

test('all links present: no warning', async () => {
  const r = await preHook(memFiles)({ tool: 'Write', file_path: PREFS, content: `${MEM}- [New](new.md) here\n` })
  expect(r.deny).toBeUndefined()
  expect(r.additionalContext).toBeUndefined()
})

test('pairedLines, linkTargets and isMemoryIndex', () => {
  expect(pairedLines('', '- [A](a.md) [B](b.md)\nText [A](a.md) [B](b.md)\n')).toEqual(['- [A](a.md) [B](b.md)'])
  expect(pairedLines('', '- [A](a.md) see https://x.io/b.md\n')).toEqual([])
  expect(linkTargets('- [A](a.md)\n- [W](https://w.io/x.md)\nnot [C](c.md)')).toEqual(['a.md'])
  expect(isMemoryIndex(LIVE, HOME)).toBe(true)
  expect(isMemoryIndex('E:/repos/notes-sync/memory/MEMORY.md', HOME)).toBe(true)
  // A MEMORY.md in the brain's personal/ is no memory index.
  expect(isMemoryIndex(`${BRAIN}/personal/MEMORY.md`, HOME)).toBe(false)
  expect(isMemoryIndex(`${HOME}/.claude/projects/x/memory/other.md`, HOME)).toBe(false)
  expect(isMemoryIndex(`${BRAIN}/knowledge/MEMORY.md`, HOME)).toBe(false)
})

// A Windows checkout with core.autocrlf holds INDEX.md in CRLF; the Edit tool still matches an LF
// old_string there, so the guard matches in LF and measures in the file's own line ending.
test('CRLF INDEX: an LF prune of an over-cap file passes with no cap warning', async () => {
  const crlf = `## S\n${big(200)}\n`.replace(/\n/g, '\r\n')
  const d = await preHook({ [INDEX]: crlf })({ tool: 'Edit', file_path: INDEX, old_string: '[t198](k/198.md)\n[t199](k/199.md)\n', new_string: '' })
  expect(d.deny).toBeUndefined()
  expect((d.additionalContext ?? []).join('\n')).not.toContain('over the 160 line cap')
})

test('CRLF INDEX: a multi-line LF Edit that pushes it over the line cap warns', async () => {
  const crlf = `## S\n${big(150)}\n`.replace(/\n/g, '\r\n')
  const d = await preHook({ [INDEX]: crlf })({ tool: 'Edit', file_path: INDEX, old_string: '[t148](k/148.md)\n[t149](k/149.md)\n', new_string: `[t148](k/148.md)\n[t149](k/149.md)\n${big(20)}\n` })
  expect(d.deny).toBeUndefined()
  expect((d.additionalContext ?? []).join('\n')).toContain('171 lines, over the 160 line cap')
})

test('after: an LF edit on CRLF text comes back in CRLF', () => {
  expect(after({ tool: 'Edit', old_string: 'a\nb', new_string: 'a\nx\nb' }, 'a\r\nb\r\n')).toBe('a\r\nx\r\nb\r\n')
  expect(after({ tool: 'Edit', old_string: 'a\nb', new_string: 'a\nx\nb' }, 'a\nb\n')).toBe('a\nx\nb\n')
})
