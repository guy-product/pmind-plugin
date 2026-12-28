// context-fill: one note when the main thread's context passes checks.context-fill.warn (60%) and one
// at .critical (70%), each once per session, so the owner saves and clears before quality drops,
// instead of an opaque /compact (research R1, idea 4).
// Hooks get no context_window field (the statusline does), so the fill comes from the transcript:
// the newest main-thread assistant record's usage, input plus cache reads and writes, the sum the
// statusline docs call total_input_tokens. A compact_boundary after it means the fill is unknown (0).

export const DEFAULT_WARN = 60
export const DEFAULT_CRITICAL = 70
// The auto-compact window on Opus 4.7 and later, Sonnet 5 and later, Haiku 5.5 and the Fable models
// ("auto is 400K", code.claude.com/docs/en/model-config § Compaction near 400K on a 1M model).
export const DEFAULT_WINDOW = 400_000
export const OLD_WINDOW = 200_000
const OLD_MODEL = /claude-(?:3|(?:opus|sonnet)-4(?:-[0-6]\b|[-@]\d{8}\b|$)|haiku-4)|claude-[a-z]+-4-[0-6]\b/i

/** compacted: a compaction is the newest record, so the fill is unknown. */
export type Fill = { tokens: number; model?: string; compacted?: true }

/** The newest main-thread fill in a transcript's JSONL text; tokens 0 when none or a compaction since. */
export function fillOf(jsonl: string): Fill {
  const lines = jsonl.split('\n')
  for (let i = lines.length - 1; i >= 0; i--) {
    const line = lines[i] ?? ''
    if (!line.includes('"usage"') && !line.includes('compact_boundary')) continue
    let r: any
    try {
      r = JSON.parse(line)
    } catch {
      continue
    }
    if (r?.type === 'system' && r?.subtype === 'compact_boundary') return { tokens: 0, compacted: true }
    if (r?.type !== 'assistant' || r?.isSidechain === true) continue
    const u = r?.message?.usage
    if (!u || r?.message?.model === '<synthetic>') continue
    const tokens = ['input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'].reduce((s, k) => s + (Number(u[k]) || 0), 0)
    return { tokens, model: typeof r.message.model === 'string' ? r.message.model : undefined }
  }
  return { tokens: 0 }
}

/** "400k", "1M", "200000" or a number: tokens, or undefined. */
export function tokensOf(v: unknown): number | undefined {
  const one = Array.isArray(v) ? v[0] : v
  if (typeof one === 'number') return Number.isFinite(one) && one > 0 ? one : undefined
  if (typeof one !== 'string') return undefined
  const m = /^\s*(\d+(?:\.\d+)?)\s*([kKmM]?)\s*$/.exec(one)
  if (!m) return undefined
  const unit = (m[2] ?? '').toLowerCase()
  const n = Number(m[1]) * (unit === 'k' ? 1e3 : unit === 'm' ? 1e6 : 1)
  return n > 0 ? n : undefined
}

const pct = (v: unknown, d: number): number => {
  const n = tokensOf(v)
  return n !== undefined && n <= 100 ? n : d
}

export type FillSettings = { warn: number; critical: number; window?: number }

/** checks.context-fill.warn, .critical (percent) and .window (tokens; else the env or the model's). */
export function fillSettings(s: Record<string, unknown>): FillSettings {
  return { warn: pct(s.warn, DEFAULT_WARN), critical: pct(s.critical, DEFAULT_CRITICAL), window: tokensOf(s.window) }
}

/** The window the percent is of: config, then CLAUDE_CODE_AUTO_COMPACT_WINDOW, then by model. */
export function windowOf(set: number | undefined, env: string | undefined, model: string | undefined): number {
  return set ?? tokensOf(env) ?? (model && OLD_MODEL.test(model) ? OLD_WINDOW : DEFAULT_WINDOW)
}

// The highest level noted per session; a fill back under warn (a compaction) arms both again.
const noted = new Map<string, number>()
export function resetFill(): void {
  noted.clear()
}

/** 0 nothing new, 1 the warn note is due, 2 the critical one. Each once per session. */
export function levelDue(session: string, percent: number, s: FillSettings): 0 | 1 | 2 {
  const at = percent >= s.critical ? 2 : percent >= s.warn ? 1 : 0
  const had = noted.get(session) ?? 0
  if (at === 0) {
    noted.delete(session)
    return 0
  }
  if (at <= had) return 0
  noted.set(session, at)
  return at
}
