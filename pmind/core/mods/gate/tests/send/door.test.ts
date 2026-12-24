import { expect, test as base } from 'claude-code/testing'
import type { On } from 'claude-code'
import { test, FIXTURE, withFixture } from '../fixture'
import { sha256Hex } from '../../hooks/shared/checks'
import { gateStatus } from '../../hooks/status'
import * as status from '../../hooks/status'
import { WHEN } from '../../hooks/rule-locks/locks'
import { isChatSend } from '../../hooks/send/tools'
import { isTicketTool } from '../../hooks/send-door'
import { useConfig } from '../../hooks/data'
import { isSendVerb, kindOf, pageText, receiptReason } from '../../hooks/send/door'

useConfig(FIXTURE)

// The send door: write gates, ship.py receipts on sends, ticket
// writes and clipboard copies, the `send` rows of checks.json (tests/send-fixture.ts), and the fire
// log naming each lock by its row id. Chat uploads pass the door.

const HOME = '/Users/user'
const BRAIN = `${HOME}/Projects/team-brain`
const RECEIPTS = `${HOME}/.claude/deslop-receipts`
const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')

function world(on: On, opts: { answer?: 'allow' | 'deny'; cwd?: string } = {}) {
  const files = new Map<string, string>()
  const kids = (d: string) => {
    const out = new Map<string, 'file' | 'dir'>()
    for (const p of files.keys()) {
      if (!p.startsWith(`${d}/`)) continue
      const rest = p.slice(d.length + 1)
      const i = rest.indexOf('/')
      out.set(i < 0 ? rest : rest.slice(0, i), i < 0 ? 'file' : 'dir')
    }
    return out
  }
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) || kids(norm(e.path)).size > 0 }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => (files.set(norm(e.path), e.text), { value: undefined }))
  on('fs.list', (_, e) => ({ value: [...kids(norm(e.path))].map(([name, kind]) => ({ name, kind, size: 1, mtimeMs: 0 })) }) as never)
  on('session.id', () => ({ value: 's1' }))
  on('session.cwd', () => ({ value: opts.cwd ?? BRAIN }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('classic.PostToolUse', () => ({}))
  on('classic.UserPromptSubmit', () => ({}))
  const reasons: string[] = []
  on('tool.check', async (_, e, next) => {
    const v = (await next(e)) as { decision?: string; reason?: string }
    if (v?.decision === 'ask') reasons.push(v.reason ?? '')
    return v as never
  })
  let dialogs = 0
  on('classic.PermissionRequest', () => (dialogs++, { decision: { behavior: opts.answer ?? 'deny' } }))
  let ran = 0
  on('tool.call', () => (ran++, { result: { ok: true } }))
  const draft = async (rel: string, text: string, receipted = false) => {
    files.set(`${BRAIN}/${rel}`, text)
    if (receipted) {
      const sha = await sha256Hex(text)
      files.set(`${RECEIPTS}/${sha}.json`, JSON.stringify({ sha, file: rel, kind: 'post', at: '', checks: {} }))
    }
  }
  return { files, reasons, draft, ran: () => ran, dialogs: () => dialogs }
}

// A config with the chat open for writes (no never-write gate, no Slack lock rows), for the chat checks.
const OPEN_CHAT = {
  ...FIXTURE,
  writeGates: { ask: ['mcp__claude_ai_Linear__', 'mcp__claude_ai_Google_Sheets__', 'mcp__claude_ai_Google_Slides__'], deny: [] },
  locks: (FIXTURE.locks as Record<string, unknown>[]).filter(l => !/slack/i.test(String(l.tool ?? ''))),
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const chatTest = (name: string, fn: ($: any, on: On) => Promise<void>) =>
  base(name, async ($, on) => {
    const w = withFixture($, on, OPEN_CHAT)
    await fn(w.$, w.on)
  })

const POST = 'Time zones now show on every booking page for all customers.\nThe time zone comes from the calendar provider each night.\n'
const SEND = 'mcp__claude_ai_Slack__slack_send_message'
const DOCS = 'mcp__claude_ai_Claude_Docs__create'
const ISSUE = 'mcp__claude_ai_Linear__save_issue'

// write-deny ----------------------------------------------------------------------------------

test('write-deny: a send verb counts; a draft, a delete and a read do not', () => {
  expect(isSendVerb('mcp__claude_ai_Slack__slack_send_message', 'mcp__claude_ai_Slack__')).toBe(true)
  expect(isSendVerb('mcp__claude_ai_Slack__slack_send_message_draft', 'mcp__claude_ai_Slack__')).toBe(false)
  expect(isSendVerb('mcp__claude_ai_Slack__slack_delete_message', 'mcp__claude_ai_Slack__')).toBe(false)
  expect(isSendVerb('mcp__claude_ai_Slack__slack_read_channel', 'mcp__claude_ai_Slack__')).toBe(false)
})

test('write-deny: a chat send under writeGates.deny is denied with the rule', async ($, on) => {
  const eng = world(on)
  const r = await $.tool.call({ tool: SEND, channel_id: 'C1', message: 'hi' })
  expect(r.isError).toBe(true)
  expect(eng.ran()).toBe(0)
  const draft = await $.tool.call({ tool: 'mcp__claude_ai_Slack__slack_send_message_draft', channel_id: 'C1', message: 'hi' })
  expect(draft.isError).toBeUndefined()
})

// write-yes -----------------------------------------------------------------------------------

const SLIDES = 'mcp__claude_ai_Google_Slides__update_presentation'

test('write-yes: a Slides write asks until the session yes; the approved write is the yes', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  const first = await $.tool.call({ tool: SLIDES, presentationId: 'd1', requests: [] })
  expect(first.isError).toBeUndefined()
  expect(eng.reasons.filter(x => x.includes('send-door [write-yes]'))).toHaveLength(1)
  const second = await $.tool.call({ tool: SLIDES, presentationId: 'd1', requests: [{ a: 1 }] })
  expect(second.isError).toBeUndefined()
  expect(eng.reasons.filter(x => x.includes('send-door [write-yes]'))).toHaveLength(1)
  expect(eng.ran()).toBe(2)
})

test('write-yes: a refused Slides ask is no yes; the next write asks again', async ($, on) => {
  const eng = world(on)
  await $.tool.call({ tool: SLIDES, presentationId: 'd1', requests: [] })
  const r = await $.tool.call({ tool: SLIDES, presentationId: 'd1', requests: [] })
  expect(r.isError).toBe(true)
  expect(eng.reasons.filter(x => x.includes('write-yes'))).toHaveLength(2)
  expect(eng.ran()).toBe(0)
})

test("write-yes: Robin's prompt naming slides with a go word is the yes; a read never asks", async ($, on) => {
  const eng = world(on)
  expect((await $.tool.call({ tool: 'mcp__claude_ai_Google_Slides__read_presentation', presentationId: 'd1' })).isError).toBeUndefined()
  await $.classic.UserPromptSubmit({ prompt: 'yes, update the slides', source: 'user' } as never)
  const r = await $.tool.call({ tool: SLIDES, presentationId: 'd1', requests: [] })
  expect(r.isError).toBeUndefined()
  expect(eng.reasons.filter(x => x.includes('write-yes'))).toHaveLength(0)
  expect(eng.ran()).toBe(2)
})

test('write-yes: Sheets keeps its own lock ask and yes, not a second one', async ($, on) => {
  const eng = world(on)
  await $.tool.call({ tool: 'mcp__claude_ai_Google_Sheets__update_values', spreadsheetId: 's', values: [['x']] })
  expect(eng.reasons).toHaveLength(1)
  expect(eng.reasons[0]).not.toContain('write-yes')
})

// Docs tool writes: a page create or update under gate.docsPrefixes is a publish --------------------

const NOTION = 'mcp__claude_ai_Notion__'
const DOCS_CFG = {
  ...FIXTURE,
  writeGates: { ...(FIXTURE.writeGates as Record<string, unknown>), ask: [...strs((FIXTURE.writeGates as { ask: string[] }).ask), NOTION] },
  gate: { ...(FIXTURE.gate as Record<string, unknown>), docsPrefixes: [NOTION, 'mcp__atlassian__', 'mcp__claude_ai_Google_Drive__'] },
  // This owner writes to Notion: the fixture's never-write-Notion lock row is not theirs.
  locks: (FIXTURE.locks as Record<string, unknown>[]).filter(l => !/notion/i.test(String(l.tool ?? ''))),
}
function strs(v: unknown): string[] {
  return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : []
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const docsTest = (name: string, fn: ($: any, on: On) => Promise<void>) =>
  base(name, async ($, on) => {
    useConfig(DOCS_CFG)
    try {
      const w = withFixture($, on, DOCS_CFG)
      await fn(w.$, w.on)
    } finally {
      useConfig(FIXTURE)
    }
  })

docsTest('kindOf: a Notion, Confluence or Google Docs page create or update is a publish; reads, searches and deletes are not', async () => {
  expect(kindOf(`${NOTION}notion-create-pages`, {})).toBe('publish')
  expect(kindOf(`${NOTION}notion-update-page`, {})).toBe('publish')
  expect(kindOf(`${NOTION}notion-duplicate-page`, {})).toBe('publish')
  expect(kindOf(`${NOTION}notion-search`, {})).toBeUndefined()
  expect(kindOf(`${NOTION}notion-fetch`, {})).toBeUndefined()
  expect(kindOf(`${NOTION}notion-delete-pages`, {})).toBeUndefined()
  expect(kindOf('mcp__atlassian__createConfluencePage', {})).toBe('publish')
  expect(kindOf('mcp__atlassian__updateConfluencePage', {})).toBe('publish')
  expect(kindOf('mcp__atlassian__getConfluencePage', {})).toBeUndefined()
  expect(kindOf('mcp__claude_ai_Google_Drive__create_file', {})).toBe('publish')
  expect(kindOf('mcp__claude_ai_Google_Drive__update_file', {})).toBe('publish')
  expect(kindOf('mcp__claude_ai_Google_Drive__read_file_content', {})).toBeUndefined()
  expect(kindOf('mcp__claude_ai_Google_Drive__trash_file', {})).toBeUndefined()
})

test('kindOf: with no gate.docsPrefixes a docs tool write is no publish', () => {
  expect(kindOf(`${NOTION}notion-create-pages`, {})).toBeUndefined()
})

docsTest('docs publish: a Notion page of draft text with no ship receipt is denied; with one it asks the Notion yes', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  await eng.draft('drafts/2026-11-30-reminders/page.md', POST)
  const r = await $.tool.call({ tool: `${NOTION}notion-create-pages`, pages: [{ properties: { title: 'Reminders' }, content: POST }] })
  expect(r.isError).toBe(true)
  expect(String(r.text)).toContain('send-door [send-receipt]')
  expect(eng.ran()).toBe(0)
  await eng.draft('drafts/2026-11-30-reminders/page.md', POST, true)
  const ok = await $.tool.call({ tool: `${NOTION}notion-update-page`, page_id: 'p1', content: POST })
  expect(ok.isError).toBeUndefined()
  expect(eng.reasons.filter(x => x.includes('send-door [write-yes]'))).toHaveLength(1)
  expect(eng.ran()).toBe(1)
})

// Artifact publish: the meta scan ----------------------------------------------------------------

test('meta-scan: an Artifact publish of a page with reviewer residue is denied', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  eng.files.set(`${BRAIN}/site/page.html`, '<html><body><h1>Reminders</h1><p>TODO add the chart</p></body></html>')
  const r = await $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${BRAIN}/site/page.html` })
  expect(r.isError).toBe(true)
  expect(String(r.text)).toContain('send-door [meta-scan]')
  expect(eng.ran()).toBe(0)
})

test('meta-scan: a clean page publishes after the publish ask; a prototype folder is exempt', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  eng.files.set(`${BRAIN}/site/page.html`, '<html><body><h1>Reminders</h1><p>Every booking shows its time zone.</p></body></html>')
  eng.files.set(`${HOME}/Projects/acme-site/proto-reminders/index.html`, '<p>TODO wire the API</p>')
  expect((await $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${BRAIN}/site/page.html` })).isError).toBeUndefined()
  expect((await $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${HOME}/Projects/acme-site/proto-reminders/index.html` })).isError).toBeUndefined()
  expect(eng.ran()).toBe(2)
})

test('meta-scan: "draft", "previously" and "no longer" on a page warn, never deny', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  eng.files.set(`${BRAIN}/site/page.html`, '<html><body><p>The draft plan ships in May.</p><p>We no longer support CSV; previously it ran nightly.</p></body></html>')
  const r = await $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${BRAIN}/site/page.html` })
  expect(r.isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

const say = ($: { classic: { UserPromptSubmit: (e: never) => Promise<unknown> } }, prompt: string, extra: Record<string, unknown> = {}) =>
  $.classic.UserPromptSubmit({ prompt, source: 'user', ...extra } as never)
const WIP_PAGE = '<html><body><h1>Reminders</h1><p>WIP: every booking shows its time zone.</p></body></html>'

test('publish-anyway: a meta-scan deny names the pass; the owner saying it lets one publish through', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  eng.files.set(`${BRAIN}/site/page.html`, WIP_PAGE)
  const publish = () => $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${BRAIN}/site/page.html` })
  const first = await publish()
  expect(first.isError).toBe(true)
  expect(String(first.text)).toContain('send-door [meta-scan]')
  expect(String(first.text)).toContain('says "publish anyway" in their own message')
  await say($, 'it is fine, publish anyway')
  expect((await publish()).isError).toBeUndefined()
  // One call: the next publish is denied again.
  expect((await publish()).isError).toBe(true)
  expect(eng.ran()).toBe(1)
})

test('publish-anyway: a subagent, a machine prompt or a later prompt without it gives no pass', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  eng.files.set(`${BRAIN}/site/page.html`, WIP_PAGE)
  const publish = () => $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${BRAIN}/site/page.html` })
  await say($, 'publish anyway', { agent_id: 'a1' })
  expect((await publish()).isError).toBe(true)
  await say($, 'publish anyway', { source: 'system' })
  expect((await publish()).isError).toBe(true)
  await say($, 'send it anyway')
  await say($, 'what does the page say?')
  expect((await publish()).isError).toBe(true)
  expect(eng.ran()).toBe(0)
})

