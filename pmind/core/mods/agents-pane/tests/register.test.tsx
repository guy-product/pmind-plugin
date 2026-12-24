import { expect, mock, test } from 'claude-code/testing'
import type { Engine } from 'claude-code/testing'
import type { On } from 'claude-code'

const PANE = {
  plugin: 'agents-pane',
  component: 'Pane',
  requestId: 'agents',
  props: {
    title: 'Agents',
    isFocused: false,
    bodyColumns: 60,
    placement: 'dock',
    scroll: { offset: 0, bodyRows: 20 },
    view: {},
  },
} as const

const SURFACES = ['terminal', 'desktop'] as const

// The brain's own agent types take their colors from config agentColors, read at session start.
// These are the FALLBACK values, on a made-up brain.
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')
const CFG = '/Users/user/brain/brain.config.json'
const COLORS = {
  audit: 'purple',
  'code-read': 'cyan',
  fix: 'green',
  'prod-pull': 'blue',
  research: 'yellow',
  'product-tracking-skills:tracking-watchdog': 'brown',
}

/** A config with agentColors; `reads` serves any other file. */
function colorConfig(
  on: On,
  reads: (path: string) => string | undefined = () => undefined,
  colors: Record<string, unknown> = COLORS,
) {
  mock.env(on, { HOME: '/Users/user', PM_BRAIN_CONFIG: CFG })
  on('session.cwd', () => ({ value: '/' }))
  on('fs.exists', (_, e) => ({ value: norm(String(e.path)) === CFG }))
  on('fs.read', (_, e) => {
    const p = norm(String(e.path))
    if (p === CFG) return { value: JSON.stringify({ brainRoot: '.', agentColors: colors }) } as never
    const t = reads(p)
    if (t === undefined) throw new Error('ENOENT')

    return { value: t } as never
  })
}

const startSession = ($: Engine) =>
  $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

/** The engine beneath the plugin: spawns answer an id, opens are placed. */
function engine(
  on: On,
  opened: string[],
  viewed: string[] = [],
  list = true,
  refused: string[] = [],
) {
  on('command.register', (_, e) => {
    if (refused.includes(e.name)) throw new Error('name taken')

    return { value: { command: e.name } }
  })
  on('ui.open', (_, e) => {
    opened.push(e.id)

    return { value: { isPlaced: true } }
  })
  on('ui.view', (_, e) => {
    viewed.push(String(e.agentId))

    return { value: {} }
  })
  if (list) on('agent.list', () => ({ value: [] }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('agent.spawn', (_, e) => ({
    model: 'claude-opus-5-5',
    agentId: `id-${e.description}`,
  }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
}

function spawn($: Engine, description: string, subagentType: string) {
  return $.agent.spawn({
    tool_use_id: `tu-${description}`,
    prompt: 'do it',
    description,
    subagentType,
    provider: { plugin: 'engine', tier: 'core' },
    parentModel: 'claude-opus-5-5',
    background: true,
    fork: false,
  })
}

function finish(
  $: Engine,
  description: string,
  reason: 'answer' | 'error' | 'aborted',
) {
  return $.turn.complete({
    agentId: `id-${description}`,
    answer: 'report',
    durationMs: 1000,
    isAborted: reason === 'aborted',
    turnId: `turn-${description}`,
    reason,
  })
}

test('a launch shows a running row and opens the pane once', async ($, on) => {
  const opened: string[] = []
  engine(on, opened)
  const clock = mock.clock(on, { now: 1_000_000 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })

  await spawn($, 'Sort reminder templates', 'research')
  await spawn($, 'Fix the class', 'fix')
  expect(opened).toEqual(['agents'])

  await clock.advance(90_000)
  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...PANE, surface })
    const row = await ui.find({ key: 'id-Sort reminder templates' })
    expect(row?.text).toMatch(/^run\s+research\s+Sort reminder templates\s+1m$/)
    expect((await ui.find({ type: 'Text', text: /running/ }))?.text).toBe(
      '2 running · 0 done',
    )
    await ui.unmount()
  }
})

test('a completion turns the row done, a failure turns it failed', async ($, on) => {
  engine(on, [])
  const clock = mock.clock(on, { now: 0 })

  await spawn($, 'Audit drift', 'audit')
  await spawn($, 'Pull counts', 'prod-pull')
  await clock.advance(30_000)
  await finish($, 'Audit drift', 'answer')
  await clock.advance(30_000)
  await finish($, 'Pull counts', 'error')

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...PANE, surface })
    const done = await ui.find({ key: 'id-Audit drift' })
    expect(done?.text).toMatch(/^done\s+audit\s+Audit drift\s+30s$/)
    const failed = await ui.find({ key: 'id-Pull counts' })
    expect(failed?.text).toMatch(/^fail\s+prod-pull\s+Pull counts\s+1m$/)

    const colors = (await ui.findAll({ type: 'Text' }))
      .filter(t => /^(run|done|fail)\s*$/.test(t.text))
      .map(t => [t.text.trim(), t.props.color])
    expect(colors).toEqual([
      ['fail', 'error'],
      ['done', 'success'],
    ])
    await ui.unmount()
  }
})

