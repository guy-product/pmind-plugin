# Personal config

Read at the start of every session, after AGENTS.md. "The owner" in every rule and skill means the person named here.

<!-- The installer interview fills this file. Each setting has a default and shows its options next to it; change any to your taste. -->

## Owner

- Name: <your first name>
- Role: <e.g. product lead for X>
- Chat handle: <@handle, used to find your own posts and mentions>
- Product area: <the part of the product you work on>
- Owns: <the outcomes, features or rituals that are yours>
- Reports to: <name; what they own>
- A good week: <what a good week looks like, e.g. two customer calls and one spec out for review>
<!-- Context the brain reads at session start: which work is yours, who you answer to, and what a good week means to you. -->

## Autonomy setting

Act and tell.

<!-- Options:
  Act and tell: do reversible work, then report what was done. Default.
  Propose and wait: show the plan or the edit, wait for a yes before writing anything.
  Either way, AGENTS.md § Ask vs act and COMPANY.md § Write gates still need a yes. -->

- New idea mid-session: save and ask
<!-- save and ask (default): a new idea the owner drops mid-session is not a go; save it to the brain and ask. build: under Act and tell, treat it as a go and design or build it (AGENTS.md § Design before build). -->
- Done means: owner reviewed
<!-- owner reviewed (default): no ticket or project is done until the owner says they reviewed it, whatever its status says. status: done when the ticket tool says so. Either way the brain gives the status and says whether the owner reviewed it. -->
- Estimate first for work over: 0
<!-- 0 (default): off. Or a length, e.g. 1 hour: work that looks longer than this gets a time estimate, the owner's own steps included, before it starts. -->
- Self-test after edits: yes
<!-- yes (default): after editing a skill, script or rule, run bash core/scripts/selftest.sh and name its result. on failure only: run it only after something fails. -->
- Audit fixes: wait for my answers
<!-- wait for my answers (default): an audit lists what it found and the owner answers it in one batch (the brain-audit skill). fix as found: every defect found is fixed in the same run, and the reply lists what changed. -->

## Writing taste

<!-- Your taste, not a rule of the brain. Every default below is neutral; set what you like. core/scripts/make_config.py copies the settings to brain.config.json `writing`, where deslop.py, ship.py and the mods read them. -->

- Em dashes: allowed
<!-- allowed (default): the brain may use them.
  avoid: the brain avoids them; deslop.py and the em-dash check flag each one as a warning and never rewrite it.
  zero: none in anything the brain writes or shows you. deslop.py rewrites each to a comma, the em-dash check blocks a reply, a ship and a send, and a spaced hyphen swapped in for one is flagged. Old documents keep theirs. -->
- De-slop: always
<!-- always (default): only text that leaves Claude (posts, messages, PRDs, docs, decks, drafts, artifacts, and anything sent through a tool) gets the full /deslop pass, unasked. Chat replies get no automatic pass; code and data are exempt.
  on release: only text sent or published through a tool (artifact, chat post, email, doc, ticket, GitHub body) gets the pass; a draft or report that is only written does not.
  on ask: the brain still writes to the banlist, but runs the full /deslop pass only when you ask for it. -->
- Bare lines: no
<!-- no (default): answers use normal bullets.
  yes: answers and copy-ready cells have no leading dash, even when you ask for bullets. -->
- Bullet periods: keep
<!-- keep (default): bullets end as written. drop: deslop.py takes the final period off a bullet that holds one sentence. -->
- Bold: as needed
<!-- as needed (default): bold where it helps scanning. title only: bold only a title line; none: never. -->
- Emoji: none
<!-- none (default): the meta scan blocks emoji in anything that leaves the chat. allowed: it does not. -->
- Exclamation marks: allowed
<!-- allowed (default) / none: never in a post, ticket or doc. -->
- Vocabulary: plain words
<!-- plain words (default): your words and the team's, or plain everyday ones; never a label the brain coined.
  my words only: never give you a word you have not used yourself; a coined label is replaced by your own word. -->
- People metrics: never
<!-- never (default): never propose man-hours, per-person time or per-person productivity; measure the work and its outcomes. allowed: this line is off. -->
- Notes and short fields: plain sentences
<!-- plain sentences (default): short fields read as short sentences.
  telegraphic: notes and short fields drop articles and lead-ins, and "X = Y" pairs are fine. -->
- PRD headers: as in the template
<!-- as in the template (default): headers exactly as core/templates/prd.md writes them (Sentence case).
  ALL CAPS / Title Case: every PRD header in that case; the stress checks and the PRD header check match any case. -->
