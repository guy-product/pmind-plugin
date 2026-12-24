# Data config

## Connection

- Database: none (no database access from the brain yet; pulls are pasted exports)

## Read-only role

- Role or user: none

## Metric definitions

- Path: knowledge/metrics/

## Test accounts to exclude

| Account | Id | Why it is excluded |
| --- | --- | --- |
| Fernlight Demo | acc_900 | internal demo |
| QA Sandbox | acc_901 | QA |

- Filter form: `AND account_id NOT IN ('acc_900','acc_901')`

## Pull and readout settings

- Reuse a pull up to: 7 days
- Sample-ratio check: 10% off the planned split