test('an interrupted agent shows as failed', async ($, on) => {
  engine(on, [])
  mock.clock(on, { now: 0 })
  await spawn($, 'Long sweep', 'research')
  await finish($, 'Long sweep', 'aborted')

  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await ui.find({ key: 'id-Long sweep' }))?.text).toMatch(/^fail/)
  await ui.unmount()
})

test('running rows come first, then the most recent finished', async ($, on) => {
  engine(on, [])
  const clock = mock.clock(on, { now: 0 })

  for (const name of ['a', 'b', 'c', 'd']) {
    await spawn($, name, 'research')
    await clock.advance(1000)
  }
  await finish($, 'a', 'answer')
  await clock.advance(1000)
  await finish($, 'c', 'error')
  await clock.advance(1000)
  await spawn($, 'e', 'fix')

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...PANE, surface })
    const keys = (await ui.findAll({ type: 'Button' })).map(b => b.key)
    expect(keys).toEqual(['id-e', 'id-d', 'id-b', 'id-c', 'id-a'])
    await ui.unmount()
  }
})

test('only the last 15 finished agents are kept, running ones always', async ($, on) => {
  engine(on, [])
  const clock = mock.clock(on, { now: 0 })

  await spawn($, 'still-running', 'research')
  for (let i = 0; i < 20; i++) {
    await clock.advance(1000)
    await spawn($, `f${i}`, 'fix')
    await finish($, `f${i}`, 'answer')
  }

  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const keys = (await ui.findAll({ type: 'Button' })).map(b => b.key)
  expect(keys).toHaveLength(15)
  expect(keys[0]).toBe('id-still-running')
  expect(keys[1]).toBe('id-f19')
  expect(keys).not.toContain('id-f5')
  await ui.unmount()
})

test('pressing a row opens that agent transcript', async ($, on) => {
  const viewed: string[] = []
  engine(on, [], viewed)
  mock.clock(on, { now: 0 })
  await spawn($, 'Read code', 'code-read')

  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  await ui.press({ key: 'id-Read code' })
  expect(viewed).toEqual(['id-Read code'])
  await ui.unmount()
})

test('/agents and /agents-pane open the pane', async ($, on) => {
  const opened: string[] = []
  engine(on, opened)
  for (const command of ['agents', 'agents-pane']) {
    const ran = await $.command.run({ command, args: '' } as never)
    expect(ran).toMatchObject({ text: 'Agents pane opened.' })
  }
  expect(opened).toEqual(['agents', 'agents'])
})

test('an empty pane says so', async ($, on) => {
  engine(on, [])
  mock.clock(on, { now: 0 })
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text.trim())
  expect(texts).not.toContain('Nothing waiting on you')
  expect(texts).toContain('No agents launched yet.')
  await ui.unmount()
})

test('an agent the engine lists as killed turns failed on the next tick', async ($, on) => {
  let status = 'running'
  on('agent.list', () => ({
    value: [
      { id: 'id-Stuck', description: 'Stuck', type: 'research', status },
    ] as never,
  }))
  engine(on, [], [], false)
  const clock = mock.clock(on, { now: 0 })
  await spawn($, 'Stuck', 'research')

  await clock.advance(5000)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await ui.find({ key: 'id-Stuck' }))?.text).toMatch(/^run/)
  status = 'killed'
  await clock.advance(5000)
  expect((await ui.find({ key: 'id-Stuck' }))?.text).toMatch(/^fail\s+research\s+Stuck\s+10s$/)
  await ui.unmount()
})

