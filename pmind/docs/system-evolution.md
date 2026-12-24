# System evolution

How to keep the brain useful as it grows. This file is about the brain itself, not the product: product knowledge lives in `knowledge/`.

The brain should get smaller, faster to search, closer to real decisions and easier to trust over time. Growing, slowing down, getting noisy or ceremonial means it is degrading. The main threat is clutter, not missing information.

It is a retrieval, synthesis and decision-support layer. It is not a wiki, a document vault or an archive of everything.

## Failure modes

| Failure | Signs | Fix |
| --- | --- | --- |
| Bloat | Too many or too long files; the same concept in several areas; simple tasks load a lot | Merge duplicates, link instead of repeat, archive after pulling the lesson out |
| Over-promotion | One comment becomes an insight; one opinion becomes a strategy tension | Re-apply the bar in [`../core/rules/sources-and-homes.md`](../core/rules/sources-and-homes.md) § User patterns and tensions (2+ independent sources) and the trail in [`../core/rules/memory-promotion.md`](../core/rules/memory-promotion.md); move weak signals back to their digest |
| Hypothesis theater | Hypotheses nobody reads; risk areas filled for show; promoted ones with no decision | Keep only hypotheses a decision depends on; archive stale ones; check which ones changed a decision |
| Tension pile-up | `knowledge/strategy.md` § Open tensions only grows; the same clash keeps coming back | Merge repeats; close obsolete ones with the owner; add only recurring, high-confidence tensions |
| Retrieval sprawl | Whole folders loaded; history fills the context | Route through `INDEX.md`; load the smallest set (AGENTS.md § Loading limits) |
| Ownership drift | A metric or status differs between files | One canonical home (AGENTS.md § One home per fact); replace copies with links; surface the clash |
| Ceremonial upkeep | Long `/review` reports, no decisions from them, the same stale items every week | Shorter reports, only what needs a call, drop checks that never find anything |
| Over-compression | Minority signals and contradictions vanish; everything reads as aligned | Keep dissent rows; keep provenance on claims that matter; prefer an open question over false agreement |

## Signs it is degrading

- Tasks load large parts of the repo
- Answers get slower or less precise
- `/review` reports go unread
- Open items only grow
- Feature files stop changing
- Decisions stop being logged
- The owner asks the same question twice although the answer was ingested
- The owner stops trusting the brain, or works around it

## How often to tune it

| When | Look at | Typical moves |
| --- | --- | --- |
| Weekly, or as PERSONAL.md § Cadence settings say | [`/review`](../.claude/commands/review.md) | Fix stale files, promote, flag archive candidates |
| Every 2 weeks | Context size per task, files nobody opens, duplicate concepts, whether hypotheses still feed decisions | Remove structure with low signal, merge, simplify routing |
| Monthly | Canonical homes, tension quality, stakeholder freshness, decision debt | Close stale tensions, archive dead features, recheck recurring assumptions |
| Quarterly | The structure itself: folders, schemas, commands, skills | Drop what is unused; [`brain-audit`](../core/skills/brain-audit/SKILL.md); skill audit in [`../core/skills/_learn.md`](../core/skills/_learn.md) § Skill audit |

The key question each time: does the brain improve thinking, or only record it?

## Rules for changing the brain

- Prefer removing structure to adding it: delete dead files, merge concepts, simplify schemas
- Every file, command and schema must earn its load cost; rarely used and not strategic means simplify or remove
- The brain is a compressed, possibly stale copy of reality; question its own assumptions
- Build for the brain that still works and is still trusted in 6 months, not the most elaborate one
- Archive moves files verbatim ([`../.claude/rules/drafts-and-archiving.md`](../.claude/rules/drafts-and-archiving.md)); pruning never deletes history
