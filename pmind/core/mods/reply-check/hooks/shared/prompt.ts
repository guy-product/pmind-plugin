// Who wrote a prompt. One copy: core/mods/shared/prompt.ts, copied into each mod by
// core/scripts/sync_shared.py. Used by the gate, reply-check, context and the other mods that act
// only on the owner's own prompts.
//
// Machine-made prompts are not the owner's: a <task-notification>, a subagent's hand-back, a peer
// or channel message. Source 'system' is machine; the text is checked whatever the source says,
// since a hand-back can arrive as source 'user' and open with <system-reminder> blocks
// ("<system-reminder>...</system-reminder>\nAnother Claude session sent a message" passed a prefix
// check as the owner's prompt). A prompt of only reminders is machine too.

export const LEAD_REMINDERS = /^(?:\s*<system-reminder>[\s\S]*?<\/system-reminder>)*\s*/
// Also harness text: a system notice, a reminder block left open or spread over lines, and the
// local-command and slash-command records (<local-command-stdout>, <command-name> and the rest).
export const MACHINE_START =
  /^(?:<task-notification|Another Claude session sent a message|<agent-message|\[Subagent hand-back\]|<teammate-message|<channel-message|\[SYSTEM NOTIFICATION|<system-reminder|<local-command-|<command-)/

export const isMachinePrompt = (prompt: string): boolean => {
  const body = prompt.replace(LEAD_REMINDERS, '')
  return body === '' || MACHINE_START.test(body)
}

/** The owner typed it: not a subagent's brief, not source 'system', not machine text. */
export function isOwnerPrompt(e: { prompt?: string; source?: string; agent_id?: string }): boolean {
  // A subagent's prompt is the brief its parent wrote, not the owner's.
  if (e.agent_id !== undefined || e.source === 'system') return false
  return !isMachinePrompt(e.prompt ?? '')
}

/** isOwnerPrompt for untyped input, stricter: a non-string prompt is not the owner's, nor one
 *  with "[Subagent hand-back]" in its first 400 characters after the reminders (the ticket
 *  write door uses it). */
export function isOwnerPromptStrict(e: { prompt?: unknown; source?: unknown; agent_id?: unknown }): boolean {
  if (typeof e.prompt !== 'string' || e.agent_id !== undefined) return false
  if (e.source === 'system') return false
  const body = e.prompt.replace(LEAD_REMINDERS, '')
  return !isMachinePrompt(e.prompt) && !/\[Subagent hand-back\]/.test(body.slice(0, 400))
}
