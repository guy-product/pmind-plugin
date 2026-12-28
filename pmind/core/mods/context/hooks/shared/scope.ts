import type { Loaded } from './brain-config'

// Where the session-wide hooks of a mod act. One copy: core/mods/shared/scope.ts, copied into each
// mod that lists it by core/scripts/sync_shared.py. The gate and the context mod use it, so a
// session is inside the brain for both or for neither.
//
// Inside is: the session folder is brainRoot or below it (brain-config.ts inScope), or it is the
// home folder itself, where sessions about the brain are often started. A folder below home that is
// not in the brain is outside. "scope": "global" in brain.config.json makes every folder inside.
// The session folder is $.session.root(), so a shell `cd` changes nothing; `/cd` or a worktree move does.

/** True when a session-wide hook acts in this session. */
export function acts(l: Pick<Loaded, 'inScope' | 'cwd' | 'home'> & Partial<Pick<Loaded, 'root'>>): boolean {
  if (l.inScope) return true
  const c = (l.root ?? l.cwd ?? '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
  const h = (l.home ?? '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
  return c !== '' && c === h
}
