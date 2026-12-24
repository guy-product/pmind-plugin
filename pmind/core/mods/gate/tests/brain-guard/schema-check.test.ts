import { expect } from 'claude-code/testing'
import { test } from '../fixture'
import type { On } from 'claude-code'
import { hasBriefTemplate, hasWentWrongTable, launchesAgents, playbookProblems, playbookRel, problems, schemaPreToolUse } from '../../hooks/brain-guard/schema-check'
import { FIXTURE } from '../fixture'
import { useConfig } from '../../hooks/data'

useConfig(FIXTURE)

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const DEC = `${BRAIN}/decisions/2026-11-04-x.md`

const GOOD = [
  '# Decision record: x',
  '',
  '## State',
  'decided',
  '',
  '## Reopen if',
  'A customer churns over it.',
  '',
].join('\n')

const key = (p: unknown) => String(p).replace(/\\/g, '/').replace(/^.*(?=\/(Users|work)\/)/, '')

function world(on: On, files: Record<string, string>) {
  const f = Object.fromEntries(Object.entries(files).map(([k, v]) => [key(k), v]))
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.read', (_, e) => {
    const t = f[key(e.path)]
    if (t === undefined) throw new Error(`ENOENT ${key(e.path)}`)
    return { value: t }
  })
  on('fs.exists', (_, e) => ({ value: key(e.path) in f }))
  W = f
}
let W: Record<string, string> = {}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const write = (_$: any, file_path: string, tool_name = 'Write') => {
  // The warn rides on PreToolUse, before the write. A Write carries the text the
  // file will hold; an Edit with no edit leaves the current text.
  const $ = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) },
    session: { cwd: async () => BRAIN },
    fs: {
      exists: async (p: string) => key(p) in W,
      read: async (p: string) => {
        const t = W[key(p)]
        if (t === undefined) throw new Error(`ENOENT ${key(p)}`)
        return t
      },
    },
  }
  // A file the world does not hold is unreadable: an edit of it, which the check never blocks.
  const call = tool_name === 'Write' && key(file_path) in W ? { tool: tool_name, file_path, content: W[key(file_path)] } : { tool: tool_name === 'Write' ? 'Edit' : tool_name, file_path }
  return schemaPreToolUse($ as any, call as any, (async () => ({ additionalContext: ['from beneath'] })) as any) as Promise<any>
}

test('a decision that fits the schema adds nothing', async ($, on) => {
  world(on, { [DEC]: GOOD })
  expect((await write($, DEC)).additionalContext).toEqual(['from beneath'])
})

test('a decision with no Reopen if section warns; State, When and tags are left to the provenance hook', async ($, on) => {
  world(on, { [DEC]: GOOD.replace('## Reopen if\nA customer churns over it.\n', '').replace('decided', 'agreed') })
  const r = await write($, DEC, 'Edit')
  expect(r.additionalContext).toHaveLength(2)
  const n = r.additionalContext[1] as string
  expect(n).toContain('schema-check: decisions/2026-11-04-x.md does not match decisions/_SCHEMA.md')
  expect(n).toContain('no `## Reopen if` section')
  expect(n).not.toContain('agreed')
  expect(problems(GOOD)).toEqual([])
})

test('INDEX, _SCHEMA and files outside decisions/ are skipped', async ($, on) => {
  world(on, {})
  for (const p of [`${BRAIN}/decisions/INDEX.md`, `${BRAIN}/decisions/_SCHEMA.md`, `${BRAIN}/knowledge/gtm/INDEX.md`, `${BRAIN}/drafts/x.md`]) {
    expect((await write($, p)).additionalContext).toEqual(['from beneath'])
  }
})

test('a Windows path and archive/ are checked; an unreadable file never blocks', async ($, on) => {
  world(on, { 'E:/repos/team-brain/decisions/archive/a.md': 'no sections' })
  expect((await write($, 'E:\\repos\\team-brain\\decisions\\archive\\a.md')).additionalContext).toHaveLength(2)
  expect((await write($, `${BRAIN}/decisions/missing.md`)).additionalContext).toEqual(['from beneath'])
})

// Skills and commands as playbooks (mods/README § Skills are playbooks).

const SKILL = `${BRAIN}/skills/demo/SKILL.md`
const CMD = `${BRAIN}/.claude/commands/demo.md`
const PLAY = [
  '---',
  'name: demo',
  '---',
  '# Demo',
  '',
  '## 1. Read',
  '',
  '```bash',
  'git -C ~/Projects/team-brain pull',
  '```',
  '',
  ...Array.from({ length: 50 }, (_, i) => `${i + 2}. step ${i + 2}`),
  '',
  '## What went wrong before',
  '',
  '| Problem | Fix |',
  '| --- | --- |',
  '| stale copy | read from disk |',
  '',
].join('\n')

test('a full skill adds nothing, with no lessons.md beside it', async ($, on) => {
  world(on, { [SKILL]: PLAY })
  expect((await write($, SKILL, 'Edit')).additionalContext).toEqual(['from beneath'])
})

