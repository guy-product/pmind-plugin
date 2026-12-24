# Offline edit conflicts

## At a glance
- Owner: Kestrin
- Stage: measuring
- Updated: 2026-11-26

## The problem it solves
When two people edit the same note offline, Sync keeps the last write and drops the other before it reaches Version history. The lost work cannot be recovered.

## Who it is for
- Teams that travel or work on poor connections: [insights](../../users/insights.md) § Offline edits get lost when two people edit the same note

## What it should move
- Support tickets about lost offline edits: no baseline counted yet
- Conflict copies made per week: counted from launch, 2026-11-18

## Depends on
- Sync team: conflict copy on web and desktop, then phone

## Evidence so far
- [src: Fernhill Studio call digest](../../users/voc/calls/2026-11-03-fernhill-studio.md)
- [src: Larkspur Tutoring support thread](../../../source/chat/2026-11-05-support-larkspur-sync.md)
- [src: Launch post](../../../source/chat/2026-11-18-launch-conflict-copies.md)

## Related files
- Decision records: [`2026-11-06-offline-edits-keep-both`](../../../decisions/2026-11-06-offline-edits-keep-both.md)
- Hypotheses: [`offline-edits`](../../users/hypotheses/offline-edits.md)
- PRD: [`drafts/2026-11-07-prd-offline-edits.md`](../../../drafts/2026-11-07-prd-offline-edits.md)
- Project in the ticket tool: ACME-P-31

## Unknowns
- Phone ships a cycle after web and desktop; no date set

## After it ships
- 2026-12-16: launch check, [watch](../launches/offline-edits.md); lost-edit tickets and conflict copies per week
