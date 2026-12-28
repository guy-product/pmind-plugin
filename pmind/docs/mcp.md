# The brain as an MCP server

Ask the brain from Claude Desktop, Claude Code or any other MCP client, with no terminal. The server is `core/scripts/mcp_server.py`: Python 3, standard library only, nothing to install.

It only reads. It sees `knowledge/`, `decisions/`, `source/`, `notes/` and `drafts/`, and nothing else: never `self/`, `personal/`, a folder in the `Brain` row of PERSONAL.md § Private paths, or a file outside the brain. It writes nothing and runs no git.

## Tools

| Tool | What it does | Ask it like |
| --- | --- | --- |
| `about` | Returns this page | "What can the brain do?" |
| `search` | Lines that hold every word of the query, with file, line number and the heading above. One folder with `folder` | "Search the brain for export pricing" |
| `read` | One file by its path from the brain root; one heading and what is under it with `section` | "Read decisions/2026-01-05-export.md, section Backing evidence" |
| `check_answer` | Keeps each line or sentence of a drafted answer that cites a file in the folders above that exists or a said, relayed, measured, code or local tag; drops the rest; "Not in the sources." when nothing is left | Runs on its own when the model follows the server's instructions |
| `check_quotes` | Every quote of 20+ characters in a text must be word for word in one `source/` file | "Are these quotes really in source/interviews/2026-01-02-birch.md?" |
| `fix_shipped` | Open customer pain themes in `knowledge/users/insights.md` whose fix already shipped, for you to close, keep open or call wrong. Closes nothing | "Which customer pains might already be fixed?" |

The server tells the model, when it connects: call `about` first, answer a lookup only from what `search` and `read` return, and run `check_answer` before showing the answer. In `check_answer`, write links from the brain root: `decisions/<file>.md`, not `../decisions/<file>.md`.

## Connect it

Use the full path of your brain folder in place of `<brain>`. On Mac and Linux use `python3` in place of `py` and `-3`.

### Claude Desktop

Settings, Developer, Edit Config opens `claude_desktop_config.json`. Add the server under `mcpServers`, save, and restart Claude Desktop:

```json
{
  "mcpServers": {
    "pm-brain": {
      "command": "py",
      "args": ["-3", "<brain>/core/scripts/mcp_server.py", "--brain", "<brain>"]
    }
  }
}
```

The tools then show under the tools menu in a new chat.

### Claude Code, from another folder

Inside the brain folder Claude Code reads the files itself and needs no server. From anywhere else:

```bash
claude mcp add pm-brain -- py -3 <brain>/core/scripts/mcp_server.py --brain <brain>
```

Then ask "use pm-brain: what did we decide on export?".

### Check it runs

```bash
py -3 -m unittest core/scripts/tests/test_mcp_server.py
```

## What it does not do

- Write, edit or commit. Changes to the brain still go through Claude Code in the brain folder, where the provenance hook checks every write
- Serve the slash commands and skills (`/review`, `/deslop`, stress). Those are Claude Code files
- Work for anyone off this machine. It runs locally over stdio. People on claude.ai would need a hosted server with a sign-in, which this is not
