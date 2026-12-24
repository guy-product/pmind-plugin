import type { EngineInterface, Register } from 'claude-code'
import type {} from '../types'
import { chain } from './shared/combine'
import { checkRule, hintOnce } from './shared/brain-config'
import { fire, type FireAnswer } from './shared/fires'
import { prime } from './data'
import { gatePermissionRequest, gatePermissionRequestCatch, recordGateAsk } from './decide'
import { yesPostFailure, yesPromptSubmit, yesPromptSubmitCatch, yesToolCall, yesToolCallCatch } from './yes'
// rule-locks: the lock table, open-guards and the hard blocks
import { lockPreToolUse, lockPreToolUseCatch } from './rule-locks/register'
import { agentTypeDeny, hardBlocksPreToolUse, hardBlocksPreToolUseCatch } from './rule-locks/hard-blocks'
import {
  citePreToolUse, citePreToolUseCatch, openGuardsPreToolUse, openGuardsPreToolUseCatch, openGuardsPromptSubmit, openGuardsPromptSubmitCatch,
  openGuardsToolCall, openGuardsToolCallCatch,
} from './rule-locks/open-guards'
// build-gate
import { buildPreToolUse, buildPreToolUseCatch, buildPromptSubmit, buildPromptSubmitCatch, buildToolCall, buildToolCallCatch } from './build-gate/register'
// brain-guard
import { archivePostShell, archivePostShellCatch } from './brain-guard/archive-check'
import { dataPreToolUse, dataPreToolUseCatch } from './brain-guard/data-handoff'
import { doneLogPreToolUse, doneLogPreToolUseCatch } from './brain-guard/done-log'
import { indexPostShell, indexPostShellCatch, indexPreToolUse, indexPreToolUseCatch } from './brain-guard/index-guard'
import { notesPreToolUse, notesPreToolUseCatch } from './brain-guard/notes-append'
import { schemaPreToolUse, schemaPreToolUseCatch } from './brain-guard/schema-check'
import { srcPreToolUse, srcPreToolUseCatch } from './brain-guard/source-links'
// the send door: send-door.ts and send/
import { sendFailsClosed, sendPostToolUse, sendPreToolUse, sendPromptSubmit, sendStop, sendToolCall, sendToolCallCatch } from './send-door'
import { lockIdOf } from './rule-locks/locks'

// gate: one PreToolUse door. Every value comes from
// brain.config.json through data.ts; no config, and the gate passes every call with one hint.
//   rule-locks/    the lock table from config `locks` (locks.ts), open-guards (stale reads of the
//                  read-only repos, the private self/ folder, open asks and raw .md opens as
//                  warnings), and hard-blocks.ts (git discard denies in shared and code trees, the
//                  fix-agent worktree, machine denies, denied agent types)
//   build-gate/    builds after "good enough" (warns), the design-system warn
//   brain-guard/   source/, INDEX.md and the memory index, archives, schemas, data hand-offs,
//                  notes, the done log. Each warns before the write, except PII and
//                  test-account hand-offs, which are denied
//   send-door.ts   the send door: the ticket guard and PRD checks, write gates, ship.py
//                  receipts on sends and clipboard copies, the send rows of checks.json
// yes.ts holds how far the owner's yes to a write reaches (config writeGates.yesCovers).
// decide.ts is the one permission decider; it keeps for the owner exactly what the gate asks on,
// and writes a permission log row for each dialog that reaches the owner.
// No warning after a write: the cite, schema and index warns run before it. The two
// PostToolUse links left read what a shell command did (an archive move, an INDEX.md write).
// Every hook acts only in a session inside the brain or in the home folder itself (shared/scope.ts),
// or anywhere with "scope": "global"; elsewhere it passes the call on untouched and writes nothing.
// A plugin hooks an event once, so each event is registered once here and chain() runs the
// modules' hooks in order, first outermost.

const SHELL = /^(?:Bash|PowerShell)$/
// Calls that can write, send or run: the ones a failed check denies.
const WRITES = /^(?:Bash|PowerShell|Write|Edit|MultiEdit|NotebookEdit|Agent|Skill|Workflow|Artifact|ArtifactData|ArtifactComments)$|^mcp__/
const toolName = (e: unknown) => String((e as { tool_name?: unknown }).tool_name ?? '')

