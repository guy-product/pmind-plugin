# Worked example: Prioritize

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "rank these for next quarter: conflict copies on phone, shared templates, calendar links on phone"

## What it does

1. Loads strategy, the KPI index and open decisions
2. Finds evidence per candidate: phone conflict copies has 2 sources and a locked KPI; templates has one competitor signal; calendar links has one call
3. Reads account value from the offline-edits theme Weight; scores impact x confidence / effort and sorts
4. On "log it", writes a pending decision with a reverse condition, plus its INDEX row

## What came back

```
A. Conflict copies on phone: 3 x 1.0 / 2 = 1.5. Pick: two accounts lost edits and the KPI tracks it
B. Calendar links on phone: 1 x 0.8 / 1 = 0.8
C. Shared templates: 2 x 0.5 / 2 = 0.5. Flag: scored on a market signal only
Account value: A has 9600 known ARR + 1 unknown (Larkspur Tutoring), the top of the list; impact already 3, so no change. B and C have no account behind a theme
```
