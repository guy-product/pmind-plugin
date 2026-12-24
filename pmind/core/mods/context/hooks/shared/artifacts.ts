// Which artifact calls put a page in front of new people: the check behind the `artifact-publish`
// row. One copy: core/mods/shared/artifacts.ts, copied into each mod that lists it in
// hooks/shared.list (the context mod runs the checks.json row; the gate's rule-locks runs a config
// `locks` row of the same id).
//
// Asks on:
//   - a first publish: a new artifact or page (publish_version or publish_files with no slug,
//     create_from_type, which always makes a new one)
//   - a sharing change: a tool of an artifacts server whose name shares, unshares or sets who can
//     see a page, or a call that carries a field that sets it (read, visibility, access, share,
//     sharing, public). `shared_live` only states who already sees the page and changes nothing.
//   - the legacy built-in Artifact tool: no action, or action publish (it has no slug to tell a
//     first publish from a republish)
// Passes: a republish or edit of a page that exists (a slug is given), reads, comments, pins,
// assets, copies into an existing page. With `republish: true` (the row's params), a republish
// asks too.
//
// No runtime import: node can run this file as is.

export type PublishCall = Record<string, unknown> & { tool: string }

/** An artifacts server's tool: mcp__<server with "artifact" in it>__<name>; the name, else undefined. */
export function artifactTool(tool: string): string | undefined {
  const m = /^mcp__(.+?)__(.+)$/.exec(tool)
  if (!m || !/artifact/i.test(m[1]!)) return undefined
  return m[2]
}

const CREATES = new Set(['publish_version', 'publish_files'])
const REPUBLISHES = new Set(['publish_version', 'publish_files', 'edit_version', 'copy_file'])
const ALWAYS_NEW = new Set(['create_from_type'])
const SHARE_NAME = /(?:^|_)(?:un)?share(?:_|$)|(?:^|_)(?:visibility|access|permissions?|publish_to_web|make_public|unpublish)(?:_|$)/i
const SHARE_FIELDS = ['read', 'visibility', 'access', 'share', 'sharing', 'public', 'shared_with', 'share_with'] as const

const given = (v: unknown): boolean => (typeof v === 'string' ? v.trim() !== '' : v !== undefined && v !== null)

/** Why this call needs the owner's yes ("first publish: ...", "sharing change: ..."), or undefined. */
export function publishKind(call: PublishCall, opts: { republish?: boolean } = {}): string | undefined {
  const tool = String(call.tool)
  if (tool === 'Artifact') {
    const a = call.action
    return a === undefined || a === 'publish' ? `publish: ${String(call.file_path ?? call.url ?? 'a page')}` : undefined
  }
  const name = artifactTool(tool)
  if (name === undefined) return undefined
  if (SHARE_NAME.test(name)) return `sharing change: ${name}`
  const field = SHARE_FIELDS.find(f => given(call[f]))
  if (field) return `sharing change: ${name} sets ${field}`
  if (ALWAYS_NEW.has(name)) return `first publish: ${name} makes a new page`
  if (CREATES.has(name) && !given(call.slug)) return `first publish: ${name} with no slug makes a new page`
  if (opts.republish === true && REPUBLISHES.has(name) && given(call.slug)) return `republish: ${name} to ${String(call.slug)}`
  return undefined
}
