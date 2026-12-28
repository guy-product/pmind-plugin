# Worked example: Prototype

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "prototype the conflict copy banner from the PRD"

## What it does

1. Reads `company/prototype.md`: § Options is blank, so default mode, one HTML file with no app copy, flags or publish
2. Traces each behavior to the PRD: banner on the note, an "Open both" button, both versions side by side. Drops an auto-merge timer nobody asked for
3. Builds `drafts/prototypes/conflict-copy-banner.html` with the design system's tokens and a made-up space, "Maple demo", a name no Acme account has
4. Runs the QA rows for default mode: opens headless, no page errors, every name in the product terms file

## What came back

```
Ready: drafts/prototypes/conflict-copy-banner.html
- Banner and "Open both" view, from the PRD WHAT
- Not in this round: phone layout
```
