---
name: slack-post
description: >-
  Team-chat post: draft a post for the chat tool named in COMPANY.md § Work tools (Slack, Teams, Google Chat, Discord, Mattermost or any other) in the owner's own voice, matched to their real posts of the same kind, never sent without their yes. Covers announcements, short notices, posts to the owner's manager, feature posts, roll-ups, the weekly status update and daily summaries. Use for "draft a post", "write a post", "slack post", "teams message", "chat post", "write a message", "post this", "I will post later", "message to <manager>", "announce", "tell the channel", "summary for <person>", "weekly update", "status update", "weekly status". Not for: the weekly changelog (use release-notes); capturing the owner's words verbatim (use notes).
---

# Team-chat post

A tight, de-slopped post that does not sound like the owner fails.

"I will post" means team chat unless the owner names the ticket tool. The skill works with any chat tool; the table below sets each one.

Worked example: [`examples.md`](./examples.md).

## Chat tool

Read COMPANY.md § Work tools, row "Team chat", before step 1. It sets search, format and send.

| Tool row says | Search the owner's posts | Format | Send |
| --- | --- | --- | --- |
| a tool with a connected connector | that connector's search, filtered to the owner's handle from PERSONAL.md | that tool's markup: bold, links, mentions, code blocks | that connector's send call, only on the owner's yes |
| a tool with no connector | ask the owner to paste 1 or 2 past posts of the kind, once | plain text with that tool's markup if known, else plain text and bare URLs | the owner pastes it |
| none | `personal/voice-examples.md` only | plain text | the owner pastes it |

- Never assume one vendor's markup: `*bold*`, `**bold**` and `<url|name>` differ by tool
- A channel or person name is whatever the tool calls it: channel, space, team or thread

## Steps

1. **Read the rules:** this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then the style rules in [`../../rules/chat-posts.md`](../../rules/chat-posts.md), every time
2. **Pick the kind** from the table below, plus any extra kinds in the rules folder (§ Kinds). It sets the shape.
3. **Read the owner's real posts of that kind.** Read [`../../../personal/voice-examples.md`](../../../personal/voice-examples.md), then search chat for the owner's last post of the same kind (§ Chat tool; in Slack-style search, `from:<owner handle from PERSONAL.md> <topic words>`). Pick 1 or 2 as the model and match them over any shape here.
   - The owner's own DM or small-group text named as "a good start" is source material, not the text: take its points, rewrite for the real reader
   - A "changes requested" list reads every feedback thread live, one agent per source, then matches against the ticket tool
4. **Check it is not answered already.** Before drafting a reply, read the thread live and search the owner's posts after the ask. Answered: show their reply and link, draft nothing.
   - A reply answers the asker's exact message, read first, and that ask only
   - Several asks in a thread: newest first; an old ask the thread has moved past is skipped unless the owner asks for it
5. **Name the one point** before drafting: the ask, the finding, or the one user gain
6. **Draft** in the kind's shape. Format by what each section holds:
   - Story (where we were, what changed, where it stands): a few short sentences
   - Parallel items a reader compares: bullets
   - Tables: aligned columns inside a code block, numbers right-aligned
7. **Mechanics check** per `core/rules/chat-posts.md` § Mechanics and PERSONAL.md § Chat posts: named links, the owner's greeting, title, summary line, bold, times, dates and sign-off. Write links and bold in the chat tool's own markup (§ Chat tool).
8. **De-slop:** save the draft under `drafts/` and run `/deslop` on it (AGENTS.md § De-slop). A feature post is feature copy, so a pass that runs is the full one ([`core/rules/writing.md`](../../rules/writing.md) § De-slop, the banlist). Show the final only.
   - Text the owner dictates goes in as they wrote it, with no de-slop pass. An edit to a draft that already passed never restarts the full cycle
9. **No channel.** Never pick or name a channel unless the owner did. Give the text and the attachment list.
10. **Hand over** with the template below: post in a fence. Also on the clipboard (`pbcopy` on Mac, `Set-Clipboard` on Windows, `xclip` on Linux) only when PERSONAL.md § Replies says `Paste-ready text also goes to the clipboard: yes`
11. **Send only on the owner's yes.** Default: the owner sends it.

## Kinds

