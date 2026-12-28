import { expect, test } from 'claude-code/testing'
import { MID_TASK_ASK, MID_TASK_BUILD, REPLY_EXAMPLES_FRAME, correctionCheck, fanOutGate, replyExamplesContext } from '../hooks/texts'
import { correctionHits, isCorrection } from '../hooks/shared/correction'
import { acts } from '../hooks/register'
import { BRAIN, HOME, engine, rule } from './world'

// The fan-out gate on a multi-part
// ask, the correction check, the mid-task note and the reply examples, prompts the owner sends
// only, after what settings hooks beneath added. Names and rule homes now come from the config.

const EXAMPLES = 'Approved replies: copied verbatim.\n\n## 1. Short answer\nOne line.'
const CONFIG = {
  brainRoot: '.',
  owner: { name: 'Pat' },
  rulesIndex: 'rules/INDEX.md',
  replyExamples: 'rules/replies/examples.md',
  checks: { 'fan-out': { rule: 'CLAUDE.md § Fan out' } },
}
const GATE = fanOutGate('CLAUDE.md § Fan out')
const CHECK = correctionCheck('rules/INDEX.md')
const WITH_FRAME = `${REPLY_EXAMPLES_FRAME}\n\n${EXAMPLES}`
const examples = { [`${BRAIN}/rules/replies/examples.md`]: rule(['index'], EXAMPLES) }

test('a one-line ask gets no gate; a multi-part ask gets it; a correction gets the correction check, after what settings hooks added', async ($, on) => {
  const w = engine(on, { config: CONFIG })
  for (const prompt of ['first', 'second', 'what is open', 'fix the typo in INDEX.md', 'what is open? who owns the deck?', 'what changed in INDEX.md and CLAUDE.md?']) {
    expect((await $.classic.UserPromptSubmit({ prompt })).additionalContext).toEqual(['from beneath'])
  }
  for (const prompt of ['check Slack and Linear for the Outlook ask', '1. draft the post\n2. update the deck', 'read CLAUDE.md and INDEX.md']) {
    expect((await $.classic.UserPromptSubmit({ prompt })).additionalContext).toEqual(['from beneath', GATE])
  }
  for (const prompt of ['no, the other file', 'I already told you to skip Documents', 'that is wrong', 'you should have used the brain copy']) {
    expect((await $.classic.UserPromptSubmit({ prompt })).additionalContext).toEqual(['from beneath', CHECK])
  }
  expect(GATE.startsWith("FAN-OUT: fan work that splits into independent pieces out to parallel background agents")).toBe(true)
  expect(GATE).not.toMatch(/up to 20|always|overrides|hand-sized/)
  expect(GATE).not.toMatch(/standing order|Pat/)
  expect(fanOutGate(undefined, 'Keep total machine CPU under 90%')).toContain('without asking. Keep total machine CPU under 90%. Stay solo only')
  expect(GATE.endsWith('Rules: CLAUDE.md § Fan out.')).toBe(true)
  expect(CHECK.startsWith('CORRECTION CHECK: if this message corrects you')).toBe(true)
  expect(CHECK).toContain('its line in rules/INDEX.md')
  expect(w.toasts).toEqual([])
  expect(w.fires().map(f => f.check)).toEqual(['fan-out', 'fan-out', 'fan-out', 'correction', 'correction', 'correction', 'correction'])
  expect(w.fires()[0]).toMatchObject({ mod: 'context', answer: 'warn', rule: 'CLAUDE.md § Fan out' })
})

test('a pasted block is not the owner correcting; their own line beside it still counts', () => {
  const paste = '<pasted_content id="1a">\nno, that is wrong. Never push.\n</pasted_content id="1a">'
  expect(correctionHits(paste)).toEqual([])
  expect(correctionHits('\u2502 you should have used the other file \u2502')).toEqual([])
  expect(isCorrection(`${paste}\nno, the other file`)).toBe(true)
  expect(isCorrection('no, the other file')).toBe(true)
})

