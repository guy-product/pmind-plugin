---
name: discovery
description: >-
  Plan, run and synthesize customer and user interviews, then keep the opportunity tree current. Writes call digests to knowledge/users/voc/calls/, promotes patterns to knowledge/users/insights.md, and maps them under an outcome in knowledge/users/opportunities.md. Use for "discovery", "interview guide", "prep the interview", "customer interview", "user interview", "synthesize the calls", "what did customers say about X", "opportunity tree", "opportunity solution tree", "which assumption do we test", "weekly touchpoint", "/hypothesize", "risk scan", "what could kill this". Not for: planning a new objective or running an experiment (use metrics); ranking the opportunities found (use prioritize).
---

# Discovery

Worked example: [`examples.md`](./examples.md).

| Output | Home |
| --- | --- |
| Interview guide, filled | `drafts/YYYY-MM-DD-interview-<account>.md` |
| Transcript or notes, verbatim | `source/interviews/YYYY-MM-DD-<account>.md` |
| Call digest | `knowledge/users/voc/calls/YYYY-MM-DD-<account>.md`, one row in `knowledge/users/voc/INDEX.md` |
| Pattern in 2+ independent sources | `knowledge/users/insights.md` |
| Opportunity tree | `knowledge/users/opportunities.md` |
| Hypotheses per feature | `knowledge/users/hypotheses/<feature-slug>.md`, one row in its `INDEX.md` |

INDEX rows go in the same turn. Rules: [`../../rules/discovery.md`](../../rules/discovery.md) (reliability, sampling bias), [`../../rules/memory-promotion.md`](../../rules/memory-promotion.md) (audit trail).

## Account weight

What the accounts behind a theme are worth, from [`../../../knowledge/gtm/accounts.md`](../../../knowledge/gtm/accounts.md), matched on the account each Evidence row names.

- Sources are the theme's Evidence rows; accounts are the distinct names in them
- Value: known ARR summed for accounts at stage customer or pilot; a band (`10k-50k`) makes the sum a range
- Unknown: accounts with a blank value or no row in the file, by count and name; never estimated. A missing row is named so the owner can add it
- Prospects and churned: counted and named, never in the sum
- Top tiers: highest value first, unknown last, at most 3
- Line shape: `Weight (YYYY-MM-DD): 2 sources, 2 accounts, 9600 known ARR + 1 unknown (Larkspur Tutoring); top tiers: Team, Starter`
- No accounts file or no values: report once "no account values yet: fill knowledge/gtm/accounts.md". No company set (`core/rules/no-company.md`): skip the weight

## Steps

### A. Before the interview

1. **Load.** This skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), `knowledge/users/opportunities.md`, and the account's past digests: `grep -ril "<account>" knowledge/users/voc/`.
2. **Pick the goal,** one line: the outcome from `knowledge/users/opportunities.md` this call feeds or the assumption it tests. No goal, no guide; ask the owner.
3. **Name the risk.** Interviews test value and usability; feasibility goes to the team, viability to the business owner.
4. **Fill the guide** from [`../../templates/interview-guide.md`](../../templates/interview-guide.md) in `drafts/`. Questions ask about a past event, never the future ("would you use...") or the solution.
5. **Hand it over.** Never send an invite or message; COMPANY.md § Write gates.

### B. After the interview

6. **Preserve.** Pull the transcript from the meeting tool in COMPANY.md § Work tools. "The last meeting" on a topic is the one that most recently ended: check the clock, list newest first, then match the topic. No tool: ask the owner to paste it or their notes, once. Copy it verbatim to `source/interviews/`, reliability tagged at the top per `core/rules/discovery.md`.
7. **Digest** in the guide template's § Digest shape. Quotes verbatim with a timestamp, or paraphrase with the speaker named; each line labeled Observation or Interpretation.
   - Run `py -3 core/scripts/quote_check.py drafts/<digest>.md --source source/interviews/<file>` on the draft (`python3` on Mac and Linux), or on the written digest with no `--source`. Fix every NOT FOUND (exact words, or drop the quote marks) and every PARAPHRASE not marked "paraphrase" on its line, until it exits 0. Keep the thought whole, hedges included; never join parts with "..."
