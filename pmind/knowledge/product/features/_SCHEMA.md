# Feature file format

One file per feature, named `<slug>.md`. It is the hub for the feature: its decision records, its numbers and the evidence behind it. Use the feature names from the product terms file (COMPANY.md § Company).

```markdown
# <Feature name>

## At a glance
- Owner: <the PM>
- Stage: idea | in scoping | in build | rolling out | live | measuring | paused | retired
- Updated: YYYY-MM-DD

## The problem it solves
<!-- The user pain or business gap, in two or three sentences -->

## Who it is for
<!-- Links into knowledge/users/. Name a theme the brain's way, by section: [insights.md](../../users/insights.md) § <theme>, linked or bare. An anchor link, ../../users/insights.md#<theme-anchor>, also counts. Once the Stage is rolling out, live or measuring, core/scripts/fix_shipped.py asks whether those themes can close -->

## What it should move
<!-- The numbers it should change. A value only when a source gives it. -->

## Depends on
<!-- Other teams, systems, partners -->

## Evidence so far
<!-- Links to source/ copies and call digests, each as a source tag -->

## Related files
<!-- Paths start from knowledge/product/features/<slug>.md -->
- Decision records: `../../../decisions/YYYY-MM-DD-<slug>.md`
- Project in the ticket tool: <link>
- PRD: [<slug>](../specs/<slug>.md), stress pass YYYY-MM-DD, sha256 <first 12>[, published <link>][, issues <IDs>]

## Unknowns

## After it ships
<!-- What to measure, on which date, and which result would reopen the decision. Review template: core/templates/post-launch-review.md -->
```
