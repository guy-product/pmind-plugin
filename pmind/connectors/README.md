# Connectors

A connector lets Claude read one of your work tools: tickets, meeting transcripts, chat, docs, analytics, session recordings, support, design, calendar, email, slides, product feedback, user research, feature flags, errors, data warehouse and BI, spreadsheets, whiteboards, code host. The brain asks which tool you use for each kind, one kind at a time, and records the pick so every skill knows where to read.

## Set them up

- At setup, and any time later: `/connect` in Claude Code, or `py -3 core/scripts/connect.py` (`python3` on Mac and Linux)
- Each kind gets one question, the reason the brain wants it, your current pick, and the tools to choose from
- Every kind also takes `none` (you do not use one) and `later` (ask again next run)
- For a picked tool you get how to connect it, the command when the vendor's docs give one, and a read-only test to run
- `/connect` runs the test for you when the tool is already connected in the session
- At the end it asks once whether to hide the tools and kinds you did not pick; yes writes a `hide` block to `company/connectors-extra.json`, never to the catalog
- Kinds you answered `later` stay visible; `--show-hidden` (or `--all`) lists everything, `--unhide all|KIND|TOOL` shows them again

## Where picks go

- `company/COMPANY.md` § Work tools: the Tool cell of that kind's Domain row; kinds without a row get one added
- `company/connectors.md`: kind, tool, status (connected, not tested, later, none) and date
- `py -3 core/scripts/connect.py --pending` lists the kinds left for later, one line each; `/load full` shows them
- `company/connectors-extra.json`: your own tools and kinds, and what you hid, only when you say so (§ Add your own tools)
- All three files are yours: edit them by hand any time, upgrades never touch them

## How the brain uses a connector

- Read first: skills read from the tool named in § Work tools; `none` means the skill skips that source
- Writes only with your yes: every connector in the catalog has `writes: ask`, and COMPANY.md § Write gates still applies
- No connector yet: paste exports or transcripts into `source/` and the brain reads them there

## Add your own tools

Two routes, by who should get the tool:

- Your own brain: `company/connectors-extra.json`, owner-owned, so upgrades never touch it
- Everyone's brain: [`catalog.json`](./catalog.json), engine text; send the change upstream

The extra file has the catalog's schema and `connect.py` merges it over the catalog:

- An option in a catalog category adds a tool there; one with a catalog tool's name replaces it
- A category with a new id is a new kind, asked after the catalog's
- A tool you name during `/connect` that no file lists: it asks to save it there (`"save_extra": true` in `--answers`), as kind `unknown` with the unverified connect text until you fill it
- Flags, no hand-editing: `py -3 core/scripts/connect.py --add-category ID --question "..." --domain "..."` and `--add-option CATEGORY NAME [--kind ... --connect ... --source URL --command ... --prefix mcp__x__]`
- `core/scripts/make_config.py` reads the prefixes of the tools you add there
- `py -3 core/scripts/connect.py --check-extra` and the selftest config step check the file: a broken one fails with the line to fix; a missing or empty one passes

## Add a tool to the catalog

- Add one option to its category in [`catalog.json`](./catalog.json); `connect.py` and `/connect` pick it up with no other edit
- An option lists each way to connect it (claude.ai connector, MCP server, export) with its tool prefix when the vendor's docs state one; `connect.py` writes the prefix in brackets in the Tool cell, as in `Jira (mcp__atlassian__)`, and asks which route when there are two. Add a source URL for every command or prefix
- A new kind of tool is one new category; its `domain` becomes a § Work tools row on the first pick
- Option fields: `name`, `kind` (`claude.ai connector`, `MCP server` or `export/paste`), `connect`, `test` (read-only, plain words), `reads`, `writes` (always `ask`); optional `aliases`, `command`, `source`, `prefixes` (the tool prefix per route, as in `{"MCP server": "mcp__x__", "claude.ai connector": null}`; `null` when no page states it), `can_write` (what the tool can write), `cell` (the text written to § Work tools when it differs from the name)
- A `command` or server URL goes in only with a `source`: the vendor's or Anthropic's page that states it
- No verified source: use the catalog's `unverified` text as `connect`, and no command
- `used_by` on each category names the skill, command and agent files that read its row
- `core/scripts/tests/test_connect.py` checks every option for these rules
- `catalog.json` is engine text: an upgrade shows your local edit as a conflict, so send new tools upstream too

## Privacy

- Credentials never go in the brain: no tokens, keys or passwords in any file here
- Connections live in Claude Code (`claude mcp add`, `/mcp`) or in claude.ai settings, which hold the sign-in
- A token-based server (GitHub) keeps its token in Claude Code's own config; use a read-only token
- The brain records only the tool's name and whether the read-only test passed
