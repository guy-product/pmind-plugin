import { expect, test } from 'claude-code/testing'
import { brainRootOf, loadConfig, pointerFiles, resetConfigCache } from '../brain-config'
import { fake, TEMP_HOME } from './fake'

// The make_config.py --register pointer: CLAUDE_CONFIG_DIR, an explicit PM_BRAIN_HOME, and the
// old ~/.claude place a pointer written before CLAUDE_CONFIG_DIR was read still sits in.
const BRAIN = '/tmp/pm-brain-test/brain'
const CFG = '/tmp/pm-brain-test/claude-cfg'
const OUTSIDE = '/tmp/pm-brain-test/elsewhere'
const pointer = (file: string) => JSON.stringify({ brainConfig: file })

function outside(env: Record<string, string> = {}) {
  resetConfigCache()
  const w = fake({ cwd: OUTSIDE, env })
  w.files.set(`${BRAIN}/brain.config.json`, JSON.stringify({ brainRoot: '.' }))
  return w
}

test('pointerFiles: CLAUDE_CONFIG_DIR first, then ~/.claude; PM_BRAIN_HOME wins over both', async () => {
  expect(await pointerFiles(outside().$, OUTSIDE, TEMP_HOME, false)).toEqual([`${TEMP_HOME}/.claude/pm-brain.json`])
  expect(await pointerFiles(outside({ CLAUDE_CONFIG_DIR: `${CFG}/` }).$, OUTSIDE, TEMP_HOME, false)).toEqual([
    `${CFG}/pm-brain.json`,
    `${TEMP_HOME}/.claude/pm-brain.json`,
  ])
  expect(await pointerFiles(outside({ CLAUDE_CONFIG_DIR: CFG, PM_BRAIN_HOME: '/tmp/given' }).$, OUTSIDE, TEMP_HOME, false)).toEqual([
    '/tmp/given/.claude/pm-brain.json',
    `${TEMP_HOME}/.claude/pm-brain.json`,
  ])
  // CLAUDE_CONFIG_DIR set to ~/.claude itself: listed once.
  expect(await pointerFiles(outside({ CLAUDE_CONFIG_DIR: `${TEMP_HOME}/.claude` }).$, OUTSIDE, TEMP_HOME, false)).toEqual([
    `${TEMP_HOME}/.claude/pm-brain.json`,
  ])
  // Windows: backslashes and a Git Bash path read as a drive path.
  expect(await pointerFiles(outside({ CLAUDE_CONFIG_DIR: 'D:\\cc' }).$, null, 'E:/profiles/x', true)).toEqual([
    'D:/cc/pm-brain.json',
    'E:/profiles/x/.claude/pm-brain.json',
  ])
  expect(await pointerFiles(outside({ CLAUDE_CONFIG_DIR: '/d/cc' }).$, null, 'E:/profiles/x', true)).toEqual([
    'D:/cc/pm-brain.json',
    'E:/profiles/x/.claude/pm-brain.json',
  ])
})

test('a pointer in CLAUDE_CONFIG_DIR finds the config from outside the brain', async () => {
  const w = outside({ CLAUDE_CONFIG_DIR: CFG })
  w.files.set(`${CFG}/pm-brain.json`, pointer(`${BRAIN}/brain.config.json`))
  const l = await loadConfig(w.$)
  expect(l?.file).toBe(`${BRAIN}/brain.config.json`)
  expect(l?.brainRoot).toBe(BRAIN)
})

test('CLAUDE_CONFIG_DIR set, pointer still in the old ~/.claude: it keeps working', async () => {
  const w = outside({ CLAUDE_CONFIG_DIR: CFG })
  w.files.set(`${TEMP_HOME}/.claude/pm-brain.json`, pointer(`${BRAIN}/brain.config.json`))
  expect((await loadConfig(w.$))?.file).toBe(`${BRAIN}/brain.config.json`)
})

test('the CLAUDE_CONFIG_DIR pointer wins over the old ~/.claude one', async () => {
  const w = outside({ CLAUDE_CONFIG_DIR: CFG })
  w.files.set('/tmp/pm-brain-test/other/brain.config.json', '{}')
  w.files.set(`${CFG}/pm-brain.json`, pointer(`${BRAIN}/brain.config.json`))
  w.files.set(`${TEMP_HOME}/.claude/pm-brain.json`, pointer('/tmp/pm-brain-test/other/brain.config.json'))
  expect((await loadConfig(w.$))?.file).toBe(`${BRAIN}/brain.config.json`)
})

test('a CLAUDE_CONFIG_DIR pointer to a missing file falls through to ~/.claude', async () => {
  const w = outside({ CLAUDE_CONFIG_DIR: CFG })
  w.files.set(`${CFG}/pm-brain.json`, pointer('/tmp/pm-brain-test/gone/brain.config.json'))
  w.files.set(`${TEMP_HOME}/.claude/pm-brain.json`, pointer(`${BRAIN}/brain.config.json`))
  expect((await loadConfig(w.$))?.file).toBe(`${BRAIN}/brain.config.json`)
})

test('PM_BRAIN_HOME: its .claude pointer is read, CLAUDE_CONFIG_DIR is not', async () => {
  const w = outside({ CLAUDE_CONFIG_DIR: CFG, PM_BRAIN_HOME: '/tmp/given' })
  w.files.set('/tmp/pm-brain-test/other/brain.config.json', '{}')
  w.files.set(`${CFG}/pm-brain.json`, pointer('/tmp/pm-brain-test/other/brain.config.json'))
  w.files.set('/tmp/given/.claude/pm-brain.json', pointer(`${BRAIN}/brain.config.json`))
  expect((await loadConfig(w.$))?.file).toBe(`${BRAIN}/brain.config.json`)
})

test('no pointer anywhere: no config', async () => {
  expect(await loadConfig(outside({ CLAUDE_CONFIG_DIR: CFG }).$)).toBe(undefined)
})

test('brainRootOf: on Windows a Git Bash /c/ brainRoot reads as C:/', () => {
  expect(brainRootOf({ config: { brainRoot: '/c/Users/me/brain' }, dir: 'C:/x' }, 'C:/Users/me', true)).toBe('C:/Users/me/brain')
  expect(brainRootOf({ config: { brainRoot: '/c/Users/me/brain' }, dir: '/x' }, '/home/me')).toBe('/c/Users/me/brain')
})
