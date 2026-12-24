import { atom, read, update } from 'claude-code'
import type { CatchHandler, EngineInterface, HookOf, Register, Timer } from 'claude-code'

import type { AgentsPaneRow, AgentsPaneStatus } from '../types'
import { homeOf, loadOrHint, section } from './shared/brain-config'

const PANE = 'agents'
const TITLE = 'Agents'
/** Body columns the pane asks for when docked; a dragged width still wins. */
const PANE_COLS = 44
const KEEP = 15
const TICK_MS = 5000
/** Rows the band above the prompt draws before it folds the rest into "+N more". */
export const BAND_CAP = 6

// Bump the shape tag when a row's fields change: an older value is declined.
const rows = atom({ plugin: 'agents-pane', key: 'rows' } as const, [], {
  shape: 'rows-1',
})
const autoOpened = atom(
  { plugin: 'agents-pane', key: 'autoOpened' } as const,
  false,
)

type $ = EngineInterface

/** Running first (newest first), then finished, most recently ended first. */
export function ordered(list: readonly AgentsPaneRow[]): AgentsPaneRow[] {
  const running = list
    .filter(row => row.status === 'running')
    .sort((a, b) => b.startedAt - a.startedAt)
  const finished = list
    .filter(row => row.status !== 'running')
    .sort(
      (a, b) => (b.endedAt ?? b.startedAt) - (a.endedAt ?? a.startedAt),
    )

  return [...running, ...finished]
}

/** Every running row stays; finished rows fill what is left of KEEP. */
function trimmed(list: readonly AgentsPaneRow[]): AgentsPaneRow[] {
  const all = ordered(list)
  const running = all.filter(row => row.status === 'running')
  const finished = all.filter(row => row.status !== 'running')

  return [...running, ...finished.slice(0, Math.max(0, KEEP - running.length))]
}

export function elapsed(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000))
  if (s < 60) return `${s}s`
  const m = Math.floor(s / 60)
  if (m < 60) return `${m}m`
  const h = Math.floor(m / 60)

  return `${h}h${String(m % 60).padStart(2, '0')}`
}

function cut(text: string, width: number): string {
  if (width <= 0) return ''
  if (text.length <= width) return text

  return width === 1 ? '…' : `${text.slice(0, width - 1)}…`
}

const LOOK: Record<AgentsPaneStatus, { word: string; color: string }> = {
  running: { word: 'run', color: 'warning' },
  done: { word: 'done', color: 'success' },
  failed: { word: 'fail', color: 'error' },
}

// Claude Code's own palette for the agent `color:` names, as hex so every
// surface draws the same hue (no theme key carries these, and the terminal
// has no "purple", "orange" or "pink").
export const AGENT_HEX: Record<string, string> = {
  red: '#dc2626',
  blue: '#2563eb',
  green: '#16a34a',
  yellow: '#ca8a04',
  purple: '#9333ea',
  orange: '#ea580c',
  pink: '#db2777',
  cyan: '#0891b2',
  // Extra hues for built-in types, which have no agent file to carry a color.
  indigo: '#4f46e5',
  teal: '#0d9488',
  lime: '#65a30d',
  brown: '#92400e',
}

/** Claude Code's built-in types: no agent file, so their color lives here. The brain's own
 *  types (and plugin types) take theirs from config `agentColors` ({ type: color name }),
 *  then from ~/.claude/agents/*.md, which wins. */
export const FALLBACK: Record<string, string> = {
  Explore: 'orange',
  Plan: 'pink',
  claude: 'red',
  'claude-code-guide': 'indigo',
  'statusline-setup': 'teal',
  'general-purpose': 'lime',
}

/** The color names config `agentColors` gives, only names AGENT_HEX knows. */
export function configColors(config: Record<string, unknown> | undefined): Record<string, string> {
  const out: Record<string, string> = {}
  if (!config) return out
  for (const [type, color] of Object.entries(section(config, 'agentColors'))) {
    if (typeof color === 'string' && AGENT_HEX[color.toLowerCase()]) out[type] = color.toLowerCase()
  }

  return out
}

// Read once per session start (and again on a reload): built-ins, config, then the agent files.
let typeColors: Record<string, string> = { ...FALLBACK }

