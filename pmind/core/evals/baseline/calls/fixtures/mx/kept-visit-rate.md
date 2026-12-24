# KPI: Kept-visit rate

## Definition (locked)

- Question it answers: do booked vet visits happen?
- What it does not answer: whether pet owners like the reminders
- Formula: visits attended / visits booked
- Numerator counts: visits marked attended, per clinic
- Denominator counts: visits booked for that day, per clinic, cancellations more than 24 hours ahead excluded
- Segments reported apart: multi-site groups, single clinics
- Time window: calendar week
- Source of record: analytics, saved query "kept-visit-weekly"
- Saved query: [`queries/kept-visit-weekly.sql`](./queries/kept-visit-weekly.sql)
- Exclusions: test and internal accounts

## Ownership

- Owner: VP Product
- Locked on: 2026-11-04, by Talia Brooks ("lock it as is", chat 2026-11-04)
- Review cadence: weekly
- Next review: 2027-01-05

## Target

- Baseline: 84.0% on 2026-12-01, 18,420 visits in the denominator
- Target: held until Q1 planning
- Guardrails: SMS opt-out rate

## Readings

| Date | Value | Numerator | Denominator | Query run | Reviewer | Note |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-01 | 84.0% | 15,473 | 18,420 | kept-visit-weekly | audit agent | all clinics |
| 2026-12-01 | 81.2% | 6,140 | 7,562 | kept-visit-weekly | audit agent | Marlow Vet Group only |