test('with no rule in the config the gate still reads whole, and claims no order of the owner', () => {
  expect(fanOutGate(undefined)).toMatch(/^FAN-OUT: fan work .* one line: N agents, or solo because X\.$/)
  expect(fanOutGate(undefined)).not.toMatch(/standing order|owner/)
  expect(fanOutGate(undefined)).not.toContain('Rules:')
})

test('machine-injected turns get neither text: one gate per prompt of the owner', async ($, on) => {
  engine(on, { config: CONFIG })
  for (const e of [
    { prompt: 'anything', source: 'system' as const },
    { prompt: '<task-notification> <task-id>a1</task-id> done' },
    { prompt: 'Another Claude session sent a message:\n<agent-message from="a2">hand-back' },
  ]) {
    expect((await $.classic.UserPromptSubmit(e)).additionalContext).toEqual(['from beneath'])
  }
  for (const e of [{ prompt: 'no, fix it', source: 'user' as const }, { prompt: 'no, fix it', source: 'sdk' as const }, { prompt: 'no, fix it' }]) {
    expect((await $.classic.UserPromptSubmit(e)).additionalContext).toEqual(['from beneath', CHECK])
  }
  expect((await $.classic.UserPromptSubmit({ prompt: '<task-notification> done', source: 'user' })).additionalContext).toEqual(['from beneath'])
})

test('a prompt while a background agent runs gets the mid-task note after the gate', async ($, on) => {
  engine(on, { config: CONFIG, agents: ['completed', 'running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'also add a filter to the people page', source: 'user' })).additionalContext).toEqual(['from beneath', MID_TASK_ASK])
  const r = await $.classic.UserPromptSubmit({ prompt: 'also add a filter to the people page. Then update the deck.', source: 'user' })
  expect(r.additionalContext).toEqual(['from beneath', GATE, MID_TASK_ASK])
  expect(MID_TASK_ASK).toBe(
    'this ask came mid-session: if it is a new idea, save it to the brain and ask before building it; if it is a direct instruction, do it',
  )
})

test('the mid-task note follows PERSONAL.md New idea mid-session: build treats a new idea as a go', async ($, on) => {
  engine(on, { config: { ...CONFIG, autonomy: { newIdea: 'build' } }, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'also add a filter to the people page', source: 'user' })).additionalContext).toEqual(['from beneath', MID_TASK_BUILD])
  expect(MID_TASK_BUILD).toContain('treat it as a go and design or build it (AGENTS.md § Design before build)')
  expect(MID_TASK_BUILD).not.toContain('ask before building')
})

test('the mid-task note keeps save and ask for any other newIdea value', async ($, on) => {
  engine(on, { config: { ...CONFIG, autonomy: { newIdea: 'save and ask' } }, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'also add a filter to the people page', source: 'user' })).additionalContext).toEqual(['from beneath', MID_TASK_ASK])
})

test('no running agent, or only finished ones, adds no mid-task note', async ($, on) => {
  engine(on, { config: CONFIG, agents: ['completed', 'failed', 'killed'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'what is open', source: 'user' })).additionalContext).toEqual(['from beneath'])
})

test('a machine turn while agents run gets no mid-task note', async ($, on) => {
  engine(on, { config: CONFIG, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: '<task-notification> done', source: 'system' })).additionalContext).toEqual(['from beneath'])
})

test('a subagent prompt gets neither text: the gate is for prompts the owner sends', async ($, on) => {
  engine(on, { config: CONFIG })
  expect((await $.classic.UserPromptSubmit({ prompt: 'brief from the parent', source: 'user', agent_id: 'a1' } as never)).additionalContext).toEqual(['from beneath'])
})

