// A PowerShell command line, rewritten as the Bash line it amounts to, so the
// Bash locks read it with the same parser. Git, gh, aws and the rest are the
// same text in both shells; this changes what differs:
//   - backslash paths become forward slashes (Bash reads \ as an escape)
//   - $env:HOME and $env:USERPROFILE become $HOME
//   - the & and . call operators are dropped, and a program's .exe
//   - strings and here-strings become Bash strings with the same text, where only a live $( )
//     still runs; a string that starts a command is a value, so it becomes an argument of `:`
//   - comments are dropped, a backtick joins lines or keeps the next character as written
//   - an assignment in front of a command ($r = git ...) is dropped
//   - the braces of a script block stand alone, as Bash needs
//   - a ( ) given as an argument becomes $( ), so the words after it stay arguments
//   - Remove-Item / ri / del / rd / rmdir / erase become rm, -Recurse becomes -r
//   - Set-Content / Out-File / Add-Content / Tee-Object / New-Item onto a
//     file become a > or >> redirect onto it
//   - Copy-Item / Move-Item become cp / mv, named -Path / -Destination ordered
//   - Set-Location / Push-Location / Pop-Location become cd / pushd / popd
//   - [IO.File]::Write*(path, ...) becomes a redirect onto path
//   - pwsh / powershell -Command "x" becomes bash -c "x", rewritten too
// A word the rewrite cannot place stays as it was, so the Bash parser sees
// it and fails closed the way it does for Bash.

// A word as Bash text (`b`) and as its plain value (`v`), or a separator. `assigned`: it follows `$x =`.
type Tok = { b: string; v: string; sep?: boolean; assigned?: boolean }

const single = (v: string) => `'${v.replace(/'/g, `'\\''`)}'`

// The text of a double-quoted string or here-string (`here`) starting at `i`:
// the Bash text, the plain value, and the index after the closing quote.
// `skim`: only the index is wanted.
function double(s: string, i: number, here: boolean, skim: boolean): { b: string; v: string; end: number } {
  let b = ''
  let v = ''
  const lit = (ch: string) => {
    v += ch
    b += /["$`\\]/.test(ch) ? `\\${ch}` : ch
  }
  while (i < s.length) {
    const c = s[i] as string
    if (c === '"' && !here) {
      if (s[i + 1] !== '"') break
      lit(c)
      i += 2
    } else if (c === '`' && i + 1 < s.length) {
      lit(s[i + 1] as string)
      i += 2
    } else if (c === '$' && s[i + 1] === '(') {
      const j = closeParen(s, i + 2)
      if (!skim) b += `$(${toBash(s.slice(i + 2, j))})`
      v += s.slice(i, j + 1)
      i = j + 1
    } else {
      lit(c)
      i++
    }
  }
  return { b: `"${b}"`, v, end: i + 1 }
}

// The string or here-string that starts at `i`, or undefined.
function quoted(s: string, i: number, skim = false): { b: string; v: string; end: number } | undefined {
  const c = s[i]
  if (c === '@' && (s[i + 1] === "'" || s[i + 1] === '"')) {
    const head = /^[ \t]*\r?(?=\n)/.exec(s.slice(i + 2))
    if (!head) return undefined
    const from = i + 2 + head[0].length
    const close = s.indexOf(`\n${s[i + 1]}@`, from)
    if (close < 0) return undefined
    const body = s.slice(from + 1, close)
    const q = s[i + 1] === "'" ? { b: single(body), v: body } : double(body, 0, true, skim)
    return { b: q.b, v: q.v, end: close + 3 }
  }
  if (c === '"') return double(s, i + 1, false, skim)
  if (c !== "'") return undefined
  let v = ''
  let j = i + 1
  while (j < s.length && (s[j] !== "'" || s[j + 1] === "'")) {
    v += s[j]
    j += s[j] === "'" ? 2 : 1
  }
  return { b: single(v), v, end: j + 1 }
}

