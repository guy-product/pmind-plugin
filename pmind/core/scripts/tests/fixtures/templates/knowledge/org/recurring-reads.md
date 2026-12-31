# Recurring reads

Reads `/load` runs when due: the one list. PERSONAL.md § Cadence settings turns rows on by these names, startup lists the rows due each day, and `/load` § Recurring reads says what each row does. Each row: what it reads, when it is due, the files it writes, its last run.

- Chat mentions is the brain's one chat sweep and its row holds the one sweep date: [`/brief`](../../.claude/commands/brief.md) § Chat sweep, run by `/brief` or alone. Nothing else searches chat for asks of the owner
- Brain prune runs `core/scripts/scores.py prune`: a ranked list of lessons, rules and checks to archive or promote, for the owner to pick from; it moves nothing ([`core/skills/_learn.md`](../../core/skills/_learn.md) § Monthly prune)
- Open-items check runs the [`whats-open`](../../core/skills/whats-open/SKILL.md) skill's verify and close steps (4, 5 and 10) on the waiting list the sweep fills; no chat search, no reply

| Read | Due when | Writes | Last run |
| --- | --- | --- | --- |
| Chat mentions | daily; /brief runs it on days it runs | knowledge/org/waiting-on-owner.md | <YYYY-MM-DD HH:MM> |
| Meeting ingest | daily | source/meetings/, source/interviews/, knowledge/org/meetings/, knowledge/org/stakeholders/, knowledge/users/voc/calls/, knowledge/users/voc/INDEX.md, each point's home per /ingest step 5, knowledge/org/waiting-on-owner.md § Unclear | <YYYY-MM-DD> |
| Open-items check | weekly | knowledge/org/waiting-on-owner.md, knowledge/org/logs/waiting-closed-YYYY-MM.md | <YYYY-MM-DD> |
| Product changes | daily | knowledge/product/changes/, knowledge/product/product-map.md | <YYYY-MM-DD> |
| Release notes | weekly | knowledge/product/release-notes/, knowledge/product/launches/, knowledge/product/features/, knowledge/gtm/promises.md, knowledge/org/waiting-on-owner.md, drafts/YYYY-MM-DD-tell-<account>.md, the Release notes watch file (COMPANY.md § Paths) | <YYYY-MM-DD> |
| Competitor refresh | monthly | knowledge/market/, source/competitors/ | <YYYY-MM-DD> |
| Daily brief | daily, when § Cadence settings says `Daily brief: on`; runner: <none / core/scripts/jobs brief job> | drafts/YYYY-MM-DD-brief.md, drafts/YYYY-MM-DD-prep-<first-last>.md; through Chat mentions, knowledge/org/waiting-on-owner.md | <YYYY-MM-DD HH:MM> |
| Brain prune | monthly | knowledge/org/scores.md, drafts/YYYY-MM-DD-prune.md | <YYYY-MM-DD> |
