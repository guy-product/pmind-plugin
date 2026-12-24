# shared

The hook files more than one mod uses, one copy each. Not a mod and never installed.

- Edit here only; plugins cannot import each other, so each mod carries a copy
- A mod lists the files it uses in `core/mods/<mod>/hooks/shared.list`, one name per line; an empty list is fine
- `py -3 core/scripts/sync_shared.py` copies each listed file, and every shared file it imports, to `core/mods/<mod>/hooks/shared/`
- `py -3 core/scripts/sync_shared.py --check`, a selftest step, fails on a copy that differs, is missing or is stale
- Tests: `claude plugin test core/mods/shared`; `hooks/` holds an empty module only so that command runs

| File | What it holds | Used by |
| --- | --- | --- |
| `brain-config.ts` | finds and reads `brain.config.json`; `checkRule(config, id)` reads `checks.<id>.rule` | every mod with hooks but next-steps |
| `scope.ts` | `acts()`: whether the session is inside the brain (the brain root, a folder below it, or the home folder itself), or config `scope` is `global`; imports `brain-config.ts` | gate, context |
| `combine.ts` | `chain()`: several modules' hooks on one event, in order, each with its own next and catch | gate, context |
| `prompt.ts` | `isMachinePrompt`, `isOwnerPrompt`, `isOwnerPromptStrict`: whether a prompt is the owner's or machine-made | gate, reply-check, context, auto-title |
| `correction.ts` | `isCorrection`: whether the owner's prompt corrects the model; imports `prompt.ts` | reply-check, context |
| `tickets.ts` | ticket and PR id patterns; team keys from config `ticketPrefixes` | gate, reply-check |
| `python.ts` | finds a real python, skips Store stubs, reports a missing one | reply-check |
| `shell.ts` | quote-aware Bash reading, paths | gate |
| `fires.ts` | `fire()`: one line per check fired to `<fires dir>/<YYYY-MM>.jsonl`, the dir `core/scripts/ship.py` uses (config `fires.dir`, else `<brain>/.pm-brain/mod-fires`; no config, no log); never throws; imports `brain-config.ts` | every mod with checks |
| `checks.ts` | `runChecks()` and the checks.json reader, the TS twin of `core/scripts/checks/lib.py` (schema: `core/scripts/checks/SCHEMA.md`) | gate, reply-check, context |
| `artifacts.ts` | `publishKind()`: whether an artifact call is a first publish or a sharing change (a republish passes) | context, gate |
