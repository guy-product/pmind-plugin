---
description: "Rerun the startup load now: read the config, pull, check for a new version, start due reads, orient. /load full adds the upkeep steps. Use for /load, \"load the brain\", \"sync the brain\", \"reload\"."
---
# /load

Opening Claude Code in the brain folder loads the brain by itself: the SessionStart hook in `.claude/settings.json` runs `core/scripts/startup.py`. `/load` reruns that load now, mid-session or after a pull.

Brain root (`<brain>`): the folder that holds this repo's `AGENTS.md`; from a copy in `~/.claude`, the path in `~/.claude/pm-brain-root`. Python: `py -3` on Windows, `python3` on Mac and Linux.

1. Run `bash <brain>/.claude/hooks/startup.sh` (or `py -3 <brain>/core/scripts/startup.py --source load`) and do what it prints, in order: read the files it names, start the due reads (§ Recurring reads), then give the orientation it asks for
2. What it does, so nothing here repeats it:
   - Pulls `origin` only when a remote named `origin` exists and no tracked file has changes: a fetch plus a fast-forward, never `git pull`, force, stash or reset. No `origin`: the brain lives on one computer and nothing is said
   - Checks `upstream`, the public repo, for a new version and prints one line; never merges from or pushes to it
   - Rebuilds `brain.config.json` when `make_config.py --check` says it is stale
   - Names machine sync only when PERSONAL.md § Machine sync names a sync repo ([`docs/machine-sync.md`](../../docs/machine-sync.md))
3. Every `FAILED:` line goes at the top of the orientation, verbatim, as a step for the owner
4. `/load full`: then run § Full, each step only when its setting is on or its check finds something broken

Never asks about copying commands into `~/.claude`: in the brain folder the commands and the `.claude/skills/` stubs already work. To use them from other folders: [`docs/install.md`](../../docs/install.md) § What lands outside the brain folder.

## Full

1. **Rules check.** `bash <brain>/core/scripts/selftest.sh --inbox "<inbox>"`. The inbox is `~/.claude/projects/<the session's start folder, each character that is not a letter or digit written as ->/memory`; work it out each run. Each line under the `rules` row is a rule the owner wrote that never loads: surface it, never index it silently. Exception: every such rule written in the last 7 days on another machine gets indexed, one line saying so. Other failed rows: one line each. Then `py -3 <brain>/core/scripts/connect.py --pending` and list what it prints
2. **Silent edits**, only when `receiptsDir` is set in `brain.config.json`: § Silent edits
3. **Done-log**, by PERSONAL.md § Cadence settings, the done-log row. Commit only `knowledge/org/done-log.md`, by path
   - Built by a script: run it weekly (first day of the work week, or the newest section of `knowledge/org/done-log.md` is 7 or more days old) with the arguments that row names; never add rows by hand
   - By hand (the default): each INDEX thread whose canonical file is untouched 3+ days (`git log -1 --format=%cs -- <file>`) and has no row gets one row as Left
4. **Later gates**, only when `py -3 <brain>/core/scripts/gates.py next --include-later` prints an id: ask its `gates.py ask-text <id>` question, run `gates.py set <id> on|off|later` with the answer, then ask the one `next --include-later --after <id>` prints. Once per `/load full`; the owner says stop or asks for other work: stop
5. **Mods**, only when mods are installed: `py -3 <brain>/core/scripts/mod_versions.py --brain <brain> --fix` updates each mod whose version moved. Its `FAILED:` lines go at the top; an updated mod is live after a restart, said in one line

## Recurring reads

The rows of [`knowledge/org/recurring-reads.md`](../../knowledge/org/recurring-reads.md); PERSONAL.md § Cadence settings turns them on by name, and `startup.py` lists the ones due. Each due row runs as its own background `research` agent, briefed with its row name; do not wait. Each covers everything since that row's last run.

