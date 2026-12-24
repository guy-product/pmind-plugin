# KPI: <name>

Copy to `knowledge/metrics/<kpi-slug>.md` and add a row to `knowledge/metrics/INDEX.md` in the same turn. The `metrics` skill § A fills it. Fields marked locked change only through § Changes.

## Definition (locked)

- Question it answers: <one question a person would ask, such as "do new teams reach first value in week 1?">
- What it does not answer: <the nearest question people will think it answers>
- Formula: <numerator> / <denominator>
- Numerator counts: <exactly what, at what grain: user, account, item>
- Denominator counts: <exactly what, same grain>
- Segments reported apart: <populations that behave differently, or none>
- Time window: <rolling 28 days, calendar month, since launch>
- Source of record: <tool and table or report>
- Saved query: [`<path>`](<path>)
- Exclusions: test and internal accounts from `company/data.md` § Test accounts to exclude, plus <others>

## Ownership

- Owner: <role, from COMPANY.md § People and roles>
- Locked on: YYYY-MM-DD, by <owner's word, with source>
- Review cadence: <weekly / per planning period / quarterly>
- Next review: YYYY-MM-DD

## Target

- Baseline: <value> on YYYY-MM-DD, <N> in the denominator
- Target: <value> by YYYY-MM-DD, or "held until <condition>"
- Guardrails: <metrics that must not get worse while this one moves>

## Checks before the first target

- Falsifier: <the result that would show this KPI does not measure the question>
- Saturation: can it reach 100% without the outcome happening? <yes / no, why>
- Concentration: share of the numerator from the top account or the top source: <value>
- Plumbing: does it move when a tracking event or data source changes, with no user change? <yes / no>
- Blend: do the segments differ enough that one blended number hides them? <yes / no>

## Readings

| Date | Value | Numerator | Denominator | Query run | Reviewer | Note |
| --- | --- | --- | --- | --- | --- | --- |

## Changes

| Date | Version | Edit | Why | Owner's word |
| --- | --- | --- | --- | --- |
| YYYY-MM-DD | v1 | Locked | | |

## Retired readings

| Date | Value | Why it is retired |
| --- | --- | --- |
