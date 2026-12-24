import { expect } from 'claude-code/testing'
import { test } from '../fixture'
import type { On } from 'claude-code'
import { newLinks, srcPreToolUse } from '../../hooks/brain-guard/source-links'
import { bashTargets, psTargets, retargetOnly } from '../../hooks/brain-guard/preserve'
import { lineCites } from '../../hooks/brain-guard/cite'
import { linkCheck } from '../../hooks/brain-guard/links'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

// The hooks registered here sit beneath the plugin and stand for the engine.

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const SRC = `${BRAIN}/source/adhoc/2026-10-29-anchor.md`

type Opts = { files?: Record<string, string>; home?: string; failRead?: boolean }

function engine(on: On, o: Opts = {}) {
  const files = o.files ?? {}
  // A Mac host reads D:\\... as relative to the plugin folder; a Windows host
  // hands /Users/<name>/... back as C:\\Users\\<name>\\.... Compare with slashes and no drive
  // letter, so both hosts match the keys.
  const key = (p: unknown) => String(p).replace(/\\/g, '/').replace(/^(?:.*?\/)?[A-Za-z]:(?=\/)/, '')
  const have = new Map(Object.entries(files).map(([k, v]) => [key(k), v]))
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? (o.home ?? HOME) : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.exists', (_, e) => ({ value: have.has(key(e.path)) }))
  on('fs.read', (_, e) => {
    if (o.failRead) throw new Error('EACCES')
    const text = have.get(key(e.path))
    if (text === undefined) throw new Error('ENOENT')
    return { value: text }
  })
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  LAST = o
  return { ran: () => ran }
}
let LAST: Opts = {}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type T = { tool: { call: (a: any) => Promise<{ isError?: boolean; text?: string }> } }
async function denied($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>, link: string) {
  // This check warns before the write; the call runs, and the
  // module's own hook, called directly, carries the text (the test engine drops additionalContext).
  await passes($, eng, a)
  const d = await direct(a, LAST)
  expect(d.deny).toBeUndefined()
  const text = ((d.additionalContext ?? []) as string[]).join('\n')
  expect(text).toContain('source-links: `source/` must never cite `drafts/`')
  expect(text).toContain(`  - ${link}`)
  expect(text).toContain('Point the anchor at its canonical `knowledge/` home, or copy what it needs into the anchor body')
}
async function kept($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>) {
  // This check warns before the write; the call runs, and the
  // module's own hook, called directly, carries the text (the test engine drops additionalContext).
  await passes($, eng, a)
  const d = await direct(a, LAST)
  expect(d.deny).toBeUndefined()
  const text = ((d.additionalContext ?? []) as string[]).join('\n')
  expect(text).toContain('source-links: `source/` files are never edited after creation.')
  expect(text).toContain('which already exists')
  expect(text).not.toContain('Rule: .claude/rules/')
  expect(text).not.toContain('\u2014')
}
async function passes($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>) {
  const before = eng.ran()
  const r = await $.tool.call(a)
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
}

// Since 0.2.0 (hard blocks only for sends, writes and private files) drafts
// links from source/, line citations and brain-absolute links warn. The warn rides on PreToolUse's
// additionalContext, which the test engine does not carry to the tool result, so the call is run
// through the engine (it runs) and the module's hook is called itself for the text.
const keyOf = (p: unknown) => String(p).replace(/\\/g, '/').replace(/^(?:.*?\/)?[A-Za-z]:(?=\/)/, '')
// eslint-disable-next-line @typescript-eslint/no-explicit-any
async function direct(a: Record<string, unknown>, o: Opts = {}): Promise<any> {
  const have = new Map(Object.entries(o.files ?? {}).map(([k, v]) => [keyOf(k), v]))
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? (o.home ?? HOME) : undefined) },
    session: { cwd: async () => BRAIN },
    fs: {
      exists: async (p: string) => have.has(keyOf(p)),
      read: async (p: string) => {
        const t = have.get(keyOf(p))
        if (t === undefined) throw new Error('ENOENT')
        return t
      },
    },
  }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return srcPreToolUse($ as any, a as any, (async () => ({})) as any)
}
async function warned($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>, o: Opts, ...want: string[]) {
  await passes($, eng, a)
  const r = await direct(a, o)
  expect(r.deny).toBeUndefined()
  const text = ((r.additionalContext ?? []) as string[]).join('\n')
  for (const w of want) expect(text).toContain(w)
  expect(text).not.toContain('denied')
}
const DRAFTS_WARN = 'source-links: `source/` must never cite `drafts/`'

const OLD = 'Synthesis: [old](../../drafts/2026-07-27-old.md)\nBody.\n'

test('a new source/ file with a drafts link warns and runs', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, { tool: 'Write', file_path: SRC, content: 'Synthesis: [d](../../drafts/2026-10-29-x.md)\n' }, {}, DRAFTS_WARN, '  - ../../drafts/2026-10-29-x.md', 'Point the anchor at its canonical `knowledge/` home')
})

test('a new source/ file with a brain-absolute drafts link warns and runs', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, { tool: 'Write', file_path: SRC, content: `[d](${BRAIN}/drafts/x.md)\n` }, {}, DRAFTS_WARN, `  - ${BRAIN}/drafts/x.md`)
})

test('a reference-style drafts link in a new source/ file warns and runs', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, { tool: 'Write', file_path: SRC, content: 'See [d].\n\n[d]: ../../drafts/x.md\n' }, {}, DRAFTS_WARN, '  - ../../drafts/x.md')
})

