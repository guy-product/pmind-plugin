// Score the owner-correction detector (core/mods/shared/correction.ts, run live by the context mod)
// on a gold set. The default, corrections.gold.jsonl here, holds the owner's messages and does
// not ship: with no such file, pass --gold. Positive = gold label correction or rule. Every 3rd line is held out
// as test (tune on train only); prints train, test and all-line precision and recall.
//
//   node core/evals/checks/score_corrections.mjs [--detector <correction.ts>] [--gold <jsonl>] [--show train|test]
import { registerHooks } from 'node:module'
import { existsSync, readFileSync } from 'node:fs'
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
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d }
const DET = resolve(arg('--detector', join(HERE, '../../mods/shared/correction.ts')))
const GOLD = resolve(arg('--gold', join(HERE, 'corrections.gold.jsonl')))
if (!existsSync(GOLD)) { console.error(`no labeled set at ${GOLD}: pass your own with --gold <jsonl> (README.md here, the labeled sets)`); process.exit(2) }
const SHOW = arg('--show', '')
const { correctionHits } = await import(pathToFileURL(DET).href)
const sets = { train: [0, 0, 0, 0], test: [0, 0, 0, 0], all: [0, 0, 0, 0] }
readFileSync(GOLD, 'utf8').split(/\r?\n/).filter(l => l.trim()).forEach((l, i) => {
  const o = JSON.parse(l)
  const gold = o.label === 'correction' || o.label === 'rule'
  const hits = correctionHits(o.text)
  const pred = hits.length > 0
  const k = pred && gold ? 0 : pred ? 1 : gold ? 2 : 3
  const part = (i + 1) % 3 === 0 ? 'test' : 'train'
  sets[part][k]++; sets.all[k]++
  if (SHOW === part && k !== 0 && k !== 3) console.log(k === 1 ? 'FP' : 'FN', o.id, '|', o.text.replace(/\s+/g, ' ').slice(0, 140), '|', hits.join('; '))
})
const f = n => n.toFixed(3)
for (const [name, [tp, fp, fn]] of Object.entries(sets)) {
  const p = tp / (tp + fp || 1), r = tp / (tp + fn || 1)
  console.log(`${name}: P ${f(p)} R ${f(r)} F1 ${f(p + r ? (2 * p * r) / (p + r) : 0)} (TP ${tp} FP ${fp} FN ${fn})`)
}