- User story: steps
<!-- steps (default): steps from the trigger to the result, one line per step, each tracing to a source; no "As a ..." persona. as a: the "As a <user>, I want ..., so that ..." form. The PRD stress check T7 reads it. -->
- Voice examples: [`voice-examples.md`](./voice-examples.md)
<!-- Real text you sent, verbatim. The slack-post skill and /deslop match their register and sentence shape. -->
- Words I never use: <list>
<!-- Your own banlist, comma separated: words you dislike beyond the AI-tell list in AGENTS.md § De-slop. The never-words check (company/checks.json) warns on each one in a reply, a ship and a send. -->
- Words I always use: <none / pairs, e.g. "connected" not "wired">
<!-- none (default, also when left as the placeholder). Or pairs, comma separated, e.g. "connected" not "wired": the brain swaps each listed word in (AGENTS.md § Output style). The bullet marker for tickets is a ticket-tool setting: COMPANY.md § Ticket defaults. -->

## Chat posts

<!-- The house style of your team-chat posts (core/rules/chat-posts.md, the slack-post skill). Your voice examples beat every row here. -->

- Greeting: none
<!-- none (default) / your own opener, e.g. "Hi team" or "Hey everyone" -->
- Title: bold
<!-- bold (default) / bold with "!" / none -->
- Summary line: plain
<!-- plain (default): one plain line with the link. bold italic TL;DR: "TL;DR:" in bold italic. none: no summary line. -->
- Sign-off: none
<!-- none (default): end on the last point. Or your own, e.g. "Thanks". -->
- Times: as the reader writes them
<!-- as the reader writes them (default) / 24-hour (14:30) / 12-hour (2:30 pm) -->
- Reply deadlines in announcements: allowed
<!-- allowed (default) / never -->
- Dates: as the reader writes them
<!-- as the reader writes them (default) / weekday and ordinal ("Monday the 18th") / ISO (2026-05-18) -->

## Chat triage

- Scope: mentions and direct messages only
<!-- mentions and direct messages only (default): an untagged thread needs nothing from the owner (core/rules/mentions-are-the-signal.md). also these channels: <#channel, #channel>: those channels are swept in full as well. -->

## Frozen text

- Text I wrote stays byte for byte, typos included: yes
- Text a teammate wrote stays byte for byte; raise only factual errors: yes
<!-- If your text reads wrong, the brain tells you; it never fixes it. -->
- Teammate text against my later comment: teammate's text wins
<!-- teammate's text wins (default): where a teammate's text and the owner's later comment or scope cut disagree, the teammate's text stays and the clash is raised. my latest word wins: the owner's later comment applies. -->

## Tightening strength

- Floor: 10%
<!-- A tighten pass must cut at least this share of words without losing a fact, or it goes again (deslop_facts.py verify). 0% turns it off; raise it, e.g. 15% or 25%, for a harder cut. -->
- Bullet ceiling: 30 words
<!-- The long-bullet flag and the bullet-words check fire over this. 0 turns them off; 20 is strict. -->
- Chat and ticket floor: any cut
<!-- The floor for chat posts and ticket text, which start short. any cut (default): a pass must leave fewer words; one that rewords at the same length did not run. 0: a pass may cut nothing. Or a share of words, e.g. 10%. The fact check runs either way. -->
- Fresh review from: <150> words
<!-- Text shorter than this gets the added-fact check only, with no fresh review agent. -->
- Report the cut: word count before and after
<!-- word count before and after (default): a tighten pass reports both counts (AGENTS.md § Tightening is measured). final text only: the reply shows the result, with no review rounds, flags, receipts or cut shares; the checks still run. -->
- Fat pass: show the list first
<!-- show the list first (default): /deslop stage 2 shows cut or keep for each fat line before cutting. cut and name: it cuts them and names only the lines cut; lines the owner wrote still need a yes. -->
- Fresh review model: any model other than the writer's
<!-- The model the fresh review agent of /deslop stage 5 runs on: any model other than the writer's (default), or a model name. -->

## Cadence settings

