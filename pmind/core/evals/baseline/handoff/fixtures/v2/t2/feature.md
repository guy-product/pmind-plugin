# Bulk shift import

- Stage: in pilot
- Updated: 2026-12-16

## What it does
An ops lead uploads a CSV of shifts; the app creates every valid row and lists the rows it skipped, with the reason, in an error report.

## Limits
- 2,000 rows per file
- A row that overlaps a shift the staff member already has is skipped, never merged
- A row naming a staff member the clinic does not have is skipped

## Related files
- Checklist: [drafts/2026-12-18-bulk-import-checklist.md](../../../drafts/2026-12-18-bulk-import-checklist.md)