/** The bar color for an Agent row's type: every colored type gets one, so
 *  all Agent rows look the same; undefined for a type with no color. */
export function barColor(type: string): string | undefined {
  return typeColor(type)
}

/** A type's hex color, or undefined for a type with none (teammates,
 *  unlisted types), which the row draws dim. */
export function typeColor(type: string): string | undefined {
  const name = typeColors[type]

  return name === undefined ? undefined : AGENT_HEX[name]
}

/** `name:` and `color:` from an agent file's frontmatter. */
export function frontmatter(text: string): { name?: string; color?: string } {
  const match = /^---\r?\n([\s\S]*?)\r?\n---/.exec(text)
  if (!match) return {}
  const out: { name?: string; color?: string } = {}
  for (const line of (match[1] ?? '').split(/\r?\n/)) {
    const kv = /^(name|color):\s*['"]?([^'"#\s]+)['"]?\s*(#.*)?$/.exec(line)
    if (kv) out[kv[1] as 'name' | 'color'] = kv[2]
  }

  return out
}

/** Reads every ~/.claude/agents/*.md for its color; keeps the fallback map
 *  when the folder or a file does not read. */
async function loadTypeColors($: $): Promise<void> {
  let base: Record<string, string> = { ...FALLBACK }
  try {
    const l = await loadOrHint($, 'agents-pane')
    base = { ...FALLBACK, ...configColors(l.config) }
  } catch {
    // No config: the built-in map stands.
  }
  typeColors = { ...base }
  let home: string | undefined
  try {
    home = await homeOf($)
  } catch {
    // No home: the fallback map stands.
  }
  if (!home) return
  const dir = `${home.replace(/[\\/]+$/, '')}/.claude/agents`
  let entries: Awaited<ReturnType<$['fs']['list']>> = []
  try {
    entries = await $.fs.list(dir)
  } catch {
    return
  }
  const found: Record<string, string> = {}
  for (const entry of entries) {
    if (!entry.name.endsWith('.md') || entry.kind === 'dir') continue
    try {
      const meta = frontmatter(await $.fs.read(`${dir}/${entry.name}`))
      const name = meta.name ?? entry.name.slice(0, -3)
      const color = meta.color?.toLowerCase()
      if (color && AGENT_HEX[color]) found[name] = color
    } catch {
      // Unreadable file: its type keeps the fallback color, if any.
    }
  }
  typeColors = { ...base, ...found }
  $.ui.invalidate('ui.render')
}

let ticker: Timer | undefined

/** Redraws elapsed times and reconciles with the engine's agent list while
 *  anything runs; stops itself once nothing does. */
function ensureTicker($: $): void {
  if (ticker) return
  ticker = $.clock.every(TICK_MS, () => {
    void tick($)
  })
}

async function tick($: $): Promise<void> {
  const list = await read($, rows)
  if (!list.some(row => row.status === 'running')) {
    ticker?.cancel()
    ticker = undefined

    return
  }
  let live: Awaited<ReturnType<$['agent']['list']>> = []
  try {
    live = await $.agent.list()
  } catch {
    // No list: the timer still redraws elapsed times.
  }
  const settled = new Map<string, AgentsPaneStatus>()
  for (const info of live) {
    if (info.status === 'completed') settled.set(info.id, 'done')
    if (info.status === 'failed' || info.status === 'killed')
      settled.set(info.id, 'failed')
  }
  const now = await $.clock.now()
  const changes = list.some(
    row => row.status === 'running' && settled.has(row.id),
  )
  if (changes) {
    await update($, rows, current =>
      trimmed(
        current.map(row => {
          const status = settled.get(row.id)

          return row.status === 'running' && status
            ? { ...row, status, endedAt: now }
            : row
        }),
      ),
    )
  } else {
    $.ui.invalidate('ui.render')
  }
}

async function openPane($: $): Promise<string> {
  const opened = await $.ui.open({ id: PANE, title: TITLE, columns: PANE_COLS })

  return opened.isPlaced
    ? 'Agents pane opened.'
    : `Agents pane waits to be placed: ${opened.reason}`
}

export async function paneSessionStart($: EngineInterface, e: Parameters<HookOf<'session.start'>>[1], next: Parameters<HookOf<'session.start'>>[2]) {
  // `/agents` is a name Claude Code ships (a hidden, removed command), so it
  // cannot be registered; the command.run hook below answers it instead.
  // A refused name must not skip the colors and timer below.
  await $.command
    .register({
      name: 'agents-pane',
      description: 'Show the Agents pane: running and finished agents',
    })
    .catch(() => undefined)
  await loadTypeColors($)
  const list = await read($, rows)
  if (list.some(row => row.status === 'running')) ensureTicker($)

  return next(e)
}
export function paneSessionStartCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'session.start'>>>[1], next: Parameters<CatchHandler<HookOf<'session.start'>>>[2]) {
  return next(e)
}

