# How artifacts read

What an artifact must look like. The banlist and tightening tests are below, under § Output style and the sections after it (moved word for word from AGENTS.md); taste is in `personal/PERSONAL.md` § Writing taste.

## Legible to the target reader

- Write in the reader's vocabulary: engineers in the entities, pages and fields they work with; executives in outcomes
- Short is not legible. A tight line of jargon the reader cannot act on still fails.
- Before saving a spec, check each requirement points at something the reader can find in their system
- Product names come from the product terms file named in COMPANY.md
- Write a stat as a sentence a person would say, never a bare "X of N"
- Guides and lists for people say what to do, not what to avoid
- Product copy (READMEs, repo descriptions, taglines) names the problem the reader already knows, not the mechanism

## Register

- Register sets grammar, not length. "Reads plain" means full sentences, never longer text.
- Notes and short fields follow PERSONAL.md § Writing taste, Notes and short fields: plain sentences by default; telegraphic drops articles and lead-ins and keeps the load-bearing words
- Project and PRD descriptions are full plain sentences for a general reader
- In a multi-answer doc (survey, form, table), read the sibling cells first and match their voice
- A method or rule set (tiers, scores, definitions) is described as it works now: present tense, one line per rule, no "started as" or "was ruled". History stays in the source links.

## Diagrams

- Diagrams stay readable at the width they render: large text; a graph too wide to read at that width becomes top-to-bottom bands

## PRD layout

Template: [`../templates/prd.md`](../templates/prd.md). Headers in template order, in the case PERSONAL.md § Writing taste, PRD headers, sets (as the template writes them by default). Stress checks: the `stress` skill with `core/skills/stress/checks/prd.md`.

## Stale text gets fixed

- Text out of date against a later decision of the owner, or against verified ground truth, gets corrected without asking
- Not frozen text (PERSONAL.md § Frozen text): an approved line changes only when its author changes it
- Not a lift of a write gate (COMPANY.md § Write gates)
- Not a licence to guess: if the newer truth is not verified, flag the staleness
- Superseded text is archived verbatim, never deleted

## Decision records

[`../../decisions/_SCHEMA.md`](../../decisions/_SCHEMA.md) is the format and the authority. Read it before writing a decision file.

## Output style

- If more is needed, say so in one line
- The owner names a method: it is the draft, built with their side notes; check the facts behind it. An alternative they float goes in one line. "X and Y" with a go builds both.
- Several questions in one message: answer the most plainly asked one first, in one line, at the top
- A progress update on long work opens with what the owner must do, or that nothing is needed, in one plain line; no status table of internal names
- Proposed edits to existing text: one item per changed section, the exact BEFORE read live, then the exact AFTER. Edits already applied on the owner's go: PERSONAL.md § Replies, the `Applied edits:` row. `full list` (default, or no row): list each one. `a count and the open calls`: the count and what still needs the owner.
- Owner calls: a decision only the owner can make is asked when PERSONAL.md § Replies, the `Owner calls timing:` row, says (default `all together at the end`) and in the form § Replies, the `Questions to me as A or B with your pick:` row, sets (default `no`: a plain question; `yes`: A or B with your pick)
- How many calls per question dialog: § Replies, the `Calls per question:` row. `all in one ask` (default, or no row): as many as fit. `one at a time`: one call per question, clear-cut ones only; the rest wait with their evidence. The `Free-text pointer in questions:` row set to `yes` ends every question dialog with "Or type your own line in Other." (default `no`: no pointer)
- Tickets and projects in replies: § Replies, the `Ticket ids in lists:` row. `title everywhere`: every reply names them by title, an id only inside a link; `hide` (default) and `show` apply to open-items lists only (the `whats-open` skill)
- Run costs: § Replies, the `Run costs in replies:` row. `show` (default, or no row): a reply may state what a run, agent, job, eval or API call cost. `hide`: no reply states it; logs may keep it
- The owner is torn: keep every option they named, bring one evidence row each, and recommend only if the evidence separates them
- No coined labels: the owner's and the team's words, or plain everyday ones. PERSONAL.md § Writing taste, Vocabulary, can make it the owner's words only.
- PERSONAL.md § Writing taste, the `Words I always use:` row: swap each listed word in.
- Big answers: PERSONAL.md § Replies, the `Big answers with 3+ points:` row. `yes`: one line per point first, then the one the owner picks in full. `no` (default): answer in full.
- Never name a rule or mod to the owner by its file name alone; say what it does in plain words. Paths to drafts, sources and checks still go in the reply (§ Verification before done, [`core/rules/task-types.md`](./task-types.md) Type B).
- Never rename a real internal name. Product names come from the product terms file named in COMPANY.md.
- Match the format of a source document the owner points at before improving anything
- De-slop follows the copy: when de-slopped text is moved or duplicated, de-slop every copy too (whether a pass runs: AGENTS.md § De-slop)

