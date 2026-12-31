---
description: "Set up a pmind brain in this folder, or bring an existing one up to the plugin's version. Use for /pmind:deploy, \"set up my brain\", \"install pmind here\", \"update my brain\"."
---
# /pmind:deploy

The plugin holds the whole brain at `${CLAUDE_PLUGIN_ROOT}`. This command copies it into the folder this session works in (`<folder>`), so the folder becomes the brain. Where that path shows as a variable name (Codex, Cursor, VS Code), it is the folder above this file that holds `core/VERSION`: use its full path everywhere below. The owner's files are never overwritten.

## Steps

1. **Check.** `<folder>/AGENTS.md` missing: a new brain, step 2. Present: an update, step 3.
2. **New brain.** Copy everything under `${CLAUDE_PLUGIN_ROOT}` into `<folder>` except `hooks/`, `commands/`, `.claude-plugin/plugin.json` and `.claude-plugin/icon.png` (the plugin's own files), and never over a file that is already there. `.claude-plugin/marketplace.json` is copied: the brain's docs and checks read it. First list the names `<folder>` already holds:

   ```bash
   cd "${CLAUDE_PLUGIN_ROOT}"
   find . -type f \( ! -path "./.claude-plugin/*" -o -path "./.claude-plugin/marketplace.json" \) ! -path "./hooks/*" ! -path "./commands/*" ! -path "./.in_use/*" | while IFS= read -r f; do if [ -e "<folder>/$f" ]; then echo "$f"; fi; done
   ```

   When it prints any, show the owner the list and ask: another folder, or go on and keep their files as they are (the brain then goes without its own copy of each). Then copy, skipping them:

   ```bash
   cd "${CLAUDE_PLUGIN_ROOT}"
   for f in * .[!.]*; do case "$f" in .claude-plugin|.in_use|hooks|commands) ;; *) cp -Rn "$f" "<folder>/" ;; esac; done
   m=.claude-plugin/marketplace.json; if [ -f "$m" ] && [ ! -e "<folder>/$m" ]; then mkdir -p "<folder>/.claude-plugin"; cp "$m" "<folder>/$m"; fi
   ```

   Add the row ``| `mods.marketplace` | `pmind-plugin` |`` to `<folder>/company/COMPANY.md` § Gate, so `/gates` switches the mods installed from this plugin's marketplace (it wins over the name in `marketplace.json`; mods installed from the brain folder itself need `pmind` there). When git is there, run `git init` and commit with the message "pmind brain". With Python 3.9+, run `python3 "<folder>/core/scripts/install.py" --record --brain "<folder>" --engine "${CLAUDE_PLUGIN_ROOT}"` (`py -3` on Windows): it writes `.pm-brain/install.json`, which step 3 needs to tell the owner's edits from plugin changes. Then step 4.
3. **Update.** With Python 3.9+: `python3 "${CLAUDE_PLUGIN_ROOT}/core/scripts/upgrade.py" "<folder>" "${CLAUDE_PLUGIN_ROOT}"` (`py -3` on Windows), show its plan, and run it again with `--yes` on the owner's yes. Without Python: copy only the files that `core/installer/manifest.json` does not mark `owner_owned`, as its `about` explains; a file the owner changed is shown as BEFORE and AFTER and replaced only on a yes. When `<folder>/.claude-plugin/marketplace.json` is missing, copy it from `${CLAUDE_PLUGIN_ROOT}`. No `mods.marketplace` row in `company/COMPANY.md` § Gate yet: ask, then add the one from step 2. Otherwise never touch `company/`, `personal/`, `knowledge/`, `decisions/`, `source/`, `drafts/`, `notes/`, `archive/`, `self/`, the root `INDEX.md` and `README.md`, or any `lessons.md`, except the `_SCHEMA.md` files in those folders: they are engine text and update like the rest.
4. **Load.** Read `<folder>/AGENTS.md` and follow it from here on, then `/pmind:start` to set the brain up by talking.

## Do not

- Write outside `<folder>`
- Copy over a file the owner owns
