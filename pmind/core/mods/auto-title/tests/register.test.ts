import type { ModelCompleteResult, On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

import { DEFAULT_MODEL, isHarnessName, isHarnessTitle, isSkipped, readOptions } from '../hooks/register'
import { titleFeedback, withCorrection } from '../hooks/title-feedback'
import { titleRules } from '../hooks/title-rules'
import { resetConfigCache } from '../hooks/shared/brain-config'

// A made-up home and brain; the rules file is the one config titles.rulesFile names.
const HOME = '/Users/me'
const BRAIN = `${HOME}/brain`
const RULES_FILE = 'person/rules/replies/titles.md'
const RULES_PATH = `${BRAIN}/${RULES_FILE}`
const CONFIG_PATH = `${BRAIN}/brain.config.json`
const RULES = '# Session title rules\n- Two or three words.'
const USAGE = { input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
// The Windows test engine hands fs handlers native paths (D:\Users\me\...).
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

type World = {
  asks: { model: string; prompt: string }[]
  reads: string[]
  clock: ReturnType<typeof mock.clock>
  files: Record<string, string>
}

// The engine beneath the plugin: a home whose brain holds the config and the rules, a
// classic UserPromptSubmit with no settings hook beneath, and Haiku answering
// `reply` (or failing), or `reply(n)` for the nth ask. `reads` lists the reads that are
// neither the config, its pointer nor the fire log.
const world = (
  on: On,
  reply: ModelCompleteResult | ((n: number) => ModelCompleteResult),
  opts: { rules?: string; config?: Record<string, unknown> | null } = {},
): World => {
  resetConfigCache()
  const files: Record<string, string> = { [RULES_PATH]: opts.rules ?? RULES }
  const config = opts.config === undefined ? { brainRoot: '.', titles: { rulesFile: RULES_FILE, examplesKept: 20 } } : opts.config
  if (config !== null) files[CONFIG_PATH] = JSON.stringify(config)
  const w: World = { asks: [], reads: [], clock: mock.clock(on), files }
  mock.env(on, { HOME })
  on('session.cwd', () => ({ value: BRAIN }))
  on('fs.exists', (_, e) => ({ value: norm(e.path) in files }))
  on('fs.write', (_, e) => {
    files[norm(e.path)] = e.text
    return { value: undefined }
  })
  on('fs.read', (_, e) => {
    const p = norm(e.path)
    if (p !== CONFIG_PATH && !p.endsWith('/.claude/pm-brain.json') && !p.includes('/.pm-brain/mod-fires/')) w.reads.push(p)
    if (!(p in files)) throw new Error('ENOENT')
    return { value: files[p]! }
  })
  on('model.complete', (_, e) => {
    w.asks.push({ model: e.model, prompt: e.prompt })
    return { value: typeof reply === 'function' ? reply(w.asks.length - 1) : reply }
  })
  on('classic.UserPromptSubmit', () => ({}))
  return w
}

const answered = (text: string): ModelCompleteResult => ({ isAnswered: true, text, usage: USAGE })

test('first prompt titles at once with the first words, then the next prompt gets Haiku\'s title', async ($, on) => {
  const w = world(on, answered('"1:1 Robin"\nextra line'))

  const first = await $.classic.UserPromptSubmit({ prompt: 'prep my 1:1 with Robin tomorrow', source: 'user' })
  expect(first.sessionTitle).toBe('prep my 1:1')
  expect(w.asks).toEqual([]) // the turn did not wait for the model

  await w.clock.settle()
  expect(w.asks.length).toBe(1)
  expect(w.asks[0]?.model).toBe('claude-haiku-5-5')
  expect(w.asks[0]?.prompt).toContain(RULES)
  expect(w.asks[0]?.prompt).toContain('prep my 1:1 with Robin tomorrow')
  expect(w.reads).toEqual([RULES_PATH])

  const second = await $.classic.UserPromptSubmit({ prompt: 'and the deck', source: 'user', session_title: 'prep my 1:1' })
  expect(second.sessionTitle).toBe('1:1 Robin')

  // Done: a third prompt changes nothing.
  const third = await $.classic.UserPromptSubmit({ prompt: 'more', source: 'user', session_title: '1:1 Robin' })
  expect(third.sessionTitle).toBeUndefined()
})

test('a slash command and a bare "load" are skipped', async ($, on) => {
  const w = world(on, answered('Nope'))
  expect((await $.classic.UserPromptSubmit({ prompt: '/load', source: 'user' })).sessionTitle).toBeUndefined()
  expect((await $.classic.UserPromptSubmit({ prompt: 'Load.', source: 'user' })).sessionTitle).toBeUndefined()
  await w.clock.settle()
  expect(w.asks).toEqual([])
})

test('a session that already has a title is left alone', async ($, on) => {
  const w = world(on, answered('Nope'))
  const res = await $.classic.UserPromptSubmit({ prompt: 'pull no-show numbers', source: 'user', session_title: 'My Name' })
  expect(res.sessionTitle).toBeUndefined()
  await w.clock.settle()
  expect(w.asks).toEqual([])
})

test('a rename before the next prompt wins over Haiku\'s title', async ($, on) => {
  const w = world(on, answered('No-show Pull'))
  await $.classic.UserPromptSubmit({ prompt: 'pull last week no-show numbers', source: 'user' })
  await w.clock.settle()
  const res = await $.classic.UserPromptSubmit({ prompt: 'go', source: 'user', session_title: 'Renamed By Hand' })
  expect(res.sessionTitle).toBeUndefined()
})

test('a model failure keeps the first-three-words fallback', async ($, on) => {
  const w = world(on, { isAnswered: false, reason: 'api-error', status: 529, error: 'overloaded', usage: USAGE })
  const first = await $.classic.UserPromptSubmit({ prompt: 'lets work on the sprint 12 deck', source: 'user' })
  expect(first.sessionTitle).toBe('lets work on')
  await w.clock.settle()
  expect(w.asks.length).toBe(1)
  const second = await $.classic.UserPromptSubmit({ prompt: 'next', source: 'user', session_title: 'lets work on' })
  expect(second.sessionTitle).toBeUndefined()
})

test('machine-made turns and subagent prompts are skipped', async ($, on) => {
  const w = world(on, answered('Nope'))
  expect((await $.classic.UserPromptSubmit({ prompt: 'task finished', source: 'system' })).sessionTitle).toBeUndefined()
  expect((await $.classic.UserPromptSubmit({ prompt: 'do a thing', source: 'user', agent_id: 'a1' })).sessionTitle).toBeUndefined()
  await w.clock.settle()
  expect(w.asks).toEqual([])
})

test('a block beneath is passed through untouched', async ($, on) => {
  mock.clock(on)
  on('classic.UserPromptSubmit', () => ({ block: 'no' }))
  const res = await $.classic.UserPromptSubmit({ prompt: 'hello there friend', source: 'user' })
  expect(res).toEqual({ block: 'no' })
})


// Haiku answering each reply in turn, the last one repeating.
const replies = (on: On, texts: string[]): World =>
  world(on, n => answered(texts[Math.min(n, texts.length - 1)] ?? ''))

test('every 5 real prompts Haiku is asked again and the next prompt takes its new title', async ($, on) => {
  const w = replies(on, ['1:1 Robin', 'Sprint 12 Deck'])
  await $.classic.UserPromptSubmit({ prompt: 'prep my 1:1 with Robin tomorrow', source: 'user' })
  await w.clock.settle()
  expect((await $.classic.UserPromptSubmit({ prompt: 'two', source: 'user', session_title: 'prep my 1:1' })).sessionTitle).toBe('1:1 Robin')

  // Machine turns and slash commands do not count toward the 5.
  await $.classic.UserPromptSubmit({ prompt: 'task finished', source: 'system', session_title: '1:1 Robin' })
  await $.classic.UserPromptSubmit({ prompt: '/save', source: 'user', session_title: '1:1 Robin' })
  for (const p of ['three', 'four']) {
    expect((await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: '1:1 Robin' })).sessionTitle).toBeUndefined()
  }
  await w.clock.settle()
  expect(w.asks.length).toBe(1)

  const fifth = await $.classic.UserPromptSubmit({ prompt: 'now the sprint 12 deck for Lee', source: 'user', session_title: '1:1 Robin' })
  expect(fifth.sessionTitle).toBeUndefined() // the turn did not wait for the model
  await w.clock.settle()
  expect(w.asks.length).toBe(2)
  expect(w.asks[1]?.prompt).toContain('"1:1 Robin"')
  expect(w.asks[1]?.prompt).toContain(RULES)
  expect(w.asks[1]?.prompt).toContain('5. now the sprint 12 deck for Lee')
  expect(w.asks[1]?.prompt).toContain('1. prep my 1:1 with Robin tomorrow')
  expect(w.asks[1]?.prompt).not.toContain('task finished')

  const sixth = await $.classic.UserPromptSubmit({ prompt: 'six', source: 'user', session_title: '1:1 Robin' })
  expect(sixth.sessionTitle).toBe('Sprint 12 Deck')
  const seventh = await $.classic.UserPromptSubmit({ prompt: 'seven', source: 'user', session_title: 'Sprint 12 Deck' })
  expect(seventh.sessionTitle).toBeUndefined()

  // The next round, prompts 6 to 10, asks again on those five.
  for (const p of ['eight', 'nine', 'ten']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Sprint 12 Deck' })
  await w.clock.settle()
  expect(w.asks.length).toBe(3)
  expect(w.asks[2]?.prompt).toContain('1. six')
  expect(w.asks[2]?.prompt).toContain('5. ten')
})

test('a retitle that returns the same title changes nothing', async ($, on) => {
  const w = replies(on, ['No-show Pull'])
  await $.classic.UserPromptSubmit({ prompt: 'pull last week no-show numbers', source: 'user' })
  await w.clock.settle()
  expect((await $.classic.UserPromptSubmit({ prompt: 'two', source: 'user', session_title: 'pull last week' })).sessionTitle).toBe('No-show Pull')
  for (const p of ['three', 'four', 'five']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'No-show Pull' })
  await w.clock.settle()
  expect(w.asks.length).toBe(2)
  const sixth = await $.classic.UserPromptSubmit({ prompt: 'six', source: 'user', session_title: 'No-show Pull' })
  expect(sixth.sessionTitle).toBeUndefined()
})

