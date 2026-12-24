// Line endings for the checks that replay an Edit or MultiEdit on the file's text. The Edit tool
// matches an LF old_string against a CRLF file (a Windows checkout with core.autocrlf), so a raw
// indexOf finds nothing there and the check judges the file as unchanged. The checks match in LF
// and give the result back in the file's own line ending, so sizes stay the file's.

export const toLf = (t: string): string => t.replace(/\r\n/g, '\n')
export const isCrlf = (t: string): boolean => t.includes('\r\n')

/** Runs `fn` on the text in LF, then puts CRLF back when the file had it. */
export function inLf(text: string, fn: (lf: string) => string): string {
  const out = fn(toLf(text))
  return isCrlf(text) ? toLf(out).replace(/\n/g, '\r\n') : out
}
