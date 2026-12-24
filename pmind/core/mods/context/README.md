# context mod

What the model reads, never what it may do. It loads rules, primes subagents and nudges toward fan-out; denying calls is the gate's job. One exception: the publish check below asks before a page goes to new people, so it runs where the context mod is on and the gate is not. The brain pull, the top recurring rules and the brain's commits at session start are `core/scripts/startup.py`'s.

## What it does

- Loader: a Read, Edit, Write, MultiEdit, Grep or Glob of a path under `brainRoot` adds every rules file under `rulesRoots` whose `loads_on:` glob matches the brain-relative path (`paths:` is read too; with no `rulesRoots`, `.claude/rules/`)
    - A Grep or a Glob on a folder counts as touching the files in it: `src/api/**/*.ts` loads on a Grep in `src/api`, and on a Glob there for `*.ts` but not for `*.css`
    - Once per rule per agent loop: the main thread and each subagent apart
    - Again after a `/clear`, or a compaction of that loop
    - `loads_on: index` never path-loads; `archive/` folders never load
    - Acts in every session, the brain's own included; in a session at the brain root it leaves `.claude/rules/` out, since Claude Code loads that folder there itself
- Subagents: on SubagentStart, the `agentLines` file, plus each rules folder the Agent brief named (`core/rules/<folder>/`), matched by agent type and call order; the Agent input is never changed
- The owner's prompts: the fan-out note on a multi-part work ask (not on plain questions; `fanOut.limit` adds a sentence on how many agents may run at once), the correction check, the mid-task note while an agent runs (`autonomy.newIdea`, PERSONAL.md § Autonomy setting, New idea mid-session: `build` treats a new idea as a go, else save and ask), the `replyExamples` file (on every prompt by default; `checks.reply-examples.every: session`, PERSONAL.md § Check settings `reply-examples | Every | session`, adds it on a session's first prompt only and again after a `/clear` or a compaction of the main thread). `checks.<id>.mode` sets how the fan-out, correction or mid-task note runs: `"on"` (the default: detect, add the note, log the fire as `warn`), `"log"` (detect and log the fire as `allow` with the owner's words as its detail, one line, at most 120 characters, but add no note: the brain keeps a record of corrections with no reminder in the turn) or `"off"` (nothing, no fire). A mode set wins; with no mode, `checks.<id>.off: true` is `"off"`
- Solo-watch: a soft note at `fanOut.threshold` main-thread calls (8) and at twice it; with `fanOut.block` set to true (default off), the second step denies that one call and its retry passes. `checks.solo-watch.off: true` (or `mode: off`) turns it off: no count, no note, no fire
- Session start: no pull and no lists. `core/scripts/startup.py`, the brain's SessionStart hook, pulls origin (fast-forward only) and prints the top 5 rules by their `Recurred:` dates and `git log --since=yesterday --oneline` (15 lines, `commits.skip` left out); it runs in a session at the brain root
- Gate picker, first turn-on: at session start and on each owner prompt, when `core/scripts/gates.py next --json` names an unanswered gate, a note to ask that one gate's question (`gates.py ask-text <id>`) before other work, wait for on, off or later, and run `gates.py set <id> <answer>`; one gate per prompt, nothing once all are answered, never to a subagent. gates.py comes from `PM_BRAIN_ENGINE`, then `brainRoot`, then the engine in `.pm-brain/install.json`; missing or failing, it adds nothing
- An Edit or Write refused because the file changed since the read: one note to read it again and merge
- Open check (`open-unasked`, `hooks/watch.ts`): a call that opens a page or file for viewing (a browser launch, `start`, `Start-Process`, `wmux markdown`, `wmux browser` or a browser tool on a file:// or localhost page) when the owner's latest prompt has no open, show or view word; with `checks.open-unasked.browser` set (a § Check settings `Browser` row, e.g. `Chrome`; none by default), also any such open in the wmux pane, by the Artifact tool or in the default viewer. `"log"`: one `allow` fire with the call and the owner's words; `"on"`: a `warn` fire and a note after the call
- Length check (`reply-length`, `hooks/watch.ts`): at Stop, a main-thread reply over `checks.reply-length.words` words (default 170; code blocks count). `"log"`: one `allow` fire with the count and the reply's start; `"on"`: a `warn` fire and a note on the owner's next prompt
- Both run only with `checks.<id>.mode` set (no mode is `"off"`), in sessions the prompt notes act in
- Context fill (`context-fill`, `hooks/fill.ts`): on an owner prompt in the main thread, the newest main-thread usage in the transcript (input plus cache reads and writes) as a share of the auto-compact window: `checks.context-fill.window` (`400k`, `1M` or a count), else `CLAUDE_CODE_AUTO_COMPACT_WINDOW`, else 200k on models before Opus 4.7 and 400k on later ones (the `auto` window, code.claude.com/docs/en/model-config § Compaction near 400K on a 1M model). One note and a toast at `checks.context-fill.warn` (60) and one at `.critical` (70), each once per session; a compaction since, or a fill back under warn, arms both again. The note says to tell the owner and run `/save`, `/clear`, then `/catchup` (with no /catchup command file in the brain's commands folder: `/save`, then `/clear`), not `/compact`. On by default; `"log"`: one `allow` fire, no note
- Publish check (`hooks/publish.ts`): the checks.json row `artifact-publish` whose `in` is `core/mods/context` asks before a first publish (an artifacts tool's `publish_version` or `publish_files` with no `slug`, `create_from_type`) or a sharing change (a share, unshare or visibility tool, or a call that sets `read`, `visibility`, `access` or `public`). A republish or edit to a page that exists passes; the row's `params.republish: true` asks on it too. The row's `send` tier is the answer: `ask` (the starter row's), `block` or `warn`. No row, or `checks.artifact-publish.off: true`, and it runs nothing. Acts in every session that finds a brain config. Which calls count: `core/mods/shared/artifacts.ts`, which the gate's rule-locks row of the same id uses too

Prompt, solo and session-start notes act in a session inside the brain or started in the home folder (or anywhere with `"scope": "global"`). Every note logs one fire to the fire log (config `fires.dir`, else `<brain>/.pm-brain/mod-fires/`) naming `checks.<id>.rule`; ids: loader, agent-lines, agent-folder, fan-out, solo-watch, correction, mid-task, reply-examples, changed-under-me, gate-picker, artifact-publish, open-unasked, reply-length, context-fill.

## Setup

```bash
claude plugin install context@pmind
```

## Config

`brainRoot`, `rulesRoots`, `rulesIndex`, `agentLines`, `replyExamples`, `fanOut`, `agentTypes`, `autonomy`, `checks`, `scope` from `brain.config.json`, and the `artifact-publish` row of the `checks.json` next to it (see [`docs/mods.md`](../../../docs/mods.md)).

## Running the tests

```bash
claude plugin validate --strict core/mods/context
claude plugin test core/mods/context
node core/mods/context/tests/acme.mjs                       # loader cases and the folder fixture on acme (selftest row loader)
node core/mods/context/tests/disk.mjs --config <brain.config.json>   # the folder fixture on any brain
```
