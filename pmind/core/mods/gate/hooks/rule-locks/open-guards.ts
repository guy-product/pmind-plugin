// The open guards, part of rule-locks. Their state sits under rule-locks (selfOpen, openAsked,
// opened): a plugin owns only its own. guards.ts uses rule-locks' shell.ts.
import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import type {} from '../../types'
import { CHROME_TOOL, citeDoc, continueWarn, citeWarn, MD_WARN, OPEN_ASK, READ_TOOL, SHELL_TOOL, SELF_REWRITE_NOTE, asksOpen, asksSelf, bashText, chromeMd, runsContinue, selfAdded, selfExcludeRewrite, selfRead, selfRetry, shellOpenArgs, staleRead, type Call } from './guards'

// Three PreToolUse stops, from the brain's rules and CLAUDE.md:
//   rules/general/sessions.md: claude --continue / -c runs with a warning (0.4.0)
//   code-repo-read-origin-main: no Read, Grep, Glob or shell read of the
//     stale company working tree; git show / git grep on origin/main instead
//   self-private (brain CLAUDE.md, Off-limits): no Read, Grep, Glob or shell
//     read of the brain's self/ folder until one of the owner's main-thread prompts
//     this session asks about PM self-improvement; searches over a folder
//     that holds self/ need an exclude. Writes pass.
// classic.PreToolUse fires for the main loop and every subagent alike, and
// $.state is the session's, so the self/ unlock set by the owner's main-thread prompt
// covers subagents too; nothing resets it.
//   open-files: opening a raw .md file runs with a warning (a shell
//     opener or a claude-in-chrome tab; 0.4.0); a shell open or an Artifact open asks when
//     the owner's latest main-thread prompt has no open, show or look word.
//     Browser automation through claude-in-chrome is not asked about.

const selfOpen = { plugin: 'gate', key: 'selfOpen' } as const
const openAsked = { plugin: 'gate', key: 'openAsked' } as const

// Machine-made prompts are not the owner's: a <task-notification>, a subagent's hand-back, a peer or
// channel message. Source 'system' is machine; the text is checked whatever the source says, since
// a hand-back can arrive as source 'user' and open with <system-reminder> blocks (for example
// "<system-reminder>...</system-reminder>\nAnother Claude session sent a message" passed a prefix
// check as the owner's prompt). A prompt of only reminders is machine too. isMachinePrompt is hooks/prompt.ts,
// the one copy in the gate.
import { homeOf } from '../shared/brain-config'
import { isMachinePrompt } from '../shared/prompt'
export { isMachinePrompt }
function isOwnersPrompt(e: { prompt?: string; source?: string; agent_id?: string }): boolean {
  if (e.agent_id !== undefined || e.source === 'system') return false
  return !isMachinePrompt(e.prompt ?? '')
}

// Registered by the merged register, chained with the other module's hook on 'classic.PreToolUse'.
export async function openGuardsPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Call
  const tool = String(call.tool)
  const isShell = SHELL_TOOL.test(tool)
  const isRead = READ_TOOL.test(tool)
  const isChrome = CHROME_TOOL.test(tool)
  const isArtifactOpen = tool === 'Artifact' && call.action === 'open'
  if (!isShell && !isRead && !isChrome && !isArtifactOpen) return next(e)

  // Warn lines (hard blocks only for sends, writes and private files):
  // the call runs, and the rule rides along in what Claude reads after it.
  const warns: string[] = []
  const withWarns = (r: Awaited<ReturnType<typeof next>>) =>
    warns.length && r.deny === undefined ? { ...r, additionalContext: [...(r.additionalContext ?? []), ...warns] } : r

  if (isChrome) {
    const md = chromeMd(call)
    if (md) warns.push(MD_WARN(md))
    return withWarns(await next(e))
  }

  if (isShell && runsContinue(bashText(call))) warns.push(continueWarn())

  const where = async () => {
    const home = await homeOf($)
    const cwd = await $.session.cwd()
    return { home, cwd: cwd ? cwd.replace(/\\/g, '/') : null }
  }

  let opening: string | undefined
  if (isShell || isRead) {
    const { home, cwd } = await where()
    const stale = staleRead(call, cwd, home)
    if (stale) return { deny: stale }
    const priv = selfRead(call, cwd, home)
    if (priv && (await $.state.get(selfOpen)).value !== true) {
      // A wide search the tool.call hook did not rewrite in place (it failed or was skipped):
      // the deny names the exact call to send instead.
      const patch = selfExcludeRewrite(call, cwd, home)
      return { deny: patch ? priv + selfRetry(call, patch) : priv }
    }
    if (isShell) {
      const { opens, md } = shellOpenArgs(bashText(call), cwd, home)
      if (md) warns.push(MD_WARN(md))
      opening = opens[0]
    }
  }
  if (isArtifactOpen) opening = `Artifact open ${String(call.url ?? '')}`.trim()
  // Reopening a page the owner asked for passes. An open with no open word in the owner's latest
  // prompt runs with a warning, not a prompt.
  if (opening !== undefined && (await $.state.get(openAsked)).value !== true) warns.push(OPEN_ASK(opening))
  return withWarns(await next(e))
}
export function openGuardsPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return next.called
      ? next(e)
      : { deny: 'rule-locks: a guard check failed, so this call is denied (fail closed). See the debug log for the error.' }
}

