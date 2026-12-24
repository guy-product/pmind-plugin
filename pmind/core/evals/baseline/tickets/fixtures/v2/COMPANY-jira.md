# Company config

Read at the start of every session, after AGENTS.md. Fill every `<...>` field. Leave a field as `none` when it does not apply; never delete a heading, skills look for them by name.

## Company

- Name: Tallyfield
- Product, one line: shift scheduling for outpatient clinics
- Customers: clinic operations leads buy it; front-desk staff and nurses use it
- Stage and size: Series A, 60 people
- Product terms file: [`product-terms.md`](./product-terms.md)
- Feature names come from: the app's navigation

## People and roles

| Name | Role | Reader of |
| --- | --- | --- |
| Lior Ben-Ami | VP Product, the owner's manager | planning-period review deck |
| Dana Okafor | engineering lead, Scheduling team | PRDs for Scheduling |
| Noa Feld | design lead | design handovers |
| Ravi Menon | head of sales | weekly changelog |

- Teams, in display order: Scheduling, Platform
- Name the team, never a person, in anything shared outside the owner: no

## Work tools

| Domain | Tool | Notes |
| --- | --- | --- |
| Tickets and projects | Jira | connector not set up yet |
| Team chat | none | |
| Meeting transcripts | none (paste transcripts) | |
| Product analytics | none | |
| Docs and specs | this brain, `knowledge/` | |
| Slides | none | |
| Calendar | none | |
| Code repo | none | |
| Production database | none | |

## Channels

| Purpose | Channel |
| --- | --- |
| Product launches and updates | <#channel> |
| Raw list of merged changes | <#channel / none> |
| Customer-reported bugs | <#channel / none> |
| Competitor news | <#channel / none> |

- Changelog scope: features-and-integrations

## Ticket prefixes

- Projects: none
- Issues by team: TF-

## Ticket defaults

- Bullet marker: -
- Priority on new tickets: none
- Team: Scheduling
- Labels: none
- Jira project key: <KEY>
- Issue type: <Story / Task>
- Assignee on tickets the owner asks for: none
- Issues under a project: the brain drafts them

## Quarter dates

| Quarter | Starts | Ends |
| --- | --- | --- |
| <Q1> | <YYYY-MM-DD> | <YYYY-MM-DD> |
| <Q2> | <YYYY-MM-DD> | <YYYY-MM-DD> |
| <Q3> | <YYYY-MM-DD> | <YYYY-MM-DD> |
| <Q4> | <YYYY-MM-DD> | <YYYY-MM-DD> |

- Quarters: calendar
- Planning period length: 2 weeks

## Write gates

- Needs a yes before any write: ticket tool, team chat, shared docs
- Never write at all: none
- Never add to a ticket or project without being asked: dates (from the engine default, which also bars assignees; the Assignee row in § Ticket defaults lets a ticket the owner asks for name the owner)
- Writes without asking: none
- One yes covers: that piece of work

## Test or internal accounts

- Test accounts to exclude from metrics: [company/data.md § Test accounts to exclude](./data.md)

## Competitor tiers

- Tier 1, direct: we meet them in deals
- Tier 2, close: same buyer, different origin, or new entrants
- Tier 3, adjacent: almost always unimportant
- A Tier 3 signal alone never drives a product idea
- Tier 1 names: Rotaplan
- Tier 2 names: <competitor, competitor / none>

## Source order

- Order: default
- Live sources: copy

## Skill rules

| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |
| --- | --- | --- | --- | --- | --- |
| <skill> | <kind / none> | <folder / none> | <path / blank> | <path / blank> | <path / blank> |

## Paths

| What | Default | Path here |
| --- | --- | --- |
| Competitor gaps passes | `knowledge/market/competitor-gaps-YYYY-MM-DD.md` | <path / default> |
| <what the file holds> | <default path> | <path in this brain> |

## Repos

| What | Paths | Notes |
| --- | --- | --- |
| Shared | <`path`, `path` / none> | |
| History | <`path` / none> | |
| Read only | <`path` / none> | |
| Push locked | <`path` / none> | |
| Code staging | <`path` / none> | |
| Prototype folders | <`/fragment/` / none> | |
| Prototype source | <`/fragment/` / none> | |

## Generated files

| Id | File | Repo | Written by | Hand edit |
| --- | --- | --- | --- | --- |
| <done-log> | <`knowledge/org/done-log.md`> | <`brain folder name`> | <`script path`> | <deny / warn> |

## Locks

| Id | Tool or command | Answer | Rule | Quote |
| --- | --- | --- | --- | --- |
| <id> | <tool `^regex$`> | <deny / ask / warn> | <core/rules/file.md § Section> | <"the rule's words"> |

## Skill triggers

| Skill | Extra trigger words |
| --- | --- |
| <skill> | <"word", "word"> |

## Templates

| Template | Path |
| --- | --- |
| PRD | <path / core/templates/prd.md> |
| Product update | <path / core/templates/product-update.md> |

## Check settings

| Check | Setting | Value |
| --- | --- | --- |
| <check id> | <Rule / setting name> | <`file.md § Section` / `value`, `value`> |