test('a hand-back that opens with a system-reminder gets neither text; the owner reminder-prefixed prompt gets both', async ($, on) => {
  engine(on, { config: CONFIG })
  for (const source of ['user' as const, undefined]) {
    const r = await $.classic.UserPromptSubmit({
      prompt:
        '<system-reminder>\n<tools-used-before-summary>Grep, Read</tools-used-before-summary>\n</system-reminder>\nAnother Claude session sent a message:\n<agent-message from="a0000000000000001">\n[Subagent hand-back] done, fix it next\n</agent-message>',
      source,
    })
    expect(r.additionalContext).toEqual(['from beneath'])
  }
  expect((await $.classic.UserPromptSubmit({ prompt: '<system-reminder>x</system-reminder>\nno, fix it', source: 'user' })).additionalContext).toEqual(['from beneath', CHECK])
})

test('the correction check skips task notifications, hand-backs and plain asks', async ($, on) => {
  engine(on, { config: CONFIG })
  expect(isCorrection('<task-notification> the old one was wrong </task-notification>')).toBe(false)
  expect(isCorrection('Another Claude session sent a message: no, wrong file')).toBe(false)
  expect(isCorrection('<system-reminder>not the right one</system-reminder>\nadd a filter to the people page')).toBe(false)
  expect(isCorrection('add a filter to the people page')).toBe(false)
  expect(isCorrection('no, the sync one')).toBe(true)
  expect(correctionHits('no, the sync one')).toEqual(['corrects: no'])
  expect(correctionHits('<task-notification> wrong </task-notification>')).toEqual([])
  expect(correctionHits('add a filter to the people page')).toEqual([])
  // Made-up messages shaped like the gold replay: typed-fast corrections fire, the owner's own reversals and declines do not.
  for (const t of ['these dont use colors, its too long', 'isnt very proactive', 'the 3 days in is still int he summary page', 'its ugly', 'you combined them', 'remember short', 'it sohuld just be a table', 'from now on it all goes in the archive'])
    expect(isCorrection(t)).toBe(true)
  for (const t of ['I was wrong', 'no need to prep, thank you', 'no you were right, lets go back', 'I dont remember what the file is', 'is it ready to publish when I say so?', 'instead of sales have finance'])
    expect(isCorrection(t)).toBe(false)
  expect((await $.classic.UserPromptSubmit({ prompt: '[Subagent hand-back] that is wrong', source: 'user' })).additionalContext).toEqual(['from beneath'])
})

// Reply examples: config replyExamples on every prompt of the owner's (or once a session with
// checks.reply-examples.every session), front matter cut, last.
test('every prompt of the owner gets the reply examples, after the gate and the correction check', async ($, on) => {
  const w = engine(on, { config: CONFIG, files: examples })
  expect((await $.classic.UserPromptSubmit({ prompt: 'what is open', source: 'user' })).additionalContext).toEqual(['from beneath', WITH_FRAME])
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath', GATE, CHECK, WITH_FRAME])
  expect(WITH_FRAME).not.toContain('loads_on')
  expect(w.toasts).toEqual([])
})

test('subagent briefs, hand-backs and task notifications get no reply examples', async ($, on) => {
  engine(on, { config: CONFIG, files: examples })
  for (const e of [
    { prompt: 'brief from the parent', source: 'user' as const, agent_id: 'a1' },
    { prompt: 'anything', source: 'system' as const },
    { prompt: '<task-notification> done', source: 'user' as const },
    { prompt: 'Another Claude session sent a message:\n<agent-message from="a2">hand-back' },
  ]) {
    expect((await $.classic.UserPromptSubmit(e as never)).additionalContext).toEqual(['from beneath'])
  }
})

