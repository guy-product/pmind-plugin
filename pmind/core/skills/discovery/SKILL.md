---
name: discovery
description: >-
  Plan, run and synthesize customer and user interviews, then keep the opportunity tree current. Writes call digests to knowledge/users/voc/calls/, promotes patterns to knowledge/users/insights.md, and maps them under an outcome in knowledge/users/opportunities.md. Use for "discovery", "interview guide", "prep the interview", "customer interview", "user interview", "synthesize the calls", "what did customers say about X", "opportunity tree", "opportunity solution tree", "which assumption do we test", "weekly touchpoint", "/hypothesize", "risk scan", "what could kill this". Not for: planning a new objective or running an experiment (use metrics); ranking the opportunities found (use prioritize).
---

# Discovery

Turns conversations with users into evidence the owner can decide on. One question drives it: what do users struggle with today, in their own words, and which of those struggles moves the outcome?

Worked example: [`examples.md`](./examples.md).

| Output | Home |
| --- | --- |
| Interview guide, filled | `drafts/YYYY-MM-DD-interview-<account>.md` |
| Transcript or notes, verbatim | `source/interviews/YYYY-MM-DD-<account>.md` |
| Call digest | `knowledge/users/voc/calls/YYYY-MM-DD-<account>.md`, one row in `knowledge/users/voc/INDEX.md` |
| Pattern in 2+ independent sources | `knowledge/users/insights.md` |
| Opportunity tree | `knowledge/users/opportunities.md` |
| Hypotheses per feature | `knowledge/users/hypotheses/<feature-slug>.md`, one row in its `INDEX.md` |

Rules this skill follows: [`../../rules/discovery.md`](../../rules/discovery.md) (reliability, sampling bias), [`../../rules/memory-promotion.md`](../../rules/memory-promotion.md) (audit trail).

## Account weight

Each theme shows what the accounts behind it are worth, not only how many sources name it. Read from [`../../../knowledge/gtm/accounts.md`](../../../knowledge/gtm/accounts.md); evidence rows name their account (`core/rules/memory-promotion.md`).

- Sources: the theme's Evidence rows
- Accounts: distinct account names across those rows
- Value: sum of known ARR for accounts at stage customer or pilot; a band adds as a range (`10k-50k` makes the sum a range)
- Unknown: accounts with a blank value, by count and name; never estimated
- Prospects and churned: counted and named, never added to the sum
- Top tiers: the accounts' tiers, highest value first, unknown value last, at most 3
- Row with no match in the accounts file: counts as unknown value; name it so the owner can add the row
- Line shape: `Weight (YYYY-MM-DD): 2 sources, 2 accounts, 9600 known ARR + 1 unknown (Larkspur Tutoring); top tiers: Team, Starter`
- No accounts file, or no row has a value: work as before, and report once: "no account values yet: fill knowledge/gtm/accounts.md"
- No company set (`core/rules/no-company.md`): skip the weight

## Steps

### A. Before the interview

1. **Load.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then `knowledge/users/opportunities.md` and the account's past digests: `grep -ril "<account>" knowledge/users/voc/`.
2. **Pick the goal.** One line: the outcome from `knowledge/users/opportunities.md` this call feeds, or the assumption it tests. No goal, no guide; ask the owner.
3. **Name the risk.** Which risk the call tests: value (will they want it), usability (can they use it), feasibility (can we build it), viability (does it work for the business), or other (§ E). Interviews test value and usability; feasibility goes to the team, viability to the business owner.
4. **Fill the guide.** Copy [`../../templates/interview-guide.md`](../../templates/interview-guide.md) to `drafts/`. Questions ask about a past event ("tell me about the last time you..."), never about the future ("would you use...") or the solution.
5. **Hand it over.** Show the filled guide. Never send an invite or message; COMPANY.md § Write gates.

### B. After the interview

6. **Preserve.** Pull the transcript from the meeting tool in COMPANY.md § Work tools, whichever vendor it names. "The last meeting" on a topic is the one that most recently ended: get the current time, list the most recent meetings in the meeting tool (today first, then earlier days until one matches), then match the topic. Tool is none or not connected: ask the owner to paste the transcript or their notes, once. Copy it verbatim to `source/interviews/`. Tag reliability at the top per `core/rules/discovery.md`.
7. **Digest.** Write `knowledge/users/voc/calls/YYYY-MM-DD-<account>.md` in the digest shape in the guide template (§ Digest). Quotes verbatim with a timestamp, or paraphrase with the speaker named. Label each line Observation or Interpretation.
   - Before the write is done, run `py -3 core/scripts/quote_check.py drafts/<digest>.md --source source/interviews/<file>` on the draft (`python3` on Mac and Linux), or on the written digest with no `--source`. Fix every NOT FOUND (copy the exact words or drop the quote marks) and every PARAPHRASE not marked "paraphrase" on its line, then re-run until it exits 0. Keep the thought whole and its hedges; never join parts of the call with "..."
8. **Index.** Add one row to `knowledge/users/voc/INDEX.md` in the same turn.
9. **Route.** Each point goes to its canonical file: a feature ask to `knowledge/product/features/<slug>.md`, a competitor mention to `knowledge/market/competitors/<name>.md`, a deal signal to `knowledge/gtm/prospects.md`. A promise to the customer and a point about a feature with an open launch watch route as [`/ingest`](../../../.claude/commands/ingest.md) step 5 says: a row in `knowledge/gtm/promises.md`, an Evidence line in the launch file.
   - Link a customer to a feature ask only when the customer, or the account owner reporting them, clearly asks for that capability; a near need stays in the digest

