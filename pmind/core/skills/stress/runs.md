# Stress runs

One block per run. Receipt line first, then each hole.

## Line format

`<date> | <type> | <artifact name or id> | sha256 <first 12> | <result> | <outcome>[ | checks <n>:<kept or dropped>,...]`

- sha256: of the exact text tested, the file's bytes (`sha256sum <file>`; macOS `shasum -a 256`). For a ticket-tool or slides artifact, of the text saved to a file first
- Result: `pass` when no hole is left open on this text (every reader, T and fact check passes, or the owner ruled the hole dropped; a kept hole the text still has is open); else `holes open <n>`
- Outcome: kept, fixed, dropped, owner call, with hole numbers
- Checks (optional, always last): every check number that found something this run and whether its finding was kept or dropped, comma-separated, such as `checks R3:kept,F2:dropped`. `core/scripts/scores.py` and the step 9 keep-or-drop ask read it
- Only a `pass` line is a passing run. `/tickets`, `/publish` and the provenance hook on `knowledge/product/specs/` match the artifact's sha to a `pass` line; a `holes open` line on the same sha does not count

<!-- <date> | <type> | <artifact name or id> | sha256 <first 12> | pass / holes open <n> | kept / fixed / dropped / owner call | checks <n>:<kept or dropped>,... -->
