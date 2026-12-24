# Schema notes

What the `data-pull` skill needs to write a correct query without reading the code. Every line names its source: a pull folder under `knowledge/data/`, a code path at a commit, or an engineer's answer with date.

Metric definitions live in `knowledge/metrics/` if it exists, else the file named in [`company/data.md`](../../company/data.md) § Metric definitions. This file never holds a second definition.

## Tables

> One row per table the brain queries. Grain = what one row is.

| Table | Grain | Key columns | Account column | Time column | Size | Source |
| --- | --- | --- | --- | --- | --- | --- |
| <accounts> | one row per customer account | <id> | <id> | <created_at> | <small> | <source> |
| <events> | one row per user action | <id> | <account_id> | <occurred_at, indexed> | <large: always time-bound> | <source> |

## Joins

> How tables connect, and the join that doubles rows if done wrong.

- <events.account_id = accounts.id>: <one to many; count distinct accounts, not rows>

## Gotchas

> Traps that make a fresh query wrong. Each one: what, since when, how to correct, source.

- <a column was NULL before a date; start the series after it>
- <cancelled bookings keep their rows; filter status = active for current counts>
- <a status value that exists in the schema but never occurs>

## Test-account filter

The list and filter form live in [`company/data.md`](../../company/data.md) § Test accounts to exclude. Note here only how each table carries the account id.

## Not reachable

> Data the brain cannot get, so nobody plans a pull on it. One line each with date and why.

- <no-shows per booking: no table holds them, date>
