// The reply and wording checks run once, at Stop, on the finished main-thread reply. On a
// block-tier hit the Stop hook blocks with the fix list, so the corrected reply goes out the same
// turn; every other hit warns: its note joins the context of the owner's next prompt
// (additionalContext only, never a block or an ask).

// Whether this turn's Stop ran the checks. Reset when any main-thread prompt starts a turn.
export const stopCheck = { ran: false }

// The block tier: 5 checks (open-ids being the what's-open twin of the bare ticket id) plus
// draft-receipt. Every other check warns: hard blocks are only for sends, writes and private files. Ids: a code hit's `check`, and for the word
// rows 'em-dash' (group reply), 'spaced-hyphen' (em-dash group spaced-hyphen) and 'banned-word'
// (never-words rows with reply: block; vocab-ruled-out is kept as an alias). tiers.test.ts holds this list and the rows to it.
export const BLOCK_TIER: ReadonlySet<string> = new Set([
  'em-dash',
  'spaced-hyphen',
  'banned-word',
  'bare ticket id',
  'open-ids',
  'deslop',
  'draft-receipt',
])
export const blocks = (id: string): boolean => BLOCK_TIER.has(id)

/** The BLOCK_TIER id of a checks.json hit (row id and group). */
export function tierIdOf(id: string, group: string): string {
  if (id === 'em-dash') return group === 'spaced-hyphen' ? 'spaced-hyphen' : 'em-dash'
  if (id === 'never-words' || id === 'vocab-ruled-out') return 'banned-word'
  if (id === 'bare-ticket-id') return 'bare ticket id'
  return id
}

const TAIL = /\s*(?:Do it right from the next reply)?[;,.]?\s*do not apologise or re-send the last reply over it\.\s*$/i

export const STOP_HEAD = 'REPLY CHECK, before the owner reads this reply: it breaks their rules, so it is not done.'
export const STOP_TAIL = 'Send the corrected reply now: the same answer with each of these fixed. No apology, no mention of this check.'

export function stopLine(note: string): string {
  const cut = note
    .replace(/^(REPLY|VOCAB)-CHECK: your last reply/, '$1-CHECK: the reply you just wrote')
    .replace(TAIL, '')
    .replace(/ from (?:now on|the next reply)/g, '')
    .trimEnd()
  return /[.!?)]$/.test(cut) ? cut : `${cut}.`
}

export const stopBlockText = (notes: readonly string[]): string => [STOP_HEAD, ...notes.map(stopLine), STOP_TAIL].join('\n')
