import { expect, test, type Engine } from 'claude-code/testing'
import { settings } from '../hooks/solo'
import { soloBlock, soloNudge, soloToast } from '../hooks/texts'
import { BRAIN, engine } from './world'

// Solo-watch: nudges at 8 and 16, never a deny, with fanOut.block false; a deny at twice the
// threshold when fanOut.block is on, the retry passing.

const LIVE = { brainRoot: '.', fanOut: { threshold: 8, block: false } }
const TYPES = ['audit', 'fix', 'research']
const GATE = { brainRoot: '.', agentTypes: TYPES, fanOut: { threshold: 3, block: true } }

const prompt = ($: Engine) => $.classic.UserPromptSubmit({ prompt: 'go' })
const solo = async ($: Engine) => (await $.tool.call({ tool: 'Read', file_path: '/tmp/x' })).context ?? []
const soloRun = async ($: Engine, n: number) => {
  const out: (readonly string[])[] = []
  for (let i = 0; i < n; i++) out.push(await solo($))
  return out
}
const nudgedAt = (contexts: (readonly string[])[]) => contexts.flatMap((c, i) => (c.some(t => t.startsWith('SOLO-WATCH:')) ? [i + 1] : []))
// Per call: 'nudge', 'deny' or ''.
const run = async ($: Engine, n: number) => {
  const out: string[] = []
  for (let i = 0; i < n; i++) {
    const r = await $.tool.call({ tool: 'Read', file_path: '/tmp/x' })
    out.push(r.deny !== undefined || r.isError ? 'deny' : (r.context ?? []).some(t => t.startsWith('SOLO-WATCH:')) ? 'nudge' : '')
  }
  return out
}

// --- nudges only -------------------------------------------------------------------

test('8 solo calls: the 8th result carries the nudge, toast shown', async ($, on) => {
  const w = engine(on, { config: LIVE })
  await prompt($)
  const contexts = await soloRun($, 8)
  expect(nudgedAt(contexts)).toEqual([8])
  expect(contexts[7]).toEqual([soloNudge(8, false)])
  expect(soloNudge(8, false)).toBe(
    'SOLO-WATCH: 8 tool calls in the main thread this turn with no agent launched. If the rest splits into independent pieces, parallel background agents may help; stay solo for a sequential chain, shared state, or trivial work where setup costs more.',
  )
  expect(w.toasts).toEqual([soloToast(8)])
  expect(w.fires().map(f => [f.check, f.answer])).toEqual([['solo-watch', 'warn']])
})

test('an Agent call resets the count', async ($, on) => {
  engine(on, { config: LIVE })
  await prompt($)
  const before = await soloRun($, 7)
  await $.tool.call({ tool: 'Agent', description: 'd', prompt: 'p', subagent_type: 'fix' } as never)
  const after = await soloRun($, 7)
  expect(nudgedAt([...before, ...after])).toEqual([])
  expect(await solo($)).toEqual([soloNudge(8, true)])
})

test('Workflow and SendMessage reset the count too', async ($, on) => {
  engine(on, { config: LIVE })
  await prompt($)
  for (const tool of ['Workflow', 'SendMessage']) {
    expect(nudgedAt(await soloRun($, 7))).toEqual([])
    await $.tool.call({ tool, x: 1 } as never)
  }
  expect(nudgedAt(await soloRun($, 7))).toEqual([])
})

test('subagent calls are ignored', async ($, on) => {
  const w = engine(on, { config: LIVE })
  await prompt($)
  for (let i = 0; i < 20; i++) expect((await $.tool.call({ tool: 'Read', file_path: '/tmp/x', agentId: 'a1' })).context ?? []).toEqual([])
  expect(nudgedAt(await soloRun($, 7))).toEqual([])
  expect(w.toasts).toEqual([])
})

test('a new prompt resets the count', async ($, on) => {
  engine(on, { config: LIVE })
  await prompt($)
  expect(nudgedAt(await soloRun($, 7))).toEqual([])
  await prompt($)
  expect(nudgedAt(await soloRun($, 8))).toEqual([8])
})

test('second nudge at 16, none after', async ($, on) => {
  const w = engine(on, { config: LIVE })
  await prompt($)
  const contexts = await soloRun($, 40)
  expect(nudgedAt(contexts)).toEqual([8, 16])
  expect(contexts[15]).toEqual([soloNudge(16, false)])
  expect(w.toasts).toEqual([soloToast(8), soloToast(16)])
})

