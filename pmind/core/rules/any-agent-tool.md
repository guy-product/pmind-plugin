# Any agent tool

What Claude Code does by itself and any other agent tool does by hand. What each agent loads on its own: [`docs/install.md`](../../docs/install.md) § Other agent tools.

## Commands and skills in any agent tool

Claude Code runs all of this on its own. In Codex, Cursor, Copilot, Gemini CLI, OpenCode or any other agent tool, do it by hand:

- Session start: `PM Brain startup load` text already in your context (Codex runs it as a hook once the owner trusts it): follow it. None there: run `py -3 core/scripts/startup.py` (Windows) or `python3 core/scripts/startup.py`, and follow what it prints: the files to read, the pull, the config check, the reads due today
- A command such as `/ingest` is the file `.claude/commands/<name>.md`: when the owner types the command or asks for what it does, read that file and follow it. Your skill list holds each command under the same name, as a stub in `.agents/skills/` that points at that file
- A skill is `core/skills/<name>/SKILL.md`: when an ask fits the table below, read that file and its `lessons.md`, if any, before you start
- Nothing checks you here: the source check on saves, the automatic de-slop, the gates and the mods run only in Claude Code. Keep their rules yourself: a source link on every stored claim, `/deslop` before text leaves the chat, the owner's yes before any send

Every command and when to run it: [`.claude/commands/INDEX.md`](../../.claude/commands/INDEX.md).

| Skill | Use it for |
| --- | --- |
| `stress` | Stress-test a PRD, deck or changelog before it goes out, then fix the holes |
| `whats-open` | What waits on the owner now, one ranked list |
| `notes` | Take the owner's words down verbatim, build nothing until "build" |
| `prioritize` | Score candidates, sort the owner's time, record the pick |
| `roadmap` | Build, review or change a Now, Next, Later roadmap |
| `strategy-check` | Check recent decisions and signals against the strategy |
| `discovery` | Plan, run and synthesize customer interviews |
| `metrics` | Define, lock and review KPIs; run experiments |
| `data-pull` | A read-only pull from the database or analytics tool |
| `competitors` | Track competitors and find what they ship that you do not |
| `product-map` | What the product can do, read from its code, and what changed by day and week |
| `release-notes` | The weekly changelog and launch watches |
| `deck` | Build a meeting deck from the last one of its kind |
| `prototype` | Build and hand off a prototype from a spec |
| `slack-post` | Draft a team-chat post in the owner's voice, sent only on a yes |
| `brain-audit` | Audit the whole brain for what to keep, merge, archive or fix |

## Path-scoped rules

These live in `.claude/rules/`. Claude Code loads each when a matching file is read or edited. Any other agent does not load them by itself: before reading or editing a file, read every rule below whose glob matches its path.

- INDEX cap: [`index-cap.md`](../../.claude/rules/index-cap.md), `INDEX.md`
- Drafts and archiving: [`drafts-and-archiving.md`](../../.claude/rules/drafts-and-archiving.md), `drafts/**`, `archive/**`
- Linking: [`linking-and-citing.md`](../../.claude/rules/linking-and-citing.md), `knowledge/**/*.md`, `decisions/**/*.md`
- Source preservation: [`source-preservation.md`](../../.claude/rules/source-preservation.md), `source/**`
- Schemas and INDEX upkeep: [`schemas-and-index.md`](../../.claude/rules/schemas-and-index.md), `decisions/**`, `knowledge/**/INDEX.md`, `knowledge/users/insights.md`, `knowledge/product/features/**`