/** The pane's Texts reading exactly `words`, as [text, color, dimColor]. */
async function paints(
  ui: { findAll: (q: { type: 'Text' }) => Promise<readonly { text: string; props: Record<string, unknown> }[]> },
  ...words: string[]
) {
  const texts = await ui.findAll({ type: 'Text' })

  return words.map(word => {
    const t = texts.find(one => one.text.trim() === word)

    return [word, t?.props.color, t?.props.dimColor === true]
  })
}

test('rows take their type color: research yellow, audit purple, unknown dim', async ($, on) => {
  colorConfig(on)
  engine(on, [])
  mock.clock(on, { now: 0 })
  await startSession($)
  await spawn($, 'Sweep Slack', 'research')
  await spawn($, 'Find drift', 'audit')
  await spawn($, 'Look around', 'mystery')

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...PANE, surface })
    expect(await paints(ui, 'research', 'Sweep Slack')).toEqual([
      ['research', '#ca8a04', false],
      ['Sweep Slack', '#ca8a04', false],
    ])
    expect(await paints(ui, 'audit', 'Find drift')).toEqual([
      ['audit', '#9333ea', false],
      ['Find drift', '#9333ea', false],
    ])
    expect(await paints(ui, 'mystery', 'Look around')).toEqual([
      ['mystery', undefined, true],
      ['Look around', undefined, true],
    ])
    // Status keeps its own color.
    expect(await paints(ui, 'run')).toEqual([['run', 'warning', false]])
    await ui.unmount()
  }
})

test('agent file frontmatter colors win over the config and built-in maps', async ($, on) => {
  const DIR = '/Users/user/.claude/agents'
  const files: Record<string, string> = {
    'research.md': '---\nname: research\ndescription: x\ncolor: pink\n---\nbody',
    'audit.md': '---\nname: audit\ncolor: purple\n---\n',
    'scout.md': '---\nname: scout\ncolor: orange\n---\n',
    'odd.md': '---\nname: odd\ncolor: chartreuse\n---\n',
  }
  colorConfig(on, p => (p.startsWith(`${DIR}/`) ? files[p.slice(DIR.length + 1)] : undefined))
  on('fs.list', (_, e) => {
    if (norm(String(e.path)) !== DIR) throw new Error('ENOENT')

    return {
      value: Object.keys(files).map(name => ({
        name, kind: 'file', size: 1, mtimeMs: 0, isLink: false,
      })),
    } as never
  })
  engine(on, [])
  mock.clock(on, { now: 0 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await spawn($, 'R', 'research')
  await spawn($, 'A', 'audit')
  await spawn($, 'S', 'scout')
  await spawn($, 'O', 'odd')
  await spawn($, 'F', 'fix')

  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await paints(ui, 'research'))[0]).toEqual(['research', '#db2777', false])
  expect((await paints(ui, 'audit'))[0]).toEqual(['audit', '#9333ea', false])
  expect((await paints(ui, 'scout'))[0]).toEqual(['scout', '#ea580c', false])
  expect((await paints(ui, 'odd'))[0]).toEqual(['odd', undefined, true])
  expect((await paints(ui, 'fix'))[0]).toEqual(['fix', '#16a34a', false])
  await ui.unmount()
})

const BAND = {
  plugin: 'agents-pane',
  component: 'AbovePrompt',
  requestId: 'above-prompt',
  props: {
    hasSurvey: false,
    isCollapsed: false,
    isWorking: true,
    maxRows: 12,
    bodyColumns: 80,
    scroll: { offset: 0, bodyRows: 12 },
    view: {},
  },
} as const

/** An engine band beneath, so the test sees whether ours composes or yields. */
function engineBand(on: On) {
  on('ui.render', { component: 'AbovePrompt' }, ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text key="engine-band">engine band</Text>
  })
}

