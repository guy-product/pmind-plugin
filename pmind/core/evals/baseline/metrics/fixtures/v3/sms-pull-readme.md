# SMS reminder experiment, arms compared

- Date pulled: 2026-12-01
- Asked by: owner
- Definition: no-show rate = jobs marked client not home / jobs with a crew arrival; opt-out rate = clients who replied STOP / clients texted
- Window: 2026-11-03 to 2026-11-30; newest date in the data: 2026-11-30
- Filters: test accounts out (`account_id NOT IN ('acc_900','acc_901')`)
- Answer query: 02-no-show.sql
- Checked by: audit agent, 2026-12-01, pass: joins, window, grain and test filter match the frozen definition; re-runs match

## Files it uses

| File | What it holds |
| --- | --- |
| 01-exposure.sql / .tsv | jobs per arm |
| 02-no-show.sql / .tsv | no-show rate per arm |
| 03-opt-out.sql / .tsv | opt-out rate in the reminder arm |
