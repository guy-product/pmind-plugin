# Job completion rate

- Question: of the jobs scheduled, how many get done at all?
- Locked: 2026-09-14, the owner: "lock it" [src: said, owner, 2026-09-14]

## Definition

- Numerator: jobs with status done
- Denominator: jobs with a scheduled_date in the window, not cancelled by the client
- Grain: per week, all accounts, test accounts out
- Source: jobs table, saved query knowledge/data/2026-09-12-completion/01-completion.sql

## Readings

| Date | Numerator | Denominator | Value | Source |
| --- | --- | --- | --- | --- |
| 2026-11-30 | 8120 | 8610 | 94.3% | knowledge/data/2026-11-30-completion/ |
