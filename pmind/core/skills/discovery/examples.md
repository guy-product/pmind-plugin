# Worked example: Discovery

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "here's the Fernhill Studio call transcript", pasted, since no meeting tool is connected

## What it does

1. Copies the transcript verbatim to `source/interviews/2026-11-03-fernhill-studio.md`, with a reliability tag
2. Writes the call digest to `knowledge/users/voc/calls/`, quotes with timestamps, each line Observation or Interpretation; adds the VOC row
3. Routes each point: the lost-edits ask to the Offline mode feature file, the calendar remark to "no change"
4. A second account, Larkspur Tutoring, reported the same loss, so the theme goes to `knowledge/users/insights.md` with one row per source
5. Weighs the theme from `knowledge/gtm/accounts.md`: Fernhill's ARR came from a pasted CRM export; Larkspur has no value on file, so it stays unknown and is named

## What came back

```
New theme: offline edits vanish when two people edit the same note (2 sources: Fernhill Studio call, Larkspur Tutoring support thread). Population: paying teams
  Weight (2026-11-20): 2 sources, 2 accounts, 9600 known ARR + 1 unknown (Larkspur Tutoring); top tiers: Team, Starter
Opportunity added under "fewer lost edits": "I can't tell whose change won"
Watch item, 1 source: wants calendar links on phone
```

The filled files are in `examples/acme-notes/knowledge/users/` in the engine folder.
