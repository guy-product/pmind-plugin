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
1. How leaves the pick open: "store the copy as a new note or as a hidden revision, TBD" (reader check 2, T17). Your call: A "write it as a new note in the same space"  B "keep it as a hidden revision". Pick: A
2. Success criterion "conflicts feel less scary" cannot be marked pass or fail (reader check 7). Fix: "A conflict copy sits in the same space as its note, named after the person who made it"
3. Desired outcome names one customer, "so Fernhill stops losing work" (T2). Fix: "No one loses work they did offline, even when someone else changed the same note"
Two more in the full report (4, 5); 1 dropped: how Sync stores the copy, the team's call
```

## The receipt

After the fixes, the re-run on the fixed text passes, and step 8 logs one line in the run log, `core/skills/stress/runs.md` in the Acme brain (`examples/acme-notes/skills/stress/runs.md` in the engine folder):

```
2026-11-09 | prd | ACME-P-31 | sha256 669892066e65 | pass | fixed 1-5, dropped 1 (how the team builds)
```

`sha256sum drafts/2026-11-07-prd-offline-edits.md` gives the same 12 characters, so `/tickets` and `/publish` accept the PRD without a new run. Then the PRD moves to `knowledge/product/specs/offline-edits.md`, unchanged.

The full report is in `examples/acme-notes/drafts/2026-11-09-stress-prd-offline-edits.md` in the engine folder.