test('publish-anyway: other block rows still deny, and keep the pass unused', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  eng.files.set(`${BRAIN}/site/page.html`, '<html><body><p>WIP: reminders [NEED SPECIFIC: the date] go out.</p></body></html>')
  await say($, 'publish anyway')
  const r = await $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${BRAIN}/site/page.html` })
  expect(r.isError).toBe(true)
  expect(String(r.text)).not.toContain('publish anyway')
  eng.files.set(`${BRAIN}/site/page.html`, WIP_PAGE)
  expect((await $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${BRAIN}/site/page.html` })).isError).toBeUndefined()
  expect(eng.ran()).toBe(1)
})

test('pageText: scripts, styles, comments and tags out', () => {
  expect(pageText('<style>x{}</style><p>One</p><!-- TODO --><script>y()</script><p>Two</p>')).not.toMatch(/TODO|x\{\}|y\(\)/)
})

// send-receipt -----------------------------------------------------------------------------------

test('send-receipt: a send carrying draft text with no ship receipt is denied; with one it goes', async ($, on) => {
  const eng = world(on)
  await eng.draft('drafts/2026-11-29-reminders/post.md', POST)
  const r = await $.tool.call({ tool: DOCS, title: 'Reminders', content: POST })
  expect(r.isError).toBe(true)
  expect(String(r.text)).toContain('send-door [send-receipt]')
  expect(String(r.text)).toContain('drafts/2026-11-29-reminders/post.md has no ship receipt')
  await eng.draft('drafts/2026-11-29-reminders/post.md', POST, true)
  const ok = await $.tool.call({ tool: DOCS, title: 'Reminders', content: POST })
  expect(ok.isError).toBeUndefined()
})

