# Worked example: Product map

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name, path and commit is made up.

## The ask

Kestrin, on a Monday: "can people export a whole folder? and what changed last week?"

## What it does

1. `check` on the map: 41 tags, 39 `same`, 1 `touched`, 1 `changed`. It rereads those two
2. The map has "export a note", nothing on folders. Silent is not a no, so it reads the export route: the handler takes one note id
3. `log --since 2026-11-16 --until 2026-11-22`: 9 merges. The net files leave out the emoji picker, merged Tuesday and reverted Thursday
4. A merge called "small export cleanup" raises the export limit in its diff. The diff wins, so it is listed as a change users see

## What came back

```
No, one note at a time. The export call takes a single note id (server/routes/export.ts:18).

Last week, merged:
- New: a note can be exported as PDF, on the Team plan (server/routes/export.ts:31)
- Changed: a note up to 20 MB can be exported; the limit was 5 MB (server/limits.ts:9)
- Not open yet: shared templates, behind the `templates` flag (web/nav.tsx:44)
- Undone: the emoji picker went in on Tuesday and came out on Thursday
The rest was tests and a library update. Saved in knowledge/product/changes/2026-11-22-week.md; two map lines updated.
```
