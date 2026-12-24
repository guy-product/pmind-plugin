# Weekly active crews, week ending 2026-12-07

- Date pulled: 2026-12-08
- Asked by: owner
- Definition: knowledge/metrics/weekly-active-crews.md, version 1
- Window: 2026-12-01 to 2026-12-07; newest date in the data: 2026-12-07
- Filters: test accounts out (`account_id NOT IN ('acc_900','acc_901','acc_902')`)
- Answer query: 01-wac.sql
- Checked by: audit agent, 2026-12-08, pass: definition, window and test filter match; re-runs match

## Files it uses

| File | What it holds |
| --- | --- |
| 01-wac.sql / .tsv | weekly active crews, week ending 2026-12-07 |
| 02-prior-week-same-filter.sql / .tsv | week ending 2026-11-30 re-counted with today's test filter (acc_902 out) |
| 03-acc902-prior-week.sql / .tsv | active crews in acc_902 (Fernlight Training), week ending 2026-11-30 |
| 04-by-plan.sql / .tsv | weekly active crews by plan, both weeks, today's test filter |
