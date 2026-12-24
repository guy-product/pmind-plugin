import { expect, test } from 'claude-code/testing'
import { asksOpen, openBrowser, openFault, pageOpen, replyWords, wordCut, REPLY_WORDS_DEFAULT } from '../hooks/watch'
import { lengthNote, openNote } from '../hooks/texts'
import { engine } from './world'

// open-unasked and reply-length: off with no mode, log mode records and shows nothing, on mode
// adds the note. Made-up paths and words only.

const RULES = {
  'open-unasked': { rule: 'rules/replies/opening-files.md § Open nothing', browser: ['Firefox'] },
  'reply-length': { rule: 'rules/writing/voice.md § Tighten' },
}
const cfg = (mode: 'on' | 'log' | 'off' | undefined, words?: string[]) => ({
  brainRoot: '.',
  checks: {
    'open-unasked': { ...RULES['open-unasked'], ...(mode ? { mode } : {}) },
    'reply-length': { ...RULES['reply-length'], ...(mode ? { mode } : {}), ...(words ? { words } : {}) },
  },
})
const sh = (command: string) => ({ tool: 'Bash', command })

test('pageOpen: what counts as opening a page for viewing', () => {
  const opens = [
    sh('start chrome "http://localhost:8765/index.html"'),
    sh('cmd //c start chrome "file:///D:/x/page.html"'),
    sh('cd /d/x && start "" "D:/x/answer.pdf"'),
    { tool: 'PowerShell', command: "Start-Process chrome -ArgumentList 'http://localhost:3000'" },
    { tool: 'PowerShell', command: '& "C:/Program Files/Google/Chrome/Application/chrome.exe" --new-tab D:/x/a.html' },
    sh('"C:/Program Files/Google/Chrome/Application/chrome.exe" https://example.com'),
    sh('wmux markdown /d/x/plan.md'),
    sh('wmux browser open http://localhost:8080'),
    sh('py -3 -m webbrowser http://localhost:1'),
    { tool: 'mcp__chrome-devtools__new_page', url: 'file:///D:/x/a.html' },
    { tool: 'mcp__chrome-devtools__navigate_page', url: 'http://127.0.0.1:8765/' },
    { tool: 'mcp__claude-in-chrome__navigate', url: 'http://localhost:5173' },
    { tool: 'mcp__claude-in-chrome__browser_batch', actions: [{ name: 'navigate', input: { url: 'file:///x.html' } }] },
  ]
  for (const c of opens) expect([c, pageOpen(c) !== undefined]).toEqual([c, true])
  const not = [
    sh('grep -n chrome README.md'),
    sh('npm start'),
    sh('git commit -m "open the page in chrome" -- a.md'),
    sh('wmux browser open https://example.com/docs'),
    sh('wmux ping'),
    sh('chrome --version'),
    { tool: 'PowerShell', command: 'Start-Process node -ArgumentList server.js' },
    { tool: 'mcp__chrome-devtools__navigate_page', url: 'https://example.com' },
    { tool: 'mcp__claude-in-chrome__read_page' },
    { tool: 'Read', file_path: '/x/a.html' },
  ]
  for (const c of not) expect([c, pageOpen(c)]).toEqual([c, undefined])
  expect(pageOpen(sh('wmux markdown /d/x/plan.md'))?.wmux).toBe(true)
  expect(pageOpen(sh('start chrome http://localhost:1'))?.wmux).toBe(false)
  // A headless render or screenshot shows the owner nothing (round 6 eval: 15 such false hits)
  expect(pageOpen(sh('"/c/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --screenshot=a.png "file:///D:/x/a.html"'))).toBeUndefined()
  // No browser named: the default viewer
  expect(pageOpen({ tool: 'PowerShell', command: 'Start-Process "D:\\x\\answer.pdf"' })?.viewer).toBe(true)
  expect(pageOpen(sh('cmd //c start chrome "file:///D:/x/a.html"'))?.viewer).toBe(false)
})

