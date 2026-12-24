# Worked example: Team-chat post

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "draft a post announcing conflict copies"

## What it does

1. Reads `core/rules/chat-posts.md` and COMPANY.md § Work tools: team chat is Slack, so Slack markup and search
2. Picks the kind, a feature post, and reads Kestrin's last feature post in `personal/voice-examples.md` as the model
3. Names the one point: no edit is lost when two people edit offline
4. Drafts, runs `/deslop`, puts it on the clipboard, since Kestrin's PERSONAL.md § Replies says yes to the clipboard row; names no channel

## What came back

````
Model: Kestrin's post on Version history, 2026-09-14
Replying to: none
Tickets: none, searched the ticket tool for "conflict copies"
```
*No more lost offline edits*
When two people edit the same note offline, you now get a Conflict copy with both versions, side by side in Version history.
```
Attach: none
On the clipboard.
Say "send" and I post it; otherwise it stays with you.
````

On a team whose chat is Teams: the same text in Teams markup, sent through the Teams connector on Kestrin's yes, or pasted by Kestrin when none is connected.

## Weekly update

Kestrin: "draft my weekly update for Nov 20 to 26"

### What it reads

The week is the one Kestrin named, 2026-11-20 to 2026-11-26. With no week named, the `Work week:` line of PERSONAL.md § Cadence settings sets it.

- `knowledge/org/done-log.md`: "2026-11-20 | Calendar notes attach to recurring events | feature | done | release notes 2026-11-20"
- Launch watch `knowledge/product/launches/offline-edits.md`: State watching; Evidence 2026-11-25, "41 conflict copies made in the first week" `[src: measured, Sync dashboard, 2026-11-25]`
- Ticket tool, Linear: SYNC-431 "Conflict copy on phone", In Progress; SYNC-436 "Count lost-edit tickets before launch", Blocked, waiting on the Support team's ticket export
- `knowledge/org/stakeholders/*.md` § Owed either way: nothing others owe Kestrin is past its date
- Asks: Kestrin, asked once: "ask Design for a sign on a note that has a conflict copy, Larkspur asked for it"
- Metric: Kestrin tracks conflict copies per week; no other number is in the post

### What came back

````
Model: Kestrin's weekly update, 2026-11-19
Replying to: none
Tickets: [Conflict copy on phone](https://linear.app/acme/issue/SYNC-431) In Progress; [Count lost-edit tickets before launch](https://linear.app/acme/issue/SYNC-436) Blocked; sources read: done-log, launches/offline-edits.md, stakeholders/
```
*Weekly update, Nov 20 to 26*
Shipped
- Notes attach to recurring calendar events
In progress
- <https://linear.app/acme/issue/SYNC-431|Conflict copy on phone>: started, no date yet
Blocked
- <https://linear.app/acme/issue/SYNC-436|Count lost-edit tickets before launch>: waits on the Support ticket export
Asks
- Design: a sign on a note that has a conflict copy (Larkspur asked for it)
Metric
- 41 conflict copies in the first week after launch (Sync dashboard, Nov 25)
```
Attach: none
On the clipboard.
Say "send" and I post it; otherwise it stays with you.
````