test('a short summary skill warns on every missing part', async ($, on) => {
  world(on, { [SKILL]: '# Demo\n\nPrinciples: be careful.\n\nWhat went wrong: nothing.\n' })
  const r = await write($, SKILL)
  expect(r.additionalContext).toHaveLength(2)
  const n = r.additionalContext[1] as string
  expect(n).toContain('schema-check: skills/demo/SKILL.md is not shaped as a playbook')
  for (const s of ['no numbered steps', 'no code fence', 'no "What went wrong" table', '5 lines, under about 60']) expect(n).toContain(s)
})

test('a short command warns on length only', async ($, on) => {
  const short = PLAY.split('\n').filter(l => !/^\d+\. step/.test(l) || /^[2-9]\. /.test(l)).join('\n')
  world(on, { [CMD]: PLAY, [`${BRAIN}/.claude/commands/short.md`]: short })
  expect((await write($, CMD)).additionalContext).toEqual(['from beneath'])
  const r = await write($, `${BRAIN}/.claude/commands/short.md`)
  expect(r.additionalContext[1]).toContain('under about 60')
  expect(r.additionalContext[1]).not.toContain('  - no numbered')
})

test('the What went wrong table needs a table, not a mention', () => {
  expect(hasWentWrongTable('Add a row to "What went wrong before" if this file has one.\n| a | b |')).toBe(false)
  expect(hasWentWrongTable('## What went wrong\n\nText\n\n### Detail\n| a | b |')).toBe(true)
  expect(hasWentWrongTable('## What went wrong\n\nNone yet.\n\n## Next\n| a | b |')).toBe(false)
  expect(hasWentWrongTable('| What went wrong | Fix |\n| --- | --- |')).toBe(true)
})

test('paths: skills, commands, worktrees; INDEX, README and other files skipped', async ($, on) => {
  expect(playbookRel(SKILL)?.kind).toBe('skill')
  expect(playbookRel(`${BRAIN}/.claude/worktrees/w1/.claude/commands/save.md`)?.kind).toBe('command')
  expect(playbookRel('E:\\repos\\team-brain\\.claude\\commands\\load.md')?.rel).toBe('.claude/commands/load.md')
  expect(playbookRel(`${BRAIN}/.claude/commands/INDEX.md`)).toBeUndefined()
  expect(playbookRel(`${BRAIN}/skills/demo/lessons.md`)).toBeUndefined()
  expect(playbookRel(`${HOME}/.claude/commands/x.md`)).toBeUndefined()
  world(on, { [`${BRAIN}/.claude/commands/INDEX.md`]: 'x' })
  expect((await write($, `${BRAIN}/.claude/commands/INDEX.md`)).additionalContext).toEqual(['from beneath'])
})

// Agent brief templates (mods/README § Skills are playbooks: "agent brief templates to copy") ------------------

test('hit: a skill that launches agents with no brief template warns', async ($, on) => {
  const text = `${PLAY}\n## 3. Fan out\n\nLaunch one background agent per source and wait.\n`
  expect(playbookProblems(text).join()).toMatch(/no brief template/)
  expect(playbookProblems(`${PLAY}\nSpawn a fresh agent that did not write the text.\n`).join()).toMatch(/no brief template/)
  world(on, { [SKILL]: text })
  expect((await write($, SKILL)).additionalContext[1]).toContain('no brief template')
})

test('near miss: a brief in a fence, a brief heading, or a pointer to the skill with the briefs passes', () => {
  const base = `${PLAY}\nLaunch one background agent per source.\n`
  expect(playbookProblems(`${base}\nBrief for each agent:\n\n\`\`\`text\nRead X. Report Y.\n\`\`\`\n`)).toEqual([])
  expect(playbookProblems(`${base}\n## Agent brief template\n\nRead X.\n`)).toEqual([])
  expect(playbookProblems(`${base}\nPrompt:\n> Read X and report Y.\n`)).toEqual([])
  expect(playbookProblems(`${base}\nBuild briefs follow \`skills/prototype/SKILL.md\`.\n`)).toEqual([])
})

test('near miss: a skill that names agents without launching any needs no brief', () => {
  expect(launchesAgents(`${PLAY}\nThe support agents page lists every agent.\n`)).toBe(false)
  expect(hasBriefTemplate('Read the brief.\n\nlater\n\n\n\n```\nx\n```')).toBe(false)
})

test('a .md written outside the brain is never read', async ($, on) => {
  let reads = 0
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.read', () => (reads++, { value: '## Points discussed\n- a\n- b\n- c\n- d\n' }))
  on('fs.exists', () => ({ value: false }))
  on('classic.PostToolUse', () => ({ additionalContext: ['from beneath'] }))
  const r = await write($, '/Users/user/Projects/other/drafts/notes.md')
  expect(r.additionalContext).toEqual(['from beneath'])
  expect(reads).toBe(0)
})

test('an LF edit of a CRLF decision file is applied before the check', async ($, on) => {
  world(on, { [DEC]: GOOD.replace(/\n/g, '\r\n') })
  const $f = {
    env: { get: async (n: string) => (n === 'HOME' ? HOME : undefined) },
    session: { cwd: async () => BRAIN },
    fs: { exists: async () => true, read: async () => W[key(DEC)]! },
  }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const r = (await schemaPreToolUse($f as any, { tool: 'Edit', file_path: DEC, old_string: '\n## Reopen if\nA customer churns over it.\n', new_string: '' } as any, (async () => ({})) as any)) as any
  expect((r.additionalContext ?? []).join('\n')).toContain('no `## Reopen if` section')
})