test('a manual rename is kept until the next 5-prompt mark, then replaced from context', async ($, on) => {
  const w = replies(on, ['No-show Pull', 'No-show Deck'])
  await $.classic.UserPromptSubmit({ prompt: 'pull last week no-show numbers', source: 'user' })
  await w.clock.settle()
  await $.classic.UserPromptSubmit({ prompt: 'two', source: 'user', session_title: 'pull last week' })
  // The owner renames the session; the hand title stays until the mark.
  for (const p of ['three', 'four']) {
    expect((await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Subagent Handback' })).sessionTitle).toBeUndefined()
  }
  await w.clock.settle()
  expect(w.asks.length).toBe(1)
  expect((await $.classic.UserPromptSubmit({ prompt: 'put the no-show numbers in the deck', source: 'user', session_title: 'Subagent Handback' })).sessionTitle).toBeUndefined()
  await w.clock.settle()
  expect(w.asks.length).toBe(2)
  // A fresh ask from the prompts, not anchored on the hand title.
  expect(w.asks[1]?.prompt).not.toContain('Subagent Handback')
  expect(w.asks[1]?.prompt).toContain('5. put the no-show numbers in the deck')
  expect(w.asks[1]?.prompt).toContain(RULES)
  expect((await $.classic.UserPromptSubmit({ prompt: 'six', source: 'user', session_title: 'Subagent Handback' })).sessionTitle).toBe('No-show Deck')
})

test('a rename while a retitle is running wins over its answer, and stays for good', async ($, on) => {
  const w = replies(on, ['No-show Pull', 'Other Title', 'No-show Deck'])
  await $.classic.UserPromptSubmit({ prompt: 'pull last week no-show numbers', source: 'user' })
  await w.clock.settle()
  await $.classic.UserPromptSubmit({ prompt: 'two', source: 'user', session_title: 'pull last week' })
  for (const p of ['three', 'four']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'No-show Pull' })
  // The fifth prompt starts the ask; the owner renames before it lands.
  await $.classic.UserPromptSubmit({ prompt: 'five', source: 'user', session_title: 'No-show Pull' })
  const res = await $.classic.UserPromptSubmit({ prompt: 'six', source: 'user', session_title: 'Renamed By Hand' })
  expect(res.sessionTitle).toBeUndefined()
  await w.clock.settle()
  expect(w.asks.length).toBe(2)
  // The stale answer ('Other Title') never lands.
  for (const p of ['seven', 'eight', 'nine']) {
    expect((await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Renamed By Hand' })).sessionTitle).toBeUndefined()
  }
  for (const p of ['ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen']) {
    expect((await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Renamed By Hand' })).sessionTitle).toBeUndefined()
    await w.clock.settle()
  }
  expect(w.asks.length).toBe(2)
})

test('a session titled by hand before its first prompt keeps that title for good', async ($, on) => {
  const w = replies(on, ['GTM Ticket'])
  const titles: (string | undefined)[] = []
  const send = async (prompt: string, session_title: string) => {
    titles.push((await $.classic.UserPromptSubmit({ prompt, source: 'user', session_title })).sessionTitle)
    await w.clock.settle()
  }
  await send('plan the billing research', 'Billing Research')
  for (const p of ['two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven']) await send(p, 'Billing Research')
  // A title set by hand never changes.
  expect(w.asks.length).toBe(0)
  expect(titles.every(t => t === undefined)).toBe(true)
})

test('subagent, hand-back and notification turns do not count toward a harness hand title\'s mark', async ($, on) => {
  const w = replies(on, ['GTM Ticket'])
  await $.classic.UserPromptSubmit({ prompt: 'plan the GTM ticket', source: 'user', session_title: 'Agent Message' })
  for (let i = 0; i < 4; i++) {
    await $.classic.UserPromptSubmit({ prompt: 'do a thing', source: 'user', agent_id: 'a1', session_title: 'Agent Message' })
    await $.classic.UserPromptSubmit({ prompt: 'task finished', source: 'system', session_title: 'Agent Message' })
    await $.classic.UserPromptSubmit({ prompt: HANDBACK, source: 'user', session_title: 'Agent Message' })
    await $.classic.UserPromptSubmit({ prompt: '<task-notification>\n<status>completed</status>\n</task-notification>', source: 'user', session_title: 'Agent Message' })
  }
  await w.clock.settle()
  expect(w.asks).toEqual([])
  for (const p of ['two', 'three', 'four', 'five']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Agent Message' })
  await w.clock.settle()
  expect(w.asks.length).toBe(1)
  expect(w.asks[0]?.prompt).not.toContain('Subagent')
  expect(w.asks[0]?.prompt).not.toContain('task-notification')
})

test('a Haiku title made of harness words is rejected and the title kept', async ($, on) => {
  const w = replies(on, ['Subagent Handback', 'Task Notification'])
  const first = await $.classic.UserPromptSubmit({ prompt: 'plan the GTM ticket', source: 'user' })
  expect(first.sessionTitle).toBe('plan the GTM')
  await w.clock.settle()
  expect((await $.classic.UserPromptSubmit({ prompt: 'two', source: 'user', session_title: 'plan the GTM' })).sessionTitle).toBeUndefined()
  for (const p of ['three', 'four', 'five']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'plan the GTM' })
  await w.clock.settle()
  expect(w.asks.length).toBe(2)
  expect(w.asks[1]?.prompt).toContain('Never use harness or tool words')
  expect((await $.classic.UserPromptSubmit({ prompt: 'six', source: 'user', session_title: 'plan the GTM' })).sessionTitle).toBeUndefined()
})

test('harness-word titles are spotted; subject titles pass', () => {
  for (const bad of ['Subagent Handback', 'subagent hand-back', 'Handback Review', 'Task Notification', 'TaskNotification', 'Tool Result', 'Agent Message', 'Agent Messages', 'System Reminder', 'Subagent Report', '']) {
    expect(isHarnessTitle(bad)).toBe(true)
  }
  for (const good of ['1:1 Robin', 'Sprint 12 Deck', 'Agents Pane', 'Subagent Colors', 'Slack Notifications', 'Auto Title', 'No-show Pull']) {
    expect(isHarnessTitle(good)).toBe(false)
  }
})

// Machine-made shapes as they reach UserPromptSubmit, as they arrive in a session
// (ids below are placeholders). The source may be missing or 'user' while that field rolls out.
const HANDBACK = '<agent-message from="a1b2c3d4e5f6a7b8c">\n[Subagent hand-back] The text below is the final report of a subagent.\n  Checked 4 templates; 1 needs a new date field.\n</agent-message>'
const MACHINE: Record<string, string> = {
  'hand-back': HANDBACK,
  'framed hand-back': `Another Claude session sent a message:\n${HANDBACK}\n\nThat "other Claude session" is an agent working inside this same session.`,
  'bare hand-back frame': '[Subagent hand-back] The text below is the final report of a subagent.',
  'task notification': '<task-notification>\n<task-id>a1b2c3d4e5f6a7b8c</task-id>\n<status>completed</status>\n</task-notification>',
  'system notification': '[SYSTEM NOTIFICATION - NOT USER INPUT]\nThis is an automated background-task event, NOT a message from the user.',
  'system reminder': '<system-reminder>\n<tools-used-before-summary>SubagentHandback</tools-used-before-summary>\n</system-reminder>',
  'local-command caveat': '<local-command-caveat>The command below was run directly in Claude Code, not sent to you as a request.</local-command-caveat>',
  'local-command stdout': '<local-command-stdout>Theme set to dark-ansi</local-command-stdout>',
  'command record': '<command-name>/reload-plugins</command-name>\n            <command-message>reload-plugins</command-message>\n            <command-args></command-args>',
  'indented hand-back': `  \n\n  ${HANDBACK}`,
}

for (const [name, prompt] of Object.entries(MACHINE)) {
  for (const source of [undefined, 'user'] as const) {
    test(`a ${name} with source ${source ?? 'missing'} never titles the session`, async ($, on) => {
      const w = world(on, answered('Subagent Handback'))
      expect((await $.classic.UserPromptSubmit({ prompt, source })).sessionTitle).toBeUndefined()
      await w.clock.settle()
      expect(w.asks).toEqual([])
      // The owner's first prompt after it still titles the session.
      expect((await $.classic.UserPromptSubmit({ prompt: 'plan the GTM ticket', source: 'user' })).sessionTitle).toBe('plan the GTM')
    })
  }
}

test('machine-made messages do not count toward the 5 or reach Haiku as recent prompts', async ($, on) => {
  const w = replies(on, ['1:1 Robin', 'Sprint 12 Deck'])
  await $.classic.UserPromptSubmit({ prompt: 'prep my 1:1 with Robin tomorrow', source: 'user' })
  await w.clock.settle()
  await $.classic.UserPromptSubmit({ prompt: 'two', source: 'user', session_title: 'prep my 1:1' })
  for (const prompt of Object.values(MACHINE)) {
    await $.classic.UserPromptSubmit({ prompt, source: 'user', session_title: '1:1 Robin' })
  }
  await w.clock.settle()
  expect(w.asks.length).toBe(1)
  for (const p of ['three', 'four', 'five']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: '1:1 Robin' })
  await w.clock.settle()
  expect(w.asks.length).toBe(2)
  for (const bad of ['agent-message', 'Subagent', 'task-notification', 'system-reminder', 'SYSTEM NOTIFICATION', 'command-name', 'local-command']) {
    expect(w.asks[1]?.prompt).not.toContain(bad)
  }
})

test('a human prompt that mentions agent-message mid-text is real and kept whole', async ($, on) => {
  const w = world(on, answered('Title Mod Fix'))
  const prompt = 'why did the <agent-message from= text end up in my title, and what is a <task-notification anyway'
  const res = await $.classic.UserPromptSubmit({ prompt, source: 'user' })
  expect(res.sessionTitle).toBe('why did the')
  await w.clock.settle()
  expect(w.asks.length).toBe(1)
  expect(w.asks[0]?.prompt).toContain(prompt)
})

test('a hand-back appended to a human prompt is cut and the owner\'s words kept', async ($, on) => {
  const w = world(on, answered('GTM Ticket'))
  const prompt = `open a ticket for my GTM plan\n\nAnother Claude session sent a message:\n${HANDBACK}`
  const res = await $.classic.UserPromptSubmit({ prompt, source: 'user' })
  expect(res.sessionTitle).toBe('open a ticket')
  await w.clock.settle()
  expect(w.asks[0]?.prompt).toContain('open a ticket for my GTM plan')
  expect(w.asks[0]?.prompt).not.toContain('agent-message')
  expect(w.asks[0]?.prompt).not.toContain('Another Claude session')
})

test('a system reminder before or after a human prompt is cut and the owner\'s words kept', async ($, on) => {
  const w = world(on, answered('Font Size'))
  const reminder = '<system-reminder>\nThe user named this session "research".\n</system-reminder>'
  const res = await $.classic.UserPromptSubmit({ prompt: `${reminder}\ncan you increase the font size\n${reminder}`, source: 'user' })
  expect(res.sessionTitle).toBe('can you increase')
  await w.clock.settle()
  expect(w.asks[0]?.prompt).toContain('can you increase the font size')
  expect(w.asks[0]?.prompt).not.toContain('system-reminder')
})

test('a lost Haiku ask (timer dropped by a reload) does not freeze the title: the next 5-prompt mark asks again', async ($, on) => {
  const clock = mock.clock(on)
  mock.env(on, { HOME })
  on('fs.read', () => ({ value: RULES }))
  const asks: string[] = []
  on('model.complete', (_, e) => {
    asks.push(e.prompt)
    // The second ask never answers, as when a reload drops its timer.
    if (asks.length === 2) return new Promise<never>(() => {})
    return { value: answered(asks.length === 1 ? 'Title A' : 'Title C') }
  })
  on('classic.UserPromptSubmit', () => ({}))

  await $.classic.UserPromptSubmit({ prompt: 'one two three four', source: 'user' })
  await clock.settle()
  expect((await $.classic.UserPromptSubmit({ prompt: 'p2', source: 'user', session_title: 'one two three' })).sessionTitle).toBe('Title A')
  for (const p of ['p3', 'p4', 'p5']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Title A' })
  await clock.settle()
  expect(asks.length).toBe(2)

  await clock.advance(61_000)
  for (const p of ['p6', 'p7', 'p8', 'p9', 'p10']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Title A' })
  await clock.settle()
  expect(asks.length).toBe(3)
  expect((await $.classic.UserPromptSubmit({ prompt: 'p11', source: 'user', session_title: 'Title A' })).sessionTitle).toBe('Title C')
})

// ---- the rules file from config, and the fire log

const fires = (w: World) =>
  Object.entries(w.files)
    .filter(([k]) => k.includes('/.pm-brain/mod-fires/'))
    .flatMap(([, v]) => v.trim().split('\n').map(l => JSON.parse(l)))

// The shape of the brain's titles file: front matter, other sections around the rules section.
const MERGED = [
  '---',
  'loads_on:',
  '  - "mods/auto-title/**"',
  '---',
  '',
  '## lessons.md',
  'a pointer',
  '',
  '## title-rules.md',
  '',
  '### Session title rules',
  '',
  '#### Rules',
  '- Two or three words.',
  '',
  '#### Examples (prompt → good title)',
  ...Array.from({ length: 25 }, (_, i) => `- "prompt ${i + 1}" → Title ${i + 1}`),
  '',
  '#### Lessons',
  'date | step',
  '',
  '## title-feedback SKILL.md § Steps',
  '1. a skill step Haiku never needs',
].join('\n')

test('titleRules: the Session title rules section only, front matter and other sections dropped', () => {
  const r = titleRules(MERGED)
  expect(r.startsWith('### Session title rules')).toBe(true)
  expect(r).toContain('- Two or three words.')
  expect(r).toContain('#### Lessons')
  expect(r).not.toContain('loads_on')
  expect(r).not.toContain('a pointer')
  expect(r).not.toContain('skill step')
  expect(r.split('\n').filter(l => l.includes('→ Title'))).toHaveLength(25)
})

test('titleRules: examplesKept keeps the newest (last) example lines', () => {
  const ex = titleRules(MERGED, 20).split('\n').filter(l => l.includes('→ Title'))
  expect(ex).toHaveLength(20)
  expect(ex[0]).toBe('- "prompt 6" → Title 6')
  expect(ex[19]).toBe('- "prompt 25" → Title 25')
})

test('titleRules: a file with no Session title rules heading goes whole, minus front matter', () => {
  expect(titleRules('---\na: 1\n---\n- Two words.\n')).toBe('- Two words.')
  expect(titleRules(RULES)).toBe(RULES)
})

test('Haiku reads the file config titles.rulesFile names, cut to examplesKept', async ($, on) => {
  const w = world(on, answered('Title Here'), { rules: MERGED })
  await $.classic.UserPromptSubmit({ prompt: 'research the billing page', source: 'user' })
  await w.clock.settle()
  expect(w.reads).toEqual([RULES_PATH])
  const prompt = w.asks[0]!.prompt
  expect(prompt).toContain('### Session title rules')
  expect(prompt).not.toContain('- "prompt 5" → Title 5')
  expect(prompt).toContain('- "prompt 25" → Title 25')
  expect(prompt).not.toContain('skill step')
})

test('no brain.config.json: the session is still titled, Haiku gets the seed rules', async ($, on) => {
  const w = world(on, answered('Title Here'), { config: null })
  const first = await $.classic.UserPromptSubmit({ prompt: 'research the billing page', source: 'user' })
  expect(first.sessionTitle).toBe('research the billing')
  await w.clock.settle()
  expect(w.reads).toEqual([DEFAULT_RULES])
  expect(w.asks[0]!.prompt).toContain('# Session title rules')
  expect(w.asks[0]!.prompt).toContain('Vector DB Research')
  expect((await $.classic.UserPromptSubmit({ prompt: 'next', source: 'user', session_title: 'research the billing' })).sessionTitle).toBe('Title Here')
})

test('a harness-word Haiku title logs one block fire with its rule', async ($, on) => {
  const rule = 'person/rules/replies/titles.md § Session title rules'
  const w = world(on, answered('Subagent Handback'), {
    config: { brainRoot: '.', titles: { rulesFile: RULES_FILE }, checks: { 'harness-title': { rule } } },
  })
  await $.classic.UserPromptSubmit({ prompt: 'prep my 1:1 with Robin tomorrow', source: 'user' })
  await w.clock.settle()
  expect(fires(w)).toHaveLength(1)
  expect(fires(w)[0]).toMatchObject({ mod: 'auto-title', check: 'harness-title', answer: 'block', rule })
})

test('a hand title at the 5-prompt mark is kept and logs one hand-title fire', async ($, on) => {
  const w = replies(on, ['Title A', 'Title B'])
  await $.classic.UserPromptSubmit({ prompt: 'one two three four', source: 'user', session_title: 'Kept By Hand' })
  for (const p of ['p2', 'p3', 'p4', 'p5']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Kept By Hand' })
  await w.clock.settle()
  expect(w.asks).toEqual([])
  expect(fires(w).map(l => l.check)).toEqual(['hand-title'])
})

test('a changed title at the 5-prompt mark logs one retitle fire', async ($, on) => {
  const w = replies(on, ['Title A', 'Title B'])
  await $.classic.UserPromptSubmit({ prompt: 'one two three four', source: 'user' })
  await w.clock.settle()
  await $.classic.UserPromptSubmit({ prompt: 'p2', source: 'user', session_title: 'one two three' })
  for (const p of ['p3', 'p4', 'p5']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Title A' })
  await w.clock.settle()
  expect((await $.classic.UserPromptSubmit({ prompt: 'p6', source: 'user', session_title: 'Title A' })).sessionTitle).toBe('Title B')
  expect(fires(w).map(l => [l.check, l.answer])).toEqual([['retitle', 'allow']])
})

// ---------------------------------------------------------------- ported from a mods repo

const DEFAULT_RULES = `${HOME}/.claude/auto-title/titles.md`

test('config with no titles.rulesFile: Haiku gets the default file when it exists, the seed when not', async ($, on) => {
  const w = world(on, answered('Title Here'), { config: { brainRoot: '.' } })
  w.files[DEFAULT_RULES] = '# Session title rules\n- My own rule.'
  await $.classic.UserPromptSubmit({ prompt: 'research the billing page', source: 'user' })
  await w.clock.settle()
  expect(w.reads).toEqual([DEFAULT_RULES])
  expect(w.asks[0]!.prompt).toContain('- My own rule.')
  expect(w.asks[0]!.prompt).not.toContain('Vector DB Research')
})

test('option model: every ask goes to that model; unset or blank: the default', async ($, on) => {
  expect(readOptions(undefined)).toEqual({ model: DEFAULT_MODEL, learnFromComments: true })
  expect(readOptions({ model: '  ', learnFromComments: 'off' })).toEqual({ model: DEFAULT_MODEL, learnFromComments: false })
  expect(readOptions({ model: 'claude-sonnet-x', learnFromComments: false })).toEqual({ model: 'claude-sonnet-x', learnFromComments: false })
  expect(DEFAULT_MODEL).toBe('claude-haiku-5-5')
})

test('option model reaches the ask', { options: { model: 'claude-other-1' } }, async ($, on) => {
  const w = world(on, answered('Title Here'))
  await $.classic.UserPromptSubmit({ prompt: 'research the billing page', source: 'user' })
  await w.clock.settle()
  expect(w.asks.map(a => a.model)).toEqual(['claude-other-1'])
})

test('titleFeedback: names, keeps and judgements of the session title; other titles and code are not caught', () => {
  expect(titleFeedback('the title should be Search Revamp')).toEqual({ kind: 'name', title: 'Search Revamp' })
  expect(titleFeedback('rename the session to "Billing Fix" please')).toEqual({ kind: 'name', title: 'Billing Fix' })
  expect(titleFeedback('title should be Search Revamp, not ranking')).toEqual({ kind: 'name', title: 'Search Revamp' })
  expect(titleFeedback('keep the title')).toEqual({ kind: 'keep' })
  expect(titleFeedback('the title keeps changing')).toEqual({ kind: 'keep' })
  expect(titleFeedback('bad title, it should name the search feature')).toEqual({ kind: 'judge' })
  expect(titleFeedback('the title should be shorter')).toEqual({ kind: 'judge' })
  expect(titleFeedback('the title should say the project')).toEqual({ kind: 'judge' })
  expect(titleFeedback('the title is too long')).toEqual({ kind: 'judge' })
  expect(titleFeedback('the page title is wrong')).toBeUndefined()
  expect(titleFeedback('the name is wrong in config.ts')).toBeUndefined()
  expect(titleFeedback('this reply is too long')).toBeUndefined()
  expect(titleFeedback('rename it to fooBar')).toBeUndefined()
})

test('withCorrection: adds the heading once, quotes the comment verbatim, skips a repeat', () => {
  const one = withCorrection('# Session title rules\n- Two words.\n', 'bad title\nreally', 'Old', '2026-12-09')!
  expect(one).toBe('# Session title rules\n- Two words.\n\n## Session title corrections\n\n- 2026-12-09, title was "Old":\n  > bad title\n  > really\n')
  expect(withCorrection(one, 'bad title\nreally', 'Old', '2026-12-10')).toBeUndefined()
  const two = withCorrection(one, 'keep the title', '', '2026-12-10')!
  expect(two).toBe(`${one}- 2026-12-10:\n  > keep the title\n`)
})

test('titleRules: a corrections section after the rules section is read too', () => {
  const text = '## Other\nx\n\n## Session title rules\n- Two words.\n\n## Unrelated\ny\n\n## Session title corrections\n\n- 2026-12-09:\n  > bad title\n'
  expect(titleRules(text)).toBe('## Session title rules\n- Two words.\n\n## Session title corrections\n\n- 2026-12-09:\n  > bad title')
})

test('"the title should be X": X is set now, kept for good, saved to the rules file, not counted toward the 5', async ($, on) => {
  const w = replies(on, ['Ranking Look', 'Other Title'])
  await $.classic.UserPromptSubmit({ prompt: 'look into the search results ranking', source: 'user' })
  await w.clock.settle()
  expect((await $.classic.UserPromptSubmit({ prompt: 'check scores', source: 'user', session_title: 'look into the' })).sessionTitle).toBe('Ranking Look')
  const res = await $.classic.UserPromptSubmit({ prompt: 'the title should be Search Revamp', source: 'user', session_title: 'Ranking Look' })
  expect(res.sessionTitle).toBe('Search Revamp')
  expect(w.files[RULES_PATH]).toMatch(/\n## Session title corrections\n\n- \d{4}-\d\d-\d\d, title was "Ranking Look":\n {2}> the title should be Search Revamp\n$/)
  expect(fires(w).map(l => [l.check, l.answer, l.detail])).toEqual([['feedback', 'allow', 'saved']])
  for (const p of ['p3', 'p4', 'p5']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Search Revamp' })
  await w.clock.settle()
  expect(w.asks.length).toBe(1) // the comment did not count: no 5-prompt ask, and the hand title is locked
  expect((await $.classic.UserPromptSubmit({ prompt: 'p6', source: 'user', session_title: 'Search Revamp' })).sessionTitle).toBeUndefined()
})

test('a judged title asks Haiku again for a different title, with the saved comment in the rules', async ($, on) => {
  const w = replies(on, ['Ranking Look', 'Search Ranking Research'])
  await $.classic.UserPromptSubmit({ prompt: 'look into the search results ranking', source: 'user' })
  await w.clock.settle()
  await $.classic.UserPromptSubmit({ prompt: 'check scores', source: 'user', session_title: 'look into the' })
  const res = await $.classic.UserPromptSubmit({ prompt: 'bad title, it should name the search feature', source: 'user', session_title: 'Ranking Look' })
  expect(res.sessionTitle).toBeUndefined()
  await w.clock.settle()
  expect(w.asks.length).toBe(2)
  expect(w.asks[1]!.prompt).toContain('The user rejected the title "Ranking Look"')
  expect(w.asks[1]!.prompt).toContain('> bad title, it should name the search feature')
  expect((await $.classic.UserPromptSubmit({ prompt: 'go on', source: 'user', session_title: 'Ranking Look' })).sessionTitle).toBe('Search Ranking Research')
})

test('"keep the title" locks a title the mod set: the 5-prompt mark asks nothing', async ($, on) => {
  const w = replies(on, ['Title A', 'Title B'])
  await $.classic.UserPromptSubmit({ prompt: 'one two three four', source: 'user' })
  await w.clock.settle()
  await $.classic.UserPromptSubmit({ prompt: 'p2', source: 'user', session_title: 'one two three' })
  await $.classic.UserPromptSubmit({ prompt: 'keep the title', source: 'user', session_title: 'Title A' })
  for (const p of ['p3', 'p4', 'p5']) await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Title A' })
  await w.clock.settle()
  expect(w.asks.length).toBe(1)
  expect(w.files[RULES_PATH]).toContain('  > keep the title')
})

test('no titles.rulesFile: a comment starts the default rules file from the seed', async ($, on) => {
  const w = world(on, answered('Title Here'), { config: null })
  await $.classic.UserPromptSubmit({ prompt: 'research the billing page', source: 'user' })
  await w.clock.settle()
  await $.classic.UserPromptSubmit({ prompt: 'the title should be Billing Research', source: 'user', session_title: 'research the billing' })
  expect(w.files[DEFAULT_RULES]).toContain('Vector DB Research')
  expect(w.files[DEFAULT_RULES]).toContain('## Session title corrections\n\n')
  expect(w.files[DEFAULT_RULES]).toContain('  > the title should be Billing Research\n')
})

test('learnFromComments off: a comment on the title is an ordinary prompt and nothing is written', { options: { learnFromComments: false } }, async ($, on) => {
  const w = replies(on, ['Ranking Look'])
  await $.classic.UserPromptSubmit({ prompt: 'look into the search results ranking', source: 'user' })
  await w.clock.settle()
  await $.classic.UserPromptSubmit({ prompt: 'check scores', source: 'user', session_title: 'look into the' })
  const res = await $.classic.UserPromptSubmit({ prompt: 'the title should be Search Revamp', source: 'user', session_title: 'Ranking Look' })
  expect(res.sessionTitle).toBeUndefined()
  expect(w.files[RULES_PATH]).toBe(RULES)
  expect(fires(w)).toEqual([])
})

test('titleFeedback: the title of a thing the prompt asks to work on is not the session title', () => {
  for (const p of [
    'add a modal, the title should be Confirm Delete',
    'make a bar chart. the title should be Monthly Signups',
    'open an issue, the title should be Crash on empty cart',
    'build the landing hero: the title should be "Ship faster", subtitle below it',
    'keep the title bar visible when scrolling',
    'leave the title field as it is',
    'update the deck. the title is wrong',
  ]) expect([p, titleFeedback(p)]).toEqual([p, undefined])
  expect(titleFeedback('the title should be Billing Migration')).toEqual({ kind: 'name', title: 'Billing Migration' })
  expect(titleFeedback('fix the login bug. the title should be Login Fix')).toEqual({ kind: 'name', title: 'Login Fix' })
  expect(titleFeedback('please keep the title')).toEqual({ kind: 'keep' })
  // Work on an app, a file or a window says nothing about a title; an earlier title of another thing hides no later comment.
  for (const p of ['fix the app crash on login. stop changing the title', 'open the file and read it. keep the title', 'keep the title bar visible. Also keep the session title']) expect([p, titleFeedback(p)]).toEqual([p, { kind: 'keep' }])
  expect(titleFeedback('in this session the title should be Modal Work')).toEqual({ kind: 'name', title: 'Modal Work' })
  expect(titleFeedback('add a modal, and rename the session to Modal Work')).toEqual({ kind: 'name', title: 'Modal Work' })
})

test('titleFeedback: a direction about the title is a judgement, never the title itself', () => {
  for (const p of [
    'the session title should be updated',
    'the title should be two words',
    'the title should be shorter, not "Quarterly Pricing Review Notes"',
    "the title should be shorter, it's Bob's project",
  ])
    expect([p, titleFeedback(p)]).toEqual([p, { kind: 'judge' }])
  // Names stay names, and a quoted title counts where one is given.
  expect(titleFeedback('the title should be Updated Pricing')).toEqual({ kind: 'name', title: 'Updated Pricing' })
  expect(titleFeedback('the title should be shorter, like "Billing Fix"')).toEqual({ kind: 'name', title: 'Billing Fix' })
  expect(titleFeedback('the title should be Billing Fix, not "Old One"')).toEqual({ kind: 'name', title: 'Billing Fix' })
})

test('titleFeedback: a comment on the title of another thing named in the sentence is not caught', () => {
  for (const p of [
    'In the PRD, the title should be Billing v2',
    'the titles are too long on slides 3 and 4, shorten them',
    'make the chart titles shorter, the titles are too long',
  ])
    expect([p, titleFeedback(p)]).toEqual([p, undefined])
  expect(titleFeedback('the session title should be Report Fix, I am in the doc now')).toEqual({ kind: 'name', title: 'Report Fix' })
  expect(titleFeedback('the title should be Report Builder')).toEqual({ kind: 'name', title: 'Report Builder' })
})

test("titleFeedback: don't keep the title asks again", () => {
  expect(titleFeedback("don't keep the title, it's bad")).toEqual({ kind: 'judge' })
  expect(titleFeedback('do not keep this title')).toEqual({ kind: 'judge' })
  expect(titleFeedback("don't change the title")).toEqual({ kind: 'keep' })
})

test('titleFeedback: keep the title short asks for a shorter one, it does not lock the current one', () => {
  for (const p of ['keep the title short', 'keep the title under four words', 'leave the title shorter next time'])
    expect([p, titleFeedback(p)]).toEqual([p, { kind: 'judge' }])
  expect(titleFeedback('keep the title as is')).toEqual({ kind: 'keep' })
})

test('withCorrection: with a section after the corrections, the entry goes above it, where the ask reads it', () => {
  const file = '## Session title rules\n- short\n\n## Session title corrections\n\n- old\n\n## Agent naming\n- other\n'
  const next = withCorrection(file, 'bad title', 'X', '2026-12-22')!
  expect(titleRules(next)).toContain('bad title')
  expect(next.endsWith('\n\n## Agent naming\n- other\n')).toBe(true)
  expect(withCorrection(next, 'bad title', 'X', '2026-12-22')).toBeUndefined()
})

test('a rules file that is there but cannot be read is never overwritten by a comment', async ($, on) => {
  const w = world(on, answered('X'))
  const written: string[] = []
  Object.defineProperty(w.files, RULES_PATH, {
    get: () => {
      throw new Error('EBUSY')
    },
    set: (text: string) => void written.push(text),
  })
  await $.classic.UserPromptSubmit({ prompt: 'bad title', source: 'user', session_title: 'Billing Fix' })
  await w.clock.settle()
  expect(written).toEqual([])
})

const NAMED = (title: string) => ({ kind: 'name', title })
const JUDGE = { kind: 'judge' }

test('titleFeedback: "the title should be <style>" is about a page, not a comment on the session', () => {
  for (const p of [
    'make the card header blue, the title should be bold',
    'the title should be centered',
    'the title should be centered on mobile',
    'the title should be left of the save button',
    'the title should be a bit bigger',
    'the title should be fixed at the top',
    'the title should be 24px',
  ])
    expect([p, titleFeedback(p)]).toEqual([p, undefined])
})

test('titleFeedback: an unquoted lowercase text after "should be" is judged, never set as the title', () => {
  for (const p of [
    'the session title should be bold',
    'the title should be billing fix',
    'session title should be 2 words',
    'the title should be a bit shorter',
    "the title should be the project's name, not the task's",
  ])
    expect([p, titleFeedback(p)]).toEqual([p, JUDGE])
  expect(titleFeedback('the title should be Dark Mode')).toEqual(NAMED('Dark Mode'))
  expect(titleFeedback('the title should be iOS Crash Fix')).toEqual(NAMED('iOS Crash Fix'))
  expect(titleFeedback('session title should be 2026 Roadmap')).toEqual(NAMED('2026 Roadmap'))
  expect(titleFeedback('the title should be "billing fix"')).toEqual(NAMED('billing fix'))
  expect(titleFeedback("the title should be Sam's Fix")).toEqual(NAMED("Sam's Fix"))
  expect(titleFeedback('rename the session to billing fix')).toEqual(NAMED('billing fix'))
})

test('titleFeedback: "call the chat ..." in a coding prompt is not a comment on the title', () => {
  for (const p of [
    'call the chat API from the backend',
    'when I call the chat with an empty body it crashes',
    'call the session endpoint with a bad token and check the 401',
    'call the chat Completions API with streaming on',
    'call this session handler twice',
    'call the tab refresh before the save',
  ])
    expect([p, titleFeedback(p)]).toEqual([p, undefined])
  // A complaint beside it is still heard.
  expect(titleFeedback('I call the chat with a body, and the session title is wrong')).toEqual(JUDGE)
})

test('titleFeedback: "call the session X" still names it', () => {
  expect(titleFeedback('call this session Billing Fix')).toEqual(NAMED('Billing Fix'))
  expect(titleFeedback('call this session billing fix')).toEqual(NAMED('billing fix'))
  expect(titleFeedback('call the session Billing cleanup')).toEqual(NAMED('Billing cleanup'))
  expect(titleFeedback('call the chat API Cleanup')).toEqual(NAMED('API Cleanup'))
  expect(titleFeedback('call the session "billing fix"')).toEqual(NAMED('billing fix'))
})

test('a coding or styling prompt renames nothing, asks nothing and is not saved', async ($, on) => {
  const w = world(on, answered('Other Title'))
  for (const prompt of ['call the chat API from the backend', 'make the card header blue, the title should be bold']) {
    expect((await $.classic.UserPromptSubmit({ prompt, source: 'user', session_title: 'Backend Work' })).sessionTitle).toBeUndefined()
  }
  await w.clock.settle()
  expect(w.files[RULES_PATH]).toBe(RULES)
  expect(w.asks).toEqual([])
})

for (const title of ['Tool Call Parser', 'Slack Task Notification Fix', 'Handback Review', 'Final Report', 'Agent Tools'])
  test(`a hand title with harness words in it is never replaced: ${title}`, async ($, on) => {
    const w = replies(on, ['Model Title'])
    for (const p of ['one', 'two', 'three', 'four', 'five', 'six', 'seven']) {
      expect((await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: title })).sessionTitle).toBeUndefined()
      await w.clock.settle()
    }
    expect(w.asks).toEqual([])
  })

test('a title named in a prompt is kept with harness words in it', async ($, on) => {
  const w = replies(on, ['Model Title'])
  expect((await $.classic.UserPromptSubmit({ prompt: 'the title should be "Tool Call Parser"', source: 'user', session_title: 'Old Name' })).sessionTitle).toBe('Tool Call Parser')
  for (const p of ['one', 'two', 'three', 'four', 'five', 'six']) {
    expect((await $.classic.UserPromptSubmit({ prompt: p, source: 'user', session_title: 'Tool Call Parser' })).sessionTitle).toBeUndefined()
    await w.clock.settle()
  }
  expect(w.asks).toEqual([])
})

test('only a whole harness name counts as one for a hand title', () => {
  for (const bad of ['Subagent Handback', 'subagent hand-back', 'Task Notification', 'TaskNotification', 'Tool Result', 'Agent Message']) expect(isHarnessName(bad)).toBe(true)
  for (const good of ['Tool Call Parser', 'Final Report', 'System Messages', 'Billing Report', '\u{1F680}']) expect(isHarnessName(good)).toBe(false)
  // Model answers keep the wide list.
  for (const t of ['Tool Call Parser', 'Final Report']) expect(isHarnessTitle(t)).toBe(true)
})

test('isSkipped: slash commands and a bare "load", not paths', () => {
  for (const p of ['/review', '/review the diff', '/plugin:skill x', '/apps/web:deploy', '/mcp__a__b', '/', 'load']) expect([p, isSkipped(p)]).toEqual([p, true])
  for (const p of ['/Users/me/app/src/auth.ts throws on login, fix it', '/home/me/shot.png why is the button cut off?', '/a/b.ts:12 fails'])
    expect([p, isSkipped(p)]).toEqual([p, false])
})

test('a first prompt that opens with a path titles the session', async ($, on) => {
  const w = world(on, answered('Login Fix'))
  const res = await $.classic.UserPromptSubmit({ prompt: '/Users/me/auth.ts throws on login, fix it', source: 'user' })
  expect(res.sessionTitle).toBe('/Users/me/auth.ts throws on')
  await w.clock.settle()
  expect(w.asks.length).toBe(1)
})

test('withCorrection: a corrections heading of another level or case is found as titleRules finds it', () => {
  const next = withCorrection('# Session title rules\n- Two.\n# Session Title Corrections\n# Notes\nx', 'NEW', '', '2026-12-22')!
  expect(next).toBe('# Session title rules\n- Two.\n# Session Title Corrections\n- 2026-12-22:\n  > NEW\n\n# Notes\nx')
  expect(titleRules(next)).toContain('> NEW')
  expect(withCorrection(next, 'NEW', '', '2026-12-23')).toBeUndefined()
  // The section runs to the next heading of its level or higher, so a deeper one stays in it.
  const deep = withCorrection('# Session title rules\n- Two.\n\n### Session title corrections\n\n#### Old\n- old\n\n### Notes\nx', 'NEW', '', '2026-12-22')!
  expect(deep).toContain('- old\n- 2026-12-22:\n  > NEW\n\n### Notes\nx')
})

test('a lowercase name that opens on a code or color word still names the session', () => {
  expect(titleFeedback('call this session API cleanup')).toEqual({ kind: 'name', title: 'API cleanup' })
  expect(titleFeedback('call this session hook review')).toEqual({ kind: 'name', title: 'hook review' })
  expect(titleFeedback('the title should be top 10 customers')).toEqual({ kind: 'judge' })
  expect(titleFeedback('the title should be red team review')).toEqual({ kind: 'judge' })
  // Still code, still page styling.
  expect(titleFeedback('call this session handler twice')).toBeUndefined()
  expect(titleFeedback('call this session API from the worker')).toBeUndefined()
  expect(titleFeedback('the title should be red')).toBeUndefined()
  expect(titleFeedback('the title should be top of the page')).toBeUndefined()
})

test('a comment that repeats only the last line of the previous one is saved', () => {
  const one = withCorrection('# Session title rules\n', 'too long\nbad title', 'Old', '2026-12-22')!
  const two = withCorrection(one, 'bad title', 'Old', '2026-12-23')!
  expect(two).toContain('- 2026-12-23, title was "Old":\n  > bad title\n')
  expect(withCorrection(two, 'bad title', 'Old', '2026-12-24')).toBeUndefined()
})
