---
name: prioritize
description: >-
  Score a list of candidates (features, bets, asks, the owner's own tasks) with one simple method, sort the owner's own time with LNO, and record the pick as a decision in decisions/ for sign-off. Use for "prioritize", "rank these", "what first", "score the backlog", "which bet", "what should I work on", "LNO", "log the decision", "decide", "let's decide X", "we decided X", "draft the decision", "record this call". Not for: ranking roadmap themes (use roadmap); listing what waits on the owner right now (use whats-open).
---

# Prioritize

Ranks a list so the owner can pick fast, then writes the pick down where it will be found again. The brain scores; the owner decides ([`../../rules/prioritization.md`](../../rules/prioritization.md): flag, never gate). Roadmap themes go to the [`roadmap`](../roadmap/SKILL.md) skill, step 6, and its scorecard; this skill ranks items inside a theme, asks and the owner's own tasks.

Worked example: [`examples.md`](./examples.md).

## Default method: impact, confidence, effort

Score = impact x confidence / effort. One row per candidate.

| Field | Values | Read from |
| --- | --- | --- |
| Impact | 3 moves a KPI or outcome in `knowledge/strategy.md`; 2 helps one; 1 neither | strategy, `knowledge/metrics/INDEX.md` |
| Confidence | 1.0 decision, customer evidence or measured data; 0.8 one source or a stakeholder; 0.5 intuition or market signal only | `core/rules/sources-and-homes.md` § Which source wins, the hypothesis file |
| Effort | 1 days; 2 weeks; 3 a quarter or more | the team's estimate; unknown counts as 3 |
| Account value | the Weight of the themes behind the candidate: accounts, known ARR, unknown count, top tiers | `discovery` skill § Account weight, `knowledge/gtm/accounts.md` |

- Account value adds 1 to impact, capped at 3, when the candidate's known ARR is at or above the median known ARR of the list; it never lowers a score
- A band counts as its midpoint (`10k-50k` is 30000), for the candidate's value and for the median; a sum that is a range counts as the midpoint of the range
- The median is taken over the candidates with a known value only. No candidate has one: account value adds nothing to any score
- Unknown value lifts nothing and is named; no accounts file or no values: skip the lift and say "no account values yet: fill knowledge/gtm/accounts.md"
- The report says in one line how account value moved each score, or that it moved none
- No company set (`core/rules/no-company.md`): skip account value
- A candidate with an open want-it or pays-off hypothesis gets confidence 0.5 at most
- A candidate that breaks a non-goal is scored, then flagged; never dropped
- The owner names another method (RICE, cost of delay): use theirs, same table shape
- Ties: the one with the cheaper test to raise confidence goes first

## LNO: the owner's own time

For the owner's own tasks, not the product backlog. Each task gets one label:

- L, leverage: the result is 10x if done well; gets the owner's best hours
- N, neutral: done well or fine, the result is about the same; do it fine
- O, overhead: needed, little return; do it fast, batch it, or hand it off

## Steps

### A. Score

1. **Load.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then `knowledge/strategy.md` (priorities, non-goals, tensions), `knowledge/metrics/INDEX.md`, open decisions in `decisions/INDEX.md`.
2. **Get the list.** From the owner, the ticket tool (read only), or `knowledge/org/waiting-on-owner.md`. One line per candidate in the owner's words.
3. **Find evidence.** Per candidate: linked insights with their Weight line, hypotheses, KPI, past decisions. No evidence found: confidence 0.5, say so.
4. **Score.** Fill the table: candidate, impact, confidence, effort, account value, score, evidence link, flag. Apply the account value lift. Sort by score.
5. **LNO pass** if the list is the owner's own work: add the label column, sort L first.
6. **Report.** The top candidates, as many as PERSONAL.md § Replies row "Top candidates shown" sets (default 3), with the brain's pick and one line why, in the form § Replies sets. Then the full table, then the one account value line. Then flags: non-goal conflicts, candidates scored on intuition only.

### B. Record the pick

Task type C ([`../../rules/task-types.md`](../../rules/task-types.md)). Input: a slug ("decide <slug>") or a one-line framing ("decide: ship export before import"), naming the hypothesis it resolves if there is one.

7. **Load the schema.** Read [`../../../decisions/_SCHEMA.md`](../../../decisions/_SCHEMA.md) and `decisions/INDEX.md` for decisions this one supersedes or depends on. Pick the path:
   - Several candidates and no pick yet: § A first, then come back
   - "Synthesize, then decide": the case first (task type B), pause for the owner, then this section
   - One choice to record: go on
8. **Draft from the trail.** Write `decisions/YYYY-MM-DD-<slug>.md`. Choices on the table are the top candidates; Backing evidence comes from step 3, each bullet ending in a source tag. What lost goes under Out of scope.
9. **Reopen if.** Name an observable signal: a KPI crossing a value, a named person withdrawing, a date. "If things change" is not one. A date is one a source or the owner gives, in their words ("before Q2" stays "before Q2"); never turn a quarter or a relative date into a calendar date the sources lack.
10. **Gaps go under Still unknown**, with counts of sources ("2 accounts, mixed views") and anything inferred.
11. **State pending**, unless the owner said it is decided, or a source shows the person who decides it said so (the owner's manager, or whoever COMPANY.md § People and roles names): then `decided`, with who and when under Chosen, and no sign-off question.
12. **Run the schema's pre-save check:** rows and tags counted and equal, links resolve, State from the schema's table.
13. **Link back.** A decision that resolves a hypothesis marks it promoted or demoted in `knowledge/users/hypotheses/<slug>.md`, with a Closed by link. Update that INDEX too.
14. **Index.** Add the row to `decisions/INDEX.md` in the same turn.
15. **Ask for sign-off**, unless step 11 set it `decided`: then show the path and the decision in one line. Otherwise show the file path, the decision in one line, the reverse condition, any person named who has not been asked, any clash with strategy or a past decision. Then: apply as drafted, edit, or no. Decisions are append-only: reversing one is a new decision that supersedes it. One that changes `knowledge/strategy.md` needs the owner's yes first. Never write the decision to a ticket tool or post it (COMPANY.md § Write gates).

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Scores looked precise on guesses | Confidence is tied to the evidence hierarchy; 0.5 when nothing backs it |
| A strategy conflict was dropped quietly | Score, flag, let the owner pick |
| An ask from many small accounts outranked one from the accounts that pay most | Account value lifts impact; the report names the lift |
| Decisions had untagged evidence and vague reverse conditions | Steps 8, 9 and 12 |
| A reopen condition turned "before Q2" into a calendar date no source gave | Step 9: a date as the source gives it |
| A decision resolved a hypothesis that stayed open | Step 13 |

## Sources

Shreyas Doshi, LNO framework; Marty Cagan, the four risks, used for confidence (svpg.com/product-risk-taxonomies); Ravi Mehta, PM competency toolkit, Product strategy area (ravi-mehta.com/toolkit).

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