test('a denied call never blocks: the nudge rides the next result', async ($, on) => {
  engine(on, { config: LIVE, deny: ['Bash'] })
  await prompt($)
  await soloRun($, 7)
  const denied = await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect(denied.deny !== undefined || denied.isError === true).toBe(true)
  expect(await solo($)).toEqual([soloNudge(8, false)])
})

test('a denied Agent launch does not reset the count', async ($, on) => {
  engine(on, { config: LIVE, deny: ['Agent'] })
  await prompt($)
  await soloRun($, 7)
  const r = await $.tool.call({ tool: 'Agent', description: 'd', prompt: 'p', subagent_type: 'general-purpose' } as never)
  expect(r.deny !== undefined || r.isError === true).toBe(true)
  expect(await solo($)).toEqual([soloNudge(8, false)])
})

test('the nudge does not name the agent types; the deny does', () => {
  expect(soloNudge(8, false)).not.toContain('subagent_type')
  expect(soloNudge(8, true).endsWith('trivial work where setup costs more.')).toBe(true)
  expect(soloNudge(8, true)).not.toContain('now')
  expect(soloBlock(6, TYPES)).toContain('audit, fix, research')
  expect(soloBlock(6, TYPES)).toContain('retry this call: the retry goes through')
})

// --- engine fan-out-gate -------------------------------------------------------------

test('block on: the call at twice the threshold is denied once, and the retry passes', async ($, on) => {
  const w = engine(on, { config: GATE })
  await prompt($)
  expect(await run($, 8)).toEqual(['', '', 'nudge', '', '', 'deny', '', ''])
  expect(w.fires().map(f => f.answer)).toEqual(['warn', 'block'])
})

test('block false: the second step is a nudge', async ($, on) => {
  engine(on, { config: { brainRoot: '.', fanOut: { threshold: 2, block: false } } })
  await prompt($)
  expect(await run($, 6)).toEqual(['', 'nudge', '', 'nudge', '', ''])
})

test('no threshold set: the default is 8', async ($, on) => {
  engine(on, { config: { brainRoot: '.' } })
  await prompt($)
  expect((await run($, 8)).indexOf('nudge')).toBe(7)
})

test('threshold 0 turns solo-watch off', async ($, on) => {
  engine(on, { config: { brainRoot: '.', fanOut: { threshold: 0 } } })
  await prompt($)
  expect((await run($, 30)).every(x => x === '')).toBe(true)
})

test('no brain.config.json: no count, every call passes', async ($, on) => {
  engine(on, { config: null })
  await prompt($)
  expect((await run($, 30)).every(x => x === '')).toBe(true)
})

test('settings: bad values take the defaults', () => {
  expect(settings({})).toEqual({ threshold: 8, block: false, agentTypes: [] })
  expect(settings({ fanOut: { threshold: -2, block: 'no' }, agentTypes: ['fix', 3, ' '] })).toEqual({ threshold: 8, block: false, agentTypes: ['fix'] })
  expect(settings({ fanOut: { threshold: 4.7 } }).threshold).toBe(4)
})

test('scope: a session outside the brain is never nudged', async ($, on) => {
  engine(on, { config: GATE, cwd: '/work/other-project', env: { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` } })
  await prompt($)
  expect(await run($, 8)).toEqual(['', '', '', '', '', '', '', ''])
})

test('scope: "global" counts in a session outside the brain', async ($, on) => {
  engine(on, { config: { ...GATE, scope: 'global' }, cwd: '/work/other-project', env: { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` } })
  await prompt($)
  expect(await run($, 3)).toEqual(['', '', 'nudge'])
})

// --- off by its check row ----------------------------------------------------------

for (const [name, off] of [['off true', { off: true }], ['mode off', { mode: 'off' }]] as const) {
  test(`checks.solo-watch ${name} (PERSONAL.md § Check settings, solo-watch Off yes): no nudge, no deny, no fire`, async ($, on) => {
    const w = engine(on, { config: { ...GATE, checks: { 'solo-watch': off } } })
    await prompt($)
    expect(await run($, 12)).toEqual(Array(12).fill(''))
    expect(w.toasts).toEqual([])
    expect(w.fires().filter(f => f.check === 'solo-watch')).toEqual([])
  })
}
