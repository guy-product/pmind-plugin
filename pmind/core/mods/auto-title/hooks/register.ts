import { atom, read, update } from 'claude-code'
import type { EngineInterface, PluginOptions, Register } from 'claude-code'

import type { AutoTitlePending } from '../types'
import { checkRule, homeOf, int, loadOrHint, section, type BrainConfig } from './shared/brain-config'
import { fire, type FireAnswer } from './shared/fires'
import { isMachinePrompt, LEAD_REMINDERS } from './shared/prompt'
import { titleFeedback, withCorrection } from './title-feedback'
import { titleRules } from './title-rules'
import { DEFAULT_RULES_FILE, SEED_RULES } from './title-seed'

// brain.config.json:
//   titles.rulesFile     the title rules file, relative to brainRoot; its "Session title rules"
//                        section (or the whole file) goes to Haiku. Unset or no config: the file
//                        DEFAULT_RULES_FILE under home, else the seed rules in title-seed.ts.
//   titles.examplesKept  how many example lines of that section go to Haiku, newest (last) first
//                        kept; unset: all
//   checks.<id>.rule     the rule each check names in its fire: harness-title, hand-title,
//                        retitle, feedback
//
// plugin.json userConfig:
//   model                the model that writes titles (default claude-haiku-5-5)
//   learnFromComments    a prompt that comments on the title is saved to the rules file (default on)
//
// The only title API the engine has is the `sessionTitle` field of a
// UserPromptSubmit (or SessionStart) result, read when that hook returns. So
// the turn is never held for the model:
//   1. first real prompt of an untitled session: title it at once with the
//      prompt's first three words, and start Haiku on a timer, off the turn;
//   2. Haiku's title is kept in $.state;
//   3. the next prompt, if the session still carries the last title we set
//      (nobody renamed it), swaps it for Haiku's title;
//   4. every 5 real prompts, Haiku is asked again, off the turn, on the last 5
//      prompts and the current title; the next prompt applies its answer if it
//      differs.
//   5. a title we did not set (a rename by the owner or by Claude, or a session that
//      already had a title) is never changed again, unless the whole title is a harness
//      name ("Subagent Handback").
//   6. a Haiku answer made of harness words ("Subagent Handback") is dropped.
//   7. a prompt that comments on the title ("the title should be X", "bad title", "keep the
//      title") is appended verbatim, with the date, to the rules file. "Should be X" sets X now
//      and keeps it; "keep" keeps the current title; any other comment asks Haiku again. Such a
//      prompt does not count toward the 5.

export const DEFAULT_MODEL = 'claude-haiku-5-5'
const TIMEOUT_MS = 15_000
const MAX_TITLE = 60
export const MOD = 'auto-title'
const EVERY = 5
const KEPT_CHARS = 1000
const STALE_MS = 60_000
// Rules plus a long tail of corrections: keep the rules at the top and the newest corrections.
const RULES_CAP = 12_000

const pending = atom({ plugin: 'auto-title', key: 'pending' } as const, null)

/** Prompt sources that a person wrote; the rest are machine-made turns. */
const REAL_SOURCES = new Set([undefined, 'user', 'sdk'])

export type Options = { model: string; learnFromComments: boolean }

/** The plugin's userConfig values, with bad or missing ones set to defaults. */
export const readOptions = (o: PluginOptions | undefined): Options => {
  const model = typeof o?.model === 'string' ? o.model.trim() : ''
  const learn = o?.learnFromComments
  return {
    model: model === '' ? DEFAULT_MODEL : model,
    learnFromComments: !(learn === false || (typeof learn === 'string' && /^(false|0|no|off)$/i.test(learn.trim()))),
  }
}

export const firstWords = (prompt: string): string =>
  prompt.split(/\s+/).filter(Boolean).slice(0, 3).join(' ')

const isMachineLine = (line: string): boolean => {
  const t = line.trimStart()
  return t !== '' && isMachinePrompt(t)
}

/**
 * The owner's own words in a prompt. Leading `<system-reminder>` blocks are dropped,
 * then everything from the first line that starts with a machine marker, so an
 * appended hand-back or reminder is cut and the text before it kept. A prompt
 * that opens with any other machine marker gives ''. A marker mid-line is the owner's
 * text and stays.
 */
export const ownWords = (prompt: string): string => {
  const lines = prompt.trim().replace(LEAD_REMINDERS, '').split('\n')
  const cut = lines.findIndex(isMachineLine)
  return (cut === -1 ? lines : lines.slice(0, cut)).join('\n').trim()
}