- A row a runner owns (a scheduled job named in the row) never runs in the session: `startup.py` names it only when the runner missed a run; then start the runner
- Chat mentions: the brain's one chat sweep, [`/brief`](./brief.md) § Chat sweep; it files new asks into `knowledge/org/waiting-on-owner.md` and sets this row's last run. Skipped when the daily brief runs today
- Meeting ingest: a digest per meeting in `knowledge/org/meetings/` (internal) or `knowledge/users/voc/calls/` (customer), each point routed to its canonical file
- Open-items check: the [`whats-open`](../../core/skills/whats-open/SKILL.md) skill's steps 4, 5 and 10 on the waiting list; no chat search and no reply
- Product changes: the [`product-map`](../../core/skills/product-map/SKILL.md) skill § C
- Release notes: the [`release-notes`](../../core/skills/release-notes/SKILL.md) skill for the week. Competitor refresh: the [`competitors`](../../core/skills/competitors/SKILL.md) skill § B
- Daily brief: [`/brief`](./brief.md), started after the other reads
- Brain prune: runs in the session, not as an agent, since the owner picks. `py -3 <brain>/core/scripts/scores.py score`, then `py -3 <brain>/core/scripts/scores.py prune` (`python3` on Mac and Linux); in the orientation, one line: how many candidates and the `drafts/` file it names. When the owner asks, show the top candidates from that file as one list, with the newest `drafts/*-corrections.md` (the corrections job's picks: `Recurred:` dates, lessons, new rules) beside it when one exists; apply the corrections picks they name with `corrections.py apply <draft> --pick <numbers>`, and archive only what they pick, per [`core/skills/_learn.md`](../../core/skills/_learn.md) § Monthly prune. Then `py -3 <brain>/core/scripts/progress.py build`, the local progress page (PERSONAL.md § Cadence settings, `Progress page:`). `prune` sets the row's Last run itself; `startup.py` names this row as "runs in the session"
- Every read: dates and IDs per [`core/rules/dates-and-ids.md`](../../core/rules/dates-and-ids.md); items with no home parked per [`core/rules/unclear-items.md`](../../core/rules/unclear-items.md); read only on chat, tickets and transcripts, never post, react or edit

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only on chat, tickets and transcripts.
Brain: <brain>. Read <brain>/.claude/commands/load.md § Recurring reads and <brain>/knowledge/org/recurring-reads.md, row "<read>".
First, only when the brain has an origin remote: git fetch -q origin && git merge --ff-only origin/<branch> (never git pull, never upstream). If the row's last run is now today, stop and report "already run today".
Cover everything since its last run, <date>. Write only the files that row names, then set its last run to today.
No clear home for an item: park it per <brain>/core/rules/unclear-items.md § Park it. Never ask anyone or send.
Commit: per <brain>/personal/PERSONAL.md § Agents, Agent commits. "own files by path": git add the new files, then git commit -m "<read> <today>" -- <paths>, only those files. "main session" (default, or no row): commit nothing, end the report with the paths you wrote. Never git commit -a. Never stash, checkout, restore, reset or clean.
Report: new items for the owner, one line each (who, what they asked, where it was filed). Then the unclear lines you parked.
```

## Silent edits

When the owner changes a de-slopped text before sending it, each change is a writing rule they never said. Pending: receipts from the last 14 days (one file per draft `core/scripts/ship.py` passed) whose `kind` is not `deck` and whose `goesTo` (the draft's `goes_to`) is not the owner or a README, and whose sha is not under `## Compared receipts` in the deslop lessons file (the `deslop` Skill rules row, else `<brain>/.claude/commands/lessons/deslop.md`). One background `research` agent per 10 receipts.

- Find the sent version read-only: the owner's chat post after the receipt date, by a run of 4 to 6 distinctive words (fold curly quotes, ignore lost bold); a ticket by its title, compared only with its text from the day it was posted
- Diff word by word. Each cut or swap is one lessons line with source "silent edit", both versions quoted. Numbers, names, ids and cuts over 6 words are content: leave them out. Then add the sha under `## Compared receipts`; not found stays pending
- The same cut in two sends moves into its step, per [`core/skills/_learn.md`](../../core/skills/_learn.md)

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only on chat and tickets: never post, react or edit there.
Brain: <brain>. Read <brain>/.claude/commands/load.md § Silent edits and follow it.
First, only when the brain has an origin remote: git fetch -q origin && git merge --ff-only origin/<branch> (never git pull, never upstream).
Your receipts, and only these: <up to 10 shas>. Search for every one before reporting.
Commit: per <brain>/personal/PERSONAL.md § Agents, Agent commits. "own files by path": only the deslop lessons file, by path (git add it first when new). "main session" (default, or no row): commit nothing and name the file in the report. Never git commit -a. Never stash, checkout, restore, reset or clean.
Report one line: receipts compared, edits logged, skipped and why, and each receipt not found.
```

## Notes

- `/load` commits only what the reads, silent edits and done-log write, each by path, never `-a` (PERSONAL.md § Agents, `Agent commits: main session`: the main session commits the paths each agent reports); it pushes only to `origin`, never to `upstream`, and only when PERSONAL.md § Commits, the `Push after commit:` row, is `to origin when it exists` (the default is `only on ask`: no push)
- Background by default: work that takes more than a moment runs in the background and control comes back to the owner; work that needs a login or a decision runs in the foreground, said in one line

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/load.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
