# CSV export of shift history

Checked with: customer success, 2026-12-15
Changes since kickoff: none

## Desired outcome
Clinic ops leads can hand auditors a full record of shift changes without copying it by hand.

## User story
Northpine Clinics' ops lead needs every shift change for the last year in a spreadsheet for their auditors; today she copies it by hand, which takes a week.

## Why
Auditors ask for a year of shift changes, and the app shows history only one shift at a time.

## What
- An Export button on the Shift history page downloads a CSV of every shift change in the chosen date range
- The ops lead picks a date range of up to 12 months before the export starts
- Each row holds the shift, the staff member, who made the change, the old and new times, and when the change was made
- An export over 50,000 rows is emailed as a download link when ready, instead of downloading at once
- Room bookings are exported in the same file as shift changes
- Web app only in the first release; the mobile app comes later

## How
- Build the export as a background job on the existing reporting service
- Reuse the audit log table; no new tracking

## Success criteria
* An ops lead can export 12 months of shift changes for all sites in one file
* Every change in the audit log for the chosen range appears in the file
* An export over 50,000 rows arrives as an email link within 30 minutes

## Out of scope
- Scheduled recurring exports
- Excel format

## Open questions
- Do we cap exports per day per clinic?