test('send-receipt: an edit after the receipt voids it', async ($, on) => {
  const eng = world(on)
  await eng.draft('drafts/post.md', POST, true)
  const edited = `${POST}One more line written after the ship run.\n`
  eng.files.set(`${BRAIN}/drafts/post.md`, edited)
  const r = await $.tool.call({ tool: DOCS, title: 'Reminders', content: edited })
  expect(r.isError).toBe(true)
})

test('send-receipt: a clipboard copy of a draft with no receipt is denied; text in no draft passes', async ($, on) => {
  const eng = world(on, { cwd: BRAIN })
  await eng.draft('drafts/post.md', POST)
  const r = await $.tool.call({ tool: 'Bash', command: 'cat drafts/post.md | clip' })
  expect(r.isError).toBe(true)
  expect(String(r.text)).toContain('clipboard copy')
  const free = await $.tool.call({ tool: 'Bash', command: 'echo hello | clip' })
  expect(free.isError).toBeUndefined()
  const notCopy = await $.tool.call({ tool: 'Bash', command: 'cat drafts/post.md' })
  expect(notCopy.isError).toBeUndefined()
})

test('send-receipt: a ticket write naming a draft file with no receipt is denied', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  await eng.draft('drafts/ticket.md', POST)
  await $.classic.UserPromptSubmit({ prompt: 'make a ticket', source: 'user' } as never)
  const r = await $.tool.call({ tool: ISSUE, team: 'Bookings', title: 'Reminders', description: POST })
  expect(r.isError).toBe(true)
  expect(String(r.text)).toContain('ticket write')
})

