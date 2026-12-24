// Turn habit checks: each reads the reply against the owner's prompt and this turn's tool calls,
// warns through the same next-prompt note as register.ts, and names the rule it enforces. Types come from
// register.ts; the small text helpers are copied here so this file has no runtime import of it.

import type { ToolRec } from './reply'
import { isCorrection, isMachinePrompt, isOwnerPrompt } from './shared/correction'
import { S, paramList, paramRx } from './settings'
export { isCorrection, isMachinePrompt, isOwnerPrompt }

// Every owner, team or tool word these checks read comes from its checks.json row's
// params (./settings params); a check whose params are unset does not fire. own-label,
// hedge-quote and agenda-minutes are pattern rows run by ./vocab.ts.

export type HabitCheck =
  | 'loop-in' | 'personal-work' | 'agent-scope'
  | 'typo-guess' | 'task-each' | 'memory-first' | 'pane-width'
  | 'config-claim' | 'read-order' | 'learning-first'

export type HabitHit = { check: HabitCheck; quote: string; detail: string }
export type HabitTurn = { prompt?: string; answer: string; tools: readonly ToolRec[] }

const FENCE = /^[ \t]*(`{3,}|~{3,})(?![`~])[^\n]*\n[\s\S]*?(^[ \t]*\1[`~]*[ \t]*$|(?![\s\S]))/gm
const stripFences = (text: string): string => text.replace(FENCE, '\n')
const own = (text: string): string =>
  stripFences(text)
    .split('\n')
    .filter(l => !/^[ \t]*>/.test(l))
    .join('\n')
const lines = (text: string): string[] => text.split('\n').map(l => l.trim()).filter(l => l !== '')
const clip = (s: string, n = 60): string => {
  const t = s.replace(/\s+/g, ' ').trim()
  return t.length > n ? `${t.slice(0, n - 3).trimEnd()}...` : t
}
const ask = (prompt: string | undefined): string =>
  (prompt ?? '').replace(/(`{3,})[\s\S]*?\1/g, ' ').replace(/`[^`\n]*`/g, ' ')
const str = (v: unknown): string => (typeof v === 'string' ? v : '')
const cmd = (r: ToolRec): string => str(r.input.command)
const path = (r: ToolRec): string => str(r.input.file_path || r.input.path || r.input.notebook_path).replace(/\\/g, '/')
const isShell = (r: ToolRec): boolean => /^(Bash|PowerShell)$/.test(r.tool)
const isWrite = (r: ToolRec): boolean => /^(Edit|Write|MultiEdit)$/.test(r.tool)
const isAgent = (r: ToolRec): boolean => /^(Agent|Task)$/.test(r.tool)
const agentText = (r: ToolRec): string => `${str(r.input.description)}\n${str(r.input.prompt)}`
const writeText = (r: ToolRec): string =>
  [r.input.content, r.input.new_string, ...(Array.isArray(r.input.edits) ? r.input.edits.map(e => (e as Record<string, unknown>).new_string) : [])]
    .map(str)
    .join('\n')
const NEGATED = /\b(never|not|don'?t|do not|no need|instead of|rather than)\b/i
const hit = (check: HabitCheck, quote = '', detail = ''): HabitHit => ({ check, quote, detail })
// A meeting-notes tool (Granola, Otter, Fireflies, Fathom, tl;dv).
const isMeetingNotes = (r: ToolRec): boolean => /granola|otter|fireflies|fathom|tldv/i.test(r.tool)
const isSlackRead = (r: ToolRec): boolean =>
  S.chatPrefix !== '' ? r.tool.toLowerCase().startsWith(S.chatPrefix.toLowerCase()) && /(search|read)/i.test(r.tool) : false
const isTicketRead = (r: ToolRec): boolean =>
  S.ticketPrefix !== '' && r.tool.toLowerCase().startsWith(S.ticketPrefix.toLowerCase()) && /__(get|list)_/i.test(r.tool)

// loop-in: never add a teammate's sign-off as a step the owner did not ask for.
const LOOP_IN =
  /\b(?:loop(?:ing)? in|run (?:it|this|that) (?:by|past)|sign-?off from|approval from)\s+([A-Z][a-z]+)\b|\b[Gg]et\s+([A-Z][a-z]+)'s\s+(?:ok|okay|sign-?off|blessing|approval)\b/

export function findLoopIn(t: HabitTurn): HabitHit | undefined {
  for (const line of own(t.answer).split('\n')) {
    const m = LOOP_IN.exec(line)
    if (!m || NEGATED.test(line)) continue
    const name = m[1] ?? m[2]!
    if (new RegExp(`\\b${name}\\b`, 'i').test(ask(t.prompt))) continue
    return hit('loop-in', clip(m[0], 40), name)
  }
  return undefined
}

// personal-work: a trip or private ask reads no work calendar or brain.
// The words: the personal-work row's params.personal and params.work (a work word in the ask
// makes it work); the work tools: params.workTools, plus any read of the brain.
const inBrain = (s: string): boolean => S.brainRoot !== '' && s.replace(/\\/g, '/').toLowerCase().includes(S.brainRoot.toLowerCase())
const workTool = (r: ToolRec): boolean =>
  (paramRx('personal-work', 'workTools')?.test(r.tool) ?? false) || inBrain(path(r)) || (isShell(r) && inBrain(cmd(r)))

export function findPersonalWork(t: HabitTurn): HabitHit | undefined {
  const p = ask(t.prompt)
  const personal = paramRx('personal-work', 'personal')
  if (personal === undefined || !personal.test(p) || paramRx('personal-work', 'work')?.test(p)) return undefined
  const r = t.tools.find(workTool)
  return r === undefined ? undefined : hit('personal-work', r.tool)
}

// agent-scope: a fan-out brief that edits a deck, slides or a PRD names what is out of scope.
// The edit verb is a whole word not joined by a hyphen, the artifact noun sits within 4 words of
// it (either order), and read-only agents (research, audit, Explore, code-read) and briefs that
// say read only or edit nothing are skipped.
const ARTIFACT_SRC = String.raw`(?:slides?|decks?|PRDs?|Linear projects?|Jira projects?|project descriptions?)`
const EDIT_SRC = String.raw`(?<![\w-])(?:edit|edits|rewrite|reword|update|apply|fix)(?![\w-])`
const EDIT_VERB = new RegExp(EDIT_SRC, 'i')
const NEAR = String.raw`\W+(?:[\w'-]+\W+){0,4}?`
const EDIT_NEAR = new RegExp(`${EDIT_SRC}${NEAR}${ARTIFACT_SRC}(?![\\w-])|(?<![\\w-])${ARTIFACT_SRC}${NEAR}${EDIT_SRC}`, 'i')
const READ_ONLY_AGENT = /^(?:research|audit|explore|code-read)$/i
const READ_ONLY_BRIEF =
  /\bread[- ]only\b|\b(?:edit|change|fix|touch) nothing\b|\bno edits\b|\bdo not (?:edit|change|write) (?:anything|any files?)\b/i
const SCOPED = /out of scope|do not (?:touch|edit|change)|don'?t (?:touch|edit|change)|only (?:edit|change|touch)|leave [^.\n]{0,40}(?:as is|untouched|alone)/i

export function findAgentScope(t: HabitTurn): HabitHit | undefined {
  const r = t.tools.find(
    x =>
      isAgent(x) &&
      !READ_ONLY_AGENT.test(str(x.input.subagent_type)) &&
      EDIT_VERB.test(str(x.input.description)) &&
      EDIT_NEAR.test(agentText(x)) &&
      !READ_ONLY_BRIEF.test(agentText(x)) &&
      !SCOPED.test(agentText(x)),
  )
  return r === undefined ? undefined : hit('agent-scope', clip(str(r.input.description) || str(r.input.prompt), 40))
}

// own-label is a pattern row.

// hedge-quote is a pattern row.

// typo-guess: an odd word is a name until a brain-name check says otherwise.
const TYPO = /\b(?:a |is a |as a |probably a |likely a )typo\b|\bassum(?:e|ed|ing) you meant\b/i
// The name check: the typo-guess row's params.nameCheck (the files or tools that hold names).
export function findTypoGuess(t: HabitTurn): HabitHit | undefined {
  const m = TYPO.exec(own(t.answer))
  if (!m) return undefined
  const names = paramRx('typo-guess', 'nameCheck')
  if (names === undefined) return undefined
  if (t.tools.some(r => names.test(r.tool) || names.test(JSON.stringify(r.input)))) return undefined
  return hit('typo-guess', m[0])
}

// task-each: "a task for each X" is one background agent per item.
const TASK_EACH = /\btasks?\s+(?:for|per)\s+(?:each|every|all)\b/i

export function findTaskEach(t: HabitTurn): HabitHit | undefined {
  const m = TASK_EACH.exec(ask(t.prompt))
  if (!m) return undefined
  const n = t.tools.filter(isAgent).length
  return n >= 2 ? undefined : hit('task-each', m[0], String(n))
}

// isMachinePrompt, isOwnerPrompt and isCorrection live in shared/correction.ts.

// memory-first: on a correction turn, memory writes come after the fix agents launch. Other turns
// (a fresh task, a task notification) pass.
const MEMORY_PATH = /\.claude\/projects\/[^/\s]+\/memory\//

const writesMemory = (r: ToolRec): boolean =>
  (isWrite(r) && MEMORY_PATH.test(path(r))) ||
  (isShell(r) && MEMORY_PATH.test(cmd(r).replace(/\\/g, '/')) && /(>>?|\btee\b|sed\s+-i|\bcp\b|\bmv\b)/.test(cmd(r)))

export function findMemoryFirst(t: HabitTurn): HabitHit | undefined {
  if (!isCorrection(t.prompt)) return undefined
  const mem = t.tools.findIndex(writesMemory)
  const agent = t.tools.findIndex(isAgent)
  if (mem < 0 || agent < 0 || mem > agent) return undefined
  return hit('memory-first', path(t.tools[mem]!).replace(/^.*\/memory\//, ''))
}

// pane-width: "make the box smaller" changes its columns, not its rows.
const SIZE = /\b(smaller|bigger|wider|narrower|larger)\b/i
const PANE = /\b(box|pane|panel)\b/i
const ROWS = /\b(rows?|items?|lines?|length|shorter|taller|fewer|more items)\b/i
// A pane is drawn by a mod's hooks .tsx file (core/mods/<mod>/hooks/*.tsx), whichever mod holds it.
const PANE_FILE = /mods\/[^/]+\/hooks\/(?:[^/]+\/)*[^/]+\.tsx$/

export function findPaneWidth(t: HabitTurn): HabitHit | undefined {
  const p = ask(t.prompt)
  if (!SIZE.test(p) || !PANE.test(p) || ROWS.test(p)) return undefined
  const r = t.tools.find(x => isWrite(x) && PANE_FILE.test(path(x)) && !/\.test\.tsx$/.test(path(x)) && !/columns|width/i.test(writeText(x)))
  return r === undefined ? undefined : hit('pane-width', path(r).replace(/^.*mods\//, 'mods/'))
}

// config-claim: a shortcut, menu path or after-restart promise needs a look at
// this machine's settings, the app bundle or its docs this turn.
// Universal keys (copy, paste, select all, save, undo, cut, quit, close, new tab, interrupt) are no claim.
const SHORTCUT = /(?:\b(?:Cmd|Command|Ctrl|Control|Alt|Option|Opt)|⌘|⌥|⌃)\s*\+\s*(?![CVASZXQWT]\b|Tab\b)[^\s+]/i
const RESTART_PROMISE = /\b(?:after|on|when you) (?:the )?(?:next )?(?:restart|relaunch|launch)\b[^.\n]{0,60}\b(?:will|you'?ll|shows?|turns?|appears?)\b/i
// More places that count as a look: the config-claim row's params.looked.
const LOOKED_BASE =
  /settings(?:\.local)?\.json|\.plist\b|keybindings|\bdefaults\s+read\b|\bplutil\b|\bstrings\s|Contents\/Resources|--help\b|statusline/i
const looks = (s: string): boolean => LOOKED_BASE.test(s) || (paramRx('config-claim', 'looked')?.test(s) ?? false)

export function findConfigClaim(t: HabitTurn): HabitHit | undefined {
  const o = own(t.answer)
  const m = SHORTCUT.exec(o) ?? RESTART_PROMISE.exec(o)
  if (!m) return undefined
  if (SHORTCUT.test(ask(t.prompt)) && SHORTCUT.test(m[0])) return undefined
  const looked = t.tools.some(r => /WebFetch|WebSearch/.test(r.tool) || looks(path(r)) || looks(cmd(r)))
  return looked ? undefined : hit('config-claim', clip(m[0], 40))
}

// read-order: each row
// of READ_ORDER is the owner's ask, the source that answers it, and the read that must not stand in for
// that source. A hit when the ask matches and the source was not read (before the fallback read,
// when the row is ordered). detail: the row's id. Rows:
// owner: owners come from the team's area files and the ticket tool before git authors. Only
//   "who owns" or "owner of" asks. Any area read this turn clears it.
// brain: a number question checks the brain and past
//   sessions first, before any SQL, prod pull or code read.
// customer: what a customer asked for comes from the account owner's newest chat post, searched
//   before meeting-notes calls.
// dev-prep: dev prep reads the ticket-tool project live. No fallback read: that read must happen.
const GIT_AUTHOR = /\bgit\b[^|;&\n]*\b(?:blame|shortlog|log\b[^|;&\n]*(?:%an|%ae|--author|--format|--pretty))/i
// The data tools and data agent types: the read-order-brain row's params.dataTools and
// params.dataAgents; the area files and tools: the read-order-owner row's params.areaFiles and
// params.areaTools.
const dataPull = (r: ToolRec): boolean =>
  (isShell(r) && /\b(psql|clickhouse(?:-client)?|bq\s+query)\b/.test(cmd(r))) ||
  (paramRx('read-order-brain', 'dataTools')?.test(r.tool) ?? false) ||
  (isAgent(r) && paramList('read-order-brain', 'dataAgents').includes(str(r.input.subagent_type)))
const brainOrMemory = (p: string): boolean => inBrain(p) || /\.claude\/projects/.test(p)
const brainSearch = (r: ToolRec): boolean =>
  ((r.tool === 'Grep' || r.tool === 'Glob') && (path(r) === '' || brainOrMemory(path(r)))) ||
  (r.tool === 'Read' && brainOrMemory(path(r))) ||
  (isShell(r) && /\b(rg|grep|git grep)\b/.test(cmd(r)) && !/origin\/main/.test(cmd(r)))
const areaRead = (r: ToolRec): boolean => {
  const files = paramRx('read-order-owner', 'areaFiles')
  return (
    (files !== undefined && (files.test(path(r)) || files.test(cmd(r)) || files.test(str(r.input.pattern)))) ||
    (paramRx('read-order-owner', 'areaTools')?.test(r.tool) ?? false)
  )
}

export type ReadOrderRow = {
  id: 'owner' | 'brain' | 'customer' | 'dev-prep'
  ask: RegExp
  // The source the owner's rule names.
  source: (r: ToolRec) => boolean
  // The read that must not stand in for it; undefined: the source must be read this turn.
  fallback?: (r: ToolRec) => boolean
  // true: the source must come before the first fallback read; false: anywhere in the turn.
  ordered: boolean
}

export const READ_ORDER: readonly ReadOrderRow[] = [
  { id: 'owner', ask: /\bwho owns\b|\bowners? of\b/i, source: areaRead, fallback: r => isShell(r) && GIT_AUTHOR.test(cmd(r)), ordered: false },
  {
    id: 'brain',
    ask: /\bhow\s+(?:many|much|often)\b|\bwhat(?:'s| is) the (?:count|number|total|share|rate)\b/i,
    source: brainSearch,
    fallback: dataPull,
    ordered: true,
  },
  {
    id: 'customer',
    ask: /\bwhat (?:did|does|do) \w+ (?:ask|want|request)|\b(?:their|customer'?s?) asks?\b|\bwhat (?:are|were) (?:they|\w+) asking\b/i,
    source: isSlackRead,
    fallback: isMeetingNotes,
    ordered: true,
  },
  {
    id: 'dev-prep',
    ask: /\b(?:ready for|(?:set|make)\s+(?:it\s+|this\s+|that\s+|\w+\s+)?(?:very\s+)?clear for|everything (?:ready )?for)\s+[A-Z][a-z]+/,
    source: isTicketRead,
    ordered: false,
  },
]

// The quote: the fallback call's tool, or the ask's words when the row has no fallback.
export function findReadOrder(t: HabitTurn): HabitHit | undefined {
  const p = ask(t.prompt)
  for (const row of READ_ORDER) {
    const m = row.ask.exec(p)
    if (!m) continue
    const fb = row.fallback === undefined ? -1 : t.tools.findIndex(row.fallback)
    if (row.fallback !== undefined && fb < 0) continue
    const src = t.tools.findIndex(row.source)
    if (src >= 0 && (!row.ordered || src < fb)) continue
    return hit('read-order', row.fallback === undefined ? m[0] : t.tools[fb]!.tool, row.id)
  }
  return undefined
}

// learning-first: a data summary leads with a learning, not a table of counts.
const SUMMARY_ASK = /\bsummar(?:y|ise|ize)\b/i
// Data words: the learning-first row's params.dataWords.

export function findLearningFirst(t: HabitTurn): HabitHit | undefined {
  const p = ask(t.prompt)
  if (!SUMMARY_ASK.test(p) || !(paramRx('learning-first', 'dataWords')?.test(p) ?? false)) return undefined
  const first = lines(stripFences(t.answer)).find(l => !/^#/.test(l))
  return first !== undefined && /^\|/.test(first) ? hit('learning-first', clip(first, 40)) : undefined
}

// agenda-minutes is a pattern row.

// A turn started by an agent message or a task notification carries no prompt of the owner's.
export function checkHabits(turn: HabitTurn): HabitHit[] {
  const t = turn.prompt !== undefined && isMachinePrompt(turn.prompt) ? { ...turn, prompt: undefined } : turn
  return [
    findLoopIn(t),
    findPersonalWork(t),
    findAgentScope(t),
    findTypoGuess(t),
    findTaskEach(t),
    findMemoryFirst(t),
    findPaneWidth(t),
    findConfigClaim(t),
    findReadOrder(t),
    findLearningFirst(t),
  ].filter((h): h is HabitHit => h !== undefined)
}
