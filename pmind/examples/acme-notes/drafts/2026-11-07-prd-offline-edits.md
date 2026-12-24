# Offline edit conflicts

## DESIRED OUTCOME
No one loses work they did offline, even when someone else changed the same note.

## USER STORY
1. Two designers at an agency edit the same project brief offline
2. Both come back online
3. The note keeps one version and a conflict copy holds the other, side by side in the space
4. Both versions show in Version history
5. The team merges them by hand and deletes the copy

## WHY
* Two accounts lost offline edits in one week: a call on 2026-11-03, a support thread on 2026-11-05
* Sync keeps the last write and drops the other edit before Version history sees it
* The dropped edit cannot be recovered: Version history exists today but never receives it
* Decision: [keep both](../decisions/2026-11-06-offline-edits-keep-both.md)

## WHAT
* When two offline edits to the same note collide, save the second as a conflict copy next to the note
* Name the copy "<note title> (conflict copy, <name of the person who edited>)"
* Show both versions in Version history
* Web and desktop first; phone in the next cycle

## HOW
* Keep the edit that loses the collision instead of dropping it
* Write it as a new note in the same space
* Version history records both

## SUCCESS CRITERIA
* An edit made offline is never lost when another person edits the same note
* Both versions of a collided note appear in Version history
* A conflict copy sits in the same space as its note, named after the person who made it

## SUCCESS METRIC
Amount of conflict copies made across all spaces, per week.

## OPEN QUESTIONS
* Does a conflict copy count toward the space's note limit on the Starter plan?
