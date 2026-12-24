import { expect, test } from 'claude-code/testing'
import { foldersNamed } from '../hooks/agents'
import { parseRule } from '../hooks/loader'
import { changedUnderMe } from '../hooks/texts'
import { BRAIN, engine, rule, shown } from './world'

// Agent lines and the rules folders a brief names, on SubagentStart, and the changed-under-me note.

const CONFIG = {
  brainRoot: '.',
  rulesRoots: ['layers/person/rules', 'layers/company/rules'],
  agentLines: 'layers/person/rules/general/agent-lines.md',
  checks: { 'agent-lines': { rule: 'layers/person/rules/general/agent-lines.md § Agent lines' }, 'changed-under-me': { rule: 'rules/how-i-work.md § Changed under me' } },
}
const FILES = {
  [`${BRAIN}/layers/person/rules/general/agent-lines.md`]: rule(['index'], '## Agent lines\n\n- Never git stash.'),
  [`${BRAIN}/layers/company/rules/discovery/discovery.md`]: rule(['knowledge/users/**'], '## Discovery'),
  [`${BRAIN}/layers/company/rules/discovery/meetings.md`]: rule(['notes/**'], '## Meetings'),
  [`${BRAIN}/layers/person/rules/writing/voice.md`]: rule(['drafts/**'], '## Voice'),
}

const start = ($: any, agent_id: string, agent_type: string) => $.classic.SubagentStart({ agent_id, agent_type })

test('SubagentStart adds the agent lines once per agent, front matter cut', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: FILES })
  const a = await start($, 'a1', 'fix')
  expect(a.additionalContext).toEqual(['Lines every agent of this brain follows:\n\n## Agent lines\n\n- Never git stash.'])
  expect((await start($, 'a1', 'fix')).additionalContext).toBeUndefined()
  expect((await start($, 'a2', 'audit')).additionalContext?.length).toBe(1)
  expect(w.fires().map(f => [f.check, f.rule])).toEqual([
    ['agent-lines', 'layers/person/rules/general/agent-lines.md § Agent lines'],
    ['agent-lines', 'layers/person/rules/general/agent-lines.md § Agent lines'],
  ])
})

test('no agentLines key or no file: nothing added', async ($, on) => {
  engine(on, { config: { ...CONFIG, agentLines: undefined }, files: FILES })
  expect((await start($, 'a1', 'fix')).additionalContext).toBeUndefined()
})

test('a brief naming a rules folder: the next subagent of that type gets the folder, never the input rewritten', async ($, on) => {
  let seen: unknown
  engine(on, { config: CONFIG, files: FILES, onTool: e => void (e.tool === 'Agent' && (seen = e.prompt)) })
  const brief = 'Read layers/company/rules/discovery/ first, then sort the calls.'
  await $.tool.call({ tool: 'Agent', description: 'd', prompt: brief, subagent_type: 'research' } as never)
  expect(seen).toBe(brief)
  // An agent of another type starts first: it gets the lines only.
  expect((await start($, 'x1', 'fix')).additionalContext).toHaveLength(1)
  const r = await start($, 'r1', 'research')
  expect(shown(r.additionalContext)).toEqual(['layers/company/rules/discovery/discovery.md', 'layers/company/rules/discovery/meetings.md'])
  // Already shown in that loop: the loader adds it no second time.
  expect((await $.tool.call({ tool: 'Read', file_path: `${BRAIN}/knowledge/users/a.md`, agentId: 'r1' } as never)).context).toBeUndefined()
  expect(shown((await $.tool.call({ tool: 'Read', file_path: `${BRAIN}/knowledge/users/a.md`, agentId: 'r2' } as never)).context)).toEqual(['layers/company/rules/discovery/discovery.md'])
})

test('two briefs of one type are matched in call order; a denied launch queues nothing', async ($, on) => {
  engine(on, { config: CONFIG, files: FILES, deny: [] })
  await $.tool.call({ tool: 'Agent', description: 'd', prompt: 'rules/writing/ applies', subagent_type: 'fix' } as never)
  await $.tool.call({ tool: 'Agent', description: 'd', prompt: 'see rules/discovery/discovery.md', subagent_type: 'fix' } as never)
  expect(shown((await start($, 'f1', 'fix')).additionalContext)).toEqual(['layers/person/rules/writing/voice.md'])
  expect(shown((await start($, 'f2', 'fix')).additionalContext)).toEqual(['layers/company/rules/discovery/discovery.md', 'layers/company/rules/discovery/meetings.md'])
  expect(shown((await start($, 'f3', 'fix')).additionalContext)).toEqual([])
})

