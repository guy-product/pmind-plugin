import type { EngineInterface } from 'claude-code'
import { section, strings } from './shared/brain-config'
import { soloBlock, soloNudge, soloToast } from './texts'

// Solo-watch: counts main-thread tool calls since the owner's last prompt or the last agent
// launch that ran. At fanOut.threshold calls (8) a nudge rides that call's result; at twice the
// threshold (16) a second one, or, with fanOut.block on, that one call is denied and its retry
// goes through. Two steps per prompt at most. Subagent calls are not counted.

export const DEFAULT_THRESHOLD = 8
export const FAN_OUT_TOOLS: ReadonlySet<string> = new Set(['Agent', 'Workflow', 'SendMessage'])

export type Settings = { threshold: number; block: boolean; agentTypes: string[] }

/** fanOut.threshold (0 turns it off, a bad value takes 8), fanOut.block (default off), agentTypes. */
export function settings(config: Record<string, unknown>): Settings {
  const f = section(config, 'fanOut')
  const t = f.threshold
  const threshold = typeof t === 'number' && Number.isFinite(t) && t >= 0 ? Math.floor(t) : DEFAULT_THRESHOLD
  return { threshold, block: f.block === true, agentTypes: strings(config.agentTypes) }
}

// Per session; a hot reload starts the count over, which is harmless.
let count = 0
let step = 0 // 0 none yet, 1 nudged once, 2 nudged twice or blocked
let fannedOut = false
let pending: string | undefined // a nudge a denied call could not carry

export function resetSolo(): void {
  count = 0
  step = 0
  fannedOut = false
  pending = undefined
}

function toast($: Pick<EngineInterface, 'ui'>, text: string): void {
  try {
    $.ui.toast(text)
  } catch {
    // a toast that fails changes nothing
  }
}

export type SoloStep = { kind: 'none' } | { kind: 'nudge'; text: string } | { kind: 'deny'; text: string }

/** Counts one main-thread call that is not a launch; answers what to do with it. */
export function countCall($: Pick<EngineInterface, 'ui'>, s: Settings): SoloStep {
  if (s.threshold === 0) return { kind: 'none' }
  count += 1
  if (step === 0 && count >= s.threshold) {
    step = 1
    pending = soloNudge(count, fannedOut)
    toast($, soloToast(count))
    return { kind: 'nudge', text: pending }
  }
  if (step === 1 && count >= 2 * s.threshold) {
    step = 2
    if (s.block) {
      toast($, `solo-watch: ${count} solo tool calls; denied one call`)
      return { kind: 'deny', text: soloBlock(count, s.agentTypes) }
    }
    pending = pending ?? soloNudge(count, fannedOut)
    toast($, soloToast(count))
    return { kind: 'nudge', text: pending }
  }
  return { kind: 'none' }
}

/** A launch that ran: the count starts over. */
export function launched(): void {
  count = 0
  step = 0
  fannedOut = true
  pending = undefined
}

/** The nudge waiting for a result to ride on, taken once. */
export function takePending(): string | undefined {
  const t = pending
  pending = undefined
  return t
}
export const hasPending = (): boolean => pending !== undefined
