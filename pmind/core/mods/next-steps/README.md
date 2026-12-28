# next-steps

After each turn, suggests up to three next prompts above the input box.

```
next:
  1: run the tests you just wrote
  2: do the same for the settings page
  3: /code-review high
  4: all of the above
  0: dismiss
```

Press `1`, `2` or `3` from an empty prompt box (or click one) and that prompt is written into the box as a draft. Edit it, then press Enter yourself. The next number after the last suggestion (all of the above: `4` after three, `3` after two) puts every suggestion in the box at once, numbered, one per line; it shows when there are two or more. `0` dismisses. The top suggestion also shows as the box's dim ghost text, so Tab takes it.

The plugin never submits a prompt on its own.

## Setup

```bash
claude plugin install next-steps@pmind
```

## How it works

It is a function-hooks plugin (`hooks/register.tsx`):

- `turn.complete`: forks the session with `$.model.fork` to ask for likely next prompts. The fork shares the session's prompt cache, so it costs about one short reply. Skipped after a subagent's turn, and while any agent is still running.
- `$.command.list`: the session's skills and slash commands (plugin, user and MCP ones with their descriptions) go into the fork's question, so a suggestion can be `/skill arguments`. A suggestion that names a command the session does not have is dropped.
- `ui.render` on `AbovePrompt`: draws the suggestions as buttons.
- A press calls `$.prompt.fill`; the top suggestion goes to `$.prompt.suggest`.
- `turn.start`: hides the suggestions.

Suggestions draw in the terminal. Other surfaces show nothing.

## Options

| Option | Default | What it does |
| --- | --- | --- |
| `minAnswerChars` | `80` | Skip suggestions after answers shorter than this |
| `suggestSkills` | `true` | Tell the suggester which skills and slash commands the session has |
| `excludeCommands` | `["save", "saved"]` | Commands never to suggest: left out of the suggester's list, and a suggestion that starts with one is dropped |

## Credit

Forked from `next-steps` 1.0.0 by Thariq Shihipar in [anthropics/claude-plugins-community](https://github.com/anthropics/claude-plugins-community); its `.claude-plugin/plugin.json` declares the MIT license, and that repository is under the Apache License 2.0. This folder keeps both notices: [`LICENSE`](LICENSE) (MIT, with the original author's credit) and [`LICENSE-APACHE`](LICENSE-APACHE); the pmind LICENSE at the repo root does not cover it. Added here: the `excludeCommands` option, the all of the above button, and no suggestions after a subagent's turn or while an agent is still running.
