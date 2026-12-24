# Hypothesis file: Offline edit conflicts

## File facts

- Feature: [`offline-edits`](../../product/features/offline-edits.md)
- State: open
- Created: 2026-11-05
- Updated: 2026-11-05

## Do users want it

### D1. Teams that edit offline will trust Offline mode again if no edit is ever dropped

- Came from: before launch, from two customer reports
- How sure: medium
- Evidence for it:
  - Ops lead asked to keep both versions rather than merge  [src: Fernhill Studio call](../../../source/interviews/2026-11-03-fernhill-studio.md)
  - Customer said they can no longer trust offline after a lost edit  [src: Larkspur support thread](../../../source/chat/2026-11-05-support-larkspur-sync.md)
- Evidence against it:
  - _(nothing so far)_
- Unknowns:
  - How many spaces hit a collision each week; the client logs it, nobody has counted
- How to test: count conflict copies made per week after launch, and support tickets about lost edits
- Moves when: promote if lost-edit tickets stop for 4 weeks; demote if teams delete conflict copies unread
- State: open
- Closed by: _(open)_

## Can they use it

### U1. People find and understand a conflict copy without help

- Came from: before launch, the owner's own read
- How sure: low
- Evidence for it:
  - _(nothing so far)_
- Evidence against it:
  - _(nothing so far)_
- Unknowns:
  - Does the copy's name tell people what happened?
- How to test: watch 3 users find a conflict copy in a test space
- Moves when: 2 of 3 find it unaided, keep the name; otherwise redesign
- State: open
- Closed by: _(open)_

## Can we build it

Nothing found, watching: the Sync lead sized it at about one cycle for web and desktop  [src: Larkspur support thread](../../../source/chat/2026-11-05-support-larkspur-sync.md)

## Does it pay off

Nothing found, watching: no extra storage cost was raised.

## Anything else

Nothing found, watching.
