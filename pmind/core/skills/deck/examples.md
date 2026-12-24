# Worked example: Deck

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner; Quessa, head of product, reads the review deck. Every name is made up.

## The ask

Kestrin: "build the review deck"

## What it does

1. Matches the ask to the Planning-period review row of deck.md § Kinds
2. Finds no earlier review deck in `drafts/` and no slides tool (COMPANY.md § Work tools, row Slides: none)
3. A first deck: takes the slide order from deck.md § Default structure, Shipped, Slipped, Next, Asks, Metrics
4. Fills Shipped from the #launches post of 2026-11-18, Asks from the open promises and the Larkspur support thread, Metrics from the launch watch
5. Roadmap sheet is none: reads Next from the roadmap draft's NOW and NEXT columns
6. Marks the one fact no source gives with `[NEED SPECIFIC]`, runs `core/scripts/ship.py` and stress on the file, then shows it for Kestrin to paste

## What came back

`drafts/2026-12-01-review-deck.md`, 5 slides:

```
# Planning-period review, Acme Notes

## Shipped
- Sync: conflict copies live for all spaces on web and desktop, 2026-11-18
- Notes attach to recurring calendar events, 2026-11-18

## Slipped
- None on record; phone conflict copies were planned for next cycle, no date set

## Next
- Sync: conflict copies on phone (likely)
- Next on the roadmap: let a team start a note from its own patterns

## Asks
- Larkspur asks for a sign on a note that has a conflict copy
- Larkspur was promised an email the day it went live: promise 2, still open
- [NEED SPECIFIC: what the team needs from Quessa this period]

## Metrics
- Conflict copies: 41 in the first week after launch
- Lost-edit tickets: no baseline yet; counted at the 2026-12-16 check
```

## The next review

This deck is now the model. The next review deck copies its five slides in the same order; § Default structure is not read again.
