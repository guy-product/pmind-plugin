# Ticket and project writing

How tickets and projects get written in the ticket tool named in COMPANY.md § Work tools. Writes need the owner's yes (COMPANY.md § Write gates).

Two shapes, two rule sets:

- Issues and project descriptions that are not PRDs: this file, with [`core/templates/issue.md`](../templates/issue.md) for an issue; [`/tickets`](../../.claude/commands/tickets.md) splits a PRD into issues
- PRDs: [`core/templates/prd.md`](../templates/prd.md) and the T checks in [`core/skills/stress/checks/prd.md`](../skills/stress/checks/prd.md). Where they differ from this file, they win: the specific case goes in User story (T5), the evidence in Why (T8), not under "Some examples:". An agent briefed to draft a PRD gets T2 copied into its brief word for word.

## Tickets state the why

- Every ticket says why it exists: the customer or team problem, in one or two lines
- Plan at project level; tickets are the pieces
- Title the work, never the conversation: no "Reply to X", "Answer X", "Send X the"
- Process or one-off work (no build, no milestones) is an issue, not a project
- Items in an issue are actions a developer can do; turn each piece of feedback into the change it asks for
- A dev ticket holds what the developer needs to build; research findings (timings, test results) stay on the research page, linked
- Changes after the build go in a new issue in the project saying what to change; never rewrite the project text to match

## Projects state success criteria

- Every project has plain success criteria: what is true for the customer when it is done
- Criteria are not metrics. Metrics go in their own section.

## Projects read plain

- A sales rep, an executive or a new hire understands it on first read
- Plain full sentences, not jargon fragments
- Product language: "we", "the customer", the product noun. Team names are fine where they are the path a problem travels. People per COMPANY.md § People and roles, "Name the team, never a person".
- Role after a name per COMPANY.md § People and roles, Role after a name (default no)
- One MVP behavior; leave breadth out
- Statistics in the description per COMPANY.md § Ticket defaults, Statistics in descriptions (default no: counts and ratios live in the measurement files)
- Issues: customer cases stay, as short sub-bullets under "Some examples:", figures stripped unless COMPANY.md § Ticket defaults, Statistics in descriptions, is yes
- Mechanism stays: "every 24 hours", "logged". That is not a statistic
- Say each behavior once. If WHAT, HOW and SUCCESS CRITERIA restate one behavior, keep it where it belongs.
- A de-slop pass meets PERSONAL.md § Tightening strength, Chat and ticket floor (default any cut: a pass that rewords at the same length did not run; 0: it may cut nothing).
- Rewriting a description: redo only the sections asked; leave hand-edited sections verbatim

## No dates, no people, unless asked

- Never add a target date, due date, assignee or lead unless the owner asks. COMPANY.md § Write gates may set this per company.
- A ticket the owner asks for: COMPANY.md § Ticket defaults, the `Assignee on tickets the owner asks for:` row. `none` (default, or no row): no assignee. `the owner`: assign it to the owner
- Issues under a new project: § Ticket defaults, the `Issues under a project:` row. `the brain drafts them` (default, or no row): `/tickets` drafts them. `engineers write them`: the project ships as a description plus milestones, and the brain creates no issues under it
- Never ask the owner to set one. A project with no date is not incomplete.
- Dates and owners the owner set are theirs: read and quote them, never change them

## Milestones name the work

- One line: what the work is and what it is for. No screens, components, states or acceptance lists.
- No milestones unless clearly relevant. Never add or rename milestones the owner did not give.
- Named in the COMPANY.md § Ticket defaults Milestone names style (default "M1: <outcome>"), in time order

## Bullet marker

- Use COMPANY.md § Ticket defaults first; PERSONAL.md is the fallback
- Checkbox rows may come back in the tool's own form; accept it

## PRD de-slop patterns

- Headers verbatim from the template, in the case PERSONAL.md § Writing taste, PRD headers, sets
- Split distinct reasons into separate bullets
- No decorative adjectives; say what the thing does
- Concrete noun over grading: "retries, dedup, dead-letter", not "delivery holds up"
- State the metric; no sentence explaining what kind of metric it is
- Claim only the central scope; do not pad with adjacent capabilities
