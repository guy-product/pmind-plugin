// The correction detector's hits for each JSON line {"text": ...} on stdin, one {"hits": [...]} line out.
// Used by correction_judge.py (the rules stage before the model judge).
//   node core/scripts/correction_hits.mjs [<correction.ts>] < lines.jsonl
import { registerHooks } from 'node:module'
import { readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

// The mod's .ts files import './prompt' with no extension; Node needs the .ts added.
registerHooks({
  resolve(spec, ctx, next) {
    if (/^\.\.?\//.test(spec) && !/\.[cm]?[jt]s$/.test(spec) && ctx.parentURL?.endsWith('.ts')) return next(`${spec}.ts`, ctx)
    return next(spec, ctx)
  },
})
const HERE = dirname(fileURLToPath(import.meta.url))
const DET = resolve(process.argv[2] ?? join(HERE, '../mods/shared/correction.ts'))
const { correctionHits } = await import(pathToFileURL(DET).href)
const out = readFileSync(0, 'utf8').split(/\r?\n/).filter(l => l.trim())
  .map(l => JSON.stringify({ hits: correctionHits(JSON.parse(l).text) }))
process.stdout.write(out.join('\n') + (out.length ? '\n' : ''))
