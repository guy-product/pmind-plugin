// The loader's two cases and the fixture per rules folder, on examples/acme-notes/ (the engine's
// made-up brain), under plain `node`. The selftest `loader` row runs it.
//
//   node core/mods/context/tests/acme.mjs [--scratch <dir>]
//
// The brain is a temp copy of examples/acme-notes/ plus the rules folders in tests/fixtures/rules/
// (acme keeps no rules of its own), so the example folder is never written. HOME and USERPROFILE
// point at a temp folder. Exit 0 when every case passes, 1 otherwise.
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { fileURLToPath } from 'node:url'
import { folderFixture, session, shown, tempHome } from './disk.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ACME = path.resolve(HERE, '../../../../examples/acme-notes')
const RULES = path.join(HERE, 'fixtures/rules')

const args = process.argv.slice(2)
const sAt = args.indexOf('--scratch')
const scratch = fs.mkdtempSync(path.join(sAt >= 0 && args[sAt + 1] ? args[sAt + 1] : os.tmpdir(), 'context-acme-'))
const slash = (p) => p.replace(/\\/g, '/')

/** A temp brain: acme, the fixture rules under rules/, a config, and `extra` files. */
function brain(name, extra = {}) {
  const root = path.join(scratch, name)
  fs.cpSync(ACME, root, { recursive: true })
  fs.cpSync(RULES, path.join(root, 'rules'), { recursive: true })
  for (const [rel, text] of Object.entries(extra)) {
    fs.mkdirSync(path.dirname(path.join(root, rel)), { recursive: true })
    fs.writeFileSync(path.join(root, rel), text)
  }
  const config = path.join(root, 'brain.config.json')
  fs.writeFileSync(config, JSON.stringify({ brainRoot: '.', rulesRoots: ['rules'], rulesIndex: 'rules/INDEX.md' }))
  return { root: slash(root), config }
}

const results = []
const check = (name, ok, detail = '') => results.push([name, ok, detail])

const b = brain('acme')
{
  const s = session({ cwd: slash(os.homedir()), home: tempHome(scratch, b.config) })
  const first = shown(await s.tool({ tool: 'Read', file_path: `${b.root}/drafts/2026-11-07-prd-offline-edits.md` }))
  check('home session, drafts/: writing rules', first.includes('rules/writing/voice.md'), first.join(', '))
  const again = await s.tool({ tool: 'Read', file_path: `${b.root}/drafts/2026-11-07-prd-offline-edits.md` })
  check('home session, drafts/: a second Read adds nothing', again.length === 0, again.join(' | ').slice(0, 80))
}
{
  const s = session({ cwd: slash(os.homedir()), home: tempHome(scratch, b.config) })
  const file = `${b.root}/knowledge/users/voc/INDEX.md`
  const main = shown(await s.tool({ tool: 'Read', file_path: file }))
  const sub = shown(await s.tool({ tool: 'Read', file_path: file, agentId: 'a1' }))
  check('subagent, knowledge/users/: discovery rules', main.includes('rules/discovery/discovery.md') && sub.includes('rules/discovery/discovery.md'), `main ${main.join(', ')}; a1 ${sub.join(', ')}`)
}
{
  const r = await folderFixture(b.config, scratch)
  const bad = r.filter(x => !x.ok)
  check('fixture: every acme rules folder loads', r.length === 3 && bad.length === 0, r.map(x => `${x.folder} ${x.ok ? 'ok' : 'FAIL'}`).join('; '))
}
{
  // A folder whose only glob matches no file never loads: the fixture must fail it.
  const dead = brain('acme-dead', { 'rules/orphans/orphan.md': '---\nloads_on:\n  - "nowhere/**"\n---\n\n## Orphan\n\n- Never shown.\n' })
  const r = await folderFixture(dead.config, scratch)
  const orphan = r.find(x => x.folder === 'rules/orphans')
  check('fixture: a folder that never loads fails', orphan !== undefined && !orphan.ok, orphan?.detail ?? 'folder not listed')
}
{
  // An index-only file with no rules index line never loads either.
  const noLine = brain('acme-noline', { 'rules/general/unlisted.md': '---\nloads_on:\n  - "index"\n---\n\n## Unlisted\n' })
  const r = await folderFixture(noLine.config, scratch)
  const general = r.find(x => x.folder === 'rules/general')
  check('fixture: an index file with no index line fails', general !== undefined && !general.ok, general?.detail ?? 'folder not listed')
}
{
  // A second root that holds only an INDEX.md and a README.md over its subfolders has no rules of
  // its own: it is not a folder that never loads. A plain note with no loads_on still fails.
  const layered = brain('acme-layered', {
    'company/rules/INDEX.md': '# Company rules\n',
    'company/rules/README.md': '# What lives here\n',
    'company/rules/build/build.md': '---\nloads_on:\n  - "drafts/**"\n---\n\n## Build\n',
  })
  fs.writeFileSync(layered.config, JSON.stringify({ brainRoot: '.', rulesRoots: ['rules', 'company/rules'], rulesIndex: 'rules/INDEX.md' }))
  const r = await folderFixture(layered.config, scratch)
  const top = r.find(x => x.folder === 'company/rules')
  const build = r.find(x => x.folder === 'company/rules/build')
  check('fixture: a root with only INDEX.md and README.md is not a dead folder', top === undefined && build?.ok === true && r.every(x => x.ok),
    r.map(x => `${x.folder} ${x.ok ? 'ok' : 'FAIL'}`).join('; '))
  const plain = brain('acme-plain', { 'rules/notes/note.md': '# A note with no loads_on\n' })
  const notes = (await folderFixture(plain.config, scratch)).find(x => x.folder === 'rules/notes')
  check('fixture: a folder with a plain .md and no loads_on still fails', notes !== undefined && !notes.ok, notes?.detail ?? 'folder not listed')
}

for (const [name, ok, detail] of results) console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? `: ${detail}` : ''}`)
const failed = results.filter(r => !r[1]).length
console.log(failed ? `loader: ${failed} of ${results.length} cases failed` : `loader: ${results.length} cases pass on acme`)
process.exitCode = failed ? 1 : 0
