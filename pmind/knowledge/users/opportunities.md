# Opportunity tree

One tree per outcome the team owns. Outcome on top, opportunities under it, solutions under an opportunity, assumption tests under a solution. Written by the `discovery` skill § C.

## Upkeep

- An outcome is a number the team can move, from `knowledge/strategy.md` or `knowledge/metrics/INDEX.md`
- An opportunity is a user need, pain or desire, in the user's words
- A feature name at the opportunity level is a solution in the wrong place: move it down
- Every opportunity links at least one theme in `insights.md` or one call digest
- An opportunity with no evidence row is a hypothesis; mark it so
- Compare at least 3 solutions before picking one
- Test the riskiest assumption of the picked solution, not the whole idea
- Prune: an opportunity nobody raised in 2 quarters moves to § Set aside with its date

## <outcome name>

- Metric: [`<kpi-slug>`](../metrics/<kpi-slug>.md)
- Target: <value by date, or none yet>

### Opportunity: <the struggle, in the user's words>

- Evidence: [<theme>](./insights.md) | [<call>](./voc/calls/YYYY-MM-DD-<account>.md)
- Population: <users, prospects, a segment>
- Size: <how many accounts or users, with source, or unknown>

#### Solution: <idea>

- Riskiest assumption: <one line>, risk area <value / usability / feasibility / viability / other>
- Test: <smallest test>, see [`hypotheses/<feature-slug>.md`](./hypotheses/INDEX.md)
- Result: <open / held / failed, with link>

## Set aside

| Opportunity | Outcome | Set aside on | Why |
| --- | --- | --- | --- |
