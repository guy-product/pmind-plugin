import { expect, test } from 'claude-code/testing'
import { nextId, pythons } from '../hooks/gates'
import { BRAIN, HOME, engine } from './world'

// The gate picker on first turn-on (gate-picker spec, Interface item 3): at session start and on
// each prompt the owner sends, the first unanswered gate from `gates.py next --json` comes to the
// model with its question from `gates.py ask-text <id>`. gates.py is stubbed here: the made-up disk
// holds the file and `run` answers the python calls.

const SCRIPT = `${BRAIN}/core/scripts/gates.py`
const HAS_SCRIPT = { [SCRIPT]: '# stub' }
const QUESTION = 'Send door: stops a chat post going out before you say yes. Example: a post to a team channel. Pick: on. On, off or later?'
const ok = (stdout: string) => ({ exitCode: 0, stdout })

/** gates.py answering `next` with `id` (or nothing), and the question for ask-text. */
const gates = (id: string | undefined, calls: string[][] = []) => (argv: string[]) => {
  calls.push(argv)
  if (argv[2] === 'next') return ok(id ? JSON.stringify({ id, name: 'Send door', state: 'unanswered' }) + '\n' : '')
  if (argv[2] === 'ask-text') return ok(`${QUESTION}\n`)
  return { exitCode: 2, stdout: '', stderr: 'unknown command' }
}

const picker = (ctx: readonly string[] | undefined) => (ctx ?? []).filter(c => c.startsWith('GATE PICKER'))

test('a gate returned: the context names it, says to ask that one question and wait, and to run gates.py set', async ($, on) => {
  const calls: string[][] = []
  const w = engine(on, { files: HAS_SCRIPT, run: gates('send-door', calls) })
  const start = picker((await $.classic.SessionStart({ source: 'startup' })).additionalContext)
  const prompt = picker((await $.classic.UserPromptSubmit({ prompt: 'what is open' })).additionalContext)
  for (const notes of [start, prompt]) {
    expect(notes).toHaveLength(1)
    const t = notes[0]!
    expect(t).toContain('before any other work, ask the person this one')
    expect(t).toContain('wait for on, off or later')
    expect(t).toContain(QUESTION)
    expect(t).toContain(`python3 ${SCRIPT} set send-door <on|off|later>`)
    expect(t).toContain(`python3 ${SCRIPT} next --json`)
    expect(t).toContain('Never ask more than one gate in one message')
  }
  expect(calls).toContainEqual(['python3', SCRIPT, 'next', '--json'])
  expect(calls).toContainEqual(['python3', SCRIPT, 'ask-text', 'send-door'])
  // `next` never asks for later gates here: those wait for /load.
  expect(calls.some(c => c.includes('--include-later'))).toBe(false)
  expect(w.fires().filter(f => f.check === 'gate-picker')).toHaveLength(2)
  expect(w.toasts).toEqual([])
})

test('no gate left: no context at start or on a prompt', async ($, on) => {
  const calls: string[][] = []
  engine(on, { files: HAS_SCRIPT, run: gates(undefined, calls) })
  expect(picker((await $.classic.SessionStart({ source: 'startup' })).additionalContext)).toEqual([])
  expect((await $.classic.UserPromptSubmit({ prompt: 'what is open' })).additionalContext).toEqual(['from beneath'])
  expect(calls.some(c => c[2] === 'ask-text')).toBe(false)
})

test('a subagent gets no gate: its prompt, its session start and its subagent start', async ($, on) => {
  const calls: string[][] = []
  engine(on, { files: HAS_SCRIPT, run: gates('send-door', calls) })
  expect((await $.classic.UserPromptSubmit({ prompt: 'brief from the parent', source: 'user', agent_id: 'a1' } as never)).additionalContext).toEqual(['from beneath'])
  expect(picker((await $.classic.SessionStart({ source: 'startup', agent_id: 'a1' } as never)).additionalContext)).toEqual([])
  expect(picker((await $.classic.SubagentStart({ agent_id: 'a1', agent_type: 'fix' } as never)).additionalContext)).toEqual([])
  // A machine turn (a hand-back) is not the owner's either.
  expect((await $.classic.UserPromptSubmit({ prompt: '<task-notification>done</task-notification>' })).additionalContext).toEqual(['from beneath'])
  expect(calls).toEqual([])
})