// An existing source/ file is never edited, so a drafts link added to one is still denied, with
// the drafts note after the source/ note.
test('an Edit adding a drafts link is denied', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  await denied($, eng, { tool: 'Edit', file_path: SRC, old_string: 'Body.', new_string: 'Body. [n](../../drafts/new.md#s)' }, '../../drafts/new.md')
})

test('a MultiEdit adding a drafts link in its second edit is denied', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  await denied(
    $,
    eng,
    { tool: 'MultiEdit', file_path: SRC, edits: [{ old_string: 'Body.', new_string: 'Body two.' }, { old_string: 'two', new_string: '[n](../../drafts/m.md)' }] },
    '../../drafts/m.md',
  )
})

test('a second copy of an existing drafts link is denied', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  await denied($, eng, { tool: 'Edit', file_path: SRC, old_string: 'Body.', new_string: 'Body [again](../../drafts/2026-07-27-old.md).' }, '../../drafts/2026-07-27-old.md')
})

// Any change to an existing source/ file is denied (source
// preservation), so these two keep their drafts-link half as direct checks.
test('an edit to a file with existing drafts links adds no drafts link, and is denied as a source/ edit', async ($, on) => {
  const a = { tool: 'Edit', file_path: SRC, old_string: 'Body.', new_string: 'Body, with [k](../../knowledge/x.md).' }
  expect(newLinks(a, OLD)).toEqual([])
  const eng = engine(on, { files: { [SRC]: OLD } })
  await kept($, eng, a)
})

test('a Write that keeps the existing drafts links adds none, and is denied as a source/ edit', async ($, on) => {
  const a = { tool: 'Write', file_path: SRC, content: `${OLD}More text.\n` }
  expect(newLinks(a, OLD)).toEqual([])
  const eng = engine(on, { files: { [SRC]: OLD } })
  await kept($, eng, a)
})

test('retargeting a drafts link to drafts-archive is allowed', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  await passes($, eng, { tool: 'Edit', file_path: SRC, old_string: '../../drafts/', new_string: '../../drafts-archive/' })
})

test('a new archive/drafts/ link is allowed (archive layout)', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: SRC, content: '[a](../../archive/drafts/2026-08/2026-08-02-x.md)\n' })
})

test('retargeting a drafts link to archive/drafts/ (with or without its month) is allowed', async ($, on) => {
  const old = 'Synthesis: [old](../../drafts/2026-07-27-old.md#s)\n\n[r]: ../../drafts/r.md\nBody.\n'
  const eng = engine(on, { files: { [SRC]: old } })
  await passes($, eng, { tool: 'Write', file_path: SRC, content: old.replace(/drafts\//g, 'archive/drafts/2026-07/') })
  await passes($, eng, { tool: 'Edit', file_path: SRC, old_string: '../../drafts/r.md', new_string: '../../archive/drafts/r.md' })
  expect(retargetOnly('[a](../drafts/x.md)', '[a](../archive/drafts/2026-07/x.md)')).toBe(true)
  expect(retargetOnly('[a](../drafts/x.md)', '[a](../archive/drafts/2026-07/y.md)')).toBe(false)
  expect(retargetOnly('[a](../drafts/x.md)', '[a](../archive/notes/x.md)')).toBe(false)
})

test('a new drafts-archive link is allowed', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: SRC, content: '[a](../../drafts-archive/2026-08-02-x.md)\n' })
})

test('a bare drafts path, a code span, a fence and a URL are allowed', async ($, on) => {
  const eng = engine(on)
  const content = [
    'Robin said: see drafts/2026-10-29-x.md for it.',
    'Path `[d](../../drafts/a.md)` in code.',
    '```',
    '[d](../../drafts/b.md)',
    '```',
    '[gh](https://github.com/x/drafts/c.md)',
    '[t](../../drafts/<slug>.md)',
  ].join('\n')
  await passes($, eng, { tool: 'Write', file_path: SRC, content })
})

test('a file outside source/ is allowed', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/knowledge/x.md`, content: '[d](../drafts/x.md)\n' })
})

test('a non-markdown file under source/ is allowed', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/source/adhoc/x.txt`, content: '[d](../../drafts/x.md)\n' })
})

test('a relative path into source/ is checked against the session folder', async ($, on) => {
  const eng = engine(on)
  await warned($, eng, { tool: 'Write', file_path: 'source/adhoc/2026-10-29-x.md', content: '[d](../../drafts/x.md)\n' }, {}, DRAFTS_WARN, '  - ../../drafts/x.md')
})

test('a Windows path with backslashes is handled', async ($, on) => {
  const eng = engine(on, { home: 'C:\\Users\\me' })
  await warned(
    $,
    eng,
    { tool: 'Write', file_path: 'E:\\repos\\team-brain\\source\\adhoc\\2026-10-29-x.md', content: '[d](..\\..\\drafts\\x.md)\n' },
    { home: 'C:\\Users\\me' },
    DRAFTS_WARN,
    '  - ../../drafts/x.md',
  )
})

test('a Git Bash path on Windows is handled', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me' })
  await warned($, eng, { tool: 'Write', file_path: '/e/repos/team-brain/Source/adhoc/2026-10-29-x.md', content: '[d](E:/repos/team-brain/drafts/x.md)\n' }, { home: 'C:/Users/me' }, DRAFTS_WARN, '  - E:/repos/team-brain/drafts/x.md')
})

