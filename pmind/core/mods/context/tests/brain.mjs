// The fixture per rules folder on any brain's config, under plain `node`: every folder under each
// rulesRoots entry must load. The selftest `loader` row runs it with
// `--brain`; the engine's own run uses acme.mjs.
//
//   node core/mods/context/tests/brain.mjs <brain.config.json> [--scratch <dir>]
//
// Reads the brain's files on disk, never a copy, and writes nothing there. HOME and USERPROFILE
// point at a temp folder. Exit 0 when every folder loads, 1 when one never loads, 2 usage.
import * as fs from 'node:fs'
import * as os from 'node:os'
import * as path from 'node:path'
import { folderFixture } from './disk.mjs'

const args = process.argv.slice(2)
const sAt = args.indexOf('--scratch')
const scratchParent = sAt >= 0 && args[sAt + 1] ? args[sAt + 1] : os.tmpdir()
if (sAt >= 0) args.splice(sAt, 2)
const config = args[0]
if (!config || !fs.existsSync(config)) {
  console.log(`usage: brain.mjs <brain.config.json> [--scratch <dir>] (${config ?? 'no config'} not found)`)
  process.exit(2)
}
const scratch = fs.mkdtempSync(path.join(scratchParent, 'context-brain-'))
const results = await folderFixture(path.resolve(config), scratch)
for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'} ${r.folder}${r.detail ? `: ${r.detail}` : ''}`)
const bad = results.filter(r => !r.ok).length
if (!results.length) console.log('loader: no rules folders under the config rulesRoots')
else console.log(bad ? `loader: ${bad} of ${results.length} rules folders never load` : `loader: all ${results.length} rules folders load`)
process.exitCode = bad || !results.length ? 1 : 0