test('a denied Agent launch leaves no folder waiting', async ($, on) => {
  engine(on, { config: CONFIG, files: FILES, deny: ['Agent'] })
  await $.tool.call({ tool: 'Agent', description: 'd', prompt: 'rules/writing/ applies', subagent_type: 'fix' } as never)
  expect(shown((await start($, 'f1', 'fix')).additionalContext)).toEqual([])
})

test('agents of one type launched together: the folder goes to the one whose brief named it', async ($, on) => {
  const waiting: (() => void)[] = []
  let arrived = () => {}
  const hold = () =>
    new Promise<void>(go => {
      waiting.push(go)
      arrived()
    })
  engine(on, { config: CONFIG, files: FILES, hold })
  // Every call is in flight, each held beneath the plugin, before the first agent starts.
  const calls: Promise<unknown>[] = []
  for (const prompt of ['Count the files.', 'rules/discovery/ applies', 'List the folders.', 'rules/writing/ applies']) {
    const here = new Promise<void>(done => (arrived = done))
    calls.push($.tool.call({ tool: 'Agent', description: 'd', prompt, subagent_type: 'fix' } as never))
    await here
  }
  const got: Record<string, string[]> = {}
  const begin = async (id: string) => void (got[id] = shown((await start($, id, 'fix')).additionalContext))
  await begin('A')
  waiting[0]!() // A's call ends while C, which named nothing either, still waits
  await calls[0]
  for (const id of ['B', 'C', 'D']) await begin(id)
  waiting.forEach(go => go())
  await Promise.all(calls)
  expect(got).toEqual({
    A: [],
    B: ['layers/company/rules/discovery/discovery.md', 'layers/company/rules/discovery/meetings.md'],
    C: [],
    D: ['layers/person/rules/writing/voice.md'],
  })
})

test('a brief that named no folder does not hold up a later agent of its type', async ($, on) => {
  engine(on, { config: CONFIG, files: FILES })
  // This launch starts no local subagent (a remote one, say).
  await $.tool.call({ tool: 'Agent', description: 'd', prompt: 'Count the files.', subagent_type: 'fix' } as never)
  await $.tool.call({ tool: 'Agent', description: 'd', prompt: 'rules/writing/ applies', subagent_type: 'fix' } as never)
  expect(shown((await start($, 'f1', 'fix')).additionalContext)).toEqual(['layers/person/rules/writing/voice.md'])
})

test('foldersNamed reads root-prefixed, bare and file mentions; unknown folders are ignored', () => {
  const rules = Object.entries(FILES).map(([p, t]) => {
    const rel = p.slice(BRAIN.length + 1)
    return parseRule(rel, rel.startsWith('layers/person') ? 'layers/person/rules' : 'layers/company/rules', t)!
  })
  expect(foldersNamed('read E:/repos/brain/layers/company/rules/discovery/ now', rules)).toEqual(['layers/company/rules/discovery'])
  expect(foldersNamed('rules/writing/voice.md and `rules/nope/`', rules)).toEqual(['layers/person/rules/writing'])
  expect(foldersNamed('no rules here', rules)).toEqual([])
})

// --- changed under me ------------------------------------------------------------------------

const CHANGED = 'File has been modified since read, either by the user or by a linter. Read it again before attempting to write it.'

test('an Edit refused because the file changed since the read gets one re-read note', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: FILES, error: CHANGED })
  const r = await $.tool.call({ tool: 'Edit', file_path: '/x/a.md', old_string: 'a', new_string: 'b' } as never)
  expect(r.context).toEqual([changedUnderMe('/x/a.md', 'rules/how-i-work.md § Changed under me')])
  expect(r.context![0]).toContain('Read it again and merge')
  expect((await $.tool.call({ tool: 'Write', file_path: '/x/a.md', content: 'b' } as never)).context).toBeUndefined()
  expect((await $.tool.call({ tool: 'Write', file_path: '/x/a.md', content: 'b', agentId: 'a1' } as never)).context?.length).toBe(1)
  expect(w.fires().filter(f => f.check === 'changed-under-me').length).toBe(2)
})

test('other errors, reads and passing writes get no note', async ($, on) => {
  engine(on, { config: CONFIG, files: FILES, error: 'String to replace not found in file.' })
  expect((await $.tool.call({ tool: 'Edit', file_path: '/x/a.md', old_string: 'a', new_string: 'b' } as never)).context).toBeUndefined()
})

test('the note needs no config', async ($, on) => {
  engine(on, { config: null, error: CHANGED })
  const r = await $.tool.call({ tool: 'Write', file_path: '/x/b.md', content: 'b' } as never)
  expect(r.context).toEqual([changedUnderMe('/x/b.md', undefined)])
})
