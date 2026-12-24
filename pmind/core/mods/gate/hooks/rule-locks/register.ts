import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { pushLocked, engReadOnly } from '../data'
import { SHEETS, SHEETS_WRITE, isDelete, reachText, yesFor } from '../yes'
import type {} from '../../types'
import { homeOf } from '../shared/brain-config'
import { candidate, check, reason, type Call, type Ctx } from './locks'

// The owner's hard-limit rules as hard stops on tool calls. The table is in
// locks.ts. classic.PreToolUse fires inside tool.call for the main loop and
// for every subagent alike, so one hook covers both.
//
// How answers combine: the PreToolUse chain is nested, outer hook first. A
// hook that answers without calling next ends it; hooks beneath never run.
// So this hook:
//   deny -> answers at once (beneath cannot loosen it)
//   ask  -> asks what beneath says first; a deny beneath stands, else ask
//   warn -> the call goes on as beneath says; the rule rides along as
//           additionalContext (beside an ask, too)
//   none -> next(e), as if this hook were not there

// Registered by the gate's register (hooks/register.ts), first in its classic.PreToolUse chain.
// No engine matcher: a matcher on classic.PreToolUse makes tsc give up
// (TS2589, the tool union is too deep), so the hook filters by name itself.
export async function lockPreToolUse($: EngineInterface, e: Parameters<HookOf<'classic.PreToolUse'>>[1], next: Parameters<HookOf<'classic.PreToolUse'>>[2]) {
  const call = e as unknown as Call
  if (!candidate(String(call.tool))) return next(e)
  const ctx = async (): Promise<Ctx> => {
    const home = await homeOf($)
    const cwd = await $.session.cwd()
    return {
      home,
      cwd: cwd ? cwd.replace(/\\/g, '/') : null,
      // repos.readOnly: no writes, runs or pushes; repos.pushLocked: writes and builds pass, push denied.
      engRoots: engReadOnly(home),
      pushRoots: pushLocked(home),
      read: path => $.fs.read(path),
      exists: path => $.fs.exists(path),
      // The staging runner names its root in PM_BRAIN_STAGING_ROOT (a literal name: the engine lists the variables a mod reads).
      stagingRoot: await $.env.get('PM_BRAIN_STAGING_ROOT'),
    }
  }
  let hits = await check(call, ctx)
  // Google Sheets: the sheets-write row steps aside for a write the owner's yes covers (yes.ts).
  const sheet = SHEETS_WRITE.test(String(call.tool)) && hits.some(h => h.lock.id === 'sheets-write')
  if (sheet && !hits.some(h => h.lock.action === 'deny') && (await yesFor($, e as unknown as Record<string, unknown>)))
    hits = hits.filter(h => h.lock.id !== 'sheets-write')
  const denies = hits.filter(h => h.lock.action === 'deny')
  if (denies.length) return { deny: reason(denies) }
  if (!hits.length) return next(e)
  const below = await next(e)
  if (below.deny !== undefined) return below
  // warn rows add their rule to what Claude reads after the call.
  const warns = hits.filter(h => h.lock.action === 'warn')
  const context = [...(below.additionalContext ?? []), ...(warns.length ? [reason(warns)] : [])]
  const asks = hits.filter(h => h.lock.action === 'ask')
  if (!asks.length) return { ...below, additionalContext: context }
  return {
    ask: asks.some(h => h.lock.id === 'sheets-write') ? `${reason(asks)}\n${isDelete(String(call.tool)) ? 'A delete asks every time.' : reachText(SHEETS, 'Sheets')}` : reason(asks),
    ...(below.updatedInput ? { updatedInput: below.updatedInput } : {}),
    ...(context.length ? { additionalContext: context } : {}),
  }
}
export function lockPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.PreToolUse'>>>[2]) {
  return next.called
      ? next(e)
      : { deny: 'rule-locks: the rule-lock check failed, so this call is denied (fail closed). See the debug log for the error.' }
}
