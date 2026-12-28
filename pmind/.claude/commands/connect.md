---
description: "Connect the owner's work tools one kind at a time (tickets, meeting recorder, chat, docs, analytics, session recording, support and CRM, design, calendar, email, slides, product feedback, user research, feature flags, errors, warehouse and BI, spreadsheets, whiteboards, code host), test each with a read-only call, and record the picks in company/COMPANY.md § Work tools and company/connectors.md. Use for /connect, \"connect my tools\", \"set up connectors\", \"connect Linear\", \"which tools are connected\", and for the later lines /load full shows."
---
# /connect

The talking version of `core/scripts/connect.py`. Same catalog, same writes: the tools live in `<brain>/connectors/catalog.json` merged with the owner's `<brain>/company/connectors-extra.json`, and the writes go through `connect.py --answers`. Brain root: see [`load.md`](./load.md). What a connector is and how to add one: [`connectors/README.md`](../../connectors/README.md).

## Steps

1. **Read.** Load `<brain>/connectors/catalog.json` and `<brain>/company/connectors-extra.json` when it exists (its options join or replace the catalog's by name, its new categories come last, its `hide` block hides what the owner did not pick; "all" or "show hidden" shows them), `<brain>/company/COMPANY.md` § Work tools and `<brain>/company/connectors.md` when it exists. When § Company says `Name: none`, say once: "No company set: recording your personal tools."
2. **Pick the kinds to ask.** Default: every category with no row in connectors.md, plus every `later` row. "connect X" or a named kind: that one only. "all": every category.
3. **See what the session has.** List the MCP tools this session can call. Group them by prefix (`mcp__claude_ai_Linear__`, `mcp__linear-server__`). A prefix that matches a catalog option is "already connected"; name it when you ask.
4. **Ask one kind at a time.** Per category, in catalog order:
   - Say the title, the `question` and the `why`
   - Show the current pick: the § Work tools cell when it holds a value (not `<...>`), else the connectors.md row
   - List the options by name, then `none` and `later`; the owner may name a tool not in the list
   - Wait for the answer before the next kind; never answer for the owner or guess from other files
5. **Connect a picked tool.**
   - Already connected: run the option's `test`, read only, and show one line of what came back
   - Not connected: give the option's `connect` text and its `command` when it has one, then ask "connected? (y/n/later)"
   - Never run `claude mcp add` or change Claude Code settings yourself; the owner runs the command
   - After a yes, run the test when the tools show up in this session; a test that fails records `not tested`
   - Never call a write tool to test; a test reads one recent item and stops
6. **Record.** Write the answers as JSON to a temp file outside the brain (the session's scratch folder): `{"tickets": {"tool": "Linear", "status": "connected"}, "meetings": "later", "email": "none"}`. Status is `connected` only when the read-only test passed this session; otherwise `not tested`. A tool reached through a prefix other than the claude.ai default goes in with it: `"Jira (mcp__atlassian__)"`. Then run:

   ```bash
   py -3 <brain>/core/scripts/connect.py --answers <file>     # python3 on Mac and Linux
   ```

   A tool no file lists: ask "Save <tool> to company/connectors-extra.json so it is offered next time? (y/n)"; a yes adds `"save_extra": true` to its answer object.
   At least one tool picked: ask once "Hide the tools and categories you did not pick, so /connect shows only yours? (y/n)" and add `"prune": true` or `false` at the top level. `later` kinds stay visible; `connect.py --unhide all` undoes it.

   Show the lines it prints. Exit 2 means a bad category or status, or a broken extra file: fix the JSON, run again.
7. **Close.** One line per kind: tool and status. Then the `--pending` lines, so the owner sees what comes back next time.

## Limits

- Reads only. A connector's writes follow COMPANY.md § Write gates and the owner's yes, as everywhere else
- No credential, token or key goes in any brain file or in the answers file
- The catalog and the extra file are the one list of tools and commands; never give a command or server URL that is not in them

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/connect.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
