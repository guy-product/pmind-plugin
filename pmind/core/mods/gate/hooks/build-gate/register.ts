import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import type {} from '../../types'
import {
  askCommitStopped, askStopped, denyFailed, changes, designCheckedPath, designWarning, gatedCommand, gatedCommit, gatedPath, norm, readPrompt,
} from './gate'
import { homeOf } from '../shared/brain-config'

// Rule build-only-on-their-word, everywhere, not only when the prototype skill
// loads (SKILL § 6. Stop rule). Each of the owner's prompts sets the session's
// go state: a go word sets 'go', a stop phrase ("good enough") sets 'stop',
// neither leaves it. A build step (Write, Edit or MultiEdit under a prototype
// or demo folder, proto.sh serve or publish, an npm or vite build there) runs
// with a warning in 'stop' (after "good enough", until their next go word); with
// no go word it runs. A warning, not a prompt, so auto-approve cannot pass it silently.
// classic.PreToolUse fires for the main
// thread and every subagent, and $.state is the session's, so build agents
// are gated by the owner's main-thread prompts.

const goKey = { plugin: 'gate', key: 'go' } as const

// Machine-made prompts are not the owner's: a <task-notification>, a subagent's hand-back, a peer or
// channel message. Source 'system' is machine; the text is checked whatever the source says, since
// a hand-back can arrive as source 'user' and open with <system-reminder> blocks (for example
// "<system-reminder>...</system-reminder>\nAnother Claude session sent a message" passed a prefix
// check as the owner's prompt). A prompt of only reminders is machine too. isMachinePrompt is hooks/prompt.ts,
// the one copy in the gate.
import { isMachinePrompt } from '../shared/prompt'
export { isMachinePrompt }
function isOwnersPrompt(e: { prompt?: string; source?: string; agent_id?: string }): boolean {
  if (e.agent_id !== undefined || e.source === 'system') return false
  return !isMachinePrompt(e.prompt ?? '')
}

const WRITE_TOOLS = new Set(['Write', 'Edit', 'MultiEdit'])

type Pre = HookOf<'classic.PreToolUse'>
type Prompt = HookOf<'classic.UserPromptSubmit'>
type Call = HookOf<'tool.call'>

// Registered by the gate's register, chained on 'classic.UserPromptSubmit'.
export async function buildPromptSubmit($: EngineInterface, e: Parameters<Prompt>[1], next: Parameters<Prompt>[2]) {
  if (isOwnersPrompt(e) && typeof e.prompt === 'string') {
    const said = readPrompt(e.prompt)
    if (said) await $.state.set(goKey, said)
  }
  return next(e)
}
export function buildPromptSubmitCatch($: EngineInterface, e: Parameters<CatchHandler<Prompt>>[1], next: Parameters<CatchHandler<Prompt>>[2]) {
  return next(e) // a failed write leaves the old state
}

// After "good enough" the call runs and the stop rule rides along as additionalContext, unless
// something beneath denies.
async function warnBuild(e: Parameters<Pre>[1], next: Parameters<Pre>[2], warn: string) {
  const below = await next(e)
  if (below.deny !== undefined) return below
  return { ...below, additionalContext: [...(below.additionalContext ?? []), warn] }
}

// Registered by the gate's register, chained on 'classic.PreToolUse'.
export async function buildPreToolUse($: EngineInterface, e: Parameters<Pre>[1], next: Parameters<Pre>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  const isWrite = WRITE_TOOLS.has(tool)
  if (!isWrite && tool !== 'Bash' && tool !== 'PowerShell') return next(e)

  const home = await homeOf($)
  const cwdRaw = await $.session.cwd()
  const cwd = cwdRaw ? cwdRaw.replace(/\\/g, '/') : null

  let gated: boolean
  if (isWrite) {
    if (typeof call.file_path !== 'string') throw new Error('file_path is not a string')
    gated = gatedPath(norm(call.file_path, cwd, home))
  } else {
    if (typeof call.command !== 'string') return next(e)
    // After "good enough", a commit in a prototype folder warns: partial edits stay uncommitted.
    // Before a stop, commits pass.
    if (gatedCommit(call.command, cwd, home.toLowerCase())) {
      const s = (await $.state.get(goKey)).value
      return s === 'stop' ? warnBuild(e, next, askCommitStopped()) : next(e)
    }
    gated = gatedCommand(call.command, cwd, home.toLowerCase())
  }
  if (!gated) return next(e)

  // A build with no go word passes; only a build after "good enough" warns.
  const state = (await $.state.get(goKey)).value
  if (state !== 'stop') return next(e)
  return warnBuild(e, next, askStopped())
}
export function buildPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<Pre>>[1], next: Parameters<CatchHandler<Pre>>[2]) {
  return next.called ? next(e) : { deny: denyFailed() }
}

// Design-system warn on writes into prototype source (gate.ts, designWarning): an added
// hardcoded colour or suppressColumnsToolPanel adds one line of context after the tool's result,
// where a PreToolUse additionalContext would land too. It never denies or asks; a write that was
// denied, or a check that fails, adds nothing. Registered by the gate's register on 'tool.call'.
export async function buildToolCall($: EngineInterface, e: Parameters<Call>[1], next: Parameters<Call>[2]) {
  const call = e as unknown as Record<string, unknown>
  if (!WRITE_TOOLS.has(String(call.tool)) || typeof call.file_path !== 'string') return next(e)
  const fp = call.file_path
  const home = await homeOf($)
  const cwdRaw = await $.session.cwd()
  if (!designCheckedPath(norm(fp, cwdRaw ? cwdRaw.replace(/\\/g, '/') : null, home))) return next(e)
  // A Write counts only what it adds over the file as it was, so read first.
  let current = ''
  if (call.tool === 'Write') {
    try {
      current = await $.fs.read(fp)
    } catch {
      current = '' // a new file, or one that cannot be read: check all of it
    }
  }
  const r = await next(e)
  if (r.deny !== undefined || r.isError) return r
  let warn: string | undefined
  try {
    warn = designWarning(fp.replace(/\\/g, '/'), changes(call, current))
  } catch {
    return r
  }
  return warn === undefined ? r : { ...r, context: [...(r.context ?? []), warn] }
}
export function buildToolCallCatch($: EngineInterface, e: Parameters<CatchHandler<Call>>[1], next: Parameters<CatchHandler<Call>>[2]) {
  return next(e)
}
