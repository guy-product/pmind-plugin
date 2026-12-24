// Two checks on what the owner sees, built to start in log mode (record, show nothing):
//   open-unasked  a tool call that opens a page or file for viewing (a browser launch, `start`,
//                 Start-Process, `wmux browser` on a local page, `wmux markdown`, a browser tool
//                 navigating to a file:// or localhost URL) when the owner's latest message asks
//                 for no open, show or view; and, when config checks.open-unasked.browser names the
//                 browser pages open in, any such open in the wmux pane, by the Artifact tool or in
//                 the default viewer (no browser named). A headless browser run that renders or screenshots a page shows the
//                 owner nothing and is no open
//   reply-length  a main-thread final reply over checks.reply-length.words words
// Pure functions here; register.ts runs them and logs the fires.

/** The word cut for reply-length when config checks.reply-length.words sets none. */
export const REPLY_WORDS_DEFAULT = 170

const SHELL = /^(Bash|PowerShell)$/
// A browser tool that loads a page in a tab the owner sees.
const BROWSER_TOOL = /^mcp__.*(?:chrome-devtools__(?:navigate_page|new_page)|claude-in-chrome__(?:navigate|tabs_create_mcp|browser_batch))$/
// A page or file the owner would view: a browser, a URL, or a file of a viewable kind.
const VIEW_TARGET = /\b(?:chrome|msedge|firefox|brave)(?:\.exe)?\b|\b(?:https?|file):\/\/|[^\s"'`]+\.(?:html?|pdf|md|markdown|png|jpe?g|gif|svg|docx?|xlsx?|pptx?)\b/i
// Where a command starts: line start, after ; & | ( or a cmd /c.
const AT = String.raw`(?:^|[;&|(\n]\s*|\bcmd(?:\.exe)?\s+\/{1,2}[ck]\s+["']?)`
const OPENERS: readonly RegExp[] = [
  new RegExp(`${AT}(?:start|open|xdg-open|explorer(?:\\.exe)?|Start-Process|saps|Invoke-Item|ii)\\s+(.*)$`, 'im'),
  // A browser run by name or path: chrome, "C:/Program Files/.../chrome.exe", & "...msedge.exe".
  new RegExp(`${AT}(?:&\\s*)?["']?(?:[^"'\\n]*[\\\\/])?(?:chrome|msedge|firefox|brave)(?:\\.exe)?["']?\\s+(.*)$`, 'im'),
  /\b(?:python3?|py(?:\s+-3)?)\s+-m\s+webbrowser\s+(.*)$/im,
]
const WMUX = /\bwmux(?:\.exe)?["']?\s+(browser|markdown)\b(.*)$/im
const LOCAL_URL = /\bfile:\/\/|\b(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?::\d+)?\b|(?:^|[\s"'])(?:[A-Za-z]:)?[\\/][^\s"']+\.(?:html?|pdf|md|markdown|png|jpe?g|svg)\b/i

// Text a command carries but does not run: here-doc bodies go, and in a quoted string the characters
// that would start a command go too, so a message line "Open docs/plan.md" is no open. The string
// after -c or -Command is run, so it stays.
const HEREDOC = /(?<!<)<<-?[ \t]*(['"]?)([A-Za-z_]\w*)\1([^\n]*)\n(?:[\s\S]*?\n)??[ \t]*\2[ \t]*(?=\n|\)|$)/g
const QUOTED = /(-c\s+|-Command\s+)?("(?:[^"\\]|\\[\s\S])*"|'[^']*')/gi
const runnable = (cmd: string): string =>
  cmd.replace(HEREDOC, ' $3').replace(QUOTED, (all, runs: string | undefined, q: string) => (runs ? all : q.replace(/[;&|(\n]/g, ' ')))

export type Open = { what: string; wmux: boolean; viewer?: boolean; artifact?: boolean }

// A browser run that shows nothing: a render, a screenshot, a print to PDF.
const HEADLESS = /--headless\b|--screenshot\b|--print-to-pdf\b|--dump-dom\b/i
// An opener that names a browser; any other opener hands the file to the default viewer.
const NAMES_BROWSER = /\b(?:chrome|msedge|firefox|brave)(?:\.exe)?\b/i

const cut = (s: string, n = 100): string => {
  const t = s.replace(/\s+/g, ' ').trim()
  return t.length <= n ? t : `${t.slice(0, n - 1)}\u2026`
}

/** The URLs a browser tool call loads. */
function browserUrls(call: Record<string, unknown>): string[] {
  const name = String(call.tool).replace(/^.*__/, '')
  const urls: unknown[] =
    name === 'browser_batch'
      ? (Array.isArray(call.actions) ? call.actions : []).flatMap(a => {
          if (!a || typeof a !== 'object') return []
          const { name: n, input } = a as { name?: unknown; input?: unknown }
          return n === 'navigate' || n === 'tabs_create_mcp' ? [input && typeof input === 'object' ? (input as { url?: unknown }).url : undefined] : []
        })
      : [call.url]
  return urls.filter((u): u is string => typeof u === 'string')
}

/** What a tool call opens for the owner to view, or undefined. A browser tool counts only on a
 *  local page (file://, localhost); `wmux browser` likewise, since my own web reads are fine there. */
export function pageOpen(call: Record<string, unknown>): Open | undefined {
  const tool = String(call.tool)
  if (BROWSER_TOOL.test(tool)) {
    const u = browserUrls(call).find(x => LOCAL_URL.test(x))
    return u === undefined ? undefined : { what: cut(`${tool.replace(/^mcp__/, '')} ${u}`), wmux: false }
  }
  if (tool === 'Artifact' && call.action === 'open') return { what: cut(`Artifact open ${String(call.url ?? '')}`), wmux: false, artifact: true }
  if (!SHELL.test(tool) || typeof call.command !== 'string') return undefined
  const cmd = runnable(call.command)
  const w = WMUX.exec(cmd)
  if (w && (w[1]!.toLowerCase() === 'markdown' || LOCAL_URL.test(w[2] ?? ''))) return { what: cut(w[0]), wmux: true }
  for (const rx of OPENERS) {
    const m = rx.exec(cmd)
    if (m && VIEW_TARGET.test(m[1] ?? '') && !HEADLESS.test(m[0])) return { what: cut(m[0]), wmux: false, viewer: !NAMES_BROWSER.test(m[0]) }
  }
  return undefined
}

// "What's open", "open items" and the like ask for a list, not a page.
const NOT_AN_OPEN = /\b(?:what'?s|whats|still|left|is|are|stay|stays|keep)\s+open\b|\bopen[- ](?:items?|asks?|questions?|calls?|points?|work|source|lists?|threads?|loops?|tickets?|prs?)\b/gi
const OPEN_WORD = /\b(?:re)?op(?:en|ne)\w*|\bshow\w*|\bview\w*|\blook\w*|\bsee (?:it|them|the)\b|\bchrome\b|\bdisplay\w*|\bpull (?:it |that |them )?up\b|\blaunch\w*|\bbrowser\b|\bin a tab\b/i

/** True when the owner's message asks to open, show or view something. */
export function asksOpen(words: string | undefined): boolean {
  return typeof words === 'string' && OPEN_WORD.test(words.replace(NOT_AN_OPEN, ' '))
}

/** config checks.open-unasked.browser (a § Check settings list, or a string): the browser the owner
 *  wants pages opened in, e.g. Chrome. None set: where an asked open lands is not checked. */
export function openBrowser(config: Record<string, unknown>): string | undefined {
  const checks = config.checks
  const row = checks && typeof checks === 'object' ? (checks as Record<string, unknown>)['open-unasked'] : undefined
  const raw = row && typeof row === 'object' ? (row as Record<string, unknown>).browser : undefined
  const v = Array.isArray(raw) ? raw[0] : raw
  return typeof v === 'string' && v.trim() ? v.trim() : undefined
}

/** Why an open breaks the rule, or undefined when it does not. With a browser set, an asked open in
 *  the wmux pane, by the Artifact tool or in the default viewer is a fault too. */
export function openFault(o: Open, ownerWords: string | undefined, browser?: string): 'unasked' | 'wmux pane' | 'Artifact open' | 'default viewer' | undefined {
  if (!asksOpen(ownerWords)) return 'unasked'
  if (browser === undefined) return undefined
  return o.wmux ? 'wmux pane' : o.artifact ? 'Artifact open' : o.viewer ? 'default viewer' : undefined
}

/** Whitespace words in a reply, code blocks included: a long draft in a code block is still a long reply. */
export const replyWords = (text: string): number => (text.match(/\S+/g) ?? []).length

/** config checks.reply-length.words (a § Check settings list, or a number), else the default. */
export function wordCut(config: Record<string, unknown>): number {
  const checks = config.checks
  const row = checks && typeof checks === 'object' ? (checks as Record<string, unknown>)['reply-length'] : undefined
  const raw = row && typeof row === 'object' ? (row as Record<string, unknown>).words : undefined
  const v = Array.isArray(raw) ? raw[0] : raw
  const n = typeof v === 'number' ? v : typeof v === 'string' ? Number.parseInt(v, 10) : NaN
  return Number.isFinite(n) && n > 0 ? n : REPLY_WORDS_DEFAULT
}

export { cut as excerpt }
