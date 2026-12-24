# Claude Code entry

@../AGENTS.md

The operating manual is `AGENTS.md`, imported above, so every agent tool reads the same rules. Claude Code only: the rules in `.claude/rules/` load by themselves when a matching file is read or edited, `.claude/settings.json` runs the startup load and the provenance hook, and the optional mods in `core/mods/` turn rules into checks on every tool call.
