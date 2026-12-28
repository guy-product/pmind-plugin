# save-check

Know at a glance whether it is safe to close the session: the brain, and any other repo you list, committed and pushed.

## What it shows

- A line above the prompt: each repo as `saved`, `N unsaved` or `N unpushed`
- `all saved, safe to close` when every repo is clean
- `/saved`: the same counts plus the first 5 unsaved files per repo
- A warning on the next prompt when a mod changed this session but its version did not

Unsaved means files in `git status`. Unpushed means commits ahead of the upstream. The line refreshes every 60 seconds and after each main turn, and stays hidden when git cannot run or no repo is found.

### The version-bump warning

Without a version bump, `claude plugin update` treats a mod as up to date, so installed copies never get the change. save-check watches edits under the mods folder: Write, Edit, MultiEdit, and shell commands that name a mod folder and change it in git. For a shell command it compares what git shows for the folder before and after, so a command that only reads a folder with older uncommitted changes adds no warning. A new mod, with no `plugin.json` before its first edit, is skipped.

## Setup

```bash
claude plugin marketplace add <path to your brain folder>
claude plugin install save-check@pmind
```

Run `/reload-plugins` in an open session. To work on the mod itself, `claude --plugin-dir core/mods/save-check` loads it for one session. Tested on Claude Code 2.1.330.

## Config

The first repo is `brainRoot` from `brain.config.json` (see [`docs/mods.md`](../../../docs/mods.md)). Generate the file with `py -3 core/scripts/make_config.py` (`python3` on Mac and Linux).

The file is found in this order ([docs/mods.md](../../../docs/mods.md) § Config lookup): `PM_BRAIN_CONFIG`, then `BRAIN_CONFIG`, then `brain.config.json` in the session folder or a folder above it, then the `pm-brain.json` pointer that `make_config.py --register` writes (in the `.claude` folder of `PM_BRAIN_HOME`, or in `CLAUDE_CONFIG_DIR`, when set; then in `~/.claude`). No file found: it shows the repos in the options, else the working directory's repo. Inside a brain with no file, one toast per session says to run `core/scripts/make_config.py`.

Options, in `/config` or `settings.json` under `pluginConfigs["save-check@pmind"].options`:

| Option | Default | What it does |
| --- | --- | --- |
| `repos` | empty | Extra repo paths shown after the brain. Relative paths start at the working directory. Paths that do not exist are skipped. |
| `versionCheck` | `true` | Turns the version-bump warning on or off. It runs only if the mods folder exists. |
| `pluginsFolder` | `core/mods` | The folder holding one mod per child folder. Relative paths start at `brainRoot`. |

## Trust

- It runs git read commands only: `status`, `rev-list`, `rev-parse`, `diff`
- It never commits, pushes or changes a file
- It never takes the index lock (`--no-optional-locks`)

## Running the tests

```
claude plugin test core/mods/save-check
```

The tests answer every git call and file read themselves, against made-up paths, so they never touch a real repo.
