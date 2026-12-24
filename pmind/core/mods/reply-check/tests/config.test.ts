import { expect, test } from 'claude-code/testing'
import { settingsOf } from '../hooks/settings'
import { ticketIdRx } from '../hooks/shared/tickets'
import { sha256Hex } from '../hooks/shared/checks'
import { BRAIN, CONFIG, ROWS, mountBrain } from './fixture'

// Config lookup and scope (from the engine's reply-check 0.1.1 tests), and the config shapes.
const finish = (answer: string) => ({ answer, durationMs: 1, isAborted: false, turnId: 't', reason: 'answer' as const })
const ctx = (r: unknown): string => JSON.stringify((r as { additionalContext?: unknown }).additionalContext ?? [])

test('no config: nothing is checked and one hint is shown', async ($, on) => {
  const toasts: string[] = []
  on('env.get', () => ({ value: undefined }))
  on('session.cwd', () => ({ value: '/brain' }))
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ deny: 'ENOENT' }))
  on('ui.toast', (_, e) => (toasts.push(e.text), { value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  await $.turn.complete(finish('See `notes/x.md:3`.') as never)
  await $.turn.complete(finish('See `notes/y.md:4`.') as never)
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok', source: 'user' } as never))).not.toContain('REPLY-CHECK')
  expect(toasts.length).toBe(1)
  expect(toasts[0]).toContain('brain.config.json')
})

test('scope: a session outside the brain gets no notes unless scope is global', async ($, on) => {
  mountBrain(on, {}, { PM_BRAIN_CONFIG: `${BRAIN}/brain.config.json` }, '/elsewhere')
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  await $.turn.complete(finish('We decided it in `decisions/2026-01-02-pricing.md:14`.') as never)
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok', source: 'user' } as never))).not.toContain('REPLY-CHECK')
})

test('inside the brain the same reply is noted', async ($, on) => {
  mountBrain(on)
  on('ui.toast', () => ({ value: undefined }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  await $.turn.complete(finish('We decided it in `decisions/2026-01-02-pricing.md:14`.') as never)
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok', source: 'user' } as never))).toContain('line number')
})

test('ticketPrefixes: the projects and issues shape make_config writes reaches the checks as team keys', () => {
  const t = settingsOf({ ticketPrefixes: { projects: ['P-ABC-', 'P-XYZ-'], issues: ['ABC-', 'QRS-'] } }, [], '').tickets
  expect([...t.teamKeys].sort()).toEqual(['ABC', 'QRS', 'XYZ'])
  expect(t.projectPrefix).toBe('P')
  const rx = ticketIdRx(t)
  for (const id of ['ABC-12', 'P-XYZ-4', 'QRS-1', 'P-9']) expect(rx.test(id)).toBe(true)
  for (const id of ['UTF-8', 'ACM-12']) expect(rx.test(id)).toBe(false)
  expect(settingsOf({ ticketPrefixes: ['ABC'] }, [], '').tickets.teamKeys).toEqual(['ABC'])
  expect(settingsOf({}, [], '').tickets.teamKeys).toEqual([])
})

test('settings: owner, drafts folder and tool prefixes come from the config; defaults are empty', () => {
  const s = settingsOf(CONFIG, ROWS, '/b/')
  expect(s.owner).toBe('Robin')
  expect(s.brainRoot).toBe('/b')
  expect(s.ticketPrefix).toBe('mcp__claude_ai_Linear__')
  const d = settingsOf({}, [], '')
  expect(d.owner).toBe('the owner')
  expect(d.draftsDir).toBe('drafts')
  expect(d.tickets.teamKeys).toEqual([])
})

const stop = async ($: any, answer: string) =>
  (await $.classic.Stop({ hook_event_name: 'Stop', stop_hook_active: false, session_id: 's', transcript_path: '/t', cwd: BRAIN, last_assistant_message: answer })) as { block?: string }
const engine = (on: any, toasts: string[] = []) => {
  on('ui.toast', (_: unknown, e: { text: string }) => (toasts.push(e.text), { value: undefined }))
  on('turn.complete', (_: unknown, e: { answer: string }) => ({ text: e.answer }))
  on('classic.UserPromptSubmit', () => ({}))
  on('classic.Stop', () => ({}))
  on('tool.call', () => ({ result: { ok: true } }))
  return toasts
}
/** checks.json with only the rows `keep` picks, each through `change`. */
const checksWith = (keep: (id: string) => boolean, change: (r: any) => any = r => r) => JSON.stringify({ version: 1, checks: ROWS.filter(r => keep(r.id)).map(change) })
const BARE = '## Done\n\nPushed `x` to OPS-799 next.'

test('bare-ticket-id: no row, or a row its whenConfig turns off, checks nothing', async ($, on) => {
  mountBrain(on, { [`${BRAIN}/checks.json`]: checksWith(id => id === 'line-cite') })
  engine(on)
  await $.classic.UserPromptSubmit({ prompt: 'fix the pane' })
  expect((await stop($, BARE)).block).toBeUndefined()
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok' }))).not.toContain('OPS-799')
})

test('the word code checks honour whenConfig like every other row', async ($, on) => {
  const gated = checksWith(id => ['bare-ticket-id', 'memory-name'].includes(id), r => ({ ...r, whenConfig: { 'writing.emoji': ['never set'] } }))
  mountBrain(on, { [`${BRAIN}/checks.json`]: gated, '/Users/you/.claude/projects/-Users-you/memory/one-yes-covers-the-batch.md': 'x' })
  engine(on)
  await $.classic.UserPromptSubmit({ prompt: 'fix the pane' })
  expect((await stop($, `${BARE} Per one-yes-covers-the-batch.`)).block).toBeUndefined()
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok' }))).toBe('[]')
})

test('a block-tier code check whose row says warn never blocks: its note rides on the next prompt', async ($, on) => {
  mountBrain(on, { [`${BRAIN}/checks.json`]: checksWith(id => id === 'bare-ticket-id', r => ({ ...r, tiers: { reply: 'warn' } })) })
  engine(on)
  await $.classic.UserPromptSubmit({ prompt: "what's open" })
  expect((await stop($, '## Waiting on you\n\n1. Reply to Pat on the summary, OPS-799, PR #2417')).block).toBeUndefined()
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok' }))).toContain('Give the title instead of the id')
})

test('receiptsDir with Windows backslashes is an absolute path, not one under the brain', async ($, on) => {
  const text = 'Reminder emails ship for every booking this cycle, and teams can turn them off.'
  const files = mountBrain(on, {
    [`${BRAIN}/brain.config.json`]: JSON.stringify({ ...CONFIG, receiptsDir: 'C:\\Users\\you\\receipts' }),
    [`${BRAIN}/drafts/post.md`]: text,
  })
  files[`/Users/you/receipts/${await sha256Hex(text)}.json`] = JSON.stringify({ sha: await sha256Hex(text), file: 'drafts/post.md', kind: 'post', at: '2026-11-29T10:00:00Z', checks: {} })
  engine(on)
  await $.classic.UserPromptSubmit({ prompt: 'show me the post' })
  await $.tool.call({ tool: 'Read', file_path: `${BRAIN}/drafts/post.md` } as never)
  expect((await stop($, `## Post\n\n\`\`\`text\n${text}\n\`\`\``)).block).toBeUndefined()
})

test("memory-name reads the brain folder's own project memory too", async ($, on) => {
  mountBrain(on, {
    '/Users/you/.claude/projects/-Users-you/memory/one-yes-covers-the-batch.md': 'x',
    '/Users/you/.claude/projects/-Users-you-Projects-team-brain/memory/no-push-asks.md': 'x',
  })
  engine(on)
  await $.classic.UserPromptSubmit({ prompt: 'fix the pane' })
  await stop($, '## Done\n\nPer no-push-asks, I pushed `x`.')
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok' }))).toContain('a memory file name')
})

test('no recommendation-log row: an answered question owes no log note', async ($, on) => {
  mountBrain(on, { [`${BRAIN}/checks.json`]: checksWith(id => id === 'line-cite') })
  engine(on)
  await $.classic.UserPromptSubmit({ prompt: 'go' })
  await $.tool.call({ tool: 'AskUserQuestion', questions: [{ question: 'Which one?', options: [{ label: 'A: x' }, { label: 'B: y' }] }] } as never)
  await stop($, '## Done\n\nPicked `x`.')
  expect(ctx(await $.classic.UserPromptSubmit({ prompt: 'ok' }))).not.toContain('recommendation-log')
})

test('no checks.json: one hint says the checks are off and how to build it', async ($, on) => {
  const files = mountBrain(on)
  delete files[`${BRAIN}/checks.json`]
  const toasts = engine(on)
  await $.classic.UserPromptSubmit({ prompt: 'fix it' })
  await stop($, BARE)
  await $.classic.UserPromptSubmit({ prompt: 'fix it' })
  await stop($, BARE)
  expect(toasts).toHaveLength(1)
  expect(toasts[0]).toContain('checks.json')
  expect(toasts[0]).toContain('make_config.py')
})
