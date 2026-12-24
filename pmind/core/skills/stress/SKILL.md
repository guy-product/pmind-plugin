---
name: stress
description: >-
  Stress-test and adversarially review an artifact before it goes out, then fix what it finds. One loop for every artifact type, one checks file per type (prd, deck, changelog, analysis; add more), and the checks learn from every run and every owner correction. Use for "stress test", "adversarial" (any spelling), "devil's advocate", "check this PRD", "check the deck", "check the changelog", "check this analysis", "check the readout before I share it", "fix the holes", "work through the holes", and before any ticket-tool create or push of project text. Not for: auditing the whole brain (use brain-audit); checking decisions against the strategy (use strategy-check); checking that a KPI measures the right thing (use metrics).
---

# Stress test

Checks one thing: can the reader of this artifact act on it without coming back to the owner, and is every line true? Never whether the work is worth building or customers want it.

Worked example: [`examples.md`](./examples.md).

| Type | Reader |
| --- | --- |
| prd | the team lead who gets it, with nobody to ask |
| deck | the person it is presented to, reading at a glance |
| changelog | customer-facing teams first, then customers |
| analysis | the person deciding on the number |

Each type has its checks in `checks/<type>.md` and its notes in `types/<type>.md`. A new type is a new checks file, or a Skill rules row for this skill whose Kind names the type and whose Checks file cell gives its file: the same sections (Reader checks, Fact checks, Owner's rulings, Proposed, Not checks), its reader named at the top, no edit here (`checks/` is the owner's, this file the engine's). Run log for every type: the one in its Skill rules row, else [`runs.md`](./runs.md).

## Steps

1. **Load.** The Skill rules row for the type ([`../_learn.md`](../_learn.md) § Where a skill's files live): its rules folder, its lessons file, its checks file in full; no row: `lessons.md` here and `checks/<type>.md`. Then `types/<type>.md`, when there is one. Readers come from COMPANY.md § People and roles ("Reader of"). A rules-folder line that refines a step applies on top of it; one that contradicts a step is an owner call.
   - Owner call, here and below: in the form and timing PERSONAL.md § Replies sets (default all together at the end; core/rules/writing.md § Output style)
   - `py -3` is `python3` on Mac and Linux. Scripts read files: save live text to a scratch file first
2. **New sources first.** If the checks file names a source of checks (retros, past corrections), fold anything newer than its "Last read" date in under `## Proposed` (step 9).
3. **Get the artifact live.** Ticket tool: the project or epic, its documents, milestones, issues or stories. Slides: the text of every slide. File: read it. The live text beats any brain draft.
4. **Two agents, one message, both background**, briefs in [`briefs.md`](./briefs.md) with the checks pasted in, plus the lines on this type's text from the rules folder (step 1).
   - Reader agent (`audit`): the artifact text only
   - Fact agent (`research`): the artifact plus every source it cites
   - The artifact quotes a customer or participant: run `py -3 core/scripts/quote_check.py <artifact file> [--source <transcript>]` and give the fact agent its table. Every NOT FOUND, and every PARAPHRASE not marked "paraphrase" on its line, is a fact hole
5. **Filter.** Drop a hole when (the report's dropped list always names those marked "listed"):
   - Its quote does not match the live text
   - (listed) It says a line is open or undecided, and the line sits under an Open questions heading (any case). A check on that section itself (prd T20) stays
   - (listed) It only wants more detail on a line that matches a source line word for word (case and punctuation aside), cited or given to the run. Shown false by another source (code, a newer decision, the ticket tool): it stays. Get the lines for this row and the one above with `py -3 core/scripts/stress_exempt.py <artifact file> <each source file>`
   - It breaks a ruling or falls under Not checks in the checks file. A number, quote or named customer with no source is a fact hole whatever Not checks says
   - The owner ruled it dropped for this artifact: `grep -n "<artifact id>" <run log>`. Logged there as kept and still in the text: it stays and counts as open, even when neither agent raised it
   - (listed) A later round, a new hole on a line unchanged since the last, unless a source shows the line false or the reader cannot act without the answer; these share one dropped line
   - The type's notes (`types/<type>.md`) drop it
6. **Report the gaps first**, one line each in plain words (PERSONAL.md § Writing taste, Bare lines), ranked by how long each would block the reader. Each quotes the text, says what is wrong with its proof (the source's words or the arithmetic) and ends with the fix: the corrected line, a cut, or the one decision the owner has to make with your pick. The agents return a fix per hole; never drop it. Check numbers and the dropped list come after, short. Two artifacts in one run: report and ask each on its own, neither waits for the other.
7. **Fix**, once the owner says fix, or at once for the brain's own lines when PERSONAL.md § Autonomy setting is act and tell; the reply then names that row and its value.
   - Sort every hole: the owner's to decide, or fixable from a source. First all work that needs no answer; then the owner calls, each option shown as the exact line it puts in the artifact
   - Every fix answers a hole by its check number or id; a new format is not a fix. A problem seen while fixing is a new hole in the report, not an edit, under act and tell too
   - Rate each change: clearer for the reader, and why? Drop the no's before asking or applying
   - The brain's lines: fix from a source; when nobody has the fact, cut, never guess
   - Lines the owner or a teammate wrote: never edit; an owner call
   - A hole that conflicts with a done ticket: "match what is built" is an option, marked as needing no code change
   - A fix never makes an item longer, unless the reader cannot act without the added words
   - A too-wide claim is narrowed to the scope its source holds ("two-way sync with Google Calendar; Outlook sync is one-way"), never fixed by cutting the item that makes it untrue. A fix never removes a true fact to make a line pass
   - Read the lines around a new line, so two sentences in a row do not open the same way
   - Compare fixed and live text line by line; put back any fact, reason or example lost
   - Claims check: a fresh `audit` agent that did not write the text traces every kept claim, carried or new, to a source. Unbacked lines go to a "cut, confirm?" list; the owner's own are flagged, never cut
   - Run `/deslop` on the fixed text (AGENTS.md § De-slop). It never undoes a fix made for the reader (a restated line, an added setup step): the reader wins
   - More than 3 lines changed: re-run the fact agent, then the reader agent, on the changed lines. Stop after 3 rounds; list what is left
8. **Receipt and push.** Every run logs one receipt line in the run log ([`runs.md`](./runs.md) § Line format), with every check that found something and whether it was kept or dropped (step 9 reads it); hash with `sha256sum` (macOS `shasum -a 256`). `pass` only when no hole is open on that text. A write to a gated system (COMPANY.md § Write gates) waits for a `pass` on the exact final text.
   - Issue text cut from a PRD that passed (`/tickets`) carries the PRD's pass: only `/deslop` and `core/scripts/ship.py --kind ticket`. An issue that adds a line the PRD does not hold comes back here first
   - A `prd` `pass` on a `drafts/` file moves it to `knowledge/product/specs/`: steps in `types/prd.md`
   - Show the full final text, changed lines marked; write only on the owner's yes, then re-read the live artifact: only that counts as proof. After 2 failed saves, stop and tell the owner
   - Ticket fields (bullet marker, priority, team, labels): COMPANY.md § Ticket defaults, the bullet marker falling back to PERSONAL.md § Writing taste. A field set nowhere stays unset, never the tool's default or a guess
9. **Learn, same turn.**
   - The owner accepts a hole: log it kept. Rejects it: log it dropped with their words. Rejects the check itself: move it to `## Not checks` with their words and date
   - A check the owner names, or a miss they caught: add it under `## Reader checks` or `## Fact checks` (prd template rule: `## Template checks (T)`), their words and date as its source
   - A ruling the owner states about this kind of artifact: add it to `## Owner's rulings`
   - Checks from a retro or other new source wait under `## Proposed` until the owner keeps them
   - A check dropped in 3 runs in a row, or that found nothing in 5 (the run log's `checks` fields, or `knowledge/org/scores.md` as it stands; never rerun `core/scripts/scores.py` for it): ask the owner once whether to keep it
   - How-the-skill-runs lessons go to the lessons file, per [`../_learn.md`](../_learn.md)
10. **Commit the brain.**

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Every hole listed, then "which first"; asks about fixes not needed | Step 7: work first, rate each change |
| Retro checks went straight in; the owner dropped a third | Step 9: Proposed |
| A push went out on a run of an older draft, or with no result | Step 8: `pass` on the exact text |
| Reruns listed ruled holes, or small new points on passed lines | Step 5 |
| Holes listed with no way to close them | Step 6: the fix |
| Hard cuts made lines false; rounds kept finding nitpicks | Step 7: fact agent on changed lines, 3 rounds |
| A replace overwrote a slide the owner had just edited | deck notes: re-read first |
| Changelog fixes grew items, or cut a shipped limit | Step 7: no added words but a setup step; narrow, never drop a fact |
| `/tickets` text was only de-slopped | Step 8: it carries the PRD's pass |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). Step 9 owns what the checks say; the loop covers how the skill runs.