export { SELF_REWRITE_NOTE }

// A brain-wide search with no self/ exclude: add the exclude instead of denying. Runs before
// classic.PreToolUse, which then sees the rewritten call. In every permission mode, auto included.
// If something beneath refuses the
// rewritten call, the refusal carries the exact call to send, as the PreToolUse deny would.
export async function openGuardsToolCall($: EngineInterface, e: Parameters<HookOf<'tool.call'>>[1], next: Parameters<HookOf<'tool.call'>>[2]) {
  const call = e as unknown as Call
  const tool = String(call.tool)
  if (tool !== 'Grep' && tool !== 'Bash') return next(e)
  const home = await homeOf($)
  const cwd = await $.session.cwd()
  const patch = selfExcludeRewrite(call, cwd ? cwd.replace(/\\/g, '/') : null, home)
  if (patch === undefined || (await $.state.get(selfOpen)).value === true) return next(e)
  const r = await next({ ...e, ...patch } as typeof e)
  if (r.deny !== undefined) return r.deny.includes('[self-private]') ? r : { ...r, deny: `${r.deny} (rule-locks [self-private] ${selfAdded()}.${selfRetry(call, patch)})` }
  const what =typeof patch.command === 'string' ? patch.command : `glob ${String(patch.glob)}`
  return { ...r, context: [...(r.context ?? []), SELF_REWRITE_NOTE(what)] }
}
export function openGuardsToolCallCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'tool.call'>>>[1], next: Parameters<CatchHandler<HookOf<'tool.call'>>>[2]) {
  return next(e)
}

// the owner's ask about PM self-improvement opens self/ for the rest of the session.
export async function openGuardsPromptSubmit($: EngineInterface, e: Parameters<HookOf<'classic.UserPromptSubmit'>>[1], next: Parameters<HookOf<'classic.UserPromptSubmit'>>[2]) {
  if (isOwnersPrompt(e) && asksSelf(e.prompt)) await $.state.set(selfOpen, true)
  // Each of the owner's prompts sets it afresh: only their latest one counts.
  if (isOwnersPrompt(e)) await $.state.set(openAsked, asksOpen(e.prompt))
  return next(e)
}
export function openGuardsPromptSubmitCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.UserPromptSubmit'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.UserPromptSubmit'>>>[2]) {
  return next(e) // a failed write leaves self/ closed
}

// commit-cite: a brain .md that gains a code citation and names no commit gets one warn line,
// before the write (no warnings after a write). Never blocks. Write, Edit and MultiEdit.
export async function citePreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const input = e as unknown as Record<string, unknown>
  if (!/^(Write|Edit|MultiEdit)$/.test(String(input.tool)) || typeof input.file_path !== 'string' || !citeDoc(input.file_path.replace(/\\/g, '/'))) return next(e)
  const s = (v: unknown) => (typeof v === 'string' ? v : '')
  const added = [s(input.content), s(input.new_string), ...(Array.isArray(input.edits) ? input.edits.map(x => s((x as Record<string, unknown>)?.new_string)) : [])].join('\n')
  let current = ''
  if (input.tool !== 'Write') {
    try {
      current = await $.fs.read(input.file_path)
    } catch {
      current = ''
    }
  }
  const warn = citeWarn(input.file_path, added, `${current}\n${added}`)
  const r = await next(e)
  return warn && r.deny === undefined ? { ...r, additionalContext: [...(r.additionalContext ?? []), warn] } : r
}
export function citePreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return next.called ? next(e) : next(e)
}
