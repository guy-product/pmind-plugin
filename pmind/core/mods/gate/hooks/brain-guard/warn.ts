// brain-guard's former denies (source/, notes append-only, the done
// log by script) warn before the write. The call goes on as what lies beneath says; the warn rides
// along in what Claude reads with the result. A deny from beneath stands. PII and test-account
// hand-offs (data-handoff.ts) stay denied.

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export async function warnBefore(e: any, next: (e: any) => any, text: string): Promise<any> {
  const below = await next(e)
  if (below?.deny !== undefined) return below
  return { ...below, additionalContext: [...(below?.additionalContext ?? []), text] }
}
