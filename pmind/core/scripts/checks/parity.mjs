// The TS half of scripts/checks/parity.py: reads a job on stdin, prints the hits mods/shared/checks.ts gives.
// Job: {"rows": [...], "config": {...}, "cases": [{"text", "place", "prompt"?, "tools"?}]}
// Out: {"hits": [[hit, ...] per case]} or {"error": "..."}. Node 23.6 or newer (type stripping).
import { readFileSync } from 'node:fs'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { dirname, join } from 'node:path'

const here = dirname(fileURLToPath(import.meta.url))
const lib = await import(pathToFileURL(join(here, '..', '..', 'mods', 'shared', 'checks.ts')).href)
const job = JSON.parse(readFileSync(0, 'utf8'))
try {
  const rows = lib.parseRows({ checks: job.rows })
  const hits = job.cases.map(c => lib.runChecks(rows, c.text, { place: c.place, prompt: c.prompt ?? undefined, tools: c.tools ?? [], config: job.config ?? {} }))
  process.stdout.write(JSON.stringify({ hits }))
} catch (err) {
  process.stdout.write(JSON.stringify({ error: String(err && err.message || err) }))
}
