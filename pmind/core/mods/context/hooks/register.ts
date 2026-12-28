import type { EngineInterface, Register } from 'claude-code'
import { checkRule, hintIfMissing, loadConfig, norm, relToBrain, section, type Loaded } from './shared/brain-config'
import { fire, type FireAnswer } from './shared/fires'
import { acts } from './shared/scope'
import { isCorrection, isOwnerPrompt, ownerWords } from './shared/correction'
import { LEAD_REMINDERS } from './shared/prompt'
import { chain } from './shared/combine'
import { isMultiPartWork } from './multi-part'
import { bodyOf, folderNote, forget, globBase, loadRules, loopOf, matches, matchesFolder, note, reserve, rulesRootsOf, touchedPath, type Rule } from './loader'
import { DEFAULT_TYPE, enqueue, dequeue, foldersNamed, rulesIn, take, type Queued } from './agents'
import { FAN_OUT_TOOLS, countCall, hasPending, launched, resetSolo, settings, takePending } from './solo'
import { gatePickerContext } from './gates'
import { publishPreToolUse } from './publish'
import {
  AGENT_LINES_FRAME,
  CHECK,
  midTaskAsk,
  MOD,
  changedUnderMe,
  correctionCheck,
  fanOutGate,
  lengthNote,
  openNote,
  replyExamplesContext,
  fillNote,
  fillToast,
} from './texts'
import { fillOf, fillSettings, levelDue, resetFill, windowOf, type Fill } from './fill'
import { excerpt, openBrowser, openFault, pageOpen, replyWords, wordCut } from './watch'

// The context mod: what the model reads, never what it may do. Denies are the gate's.
//   tool.call            the loader (loader.ts), solo-watch (solo.ts), the rules folders an Agent
//                        brief names (agents.ts), the changed-under-me note
//   classic.SubagentStart  agent lines and the named folders
//   classic.UserPromptSubmit  fan-out gate on a multi-part ask, correction check, mid-task note,
//                        the gate picker, context fill (fill.ts), reply examples
//   classic.PreToolUse   the publish check (publish.ts): asks on a first publish or a sharing change
//   classic.Stop         reply-length (watch.ts): a main-thread reply past the word cut
//   tool.call also runs open-unasked (watch.ts): a page opened the owner did not ask for
//   classic.SessionStart the gate picker (gates.ts). The brain pull, top recurring rules and the
//                        brain's commits are core/scripts/startup.py's, the brain's SessionStart hook
// Never blocks, except solo-watch's one deny at twice the threshold when fanOut.block is on, and
// the publish check's ask (or deny, when its checks.json row says block).
// Every value comes from brain.config.json; every note logs one fire naming checks.<id>.rule.

// acts (shared/scope.ts): the session-wide notes run in a session inside the brain, or one in the home folder.
export { CHECK, MOD, acts }

type Any$ = EngineInterface

function log($: Any$, l: Loaded, check: string, answer: FireAnswer, detail?: string): Promise<boolean> {
  return fire($, { mod: MOD, check, answer, rule: checkRule(l.config as Record<string, unknown>, check), ...(detail ? { detail } : {}) })
}

const cfg = (l: Loaded) => l.config as Record<string, unknown>

/** How a prompt note runs: config checks.<id>.mode, "on" (detect, add the note, log warn), "log"
 *  (detect and log allow with a prompt excerpt, add no note) or "off" (nothing). A mode set wins;
 *  with none, checks.<id>.off true is "off", else `fallback` ("on" for the prompt notes; "off" for
 *  open-unasked and reply-length, which run only once a brain sets their mode). */
export type CheckMode = 'on' | 'log' | 'off'
export const checkMode = (config: Record<string, unknown>, id: string, fallback: CheckMode = 'on'): CheckMode => {
  const s = section(section(config, 'checks'), id)
  if (s.mode === 'on' || s.mode === 'log' || s.mode === 'off') return s.mode
  return s.off === true ? 'off' : fallback
}

// The owner's latest prompt, for open-unasked; reply-length notes owed to the next prompt (on mode).
let ownerLast: string | undefined
let lengthOwed: string[] = []

/** Test reset. */
export function resetWatch(): void {
  ownerLast = undefined
  lengthOwed = []
  resetFill()
}

const TAIL_BYTES = 2 * 1024 * 1024

/** The newest fill, read from the transcript's end. $.fs.read rejects an answer over 4 MiB, so a long
 *  session is read by ranges, going back until one holds a usage or compaction record. The ranges
 *  overlap by half, so a record cut by one edge is whole in the next, up to 1 MiB of it. */
