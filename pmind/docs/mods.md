# Mods

Mods are Claude Code plugins with hooks: they turn rules the model can forget into checks that run on every tool call. There are 8, one plugin per folder in the brain's `core/mods/` folder (`core/mods/_template/` and `core/mods/shared/` are the starting point and the shared code, not mods). All but next-steps read one shared config, `brain.config.json` at the brain root, generated from the config files.

## Installing a mod

```bash
claude plugin marketplace add <path to your brain folder>     # once; the brain folder is a local marketplace named pmind
claude plugin install <name>@pmind                          # once per mod
```

- `<name>` is the mod's folder name, such as `gate`
- A mod changed in a new version: `/load full` step 5 runs `core/scripts/mod_versions.py`, which updates each installed mod whose version moved
- To work on a mod's code, load it for one session from the brain folder: `claude --plugin-dir core/mods/<name>`

## brain.config.json

```json
{
  "brainRoot": "<absolute path, or relative to this file's folder>",
  "owner": { "name": "<PERSONAL.md § Owner>", "chatHandle": "<@handle>" },
  "people": ["<COMPANY.md § People and roles, names>"],
  "agentTypes": ["audit", "fix", "research", "code-read", "prod-pull"],
  "writeGates": { "ask": ["<tool connector prefixes>"], "deny": ["<tools never written>"], "yesCovers": { "session": [] } },
  "ticketTool": { "connectorPrefix": "<mcp__...__>", "bulletMarker": "*", "noDates": true, "noAssignees": true },
  "chat": { "connectorPrefix": "<mcp__...__>", "sendTools": ["<send tool names>"] },
  "writing": { "emDashes": "allowed", "bareLines": false, "bulletPeriods": "keep", "bulletCeiling": 30, "floorPercent": 10,
               "emoji": "none", "exclamation": "allowed", "prdHeaders": "template", "neverWords": [], "deslop": "always" },
  "replies": { "callsPerQuestion": "all in one ask", "freeTextPointer": false },
  "autonomy": { "newIdea": "save and ask" },
  "deck": { "slides": "" },
  "index": { "maxBytes": 15360, "maxLines": 160 },
  "fanOut": { "threshold": 8, "block": false },
  "draftsDir": "drafts",
  "receiptsDir": "~/.claude/deslop-receipts"
}
```

- `fanOut.threshold`: solo main-thread tool calls before the context mod's fan-out nudge; `0` turns it off
- `fanOut.block`: `true` denies one call at twice the threshold; `false` or unset sends a second note instead
- `fanOut.limit`: one sentence the fan-out note adds on how many agents may run at once, for example "Keep total machine CPU under 90%."
- `checks.<id>.off`: `true` turns the context mod's fan-out, correction or mid-task note off, or its publish check (`artifact-publish`)
- `checks.<id>.mode`: `"on"`, `"log"` or `"off"` for the context mod's fan-out, correction or mid-task note; `"log"` detects and writes the fire line (answer `allow`, detail the prompt's first 120 characters) but shows no note; a mode set wins over `off`. Set it in PERSONAL.md or COMPANY.md § Check settings: Check `correction`, Setting `Mode`, Value `` `log` ``; `make_config.py` writes it, no rule needed
- `autonomy.newIdea`: `build` makes the context mod's mid-task note treat a new idea as a go; `save and ask` (default) saves it and asks
- `deck.slides`: the slide range ship.py checks a deck against (`4-5`); empty (default) checks nothing
- `writing`: PERSONAL.md § Writing taste and § Tightening strength; deslop.py, ship.py, deslop_facts.py and the checks.json rows (`whenConfig`, `unlessConfig`, `configWords`) read it, so taste is set there and nowhere in the engine
- The file is generated per brain and git ignores it

## make_config.py

`python3 core/scripts/make_config.py` in the brain root writes `brain.config.json` and, next to it, `checks.json`: the layers' check rows merged. With no `checks.json` the gate, reply-check and context mods run no row check, and say so once. A bad row is a warning and leaves the last `checks.json` in place. Same inputs, same bytes out.

