import { expect, test } from 'claude-code/testing'
import { publishKind } from '../hooks/shared/artifacts'
import { publishRow } from '../hooks/publish'
import { BRAIN, engine } from './world'

// The publish check: the checks.json row artifact-publish (in: core/mods/context) asks on a first
// publish or a sharing change; a republish to a page that exists passes.

const ROW = {
  id: 'artifact-publish',
  tiers: { send: 'ask' },
  match: 'code',
  in: 'core/mods/context',
  message: 'a first publish or a sharing change of a page outside the chat',
  rule: 'AGENTS.md § Ask vs act',
  source: 't',
}
const checks = (row: Record<string, unknown> = ROW) => ({ [`${BRAIN}/checks.json`]: JSON.stringify({ version: 1, checks: [row] }) })

const PV = 'mcp__claude-artifacts__publish_version'
const PF = 'mcp__claude-artifacts__publish_files'

test('publishKind: a new page or a sharing change counts; a republish, edit or read does not', () => {
  expect(publishKind({ tool: PV, title: 'Plan', content: '<!DOCTYPE html>' })).toMatch(/^first publish: publish_version/)
  expect(publishKind({ tool: PF, title: 'Plan', files: [] })).toMatch(/^first publish: publish_files/)
  expect(publishKind({ tool: PV, slug: '', content: 'x' })).toMatch(/^first publish/)
  expect(publishKind({ tool: 'mcp__claude-artifacts__create_from_type', slug: 'type-1' })).toMatch(/^first publish: create_from_type/)
  expect(publishKind({ tool: PV, slug: 'abc', base_version: 'v1', content: 'x' })).toBeUndefined()
  expect(publishKind({ tool: PV, slug: 'abc', base_version: 'v1', content: 'x', shared_live: 'org' })).toBeUndefined()
  expect(publishKind({ tool: PF, slug: 'abc', base_version: 'v1', files: [] })).toBeUndefined()
  expect(publishKind({ tool: 'mcp__claude-artifacts__edit_version', slug: 'abc', base_version: 'v1', edits: [] })).toBeUndefined()
  for (const t of ['read_artifact', 'get_artifact', 'list_artifacts', 'pin_artifact', 'upload_asset', 'copy_file', 'reply_comment', 'delete_artifact'])
    expect(publishKind({ tool: `mcp__claude-artifacts__${t}`, slug: 'abc' })).toBeUndefined()
  expect(publishKind({ tool: 'mcp__claude-artifacts__share_artifact', slug: 'abc' })).toMatch(/^sharing change: share_artifact/)
  expect(publishKind({ tool: 'mcp__claude-artifacts__unshare', slug: 'abc' })).toMatch(/^sharing change/)
  expect(publishKind({ tool: 'mcp__claude-artifacts__set_visibility', slug: 'abc' })).toMatch(/^sharing change/)
  expect(publishKind({ tool: PV, slug: 'abc', base_version: 'v1', content: 'x', read: 'public' })).toBe('sharing change: publish_version sets read')
  // Republish asks only when the row says so.
  expect(publishKind({ tool: PV, slug: 'abc', content: 'x' }, { republish: true })).toBe('republish: publish_version to abc')
  // Not an artifacts server, or another tool: nothing.
  expect(publishKind({ tool: 'mcp__claude_ai_Slack__slack_send_message' })).toBeUndefined()
  expect(publishKind({ tool: 'mcp__other__publish_version' })).toBeUndefined()
  expect(publishKind({ tool: 'Write', file_path: '/x/publish_version' })).toBeUndefined()
  // The legacy Artifact tool keeps its rule: no action or publish asks.
  expect(publishKind({ tool: 'Artifact', file_path: '/work/page.html' })).toBe('publish: /work/page.html')
  expect(publishKind({ tool: 'Artifact', action: 'read', url: 'u' })).toBeUndefined()
})

test('publishRow: only an artifact-publish code row with a send tier whose in names the context mod', () => {
  expect(publishRow([ROW] as never)?.id).toBe('artifact-publish')
  expect(publishRow([{ ...ROW, in: 'core\\mods\\context' }] as never)?.id).toBe('artifact-publish')
  expect(publishRow([{ ...ROW, in: 'core/mods/gate' }] as never)).toBeUndefined()
  expect(publishRow([{ ...ROW, tiers: { ship: 'block' } }] as never)).toBeUndefined()
  expect(publishRow([{ ...ROW, id: 'other' }] as never)).toBeUndefined()
})

