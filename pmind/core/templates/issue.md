# Issue

One piece of a PRD, written by [`/tickets`](../../.claude/commands/tickets.md). Wording follows [`core/rules/ticket-writing.md`](../rules/ticket-writing.md). A field COMPANY.md § Write gates says never to add without being asked is left out, not left blank.

```
Title: <what the product does, as a general action: "Save a conflict copy when two offline edits collide">

Why: <the customer problem this piece solves, one line>

Acceptance criteria:
* <a thing an engineer can mark pass or fail>

PRD line: <the What line or user-visible step it serves, quoted, plus the link to knowledge/product/specs/<slug>.md>
Estimate: 
```

- Title: an action in product words, not a code task, no customer name
- Why: from the PRD's Why or Desired outcome, never a new claim
- Acceptance criteria: from the PRD's Success criteria and the What line; nothing the PRD does not say
- PRD line: the exact line; a change to the PRD then shows which issue moves
- Estimate: blank; the team fills it
- Checks: the issue carries its PRD's stress pass and gets no run of its own; `/deslop` (AGENTS.md § De-slop) and `core/scripts/ship.py --kind ticket` check its text. A line the PRD does not hold sends the PRD back to `stress`
