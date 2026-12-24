import { expect, test } from 'claude-code/testing'
import { resetConfigCache } from '../brain-config'
import { home } from '../python'

// python.ts writes its error log under the same home folder every other check uses.
const at = async (platform: string, env: Record<string, string>) => {
  resetConfigCache() // the platform is read once per load
  try {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return await home({ env: { get: async (n: string) => env[n] }, session: { info: async () => ({ platform }) } } as any)
  } finally {
    resetConfigCache()
  }
}

test('home: USERPROFILE first on Windows, HOME first elsewhere, undefined with neither', async () => {
  expect(await at('windows', { HOME: 'D:/home', USERPROFILE: 'C:\\Users\\me' })).toBe('C:/Users/me')
  expect(await at('macos', { HOME: '/Users/me', USERPROFILE: '/other' })).toBe('/Users/me')
  expect(await at('macos', {})).toBeUndefined()
})
