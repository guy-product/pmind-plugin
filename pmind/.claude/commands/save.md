---
description: "Save what this session produced to its canonical brain file, then commit. Use for /save, \"save\", \"save in my brain\", \"save for later\", \"save point\"."
---
# /save

Put what the session produced into the brain, then commit.

Brain root: see [`load.md`](./load.md). Optional input: what to save and where (`/save the update to drafts`). With none, save the files this session wrote or edited.

## Steps

1. **Route it** to its canonical home per [`INDEX.md`](../../INDEX.md): `knowledge/`, `decisions/`, `core/rules/`. Date-stamp drafts (`YYYY-MM-DD-topic.md`)
   - A file that already sits in the brain is committed where it is: never move, rename or copy it unless the owner asks. Route only what has no file yet (notes, decisions, open items), and link to it from its record or INDEX line
   - Drafts are working memory: carry a number, date, ticket id or the owner's words a draft alone holds to its canonical file first ([`.claude/rules/drafts-and-archiving.md`](../rules/drafts-and-archiving.md))
   - Every message, post, email or ticket draft from this session that is not sent yet gets its own line under Open in the waiting list (COMPANY.md § Paths, default `knowledge/org/waiting-on-owner.md`), in that file's line format: what waits, the draft's path, waiting on the owner to send it. One line per draft; a draft that already has a line keeps it. The handoff note does not count
   - A meeting's decisions go to `decisions/` plus an INDEX line
   - A record, a copy, the handoff note, a waiting-list line and the commit message carry only what the source holds: its date as written ("March 4" with no year stays "March 4"; a waiting-list line keeps it), the people it names, no save date as the item's date, no claim it does not make. Write "the owner", never their name, he or she, unless this session's messages or files use it; a name known only from PERSONAL.md, the config or an older note does not count
   - No clear home: [`core/rules/unclear-items.md`](../../core/rules/unclear-items.md); its gate questions go in the report
   - **Handoff note**, every save: one note at the top of `knowledge/org/handoff.md`, under its title (`# Session handoff`; make the file when missing). A `## <date '+%Y-%m-%d %H:%M'> <thread, a few words>` heading and 3 to 5 lines: `- Done:`, `- Open:`, `- Next:`, plus `- Owner's words:` for a pick or words no file holds yet. Link each file; repeat no fact its canonical file holds. Keep the newest 10 notes
2. **Done-log**, per PERSONAL.md § Cadence settings. Built by a script: add no rows. By hand (the default): each finished piece of the owner's work gets one row in `knowledge/org/done-log.md` the same turn: `| <date> | <outcome first> | <type> | Done | <evidence link or sha> |`. Evidence is the owner's words, a commit or a decision record. A plan or a note to self is never Done.
3. **Corrections.** For each point where the owner corrected you or repeated themselves this session, confirm the fix lives where it runs (a skill step, its lessons file, a rule file, AGENTS.md); add any that are missing. A save never edits this file. No correction: no lesson, no edit.
4. **Title**, only when the owner commented on a session title this session and PERSONAL.md § Titles names a rules file.
   - Add `"<prompt, about 12 words>" -> <good title> (not "<bad title>")` under its Examples: the prompt the title came from (the session's first message, or the last ones before a retitle), the owner's title verbatim, or one that follows their direction. Keep Examples at the count § Titles sets (20 when it names none): drop the oldest line a rule already covers
   - A general rule they stated goes under Rules, one per line, or edits the rule it conflicts with; never keep two that contradict
   - Retest the prompt and 2 or 3 existing examples with the rules file on the title model. Still wrong: tighten the wording and retest once
   - The report shows the change as a diff and the test titles, and gives `/rename <good title>` to run when this session's title is wrong
5. **Stage only what is yours.** Never `git add -A`, `git add .` or `git commit -a`: another window may have edits in flight.

   ```bash
   cd <brain>
   git status -s
   git add <the specific files>
   git add -p <file>   # a file another window also edits: stage only your hunks
   ```

6. **INDEX cap**, if INDEX.md changed: check it against [`.claude/rules/index-cap.md`](../rules/index-cap.md) and fix it in the same save.
7. **Commit by path**, with a specific message. First reread the waiting list: each unsent draft from step 1 has its line there, and that file is in the commit.

   ```bash
   git commit -q -m "<specific message>" -- <each file this save wrote> && git log --oneline -1
   ```

   A file where step 5 staged only your hunks: a plain `git commit -q -m "<msg>"`, only when `git diff --cached --name-only` lists nothing but your files.
   - Push is off unless PERSONAL.md § Commits, `Push after commit:` says `to origin when it exists`, or the owner asked to push in this session. A missing row means no push. Push only to the owner's private `origin`, never to `upstream`, the public repo
   - No `origin`: once per session, one line in the report: "This brain lives on this computer only. For a private copy on GitHub: create a private repo, then `git remote add origin <url>` and `git push -u origin main`." A second computer also needs [`docs/machine-sync.md`](../../docs/machine-sync.md)
8. **Machine sync**, only when PERSONAL.md § Machine sync names a sync repo: commit this session's files there by name, and push when the owner gave it a remote. Any other changed file, an open line from its done check, or a sync repo not on disk goes in the report.
9. **Report**: one line for what landed where and the commit hash, one for what is left uncommitted or open. A promise or ask keeps the source's words for who made it: "we" never becomes "you". The whole closing reply stays within 3 lines: no headings, tables or file lists. Count the lines before sending.

## Save point

The owner asks for a save point: park now.
1. Park every open item in its canonical file as it stands; no new drafts, checks or questions first
2. A running agent finishes, then parks
3. A pending yes parks as one line to pick up later
4. Update INDEX lines and the handoff note (step 1), then steps 5 to 8
5. Reply in three lines or fewer: count them before sending

## Limits

- Commit without asking; saving every step is the default. Nothing changed: say so, no empty commit.
- Keep binaries and copyrighted material out of commits
- Never stash, checkout, restore, reset or clean
- A blocked write is fixed in the record, never in the check: a save never edits `.claude/hooks/`, `core/scripts/checks/`, a test or the self-test. A block the true record cannot pass stays in the file as written and goes in the report as an owner call

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/save.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live. Inside a save, the loop allows one lessons line for an owner correction of a save in this session, nothing else.
