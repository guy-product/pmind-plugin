# Data config

Read by any data pull before any query.

> Never put a password, token or key in this file.

## Connection

- Database: SQLite, a nightly read-only copy of production at data/fernlight.db
- Client: Python 3's built-in sqlite3 module (`py -3` on Windows, `python3` elsewhere)
- How to connect: `sqlite3.connect("file:data/fernlight.db?mode=ro", uri=True)` from the brain's root folder
- Where the secret comes from: none, a local file
- Network: none
- Which machine can reach it: any
- Replica or primary: read-only copy; keep queries time-bounded on jobs

## Read-only role

- Role or user: the file opened with mode=ro
- Guard: mode=ro refuses every write

## Schema notes

- Path: [`knowledge/data/schema-notes.md`](../knowledge/data/schema-notes.md)

## Metric definitions

- Path: knowledge/metrics/
- Owner of the definitions: product

## Test accounts to exclude

| Account | Id | Why it is excluded |
| --- | --- | --- |
| Fernlight Demo | acc_900 | internal demo |
| QA Sandbox | acc_901 | QA |

- Filter form: `AND account_id NOT IN ('acc_900','acc_901')` on the table's own account_id column
- Also exclude: none
- Environment filter: none

## Pull and readout settings

- Reuse a pull up to: 7 days
- Sample-ratio check: 10% off the planned split