test('an existing source/ file on Windows with a new drafts link is still denied', async ($, on) => {
  const W = 'E:\\repos\\team-brain\\source\\adhoc\\2026-10-29-x.md'
  const eng = engine(on, { home: 'C:\\Users\\me', files: { [W]: 'Old.\n' } })
  await denied($, eng, { tool: 'Write', file_path: W, content: 'Old.\n[d](..\\..\\drafts\\x.md)\n' }, '../../drafts/x.md')
})

test('a Windows path outside source/ is allowed', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me' })
  await passes($, eng, { tool: 'Write', file_path: 'E:\\repos\\team-brain\\knowledge\\x.md', content: '[d](../drafts/x.md)\n' })
})

// Source/ only warns now, so a check that cannot read its input lets the call run.
test('malformed input runs: the source/ check warns, so its error fails open', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  for (const a of [
    { tool: 'Write', file_path: SRC },
    { tool: 'Edit', file_path: SRC, old_string: 'Body.' },
    { tool: 'MultiEdit', file_path: SRC, edits: 'nope' },
    { tool: 'MultiEdit', file_path: SRC, edits: [{ old_string: 1, new_string: 'x' }] },
  ]) {
    const r = await $.tool.call(a)
    expect(String(r.text ?? '')).not.toContain('fail closed')
  }
  expect(eng.ran()).toBe(4)
  // A Write with no path at all is still failed closed, by build-gate's own check.
  const none = await $.tool.call({ tool: 'Write', content: 'x' })
  expect(none.isError).toBe(true)
  expect(none.text).toContain('fail closed')
})

test('an unreadable source/ file runs (the check warns, so its error fails open)', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD }, failRead: true })
  const r = await $.tool.call({ tool: 'Edit', file_path: SRC, old_string: 'Body.', new_string: 'Body!' })
  expect(String(r.text ?? '')).not.toContain('fail closed')
  expect(eng.ran()).toBe(1)
})

test('other tools pass untouched', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Read', file_path: SRC })
})

// ---------------------------------------------------------------------------
// Cite by section, never by line number (knowledge/ and decisions/).

const KN = `${BRAIN}/knowledge/product/features/x.md`
const DEC = `${BRAIN}/decisions/2026-11-04-x.md`

// Line citations warn since 0.2.0: the call runs and the fix text rides along.
async function cites($: T, eng: ReturnType<typeof engine>, a: Record<string, unknown>, cite: string, o: Opts = {}) {
  await passes($, eng, a)
  const d = await direct(a, o)
  expect(d.deny).toBeUndefined()
  const r = { text: ((d.additionalContext ?? []) as string[]).join('\n') }
  expect(r.text).toContain('source-links: cite a brain markdown file by section, never by line number.')
  expect(r.text).toContain(`  - ${cite}`)
  expect(r.text).toContain('"file § Section"')
  expect(r.text).not.toContain('linking-and-citing.md')
  expect(r.text).not.toContain('\u2014')
}

test('each line-citation form of a .md file is caught', () => {
  for (const [text, hit] of [
    ['See strategy.md:58.', 'strategy.md:58'],
    ['See ../strategy.md:L58-60.', '../strategy.md:L58-60'],
    ['See [s](../strategy.md#L58).', '../strategy.md#L58'],
    ['See strategy.md line 58.', 'strategy.md line 58'],
    ['See `strategy.md` lines 58-60.', 'strategy.md` lines 58-60'],
    ['See strategy.md, line 58.', 'strategy.md, line 58'],
    ['See strategy.md (line 58).', 'strategy.md (line 58)'],
    ['See [s](../strategy.md) (line 58).', '../strategy.md) (line 58)'],
    ['See line 58 of strategy.md.', 'line 58 of strategy.md'],
  ] as const)
    expect(lineCites(text)).toContain(hit)
})

test('section citations, code citations and URLs are not caught', () => {
  for (const text of [
    'See strategy § Open tensions.',
    'See [s](../strategy.md#tensions).',
    'See scripts/deslop.py:58 and api/handler.ts:120 at abc123.',
    'See db/query.sql:12 and mods/x/hooks/register.ts:40.',
    'See https://github.com/org/repo/blob/main/README.md#L10.',
    'Ran 58 lines of strategy notes.',
    'See notes.mdx:58.',
  ])
    expect(lineCites(text)).toEqual([])
})

test('a Write of a knowledge file citing a .md by line warns and runs', async ($, on) => {
  const eng = engine(on)
  await cites($, eng, { tool: 'Write', file_path: KN, content: '# X\n\nPer strategy.md:58, ship it.\n' }, 'strategy.md:58')
})

test('an Edit of a decision citing a .md by line warns and runs', async ($, on) => {
  const eng = engine(on, { files: { [DEC]: '# D\n\nBody.\n' } })
  await cites($, eng, { tool: 'Edit', file_path: DEC, old_string: 'Body.', new_string: 'Body, per [s](../knowledge/strategy.md#L58).' }, '../knowledge/strategy.md#L58')
})

test('a MultiEdit adding a line citation in its second edit warns and runs', async ($, on) => {
  const eng = engine(on, { files: { [KN]: 'A.\nB.\n' } })
  await cites(
    $,
    eng,
    { tool: 'MultiEdit', file_path: KN, edits: [{ old_string: 'A.', new_string: 'A2.' }, { old_string: 'B.', new_string: 'B, see INDEX.md (line 12).' }] },
    'INDEX.md (line 12)',
  )
})

