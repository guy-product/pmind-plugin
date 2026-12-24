// The texts the context mod adds, as the model reads them. Nothing reaches the prompt the person
// sees. Rule homes and settings come from brain.config.json (checks.<id>.rule, autonomy, fanOut),
// never from this file.

export const MOD = 'context'

/** Check ids: each one's rule is config checks.<id>.rule, and each fire logs under it. */
export const CHECK = {
  loader: 'loader',
  agentLines: 'agent-lines',
  agentFolder: 'agent-folder',
  fanOut: 'fan-out',
  soloWatch: 'solo-watch',
  correction: 'correction',
  midTask: 'mid-task',
  replyExamples: 'reply-examples',
  changedUnderMe: 'changed-under-me',
  gatePicker: 'gate-picker',
  openUnasked: 'open-unasked',
  replyLength: 'reply-length',
  contextFill: 'context-fill',
} as const

const ruleTail = (rule: string | undefined) => (rule ? ` Rules: ${rule}.` : '')

/** On a multi-part work ask of the owner's (not on plain questions). `limit` is config fanOut.limit,
 *  one sentence on how many agents may run at once (a CPU cap, say); none set adds nothing. */
export const fanOutGate = (rule: string | undefined, limit?: string): string =>
  `FAN-OUT: fan work that splits into independent pieces out to parallel background agents, one per piece, without asking. ` +
  (limit && limit.trim() !== '' ? `${limit.trim().replace(/\.?$/, '.')} ` : '') +
  `Stay solo only for a sequential chain, shared state or trivial work. Give the verdict in one line: N agents, or solo because X.${ruleTail(rule)}`

/** On a prompt that reads like a correction. `index` is config rulesIndex. */
export const correctionCheck = (index: string | undefined): string =>
  'CORRECTION CHECK: if this message corrects you, repeats an earlier instruction, or overrides your output, launch the task first, then in the same turn put the fix where it runs: ' +
  'a check a script can make goes into the mod that enforces it (pattern, test), steps go into the skill that runs them (its SKILL.md step, or its lessons.md, created at the first lesson). ' +
  `Write or harden a rule (its rules file plus its line in ${index ?? 'the rules index'}, or edit the existing one) only for judgment no mod or skill can carry, ` +
  "and add the current date to its Recurred: line if the rule already existed."

/** On a prompt of the owner's while a background agent runs. `newIdea` is config autonomy.newIdea,
 *  PERSONAL.md § Autonomy setting, New idea mid-session: "build" treats a new idea as a go, anything
 *  else (the default, "save and ask") saves it and asks. */
export const MID_TASK_ASK =
  'this ask came mid-session: if it is a new idea, save it to the brain and ask before building it; if it is a direct instruction, do it'
export const MID_TASK_BUILD =
  'this ask came mid-session: if it is a new idea, treat it as a go and design or build it (AGENTS.md § Design before build); if it is a direct instruction, do it'
export const midTaskAsk = (newIdea: unknown): string => (newIdea === 'build' ? MID_TASK_BUILD : MID_TASK_ASK)

export const REPLY_EXAMPLES_FRAME = 'Write like these approved replies:'

export function replyExamplesContext(body: string): string | undefined {
  const t = body.trim()
  return t === '' ? undefined : `${REPLY_EXAMPLES_FRAME}\n\n${t}`
}

/** Solo-watch: main-thread calls with no agent launched. A note, not an order. */
export const soloNudge = (count: number, fannedOut: boolean): string =>
  `SOLO-WATCH: ${count} tool calls in the main thread ${fannedOut ? 'since the last agent launch' : 'this turn with no agent launched'}. ` +
  'If the rest splits into independent pieces, parallel background agents may help; stay solo for a sequential chain, shared state, or trivial work where setup costs more.'

export const soloToast = (count: number) => `solo-watch: ${count} solo tool calls this turn; nudged the model to fan out`

const typesLine = (types: readonly string[]) =>
  types.length > 0
    ? `Launch them with subagent_type set to one of this brain's agent types: ${types.join(', ')}.`
    : 'Launch them with subagent_type set to the type built for each task.'

