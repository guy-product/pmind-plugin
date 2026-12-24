export type AgentsPaneStatus = 'running' | 'done' | 'failed'

export type AgentsPaneRow = {
  id: string
  type: string
  description: string
  status: AgentsPaneStatus
  startedAt: number
  endedAt?: number
}

declare module 'claude-code' {
  interface PluginState {
    'agents-pane': {
      rows: Shaped<AgentsPaneRow[]>
      autoOpened: boolean
    }
  }
}