- Maintenance reviews (`/review`): weekly
<!-- weekly (default): /review ends its report with the next due date, 7 days after the last report. on demand only: no due date. No runner starts /review: it runs when you ask. -->
- Recurring reads at session start: <none / daily chat mentions / daily meeting ingest / weekly open-items check / daily product changes / weekly release notes / monthly competitor refresh>
<!-- Each read is one row of knowledge/org/recurring-reads.md, by the same name; /load runs the rows named here when due. -->
- Weekly changelog: <none / Monday>
<!-- The weekday that labels the release-notes window (release-notes skill, Step 1); it starts no run. Runs come from Recurring reads at session start (`weekly release notes`) or your ask. -->
- Work week: Monday to Friday
<!-- The days a weekly post covers, such as the weekly status update (slack-post skill). Scheduled weekly jobs and digests run on its first day, and a built done log starts its week there. Default Monday to Friday; e.g. Tuesday to Saturday. -->
- Daily brief: <on / off>
<!-- on: /load runs /brief once a day (or a scheduled job does, core/scripts/jobs/README.md): what changed, what is due today, what needs a reply, as a draft in drafts/. off (default): run /brief by hand. -->
- 1:1 prep: <day before / off>
<!-- day before: /brief lists tomorrow's 1:1s from the calendar and drafts a /prep agenda for each (core/templates/one-on-one.md). Needs a Calendar row in COMPANY.md § Work tools. off (default): /prep only when asked. -->
- Weekly customer touchpoint, run by the `discovery` skill § D: <none / a weekday>
<!-- A weekday: when you ask for the weekly touchpoint, the discovery skill § D lists that week's interviews, digests not yet written and the outcome with the fewest touchpoints. none (default): skipped. No runner starts it. -->
- KPI review when a KPI file's next review date passes, run by the `metrics` skill § D: <yes / no>
<!-- yes: whenever the metrics skill runs, § D lists every KPI file past its next review date and offers to review each. no (default): only the KPI you name. No runner starts it. -->
- Calls counted from: all
<!-- all (default): call analyses count every call. Or a date, YYYY-MM-DD: only calls from that day on (the discovery skill). Every count names its unit and filter either way. -->
- Closed-log lookback: 90 days
<!-- How far back the open-items list searches closed logs before re-adding an item (core/rules/open-items.md, the whats-open skill). -->
- Done log: <by hand / built by a script: `py -3 core/scripts/build-done-log.py`>
<!-- By hand (default): /save adds a row for each finished piece of work. By a script: /load runs it weekly and nobody adds rows; core/scripts/build-done-log.py builds the log from git (python3 on Mac and Linux). -->
- Done log skip word: none
<!-- A word in a local/folders.md line that keeps that folder's repos out of a built done log, e.g. "private". none (default): every listed repo counts. -->

## Replies

- Big answers with 3+ points: no
<!-- no (default): the full answer at once. yes: one-liners first: one line per point, then the one you pick in full. -->
- Owner calls timing: all together at the end
<!-- all together at the end (default): do the work that needs no answer, then ask every call at once. as each comes up: ask each call when it arises. -->
- Applied edits: full list
<!-- full list (default): after edits made on your go, the reply lists each one. a count and the open calls: the reply gives how many edits were applied and only the calls still open. -->
- Questions to me as A or B with your pick: no
<!-- no (default): plain questions. yes: each question comes as two named options and the brain's pick. Every skill and command that asks you a call reads this row. -->
- Calls per question: all in one ask
<!-- all in one ask (default): one question dialog holds as many calls as fit. one at a time: one call per question, and only the clear-cut ones; the rest wait, with their evidence. -->
- Free-text pointer in questions: no
<!-- no (default). yes: every question dialog ends with "Or type your own line in Other." -->
- Items in an open-items list: all
<!-- all (default): every open item, ranked. Or a number, e.g. 3: only the top ones, the rest on ask. The whats-open skill reads it. -->
- Top candidates shown: 3
<!-- How many ranked candidates the prioritize skill reports, the rest on ask. -->
- Difference lists: evidence inline
<!-- evidence inline (default): a competitor gaps list shows each line with its evidence (the competitors skill). short lines: a few words per line; evidence, sources and caveats stay in the saved gaps file. -->
- In-progress items: hide
<!-- hide (default): the owner's work in progress stays off an open-items list (the whats-open skill). show: it stays on, with where it stopped. -->
- Ticket ids in lists: hide
<!-- hide (default): no ticket or PR numbers in open-items lists; a link is fine. show: the id next to each item. title everywhere: every reply names tickets and projects by title, an id only inside a link. -->
- Note-mode reply: `·`
<!-- The only reply in note-taking mode (the notes skill). Default a bare dot; e.g. "noted". -->
- Paste-ready text also goes to the clipboard: no
<!-- no (default): text in a fence only. yes: also copied to the clipboard. The reply-check clipboard check runs only when a checks.json row with id clipboard is present; with no, leave that row out. -->
- Run costs in replies: show
<!-- show (default) / hide: no cost of a run, agent, job, eval or API call in a reply; logs may keep it. -->
- Approved reply examples: <path / none>
<!-- Replies the owner accepted as written, verbatim; the context mod shows them as examples. -->

## Skill rules

<!-- Rows for the owner's own rules folders and files, same columns as COMPANY.md § Skill rules. A skill with a row in both files reads both. -->

| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |
| --- | --- | --- | --- | --- | --- |
| <skill> | <kind / none> | <folder / none> | <path / blank> | <path / blank> | <path / blank> |

## Skill triggers

<!-- The owner's own spellings and words that should start a skill, typos included. Company names go in COMPANY.md § Skill triggers. -->

| Skill | Extra trigger words |
| --- | --- |
| <skill> | <"word", "word"> |

