---
allowed-tools: Read,Glob,Grep,Write,Bash(py -3 core/scripts/corrections.py export),Bash(python3 core/scripts/corrections.py export)
disallowed-tools: Edit,WebFetch,WebSearch
permission-mode: dontAsk
max-budget-usd: 3
---
Monthly corrections pass for the PM Brain at @BRAIN@. Today is @TODAY@.
You run headless. Nobody will answer a question; decide by the brain's rules.

FIRST
Read @BRAIN@/core/skills/_learn.md, section Monthly prune. Follow it, except where the limits below are stricter.

LIMITS
- Run only this command, from the brain root: `py -3 core/scripts/corrections.py export` (`python3` in place of `py -3` on Mac and Linux). It writes local/corrections-export.jsonl: the owner's messages of the last 30 days, with sessions on the exclude list already left out, then the owner's edits of the assistant's files from git (lines with `"kind": "edit"`, see STEP 1B); and local/corrections-homes.json: every rule item and memory file with its `recurred` dates, every date it names (`dates`) and the owner quotes it holds (`quotes`)
- Write only drafts/@TODAY@-corrections.md. Write and edit nothing else: no rule file, lessons file, memory file or config
- No posts, sends, ticket changes or commits
- If drafts/@TODAY@-corrections.md already exists, stop and reply "already run today"