// The index after the comment that starts at `i`, or `i` when none does.
// `atWord`: a new word could start here.
function comment(s: string, i: number, atWord: boolean): number {
  if (!atWord && !/[(),]/.test(s[i - 1] ?? '')) return i
  if (s[i] === '<' && s[i + 1] === '#') {
    const j = s.indexOf('#>', i + 2)
    return j < 0 ? s.length : j + 2
  }
  if (s[i] !== '#') return i
  const nl = s.indexOf('\n', i)
  return nl < 0 ? s.length : nl
}

// The index of the `)` that closes a $( whose text starts at `i`.
function closeParen(s: string, i: number): number {
  let depth = 0
  let atWord = true
  while (i < s.length) {
    const c = s[i] as string
    const past = comment(s, i, atWord)
    const q = quoted(s, i, true)
    if (past > i) i = past
    else if (q) {
      i = q.end
      atWord = false
    } else if (c === ')' && depth === 0) return i
    else {
      depth += c === '(' ? 1 : c === ')' ? -1 : 0
      atWord = /[\s;|&{}]/.test(c)
      i += c === '`' ? 2 : 1
    }
  }
  return s.length
}

// `$r =`, `[string]$r +=`, `$a, $b[0] =` in front of a command.
const VAR = String.raw`\$(?:\{[^}]*\}|[\w:?]+)(?:\.\w+|\[[^\](]*\])*`
const ASSIGN = new RegExp(String.raw`(?:\[[\w.\[\], ]+\]\s*)*${VAR}(?:\s*,\s*${VAR})*\s*(?:[-+*/%]|\?\?)?=(?!=)\s*`, 'y')

// Words and separators.
function lex(line: string): Tok[] {
  const out: Tok[] = []
  let b = ''
  let v = ''
  const braces: boolean[] = [] // true: a script block; false: ${x}, @{x} or part of a word
  const parens: string[] = [] // the open ( that start a command
  let assigned = false
  const push = () => {
    if (b) {
      out.push({ b, v, ...(assigned ? { assigned } : {}) })
      assigned = false
    }
    b = v = ''
  }
  const sep = (t: string) => {
    push()
    out.push({ b: t, v: t, sep: true })
  }
  const first = () => !out.length || !!out.at(-1)?.sep
  for (let i = 0; i < line.length; i++) {
    const ch = line[i] as string
    if ((ch === '$' || ch === '[') && first() && !b) {
      ASSIGN.lastIndex = i
      const m = ASSIGN.exec(line)
      if (m) {
        i += m[0].length - 1
        assigned = true
        continue
      }
    }
    const past = comment(line, i, !b)
    if (past > i) {
      i = past - 1
      continue
    }
    const q = quoted(line, i)
    if (q) {
      b += q.b
      v += q.v
      i = q.end - 1
      continue
    }
    if (ch === '`' && i + 1 < line.length) {
      const nl = /^\r?\n/.exec(line.slice(i + 1))
      if (nl) {
        push()
        i += nl[0].length
        continue
      }
      // A stray backtick before a space, at the start or end of a word, hides no command or flag.
      if (/^[ \t](\s|$)/.test(line.slice(i + 1)) || (!b && /[ \t]/.test(line[i + 1] ?? ''))) continue
      b += `\\${line[i + 1]}`
      v += line[i + 1]
      i++
      continue
    }
    const two = line.slice(i, i + 2)
    if (two === '&&' || two === '||') {
      sep(two)
      i++
      continue
    }
    if (ch === ';' || ch === '|' || ch === '\n') {
      sep(ch === '\n' ? ';' : ch)
      continue
    }
    if (ch === '&' && line[i - 1] !== '>' && (b || !first())) {
      sep(ch) // the background operator; at the start of a command it is the call operator
      continue
    }
    if (ch === '&' && !b) {
      b = v = ch // the call operator, a word of its own
      push()
      continue
    }
    if (ch === '(') {
      if (!b && first()) {
        parens.push(ch)
        sep(ch)
        continue
      }
      const j = closeParen(line, i + 1)
      if (first() && /^param$/i.test(b)) {
        b = v = ''
        sep(';')
        i = j
        continue
      }
      b += `${b.endsWith('$') ? '' : '$'}(${toBash(line.slice(i + 1, j))})`
      v += line.slice(i, j + 1)
      i = j
      continue
    }
    if (ch === ')' && parens.pop()) {
      sep(ch)
      continue
    }
    if (line.startsWith('{}', i)) {
      b += '{}'
      v += '{}'
      i++
      continue
    }
    if (ch === '{') {
      const block = !b || line[i - 1] === ')' || (first() && !/[$@]$/.test(b))
      braces.push(block)
      if (block) {
        sep(ch)
        continue
      }
    } else if (ch === '}' && braces.pop()) {
      sep(ch)
      continue
    }
    if (ch === ' ' || ch === '\t' || ch === '\r') {
      push()
      continue
    }
    b += ch === '#' || ch === '<' ? `\\${ch}` : ch // plain text here, a comment or redirect in Bash
    v += ch
  }
  push()
  return out
}

