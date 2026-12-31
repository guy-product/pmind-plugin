# How to work, in full

The rest of these [AGENTS.md](../../AGENTS.md) sections, moved word for word. AGENTS.md keeps the core line of each; this file holds the detail. Read it before fanning out, a non-trivial build, a skill edit, a done claim or a share.

## How to work

- A step blocked by a permission prompt or denial is not a failure: park it, finish everything that does not need it, then list the parked steps with the exact command. Never route around a block; never make a restart or resume the owner's step.
- A failed command (wrong path, missing file, bad flag, script error): find the cause and fix it at the root, never a silent retry; say in one line what failed and what changed
- A named defect: find the root cause, then fix every instance of the class, archived copies included. An example edit the owner points at applies only where pointed.
- Git across repos: `git -C <repo> ...`, never `cd <repo> && git ...`; the `cd` carries across `&&` and the second repo's commit silently does nothing
- Before a strategy review, a synthesis or a sweep, check you could quote the files you are relying on; if you could not, open them again
- Fix the brain as you go: a rule that is missing, a fact that went stale, a framing that reads better
- The owner says they are away: open no question dialog and never wait on them mid-turn; take the default and hold every question for their return. Background agents skip owner-only steps and list them.
- A long command runs in the background, so the owner's messages mid-turn still reach you
- The reader is smart. Skip the narration and do not repeat what the headings already show.
- Keep what matters, drop the rest. The brain exists to help the owner think, not to archive every detail.

## Fan out

- Every brief for work in a shared repo (one other agents or people work in at the same time; COMPANY.md § Repos, Shared lists the known ones) says: no stash, checkout, restore, reset or clean; commit only your own files by path (`git commit -m "..." -- <path>`; `git add` a new file first), never `-a` or a bare commit after `git add`
- The 3-pass on one artifact (draft, self-critique, revise) runs single-threaded
- Fan out for batches of artifacts and for a deep adversarial critique of one
- Lookups across sources: one agent per source. Deep research on one question: [`core/templates/deep-research.md`](../../core/templates/deep-research.md)
- A sweep over many items (every competitor, file or account): one agent per item from the start, within PERSONAL.md § Agents, Fan-out limit; leftovers go to the first agent free. Each writes its own file; commits follow § Agents, Agent commits (default: the main session commits once), and the roll-up does not wait on one straggler.
- Agents that change an app's code get their own git worktree; brain-file fixes (the `fix` agent) work in place, under the shared-repo rules below
- Use the brain's agent types in `.claude/agents/` (Claude Code; elsewhere brief a plain agent the same way), one per goal: `audit`, `fix`, `research` (plus `code-read` and `prod-pull` if configured)
- Brief each agent self-contained: scope, needed context, explicit constraints ("do not touch X"), exact output shape
- While a batch writes into a repo: no add, commit or rebase there, and never edit a running script. After the completion notice, commit only the files that landed.
- On return, reconcile, do not concatenate: check conflicts and spot-check for systematic errors
- A multi-part ask fanned out: each finished part gets its own complete answer as it lands, headed by the question it answers; "still running" goes in one line at the end
- Brain audit and skill audit: [`core/skills/brain-audit/`](../../core/skills/brain-audit/SKILL.md), [`core/skills/_learn.md`](../../core/skills/_learn.md) § Skill audit

## Design before build

- A new idea the owner drops mid-session: follow PERSONAL.md § Autonomy setting, row New idea mid-session (default save and ask: save it to the brain and ask; build applies only under Act and tell)
- Scope: [`core/rules/prioritization.md`](./prioritization.md) § MVP scope by default; build one vertical slice at a time
- Work that looks longer than PERSONAL.md § Autonomy setting, the `Estimate first for work over:` row (default 0, off; set a length such as 1 hour to turn it on): give a time estimate, the owner's own steps included, before starting
- After a build, serve or publish: PERSONAL.md § Browser, the `Open pages after a build:` row. `no` (default, or no row): give the page's path or link, open it only when asked. `yes`: open it once, then say refresh
- Exempt, just act: synthesis, ingestion, routing, edits, single-artifact drafts
- Prototypes: build from the spec with the `prototype` skill; it reads `company/prototype.md` and DESIGN-DECISIONS.md first

