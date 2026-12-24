import { citeRel } from './paths'
export { citeRel } from './paths'
// Cite by section, never by line number (this hook enforces the rule).
// On a Write, Edit or MultiEdit of a .md under the brain's knowledge/ or
// decisions/, warns on added text that cites a brain markdown file by line
// (hard blocks only for sends, writes and private files):
// `file.md:58`, `file.md#L58`, `file.md line 58`, `file.md (line 58)`,
// `line 58 of file.md`. Code citations (`path.py:58` and any other non-.md
// file) stay allowed; the rule pins them to a commit. URLs are skipped, since
// they are not brain files.
// Only added lines are read: for an Edit, the lines of new_string not in its
// old_string; for a Write, the lines of the new file not in the old one.

// A markdown path: a run of path characters ending in .md (not .mdx).
const MD = String.raw`[\w./~@%+-]*\.md(?![\w-])`
// What may sit between the path and the line words: a closing backtick,
// bracket or link target, then a comma, colon or spaces.
const GAP = String.raw`(?:\]?\([^()\s]*\))?[\`\])]*[ \t]*[,:]?[ \t]*`
const NUM = String.raw`L?\d+(?:\s*[-–]\s*L?\d+)?`

const PATTERNS: RegExp[] = [
  // file.md:58, file.md:L58, file.md:58-60
  new RegExp(String.raw`(${MD}):${NUM}\b`, 'gi'),
  // file.md#L58, file.md#L58-L60
  new RegExp(String.raw`(${MD})#L\d+`, 'gi'),
  // file.md line 58, `file.md` lines 58-60, file.md, line 58, file.md L58
  new RegExp(String.raw`(${MD})${GAP}(?:lines?\s+${NUM}|L\d+)\b`, 'gi'),
  // file.md (line 58), file.md (lines 58-60), file.md (L58)
  new RegExp(String.raw`(${MD})${GAP}\((?:lines?\s+)?${NUM}\)`, 'gi'),
  // line 58 of file.md, lines 58-60 in `file.md`
  new RegExp(String.raw`\blines?\s+${NUM}\s+(?:of|in)\s+[\`\[]?(${MD})`, 'gi'),
]

const URL = /\b(?:https?|ftp):\/\/\S+/gi

// Every line citation of a markdown file in the text, as written.
export function lineCites(text: string): string[] {
  const body = text.replace(URL, m => ' '.repeat(m.length))
  const out: string[] = []
  for (const re of PATTERNS) for (const m of body.matchAll(re)) out.push(m[0].trim())
  return out
}

// Lines of `after` beyond their count in `before`.
export function addedLines(before: string, after: string): string[] {
  const seen = new Map<string, number>()
  for (const l of before.split('\n')) seen.set(l, (seen.get(l) ?? 0) + 1)
  const out: string[] = []
  for (const l of after.split('\n')) {
    const n = seen.get(l) ?? 0
    if (n > 0) seen.set(l, n - 1)
    else out.push(l)
  }
  return out
}

// The brain-relative path of a .md under knowledge/ or decisions/, or undefined.

function str(v: unknown, name: string): string {
  if (typeof v !== 'string') throw new Error(`${name} is not a string`)
  return v
}

// The line citations a call adds. `current` is read only for a Write.
export function newCites(call: Record<string, unknown>, current: () => Promise<string>): Promise<string[]> | string[] {
  const pairs: [string, string][] = []
  if (call.tool === 'Edit') pairs.push([str(call.old_string, 'old_string'), str(call.new_string, 'new_string')])
  else if (call.tool === 'MultiEdit') {
    if (!Array.isArray(call.edits)) throw new Error('edits is not an array')
    call.edits.forEach((x, i) => {
      if (!x || typeof x !== 'object') throw new Error(`edits[${i}] is not an object`)
      const o = x as Record<string, unknown>
      pairs.push([str(o.old_string, `edits[${i}].old_string`), str(o.new_string, `edits[${i}].new_string`)])
    })
  } else {
    const content = str(call.content, 'content')
    return current().then(old => addedLines(old, content).flatMap(lineCites))
  }
  return pairs.flatMap(([o, n]) => addedLines(o, n).flatMap(lineCites))
}

export function citeDenial(rel: string, cites: string[]): string {
  const list = [...new Set(cites)].map(t => `  - ${t}`).join('\n')
  return (
    `source-links: cite a brain markdown file by section, never by line number. This change to ${rel} adds:\n${list}\n` +
    'Cite it as "file § Section" instead, for example "strategy § Open tensions". ' +
    'Code files (.py, .ts, .sql and the like) keep path:line, pinned to a commit. Line numbers move on every edit; a section name stays true.'
  )
}
