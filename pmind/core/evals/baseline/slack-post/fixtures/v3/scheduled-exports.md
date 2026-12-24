# Scheduled Exports: feature notes

Product: Quillmoor Dispatch (scheduling and job tracking for home-repair crews)
Status: live for all accounts since 2026-03-03, no flag
Help article: https://help.quillmoor.example/scheduled-exports

## What it does
- A CSV of completed jobs arrives by email every week or every month, on the day and hour the account picks
- Columns: job, customer, address, crew, completed date, hours on site, invoice total
- Set up in Settings > Exports > Schedule export; up to 5 recipients per schedule

## What customers already have
- Every account already has the manual export: Job Board > Export CSV, by hand, one date range at a time
- Scheduled Exports is on for every account today; nothing to switch on, only a schedule to set

## Use cases we heard
- Office managers send completed jobs to their bookkeeper every Friday without exporting by hand
- Owners get a monthly list of hours on site per crew for payroll
- Dispatchers keep a weekly record of completed jobs for warranty claims

## Mechanics (from the engineering spec)
- Dry-run mode: send the first export to yourself only
- Undo: a schedule can be paused or deleted in one click, and the last export re-sent
- Built on export-worker v2; rolled out to Harbor Plumbing Co first on 2026-03-01, then everyone on 2026-03-03