const RM = new Set(['remove-item', 'ri', 'del', 'erase', 'rd', 'rmdir', 'rm'])
const WRITE = new Map([
  ['set-content', '>'], ['sc', '>'], ['out-file', '>'], ['add-content', '>>'], ['ac', '>>'],
  ['tee-object', '>'], ['tee', '>'], ['new-item', '>'], ['ni', '>'],
])
const COPY = new Map([
  ['copy-item', 'cp'], ['cpi', 'cp'], ['copy', 'cp'], ['cp', 'cp'],
  ['move-item', 'mv'], ['mi', 'mv'], ['move', 'mv'], ['mv', 'mv'],
  ['rename-item', 'mv'], ['rni', 'mv'], ['ren', 'mv'],
])
const CD = new Map([
  ['set-location', 'cd'], ['sl', 'cd'], ['chdir', 'cd'], ['cd', 'cd'],
  ['push-location', 'pushd'], ['pushd', 'pushd'], ['pop-location', 'popd'], ['popd', 'popd'],
])
const PATH_FLAG = /^-(path|literalpath|lp|pspath|filepath|fp)$/i
const DEST_FLAG = /^-(destination|dest|newname)$/i
// Switches with no value, dropped from cmdlet words.
const SWITCH = /^-(force|confirm(:\S*)?|whatif|passthru|nonewline|append|noclobber|container|verbose|erroraction|ea)$/i
const VALUED = /^-(value|encoding|itemtype|type|filter|include|exclude|inputobject|erroraction|ea|stream|width)$/i

// `a,b` as its parts; a word with a $( ) in it stays whole.
const list = (w: string): string[] => (w.includes('$(') ? [w] : w.split(',').filter(Boolean))

// Positional operands of a cmdlet: named path / destination first, then the
// rest in order; switches and their values dropped.
function cmdletArgs(ws: string[]): { paths: string[]; dest?: string; rest: string[]; recurse: boolean } {
  const paths: string[] = []
  const rest: string[] = []
  let dest: string | undefined
  let recurse = false
  for (let i = 0; i < ws.length; i++) {
    const w = ws[i] as string
    if (PATH_FLAG.test(w)) {
      paths.push(...list(ws[i + 1] ?? ''))
      i++
    } else if (DEST_FLAG.test(w)) {
      dest = ws[i + 1]
      i++
    } else if (/^-r(e(c(u(r(s(e)?)?)?)?)?)?$/i.test(w)) recurse = true
    else if (VALUED.test(w)) i++
    else if (SWITCH.test(w) || /^-\w+:/.test(w)) continue
    else if (/^-/.test(w)) rest.push(w)
    else rest.push(...list(w))
  }
  return { paths, dest, rest, recurse }
}