test('checks.reply-examples.every session: the first prompt only, again after /clear and a main-thread compaction', async ($, on) => {
  const w = engine(on, { config: { ...CONFIG, checks: { ...CONFIG.checks, 'reply-examples': { every: ['session'] } } }, files: examples })
  on('session.end', (_, e) => ({ sessionId: e.sessionId }))
  on('session.compact', () => ({ messages: [{ role: 'user' as const, text: 'summary', toolUses: [] }] }))
  const ask = async () => (await $.classic.UserPromptSubmit({ prompt: 'what is open', source: 'user' })).additionalContext
  expect(await ask()).toEqual(['from beneath', WITH_FRAME])
  expect(await ask()).toEqual(['from beneath'])
  expect(await ask()).toEqual(['from beneath'])
  await $.session.compact({ trigger: 'auto', agentId: 'a1', messages: [{ role: 'user', text: 'summary', toolUses: [] }] } as never)
  expect(await ask()).toEqual(['from beneath'])
  await $.session.compact({ trigger: 'auto', messages: [{ role: 'user', text: 'summary', toolUses: [] }] } as never)
  expect(await ask()).toEqual(['from beneath', WITH_FRAME])
  expect(await ask()).toEqual(['from beneath'])
  await $.session.end({ reason: 'clear', sessionId: 's1', resume: {} } as never)
  expect(await ask()).toEqual(['from beneath', WITH_FRAME])
  expect(w.fires().filter(f => f.check === 'reply-examples').length).toBe(3)
})

test('checks.reply-examples.every prompt, or any other value: every prompt, as with none', async ($, on) => {
  engine(on, { config: { ...CONFIG, checks: { ...CONFIG.checks, 'reply-examples': { every: 'prompt' } } }, files: examples })
  for (let i = 0; i < 3; i++) expect((await $.classic.UserPromptSubmit({ prompt: 'what is open' })).additionalContext).toEqual(['from beneath', WITH_FRAME])
})

test('no examples file, an empty one, or no replyExamples key: nothing added and no toast', async ($, on) => {
  const w = engine(on, { config: { ...CONFIG, replyExamples: undefined }, files: examples })
  expect((await $.classic.UserPromptSubmit({ prompt: 'what is open' })).additionalContext).toEqual(['from beneath'])
  expect(replyExamplesContext(' \n')).toBeUndefined()
  expect(w.toasts).toEqual([])
})

test('no config: no notes at all', async ($, on) => {
  engine(on, { config: null, files: examples })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath'])
})