async function lastFill($: Any$, path: string): Promise<Fill> {
  const { size } = await $.fs.stat(path)
  if (size <= TAIL_BYTES) return fillOf(String(await $.fs.read(path)))
  for (let offset = size - TAIL_BYTES; ; offset = Math.max(0, offset - TAIL_BYTES / 2)) {
    const f = fillOf(String(await $.fs.read(path, { offset, length: TAIL_BYTES })))
    if (f.tokens > 0 || f.compacted || offset === 0) return f
  }
}

/** context-fill, main thread only: the transcript's newest fill against the window; one note at
 *  checks.context-fill.warn and one at .critical per session. "log": one allow fire, no note. */
async function fillCheck($: Any$, l: Loaded, e: any, add: string[]): Promise<void> {
  if (e?.agent_id !== undefined || typeof e?.transcript_path !== 'string') return
  const mode = checkMode(cfg(l), CHECK.contextFill)
  if (mode === 'off') return
  const s = fillSettings(section(section(cfg(l), 'checks'), CHECK.contextFill))
  const f = await lastFill($, e.transcript_path)
  const window = windowOf(s.window, await $.env.get('CLAUDE_CODE_AUTO_COMPACT_WINDOW'), f.model)
  const percent = Math.floor((f.tokens * 100) / window)
  const level = levelDue(String(e.session_id ?? e.transcript_path), percent, s)
  if (level === 0) return
  const detail = `${percent}% of ${window} tokens${level === 2 ? ', critical' : ''}`
  if (mode === 'log') {
    await log($, l, CHECK.contextFill, 'allow', detail)
    return
  }
  const catchup = await $.fs.exists(`${l.brainRoot}/.claude/commands/catchup.md`).catch(() => false)
  add.push(fillNote(level, percent, f.tokens, window, catchup, checkRule(cfg(l), CHECK.contextFill)))
  try {
    $.ui.toast(fillToast(level, percent, catchup))
  } catch {
    // a toast that fails changes nothing
  }
  await log($, l, CHECK.contextFill, 'warn', detail)
}

/** open-unasked, after a call that ran: in log mode one allow fire with the call and the owner's
 *  words; in on mode a warn fire and the note. Returns the note to add, if any. */
async function openCheck($: Any$, l: Loaded, call: Record<string, unknown>): Promise<string | undefined> {
  const mode = checkMode(cfg(l), CHECK.openUnasked, 'off')
  if (mode === 'off') return undefined
  const o = pageOpen(call)
  if (o === undefined) return undefined
  const browser = openBrowser(cfg(l))
  const fault = openFault(o, ownerLast === undefined ? undefined : ownerWords(ownerLast), browser)
  if (fault === undefined) return undefined
  const detail = `${fault}: ${o.what} | owner: ${promptExcerpt(ownerLast) || '(no prompt)'}`
  if (mode === 'log') {
    await log($, l, CHECK.openUnasked, 'allow', detail)
    return undefined
  }
  await log($, l, CHECK.openUnasked, 'warn', detail)
  return openNote(o.what, fault, checkRule(cfg(l), CHECK.openUnasked), browser)
}

/** reply-length at Stop, main thread only: a reply past checks.reply-length.words. Log mode: one
 *  allow fire with the count and the reply's start; on mode: a warn fire and a note on the next prompt. */
export async function lengthStop($: Any$, e: any, next: any) {
  const r = await next(e)
  if (e?.agent_id !== undefined || typeof e?.last_assistant_message !== 'string') return r
  const l = await loadConfig($)
  if (!l || !acts(l)) return r
  const mode = checkMode(cfg(l), CHECK.replyLength, 'off')
  if (mode === 'off') return r
  const words = replyWords(e.last_assistant_message)
  const limit = wordCut(cfg(l))
  if (words <= limit) return r
  const detail = `${words} words, cut ${limit} | ${excerpt(e.last_assistant_message, 100)}`
  await log($, l, CHECK.replyLength, mode === 'log' ? 'allow' : 'warn', detail)
  if (mode === 'on') lengthOwed.push(lengthNote(words, limit, checkRule(cfg(l), CHECK.replyLength)))
  return r
}

/** A prompt note the owner turned off: checkMode is "off". */
export const checkOff = (config: Record<string, unknown>, id: string): boolean => checkMode(config, id) === 'off'

/** The fire detail in log mode: the owner's words, one line, at most 120 characters. */
export const promptExcerpt = (prompt: string | undefined): string => {
  const t = ownerWords(prompt ?? '').replace(/\s+/g, ' ').trim()
  return t.length <= 120 ? t : `${t.slice(0, 119)}\u2026`
}

