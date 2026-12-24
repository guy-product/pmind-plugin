import type { EngineInterface } from 'claude-code'
import { checkRule, hintOnce, loadConfig, type Loaded } from './shared/brain-config'
import { checksFor, checksHint, loadChecks, ruleOf, type CheckRow } from './shared/checks'
import { fire } from './shared/fires'
import { publishKind, type PublishCall } from './shared/artifacts'
import { MOD } from './texts'

// The publish check: the checks.json row `artifact-publish` whose `in` names this mod. Runs in
// every session that finds a brain config, so a first publish asks wherever the owner works.
// Turned on by the row: its `send` tier is the answer (ask, the default row's; block refuses; warn
// lets the call run with the rule added). No row, a row for another mod, or config
// checks.artifact-publish.off: true, and nothing runs. The row's params.republish: true asks on a
// republish too. Which calls count: ./shared/artifacts.ts.

export const PUBLISH_ID = 'artifact-publish'
const IN = /(?:^|\/)mods\/context\/?$/

type $ = EngineInterface

/** The row this mod runs, or undefined. */
export function publishRow(rows: readonly CheckRow[]): CheckRow | undefined {
  return checksFor(rows, 'send').find(r => r.id === PUBLISH_ID && r.match === 'code' && IN.test(String(r.in ?? '').replace(/\\/g, '/')))
}

const off = (l: Loaded): boolean => {
  const c = (l.config as Record<string, unknown>).checks as Record<string, unknown> | undefined
  const row = c && typeof c === 'object' ? (c[PUBLISH_ID] as Record<string, unknown> | undefined) : undefined
  return row !== undefined && row !== null && typeof row === 'object' && row.off === true
}

export const publishText = (message: string, detail: string, rule: string | null | undefined, republishAsks = false): string =>
  `context [${PUBLISH_ID}]: ${message} (${detail}).${rule ? ` Rule: ${rule}.` : ''}${republishAsks ? '' : ' A republish to a page that exists needs no yes.'}`

export async function publishPreToolUse($: $, e: any, next: any) {
  const call = e as PublishCall
  // Cheap filter first: most calls are no artifact call at all.
  if (publishKind(call, { republish: true }) === undefined) return next(e)
  const l = await loadConfig($)
  if (!l || off(l)) return next(e)
  const rows = await loadChecks($, l)
  const none = rows.length === 0 ? await checksHint($, l, MOD) : ''
  if (none) hintOnce($, none)
  const row = publishRow(rows)
  if (!row) return next(e)
  const republish = row.params?.republish === true
  const detail = publishKind(call, { republish })
  if (detail === undefined) return next(e)
  const answer = row.tiers.send
  const rule = ruleOf(row, l.config as Record<string, unknown>) ?? checkRule(l.config as Record<string, unknown>, PUBLISH_ID)
  const text = publishText(row.message, detail, rule, republish)
  if (answer === 'block') {
    await fire($, { mod: MOD, check: PUBLISH_ID, answer: 'block', rule: rule ?? undefined, detail })
    return { deny: text }
  }
  const below = await next(e)
  if (below.deny !== undefined) return below
  await fire($, { mod: MOD, check: PUBLISH_ID, answer: answer === 'ask' ? 'ask' : 'warn', rule: rule ?? undefined, detail })
  if (answer !== 'ask') return { ...below, additionalContext: [...(below.additionalContext ?? []), text] }
  return {
    ask: typeof below.ask === 'string' ? `${below.ask}\n${text}` : text,
    ...(below.updatedInput ? { updatedInput: below.updatedInput } : {}),
    ...(below.additionalContext?.length ? { additionalContext: below.additionalContext } : {}),
  }
}