test('a Windows path to a knowledge file is checked', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me' })
  await cites($, eng, { tool: 'Write', file_path: 'E:\\repos\\team-brain\\knowledge\\x.md', content: 'See strategy.md line 58.\n' }, 'strategy.md line 58', { home: 'C:/Users/me' })
})

test('a Git Bash path to a decision is checked', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me' })
  await cites($, eng, { tool: 'Write', file_path: '/e/repos/team-brain/decisions/x.md', content: 'See strategy.md:9.\n' }, 'strategy.md:9', { home: 'C:/Users/me' })
})

test('a section citation and a code citation are allowed', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: KN, content: 'See strategy § Open tensions and scripts/x.py:58.\n' })
})

test('a Write keeping a line citation already in the file is allowed', async ($, on) => {
  const old = '# X\n\nOld: strategy.md:58.\n'
  const eng = engine(on, { files: { [KN]: old } })
  await passes($, eng, { tool: 'Write', file_path: KN, content: `${old}New line, cited by § Open tensions.\n` })
})

test('an Edit whose old and new text both hold the same line citation is allowed', async ($, on) => {
  const eng = engine(on, { files: { [KN]: 'Old: strategy.md:58.\nTypo here.\n' } })
  await passes($, eng, { tool: 'Edit', file_path: KN, old_string: 'Old: strategy.md:58.\nTypo here.', new_string: 'Old: strategy.md:58.\nTypo fixed.' })
})

test('a line citation outside knowledge/ and decisions/ is allowed', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/drafts/x.md`, content: 'See strategy.md:58.\n' })
  await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/knowledge/x.txt`, content: 'See strategy.md:58.\n' })
})

// knowledge/ and decisions/ only warn since 0.2.0, so a check error there fails open.
test('malformed input to a knowledge file passes (its checks only warn)', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Edit', file_path: KN, old_string: 'x' })
})

// ---------------------------------------------------------------------------
// Source preservation: existing source/ files are not changed.

const PDF = `${BRAIN}/source/reference/2026-10-01-vendor.pdf`

test('an Edit to an existing source/ file is denied', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  await kept($, eng, { tool: 'Edit', file_path: SRC, old_string: 'Body.', new_string: 'Body edited.' })
})

test('a MultiEdit to an existing source/ file is denied', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  await kept($, eng, { tool: 'MultiEdit', file_path: SRC, edits: [{ old_string: 'Body.', new_string: 'Body two.' }] })
})

test('a Write over an existing source/ file is denied, any file type', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD, [PDF]: '%PDF' } })
  await kept($, eng, { tool: 'Write', file_path: SRC, content: 'new\n' })
  await kept($, eng, { tool: 'Write', file_path: PDF, content: 'x' })
})

test('a Write over an existing source/ file on Windows is denied', async ($, on) => {
  const win = 'E:/repos/team-brain/source/adhoc/x.md'
  const eng = engine(on, { home: 'C:/Users/me', files: { 'E:\\repos\\team-brain\\source\\adhoc\\x.md': 'old\n', [win]: 'old\n' } })
  await kept($, eng, { tool: 'Write', file_path: 'E:\\repos\\team-brain\\source\\adhoc\\x.md', content: 'new\n' })
})

test('a new source/ file is allowed', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/source/slack/2026-11-04-new.md`, content: 'Verbatim capture.\n' })
  await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/source/reference/2026-11-04-new.pdf`, content: 'x' })
})