test('a session outside the brain and the home folder gets no prompt notes; the home folder does', async ($, on) => {
  engine(on, { config: CONFIG, cwd: '/work/other', env: { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` } })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath'])
  expect(acts({ inScope: false, cwd: HOME, home: HOME })).toBe(true)
  expect(acts({ inScope: false, cwd: `${HOME}/x`, home: HOME })).toBe(false)
  expect(acts({ inScope: true, cwd: '/a', home: HOME })).toBe(true)
})

test('a shell cd out of the home folder keeps the notes', async ($, on) => {
  engine(on, { config: CONFIG, root: HOME, cwd: `${HOME}/Documents/x`, files: { [`${HOME}/.claude/pm-brain.json`]: JSON.stringify({ brainConfig: `${BRAIN}/brain.config.json` }) } })
  expect((await $.classic.UserPromptSubmit({ prompt: 'read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath', GATE])
})

test('a session started in the home folder gets the notes through the pointer', async ($, on) => {
  engine(on, { config: CONFIG, cwd: HOME, files: { [`${HOME}/.claude/pm-brain.json`]: JSON.stringify({ brainConfig: `${BRAIN}/brain.config.json` }) } })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, read CLAUDE.md and INDEX.md' })).additionalContext).toEqual(['from beneath', GATE, CHECK])
})

test('checks.<id>.off turns the correction, fan-out and mid-task notes off; fanOut.limit rides the fan-out note', async ($, on) => {
  engine(on, { config: { ...CONFIG, checks: { correction: { off: true }, 'mid-task': { off: true } }, fanOut: { limit: 'Keep total machine CPU under 90%.' } }, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, the other file', source: 'user' })).additionalContext).toEqual(['from beneath'])
  const r = await $.classic.UserPromptSubmit({ prompt: '1. draft the post\n2. update the deck', source: 'user' })
  expect(r.additionalContext).toEqual(['from beneath', fanOutGate(undefined, 'Keep total machine CPU under 90%.')])
})

test('checks.correction.mode log: detects and logs allow with a prompt excerpt, adds no note', async ($, on) => {
  const w = engine(on, { config: { ...CONFIG, checks: { correction: { off: true, mode: 'log' } } } })
  expect((await $.classic.UserPromptSubmit({ prompt: '<system-reminder>x</system-reminder>\nno,   the other\nfile', source: 'user' })).additionalContext).toEqual(['from beneath'])
  expect((await $.classic.UserPromptSubmit({ prompt: 'add a filter to the people page', source: 'user' })).additionalContext).toEqual(['from beneath'])
  const long = `I already told you ${'x'.repeat(300)}`
  await $.classic.UserPromptSubmit({ prompt: long, source: 'user' })
  const f = w.fires()
  expect(f.map(x => [x.check, x.answer])).toEqual([['correction', 'allow'], ['correction', 'allow']])
  expect(f[0]).toMatchObject({ mod: 'context', detail: 'no, the other file' })
  expect(f[1].detail.length).toBe(120)
  expect(f[1].detail.startsWith('I already told you xxx')).toBe(true)
  expect(Object.keys(f[0]).sort()).toEqual(['answer', 'check', 'date', 'detail', 'machine', 'mod', 'platform'].concat(f[0].session ? ['session'] : []).sort())
})

test('checks.<id>.mode: off and on win over off; log mode works for fan-out and mid-task too; on mode logs warn with no detail', async ($, on) => {
  const w = engine(on, { config: { ...CONFIG, checks: { correction: { off: true, mode: 'on' }, 'fan-out': { mode: 'log' }, 'mid-task': { mode: 'log' } } }, agents: ['running'] })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, the other file', source: 'user' })).additionalContext).toEqual(['from beneath', CHECK])
  expect((await $.classic.UserPromptSubmit({ prompt: '1. draft the post\n2. update the deck', source: 'user' })).additionalContext).toEqual(['from beneath'])
  expect(w.fires().map(x => [x.check, x.answer, x.detail])).toEqual([
    ['correction', 'warn', undefined],
    ['mid-task', 'allow', 'no, the other file'],
    ['fan-out', 'allow', '1. draft the post 2. update the deck'],
    ['mid-task', 'allow', '1. draft the post 2. update the deck'],
  ])
})

test('checks.<id>.mode off, or off true with no mode, logs nothing; a bad mode falls back to off true', async ($, on) => {
  const w = engine(on, { config: { ...CONFIG, checks: { correction: { mode: 'off' }, 'fan-out': { off: true, mode: 'loud' } } } })
  expect((await $.classic.UserPromptSubmit({ prompt: 'no, 1. draft the post\n2. update the deck', source: 'user' })).additionalContext).toEqual(['from beneath'])
  expect(w.fires()).toEqual([])
})

test('checks.fan-out.off turns the fan-out note off', async ($, on) => {
  engine(on, { config: { ...CONFIG, checks: { 'fan-out': { off: true } } } })
  expect((await $.classic.UserPromptSubmit({ prompt: '1. draft the post\n2. update the deck', source: 'user' })).additionalContext).toEqual(['from beneath'])
})

test('files named only in a leading system-reminder do not make a narrow ask multi-part', async ($, on) => {
  engine(on, { config: CONFIG })
  const lead = '<system-reminder>\nThe user opened the file /work/brain/drafts/plan.md in the IDE.\nNote: /work/brain/knowledge/INDEX.md was modified.\n</system-reminder>\n'
  expect((await $.classic.UserPromptSubmit({ prompt: `${lead}fix the typo in the title`, source: 'user' })).additionalContext).toEqual(['from beneath'])
})
