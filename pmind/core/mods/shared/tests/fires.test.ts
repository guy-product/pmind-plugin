import { expect, test } from 'claude-code/testing'
import { fire, fireFile, firesDir } from '../fires'
import { checkRule, resetConfigCache } from '../brain-config'
import { fake, TEMP_HOME } from './fake'

const lines = (text: string | undefined) => (text ?? '').trim().split('\n').filter(Boolean).map(l => JSON.parse(l))

// A brain with a config, the session started in it. `fires` is the config's fires section.
const BRAIN = '/tmp/pm-brain-test/brain'
function inBrain(opts: Parameters<typeof fake>[0] = {}, fires?: unknown, brain = BRAIN) {
  const w = fake({ cwd: brain, ...opts })
  w.files.set(`${brain}/brain.config.json`, JSON.stringify(fires === undefined ? {} : { fires }))
  return w
}
const logs = (w: ReturnType<typeof fake>) => [...w.files.keys()].filter(k => k.endsWith('.jsonl'))

test('no fires.dir: two fires, one line each in <brain>/.pm-brain/mod-fires/<month>.jsonl', async () => {
  resetConfigCache()
  const w = inBrain({ env: { COMPUTERNAME: 'BOX-1' }, platform: 'windows' })
  expect(await fire(w.$, { mod: 'gate', check: 'git-history', answer: 'block', rule: 'rules/git.md § History' })).toBe(true)
  expect(await fire(w.$, { mod: 'reply-check', check: 'colorful', answer: 'warn' })).toBe(true)
  const file = `${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`
  expect(logs(w)).toEqual([file])
  const got = lines(w.files.get(file))
  expect(got).toHaveLength(2)
  expect(got[0]).toEqual({
    date: '2026-11-29T10:00:00.000Z', machine: 'BOX-1', platform: 'windows',
    mod: 'gate', check: 'git-history', answer: 'block', rule: 'rules/git.md § History', session: 'session-1',
  })
  expect(got[1].check).toBe('colorful')
  expect('rule' in got[1]).toBe(false)
})

test('config fires.dir: relative from the brain root, ~/ from home, absolute as is', async () => {
  resetConfigCache()
  const rel = inBrain({}, { dir: 'logs/fires' })
  await fire(rel.$, { mod: 'gate', check: 'x', answer: 'warn' })
  expect(logs(rel)).toEqual([`${BRAIN}/logs/fires/2026-11.jsonl`])
  resetConfigCache()
  const home = inBrain({}, { dir: '~/.claude/mod-fires' })
  await fire(home.$, { mod: 'gate', check: 'x', answer: 'warn' })
  expect(logs(home)).toEqual([`${TEMP_HOME}/.claude/mod-fires/2026-11.jsonl`])
  resetConfigCache()
  const abs = inBrain({}, { dir: '/var/fires/' })
  await fire(abs.$, { mod: 'gate', check: 'x', answer: 'warn' })
  expect(logs(abs)).toEqual(['/var/fires/2026-11.jsonl'])
  resetConfigCache()
  const blank = inBrain({}, { dir: '  ' })
  await fire(blank.$, { mod: 'gate', check: 'x', answer: 'warn' })
  expect(logs(blank)).toEqual([`${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`])
})

test('firesDir matches ship.py resolve_fires; config brainRoot moves the default', () => {
  expect(firesDir({ config: {}, brainRoot: '/b', home: '/h' })).toBe('/b/.pm-brain/mod-fires')
  expect(firesDir({ config: { fires: { dir: '.pm-brain/mod-fires' } }, brainRoot: '/b', home: '/h' })).toBe('/b/.pm-brain/mod-fires')
  expect(firesDir({ config: { fires: { dir: '~/x' } }, brainRoot: '/b', home: '' })).toBe(undefined)
  expect(firesDir({ config: { fires: { dir: 'C:\\logs\\f' } }, brainRoot: 'C:/b', home: 'C:/h', win: true })).toBe('C:/logs/f')
  expect(firesDir({ config: { fires: 'odd' }, brainRoot: '/b', home: '/h' })).toBe('/b/.pm-brain/mod-fires')
})

test('no brain.config.json: no fire log, false', async () => {
  resetConfigCache()
  const w = fake({ cwd: '/tmp/elsewhere' })
  expect(await fire(w.$, { mod: 'gate', check: 'x', answer: 'block' })).toBe(false)
  expect(w.files.size).toBe(0)
})

test('month rollover: a fire on 1 December goes to a new file, November keeps its line', async () => {
  resetConfigCache()
  const w = inBrain({ now: Date.UTC(2026, 10, 30, 23, 59, 59) })
  await fire(w.$, { mod: 'context', check: 'loader', answer: 'allow' })
  w.now = Date.UTC(2026, 11, 1, 0, 0, 1)
  await fire(w.$, { mod: 'context', check: 'loader', answer: 'allow' })
  expect(lines(w.files.get(`${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`))).toHaveLength(1)
  expect(lines(w.files.get(`${BRAIN}/.pm-brain/mod-fires/2026-12.jsonl`))).toHaveLength(1)
  expect(fireFile('/h/f/', new Date(Date.UTC(2027, 0, 5)))).toBe('/h/f/2027-01.jsonl')
})

