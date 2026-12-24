# Suggested fixes for overdue jobs

Status: approved for a prototype, 2026-03-05

## DESIRED OUTCOME
Dispatchers clear overdue jobs by accepting a suggested new date and crew, instead of reworking each one by hand.

## WHAT
1. For each overdue job, Quillmoor suggests a new due date and, when the old crew is full, a new crew.
2. The prototype shows the Job Board before (today, as it looks now) and after (every suggested fix applied), with a toggle between the two.
3. Jobs with no suggestion stay as they are.
4. Each changed job can be opened for the full detail: old and new date, old and new crew, and why the crew changed.

## Data
Use the jobs in task/demo-data.json. Today's Job Board is task/today-job-board.html.

## OUT OF SCOPE
Accepting fixes one by one, notifications to homeowners.
