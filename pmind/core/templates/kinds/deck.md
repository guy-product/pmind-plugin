---
kind: deck
dest: artifact
floor: config
review_from: 400
stress: deck
facts: warn
slides: config
checks_off: [bullet-words, long-bullet]
---

# Kind: deck

A meeting deck, drafted as markdown before it goes to the slides tool: one `## ` heading per slide. `core/scripts/ship.py` reads the front matter above.

- Slide count `config`: config `deck.slides`, from company/deck.md § Deck look, the `Slide count for a meeting deck:` row; outside it is a warn, and none (default) checks nothing
- No word cap on a slide line
- Floor `config`: config `writing.floorPercent`
- Stress kind `deck`: the stress skill is the review

## The markdown deck

Every deck is drafted in this shape first. With no slides connector (COMPANY.md § Work tools, row Slides: none, PowerPoint, Keynote or any tool the brain cannot write), it is the deck: the owner pastes it into the slides tool.

```
---
kind: deck
goes_to: <meeting and reader>
sources: [<files and ticket-tool projects the lines come from>]
---

# <Deck title, period>

## <Slide title>
- <field>: <one plain line>
- <field>: <one plain line>
Notes: <what the owner says on this slide; optional, never shown>

## <Next slide title>
...
```

- The `# ` line is the cover; each `## ` is one slide, in the model deck's order
- A slide line is a `- ` bullet: one field, one line
- `Notes:` lines carry speaker notes; PowerPoint and Keynote take them in the notes pane
- A slide is cited by number and title: "slide 3, Next"
- Pasting: PowerPoint and Keynote take the headings and bullets as an outline (paste into the outline view); Google Slides takes one slide at a time