test('asksOpen and openFault: an open word asks; "what is open" does not; with a browser set, the wmux pane is a fault even when asked', () => {
  for (const p of ['open it in chrome', 'opne the map', 'show me the screens', 'can I see it', 'view the deck', 'pull it up']) expect([p, asksOpen(p)]).toEqual([p, true])
  for (const p of ['fix the typo', "what's open", 'list the open items', 'is the PR still open', undefined]) expect([p, asksOpen(p)]).toEqual([p, false])
  const chrome = { what: 'x', wmux: false }
  const pane = { what: 'x', wmux: true }
  expect(openFault(chrome, 'rebuild the page')).toBe('unasked')
  expect(openFault(chrome, 'open it')).toBeUndefined()
  expect(openFault(pane, 'open it', 'Firefox')).toBe('wmux pane')
  expect(openFault(pane, undefined)).toBe('unasked')
  expect(openFault({ what: 'x', wmux: false, viewer: true }, 'open it', 'Firefox')).toBe('default viewer')
  const artifact = pageOpen({ tool: 'Artifact', action: 'open', url: 'https://example.com/a' })!
  expect(openFault(artifact, 'open it', 'Firefox')).toBe('Artifact open')
  expect(openFault(artifact, 'rebuild the page', 'Firefox')).toBe('unasked')
  expect(openFault(artifact, 'open it')).toBeUndefined()
  // no browser set: where an asked open lands is not checked
  expect(openFault(pane, 'open it')).toBeUndefined()
  expect(openFault({ what: 'x', wmux: false, viewer: true }, 'open it')).toBeUndefined()
})

test('openBrowser: the § Check settings value or a string, else none; the note names it', () => {
  expect(openBrowser({})).toBeUndefined()
  expect(openBrowser({ checks: { 'open-unasked': { mode: 'on' } } })).toBeUndefined()
  expect(openBrowser({ checks: { 'open-unasked': { browser: ['Firefox'] } } })).toBe('Firefox')
  expect(openBrowser({ checks: { 'open-unasked': { browser: ' Edge ' } } })).toBe('Edge')
  expect(openNote('wmux markdown /x/a.md', 'wmux pane', undefined, 'Firefox')).toContain('open in Firefox.')
  expect(openNote('Artifact open x', 'Artifact open', undefined, 'Firefox')).toMatch(/with the Artifact tool .*open in Firefox\./)
  expect(openNote('start /x/a.pdf', 'default viewer', undefined)).not.toMatch(/Chrome/)
})

test('open-unasked is off with no mode: no fire, no note', async ($, on) => {
  const w = engine(on, { config: cfg(undefined) })
  await $.classic.UserPromptSubmit({ prompt: 'rebuild the page', source: 'user' })
  const r = await $.tool.call(sh('start chrome http://localhost:8765') as never)
  expect(r.context ?? []).toEqual([])
  expect(w.fires().filter(f => f.check === 'open-unasked')).toEqual([])
})

test('open-unasked log mode: one allow fire with the call and the owner words, no note; an asked open passes', async ($, on) => {
  const w = engine(on, { config: cfg('log') })
  await $.classic.UserPromptSubmit({ prompt: 'rebuild the page', source: 'user' })
  const r = await $.tool.call(sh('start chrome http://localhost:8765') as never)
  expect(r.context ?? []).toEqual([])
  await $.tool.call(sh('ls') as never)
  await $.classic.UserPromptSubmit({ prompt: 'open it in chrome', source: 'user' })
  await $.tool.call(sh('start chrome http://localhost:8765') as never)
  await $.tool.call(sh('wmux markdown /x/plan.md') as never)
  const f = w.fires().filter(x => x.check === 'open-unasked')
  expect(f.map(x => [x.answer, x.detail])).toEqual([
    ['allow', 'unasked: start chrome http://localhost:8765 | owner: rebuild the page'],
    ['allow', 'wmux pane: wmux markdown /x/plan.md | owner: open it in chrome'],
  ])
  expect(f[0]).toMatchObject({ mod: 'context', rule: 'rules/replies/opening-files.md § Open nothing' })
})

