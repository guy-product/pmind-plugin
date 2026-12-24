import { expect, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import { frontMatter, globRe, parseRule } from '../hooks/loader'
import { ancestors, norm } from '../hooks/shared/brain-config'
import { BRAIN, HOME, engine, rule, shown } from './world'

// The loader on .claude/rules/ (the roots when the config names none) and on rulesRoots folders.

const CLAUDE_RULES: Record<string, string> = {
  'index-cap.md': '---\npaths:\n  - "INDEX.md"\n---\n\n### INDEX.md is capped\n\n- Ceiling 15KB or 160 lines.\n',
  'drafts-and-archiving.md': '---\npaths:\n  - "drafts/**"\n---\n\n### Archive done work\n\n- Archive verbatim.\n',
  'linking-and-citing.md': '---\npaths:\n  - "knowledge/**/*.md"\n  - "decisions/**/*.md"\n---\n\n## Linking rules\n',
  'schemas-and-index.md': '---\npaths:\n  - "decisions/**"\n  - "knowledge/**/INDEX.md"\n---\n\n## Schemas\n',
  'source-preservation.md': '---\npaths:\n  - "source/**"\n---\n\n## Source preservation\n\n- Copy verbatim.\n',
  'filing.md': '---\npaths:\n  - "knowledge/**"\n  - "decisions/**"\n  - "source/**"\n---\n\n## Operating loop\n',
  'notes.md': 'no front matter, never loaded\n',
}
const classic = (): Record<string, string> =>
  Object.fromEntries([[`${BRAIN}/company/COMPANY.md`, '# Company'], ...Object.entries(CLAUDE_RULES).map(([n, t]) => [`${BRAIN}/.claude/rules/${n}`, t])])

const LAYERS = {
  [`${BRAIN}/layers/person/rules/INDEX.md`]: '# Rules index\n\n- [general/agent-lines](general/agent-lines.md): agent lines; loads on index\n',
  [`${BRAIN}/layers/person/rules/writing/voice.md`]: rule(['drafts/**', 'knowledge/**'], '## Voice\n\n- Plain words.'),
  [`${BRAIN}/layers/person/rules/writing/voice.full.md`]: '# full text, no front matter\n',
  [`${BRAIN}/layers/person/rules/general/agent-lines.md`]: rule(['index'], '## Agent lines\n\n- Commit by path.'),
  [`${BRAIN}/layers/person/rules/general/how-i-work.md`]: rule(['index', 'layers/*/skills/**'], '## How I work'),
  [`${BRAIN}/layers/person/rules/archive/old.md`]: rule(['drafts/**'], '## Archived, never loads'),
  [`${BRAIN}/layers/company/rules/discovery/discovery.md`]: rule(['source/**', 'knowledge/users/**'], '## Discovery'),
}
const LAYERS_CONFIG = { brainRoot: '.', rulesRoots: ['layers/person/rules', 'layers/company/rules'], rulesIndex: 'layers/person/rules/INDEX.md', checks: { loader: { rule: 'rules/x.md § Loader' } } }

const read = ($: Engine, file_path: string, agentId?: string) => $.tool.call({ tool: 'Read', file_path, ...(agentId ? { agentId } : {}) } as never)

// --- .claude/rules/, the default roots -------------------------------------------------
// Claude Code loads .claude/rules/ itself in a session at the brain root, so these run in a
// brain subfolder, where only the loader does.
const SUB = `${BRAIN}/drafts`

test('at the brain root .claude/rules/ is left to Claude Code; the rulesRoots folders still load', async ($, on) => {
  engine(on, { cwd: BRAIN, files: { ...classic(), ...LAYERS }, config: { ...LAYERS_CONFIG, rulesRoots: [...LAYERS_CONFIG.rulesRoots, '.claude/rules'] } })
  expect(shown((await read($, `${BRAIN}/drafts/x.md`)).context)).toEqual(['layers/person/rules/writing/voice.md'])
})

test('in the home folder .claude/rules/ loads: nothing else loads it there', async ($, on) => {
  engine(on, { cwd: HOME, files: classic(), env: { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` } })
  expect(shown((await read($, `${BRAIN}/INDEX.md`)).context)).toEqual(['.claude/rules/index-cap.md'])
})

test('a matching brain path gets the rule text once per agent loop', async ($, on) => {
  engine(on, { cwd: SUB, files: classic() })
  const r = await read($, `${BRAIN}/source/adhoc/x.md`)
  expect(shown(r.context)).toEqual(['.claude/rules/filing.md', '.claude/rules/source-preservation.md'])
  expect(r.context!.join('\n')).toContain('Source preservation')
  expect(r.context!.join('\n')).not.toContain('paths:\n')
  const again = await $.tool.call({ tool: 'Edit', file_path: `${BRAIN}/source/other.md`, old_string: 'x', new_string: 'y' })
  expect(again.context).toBeUndefined()
})

test('a non-matching brain path and a path outside the brain get nothing', async ($, on) => {
  engine(on, { cwd: SUB, files: classic() })
  expect((await read($, `${BRAIN}/scripts/x.py`)).context).toBeUndefined()
  expect((await read($, '/elsewhere/source/x.md')).context).toBeUndefined()
})

test('decisions/x.md gets its three rules; INDEX.md only the cap', async ($, on) => {
  engine(on, { cwd: SUB, files: classic() })
  const r = await $.tool.call({ tool: 'Write', file_path: `${BRAIN}/decisions/x.md`, content: 'x' })
  expect(shown(r.context).sort()).toEqual(['.claude/rules/filing.md', '.claude/rules/linking-and-citing.md', '.claude/rules/schemas-and-index.md'])
  const i = await $.tool.call({ tool: 'Edit', file_path: `${BRAIN}/INDEX.md`, old_string: 'a', new_string: 'b' })
  expect(shown(i.context)).toEqual(['.claude/rules/index-cap.md'])
})

test('outside the brain, the PM_BRAIN_CONFIG variable finds it', async ($, on) => {
  engine(on, { cwd: HOME, files: classic(), env: { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` } })
  expect(shown((await read($, `${BRAIN}/drafts/2026-01-01-x.md`)).context)).toEqual(['.claude/rules/drafts-and-archiving.md'])
})

test('outside the brain, the ~/.claude/pm-brain.json pointer finds it', async ($, on) => {
  engine(on, { cwd: HOME, files: { ...classic(), [`${HOME}/.claude/pm-brain.json`]: JSON.stringify({ brainConfig: `${BRAIN}/brain.config.json` }) } })
  expect(shown((await read($, `${BRAIN}/knowledge/x/y.md`)).context)).toContain('.claude/rules/linking-and-citing.md')
})

test('a brainRoot elsewhere is the root rules are read from', async ($, on) => {
  const other = '/data/brain2'
  engine(on, { config: { brainRoot: '../../data/brain2' }, files: { ...classic(), [`${other}/.claude/rules/only.md`]: '---\npaths: ["notes/**"]\n---\nOnly rule' } })
  expect((await read($, `${BRAIN}/notes/x.md`)).context).toBeUndefined()
  expect((await read($, `${other}/notes/x.md`)).context![0]).toContain('Only rule')
})

test('no config: every call passes, one hint at session start inside a brain', async ($, on) => {
  const w = engine(on, { cwd: `${BRAIN}/knowledge`, config: null, files: classic() })
  await $.session.start({ cwd: BRAIN, surface: 'terminal', isInteractive: true })
  expect(w.toasts.length).toBe(1)
  expect(w.toasts[0]).toContain('scripts/make_config.py')
  expect((await read($, `${BRAIN}/INDEX.md`)).context).toBeUndefined()
})

test('no config outside any brain: no hint', async ($, on) => {
  const w = engine(on, { cwd: '/tmp/x', config: null })
  await $.session.start({ cwd: '/tmp/x', surface: 'terminal', isInteractive: true })
  expect(w.toasts).toEqual([])
})

test('a config that does not parse passes every call', async ($, on) => {
  engine(on, { config: '{ not json', files: classic() })
  expect((await read($, `${BRAIN}/INDEX.md`)).context).toBeUndefined()
})

test('a denied or failed call adds nothing and records nothing', async ($, on) => {
  engine(on, { cwd: SUB, files: classic(), deny: ['Read'] })
  expect((await read($, `${BRAIN}/INDEX.md`)).context).toBeUndefined()
  expect((await $.tool.call({ tool: 'Edit', file_path: `${BRAIN}/INDEX.md`, old_string: 'a', new_string: 'b' })).context?.length).toBe(1)
})

test('an unchanged rules file is parsed once', async ($, on) => {
  const reads: string[] = []
  engine(on, { cwd: SUB, files: classic(), reads })
  await read($, `${BRAIN}/source/one.md`)
  reads.length = 0
  expect((await read($, `${BRAIN}/source/two.md`)).context).toBeUndefined()
  expect(reads.filter(p => p.includes('/.claude/rules/'))).toEqual([])
})

test('Windows spellings and a path relative to the session folder', async ($, on) => {
  engine(on, { files: classic(), cwd: '/work', env: { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` } })
  expect(shown((await read($, String.raw`\work\brain\drafts\x.md`)).context)).toEqual(['.claude/rules/drafts-and-archiving.md'])
  expect(shown((await read($, 'brain/source/y.md')).context)).toEqual(['.claude/rules/filing.md', '.claude/rules/source-preservation.md'])
})

// A session started in the brain gets the rules too.
test('a session started in the brain gets the rules: Claude Code never loads the rules roots itself', async ($, on) => {
  engine(on, { files: { ...LAYERS }, config: LAYERS_CONFIG, cwd: BRAIN })
  expect(shown((await read($, 'drafts/x.md')).context)).toEqual(['layers/person/rules/writing/voice.md'])
})

test('a rule shown to one subagent still reaches its sibling and the main thread, once each', async ($, on) => {
  engine(on, { cwd: SUB, files: classic() })
  const at = (agentId?: string) => read($, String.raw`\work\brain\knowledge\product\deck-review\checks.md`, agentId)
  const filing = (r: { context?: readonly string[] }) => shown(r.context).filter(p => p === '.claude/rules/filing.md').length
  expect(filing(await at('a1'))).toBe(1)
  expect(filing(await at('a2'))).toBe(1)
  expect(filing(await at())).toBe(1)
  expect(filing(await at('a1'))).toBe(0)
  expect(filing(await at())).toBe(0)
})

test('filing.md is injected on knowledge/, decisions/ and source/ files', async ($, on) => {
  engine(on, { cwd: SUB, files: classic() })
  for (const f of ['knowledge/product/a.md', 'decisions/2026-11-21-x.md', 'source/adhoc/y.md']) {
    expect(shown((await read($, `${BRAIN}/${f}`, f)).context)).toContain('.claude/rules/filing.md')
  }
})

// --- rulesRoots, loads_on ----------------------------------------------------------

test('loads_on files in folders under each rules root; index never path-loads; archive and .full.md never load', async ($, on) => {
  const w = engine(on, { files: { ...LAYERS }, config: LAYERS_CONFIG })
  const d = await read($, `${BRAIN}/drafts/x.md`)
  expect(shown(d.context)).toEqual(['layers/person/rules/writing/voice.md'])
  expect(d.context![0]).toContain('Plain words.')
  expect(d.context![0]).toContain(`resolve from ${BRAIN}/layers/person/rules/writing/`)
  expect(shown((await read($, `${BRAIN}/knowledge/users/voc/INDEX.md`)).context)).toEqual(['layers/company/rules/discovery/discovery.md'])
  expect(shown((await read($, `${BRAIN}/layers/company/skills/a/SKILL.md`)).context)).toEqual(['layers/person/rules/general/how-i-work.md'])
  expect((await read($, `${BRAIN}/layers/person/rules/INDEX.md`)).context).toBeUndefined()
  const fires = w.fires()
  expect(fires.length).toBe(3)
  expect(fires[0]).toMatchObject({ mod: 'context', check: 'loader', answer: 'allow', rule: 'rules/x.md § Loader', detail: 'layers/person/rules/writing/voice.md' })
})

test('Grep and Glob on a brain folder load what its files would', async ($, on) => {
  engine(on, { files: { ...LAYERS }, config: LAYERS_CONFIG, cwd: HOME, env: { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` } })
  expect(shown((await $.tool.call({ tool: 'Grep', pattern: 'x', path: `${BRAIN}/drafts` } as never)).context)).toEqual(['layers/person/rules/writing/voice.md'])
  expect(shown((await $.tool.call({ tool: 'Glob', pattern: `${BRAIN}/source/**/*.md` } as never)).context)).toEqual(['layers/company/rules/discovery/discovery.md'])
  expect((await $.tool.call({ tool: 'Grep', pattern: 'x' } as never)).context).toBeUndefined()
})

test('globs, front matter and paths', () => {
  expect(globRe('knowledge/**/*.md').test('knowledge/x.md')).toBe(true)
  expect(globRe('knowledge/**/*.md').test('knowledge/x/y/z.md')).toBe(true)
  expect(globRe('knowledge/**/INDEX.md').test('knowledge/x/INDEX.md')).toBe(true)
  expect(globRe('INDEX.md').test('knowledge/INDEX.md')).toBe(false)
  expect(globRe('drafts/*-cycle-*-deck/README.md').test('drafts/2027-04-06-cycle-7-deck/README.md')).toBe(true)
  expect(globRe('{drafts,knowledge}/**').test('knowledge/a.md')).toBe(true)
  expect(globRe('**/*.sql').test('a/b/c.sql')).toBe(true)
  expect(globRe('**/*.sql').test('c.sql')).toBe(true)
  expect(parseRule('r/x.md', 'r', '---\r\npaths: ["x/**", y]\r\n---\r\nbody')?.globs).toEqual(['x/**', 'y'])
  expect(parseRule('r/a/x.md', 'r', '---\nloads_on:\n  - "index"\n  - "x/**"\nlayer: person\nsources:\n  - M/a\n---\nb')).toMatchObject({ folder: 'a', globs: ['index', 'x/**'] })
  expect(parseRule('r/x.md', 'r', '---\nlayer: person\n---\nbody')).toBeUndefined()
  expect(parseRule('r/x.md', 'r', 'no front matter')).toBeUndefined()
  expect(frontMatter('---\nchecks: [a, "b"]\n---\n')?.fields.checks).toEqual(['a', 'b'])
  expect(norm('X:\\one\\two\\..\\three', null, HOME)).toBe('X:/one/three')
  expect(norm('~/x', null, HOME)).toBe(`${HOME}/x`)
  expect(ancestors('/one/two')).toEqual(['/one/two', '/one', ''])
})

// --- after /clear or a compaction ---------------------------------------------------

const MSGS = [{ role: 'user' as const, text: 'summary', toolUses: [] }]

test('after a compaction of the main conversation a rule is shown again', async ($, on) => {
  engine(on, { cwd: SUB, files: classic() })
  on('session.compact', () => ({ messages: MSGS }))
  expect((await read($, `${BRAIN}/source/a.md`)).context?.length).toBe(2)
  expect((await read($, `${BRAIN}/source/b.md`)).context).toBeUndefined()
  await $.session.compact({ trigger: 'auto', messages: MSGS } as never)
  expect((await read($, `${BRAIN}/source/c.md`)).context?.length).toBe(2)
})

test('a subagent compaction shows that subagent its rules again, not the main thread; a skipped one changes nothing', async ($, on) => {
  engine(on, { cwd: SUB, files: classic() })
  let skip = false
  on('session.compact', () => (skip ? { skip: 'no' } : { messages: MSGS }))
  expect((await read($, `${BRAIN}/source/a.md`)).context?.length).toBe(2)
  expect((await read($, `${BRAIN}/source/a.md`, 'a1')).context?.length).toBe(2)
  await $.session.compact({ trigger: 'auto', agentId: 'a1', messages: MSGS } as never)
  expect((await read($, `${BRAIN}/source/b.md`)).context).toBeUndefined()
  expect((await read($, `${BRAIN}/source/b.md`, 'a1')).context?.length).toBe(2)
  skip = true
  await $.session.compact({ trigger: 'manual', messages: MSGS } as never)
  expect((await read($, `${BRAIN}/source/c.md`)).context).toBeUndefined()
})

test('after /clear a rule is shown again', async ($, on) => {
  engine(on, { cwd: SUB, files: classic() })
  on('session.end', (_, e) => ({ sessionId: e.sessionId }))
  expect((await read($, `${BRAIN}/source/a.md`)).context?.length).toBe(2)
  await $.session.end({ reason: 'clear', sessionId: 's1', resume: {} } as never)
  expect((await read($, `${BRAIN}/source/b.md`)).context?.length).toBe(2)
})

test('an inline brace glob keeps its commas, and a glob that does not parse stops no other rule', () => {
  expect(parseRule('r/x.md', 'r', '---\nloads_on: "{knowledge,decisions}/**"\n---\nb')?.globs).toEqual(['{knowledge,decisions}/**'])
  expect(parseRule('r/x.md', 'r', '---\npaths: ["drafts/**/*.{md,html}", "x/**"]\n---\nb')?.globs).toEqual(['drafts/**/*.{md,html}', 'x/**'])
  expect(globRe('{knowledge').test('knowledge')).toBe(false)
})

test('a Grep or Glob on a folder loads the rules for the file types it covers', async ($, on) => {
  const D = `${BRAIN}/.claude/rules`
  const files = {
    [`${D}/api.md`]: rule(['src/api/**/*.ts'], '## Api'),
    [`${D}/css.md`]: rule(['src/api/**/*.css'], '## Css'),
    [`${D}/web.md`]: rule(['src/web/*.{ts,tsx}'], '## Web'),
    [`${D}/sql.md`]: rule(['**/*.sql'], '## Sql'),
    [`${D}/docs.md`]: rule(['docs/**/*.md'], '## Docs'),
  }
  engine(on, { cwd: SUB, files })
  // Each call runs as its own agent, so once per loop hides nothing.
  let n = 0
  const names = async (call: Record<string, unknown>) =>
    shown((await $.tool.call({ ...call, agentId: `f${n++}` } as never)).context).map(p => p.slice('.claude/rules/'.length))
  const cases: [Record<string, unknown>, string[]][] = [
    [{ tool: 'Glob', pattern: `${BRAIN}/src/api/**/*.ts` }, ['api.md']],
    [{ tool: 'Glob', pattern: '**/*.css', path: `${BRAIN}/src/api/v2` }, ['css.md']],
    [{ tool: 'Glob', pattern: '*.tsx', path: `${BRAIN}/src/web` }, ['web.md']],
    [{ tool: 'Glob', pattern: '**/*.sql', path: `${BRAIN}/db` }, ['sql.md']],
    [{ tool: 'Grep', pattern: 'x', path: `${BRAIN}/src/api`, glob: '*.ts' }, ['api.md']],
    [{ tool: 'Grep', pattern: 'x', path: `${BRAIN}/src/api` }, ['api.md', 'css.md']],
    [{ tool: 'Grep', pattern: 'x', path: `${BRAIN}/docs` }, ['docs.md']],
    // Elsewhere, or another file type: nothing.
    [{ tool: 'Grep', pattern: 'x', path: `${BRAIN}/src` }, []],
    [{ tool: 'Grep', pattern: 'x', path: `${BRAIN}/scripts` }, []],
    [{ tool: 'Grep', pattern: 'x', path: `${BRAIN}/src/api`, glob: '*.py' }, []],
    [{ tool: 'Glob', pattern: `${BRAIN}/src/api/**/*.py` }, []],
    [{ tool: 'Glob', pattern: `${BRAIN}/src/web/deep/*.ts` }, []],
  ]
  for (const [call, want] of cases) expect([call, await names(call)]).toEqual([call, want])
})

test('at the brain root a folder search leaves .claude/rules/ to Claude Code too', async ($, on) => {
  engine(on, { cwd: BRAIN, files: { [`${BRAIN}/.claude/rules/api.md`]: rule(['src/api/**/*.ts'], '## Api') } })
  expect((await $.tool.call({ tool: 'Grep', pattern: 'x', path: `${BRAIN}/src/api` } as never)).context).toBeUndefined()
})
