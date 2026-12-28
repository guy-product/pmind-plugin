import { expect, test } from 'claude-code/testing'
import { loadConfig, resetConfigCache } from '../brain-config'
import { acts } from '../scope'
import { fake } from './fake'

// Which session folders count as inside the brain, read through the config the way a mod reads it.
async function actsIn(cwd: string | null, o: { root?: string; session?: string; home?: string; platform?: string; scope?: string } = {}) {
  resetConfigCache()
  const home = o.home ?? '/home/you'
  const w = fake({ cwd, root: o.session ?? null, platform: o.platform ?? 'linux', env: { HOME: home, USERPROFILE: home, PM_BRAIN_CONFIG: '/cfg/brain.config.json' } })
  w.files.set('/cfg/brain.config.json', JSON.stringify({ brainRoot: o.root ?? '/home/you/brain', ...(o.scope ? { scope: o.scope } : {}) }))
  if (o.platform === 'windows') w.files.set('C:/cfg/brain.config.json', w.files.get('/cfg/brain.config.json')!)
  const l = await loadConfig(w.$)
  expect(l).toBeDefined()
  return acts(l!)
}

test('inside: the brain root, a folder in it, and the home folder itself', async () => {
  for (const cwd of ['/home/you/brain', '/home/you/brain/', '/home/you/brain/notes/a', '/home/you', '/home/you/']) expect([cwd, await actsIn(cwd)]).toEqual([cwd, true])
})

test('outside: any other folder, one below home too, and an unknown one', async () => {
  for (const cwd of ['/work/x', '/home/you/other', '/home/you/brain-copy', '/home', '/', null]) expect([cwd, await actsIn(cwd)]).toEqual([cwd, false])
})

test('a shell cd changes nothing: the folder the session started in decides', async () => {
  for (const session of ['/home/you', '/home/you/brain']) expect([session, await actsIn('/home/you/Documents/x', { session })]).toEqual([session, true])
  for (const cwd of ['/home/you', '/home/you/brain']) expect([cwd, await actsIn(cwd, { session: '/work/x' })]).toEqual([cwd, false])
})

test('scope global: inside everywhere', async () => {
  for (const cwd of ['/work/x', '/home/you/other', null]) expect(await actsIn(cwd, { scope: 'Global' })).toBe(true)
})

test('Windows: backslashes, Git Bash paths and letter case name one folder', async () => {
  const o = { root: 'E:\\repos\\brain', home: 'C:\\Users\\you', platform: 'windows' }
  for (const cwd of ['E:\\repos\\brain', '/e/repos/brain/notes', 'e:/Repos/BRAIN', 'c:\\users\\you', '/c/Users/you/']) expect([cwd, await actsIn(cwd, o)]).toEqual([cwd, true])
  for (const cwd of ['E:\\repos\\brain2', 'C:\\Users\\you\\code', '/d/repos/brain']) expect([cwd, await actsIn(cwd, o)]).toEqual([cwd, false])
})
