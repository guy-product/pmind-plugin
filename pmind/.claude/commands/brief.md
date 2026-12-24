---
description: "Daily brief: what changed, what is due today and what needs a reply, one line each with its link, from your connected tools and the brain's own due items. A draft only; nothing is sent. Use for /brief, \"morning brief\", \"daily brief\", \"what did I miss\", \"brief me\"."
---
# /brief: the daily brief

One short draft a day: what changed since the last brief, what is due today, what needs a reply. Reads only, except § Chat sweep, the brain's one chat sweep, which files new asks into the waiting list. Brain root: see [`load.md`](./load.md).

Runs three ways:
- By hand: `/brief`
- From `/load`, once a day, when PERSONAL.md § Cadence settings says `Daily brief: on` (the `Daily brief` row of [`knowledge/org/recurring-reads.md`](../../knowledge/org/recurring-reads.md))
- Unattended, as a scheduled job: [`core/scripts/jobs/prompts/brief.md`](../../core/scripts/jobs/prompts/brief.md), scheduled per [`core/scripts/jobs/README.md`](../../core/scripts/jobs/README.md) § Schedule it

## Steps

1. **Load.** Read this command's lessons file if it exists (its Skill rules row, else `<brain>/.claude/commands/lessons/brief.md`), `personal/PERSONAL.md` § Owner and § Cadence settings, and the `Daily brief` row of `knowledge/org/recurring-reads.md`. Its last run is the window start; no date there means the last 24 hours. Today's draft `drafts/YYYY-MM-DD-brief.md` exists already: show it and stop, unless the owner asked for a fresh one.
2. **Which tools.** Read `company/COMPANY.md` § Company and § Work tools. A tool is read only when its row names it and it is connected in this session.
   - Rows read: Calendar, Team chat, Tickets and projects, Meeting transcripts, and when connected Errors and monitoring, Product feedback and roadmap
   - A row that says `none`, has no row, or whose tool is not connected: skip it and add one line under § Skipped
   - `Name: none` under § Company ([`core/rules/no-company.md`](../../core/rules/no-company.md)): skip every company tool and company file; read only a Calendar row the owner kept for personal use, plus the `waiting-on-owner.md` and `notes/` reads of step 4
3. **Read the tools**, read-only, everything since the window start. Fan out one agent per tool when more than one is connected.
   - Calendar: today's and tomorrow's events the owner accepted or has not answered. Today: every event, with its time and link. Tomorrow: only 1:1s (step 5) and meetings with someone outside the company
   - Team chat: run § Chat sweep. Its new asks go under § Needs a reply; it is the only chat read here
   - Tickets: issues assigned to the owner that changed state or got a comment; issues where someone mentioned the owner. The owner's own edits are left out
   - Errors and monitoring: new or regressed errors since the window start. Product feedback and roadmap: new requests or ideas that name the owner's area
   - Meeting transcripts: meetings that ended since the window start, title and link. Note which have no digest yet in `knowledge/org/meetings/` or `knowledge/users/voc/calls/`
4. **Read the brain's own due items.** Every date absolute per [`core/rules/dates-and-ids.md`](../../core/rules/dates-and-ids.md).
   - Promises due and launch checks due, as [`whats-open`](../../core/skills/whats-open/SKILL.md) § Promises and launch checks due defines them. Skip under no company
   - [`knowledge/org/waiting-on-owner.md`](../../knowledge/org/waiting-on-owner.md) § Open: items added since the window start, then the 3 oldest
   - `notes/` for today and yesterday: lines the owner marked as a to-do for today (`TODO`, `to-do`); other note lines are not listed. Today is `date +%F`: a notes file of any other date is not read for this, however recent
   - Check each item at its source before listing it (open its Source file and any newer one on the same row or ask): a newer source that moves a due date wins (core/rules/sources-and-homes.md § Which source wins), so list the new date with the stored one named as out of date, an owner call; a quoted line that already closes it makes it "likely done", proposed for close with the quote. The brief only reports these: the promises file and the waiting list stay as they are
