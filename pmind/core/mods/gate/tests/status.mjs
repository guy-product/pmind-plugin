// The gate's checks on a real config: on or off, the keys each misses, its rule home.
//
//   node core/mods/gate/tests/status.mjs <brain.config.json> [--json]
//
// Exits 1 when a check is off. Plain JavaScript, not a *.test.ts file: `claude plugin test` and
// validate never load it. Node 24 or newer loads hooks/status.ts as is (it has no runtime import).
import * as fs from 'node:fs'
import * as path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const file = process.argv[2]
if (!file) {
  console.error('usage: node core/mods/gate/tests/status.mjs <brain.config.json> [--json]')
  process.exit(2)
}
const config = JSON.parse(fs.readFileSync(file, 'utf8'))
const here = path.dirname(fileURLToPath(import.meta.url))
const { gateStatus } = await import(pathToFileURL(path.join(here, '../hooks/status.ts')).href)
const rows = gateStatus(config)
if (process.argv.includes('--json')) console.log(JSON.stringify(rows, null, 2))
else {
  for (const r of rows) console.log(`${r.on ? 'on ' : 'OFF'}  ${r.kind.padEnd(5)}  ${r.id.padEnd(26)} ${r.on ? '' : `missing ${r.missing.join(', ')}  `}${r.rule ? `rule ${r.rule}` : 'no rule home'}`)
  const off = rows.filter(r => !r.on)
  const homeless = rows.filter(r => !r.rule)
  console.log(`\n${rows.length} gate checks: ${rows.length - off.length} on, ${off.length} off; ${rows.length - homeless.length} with a rule home in config, ${homeless.length} without`)
}
process.exitCode = rows.some(r => !r.on) ? 1 : 0
