---
name: brain-audit
description: >-
  Audit the whole brain for what to keep, merge, archive, remove or fix. Read-only slices fan out as parallel agents, each returns a ranked table with evidence; the owner answers every call in one batch; fix agents apply; archived files move verbatim to archive/. Nothing is deleted except generated output. Use for "audit the brain", "brain audit", "clean up the brain", "what can be archived", "find contradictions in the brain", "full audit of the brain and all its files". Not for: checking one artifact before it goes out (use stress); checking recent decisions against the strategy (use strategy-check).
---

# Brain audit

Finds stale, contradicting, broken and done files across the brain, then fixes or archives them. Three passes: read, decide, apply. The owner decides once, in one batch.

Worked example: [`examples.md`](./examples.md).

Run it on demand, when the owner asks. Work folder: `drafts/<date>-brain-audit/`.

## Slices

One `audit` agent per slice. Slices never share a file.

| Slice | Covers |
| --- | --- |
| A rules | `AGENTS.md`, `INDEX.md`, `core/rules/`, `.claude/rules/`, `.claude/commands/`, `.claude/agents/`, `.claude/CLAUDE.md`, `.claude/settings.json`, `company/`, `personal/`, `docs/` |
| B skills | `core/skills/`, `core/templates/`, `core/installer/`, `core/evals/`, `.claude/skills/`, `examples/` |
| C knowledge | `knowledge/`, `decisions/` |
| D drafts and archive | `drafts/`, `notes/`, `archive/` |
| E source and repo | `source/`, `core/scripts/`, `core/mods/`, `connectors/`, `.claude/hooks/`, `.claude-plugin/`, `.gemini/`, git state: untracked and large files, broken links across the repo |

Skip `self/` and anything PERSONAL.md marks private. A brain with a big folder of its own (a data or catalog tree) gets its own slice.

## Steps

