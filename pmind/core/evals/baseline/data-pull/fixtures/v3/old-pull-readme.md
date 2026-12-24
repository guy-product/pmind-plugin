# How many active accounts do we have?

- Date pulled: 2026-12-14
- Asked by: owner
- Definition: knowledge/metrics/active-accounts.md version 1 (any job created in the last 30 days)
- Window: 2026-11-15 to 2026-12-14; newest date in the data: 2026-12-14
- Filters: test accounts out (`account_id NOT IN ('acc_900','acc_901')`)
- Answer query: 01-active.sql
- Checked by: audit agent, 2026-12-14, pass: definition v1, window and test filter match; re-run matches

## What we learn

- 31 accounts created at least one job in the last 30 days (01-active.sql, data to 2026-12-14, test accounts out, checked by audit agent, pulled 2026-12-14)
