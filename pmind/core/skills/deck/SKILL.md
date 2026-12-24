---
name: deck
description: >-
  Build a deck the owner presents (a planning-period review, kickoff, roadmap, all-hands or any meeting deck) by copying the last deck of the same kind slide for slide, or the default structure for a first deck, and filling it from the ticket tool and the roadmap, one plain line per field. Writes a markdown deck the owner pastes into any slides tool, and on the owner's yes writes it to Google Slides. Reads company/deck.md for the theme, the kinds, the default structures, the sources, the sections owned by others and the save rule. Use for "build the deck", "make the review deck", "review deck", "kickoff deck", "all-hands deck", "roadmap deck for customers", "meeting deck", "save the decks as PDF". Not for: checking a deck that already exists (use stress); a post announcing the deck (use slack-post); the roadmap itself (use roadmap).
---

# Deck

A deck says what the team did and what it does next, in the shape the reader already knows from the last one. Nothing on a slide is new in form; only the facts change.

Worked example: [`examples.md`](./examples.md).

## Reads first

- [`company/deck.md`](../../../company/deck.md), the whole file
- This skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file)
- COMPANY.md § Quarter dates, for the period the deck covers
- COMPANY.md § Work tools, for the slides tool and the ticket tool, and the Spreadsheets row when a slide's numbers come from a sheet
- [`core/templates/kinds/deck.md`](../../templates/kinds/deck.md) § The markdown deck, the shape every deck is drafted in

## Steps

1. **Load.** Read `deck.md` and every file in the rules folder from the Skill rules row. A rules line that refines a step applies on top of it. If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).
2. **Pick the kind.** Match the ask to a row in deck.md § Kinds, else to a row in deck.md § Default structure.
   - No row in either fits: ask the owner to pick between the two closest kinds; never invent a structure
   - The row's Structure cell holds the slide order for this kind (or names a rules section that does); a first deck with no model takes its slide order from it. A blank or `<...>` Structure cell: the kind's row in deck.md § Default structure sets the slide order
3. **Find the model.** The first of these that exists is the model:
   - The newest deck of the kind: in the slides tool, else in `drafts/`
   - The kind's Model deck cell in deck.md § Kinds, only when it holds a link, a file path or a deck id. Words such as "the deck from the last review", `none`, a blank or a `<...>` cell count as no model: go on down this list, never search for the deck it describes
   - A first deck, with neither: the kind's filled Structure cell in deck.md § Kinds, else its row in deck.md § Default structure, one slide per item in its order
   - deck.md has no § Default structure (set up before it existed): read that section from the blank template, `core/scripts/tests/fixtures/templates/company/deck.md`
   - A model deck: keep its agenda, section order, dividers and slide types; never re-derive them
   - A meeting deck keeps to the slide count in § Deck look: one slide per agenda point, merge sections to fit
   - Open the working folder from § Kinds for notes and gathered facts
4. **Fill it.** Pull every fact from the ticket tool and the roadmap named in deck.md § Sources.
   - Roadmap sheet set: items starting next period come from its next-period column. Read it with its merged cells: a merged cell runs until the next filled cell
   - Roadmap sheet none: read the newest `drafts/<date>-roadmap-<slug>.md` the roadmap skill wrote. Its NOW column above the confidence line is this period's work; NEXT is next period's themes
   - Neither: the ticket tool alone, and the report says no roadmap was read
   - deck.md § Sources, the `Roadmap sheet is the whole project list:` row says `yes`: every project list (all-hands, roadmap, period start) comes from the roadmap sheet only, and nothing off it gets a slide; skip the next line and the owner-named line below. `no` (default, or no row): go on
   - Add ticket-tool projects with work in the next period, every team; never only the last deck's list
   - Items the last deck listed as starting, with no real work this period: list them as planned and not started, by team. Paused or unstaffed items get no line
   - Real work, and the period an item "started", follow deck.md § Sources, the `Counts as started:` row. `engineering ticket` (default, or no row): the first start on a real engineering ticket; placeholders, design docs, research-only and never-started tickets do not count. `ticket or developer research`: a developer's research or spike work counts as the start too
   - Who works on what comes from the team's plan of record first; the ticket tool and chat only fill a blank cell, and the slide says so
   - An item that finished one milestone shows its next milestone as its own starting slide
   - Work the owner names gets a slide even with no ticket; source it from tickets and team chat
   - Check each ticket-tool fact against team chat; the detail goes in the working folder, the slide gets the general line
   - A section in deck.md § Owned by others whose Kinds cell is `all` (default, or no Kinds column) or names this deck's kind: draft it, then leave it to its owner; no further edits. On any other kind it takes edits
   - A fact no source gives: `[NEED SPECIFIC: what is missing]` on the slide, never a guess
5. **One plain line per field.** Each field on a slide (progress, why, what ships, next) gets one short line a reader takes in at a glance.
   - Feature names over descriptions; no shared sentence template across slides
   - One line type has one size, weight and colour on every slide; restack rather than shrink one
   - A renamed category or term goes to every slide that lists it, title included, in the same pass
   - A picture only when it clearly shows that slide's feature; never a near match
6. **Write the markdown deck** per [`core/templates/kinds/deck.md`](../../templates/kinds/deck.md) § The markdown deck, in the working folder (none set: `drafts/<date>-<kind>-deck.md`).
   - Run `core/scripts/ship.py` on it, then stress, kind deck ([`stress`](../stress/SKILL.md)), and fix what they find
   - Slides row of COMPANY.md § Work tools is none, PowerPoint, Keynote or any tool with no write connector: this file is the deck. Show it and stop; the owner pastes it
7. **Write to Google Slides, only on the owner's yes** (COMPANY.md § Write gates). Needs the Slides connector the Slides row names, tested by `/connect`.
   - Show the slide titles and the target first: a copy of the model deck, or a new deck on the theme in § Deck look
   - Model deck in Slides: copy it through the Drive or Slides connector, named `<kind> <period>`, the period named as the last deck of the kind names it; never edit the model itself
   - No model deck in Slides: create a blank deck on the theme in § Deck look, one slide per `## ` heading
   - Fill each slide's text boxes from its `## ` section; layouts, colours, fonts and logo come from the theme, no hand-set styling
   - Speaker notes from each `Notes:` line
   - Move slides one per request, never batched with text edits: one failed move rolls back the whole batch
   - After setting a link, set the linked text back to the theme's text colour in the same batch
   - Re-read every slide live; only the re-read counts. A slide whose text does not match the markdown deck is reported, not forced
   - After 2 failed writes, stop and tell the owner; the markdown deck stays the fallback
   - Report the deck link and record it in the working folder's README
   - Run stress, kind deck, on the live deck. Report what changed and stop
8. **PDF** per deck.md § Save, the `PDF copy:` row: `only when asked` (default, or no row): on a save ask only; `every deck`: once the deck is final. Never render to PDF mid-build.
   - Slides decks export to PDF; an HTML deck renders one slide per page; leave no other copies beside it
   - A markdown deck has no PDF here: the owner exports it from the tool it was pasted into
   - deck.md § Save, the `After a PDF save, check its page count matches the deck:` row. `yes` (default, or no row): check the PDF's page count matches the slide count before reporting done. `no`: skip

## Limits

- The last deck of the kind is the model; its form beats any template or idea of a better one
- The default structure is for a first deck only; once a deck of the kind exists, it is the model
- Nothing reaches a gated system (COMPANY.md § Write gates) without the owner's yes

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