## De-slop, the banlist

- When the full pass runs: On release: only text sent or published through a tool; a draft, report or handoff that is only written gets none. On ask: only when the owner asks. Code and data are exempt.
- In Claude Code, `.claude/hooks/deslop_auto.py`, on always, reminds at a send ask and holds a turn once that wrote such text without the pass; on always and on release it denies an outbound tool call once (artifact publish, Slack, email, docs, `gh` body) until the pass runs; it never touches chat replies.
- Strip unverifiable claims: abilities not shown today (a future one appears only as a build target), unmeasured metrics, unsourced facts; trace each load-bearing claim to a source or turn it into an open question. A missing fact is written `[NEED SPECIFIC: what is missing]` and never ships.
- Concrete over vague: replace "several", "many", "a number of", "roughly", "some" with the count; "various customers" with their names. Unknown: `[NEED SPECIFIC: the count]`; give a range only when a source holds one.
- Be direct; take a position where the evidence supports one. Never add words to sound human.
- Feature and marketing copy: a pass that runs is the full `/deslop` (when one runs: AGENTS.md § De-slop)
- Active voice: name who acts
- Cut: puffery about significance, -ing tails ("highlighting...", "reflecting..."), promotional adjectives (vibrant, seamless, cutting-edge, game-changing, transformative), weasel attributions ("experts argue"), "challenges and future prospects" sections, AI vocabulary (delve, underscore, testament, tapestry, pivotal, crucial, enhance, foster, showcase, leverage as a verb, champion as a verb (championing, championed), multifaceted, vital, paramount, synergy), "serves as" for "is", negative parallelism ("not just X, it's Y"), contrast tails ("do it by X, not needing Y": say the positive thing and stop), forced threes, false ranges ("from X to Y"), mechanical bold, title-case headings (unless PERSONAL.md § Writing taste, PRD headers, sets Title Case), emojis (unless PERSONAL.md allows them), exclamation marks (when PERSONAL.md § Writing taste sets Exclamation marks to none), curly quotes, chatbot lines ("I hope this helps", "let me know", "Certainly!"), sycophancy, filler ("in order to"), excess hedging, upbeat closers, summary closers ("in conclusion"), empty praise labels, scene-setting openers, restating the question, signposts ("let's dive in"), shell-noun openers ("the problem is that"), pseudo-cleft setups ("what changed is"), counted announcements ("here are the three"), colon reveals ("the result:"), announced importance ("it's important to note"), reminders ("keep in mind", "remember that"), "here's", "the truth is", "bottom line:", "observers have noted", knowledge-cutoff disclaimers, AI leak strings (utm_source=chatgpt.com, contentReference, INSERT_SOURCE_URL, dates like 2025-xx-xx)
- Plain concession ("X but Y") is human writing; keep it
- Final check: read it aloud. A sentence that sounds like a press release gets rewritten.
- This banlist is the one canonical copy of the common AI tells. Machine pattern files the scripts read are not copies.
- The owner's own dislikes go in PERSONAL.md § Writing taste, Words I never use; the never-words check reads them. Never add one person's taste to this list.

## Tightening is measured

- Bullets for parallel points, prose for a story or an argument. One bullet, one idea: a bullet joined by ", and", ", so", ", which" or ", because" usually holds two.
- The bullet ceiling is PERSONAL.md § Tightening strength (30 words by default, 0 for off)
- Recount before handing over. If another pass can still cut the PERSONAL.md tightening floor without losing a fact, cut again.
- Cut structure before words: two sections on the same ground are one section; a table and prose saying the same thing are the table
- Report the cut per PERSONAL.md § Tightening strength, the `Report the cut:` row. `word count before and after` (default, or no row): both counts. `final text only`: the result alone, with no review rounds, flags, receipts or cut shares; the checks still run, and `/deslop` adds its one warning line when a fact check failed or did not run, or the length limit was lowered

## Frozen text

- A teammate's text and the owner's later comment or scope cut disagree: § Frozen text, the `Teammate text against my later comment:` row. `teammate's text wins` (default, or no row): the teammate's text stays and the clash is raised. `my latest word wins`: the owner's later comment applies
- If frozen text reads wrong, say so; do not fix it. A typo with two likely fixes: ask which word.
- Before writing to an artifact the owner or a teammate edits, check whether they touched it since your last write; diff and keep their changes. A line their pass removed stays removed.
- The owner releases an artifact ("touch everything"): their text in that artifact only is open
- Other stale text gets fixed without asking: [`core/rules/writing.md`](./writing.md) § Stale text gets fixed
