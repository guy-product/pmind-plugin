# Schema notes

## jobs

- One row per job. Columns: job_id, account_id, crew_id, technician_id, scheduled_date, scheduled_end, completed_at, status (open, done, cancelled), completed_on_time
- completed_on_time is a checkbox the crew ticks on the close form. The close form will not submit until the box is answered, and it defaults to ticked. In the November 2026 export, 97.8% of done jobs have it ticked (source: knowledge/data/2026-12-02-close-form/README.md)
- scheduled_end and completed_at are set by the app (completed_at when the crew taps Done in the Crew App). Both are filled on 99.1% of done jobs
- Harbor Plumbing (acc_114) made 58% of all done jobs in November 2026 (same source)

## crews

- One row per crew. Columns: crew_id, account_id, created_at, archived_at
