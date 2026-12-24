import { expect, test } from 'claude-code/testing'
import { chain } from '../combine'

// chain() runs several modules' hooks on one event the way the engine runs separate plugins' hooks:
// in order, each with its own next and .catch. These hold the rules combine.ts names.

const realNext = () => {
  const seen: unknown[] = []
  const next = Object.assign(async (e: unknown) => (seen.push(e), { beneath: true }), {
    origin: { plugin: 'engine', tier: 'core' },
  })
  return { next, seen }
}

test('links run in order, each next runs the rest, the last reaches beneath', async () => {
  const { next, seen } = realNext()
  const order: string[] = []
  const r = await chain({ n: 0 }, next, [
    { run: async (e, n) => (order.push('a'), { ...(await n({ ...e, a: 1 })), a: true }) },
    { run: async (e, n) => (order.push('b'), { ...(await n({ ...e, b: 1 })), b: true }) },
  ])
  expect(order).toEqual(['a', 'b'])
  expect(seen).toEqual([{ n: 0, a: 1, b: 1 }])
  expect(r).toEqual({ beneath: true, b: true, a: true })
})

test('a link that answers without next ends the chain', async () => {
  const { next, seen } = realNext()
  let ranB = false
  const r = await chain({}, next, [{ run: () => ({ deny: 'no' }) }, { run: (e, n) => ((ranB = true), n(e)) }])
  expect(r).toEqual({ deny: 'no' })
  expect(ranB).toBe(false)
  expect(seen).toEqual([])
})

test('a link reads the engine fields (origin) through its next', async () => {
  const { next } = realNext()
  let origin: unknown
  await chain({}, next, [{ run: (e, n) => ((origin = n.origin), n(e)) }])
  expect(origin).toEqual({ plugin: 'engine', tier: 'core' })
})

test('a throwing link with a handler: the handler answers, with error and called', async () => {
  const { next } = realNext()
  const caught: { called?: boolean; message?: string }[] = []
  const before = await chain({}, next, [
    { run: () => { throw new Error('boom') }, onError: (e, n) => (caught.push({ called: n.called, message: n.error.message }), n.called ? n(e) : { deny: 'closed' }) },
  ])
  expect(before).toEqual({ deny: 'closed' })
  expect(caught).toEqual([{ called: false, message: 'boom' }])
  // After next ran, the handler's next replays what it settled to; nothing beneath runs again.
  const { next: next2, seen } = realNext()
  const after = await chain({}, next2, [
    { run: async (e, n) => { await n(e); throw new Error('late') }, onError: (e, n) => (n.called ? n(e) : { deny: 'closed' }) },
  ])
  expect(after).toEqual({ beneath: true })
  expect(seen).toHaveLength(1)
})

test('a throwing link with no handler is skipped: the rest of the chain still runs', async () => {
  const { next, seen } = realNext()
  const r = await chain({ x: 1 }, next, [{ run: () => { throw new Error('boom') } }, { run: (e, n) => n(e) }])
  expect(r).toEqual({ beneath: true })
  expect(seen).toEqual([{ x: 1 }])
})