type Verdict = { decision?: string; reason?: string; [k: string]: unknown }

/** The context world plus the engine's permission step: each tool.check verdict is kept; every prompt says no. */
function world(on: Parameters<typeof engine>[0], o: Parameters<typeof engine>[1] = {}) {
  const w = engine(on, o)
  const verdicts: Verdict[] = []
  on('tool.check', async (_, e, next) => {
    const v = (await next(e)) as Verdict
    verdicts.push(v)
    return v as never
  })
  on('classic.PermissionRequest', () => ({ decision: { behavior: 'deny', message: 'not now' } }))
  return { ...w, verdicts, asks: () => verdicts.filter(v => v.decision === 'ask').map(v => String(v.reason ?? '')) }
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const call = ($: any, a: Record<string, unknown>) => $.tool.call(a) as Promise<{ isError?: boolean; text?: string; [k: string]: unknown }>
const NEW = { tool: PV, title: 'Plan', content: '<!DOCTYPE html>' }
const REPUB = { tool: PV, slug: 'abc', base_version: 'v1', content: 'x' }

test('a first publish asks with the row message and rule, and a no stops it; a republish passes', async ($, on) => {
  const w = world(on, { files: checks() })
  expect((await call($, NEW)).isError).toBe(true)
  expect(w.asks()).toEqual([expect.stringContaining('context [artifact-publish]: a first publish or a sharing change of a page outside the chat (first publish: publish_version with no slug makes a new page). Rule: AGENTS.md § Ask vs act.')])
  expect((await call($, REPUB)).isError).toBeUndefined()
  expect((await call($, { tool: PF, slug: 'abc', base_version: 'v1', files: [] })).isError).toBeUndefined()
  expect((await call($, { tool: PF, title: 'Plan', files: [] })).isError).toBe(true)
  expect(w.asks()).toHaveLength(2)
  const fires = w.fires()
  expect(fires).toHaveLength(2)
  expect(fires[0]).toMatchObject({ mod: 'context', check: 'artifact-publish', answer: 'ask', rule: 'AGENTS.md § Ask vs act' })
})

const NOTHING: [string, Parameters<typeof engine>[1]][] = [
  ['no checks.json', { files: {} }],
  ['a row for the gate', { files: checks({ ...ROW, in: 'core/mods/gate' }) }],
  ['checks.artifact-publish.off', { files: checks(), config: { brainRoot: '.', checks: { 'artifact-publish': { off: true } } } }],
  ['no brain.config.json', { files: checks(), config: null }],
]
for (const [name, o] of NOTHING)
  test(`${name}: a first publish runs with no ask`, async ($, on) => {
    const w = world(on, o)
    expect((await call($, NEW)).isError).toBeUndefined()
    expect(w.asks()).toHaveLength(0)
  })

test('send: block denies a first publish', async ($, on) => {
  const w = world(on, { files: checks({ ...ROW, tiers: { send: 'block' } }) })
  const denied = await call($, NEW)
  expect(denied.isError).toBe(true)
  expect(String(denied.text)).toContain('context [artifact-publish]')
  expect(w.asks()).toHaveLength(0)
  expect((await call($, REPUB)).isError).toBeUndefined()
})

test('send: warn runs a first publish and logs a warn', async ($, on) => {
  const w = world(on, { files: checks({ ...ROW, tiers: { send: 'warn' } }) })
  expect((await call($, NEW)).isError).toBeUndefined()
  expect(w.asks()).toHaveLength(0)
  expect(w.fires()[0]).toMatchObject({ check: 'artifact-publish', answer: 'warn' })
})

test('params.republish: true asks on a republish too', async ($, on) => {
  const w = world(on, { files: checks({ ...ROW, params: { republish: true } }) })
  expect((await call($, REPUB)).isError).toBe(true)
  expect(w.asks()[0]).toContain('republish: publish_version to abc')
})

test('config checks.artifact-publish.rule wins over the row rule', async ($, on) => {
  const w = world(on, { files: checks(), config: { brainRoot: '.', checks: { 'artifact-publish': { rule: 'rules/permissions.md § Pages' } } } })
  await call($, NEW)
  expect(w.asks()[0]).toContain('Rule: rules/permissions.md § Pages.')
})

test('params.republish: true: the ask does not say a republish needs no yes', async ($, on) => {
  const w = world(on, { files: checks({ ...ROW, params: { republish: true } }) })
  await call($, REPUB)
  expect(w.asks()[0]).not.toContain('needs no yes')
})
