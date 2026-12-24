# Worked example: Notes

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "taking notes", then three messages during a planning meeting, then "done"

## What it does

1. Appends each message byte for byte, typos kept, as one bullet in `notes/2026-11-21.md`
2. Replies with a bare dot after each one; asks nothing, fixes nothing
3. On "done", leaves note mode and commits the notes file

## What came back

`notes/2026-11-21.md`:

```
- robin wants phone conflict copies next period not this one
- theo: merge by line is a quarter at least
- ask jordan which accounts asked for templates
```

Reply after each message: `·`
