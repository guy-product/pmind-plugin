import type { Register } from 'claude-code'
import { checkRule, hintOnce, loadOrHint, section, strings } from './shared/brain-config'
import { fire } from './shared/fires'

// A new mod starts here (core/scripts/new_mod.py). Replace the example check with the mod's own.
// Every value comes from brain.config.json; every check names its rule from checks.<id>.rule and
// logs its answer through fire().

export const MOD = 'mod-template'
export const CHECK = 'example'

/** The first configured word the text holds, case-blind, or undefined. */
export function hit(text: string, words: readonly string[]): string | undefined {
  const t = text.toLowerCase()
  return words.find(w => t.includes(w.toLowerCase()))
}

export const denyText = (word: string, rule: string | undefined): string =>
  `${MOD}: the text holds "${word}".${rule ? ` Rule: ${rule}.` : ''} Take it out and write again.`

export const register: Register = on => {
  on('classic.PreToolUse', async ($, e, next) => {
    const call = e as unknown as Record<string, unknown>
    if (call.tool !== 'Write' || typeof call.content !== 'string') return next(e)
    const l = await loadOrHint($, MOD)
    if (l.config === undefined) {
      hintOnce($, l.hint)
      return next(e)
    }
    const words = strings(section(section(l.config, 'checks'), CHECK).words)
    const word = hit(call.content, words)
    if (word === undefined) return next(e)
    const rule = checkRule(l.config, CHECK)
    await fire($, { mod: MOD, check: CHECK, answer: 'block', rule })
    return { deny: denyText(word, rule) }
  }).catch((_$, e, next) => next(e)) // a check that throws lets the call through
}