1. **Load.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file). Read the last audit's `README.md` in `archive/brain-audits/` or `drafts/`, if one exists.
2. **Snapshot.** Record `git rev-parse --short HEAD` and the date. Every slice reads that commit.
   - Script output is read as it stands (knowledge/org/scores.md, the latest drafts/*-prune.md). The audit never runs a script that rewrites brain files (`scores.py score` or `prune`, a generator) unless a fix row names it; a stale output is a finding
3. **Fan out.** Send every slice in one message, all background, with the slice brief below.
   - Each brief carries the last audit's lines for that slice, to report what moved
4. **Check the returns.** For each slice file:
   - Re-read every quoted line in its file; drop findings whose quote does not match
   - Drop `remove` on anything that is not generated output; turn it into `archive`
   - Drop findings that break an owner ruling already logged in the last audit
5. **Write the roll-up** `drafts/<date>-brain-audit/README.md` (shape below). Counts per slice, then the ranked lists
6. **One batch of calls.** First settle, unasked, everything the owner's words or a canonical file settle.
   - PERSONAL.md § Autonomy setting, the `Audit fixes:` row. `wait for my answers` (default, or no row): this step and step 7 as written. `fix as found`: apply, in this run with step 7's fix agents, only the `fix` rows of the slice tables (broken, stale, duplicate), each edit traceable to one row; archive, merge and promote rows stay calls, and anything no row holds (a problem seen while fixing, a new file, a rerun, an edit to another file) goes in the table as a finding, not an edit. Name that row and its value in the reply ("Audit fixes: fix as found"), list what changed, and ask every other row as a call
   - Then send every open call together, each as an owner call in the form PERSONAL.md § Replies sets (core/rules/writing.md § Output style):
     - Archive lists by size, one call per group, not per file
     - Contradictions with no later owner word: which side wins
     - Anything touching `knowledge/strategy.md`, `team.md`, deletions or archiving a feature (AGENTS.md § Ask vs act)
7. **Apply.** On the owner's answers, send one `fix` agent per slice with the fix brief below, in one message.
   - Fix agents never touch another slice's files: they report each move and the links to it outside their slice, and step 8 handles those
8. **Check the fixes.** Read each fix agent's diff, not its report.
   - From the reports: log one line per move in `archive/README.md` § Log and repoint the inbound links outside the mover's slice. Then grep the brain for each old path and repoint what is left; the log and archived files keep theirs
   - Spot-check 3 changed files per slice
   - Run the AGENTS.md § meta and PII scan on the changed files
9. **Close.** Add "Owner's calls" and "Done" sections to the roll-up, each line with its commit.
   - Move the audit folder verbatim to `archive/brain-audits/<date>/`
   - Log one line in `archive/README.md` § Log
10. **Commit the brain.** Name the commits in the reply.

## Actions

| Action | Means |
| --- | --- |
| keep | Live and right; no change |
| fix | Live but stale, contradicting or broken; correct it in place |
| merge | Two files on the same ground; fold into the canonical one, archive the other |
| archive | Done, superseded or unread; move verbatim to `archive/<same path>`, log it |
| remove | Generated output only: build files, caches, rendered copies a script can make again |

- Promote before archiving: carry a fact the file alone holds to its canonical home first ([`.claude/rules/drafts-and-archiving.md`](../../../.claude/rules/drafts-and-archiving.md))
- Owner or teammate text is never rewritten; a fix to it is an owner call
- Archive keeps the path: `knowledge/market/x.md` goes to `archive/knowledge/market/x.md`

## Slice brief

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only; write only your slice file. In the repo never stash, checkout, restore, reset or clean.

Audit slice <letter> <name> of the brain at <path>, commit <sha>. Files: <folders from the table>.
Owner rulings to respect: <paste from the last audit's Owner's calls>.
Last audit's findings for this slice: <paste>. Mark each fixed, not moved or reversed, with the commit.
Evidence besides the files: knowledge/org/scores.md and the latest drafts/*-prune.md, read as they stand; never run core/scripts/scores.py or any script that rewrites brain files. Their rows for your files count as evidence.

Find, quoting file and line for each:
a. Contradictions: two files, or two lines, that cannot both be true. Say which has the later dated source.
b. Stale: dates, counts, owners, statuses or links that newer files contradict. A number that moved between two dated files is not a contradiction: name the latest and mark the earlier superseded
c. Broken: dead links, scripts or hooks that fail, steps that point at missing files
d. Done or unused: files with no inbound link and no commit in 60 days, closed threads, superseded drafts, lines a scores.md or prune verdict marks harmful, stale or unused
   Dormant: a rule about a project, metric or pipeline the owner no longer works on, even with no line saying it ended; it archives next to the work it serves
e. Duplicates: the same rule or fact in two places, worded differently
f. Only-home facts: a number, date or owner quote that lives only in a draft or a file you would archive
g. Slice C only: quotes not in their source. Run `py -3 core/scripts/quote_check.py knowledge/users --fails` (`python3` on Mac and Linux) and list every NOT FOUND and unmarked PARAPHRASE row as a fix, with its closest span

Output, to <work folder>/<letter>-<name>.md:
- One line of counts: archive / fix / contradictions / promote
- One table, worst first, at most 40 rows: path | action (keep, merge, archive, remove, fix) | evidence (quote or git log line) | risk if wrong
- remove only for generated output
- Then a "Since last audit" list: fixed, not moved, reversed
- Slices with rules (A, B): then a "Could be a check" list: each prose rule a pattern row could enforce (company/checks.json, core/scripts/checks/SCHEMA.md), with the pattern
```

## Fix brief

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Never stash, checkout, restore, reset or clean. No commits; the main session commits.

Apply these approved rows from slice <letter>, and only these: <paste rows plus the owner's answer for each>.
- fix: correct the line from the cited source. Owner or teammate text: leave it; list it.
- merge: fold into the canonical file, then archive the other verbatim
- archive: promote only-home facts first, then `git mv` to archive/<same path> (`git add` an untracked file first); repoint inbound links inside your slice
- remove: generated output only
- Per move, grep the brain for the old path and report old path, new path and every inbound link outside your slice; the main session repoints those and writes the archive/README.md § Log line
Touch no file outside your slice, a move's archive/ target aside. Report: each row, done or skipped with why, the moves, and the files changed.
```

## Roll-up shape

```markdown
# Brain audit, <date>

Asked <date>: "<owner's words>". Read-only slices at commit <sha>.
Counts (archive / fix / contradictions / promote): A ... · B ... · C ... · D ... · E ...

## Since last audit
## Contradictions, ranked
## Broken
## Promote before archiving
## Archive candidates, by size
## Owner's calls, <date>
## Done
```

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Agents paraphrased quotes | Step 4 re-reads every quoted line |
| An archive list ruled "keep" got archived later under an unrelated commit | Check the last audit's keeps with `git log --diff-filter=R` |
| An archive list stayed "not moved" across audits | Ask the owner once whether to drop it |
| An archive move broke inbound links | The fix brief repoints them in the slice; step 8 repoints the rest and greps for the old path |
| Fixes made under `Audit fixes: fix as found` read as unasked, since the reply never named the row | Step 6: name the row and its value when acting on it |
| Under `fix as found`, the run archived drafts, promoted facts, made a new file and edited drafts no row named | Step 6: `fix as found` covers only the table's `fix` rows, one row per edit; the rest goes in the table as a finding |
| An audit reran `scores.py prune`, rewriting knowledge/org/scores.md and scores-history.md | Step 2 and the slice brief: read script output as it stands; run no writer script unless a fix row names it |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). An audit finding is a table row, never a lesson: a lesson needs a cause from [`../_learn.md`](../_learn.md) § After each run, and a clean run creates no lessons file.
