# Stress test: PRD, Offline edit conflicts, 2026-11-09

<!-- Example report from the stress skill, type prd, on the first draft of drafts/2026-11-07-prd-offline-edits.md. Reader: Brannick, engineering lead, Sync team. -->

## Gaps, worst first

1. HOW leaves the pick open: "store the copy as a new note or as a hidden revision, TBD"; the team cannot start
2. Success criterion "conflicts feel less scary" cannot be marked pass or fail
3. DESIRED OUTCOME names one customer ("so Fernhill stops losing work"); the case belongs in USER STORY
4. WHAT says "do not merge automatically"; WHAT lines say what to do, not what not to do
5. Phone scope is not stated; the reader cannot tell if phone is in this project

## Checks

| Check | Result | Quote |
| --- | --- | --- |
| 1 Product first | pass | DESIRED OUTCOME and SUCCESS CRITERIA present |
| 2 Decisions written | fail | "as a new note or as a hidden revision, TBD" |
| 4 Scope fenced | partial | missing: phone |
| 7 Done-lines | fail | "conflicts feel less scary" |
| T2 One general outcome | fail | "so Fernhill stops losing work" |
| T15 WHAT as actions | fail | "do not merge automatically" |
| T17 No unknowns in HOW | fail | "TBD" |
| Other reader and T checks | pass | |

Dropped: 1 hole on how Sync stores the copy (the team's call, step 5).

## Fixes

| Hole | BEFORE | AFTER | Source |
| --- | --- | --- | --- |
| 1 | store the copy as a new note or as a hidden revision, TBD | write it as a new note in the same space | Kestrin picked A, 2026-11-09 |
| 2 | conflicts feel less scary | A conflict copy sits in the same space as its note, named after the person who made it | the WHAT naming line, Kestrin's word 2026-11-09 |
| 3 | so Fernhill stops losing work | No one loses work they did offline, even when someone else changed the same note | T2 |
| 4 | do not merge automatically | cut; already in the decision under Out of scope | [decision](../decisions/2026-11-06-offline-edits-keep-both.md) |
| 5 | missing | Web and desktop first; phone in the next cycle | [decision](../decisions/2026-11-06-offline-edits-keep-both.md) |

Asked together at the end: hole 1 as A (new note, Kestrin's pick) or B (hidden revision). Kestrin: "A".

## Run log line

Appended to `core/skills/stress/runs.md` (this brain's run log; format in its § Line format), after the re-run:

```text
2026-11-09 | prd | ACME-P-31 | sha256 669892066e65 | pass | fixed 1-5, dropped 1 (how the team builds)
```

Re-run on the fixed text, 2026-11-09: every reader and T check passes, so the result is `pass`. The sha is `sha256sum drafts/2026-11-07-prd-offline-edits.md` on that text; `core/scripts/ship.py --kind page` exits 0 on the same bytes.