// `/review`, `/plugin:skill` or a folder's `/apps/web:deploy`; `/Users/me/a.ts fails` is a path.
const SLASH_COMMAND = /^\/(?:[^\s/]*|[\w-]+(?:\/[\w-]+)*:[\w:-]+)(?:\s|$)/

/** True for a prompt that never names a session: machine-made, empty, a slash command, a bare "load". */
export const isSkipped = (prompt: string): boolean => {
  const own = ownWords(prompt)
  if (own === '' || SLASH_COMMAND.test(own)) return true
  return own.toLowerCase().replace(/[\s\p{P}\p{S}]/gu, '') === 'load'
}

/**
 * Harness and tool words that never make a title (the title rules file). A model answer holding one
 * of these phrases, or made only of harness words, is rejected. A hand title is judged by
 * `isHarnessName` instead.
 */
const HARNESS_PHRASES = [
  'subagent handback', 'subagent hand back', 'handback', 'task notification', 'tool result', 'tool use', 'tool call',
  'agent message', 'system reminder', 'system notification', 'local command', 'command message',
]
const HARNESS_WORDS = new Set([
  'subagent', 'subagents', 'agent', 'agents', 'hand', 'back', 'handback', 'handbacks', 'task', 'tasks',
  'notification', 'notifications', 'tool', 'tools', 'result', 'results', 'message', 'messages',
  'system', 'reminder', 'reminders', 'report', 'final', 'session', 'sent',
])

export const isHarnessTitle = (title: string): boolean => {
  const words = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim().split(' ').filter(Boolean)
  if (words.length === 0) return true
  const spaced = ` ${words.join(' ')} `
  // A phrase as spaced words, or run together as one word ("TaskNotification").
  if (HARNESS_PHRASES.some(p => spaced.includes(` ${p} `) || words.includes(p.replaceAll(' ', '')))) return true
  return words.every(w => HARNESS_WORDS.has(w))
}

/**
 * A hand title that is only a harness name ("Subagent Handback", "TaskNotification"), so it may be
 * replaced. The phrase must be the whole title: "Tool Call Parser" and "Final Report" name a subject.
 */
export const isHarnessName = (title: string): boolean => {
  const name = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim()
  return HARNESS_PHRASES.some(p => name === p || name === p.replaceAll(' ', ''))
}

/** The model's reply as a title: first line, no quotes, 60 chars. */
export const cleanTitle = (text: string): string =>
  (text.trim().split('\n')[0] ?? '').replaceAll('"', '').slice(0, MAX_TITLE).trim()

type Cfg = { config: BrainConfig; brainRoot: string } | undefined

/** The config, read fresh; undefined when there is none. Never throws. */
const readConfig = async ($: EngineInterface): Promise<Cfg> => {
  try {
    const l = await loadOrHint($, MOD)
    return l.config === undefined ? undefined : { config: l.config, brainRoot: l.brainRoot }
  } catch {
    return undefined
  }
}

/** The config read at most once, on first use: one per prompt hook, one per model ask. */
const configOnce = ($: EngineInterface): (() => Promise<Cfg>) => {
  let p: Promise<Cfg> | undefined
  return () => (p ??= readConfig($))
}

/**
 * The rules file: config `titles.rulesFile`, else DEFAULT_RULES_FILE under home. `seeded` is true
 * for the default file, whose text is the seed rules until it exists. Undefined: no path at all.
 */
const rulesFile = async ($: EngineInterface, l: Cfg): Promise<{ path: string; kept?: number; seeded: boolean } | undefined> => {
  const titles = l === undefined ? {} : section(l.config, 'titles')
  const file = typeof titles.rulesFile === 'string' ? titles.rulesFile.trim().replace(/\\/g, '/') : ''
  if (file !== '' && l !== undefined) {
    const kept = int(titles, 'examplesKept', 0)
    const path = /^([A-Za-z]:)?\//.test(file) ? file : `${l.brainRoot}/${file.replace(/^\.\//, '')}`
    return { path, seeded: false, ...(kept > 0 ? { kept } : {}) }
  }
  try {
    const home = await homeOf($)
    return home === '' ? undefined : { path: `${home}/${DEFAULT_RULES_FILE}`, seeded: true }
  } catch {
    return undefined
  }
}

/** The text of the rules file; the seed for a default file not yet written; undefined when unreadable. */
const rulesText = async ($: EngineInterface, f: { path: string; seeded: boolean } | undefined): Promise<string | undefined> => {
  if (f === undefined) return SEED_RULES
  try {
    return String(await $.fs.read(f.path))
  } catch {
    return f.seeded ? SEED_RULES : undefined
  }
}

