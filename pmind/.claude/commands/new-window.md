---
description: "Write a prompt that starts another Claude window on a task: goal, files, limits, push rule, what to report. Use for /new-window, \"a prompt for another window\", \"write me a prompt for a new session\"."
---
# /new-window

One prompt, ready to paste into another window. That window knows nothing of this session.

Brain root: see [`load.md`](./load.md). Optional input: the task to hand over (`/new-window finish the import tests`). With none, the task the owner named last; two fit equally: ask which.

## Steps

1. **Read.** This command's rules cell and lessons file (its Skill rules row), PERSONAL.md § Commits and § Agents, and COMPANY.md § Write gates.
2. **Write the prompt**, in this order, each part a few lines, no part without content (a small job with one check: one line a part, under 150 words):
   - Goal: the result the owner asked for, in their words where they gave them
   - Read first: absolute paths, and what each one holds
   - Already done and decided: commits by hash, the owner's picks, what was tried and dropped. Only what this session or its files show
   - Limits: the files other windows are changing; commit only its own files by path, a new file `git add`ed first; the push rule as § Commits sets it; nothing sent or published without the owner's yes; the `Fan-out limit:` row when it is filled
   - Done when: the check that proves it, and what to report back
   - Only when the owner said they will be away: no questions, take the recommended option, log it, park what is blocked with its command
3. **Check it.** Every path exists, every hash resolves (`git log -1 <hash>`), no password, key or token in it.
4. **Save it** to `drafts/YYYY-MM-DD-prompt-<slug>.md` and commit that file by path.
5. **Reply** with the prompt in one code fence and its path under it. Never open the window or start the session.

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/new-window.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
