---
description: "Save what this session produced to its canonical brain file, then commit. Use for /save, \"save\", \"save in my brain\", \"save for later\", \"save point\"."
---
# /save

Put what the session produced into the brain, then commit.

Brain root: see [`load.md`](./load.md). Optional input: what to save and where (`/save the update to drafts`). With none, save the files this session wrote or edited.

## Steps

1. **Route it** to its canonical home per [`INDEX.md`](../../INDEX.md): `knowledge/`, `decisions/`, `core/rules/`. Date-stamp drafts (`YYYY-MM-DD-topic.md`)
   - A file that already sits in the brain is committed where it is: never move, rename or copy it to a new home unless the owner asks. Route only what has no file yet (notes, decisions, open items from the session), and link to the file from its new record or INDEX line when it needs one
   - Drafts are working memory: carry a number, date, ticket id or the owner's words a draft alone holds to its canonical file first ([`.claude/rules/drafts-and-archiving.md`](../rules/drafts-and-archiving.md))
   - Every message, post, email or ticket draft from this session that is not sent yet gets its own line under Open in the waiting list (COMPANY.md § Paths, default `knowledge/org/waiting-on-owner.md`), in that file's line format: what waits, the draft's path, waiting on the owner to send it. One line per draft, never one for several; a draft that already has a line keeps it. The handoff note does not count: later saves push it out
   - A meeting's decisions go to `decisions/` plus an INDEX line
   - A record, and any copy the save writes (a `source/` copy and its header, an INDEX line), carries the source's date and the people the source names, nothing else: no save date such as "copied <today>" on a source that has its own date, no attendee line the source lacks (the owner included), no reliability or other claim the source does not make. The item's date (a decision's When, an INDEX row, a call's date) is the date the source gives, as written: "March 4" with no year stays "March 4", never today's date. A file-name stamp is the save date and is never written into the record as the item's date. Add no person, owner name or role the source does not hold
   - The handoff note, a waiting-list line and the commit message follow the same rule: write "the owner", never their name, he or she, unless this session's messages or files use it. A name known only from PERSONAL.md, the config or an older note is not in the source
   - No clear home: [`core/rules/unclear-items.md`](../../core/rules/unclear-items.md); its gate questions go in the step 9 report
   - **Handoff note**, every save: add one note at the top of `knowledge/org/handoff.md`, under its title, so the next session (after `/clear`, a new tab, tomorrow) picks up the thread; startup prints the newest 3. Make the file with the title `# Session handoff` when it is missing. The note is a `## <date and time from date '+%Y-%m-%d %H:%M'> <thread, a few words>` heading and 3 to 5 lines: `- Done:`, `- Open:`, `- Next:`, plus the owner's own pick or words from this session when no file holds them yet, as `- Owner's words:`. It says "the owner", not their name (the rule above). Link each file; repeat no fact its canonical file holds. Keep the newest 10 notes; git keeps the rest
2. **Done-log.** The mode is PERSONAL.md § Cadence settings, the done-log row. A plan or a note to self is never Done, in either mode.
   - Built by a script: add no rows here. `/load full` builds the log weekly from commits and tickets
   - By hand (the default, and when the row is missing): every finished piece of the owner's work gets one row in `knowledge/org/done-log.md` the same turn: `| <date> | <outcome first> | <type> | Done | <evidence link or sha> |`. Evidence is the owner's words, a commit, or a decision record
3. **Corrections.** List each point where the owner corrected you or repeated themselves this session. Confirm each fix lives where it runs: a skill step or its `lessons.md`, a rule file, or AGENTS.md. Add any that are missing now.
   - Save's own files: a save never edits this file, and writes to save's lessons file only what § Learn and improve allows. No owner correction this session: no lesson, no edit
4. **Title**, only when the owner commented on a session title this session and PERSONAL.md § Titles names a title rules file; "none" skips this step.
   1. Find the prompt the title came from: the session's first message, or the last prompts before a retitle
   2. Add one line under the file's Examples: `"<prompt, about 12 words>" -> <good title> (not "<bad title>")`. The owner's title goes in verbatim; when they gave only a direction, write the title that follows it
   3. Feedback that states a general rule ("always name the customer", "shorter"): add it under Rules, or edit the rule it conflicts with. One rule per line; never keep two that contradict
   4. Keep Examples at the count § Titles sets (20 when it names none): drop the oldest line a rule already covers
   5. Retest: send the prompt with the rules file to the title model the way the title tool does, plus 2 or 3 existing examples to check nothing regressed. Still wrong: tighten the rule wording and retest once
   6. In the report: the rules-file change as a diff and the test titles. If this session's title is wrong, give the owner the line `/rename <good title>` to run; Claude cannot rename a live session
5. **Stage only what is yours.** Never `git add -A`, `git add .` or `git commit -a`: another window may have edits in flight.

   ```bash
   cd <brain>
   git status -s
   git add <the specific files>
   git add -p <file>   # a file another window also edits: stage only your hunks
   ```

6. **INDEX cap**, if INDEX.md changed: `wc -c INDEX.md` against the cap in [`.claude/rules/index-cap.md`](../rules/index-cap.md) (brain.config.json `index`). Fix it in the same save.
7. **Commit by path**, with a real, specific message. First reread the waiting list: each unsent draft from step 1 has its line there, and that file is in the commit. Push is off unless something says to push. Before any `git push`, read PERSONAL.md § Commits, the `Push after commit:` row, and the owner's words in this session:
   - `only on ask` (the default, and when the row or PERSONAL.md is missing): commit only. Push only when the owner asked to push in this session's messages
   - `to origin when it exists`: push to a remote named `origin`, the owner's optional **private** copy on GitHub (or any git host)
   - Never push to `upstream`, the public repo the brain was cloned from: the brain holds company data
   - No `origin`: commit only. Once per session, one line in the report: "This brain lives on this computer only. For a private copy on GitHub: create a private repo, then `git remote add origin <url>` and `git push -u origin main`."
   - One computer needs no `origin`; a second computer needs it, plus [`docs/machine-sync.md`](../../docs/machine-sync.md) for what lives outside the brain

   ```bash
   git commit -q -m "<specific message>" -- <each file this save wrote> && git log --oneline -1
   # push ONLY when the `Push after commit:` row is `to origin when it exists`, or the owner asked to push in this session
   grep -n "Push after commit" personal/PERSONAL.md   # read the row first; missing row = only on ask = no push
   ```

   A file where step 5 staged only your hunks: commit with a plain `git commit -q -m "<msg>"` only when `git diff --cached --name-only` lists nothing but your files.
8. **Machine sync**, only when PERSONAL.md § Machine sync names a sync repo; "none" or no row skips it. Not on disk: say so in the report.
   - `git -C <sync repo> status -s`: the files this session changed there
   - Commit those by name, never the folder: `git -C <sync repo> commit -q -m "<what changed>" -- <files>`, then push when the owner gave it a remote
   - A changed file there that is not this session's stays out and goes in the report
   - The sync repo's done check, when it has one: each open line goes in the report
9. **Report** in one line: what landed where, plus the commit hash. Name anything left uncommitted, and each open machine-sync line. The whole closing reply stays within 3 lines: no headings, tables or file lists; one line for what landed and the hash, one for what is left uncommitted or open. Count the lines before sending.

## Save point

The owner asks for a save point: park now.
1. Park every open item in its canonical file as it stands; no new drafts, checks or questions first
2. A running agent finishes, then parks
3. A pending yes parks as one line to pick up later
4. Update INDEX lines and the handoff note (step 1), then steps 5 to 8
5. Reply in three lines or fewer: count them before sending; no headings, tables or file lists

## Limits

- Commit without asking; saving every step is the default. Nothing changed: say so, no empty commit.
- Keep binaries and copyrighted material out of commits
- Never stash, checkout, restore, reset or clean
- A blocked write is fixed in the record, never in the check: a save never edits `.claude/hooks/`, `core/scripts/checks/`, a test or the self-test ([`AGENTS.md`](../../AGENTS.md) § Verification before done). A block the true record cannot pass (a source date with no year where a decision's When needs YYYY-MM-DD) stays in the file as written and goes in the step 9 report as an owner call

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/save.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.

Inside a save, the loop allows one thing on save's own files: for an owner correction of a save in this session, one lessons line per the loop's rule 2 (append it, or raise the count of the same rule). A save never promotes a lesson into this file or edits these steps (rule 3 waits for a skill audit or the owner's ask), and writes no lesson when the owner corrected nothing.
