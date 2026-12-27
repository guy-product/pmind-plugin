---
name: whats-open
description: >-
  Show what waits on the owner right now as one ranked list, as long as PERSONAL.md § Replies sets (all by default), each checked live, as A or B with a pick when § Replies asks for that, else as a plain list. Reads the owner's open tickets and projects first (the ticket tool owns their status), then the open lines of the waiting list, customer promises due within 7 days, plus the owner's notes for today and the last 3 days, drops what is done, in backlog or someone else's, and restates the whole list after closes. Also gives a bare list or a work-today list on request. Use for "what's open", "what's left", "what do I owe", "what's waiting on me", "anything else open?", "open items", "what's pending", "what's on my plate", "just the list", "what do I work on today". Not for: ranking a backlog or choosing what to build (use prioritize); taking notes (use notes).
---

# What's open

Only items that wait on the owner: a decision, a send, a go, a review. Leave out "waiting on others" entirely.

The ticket tool owns the status of work items. The waiting list holds only asks with no ticket: a send, a reply, a decision.

Worked example: [`examples.md`](./examples.md).

## Files this skill reads and writes

Each path comes from COMPANY.md § Paths; a missing row means the engine default.

| Row in § Paths | Engine default |
| --- | --- |
| Waiting list | `knowledge/org/waiting-on-owner.md` |
| Waiting list closed lines, monthly | `knowledge/org/logs/waiting-closed-<YYYY-MM>.md` |
| Promises to customers | `knowledge/gtm/promises.md` |
| Recommendation log | none: decided items go to the done log |
| Done log | `knowledge/org/done-log.md`; written by hand only when PERSONAL.md § Cadence settings, the `Done log:` row, says by hand (the default); built by a script: never written here |

The ticket tool is COMPANY.md § Work tools, row "Tickets and projects". The owner's chat handle is PERSONAL.md § Owner.

## Steps

1. **Read the rules, then tickets, then the list.**
   - First this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file)
   - Then the ticket tool: open tickets assigned to the owner, and projects the owner leads or is a member of. Status comes from the ticket tool, never from a brain line. Tool is none: skip to the list
   - A planning period named in the ask (its number or name in the ticket tool, e.g. a cycle or sprint): filter the tickets by that period
   - Then the waiting list in full: every open line, plus parked and unclear lines. Never rank from a partial read or another agent's short list
   - Then the launch checks due (§ Promises and launch checks due), one item each
   - A list line whose ask has a ticket: the ticket wins. Close the line with the ticket link (step 10); never keep both
2. **Read the notes** for today and the last 3 days: `ls notes/2*.md | awk -v d="notes/$(date -d '3 days ago' +%F 2>/dev/null || date -v-3d +%F)" '$0 >= d'` (dated files only, so `notes/README.md` never counts; picked by date, so an older note never comes back), then each file. None in those days: no items from notes. Every line not done is an item, ideas saved for later included.
   - Then the promises due (§ Promises and launch checks due), one item each
3. **New asks come from the one chat sweep.** This skill never searches chat itself. [`/brief`](../../../.claude/commands/brief.md) § Chat sweep files new asks into the waiting list and keeps the one sweep date, the `Chat mentions` row's last run in [`../../../knowledge/org/recurring-reads.md`](../../../knowledge/org/recurring-reads.md).
   - COMPANY.md § Work tools has Team chat `none` (no chat tool): skip the sweep and the line after this one, say "no chat tool, no sweep" in one line; still run the git log line, from the last sweep date or the last 3 days
   - That date is before today, or still a placeholder: run § Chat sweep first, then reread the waiting list. It sets that same date, so the next sweep, by `/brief` or `/load`, starts from there
   - Then `git log --since="<that date>" -p -- <waiting list>`: other sessions close and add items between runs
4. **Verify each item live, this turn:**
   - Who asked, when, still unanswered: read thread replies and search the owner's posts after the ask; check the done log
   - A thread with no reply is not proof it is open; a finding post may need no answer. Unsure: "likely done, confirm"
   - The owner's own word first: grep the lessons file and `notes/` for the item. Their word settles it, even when an ingest re-adds it
   - Match every new hit against the closed lines (step 10, closed-log check) before listing it
   - Ticket: read its live status. Backlog: drop until the owner moves it
   - "Set up a meeting": check the calendar before calling it unbooked
   - Settled by a reaction, email or in person: check; else "likely done, confirm"
   - The owner's reply lands on a listed ask: match it to each sub-question and close or narrow the item this run
   - Handed to someone else, or the owner tagged the person in a post: done, with the date and link
   - Close only on a quoted source line: [`../../rules/open-items.md`](../../rules/open-items.md)
5. **Drop or relabel:**
   - Done or answered: drop
   - Unsure: "likely done, confirm", never open
   - Someone else took it in the thread: theirs, one line at most
   - No clear owner or meaning, a line already under § Open included: unclear, off the numbered list (step 9)
   - The owner's own in-progress work is not an ask: in-progress tickets and in-progress notes stay off the list. Mark a list line in progress in the file; do not show it. PERSONAL.md § Replies, the `In-progress items:` row: `hide` (default, or no row) as written; `show`: keep them on the list, each with where it stopped
   - A line an agent marked "in progress in another tab", "off the waiting list" or the like, in the waiting list or a checkpoint file, is still open: that session is gone. Show it, with its checkpoint
   - Merged is not done: a ticket merged but not yet in production shows as "merged, not in prod yet". Never offer to move it to done until it is in prod
   - List empty: say nothing waits on the owner, and stop
