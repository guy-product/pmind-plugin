---
description: "Pick up the last session's thread after /clear or in a new tab: the newest handoff note, then what changed since it. Use for /catchup, \"carry on\", \"where were we\", \"pick up where we left off\"."
---
# /catchup

A clean restart instead of `/compact`: `/save`, then `/clear`, then `/catchup`. `/load` orients on everything open; `/catchup` resumes one thread.

Brain root: see [`load.md`](./load.md). Optional input: the thread to resume (`/catchup pricing FAQ`).

1. **The note.** The newest note in `knowledge/org/handoff.md` (startup prints the newest 3) that fits the input; with no input, the newest. No note: the newest commits (`git log -10 --format='%h %ci %s'`) and `git status -s` stand in, said in one line
2. **Since then.** `git log --since="<the note's time>" --format='%h %ci %s'` and `git status -s`: a commit or edit since the note may have done its next step already. Read the files the note links and the ones changed since
3. **Say it** in 3 lines or fewer: the thread, where it stands (each claim from a file or commit you read), the next step. Never ask what the note or the files already say; an item still waiting on someone stays waiting, never assumed done, named with who owes it and its due date, and "past due" when that date is before today (`date +%F`; a relative date resolves from its source's date per core/rules/dates-and-ids.md). Where it stands names both kinds of change since the note: what a commit did (its subject and time) and what sits uncommitted in `git status`, as a count, never a list. This step fixes the whole reply, so the calls block (`core/skills/_learn.md` § Every run) is one line, and left out when there is no call
4. **Do the next step** unless it needs the owner's yes (PERSONAL.md § Autonomy setting, COMPANY.md § Write gates); then ask that one thing

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/catchup.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