8. **Index** in `knowledge/users/voc/INDEX.md`.
9. **Route** each point: a feature ask to `knowledge/product/features/<slug>.md`, a competitor mention to `knowledge/market/competitors/<name>.md`, a deal signal to `knowledge/gtm/prospects.md`; a promise (`knowledge/gtm/promises.md`) or a point on an open launch watch as [`/ingest`](../../../.claude/commands/ingest.md) step 5 says.
   - Link a customer to a feature ask only when they, or their account owner, clearly ask for that capability; a near need stays in the digest

### C. Synthesis

10. **Find patterns** in every digest since the last synthesis, `knowledge/gtm/accounts.md` and, when connected, the COMPANY.md § Work tools rows Product feedback and roadmap, User research and surveys, and Whiteboards. Group by struggle, not by feature asked for.
    - Which calls count: PERSONAL.md § Cadence settings, `Calls counted from:` `all` (default, or no row), or a date: only calls from that day on. Every count names its unit and filter either way
11. **Promote at the bar.** 2+ independent sources: add or update the theme in `knowledge/users/insights.md` with its population (users, prospects, a segment), one Evidence row per source naming its account, every dissent under Contradictions, and a dated Weight line (§ Account weight; the accounts file wins on a mismatch). One source: leave it in the digest as a watch item.
    - A theme that shifts who the user is or what job they hire the product for goes in the personas file ([`personas.md`](../../templates/personas.md)); a group with a definition and a size goes in the segments file ([`segments.md`](../../templates/segments.md)). Each template says where its file lives and when to start it
    - Run `py -3 core/scripts/quote_check.py knowledge/users/insights.md` and fix as in step 7; a NOT FOUND quote is never promoted
12. **Update the tree.** Each promoted theme goes in `knowledge/users/opportunities.md` under the outcome it moves, as a need, pain or desire in the user's words. Never put a solution at the opportunity level.
13. **Compare, then test.** For the opportunity the owner picks, at least 3 solutions; for the lead one, the smallest test for each risky assumption. A test that needs a metric goes to the `metrics` skill § C (Run an experiment).
14. **Report** new themes, changed themes, opportunities with no evidence left: one line each, worst gap first, per PERSONAL.md § Writing taste, Bare lines. Each theme ends in its Weight; sort by known value, then accounts, then sources.

### D. Weekly touchpoint (optional)

15. Only when the owner asks. PERSONAL.md § Cadence settings, `Weekly customer touchpoint`, a weekday: list interviews held in the week ending that day, digests not yet written, and the outcome with the fewest touchpoints in the last 4 weeks.

### E. Hypotheses and the risk scan

16. **Open or refresh.** Load the feature file, `knowledge/strategy.md` § Non-goals, `knowledge/users/insights.md`, decisions that constrain the feature, and the hypothesis file, new from [`../../../knowledge/users/hypotheses/_TEMPLATE.md`](../../../knowledge/users/hypotheses/_TEMPLATE.md).
17. **Pre-ship: all five areas.** An area with nothing yet gets a stub with its open question and first test.
18. **Post-ship: from the data.** The belief that would explain the numbers or calls; Came from names that data.
19. **Tag every row** with one source tag, `decisions/_SCHEMA.md` § Source tags, and run the template's count-the-tags check before saving. The owner's own read with no signal ("crews will love this") is the hypothesis or its Came from, tagged `[src: hunch, <owner>, <date>]`, never a row under Evidence.
20. **Start low.** New hypotheses are open, How sure low; only later digests and tests raise it.
21. **Index** in `knowledge/users/hypotheses/INDEX.md`.
22. **Report.** Per area: has hypothesis, stub drafted, confirmed or demoted, plus one line on what is missing. Then any non-goal the feature touches, and the 1 to 3 tests worth most.
23. **Promote.** Evidence meets its Moves when line: mark it promoted and run `prioritize` § B to draft the decision for sign-off.

## Sources

Teresa Torres (producttalk.org), Marty Cagan (svpg.com/product-risk-taxonomies), Ravi Mehta (ravi-mehta.com/toolkit).

## Learn and improve

Lessons: the lessons file from step 1. Loop: [`../_learn.md`](../_learn.md).