| Key | Comes from |
| --- | --- |
| `owner` | PERSONAL.md § Owner |
| `people` | COMPANY.md § People and roles, the Name column |
| `agentTypes` | the files in `.claude/agents/`, else the default list |
| `writeGates` | COMPANY.md § Write gates, mapped to connector prefixes. By default every tool in § Work tools is in `ask`, with or without a company; `- Writes without asking: <tool, tool>` under § Write gates opts one out |
| `writeGates.yesCovers` | COMPANY.md § Write gates, the `One yes covers:` row. `session` lists the tools whose yes covers later writes to them in the session: `[]` none, each write asks (`that piece of work`, the default); `["*"]` every tool (`that tool for the session`); `["ticketTool"]` or connector prefixes for `that tool for the session, the ticket tool only; every other tool asks each time`. A row it cannot read gives `[]`; `make_config.py --check` and the selftest config check name it |
| `gate.docsPrefixes` | The Docs and specs row's prefixes: a page create or update there is a publish send and needs a ship receipt |
| `testAccounts` | company/data.md § Test accounts to exclude (the table COMPANY.md's "Test accounts to exclude from metrics" line points at); the gate denies a shared data file row naming one. None listed: that check is off |
| `gate.data.sourceBreaks` | company/data.md § Data source breaks, one ``- <YYYY-MM-DD>: `<files word>` <what changed>`` line per break; the gate warns when a shared data CSV whose path holds the word spans the date. None listed: that check is off |
| `paths.productTerms` | COMPANY.md § Company "Product terms file" (default `company/product-terms.md`), read by the names check |
| `ticketTool` | COMPANY.md § Work tools, "Tickets and projects"; the bullet marker from COMPANY.md § Ticket defaults (a brain set up before that line existed falls back to a "Bullet marker in the ticket tool" line in PERSONAL.md § Writing taste); `noDates` and `noAssignees` from § Write gates |
| `chat` | COMPANY.md § Work tools, "Team chat" |
| `writing` | PERSONAL.md § Writing taste and § Tightening strength; the gate and reply-check mods read it through the checks.json rows, the gate PRD check reads `prdHeaders`. `ticketTool.bulletMarker` is read by `core/scripts/ship.py` for the ticket kind |
| `index` | `.claude/rules/index-cap.md` |
| `replies` | PERSONAL.md § Replies: Calls per question, Free-text pointer in questions; for a check row's `whenConfig` |
| `autonomy` | PERSONAL.md § Autonomy setting, New idea mid-session (`build` only under Act and tell) |
| `deck` | company/deck.md § Deck look, Slide count for a meeting deck, as `lo-hi` |
| `fanOut` | PERSONAL.md § Agents: Fan-out threshold, Fan-out limit, Fan-out deny at twice the threshold |
| `gate` | COMPANY.md § Gate (a Key and Value table of dotted keys, plus its `### Ticket wording` table), then PERSONAL.md § Gate over it: the gate mod's own values |
| `draftsDir`, `receiptsDir` | defaults |

The other keys (`layers`, `rulesRoots`, `agentLines`, `deniedAgentTypes`, `replyExamples`, `titles`, `private`, `machines`, `paths`, `repos`, `generatedFiles`, `locks`, `ticketPrefixes`, `templates`, `checks`, `agentColors`, `browser`, `commits`, `fires`) and the setting each comes from are listed in the header of `core/scripts/make_config.py`.

- A `<...>` placeholder or `none` counts as unset and takes the default
- Chat tools: Slack, Teams, Google Chat, Discord and Mattermost map to a connector prefix
- Only the Slack send tool names are confirmed; for the others, the script writes its best guess and warns. Until you confirm them with `--tools` or under `"overrides"`, the send gate and de-slop gate may miss a send
- `--tools <file>`: the session's real tool names, one per line; every send, post or reply tool under the chat prefix becomes `chat.sendTools` (drafts excluded), kept under `overrides.chat` when it differs from the built-in names
- A Tools cell can name its own prefix, such as `Mattermost (mcp__mattermost__)`, so a self-hosted `mcp__<server>__` works like a claude.ai `mcp__claude_ai_<Name>__` connector
- An unknown tool name warns and leaves its prefix empty
- `--check` exits 1 when the file is missing or stale, 3 when it is current but a check has a problem, such as no rule; `--stdout` prints it and writes nothing
- `--register` also writes the `~/.claude/pm-brain.json` pointer, for sessions started outside the brain

### Overrides

Hand edits go under `"overrides"` in `brain.config.json`. That object is kept on every run and merged over the generated values, key by key. Anything outside it is regenerated.

```json
{
  "overrides": {
    "chat": { "sendTools": ["mcp__mattermost__create_post"] },
    "fanOut": { "threshold": 12 }
  }
}
```

## Config lookup

Every mod finds the file the same way, first hit wins:

1. `PM_BRAIN_CONFIG`, a path to the file
2. `BRAIN_CONFIG`, a path to the file
3. `brain.config.json` in the session folder or a folder above it
4. `pm-brain.json`, the pointer `{ "brainConfig": "<path>" }` that `make_config.py --register` writes to `~/.claude`. A mod looks in Claude Code's config folder first: `PM_BRAIN_HOME/.claude` when set, else `CLAUDE_CONFIG_DIR`; then `~/.claude`

- A variable that names a missing file is skipped
- No file, or one that does not parse: the mod passes every call and shows one hint to run `core/scripts/make_config.py`. command-fixes, auto-title and agents-pane need no config: they keep working and show no hint. next-steps reads none. save-check shows the hint and keeps working from its own options
- The loader is one file, `core/mods/shared/brain-config.ts`; `core/scripts/sync_shared.py` copies it, and the other shared hook files a mod lists in `hooks/shared.list`, into the mod's `hooks/shared/`, so each installs alone; `bash core/scripts/selftest.sh` runs `sync_shared.py --check`, which fails when a copy differs ([`core/mods/shared/README.md`](../core/mods/shared/README.md))
- A new mod starts from `core/mods/_template/`: `py -3 core/scripts/new_mod.py <name>`

## Where a mod acts

- The gate and the context mod's session notes act when the session folder is the brain root, a folder below it, or your home folder itself. A folder below home that is not in the brain is outside. The session folder is where the session started, or where `/cd` or a worktree move took it; a shell `cd` does not change it. reply-check acts in the brain root and below it only
- The pointer from `--register` lets a session outside the brain find the config; it does not turn the gate on there. In your other projects the gate denies nothing, asks nothing, answers no permission dialog and writes nothing
- The gate does not guard the brain's files from a session in another folder. Open the session in the brain, or in your home folder, for work on them
- To have these mods act in every project, set `"scope": "global"` under `"overrides"` and run `make_config.py`. The gate then answers permission dialogs in every project too

## The mods

| Mod | What it does |
| --- | --- |
| [gate](../core/mods/gate/README.md) | One door before every tool call, every value from `brain.config.json`: the lock table (sends, deletes, history rewrites, private files), denied agent types, write gates, and the send door (ticket guard, PRD checks, a ship receipt on any send of draft text) |
| [reply-check](../core/mods/reply-check/README.md) | Checks each main-thread reply at turn end and each question dialog against the check rows; a short list of hard rules blocks once, the rest warn on the next prompt |
| [context](../core/mods/context/README.md) | What the model reads, never what it may do: rules whose `loads_on` glob matches a touched file, agent lines on each subagent start, the fan-out nudge, the gate picker and the publish check (an ask before a first publish or a sharing change); the brain pull at session start is `core/scripts/startup.py`'s |
| [command-fixes](../core/mods/command-fixes/README.md) | Rewrites known-bad shell commands before they run, such as BSD `sed -i` on the Mac or `clip.exe` in Git Bash |
| [auto-title](../core/mods/auto-title/README.md) | Names an untitled session from its first prompt, then renames it when the work moves on; a title you set stays |
| [next-steps](../core/mods/next-steps/README.md) | Suggests up to three next prompts after each turn; press 1, 2 or 3 to put one in the prompt box |
| [agents-pane](../core/mods/agents-pane/README.md) | An Agents pane listing every agent of the session with its status, type, goal and time, and type colours on the band and Agent rows |
| [save-check](../core/mods/save-check/README.md) | A line above the prompt showing whether the brain and your other repos are committed and pushed; `/saved` for details |

Files mods keep under `~/.claude`: `state/gate/` (the gate's send state), `permission-watch/` (the gate's log of permission dialogs) and `auto-title/` (title rules, and your comments on titles word for word; config `titles.rulesFile` names another file). Delete them by hand after removing the mods. `core/scripts/ship.py` keeps `deslop-receipts/` there (ship receipts, `receiptsDir`), with or without mods. Fire logs (one line per check that fired: the mods, `core/scripts/ship.py` and `core/scripts/artifact_gate.py`) go to config `fires.dir`, else `<brain>/.pm-brain/mod-fires/` (gitignored); with no config found, nothing is logged. Config `meetingLinks` (under `overrides`) lists regexes for meeting links whose first group is the meeting id; the default matches `meeting:<id>`.

## Ship receipts

A receipt is `<receiptsDir>/<sha256>.json`, written by `core/scripts/ship.py` when a draft passes every check; any edit voids it, and a later run that blocks the same text removes it. The gate and reply-check mods read it before a send of draft text.

## Rules for every mod

- Fail closed only on the gated action; any internal error passes unrelated calls
- Every mod has tests, and its version is bumped on every change
- A fix to a mod that shows brain data is checked by running its parser on today's real file and confirming the expected change shows; a passing fixture test is not enough
- No company names, paths or people in mod code: everything company-specific comes from `brain.config.json`
