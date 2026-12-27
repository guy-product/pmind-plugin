# Stress type notes: prd

Read by the `stress` skill, step 1, on top of its steps.

- Template: [`core/templates/prd.md`](../../../templates/prd.md), or the PRD row in COMPANY.md § Templates. The T checks in `checks/prd.md` run as a second set of rows after the reader checks. Text the owner already sent (a post, a handoff) goes in verbatim, with no template and no T checks.
- Loose mode, for a project built from the owner's own code or prototype, when the owner says so: no owner calls. Read the newest code first (the branch or worktree the owner names; repo in COMPANY.md § Work tools), answer every hole from the code and prototype, and apply each fix with a code cite. Holes the code cannot answer (a target number, a check with another team) stay open, one line each. Then a fresh `audit` agent that did not write the fixes checks each new line against the code (read the remote default branch, name the commit, cite path:line) before anything is shown. A push still needs the owner's yes.
- Batch or subagent runs write holes to the brain, not to chat: one findings file per artifact at `drafts/<date>-<topic>-stress/<id>-<slug>.md`, plus a `README.md` table (artifact, reader, hole count). Run `/deslop` on each file before the run reports done (AGENTS.md § De-slop). The report names any file that did not pass.
- Before drafting any fix: search the ticket tool across every team, never one, for the project name and its short forms, plus every issue inside the project. Build on what is there, in its text and format; never start a parallel draft. Saying "no ticket" names every place searched.
- Open engineering or product questions go in an Open questions section at the end. A task moved there says which step it blocks. When the owner answers one, remove it in the same edit. Propose issues only when the owner asks; use [`/tickets`](../../../../.claude/commands/tickets.md).
- Mark the hole decided in the run log. When COMPANY.md § Paths has a Recommendation log row, also log the call there: date, question, the brain's pick, the owner's pick, match yes or no, the owner's words.
- A `prd` `pass` on a `drafts/` file: `git add` it (`git mv` refuses an untracked file), `git mv` it to `knowledge/product/specs/<slug>.md`, bytes unchanged, and point the feature file's PRD line at it (`knowledge/product/specs/_SCHEMA.md`) (step 8).
- Drop holes about how the team builds something; that is the team's call (step 5).

## Receipt and push, PRD and ticket text

- Issue text cut from a PRD that passed (`/tickets`) carries the PRD's pass: only `/deslop` and `core/scripts/ship.py --kind ticket`. An issue that adds a line the PRD does not hold goes back through the stress test first
- Ticket fields (bullet marker, priority, team, labels): COMPANY.md § Ticket defaults, the bullet marker falling back to PERSONAL.md § Writing taste. A field set nowhere stays unset, never the tool's default or a guess
