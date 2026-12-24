# Decision record: When offline edits collide, keep both versions as a conflict copy; no automatic merge this quarter

## State
decided

## When
2026-11-06

## Background
Two accounts lost offline edits in one week when two people changed the same note. Sync keeps the last write and drops the other before Version history sees it. The choice is a conflict copy now, or a real merge later.

## Choices on the table
1. Conflict copy: keep the losing version as a second note next to the original, and in Version history
2. Automatic merge of both edits, block by block
3. Warn before editing offline, change nothing in Sync

## Chosen
Option 1, web and desktop first, phone the cycle after.

## Reasoning
The customer asked for "keep both", not for a merge. It fits in one cycle; a merge does not.

## Backing evidence
- Customer ask: keep both versions and let the team sort it out  [src: Fernhill Studio call](../source/interviews/2026-11-03-fernhill-studio.md)
- Same loss at a second account, and conflict copy sized at about one cycle  [src: Larkspur support thread](../source/chat/2026-11-05-support-larkspur-sync.md)
- Pattern seen in 2 independent sources  [src: insights](../knowledge/users/insights.md)

## Out of scope
- Automatic merge this quarter; called a much bigger project by the Sync lead  [src: Larkspur support thread](../source/chat/2026-11-05-support-larkspur-sync.md)
- A warning before going offline  [src: hunch, Kestrin, 2026-11-06]

## Reopen if
- Teams delete more than half of conflict copies unopened in the first 4 weeks
- Two or more accounts ask for automatic merge by 2027-01-31

## Still unknown
- How often collisions happen; the client logs them, nobody has counted

## Related files
- Feature: [`offline-edits`](../knowledge/product/features/offline-edits.md)
- Hypotheses: [`offline-edits`](../knowledge/users/hypotheses/offline-edits.md) § D1
