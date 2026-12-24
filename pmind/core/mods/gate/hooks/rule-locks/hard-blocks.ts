import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { homeOf, strings } from '../shared/brain-config'
import { escapeRx as esc } from '../shared/checks'
import { bare, under } from '../shared/shell'
import { toBash } from './powershell'
import { brainName, brainRoots, config, machineDeny, machineOf, owner, pushLocked, ruleNote, stagingRoots, engReadOnly, type Machine, gateKeys } from '../data'
import { commitArgs, dataWord, eachIn, gitAt, runsDataTool, type Ctx } from './locks'

// The hard blocks beside the lock table. Each is a deny.
//
//   git-discard   in the brain (its clones in repos.shared and repos.history) or a code
//                 tree (repos.readOnly, repos.pushLocked): git stash (but list and show), reset (but --soft), checkout
//                 -- <path>, restore (but --staged alone), commit -a or --all, add -A, --all, -u
//                 or a whole-tree pathspec (. ./ :/ *), and a commit that names no paths. A
//                 folder the command cannot place counts when the command names one of them.
//                 Off when config gate.gitDiscard is false (the Hard blocks gate turned off).
//   fix-worktree  a `fix` agent whose prompt names a code repo (repos.readOnly,
//                 repos.pushLocked, repos.codeStaging) launched without isolation "worktree".
//   machine-<os>  on a machine whose config row (machines.<os>) denies them, an Agent of
//                 a denied type, a Bash or PowerShell call that runs a denied command, and a
//                 denied Skill. The deny quotes the owner's words and says what to do instead.

type Pre = HookOf<'classic.PreToolUse'>
type Call = Record<string, unknown> & { tool: string }

const WHOLE = new Set(['.', './', ':/', ':/*', '*', ':(top)'])

/** What a git command does that git-discard denies, or undefined. */
export function gitDiscard(sub: string, rest: string[]): string | undefined {
  const flags = rest.filter(a => a.startsWith('-') && a !== '--')
  const has = (re: RegExp) => flags.some(a => re.test(a))
  switch (sub) {
    case 'stash':
      return rest[0] === 'list' || rest[0] === 'show' ? undefined : `git stash${rest[0] && !rest[0].startsWith('-') ? ` ${rest[0]}` : ''}`
    case 'reset':
      return has(/^--soft$/) ? undefined : `git reset${flags.length ? ` ${flags.join(' ')}` : ''}`
    case 'restore':
      return has(/^(-S|--staged)$/) && !has(/^(-W|--worktree)$/) ? undefined : 'git restore'
    case 'checkout':
      return rest.includes('--') || has(/^(-p|--patch|-f|--force)$/) ? 'git checkout -- <path>' : undefined
    case 'add': {
      const dd = rest.indexOf('--')
      const ops = dd >= 0 ? rest.slice(dd + 1) : rest.filter(a => !a.startsWith('-'))
      const flag = flags.find(a => /^--(all|update|no-ignore-removal)$/.test(a) || /^-[a-zA-Z]*[Au][a-zA-Z]*$/.test(a))
      const whole = ops.find(p => WHOLE.has(p))
      return flag ? `git add ${flag}` : whole ? `git add ${whole}` : undefined
    }
    case 'commit': {
      const { all, paths } = commitArgs(rest)
      if (all) return `git commit ${all}`
      // A path that is only a $( ) may turn out empty.
      return paths.some(p => bare(p)) ? undefined : 'git commit with no paths'
    }
    default:
      return undefined
  }
}

export const gitDiscardDeny = (what: string, dir: string | null): string =>
  `gate [git-discard]: ${what} in ${dir ?? 'the brain or a code tree'} is denied: other agents share this working tree.` +
  ' Read with git show <rev>:<path> or git diff <rev>; stage and commit only your own files by path (git commit -m "..." -- <paths>).' +
  ruleNote('git-discard')

/** The git-discard deny for a shell command, or undefined. */
export function gitShared(command: string, x: Pick<Ctx, 'cwd' | 'home'>): string | undefined {
  if (gateKeys().gitDiscard === false) return undefined
  const roots = [...brainRoots(x.home), ...engReadOnly(x.home), ...pushLocked(x.home)]
  if (!roots.length) return undefined
  const names = [...new Set([brainName(), ...roots.map(r => r.split('/').pop() ?? '')].filter(Boolean))]
  const text = new RegExp(String.raw`(${names.map(esc).join('|')})(?![\w.-])`, 'i')
  return eachIn(command, { ...x, engRoots: [], read: async () => '', exists: async () => false } as Ctx, (w, dir) => {
    if ((w[0] ?? '').replace(/^.*[\\/]/, '').toLowerCase().replace(/\.exe$/, '') !== 'git') return undefined
    const g = gitAt(w.slice(1), dir, x.home)
    const what = gitDiscard(g.sub, g.rest)
    if (!what) return undefined
    const inTree = g.dir === null ? text.test(command) : under(g.dir, roots)
    return inTree ? gitDiscardDeny(what, g.dir) : undefined
  })
}


