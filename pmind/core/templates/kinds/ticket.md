---
kind: ticket
dest: ticket
floor: 0
review_from: 400
stress: prd
facts: warn
prd_headers: auto
checks_off: [meta-scan/names]
---

# Kind: ticket

Ticket-tool text: a project description, an issue, a status update. `core/scripts/ship.py` reads the front matter above.

- Dest `ticket`: the bullet marker is config `ticketTool.bulletMarker` (`*` when unset), set from COMPANY.md § Ticket defaults; deslop.py `--dest ticket`
- Floor 0: ticket text is never cut to a word target
- PRD headers: the sections of config `templates.prd`, checked when the draft sets `prd: true` or already holds half of the template's headings (`prd_headers: auto`)
- Stress kind `prd`: the stress skill is the review, so no second review agent and no second de-slop run
- Off: a meta-scan row with group `names`, if your checks.json adds one (the starter library has none); a post or ticket names the people it is for
