# Worked example: Competitors

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "add Quillbox as a competitor, then what do they have that we don't?"

## What it does

1. Checks `knowledge/market/competitors/` for an existing Quillbox file; none
2. One research agent per source kind reads the public site, docs and changelog; the main session saves each capture into `source/competitors/quillbox/`, marked "fetched summary"; no local copy, since `local/folders.md` lists none
3. Writes `knowledge/market/competitors/quillbox.md` from the template, every line with its evidence kind and link; tiers it 2 (same buyer, new entrant)
4. Gaps pass on axis B (what they ship): maps each Quillbox feature to an Acme Notes name from the product terms file first

## What came back

```
Gaps (nothing of ours does this):
Shared templates: Quillbox, Tier 2, a space owner saves a note as a template for the space. Evidence: source/competitors/quillbox/2026-11-21-docs-templates.md. Ours nearby: none. Offer: save a note as a space template / skip
Partial:
Offline editing: Quillbox. Ours: Offline mode covers it; Quillbox also merges line by line. Evidence: source/competitors/quillbox/2026-11-21-changelog.md
Checked: our side product terms file and Kestrin's word, competitors 2026-11-21, local copies none
Coverage: 1 of 1, first gaps file, no local copies; could not check: none
```