| Kind | Shape |
| --- | --- |
| Doc, project or proposal | `core/rules/chat-posts.md` § Announcing |
| Short notice (date, room, session) | Full sentences in the owner's voice (core/rules/chat-posts.md § Voice); no bold headline plus fragments |
| Post to the owner's manager | Open with the work, no label headers. Each finding: what was checked, how, the result, in the voice of personal/voice-examples.md (no voice example of this kind: ask the owner for one, once) |
| Feature post | Lead with the one user gain and stay there. No who built it, how, or effort |
| Roll-up of many items | Themes, one short line each: where we are good and where we fail. Fits a phone screen |
| Weekly status update | § Weekly update: default order Shipped, In progress, Blocked, Asks, one metric if the owner tracks one, until a weekly update in voice-examples.md says otherwise; one line per item |
| Daily summary for a person | One line per project, plain name plus a few words; no sub-points or ids. Match their ask |
| Weekly changelog | Use the `release-notes` skill |

Extra kinds come from the rules folder: any file there with a `Kinds` heading (any level) adds its rows, same columns, plus a model post if it names one. A row there with the same kind name as a row here replaces it. A row whose shape names another skill hands the run to that skill.

## Weekly update

The owner's week in one post. Built from the brain and the ticket tool, never from memory; a line no source holds is left out. The sections run in the table's order by default, until a weekly update in voice-examples.md says otherwise (core/rules/chat-posts.md § Weekly update).

| Section | Read from | One line per item |
| --- | --- | --- |
| Shipped | `knowledge/org/done-log.md` rows dated in the week, State done; plus launch watches (`knowledge/product/launches/*.md`) with a Launched date in the week | the outcome, as the row words it |
| In progress | the ticket tool, COMPANY.md § Work tools row "Tickets and projects": the owner's items in a started state, updated in the week | item title plus where it stands |
| Blocked | the ticket tool: the owner's items in a blocked state or with a blocked label; plus what others owe the owner in `knowledge/org/stakeholders/*.md` § Owed either way, past its date | what is stuck and what it waits on |
| Asks | the owner's own words only, given for this post; none given: ask once, or leave the section out | who is asked, and for what |
| Metric | only when the owner tracks one: the number `knowledge/strategy.md` steers by, its latest reading in `knowledge/metrics/<slug>.md`; or a launch watch's newest measured Evidence line | name, value, date, against what |

- The week: the last work week, by the `Work week:` line of PERSONAL.md § Cadence settings (default Monday to Friday); posted mid-week, the current work week to today
- `knowledge/org/waiting-on-owner.md` is never a source here: it holds only what waits on the owner, not what blocks the work or what the owner asks of others
- Ticket tool row says none, or no connector: ask the owner to paste the list once
- An empty section is left out; a missing metric is left out, never estimated
- Ticket links use the ticket title as the link text (`core/rules/chat-posts.md` § Mechanics)
- The reply template's Tickets line lists every source read, so each line can be traced
- Sending stays behind the owner's yes (step 11); the post goes out from the brain only on "send"

Model post: [`examples.md`](./examples.md) § Weekly update.

## Reply template

````
Model: <the owner's post, date, link>
Replying to: <permalink of the message it answers; a new post: none>
Tickets: <every ticket or project the reply touches, as [title](url) plus status; or "none, searched <where> for <keyword>">
```
<post text>
```
Attach: <files, or none>
On the clipboard.   (this line only when step 10 copied it)
Say "send" and I post it; otherwise it stays with you.
````

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| A tight, de-slopped announcement did not sound like the owner | Steps 1 and 3: style rules and the owner's real post of the same kind |
| Asked which channel | Step 9 |
| Added a closing invite | Step 7: end on the last point or the owner's sign-off |
| Drafted a reply to an ask already answered | Step 4 |
| Reused the owner's DM line in a company-wide post | Step 3: a DM is source material |
| A dictated edit restarted the full de-slop cycle | Step 8: dictated text goes in as is |
| Replies shown with no link to the message or the tickets they touch | Reply template: Replying to and Tickets lines on every reply |
| Post came out in one chat's markup for a team on another tool | § Chat tool: markup follows COMPANY.md § Work tools |
| Weekly update filled Blocked and Asks from the waiting list, which holds only what waits on the owner | § Weekly update: Blocked from the ticket tool and stakeholder files, Asks from the owner's words |
| Copied to the clipboard although PERSONAL.md said no | Step 10 follows § Replies |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). When the owner sends a version, save the sent text to `personal/voice-examples.md` and log each change they made as a lesson. A style rule for every post also goes into `core/rules/chat-posts.md`.
