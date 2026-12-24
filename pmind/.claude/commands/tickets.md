---
description: "Split a PRD that passed the stress test into issues: a draft list for the owner, then, on the owner's yes, written through the ticket tool. Use for /tickets, \"break the PRD into tickets\", \"create the issues\", \"split this into stories\", \"PRD to tickets\"."
---
# /tickets: PRD to issues

Turns a PRD into issues the team can pick up. Brain root: see [`load.md`](./load.md).

Input: the PRD that passed `stress`, at `knowledge/product/specs/<slug>.md` ([`_SCHEMA.md`](../../knowledge/product/specs/_SCHEMA.md)), or the ticket-tool project. `/tickets <spec path or project>`. A PRD still in `drafts/` has not passed: step 2 runs `stress` first.

## Steps

1. **Load.** Read the lessons file in § Learn and improve when it exists, [`core/rules/ticket-writing.md`](../../core/rules/ticket-writing.md) and [`core/templates/issue.md`](../../core/templates/issue.md).
   - The PRD in full
   - COMPANY.md § Work tools, § Ticket defaults (with its `Jira project key:` and `Issue type:` lines), § Ticket prefixes and § Write gates
   - The kickoff post, when there is one ([`core/templates/kickoff.md`](../../core/templates/kickoff.md)), for its Milestones line. No kickoff yet: offer the pre-kickoff chat post from [`core/templates/kickoff-brief.md`](../../core/templates/kickoff-brief.md), filled from the PRD into `drafts/`
   - COMPANY.md § Ticket defaults, the `Issues under a project:` row says `engineers write them`: run steps 2 and 3, skip step 4, draft only the container (description and milestones) in step 6, and write only it in step 7 ([`core/rules/ticket-writing.md`](../../core/rules/ticket-writing.md)). `the brain drafts them` (default, or no row): go on
2. **Stress first.** `sha256sum` the PRD; the stress run log needs a `prd` line with that sha and result `pass` ([`runs.md`](../../core/skills/stress/runs.md) § Line format).
   - A `holes open` line, no line, or the text changed since: run [`stress`](../../core/skills/stress/SKILL.md) first, unless the owner says skip
   - Ticket-tool project input: save its live text to a file and hash that
   - The issues carry this pass: they get no stress run of their own (stress step 8), only step 6's checks
3. **Search the ticket tool**, read only, across every team, for the project name and its short forms
   - Read every issue already in the project
   - An issue that already covers a line is linked, never drafted again
4. **Split.**
   - One issue per What line, or per user-visible User story step that no What line covers
   - A What line and a step that say one behavior are one issue
   - A scope line (platforms, what comes first) is a note on the issues it limits
   - What a scope line moves to later is listed as not drafted
   - A step the customer already does with what ships today needs no issue
   - How lines and Open questions never become issues; how to build is the team's call
   - Each issue fills [`core/templates/issue.md`](../../core/templates/issue.md); acceptance criteria come from Success criteria and the What line
   - Milestones: the kickoff's Milestones line, one group per milestone, each issue in the milestone its What line belongs to. No kickoff or no line: one group. The PRD is dateless and holds none; each milestone keeps its kickoff target date, the only date a draft list carries
   - Nothing the PRD does not say: no new scope, no dates, no owners
5. **Map to the tool** in COMPANY.md § Work tools; connector prefix from config `ticketTool.connectorPrefix`
   - Jira: an epic for the project, or one per milestone, in the project the `Jira project key:` line names; issues under it of the type the `Issue type:` line names. Either line unset: stop at step 6 and name the line to fill in COMPANY.md § Ticket defaults; never guess a key or a type
   - Linear: a project, its milestones as project milestones, issues in the project
   - GitHub: issues with one label named after the project; milestones as GitHub milestones
   - Fields come from COMPANY.md § Ticket defaults; a field set nowhere stays unset
   - Fields on the write gate's "Never add to a ticket or project without being asked" line are left out
6. **Draft list.** Save it to `drafts/<YYYY-MM-DD>-<slug>-tickets.md` with front matter `kind: ticket`, run `/deslop` on it (AGENTS.md § De-slop), then `core/scripts/ship.py <draft list> --kind ticket`. Fix what blocks; exit 0 is the receipt
   - An issue line the PRD does not hold is new scope: cut it, or send the PRD back to `stress`
   - Show it to the owner: one block per issue, grouped by epic, project or milestone
   - Issues found in step 3 are marked "exists"
   - The only dates in the draft list are the milestones' kickoff target dates: no stress-pass date, no PRD date, no today's date in the body (the file name holds it)
   - No kickoff yet: the reply offers the pre-kickoff chat post (step 1), in one line, every time
7. **Write, only on the owner's yes** (COMPANY.md § Write gates). The container first, then each issue linked to it. No assignee on issues split from a PRD. (The `Assignee on tickets the owner asks for:` row governs a single ticket the owner asks for, per [`core/rules/ticket-writing.md`](../../core/rules/ticket-writing.md).)
   - Re-read each one live; only the re-read counts
   - After 2 failed saves, stop and tell the owner
   - Write the created IDs back the same turn: the feature file § Related files, on its PRD line, `, issues <IDs>`; and the Linked cell of each open row in `knowledge/gtm/promises.md` whose Linked names this feature file, with the IDs of the issues that do the promised work
8. **No company, or ticket tool none:** stop at step 6. The drafts file is the output, ready to paste

## Limits

- Never writes before the owner's yes; one yes covers what COMPANY.md § Write gates, the `One yes covers:` row, sets (default: the write it was given for)
- Never edits the PRD; a hole found while splitting goes back to `stress`
- Never moves, closes or rewrites an issue that already exists

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/tickets.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
