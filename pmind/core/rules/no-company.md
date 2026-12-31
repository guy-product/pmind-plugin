# No company

The brain runs with no employer: a solo project, between roles, or before the first day.

## Turning it on and off

- On: set `- Name: none` under `## Company` in `company/COMPANY.md`
- Off: fill the company name and the rest of COMPANY.md, or run `py -3 core/scripts/start.py` (`python3` on Mac and Linux)
- The selftest config step passes with only `personal/PERSONAL.md` filled while the name is `none`

## What changes

- Skip every `company/` file at session start; read only `personal/PERSONAL.md`
- Company skills stop at step 1 with one line, "no company set": competitors, prototype, data-pull, deck, release-notes
- `product-map` runs on a repo the owner names; it skips the Code repo row
- Skills that work for one person keep running: deslop, stress on the owner's own drafts, load, save, brain-audit
- Work lives in `knowledge/` areas the owner names (for example a research area: sources, notes, open questions); files the owner keeps outside the brain go in `local/folders.md` ([`local-folders.md`](./local-folders.md))
- No chat, ticket or email write needs a company gate; every send still waits for the owner's yes

## Moving to a company

- Fill COMPANY.md; nothing else changes
- Files from the no-company period stay in their own `knowledge/` area or move to `archive/`; they never mix into the new company's areas
