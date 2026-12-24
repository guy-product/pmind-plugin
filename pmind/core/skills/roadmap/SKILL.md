---
name: roadmap
description: >-
  Build, review or change a themes-over-features product roadmap (Now, Next, Later) with the Product Roadmaps Relaunched method. Build runs the 8-step sequence and the ROI scorecard; review scores the 14-question health check out of 22; change writes the why, what, when note. Use for "roadmap", "build the roadmap", "review the roadmap", "is our roadmap healthy", "roadmap change", "we need to move X on the roadmap", "now next later", "prioritize the themes". Not for: ranking items inside a theme or a backlog (use prioritize); checking drift from the strategy (use strategy-check); a deck that presents the roadmap, such as a roadmap deck for customers (use deck).
---

# Roadmap skill

A roadmap is the direction the product takes and why, as customer needs over time. Never a dated feature list, a release plan or a promise.

Worked example: [`examples.md`](./examples.md).

| Mode | Ask | Output |
| --- | --- | --- |
| build | "build the roadmap for <product or period>" | `drafts/<date>-roadmap-<slug>.md` from [`core/templates/roadmap.md`](../../templates/roadmap.md) |
| review | "review the roadmap at <path or link>" | Health check score, band, ranked gaps |
| change | "roadmap change: <what moved>" | Why, what, when note (template § 9) |

## Reads first

- This skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file)
- [`core/templates/roadmap.md`](../../templates/roadmap.md), the whole file
- [`knowledge/strategy.md`](../../../knowledge/strategy.md): north-star, priorities, non-goals, tensions
- [`core/rules/prioritization.md`](../../rules/prioritization.md)
- `decisions/INDEX.md` and the decisions it lists for this product
- [`knowledge/users/insights.md`](../../../knowledge/users/insights.md) and `knowledge/users/voc/INDEX.md` for needs
- Market: `knowledge/market/INDEX.md`, only the competitor files a theme touches
- COMPANY.md § Work tools row "Spreadsheets", when connected: the team's roadmap or tracker sheet the owner names

## Build

1. **Inputs and lifecycle.** Place the product: new, growth, expansion, harvesting or end of life.
   - The phase sets the horizon: discovery in months, growth in quarters, maturity in years
   - List the stakeholder rings from COMPANY.md § People and roles: core team, inner, second, outer
2. **The why.** Copy the vision from `strategy.md`.
   - None there: draft one with template § 1, marked `[OWNER TO CONFIRM]`
   - Never write to `strategy.md` (AGENTS.md § Ask vs act)
3. **Objectives.** Under 5, each tagged with one of the 10 business objectives.
   - Each key result uses a metric that `strategy.md` or a decision names
   - No baseline on record: `[NEED SPECIFIC: baseline for <metric>]`
4. **Needs to themes.** Pull needs from insights, VoC and open asks.
   - Write each as "Ensure <result> for <stakeholder>"
   - Turn every proposed feature into a theme by asking why
   - Map each theme to an objective
   - An unmapped theme is reframed, deferred or dropped; the reply says which
5. **Now, Next, Later.** Lay themes on the grid (template § 4).
   - Features only on the nearest, best-validated themes, written as "likely"
   - Set each theme's confidence inside its column band
   - Draw the confidence line in Now
   - Keep the column names NOW, NEXT, LATER: the [`deck`](../deck/SKILL.md) skill reads NOW and NEXT when deck.md has no roadmap sheet
6. **Prioritize.** Pick the method from template § 6 by situation.
   - A list over about 8 items gets the ROI scorecard
   - Show the scored table, then the sequencing notes: dependencies, readiness, promises
   - The score aids the owner's call; the order is the owner's
   - Items inside one theme: rank them with the [`prioritize`](../prioritize/SKILL.md) skill
7. **Buy-in plan.** List who to see 1:1 with the draft before any group meeting, in ring order.
   - Per person: goals, current load, options they want, what they would back
   - Their stakeholder file feeds this, if one exists ([`core/templates/stakeholder.md`](../../templates/stakeholder.md))
   - Aim for alignment, not consensus
8. **Share and refresh.** Write the common core, then one layer per audience the owner names (template § 8).
   - Add the disclaimer
   - Set the refresh date by the horizon: quarterly for a roadmap in quarters
9. **Self-check.** Run the health check (template § 7) on the draft; show the score only when under 18 or asked
10. **Claims check.** Every vision line, objective, metric, need and date points at a brain or `source/` file.
    - Unbacked lines go to a "cut, confirm?" list
11. **De-slop** the draft with `/deslop` (AGENTS.md § De-slop). Then show it
    - Nothing leaves the chat or reaches a gated system (COMPANY.md § Write gates) without the owner's yes

## Review pass

1. Get the roadmap live (doc, slides, ticket-tool view or file). The live copy beats any brain draft
2. Score all 14 questions, 0 to 2, each with the quote or missing piece behind it
3. Add 1 to 11, subtract 12 to 14
4. Report: total out of 22, the band, then the gaps ranked by points lost. One line each.
5. Band 12 to 17: name the one part to fix first
6. Band 11 or less: offer build mode, a rebuild from the inputs
7. Lines the owner or a teammate wrote: flag, never edit (AGENTS.md § Frozen text)

## Change

1. Find what moved and why: the decision file, the source or the owner's words
   - No source: ask; never guess the reason
2. Size it: small (a subtheme or date), broad (a theme pulled forward or dropped), fundamental (strategy changed, vision did not)
3. Name the lever that gave: schedule, scope, people or quality
4. A one-off ask added for a deal: answer the three questions in template § 9 first
5. Write the why, what, when note. Why comes first and names the unchanged vision.
6. Say how far back to rework, from the trigger table in template § 9
7. Log the change as a decision ([`decisions/_SCHEMA.md`](../../../decisions/_SCHEMA.md)) once the owner confirms it

## Limits

- Themes are needs, not outputs. A grid that reads as features with dates fails.
- No ship dates on the roadmap; they live in the release plan
- Every theme ties to an objective; every objective ties to the vision
- Gut, sales asks, analyst views and request counts are inputs, never the ranking
- Compare like with like: theme with theme, feature with feature

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| A scorecard number looked precise and hid a weak strategy | Show the columns, not only the total |
| Owners asked for features with dates | Build the grid; link the dated list in the release plan |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
