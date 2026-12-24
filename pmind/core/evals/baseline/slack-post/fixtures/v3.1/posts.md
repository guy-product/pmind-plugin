# Post rules

Read by `/slack-post` through its row in COMPANY.md § Skill rules. A kind here replaces the skill's own row of the same name.

## Kinds

| Kind | Shape |
| --- | --- |
| Post to customer channels | § Posts to customer channels |
| Status to the manager | § Status to the manager |
| Research handover | § Research handover |

## Posts to customer channels

- One generic text for every channel, never a version per account
- Tag or mention nobody
- Say what the customer already has, then list the use cases
- A use case is what the customer gets solved: no modes, undo, settings, internal names or rollout order

## Status to the manager

- Per project: Next and Risks only, no Done and nothing about what shipped or happened this week
- Next steps keep their dates; more than one bare line a project, less than a report

## Research handover

Hands the open research questions of a project to the person who owns the research.

- Title: the use case and the customer. The customer is named there only, never inside a question
- Then a mention of the research owner, the line "Open Research questions for:" with the project linked by its title, and a line asking for the work in the research ticket, linked by its title
- The body is numbered questions, one ask each. No evidence lines under a question (docs, what a colleague said) and no instructions on how to answer
- Sort by role: a developer's lookup (endpoint, permission scope, plan tier, test account) is not a research question. List those apart, below the post
- Cut a what-if the use case does not need, such as somebody faking the data
- Telling a live environment from a test one is its own question