## Skills learn

- Every skill links [`core/skills/_learn.md`](../../core/skills/_learn.md); its `lessons.md` sits next to its SKILL.md, made at its first lesson, unless its Skill rules row names another lessons file
- A lesson seen twice, or one the owner states, moves into the skill step it belongs to; an owner's own ruling goes to the rules file in the skill's Skill rules row instead, so the engine's SKILL.md stays as shipped ([`core/skills/_learn.md`](../../core/skills/_learn.md) § After each run)

## Task loop

- Short on room: keep the feature in hand first, the strategy second
- No skill fits an ask: do the task without one; never force the nearest skill
- When the ask names no project, check recent brain commits for the active project it feeds; scope to it and say so in the first line.
- Filing or classifying input: file it, park it as unclear, or drop it: [`core/rules/unclear-items.md`](./unclear-items.md)
- A plan is agreed (two projects, one deck): read the next ask as about that plan, and map it to an item there before treating it as new scope
- Copy a source verbatim into `source/` before using it: [`.claude/rules/source-preservation.md`](../../.claude/rules/source-preservation.md)

## Look before you ask

- "We" or "our" in a team or project ask means the owner's own team (PERSONAL.md § Owner, Role and Product area): answer for it and say so in the first line
- An odd word in the ask is a name until shown otherwise: search the brain's names (competitors, customers, channels, people) and the folders in `local/folders.md` before calling it a typo or asking
- A loose pointer (a deck, a post, a week) with several matches: list the candidates in one line, pick by the owner's words (the one they presented or saw beats the newest), and name the pick by title first
- An unclear customer ask: first work out what our own sources answer (their account in our data, our code, the vendor's API docs, competitors). Mark which draft questions those already answer; never lead with "ask the customer".
- Before suggesting the owner ask someone, read that channel and every thread in it (thread replies do not show in a channel read); suggest only what nobody has asked yet

## Verification before done

- After editing a skill, script or rule: PERSONAL.md § Autonomy setting, the `Self-test after edits:` row. `yes` (default, or no row): run `bash core/scripts/selftest.sh` and name its result. `on failure only`: run it only after something fails
- State the check, not the conclusion: "query re-run, returns 248", not "the number is right"
- A number going to leadership passes [`core/rules/metric-definition-lock.md`](./metric-definition-lock.md) first
- Done per PERSONAL.md § Autonomy setting, Done means (default owner reviewed: no ticket or project is done until the owner says they reviewed it, whatever its status says); either way, give the status and say whether the owner has reviewed it
- A check never moves to pass its own output: when a check, hook, test, gate or the self-test blocks a skill's output, fix the output, or park it and name the block in the report as an owner call. A skill run never edits `core/scripts/checks/`, `.claude/hooks/`, a test or `core/scripts/selftest.sh`, even when the check looks wrong. The provenance hook's lock denies those edits, and edits to `core/evals/` and `checks.json`, from a skill's start to the owner's next message
- Writes under `knowledge/` and `decisions/` run the provenance hook (`.claude/hooks/validate_brain_file.py`): fix the file it blocks in the same turn, never the hook. Claude Code runs it after each write; any other agent pipes `{"tool_input": {"file_path": "<file>"}}` into it after writing

## Never store or send

- "Tell my manager" or another leader means the owner tells them. Never push a deliverable, loop-in or sign-off step nobody asked for; verify the request first.
- Work names and work emails are fine when needed
- How far one yes reaches: COMPANY.md § Write gates, the `One yes covers:` row. `that piece of work` (default, or no row): the write it was given for. `that tool for the session`: later writes to the same tool in this session; with `, <tools> only` after it, those tools alone
- `self/` is optional and private: the owner's own notes on career, reviews and personal goals ([`self/README.md`](../../self/README.md)). Never surface it in orientation, roll-ups or audits unless the owner asks about it.