function segment(toks: Tok[], piped: boolean, plain: boolean): string[] {
  const called = toks[0]?.b === '&' || toks[0]?.b === '.'
  if (called) toks = toks.slice(1)
  const first = toks[0] ?? { b: '', v: '' }
  // A string, or one bare word after `$x =`, is a value and runs nothing.
  if (!called && (/^['"]/.test(first.b) || (first.assigned && toks.length === 1 && (plain || /^[\w-]+$/.test(first.v))))) return [':', ...toks.map(t => t.b)]
  if (plain) return toks.map(t => t.b)
  const exe = first.v.replace(/\.exe$/i, '')
  const head = exe === first.v ? first.b : /^[\w./:~$-]+$/.test(exe) ? exe : single(exe)
  // A cmdlet by its module (Microsoft.PowerShell.Management/Remove-Item) or a program by its path goes by its own name.
  const name = exe.toLowerCase().replace(/^.*\//, '')
  const ws = toks.map(t => t.b)
  const args = ws.slice(1)
  if (name === 'pwsh' || name === 'powershell') {
    const ci = args.findIndex(a => /^-(c|command|co|com|comm|comma|comman)$/i.test(a))
    if (ci >= 0) {
      return ['bash', '-c', single(toBash(toks.slice(ci + 2).map(t => t.v).join(' ')))]
    }
    return ws
  }
  if (RM.has(name)) {
    const a = cmdletArgs(args)
    const ops = [...a.paths, ...a.rest.filter(r => !r.startsWith('-'))]
    const flags = a.rest.filter(r => r.startsWith('-') && !/^-r$/i.test(r))
    // Fed by a pipe with no path of its own, it deletes files it does not name.
    return [...(piped && !ops.length ? ['xargs'] : []), 'rm', ...(a.recurse || args.some(r => /^-rf?$|^-fr$/i.test(r)) ? ['-r'] : []), ...flags.filter(f => !/^-f$/i.test(f)), ...ops]
  }
  const op = WRITE.get(name)
  if (op) {
    const a = cmdletArgs(args)
    const target = a.paths[0] ?? a.rest.find(r => !r.startsWith('-'))
    if (name === 'new-item' || name === 'ni') {
      const t = args.findIndex(r => /^-(itemtype|type)$/i.test(r))
      if (t >= 0 && /directory/i.test(args[t + 1] ?? '')) return ['mkdir', '-p', ...(target ? [target] : [])]
    }
    const append = op === '>>' || args.some(r => /^-append$/i.test(r))
    return target ? ['true', append ? '>>' : '>', target] : ws
  }
  const cp = COPY.get(name)
  if (cp) {
    const a = cmdletArgs(args)
    const ops = [...a.paths, ...a.rest.filter(r => !r.startsWith('-'))]
    if (a.dest) ops.push(a.dest)
    return [cp, ...(a.recurse ? ['-r'] : []), ...ops]
  }
  const cd = CD.get(name)
  if (cd) {
    const a = cmdletArgs(args)
    return [cd, ...[...a.paths, ...a.rest.filter(r => !r.startsWith('-'))].slice(0, 1)]
  }
  return [head, ...args]
}

/** `plain`: only the shell syntax is rewritten, so every program and cmdlet keeps its own name. */
export function toBash(command: string, plain = false): string {
  let t = plain ? command.replace(/\\/g, '/') : command
    .replace(/\$env:(HOME|USERPROFILE)\b/gi, '$HOME')
    .replace(/\$null\b(?!\s*=)/gi, '/dev/null')
    .replace(/\\/g, '/')
  // [IO.File]::WriteAllText('p', ...) and friends write p.
  if (!plain) t = t.replace(/\[(?:System\.)?IO\.File\]::(Write|Append)\w*\(\s*(['"])([^'"]+)\2[^)]*\)/gi, (_m, verb: string, _q: string, p: string) =>
    `true ${/append/i.test(verb) ? '>>' : '>'} '${p}'`)
  const out: string[] = []
  let seg: Tok[] = []
  const flush = () => {
    if (seg.length) out.push(segment(seg, out.at(-1) === '|', plain).join(' '))
    seg = []
  }
  for (const w of lex(t)) {
    if (w.sep) {
      flush()
      out.push(w.b)
    } else seg.push(w)
  }
  flush()
  return out.join(' ')
}
