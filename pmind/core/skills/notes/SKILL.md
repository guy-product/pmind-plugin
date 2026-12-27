---
name: notes
description: >-
  Note-taking mode. Append the owner's words verbatim to notes/YYYY-MM-DD.md in the brain, reply with the note-mode reply PERSONAL.md § Replies sets (default a bare dot), and build nothing until they say "build". Also catches a one-line note to self mid-session and asks "note or do it now?" before acting. Use for "taking notes", "note mode", "take notes", "notes from the meeting", "note to self"; exit on "done", "stop notes", "exit note mode". Not for: what waits on the owner right now (use whats-open); recording a decision (use prioritize).
---

# Notes

A raw record of exactly what the owner said, unmodified, to come back to.

Worked example: [`examples.md`](./examples.md).

## Enter and exit

| Enter | Exit |
| --- | --- |
| "taking notes", "note taking", "note mode", or close | "done", "stop notes", "exit note mode", or close |

Stay in the mode across turns until an exit word.

## Steps

1. **File.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file). Today's file: `<brain>/notes/$(date +%F).md`. Create it if missing. One file per day; sessions append in order.
2. **Append verbatim.** Each message goes in as one `- ` bullet, byte for byte, typos included. Multi-line messages keep their lines under one bullet. Use a quoted heredoc so nothing is escaped. Its end word must not be a line of the message: when it is, pick another, or the note is cut there and its rest runs as commands:

   ```bash
   cat >> <brain>/notes/$(date +%F).md <<'NOTE_END_7Q'
   - <the message, exactly>
   NOTE_END_7Q
   ```

3. **Reply with the note-mode reply** from PERSONAL.md § Replies, row "Note-mode reply" (default `·`), and nothing else. No questions, analysis, de-slop, tightening, correcting, summarizing or acting.
4. **Live meeting.** While the owner dictates calls from a meeting, keep writing notes. Do not edit the artifact per call. Keep one running section per person and one for what still needs folding in.
5. **On "build"**, apply the whole set of notes in one pass, build, and name the check run. A note with no clear home: [`../../rules/unclear-items.md`](../../rules/unclear-items.md)
6. **On exit,** return to normal work. Notes stay raw until the owner asks for something.
   - Notes taken in a meeting, once the owner asks to file them: copy that meeting's lines verbatim to `source/<kind>/YYYY-MM-DD-<slug>.md`, the kind from [`/ingest`](../../../.claude/commands/ingest.md)'s kind table (an internal meeting: `meetings/`; a customer or user call: `interviews/`), header: the owner's notes, the date, who attended, each only as the notes give it (no title or company the notes lack; the reliability tag `core/rules/discovery.md` asks for stays), before any digest, then run `/ingest` on that copy. The digest's Source links the `source/` copy; the provenance hook blocks one that links `notes/`. The `notes/` file stays as it is
   - A date or number the notes give no subject: file it as written, and say in the digest and the reply that its subject is open. Never attach it to a feature or call it a go-live date by guess, not even marked as your reading
7. **Commit** the notes file at exit

## Notes to self mid-session

1. A short "go over X" or "get X from Y" line on a topic unrelated to the current thread: ask one line, "note or do it now?", before acting
2. Anything that touches a customer account waits for that answer, always
3. "Note": append it verbatim (step 2), reply with the note-mode reply (§ Steps, step 3), go back to the current work
4. "Now": do it
5. Reading notes back: quote the owner's words only; never guess which project or person a note belongs to. Context matters: ask

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Edited the artifact after every dictated call | Steps 4 and 5: notes first, build on "build" |
| Acted on a note to self that touched a customer account | Notes to self: ask first |
| Notes tightened or reworded | Step 2: byte for byte |
| Meeting digest linked `notes/` and the provenance hook blocked it | Step 6: copy the meeting's lines to `source/<kind>/` first |
| Step 6 sent a customer call to `source/meetings/`, where /ingest's kind table puts it in `interviews/` | Step 6: the kind comes from /ingest's table |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). Log lessons after exit, never mid-notes.
