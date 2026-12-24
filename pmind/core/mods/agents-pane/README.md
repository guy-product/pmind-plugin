# agents-pane

A side pane, Agents: every agent launched in this session.

- Agents: status (`run`, `done`, `fail`), agent type, goal and elapsed time. Running agents first, newest first, then finished ones, the most recently ended first; finished rows fill what is left of 15
- The pane opens once by itself at the first agent launch. `/agents` and `/agents-pane` open it again
- A band above the prompt shows each running agent in its type's colour, at most 6 rows, then "+N more"
- Each Agent row in the transcript gets a bar in its type's colour. Colours come from config `agentColors` (`{ type: colour name }`), then from the `color:` line of `~/.claude/agents/*.md`, which wins

What waits on you is the `whats-open` skill (`core/skills/whats-open/SKILL.md`) and `core/rules/open-items.md`, not this pane.

No `brain.config.json`: the built-in colours stand and the pane works the same.

## Setup

```bash
claude plugin install agents-pane@pmind
```

## How it works

It is a function-hooks plugin. `hooks/register.tsx` hooks `session.start` (colours, the tick timer) and `turn.complete` (finished rows); `agent.spawn` adds and updates agent rows; `ui.render` draws the pane, the band above the prompt and the Agent row bars. It uses the shared `brain-config.ts` (`hooks/shared.list`).

## Running the tests

`claude plugin test core/mods/agents-pane`
