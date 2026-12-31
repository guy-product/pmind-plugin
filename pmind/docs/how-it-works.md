# How the brain works

For a product manager who has never seen it. Ten minutes to read.

## What it is

- A folder of plain markdown files, kept in git, on your own machine; what Claude reads in a session goes to the model, as with any Claude Code use ([Data and privacy](privacy.md))
- Claude Code reads it before it works for you and writes back to it after
- It remembers your company, your product, your customers and your calls
- You stop re-explaining context in every chat
- Every claim in it points to the input it came from, so you can check it

You get it with one command that clones this repo and runs `brain/core/scripts/deploy.sh`, which turns the clone into your brain ([`install.md`](./install.md)). Then you set it up once with `python3 core/scripts/start.py` (Windows: `py -3 core/scripts/start.py`), or `/start` inside Claude Code. Both ask the same questions, from [`core/installer/questions.json`](../core/installer/questions.json), and fill [`company/COMPANY.md`](../company/COMPANY.md), [`personal/PERSONAL.md`](../personal/PERSONAL.md), [`knowledge/strategy.md`](../knowledge/strategy.md) and [`company/leak-terms.txt`](../company/leak-terms.txt).

Words that may be new, such as task type, VOC or meta scan: [§ Words used here](#words-used-here).

No employer right now? Answer `none` to the company name. COMPANY.md then says `Name: none`, and the brain reads only `personal/PERSONAL.md`, skips every `company/` file and the company skills (competitors, prototype, data-pull, deck, release notes), and keeps the rest: [`core/rules/no-company.md`](../core/rules/no-company.md).

## The parts

| Part | Role |
| --- | --- |
| `AGENTS.md` | Operating rules, one line each; longer text sits in `core/rules/`. Loaded every session |
| `.claude/CLAUDE.md`, `.gemini/settings.json` | Entry files for Claude Code and Gemini CLI: the first imports `AGENTS.md` with `@../AGENTS.md`, the second names `AGENTS.md` as Gemini's context file. Claude Code also loads `.claude/rules/` by path; other agents read those rules by their globs, as [`core/rules/any-agent-tool.md`](../core/rules/any-agent-tool.md) § Path-scoped rules says |
| `INDEX.md` | Routing: where each open thread lives |
| `company/COMPANY.md` | Everything company-specific: people, tools, channels, quarters, write gates |
| `personal/PERSONAL.md` | Everything about the owner: autonomy, writing taste, cadence |
| `core/rules/` | Longer house rules, loaded when their workflow runs |
| `.claude/rules/` | Rules scoped to paths, loaded when a matching file is touched |
| `.claude/commands/` | The slash commands, listed in [`.claude/commands/INDEX.md`](../.claude/commands/INDEX.md) |
| `.claude/agents/` | Agent types, one per goal (§ Words used here) |
| `core/skills/` | Playbooks for recurring work; each learns from its runs |
| `core/templates/` | Shapes for recurring artifacts |
| `knowledge/`, `decisions/` | Canonical content: one home per concept |
| `source/` | Verbatim inputs: the audit trail behind every claim |
| `.claude/hooks/` | The provenance hook on writes under `knowledge/` and `decisions/`; the automatic de-slop hook (`deslop_auto.py`): a send ask at the prompt, a prose file at turn end, and outbound tool calls (artifact publishes, Slack, email, docs, `gh` bodies) before they run; with De-slop set to on release, the outbound calls only; chat replies are never touched |
| `drafts/`, `notes/`, `archive/` | Working drafts, raw notes, done work |
| `self/` | Optional, private notes on career and goals |
| `core/scripts/` | Start, config, connect, uninstall, selftest, de-slop and ship scripts, and the MCP server ([`mcp.md`](./mcp.md)) |
| `core/evals/` | Skill regression evals |
| `docs/` | This guide, install, workflows |
| `core/installer/` | `questions.json` (the setup questions), `gates.json` (the gates), `manifest.json` (which files you own) |
| `connectors/` | How to connect each kind of tool ([`connectors/README.md`](../connectors/README.md)) |
| `core/mods/` | Optional plugins ([`mods.md`](./mods.md)) |
| `examples/` | The Acme Notes demo brain ([`examples/README.md`](../examples/README.md)) |
| `local/folders.md` | Folders on this machine the brain reads in place and never commits ([`core/rules/local-folders.md`](../core/rules/local-folders.md)) |

## The flow, top to bottom

```
          You hand it something
   (a call, a doc, a thread, a ticket,
     a data pull, a note to self)
                   |
                   v
   +-------------------------------+
   |  source/                      |
   |  a word-for-word copy, dated, |
   |  with where it came from      |
   +-------------------------------+
                   |
                   v
   +-------------------------------+
   |  Route each point to its one  |
   |  home: knowledge/, decisions/ |
   |  Unclear items get parked     |
   +-------------------------------+
                   |
                   v
   +-------------------------------+
   |  What it keeps                |
   |  strategy, features, quotes,  |
   |  insights, hypotheses,        |
   |  decisions, competitors,      |
   |  stakeholders, open items     |
   +-------------------------------+
                   |
                   v
           You ask for a piece
                   |
                   v
   +-------------------------------+
   |  A skill or template drafts   |
   |  it into drafts/, from what   |
   |  the brain holds, sourced     |
   +-------------------------------+
                   |
                   v
   +-------------------------------+
   |  Checks: stress test,         |
   |  /deslop, leak and name scan  |
   +-------------------------------+
                   |
                   v
        You read it and say yes
                   |
                   v
    Only then: it posts, sends or
    writes to your tools, or you
    paste it yourself
```

## Inputs, and where each goes

Every input is copied word for word into `source/` before anything else, with a date and where it came from. That copy is never edited, so any line in the brain can be traced back. See [`source/README.md`](../source/README.md).

| Input | Copied to | Then routed to |
| --- | --- | --- |
| Customer or user call, transcript | `source/interviews/` | quotes to `knowledge/users/voc/`, patterns to `knowledge/users/insights.md` |
| Internal meeting, transcript or notes | `source/meetings/` | decisions to `decisions/`, asks to `knowledge/org/waiting-on-owner.md` |
| Doc or spec | `source/docs/` | features to `knowledge/product/features/` |
| Chat thread | `source/chat/` | the area it is about; asks to the open list |
| Ticket or project | read from your ticket tool, quoted where used | the feature file it belongs to |
| Data pull | `knowledge/data/<date>-<slug>/`, query saved with it | `knowledge/metrics/` |
| Competitor site, docs, screens | `source/competitors/<name>/` | `knowledge/market/competitors/<name>.md` |
| Your own notes, taken in the session | `notes/YYYY-MM-DD.md`, word for word | wherever you say when you say "build" |
| A notes file you wrote elsewhere (teardown, research) | `source/adhoc/`, or `source/interviews/` for a call | the area it is about |
| Anything with no clear home | `source/adhoc/` | parked, then you get asked once |

## What it keeps

| What | Where |
| --- | --- |
| Strategy: north-star metric, this quarter's priorities, non-goals, tensions | [`knowledge/strategy.md`](../knowledge/strategy.md) |
| One file per feature: status, owner, open questions | `knowledge/product/features/` |
| What the product can do today, and what changed by day and week, read from the code | `knowledge/product/product-map.md`, `knowledge/product/changes/` |
| Decisions, one file each, with the evidence behind them | [`decisions/`](../decisions/INDEX.md) |
| Customer quotes, insights, hypotheses, the opportunity tree | `knowledge/users/` |
| Competitors, one file each, and the gaps against us | `knowledge/market/` |
| People you work with and what each cares about | [`knowledge/org/team.md`](../knowledge/org/team.md), one stakeholder file each |
| What waits on you | [`knowledge/org/waiting-on-owner.md`](../knowledge/org/waiting-on-owner.md) |
| KPI definitions and readings | `knowledge/metrics/` |
| Numbers not to quote yet | [`knowledge/do-not-quote.md`](../knowledge/do-not-quote.md) |

Each thing has one home. Other files link to it, so nothing forks. [`INDEX.md`](../INDEX.md) is the map.

## Outputs

Skills are playbooks for recurring work. Each one learns: when you correct it, the correction goes into its `lessons.md`, and a lesson seen twice becomes a step. Every command and skill, and what you get from each: [`commands.md`](./commands.md). Templates for one-off pieces: [`core/templates/INDEX.md`](../core/templates/INDEX.md). Drafts land in `drafts/`.

Your own skills: keep them in `personal/skills/<name>/SKILL.md`, which is yours and never touched by an upgrade, and add a hand-written stub at `.claude/skills/<name>/SKILL.md` with the skill's name and description and one line that says to read `personal/skills/<name>/SKILL.md`. For Codex and the other agents, put the same stub in `.agents/skills/<name>/SKILL.md`. `core/scripts/skill_stubs.py` writes and removes only the stubs it generated, so `--check` and the selftest leave yours alone.

## The daily and weekly loop

Every day:
- `/load` at the start: reads the rules and your config, syncs the repo, runs the reads you asked for. It never asks about or copies anything into `~/.claude`: in the brain folder its commands and `.claude/skills/` stubs already work ([`install.md`](./install.md))
- Hand it what came in: a call, a thread, a doc. It copies, routes and tells you what changed
- Ask for what you need: a PRD, a post, "what's open"
- `/save` at the end: everything goes to its home and is committed

Every week, if you turn them on in `personal/PERSONAL.md` § Cadence settings:
- Release notes from the week's launches and merged changes
- An open-items check: what waits on you, ranked
- A customer touchpoint and a KPI review when one is due
- A competitor refresh, on the schedule you set
- A `/review` sweep, weekly unless § Cadence settings says on demand

The reads `/load` runs, and when each last ran: [`knowledge/org/recurring-reads.md`](../knowledge/org/recurring-reads.md).

Before something leaves the chat: `stress` for PRDs, decks, release notes and data readouts, then `/deslop` ([`AGENTS.md`](../AGENTS.md) § De-slop) and the leak and name scan.

Before quarter planning: `strategy-check`, then a `roadmap` build.

More on what to say and what runs: [`workflows.md`](./workflows.md).

## The loop, per task

1. `/load` reads the rules, both configs and INDEX, syncs the repo, runs due reads, orients
2. Each task: classify, retrieve, load, act, write back, close ([`../AGENTS.md`](../AGENTS.md) § Task loop)
3. Every correction lands in the file that runs it: a skill step, its lessons, a rule
4. `/save` commits what the session produced; `/start` and `/ingest` commit their own files

## Why it holds up

- One canonical home per concept, so nothing forks
- `source/` keeps every input verbatim, so every claim can be traced
- Skills learn: a correction seen twice becomes a step
- Checks run before anything leaves: write gates, de-slop, the meta scan, the stress test

## What it never does

- Send, post, or write to your ticket tool, chat, docs, sheets or slides without your explicit yes. Reading is fine. The list is in `company/COMPANY.md` § Write gates
- Change your strategy, delete history, or make a promise to anyone outside without asking you first
- Invent a customer quote, a number, a name or a priority you did not give it
- Rewrite your words or a teammate's: they stay as written, and it tells you if something reads wrong
- Store sensitive personal data: home addresses, phone numbers, passwords, financial or medical details
- Share a copy with your company's names in it: `company/leak-terms.txt` lists them, and `bash core/scripts/selftest.sh --share` fails on any hit, in the files, their names and the git history. How to share a copy: [`install.md`](./install.md) § Tests and selftest

## Words used here

- **§ (section sign)**: "COMPANY.md § Work tools" means the section headed Work tools in COMPANY.md
- **The owner**: the PM named in `personal/PERSONAL.md` § Owner; the person the brain works for
- **Engine, engine text**: the files that come with pmind, such as the rules, skills, templates and scripts, as against the files you own, such as your config, `knowledge/` and `decisions/`. [`core/installer/manifest.json`](../core/installer/manifest.json) says which is which. The selftest step `engleaks` checks the engine files for your names
- **Canonical home, one home**: the single file that holds a fact; every other file links to it. The table is in [`core/rules/sources-and-homes.md`](../core/rules/sources-and-homes.md) § One home per fact
- **Task type A, B, C**: how the brain sorts a request, which sets the answer's shape. A is ingest (file a new input), B is synthesis (answer from what is held), C is a decision. See [`core/rules/task-types.md`](../core/rules/task-types.md)
- **VOC**: voice of the customer. One digest per customer call in `knowledge/users/voc/`, one row each in its INDEX
- **Source tag**: the `[src: ...]` label at the end of an evidence line that says where it came from: a file link, code, a measurement, someone's word, the owner's hunch, a known pattern or this chat. The provenance hook checks titles and source tags on every write under `knowledge/` and `decisions/`; the tags are in [`decisions/_SCHEMA.md`](../decisions/_SCHEMA.md)
- **Provenance hook**: [`.claude/hooks/validate_brain_file.py`](../.claude/hooks/validate_brain_file.py), run on every write under `knowledge/` and `decisions/`. It blocks a file with no title, an evidence row with no source tag, or a promise row that breaks its format
- **Inbox**: `~/.claude/projects/<folder>/memory/`, where Claude Code saves rules you state in a session. `/load` checks each one there has a line in its `MEMORY.md`, or it never loads
- **Recurring reads**: reads `/load` runs when due, such as chat mentions, meeting ingest and release notes. The list and each last run: [`knowledge/org/recurring-reads.md`](../knowledge/org/recurring-reads.md); PERSONAL.md § Cadence settings turns them on
- **Fan out**: split independent work across parallel helper agents, one per source or piece, instead of doing it one step at a time
- **Agent types**: the kinds of helper agent the brain may start, one per goal: `audit`, `fix`, `research`, plus `code-read` and `prod-pull` when configured. They live in `.claude/agents/`
- **Connector**: the link between Claude Code and one of your tools (chat, tickets, docs). Its tool names start with a prefix such as `mcp__claude_ai_Slack__`
- **connectors-extra.json**: `company/connectors-extra.json`, your additions to the tool list `/connect` asks about: options that join or replace the catalog's by name, new kinds, and a `hide` block
- **Hide**: the `hide` block in `connectors-extra.json` that keeps the tools and kinds you did not pick out of `/connect`; `--show-hidden` lists them, `core/scripts/connect.py --unhide all` brings them back
- **Write gate**: a tool the brain may read but must not write to without your yes, listed in `company/COMPANY.md` § Write gates
- **Gates**: switches that each stop one kind of action until you say yes, such as a send to team chat or a publish with leftover notes in it. The ones the gate mod runs act only in a session opened in the brain folder or in your home folder itself, never in your other projects ([`mods.md`](./mods.md) § Where a mod acts). Each is on, off or later; the list is [`core/installer/gates.json`](../core/installer/gates.json) and `/gates` changes one
- **Skill packs**: open-source framework skills (pre-mortem, battlecards, pricing) added as Claude Code plugins next to the brain, under the same gates ([`skill-packs.md`](./skill-packs.md))
- **Mods**: optional Claude Code plugins in `core/mods/` whose hooks turn rules into checks on every tool call ([`mods.md`](./mods.md))
- **De-slop**: the cut that removes filler and AI voice without losing a fact; `/deslop` runs it
- **Banlist**: the words and patterns de-slop removes, in [`core/rules/writing.md`](../core/rules/writing.md) § De-slop, the banlist
- **Floor**: the share of words a tightening pass must still cut, from PERSONAL.md § Tightening strength. Also the facts a pass may never cut: numbers, names, tickets, meaning-changing caveats
- **Frozen text**: words you or a teammate wrote; they stay byte for byte, and the brain tells you when one reads wrong instead of fixing it
- **Bare lines**: a PERSONAL.md writing option. Yes means answers and copy-ready cells have no leading dash; trailing periods are the Bullet periods row
- **Meta scan**: a check of a file for lines about itself (draft notes, TODOs, process lines, AI voice) before it is sent or published. See [`core/rules/published-artifact-gate.md`](../core/rules/published-artifact-gate.md)
- **ship.py**: `core/scripts/ship.py`, the one command every outgoing draft goes through: de-slop fixes, the check rows, a fact check against the named sources, and a name check
- **Receipts, ship receipts**: the file `ship.py` writes, named by the draft's hash, when a draft passes. The gate lets a send of draft text through only with a receipt for that exact text; any edit voids it
- **Kinds**: what a draft is, named in its front matter: post, ticket (ticket-tool text; `linear` is read as ticket too), deck, changelog or page. Each kind file in `core/templates/kinds/` sets which checks run. Decks also have kinds of their own (a review, a kickoff) in `company/deck.md` § Kinds
- **Layers**: the two config folders, company and personal, that `make_config.py` reads into `brain.config.json`
- **Daily brief**: `/brief`, one draft a day in `drafts/YYYY-MM-DD-brief.md`: what changed, what is due today, what needs a reply, each with its link. `/load` runs it once a day when PERSONAL.md § Cadence settings says `Daily brief: on`; nothing is sent
- **Launch watch**: one file per launch in `knowledge/product/launches/`: what the launch should change, the evidence from its window, and the verdict at the check date ([`_SCHEMA.md`](../knowledge/product/launches/_SCHEMA.md)); the post-launch review lands beside it as `<slug>-review.md`. `/review` flags watches due
- **Spec**: a PRD that passed the stress test, moved to `knowledge/product/specs/<slug>.md` with the exact bytes the run checked ([`_SCHEMA.md`](../knowledge/product/specs/_SCHEMA.md))
- **Promise row**: one line in [`knowledge/gtm/promises.md`](../knowledge/gtm/promises.md) for something told to a customer or partner, quoted from its source, kept until it ships, slips or is dropped
- **Account weight**: the dated Weight line on an insight theme: how many sources and accounts back it and their known value, read from [`knowledge/gtm/accounts.md`](../knowledge/gtm/accounts.md) (`discovery` skill § Account weight)