const MOD = 'gate'
const TAG = /^([\w-]+)(?: \[([^\]]+)\])?:/

// Module prefixes whose check has another id in the config's `checks`.
const CHECK_ID: Record<string, string> = {
  'notes-append': 'notes-append-only',
  'data-handoff': 'shared-data-files',
  'done-log': 'done-log-by-script',
  'build-gate': 'build-go',
}
/** The check a gate message names, by its config id: its [tag], else its module prefix. */
function checkOf(text: string): string {
  if (/^build-gate design check\b/.test(text.trim())) return 'design-system'
  const m = TAG.exec(text.trim())
  const id = (m?.[2] ?? m?.[1] ?? 'gate').toLowerCase()
  return CHECK_ID[id] ?? id
}

/** One fire line per check that answered: deny, ask, or each warn line the gate added. */
async function logFires($: EngineInterface, r: { deny?: string; ask?: string; additionalContext?: string[] }, before: number, tool: string): Promise<void> {
  const out: { answer: FireAnswer; text: string }[] = []
  if (typeof r.deny === 'string') out.push({ answer: 'block', text: r.deny })
  else if (typeof r.ask === 'string') out.push({ answer: 'ask', text: r.ask })
  for (const w of (r.additionalContext ?? []).slice(before)) out.push({ answer: 'warn', text: w })
  const { data } = await prime($)
  for (const o of out) {
    const check = lockIdOf(o.text) ?? checkOf(o.text)
    await fire($, { mod: MOD, check, answer: o.answer, rule: checkRule(data?.config, check), detail: tool })
  }
}

