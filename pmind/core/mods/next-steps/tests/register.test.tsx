import { expect, mock, test } from 'claude-code/testing'
import type { CommandInfo, On } from 'claude-code'

const USAGE = { input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }

const BAND = {
  plugin: 'next-steps',
  component: 'AbovePrompt',
  requestId: 'above-prompt',
  surface: 'terminal',
  props: {
    hasSurvey: false,
    isCollapsed: false,
    isWorking: false,
    maxRows: 10,
    bodyColumns: 100,
    scroll: { offset: 0, bodyRows: 10 },
    view: {},
  },
} as const

const COMMANDS: CommandInfo[] = [
  { name: 'save', description: 'Save the session to the brain', source: 'plugin' },
  { name: 'saved', description: 'Show unsaved files', source: 'plugin' },
  { name: 'deslop', description: 'Cut a file hard', source: 'plugin' },
]

const REPLY = JSON.stringify([
  { label: 'save it', prompt: '/save' },
  { label: 'check saved', prompt: '/saved' },
  { label: 'deslop x', prompt: '/deslop x' },
])

// The engine beneath the plugin: three commands, a fork that answers REPLY,
// and the prompt box's ghost text recorded.
function engine(on: On) {
  const w = { forkPrompts: [] as string[], suggested: [] as string[], filled: [] as string[] }
  const clock = mock.clock(on)
  on('command.list', () => ({ value: COMMANDS }))
  on('model.fork', (_, e) => {
    w.forkPrompts.push(e.prompt)
    return { value: { isAnswered: true, text: REPLY, usage: USAGE } }
  })
  on('prompt.fill', (_, e) => {
    w.filled.push(e.text)
    return { isFilled: true }
  })
  on('prompt.suggest', (_, e) => {
    w.suggested.push(e.text)
    return { isShown: true }
  })
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('ui.render', { component: 'AbovePrompt' }, ($, e) => {
    const { Text } = $.ui.resolve(e)
    return <Text>engine band</Text>
  })
  return { w, clock }
}

test('/save and /saved are dropped and kept out of the list; /deslop x is kept', async ($, on) => {
  const { w, clock } = engine(on)
  await $.turn.complete({
    answer: 'x'.repeat(200),
    reason: 'answer',
    turnId: 't1',
    durationMs: 1,
    isAborted: false,
  })
  await clock.settle()

  expect(w.forkPrompts.length).toBe(1)
  expect(w.forkPrompts[0]).toContain('/deslop: Cut a file hard')
  expect(w.forkPrompts[0]).not.toContain('/save')

  expect(w.suggested).toEqual(['/deslop x'])

  const ui = await $.ui.mount(BAND)
  const labels = (await ui.findAll({ type: 'Button' })).map(b => b.text)
  expect(labels.some(l => /deslop x/.test(l))).toBe(true)
  expect(labels.some(l => /save/.test(l))).toBe(false)
  await ui.unmount()
})

test('an empty excludeCommands lets /save through', { options: { excludeCommands: [] } }, async ($, on) => {
  const { w, clock } = engine(on)
  await $.turn.complete({
    answer: 'x'.repeat(200),
    reason: 'answer',
    turnId: 't1',
    durationMs: 1,
    isAborted: false,
  })
  await clock.settle()
  expect(w.forkPrompts[0]).toContain('/save: Save the session')
  expect(w.suggested).toEqual(['/save'])
})

test('all of the above drafts every suggestion as one numbered prompt', { options: { excludeCommands: [] } }, async ($, on) => {
  const { w, clock } = engine(on)
  await $.turn.complete({
    answer: 'x'.repeat(200),
    reason: 'answer',
    turnId: 't1',
    durationMs: 1,
    isAborted: false,
  })
  await clock.settle()
  const ui = await $.ui.mount(BAND)
  const labels = (await ui.findAll({ type: 'Button' })).map(b => b.text)
  expect(labels.some(l => /all of the above/.test(l))).toBe(true)
  await ui.press({ key: 'all' })
  expect(w.filled).toEqual(['1. /save\n2. /saved\n3. /deslop x'])
  await ui.unmount()
})

test('one suggestion: no all of the above', async ($, on) => {
  const { clock } = engine(on)
  await $.turn.complete({
    answer: 'x'.repeat(200),
    reason: 'answer',
    turnId: 't1',
    durationMs: 1,
    isAborted: false,
  })
  await clock.settle()
  const ui = await $.ui.mount(BAND)
  const labels = (await ui.findAll({ type: 'Button' })).map(b => b.text)
  expect(labels.some(l => /all of the above/.test(l))).toBe(false)
  await ui.unmount()
})

test('a subagent turn ending forks nothing', async ($, on) => {
  const { w, clock } = engine(on)
  await $.turn.complete({
    answer: 'x'.repeat(200),
    reason: 'answer',
    turnId: 't1',
    durationMs: 1,
    isAborted: false,
    agentId: 'a1',
  })
  await clock.settle()
  expect(w.forkPrompts).toEqual([])
  expect(w.suggested).toEqual([])
})