test('send-receipt: text that differs from a draft only in case is not its shipped text', async ($, on) => {
  const eng = world(on)
  const text = POST.replace('Time zones', 'ACME zones')
  const send = async (content: string) => (await $.tool.call({ tool: DOCS, title: 'Reminders', content })).isError === true
  for (const receipted of [true, false]) {
    await eng.draft('drafts/post.md', text, receipted)
    expect([receipted, await send(text.replace('ACME', 'acme')), await send(text.toLowerCase())]).toEqual([receipted, true, true])
  }
  await eng.draft('drafts/post.md', text, true)
  expect(await send(text.split('\n')[0]!)).toBe(false)
})

test('receiptReason: a receipted text, one shared line, link lines and owner lines pass', () => {
  const d = { path: '/b/drafts/a.md', rel: 'drafts/a.md', receipted: false, lines: new Set(['Time zones now show on every booking page for all customers.', 'The time zone comes from the calendar provider each night.']), text: '' }
  expect(receiptReason(POST, true, [d], '')).toBeUndefined()
  expect(receiptReason(`${POST}A third long line nobody drafted at all.\n`, false, [d], '')).toBeDefined()
  expect(receiptReason('Time zones now show on every booking page for all customers.\nA second long line nobody drafted.\nA third long line nobody drafted.', false, [d], '')).toBeUndefined()
  expect(receiptReason(POST, false, [d], 'Time zones now show on every booking page for all customers.\nThe time zone comes from the calendar provider each night.')).toBeUndefined()
})

// The send rows ----------------------------------------------------------------------------------

test('placeholder: a ticket write holding [NEED SPECIFIC is denied', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  const r = await $.tool.call({ tool: ISSUE, id: 'ENG-1', title: 'Reminders [NEED SPECIFIC: which page]' })
  expect(r.isError).toBe(true)
  expect(String(r.text)).toContain('send-door [placeholder]')
  expect(eng.ran()).toBe(0)
})

test('ticket-bullet: a "- " bullet in ticket text is denied; "* " and a "- [ ]" box pass', async ($, on) => {
  const eng = world(on, { answer: 'allow' })
  await $.tool.call({ tool: 'mcp__claude_ai_Linear__get_issue', id: 'ENG-1' })
  const bad = await $.tool.call({ tool: ISSUE, id: 'ENG-1', patch: [{ old_string: 'a', new_string: '- Show the owner' }] })
  expect(bad.isError).toBe(true)
  expect(String(bad.text)).toContain('send-door [ticket-bullet]')
  const good = await $.tool.call({ tool: ISSUE, id: 'ENG-1', patch: [{ old_string: 'a', new_string: '* Show the owner\n- [ ] check it' }] })
  expect(good.isError).toBeUndefined()
})

test('em-dash: an em dash in ticket text is denied, after bold, code or a full stop too', async ($, on) => {
  world(on, { answer: 'allow' })
  for (const title of ['Reminders \u2014 every page', '**Reminders** \u2014 every page', '`remind()` \u2014 every page', 'Reminders. \u2014 every page']) {
    const r = await $.tool.call({ tool: ISSUE, id: 'ENG-1', title })
    expect([title, r.isError]).toEqual([title, true])
    expect(String(r.text)).toContain('send-door [em-dash]')
  }
})

chatTest('slack-format: a broadcast, a here link, and a pipe table ask; a clean post goes', async ($, on) => {
  const eng = world(on)
  for (const message of ['<!here> reminders are live', 'see [here](https://x.y)', '| a | b |\n| --- | --- |\n| 1 | 2 |']) {
    const r = await $.tool.call({ tool: SEND, channel_id: 'C1', message })
    expect(r.isError).toBe(true)
  }
  expect(eng.reasons.every(x => x.includes('send-door [slack-format]'))).toBe(true)
  expect(eng.reasons).toHaveLength(3)
  const ok = await $.tool.call({ tool: SEND, channel_id: 'C1', message: 'Review at 16:00 to 17:00' })
  expect(ok.isError).toBeUndefined()
  // A rule line with no pipe row above is no table.
  expect((await $.tool.call({ tool: SEND, channel_id: 'C1', message: 'x\n--- | ---' })).isError).toBeUndefined()
})

// chat uploads ------------------------------------------------------------------------------------

chatTest('chat uploads: the door has no one-post check, so a second upload in a turn reaches the engine', async ($, on) => {
  const eng = world(on)
  const up = 'mcp__claude_ai_Slack__slack_complete_file_upload'
  expect((await $.tool.call({ tool: up, files: [{ id: 'F1' }], channel_id: 'C1' })).deny).toBeUndefined()
  expect((await $.tool.call({ tool: up, files: [{ id: 'F2' }], channel_id: 'C1' })).deny).toBeUndefined()
  expect((await $.tool.call({ tool: 'mcp__claude_ai_Slack__slack_get_file_upload_url', filename: 'a.zip' })).deny).toBeUndefined()
  expect(eng.ran()).toBe(3)
})

// Kinds, fires, status, no message after a Write ---------------------------------------------------