export const register: Register = on => {
  // The PreToolUse chain. The real next is tracked, so an ask from beneath the plugin is not
  // recorded as the gate's (decide.ts recordGateAsk), and the warns beneath are not logged as ours.
  on('classic.PreToolUse', async ($, e, next) => {
    const p = await prime($)
    if (p.data === undefined) {
      // The engine failed before any config file was found (no session folder): a hard-limit
      // check that cannot run fails closed, as the lock table always did. No config: the gate is off.
      const tool = String((e as { tool?: unknown }).tool ?? '')
      if (/could not read brain\.config\.json \(/.test(p.hint) && WRITES.test(tool)) return lockPreToolUseCatch($, e, next as never)
      hintOnce($, p.hint)
      return next(e)
    }
    if (!p.acts) return next(e)
    let below: { ask?: string; additionalContext?: string[] } | undefined
    const tracked = new Proxy(next, {
      apply: async (target, self, args) => {
        const r = await Reflect.apply(target, self, args)
        below = r as { ask?: string }
        return r
      },
    })
    const r = await chain(e, tracked, [
      { run: (x, n) => lockPreToolUse($, x, n), onError: (x, n) => lockPreToolUseCatch($, x, n) },
      { run: (x, n) => hardBlocksPreToolUse($, x, n), onError: (x, n) => hardBlocksPreToolUseCatch($, x, n) },
      { run: (x, n) => openGuardsPreToolUse($, x, n), onError: (x, n) => openGuardsPreToolUseCatch($, x, n) },
      { run: (x, n) => citePreToolUse($, x, n), onError: (x, n) => citePreToolUseCatch($, x, n) },
      { run: (x, n) => buildPreToolUse($, x, n), onError: (x, n) => buildPreToolUseCatch($, x, n) },
      { run: (x, n) => srcPreToolUse($, x, n), onError: (x, n) => srcPreToolUseCatch($, x, n) },
      { run: (x, n) => indexPreToolUse($, x, n), onError: (x, n) => indexPreToolUseCatch($, x, n) },
      { run: (x, n) => dataPreToolUse($, x, n), onError: (x, n) => dataPreToolUseCatch($, x, n) },
      { run: (x, n) => notesPreToolUse($, x, n), onError: (x, n) => notesPreToolUseCatch($, x, n) },
      { run: (x, n) => doneLogPreToolUse($, x, n), onError: (x, n) => doneLogPreToolUseCatch($, x, n) },
      { run: (x, n) => schemaPreToolUse($, x, n), onError: (x, n) => schemaPreToolUseCatch($, x, n) },
      { run: (x, n) => sendPreToolUse($, x, n) as never, onError: (x, n) => n(x) },
    ])
    await recordGateAsk($, e, r, below)
    await logFires($, r, (below?.additionalContext ?? []).length, String((e as { tool?: unknown }).tool ?? '')).catch(() => undefined)
    return r
  }).catch(($, e, next) => lockPreToolUseCatch($, e, next))

  on('tool.call', async ($, e, next) => {
    const p = await prime($)
    if (p.data === undefined || !p.acts) return next(e)
    return chain(e, next, [
      { run: (x, n) => openGuardsToolCall($, x, n), onError: (x, n) => openGuardsToolCallCatch($, x, n) },
      { run: (x, n) => buildToolCall($, x, n), onError: (x, n) => buildToolCallCatch($, x, n) },
      { run: (x, n) => yesToolCall($, x, n), onError: (x, n) => yesToolCallCatch($, x, n) },
      { run: (x, n) => sendToolCall($, x, n) as never, onError: (x, n) => sendToolCallCatch($, x, n as never) as never },
    ])
  }).catch(($, e, next) => sendToolCallCatch($, e, next as never) as never)

  on('classic.UserPromptSubmit', async ($, e, next) => {
    const p = await prime($)
    if (p.data === undefined || !p.acts) return next(e)
    return chain(e, next, [
      { run: (x, n) => openGuardsPromptSubmit($, x, n), onError: (x, n) => openGuardsPromptSubmitCatch($, x, n) },
      { run: (x, n) => buildPromptSubmit($, x, n), onError: (x, n) => buildPromptSubmitCatch($, x, n) },
      { run: (x, n) => yesPromptSubmit($, x, n), onError: (x, n) => yesPromptSubmitCatch($, x, n) },
      { run: (x, n) => sendPromptSubmit($, x, n) as never, onError: (x, n) => n(x) },
    ])
  }).catch(($, e, next) => next(e))

  // Each link keeps its own tool_name matcher.
  // No message after a Write: the shell links read what a command did; the send door's
  // link records ticket and deck reads and adds nothing.
  on('classic.PostToolUse', async ($, e, next) => {
    const p = await prime($)
    if (p.data === undefined || !p.acts) return next(e)
    if (!SHELL.test(toolName(e))) return sendPostToolUse($, e, next) as never
    return chain(e, next, [
      { run: (x, n) => indexPostShell($, x, n), onError: (x, n) => indexPostShellCatch($, x, n) },
      { run: (x, n) => archivePostShell($, x, n), onError: (x, n) => archivePostShellCatch($, x, n) },
    ])
  }).catch(($, e, next) => next(e))

  // A write the owner approved that then failed: its retry needs no second yes (yes.ts).
  on('classic.PostToolUseFailure', async ($, e, next) => {
    const p = await prime($)
    if (p.data === undefined || !p.acts) return next(e)
    return yesPostFailure($, e, next)
  }).catch(($, e, next) => next(e))

  // Part 3's next-prompt notes (the no-ticket and deck-sync checks), never a Stop block.
  on('classic.Stop', async ($, e, next) => {
    const p = await prime($)
    if (p.data === undefined || !p.acts) return next(e)
    return sendStop($, e, next) as never
  }).catch(($, e, next) => next(e))

  // The one permission decider (decide.ts).
  on('classic.PermissionRequest', async ($, e, next) => {
    const p = await prime($)
    if (p.data === undefined || !p.acts) return next(e)
    return gatePermissionRequest($, e, next)
  }).catch(async ($, e, next) => {
    const p = await prime($)
    return p.data !== undefined && !p.acts ? next(e) : gatePermissionRequestCatch($, e, next)
  })

  // Denied agent types (config deniedAgentTypes): a spawn the model made of an untyped, catch-all
  // or worker type. Resumes, teammates, forks and workflow agents keep their type; a spawn another
  // plugin raised is that plugin's call.
  on('agent.spawn', async ($, e, next) => {
    if (e.resume || e.isTeammate || e.fork || e.workflow) return next(e)
    if (next.origin.plugin !== 'engine') return next(e)
    const p = await prime($)
    if (p.data === undefined || !p.acts) return next(e)
    const deny = agentTypeDeny(e.subagentType)
    if (deny === undefined) return next(e)
    await fire($, { mod: MOD, check: 'agent-types', answer: 'block', rule: checkRule(p.data.config, 'agent-types'), detail: e.subagentType })
    return { deny }
  }).catch(($, e, next) => next(e)) // a failing check never blocks a launch
}
