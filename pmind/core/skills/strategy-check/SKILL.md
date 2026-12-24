---
name: strategy-check
description: >-
  Drift check of recent decisions, customer signals and market moves against knowledge/strategy.md. Names the strategy clause under pressure and the evidence for every call, drafts new tensions only past the bar, and edits strategy only on the owner's yes. Use for "strategy check", "are we drifting", "does this fit the strategy", "check decisions against strategy", "what pressures our priorities", before quarter planning and before a roadmap build. Not for: finding stale or contradicting brain files (use brain-audit); stress-testing one artifact (use stress); ranking candidates (use prioritize).
---

# Strategy check skill

Shows where recent work pulls away from `knowledge/strategy.md`. The owner resolves every call. This skill writes one report, and a strategy edit only on the owner's yes (step 9).

Worked example: [`examples.md`](./examples.md).

## Scope

| Ask | Reads |
| --- | --- |
| full (default) | All three below |
| decisions | Decisions since the `Last reviewed:` line in `strategy.md`; no date: the last 10 |
| signals | The last 14 days of `source/` and `notes/`, plus `knowledge/users/insights.md` |
| market | Competitor files changed in the last 30 days (`git log --since`) |

## Reads first

- This skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file)
- [`knowledge/strategy.md`](../../../knowledge/strategy.md) in full: north-star, priorities, non-goals, standing missions, tensions. Every call traces to one clause.
- `decisions/INDEX.md` and the decision files in scope
- [`knowledge/users/insights.md`](../../../knowledge/users/insights.md), `knowledge/users/voc/INDEX.md`
- `knowledge/market/INDEX.md`, `knowledge/market/competitor-matrix.md`, competitor files in scope
- [`core/rules/data.md`](../../rules/data.md) § How strong the evidence is

## Steps

1. **Load** the files above. Note the "Last reviewed" date in `strategy.md`, if it has one.
2. **List the clauses.** Number every priority, non-goal, mission and tension, quoting each one.
3. **Read the evidence** in scope. For each item, ask which clause it supports, pressures or ignores.
4. **Sort each pressure:**
   - Drift: work that crosses a clause with nobody saying so
   - Divergence: a decision that overrides a clause and states why; surface it, never as a contradiction
   - Watch item: a one-off signal. Log it; never promote it.
5. **Apply the tension bar** (core/rules/sources-and-homes.md § User patterns and tensions) before drafting a new tension:
   - 2 or more independent sources
   - Survives the correlation check
   - Changes a decision
6. **Close the loop.** Check each existing tension's evidence in `strategy.md`.
   - Resolved or stale: list it as a candidate to close; never close it
7. **Write the report** `drafts/<date>-strategy-check.md` in the shape below. Run `/deslop` on it (AGENTS.md § De-slop).
8. **Reply** with the clauses under pressure, worst first, one line each
   - Close with: "Should I make any of these edits to the strategy? Say which, or none."
9. **Learn.** Log the owner's answers per [`../_learn.md`](../_learn.md).
   - An accepted tension goes into `strategy.md` only on the owner's yes, in their words

## Report shape

```markdown
# Strategy check, <date>

Strategy last reviewed: <date or "not stated">. Scope: <full | decisions | signals | market>.

## Clauses under pressure
- <clause, quoted> | <count of items> | strongest evidence: <link>

## Decisions that may drift
- <decision file> | clause: "<quote>" | what conflicts

## Divergence, stated
- <decision file> | overrides "<quote>" | its stated reason

## Signals to watch
- <signal> | <source link> | clause it presses

## Proposed tensions (drafts, not applied)
- <both sides, evidence for each with links, what would resolve it>

## Tensions to close
- <existing tension> | why its evidence no longer holds
```

## Limits

- Never edit `knowledge/strategy.md`, decisions or insights, except a strategy edit the owner said yes to in step 8. Without that yes the report is the only write.
- Every call names one clause by quote. "Drifts from strategy" with no clause is noise; drop it.
- Every call names its evidence with a link and a label: Observation, Interpretation or Hypothesis (AGENTS.md § Label what you store)
- Contradicting evidence is listed signal by signal, each with its date and link; never folded into one summary line
- A decision right on its evidence stays right as a record, even after the world moves
- Never resolve a tension or change a decision's status in this run

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| An empty or template `strategy.md` gave nothing to check against | Say so; offer `roadmap` build steps 2 and 3 |
| Many signals pointed at one clause and looked like a trend | Count independent sources, not mentions |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
