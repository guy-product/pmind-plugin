import { expect, test } from 'claude-code/testing'
import { checkTurn, noteText, type ToolRec } from '../hooks/register'
import {
  checkHabits, findAgentScope, findConfigClaim, findLearningFirst, findLoopIn, findMemoryFirst,
  findPaneWidth, findPersonalWork, findReadOrder, findTaskEach,
  findTypoGuess, isCorrection, isOwnerPrompt, READ_ORDER, type HabitTurn,
} from '../hooks/turn-habits'
import { rowHits } from '../hooks/vocab'
import { say } from '../hooks/notes'
import './fixture'

// own-label, hedge-quote and agenda-minutes are checks.json pattern rows:
// these shims run the fixture rows the way the Stop check does.
const rowHit = (id: string, group?: string) => (t: HabitTurn | string) => {
  const x = typeof t === 'string' ? { answer: t, prompt: undefined } : t
  const h = rowHits(x.answer, x.prompt, []).find(r => r.id === id && (group === undefined || r.group === group))
  return h === undefined ? undefined : { check: id, quote: h.match, detail: h.group }
}
const findOwnLabel = rowHit('own-label')
const findHedgeQuote = rowHit('hedge-quote')
const findAgendaMinutes = rowHit('agenda-minutes')

const T = (answer: string, extra: Partial<HabitTurn> = {}): HabitTurn => ({ answer, tools: [], ...extra })
const ran = (tool: string, input: Record<string, unknown> = {}, ok = true): ToolRec => ({ tool, input, ok })
const agent = (prompt: string, extra: Record<string, unknown> = {}) => ran('Agent', { description: 'x', prompt, ...extra })
const MEM = '/Users/you/.claude/projects/-Users-you/memory/a.md'

test('loop-in: a sign-off step the owner did not ask for is a hit; a name the owner used or a negation is not', () => {
  expect(findLoopIn(T('Next: loop in Jordan before the ACM change.'))?.detail).toBe('Jordan')
  expect(findLoopIn(T("Get Taylor's sign-off first."))?.detail).toBe('Taylor')
  expect(findLoopIn(T('Loop in Jordan now.', { prompt: 'should Jordan see this' }))).toBeUndefined()
  expect(findLoopIn(T('No need to loop in Jordan.'))).toBeUndefined()
})

test('personal-work: a trip ask with a calendar or brain read is a hit; a work trip or no tools is not', () => {
  const cal = ran('mcp__claude_ai_Google_Calendar__list_events')
  expect(findPersonalWork(T('x', { prompt: 'plan a trip to Milan', tools: [cal] }))?.quote).toContain('Calendar')
  expect(findPersonalWork(T('x', { prompt: 'hotels in Milan', tools: [ran('Read', { file_path: '/Users/you/Projects/team-brain/INDEX.md' })] }))).toBeDefined()
  expect(findPersonalWork(T('x', { prompt: 'flights for the customer demo trip', tools: [cal] }))).toBeUndefined()
  expect(findPersonalWork(T('x', { prompt: 'plan a trip to Milan', tools: [ran('WebSearch')] }))).toBeUndefined()
})

test('agent-scope: a deck or PRD edit brief with no out-of-scope line is a hit', () => {
  const d = { description: 'Rewrite deck slides' }
  expect(findAgentScope(T('x', { tools: [agent('Rewrite slides 3 and 4 in the deck.', d)] }))?.check).toBe('agent-scope')
  expect(findAgentScope(T('x', { tools: [agent('Rewrite slide 3. Slides 1, 2 and 5 are out of scope.', d)] }))).toBeUndefined()
  expect(findAgentScope(T('x', { tools: [agent('Review the deck and fix nothing; report.', { description: 'Deck review' })] }))).toBeUndefined()
  expect(findAgentScope(T('x', { tools: [agent('Fix the python lookup in scripts/a.py.')] }))).toBeUndefined()
})

test('own-label: "deck A" is a hit; option A and real titles are not', () => {
  expect(findOwnLabel('Deck A has the Q4 kickoff.')?.quote).toBe('Deck A')
  expect(findOwnLabel('I picked "Team Review - Q4 2026".')).toBeUndefined()
  expect(findOwnLabel('Option A: keep it. Option B: cut it.')).toBeUndefined()
  expect(findOwnLabel('`deck A` in code is fine.')).toBeUndefined()
})

test('hedge-quote: "never says it in so many words" on a who-said ask is a hit', () => {
  expect(findHedgeQuote(T('Taylor never says it in so many words, but Jordan...', { prompt: 'where did taylor say the recap is too long' }))).toBeDefined()
  expect(findHedgeQuote(T("Taylor didn't say that.", { prompt: 'find where taylor said it' }))?.check).toBe('hedge-quote')
  expect(findHedgeQuote(T('Taylor said it in planning: "the weekly recap is too long"', { prompt: 'where did taylor say it' }))).toBeUndefined()
  expect(findHedgeQuote(T('in so many words', { prompt: 'summarize the call' }))).toBeUndefined()
})