test('a drafts/ link retarget to drafts-archive/ is allowed, link target only', async ($, on) => {
  const old = 'Synthesis: [old](../../drafts/2026-07-27-old.md#s)\n\n[r]: ../../drafts/r.md\nBody.\n'
  const eng = engine(on, { files: { [SRC]: old } })
  await passes($, eng, { tool: 'Write', file_path: SRC, content: old.replace(/drafts\//g, 'drafts-archive/') })
  await passes($, eng, { tool: 'Edit', file_path: SRC, old_string: '../../drafts/r.md', new_string: '../../drafts-archive/r.md' })
})

test('a retarget that also changes other text, the file name or the anchor text is denied', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  await kept($, eng, { tool: 'Write', file_path: SRC, content: OLD.replace('drafts/', 'drafts-archive/').replace('Body.', 'Body!') })
  await kept($, eng, { tool: 'Edit', file_path: SRC, old_string: '../../drafts/2026-07-27-old.md', new_string: '../../drafts-archive/2026-07-27-new.md' })
  await kept($, eng, { tool: 'Edit', file_path: SRC, old_string: '[old](../../drafts/', new_string: '[new](../../drafts-archive/' })
})

test('retargetOnly reads link targets only', () => {
  expect(retargetOnly('[a](drafts/x.md)', '[a](drafts-archive/x.md)')).toBe(true)
  expect(retargetOnly('[a](drafts/x.md)', '[a](drafts/x.md)')).toBe(false)
  expect(retargetOnly('drafts/x.md', 'drafts-archive/x.md')).toBe(false)
  expect(retargetOnly('[a](drafts-archive/x.md)', '[a](drafts/x.md)')).toBe(false)
  expect(retargetOnly('[a](knowledge/x.md)', '[a](drafts-archive/x.md)')).toBe(false)
  expect(retargetOnly('[a](drafts/x.md)', '[a](drafts-archive/x.md) more')).toBe(false)
})

test('a retarget of a non-markdown source/ file is denied', async ($, on) => {
  const txt = `${BRAIN}/source/adhoc/x.txt`
  const eng = engine(on, { files: { [txt]: '[a](../../drafts/x.md)\n' } })
  await kept($, eng, { tool: 'Write', file_path: txt, content: '[a](../../drafts-archive/x.md)\n' })
})

// Bash.

async function bashKept($: T, eng: ReturnType<typeof engine>, command: string, how: string) {
  // The source/ check warns before the write; the call runs and
  // the module's own hook, called directly, carries the text.
  const before = eng.ran()
  const r = await $.tool.call({ tool: 'Bash', command })
  // A rm of a brain .md also asks (rm-brain-md); the test engine has no one to say yes.
  if (!r.isError) expect(eng.ran()).toBe(before + 1)
  const d = await direct({ tool: 'Bash', command }, LAST)
  expect(d.deny).toBeUndefined()
  const text = ((d.additionalContext ?? []) as string[]).join('\n')
  expect(text).toContain('source-links: `source/` files are never edited after creation.')
  expect(text).toContain(`This command (${how})`)
  expect(text).not.toContain('\u2014')
}
async function bashPasses($: T, eng: ReturnType<typeof engine>, command: string) {
  const before = eng.ran()
  const r = await $.tool.call({ tool: 'Bash', command })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
}

test('Bash commands that change an existing source/ file are denied', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  for (const [cmd, how] of [
    [`sed -i '' 's/Body/B/' ${SRC}`, 'sed -i'],
    [`sed -i.bak 's/Body/B/' source/adhoc/2026-10-29-anchor.md`, 'sed -i'],
    [`sed --in-place 's/a/b/' ~/Projects/team-brain/source/adhoc/2026-10-29-anchor.md`, 'sed -i'],
    [`perl -pi -e 's/a/b/' ${SRC}`, 'perl -i'],
    [`echo x > ${SRC}`, 'A redirect'],
    [`echo x >> source/adhoc/2026-10-29-anchor.md`, 'A redirect'],
    [`cd source/adhoc && cat new.txt > 2026-10-29-anchor.md`, 'A redirect'],
    [`echo x | tee -a ${SRC}`, 'tee'],
    [`mv ${SRC} ${BRAIN}/knowledge/x.md`, 'mv'],
    [`mv /tmp/x.md ${SRC}`, 'mv'],
    [`cp /tmp/2026-10-29-anchor.md ${BRAIN}/source/adhoc/`, 'cp'],
    [`rm -f ${SRC}`, 'rm'],
    [`/bin/rm -f ${SRC}`, 'rm'],
    [`rm.exe -f ${SRC}`, 'rm'],
    [`"/usr/bin/unlink.exe" ${SRC}`, 'unlink'],
    [`trash ${SRC}`, 'trash'],
    [`/usr/bin/srm ${SRC}`, 'srm'],
    [`bash <<'EOF'\nrm ${SRC}\nEOF`, 'rm'],
    [`rm ${BRAIN}/source/adhoc/*.md`, 'rm'],
    [`git status && bash -c "rm ${SRC}"`, 'rm'],
    [`truncate -s 0 ${SRC}`, 'truncate'],
  ] as const)
    await bashKept($, eng, cmd, how)
})

test('Windows Bash paths into an existing source/ file are denied', async ($, on) => {
  const win = '/e/repos/team-brain/source/adhoc/x.md'
  const eng = engine(on, { home: 'C:/Users/me', files: { [win.replace('/e/', 'E:/')]: 'old\n', 'E:/repos/team-brain/source/adhoc/y.md': 'old\n' } })
  await bashKept($, eng, `sed -i 's/a/b/' ${win}`, 'sed -i')
  await bashKept($, eng, `rm 'E:\\repos\\team-brain\\source\\adhoc\\y.md'`, 'rm')
})

// In double quotes a backslash stays (a quoted Windows path must not read as
// E:reposteam-brainsourcex.md); it stays unless it escapes $ ` " \ or a newline, as in bash.
test('a double-quoted Windows path into an existing source/ file is denied', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me', files: { 'E:/repos/team-brain/source/x.md': 'old\n' } })
  await bashKept($, eng, `rm "E:\\repos\\team-brain\\source\\x.md"`, 'rm')
  await bashKept($, eng, `echo x > "E:\\repos\\team-brain\\source\\x.md"`, 'A redirect')
  expect(bashTargets(`rm "E:\\repos\\team-brain\\source\\x.md"`, null, 'C:/Users/me').map(t => t.p)).toContain('E:/repos/team-brain/source/x.md')
})

test('Bash that only reads source/ or makes new source/ files is allowed', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  for (const cmd of [
    `cat ${SRC}`,
    `grep -n drafts ${BRAIN}/source/adhoc/*.md`,
    `sed -n 1,5p ${SRC}`,
    `sed 's/a/b/' ${SRC} > /tmp/out.md`,
    `cat > ${BRAIN}/source/slack/2026-11-04-new.md <<'X'\nverbatim\nX`,
    `cp /tmp/new.pdf ${BRAIN}/source/reference/2026-11-04-new.pdf`,
    `cp ${SRC} /tmp/copy.md`,
    `mv /tmp/new.md ${BRAIN}/source/adhoc/`,
    `echo x > ${BRAIN}/knowledge/x.md`,
    `rm /tmp/x.md`,
  ])
    await bashPasses($, eng, cmd)
})

