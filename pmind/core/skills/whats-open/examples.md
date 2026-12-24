# Worked example: What's open

Fictional company: Acme Notes, a shared note-taking app for small teams (`examples/acme-notes/` in the engine folder). Kestrin is the product lead and owner. Every name is made up.

## The ask

Kestrin: "what's open?"

## What it does

1. Reads all of `knowledge/org/waiting-on-owner.md` and the notes for today and the last 3 days. The `Chat mentions` row says the chat sweep ran this morning with `/brief`, so it searches no chat
2. Checks each item live: the thread, Kestrin's later posts, the done log, ticket status
3. Drops the template ask Velloe already answered; marks one item "likely done, confirm"
4. Ranks customer-visible and time-bound first, then writes the list back
5. Shows the top 3 as A or B with a pick, because Kestrin's PERSONAL.md § Replies says yes to that row and sets 3 items

## What came back

```
1. Go or no-go on the phone Conflict copy, Quessa, 2026-11-19
   A: build it next period   B: wait for the KPI's second reading   Pick: A, two accounts lost edits
   Source: <link>
2. Review the changelog draft, Velloe, 2026-11-20
   A: send as is   B: cut the integration item   Pick: A, it is live for everyone
   Source: <link>
3. Reply to Fernhill Studio on phone timing, Ombrin, 2026-11-18
   A: "next quarter"   B: no date yet   Pick: B, no plan of record
   Source: <link>
Also open: 2 more in waiting-on-owner.md
Likely done, confirm: book the Larkspur follow-up call
```
