# Launch watch

Closes the loop after a release: what the launch should change, what came in during its window, and whether the change happened. Part of the `release-notes` skill ([`SKILL.md`](./SKILL.md)). One file per launch in `knowledge/product/launches/` (SKILL.md § Sources); format and rules in `knowledge/product/launches/_SCHEMA.md`. Not the same file as the watch file of SKILL.md Step 3.7, which tracks major features not yet open to all.

No company set: skip this file ([`../../rules/no-company.md`](../../rules/no-company.md)).

## W1. Open, when an item ships

Runs from SKILL.md Step 6.6, or when the owner says "X launched".

1. Find the feature file, `knowledge/product/features/<slug>.md`, by the item's name in the product terms file. A watch file already there: add the new rollout as an Evidence line and stop.
2. Launched: the live date and who can get it, from the launch post or the owner's words, with its source tag
3. Should change: copy each line of the feature file's What it should move section, linked by section. None there: the PRD's success criteria or success metric line, linked the same way. Neither: write "nothing written", add one ask to the waiting list, and say so in the reply. Never write a target no source gives.
4. How to read it: the metric and its system, the ticket query or label, where customer mentions come in. When connected, add the COMPANY.md § Work tools rows Feature flags and experiments (who has it on), Errors and monitoring (new errors in the window) and Code host (the merged change). A baseline only when a source gives one; none: one line under Unknowns.
5. Window: 4 weeks from the launch date, or the length the owner sets (mark it "set by owner"). Check on: the window's last day.
6. Write the watch with State watching. In the feature file: Stage measuring, and one § After it ships line: `- YYYY-MM-DD: launch check, [watch](../launches/<slug>.md)`.
7. An item with no feature file gets no watch; the review list says "no watch: no feature file". Offer to open one only for a new feature.
8. Opened from "X launched", outside a changelog run: run SKILL.md Step 6.7 for this item too

## W2. Add evidence, during the window

Any input about a watched feature, filed by `/ingest` or read in a later changelog run, adds one line under Evidence:

`- YYYY-MM-DD, <for | against | neutral>: <what it shows>  [src: ...]`

- The date is the input's date; the tag links its `source/` copy or a `[src: measured, ...]` reading
- For or against means against the Should change lines, not the feature in general
- An input after the check date waits for the check; one after the verdict goes to the feature file instead

## W3. Check, on the check date

Runs when the owner asks, or from a due watch that `/review` or `whats-open` lists. A watch whose check date passed with no review gets State due.

1. Read the metric again and count the tickets for the window. Each reading is a new Evidence line with `[src: measured, <system>, <date>]`.
   - A database or analytics metric goes through the `data-pull` skill: its pull folder, its review and its hard limits (read only, test accounts out, no PII). The Evidence line links the pull folder's query file after its tag
   - A reading `data-pull` cannot make (a dashboard view, a ticket-tool count): save the exact query, filters and window under the watch's § How to read it before reading, and name the test-account filter or say there is none. The Evidence line names that query
   - A number with neither a pull folder nor a saved query is not a reading: park it under Unknowns with the query that would answer it
2. Draft the review from `core/templates/post-launch-review.md` into `drafts/YYYY-MM-DD-post-launch-<slug>.md`, answering each question from the Evidence lines with their tags
3. Verdict per Should change line, then overall: yes, no or unclear, with the reason in one line
   - Yes: only with a measured number or a quoted source file that shows the change. A quiet window is not a yes.
   - No: the reading shows no change, or nothing was ever set up to read it
   - Unclear: mixed or thin evidence, or no baseline to compare with; name what would settle it
4. Write the Verdict section and set State checked. Move the review out of `drafts/` to `knowledge/product/launches/<slug>-review.md` (`git add` it first, since a draft from this run is untracked and `git mv` refuses it, then `git mv`; text unchanged); the Verdict's Review line links it there. In the feature file § After it ships: the verdict line and the review link; Stage per the review's next step, the owner's call.
5. Run `/hypothesize <slug>`, mode launch check: it carries the Evidence lines into the hypothesis file and moves each hypothesis only as its Moves when line allows
6. Reply with the verdict, the review path, and the owner's call on the next step. The review is posted nowhere; posting it goes through COMPANY.md § Write gates.