// A source/ file may move verbatim into archive/; rm, edits and a move
// anywhere else stay denied.
test('a mv or git mv of a source/ file into archive/ is allowed', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  for (const cmd of [
    `mv ${SRC} ${BRAIN}/archive/source/adhoc/2026-10-29-anchor.md`,
    `git mv source/adhoc/2026-10-29-anchor.md archive/source/adhoc/2026-10-29-anchor.md`,
    `git -C ${BRAIN} mv source/adhoc/2026-10-29-anchor.md archive/source/adhoc/`,
    `cd ${BRAIN} && git mv source/adhoc/*.md archive/source/adhoc/`,
  ])
    await bashPasses($, eng, cmd)
})

test('a mv or git mv of a source/ file anywhere but archive/ is denied', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  for (const [cmd, how] of [
    [`mv source/adhoc/2026-10-29-anchor.md knowledge/2026-10-29-anchor.md`, 'mv'],
    [`git mv source/adhoc/2026-10-29-anchor.md knowledge/2026-10-29-anchor.md`, 'git mv'],
    [`git mv source/adhoc/2026-10-29-anchor.md drafts/archive/x.md`, 'git mv'],
    [`git mv source/adhoc/2026-10-29-anchor.md /tmp/archive/x.md`, 'git mv'],
    [`git rm source/adhoc/2026-10-29-anchor.md`, 'git rm'],
    [`git -C ${BRAIN} rm -f source/adhoc/2026-10-29-anchor.md`, 'git rm'],
    [`rm source/adhoc/2026-10-29-anchor.md`, 'rm'],
  ] as const)
    await bashKept($, eng, cmd, how)
})

test('an edit of a source/ file still warns after the archive exception', async ($, on) => {
  const eng = engine(on, { files: { [SRC]: OLD } })
  await kept($, eng, { tool: 'Edit', file_path: SRC, old_string: 'Body', new_string: 'B' })
})

test('bashTargets reads git mv and git rm, with where each mv source lands', () => {
  const t = bashTargets('git -C /b mv source/a.md archive/source/ && git rm source/d.md', '/x', HOME)
  expect(t).toEqual([
    { p: '/b/source/a.md', how: 'git mv', to: '/b/archive/source/a.md' },
    { p: '/b/archive/source/a.md', how: 'git mv' },
    // -C applies to its own git call only.
    { p: '/x/source/d.md', how: 'git rm' },
  ])
})

test('bashTargets follows cd and folder destinations', () => {
  const t = bashTargets('cd /b/source && mv a.md c/ && rm d.md', '/x', HOME).map(x => x.p)
  expect(t).toEqual(['/b/source/a.md', '/b/source/c/a.md', '/b/source/d.md'])
})

// PowerShell.

async function psKept($: T, eng: ReturnType<typeof engine>, command: string, how: string) {
  // The source/ check warns before the write; the call runs and
  // the module's own hook, called directly, carries the text.
  const before = eng.ran()
  const r = await $.tool.call({ tool: 'PowerShell', command })
  if (!r.isError) expect(eng.ran()).toBe(before + 1)
  const d = await direct({ tool: 'PowerShell', command }, LAST)
  expect(d.deny).toBeUndefined()
  const text = ((d.additionalContext ?? []) as string[]).join('\n')
  expect(text).toContain('source-links: `source/` files are never edited after creation.')
  expect(text).toContain(`This command (${how})`)
}
async function psPasses($: T, eng: ReturnType<typeof engine>, command: string) {
  const before = eng.ran()
  const r = await $.tool.call({ tool: 'PowerShell', command })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(before + 1)
}

const WIN = 'E:/repos/team-brain/source/adhoc/y.md'

test('PowerShell commands that change an existing source/ file are denied', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me', files: { [WIN]: 'old\n' } })
  for (const [cmd, how] of [
    [`Set-Content -Path 'E:\\repos\\team-brain\\source\\adhoc\\y.md' -Value 'x'`, 'Set-Content'],
    [`Set-Content ${WIN} 'x' -Encoding utf8`, 'Set-Content'],
    [`Add-Content -LiteralPath "${WIN}" -Value x`, 'Add-Content'],
    [`'x' | Out-File -FilePath ${WIN} -Append`, 'Out-File'],
    [`Get-Date | Out-File ${WIN}`, 'Out-File'],
    [`Clear-Content ${WIN}`, 'Clear-Content'],
    [`Remove-Item -Force ${WIN}`, 'Remove-Item'],
    [`Microsoft.PowerShell.Management\\Remove-Item -Force ${WIN}`, 'Remove-Item'],
    [`del E:\\repos\\team-brain\\source\\adhoc\\*.md`, 'Remove-Item'],
    [`Move-Item ${WIN} E:/repos/team-brain/knowledge/y.md`, 'Move-Item'],
    [`Move-Item -Path C:/tmp/y.md -Destination ${WIN}`, 'Move-Item'],
    [`Copy-Item C:/tmp/y.md E:/repos/team-brain/source/adhoc/`, 'Copy-Item'],
    [`Rename-Item ${WIN} z.md`, 'Rename-Item'],
    [`Rename-Item -Path E:/repos/team-brain/source/adhoc/a.md -NewName y.md`, 'Rename-Item'],
    [`'x' > ${WIN}`, 'A redirect'],
    [`Set-Location E:/repos/team-brain/source/adhoc; 'x' >> y.md`, 'A redirect'],
    [`cd E:\\repos\\team-brain; Remove-Item source/adhoc/y.md -Confirm:$false`, 'Remove-Item'],
  ] as const)
    await psKept($, eng, cmd, how)
})

