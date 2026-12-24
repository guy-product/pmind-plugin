import type { CatchHandler, EngineInterface, HookOf } from 'claude-code'
import { homeOf, isReadTool, loadOrHint, strings, toolSuffix, toolWords, hintOnce } from '../shared/brain-config'
import { cdStays, forkPlace, movePlace, parse, PerGroup, placeAt, resolve, unwrap, type Place, type Simple } from '../shared/shell'
import { nativePath, slash } from '../brain-guard/paths'
import { bashTargets, psTargets, substitutions } from '../brain-guard/preserve'
import { checksFor, loadChecks, receiptFor, runChecks, sha256Hex, type CheckHit, type CheckRow, checksHint } from '../shared/checks'
import { config, data, owner, prototypeFolders, quoteNote, ruleNote } from '../data'
import { writes } from '../rule-locks/locks'
import { draftsRoot, isOwnersPrompt, liveText, ownerPrompts, receiptsDir } from './ticket'
import { sentLine } from './ticket-checks'
import { cleanupWarns, proseFields, ticketTextWarns } from './ticket-text'
import { gateOf, isChatSend, isDocsWrite, isListedSend, isTicketTool, prefixOf, saysPlainly, serverWord, ticketRx } from './tools'
import { isDelete, needsYes, reachText, yesFamily, yesFor } from '../yes'

// The send door: what leaves the chat. Every tool name, folder
// and receipt path comes from config; the patterns are checks.json rows (tier `send`) run by
// shared/checks.ts.
//   write-deny     a write under config writeGates.deny (the chat for this owner) is denied
//   write-yes      a write under writeGates.ask asks unless the owner's yes covers it (yes.ts: the
//                  write it was given for, or later writes to that tool, as the "One yes covers" row
//                  says); the ticket tool's ask is the ticket guard's
//                  (a docs tool page create or update under gate.docsPrefixes is a publish)
//   send-receipt   a send, ticket write, publish or clipboard copy of draft text, or naming a draft
//                  file, with no ship.py receipt for the draft's current text is denied; so is a
//                  clipboard copy of a draft that the same command writes first
//   rows           the `send` rows: block denies, ask asks, warn rides along. slack-format runs on
//                  chat sends, ticket-bullet on ticket writes, meta-scan on publishes (an Artifact
//                  publish reads its file); the rest (placeholder, em-dash, banlist) on every send.
//                  test-accounts runs in brain-guard's data hand-off check.
//   publish-anyway the owner's own prompt saying "publish anyway" (or send, post, ship, share)
//                  lets the next publish past its meta-scan blocks, once; they ride along as warns.
//                  The pass ends with that call or the owner's next prompt. Other block rows and
//                  the receipt deny still deny.
//   ticket text    ticket-text.ts warns (raw URLs, removals with no replacement, customer needs, owner labels,
//                  design tickets) and the cleanup plan warn on a draft edit

export { needsYes }
export const TAG = 'send-door'
const msg = (id: string, text: string) => `${TAG} [${id}]: ${text}`
const SHELLS = /^(?:Bash|PowerShell)$/
const RESERVED = new Set(['tool', 'tool_use_id', 'agentId', 'requestMeta', 'consent', 'transcript_path'])

type Pre = HookOf<'classic.PreToolUse'>
type Kind = 'chat' | 'ticket' | 'publish' | 'clipboard'

/** A clipboard command inside a string: after an operator or -c, with or without its folder, a tee, cp
 *  or the like onto /dev/clipboard (the clipboard as a file in Git Bash and Cygwin), or a redirect to it. Commands themselves are read by their command word (copiesToClipboard);
 *  this is for the strings and piped scripts that reading does not open. */
