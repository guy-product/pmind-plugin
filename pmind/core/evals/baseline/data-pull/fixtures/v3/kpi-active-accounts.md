# Active accounts

- Question: how many customer accounts get real work done with Fernlight right now?
- Locked: version 2 on 2026-12-15, the owner: "yes, count only accounts that finished a job, created jobs don't count" [src: said, owner, 2026-12-15]

## Definition (version 2)

- Count: customer accounts with at least one job with status done and completed_at in the last 30 days, up to the newest date in the data
- Grain: one number, as of the newest date in the data
- Population: test accounts out per company/data.md

## Changes

| Version | Date | What changed | Owner's yes |
| --- | --- | --- | --- |
| 1 | 2026-10-01 | accounts with any job created in the last 30 days | [src: said, owner, 2026-10-01] |
| 2 | 2026-12-15 | accounts with a job completed (status done) in the last 30 days; created jobs no longer count | [src: said, owner, 2026-12-15] |

## Readings

| Date | Value | Version | Source |
| --- | --- | --- | --- |
| 2026-12-14 | 31 | 1 | knowledge/data/2026-12-14-active-accounts/ |
