# Worked example: Metrics

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "define a KPI for lost edits"

## What it does

1. Writes the question in Kestrin's words, "are teams still losing offline edits?", and the nearest question it does not answer, "do teams like conflict copies?"
2. Formula: notes with an offline edit that never reached Version history / notes with an offline edit, per week, staff space out
3. Runs the traps: saturation (the number may sit near 0 and stop moving) gets a split by platform
4. First reading through `data-pull`, reviewed by a separate agent; locks on Kestrin's yes

## What came back

`knowledge/metrics/lost-offline-edits.md`, plus its INDEX row:

```
Question: are teams still losing offline edits?
Definition: lost offline edits / offline edits, weekly, test accounts out
Locked: 2026-11-26, Kestrin: "lock it"
Reading 1: 4 / 1,880 (0.2%), week to 2026-11-24
```

The reading is made up for the example.
