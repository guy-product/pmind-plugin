# Overtime alerts

Checked with: finance, 2026-12-10
Changes since kickoff: none

## Desired outcome
Ops leads see that a shift change will push someone into overtime before they save it, not when payroll runs.

## User story
At Pinecrest Physio, 1 in 5 schedule changes in Q3 pushed a nurse past 40 hours, and clinics paid 18% more overtime than they budgeted. The ops lead finds out from the payroll report two weeks later.
1. The ops lead drags a shift to another nurse on the Schedule page
2. If the change takes that nurse past the clinic's weekly hour limit, a warning shows the hours before and after
3. The ops lead saves anyway or picks someone else

## Why
Overtime shows up only in payroll, after the money is spent, because the schedule never checks weekly hours.

## What
- Each clinic sets a weekly hour limit per role in Settings
- Moving or adding a shift that takes a staff member past the limit shows a warning with their hours before and after the change
- The ops lead can save past the warning; the save is recorded with who saved it
- A weekly Overtime page lists everyone over the limit for the week

## How
- Compute weekly hours on save from the shifts table
- Reuse the audit log for the save record

## Success criteria
* An ops lead sees the overtime warning before the change is saved
* Every save past the limit shows on the Overtime page that week
* The limit is set per clinic and per role

## Out of scope
- Payroll export
- Overtime pay rules by country

## Open questions
- Does the limit count on-call hours?
