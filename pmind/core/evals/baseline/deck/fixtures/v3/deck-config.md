# Deck config

Read by the `deck` skill before it builds a deck, and by `stress` for type deck. Fill every `<...>` field; `none` when it does not apply. Never delete a heading; the skills look for them by name.

## Deck look

- Slides theme or master deck: Quillmoor light
- Background: the theme's light background on every slide; the brand colour is an accent only
- Slide count for a meeting deck: 4 to 5

## Kinds

| Kind | Model deck | Structure | Reader | Sources |
| --- | --- | --- | --- | --- |
| Planning-period review | drafts/2026-02-27-review-deck.md | opener, agenda (section titles, dot-separated project names), a "Starting next period" divider plus one slide per new project, an "Ongoing" divider plus one slide per continuing project, a "Finished" divider plus one slide per finished project, Sales pipeline, then "Discussion" | Head of Product and the customer-facing teams | roadmap sheet, Tracker |
| Meeting | none | <slide order> | the meeting's invitees | the invite's agenda points, the owner's words, the Tracker; no detail swept from call notes |
| Customer roadmap | none | <slide order> | all customers, generic, no customer name | roadmap sheet |

- Working folder per deck: none

## Default structure

| Kind | Slides, in order |
| --- | --- |
| Planning-period review | Shipped; Slipped; Next; Asks; Metrics |
| Kickoff | Why; What; Who; Plan; Risks to decide |
| Roadmap | Now; Next; Later; What may change |
| Customer roadmap | Built; Building; Next quarter; Rest of the year |

## Sources

- Roadmap sheet: task/roadmap-sheet.csv (export of the Q1 and Q2 roadmap sheet, tab Plan; a blank cell after a filled one continues it, as a merged cell)
- Ticket-tool initiative or project group the deck covers: Q1 2026
- Other sources: none
- Roadmap sheet is the whole project list: yes
- Counts as started: engineering ticket

## Owned by others

| Section | Owner | Kinds |
| --- | --- | --- |
| Sales pipeline | Dana Lind | Planning-period review |

## Save

- PDF copy: only when asked
- After a PDF save, check its page count matches the deck: yes