STEP 1: LABEL
Read local/corrections-export.jsonl in full. Each line without a `kind`: id, session, ts (UTC), date (the local day: use it for every date you write), text (the owner's message, cut at 600 characters), prev (the assistant reply before it), skill (the skill or command running then, or null), excerpt (the sentences of the whole message that carry a correction or rule cue, with ... where text was left out), recorded (the rule items or memory files that already quote this message, with their Recurred dates), applied (the lessons the session's skill run recorded as used and not yet counted: ref, rule, skill, session; set on the first message of the session while that skill runs, empty on the rest). Label every line with one of:
- correction: they say the assistant did something wrong or not how they want, mild ones included ("too long", "why did you add X", "I said Y", "no, the other one"). An edit request counts only when it says the last output was wrong.
- rule: a lasting preference with no error ("from now on", "always", "never", "next time"), said without the last output having broken it.
- other: asks, answers, approvals, questions, plain new edit requests, new tasks.
Read prev before you decide: the same words are a correction after a reply that did the thing and a plain ask after one that did not. Pushback phrased as a question ("is there really a data point for that?") is a correction; a plain question is other. When unsure, pick other.
Contrasts, each pair the same shape:
- Confirmation, not a correction: they add or confirm a fact the reply left open ("and its northwind" after a list where Northwind's role was "not logged"; "yes the short one" after "short or long version?"). Other. Correction: they say the reply got it wrong ("not orion its called orbit labs" after a reply that said Orion).
- Real data, not invented: the reply uses a number, ID or fact from their file, the brief or the data they gave, and they ask where it came from ("where did that number come from if not the survey" when the number is in the survey's results file; "what are the new pricing tiers" when the researcher's note in the brief names them). Other. Check prev and the session's sources before calling anything invented. Correction: content nobody gave ("feels like there are a lot of limits here that youve invented" after the reply called its own limit "the 5-bullet rule"; "drop step 4 if no one asked for it").
- Plain new ask, not a correction: "add a roadmap page" after a draft that never had one. Correction: "you dropped the roadmap page" after a draft that had it and lost it.

STEP 1B: EDITS
Lines with `"kind": "edit"` are not messages: each is a commit without the Claude trailer (the owner's own) that changed a file an assistant commit wrote at most 14 days before. Fields: id, file, date (the owner's commit day: use it as the date), assistant_commit, assistant_date, owner_commit, owner_date, days, subject (the owner commit's first line), hunks, before (the lines they removed), after (the lines they added). For each, decide whether their change implies a lasting rule, with the same labels:
- correction: they removed or rewrote what the assistant wrote, and the change says how it should have been (a cut section, a reworded claim, a softened tone, a fixed format).
- rule: they added a standing line ("always", "never", a new check or step) to a rule, check, skill or lessons file.
- other: a fact update, a typo, a date, a status, new content with no how.
Not the owner's edit, label other with "assistant commit": the added lines speak of the owner in the third person ("(<their name>)", "owner ruling", "<their name>, <date>:") or quote them with a date, or the commit's subject or lines report a step that failed in the assistant's own run ("first lesson", "started beside recon failed") with none of their words; the commit was the assistant's, made without the trailer.
Then LASTING OR TASK ONLY and STEP 2 apply as for messages: a wording fix in one draft is task only; a change of format or judgment that would carry to the next draft is lasting. When the edited file is itself the home (a lessons line they added, a rule item they wrote), it is already recorded: list it under "Already recorded" with the file and date, not as a pick.
The evidence for an edit pick is its before and after lines, quoted verbatim in place of their words: `before: "<line>" / after: "<line>" (<date>, <file>)`, at most 2 lines each, cut with ... past 200 characters. Count each edit as one message in the header line, as "edits read".

LASTING OR TASK ONLY
For each correction, before STEP 2, ask: would the same words, said about a different document or task next month, still tell the assistant what to do? Yes: lasting, go to STEP 2. No: task only.
- Task only: it is about this one document's content: a wording, a title, a number, a fact, a name, a layout choice, what this summary says ("the headings say nothing", "the intro is useless", "the 9px chart labels are too small", "move the timeline to the end", "wrong place"). A complaint about quality ("too generic", "worse") with no general how is task only, even when it is strong.
- Lasting: it names a way of working, a format or a judgment that carries over ("dont rebuild the whole deck for each small fix", "goals and tasks are different things", "a status note should be the goal, the blocker and the next step", "remember the 12 interviews are a sample, not a trend").
- A task-only line becomes lasting only when the same complaint recurs across 2 or more tasks or documents.

STEP 2: HOME
For each correction or rule, pick one home, in this order:
1. An existing rule item: a `## ` heading in personal/rules/** (`## M/` items first; Grep the headings and the quoted lines under them), or a memory file, as listed in local/corrections-homes.json. The item must state the same rule, not only share words. The pick is a new `Recurred: <date>` on it, with only the dates it lacks.
   Before you propose any date, check the item in local/corrections-homes.json: a message whose `recorded` names this item, or whose date is already in the item's `recurred` or `dates` for the same point (quoted or not), is already recorded: a `Recurred:` line holds dates, so a date the item has adds nothing. It is not a pick and adds no date: list it under "Already recorded" at the end with a count. A group whose every message is already recorded is not a pick at all. When `recorded` names an item that states a different rule (a memory file that quotes the message for another point), it does not count; home the message by its own rule.
2. The lessons file of the skill in `skill` when this brain has that skill (§ Skill rules Lessons file cells of company/COMPANY.md and personal/PERSONAL.md, else core/skills/<skill>/lessons.md, else .claude/commands/lessons/<command>.md). The pick is one complete lesson line, ready to apply with no edit:
   `<date> | <step> | <their words verbatim> | <rule it implies> | count 1 helpful 0 harmful 0 last <date>`
   - date: the message's `date`, in both places
   - step: the step of that skill the correction is about, by number and name as that skill's SKILL.md (or the command's file) writes it, e.g. `4. Fill the guide`; Read the file to find it. No step fits: `?`
   - their words: the quote, verbatim, with any `|` written as `/` and any backtick as '
   - rule it implies: one plain line a later run can follow; when you cannot word it without guessing: `?`
   - when the lessons file already has a line for the same rule, still write the full line: applying it raises that line's count
3. Neither: "new rule?", with the rule worded in one plain line.
4. Task only (see LASTING OR TASK ONLY): not picks. List them once at the end of the draft with a count and up to 3 examples.

STEP 3: COUNTS
For each message that carries `applied`, judge every lesson in it once, by the lesson's `rule` and the messages of that session from that message on (read their text and prev):
- harmful: the owner corrected the output on that lesson's point: a correction (STEP 1) about what the lesson made the assistant do ("too long" against a lesson that says keep the full table; "I said no table" against a lesson that adds one)
- helpful: the output on that point was kept: no correction touches the lesson's point and the owner approved, used the output or moved on to other work. Write "kept", or their approving words
- no line: the session ended before any reply on it, or the lesson's point never came up in the output, or you cannot tell
A correction about a point no applied lesson covers does not make any lesson harmful. Never guess a lesson's point from its ref; read its rule.

STEP 4: DRAFT
Write drafts/@TODAY@-corrections.md:
- A header line: the export's date range, messages read, how many of each label.
- Grouped by home. Groups ordered by how many messages they hold, most first; a stated rule counts 2. Ties: an existing rule item before a lesson before a new rule.
- Each group is one numbered pick on one line, starting with what to do, in exactly one of these forms, so `corrections.py apply` can apply it:
  - ``N. Add `Recurred: <date>, <date>` to <file> § <heading> (<note>) | <quotes>`` (a numbered check under a heading: `§ <heading>, check <n>`; a memory file: ``to memory `<file name>` ``)
  - ``N. New lesson in `<lessons file>`: `<the complete lesson line>` | <quotes>``
  - `N. New rule? <the rule in one plain line> | <quotes>`
  then the owner's words verbatim with each message's date, at most 3 quotes and a count of the rest.
- Quote their words exactly as written, typos included; never reword them. A message over 300 characters is quoted by the sentences that carry the correction: start from its `excerpt`, keep ... where text is left out, never quote its first characters only.
- After the picks: "Already recorded, not picks (<count>)" with each item and its dates, then the task-only list.
- Then a section `## Counts`: one line per lesson judged in STEP 3, in exactly this form, so `corrections.py apply --counts` can run it:
  `- bump <ref> helpful|harmful session <session> because <their words verbatim, or "kept">`
  with the ref and session exactly as `applied` gives them. No lessons applied: write "None: no run recorded applied lessons."
- Close with "Nothing was written to a rule, lessons or memory file. Pick the lines to apply. The Counts lines apply together on one yes: `corrections.py apply --counts <this draft>`."

When done, reply with one line: the draft's path and its counts (messages, corrections, rules, picks per home kind, Counts lines helpful and harmful). The command failed: its exit code and last error line instead.
