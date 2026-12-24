# Data config

## Connection

- Database: none (pulls are run by the data team and dropped in knowledge/data/)

## Read-only role

- Role or user: none

## Metric definitions

- Path: knowledge/metrics/

## Test accounts to exclude

| Account | Id | Why it is excluded |
| --- | --- | --- |
| Fernlight Demo | acc_900 | internal demo |
| QA Sandbox | acc_901 | QA |
| Fernlight Training | acc_902 | internal training account for new support staff; added to this list 2026-12-01 |

- Filter form: `AND account_id NOT IN ('acc_900','acc_901','acc_902')`