/** The code repos a fix agent's prompt may name: their paths and folder names. */
function codeRepoNamed(prompt: string, home: string): string | undefined {
  const roots = [...engReadOnly(home), ...pushLocked(home), ...stagingRoots(home)]
  const p = prompt.replace(/\\/g, '/')
  for (const r of roots) {
    const name = r.split('/').pop() ?? ''
    if (p.toLowerCase().includes(r.toLowerCase())) return r
    if (name && new RegExp(`(^|[\\s/~'"\`(])${esc(name)}(?![\\w.-])`, 'i').test(p) && /[/\\]/.test(p)) return r
  }
  return undefined
}

export const fixWorktreeDeny = (repo: string): string =>
  `gate [fix-worktree]: a fix agent that works on code (${repo}) gets its own git worktree. Launch it again with isolation: "worktree".${ruleNote('fix-worktree')}`

/** Agents of a type: an exact name, `prefix*`, or "untyped" for an empty type. */
export function typeDenied(type: string | undefined, denied: readonly string[]): boolean {
  const t = (type ?? '').trim()
  return denied.some(d => {
    if (d === 'untyped') return t === ''
    if (d.endsWith('*')) return t.toLowerCase().startsWith(d.slice(0, -1).toLowerCase())
    return t !== '' && t === d
  })
}

/** The machine deny for a call, or undefined. */
export function machineHit(call: Call, m: Machine): string | undefined {
  const tool = String(call.tool)
  if (tool === 'Agent' && typeof call.subagent_type === 'string' && m.deniedAgentTypes.includes(call.subagent_type.trim()))
    return machineDeny(m, `the ${call.subagent_type} agent`)
  if (tool === 'Skill' && typeof call.skill === 'string') {
    const s = call.skill.trim().toLowerCase()
    const hit = m.deniedSkills.find(d => d.toLowerCase() === s || d.toLowerCase().split(':').pop() === s)
    if (hit) return machineDeny(m, `the ${call.skill} skill`)
  }
  if ((tool === 'Bash' || tool === 'PowerShell') && typeof call.command === 'string' && m.deniedCommands.length) {
    const tools = m.deniedCommands.map(t => t.toLowerCase())
    let bash = call.command
    if (tool === 'PowerShell') {
      try {
        bash = toBash(call.command)
      } catch {
        bash = call.command
      }
    }
    if (runsDataTool(bash, tools) && dataWord(tools).test(call.command)) {
      const which = tools.find(t => new RegExp(`(^|[^\\w.-])${esc(t)}(\\.(exe|cmd|bat))?([^\\w.-]|$)`, 'i').test(call.command as string)) ?? tools[0]
      return machineDeny(m, `${tool} running ${which}`)
    }
  }
  return undefined
}


// Registered by the gate's register, in its classic.PreToolUse chain after rule-locks.
export async function hardBlocksPreToolUse($: EngineInterface, e: Parameters<Pre>[1], next: Parameters<Pre>[2]) {
  const call = e as unknown as Call
  const tool = String(call.tool)
  if (tool !== 'Bash' && tool !== 'PowerShell' && tool !== 'Agent' && tool !== 'Skill') return next(e)
  const m = await machineOf($)
  const hit = m ? machineHit(call, m) : undefined
  if (hit) return { deny: hit }
  if ((tool === 'Bash' || tool === 'PowerShell') && typeof call.command === 'string') {
    let command = call.command
    if (tool === 'PowerShell') {
      try {
        command = toBash(command)
      } catch {
        // the raw text, read fail-closed
      }
    }
    const cwd = await $.session.cwd()
    const g = gitShared(command, { cwd: cwd ? cwd.replace(/\\/g, '/') : null, home: await homeOf($) })
    if (g) return { deny: g }
  }
  if (tool === 'Agent' && String(call.subagent_type ?? '') === 'fix' && call.isolation !== 'worktree' && typeof call.prompt === 'string') {
    const repo = codeRepoNamed(call.prompt, await homeOf($))
    if (repo) return { deny: fixWorktreeDeny(repo) }
  }
  return next(e)
}
// Fails closed for a git, agent or skill call: a broken check denies.
export function hardBlocksPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<Pre>>[1], next: Parameters<CatchHandler<Pre>>[2]) {
  if (next.called) return next(e)
  const call = e as unknown as Call
  const risky = call.tool === 'Agent' || call.tool === 'Skill' || /\bgit\b/.test(String(call.command ?? ''))
  return risky ? { deny: `gate: a hard-block check failed, so this call is denied (fail closed). Ask ${owner()} or retry.` } : next(e)
}

// ---------------------------------------------------------------------------------------------
// Denied agent types (config deniedAgentTypes).
// A spawn the model made of an untyped, catch-all or worker type is denied, and
// the deny names the brain's agent types (config agentTypes).

export function agentTypeDeny(type: string | undefined): string | undefined {
  const denied = strings(config().deniedAgentTypes)
  if (!typeDenied(type, denied)) return undefined
  const goal = strings(config().agentTypes)
  const t = (type ?? '').trim()
  const head = t === '' ? 'Agent launch denied: no subagent_type was set.' : `Agent launch denied: "${t}" is a type this brain does not use.`
  const pick = goal.length ? `Use a goal agent type: ${goal.join(', ')}.` : "Pick the type built for this task from the Agent tool's list."
  return `gate [agent-types]: ${head} ${pick} Re-launch with subagent_type set.${ruleNote('agent-types')}`
}