test('kindOf: chat, ticket, publish and clipboard; reads and other tools are none', () => {
  expect(kindOf(SEND, {})).toBe('chat')
  expect(kindOf(ISSUE, {})).toBe('ticket')
  expect(kindOf('mcp__claude_ai_Linear__get_issue', {})).toBeUndefined()
  expect(kindOf('mcp__claude_ai_Linear__delete_comment', {})).toBeUndefined()
  expect(kindOf('Artifact', { action: 'publish' })).toBe('publish')
  expect(kindOf('Artifact', { action: 'delete' })).toBeUndefined()
  expect(kindOf(DOCS, {})).toBe('publish')
  expect(kindOf('Bash', { command: 'pbcopy < drafts/a.md' })).toBe('clipboard')
  expect(kindOf('Bash', { command: 'git clip-path' })).toBeUndefined()
})

test('fires: a lock deny logs its row id, not its rule path', async ($, on) => {
  const eng = world(on)
  await $.tool.call({ tool: SEND, channel_id: 'C1', message: 'hi' })
  const log = [...eng.files.entries()].find(([p]) => p.includes('/.claude/mod-fires/'))?.[1] ?? ''
  const checks = log.trim().split('\n').filter(Boolean).map(l => JSON.parse(l).check)
  expect(checks).toContain('slack-send')
  expect(checks.some((c: string) => c.includes('§'))).toBe(false)
})

test('status: every gate check is on with the fixture config', () => {
  const off = gateStatus(FIXTURE as Record<string, unknown>).filter(s => !s.on)
  // The fixture's one row marked `code` with no check behind it never runs, and says so.
  expect(off.map(s => `${s.id}: ${s.missing.join(', ')}`)).toEqual(['windows-data-tool: locks.windows-data-tool.code'])
})

test('status: a check whose keys are missing is off, naming them', () => {
  const s = gateStatus({ ...(FIXTURE as Record<string, unknown>), gate: {} })
  expect(s.find(x => x.id === 'eng-gh')).toMatchObject({ on: false, missing: ['gate.engRepos'] })
})

test('no message after a Write: the send door adds nothing on PostToolUse', async ($, on) => {
  world(on)
  const r = (await $.classic.PostToolUse({ tool_name: 'Write', tool_input: { file_path: `${BRAIN}/drafts/x.md`, content: 'x' }, tool_response: 'ok', tool_use_id: 'w1' } as never)) as { additionalContext?: unknown; block?: unknown }
  expect(r.additionalContext).toBeUndefined()
  expect(r.block).toBeUndefined()
})

test('send-receipt: a file with a draft\'s name in another folder is not the draft; the draft is found by any path to it', async ($, on) => {
  const eng = world(on, { cwd: `${BRAIN}/other` })
  await eng.draft('drafts/2026-12-01-plan/README.md', POST)
  const run = async (command: string) => (await $.tool.call({ tool: 'Bash', command })).isError === true
  for (const c of ['cat docs/README.md | pbcopy', 'cat README.md | clip', 'cd docs && cat README.md | clip']) expect([c, await run(c)]).toEqual([c, false])
  for (const c of [
    `cat ${BRAIN}/drafts/2026-12-01-plan/README.md | pbcopy`,
    `cd ${BRAIN}/drafts/2026-12-01-plan && cat README.md | pbcopy`,
    `(cd ${BRAIN}/drafts && pbcopy < ./2026-12-01-plan/README.md)`,
    'cat ~/Projects/team-brain/drafts/2026-12-01-plan/README.md | pbcopy',
    `powershell.exe -NoProfile -Command 'Get-Content -Path ${BRAIN}/drafts/2026-12-01-plan/README.md -Raw | Set-Clipboard'`,
    'cat "$B/drafts/2026-12-01-plan/README.md" | pbcopy',
  ]) expect([c, await run(c)]).toEqual([c, true])
})

test('kindOf: a clipboard copy by a quoted Set-Clipboard, a tool with its folder, or /dev/clipboard', () => {
  for (const command of ['powershell.exe -NoProfile -Command "Get-Content a.md -Raw | Set-Clipboard"', "pwsh -c 'Set-Clipboard -Path a.md'", 'cat a.md > /dev/clipboard', 'cat a.md | /usr/bin/pbcopy', 'cat a.md | C:/Windows/System32/clip.exe'])
    expect([command, kindOf('Bash', { command })]).toEqual([command, 'clipboard'])
  for (const command of ['cat clip/a.md', 'ls /usr/bin/pbcopy-old', 'cat /dev/clipboard']) expect([command, kindOf('Bash', { command })]).toEqual([command, undefined])
})

// Clipboard copies by command word ----------------------------------------------------------------

const F = 'drafts/post.md'
// Each command run through the door with the draft in place: true when it is denied.
const heldTest = (name: string, tool: string, receipted: boolean, want: boolean, commands: string[]) =>
  test(name, async ($, on) => {
    const eng = world(on, { cwd: BRAIN })
    await eng.draft(F, POST, receipted)
    const got: [string, boolean][] = []
    for (const command of commands) got.push([command, (await $.tool.call({ tool, command })).isError === true])
    expect(got).toEqual(commands.map(c => [c, want]))
  })