5. **1:1s tomorrow.** A 1:1 is a calendar event tomorrow with the owner and one other person, or a title with `1:1`, `1on1` or `one on one`. With no calendar connected, there are none to list.
   - Each one gets a line under § Due today: "1:1 with <name> tomorrow <time>", with the event link
   - PERSONAL.md § Cadence settings says `1:1 prep: day before`: run [`/prep`](./prep.md) `1:1 <name>` for each, in its draft mode, and link its draft on that line. Prep already drafted for that meeting: link it, do not redo it
   - `1:1 prep: off`, or no such row: list them only
6. **Draft** `drafts/YYYY-MM-DD-brief.md`, dated today, in this shape. One line per item, each ending with its link (the event, message, ticket, transcript or brain file); a waiting-list item links its own Source, not the waiting list, and a promise links its row's Source file, not the promises file, in the draft and in the chat. At most 7 lines per section, then `+N more in <where>`. An empty section says `Nothing.`

   ```markdown
   # Brief, YYYY-MM-DD

   Since: YYYY-MM-DD HH:MM

   ## What changed
   - <ticket state changes, new comments, new transcripts, new waiting items, launch evidence>

   ## Due today
   - <today's meetings with times; promises and launch checks due; 1:1s tomorrow with their prep draft>

   ## Needs a reply
   - <mentions and DMs not yet answered; tickets where someone asked the owner; the oldest waiting items>

   ## Skipped
   - <each tool not read, and why: none in COMPANY.md, not connected, no company>
   ```

   - Facts only, from the source; quote an ask in its own words. Never infer a motive, a number or a deadline
   - Em dashes per PERSONAL.md § Writing taste; plain words; each line one item
7. **Hand it over.** Show the same text in the chat; the reply adds only the answer to any question asked with the brief, the `Calls I made:` line and the owner's calls, never notes on scans, de-slop passes, reviews, commits or remotes. Then set the `Daily brief` row's last run in `knowledge/org/recurring-reads.md` to now (`YYYY-MM-DD HH:MM`).
8. **Commit**, only when this ran by hand or from `/load`: first `git add drafts/YYYY-MM-DD-brief.md <prep drafts>`, since a commit by path refuses a file git does not track yet, then `git commit -m "brief YYYY-MM-DD" -- drafts/YYYY-MM-DD-brief.md knowledge/org/recurring-reads.md knowledge/org/waiting-on-owner.md <prep drafts>`. Never `-a`. A scheduled run never commits; the next `/load` or `/save` does.

## Chat sweep

The brain's one read of team chat for asks of the owner, with one last-run date: the `Chat mentions` row of `knowledge/org/recurring-reads.md`. Step 3 runs it; `/load` runs it alone as the `Chat mentions` read when `/brief` does not run that day. `whats-open` and the `Open-items check` read the waiting list it fills and never search chat themselves.

1. **Window.** From the `Chat mentions` row's last run to now. A placeholder or no date: the last 7 days.
2. **Other sessions first.** `git log --since="<window start>" -p -- knowledge/org/waiting-on-owner.md`: items added or closed elsewhere since the last sweep.
3. **Search** the owner's mentions and direct messages in the window, plus every message in the channels PERSONAL.md § Chat triage names (none by default), per [`core/rules/mentions-are-the-signal.md`](../../core/rules/mentions-are-the-signal.md); no other channel reads. Leave out a message the owner or a teammate already answered in the thread.
4. **File each new ask** that waits on the owner and has no ticket into `knowledge/org/waiting-on-owner.md` § Open, in the `whats-open` skill's line shape (its step 10), after the closed-log check of [`core/rules/open-items.md`](../../core/rules/open-items.md). An ask with a ticket gets no line. An unclear one goes to § Unclear per [`core/rules/unclear-items.md`](../../core/rules/unclear-items.md).
5. **Record the date.** Set the `Chat mentions` row's last run to now (`YYYY-MM-DD HH:MM`). Nothing else holds a chat sweep date.

## Limits

- Read only on every tool: never send, post, react, mark read, accept or decline an invite, move or comment on a ticket. COMPANY.md § Write gates still applies to anything the owner asks for after reading the brief
- Writes exactly: the brief draft, the prep drafts step 5 names, the `Daily brief` and `Chat mentions` rows' last runs, and the new asks § Chat sweep files into `waiting-on-owner.md`
- Unclear item: list it under § Needs a reply as written; never ask anyone
- Never read `self/` unless the owner asks

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/brief.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
