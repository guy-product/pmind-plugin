# Worked example: Release notes

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "weekly changelog"

## What it does

1. Reads the scope: `Changelog scope: features-and-integrations`, the default preset: New features, Improvements, then Integration improvements
2. One agent per source reads #launches and the ticket tool for 2026-11-14 to 2026-11-20
3. Keeps what every customer has, live in production; the phone version is behind a flag, so it goes to the review list
4. Writes the long version, the short post and the review list; runs `/deslop` and the `stress` skill, type changelog

## What came back

```
Release notes, November 20
- Offline mode: keep both versions when edits collide. The second version is saved as a conflict copy next to the note. (link)
- Calendar integration: attach notes to recurring events. A note can sit on a recurring event, not only a single one. (link)
```

The full files are in `examples/acme-notes/knowledge/product/release-notes/` in the engine folder.
