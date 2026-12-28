# Worked example: Strategy check

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "are we drifting?"

## What it does

1. Numbers every clause in `knowledge/strategy.md` and quotes each
2. Reads decisions since the strategy's "Last reviewed" date (no date: the last 10), 14 days of `source/` and `notes/`, and competitor files changed in 30 days
3. Sorts each pressure: drift, stated divergence, or watch item
4. Drafts no new tension: the templates signal has one source, under the bar

## What came back

`drafts/2026-11-21-strategy-check.md`, and the reply:

```
1. "Non-goal: no phone-first features this year" | 2 items | the phone conflict copy work sits in Next with no stated override (Observation, decisions/2026-11-06-offline-edits-keep-both.md)
2. Watch: shared templates, 1 competitor source, presses "Priority 2: team workflows" (Observation, source/competitors/quillbox/2026-11-21-docs-templates.md)
Should I make any of these edits to the strategy? Say which, or none.
```
