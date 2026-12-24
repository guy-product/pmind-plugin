import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import { CHECK, MOD, denyText } from '../hooks/register'
import { resetConfigCache } from '../hooks/shared/brain-config'

// A temp home and a brain under it: HOME and USERPROFILE both point at TEMP, so nothing reads or
// writes a real home. A plugin test has no disk; `files` is the disk.
const TEMP = '/tmp/mod-template-test/home'
const BRAIN = `${TEMP}/brain`
const RULE = 'rules/example.md § Example'
const key = (p: unknown) => String(p).replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')

function engine(on: On, config: Record<string, unknown> | null) {
  resetConfigCache()
  const files: Record<string, string> = {}
  if (config !== null) files[`${BRAIN}/brain.config.json`] = JSON.stringify(config)
  const toasts: string[] = []
  let ran = 0
  on('env.get', (_, e) => ({ value: e.name === 'HOME' || e.name === 'USERPROFILE' ? TEMP : undefined }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('session.info', () => ({ value: { platform: 'linux', isHosted: false } as never }))
  on('clock.now', () => ({ value: Date.UTC(2026, 10, 29, 10, 0, 0) }))
  on('fs.exists', (_, e) => ({ value: key(e.path) in files }))
  on('fs.read', (_, e) => {
    const t = files[key(e.path)]
    return t === undefined ? { deny: 'ENOENT' } : { value: t }
  })
  on('fs.write', (_, e) => {
    files[key(e.path)] = e.text
    return { value: undefined }
  })
  on('ui.toast', (_, e) => {
    toasts.push(e.text)
    return { value: undefined }
  })
  on('tool.call', () => (ran++, { result: { ok: true } }))
  return { files, toasts, ran: () => ran }
}

const write = (content: string) => ({ tool: 'Write', file_path: `${BRAIN}/notes/a.md`, content }) as any
const config = { brainRoot: '.', checks: { [CHECK]: { rule: RULE, words: ['forbidden'] } } }

test('a Write holding a configured word is denied, names its rule, and logs one fire in <brain>/.pm-brain/mod-fires', async ($, on) => {
  const w = engine(on, config)
  const r = await $.tool.call(write('this is Forbidden text'))
  expect(r.isError).toBe(true)
  expect(r.text).toContain(denyText('forbidden', RULE))
  expect(w.ran()).toBe(0)
  const log = w.files[`${BRAIN}/.pm-brain/mod-fires/2026-11.jsonl`]!.trim().split('\n').map(l => JSON.parse(l))
  expect(log).toHaveLength(1)
  expect(log[0]).toMatchObject({ mod: MOD, check: CHECK, answer: 'block', rule: RULE, platform: 'linux' })
})

test('a clean Write passes and logs nothing', async ($, on) => {
  const w = engine(on, config)
  const r = await $.tool.call(write('plain text'))
  expect(r.isError).not.toBe(true)
  expect(w.ran()).toBe(1)
  expect(Object.keys(w.files).some(k => k.includes('mod-fires'))).toBe(false)
})

test('no brain.config.json: the call passes and one hint is shown', async ($, on) => {
  const w = engine(on, null)
  const r = await $.tool.call(write('forbidden'))
  expect(r.isError).not.toBe(true)
  expect(w.ran()).toBe(1)
  expect(w.toasts).toHaveLength(1)
})