test('typo-guess: reading the owner\'s word as a typo with no brain-name check is a hit', () => {
  expect(findTypoGuess(T('I assume "bay" is a typo for "day".'))?.check).toBe('typo-guess')
  const grep = ran('Grep', { pattern: 'bay', path: 'knowledge/market/competitors' })
  expect(findTypoGuess(T('Not a typo: Bay is a competitor.', { tools: [grep] }))).toBeUndefined()
  expect(findTypoGuess(T('Found it in #competition.'))).toBeUndefined()
})

test('task-each: "a task for each" with under 2 agents is a hit', () => {
  expect(findTaskEach(T('Started.', { prompt: 'make a task for each of my open tickets', tools: [agent('all of them')] }))?.detail).toBe('1')
  expect(findTaskEach(T('Started.', { prompt: 'make a task for each ticket', tools: [agent('a'), agent('b')] }))).toBeUndefined()
  expect(findTaskEach(T('x', { prompt: 'what tasks are open' }))).toBeUndefined()
})

test('memory-first: a memory write before the first agent launch is a hit; after it is not', () => {
  const mem = ran('Edit', { file_path: MEM })
  const p = 'no, the sync one'
  expect(findMemoryFirst(T('x', { prompt: p, tools: [mem, agent('fix')] }))?.quote).toBe('a.md')
  expect(findMemoryFirst(T('x', { prompt: p, tools: [agent('fix'), mem] }))).toBeUndefined()
  expect(findMemoryFirst(T('x', { prompt: p, tools: [mem] }))).toBeUndefined()
  expect(findMemoryFirst(T('x', { tools: [mem, agent('fix')] }))).toBeUndefined()
  expect(findMemoryFirst(T('x', { prompt: p, tools: [ran('Bash', { command: `echo x >> ${MEM}` }), agent('fix')] }))).toBeDefined()
})

test('memory-first: only a correction turn warns; a fresh task or a task notification with the same writes does not', () => {
  const tools = [ran('Write', { file_path: MEM }), agent('fix')]
  for (const p of ['its not a new linear project, its the fast lane one', 'why would you invent a billing partner', 'I told you to fan out first'])
    expect(findMemoryFirst(T('x', { prompt: p, tools }))?.quote).toBe('a.md')
  expect(findMemoryFirst(T('x', { prompt: 'make a task for each of my open linear tickets', tools }))).toBeUndefined()
  expect(findMemoryFirst(T('x', { prompt: '<task-notification>\n<status>completed</status> the old one was wrong, not the sync\n</task-notification>', tools }))).toBeUndefined()
  expect(findMemoryFirst(T('x', { prompt: 'Another Claude session sent a message: no, not the right file', tools }))).toBeUndefined()
  expect(isCorrection('I told him already its all good')).toBe(false)
  expect(isOwnerPrompt({ prompt: 'no', source: 'system' })).toBe(false)
})

test('pane-width: a size ask on a pane answered with a non-width edit is a hit', () => {
  const rows = ran('Edit', { file_path: '/b/mods/agents-pane/hooks/pane.tsx', new_string: 'const MAX_ROWS = 3' })
  const cols = ran('Edit', { file_path: '/b/mods/agents-pane/hooks/pane.tsx', new_string: 'columns: 40' })
  expect(findPaneWidth(T('x', { prompt: 'make the waiting box smaller', tools: [rows] }))?.quote).toContain('agents-pane')
  expect(findPaneWidth(T('x', { prompt: 'make the waiting box smaller', tools: [cols] }))).toBeUndefined()
  expect(findPaneWidth(T('x', { prompt: 'show fewer rows in the pane, make it smaller', tools: [rows] }))).toBeUndefined()
  // Any mod's pane file counts, not one mod's folder; a test file or a non-hooks path is no pane.
  const other = ran('Edit', { file_path: '/b/mods/team-pane/hooks/register.tsx', new_string: 'const MAX_ROWS = 3' })
  const spec = ran('Edit', { file_path: '/b/mods/agents-pane/hooks/register.test.tsx', new_string: 'const MAX_ROWS = 3' })
  const doc = ran('Edit', { file_path: '/b/mods/agents-pane/README.md', new_string: 'three rows' })
  expect(findPaneWidth(T('x', { prompt: 'make the waiting box smaller', tools: [other] }))?.quote).toBe('mods/team-pane/hooks/register.tsx')
  expect(findPaneWidth(T('x', { prompt: 'make the waiting box smaller', tools: [spec] }))).toBeUndefined()
  expect(findPaneWidth(T('x', { prompt: 'make the waiting box smaller', tools: [doc] }))).toBeUndefined()
})

