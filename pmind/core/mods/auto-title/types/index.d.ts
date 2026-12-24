/**
 * The mod's titling state for one session: `fallback` is the last title the
 * mod set (the first three words, then each Haiku title it applied); `title`
 * is Haiku's answer waiting for the next prompt. `count` and `recent` track
 * the real prompts, so Haiku is asked again every 5 of them; `asking` is true
 * while Haiku runs. `hand` is true while the title was set by hand (by the owner or
 * Claude, not this mod): it is kept for good, unless the whole title is a
 * harness name, which the next 5-prompt mark replaces from context. `round`
 * goes up on each hand rename, so a Haiku answer asked before it is dropped.
 */
export type AutoTitlePending = {
  sessionId: string
  fallback: string
  title?: string
  asking?: boolean
  /** When the running Haiku ask started (ms); an ask older than a minute is dead (a reload dropped its timer). */
  askedAt?: number
  count?: number
  recent?: string[]
  hand?: boolean
  round?: number
}

declare module 'claude-code' {
  interface PluginState {
    'auto-title': { pending: AutoTitlePending | null }
  }
}
