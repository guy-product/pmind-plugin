# Decision record: invoice export for Harbor Dental

## State
decided

## When
2026-12-14

## Background
Harbor Dental's renewal depends on getting billable visits into their billing tool.

## Choices on the table
1. A CSV of billable visits per week
2. Nothing; they keep re-typing visits

## Chosen
1. A CSV of billable visits per week

## Reasoning
This crosses the non-goal "We do not build billing or invoicing". We override it for this one export: Harbor Dental's renewal (96000 ARR) depends on it, and we build no billing logic, only a CSV of visits their billing tool reads.

## Backing evidence
- Harbor Dental re-types visits into their billing tool each week  [src: harbor-call](../source/meetings/2026-12-05-harbor-call.md)

## Out of scope
- Invoices, payments or any billing logic  [src: strategy](../knowledge/strategy.md)

## Reopen if
A second account asks for invoicing before 2027-06-30.

## Still unknown
- Whether the CSV covers insurance visits

## Related files
- Strategy: `../knowledge/strategy.md` § Non-goals