/** The rules text Haiku reads, cut by `titleRules` and RULES_CAP; '' when there is none. */
const readRules = async ($: EngineInterface, l: Cfg): Promise<string> => {
  const f = await rulesFile($, l)
  const text = await rulesText($, f)
  if (text === undefined) return ''
  const rules = titleRules(text, f?.kept)
  if (rules.length <= RULES_CAP) return rules
  const half = RULES_CAP / 2
  return `${rules.slice(0, half)}\n[...]\n${rules.slice(-half)}`
}

/** Appends a title comment to the rules file. True when written, false for a repeat. Never throws. */
const saveCorrection = async ($: EngineInterface, l: Cfg, own: string, current: string): Promise<boolean> => {
  try {
    const f = await rulesFile($, l)
    if (f === undefined) return false
    let text: string
    try {
      text = String(await $.fs.read(f.path))
    } catch {
      // A file that is there but cannot be read now stays as it is: writing would drop its rules.
      if (await $.fs.exists(f.path)) return false
      text = f.seeded ? SEED_RULES : '' // a named file that does not exist yet starts with the comment
    }
    const date = new Date(await $.clock.now()).toISOString().slice(0, 10)
    const next = withCorrection(text, own, current, date)
    if (next === undefined) return false
    await $.fs.write(f.path, next)
    return true
  } catch {
    return false
  }
}

/** One fire line for a title check, its rule from config `checks.<check>.rule`. Never throws. */
const logFire = async ($: EngineInterface, cfg: () => Promise<Cfg>, check: string, answer: FireAnswer, detail?: string): Promise<void> => {
  try {
    const l = await cfg()
    await fire($, { mod: MOD, check, answer, rule: checkRule(l?.config, check), ...(detail ? { detail } : {}) })
  } catch {
    // a log is never worth an error
  }
}

const TAIL = ' Follow these rules, examples and corrections exactly. Output only the title, no quotes or punctuation.'

const firstAsk = (prompt: string): string =>
  `Write a title for a work session that starts with the message below.${TAIL}

{RULES}

Message:
${prompt.slice(0, 2000)}`

const NO_HARNESS = ' Never use harness or tool words such as subagent handback, task notification, tool result or agent message,'
  + ' even if they appear in the messages: name the subject the messages are about.'

const retitleAsk = (current: string, recent: string[]): string =>
  `A work session is titled "${current}". Below are its last ${recent.length} messages.`
  + ` Keep the current title if it still names the overall work of the session.`
  + ` Write a new title only when the overall work changed, for example from research to a prototype.`
  + ` A new question inside the same work keeps the title.`
  + NO_HARNESS
  + `${TAIL}

{RULES}

Messages:
${recent.map((m, i) => `${i + 1}. ${m}`).join('\n')}`

/**
 * A fresh title from the recent prompts only: for a hand title that is a harness name, since that
 * title says nothing, and after a comment that judged the title `avoid`.
 */
const contextAsk = (recent: string[], avoid?: string): string =>
  `Write a title for a work session from its last ${recent.length} messages below: the overall work they are about.`
  + (avoid ? ` The user rejected the title "${avoid}"; write a different one.` : '')
  + NO_HARNESS
  + `${TAIL}

{RULES}

Messages:
${recent.map((m, i) => `${i + 1}. ${m}`).join('\n')}`

const askModel = async ($: EngineInterface, model: string, ask: string): Promise<string | undefined> => {
  const cfg = configOnce($)
  const rules = await readRules($, await cfg())
  const r = await $.model.complete({
    model,
    timeoutMs: TIMEOUT_MS,
    maxTokens: 30,
    prompt: ask.replace('{RULES}', () => rules),
  })
  if (!r.isAnswered) return undefined
  const title = cleanTitle(r.text)
  if (title === '') return undefined
  if (isHarnessTitle(title)) {
    await logFire($, cfg, 'harness-title', 'block')
    return undefined
  }
  return title
}

/** Ask Haiku off the turn; its answer (or `base` on failure) waits in $.state for the next prompt. */
const startHaiku = ($: EngineInterface, model: string, sessionId: string, round: number, base: string, ask: string): void => {
  $.clock.after(0, () => {
    void (async () => {
      let title = base
      try {
        title = (await askModel($, model, ask)) ?? base
      } catch {
        // a refused request: keep the title we have
      }
      // A rename since the ask started a new round: this answer is stale.
      await update($, pending, p => (p?.sessionId === sessionId && (p.round ?? 0) === round ? { ...p, title, asking: false } : p))
    })()
  })
}

