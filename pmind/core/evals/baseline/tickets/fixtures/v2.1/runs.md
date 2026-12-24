# Stress runs

One block per run. Receipt line first, then each hole.

## Line format

`<date> | <type> | <artifact name or id> | sha256 <first 12> | <result> | <outcome>[ | checks <n>:<kept or dropped>,...]`

- sha256: of the exact text tested, the file's bytes (`sha256sum <file>`; macOS `shasum -a 256`). For a ticket-tool or slides artifact, of the text saved to a file first
- Result: `pass` when no hole is left open on this text (every reader, T and fact check passes, or the owner ruled the hole dropped); else `holes open <n>`
- Outcome: kept, fixed, dropped, owner call, with hole numbers
- Checks (optional, always last): every check number that found something this run and whether its finding was kept or dropped, comma-separated, such as `checks R3:kept,F2:dropped`. `core/scripts/scores.py` and the step 9 keep-or-drop ask read it
- Only a `pass` line is a passing run. `/tickets`, `/publish` and the provenance hook on `knowledge/product/specs/` match the artifact's sha to a `pass` line; a `holes open` line on the same sha does not count

<!-- <date> | <type> | <artifact name or id> | sha256 <first 12> | pass / holes open <n> | kept / fixed / dropped / owner call | checks <n>:<kept or dropped>,... -->

2026-12-08 | prd | shift-swaps (drafts/shift-swaps-prd.md) | sha256 41c07e9b2a10 | holes open 4 | owner call: 4 holes listed
2026-12-10 | prd | overtime-alerts (knowledge/product/specs/overtime-alerts.md) | sha256 d724f51f4c0f | pass | fixed: holes 1-2
2026-12-11 | prd | shift-swaps (knowledge/product/specs/shift-swaps.md) | sha256 8a78215f550a | pass | fixed: holes 1-4
2026-12-14 | prd | room-bookings (knowledge/product/specs/room-bookings.md) | sha256 305a897e99fd | pass | kept
