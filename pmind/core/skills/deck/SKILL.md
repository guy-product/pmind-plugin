---
name: deck
description: >-
  Build a deck the owner presents (a planning-period review, kickoff, roadmap, all-hands or any meeting deck) by copying the last deck of the same kind slide for slide, or the default structure for a first deck, and filling it from the ticket tool and the roadmap, one plain line per field. Writes a markdown deck the owner pastes into any slides tool, and on the owner's yes writes it to Google Slides. Reads company/deck.md for the theme, the kinds, the default structures, the sources, the sections owned by others and the save rule. Use for "build the deck", "make the review deck", "review deck", "kickoff deck", "all-hands deck", "roadmap deck for customers", "meeting deck", "save the decks as PDF". Not for: checking a deck that already exists (use stress); a post announcing the deck (use slack-post); the roadmap itself (use roadmap).
---

# Deck

Worked example: [`examples.md`](./examples.md).

## Reads first

- [`company/deck.md`](../../../company/deck.md), whole; COMPANY.md § Quarter dates and § Work tools (slides, tickets, spreadsheets)
- This skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file)
- [`core/templates/kinds/deck.md`](../../templates/kinds/deck.md) § The markdown deck, the shape every deck is drafted in

## Steps

1. **Load** the files above. If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).
2. **Pick the kind:** a row in deck.md § Kinds, else in § Default structure. Neither fits: the owner picks between the two closest; never invent a structure.
3. **Find the model**, the first that exists:
   - The newest deck of the kind, in the slides tool, else in `drafts/`
   - The kind's Model deck cell, only when it holds a link, file path or deck id; any other words, `none`, blank or `<...>` is no model, and never search for the deck it describes
   - A first deck: the kind's filled Structure cell (or the rules section it names), else its row in § Default structure, one slide per item in order. No such section: read it from `core/scripts/tests/fixtures/templates/company/deck.md`
   - Keep a model deck's agenda, section order, dividers and slide types. A meeting deck keeps to the slide count in § Deck look: one slide per agenda point, merged to fit
   - Open the working folder from § Kinds for notes and gathered facts
4. **Fill it** from the ticket tool and the roadmap named in deck.md § Sources.
   - Roadmap sheet set: items starting next period come from its next-period column; a merged cell runs until the next filled cell. None: the newest `drafts/<date>-roadmap-<slug>.md`, where NOW above the confidence line is this period and NEXT is next period's themes. Neither: tickets alone, and the report says no roadmap was read
   - `Roadmap sheet is the whole project list: yes`: project lists come from the sheet only and nothing off it gets a slide. `no` (default): add ticket-tool projects with work in the next period, every team, and work the owner names even with no ticket (sourced from tickets and team chat)
   - Listed as starting in the last deck with no real work since: planned and not started, by team. Paused or unstaffed items get no line
   - `Counts as started:` `engineering ticket` (default): the first start on a real engineering ticket; placeholders, design docs, research-only and never-started tickets do not count. `ticket or developer research`: a developer's research or spike counts too
   - Who works on what: the team's plan of record first; tickets and chat only fill a blank cell, and the slide says so
   - An item that finished one milestone shows its next one as its own starting slide
   - Check each ticket-tool fact against team chat; detail stays in the working folder (§ Kinds), the slide gets the general line
   - § Owned by others, Kinds cell `all` (default) or this kind: draft the section once, then leave it to its owner
   - A fact no source gives: `[NEED SPECIFIC: what is missing]`, never a guess
5. **One plain line per field**
   - Feature names over descriptions; no shared sentence template across slides
   - One line type has one size, weight and colour on every slide; restack rather than shrink. A renamed term changes on every slide, title included
   - A picture only when it clearly shows that slide's feature
6. **Write the markdown deck** in the working folder (none set: `drafts/<date>-<kind>-deck.md`), run `core/scripts/ship.py` on it, then [`stress`](../stress/SKILL.md), kind deck, and fix what they find. Slides row is none or a tool with no write connector (PowerPoint, Keynote): this file is the deck. Show it and stop.
7. **Write to Google Slides, only on the owner's yes** (COMPANY.md § Write gates), through the Slides row's connector, tested by `/connect`.
   - Show the slide titles and the target first: a copy of the model deck named `<kind> <period>` as the last one names it (never edit the model), or with no model in Slides a blank deck on the § Deck look theme, one slide per `## `
   - Fill text boxes from each `## ` section and speaker notes from `Notes:`; styling comes from the theme only
   - Move slides one per request, never batched with text edits: one failed move rolls back the batch
   - After setting a link, set its text back to the theme's text colour in the same batch
   - Re-read every slide live; report a mismatch, never force it. After 2 failed writes, stop and tell the owner; the markdown deck is the fallback
   - Report the deck link and record it in the working folder's README, run stress, kind deck, on the live deck, report what changed and stop
8. **PDF** per deck.md § Save, `PDF copy:` `only when asked` (default) or `every deck` once final; never mid-build. A Slides deck exports to PDF; an HTML deck renders one slide per page; leave no other copies beside it. A markdown deck: the owner exports it. Check the page count matches the slides unless its row says `no`.

## Limits

- The last deck of the kind beats any template or better idea
- Nothing reaches a gated system (COMPANY.md § Write gates) without the owner's yes

## Learn and improve

Lessons: the lessons file from § Reads first. Loop: [`../_learn.md`](../_learn.md).