export const CLIP = /(?:(?:^|[|;&(`\n]|\$\(|\s-c(?:ommand)?\s+['"])\s*['"]?(?:[^\s'"|;&()]*[\\/])?(?:(?:set-clipboard|scb|clip|pbcopy|xclip|xsel|wl-copy)(?:\.exe)?(?=$|[\s;|&)`'"])|(?:tee(?:\.exe)?\s[^\n;|&<]*?|(?:cp|mv|dd|install)(?:\.exe)?\s[^\n;|&<]*?(?=\S+\s*(?:$|[\n;|&)`<]))(?:of=)?['"]?)\/dev\/clipboard\b)|>\|?\s*['"]?\/dev\/clipboard\b)/im
const CLIP_FILE = /^\/dev\/clipboard$/i
const CLIP_WORD = /^(?:set-clipboard|scb|clip|pbcopy|xclip|xsel|wl-copy)$/
const POSIX_SHELL = /^(?:ba|z|da|k|fi)?sh$/
const WIN_SHELL = /^(?:powershell|pwsh|cmd)$/

/** A command word without its folder, .exe or a brace it touches ("{Set-Clipboard"). */
const program = (w = ''): string => (w.replace(/^[({]+|[)}]+$/g, '').split(/[\\/]/).pop() ?? '').replace(/\.exe$/i, '').toLowerCase()

/** The words a command runs: keywords, wrappers and VAR=value off the front. None for `command -v x`. */
function runWords(words: string[]): string[] {
  if (words.some((w, i) => w === 'command' && /^-p?[vV]/.test(words[i + 1] ?? ''))) return []
  let w = unwrap(words)
  while (/^[A-Za-z_]\w*=/.test(w[0] ?? '')) w = unwrap(w.slice(1))
  return w
}

/** The script a nested shell is given on its command line; '' when it reads its input or a file. */
function shellScript(w: string[]): { script: string; win: boolean } | undefined {
  const name = program(w[0])
  const args = w.slice(1)
  if (name === 'eval') return { script: args.join(' '), win: false }
  if (POSIX_SHELL.test(name)) {
    const c = args.findIndex(a => /^-[a-z]*c[a-z]*$/i.test(a))
    return { script: c < 0 ? '' : args.slice(c + 1).find(a => !a.startsWith('-')) ?? '', win: false }
  }
  if (!WIN_SHELL.test(name)) return undefined
  let i = args.findIndex(a => (name === 'cmd' ? /^\/{1,2}[ck]$/i : /^[-/]c(?:o(?:m(?:m(?:a(?:nd?)?)?)?)?)?$/i).test(a)) + 1
  // With no -Command, PowerShell runs its first word that is no option and no option's value.
  if (!i && name !== 'cmd') while (/^-/.test(args[i] ?? '')) i += /^-(?:ex|ep|w|v|ps|in|o|config|settings|custom)/i.test(args[i]!) ? 2 : 1
  return { script: i || name !== 'cmd' ? args.slice(i).join(' ') : '', win: true }
}

/** A PowerShell or cmd line as parse() can read it: \ is no escape there, a backtick is one, <# #> is a comment. */
const winText = (command: string): string =>
  command.replace(/<#[\s\S]*?#>/g, ' ').replace(/\\/g, '/').replace(/`(\r?\n|.)/g, (_, c: string) => (/["'\r\n]/.test(c) ? ' ' : c))

type Run = { s: Simple; words: string[]; dir: string | null; win: boolean; nested: boolean; stdin: boolean }

/** Every command a shell line runs, in order, with the folder it runs in: nested shells and $( ) opened,
 *  cd followed. `nested`: a shell whose own script follows as more runs. `stdin`: a shell with none. */
function shellRuns(command: string, win: boolean, top: Place, home: string, depth = 0): Run[] {
  const places = new PerGroup(top, forkPlace)
  const out: Run[] = []
  for (const s of parse(win ? winText(command) : command)) {
    const at = places.of(s)
    const words = runWords(s.words)
    if (depth < 4) for (const w of [...Object.values(s.assigns), ...s.words]) for (const inner of substitutions(w)) out.push(...shellRuns(inner, win, forkPlace(at), home, depth + 1))
    const shell = shellScript(words)
    const nested = depth < 4 && !!shell?.script
    out.push({ s, words, dir: at.dir, win, nested, stdin: !!shell && !shell.script })
    if (nested) out.push(...shellRuns(shell!.script, shell!.win, forkPlace(at), home, depth + 1))
    const verb = (s.words[0] ?? '').toLowerCase()
    if (CD.test(verb) && cdStays(s)) {
      const pop = /^pop/.test(verb)
      const to = s.words.slice(1).find(a => !a.startsWith('-')) ?? '~'
      movePlace(at, pop ? 'popd' : /^push/.test(verb) ? 'pushd' : 'cd', pop ? null : resolve(to, at.dir, home))
    }
  }
  return out
}

/** xclip -o and xsel -o, --output or a flag group with o print the clipboard. */
function readsClipboard(w: string[]): boolean {
  const name = program(w[0])
  const args = w.slice(1)
  if (name === 'xclip') return args.some(a => /^-o(?:ut?)?$/.test(a)) && !args.some(a => /^-in?$/.test(a))
  return name === 'xsel' && args.some(a => /^(?:-[a-z]*o[a-z]*|--output)$/.test(a)) && !args.some(a => /^(?:-[a-z]*i[a-z]*|--input)$/.test(a))
}

/** Whether one run puts text on the clipboard. */
function runCopies(r: Run): boolean {
  if (r.s.redirects.some(p => CLIP_FILE.test(p))) return true
  if (writes(r.words[0] ?? '', r.words.slice(1))?.some(t => CLIP_FILE.test(t.p))) return true
  if (CLIP_WORD.test(program(r.words[0]))) return !readsClipboard(r.words)
  if (r.nested) return false
  // A string some other command may run (ssh, su -c), its $( ) already read as runs of their own.
  const strings = [...Object.values(r.s.assigns).map(v => `_ ${v}`), ...r.s.words.map((w, i) => (/^-c(?:ommand)?$/i.test(r.s.words[i - 1] ?? '') ? w : `_ ${w}`))]
  return strings.some(v => /\s/.test(v.trim()) && CLIP.test(substitutions(v).reduce((t, x) => t.replace(x, ''), v)))
}

/** Whether a shell command copies to the clipboard. `clip-path`, `echo clip` and `xclip -o` do not. */
export function copiesToClipboard(command: string, win: boolean): boolean {
  try {
    const runs = shellRuns(command, win, placeAt(null), '')
    return runs.some(runCopies) || (runs.some(r => r.stdin) && CLIP.test(command))
  } catch {
    // Nested too deep to read.
    return CLIP.test(command)
  }
}

// A write under a never-write connector: every tool that is not a read, but a draft (nothing leaves)
// and a delete (the lock table asks on those).
export function isSendVerb(tool: string, prefix: string): boolean {
  const words = toolWords(toolSuffix(tool, prefix))
  return !isReadTool(tool, prefix) && !words.some(w => w === 'draft' || w === 'delete' || w === 'trash')
}

export function kindOf(tool: string, call: Record<string, unknown>): Kind | undefined {
  if (isChatSend(tool)) return 'chat'
  const t = prefixOf('ticketTool')
  if (isTicketTool(tool) && !ticketRx().delete.test(tool) && !isReadTool(tool, t)) return 'ticket'
  if (tool === 'Artifact') return call.action === undefined || call.action === 'publish' ? 'publish' : undefined
  if (isListedSend(tool) || isDocsWrite(tool)) return 'publish'
  if (SHELLS.test(tool) && copiesToClipboard(String(call.command ?? ''), tool === 'PowerShell')) return 'clipboard'
  return undefined
}

// ---------------------------------------------------------------------------------------------
// Texts.

/** Every string inside a tool input, except the engine's own fields. */
export function inputTexts(input: Record<string, unknown>): string[] {
  const out: string[] = []
  const walk = (v: unknown, depth: number) => {
    if (depth > 6) return
    if (typeof v === 'string') {
      if (v.trim() !== '') out.push(v)
    } else if (Array.isArray(v)) for (const x of v) walk(x, depth + 1)
    else if (v !== null && typeof v === 'object') for (const x of Object.values(v)) walk(x, depth + 1)
  }
  for (const [k, v] of Object.entries(input)) if (!RESERVED.has(k)) walk(v, 0)
  return out
}

/** A rendered page as text: scripts, styles and tags out, runs of spaces and &nbsp; one space (as
 *  deslop.py html_text), other entities left. */
export const pageText = (html: string): string =>
  html
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .replace(/<\/(?:p|div|li|h[1-6]|tr|br|section|article|header|footer)>/gi, '\n')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&(?:nbsp|#160|#x0*a0);/gi, ' ')
    .replace(/[^\S\n]+/g, ' ')

const isAbs = (p: string) => /^(?:[A-Za-z]:)?\//.test(slash(p))

async function absPath($: Pick<EngineInterface, 'session' | 'env'>, p: string): Promise<string> {
  let s = slash(p)
  if (s === '~' || s.startsWith('~/')) {
    s = `${await homeOf($)}${s.slice(1)}`
  }
  if (isAbs(s)) return nativePath(s)
  const cwd = slash((await $.session.cwd()) ?? '')
  return cwd ? `${cwd.replace(/\/+$/, '')}/${s}` : s
}

const isPrototype = (p: string) => prototypeFolders().some(f => slash(p).toLowerCase().includes(f))

// ---------------------------------------------------------------------------------------------
// Drafts and receipts: draft text leaves only with a ship.py receipt for its current sha.

/** A line shorter than this after normalizing never ties a text to a draft. */
export const MIN_LINE = 20

export const longLines = (text: string): string[] => text.split(/\r?\n/).map(sentLine).filter(l => l.length >= MIN_LINE)

const LINK_ONLY = /^(?:<?https?:\/\/\S+?>?|\[[^\]]*\]\(\S+\)|<https?:\/\/[^|>\s]+\|[^>]*>)[.,;:!?]*$/i
export const isLinkLine = (normalized: string): boolean => LINK_ONLY.test(normalized.trim())

export type Draft = { path: string; rel: string; receipted: boolean; lines: ReadonlySet<string>; text: string }

/** The verdict on one outbound text: a reason when it carries draft lines with no receipt.
 * - its exact text has a receipt: passes
 * - fewer than 2 of its long lines are in a draft (link-only lines skipped), and under half of
 *   them: not draft text, passes
 * - else every long line must be the owner's or in a receipted draft, case included
 * A line that differs from a draft's only in case still ties the text to that draft. */
export function receiptReason(text: string, receipted: boolean, drafts: readonly Draft[], ownerText: string): string | undefined {
  if (receipted) return undefined
  const lines = longLines(text).filter(l => !isLinkLine(l) && !ownerText.includes(l))
  const folded = drafts.map(d => new Set([...d.lines].map(x => x.toLowerCase())))
  const inDraft = (l: string) => drafts.filter((_, i) => folded[i]!.has(l.toLowerCase()))
  const shared = lines.filter(l => inDraft(l).length > 0).length
  if (shared === 0 || (shared < 2 && shared * 2 < lines.length)) return undefined
  const unreceipted = new Set<string>()
  const changed: string[] = []
  for (const l of lines) {
    const ds = inDraft(l)
    if (ds.some(d => d.receipted && d.lines.has(l))) continue
    const open = ds.filter(d => !d.receipted)
    if (open.length) for (const d of open) unreceipted.add(d.rel)
    else changed.push(l)
  }
  if (!unreceipted.size && !changed.length) return undefined
  const parts: string[] = []
  if (unreceipted.size) parts.push(`${[...unreceipted].join(', ')} has no ship receipt for its current text`)
  if (changed.length) parts.push(`${changed.length} line(s) differ from every shipped draft, first: "${changed[0]!.slice(0, 80)}"`)
  return `${parts.join('; ')}. Run core/scripts/ship.py on the draft (a clean run writes the receipt), then send its exact text`
}

export const ownerBlob = (prompts: readonly string[]): string => prompts.map(p => p.split(/\r?\n/).map(sentLine).join('\n')).join('\n')

const MAX_DRAFTS = 400
const MAX_ENTRIES = 5000

async function readDrafts($: EngineInterface): Promise<Draft[]> {
  const root = draftsRoot()
  const brain = data().brainRoot
  const found: { path: string; mtimeMs: number }[] = []
  let seen = 0
  const walk = async (d: string, depth: number) => {
    if (depth > 8 || seen >= MAX_ENTRIES) return
    const entries = await $.fs.list(d).catch(() => [])
    for (const en of entries) {
      if (++seen > MAX_ENTRIES) return
      const p = `${d}/${en.name}`
      if (en.kind === 'dir') await walk(p, depth + 1)
      else if (en.kind === 'file' && /\.(?:md|txt)$/i.test(en.name)) found.push({ path: p, mtimeMs: typeof en.mtimeMs === 'number' ? en.mtimeMs : 0 })
    }
  }
  if (brain && (await $.fs.exists(root).catch(() => false))) await walk(root, 0)
  if (!found.length) return []
  found.sort((a, b) => b.mtimeMs - a.mtimeMs || (a.path < b.path ? 1 : a.path > b.path ? -1 : 0))
  const dir = await receiptsDir($)
  const out: Draft[] = []
  for (const { path } of found.slice(0, MAX_DRAFTS)) {
    try {
      const text = await $.fs.read(path)
      const rel = path.startsWith(`${brain}/`) ? path.slice(brain.length + 1) : path
      out.push({ path, rel, text, receipted: (await receiptFor($, dir, await sha256Hex(text))) !== undefined, lines: new Set(longLines(text)) })
    } catch {
      // an unreadable draft cannot be sent from either
    }
  }
  return out
}

const CD = /^(?:cd|chdir|pushd|popd|sl|set-location|push-location|pop-location)$/i
const lowPath = (p: string) => nativePath(p).toLowerCase()

/** Whether a word in a command run from `dir` is this draft's path. One whose folder cannot be known
 *  (a variable, no session folder) counts when it ends in the draft's path from the brain root. */
function isDraftWord(draft: Draft, word: string, dir: string | null, home: string): boolean {
  const w = word.replace(/^(?:-[A-Za-z]+[:=]|if=)/, '')
  const p = resolve(w, dir, home)
  return p !== null && !/\$/.test(p) ? lowPath(p) === lowPath(draft.path) : `/${slash(w).toLowerCase()}`.endsWith(`/${slash(draft.rel).toLowerCase()}`)
}

/** Whether a word of the command is this draft's path, read from the folder the command is in there
 *  (cd followed, quoted commands and $( ) opened). */
function mentions(command: string, draft: Draft, cwd: string | null, home: string): boolean {
  const walk = (cmd: string, top: Place, depth: number): boolean => {
    const places = new PerGroup(top, forkPlace)
    return parse(cmd).some(s => {
      const at = places.of(s)
      const words = [...Object.values(s.assigns), ...s.words, ...s.inputs]
      if (words.some(w => isDraftWord(draft, w, at.dir, home))) return true
      if (depth < 3 && words.some(w => [...(/\s/.test(w) ? [w] : []), ...substitutions(w)].some(inner => walk(inner, forkPlace(at), depth + 1)))) return true
      const verb = (s.words[0] ?? '').toLowerCase()
      if (CD.test(verb) && cdStays(s)) {
        const pop = /^pop/.test(verb)
        const to = s.words.slice(1).find(a => !a.startsWith('-')) ?? '~'
        movePlace(at, pop ? 'popd' : /^push/.test(verb) ? 'pushd' : 'cd', pop ? null : resolve(to, at.dir, home))
      }
      return false
    })
  }
  return walk(slash(command), placeAt(cwd), 0)
}

/** The files one run writes, by the brain-guard's own reading; `spell` gives a word's full path. */
function runTargets(r: Run, home: string, spell: (w: string) => string = slash): string[] {
  const quoted = (w: string) => `'${spell(w).replace(/'/g, ' ')}'`
  const line = [...(r.nested ? [] : r.words).map(quoted), ...r.s.redirects.map(p => `> ${quoted(p)}`)].join(' ')
  return (r.win ? psTargets : bashTargets)(line, r.dir, home).map(x => x.p)
}

/** Whether one run writes the draft: a redirect, tee, cp or mv onto it, Set-Content and the like, or an
 *  edit in place (sed -i, perl -pi, prettier --write). ship.py is none: it writes the new receipt too. */
function runWrites(r: Run, draft: Draft, home: string): boolean {
  const isDraft = (w: string) => isDraftWord(draft, w, r.dir, home)
  const words = r.nested ? [] : r.words
  const name = program(words[0])
  const args = words.slice(1)
  if (words.some(isDraft)) {
    if (args.some(a => /^--(?:write|in-place)(?:=|$)/.test(a)) || (words.includes('prettier') && args.includes('-w'))) return true
    if (/^(?:perl|ruby)$/.test(name) && args.some(a => /^-[a-z0-9]*i/.test(a))) return true
    if (/^g?awk$/.test(name) && args.some(a => /inplace/.test(a))) return true
  }
  return runTargets(r, home, w => (isDraft(w) ? draft.path : slash(w))).some(p => lowPath(p) === lowPath(draft.path))
}

/** The files a command writes in the drafts folder that are no draft yet: none is on disk to read when the
 *  hook runs. A path with a variable in it is not placed, so it is not seen. */
function newDrafts(command: string, win: boolean, drafts: readonly Draft[], cwd: string | null, home: string): Draft[] {
  const root = draftsRoot()
  if (!data().brainRoot) return []
  const known = new Set(drafts.map(d => lowPath(d.path)))
  const paths = shellRuns(command, win, placeAt(cwd), home).flatMap(r => runTargets(r, home)).map(nativePath)
  return [...new Set(paths)]
    .filter(p => /\.(?:md|txt)$/i.test(p) && lowPath(p).startsWith(`${lowPath(root)}/`) && !known.has(lowPath(p)))
    .map(path => ({ path, rel: path.slice(data().brainRoot.length + 1), text: '', receipted: false, lines: new Set<string>() }))
}

/** Whether a command writes the draft and then reads it for a copy, so the text the receipt was
 *  checked against is not the text that is copied. */
function writtenThenCopied(command: string, win: boolean, draft: Draft, cwd: string | null, home: string): boolean {
  let written = false
  let read = false
  let copied = false
  for (const r of shellRuns(command, win, placeAt(cwd), home)) {
    if (runWrites(r, draft, home)) written = true
    else if (written) {
      const words = [...Object.values(r.s.assigns), ...r.s.words, ...r.s.inputs]
      read ||= words.some(w => isDraftWord(draft, w, r.dir, home) || (!r.nested && /\s/.test(w) && mentions(w, draft, r.dir, home)))
      copied ||= runCopies(r)
    }
  }
  return read && copied
}

/** The send-receipt deny for this call, or undefined. */
export async function receiptDeny($: EngineInterface, kind: Kind, call: Record<string, unknown>, texts: string[]): Promise<string | undefined> {
  const drafts = await readDrafts($)
  if (!drafts.length && kind !== 'clipboard') return undefined
  const all = [...texts]
  if (kind === 'clipboard') {
    const cwd = slash((await $.session.cwd()) ?? '') || null
    const home = await homeOf($)
    const win = call.tool === 'PowerShell'
    const read = win ? winText(texts[0] ?? '') : texts[0] ?? ''
    for (const d of [...drafts, ...newDrafts(texts[0] ?? '', win, drafts, cwd, home)]) {
      if (!mentions(read, d, cwd, home)) continue
      if (writtenThenCopied(texts[0] ?? '', win, d, cwd, home))
        return msg('send-receipt', `this command writes ${d.rel} and copies it in one go, so no receipt covers the copied text. Run it in two steps: write the draft and run core/scripts/ship.py on it, then copy it in its own command${ruleNote('send-receipt')}.`)
      all.push(d.text)
    }
  }
  // A string that is the path of a draft: that draft goes out whole.
  for (const s of inputTexts(call)) {
    if (s.length > 400 || /\n/.test(s)) continue
    const abs = await absPath($, s.trim())
    const d = drafts.find(x => x.path.toLowerCase() === abs.toLowerCase())
    if (d && !d.receipted)
      return msg('send-receipt', `this ${kind === 'clipboard' ? 'clipboard copy' : kind === 'ticket' ? 'ticket write' : 'send'} names ${d.rel}, which has no ship receipt for its current text. Run scripts/ship.py on it, then retry${ruleNote('send-receipt')}.`)
  }
  // The owner's lines pass, and on a ticket write so do the lines of the live text read this session
  // (a full-text save keeps them; they are not new draft text).
  const live = kind === 'ticket' && typeof call.id === 'string' ? await liveText($, call.id) : undefined
  const owner = ownerBlob([...(await ownerPrompts($)), ...(live ? [live] : [])])
  const dir = await receiptsDir($)
  for (const t of all) {
    const reason = receiptReason(t, (await receiptFor($, dir, await sha256Hex(t))) !== undefined, drafts, owner)
    if (reason) return msg('send-receipt', `this ${kind === 'clipboard' ? 'clipboard copy' : kind === 'ticket' ? 'ticket write' : 'send'} is denied: ${reason}${ruleNote('send-receipt')}.`)
  }
  return undefined
}

// ---------------------------------------------------------------------------------------------
// Rows.

const ONLY: Record<string, Kind> = { 'slack-format': 'chat', 'ticket-bullet': 'ticket', 'meta-scan': 'publish' }
const ELSEWHERE = new Set(['test-accounts'])

export function rowsFor(rows: readonly CheckRow[], kind: Kind): CheckRow[] {
  return checksFor(rows, 'send').filter(r => !ELSEWHERE.has(r.id) && (ONLY[r.id] === undefined || ONLY[r.id] === kind) && (kind !== 'clipboard' || r.id === 'placeholder'))
}

/** A pipe table needs a pipe row above its rule line. */
const PIPE_ROW = /^\s*\|.*\|\s*$/
export const pipeTableRuleLines = (text: string): Set<number> => {
  const lines = text.split('\n')
  const out = new Set<number>()
  lines.forEach((l, i) => {
    if (i > 0 && PIPE_ROW.test(lines[i - 1]!)) out.add(i + 1)
  })
  return out
}

const hitText = (h: CheckHit) => msg(h.id, `${h.message}${h.line ? ` (line ${h.line})` : ''}${ruleNote(h.id) || (h.rule ? ` (rule ${h.rule})` : '')}.${quoteNote(h.id)}`)

/** The texts a call sends, for the rows: the chat message, the ticket's prose fields, a publish's
 *  file (an Artifact's page as text) and strings, a clipboard command. */
async function sendTexts($: EngineInterface, kind: Kind, tool: string, call: Record<string, unknown>): Promise<string[]> {
  if (kind === 'chat') {
    const known = [call.message, call.text].filter((v): v is string => typeof v === 'string')
    // Another chat tool may name its text `content` or `body`: every string but the bare ids.
    return known.length ? known : inputTexts(call).filter(s => s.length > 40 || /\s/.test(s))
  }
  if (kind === 'ticket') {
    const fields = proseFields(tool, call).map(([, t]) => t)
    return fields.length ? fields : inputTexts(call).filter(s => s.length > 40 || /\s/.test(s))
  }
  if (kind === 'clipboard') return [String(call.command ?? '')]
  const out: string[] = []
  const fp = typeof call.file_path === 'string' ? call.file_path : ''
  if (fp) {
    const abs = await absPath($, fp)
    if (isPrototype(abs)) return []
    // A file the engine cannot read is no file to scan.
    const raw = await $.fs.exists(abs).then(ok => (ok ? $.fs.read(abs) : undefined)).catch(() => undefined)
    if (raw !== undefined) out.push(/\.html?$/i.test(abs) ? pageText(raw) : raw)
  }
  if (tool !== 'Artifact') out.push(...inputTexts(call).filter(s => s !== fp))
  return out
}

// publish-anyway: one publish past the meta scan, on the owner's own words.
const anywayKey = { plugin: 'gate', key: 'publishAnyway' } as const
const ANYWAY_ROW = 'meta-scan'
export const ANYWAY = /\b(?:publish|send|post|ship|share)(?:\s+(?:it|this|that|the page|them))?\s+anyway\b/i
export const anywayHint = (): string =>
  msg('publish-anyway', `fix the page, or, if ${owner()} wants it out as it is, ${owner()} says "publish anyway" in their own message: that lets the next publish past these meta-scan hits, once. Never say it for them.`)

/** True, and the pass used up, when the owner's prompt this turn said publish anyway. */
async function takeAnyway($: EngineInterface): Promise<boolean> {
  if ((await $.state.get(anywayKey)).value !== true) return false
  await $.state.set(anywayKey, false)
  return true
}

// ---------------------------------------------------------------------------------------------
// Hooks.

export async function doorPreToolUse($: EngineInterface, e: Parameters<Pre>[1], next: Parameters<Pre>[2]) {
  const call = e as unknown as Record<string, unknown>
  const tool = String(call.tool)
  const warns: string[] = [...cleanupWarns(tool, call)]
  // write-deny: nothing is written under a never-write connector.
  const deny = gateOf(tool, 'deny')
  if (deny && isSendVerb(tool, deny))
    return { deny: msg('write-deny', `${tool} writes to a tool ${owner()} never lets the brain write to (config writeGates.deny); the brain drafts, ${owner()} sends${ruleNote('write-deny')}.${quoteNote('write-deny')}`) }
  const asks: string[] = []
  const kind = kindOf(tool, call)
  if (kind) {
    const texts = await sendTexts($, kind, tool, call)
    const r = await receiptDeny($, kind, call, texts)
    if (r) return { deny: r }
    const l = await loadOrHint($, 'gate')
    const all = await loadChecks($, l.config ? l : undefined)
    const off = l.config && all.length === 0 ? await checksHint($, l, 'gate') : ''
    if (off) hintOnce($, off)
    const rows = rowsFor(all, kind)
    const hits: CheckHit[] = []
    for (const t of texts) {
      const pipes = pipeTableRuleLines(t)
      for (const h of runChecks(rows, t, { place: 'send', config: config(), tools: [tool] }))
        if (!(h.id === 'slack-format' && h.group === 'pipe-table' && !pipes.has(h.line))) hits.push(h)
    }
    const blocks = hits.filter(h => h.answer === 'block')
    if (blocks.length && blocks.every(h => h.id === ANYWAY_ROW) && (await takeAnyway($))) {
      warns.push(msg('publish-anyway', `${owner()} said publish anyway, so these meta-scan hits pass this one call:`), ...blocks.map(hitText))
    } else if (blocks.length) {
      const scan = blocks.every(h => h.id === ANYWAY_ROW) ? `\n${anywayHint()}` : ''
      return { deny: blocks.map(hitText).join('\n') + scan }
    }
    asks.push(...hits.filter(h => h.answer === 'ask').map(hitText))
    warns.push(...hits.filter(h => h.answer === 'warn').map(hitText))
    if (kind === 'ticket') warns.push(...ticketTextWarns(tool, call))
  }
  const gated = needsYes(tool)
  if (gated) {
    const yes = await yesFor($, call)
    // The owner approved this exact write and it failed: they saw every ask on it.
    if (yes === 'retry') asks.length = 0
    else if (!yes) {
      const name = serverWord(gated) || gated
      const reach = isDelete(tool) ? 'A delete asks every time.' : reachText(yesFamily(tool) ?? gated, name)
      asks.unshift(msg('write-yes', `${tool} writes outside the chat, so it needs ${owner()}'s yes${ruleNote('write-yes')}. ${reach}${quoteNote('write-yes')}`))
    }
  }
  if (!asks.length && !warns.length) return next(e)
  // What lies beneath (the ticket guard, then the engine) still answers: a deny there stands, and
  // its ask joins the door's in one prompt.
  const below = await next(e)
  if (below.deny !== undefined) return below
  const context = [...(below.additionalContext ?? []), ...warns]
  if (!asks.length) return { ...below, additionalContext: context }
  return { ...below, ask: [...asks, ...(typeof below.ask === 'string' ? [below.ask] : [])].join('\n'), ...(context.length ? { additionalContext: context } : {}) }
}
export function doorPreToolUseCatch($: EngineInterface, e: Parameters<CatchHandler<Pre>>[1], next: Parameters<CatchHandler<Pre>>[2]) {
  if (next.called) return next(e)
  const call = e as unknown as Record<string, unknown>
  const kind = kindOf(String(call.tool), call)
  return kind || needsYes(String(call.tool)) ? { deny: msg('send-receipt', `the send door could not run on this call (${next.error instanceof Error ? next.error.message : JSON.stringify(next.error)}), so it is denied (fail closed).`) } : next(e)
}

// The owner's prompt: "publish anyway". A yes to a write is yes.ts yesPromptSubmit.
export async function doorPromptSubmit($: EngineInterface, e: Parameters<HookOf<'classic.UserPromptSubmit'>>[1], next: Parameters<HookOf<'classic.UserPromptSubmit'>>[2]) {
  const ev = e as unknown as { prompt?: unknown; source?: unknown; agent_id?: unknown }
  if (isOwnersPrompt(ev)) {
    const p = String(ev.prompt)
    // Each owner prompt sets or clears the publish-anyway pass: it lasts one turn at most.
    await $.state.set(anywayKey, saysPlainly(p, new RegExp(ANYWAY.source, 'gi'))).catch(() => undefined)
  }
  return next(e)
}
export function doorPromptSubmitCatch($: EngineInterface, e: Parameters<CatchHandler<HookOf<'classic.UserPromptSubmit'>>>[1], next: Parameters<CatchHandler<HookOf<'classic.UserPromptSubmit'>>>[2]) {
  return next(e)
}