test('band rows carry the type color: fix green, research yellow, audit purple, unknown dim', async ($, on) => {
  colorConfig(on)
  engine(on, [])
  engineBand(on)
  const clock = mock.clock(on, { now: 0 })
  await startSession($)
  await spawn($, 'Fix the class', 'fix')
  await clock.advance(1000)
  await spawn($, 'Sweep Slack', 'research')
  await clock.advance(1000)
  await spawn($, 'Find drift', 'audit')
  await clock.advance(1000)
  await spawn($, 'Look around', 'mystery')
  await clock.advance(62_000)

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...BAND, surface })
    const texts = await ui.findAll({ type: 'Text' })
    // The band beneath draws first, then the agent rows. findAll lists a
    // composed engine subtree after the plugin's own nodes, so read the order
    // from the drawn tree instead.
    expect(texts.some(t => t.text === 'engine band')).toBe(true)
    const tree = JSON.stringify(await ui.drawn())
    expect(tree.indexOf('"type":"engine"')).toBeGreaterThan(-1)
    expect(tree.indexOf('"type":"engine"')).toBeLessThan(tree.indexOf('band-id-'))
    const paint = (word: string) => {
      const t = texts.find(one => one.text.trim() === word)

      return [word, t?.props.color, t?.props.dimColor === true]
    }
    expect(paint('fix')).toEqual(['fix', '#16a34a', false])
    expect(paint('research')).toEqual(['research', '#ca8a04', false])
    expect(paint('audit')).toEqual(['audit', '#9333ea', false])
    expect(paint('mystery')).toEqual(['mystery', undefined, true])
    const dots = texts.filter(t => t.text === '●').map(t => t.props.color)
    expect(dots).toEqual([undefined, '#9333ea', '#ca8a04', '#16a34a'])
    const row = await ui.find({ key: 'band-id-Fix the class' })
    expect(row?.text).toMatch(/^● fix\s+Fix the class\s+run\s+1m$/)
    await ui.unmount()
  }
})

test('the band shows running agents only and draws nothing with none running', async ($, on) => {
  engine(on, [])
  engineBand(on)
  mock.clock(on, { now: 0 })

  let ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.findAll({ type: 'Text' })).map(t => t.text)).toEqual([
    'engine band',
  ])
  await ui.unmount()

  await spawn($, 'Done one', 'fix')
  await spawn($, 'Live one', 'research')
  await finish($, 'Done one', 'answer')
  ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect(await ui.find({ key: 'band-id-Done one' })).toBeUndefined()
  expect(await ui.find({ key: 'band-id-Live one' })).toBeDefined()
  await ui.unmount()

  await finish($, 'Live one', 'answer')
  ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  expect((await ui.findAll({ type: 'Text' })).map(t => t.text)).toEqual([
    'engine band',
  ])
  await ui.unmount()
})

test('the band yields to a survey and to an agent transcript view', async ($, on) => {
  engine(on, [])
  engineBand(on)
  mock.clock(on, { now: 0 })
  await spawn($, 'Busy', 'fix')

  for (const props of [
    { ...BAND.props, hasSurvey: true },
    { ...BAND.props, view: { agentId: 'id-Busy' } },
  ]) {
    const ui = await $.ui.mount({ ...BAND, props, surface: 'terminal' })
    expect((await ui.findAll({ type: 'Text' })).map(t => t.text)).toEqual([
      'engine band',
    ])
    await ui.unmount()
  }
})

test('the band caps at 6 rows and folds the rest into +N more', async ($, on) => {
  engine(on, [])
  engineBand(on)
  const clock = mock.clock(on, { now: 0 })
  for (let i = 0; i < 9; i++) {
    await spawn($, `a${i}`, 'research')
    await clock.advance(1000)
  }

  const ui = await $.ui.mount({ ...BAND, surface: 'terminal' })
  const dots = (await ui.findAll({ type: 'Text' })).filter(t => t.text === '●')
  expect(dots).toHaveLength(6)
  // Newest first.
  expect(await ui.find({ key: 'band-id-a8' })).toBeDefined()
  expect(await ui.find({ key: 'band-id-a2' })).toBeUndefined()
  expect((await ui.find({ type: 'Text', text: /more$/ }))?.text).toBe('+3 more')
  await ui.unmount()
})

test('built-in types get their own colors: Explore orange, Plan pink', async ($, on) => {
  engine(on, [])
  mock.clock(on, { now: 0 })
  await spawn($, 'Look around', 'Explore')
  await spawn($, 'Lay out steps', 'Plan')

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ ...PANE, surface })
    expect(await paints(ui, 'Explore', 'Plan')).toEqual([
      ['Explore', '#ea580c', false],
      ['Plan', '#db2777', false],
    ])
    await ui.unmount()
  }
})

