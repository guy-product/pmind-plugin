# Launch watch: Offline edit conflicts

## Facts
- Feature: [offline-edits](../features/offline-edits.md)
- Launched: 2026-11-18, every space on web and desktop; phone next cycle  [src: Launch post](../../../source/chat/2026-11-18-launch-conflict-copies.md)
- Window: 2026-11-18 to 2026-12-16, 4 weeks, default
- Check on: 2026-12-16
- State: watching
- Hypotheses: [offline-edits](../../users/hypotheses/offline-edits.md)

## Should change
- Support tickets about lost offline edits: no baseline counted yet  [src: feature file § What it should move](../features/offline-edits.md#what-it-should-move)
- "promote if lost-edit tickets stop for 4 weeks"  [src: hypothesis D1, Moves when](../../users/hypotheses/offline-edits.md#d1-teams-that-edit-offline-will-trust-offline-mode-again-if-no-edit-is-ever-dropped)
- Amount of conflict copies made across all spaces, per week  [src: PRD § Success metric](../../../drafts/2026-11-07-prd-offline-edits.md#success-metric)

## How to read it
- Metric: conflict copies made per week, Sync dashboard, counted from 2026-11-18
- Saved query: Sync dashboard, chart "conflict copies", all spaces, weekly, from 2026-11-18; test-space filter: none named on this chart
- Tickets: support tickets labelled lost-edit in the ticket tool, created in the window
- Customer mentions: #support-escalations, customer calls, Velloe's account notes

## Evidence
- 2026-11-25, neutral: 41 conflict copies made in the first week  [src: measured, Sync dashboard, 2026-11-25], saved query under How to read it
- 2026-11-26, for: Larkspur Tutoring found a conflict copy after a collision, "nothing lost"  [src: Larkspur support thread](../../../source/chat/2026-11-26-support-larkspur-conflict-copy.md)
- 2026-11-26, against: Larkspur noticed the copy only because a tutor went looking; they ask for a sign on the note  [src: Larkspur support thread](../../../source/chat/2026-11-26-support-larkspur-conflict-copy.md)

## Unknowns
- No baseline of lost-edit tickets before launch; the feature file says none was counted. Count the 4 weeks before 2026-11-18 at the check.
- Phone has no date; a collision on phone still drops an edit until it ships

## Verdict
<!-- Blank until the check on 2026-12-16. -->
