# reply-check

The Stop check on each main-thread reply, and the checks on each question dialog, built on the check library (`core/scripts/checks/SCHEMA.md`).

## What it does

- At Stop the finished reply is checked once
- A block-tier hit sends the reply back with the fix list, so the corrected reply goes out the same turn; the corrected reply is checked again but never blocked
- Every other hit warns: its note joins the context of the owner's next prompt, never a block or an ask
- A question dialog is checked before it opens; its warns ride after the answer
- A question answered with no recommendation log write that turn: a note on the next prompt
- Every hit logs one fire (`core/mods/shared/fires.ts`) with its rule from config `checks.<id>.rule`, else its row
- Subagent turns pass; no `brain.config.json`: nothing is checked and one hint is shown; acts only inside `brainRoot` unless the config sets `"scope": "global"`

## Opt-in

- A code check (colorful replies, bare lines, greetings, A or B questions and the other reply habits in `hooks/notes.ts` ROW_ID) runs only when the brain's merged checks.json holds a row with its id at that place (`register.ts` `codeOn`); a question check needs an `ask` tier
- The engine's starter rows (`company/checks.json`) turn on only the receipt, word-count and line-cite checks; an owner turns on their own habits with rows in their personal layer
- The em dash rows follow config `writing.emDashes` (`whenConfig`): zero blocks, avoid warns, allowed runs none
- A code row honours `whenConfig` and `unlessConfig` like a pattern row. The receipt row is off when `writing.deslop` is `on ask` or `on release` (PERSONAL.md § Writing taste, De-slop). PERSONAL.md § Replies sets `replies.freeTextPointer` (the `a-or-b` row takes `whenConfig {"replies.freeTextPointer": ["true"]}`) and `replies.callsPerQuestion` (the `second-ask` row takes `whenConfig {"replies.callsPerQuestion": ["all in one ask"]}`)

## Block tier

`hooks/tiers.ts` `BLOCK_TIER`, held by `tests/tiers.test.ts` and, for a brain's merged rows, `tests/tier_rows.py`:

| Check | Row id |
| --- | --- |
| em dash, when PERSONAL.md sets zero | `em-dash` (group emdash, or a brain's group reply) |
| spaced hyphen as a dash | `em-dash` (group spaced-hyphen) |
| a word ruled out with blocks | `never-words` rows (company/checks.json; `vocab-ruled-out` is an alias) with `reply: block` |
| bare ticket id, and ids on a what's-open reply | `bare-ticket-id` |
| a yes asked on outbound text with no receipt | `draft-receipt` |
| draft text shown, or text offered for a pick, with no ship.py receipt for its current sha | `draft-receipt` |

## Where the checks live

| File | Holds |
| --- | --- |
| checks.json rows | every pattern check: em dash, words ruled out, bullet ceiling and joined bullets over 150 words, the reply rules, the turn-habit pattern notes |
| `hooks/reply.ts` | the reply checks (checks 2 to 56) and the receipt lookups |
| `hooks/turn-habits.ts` | the turn habit checks (loop-in, agent-scope, pane-width, read-order and more; pane-width reads any mod's `hooks/*.tsx` pane file); their owner words come from each row's `params` |
| `hooks/vocab.ts` | the row runner, bare ticket id, memory file names, two names, vocab-unknown (runs only while its row has a reply tier) |
| `hooks/ask.ts` | the question checks |
| `hooks/notes.ts` | each note's text and its row id |
| `hooks/settings.ts` | every config value the checks read |

Receipts: ship.py's `<receiptsDir>/<sha>.json` (unset: ship.py's `~/.claude/deslop-receipts`).

## Setup

```bash
claude plugin install reply-check@pmind
```

## Config

`owner.name`, `brainRoot`, `draftsDir`, `receiptsDir`, `ticketPrefixes`, `ticketTool.connectorPrefix`, `chat.connectorPrefix`, `chat.sendTools`, `paths.recommendationLog`, `paths.productTerms`, `writing.bulletCeiling`, `writing.emDashes` and the rest of `writing` through the rows, `checks`, and the merged `checks.json` next to `brain.config.json`.

## Test

```bash
claude plugin validate --strict core/mods/reply-check
claude plugin test core/mods/reply-check
py -3 core/mods/reply-check/tests/tier_rows.py <brain>/checks.json
```
