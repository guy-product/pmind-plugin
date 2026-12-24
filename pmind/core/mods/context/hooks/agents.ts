import type { EngineInterface } from 'claude-code'
import type { Rule } from './loader'

// Subagents: every subagent starts with the brain's agent lines (config agentLines), and
// with the rules folders its Agent brief named. A folder is read from the brief when the Agent
// call is made (the tool input is never changed: auto mode refuses a call a hook rewrote), queued
// by agent type in call order, and handed to the next SubagentStart of that type.

type State$ = Pick<EngineInterface, 'state'>
const queueRef = { plugin: 'context', key: 'agentFolders' } as const
export type Queued = {
  /** The Agent call's tool_use_id. */
  id: string
  type: string
  /** Empty for a brief that names no rules folder. */
  folders: string[]
}

/** The Agent tool's default type when the call names none. */
export const DEFAULT_TYPE = 'general-purpose'

const MENTION = /(?:^|[^\w./-])((?:[A-Za-z]:)?[\w./~-]*?\brules)\/([\w./-]+)/g

/** The rules folders a brief names, as `<root>/<folder>` of the rules they match. */
export function foldersNamed(prompt: string, rules: readonly Rule[]): string[] {
  const out = new Set<string>()
  for (const m of prompt.replace(/\\/g, '/').matchAll(MENTION)) {
    const prefix = (m[1] ?? '').replace(/^\.\//, '')
    let rest = (m[2] ?? '').replace(/[.,;:)]+$/, '').replace(/\/+$/, '')
    if (/\.md$/i.test(rest)) rest = rest.includes('/') ? rest.slice(0, rest.lastIndexOf('/')) : ''
    if (!rest) continue
    for (const r of rules) {
      const rootOk = r.root === prefix || r.root.toLowerCase().endsWith(`/${prefix.toLowerCase()}`) || prefix.toLowerCase().endsWith(`/${r.root.toLowerCase()}`) || prefix.toLowerCase() === r.root.toLowerCase()
      if (rootOk && r.folder.toLowerCase() === rest.toLowerCase()) out.add(`${r.root}/${r.folder}`)
    }
  }
  return [...out].sort()
}

export const rulesIn = (rules: readonly Rule[], folder: string): Rule[] => rules.filter(r => `${r.root}/${r.folder}` === folder)

async function update($: State$, f: (q: Queued[]) => Queued[]): Promise<void> {
  for (let attempt = 0; attempt < 8; attempt++) {
    const held = await $.state.get(queueRef)
    if ((await $.state.set(queueRef, f(held.value ?? []), { ifVersion: held.version })).isSet) return
  }
}

export function enqueue($: State$, q: Queued): Promise<void> {
  return update($, list => [...list, q])
}

/** Drops the entry of `q`'s call, if it still waits. */
export function dequeue($: State$, q: Queued): Promise<void> {
  return update($, list => {
    const i = list.findIndex(x => x.id === q.id)
    return i < 0 ? list : [...list.slice(0, i), ...list.slice(i + 1)]
  })
}

/** Takes the oldest entry for this agent type; undefined when none waits. */
export async function take($: State$, type: string): Promise<Queued | undefined> {
  for (let attempt = 0; attempt < 8; attempt++) {
    const held = await $.state.get(queueRef)
    const list = held.value ?? []
    const i = list.findIndex(x => x.type === type)
    if (i < 0) return undefined
    if ((await $.state.set(queueRef, [...list.slice(0, i), ...list.slice(i + 1)], { ifVersion: held.version })).isSet) return list[i]
  }
  return undefined
}
