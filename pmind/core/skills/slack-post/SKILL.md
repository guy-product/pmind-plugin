---
name: slack-post
description: >-
  Team-chat post: draft a post for the chat tool named in COMPANY.md § Work tools (Slack, Teams, Google Chat, Discord, Mattermost or any other) in the owner's own voice, matched to their real posts of the same kind, never sent without their yes. Covers announcements, short notices, posts to the owner's manager, feature posts, roll-ups, the weekly status update and daily summaries. Use for "draft a post", "write a post", "slack post", "teams message", "chat post", "write a message", "post this", "I will post later", "message to <manager>", "announce", "tell the channel", "summary for <person>", "weekly update", "status update", "weekly status". Not for: the weekly changelog (use release-notes); capturing the owner's words verbatim (use notes).
---

# Team-chat post

A post that does not sound like the owner fails. "I will post" means team chat unless the owner names the ticket tool. Worked example: [`examples.md`](./examples.md).

## Chat tool

COMPANY.md § Work tools, row "Team chat", sets search, markup and send. Never assume one vendor's markup, or its word for a channel (space, team, thread).

| Row says | Past posts | Format | Send |
| --- | --- | --- | --- |
| a tool, connected | its search, by the owner's handle from PERSONAL.md | its markup | its send call, only on the owner's yes |
| a tool, no connector | ask the owner once to paste 1 or 2 | its markup if known, else plain text and bare URLs | the owner pastes it |
| none | `personal/voice-examples.md` only | plain text | the owner pastes it |

## Steps

1. **Read the rules**, every time: this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then [`../../rules/chat-posts.md`](../../rules/chat-posts.md).
2. **Pick the kind** (§ Kinds, plus the rules folder's). It sets the shape.
3. **Read the owner's real posts of that kind:** [`../../../personal/voice-examples.md`](../../../personal/voice-examples.md), then their last one in chat. 1 or 2 are the model, over any shape here.
   - The owner's DM or small-group text named as "a good start" is source material: take its points, rewrite for the real reader
   - A "changes requested" list reads every feedback thread live, one agent per source, then matches against the ticket tool
4. **Check it is not answered already.** Read the thread live and search the owner's posts after the ask. Answered: show their reply and link, draft nothing.
   - Answer the asker's exact message and that ask only
   - Several asks: newest first; skip an old ask the thread has moved past unless the owner asks for it
5. **Name the one point:** the ask, the finding, or the one user gain
6. **Draft** in the kind's shape. Story: a few short sentences. Parallel items: bullets. Table: aligned columns in a code block, numbers right-aligned.
7. **Mechanics check** per `core/rules/chat-posts.md` § Mechanics and PERSONAL.md § Chat posts, in the chat tool's own markup
8. **De-slop:** save the draft under `drafts/` and run `/deslop` on it (AGENTS.md § De-slop); a feature post gets the full pass ([`core/rules/writing.md`](../../rules/writing.md) § De-slop, the banlist). Show the final only.
   - Text the owner dictates goes in as they wrote it, no pass; an edit to a draft that passed never restarts the cycle
9. **No channel.** Never pick or name one unless the owner did
10. **Hand over** with § Reply template, post in a fence. Copy to the clipboard (`pbcopy`, `Set-Clipboard`, `xclip`) only when PERSONAL.md § Replies says `Paste-ready text also goes to the clipboard: yes`
11. **Send only on the owner's yes.** Default: the owner sends it.

## Kinds

| Kind | Shape |
| --- | --- |
| Doc, project or proposal | `core/rules/chat-posts.md` § Announcing |
| Short notice (date, room, session) | Full sentences in the owner's voice; no bold headline plus fragments |
| Post to the owner's manager | Open with the work, no label headers. Each finding: what was checked, how, the result (no voice example of this kind: ask the owner for one, once) |
| Feature post | Lead with the one user gain and stay there. No who built it, how, or effort |
| Roll-up of many items | Themes, one short line each: where we are good and where we fail. Fits a phone screen |
| Weekly status update | § Weekly update |
| Daily summary for a person | One line per project, plain name plus a few words; no sub-points or ids. Match their ask |

A rules-folder file with a `Kinds` heading (any level) adds its rows, and a model post if it names one. Its row replaces a row here of the same name; a row whose shape names another skill hands the run to that skill.

## Weekly update

This order, one line per item, until a weekly update in voice-examples.md says otherwise. Only from these sources; what none holds is left out, never estimated.

| Section | Read from | Line |
| --- | --- | --- |
| Shipped | `knowledge/org/done-log.md` rows dated in the week, State done; launch watches (`knowledge/product/launches/*.md`) with a Launched date in the week | the outcome, as the row words it |
| In progress | the ticket tool (COMPANY.md § Work tools): the owner's started items, updated in the week | title plus where it stands |
| Blocked | the owner's tickets blocked by state or label; what others owe the owner in `knowledge/org/stakeholders/*.md` § Owed either way, past its date | what is stuck and what it waits on |
| Asks | the owner's own words for this post; none given: ask once, or leave it out | who is asked, and for what |
| Metric | only when the owner tracks one: the number `knowledge/strategy.md` steers by, latest reading in `knowledge/metrics/<slug>.md`; or a launch watch's newest measured Evidence line | name, value, date, against what |

- The week: the last work week by the `Work week:` line of PERSONAL.md § Cadence settings (default Monday to Friday); posted mid-week, the current one to today
- Never read `knowledge/org/waiting-on-owner.md` here: it holds only what waits on the owner
- No ticket tool or connector: ask the owner to paste the list once
- The template's Tickets line lists every source read
- Model post: [`examples.md`](./examples.md) § Weekly update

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

## Learn and improve

Lessons: the lessons file from step 1. Loop: [`../_learn.md`](../_learn.md). When the owner sends a version, save the sent text to `personal/voice-examples.md` and log each change they made as a lesson; a style rule for every post also goes into `core/rules/chat-posts.md`.