test('PowerShell that only reads source/ or makes new source/ files is allowed', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me', files: { [WIN]: 'old\n' } })
  for (const cmd of [
    `Get-Content ${WIN}`,
    `Select-String -Path E:/repos/team-brain/source/adhoc/*.md -Pattern drafts`,
    `Get-Content ${WIN} | Set-Content C:/tmp/out.md`,
    `Set-Content -Path E:/repos/team-brain/source/slack/2026-11-08-new.md -Value x`,
    `Copy-Item ${WIN} C:/tmp/copy.md`,
    `'x' > E:/repos/team-brain/knowledge/x.md`,
    `Remove-Item C:/tmp/x.md`,
  ])
    await psPasses($, eng, cmd)
})

test('psTargets reads named and positional paths and follows Set-Location', () => {
  const t = psTargets('sl /b/source; Move-Item -Destination c/ a.md; Rename-Item d.md -NewName e.md', '/x', HOME).map(x => x.p)
  expect(t).toEqual(['/b/source/a.md', '/b/source/c/a.md', '/b/source/d.md', '/b/source/e.md'])
})

test('a PowerShell Move-Item of a source/ file into archive/ is allowed, elsewhere denied', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me', files: { [WIN]: 'old\n' } })
  await psPasses($, eng, `Move-Item ${WIN} E:/repos/team-brain/archive/source/adhoc/y.md`)
  await psPasses($, eng, `Move-Item -Path ${WIN} -Destination E:/repos/team-brain/archive/source/adhoc/`)
})

test('a PowerShell Move-Item of a source/ file outside archive/ is denied', async ($, on) => {
  const eng = engine(on, { home: 'C:/Users/me', files: { [WIN]: 'old\n' } })
  await psKept($, eng, `Move-Item ${WIN} E:/repos/team-brain/knowledge/archive-y.md`, 'Move-Item')
})

test('an unreadable PowerShell command naming source/ is not failed closed by source-links', async ($, on) => {
  engine(on)
  const r = await $.tool.call({ tool: 'PowerShell', command: ['Remove-Item', `${BRAIN}/source/adhoc/x.md`] })
  expect(String(r.text ?? '')).not.toContain('source-links')
})

// An internal error fails closed only near source/, knowledge/ or decisions/.

test('an unreadable Bash command without source/ passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Bash', command: ['ls', '/tmp'] })
})

test('an unreadable Bash command naming source/ is not failed closed by source-links', async ($, on) => {
  engine(on)
  for (const command of [['rm', `${BRAIN}/source/adhoc/x.md`], ['rm', 'E:\\repos\\team-brain\\source\\adhoc\\x.md']]) {
    const r = await $.tool.call({ tool: 'Bash', command })
    expect(String(r.text ?? '')).not.toContain('source-links')
  }
})

test('a malformed edit outside knowledge/, decisions/ and source/ passes', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Edit', file_path: `${BRAIN}/drafts/x.md`, old_string: 'x' })
})

test('a malformed edit in decisions/ or source/ passes: both only warn', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'MultiEdit', file_path: DEC, edits: 'nope' })
  await passes($, eng, { tool: 'MultiEdit', file_path: SRC, edits: 'nope' })
})

// Links in knowledge/ and decisions/ ------------------------------------------

test('a new brain-absolute link in knowledge/ warns and runs', async ($, on) => {
  const eng = engine(on)
  for (const t of [`${BRAIN}/knowledge/strategy.md`, '~/Projects/team-brain/decisions/x.md', 'E:/repos/team-brain/knowledge/a.md', '/e/repos/team-brain/notes/a.md'])
    await warned($, eng, { tool: 'Write', file_path: KN, content: `See [s](${t}).\n` }, {}, 'source-links: links in the brain are relative, never brain-absolute.', `  - ${t}`)
})