test('Windows: a C: brain and USERPROFILE for ~/; elsewhere HOME; no host gives the platform', async () => {
  resetConfigCache()
  const win = inBrain({ env: { HOME: '/tmp/other', USERPROFILE: 'C:\\tmp\\win-home' }, platform: 'windows' }, { dir: '~/fires' }, 'C:/brain')
  await fire(win.$, { mod: 'gate', check: 'x', answer: 'ask' })
  expect(logs(win)).toEqual(['C:/tmp/win-home/fires/2026-11.jsonl'])
  resetConfigCache()
  const mac = inBrain({ env: { HOME: '/tmp/mac-home', USERPROFILE: undefined }, platform: 'macos' }, { dir: '~/fires' })
  await fire(mac.$, { mod: 'gate', check: 'x', answer: 'ask' })
  expect(lines(mac.files.get('/tmp/mac-home/fires/2026-11.jsonl'))[0].machine).toBe('macos')
})

test('appends after a last line with no newline', async () => {
  resetConfigCache()
  const w = inBrain()
  const file = `${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`
  w.files.set(file, '{"old":1}')
  await fire(w.$, { mod: 'gate', check: 'x', answer: 'warn' })
  expect(w.files.get(file)!.split('\n')[0]).toBe('{"old":1}')
  expect(lines(w.files.get(file))).toHaveLength(2)
})

test('never throws: a failed write, no home for ~/, a bad answer each resolve false', async () => {
  resetConfigCache()
  const w = inBrain()
  w.failWrites = true
  expect(await fire(w.$, { mod: 'gate', check: 'x', answer: 'block' })).toBe(false)
  resetConfigCache()
  const none = inBrain({ env: { HOME: undefined, USERPROFILE: undefined } }, { dir: '~/fires' })
  expect(await fire(none.$, { mod: 'gate', check: 'x', answer: 'block' })).toBe(false)
  expect(logs(none)).toEqual([])
  expect(await fire(inBrain().$, { mod: 'gate', check: 'x', answer: 'maybe' as any })).toBe(false)
  const broken = { env: { get: () => { throw new Error('no env') } }, fs: {}, clock: {}, session: {} } as any
  expect(await fire(broken, { mod: 'gate', check: 'x', answer: 'warn' })).toBe(false)
})

test('parallel fires from one process are all kept', async () => {
  resetConfigCache()
  const w = inBrain()
  await Promise.all(Array.from({ length: 5 }, (_, i) => fire(w.$, { mod: 'gate', check: `c${i}`, answer: 'warn' })))
  expect(lines(w.files.get(`${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`)).map(l => l.check)).toEqual(['c0', 'c1', 'c2', 'c3', 'c4'])
})

test('checkRule reads checks.<id>.rule, undefined when missing or blank', () => {
  const config = { checks: { 'em-dash': { rule: 'CLAUDE.md § Writing' }, blank: { rule: ' ' } } }
  expect(checkRule(config, 'em-dash')).toBe('CLAUDE.md § Writing')
  expect(checkRule(config, 'blank')).toBe(undefined)
  expect(checkRule(config, 'none')).toBe(undefined)
  expect(checkRule(undefined, 'em-dash')).toBe(undefined)
})

test('another session writes between the read and the write: both lines stay', async () => {
  resetConfigCache()
  const w = inBrain()
  const file = `${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`
  for (const start of [undefined, '{"check":"first"}\n']) {
    if (start === undefined) w.files.delete(file)
    else w.files.set(file, start)
    const write = w.$.fs.write
    let other = true
    w.$.fs.write = async (p: string, ...rest: unknown[]) => {
      if (other) w.files.set(file, `${w.files.get(file) ?? ''}{"check":"other"}\n`)
      other = false
      return write(p, ...rest)
    }
    expect(await fire(w.$, { mod: 'gate', check: 'mine', answer: 'warn' })).toBe(true)
    w.$.fs.write = write
    expect(lines(w.files.get(file)).map(l => l.check)).toEqual([...(start ? ['first'] : []), 'other', 'mine'])
  }
})

test('a month past 3 MiB goes on in a second file', async () => {
  resetConfigCache()
  const w = inBrain()
  const file = `${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`
  const full = `${'x'.repeat(3 * 1024 * 1024)}\n`
  w.files.set(file, full)
  for (const check of ['a', 'b']) expect(await fire(w.$, { mod: 'gate', check, answer: 'warn' })).toBe(true)
  expect(w.files.get(file)).toBe(full)
  expect(lines(w.files.get(file.replace('.jsonl', '-2.jsonl'))).map(l => l.check)).toEqual(['a', 'b'])
})

test('a log that is there but cannot be read is not overwritten', async () => {
  resetConfigCache()
  const w = inBrain()
  const file = `${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`
  w.files.set(file, '{"old":1}\n')
  const read = w.$.fs.read
  w.$.fs.read = async (p: string) => {
    if (p === file) throw new Error('EBUSY')
    return read(p)
  }
  expect(await fire(w.$, { mod: 'gate', check: 'x', answer: 'warn' })).toBe(false)
  expect(w.files.get(file)).toBe('{"old":1}\n')
})