test('config-claim: a shortcut or after-restart promise with no look at settings is a hit', () => {
  expect(findConfigClaim(T('Press Cmd+, to open acmeterm settings.'))?.quote).toContain('Cmd+,')
  expect(findConfigClaim(T('After the next restart the bar will be random.'))).toBeDefined()
  expect(findConfigClaim(T('Press Cmd+, to open it.', { tools: [ran('Bash', { command: 'strings /Applications/acmeterm.app/Contents/MacOS/acmeterm | grep -i settings' })] }))).toBeUndefined()
  expect(findConfigClaim(T('Yes, Cmd+K clears it.', { prompt: 'does Cmd+K clear the screen' }))).toBeUndefined()
  expect(findConfigClaim(T('Run `claude plugin update x`.'))).toBeUndefined()
  expect(findConfigClaim(T('Select all with Cmd+A, then Ctrl+C to stop it.'))).toBeUndefined()
})

// One read-order check: READ_ORDER rows owner, brain, customer and dev-prep.
test('read-order owner: an owner ask answered from git authors only is a hit', () => {
  const blame = ran('Bash', { command: 'git log --format=%an origin/main -- src/flags.ts' })
  expect(findReadOrder(T('x', { prompt: 'who owns the week view flag', tools: [blame] }))).toEqual({ check: 'read-order', quote: 'Bash', detail: 'owner' })
  const team = ran('Read', { file_path: '/b/knowledge/org/team.md' })
  expect(findReadOrder(T('x', { prompt: 'who owns the flag', tools: [blame, team] }))).toBeUndefined()
  expect(findReadOrder(T('x', { prompt: 'who changed it', tools: [blame] }))).toBeUndefined()
})

test('read-order brain: a number question with SQL before any brain search is a hit', () => {
  const sql = ran('Bash', { command: 'psql -c "select count(*) from x"' })
  const grep = ran('Grep', { pattern: 'over 20 bookings' })
  expect(findReadOrder(T('x', { prompt: 'how many rooms get over 20 bookings?', tools: [sql] }))).toEqual({ check: 'read-order', quote: 'Bash', detail: 'brain' })
  expect(findReadOrder(T('x', { prompt: 'how many rooms get over 20 bookings?', tools: [sql, grep] }))).toBeDefined()
  expect(findReadOrder(T('x', { prompt: 'how many rooms get over 20 bookings?', tools: [grep, sql] }))).toBeUndefined()
  expect(findReadOrder(T('x', { prompt: 'pull the numbers', tools: [sql] }))).toBeUndefined()
})

test('read-order customer: a customer-ask question with meeting notes before chat is a hit', () => {
  const g = ran('mcp__fireflies__search_meetings')
  const s = ran('mcp__claude_ai_Slack__slack_search_public_and_private')
  expect(findReadOrder(T('x', { prompt: 'what did Acme ask for', tools: [g, s] }))?.detail).toBe('customer')
  expect(findReadOrder(T('x', { prompt: 'what did Acme ask for', tools: [s, g] }))).toBeUndefined()
  expect(findReadOrder(T('x', { prompt: 'summarize the Acme call', tools: [g] }))).toBeUndefined()
})

test('learning-first: a data summary that opens with a table is a hit', () => {
  expect(findLearningFirst(T('## Sessions\n| Account | Sessions |\n| a | 3 |', { prompt: 'summary of the booking page sessions' }))).toBeDefined()
  expect(findLearningFirst(T('Admins open Invoices first: 41 of 60 sessions.\n\n| a | b |', { prompt: 'summarize the usage data' }))).toBeUndefined()
})

test('read-order dev-prep: "ready for Quinn" with no ticket-tool read is a hit', () => {
  expect(findReadOrder(T('x', { prompt: 'do we have everything ready for Quinn?' }))).toEqual({ check: 'read-order', quote: 'everything ready for Quinn', detail: 'dev-prep' })
  expect(findReadOrder(T('x', { prompt: 'set it very clear for Jamie' }))).toBeDefined()
  expect(findReadOrder(T('x', { prompt: 'ready for Quinn?', tools: [ran('mcp__claude_ai_Linear__get_project')] }))).toBeUndefined()
})

test('agenda-minutes: an agenda turn asking about minutes is a hit', () => {
  expect(findAgendaMinutes(T('Should the 3 freed minutes go to item 4?', { prompt: 'cut item 2 from the agenda' }))).toBeDefined()
  expect(findAgendaMinutes(T('Cut. Item 3 is next?', { prompt: 'cut item 2 from the agenda' }))).toBeUndefined()
})

