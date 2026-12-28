---
name: metrics
description: >-
  Define, lock, measure and review KPIs; plan discovery for a new objective; run experiments from hypothesis to readout; and file the owner's past KPI work. Writes to knowledge/metrics/. Use for "define a KPI", "lock the metric", "is this number right", "KPI review", "north star", "success metric", "plan this objective", "discovery plan", "how do we hit X", "we need to move X by Y", "run an experiment", "A/B test", "experiment readout", "did it work", "file my old KPI work", "archive the metrics". Not for: writing and running the query itself (use data-pull); planning or synthesizing user interviews (use discovery).
---

# Metrics

Worked example: [`examples.md`](./examples.md).

| Output | Home |
| --- | --- |
| KPI file | `knowledge/metrics/<kpi-slug>.md` from [`../../templates/kpi-definition.md`](../../templates/kpi-definition.md) |
| Discovery plan | `drafts/YYYY-MM-DD-plan-<slug>.md` from [`../../templates/discovery-plan.md`](../../templates/discovery-plan.md) |
| Experiment | `knowledge/metrics/experiments/YYYY-MM-DD-<slug>.md` from [`../../templates/experiment.md`](../../templates/experiment.md) |
| Past work | `archive/metrics/<YYYY>-<topic>/`, one row in [`../../../knowledge/metrics/archive-of-past-work.md`](../../../knowledge/metrics/archive-of-past-work.md) |
| Every new file | one row in [`../../../knowledge/metrics/INDEX.md`](../../../knowledge/metrics/INDEX.md), same turn |

Read first: [`../../rules/metric-definition-lock.md`](../../rules/metric-definition-lock.md), [`../../rules/data.md`](../../rules/data.md).

## Steps

### A. Define and lock a KPI

1. **Load.** This skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), `knowledge/metrics/INDEX.md`, and `knowledge/strategy.md` § The number we steer by.
2. **Question first:** the one question the KPI answers, in the owner's words, then the nearest question it does not.
   - PERSONAL.md § Writing taste, `People metrics:` `never` (default, or no row): never propose man-hours, one person's time or per-person productivity; measure the work and its product or customer outcomes. `allowed`: check off
3. **Formula:** numerator, denominator, grain, window, source of record (COMPANY.md § Work tools "Data warehouse and BI" when connected), saved query path. Exclusions start from `company/data.md` § Test accounts to exclude.
4. **Run the traps:** fill the template's Checks. Any yes gets a line on the number or a segment split.
5. **First reading** through the `data-pull` skill, reviewed as its step 6 sets by an `audit` agent that did not write the query. The main session writes the verdict under Checked by in the pull README, then the reading in Readings.
6. **Lock.** Show the Definition block and first reading. On the owner's yes, set Locked on with their words and source. No target before this.
7. **Index.** Add the INDEX row.

### B. Plan an objective

8. **Load** strategy, the related KPI files, `knowledge/users/insights.md`, `knowledge/users/hypotheses/` for the area, and decisions that bound it. The metric must be a locked KPI: else § A first, or mark the plan blocked. No current value: say so and name the `data-pull` that would get it; never guess one.
9. **Fill the plan template's six blocks.** Each row in blocks 1 and 2 ends in a source tag. Bounds: its non-goals, and the people whose buy-in it needs, each a `/prep` first.
10. **Could this be a mistake:** one paragraph on how the plan is the wrong bet; its test runs first.
11. **Hand over.** On the owner's yes, hypotheses go to `/hypothesize` (`discovery` § E), decision points to `prioritize` § B as pending decisions. Never open tickets or book meetings (COMPANY.md § Write gates).

### C. Run an experiment

12. **Before start,** fill and freeze the template's top half. Success metric: a locked KPI or a one-off defined the same way.
13. **No success metric, no start.** Tell the owner what is missing.
14. **Readout.** At the end date, `data-pull` ([`reference.md`](../data-pull/reference.md) § Experiment and feature-flag readout) runs the numbers, the frozen top half as its pinned question. Fill the readout from its output. Verdict against the metric as frozen. Name what else changed in the window: search the brain by its dates, not the experiment's topic.
15. **Close.** Update the hypothesis file (`discovery` § E). A win that ships gets a launch watch (`release-notes` § Launch watch, W1), whose check date sets the post-launch review ([`../../templates/post-launch-review.md`](../../templates/post-launch-review.md)), first and third answers copied from the readout (verdict, measurement).

### D. Review KPIs

16. **On each KPI file's cadence,** or when asked: re-run the saved query, add a Readings row, compare.
   - PERSONAL.md § Cadence settings, `KPI review when a KPI file's next review date passes`: `yes`: whenever this skill runs, list every KPI file past that date and offer to review each. `no`, or no row: only the KPI the owner names
   - Quarter (COMPANY.md § Quarter dates): at planning, draft the outcome rows from [`quarter-outcomes.md`](../../templates/quarter-outcomes.md); at quarter end, fill [`quarter-retro.md`](../../templates/quarter-retro.md) from the same rows' readings. Both go to `drafts/` for the leads
17. **Explain any move** from the data: segment, top accounts, tracking changes. The rest is reported as unexplained, never guessed.
18. **Before it leaves the brain:** the lock rule's gate, then the footer from `core/rules/data.md`.
19. **Change a locked KPI** only by § Locking a KPI in the lock rule: new version, owner's yes, old readings retired with the reason.

### E. File past work

20. **Copy verbatim** to `archive/metrics/<YYYY>-<topic>/` (`source/metrics/` if from outside the brain).
21. **One register row** in `archive-of-past-work.md`: topic, dates, what the owner did (from the files only), method lesson, status, link.
22. **Lift the lesson:** seen twice, it moves into § Common traps (examples) in the lock rule.

## Sources

Teresa Torres (producttalk.org), Marty Cagan (svpg.com/product-risk-taxonomies), Ravi Mehta (ravi-mehta.com/toolkit).

## Learn and improve

Lessons: the lessons file from step 1. Loop: [`../_learn.md`](../_learn.md).