export const register: Register = (on, options) => {
  const opts = readOptions(options)
  on('classic.UserPromptSubmit', async ($, e, next) => {
    const res = await next(e)
    if (res.block !== undefined || res.sessionTitle !== undefined || e.agent_id !== undefined) return res

    const cfg = configOnce($)
    const current = (e.session_title ?? '').trim()
    const held = await read($, pending)
    const mine: AutoTitlePending | null = held?.sessionId === e.session_id ? held : null
    const real = REAL_SOURCES.has(e.source) && !isSkipped(e.prompt)
    const own = ownWords(e.prompt)

    // A comment on the title: save it to the rules file and act on it. It is not a prompt about
    // the work, so it does not count toward the 5.
    const fb = real && opts.learnFromComments ? titleFeedback(own) : undefined
    if (fb !== undefined) {
      const saved = await saveCorrection($, await cfg(), own, current)
      await logFire($, cfg, 'feedback', 'allow', saved ? 'saved' : 'not saved')
      const base: AutoTitlePending = mine ?? { sessionId: e.session_id, fallback: current, count: 0, recent: [] }
      // A new round drops any Haiku answer asked before the comment.
      const round = (base.round ?? 0) + 1
      let state: AutoTitlePending = { ...base, title: undefined, asking: false, round }
      let out = res
      if (fb.kind === 'name') {
        const title = fb.title.slice(0, MAX_TITLE).trim()
        if (title !== current) out = { ...res, sessionTitle: title }
        state = { ...state, fallback: title, hand: true }
      } else if (fb.kind === 'keep') {
        state = { ...state, fallback: current || base.fallback, hand: true }
      } else {
        const fallback = current || base.fallback
        const recent = state.recent?.length ? state.recent : [own.slice(0, KEPT_CHARS)]
        state = { ...state, fallback, hand: false, asking: true, askedAt: await $.clock.now() }
        startHaiku($, opts.model, state.sessionId, round, fallback, contextAsk(recent, current || undefined))
      }
      const next2 = state
      await update($, pending, () => next2)
      return out
    }

    // Later prompt: apply Haiku's title, and every 5 real prompts ask again.
    // A title we did not set was set by hand: keep it for good, unless it is a harness name.
    if (mine !== null && current !== '') {
      let state: AutoTitlePending = mine
      let out = res
      if (current !== mine.fallback) {
        state = { ...state, fallback: current, title: undefined, asking: false, hand: true, round: (mine.round ?? 0) + 1 }
      } else if (mine.title !== undefined) {
        if (mine.title !== current) {
          out = { ...res, sessionTitle: mine.title }
          if ((mine.count ?? 1) > 1) await logFire($, cfg, 'retitle', 'allow')
        }
        state = { ...state, fallback: mine.title, title: undefined, hand: false }
      }
      if (real) {
        const count = (state.count ?? 1) + 1
        const recent = [...(state.recent ?? []), own.slice(0, KEPT_CHARS)].slice(-EVERY)
        state = { ...state, count, recent }
        // A reload or restart drops the timer that clears `asking`; without
        // this, one lost ask froze the title for the rest of the session.
        const now = await $.clock.now()
        const alive = state.asking === true && now - (state.askedAt ?? 0) < STALE_MS
        // A title set by hand stays for good unless it is a harness name.
        const locked = state.hand === true && !isHarnessName(state.fallback)
        if (count % EVERY === 0 && locked) await logFire($, cfg, 'hand-title', 'allow')
        if (count % EVERY === 0 && !alive && !locked) {
          state = { ...state, asking: true, askedAt: now }
          const ask = isHarnessTitle(state.fallback) ? contextAsk(recent) : retitleAsk(state.fallback, recent)
          startHaiku($, opts.model, mine.sessionId, state.round ?? 0, state.fallback, ask)
        }
      }
      const saved = state
      await update($, pending, () => saved)
      return out
    }

    if (!real) return res

    // First real prompt of a session titled by hand: keep the title for good
    // (rule 5); the count runs only so a harness-name title is replaced at
    // the 5-prompt mark.
    if (current !== '') {
      const sessionId = e.session_id
      await update($, pending, () => ({
        sessionId, fallback: current, hand: true, count: 1, recent: [own.slice(0, KEPT_CHARS)],
      }))
      return res
    }

    // First real prompt of an untitled session.

    const fallback = firstWords(own)
    const sessionId = e.session_id
    await update($, pending, () => ({
      sessionId, fallback, asking: true, count: 1, recent: [own.slice(0, KEPT_CHARS)],
    }))
    startHaiku($, opts.model, sessionId, 0, fallback, firstAsk(own))

    return { ...res, sessionTitle: fallback }
  }).catch(($, e, next) => next(e))
}