const KEYWORD_COPIES = [
  `if command -v pbcopy; then pbcopy < ${F}; fi`,
  `for f in 1; do clip < ${F}; done`,
  `if false; then :; else clip < ${F}; fi`,
  `LANG=en_US.UTF-8 pbcopy < ${F}`,
  `A="x" B=2 clip < ${F}`,
  `if true; then LANG=C pbcopy < ${F}; fi`,
  `env LANG=C pbcopy < ${F}`,
  `{ clip < ${F}; }`,
]
const NESTED_COPIES = [
  `powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Content ${F} | Set-Clipboard"`,
  `powershell -ExecutionPolicy Bypass "Set-Clipboard -Path ${F}"`,
  `powershell "Set-Clipboard -Path ${F}"`,
  `pwsh -NoProfile -w hidden -c "Get-Content ${F} | Set-Clipboard"`,
  `bash -lc "pbcopy < ${F}"`,
  `bash -c "LANG=C pbcopy < ${F}"`,
  `sh -c 'bash -lc "clip < ${F}"'`,
  `cmd.exe //c "type ${F} | clip"`,
  `cmd //c "clip < ${F}"`,
  `cat ${F} | powershell -NoProfile -Command '$input | Set-Clipboard'`,
  `cat ${F} | bash -c 'clip'`,
  `bash -c 'clip' < ${F}`,
  `cd drafts && bash -c "clip < ../${F}"`,
  `echo "$(LANG=C clip < ${F})"`,
]
const PS_COPIES = [
  `if (Test-Path ${F}) { Set-Clipboard -Value (Get-Content ${F} -Raw) }`,
  `if (Test-Path ${F}) {Set-Clipboard -Value (Get-Content ${F} -Raw)}`,
  `if (Test-Path ${F}) { Get-Content ${F} -Raw | Set-Clipboard }`,
  `try { Set-Clipboard (Get-Content ${F} -Raw) } catch { }`,
  `cmd /c "clip < ${F}"`,
  // Quotes that Bash reads another way.
  `Write-Host "a \`"b"; Get-Content ${F} | Set-Clipboard`,
  `<# don't #> Get-Content ${F} | Set-Clipboard`,
  `Get-Content ${F} | C:\\Windows\\System32\\clip.exe`,
]
for (const [what, receipted] of [['with no receipt is held', false], ['with a receipt passes', true]] as const) {
  heldTest(`clipboard: a copy after a keyword, a variable or a brace ${what}`, 'Bash', receipted, !receipted, KEYWORD_COPIES)
  heldTest(`clipboard: a copy inside a nested shell ${what}`, 'Bash', receipted, !receipted, NESTED_COPIES)
  heldTest(`clipboard: a PowerShell copy in a block, a cmd or past odd quotes ${what}`, 'PowerShell', receipted, !receipted, PS_COPIES)
}

heldTest('clipboard: other forms of a copy stay held', 'Bash', false, true, [
  `cat ${F} | clip`,
  `cat ${F} > /dev/clipboard`,
  `(cat ${F}; echo) | clip`,
  `eval "cat ${F} | clip"`,
  `echo "cat ${F} | clip" | bash`,
  `bash <<'EOF'\ncat ${F} | clip\nEOF\ncat ${F}`,
  `xclip -selection clipboard ${F}`,
  `xclip -selection clipboard < ${F}`,
  `xclip -noutf8 < ${F}`,
  `xsel -b -i < ${F}`,
  `cat ${F} | xclip -sel c`,
  `xclip -o > x.txt; xclip < ${F}`,
])

const DEVICE_COPIES = [
  `cat ${F} > /dev/clipboard`,
  `cat ${F} >| /dev/clipboard`,
  `cat ${F} >> "/dev/clipboard"`,
  `cat ${F} | tee /dev/clipboard`,
  `cat ${F} | /usr/bin/tee.exe -a x.txt '/dev/clipboard' > /dev/null`,
  `tee /dev/clipboard < ${F}`,
  `cp ${F} /dev/clipboard`,
  `/bin/cp -f -- ${F} /dev/clipboard`,
  `cd drafts && cp post.md /dev/clipboard`,
  `dd if=${F} of=/dev/clipboard`,
  `bash -c "cp ${F} /dev/clipboard"`,
  `su me -c "cat ${F} | tee /dev/clipboard"`,
  `su me -c "cp ${F} /dev/clipboard"`,
  `find ${F} -exec cp {} /dev/clipboard \\;`,
]
heldTest('clipboard: a write to /dev/clipboard with no receipt is held', 'Bash', false, true, DEVICE_COPIES)
heldTest('clipboard: a write to /dev/clipboard with a receipt passes', 'Bash', true, false, DEVICE_COPIES)
heldTest('clipboard: reading /dev/clipboard, or only naming it, is no copy', 'Bash', false, false, [
  `cat /dev/clipboard | diff - ${F}`,
  `diff /dev/clipboard ${F}`,
  `cp /dev/clipboard x.txt; cat ${F}`,
  `tee x.txt < /dev/clipboard; cat ${F}`,
  `dd if=/dev/clipboard of=x.txt; cat ${F}`,
  `bash -c "cp /dev/clipboard x.txt; cat ${F}"`,
  `su me -c "cp /dev/clipboard x.txt; cat ${F}"`,
  `echo cp ${F} /dev/clipboard`,
  `git commit -m "tee /dev/clipboard is a copy" -- ${F}`,
  `cp ${F} dev/clipboard`,
])

heldTest('clipboard: reading the clipboard is no copy', 'Bash', false, false, [
  `xclip -selection clipboard -o > ${F}`,
  `xclip -selection clipboard -o | diff - ${F}`,
  `xclip -o > x.txt; cat ${F}`,
  `xclip -out | diff - ${F}`,
  `xsel -bo | diff - ${F}`,
  `xsel -b -o | diff - ${F}`,
  `xsel --output | diff - ${F}`,
  `echo "$(xclip -o)" | diff - ${F}`,
  `bash -c "xclip -o | diff - ${F}"`,
])

