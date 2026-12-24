# Accounts

One row per account: who it is and what it is worth. The `discovery` skill reads it to weigh each theme by the accounts behind it; the `prioritize` skill reads that weight as one input. Read only from any CRM; the brain never writes back.

- One home: this file owns tier, value and stage. Open deals and their latest status live in [`prospects.md`](prospects.md); call notes live in `knowledge/users/voc/`
- Fill it one of three ways: by hand; from a CRM export the owner pastes or drops in a local folder (copy it to `source/crm/YYYY-MM-DD-<export>.md` first, then fill rows from the copy); or through the CRM connector picked in `/connect`, the "Customer support and CRM" row of `company/COMPANY.md` § Work tools, read only
- Value: ARR as a number in one currency (`48000`), or a revenue band (`10k-50k`) when that is all the owner has. Not in the source: leave it blank. Never estimate it from seats, plan or size
- Stage: prospect, pilot, customer or churned
- Owner role: the role that owns the account (account executive, customer success), not a person's name
- Source: one tag per row, `decisions/_SCHEMA.md` § Source tags. A CRM read: `[src: measured, <CRM>, YYYY-MM-DD]`. A pasted export: a link to its `source/` copy. The owner's word: `[src: said, <name>, YYYY-MM-DD]`
- Name: the account name as it appears in call digests and insight rows, so a theme's rows match it; add an alias in brackets when sources spell it two ways
- Tier: use the segment names in `knowledge/users/segments.md` when that file exists, else the plan or tier the CRM uses
- No company set (`core/rules/no-company.md`): leave this file empty; nothing reads it

| Account | Tier or segment | Value (ARR) | Stage | Owner role | Source |
| --- | --- | --- | --- | --- | --- |