## Agents

- Agent lines file: <path / none>
<!-- Lines every subagent gets at start, such as "no stash or reset in a shared repo". none (default): no lines. A starter file ships: `core/templates/agent-lines.md`. -->
- Agent commits: main session
<!-- main session (default): subagents leave committing to the main session. own files by path: a subagent commits only its own files, `git commit -m "..." -- <paths>`, never -a, and pushes only when its brief says so. -->
- Denied agent types: <untyped, `general-purpose` / none>
<!-- Agent types the gate mod refuses. untyped is a call with no type; a trailing * matches a prefix. -->
- Fan-out threshold: 8
<!-- Main-thread tool calls with no agent before the context mod nudges to fan out; 0 turns it off. -->
- Fan-out deny at twice the threshold: <yes / no>
<!-- yes: the second nudge denies that one call (its retry passes); no: a second nudge only. -->
- Fan-out limit: none
<!-- A machine load cap the fan-out note names, e.g. "keep total CPU under 80%". none (default): no cap. -->

<!-- Pane colors for the brain's own agent types; color names the agents pane knows. -->

| Agent type | Color |
| --- | --- |
| <type> | <color / none> |

## Private paths

<!-- Paths the gate mod guards. Brain row: reads denied unless the owner's prompt names them. Personal data rows: deletes only, and only once COMPANY.md § Locks holds a personal-data-delete row; reads of them are not guarded. Words match anywhere in a lower-cased path. -->

| What | Paths |
| --- | --- |
| Brain | `self/` |
| Personal data | <`path`, `path` / none> |
| Personal data words | <`word`, `word` / none> |

## Machines

<!-- One row per machine the owner works on, for what the gate mod denies there. Platform: the session platform (win32, darwin, linux). Instead: what the deny tells Claude to do. Why: the owner's words, with the date. "none" denies nothing. -->

| Machine | Platform | Denied agent types | Denied commands | Denied skills | Instead | Why |
| --- | --- | --- | --- | --- | --- | --- |
| <name> | <`win32` / `darwin` / `linux`> | <`type` / none> | <`command` / none> | <`skill` / none> | <text / none> | <"words", date / none> |

## Machine sync

<!-- Optional, for an owner who works on more than one computer: docs/machine-sync.md. "none" or the blank placeholder turns it off, and startup never mentions it. One computer: leave it none. -->

- Sync repo: <path on each machine / none>
- Pull script: <path / none>
- Jobs file, one line per job queued for a machine: <path / none>
- How the brain tells the machines apart: <rule, e.g. a folder that exists on one machine only / none>

## Titles

<!-- Session titles, for a title tool that reads a rules file. "none" skips the title step in /save. -->

- Title rules file: <path / none>
- Examples kept: 20

## Browser

- Mac app: <app name, e.g. Google Chrome / none>
<!-- Mac only: the app a bare `open <page>` goes to; none leaves the command as written. -->
- Open pages after a build: no
<!-- no (default): after a build, serve or publish, give the page's path or link; open it only when asked. yes: open it once, then say refresh. -->

## Pages

<!-- Pages the brain builds for the owner to view. -->

- Theme: follows the system
<!-- follows the system (default) / light / dark. A toggle to the other theme is fine. -->
- Detail: open
<!-- open (default): every section shows. folded: detail below the first level folds, open on a click. -->

## Commits

- Automatic commit subjects: <`^regex`, `^regex` / none>
<!-- Commits the machine makes on its own, left out of the session-start commit list. Matched on the subject. -->
- Push after commit: only on ask
<!-- only on ask (default): commit, and push only when the owner asks. to origin when it exists: /save and /load push to origin after each commit. -->

## Check settings

<!-- Settings a check reads beyond its rule, one row each: checks.<id>.<setting> in brain.config.json. Value: backticked items; write a regex pipe as \|. -->
<!-- Reply cap: the context mod counts the words of each reply once a reply-length Mode row is set (`log` or `on`); a reply-length Words row sets the cut (170 with no row). A Words row needs a rule for reply-length in a rules file's checks: front matter. -->

| Check | Setting | Value |
| --- | --- | --- |
| size-budget | Rule | `core/scripts/README.md § Size budget` |
| size-budget | File .claude/commands/deslop.md | `5000` |
| size-budget | Always loaded | `6000` |
| size-budget | File .claude/commands/load.md | `2600` |
| size-budget | File core/skills/data-pull/SKILL.md | `3800` |
| size-budget | File core/skills/release-notes/SKILL.md | `3300` |
| size-budget | File core/skills/whats-open/SKILL.md | `3200` |
| size-budget | File core/skills/prototype/SKILL.md | `3000` |
| size-budget | File core/skills/brain-audit/SKILL.md | `2800` |
| <check id> | <setting name> | <`value`, `value`> |
