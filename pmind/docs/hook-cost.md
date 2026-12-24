# Hook cost log

Every hook that adds text to the model's context spends tokens on every turn it fires. Mods ([`mods.md`](./mods.md)) add hooks one at a time, so the cost creeps up unseen. `core/scripts/hook-cost.py` measures it from the session transcripts Claude Code already writes.

## What it reads

- Transcripts: one JSONL file per session under `~/.claude/projects/<project folder>/`
- The newest N sessions by file time, across every project unless `--project` narrows it
- Hook text recorded as `hook_additional_context` attachments: SessionStart, UserPromptSubmit, PreToolUse and PostToolUse context
- Hook text recorded as `hook_success` attachments, the shape newer Claude Code writes for a hook's plain stdout: counted for SessionStart and UserPromptSubmit, the two events whose stdout reaches the model. JSON stdout is skipped there, because its context comes back as a `hook_additional_context` record
- Hook text recorded as `hook_blocking_error` attachments: a block's reason, also read by the model
- Stop hook context from `stop_hook_summary` records
- Prompts: user records with text that are not tool results or meta lines

It never prints transcript text: only labels, events and counts.

## What it reports

| Column | Means |
| --- | --- |
| source | The tag the hook puts at the start of its text, such as `FAN-OUT GATE` or `rules-loader`; `(no label)` when it has none |
| event | The hook event that fired it |
| kind | `context` for added context, `block` for a block's reason |
| count | Times it injected text in the window |
| chars | Characters it injected in the window |
| /prompt | chars divided by every prompt in the window |
| /session | chars divided by the sessions in the window |
| sessions | Sessions where it fired at least once |

The first line gives the totals, with a rough token count at 4 characters a token.

## Run

```bash
py -3 core/scripts/hook-cost.py                     # last 20 sessions (python3 on Mac and Linux)
py -3 core/scripts/hook-cost.py --sessions 50 --top 10
py -3 core/scripts/hook-cost.py --project brain     # sessions started in the brain folder only
py -3 core/scripts/hook-cost.py --by event          # one row per hook event
py -3 core/scripts/hook-cost.py --csv > hook-cost.csv
```

## Using it

- A mod's hook must start its text with its own tag: that tag is how this script tells mods apart
- Run it before and after adding a mod; the new row is that mod's cost
- Over about 1,000 chars per prompt: fire the hook on fewer turns or cut its text
- A hook firing in every session with a fixed text belongs in AGENTS.md or a rule file instead
- Subagent transcripts are not counted; the numbers cover the main thread

## Limits

- Characters, not tokens: a token count needs the model's tokenizer
- Claude Code owns the transcript format and can change it
- Unreadable lines are skipped and counted on the first output line
- Two hooks with the same leading tag add up in one row
