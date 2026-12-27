---
name: stress
description: >-
  Stress-test and adversarially review an artifact before it goes out, then fix what it finds. One loop for every artifact type, one checks file per type (prd, deck, changelog, analysis; add more), and the checks learn from every run and every owner correction. Use for "stress test", "adversarial" (any spelling), "devil's advocate", "check this PRD", "check the deck", "check the changelog", "check this analysis", "check the readout before I share it", "fix the holes", "work through the holes", and before any ticket-tool create or push of project text. Not for: auditing the whole brain (use brain-audit); checking decisions against the strategy (use strategy-check); checking that a KPI measures the right thing (use metrics).
---

# Stress test

Checks one thing: can the reader of this artifact act on it without coming back to the owner, and is every line true? Never whether the work is worth building or customers want it. Worked example: [`examples.md`](./examples.md).

Readers: prd, the team lead who gets it with nobody to ask; deck, the person it is presented to, at a glance; changelog, customer-facing teams, then customers; analysis, the person deciding on the number.

Each type has its checks in `checks/<type>.md` and its notes in `types/<type>.md`. A new type is a new checks file, or a Skill rules row for this skill whose Kind names the type and whose Checks file cell gives its file (same sections: Reader checks, Fact checks, Owner's rulings, Proposed, Not checks; its reader named at the top; no edit here). Run log: the one in the Skill rules row, else [`runs.md`](./runs.md).

## Steps

1. **Load.** The Skill rules row for the type ([`../_learn.md`](../_learn.md) § Where a skill's files live): its rules folder, lessons file and checks file in full; no row: `lessons.md` here and `checks/<type>.md`. Then `types/<type>.md` when there is one. Readers come from COMPANY.md § People and roles. A rules-folder line that contradicts a step is an owner call. Owner calls come in the form and timing PERSONAL.md § Replies sets. `py -3` is `python3` on Mac and Linux; scripts read files, so save live text to a scratch file first.
2. **New sources first.** If the checks file names a source of checks (retros, past corrections), fold anything newer than its "Last read" date in under `## Proposed`.
3. **Get the artifact live.** Ticket tool (the project or epic, its documents, milestones, issues or stories), every slide, or the file: the live text beats any brain draft.
4. **Two agents, one message, both background**, briefs in [`briefs.md`](./briefs.md) with the checks pasted in, plus the rules folder's lines on this type's text.
   - Reader agent (`audit`): the artifact text only
   - Fact agent (`research`): the artifact plus every source it cites
   - The artifact quotes a customer or participant: run `py -3 core/scripts/quote_check.py <artifact file> [--source <transcript>]` and give the fact agent its table. Every NOT FOUND, and every PARAPHRASE not marked "paraphrase", is a fact hole
5. **Filter.** Drop a hole when (the report's dropped list names those marked "listed"):
   - Its quote does not match the live text
   - (listed) It says a line is open or undecided, and the line sits under an Open questions heading. A check on that section itself stays
   - (listed) It only wants more detail on a line that matches a source line word for word, cited or given to the run (`py -3 core/scripts/stress_exempt.py <artifact file> <each source file>` gives the lines for this row and the one above). Shown false by another source: it stays
   - It breaks a ruling or falls under Not checks. A number, quote or named customer with no source is a fact hole whatever Not checks says
   - The owner ruled it dropped for this artifact (`grep -n "<artifact id>" <run log>`). Logged as kept and still in the text: it stays and counts as open, even when neither agent raised it
   - (listed) A later round, a new hole on a line unchanged since the last, unless a source shows the line false or the reader cannot act without the answer; these share one dropped line
   - The type's notes drop it
6. **Report the gaps first**, one plain line each, ranked by how long each would block the reader. Each quotes the text, says what is wrong with its proof (the source's words or the arithmetic) and ends with the fix: the corrected line, a cut, or the one decision the owner has to make, with your pick. Check numbers and the dropped list come after, short. Two artifacts in one run: report and ask each on its own; neither waits for the other.
7. **Fix**, once the owner says fix, or at once for the brain's own lines when PERSONAL.md § Autonomy setting is act and tell (the reply names that row and its value).
   - First all work that needs no answer; then the owner calls, each option shown as the exact line it puts in the artifact
   - Every fix answers a hole by its check number or id. A problem seen while fixing is a new hole in the report, not an edit; a new format is not a fix
   - Drop any change that is not clearer for the reader
   - The brain's lines: fix from a source; when nobody has the fact, cut, never guess. Lines the owner or a teammate wrote: never edit; an owner call
   - A hole that conflicts with a done ticket: "match what is built" is an option, marked as needing no code change
   - A fix never makes an item longer unless the reader cannot act without the words, and never removes a true fact: a too-wide claim is narrowed to the scope its source holds
   - Compare fixed and live text line by line; put back any fact, reason or example lost. Two sentences in a row never open the same way
   - Claims check: a fresh `audit` agent traces every kept claim to a source. Unbacked lines go to a "cut, confirm?" list; the owner's own are flagged, never cut
   - Run `/deslop` on the fixed text (AGENTS.md § De-slop); it never undoes a fix made for the reader
   - More than 3 lines changed: re-run the fact agent, then the reader agent, on the changed lines. Stop after 3 rounds; list what is left
8. **Receipt and push.** Every run logs one receipt line in the run log ([`runs.md`](./runs.md) § Line format), with every check that found something and whether it was kept or dropped; hash with `sha256sum` (macOS `shasum -a 256`). `pass` only when no hole is open on that text. A write to a gated system (COMPANY.md § Write gates) waits for a `pass` on the exact final text: show the full final text with changed lines marked, write only on the owner's yes, then re-read the live artifact: only that counts as proof. After 2 failed saves, stop and tell the owner. Ticket and PRD specifics (issue text cut from a passed PRD, the move to `knowledge/product/specs/`, ticket fields): `types/prd.md` and COMPANY.md § Ticket defaults.
9. **Learn, same turn.**
   - The owner accepts a hole: log it kept. Rejects it: log it dropped with their words. Rejects the check itself: move it to `## Not checks` with their words and date
   - A check the owner names, or a miss they caught: add it under `## Reader checks` or `## Fact checks` (prd template rule: `## Template checks (T)`), their words and date as its source. A ruling about this kind of artifact goes to `## Owner's rulings`
   - Checks from a retro or other new source wait under `## Proposed` until the owner keeps them
   - A check dropped in 3 runs in a row, or that found nothing in 5 (the run log's `checks` fields, or `knowledge/org/scores.md` as it stands; never rerun `core/scripts/scores.py` for it): ask the owner once whether to keep it
   - How-the-skill-runs lessons go to the lessons file, per [`../_learn.md`](../_learn.md)
10. **Commit the brain.**

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). Step 9 owns what the checks say; the loop covers how the skill runs.