test('gates.py missing: no context, no python run, no throw', async ($, on) => {
  const calls: string[][] = []
  engine(on, { run: gates('send-door', calls) })
  expect(picker((await $.classic.SessionStart({ source: 'startup' })).additionalContext)).toEqual([])
  expect((await $.classic.UserPromptSubmit({ prompt: 'what is open' })).additionalContext).toEqual(['from beneath'])
  expect(calls).toEqual([])
})

for (const [name, run] of [
  ['python does not start', () => new Error('spawn python3 ENOENT')],
  ['gates.py exits non-zero', () => ({ exitCode: 1, stdout: '', stderr: 'Traceback' })],
  ['gates.py prints what is not JSON', () => ok('send-door\n')],
  ['ask-text fails', (a: string[]) => (a[2] === 'next' ? ok('{"id":"send-door"}') : { exitCode: 1, stdout: '' })],
] as const) {
  test(`${name}: no context, the session goes on`, async ($, on) => {
    engine(on, { files: HAS_SCRIPT, run: run as never })
    expect(picker((await $.classic.SessionStart({ source: 'startup' })).additionalContext)).toEqual([])
    expect((await $.classic.UserPromptSubmit({ prompt: 'what is open' })).additionalContext).toEqual(['from beneath'])
  })
}

test('the brain has no gates.py: the engine PM_BRAIN_ENGINE names', async ($, on) => {
  engine(on, { env: { PM_BRAIN_ENGINE: '/work/engine' }, files: { '/work/engine/scripts/gates.py': '# stub' }, run: gates('tool-writes') })
  expect(picker((await $.classic.SessionStart({ source: 'startup' })).additionalContext)[0]).toContain('/work/engine/scripts/gates.py set tool-writes')
})

test('the brain has no gates.py and no PM_BRAIN_ENGINE: the engine the install recorded', async ($, on) => {
  engine(on, {
    files: { [`${BRAIN}/.pm-brain/install.json`]: JSON.stringify({ engine: '/work/clone' }), '/work/clone/scripts/gates.py': '# stub' },
    run: gates('rule-locks'),
  })
  expect(picker((await $.classic.SessionStart({ source: 'startup' })).additionalContext)[0]).toContain('/work/clone/scripts/gates.py set rule-locks')
})

test('on Windows the py launcher goes first; the Store alias that is not python is passed over', async ($, on) => {
  expect(pythons(true)[0]).toBe('py')
  const calls: string[][] = []
  engine(on, {
    platform: 'windows',
    files: HAS_SCRIPT,
    run: argv => {
      if (argv[0] === 'py') return new Error('spawn py ENOENT')
      if (argv[0] === 'python') return { exitCode: 9009, stdout: '', stderr: 'Python was not found; run without arguments to install from the Microsoft Store' }
      return gates('send-door', calls)(argv)
    },
  })
  const t = picker((await $.classic.SessionStart({ source: 'startup' })).additionalContext)[0]
  expect(t).toContain(`python3 ${SCRIPT} set send-door`)
})

test('a session outside the home or brain folder gets no gate', async ($, on) => {
  const pointer = { [`${HOME}/.claude/pm-brain.json`]: JSON.stringify({ brainConfig: `${BRAIN}/brain.config.json` }) }
  engine(on, { files: { ...HAS_SCRIPT, ...pointer }, run: gates('send-door'), cwd: '/work/other' })
  expect(picker((await $.classic.SessionStart({ source: 'startup' })).additionalContext)).toEqual([])
})

test('nextId reads the id from an object, a list or a wrapped gate, and nothing else', () => {
  expect(nextId('{"id":"send-door"}')).toBe('send-door')
  expect(nextId('[{"id":"hard-blocks"}]')).toBe('hard-blocks')
  expect(nextId('{"gate":{"id":"save-check"}}')).toBe('save-check')
  for (const bad of ['', '\n', 'send-door', '{}', '{"id":"a b; rm"}', 'null', '[]']) expect(nextId(bad)).toBeUndefined()
})
