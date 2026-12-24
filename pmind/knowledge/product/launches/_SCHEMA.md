# Launch watch format

One file per launch, named `<slug>.md` with the feature file's slug. It holds what the launch should change, the evidence that came in during the watch window, and the verdict at the check. The `release-notes` skill § Launch watch opens it, adds to it and closes it.

The feature file stays the hub: it links here from § After it ships and gets the one-line verdict after the check. The hypothesis file gets the evidence at the check, through `/hypothesize`.

## Rules

1. Should change is copied from the feature file's What it should move section or the PRD success line, with a link to it. Nothing written there: write "nothing written" and ask the owner; never invent a target
2. Every line under Should change, Evidence and Verdict ends in a source tag (`decisions/_SCHEMA.md` § Source tags)
3. Window: 4 weeks from the launch date unless the owner sets another length; the owner's length is marked "set by owner"
4. Evidence lines only grow. A line that turns out wrong gets a new line that says so; the old one stays
5. Verdict yes needs a measured number (`[src: measured, ...]`) or a quoted source file. Mixed or thin evidence is unclear. No way to read the change at all is no (core/templates/post-launch-review.md)
6. A `[src: measured, ...]` Evidence line links its `data-pull` folder, or names the query saved under How to read it before the reading (`release-notes` § Launch watch, W3.1)
7. The post-launch review is drafted in `drafts/`, then moves to `<slug>-review.md` in this folder when the Verdict is written; the Verdict's Review line links it there
8. State holds one value: watching (inside the window), due (check date reached, no review yet), checked (verdict written)

```markdown
# Launch watch: <Feature name>

## Facts
- Feature: [<slug>](../features/<slug>.md)
- Launched: YYYY-MM-DD, <who can get it>  [src: ...]
- Window: YYYY-MM-DD to YYYY-MM-DD, <N> weeks, <default | set by owner>
- Check on: YYYY-MM-DD
- State: watching | due | checked
- Hypotheses: [<slug>](../../users/hypotheses/<slug>.md) | none

## Should change
- <the change, in the words of the line it comes from>  [src: ...]

## How to read it
- Metric: <name and system, with a baseline only when a source gives one>
- Tickets: <the ticket tool query or label>
- Customer mentions: <calls, the customer's chat channel, support>

## Evidence
- YYYY-MM-DD, <for | against | neutral>: <what it shows>  [src: ...]

## Unknowns

## Verdict
<!-- Blank until the check. -->
- Happened: yes | no | unclear, <the reason in one line>  [src: ...]
- Review: [<slug>-review](./<slug>-review.md)
```
