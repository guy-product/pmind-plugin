# Accounts

One row per account: who it is and what it is worth. The `discovery` skill reads it to weigh each theme by the accounts behind it; the `prioritize` skill reads that weight as one input. Read only from any CRM; the brain never writes back.

<!-- Example: filled for the fictional company Acme Notes. Every name and number here is made up. Rules for each column: knowledge/gtm/accounts.md in the engine. -->

| Account | Tier or segment | Value (ARR) | Stage | Owner role | Source |
| --- | --- | --- | --- | --- | --- |
| Fernhill Studio | Team | 9600 | customer | customer success | [src: crm-export-2026-11-20](../../source/crm/2026-11-20-accounts-export.md) |
| Larkspur Tutoring | Starter | | customer | customer success | [src: support-larkspur-sync](../../source/chat/2026-11-05-support-larkspur-sync.md) |
| Tidewell Clinic | Business | | prospect | account executive | [src: crm-export-2026-11-20](../../source/crm/2026-11-20-accounts-export.md) |

- Larkspur Tutoring is not in the CRM export; its tier and stage come from the support thread, and its value stays blank
