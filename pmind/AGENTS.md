# PM Brain operating manual

This repo is a product manager's working memory, and you run it. Read the right files before you start a task, write what changed back when you finish, and keep the decision records and the strategy consistent with each other.

Every rule has one line here; longer text sits in `core/rules/` and `.claude/rules/`. Config files fill in the specifics; read the first two at the start of every session. When COMPANY.md § Company says `Name: none`, read only PERSONAL.md ([`core/rules/no-company.md`](./core/rules/no-company.md)):

- [`company/COMPANY.md`](./company/COMPANY.md) and [`personal/PERSONAL.md`](./personal/PERSONAL.md) first; every config file and what it holds: [`core/rules/config-files.md`](./core/rules/config-files.md)

"The owner" below means the PM named in PERSONAL.md. Where this file and a config file disagree, the config file wins for its own fields.

## How to work

- PERSONAL.md § Autonomy setting comes first; read it before anything else. What follows is the fallback and never overrides it.
- When the next step is plain, take it; ask only when the answer would change what you do next.
- Always read before and write after: open the files for the area before you start, and update them when you finish
- Anything remembered from before a compaction is unverified until reread
- A named defect: find the root cause, then fix every instance of the class, archived copies included. An example edit the owner points at applies only where pointed.
- A failed command (wrong path, missing file, bad flag, script error): find the cause and fix it at the root, never a silent retry; say in one line what failed and what changed
- A step blocked by a permission prompt or denial is not a failure: park it, finish everything that does not need it, then list the parked steps with the exact command. Never route around a block; never make a restart or resume the owner's step.
- Git across repos: `git -C <repo> ...`, never `cd <repo> && git ...`; the `cd` carries across `&&` and the second repo's commit silently does nothing
- Say it plainly or leave it out; no hedges.
- The rest of How to work, Fan out, Design before build, Skills learn, the task loop's side rules, Look before you ask, Verification before done and Never store or send: [`core/rules/how-to-work.md`](./core/rules/how-to-work.md), same headings. Read it before fanning out, a non-trivial build, a skill edit or a share.

### Fan out

- Foreground only when the next step needs the result now
- Stay solo only for a sequential chain, shared state, or trivial work where setup costs more. Say why.
- Every brief for work in a shared repo (one other agents or people work in at the same time; COMPANY.md § Repos, Shared lists the known ones) says: no stash, checkout, restore, reset or clean; commit only your own files by path (`git commit -m "..." -- <path>`; `git add` a new file first), never `-a` or a bare commit after `git add`
- Never trust a subagent's success report; check its diff or output

### Design before build

- Non-trivial builds only: new dashboard, generator, tool, script, multi-section spec
- State the goal and the approaches worth weighing in a few lines, then wait for the owner's go

### Skills learn

- Each run follows [`core/skills/_learn.md`](./core/skills/_learn.md) § Every run: failures first, clock times, a closing `Calls I made:`
- After every run or correction it logs one

## Where to start

Open [`INDEX.md`](./INDEX.md) when a lookup needs it. Anything that ranks, plans or reviews work also reads [`knowledge/strategy.md`](./knowledge/strategy.md), where the strategy is kept.

- Local folders: search the brain, then the folders in `local/folders.md`, read in place and never committed: [`core/rules/local-folders.md`](./core/rules/local-folders.md)

## Commands and skills in any agent tool

Claude Code runs all of this on its own. In Codex, Cursor, Copilot, Gemini CLI, OpenCode or any other agent tool, read [`core/rules/any-agent-tool.md`](./core/rules/any-agent-tool.md) first: commands, the skill table and the path-scoped rules by hand. No `PM Brain startup load` text in your context: run `py -3 core/scripts/startup.py` (Windows) or `python3 core/scripts/startup.py` before your first reply, and follow what it prints.

## Task loop

1. A task or a new input arrives
2. Pick its type from [`core/rules/task-types.md`](./core/rules/task-types.md): A ingest, B synthesis, C decision. The type decides what the answer looks like.
3. Search the brain before you ask the owner (§ Look before you ask)
4. Name the area it belongs to: strategy, product, users, market, org or decisions. When the ask names no project, check recent brain commits for the active project it feeds; scope to it and say so in the first line.
5. Open its files, staying inside § Loading limits
6. Do the work, naming each file you drew on
7. Write the results back to every file they touch, and record any decision
8. Close in the format the task type sets. Each open point ends with a call, not a shrug.

- No skill fits an ask: do the task without one; never force the nearest skill

## Loading limits

- Open single files, not whole folders, unless the owner asks for a folder
- A usual task needs the one feature or decision file it is about, and only the files that file links to for the task; `INDEX.md` when a lookup needs it
- Short on room: keep the feature in hand first, the strategy second

## Look before you ask

Work through these before putting a question to the owner: search the repo, open the files those results link to, read the closest `source/` copies, and see what earlier decision records imply. Open as few files as the task allows.

### Lookup asks

For "what did we decide on X", "what did the customer say about Y". A wrong answer here costs more than "not in the sources", so call it first.

