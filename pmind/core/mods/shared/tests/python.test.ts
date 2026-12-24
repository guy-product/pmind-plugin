import { expect, test } from 'claude-code/testing'
import { appendText, errText, findPython, NoPythonError, PROBE, reportNoPython, resetPythonCache, runPython } from '../python'
import { fake, TEMP_HOME } from './fake'

// Store stubs and the WindowsApps folder are skipped, a missing python is loud, errText reads errors.
const PY = '/usr/bin/python3'
type R = { exitCode: number; stdout: string }

const pythons = (by: Record<string, R | 'missing'>) => (argv: string[]) => {
  const name = argv[0] === 'py' ? 'py' : argv[0]!
  if (argv.at(-1) === PROBE) {
    const r = by[name] ?? 'missing'
    if (r === 'missing') throw new Error('ENOENT')
    return r
  }
  return { exitCode: 0, stdout: `ran ${argv.slice(1).join(' ')}` }
}

test('a stub exiting 9009 and a WindowsApps path are skipped; the next python is used', async () => {
  resetPythonCache()
  const store = 'D:\\Apps\\Microsoft\\WindowsApps\\python3.exe\r\n'
  const w = fake({ run: pythons({ python: { exitCode: 9009, stdout: '' }, python3: { exitCode: 0, stdout: store } }) })
  let err: unknown
  try {
    await findPython(w.$)
  } catch (e) {
    err = e
  }
  expect(err instanceof NoPythonError).toBe(true)
  expect((err as Error).message).toContain('python: exit 9009 (Microsoft Store stub)')
  expect((err as Error).message).toContain('is under WindowsApps, skipped')
  expect((err as Error).message).toContain('py -3: did not start')
  resetPythonCache()
  const ok = fake({ run: pythons({ python: { exitCode: 9009, stdout: '' }, python3: { exitCode: 0, stdout: `${PY}\n` } }) })
  expect(await findPython(ok.$)).toBe(PY)
  const r = await runPython(ok.$, ['x.py', '--check'])
  expect(r.stdout).toBe('ran x.py --check')
  expect(ok.runs.at(-1)).toEqual([PY, 'x.py', '--check'])
})

test('the proved python is kept; a stub exit on a run forgets it', async () => {
  resetPythonCache()
  let stub = false
  const w = fake({
    run: argv => (argv.at(-1) === PROBE ? { exitCode: 0, stdout: PY } : stub ? { exitCode: 9009, stdout: '' } : { exitCode: 0, stdout: 'ok' }),
  })
  await runPython(w.$, ['a'])
  await runPython(w.$, ['b'])
  expect(w.runs.filter(r => r.at(-1) === PROBE)).toHaveLength(1)
  stub = true
  let threw = false
  try {
    await runPython(w.$, ['c'])
  } catch (e) {
    threw = e instanceof NoPythonError
  }
  expect(threw).toBe(true)
  stub = false
  await runPython(w.$, ['d'])
  expect(w.runs.filter(r => r.at(-1) === PROBE)).toHaveLength(2)
})

test('no python is loud: a transcript line, a toast, a line in errors.jsonl under the temp home', async () => {
  resetPythonCache()
  const w = fake({ run: pythons({}) })
  const err = new NoPythonError(['py -3: did not start (ENOENT)'])
  const text = await reportNoPython(w.$, 'reply-check', 'vocab check', err)
  expect(text).toBe('reply-check: vocab check did not run: no working python 3 (tried py -3: did not start (ENOENT)). Install Python 3 or the py launcher.')
  expect(w.logs).toEqual([text])
  expect(w.toasts).toEqual(['reply-check: no working python, vocab check did not run'])
  const line = JSON.parse(w.files.get(`${TEMP_HOME}/.claude/reply-check/errors.jsonl`)!.trim())
  expect(line).toEqual({ date: '2026-11-29T10:00:00.000Z', what: 'vocab check', error: err.message })
})

test('errText: messages, strings, JSON, cycles, an empty Error', () => {
  expect(errText(new Error('boom'))).toBe('boom')
  expect(errText('plain')).toBe('plain')
  expect(errText({ code: 'EACCES', path: '/x' })).toBe('{"code":"EACCES","path":"/x"}')
  expect(errText(undefined)).toBe('undefined')
  const cyc: Record<string, unknown> = {}
  cyc.self = cyc
  expect(errText(cyc)).toBe('object with keys self')
  expect(errText(new Error(''))).toBe('Error')
})

test('appendText never overwrites a file that is there but cannot be read', async () => {
  const w = fake()
  w.files.set('/x/errors.jsonl', 'old\n')
  w.$.fs.read = async () => {
    throw new Error('EBUSY')
  }
  expect(await appendText(w.$, '/x/errors.jsonl', 'new\n').then(() => 'wrote', () => 'refused')).toBe('refused')
  expect(w.files.get('/x/errors.jsonl')).toBe('old\n')
  await appendText(w.$, '/x/fresh.jsonl', 'new\n')
  expect(w.files.get('/x/fresh.jsonl')).toBe('new\n')
})