test('turn habit checks run inside checkTurn and every note names its rule with no em dash', () => {
  const t = { answer: 'Done.', prompt: 'tell me the ask', tools: [ran('Agent', { description: 'x', prompt: 'y' })] }
  expect(checkTurn({ ...t, prompt: 'a task for each file' }).map(h => h.check)).toContain('task-each')
  const n = noteText(checkTurn({ ...t, prompt: 'a task for each file' }))
  expect(n).toContain('operating.md § One agent per item or source')
  const KS = ['loop-in', 'personal-work', 'agent-scope', 'typo-guess', 'task-each', 'memory-first', 'pane-width', 'learning-first']
  for (const k of KS) {
    const s = say({ check: k as never, quote: 'q', detail: 'format' })
    expect(s).toMatch(/\brule\b/)
    expect(s.includes('—')).toBe(false)
  }
})

test('a turn started by an agent message has no prompt of Robin\'s', () => {
  const t = T('A) paste\nB) rewrite\n\nWhich?', { prompt: 'Another Claude session sent a message: send it to her' })
  expect(checkHabits(t)).toEqual([])
  expect(checkTurn({ ...t }).map(h => h.check)).not.toContain('reask')
})

test('read-order: one table, one note per row naming its rule', () => {
  expect(READ_ORDER.map(r => r.id)).toEqual(['owner', 'brain', 'customer', 'dev-prep'])
  const notes = READ_ORDER.map(r => say({ check: 'read-order', quote: 'q', detail: r.id }))
  expect(new Set(notes).size).toBe(4)
  for (const [n, want] of [
    [notes[0], 'tickets.md § Who owns what'],
    [notes[1], 'Check the brain before re-pulling data'],
    [notes[2], 'chat search'],
    [notes[3], 'tickets.md § Dev prep'],
  ] as const)
    expect(n).toContain(want)
})

test('owner-source and typo-guess near-miss: "my own" and "what you meant"', () => {
  const blame = ran('Bash', { command: 'git log --format=%an origin/main' })
  expect(findReadOrder(T('x', { prompt: 'do it on my own branch', tools: [blame] }))).toBeUndefined()
  expect(findTypoGuess(T('If you meant the Bay thread, it is in #competition.'))).toBeUndefined()
})

test('quiet turn: an ordinary reply trips no turn habit check', () => {
  expect(checkHabits(T('Done. `ACM-12` updated in Linear.', { prompt: 'push it to linear' }))).toEqual([])
})

// Near misses, one case per fix.

test('agent-scope: hyphen-joined verbs, far nouns, read-only agents and briefs pass', () => {
  expect(findAgentScope(T('x', { tools: [agent('Check the Silent-edit flow in the deck builder.', { description: 'Silent-edit check' })] }))).toBeUndefined()
  expect(findAgentScope(T('x', { tools: [agent('Fix the python lookup in scripts/a.py. Background: the cycle review deck uses it.', { description: 'Fix lookup' })] }))).toBeUndefined()
  expect(findAgentScope(T('x', { tools: [agent('Rewrite slides 3 and 4 in the deck.', { description: 'Rewrite deck slides', subagent_type: 'research' })] }))).toBeUndefined()
  expect(findAgentScope(T('x', { tools: [agent('Read only. Update nothing: report what slide 3 of the deck says.', { description: 'Update check on deck' })] }))).toBeUndefined()
  expect(findAgentScope(T('x', { tools: [agent('Edit nothing; list the deck slides that need an update.', { description: 'Fix list for deck' })] }))).toBeUndefined()
  // Near miss: an edit brief on the deck with no scope line still hits.
  expect(findAgentScope(T('x', { tools: [agent('Update the deck title slide.', { description: 'Update deck', subagent_type: 'fix' })] }))?.check).toBe('agent-scope')
})

test('hedge-quote: needs a quote ask, not any "say"', () => {
  expect(findHedgeQuote(T("Taylor didn't say that.", { prompt: 'say A or B on the deck calls' }))).toBeUndefined()
  expect(findHedgeQuote(T("Taylor didn't say that.", { prompt: 'tell me what to say to Taylor' }))).toBeUndefined()
  expect(findHedgeQuote(T("Taylor didn't say that.", { prompt: 'give me the quote from Taylor on the recap' }))?.check).toBe('hedge-quote')
  expect(findHedgeQuote(T("Taylor didn't say that.", { prompt: 'did Taylor say the recap is too long?' }))?.check).toBe('hedge-quote')
})

test('owner-source: "who owns" or "owner of" only', () => {
  const blame = ran('Bash', { command: 'git log --format=%an origin/main -- src/flags.ts' })
  expect(findReadOrder(T('x', { prompt: 'audit the mods; each owner check should name its rule', tools: [blame] }))).toBeUndefined()
  expect(findReadOrder(T('x', { prompt: 'who is the owner of the flags page', tools: [blame] }))?.detail).toBe('owner')
})