heldTest('clipboard: a clipboard tool only named is no copy', 'Bash', false, false, [
  `echo then clip < ${F}`,
  `awk 'BEGIN { clip }' ${F}`,
  `echo {clip,${F}}`,
  `echo \${clip} ${F}`,
  `command -v clip && cat ${F}`,
  `git commit -m "clip the long lines" -- ${F}`,
  `bash -lc 'cat ${F}'`,
  `powershell -ExecutionPolicy Bypass -Command "Get-Content ${F}"`,
])

// A draft written and copied in one command ---------------------------------------------------------

test('clipboard: a receipted draft written and then copied in one command is held, with the reason', async ($, on) => {
  const eng = world(on, { cwd: BRAIN })
  await eng.draft(F, POST, true)
  for (const [tool, commands] of [
    ['Bash', [
      `sed -i s/shows/hides/ ${F} && cat ${F} | clip`,
      `sed -E --in-place s/shows/hides/ '${F}'; clip < ${F}`,
      `perl -pi -e s/two/five/ ${F}; clip < ${F}`,
      `npx prettier --write ${F} && clip < ${F}`,
      `py -3 core/scripts/deslop.py --write ${F} && clip < ${F}`,
      `cat > "${F}" <<'EOF'\nnew\nEOF\nclip < ${F}`,
      `cat > ${F} <<'EOF'\nnew\nEOF\nclip < ${F}`,
      `echo more >> ${F}; clip < ${F}`,
      `cp x.txt "${F}"; clip < ${F}`,
      `cp x/post.md drafts/; clip < ${F}`,
      `echo hi | tee '${F}'; clip < ${F}`,
      `cd drafts && sed -i s/a/b/ post.md && clip < post.md`,
      `sed -i s/a/b/ "$B/${F}"; clip < "$B/${F}"`,
      `bash -c "sed -i s/a/b/ ${F}; clip < ${F}"`,
      `sed -i s/a/b/ ${F}; t="$(cat ${F})"; echo "$t" | clip`,
    ]],
    ['PowerShell', [
      `Set-Content '${F}' 'new'; Get-Content ${F} | scb`,
      `Set-Content -Value 'new' -Path '${F}'; Get-Content ${F} | scb`,
      `Set-Content ${F} "it's new"; Set-Clipboard (Get-Content ${F} -Raw)`,
      `Copy-Item x.txt '${F}'; Get-Content ${F} | scb`,
    ]],
  ] as const)
    for (const command of commands) {
      const r = await $.tool.call({ tool, command })
      expect([command, r.isError === true, String(r.text).includes('two steps')]).toEqual([command, true, true])
    }
})

// The new draft is not on disk when the hook runs, with another draft there or none.
for (const other of [false, true])
  test(`clipboard: a new draft created and copied in one command is held, ${other ? 'another draft there' : 'no draft there'}`, async ($, on) => {
    const eng = world(on, { cwd: BRAIN })
    if (other) await eng.draft(F, POST, true)
    const N = 'drafts/new.md'
    const run = async (tool: string, commands: string[]) => {
      const out: unknown[] = []
      for (const command of commands) {
        const r = await $.tool.call({ tool, command })
        out.push([command, r.isError === true && String(r.text).includes('two steps') && String(r.text).includes(N)])
      }
      return out
    }
    const held = [
      `cat > ${N} <<'EOF'\nnew text\nEOF\ncat ${N} | clip`,
      `echo hi > ${N} && clip < ${N}`,
      `mkdir -p drafts; echo hi | tee ${N}; cp ${N} /dev/clipboard`,
      `cp /tmp/x.md ${N}; pbcopy < ${N}`,
      `cd drafts && echo hi > new.md && clip < new.md`,
      `echo hi > ${BRAIN}/${N}; clip < ${N}`,
      `bash -c "echo hi > ${N}; clip < ${N}"`,
    ]
    const psHeld = [`Set-Content ${N} 'new'; Get-Content ${N} | Set-Clipboard`, `'new' | Out-File drafts\\new.md; Set-Clipboard (Get-Content drafts\\new.md -Raw)`]
    const free = [
      `echo hi > ${N}; echo done | clip`,
      `echo hi > /tmp/new.md; clip < /tmp/new.md`,
      `echo hi > other/new.md && clip < other/new.md`,
      `echo hi > ${N}; cat ${N}`,
      `clip < x.txt; echo hi > ${N}`,
      `echo hi | clip`,
    ]
    expect(await run('Bash', held)).toEqual(held.map(c => [c, true]))
    expect(await run('PowerShell', psHeld)).toEqual(psHeld.map(c => [c, true]))
    for (const command of free) expect([command, (await $.tool.call({ tool: 'Bash', command })).isError === true]).toEqual([command, false])
  })

heldTest('clipboard: a receipted draft that nothing before the copy writes passes', 'Bash', true, false, [
  `sed -n 1p ${F}; cat ${F} | clip`,
  `sed -i s/a/b/ x.txt && cat ${F} | clip`,
  `echo 'a > ${F}'; clip < ${F}`,
  `cp ${F} "x2.txt"; clip < ${F}`,
  `cat ${F} | tee x3.txt | clip`,
  `ls > 'l.txt'; clip < ${F}`,
  `clip < ${F}; sed -i s/a/b/ ${F}; cat ${F}`,
  `bash -c "clip < ${F}; sed -i s/a/b/ ${F}"`,
  `echo hello | clip; sed -i s/a/b/ ${F}`,
])

// ship.py may edit the draft, and writes the receipt for what it leaves: the draft's receipt decides.
const SHIP_THEN_COPY = [`py -3 core/scripts/ship.py ${F} && clip < ${F}`]
heldTest('clipboard: ship.py and the copy in one command passes on a receipt', 'Bash', true, false, SHIP_THEN_COPY)
heldTest('clipboard: ship.py and the copy in one command is held with no receipt yet', 'Bash', false, true, SHIP_THEN_COPY)

