---
description: "Start or refresh a PM Brain by talking: explain what the brain does, its inputs and outputs, then ask about the org, the owner and this quarter one question at a time, and fill company/COMPANY.md, personal/PERSONAL.md, knowledge/strategy.md and company/leak-terms.txt. Use for /start, \"set up my brain\", \"onboard me\", \"what does this brain do\", \"fill my config\", and when /selftest says the config is a fresh install."
---
# /start

The talking version of `core/scripts/start.py`. Same questions, same writes: the questions live in one file, `<brain>/core/installer/questions.json`, and the writes go through `start.py --answers`, so both paths fill the files the same way. Brain root: see [`load.md`](./load.md).

## Steps

1. **Explain.** Read `<brain>/docs/how-it-works.md`. Give the owner 10 to 15 lines in plain words: what the brain is, what goes in and where (`source/` first), what it keeps, what comes out (name 5 or 6 skills and templates), the daily loop, that answering `none` to the company name runs it with no company ([`core/rules/no-company.md`](../../core/rules/no-company.md)), and that it never sends, posts or writes to a tool without their yes. Then ask: "Ready for about 25 short questions, about 4 minutes? Skip any you like."
2. **Read the questions.** Load `<brain>/core/installer/questions.json`. Keep its order and group titles. Never add, drop or reword a question here; change the JSON instead.
3. **Read what is filled.** For each question, read its first target in the named file and section. A field still holding `<...>` is open. A filled one is shown as "now: X".
4. **Ask one question at a time.** Per question:
   - Say the group title and intro when the group changes
   - Ask the `ask` text, give the `example`, and show "now: X" when filled
   - "skip", an empty answer or "keep" moves on and writes nothing
   - Multi questions (`"multi": true`) take one item per line; people lines are `name; what they own; what they read`
   - Never fill an answer the owner did not give; never guess a name or a goal from other files
   - After the last core question, ask once whether to go on with the more-setup questions (product and calendar, more tools, gates, decks, build, your settings). On a yes, ask `installer_questions` the same way; their answers go in the same file and `start.py` writes them. With no company, only the "Your settings" group. Other tools are named later with `/connect`
5. **Review screen.** Show every answer as a numbered list, skips marked "(skipped)". The owner can change any number. Write nothing until they say write.
6. **Write the answers file.** Save the answers as JSON, keys are question ids, to a temp file outside the brain (the session's scratch folder). Multi answers are lists.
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
12. **Next steps.** Give the next steps `start.py` printed, with its load step said as: from now on, opening Claude Code in the brain folder loads it by itself, no command to type (`/load` reloads mid-session). Then `/selftest`, a first ingest of one real call or doc, and its `/connect` line. Then each line under "Needed before a skill can run", with the skill that needs it; the optional sections are the one count line. Last, one line: a private copy on GitHub is optional ([`docs/install.md`](../../docs/install.md) § Installing, step 5), and machine sync is only for a second computer ([`docs/machine-sync.md`](../../docs/machine-sync.md))

## Do not

- Write to COMPANY.md or PERSONAL.md by hand in this command when Python is there; `start.py` does the writes, so the two paths never drift
- Push, or commit a file this command did not write

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/start.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
