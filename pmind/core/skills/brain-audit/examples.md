# Worked example: Brain audit

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "audit the brain, it feels stale"

## What it does

1. Records commit `3f2a91c` and sends five read-only slice agents in one message
2. Re-reads every quoted line the slices return; drops two findings whose quotes did not match
3. Settles what a canonical file already answers, then asks Kestrin one batch of calls, as A or B since Kestrin's PERSONAL.md § Replies says yes
4. On Kestrin's answers, one fix agent per slice applies the rows; archived files move verbatim to `archive/`

## What came back

```
Counts (archive / fix / contradictions / promote): A 0/2/1/0 · C 3/1/1/1 · D 6/0/0/0
Contradictions, ranked
1. knowledge/product/features/offline-edits.md says "planned"; the decision file and the launch post say live. Later source: launch post, 2026-11-18
Calls for Kestrin
1. Archive 6 drafts from October, all superseded by sent versions. A archive  B keep. Pick: A
2. Promote the October support count to the feature file before archiving its draft. A yes  B no. Pick: A
```