test('pageText: a phrase split by a tag or &nbsp; reads as on the page', () => {
  expect(pageText('<p>See what <b>changed</b> this week.</p>')).toContain('See what changed this week.')
  expect(pageText('<p>See what&nbsp;changed&#160;now &amp; then</p>')).toContain('See what changed now &amp; then')
})

test('isChatSend: a bare tool name in chat.sendTools counts under any connector', () => {
  try {
    useConfig({ ...FIXTURE, chat: { connectorPrefix: 'mcp__x__', sendTools: ['create_post'] } })
    expect(isChatSend('mcp__x__create_post')).toBe(true)
    expect(isChatSend('mcp__x__get_post')).toBe(false)
  } finally {
    useConfig(FIXTURE)
  }
})

base('send-receipt: draft text in a chat tool\'s content or body field is checked', async (raw, rawOn) => {
  const { $, on } = withFixture(raw, rawOn, { ...OPEN_CHAT, chat: { connectorPrefix: 'mcp__discord__', sendTools: ['mcp__discord__send_message'] } })
  const eng = world(on)
  await eng.draft('drafts/post.md', POST)
  for (const field of ['message', 'content', 'body']) {
    const r = await $.tool.call({ tool: 'mcp__discord__send_message', channel_id: 'C1', [field]: POST } as never)
    expect([field, r.isError, String(r.text).includes('send-receipt')]).toEqual([field, true, true])
  }
})

test('write-deny: every write under a never-write connector counts, not only a send', () => {
  const N = 'mcp__claude_ai_Notion__'
  for (const t of ['notion-create-pages', 'notion-update-page', 'notion-create-comment', 'notion-move-pages', 'notion-duplicate-page']) expect([t, isSendVerb(N + t, N)]).toEqual([t, true])
  for (const t of ['notion-fetch', 'notion-search', 'notion-get-comments', 'notion-delete-page']) expect([t, isSendVerb(N + t, N)]).toEqual([t, false])
})

test('a prompt that says to hold back is no yes for Slides and no publish-anyway', async ($, on) => {
  const eng = world(on)
  await $.classic.UserPromptSubmit({ prompt: "don't push anything to the slides yet", source: 'user' } as never)
  expect((await $.tool.call({ tool: SLIDES, presentationId: 'd1', requests: [] })).isError).toBe(true)
  expect(eng.reasons.filter(x => x.includes('write-yes'))).toHaveLength(1)
  eng.files.set(`${BRAIN}/site/page.html`, WIP_PAGE)
  await say($, "Don't publish anyway")
  expect((await $.tool.call({ tool: 'Artifact', action: 'publish', file_path: `${BRAIN}/site/page.html` })).isError).toBe(true)
})

test('status: a dead lock row is off and a check that runs on defaults is on', () => {
  const locks = [
    { id: 'bad-regex', answer: 'deny', bash: '(' },
    { id: 'bad-answer', answer: 'maybe', bash: 'x' },
    { id: 'no-check', answer: 'deny', bash: 'x', code: true },
    { id: 'fine', answer: 'deny', bash: 'x' },
  ]
  const s = gateStatus({ brainRoot: '~/b', locks })
  const of = (id: string) => s.find(x => x.id === id)
  expect(['bad-regex', 'bad-answer', 'no-check', 'fine'].map(id => of(id)?.on)).toEqual([false, false, false, true])
  expect(of('bad-answer')?.missing).toEqual(['locks.bad-answer.answer'])
  expect(['index-guard', 'schema-check', 'shared-data-files'].map(id => of(id)?.on)).toEqual([true, true, true])
  expect([...((status as { CODE_LOCKS?: ReadonlySet<string> }).CODE_LOCKS ?? [])].sort()).toEqual(Object.keys(WHEN).sort())
})

base('fires: notes, done log and shared data warnings log the config check id with its rule', async (raw, rawOn) => {
  const checks = { ...(FIXTURE.checks as object), 'notes-append-only': { rule: 'r/notes' }, 'done-log-by-script': { rule: 'r/done' }, 'shared-data-files': { rule: 'r/data' } }
  const { $, on } = withFixture(raw, rawOn, { ...FIXTURE, checks })
  const eng = world(on, { cwd: BRAIN })
  eng.files.set(`${BRAIN}/notes/2026-11-12.md`, 'a line\n')
  const done = String((FIXTURE.generatedFiles as { file: string }[])[0]!.file)
  await $.tool.call({ tool: 'Write', file_path: `${BRAIN}/notes/2026-11-12.md`, content: 'gone' })
  await $.tool.call({ tool: 'Write', file_path: `${BRAIN}/${done}`, content: 'x' })
  await $.tool.call({ tool: 'Write', file_path: `${BRAIN}/knowledge/product/shared-data-files-x/1/a.csv`, content: 'a\nrobin@example.com\n' })
  const log = [...eng.files.entries()].find(([p]) => p.includes('/.claude/mod-fires/'))?.[1] ?? ''
  const got = new Map(log.trim().split('\n').filter(Boolean).map(l => JSON.parse(l) as { check: string; rule?: string }).map(l => [l.check, l.rule]))
  expect([got.get('notes-append-only'), got.get('done-log-by-script'), got.get('shared-data-files')]).toEqual(['r/notes', 'r/done', 'r/data'])
})

test('the ticket tool is matched on every connector route it has', () => {
  for (const s of ['claude_ai_Linear', 'plugin_linear_linear', 'linear-server', 'linear']) {
    expect([s, isTicketTool(`mcp__${s}__save_issue`), kindOf(`mcp__${s}__save_issue`, {})]).toEqual([s, true, 'ticket'])
  }
  expect(isTicketTool('mcp__linear-docs__save_issue')).toBe(false)
})
