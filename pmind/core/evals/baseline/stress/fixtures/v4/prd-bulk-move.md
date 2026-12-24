# Move many visits at once

Checked with: dispatch support lead, March 10
Changes since kickoff: limit raised to 200 visits, March 14

## Desired outcome

Dispatchers clear a technician's day in one step when plans change.

## User story

1. A technician calls in sick at 7:00
2. The dispatcher selects that technician's visits for the day
3. They move them to other technicians in one action

## Why

When someone is out, dispatchers move each visit by hand, and it takes most of the morning.

41% of accounts move five or more visits in a single day.

"We lose the whole morning to it, every time someone is out," said Renna Holt, operations lead at Castlebrook.

Two of our ten largest customers raised it in their last review.

## What

- Select visits in the day view and move them to another day or technician
- Filter the schedule by technician and by region
- When a move clashes with another visit, the dispatcher sees a warning or the move is blocked
- Customers get a text message for every visit that moves
- One move covers up to 200 visits

## How

Reuse the existing single-visit move, run once per visit.

## Out of scope

- Recurring visits
- Moving visits between workspaces

## Success criteria

- A dispatcher moves 40 visits in under a minute
- A dispatcher moves a month of recurring visits in one action
- Every moved visit shows its new time in the technician's app

## Success metric

Share of visit moves made in bulk, per month.

## Open questions

- How long can a dispatcher undo a move?
