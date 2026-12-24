# Stress type notes: deck

Read by the `stress` skill, step 1, on top of its steps.

- Two forms. A slides-tool deck (Google Slides): read it masked, text fields only (slide ids, element ids, text runs); a full read is too large. A markdown deck (`core/templates/kinds/deck.md` § The markdown deck, for PowerPoint, Keynote or no slides tool): read the file; a slide is its `## ` heading, cited by number and title.
- Any deck shown to a reader, including the review deck held once per planning period (period length in COMPANY.md § Quarter dates; none means no recurring deck).
- Skip every section in company/deck.md § Owned by others whose Kinds cell is `all` (the default) or names this deck's kind: drop every hole there (step 5), no fixes, no flags, no sync to the ticket tool.
- Before rewriting a slide line, read its ticket-tool project and the brain notes on it. Rewrite a flagged line in place; never rename the slide or move the content instead.
- Slides-tool deck: re-read the slide live right before each replace, and scope every replace to its slide ids. A replace that changes 0 means the owner edited the slide: re-read and report, never force. Markdown deck: edit the line in the file; a file changed since the read is re-read first.
- Slides-tool deck: after any text growth, render a thumbnail and check for overlap; fix by moving elements, never by cutting facts. Markdown deck: no thumbnail; the layout check is `core/scripts/ship.py` (slide count), and overlap is checked after the owner pastes it.
- One slide type gets one look: a background or style change on one slide of a type (cover, section divider) goes on every slide of that type in the same pass, copied from the model deck's slide of that type (company/deck.md § Kinds).
- A deck line that disagrees with the ticket tool gets one BEFORE and AFTER per item for the owner to approve.
- A deck change that changes a ticket-tool project changes the project in the same turn, to the same scope, and the other way round; each side's write still waits on the owner's yes (step 8).
- Recurring review decks only: after the change table, one line per line you are not sure of (slide, line, why: no source, ticket tool against the owner's word, guessed). Other decks get no doubt list.