### C. Synthesis

10. **Find patterns.** Read every digest since the last synthesis (`ls knowledge/users/voc/calls/`) and `knowledge/gtm/accounts.md`. When connected, also read the COMPANY.md § Work tools rows Product feedback and roadmap, User research and surveys, and Whiteboards for requests, study results and boards on the same struggle. Group by struggle, not by feature asked for.
    - Which calls count: PERSONAL.md § Cadence settings, the `Calls counted from:` row. `all` (default, or no row): every call. A date: only calls from that day on. Every count names its unit and filter either way
11. **Promote at the bar.** 2+ independent sources: add or update the theme in `knowledge/users/insights.md` with one Evidence row per source and every dissent under Contradictions. Name the population (users, prospects, a segment). Each Evidence row names its account. Write or refresh the theme's Weight line, dated, per § Account weight; the accounts file wins on any mismatch. One source: leave it in the digest as a watch item.
    - Before the write is done, run `py -3 core/scripts/quote_check.py knowledge/users/insights.md` and fix as in step 7; a quote it marks NOT FOUND is never promoted
12. **Update the tree.** In `knowledge/users/opportunities.md`, put each promoted theme under the outcome it moves, as an opportunity (a need, pain or desire, in the user's words). Never put a solution at the opportunity level.
13. **Compare, then test.** For the opportunity the owner picks, list at least 3 solutions. For the lead one, list its riskiest assumptions and the smallest test for each. A test that needs a metric goes to the `metrics` skill § C (Run an experiment).
14. **Report.** New themes, changed themes, opportunities with no evidence left. One line each, bullets per PERSONAL.md § Writing taste, Bare lines; worst gap first. Each theme line ends in its Weight; themes sort by known value, then accounts, then sources.

### D. Weekly touchpoint (optional)

15. Read PERSONAL.md § Cadence settings, the `Weekly customer touchpoint` row. A weekday: when the owner asks for the weekly touchpoint, list interviews held in the week ending on that weekday, digests not yet written, and the outcome with the fewest touchpoints in the last 4 weeks. `none`, or no row: skip § D unless the owner asks. No runner starts it: it runs only when the owner asks.

### E. Hypotheses and the risk scan

Use for "hypothesize", "risk scan", "what could kill this", or after a launch when a number moves and nobody knows why.

16. **Open or refresh.** Load the feature file, `knowledge/strategy.md` § Non-goals, `knowledge/users/insights.md`, decisions that constrain the feature, and the hypothesis file if one exists. New file: copy [`../../../knowledge/users/hypotheses/_TEMPLATE.md`](../../../knowledge/users/hypotheses/_TEMPLATE.md).
17. **Pre-ship: all five areas.** Do users want it, can they use it, can we build it, does it pay off, anything else. An area with nothing yet gets a stub with its open question and first test; never leave it silent.
18. **Post-ship: from the data.** Write the belief that would explain what the numbers or calls show. Came from names that data.
19. **Tag every row.** Each evidence row ends in one source tag, `decisions/_SCHEMA.md` § Source tags. The owner's own read with no signal ("crews will love this") is a belief to test, never evidence: it is the hypothesis or its Came from, tagged `[src: hunch, <owner>, <date>]`, never a row under Evidence. Run the template's count-the-tags check before saving.
20. **Start low.** New hypotheses are open, How sure low. Evidence raises confidence only through later digests and tests.
21. **Index.** Add or update the row in `knowledge/users/hypotheses/INDEX.md` in the same turn.
22. **Report.** Per area: has hypothesis, stub drafted, confirmed or demoted, plus one line on what is missing. Then the 1 to 3 tests worth most, and any non-goal the feature touches.
23. **Promote.** Evidence meets its Moves when line: mark it promoted and run `prioritize` § B to draft the decision for sign-off.

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Prospect calls were read as user signal | Step 11: name the population on every theme |
| One loud account became a theme | Step 11: 2+ independent sources, dissent listed |
| Themes were ranked by how often they came up, so many small accounts outranked a few large ones | § Account weight: sources, accounts and known value per theme |
| A guessed ARR made a theme look bigger | § Account weight: unknown stays unknown, named and counted |
| Garbled transcript names and numbers were quoted as fact | Step 6: reliability tag; low reliability is quote-only |
| Feature requests filled the tree | Step 12: opportunities are struggles; solutions sit under them |
| Interviews asked "would you use it" and got polite yeses | Step 4: past events only |
| Evidence rows had no source and could not be audited | Step 19: count the tags before saving |
| The owner's "crews will love this" was listed under Evidence for it | Step 19: the owner's hunch is the belief to test, never evidence |
| Risk areas nobody thought about stayed blank | Step 17: every area gets an entry or a stub |

## Sources

Teresa Torres, continuous discovery and the opportunity solution tree (producttalk.org); Marty Cagan, the four risks (svpg.com/product-risk-taxonomies); Ravi Mehta, PM competency toolkit, Customer insight area (ravi-mehta.com/toolkit).

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
