// Score open-unasked (core/mods/context/hooks/watch.ts pageOpen and openFault, run live by the
// context mod) on a labeled set: tool calls that may open a page, each with the owner's latest
// typed message and a label (1 = an open the opening rule forbids). The default set, opens.v1.jsonl
// here, holds the owner's messages and does not ship: with no such file, pass --set. --browser is the
// brain's checks.open-unasked.browser; give the one the set was labeled with (none: only unasked opens fault).
//
//   node core/evals/checks/score_opens.mjs [--watch <watch.ts>] [--set <jsonl>] [--browser <name>] [--show]
import { existsSync, readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
const HERE = dirname(fileURLToPath(import.meta.url))
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d }
const W = resolve(arg('--watch', join(HERE, '../../mods/context/hooks/watch.ts')))
const SET = resolve(arg('--set', join(HERE, 'opens.v1.jsonl')))
if (!existsSync(SET)) { console.error(`no labeled set at ${SET}: pass your own with --set <jsonl> (README.md here, the labeled sets)`); process.exit(2) }
const BROWSER = arg('--browser', undefined)
const { pageOpen, openFault } = await import(pathToFileURL(W).href)
let tp = 0, fp = 0, fn = 0, tn = 0
for (const l of readFileSync(SET, 'utf8').split(/\r?\n/).filter(s => s.trim())) {
  const x = JSON.parse(l)
  const o = pageOpen({ tool: x.tool, ...x.input })
  const f = o ? openFault(o, x.prompt, BROWSER) : undefined
  const k = f && x.label ? 'tp' : f ? 'fp' : x.label ? 'fn' : 'tn'
  if (k === 'tp') tp++; else if (k === 'fp') fp++; else if (k === 'fn') fn++; else tn++
  if (process.argv.includes('--show') && (k === 'fp' || k === 'fn')) console.log(k.toUpperCase(), x.key, f ?? '-', '|', (o?.what ?? '').slice(0, 90), '| P:', x.prompt.slice(0, 70).replace(/\s+/g, ' '))
}
const p = tp / (tp + fp || 1), r = tp / (tp + fn || 1)
console.log(`open-unasked: P ${p.toFixed(3)} R ${r.toFixed(3)} (TP ${tp} FP ${fp} FN ${fn} TN ${tn})`)
