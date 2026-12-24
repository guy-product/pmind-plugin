# Worked example: Stress test

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "stress test drafts/2026-11-07-prd-offline-edits.md"

## What it does

1. Loads `checks/prd.md`; the reader comes from COMPANY.md, the Sync team's engineering lead
2. Sends the reader agent and the fact agent in one message
3. Drops holes whose quote does not match the live text, and holes Kestrin already ruled on in `runs.md`
4. Fixes the brain's own lines from sources; asks Kestrin one call at the end

## What came back

```
1. Success criteria "works well offline" cannot be marked pass or fail (reader check 7)
2. Why names Larkspur Tutoring with no source line for its ask (fact check 1)
3. What says "merge or keep both", an open "or" (reader check 2)
Call for Kestrin: A keep both versions  B merge by line. Pick: A, per the 2026-11-06 decision
```

## The receipt

After the fixes, the re-run on the fixed text passes, and step 8 logs one line in the run log, `core/skills/stress/runs.md` in the Acme brain (`examples/acme-notes/skills/stress/runs.md` in the engine folder):

```
2026-11-09 | prd | ACME-P-31 | sha256 669892066e65 | pass | fixed 1-5, dropped 1 (how the team builds)
```

`sha256sum drafts/2026-11-07-prd-offline-edits.md` gives the same 12 characters, so `/tickets` and `/publish` accept the PRD without a new run. Then the PRD moves to `knowledge/product/specs/offline-edits.md`, unchanged.

The full report is in `examples/acme-notes/drafts/2026-11-09-stress-prd-offline-edits.md` in the engine folder.