test('a brain-absolute link already in the file, or outside knowledge/ and decisions/, passes', async ($, on) => {
  const old = `Old [s](${BRAIN}/knowledge/strategy.md).\n`
  const eng = engine(on, { files: { [KN]: old, [`${BRAIN}/knowledge/strategy.md`]: '' } })
  await passes($, eng, { tool: 'Write', file_path: KN, content: `${old}More.\n` })
  await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/drafts/x.md`, content: `[s](${BRAIN}/knowledge/strategy.md)\n` })
})

const STRAT = `${BRAIN}/knowledge/strategy.md`
const has = (...ps: string[]) => async (p: string) => ps.includes(p)
const REL = 'knowledge/product/features/x.md'

test('a new relative link that does not resolve warns', async () => {
  const v = await linkCheck(REL, '', 'Good [s](../../strategy.md), bad [m](../missing.md#x), [u](https://x.io/a.md).\n', KN, [BRAIN], HOME, has(STRAT))
  expect('deny' in v).toBe(false)
  expect(v.warn).toContain(`source-links: these new links in ${REL} do not resolve from its folder`)
  expect(v.warn).toContain('  - ../missing.md')
  expect(v.warn).not.toContain('strategy.md')
  expect(v.warn).not.toContain('x.io')
})

test('a new relative link that resolves, or an old broken one, gets no warning', async () => {
  const old = 'Old [m](../gone.md).\n'
  expect(await linkCheck(REL, old, `${old}Good [s](../../strategy.md) and [a](#anchor).\n`, KN, [BRAIN], HOME, has(STRAT))).toEqual({})
})

test('a Write with a broken new link still runs', async ($, on) => {
  const eng = engine(on)
  await passes($, eng, { tool: 'Write', file_path: KN, content: 'Bad [m](../missing.md).\n' })
})

// New source/ file names ------------------------------------------------------

test('a new source/ .md off the dated name pattern asks', async ($, on) => {
  const eng = engine(on)
  const asks: string[] = []
  on('tool.check', async (_, e, next) => {
    const v = await next(e)
    if (v.decision === 'ask') asks.push(String((v as { reason?: unknown }).reason ?? ''))
    return v
  })
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny', message: 'no' } }))
  for (const p of ['source/slack/notes.md', 'source/slack/2026-11-4-x.md', 'source/2026-11-04-x.md'])
    await $.tool.call({ tool: 'Write', file_path: `${BRAIN}/${p}`, content: 'x\n' })
  expect(asks).toHaveLength(3)
  expect(asks[0]).toContain('source-links: source/slack/notes.md is a new source/ file off the name pattern')
  expect(eng.ran()).toBe(0)
})

test('dated names, dated folders, INDEX.md and non-markdown pass', async ($, on) => {
  const eng = engine(on)
  for (const p of ['source/slack/2026-11-04-x.md', 'source/adhoc/2026-10-15-handover/1-a.md', 'source/granola/2026-10-19-call-claims/DIGEST.md', 'source/INDEX.md', 'source/adhoc/notes.csv'])
    await passes($, eng, { tool: 'Write', file_path: `${BRAIN}/${p}`, content: 'x\n' })
})

test('a CRLF source file reads the same as LF: a multi-line LF edit adds only its new link', () => {
  const crlf = OLD.replace(/\n/g, '\r\n')
  const a = { tool: 'Edit', file_path: SRC, old_string: 'Synthesis: [old](../../drafts/2026-07-27-old.md)\nBody.', new_string: 'Synthesis: [old](../../drafts/2026-07-27-old.md)\nBody [new](../../drafts/2026-10-29-x.md).' }
  expect(newLinks(a, crlf)).toEqual(newLinks(a, OLD))
  expect(newLinks(a, crlf)).toEqual(['../../drafts/2026-10-29-x.md'])
})

test('a CRLF source/ file: an LF edit is applied, so its new drafts/ link and its rewrite are seen', async () => {
  const file = `${BRAIN}/knowledge/x.md`
  const crlf = { files: { [file]: '# X\r\n\r\nline one\r\nline two\r\n', [SRC]: '# A\r\n\r\nsee [x](../../drafts/2026-10-29-x.md)\r\nend\r\n' } }
  const link = await direct({ tool: 'Edit', file_path: file, old_string: 'line one\nline two', new_string: 'line one\nsee [gone](./gone.md)' }, crlf)
  expect(((link.additionalContext ?? []) as string[]).join('\n')).toContain('./gone.md')
  // A link retarget alone passes on CRLF text as it does on LF text.
  const move = await direct({ tool: 'Edit', file_path: SRC, old_string: 'see [x](../../drafts/2026-10-29-x.md)\nend', new_string: 'see [x](../../archive/drafts/2026-10/2026-10-29-x.md)\nend' }, crlf)
  expect(((move.additionalContext ?? []) as string[]).join('\n')).not.toContain('never edited after creation')
})

test('a ~ or Git Bash path to an existing source/ file is opened as the real file', async () => {
  for (const [file_path, real] of [['~/Projects/team-brain/source/adhoc/2026-10-29-anchor.md', SRC], ['/e/repos/team-brain/source/adhoc/2026-10-29-anchor.md', 'E:/repos/team-brain/source/adhoc/2026-10-29-anchor.md']]) {
    const $ = {
      env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) },
      session: { cwd: async () => BRAIN },
      fs: {
        exists: async (p: string) => p === real,
        read: async (p: string) => {
          if (p !== real) throw new Error('ENOENT')
          return '# A\n\nold\n'
        },
      },
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const r = (await srcPreToolUse($ as any, { tool: 'Edit', file_path, old_string: 'old', new_string: 'new' } as any, (async () => ({})) as any)) as any
    expect((r.additionalContext ?? []).join('\n')).toContain('`source/` files are never edited after creation.')
  }
})

test('rm or a move of source/ itself counts, a move into archive/ passes', async () => {
  const o = { files: { [`${BRAIN}/source`]: '' } }
  const text = async (command: string) => (((await direct({ tool: 'Bash', command }, o)).additionalContext ?? []) as string[]).join('\n')
  expect(await text('rm -rf source')).toContain('`source/` files are never edited after creation.')
  expect(await text('mv source old')).toContain('`source/` files are never edited after creation.')
  expect(await text('mv source archive/source')).not.toContain('never edited after creation')
})

test('bashTargets and psTargets: a cd in a subshell or pipeline stays there, and an assigned substitution is read', () => {
  const b = (c: string) => bashTargets(c, '/x', HOME).map(t => t.p)
  expect(b('(cd /b/source && ls); rm a.md')).toEqual(['/x/a.md'])
  expect(b('cd /b/source | cat; rm a.md')).toEqual(['/x/a.md'])
  expect(b('pushd /b/source; popd; rm a.md')).toEqual(['/x/a.md'])
  expect(b('OUT=$(rm /b/source/a.md)')).toEqual(['/b/source/a.md'])
  expect(psTargets('Push-Location /b/source; Pop-Location; Remove-Item a.md', '/x', HOME).map(t => t.p)).toEqual(['/x/a.md'])
  expect(psTargets('git rm /b/source/a.md', '/x', HOME).map(t => t.p)).toEqual(['/b/source/a.md'])
})
