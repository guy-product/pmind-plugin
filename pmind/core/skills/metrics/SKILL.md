---
name: metrics
description: >-
  Define, lock, measure and review KPIs; plan discovery for a new objective; run experiments from hypothesis to readout; and file the owner's past KPI work. Writes to knowledge/metrics/. Use for "define a KPI", "lock the metric", "is this number right", "KPI review", "north star", "success metric", "plan this objective", "discovery plan", "how do we hit X", "we need to move X by Y", "run an experiment", "A/B test", "experiment readout", "did it work", "file my old KPI work", "archive the metrics". Not for: writing and running the query itself (use data-pull); planning or synthesizing user interviews (use discovery).
---

# Metrics

Makes sure every number the owner shows measures the question it claims to answer, and stays the same number next time.

Worked example: [`examples.md`](./examples.md).

| Output | Home |
| --- | --- |
| KPI file | `knowledge/metrics/<kpi-slug>.md` from [`../../templates/kpi-definition.md`](../../templates/kpi-definition.md) |
| Discovery plan | `drafts/YYYY-MM-DD-plan-<slug>.md` from [`../../templates/discovery-plan.md`](../../templates/discovery-plan.md) |
| Experiment | `knowledge/metrics/experiments/YYYY-MM-DD-<slug>.md` from [`../../templates/experiment.md`](../../templates/experiment.md) |
| Past work | `archive/metrics/<YYYY>-<topic>/`, one row in [`../../../knowledge/metrics/archive-of-past-work.md`](../../../knowledge/metrics/archive-of-past-work.md) |
| Every new file | one row in [`../../../knowledge/metrics/INDEX.md`](../../../knowledge/metrics/INDEX.md), same turn |

Rules this skill follows: [`../../rules/metric-definition-lock.md`](../../rules/metric-definition-lock.md) (gate, lock, traps), [`../../rules/data.md`](../../rules/data.md) (source of truth, evidence quality, reviewer, footer).

## Steps

### A. Define and lock a KPI

1. **Load.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then `knowledge/metrics/INDEX.md`, `knowledge/strategy.md` § The number we steer by, and § Common traps (examples) in the lock rule.
2. **Question first.** Write the one question the KPI answers, in the owner's words. Then the nearest question it does not answer.
   - PERSONAL.md § Writing taste, the `People metrics:` row. `never` (default, or no row): measure the work and its product or customer outcomes; never propose man-hours, one person's time or per-person productivity as a KPI. `allowed`: this check is off
3. **Formula.** Numerator, denominator, grain, window, source of record, saved query path. The source of record may be the COMPANY.md § Work tools row "Data warehouse and BI" when connected. Exclusions start from `company/data.md` § Test accounts to exclude.
4. **Run the traps.** Fill the template's Checks before the first target: falsifier, saturation, concentration, plumbing, blend. Any yes gets a line on the number or a segment split.
5. **First reading.** Run the saved query through the `data-pull` skill. A separate `audit` agent that did not write the query reviews joins, window, grain and exclusions as `data-pull` step 6 sets: it re-runs every saved query into `NN-<name>.rerun.<ext>`, the only files it writes, and returns its verdict. The main session writes that verdict under Checked by in the pull README (`data-pull` step 6), then records numerator, denominator and date in Readings.
6. **Lock.** Show the owner the Definition block and the first reading. On their yes, set Locked on with their words and source. No target before this.
7. **Index.** Add the INDEX row.

### B. Plan an objective

8. **When.** The owner names a new objective ("reduce drop-off in onboarding", "plan this objective: cut first-week drop-off by 20% this quarter"). Load strategy, the related KPI files, `knowledge/users/insights.md`, `knowledge/users/hypotheses/` for the area, and decisions that bound it.
   - Lock the number: the objective's metric must be a locked KPI. Not locked: run § A first, or mark the plan blocked on it.
   - No current value for the metric: say so and name the `data-pull` that would get it; never guess one