6. **Say who asked.**
   - A manager asking the owner to chase someone is the manager's ask
   - A line from a meeting the owner did not attend is not an ask to the owner: name it as meeting notes, never "X asked", even when the list line says "X asked"
7. **Rank** the whole verified set: customer-visible and time-bound first. Show as many as PERSONAL.md § Replies, row "Items in an open-items list", says: all by default, else the top N with "Also open: <count>" for the rest.
8. **Pick the mode, then show.** Plain words, who asked, when. Ticket and PR ids per PERSONAL.md § Replies row "Ticket ids in lists: hide (default) / show / title everywhere" (title everywhere reads as hide here); a link is fine.
   - Default follows PERSONAL.md § Replies, row "Questions to me as A or B with your pick". Yes: the reply template, each shown item as A or B with a pick and a source. No, or no row: the same items as one bare numbered list with no headings in it: ask, who asked (or "from meeting notes"), when and source, no A or B
   - Bare list (the owner asks for "a list", "just the list"): a bare numbered list of every open ask, the ask and who asked only; no A or B, source or notes
   - Work today ("what do I work on today"): one bare list of work to do (open tickets in to-do, builds, drafts); replies and asks left out
9. **Unclear items:** an ask with no clear owner or meaning goes to § Unclear, per [`../../rules/unclear-items.md`](../../rules/unclear-items.md). Show the count, then the batched gate questions.
10. **Write back** to the waiting list:
    - Only asks with no ticket. Work with a ticket gets no line; update the ticket instead, with the owner's yes
    - Closed-log check before each new item: search the closed logs of the last <PERSONAL.md § Cadence settings, Closed-log lookback, default 90> days for the item's source link. Found: re-add only on a source line newer than the close
    - New items as `N. [short ask, who asked] text` at the lowest free number, each with a `Closes when:` line
    - Close: write the close line in the format of [`../../rules/open-items.md`](../../rules/open-items.md) § Close an item, then move it verbatim, source link included, to the end of this month's closed log the same turn. The live list keeps only open, parked and unclear lines
    - No recheck date or run notes in the live list: the sweep date lives in the `Chat mentions` row (step 3), and the run's result goes in the reply and the commit message
    - A decided item goes to the recommendation log (COMPANY.md § Paths, the `Recommendation log` row) the same turn, one line in the `stress` skill's format: date, question, the brain's pick, the owner's pick, match yes or no, the owner's words. No recommendation log: the done log, only when the `Done log:` row says by hand; built by a script, the closing commit is its record and no row is written
    - Commit by path, only the files this step wrote
11. **After any close,** restate the whole open list as one numbered list, one line each, never only the change.

## Reply template

```
1. <ask in plain words>, <who asked, or "from meeting notes">, <when>
   A: <option>   B: <option>   Pick: <A or B>, <one line why>   (only when PERSONAL.md § Replies says yes)
   Source: <link>
2. ...
3. ...
Also open: <count> more in the waiting list
Likely done, confirm: <item>, <item>
Unclear, parked: <count>, then the gate block from core/rules/unclear-items.md
```

## Promises and launch checks due

The one definition: steps 1 and 2 here, [`/brief`](../../../.claude/commands/brief.md) step 4 and [`/review`](../../../.claude/commands/review.md) checks 7 and 8 read it. No company: skip both.

- Promise due: a row in `knowledge/gtm/promises.md` § Open due within 7 days or past due. One line: `<account>: "<quote>", due <date>, promised by <who>`. A row in State `shipped, still owed` is still owed whatever its due date: add "tell note to send" and the note's path, `drafts/YYYY-MM-DD-tell-<account>.md`, when the `release-notes` skill drafted one. Never copied into the waiting list; the row stays the one home.
- Launch check due: a file in `knowledge/product/launches/` (not `_SCHEMA.md`, not the post-launch reviews `*-review.md`) whose `Check on:` date is today or past and whose State is not checked. One line: `Launch check due: <feature>, check date <YYYY-MM-DD>, <N> evidence lines` (link to the file). Options, in the form step 8 picks: draft the post-launch review now (`release-notes` § Launch watch, step W3), or extend the window to <date>.

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Listed other people's work | Top line: only what waits on the owner |
| Items shown open though done | Step 4: verify live |
| Status kept twice, in the list and the ticket tool | Step 1: the ticket wins |
| Morning notes left out | Step 2 |
| Only the change shown after closes | Step 11 |
| An ingest re-added an item the owner had closed | Step 4: the owner's word first; step 10: closed-log check |
| The owner's own in-progress tickets listed as asks | Step 5 |
| Offered done for a merged ticket not yet in prod | Step 5: merged is not done |
| A line from a meeting the owner missed listed as someone's ask | Step 6 |
| Bare list asked for, the ranked A or B list shown | Step 8: modes |
| A or B shown although PERSONAL.md § Replies says no | Step 8: the default follows § Replies |
| `ls notes/` picked up `README.md` as a day | Step 2: `notes/2*.md` only |
| The newest 4 notes files, weeks old, read as the last 3 days | Step 2: files picked by date |
| Three chat sweeps with three dates (`/load`, `/brief`, this skill) | Step 3: one sweep, `/brief` § Chat sweep, one date in `recurring-reads.md` |
| The waiting list grew with closed lines until open items were hard to find | Step 10: closes move to the monthly closed log |
| Other sessions edited the waiting list between runs | Step 3 reads the git log |
| An item whose facts changed mid-run kept a stale A or B | Rewrite it the same turn |
| A name in the ask was called a typo | Check names in the brain first, then run this skill |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
