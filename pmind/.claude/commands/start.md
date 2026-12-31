---
description: "Start or refresh a PM Brain by talking: explain what the brain does, its inputs and outputs, then ask about the org, the owner and this quarter one question at a time, and fill company/COMPANY.md, personal/PERSONAL.md, knowledge/strategy.md and company/leak-terms.txt. Use for /start, \"set up my brain\", \"onboard me\", \"what does this brain do\", \"fill my config\", and when /selftest says the config is a fresh install."
---
# /start

The talking version of `core/scripts/start.py`. Same questions, same writes: the questions live in one file, `<brain>/core/installer/questions.json`, and the writes go through `start.py --answers`, so both paths fill the files the same way. Brain root: see [`load.md`](./load.md).

## Steps

1. **Explain.** Read no file first: no COMPANY.md, PERSONAL.md, `docs/how-it-works.md` or `_learn.md`. Say this, in these words or shorter:

   > This folder is your second brain for product work. Give it a call, a doc or a chat thread: it saves a word-for-word copy, then files each point with a link back to it. Ask for a PRD, a roadmap, meeting prep or what is open, and it drafts from what it holds.
   >
   > It never sends, posts or writes to your tools without your yes. The files stay on your machine; what I read in a session goes to the model.
   >
   > First a few questions about you and your company, then we try it on something real. No employer right now? Answer `none` to the company name.

   They want more: answer from `<brain>/docs/how-it-works.md`. Then ask: "Ready for about 25 short questions, about 4 minutes? Skip any you like."
2. **Get the questions**, only after their yes: `py -3 core/scripts/start.py --list` (`python3` on Mac and Linux). It prints each question's id, text and example, by group. Keep its order and group titles. Never add, drop or reword a question here; change `<brain>/core/installer/questions.json` instead. No Python: read that file.
3. **What is filled** shows in that list as `[now: X]`; no mark means open.
4. **Ask one question at a time.** Per question:
   - Say the group title and intro when the group changes
   - Ask the `ask` text, give the `example`, and show "now: X" when filled
   - "skip", an empty answer or "keep" moves on and writes nothing
   - Multi questions (`"multi": true`) take one item per line; people lines are `name; what they own; what they read`
   - Never fill an answer the owner did not give; never guess a name or a goal from other files
   - After the last core question, ask once whether to go on with the more-setup questions (product and calendar, more tools, gates, decks, build, your settings). On a yes, run the same command with `--list more` and ask those the same way; their answers go in the same file and `start.py` writes them. With no company, only the "Your settings" group. Other tools are named later with `/connect`
5. **Review screen.** Show every answer as a numbered list, skips marked "(skipped)". The owner can change any number. Write nothing until they say write.
6. **Write the answers file.** Save the answers as JSON, keys are question ids, to `<brain>/.pm-brain/start-answers.json` (git ignores that folder). Never `/tmp`: on Windows, Python cannot open that path. Multi answers are lists.
7. **Dry run.** Run it and show the Changes block as printed:

   ```bash
   cd <brain>
   py -3 core/scripts/start.py --answers <file> --dry-run --no-intro      # Windows
   python3 core/scripts/start.py --answers <file> --dry-run --no-intro    # Mac, Linux
   ```

8. **Ask about each "kept" row.** A kept row is a filled field the new answer would replace. Ask "Replace X with Y?" one row at a time. Add each yes to the `"_overwrite"` list in the answers file as the row's place, as printed: `"personal/PERSONAL.md § Writing taste > Bold"`. Never the question id there: it replaces every kept row of that question, the refused ones too. Never pass `--overwrite` for the whole file unless the owner says replace them all.
9. **Write.** Run the same command without `--dry-run`. Show the "Wrote N files" line.

   No Python 3.9+ (`py -3 --version` and `python3 --version` both fail): skip steps 6 to 9 and write each answer yourself into the file and section its question's `targets` name, replacing only a field that still holds `<...>`. Ask before replacing a filled one, as in step 8. Show every change as BEFORE and AFTER first, and write on the owner's yes. A company name goes into `company/leak-terms.txt` too, unless it is `none`.
10. **Check.** Run `bash core/scripts/selftest.sh --quick` and name its result (`--quick` leaves out the engine's own unit tests, about two minutes; `/selftest` runs them). The config row passes once company name, product line, owner name and role are all filled and COMPANY.md § Write gates holds no `<...>`. Gate questions skipped: it warns "nothing is gated"; say so in one line. The leaks row flags the names just added to `company/leak-terms.txt` wherever the brain holds them; say so in one line, since that check guards a shared copy. Any other warn row on a new brain is about engine files the owner never touched (skill sizes and the like): leave it out; name a fail row in full. Then delete the temp answers file.
11. **Commit.** In a git repo, commit only the files step 9 wrote: `git add <new files>`, then `git commit -q -m "Set up the brain" -- <each file>`. Never `-a`, never a push. Git has no name or email set: say so with the two `git config` lines, and leave the files uncommitted.
12. **Try it once, now.** Say it is set up, and that opening the coding agent in this folder loads it from now on. Then ask for one thing: "Paste notes from a recent call, or give me the path of a doc, and I'll file it and show you what I kept."
   - They give one: run [`/ingest`](./ingest.md) on it. Then show, in 5 lines or fewer, what was kept and where, with one link back to the source, and offer one next ask that fits it (a PRD, "what's open", prep for the next call)
   - Nothing at hand: show it on the demo brain, read only. Take the claim under WHY in `<brain>/examples/acme-notes/drafts/2026-11-07-prd-offline-edits.md`, and follow it to the call in `examples/acme-notes/source/interviews/` it came from. Say it is a made-up company, and copy nothing into their brain
   - Not now: go on
13. **What is left**, 4 lines or fewer: `/connect` links their tools, and name the skills that wait for it (from "Needed before a skill can run"); `/start` again fills the rest; [`docs/commands.md`](../../docs/commands.md) lists every command. A private GitHub copy and a second computer only when they ask ([`docs/install.md`](../../docs/install.md), [`docs/machine-sync.md`](../../docs/machine-sync.md))

## Do not

- Write to COMPANY.md or PERSONAL.md by hand in this command when Python is there; `start.py` does the writes, so the two paths never drift
- Push, or commit a file this command did not write

## Learn and improve

Only when the owner corrects this command or a step fails, never before step 1.

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/start.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