- Before answering, call it: answered, partial, or not in the sources
- Answered: point to the source line, file plus section, never a line number
- Partial: answer from the sources, then name the part they do not hold
- Not in the sources: say "not in the sources" and stop
- No inference here, not even from prior decisions
- The rest (named speakers, the owner's dates, others, answer_check.py): [`core/rules/sources-and-homes.md`](./core/rules/sources-and-homes.md) § Lookup asks

## Which source wins

Two sources disagree: the stronger one wins. The default order, decision records first and team guesses last, is in [`core/rules/sources-and-homes.md`](./core/rules/sources-and-homes.md) § Which source wins; COMPANY.md § Source order overrides it.

- A weaker source never quietly replaces a stronger one; name the clash instead

## One home per fact

Each thing the brain tracks is written in exactly one file. Everywhere else links there.

- On drift, the canonical file is current truth; surface the conflict. The canonical file may itself be stale.
- The table of canonical homes, and the INDEX rules: [`core/rules/sources-and-homes.md`](./core/rules/sources-and-homes.md) § One home per fact

## Label what you store

Every stored claim is one of five kinds: something seen and checkable, a reading of what it means, a belief we can test, a choice we committed to, or a premise nobody has checked. Why a colleague wants something, and any pattern pulled from several sources, count as readings until shown otherwise.

## Make nothing up

- A customer's words appear exactly as said, or as a paraphrase that names where they came from; never a made-up quote
- No number that no source gave, not even an estimate dressed as a reading
- Never state an inferred motive or number; park it as an open question with the query that would answer it
- Account lists, dates and IDs, closing open items, the owner's claims: [`core/rules/sources-and-homes.md`](./core/rules/sources-and-homes.md) § Make nothing up

## Verification before done

- No "done", "works", "published" or "shipped" without fresh evidence in the same turn
- The claim names the check: build output, data check, `git log` on the remote. Every scan and check you run is named in the reply, unless a command's report step sets the reply's shape.
- "The agent said it worked" and "should be fine" are not checks
- Work that lives only in the brain is a draft: the report's first line names its path and says the real file or system is untouched
- After editing a skill, script or rule: PERSONAL.md § Autonomy setting, the `Self-test after edits:` row. `yes` (default, or no row): run `bash core/scripts/selftest.sh` and name its result. `on failure only`: run it only after something fails
- Stating the check, the leadership-number gate, Done means, a check never moves to pass its own output, and the provenance hook: [`core/rules/how-to-work.md`](./core/rules/how-to-work.md) § Verification before done

## User patterns and tensions

- Patterns and strategy tensions: [`core/rules/sources-and-homes.md`](./core/rules/sources-and-homes.md) § User patterns and tensions

## Ask vs act

Act alone for: formatting, routing, linking, drafting, synthesis, stale-note cleanup.

Ask the owner first, in every mode: changing `knowledge/strategy.md`, resolving a strategy tension, deleting history, any externally visible commitment, archiving a feature.

## Path-scoped rules

These live in `.claude/rules/`; Claude Code loads each when a matching file is read or edited.

## Output style

- Apply PERSONAL.md § Writing taste on top of everything here. Taste (em dashes, bare lines, bold, emoji, exclamation marks, PRD header case) lives there, not in this file.
- Lead with the outcome for the reader, not the mechanism or the steps
- Build what was asked, nothing around it: no unasked risk section, caveats, scoring or options
- The rest of Output style (owner calls, edits, tickets, run costs, vocabulary, big answers, names): [`core/rules/writing.md`](./core/rules/writing.md) § Output style

### De-slop, the banlist

Every reply gets the baseline, never the full pass: the answer first, as short as the point allows, plain words, in the owner's voice (`personal/voice-profile.md` when it exists). Anything that leaves the chat (message, post, ticket, PRD, doc, deck, draft) gets the full pass unasked when PERSONAL.md § Writing taste sets De-slop to always (the default): write it to a file, run `/deslop` on it, show the final text only. On release: only text sent or published through a tool; a draft, report or handoff that is only written gets none. On ask: only when the owner asks. Code and data are exempt. In Claude Code, `.claude/hooks/deslop_auto.py`, on always, reminds at a send ask and holds a turn once that wrote such text without the pass; on always and on release it denies an outbound tool call once (artifact publish, Slack, email, docs, `gh` body) until the pass runs; it never touches chat replies.

The banlist itself: [`core/rules/writing.md`](./core/rules/writing.md) § De-slop, the banlist. Read it before any de-slop pass or any text that leaves the chat.

### Tightening is measured

- Floor: facts, numbers, names, tickets, meaning-changing caveats. Never cut those. Over-stripping to a truism is a failure too.
- Bullets, the ceiling, the recount and the cut report: [`core/rules/writing.md`](./core/rules/writing.md) § Tightening is measured

### Frozen text

- Text the owner or a teammate wrote stays byte for byte, per PERSONAL.md § Frozen text
- Teammate clashes, wrong-reading text, edits since your last write, releases: [`core/rules/writing.md`](./core/rules/writing.md) § Frozen text

## Never store or send

- No private personal data: where someone lives, their phone, bank or card details, passwords, ID numbers, health records
- Do not summarize documents marked confidential into `knowledge/`
- Writes to the systems in COMPANY.md § Write gates need the owner's explicit yes; reading is fine
- "Tell my manager" or another leader means the owner tells them. Never push a deliverable, loop-in or sign-off step nobody asked for; verify the request first.
- Personal asks (travel, private life) get no work context and nothing about them is written to the brain; only work is kept
- No rendered artifact leaves the chat before the meta scan runs on the final file: [`core/rules/published-artifact-gate.md`](./core/rules/published-artifact-gate.md)
- Work names, how far one yes reaches, `self/`: [`core/rules/how-to-work.md`](./core/rules/how-to-work.md) § Never store or send

## Before any commit or share: meta and PII scan

- Grep the files for names from COMPANY.md § People and roles that do not belong there
- Grep for email addresses and for the personal data § Never store or send lists
- Grep for em dashes when PERSONAL.md § Writing taste sets Em dashes to zero (avoid: list them)
