// Chains the hooks of modules that share one plugin. A plugin hooks an event once per matcher,
// so where two of its modules hook the same event, register.ts registers it once and runs their
// hooks through chain(), in module order (first outermost, the order one plugin's own
// registrations nest in).
// The engine only lets $ reach named functions, so each link is a closure written in
// register.ts that calls the module's named hook with $; chain() itself never sees $.
// Each hook keeps the engine's rules for its own next and .catch:
//   - next(e) runs the rest of the chain, then whatever lies beneath the plugin, and reads
//     origin, signal, budget and the rest from the real next;
//   - a hook that throws runs its .catch handler, whose next carries error and called and
//     replays what the hook's last next call settled to (or runs the rest once);
//   - a hook with no handler that throws is absent: the chain goes on without it.
// One copy: core/mods/shared/combine.ts, copied into each mod by core/scripts/sync_shared.py.

type AnyNext = ((e: any) => Promise<any>) & Record<string, any>
export type Link = {
  /** Runs the module's hook: `(x, n) => moduleHook($, x, n)`. */
  run: (e: any, next: any) => any
  /** Runs its .catch handler, when it had one: `(x, n) => moduleHookCatch($, x, n)`. */
  onError?: (e: any, next: any) => any
}

const PASS = ['to', 'signal', 'is', 'event', 'origin', 'trace', 'budget'] as const

// A next for one link: calling it runs `rest`; the engine's own fields read through.
function link(real: AnyNext, rest: (e: any) => Promise<any>, extra: Record<string, unknown> = {}): any {
  const fn = (e: any) => rest(e)
  for (const k of PASS) Object.defineProperty(fn, k, { get: () => real[k], enumerable: true })
  for (const [k, v] of Object.entries(extra)) Object.defineProperty(fn, k, { value: v, enumerable: true })
  return fn
}

const errText = (err: unknown): string => {
  if (err instanceof Error) return err.message || err.name
  if (typeof err === 'string') return err
  if (err && typeof err === 'object') {
    const o = err as Record<string, unknown>
    if (typeof o.message === 'string' && o.message) return o.message
    if (typeof o.stderr === 'string' && o.stderr) return o.stderr
    try { return JSON.stringify(err) } catch { return Object.keys(o).join(', ') }
  }
  return String(err)
}

const failure = (err: unknown) => ({
  kind: 'throw' as const,
  message: errText(err),
  budget: 0,
})

/** Runs `links` as one hook's body: `on('x', ($, e, next) => chain(e, next, [...]))`. */
export function chain(e: any, next: any, links: readonly Link[]): Promise<any> {
  const run = async (i: number, ev: any): Promise<any> => {
    const one = links[i]
    if (one === undefined) return next(ev)
    let called = false
    let last: Promise<any> | undefined
    const rest = (x: any) => {
      called = true
      last = run(i + 1, x)
      return last
    }
    try {
      return await one.run(ev, link(next, rest))
    } catch (err) {
      if (one.onError === undefined) return called ? last : run(i + 1, ev)
      const replay = (x: any) => (called ? last! : rest(x))
      return one.onError(ev, link(next, replay, { error: failure(err), called }))
    }
  }
  return run(0, e)
}
