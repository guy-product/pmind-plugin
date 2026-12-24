# Analysis stress checks

Read by the `stress` skill, type analysis; the only place these checks live. An analysis is any result shared as numbers: a data pull, a KPI readout, an experiment or flag readout, the story under a dashboard. The reader is the person deciding on the number (COMPANY.md § People and roles, "Reader of").

Rules behind them: [`core/rules/data.md`](../../../rules/data.md) and [`core/rules/metric-definition-lock.md`](../../../rules/metric-definition-lock.md). The pull folder layout comes from the `data-pull` skill.

## Reader checks

1. Every number sourced: each number carries its footer (query or request file, newest date in the data, filters, reviewer, pulled date); a number with no footer fails
2. Denominator and N: each rate names what it divides by, and each rate or difference shows its N; a small N is labeled a watch item, never a result
3. Window and cut: the date window, the as-of date, the time zone and the date cut are stated; a partial last period is named as partial
4. Missing data and outliers: how nulls and missing rows were handled is stated, with how many; any single account, day or event that drives the result is named, with the result without it
5. Cause or correlation: the text says which, per `core/rules/data.md` § How strong the evidence is; cause only from a method that shows it (arms in an experiment), and what else moved in the window (a launch, an outage, a season, a big account) is named
6. One decision line: the reader can say what the number means for the decision; a readout ends on keep, roll back, extend or not enough data, marked as a recommendation

## Fact checks

Run by the fact agent on every number, against the pull folder (`knowledge/data/<date>-<slug>/`) and the KPI file.

1. Query on file: each number reproduces from its saved query or request file and raw output in the pull folder, and the README holds a Checked by verdict from a reviewer that did not write the query; a number from an AI summary or a chart caption fails
2. Definition matches the lock: when `knowledge/metrics/` holds a locked KPI file for the metric, the numerator, denominator and filters match its current version; a different definition is named as such, never quoted as the KPI
3. Test accounts out: every customer number excludes `company/data.md` § Test accounts to exclude, and the filter used is named
4. No join fan-out: the row count of the grain (accounts, users, events) before and after each join is in the pull; a count that grows without a reason in the text fails
5. Same denominator across compared periods: the population rule and the definition version are the same in every period or arm compared; a change between them is stated, or the comparison fails
6. Fair comparison: compared periods are the same length, cover the same weekdays and season, and no partial period stands against a full one; experiment arms sit on the same window and population, and exposure per arm passes a sample-ratio check against the planned split (threshold in company/data.md, default within 10% of the planned split)
7. No survivorship: the base is fixed at the start of the window and still counts those who churned, left or dropped out by the end; a base of only who is left fails

## Verdict

One line at the end of the report, mapped to the run log result (`runs.md` § Line format):

- Ready to share: every check passes. Result `pass`
- Share with caveats: only reader checks 2 to 6 are open, each closed by a caveat line the owner keeps in the text (check 6: by the decision line). Result `holes open <n>` until those lines are in, then `pass` on the new text
- Needs revision: any fact check fails, or reader check 1 fails. Result `holes open <n>`; the number goes back to `data-pull`

## Owner's rulings

Do not flag these.

* <ruling, owner's words, date>

## Proposed, not run until the owner keeps them

None.

## Not checks

* Whether the metric is the right one to steer by: the `metrics` skill owns it
* Chart styling and layout, beyond what changes what a number says
