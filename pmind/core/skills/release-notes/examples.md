# Worked example: Release notes

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "weekly changelog"

## What it does

1. Reads the scope: no `Changelog scope:` line, so the default preset, New features, Improvements, then Integration improvements
2. One agent per source reads #launches and the ticket tool for 2026-11-13 to 2026-11-20
3. Keeps what every customer has, live in production; the phone version is behind a flag, so it goes to the review list
4. Writes the long version, the short post and the review list; runs `/deslop` and the `stress` skill, type changelog

## What came back

```
Changelog, November 20
- Sync: keep both versions when offline edits collide. You now get a Conflict copy instead of losing an edit. (link)
- Calendar integration improvements. Notes now show the event time in your time zone. To connect: Settings, Integrations.
```

The full files are in `examples/acme-notes/knowledge/product/release-notes/` in the engine folder.
