import type { On } from 'claude-code'

// The PRD tests' world. The ticket guard runs
// beside the PRD checks, so it sees their saves too: every id those tests use was read live this
// session (and stays read after a save), and one draft with a ship receipt holds the template
// headers, so a patch that swaps a header is a line Claude wrote. Test helper only.
export const HOME = '/Users/user'
export const BRAIN = `${HOME}/Projects/team-brain`
const READS = `${HOME}/.claude/state/gate/ticket-reads-s1.json`
const RECEIPTS = `${HOME}/.claude/deslop-receipts`
export const norm = (p: string) => p.replace(/\\/g, '/').replace(/^(?:.*\/)?[A-Za-z]:(?=\/|$)/, '')
const SEEN = [['p1'], ['p2'], ['m1'], ['m1: discovery'], ['r1'], ['eng-1'], ['p-acm-24'], ['p-acm-25'], ['p-acm-22'], ['u-24']]
const WORLD_DRAFT = '## OPEN QUESTIONS\n## SCORING SUGGESTION\n'
const WORLD_SHA = 'cc2db51981d1b2752ad91b342950f16b115dfc36a25573e38cf09c8ccd68e8b5'

export function ticketWorld(on: On): void {
  const files = new Map<string, string>([[norm(READS), JSON.stringify({ groups: SEEN })]])
  files.set(norm(`${BRAIN}/drafts/prd-world.md`), WORLD_DRAFT)
  files.set(norm(`${RECEIPTS}/${WORLD_SHA}.json`), JSON.stringify({ sha: WORLD_SHA, file: 'drafts/prd-world.md', kind: 'linear', at: '2026-11-29T00:00:00Z', checks: {} }))
  const dirs = (d: string) => [...files.keys()].filter(p => p.startsWith(`${d}/`) && !p.slice(d.length + 1).includes('/')).map(p => p.slice(d.length + 1))
  on('env.get', (_, e) => ({ value: e.name === 'HOME' ? HOME : undefined }))
  on('fs.exists', (_, e) => ({ value: files.has(norm(e.path)) || dirs(norm(e.path)).length > 0 }))
  on('fs.read', (_, e) => (files.has(norm(e.path)) ? { value: files.get(norm(e.path))! } : { deny: 'ENOENT' }))
  // A save clears its read; the reads file keeps every id read, so a second save in one test passes too.
  on('fs.write', (_, e) => (norm(e.path) === norm(READS) || files.set(norm(e.path), e.text), { value: undefined }))
  on('fs.list', (_, e) => ({ value: dirs(norm(e.path)).map(name => ({ name, kind: 'file' as const, size: 1, mtimeMs: 0 })) }) as never)
  on('session.id', () => ({ value: 's1' }))
  on('session.cwd', () => ({ value: BRAIN }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('classic.PostToolUse', () => ({}))
}
