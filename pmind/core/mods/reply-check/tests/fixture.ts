import type { On } from 'claude-code'
// The made-up brain every reply-check test runs on: a config, the reply and ask rows of a
// checks.json (fixtures/rows.ts, names made up), and the brain's top folders.
import rowsJson from './fixtures/rows'
import { parseRows } from '../hooks/shared/checks'
import { configure, settingsOf } from '../hooks/settings'

export const HOME = '/Users/you'
export const BRAIN = '/Users/you/Projects/team-brain'
export const TOPS = ['archive', 'company', 'connectors', 'decisions', 'docs', 'drafts', 'evals', 'examples', 'installer', 'knowledge', 'mods', 'notes', 'personal', 'rules', 'scripts', 'self', 'skills', 'source', 'templates']
export const KEYS = ['ACM', 'OPS', 'WEB']
export const CONFIG: Record<string, unknown> = {
  brainRoot: '.',
  owner: { name: 'Robin' },
  // The shape scripts/make_config.py writes from COMPANY § Ticket prefixes.
  ticketPrefixes: { projects: ['P-ACM-', 'P-WEB-'], issues: KEYS.map(k => `${k}-`) },
  ticketTool: { connectorPrefix: 'mcp__claude_ai_Linear__' },
  chat: { connectorPrefix: 'mcp__claude_ai_Slack__', sendTools: ['mcp__claude_ai_Slack__slack_send_message'] },
  draftsDir: 'drafts',
  receiptsDir: '~/.claude/deslop-receipts',
  paths: { recommendationLog: 'knowledge/org/recommendation-log.md' },
  writing: { bulletCeiling: 40 },
}
export const ROWS = parseRows(rowsJson)
export const setup = (over: Record<string, unknown> = {}) => configure(settingsOf({ ...CONFIG, ...over }, ROWS, BRAIN, TOPS))
setup()

/** Mounts the made-up brain beneath the plugin: HOME, the session folder, brain.config.json and
 *  checks.json on a disk of `files`, which a test may add to (receipts, drafts). */
export function mountBrain(on: On, files: Record<string, string> = {}, env: Record<string, string> = {}, cwd = BRAIN): Record<string, string> {
  files[`${BRAIN}/brain.config.json`] ??= JSON.stringify(CONFIG)
  files[`${BRAIN}/checks.json`] ??= JSON.stringify(rowsJson)
  const vars: Record<string, string> = { HOME, USERPROFILE: HOME, ...env }
  on('env.get', (_, e) => ({ value: vars[e.name] }))
  on('session.cwd', () => ({ value: cwd }))
  on('session.info', () => ({ value: { platform: 'darwin', isHosted: false } as never }))
  on('session.id', () => ({ value: 's1' }))
  on('clock.now', () => ({ value: Date.UTC(2026, 10, 29, 10, 0, 0) }))
  on('fs.exists', (_, e) => ({ value: norm(e.path) in files || Object.keys(files).some(f => f.startsWith(`${norm(e.path)}/`)) }))
  on('fs.read', (_, e) => (norm(e.path) in files ? { value: files[norm(e.path)]! } : { deny: 'ENOENT' }))
  on('fs.write', (_, e) => {
    files[norm(e.path)] = e.text
    return { value: undefined }
  })
  on('fs.stat', (_, e) => (norm(e.path) in files ? { value: { kind: 'file' as const, size: 1, mtimeMs: 1, isLink: false } } : { deny: 'ENOENT' }))
  on('fs.list', (_, e) => {
    const dir = norm(e.path)
    if (dir === BRAIN) return { value: TOPS.map(name => ({ name, kind: 'dir' as const, size: 0, mtimeMs: 0, isLink: false })) }
    const names = new Set(Object.keys(files).filter(f => f.startsWith(`${dir}/`)).map(f => f.slice(dir.length + 1).split('/')[0]!))
    return { value: [...names].map(name => ({ name, kind: (`${dir}/${name}` in files ? 'file' : 'dir') as 'file', size: 1, mtimeMs: 1, isLink: false })) }
  })
  return files
}
export const norm = (p: string) => p.replace(/\\/g, '/').replace(/^[A-Za-z]:/, '')
