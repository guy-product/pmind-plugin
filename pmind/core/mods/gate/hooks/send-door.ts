import type { EngineInterface } from 'claude-code'
import { chain } from './shared/combine'
import {
  ticketPostToolUse, ticketPostToolUseCatch, ticketPreToolUse, ticketPreToolUseCatch, ticketPromptSubmit, ticketPromptSubmitCatch, ticketStop,
  ticketStopCatch, ticketToolCall, ticketToolCallCatch,
} from './send/ticket'
import { prdToolCall, prdToolCallCatch } from './send/prd-check'
import { doorPreToolUse, doorPreToolUseCatch, doorPromptSubmit, doorPromptSubmitCatch } from './send/door'
import { ticketRx, isTicketTool } from './send/tools'
export { isTicketTool }

// The send door: the ticket guard (send/ticket.ts: field asks, read live first, the owner's yes,
// the create, title, owner-lines, retitle and re-add checks, the no-ticket and deck-sync notes), the PRD checks
// from config templates.prd (send/prd-check.ts), and the door (send/door.ts: write gates, ship.py
// receipts on sends, ticket writes and clipboard copies, the `send` rows of checks.json).
// hooks/register.ts calls the hooks below last in its chains.
//
// The send door's hooks (part 3): the ticket guard and PRD checks (send/ticket.ts,
// send/prd-check.ts), then the door itself (send/door.ts). hooks/register.ts calls them last in
// its chains.
type Next<T> = (e: T) => unknown
export function sendPreToolUse<T>($: EngineInterface, e: T, next: Next<T>) {
  // The door first: its denies (receipts, the block rows) hold whatever the ticket guard asks, and
  // the guard's ask joins the door's.
  return chain(e, next, [
    { run: (x, n) => doorPreToolUse($, x, n), onError: (x, n) => doorPreToolUseCatch($, x, n) },
    { run: (x, n) => ticketPreToolUse($, x, n), onError: (x, n) => ticketPreToolUseCatch($, x, n) },
  ])
}
export function sendToolCall<T>($: EngineInterface, e: T, next: Next<T>) {
  return chain(e, next, [
    { run: (x, n) => ticketToolCall($, x, n), onError: (x, n) => ticketToolCallCatch($, x, n) },
    { run: (x, n) => prdToolCall($, x, n), onError: (x, n) => prdToolCallCatch($, x, n) },
  ])
}
/** A tool.call the send door must fail closed on when the chain as a whole breaks. */
export const sendFailsClosed = (tool: string): boolean => ticketRx().save.test(tool)
export function sendToolCallCatch<T>($: EngineInterface, e: T, next: Next<T> & { called?: boolean; error?: unknown }) {
  if (next.called || !sendFailsClosed(String((e as { tool?: unknown }).tool))) return next(e)
  return ticketToolCallCatch($, e as never, next as never)
}
export function sendPromptSubmit<T>($: EngineInterface, e: T, next: Next<T>) {
  return chain(e, next, [
    { run: (x, n) => ticketPromptSubmit($, x, n), onError: (x, n) => ticketPromptSubmitCatch($, x, n) },
    { run: (x, n) => doorPromptSubmit($, x, n), onError: (x, n) => doorPromptSubmitCatch($, x, n) },
  ])
}
export function sendPostToolUse<T>($: EngineInterface, e: T, next: Next<T>) {
  return chain(e, next, [{ run: (x, n) => ticketPostToolUse($, x, n), onError: (x, n) => ticketPostToolUseCatch($, x, n) }])
}
export function sendStop<T>($: EngineInterface, e: T, next: Next<T>) {
  return chain(e, next, [{ run: (x, n) => ticketStop($, x, n), onError: (x, n) => ticketStopCatch($, x, n) }])
}