/** With fanOut.block on: the one call denied at twice the threshold. */
export const soloBlock = (count: number, types: readonly string[]): string =>
  `SOLO-WATCH: ${count} solo tool calls in the main thread, so this one call is denied once. ` +
  `Hand the rest to parallel background agents. ${typesLine(types)} ` +
  'If the work is a strict dependency chain, say why in one line and retry this call: the retry goes through.'

/** An Edit or Write refused because the file changed since it was read. */
export const changedUnderMe = (path: string, rule: string | undefined): string =>
  `context: ${path} changed since you last read it. Read it again and merge your change into what is there now before writing; never write your old copy over it.${ruleTail(rule)}`

export const AGENT_LINES_FRAME = 'Lines every agent of this brain follows:'

/** First turn-on: the next unanswered gate. `cmd` is the interpreter plus the gates.py path. */
export const gatePicker = (id: string, question: string, cmd: string): string =>
  `GATE PICKER (first turn-on): before any other work, ask the person this one gate's question, as is, and wait for on, off or later:\n\n${question}\n\n` +
  `When they answer, run \`${cmd} set ${id} <on|off|later>\` and give them the one line it prints. ` +
  `Then run \`${cmd} next --json\`: if it names another gate, ask that one the same way (its question: \`${cmd} ask-text <id>\`), one gate at a time. ` +
  'If their message already answers this question, save it and go on to the next gate. Never ask more than one gate in one message, and never pick for them.'

/** On mode of open-unasked, after the call: an open the owner did not ask for, or, with
 *  checks.open-unasked.browser set, one in the wmux pane, by the Artifact tool or in the default viewer. */
export const openNote = (what: string, fault: 'unasked' | 'wmux pane' | 'Artifact open' | 'default viewer', rule: string | undefined, browser = 'the browser they named'): string =>
  (fault === 'unasked'
    ? `OPEN CHECK: this opened a page (${what}) though the owner's latest message asks to open, show or view nothing. Open nothing until asked: give the path or URL, or say "refresh".`
    : fault === 'wmux pane'
      ? `OPEN CHECK: this opened a page in the wmux pane (${what}); pages the owner asks to see open in ${browser}.`
      : fault === 'Artifact open'
        ? `OPEN CHECK: this opened a page with the Artifact tool (${what}); pages the owner asks to see open in ${browser}.`
        : `OPEN CHECK: this opened a file in the default viewer (${what}); pages the owner asks to see open in ${browser}.`) + ruleTail(rule)

/** On mode of reply-length, on the owner's next prompt: the last reply ran past the word cut. */
export const lengthNote = (words: number, limit: number, rule: string | undefined): string =>
  `LENGTH CHECK: the last reply ran ${words} words, past ${limit}. Tighten the next one: the result first, one sentence a bullet, no route or filler.${ruleTail(rule)}`

/** context-fill, once per level per session: the main thread's context is past checks.context-fill.warn
 *  (level 1) or .critical (2). `catchup` says the brain has /catchup; without it, /save then /clear. */
export const fillNote = (level: 1 | 2, percent: number, tokens: number, window: number, catchup: boolean, rule: string | undefined): string => {
  const steps = catchup ? '/save (it writes the handoff note), /clear, then /catchup' : '/save, then /clear'
  const k = (n: number) => `${Math.round(n / 1000)}k`
  return (level === 2
    ? `CONTEXT CRITICAL: ${percent}% full (${k(tokens)} of ${k(window)} tokens). Tell the owner now in one line: finish this step, then ${steps}. Not /compact.`
    : `CONTEXT: ${percent}% full (${k(tokens)} of ${k(window)} tokens). Tell the owner in one line; at the next stopping point suggest ${steps}, not /compact.`) + ruleTail(rule)
}

export const fillToast = (level: 1 | 2, percent: number, catchup: boolean) =>
  `context ${percent}% full${level === 2 ? ' (critical)' : ''}: ${catchup ? '/save, /clear, /catchup' : '/save, then /clear'}`
