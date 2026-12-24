# Meeting digests

One digest per internal meeting: `YYYY-MM-DD-<slug>.md`. Customer calls go to `../../users/voc/calls/` instead. The chat post after a meeting is a different thing: [`core/templates/meeting-post.md`](../../../core/templates/meeting-post.md).

## Digest shape

`/ingest` writes this shape.

- First line `# <meeting>, YYYY-MM-DD`, then `- Source: [notes](../../../source/meetings/YYYY-MM-DD-<slug>.md)`
- The owner's own notes from the meeting are copied verbatim to `source/meetings/` first, so the Source link always has a target
- The provenance hook blocks a digest with no `source/` link
- Points discussed, decisions, action items with absolute dates ([`../../../core/rules/dates-and-ids.md`](../../../core/rules/dates-and-ids.md))
- Decisions get their own file in `decisions/`; asks go to `../waiting-on-owner.md`

## Digests

One row per digest, added in the same turn as the file.

| Date | Meeting | Digest |
| --- | --- | --- |
