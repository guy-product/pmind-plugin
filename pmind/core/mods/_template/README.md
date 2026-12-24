# mod-template

- Made by `py -3 core/scripts/new_mod.py <name>`, which copies this folder, syncs `hooks/shared/` and adds the marketplace row
- The example check denies a Write whose text holds a word from `checks.example.words` in `brain.config.json`
- Each deny names its rule from `checks.example.rule` and logs one line through `hooks/shared/fires.ts`
- Shared files: list them in `hooks/shared.list`, run `py -3 core/scripts/sync_shared.py`, never edit `hooks/shared/`
- Test: `claude plugin validate --strict core/mods/<name>` and `claude plugin test core/mods/<name>`