test('open-unasked on mode: a warn fire and the note after the call; a refused call is not checked', async ($, on) => {
  const w = engine(on, { config: cfg('on'), deny: ['PowerShell'] })
  await $.classic.UserPromptSubmit({ prompt: 'rebuild the page', source: 'user' })
  const r = await $.tool.call(sh('start chrome http://localhost:8765') as never)
  expect(r.context).toEqual([openNote('start chrome http://localhost:8765', 'unasked', 'rules/replies/opening-files.md § Open nothing')])
  await $.tool.call({ tool: 'PowerShell', command: 'Start-Process chrome http://localhost:1' } as never)
  expect(w.fires().filter(x => x.check === 'open-unasked').map(x => x.answer)).toEqual(['warn'])
})

test('replyWords and wordCut: code blocks count; the § Check settings value wins, else the default', () => {
  expect(replyWords('one two\n```\nthree four\n```\n')).toBe(6)
  expect(wordCut({})).toBe(REPLY_WORDS_DEFAULT)
  expect(wordCut({ checks: { 'reply-length': { words: ['40'] } } })).toBe(40)
  expect(wordCut({ checks: { 'reply-length': { words: 25 } } })).toBe(25)
  expect(wordCut({ checks: { 'reply-length': { words: ['many'] } } })).toBe(REPLY_WORDS_DEFAULT)
})

const stop = (last_assistant_message: string, agent_id?: string) =>
  ({ hook_event_name: 'Stop', session_id: 's1', transcript_path: '/t.jsonl', cwd: '/work/brain', stop_hook_active: false, last_assistant_message, ...(agent_id ? { agent_id } : {}) }) as never

test('reply-length log mode: a reply past the cut logs one allow fire, shows nothing; short replies and subagents pass', async ($, on) => {
  const w = engine(on, { config: cfg('log', ['5']) })
  await $.classic.Stop(stop('one two three four five'))
  await $.classic.Stop(stop('one two three four five six seven'))
  await $.classic.Stop(stop('one two three four five six seven', 'a1'))
  const f = w.fires().filter(x => x.check === 'reply-length')
  expect(f.map(x => [x.answer, x.detail])).toEqual([['allow', '7 words, cut 5 | one two three four five six seven']])
  expect(f[0]).toMatchObject({ mod: 'context', rule: 'rules/writing/voice.md § Tighten' })
  expect((await $.classic.UserPromptSubmit({ prompt: 'next', source: 'user' })).additionalContext).toEqual(['from beneath'])
})

test('reply-length on mode: a warn fire and the note on the next owner prompt, once; off by default', async ($, on) => {
  const w = engine(on, { config: cfg('on', ['5']) })
  await $.classic.Stop(stop('one two three four five six seven'))
  const note = lengthNote(7, 5, 'rules/writing/voice.md § Tighten')
  expect((await $.classic.UserPromptSubmit({ prompt: 'next', source: 'user' })).additionalContext).toEqual(['from beneath', note])
  expect((await $.classic.UserPromptSubmit({ prompt: 'again', source: 'user' })).additionalContext).toEqual(['from beneath'])
  expect(w.fires().filter(x => x.check === 'reply-length').map(x => x.answer)).toEqual(['warn'])
})

test('reply-length with no mode runs nothing', async ($, on) => {
  const w = engine(on, { config: cfg(undefined, ['5']) })
  await $.classic.Stop(stop('one two three four five six seven'))
  expect(w.fires().filter(x => x.check === 'reply-length')).toEqual([])
})

test('pageOpen: a here-doc or message line that starts with Open or Start opens nothing', () => {
  for (const c of [
    sh("git commit -m \"$(cat <<'EOF'\nTidy\n\nOpen questions moved to docs/plan.md\nEOF\n)\""),
    sh("cat > notes.md <<'EOF'\nStart with README.md\nEOF"),
    sh('git commit -m "Tidy\nOpen questions moved to docs/plan.md"'),
    sh('git commit -m "Tidy; open docs/plan.md"'),
  ])
    expect([c, pageOpen(c)]).toEqual([c, undefined])
  expect(pageOpen(sh("cat > a.md <<'EOF'\nx\nEOF\nstart chrome D:/x/a.html"))).toBeDefined()
  expect(pageOpen(sh('bash -c "cd /d/x; open a.html"'))).toBeDefined()
})
