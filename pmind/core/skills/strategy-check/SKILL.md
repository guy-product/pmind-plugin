---
name: strategy-check
description: >-
  Drift check of recent decisions, customer signals and market moves against knowledge/strategy.md. Names the strategy clause under pressure and the evidence for every call, drafts new tensions only past the bar, and edits strategy only on the owner's yes. Use for "strategy check", "are we drifting", "does this fit the strategy", "check decisions against strategy", "what pressures our priorities", before quarter planning and before a roadmap build. Not for: finding stale or contradicting brain files (use brain-audit); stress-testing one artifact (use stress); ranking candidates (use prioritize).
---

# Strategy check

The owner resolves every call. Worked example: [`examples.md`](./examples.md).

## Scope

| Ask | Reads |
| --- | --- |
| full (default) | All |
| decisions | Since the `Last reviewed:` line in `strategy.md`; no date: the last 10 |
| signals | Last 14 days of `source/` and `notes/`, plus `knowledge/users/insights.md` |
| market | Competitor files changed in the last 30 days (`git log --since`) |

## Reads first

- The rules folder and lessons file ([`../_learn.md`](../_learn.md) § Where a skill's files live)
- [`knowledge/strategy.md`](../../../knowledge/strategy.md) in full. Empty or a template: say so, offer `roadmap` build steps 2 and 3
- `decisions/INDEX.md`, `knowledge/users/insights.md`, `knowledge/users/voc/INDEX.md`, `knowledge/market/INDEX.md`, `knowledge/market/competitor-matrix.md`, files in scope
- [`core/rules/data.md`](../../rules/data.md) § How strong the evidence is

## Steps

1. Number and quote every priority, non-goal, mission and tension, then match each item to the ones it supports, pressures or ignores
2. Sort each pressure:
   - Drift: crosses a clause with nobody saying so
   - Divergence: overrides a clause and says why; never shown as a contradiction
   - Watch item: a one-off signal; never promoted
3. Draft a new tension only past the bar (core/rules/sources-and-homes.md § User patterns and tensions): 2 or more independent sources (not mentions), survives the correlation check, changes a decision
4. Check each existing tension's evidence; resolved or stale: list it, never close it
5. Write `drafts/<date>-strategy-check.md`, then run `/deslop` on it (AGENTS.md § De-slop)
6. Reply with the clauses under pressure, worst first, one line each. Close with: "Should I make any of these edits to the strategy? Say which, or none."
7. Add the owner's answers to the report, one line per call; an edit they said yes to goes into `strategy.md` in their words. Lessons per [`../_learn.md`](../_learn.md)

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
- <both sides, evidence with links, what would resolve it>

## Tensions to close
- <existing tension> | why its evidence no longer holds
```

## Limits

- The report is the only write, except a strategy edit the owner said yes to, in their words. Never change a decision's status
- Every call quotes one clause, links its evidence and labels it Observation, Interpretation or Hypothesis; else drop it
- Contradicting evidence goes signal by signal, with date and link, never one summary line
- A decision right on its evidence stays right

## Learn and improve

Per [`../_learn.md`](../_learn.md).
