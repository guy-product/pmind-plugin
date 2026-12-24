---
description: "Show each gate's state and turn one on, off or later. Use for /gates, \"which gates are on\", \"turn off the <gate>\", \"ask me about <gate> later\"."
---
# /gates

A gate is a check that stops one kind of action until the owner says yes, such as a send to chat. The first session asks about each gate one at a time; this command shows where each one stands and changes one.

Brain root: see [`load.md`](./load.md). Python: `python3` on Mac and Linux, `py -3` on Windows (`python3` there is often a stub that runs nothing). The gate list is `<brain>/core/installer/gates.json`; the answers live in `~/.claude/pm-brain.json` under `gates`.

## Steps

1. **List.** Run it and show the table as printed, in a code fence:

   ```bash
   python3 <brain>/core/scripts/gates.py list     # Windows: py -3
   ```

   Each gate shows on, off, later or unanswered, with the date of the answer. `not enforced: <mod> mod not installed` after an on gate means the answer is saved and nothing is stopped yet: say so.
2. **Change one**, only when the owner names a gate and on, off or later. Not sure which gate they mean: show its question (`python3 <brain>/core/scripts/gates.py ask-text <id>`) and ask. Then:

   ```bash
   python3 <brain>/core/scripts/gates.py set <id> on|off|later
   ```

   - Show the one line it prints: what changed. When it says `not enforced yet`, the mod that does the stopping is not installed: give the install commands it prints
   - A gate that switches a mod is live after a restart: say so in one line
   - One gate per ask. "Turn them all off" is one `set` per gate, each named in the reply
3. **Unanswered or later gates**, when the list shows any: offer to ask them now, one at a time, with `gates.py ask-text <id>`. `/load full` asks the later ones again, a plain `/load` does not; the first session asks the unanswered ones.

## Notes

- `/gates` changes only `~/.claude/pm-brain.json`, the brain config and the mod on or off state that `gates.py set` applies. It writes no brain file and commits nothing
- Off is reversible: on puts back every value off parked
- A new gate is one entry in `core/installer/gates.json`; this command and the first-session picker pick it up with no other edit

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/gates.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
