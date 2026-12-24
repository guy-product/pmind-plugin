# Stress runs

One block per run. Receipt line first, then each hole.

## Line format

`<date> | <type> | <artifact name or id> | sha256 <first 12> | <result> | <outcome>`

- sha256: of the exact text tested, the file's bytes (`sha256sum <file>`; macOS `shasum -a 256`). For a ticket-tool or slides artifact, of the text saved to a file first
- Result: `pass` when no hole is left open on this text (every reader, T and fact check passes, or the owner ruled the hole dropped); else `holes open <n>`
- Outcome: kept, fixed, dropped, owner call, with hole numbers
- Only a `pass` line is a passing run. `/tickets`, `/publish` and the provenance hook on `knowledge/product/specs/` match the artifact's sha to a `pass` line; a `holes open` line on the same sha does not count

<!-- <date> | <type> | <artifact name or id> | sha256 <first 12> | pass / holes open <n> | kept / fixed / dropped / owner call -->

## 2026-11-09, prd, ACME-P-31

2026-11-09 | prd | ACME-P-31 | sha256 669892066e65 | pass | fixed 1-5, dropped 1 (how the team builds)

Tested text: `drafts/2026-11-07-prd-offline-edits.md`. Report: `drafts/2026-11-09-stress-prd-offline-edits.md`. The first round, on the first draft, left holes 1 to 5 open; this line is the re-run on the fixed text.

- 1 kept, fixed: HOW left the pick open ("TBD"); Kestrin picked A, a new note in the same space
- 2 kept, fixed: "conflicts feel less scary" could not be marked pass or fail
- 3 kept, fixed: DESIRED OUTCOME named one customer
- 4 kept, fixed: a WHAT line said what not to do
- 5 kept, fixed: phone scope was not stated
- Dropped: 1 hole on how Sync stores the copy, the team's call
