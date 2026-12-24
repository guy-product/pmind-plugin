---
description: "Weekly brain sweep: ten checks for stale knowledge, stale evidence, hypothesis and decision hygiene, stakeholder cadence, patterns ready to promote, archive candidates, customer promises due or done, launch watches due, old drafts, and insight themes a shipped feature may close. Writes a dated report to drafts/ and fixes what is safe. Use for /review, \"weekly review\", \"weekly sweep\", \"what's gone stale\", \"anything I should know before deciding X\"."
---
# /review: the periodic sweep

The light weekly sweep. Not the whole-brain cleanup ([`brain-audit`](../../core/skills/brain-audit/SKILL.md)) and not the drift check against strategy ([`strategy-check`](../../core/skills/strategy-check/SKILL.md)). Brain root: see [`load.md`](./load.md).

Input: none, one check (`/review hypotheses`), or a decision in flight (`/review before the X decision`).

## Steps

1. **Load.** Read this command's lessons file if it exists (its Skill rules row, else `<brain>/.claude/commands/lessons/review.md`), [the drift guide](../../docs/system-evolution.md) § Failure modes, `INDEX.md`, and the last report: `ls drafts/????-??-??-review.md | tail -1`.
   - Read PERSONAL.md § Cadence settings, the `Maintenance reviews (/review):` row. `weekly` (default, or no row): the report and the chat reply end with the next due date, the last report's date plus 7 days. `on demand only`: no due date. No runner starts /review: it runs when the owner asks.
2. **Run the checks.** Per check: the count, then the top item with its file. Every age below (6 weeks, 60, 90, 30 and 14 days, 3 weeks) is a default, not a rule: an age the owner names for the run (`/review stale 8 weeks`) replaces it, and the report states the ages used.
   1. **Stale knowledge:** files linked from INDEX untouched 6+ weeks (`git log -1 --format=%cs -- <file>`)
   2. **Stale evidence:** a competitor file older than 60 days, an interview older than 90, a strategy assumption nobody rechecked this quarter
   3. **Hypotheses and decisions:** open hypotheses with no new evidence in 30+ days; promoted ones with no decision; pending decisions; any decision whose Reopen if condition has now happened. When the sources disagree on whether it happened, it is the owner's call: give each side with its date and link, never rule it met or not met
   4. **Stakeholder cadence:** high-influence people in `knowledge/org/stakeholders/` whose `## Last contact` date (written by `/ingest`) is 3+ weeks ago
   5. **Ready to promote:** a theme in 2+ digests in `knowledge/users/voc/calls/` not yet in `knowledge/users/insights.md`; two files saying the same thing
      - Count independent sources, not calls: two calls with one account count once, and a prospect's call is not user signal ([`core/rules/discovery.md`](../../core/rules/discovery.md) § Sampling bias). Below the bar after that count: name the theme as not ready and say why (the one account, the prospect)
   6. **Archive candidates:** features shipped 90+ days ago, resolved hypotheses, old market notes
   7. **Promises to customers** (no company: skip): the promises due, as [`whats-open`](../../core/skills/whats-open/SKILL.md) § Promises and launch checks due defines them; plus rows whose linked ticket is done, each with a proposed close. Close a row only on a quoted source line; a done ticket alone is a proposal
   8. **Launch watches due** (no company: skip): the launch checks due, as [`whats-open`](../../core/skills/whats-open/SKILL.md) § Promises and launch checks due defines them; set State due and list each. /review does not draft the review: the item waits on the owner in `whats-open`
   9. **Old drafts:** files in `drafts/` (not `README.md`) 14+ days old (`git log -1 --format=%cs -- <file>`) with no inbound link from outside `drafts/` (`grep -rl --include='*.md' --exclude-dir=self <file name> . | grep -v '^./drafts/'`). Propose each for archive to `archive/drafts/` per [`.claude/rules/drafts-and-archiving.md`](../rules/drafts-and-archiving.md); promote what a draft alone holds first
   10. **Fix shipped:** `py -3 core/scripts/fix_shipped.py .` (`python3` on Mac and Linux) lists open themes in `knowledge/users/insights.md` that a feature at Stage rolling out, live or measuring links, heard on or before its Updated date. Per item: the theme, the feature, the date. Nothing closes on its own: the owner answers Closed (Status: retired), Still open or Wrong (a `- Checked YYYY-MM-DD:` line under the theme)
3. **Decision in flight.** When the owner names a decision, check 4 lists only people whose stakeholder file shows a stake in it, each with their `## Last contact` date. Other stale people go in a separate "not blocking this decision" list, or are left out.
4. **Drift on a promoted hypothesis or a decided decision:** name each contradicting signal, with its date and source link. In the reply, one line per signal: "<record> was right on its evidence on <date>; <signal>, <date>, <link> no longer matches it". Add an Evidence against row to the hypothesis or decided decision the signal contradicts; never change the status or write a new decision this turn. A pending decision file is never edited by /review, not even its Evidence: it holds the owner's and teammates' text, so a new signal for it goes in the reply as a call.
5. **Fix what is safe** per AGENTS.md § Ask vs act: links, last-touched dates, merging duplicate rows. Archiving a feature, deleting history and strategy edits wait for the owner's yes.
6. **Write the report** to `drafts/YYYY-MM-DD-review.md`: one section per check, counts, the top items, what was fixed, what changed since the last report.
7. **Report** in the chat: one line per check with its count and top item, then the report path and any commit in one line, then the owner's calls last (core/rules/writing.md § Output style, owner calls). The reply is 20 lines at most: one line per check with something to report (a check with nothing is left out of the reply, the report holds it), the path line, then `Calls I made:` and the owner's calls last (core/skills/_learn.md § Every run). Count the lines before sending; over 20, move top items to the report. Nothing follows the owner's calls: no notes on files, scans or commits.

## Limits

- Compression keeps dissent: a minority signal stays as its own row
- Archive moves files verbatim ([`drafts-and-archiving.md`](../rules/drafts-and-archiving.md)); nothing is deleted
- Skip `self/`
- A long report nobody reads is a failure mode: keep it to what needs a call

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/review.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