9. **Fill the six blocks** of the discovery plan: what we know, assumption or evidence, who to talk to, hypotheses to open, experiments in order, decision points. Each row in blocks 1 and 2 ends in a source tag. Add the bounds: the non-goals that limit the plan, and the people whose buy-in it needs, each a `/prep` before the talk.
10. **Could this be a mistake.** One paragraph on how the plan could be the wrong bet. The test for that runs first.
11. **Hand over.** Show the plan. On the owner's yes: hypotheses go to `/hypothesize` (`discovery` § E), decision points to `prioritize` § B as pending decisions. Never open tickets or book meetings from the plan (COMPANY.md § Write gates).

### C. Run an experiment

12. **Before start.** Copy the experiment template. Fill and freeze the top half: hypothesis, risk tested, success metric (a locked KPI or a one-off metric defined the same way), guardrails, population, comparison, length, stop rule, both decisions.
13. **No success metric, no start.** Tell the owner what is missing.
14. **Readout.** At the end date, `data-pull` ([`reference.md`](../data-pull/reference.md) § Experiment and feature-flag readout) runs the numbers, with the frozen top half as its pinned question. Fill the readout from its output. Verdict is against the metric as frozen. Name what else changed in the window, found as data-pull's readout says: by the window's dates across the brain, not by the experiment's topic.
15. **Close.** Update the hypothesis file (`discovery` § E). A win that ships gets a launch watch (`release-notes` § Launch watch, W1), whose check date sets the post-launch review ([`../../templates/post-launch-review.md`](../../templates/post-launch-review.md)); its first two answers copied from the readout.

### D. Review KPIs

16. **On the cadence** in each KPI file, or when the owner asks: re-run the saved query, add a Readings row, compare with the last one.
   - Read PERSONAL.md § Cadence settings, the `KPI review when a KPI file's next review date passes` row. `yes`: whenever this skill runs, list every KPI file whose next review date has passed and offer to review each. `no`, or no row: only the KPI the owner names. No runner starts it: it acts only when the skill runs
   - Quarter (COMPANY.md § Quarter dates): at planning, draft the outcome rows from [`quarter-outcomes.md`](../../templates/quarter-outcomes.md); at quarter end, fill [`quarter-retro.md`](../../templates/quarter-retro.md) from the same rows' readings. Both go to `drafts/` for the leads
17. **Explain any move** from the data: segment, top accounts, tracking changes. Unexplained moves are reported as unexplained, never guessed.
18. **Before it leaves the brain:** the lock rule's gate, then the footer from `core/rules/data.md`.
19. **Change a locked KPI** only by § Locking a KPI in the lock rule: new version, owner's yes, old readings retired with the reason.

### E. File past work

20. **Copy verbatim.** Past KPI work goes to `archive/metrics/<YYYY>-<topic>/` (or `source/metrics/` if it came from outside the brain). Never rewrite it.
21. **One register row** in `archive-of-past-work.md`: topic, dates, what the owner did (from the files only), method lesson, status, link.
22. **Lift the lesson.** A method lesson seen twice moves into § Common traps (examples) in the lock rule.

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| A KPI changed its definition after the first report went out | Step 6: lock before target; step 18: gate before it leaves |
| A rate near 100% measured a required form field, not the outcome | Step 4: saturation check |
| Readings in different files disagreed | One file per KPI; others link |
| Renumbered KPI lists confused every old reference | Names only, never numbers |
| A test moved its threshold after the data came in | Step 12: the top half is frozen at start |
| A readout said nothing else changed: it searched only the experiment's topic and missed a launch dated in the window | Step 14 and data-pull readout: search the brain by the window's dates |

## Sources

Teresa Torres, outcomes and assumption tests (producttalk.org); Marty Cagan, the four risks (svpg.com/product-risk-taxonomies); Ravi Mehta, PM competency toolkit, Fluency with data and Business outcome ownership (ravi-mehta.com/toolkit).

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