/** One prompt note: in "on" mode add the text and log warn; in "log" mode log allow with the
 *  excerpt and add nothing; "off" or no match, nothing. */
async function promptNote($: Any$, l: Loaded, id: string, matched: () => boolean | Promise<boolean>, text: () => string, prompt: string | undefined, add: string[]): Promise<void> {
  const mode = checkMode(cfg(l), id)
  if (mode === 'off' || !(await matched())) return
  if (mode === 'log') {
    await log($, l, id, 'allow', promptExcerpt(prompt))
    return
  }
  add.push(text())
  await log($, l, id, 'warn')
}

const stringAt = (config: Record<string, unknown>, key: string): string | undefined => {
  const v = config[key]
  return typeof v === 'string' && v.trim() !== '' ? v.trim().replace(/\\/g, '/').replace(/^\.\//, '') : undefined
}

async function readBrainFile($: Any$, l: Loaded, rel: string | undefined): Promise<string | undefined> {
  if (!rel) return undefined
  try {
    return String(await $.fs.read(`${l.brainRoot}/${rel}`))
  } catch {
    return undefined
  }
}

function rulesOf($: Any$, l: Loaded): Promise<Rule[]> {
  return loadRules($, l.brainRoot, rulesRootsOf(cfg(l)))
}

// Claude Code loads .claude/rules/ by itself in a session whose folder is the brain root, so the
// loader leaves that root out there. In the home folder, a brain subfolder or any other folder
// nothing else loads it, so the loader keeps it.
export const NATIVE_ROOT = '.claude/rules'
const folderOf = (p: string | null | undefined) => (p ?? '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
export const nativeLoads = (l: Pick<Loaded, 'cwd' | 'brainRoot'> & Partial<Pick<Loaded, 'root'>>): boolean => folderOf(l.root ?? l.cwd) !== '' && folderOf(l.root ?? l.cwd) === folderOf(l.brainRoot)

// ---------------------------------------------------------------------------
// tool.call links

const CHANGED = /modified since (?:it was )?(?:last )?read|(?:has been|was) (?:modified|changed) since|changed since (?:it was |you )?(?:last )?read/i
const WRITES: ReadonlySet<string> = new Set(['Edit', 'Write', 'MultiEdit'])
const changedRef = { plugin: 'context', key: 'changedNoted' } as const

/** The brain-relative path a call touches, or undefined. */
function relOf(call: Record<string, unknown>, l: Loaded): string | undefined {
  let p = touchedPath(call)
  if (p === undefined && call.tool === 'Glob') p = globBase(call.pattern)
  if (p === undefined) return undefined
  return relToBrain(norm(p, l.cwd, l.home, l.win), l.brainRoot)
}

async function loaderAdds($: Any$, l: Loaded, call: Record<string, unknown>, rel: string): Promise<string[]> {
  const dirTool = call.tool === 'Grep' || call.tool === 'Glob'
  const skipNative = nativeLoads(l)
  const hit = (await rulesOf($, l)).filter(r => !(skipNative && r.root === NATIVE_ROOT) && (dirTool ? matchesFolder(r, rel, call.tool === 'Glob' ? call.pattern : call.glob) : matches(r, rel)))
  if (!hit.length) return []
  const fresh = await reserve($, loopOf(call.agentId), hit)
  for (const r of fresh) await log($, l, CHECK.loader, 'allow', r.path)
  return fresh.map(r => note(r, rel, l.brainRoot))
}

async function changedAdds($: Any$, l: Loaded | undefined, call: Record<string, unknown>, r: { isError?: boolean; text?: string }): Promise<string[]> {
  if (!WRITES.has(String(call.tool)) || r.isError !== true || !CHANGED.test(String(r.text ?? ''))) return []
  const path = typeof call.file_path === 'string' ? call.file_path : 'the file'
  const key = `${loopOf(call.agentId)}:${path}`
  const held = await $.state.get(changedRef)
  const seen = held.value ?? []
  if (seen.includes(key)) return []
  if (!(await $.state.set(changedRef, [...seen, key], { ifVersion: held.version })).isSet) return []
  if (l) await log($, l, CHECK.changedUnderMe, 'warn', path)
  return [changedUnderMe(path, l ? checkRule(cfg(l), CHECK.changedUnderMe) : undefined)]
}

const withContext = <R extends { context?: readonly string[]; deny?: unknown }>(r: R, add: readonly string[]): R =>
  add.length === 0 || r.deny !== undefined ? r : ({ ...r, context: [...(r.context ?? []), ...add] } as R)

export async function contextToolCall($: Any$, e: any, next: any) {
  const call = e as Record<string, unknown>
  const tool = String(call.tool)
  const main = call.agentId === undefined
  const l = await loadConfig($)

  // An Agent brief's rules folders: queued before the call, since the subagent starts inside it. A
  // brief that names none waits in the queue too while its call runs, so a sibling of the same type
  // launched beside it keeps its own folder. A launch that ran starts solo-watch's count over.
  if (FAN_OUT_TOOLS.has(tool)) {
    let q: Queued | undefined
    if (l && acts(l) && tool === 'Agent' && typeof call.prompt === 'string') {
      const type = typeof call.subagent_type === 'string' && call.subagent_type ? call.subagent_type : DEFAULT_TYPE
      const folders = await rulesOf($, l).then(rules => foldersNamed(String(call.prompt), rules), () => [])
      q = { id: String(call.tool_use_id ?? ''), type, folders }
      await enqueue($, q).catch(() => undefined)
    }
    const r = await next(e)
    const ran = r.deny === undefined && r.isError !== true
    if (q && (!ran || q.folders.length === 0)) await dequeue($, q).catch(() => undefined)
    if (ran && main) launched()
    return r
  }

  // Solo-watch counts main-thread calls in sessions it acts in, unless checks.solo-watch is off.
  if (main && l && acts(l) && !checkOff(cfg(l), CHECK.soloWatch)) {
    const step = countCall($, settings(cfg(l)))
    if (step.kind === 'deny') {
      await log($, l, CHECK.soloWatch, 'block', tool)
      return { deny: step.text }
    }
    if (step.kind === 'nudge') await log($, l, CHECK.soloWatch, 'warn', tool)
  }

  const r = await next(e)
  const add: string[] = []
  try {
    if (l && r.deny === undefined && r.isError !== true) {
      const rel = relOf(call, l)
      if (rel !== undefined) add.push(...(await loaderAdds($, l, call, rel)))
    }
  } catch {
    // the loader never blocks: a failed read adds nothing
  }
  try {
    add.push(...(await changedAdds($, l, call, r)))
  } catch {
    // nothing added
  }
  try {
    if (l && acts(l) && r.deny === undefined && r.isError !== true) {
      const n = await openCheck($, l, call)
      if (n !== undefined) add.push(n)
    }
  } catch {
    // the open check never blocks
  }
  if (main && r.deny === undefined && hasPending()) add.push(takePending()!)
  return withContext(r, add)
}

// ---------------------------------------------------------------------------
// Prompts, session start, subagent start

async function agentsRunning($: Any$): Promise<boolean> {
  try {
    return (await $.agent.list()).some(a => a.status === 'running')
  } catch {
    return false
  }
}

/** The gate picker: the next unanswered gate's question, main thread only. Never throws. */
async function addGate($: Any$, l: Loaded, add: string[]): Promise<void> {
  const g = await gatePickerContext($, l.brainRoot, l.win)
  if (!g) return
  add.push(g.text)
  await log($, l, CHECK.gatePicker, 'warn', g.id)
}

/** When the reply examples ride along: config checks.reply-examples.every, "prompt" (the default:
 *  every prompt of the owner's) or "session" (the first prompt of a session, and again after a
 *  /clear or a compaction of the main thread, which forget what was shown). */
export const examplesEvery = (config: Record<string, unknown>): 'prompt' | 'session' => {
  const v = section(section(config, 'checks'), CHECK.replyExamples).every
  const one = Array.isArray(v) ? v[0] : v
  return typeof one === 'string' && one.trim().toLowerCase() === 'session' ? 'session' : 'prompt'
}

export async function promptSubmit($: Any$, e: any, next: any) {
  const r = await next(e)
  if (!isOwnerPrompt(e)) return r
  if (e.agent_id === undefined) ownerLast = typeof e.prompt === 'string' ? e.prompt : undefined
  const l = await loadConfig($)
  if (!l || !acts(l)) return r
  const c = cfg(l)
  const add: string[] = lengthOwed
  lengthOwed = []
  const limit = section(c, 'fanOut').limit
  await promptNote($, l, CHECK.fanOut, () => isMultiPartWork(String(e.prompt ?? '').replace(LEAD_REMINDERS, '')), () => fanOutGate(checkRule(c, CHECK.fanOut), typeof limit === 'string' ? limit : undefined), e.prompt, add)
  await promptNote($, l, CHECK.correction, () => isCorrection(e.prompt), () => correctionCheck(stringAt(c, 'rulesIndex')), e.prompt, add)
  await promptNote($, l, CHECK.midTask, () => agentsRunning($), () => midTaskAsk(section(c, 'autonomy').newIdea), e.prompt, add)
  await addGate($, l, add)
  await fillCheck($, l, e, add).catch(() => undefined)
  const examplesPath = stringAt(c, 'replyExamples')
  const examples = await readBrainFile($, l, examplesPath)
  const ex = examples === undefined ? undefined : replyExamplesContext(bodyOf(examples))
  if (ex !== undefined && (examplesEvery(c) === 'prompt' || (await reserve($, 'main', [{ path: `${CHECK.replyExamples}:${examplesPath}` }])).length)) {
    add.push(ex)
    await log($, l, CHECK.replyExamples, 'allow')
  }
  return add.length === 0 ? r : { ...r, additionalContext: [...(r.additionalContext ?? []), ...add] }
}

export async function soloPromptSubmit(_$: Any$, e: any, next: any) {
  resetSolo()
  return next(e)
}

export async function sessionStart($: Any$, e: any, next: any) {
  const r = await next(e)
  const l = await loadConfig($)
  if (!l || !acts(l)) return r
  const add: string[] = []
  // The gate picker is the main thread's: a subagent never gets it.
  if (e?.agent_id === undefined) await addGate($, l, add)
  return add.length === 0 ? r : { ...r, additionalContext: [...(r.additionalContext ?? []), ...add] }
}

export async function subagentStart($: Any$, e: any, next: any) {
  const r = await next(e)
  const l = await loadConfig($)
  if (!l || !acts(l)) return r
  const loop = loopOf(e.agent_id)
  const add: string[] = []
  const linesPath = stringAt(cfg(l), 'agentLines')
  const lines = await readBrainFile($, l, linesPath)
  if (linesPath && lines !== undefined && bodyOf(lines) !== '' && (await reserve($, loop, [{ path: linesPath }])).length) {
    add.push(`${AGENT_LINES_FRAME}\n\n${bodyOf(lines)}`)
    await log($, l, CHECK.agentLines, 'allow')
  }
  const q = await take($, typeof e.agent_type === 'string' && e.agent_type ? e.agent_type : DEFAULT_TYPE)
  if (q) {
    const rules = await rulesOf($, l)
    for (const folder of q.folders) {
      for (const rule of await reserve($, loop, rulesIn(rules, folder))) {
        add.push(folderNote(rule, folder, l.brainRoot))
        await log($, l, CHECK.agentFolder, 'allow', rule.path)
      }
    }
  }
  return add.length === 0 ? r : { ...r, additionalContext: [...(r.additionalContext ?? []), ...add] }
}

// ---------------------------------------------------------------------------

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await hintIfMissing($, MOD)
    return started
  }).catch(($, e, next) => next(e))

  // A /clear drops every loop's rules from context; a compaction drops that loop's.
  on('session.end', async ($, e, next) => {
    const r = await next(e)
    if (e.reason === 'clear') await forget($)
    return r
  }).catch(($, e, next) => next(e))

  on('session.compact', async ($, e, next) => {
    const r = await next(e)
    if (e.trigger !== 'precompute' && !('skip' in r)) await forget($, loopOf(e.agentId))
    return r
  }).catch(($, e, next) => next(e))

  on('turn.start', ($, e, next) => {
    if (e.agentId === undefined) resetSolo()
    return next(e)
  }).catch(($, e, next) => next(e))

  on('tool.call', ($, e, next) => contextToolCall($, e, next)).catch(($, e, next) => next(e))

  on('classic.UserPromptSubmit', ($, e, next) =>
    chain(e, next, [
      { run: (x, n) => promptSubmit($, x, n), onError: (x, n) => n(x) },
      { run: (x, n) => soloPromptSubmit($, x, n), onError: (x, n) => n(x) },
    ]),
  ).catch(($, e, next) => next(e))

  on('classic.SessionStart', ($, e, next) => sessionStart($, e, next)).catch(($, e, next) => next(e))

  // The publish check (publish.ts): a first publish or a sharing change asks, per the
  // checks.json row artifact-publish. A failed check leaves the call to the permission settings.
  on('classic.PreToolUse', ($, e, next) => publishPreToolUse($, e, next)).catch(($, e, next) => next(e))

  on('classic.SubagentStart', ($, e, next) => subagentStart($, e, next)).catch(($, e, next) => next(e))

  on('classic.Stop', ($, e, next) => lengthStop($, e, next)).catch(($, e, next) => next(e))
}