const AGENT_ROW = (subagent_type?: string) =>
  ({
    plugin: 'agents-pane',
    component: 'ToolUse',
    requestId: 'tu-1',
    props: {
      tool_use_id: 'tu-1',
      tool: 'Agent',
      input: subagent_type === undefined ? { prompt: 'x' } : { prompt: 'x', subagent_type },
      isRunning: true,
      isErrored: false,
      isInterrupted: false,
    },
  }) as const

test('every colored Agent row carries a bar of its type color; unknown types and other tools do not', async ($, on) => {
  colorConfig(on)
  engine(on, [])
  mock.clock(on, { now: 0 })
  on('ui.render', { component: 'ToolUse' }, ($, e) => {
    const { Text } = $.ui.resolve(e)

    return <Text>Agent row</Text>
  })
  await startSession($)
  for (const surface of SURFACES) {
    const bar = async (type?: string, tool = 'Agent') => {
      const target = AGENT_ROW(type)
      const ui = await $.ui.mount({ ...target, props: { ...target.props, tool }, surface })
      const t = (await ui.findAll({ type: 'Text' })).find(one => one.text === '▌')
      await ui.unmount()

      return t?.props.color
    }
    expect(await bar('Explore')).toBe('#ea580c')
    expect(await bar('Plan')).toBe('#db2777')
    expect(await bar(undefined)).toBe('#65a30d')
    expect(await bar('research')).toBe('#ca8a04')
    expect(await bar('audit')).toBe('#9333ea')
    expect(await bar('mystery')).toBeUndefined()
    expect(await bar('Explore', 'Bash')).toBeUndefined()
  }
})

test('a refused /agents-pane name still loads the agent file colors', async ($, on) => {
  const DIR = '/Users/user/.claude/agents'
  mock.env(on, { HOME: '/Users/user' })
  on('fs.list', (_, e) => {
    if (norm(String(e.path)) !== DIR) throw new Error('ENOENT')
    return { value: [{ name: 'scout.md', kind: 'file', size: 1, mtimeMs: 0, isLink: false }] } as never
  })
  on('fs.read', () => ({ value: '---\nname: scout\ncolor: orange\n---\n' }) as never)
  engine(on, [], [], true, ['agents-pane'])
  mock.clock(on, { now: 0 })
  await $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
  await spawn($, 'S', 'scout')
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await paints(ui, 'scout'))[0]).toEqual(['scout', '#ea580c', false])
  await ui.unmount()
})

test('no config: built-in types keep their colors, the brain types draw dim', async ($, on) => {
  engine(on, [])
  mock.clock(on, { now: 0 })
  await startSession($)
  await spawn($, 'Look around', 'Explore')
  await spawn($, 'Sweep Slack', 'research')
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await paints(ui, 'Explore', 'research')).toEqual([
    ['Explore', '#ea580c', false],
    ['research', undefined, true],
  ])
  await ui.unmount()
})

test('config agentColors: a color name the palette lacks is skipped', async ($, on) => {
  colorConfig(on, () => undefined, { research: 'chartreuse', fix: 'GREEN', odd: 7 })
  engine(on, [])
  mock.clock(on, { now: 0 })
  await startSession($)
  await spawn($, 'R', 'research')
  await spawn($, 'F', 'fix')
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await paints(ui, 'research', 'fix')).toEqual([
    ['research', undefined, true],
    ['fix', '#16a34a', false],
  ])
  await ui.unmount()
})

test('on Windows the agent file colors come from USERPROFILE, where Claude Code keeps them, not HOME', async ($, on) => {
  mock.env(on, { HOME: '/other/home', USERPROFILE: '/Users/user' })
  on('session.info', () => ({ value: { platform: 'windows', isHosted: false } }) as never)
  on('fs.list', (_, e) => {
    if (norm(String(e.path)) !== '/Users/user/.claude/agents') throw new Error('ENOENT')
    return { value: [{ name: 'scout.md', kind: 'file', size: 1, mtimeMs: 0, isLink: false }] } as never
  })
  on('fs.read', () => ({ value: '---\nname: scout\ncolor: orange\n---\n' }) as never)
  engine(on, [])
  mock.clock(on, { now: 0 })
  await startSession($)
  await spawn($, 'S', 'scout')
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect((await paints(ui, 'scout'))[0]).toEqual(['scout', '#ea580c', false])
  await ui.unmount()
})
