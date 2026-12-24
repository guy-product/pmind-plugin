// "<loop>:<rules file path>" for each rules file an agent loop ("main" or the agent id) was shown.
export type Injected = string[]

// Rules folders each Agent call's brief named (none for a brief that names no folder), by the
// call's tool_use_id, waiting for the SubagentStart of that agent type.
export type AgentFolders = { id: string; type: string; folders: string[] }[]

// "<loop>:<file path>" for each changed-under-me note given.
export type ChangedNoted = string[]

declare module 'claude-code' {
  interface PluginState {
    context: { injected: Injected; agentFolders: AgentFolders; changedNoted: ChangedNoted }
  }
}