export async function paneTurnComplete($: EngineInterface, e: Parameters<HookOf<'turn.complete'>>[1], next: Parameters<HookOf<'turn.complete'>>[2]) {
  const agentId = e.agentId
  if (agentId !== undefined) {
    const list = await read($, rows)
    if (list.some(row => row.id === agentId)) {
      const status: AgentsPaneStatus =
        e.reason === 'answer' ? 'done' : 'failed'
      const now = await $.clock.now()
      await update($, rows, current =>
        trimmed(
          current.map(row =>
            row.id === agentId ? { ...row, status, endedAt: now } : row,
          ),
        ),
      )
    }
  }

  return next(e)
}
export function paneTurnCompleteCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'turn.complete'>>>[1], next: Parameters<CatchHandler<HookOf<'turn.complete'>>>[2]) {
  return next(e)
}

const registerAgentsPane: Register = on => {

  on('command.run', { command: 'agents' }, async $ => ({
    text: await openPane($),
  })).catch(($, e, next) => next(e))
  on('command.run', { command: 'agents-pane' }, async $ => ({
    text: await openPane($),
  })).catch(($, e, next) => next(e))

  on('agent.spawn', async ($, e, next) => {
    const spawned = await next(e)
    const agentId = e.resume?.agentId ?? spawned.agentId
    if (spawned.deny !== undefined || agentId === undefined) return spawned

    const now = await $.clock.now()
    const row: AgentsPaneRow = {
      id: agentId,
      type: e.isTeammate ? 'teammate' : e.subagentType,
      description: e.description,
      status: 'running',
      startedAt: now,
    }
    await update($, rows, current => {
      const known = current.find(one => one.id === agentId)
      const kept = current.filter(one => one.id !== agentId)

      return trimmed([
        ...kept,
        known
          ? { ...known, status: 'running', startedAt: now, endedAt: undefined }
          : row,
      ])
    })
    ensureTicker($)

    if (!(await read($, autoOpened))) {
      await update($, autoOpened, () => true)
      // Opened unasked, the pane waits below 144 columns; the band above the
      // prompt still shows the running agents, so a miss is logged only.
      void $.ui.open({ id: PANE, title: TITLE, columns: PANE_COLS }).then(
        opened => {
          if (!opened.isPlaced)
            $.ui.log(`agents-pane: pane not placed: ${opened.reason}`, {
              to: 'debug',
            })
        },
        error => {
          $.ui.log(`agents-pane: pane open failed: ${String(error)}`, {
            to: 'debug',
          })
        },
      )
    }

    return spawned
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const list = ordered(await read($, rows))
    const now = await $.clock.now()
    const cols = Math.max(20, e.props.bodyColumns)

    if (list.length === 0) {
      return (
        <Box flexDirection="column">
          <Text dimColor>No agents launched yet.</Text>
        </Box>
      )
    }

    const count = (status: AgentsPaneStatus) =>
      list.filter(row => row.status === status).length
    const summary = [
      `${count('running')} running`,
      `${count('done')} done`,
      count('failed') > 0 ? `${count('failed')} failed` : '',
    ]
      .filter(Boolean)
      .join(' · ')

    const typeWidth = Math.min(
      14,
      Math.max(4, ...list.map(row => row.type.length)),
      Math.max(4, Math.floor(cols / 4)),
    )

    return (
      <Box flexDirection="column">
        <Text dimColor>{summary}</Text>
        {list.map(row => {
          const look = LOOK[row.status]
          const time = elapsed((row.endedAt ?? now) - row.startedAt)
          // The row's color is its type's; status keeps its own word color.
          const color = typeColor(row.type)
          const paint =
            color === undefined ? { dimColor: true } : { color }
          // status(4) + space + type + space + goal + space + time(5)
          const goalWidth = cols - 4 - 1 - typeWidth - 1 - 1 - 5

          return (
            <Button
              key={row.id}
              plain
              onPress={async () => {
                const shown = await $.ui.view({ agentId: row.id })
                if (shown.deny !== undefined)
                  $.ui.toast(`Agents: ${shown.deny}`)
              }}
            >
              <Text color={look.color}>{look.word.padEnd(4)}</Text>{' '}
              <Text {...paint}>
                {cut(row.type, typeWidth).padEnd(typeWidth)}
              </Text>{' '}
              <Text {...paint}>
                {cut(row.description, goalWidth).padEnd(
                  Math.max(0, goalWidth),
                )}
              </Text>{' '}
              <Text dimColor>{time.padStart(5)}</Text>
            </Button>
          )
        })}
      </Box>
    )
  }).catch(($, e, next) => next(e))

  // The transcript's Agent line: every colored type gets a bar of its color
  // in front of the row, so all Agent rows look the same.
  on('ui.render', { component: 'ToolUse' }, async ($, e, next) => {
    const row = await next(e)
    if (e.props.tool !== 'Agent') return row
    const input = (e.props.input ?? {}) as { subagent_type?: unknown }
    const type =
      typeof input.subagent_type === 'string' && input.subagent_type !== ''
        ? input.subagent_type
        : 'general-purpose'
    const color = barColor(type)
    if (color === undefined) return row
    const { Box, Text } = $.ui.resolve(e)

    return (
      <Box flexDirection="row">
        <Text color={color}>▌</Text>
        <Box flexDirection="column" flexGrow={1}>
          {row}
        </Box>
      </Box>
    )
  }).catch(($, e, next) => next(e))

  // The native agent list below the prompt draws subagent rows without their
  // type color, so the band above the prompt draws one colored row per running
  // agent. It draws after what the hooks beneath drew (next-steps among them),
  // so neither hides the other.
  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const below = await next(e)
    if (e.props.hasSurvey || e.props.view.agentId !== undefined) return below
    const running = ordered(await read($, rows)).filter(
      row => row.status === 'running',
    )
    if (running.length === 0) return below

    const { Box, Text } = $.ui.resolve(e)
    const now = await $.clock.now()
    const cols = Math.max(20, e.props.bodyColumns)
    const shown =
      running.length > BAND_CAP ? running.slice(0, BAND_CAP) : running
    const more = running.length - shown.length
    const typeWidth = Math.min(
      14,
      Math.max(4, ...shown.map(row => row.type.length)),
      Math.max(4, Math.floor(cols / 4)),
    )
    // dot(1) + space + type + space + goal + space + run(3) + space + time(5)
    const goalWidth = Math.max(0, cols - 2 - typeWidth - 1 - 1 - 3 - 1 - 5)

    return (
      <Box flexDirection="column">
        {below}
        {shown.map(row => {
          const color = typeColor(row.type)
          const paint = color === undefined ? { dimColor: true } : { color }

          return (
            <Box key={`band-${row.id}`}>
              <Text {...paint}>●</Text>{' '}
              <Text {...paint}>
                {cut(row.type, typeWidth).padEnd(typeWidth)}
              </Text>{' '}
              <Text>{cut(row.description, goalWidth).padEnd(goalWidth)}</Text>{' '}
              <Text color={LOOK.running.color}>{LOOK.running.word}</Text>{' '}
              <Text dimColor>{elapsed(now - row.startedAt).padStart(5)}</Text>
            </Box>
          )
        })}
        {more > 0 ? (
          <Text key="band-more" dimColor>{`+${more} more`}</Text>
        ) : null}
      </Box>
    )
  }).catch(($, e, next) => next(e))
}

export const register: Register = (on, options) => {
  registerAgentsPane(on, options)
  on('session.start', ($, e, next) => paneSessionStart($, e, next)).catch(($, e, next) => paneSessionStartCatch($, e, next))
  on('turn.complete', ($, e, next) => paneTurnComplete($, e, next)).catch(($, e, next) => paneTurnCompleteCatch($, e, next))
}
