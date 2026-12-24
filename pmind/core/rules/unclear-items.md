# Unclear items

Every time the brain files or classifies input (meetings, chat, tickets, notes), each item gets one of three outcomes. Never force a yes or no. Never file into an "other" bucket.

Sources: [two thresholds, a middle band of its own](https://docs.typesafe.ai/patterns/noul-screen.md), [ask whether any option fits first](https://docs.typesafe.ai/patterns/companion-noul.md).

## The three outcomes

| Outcome | When | What happens |
| --- | --- | --- |
| File it | Clear home, clear owner, clear meaning | Write it to its canonical file |
| Unclear | Not clear enough to file, not clear enough to drop | Park it, then ask the owner the gate question |
| Drop it | Clearly not the owner's, not product work, or noise | Nothing filed ([mentions rule](./mentions-are-the-signal.md)) |

A classification table (yes, no, which tier) gets a separate "Don't know" column for items with no evidence, never a forced guess.

## Deciding

1. Retrieve first (AGENTS.md § Look before you ask): search the brain for the missing piece
2. Ask "does any canonical home fit?" before picking one
3. One home fits: file it
4. No home fits, or two fit equally: unclear
5. Never pick the nearest home to avoid unclear
6. Never file into "other", "misc" or a catch-all section

Unclear covers:
- Who owns it is unknown
- Where it belongs is unknown
- Whether it is a real ask is unknown
- A fact the brain cannot confirm from a source

## Park it

- Add one line to [`knowledge/org/waiting-on-owner.md`](../../knowledge/org/waiting-on-owner.md) § Unclear
- Line shape: `- <date> <item>. Missing: <what>. Who would know: <name>. Source: <link>`
- Who would know: from COMPANY.md § People and roles or `knowledge/org/team.md`
- No one fits: write "unknown" and ask the owner who would know

## The gate

- Asking someone is a chat write
- COMPANY.md § Write gates applies
- Nothing is sent without the owner's yes
- Gate questions follow PERSONAL.md § Replies, the `Owner calls timing:` row (default `all together at the end`)
- Background agents never ask or send: they park and report the lines
- The chat tool is COMPANY.md § Work tools, row "Team chat"
- Team chat is `none`: skip the offer; the item stays parked

```
Unclear, <count> items. Want me to ask?
1. <item>. Missing: <what>.
   Ask <person> in <team chat>? Draft: "<the question, one or two lines>"
2. ...
Reply yes, no, or yes to 1 and 3.
```

- The question follows [`chat-posts.md`](./chat-posts.md) and PERSONAL.md § Writing taste
- Yes: send only the questions said yes to; add "asked <date>" to each line
- The answer arrives: file or drop the item, then move its line to this month's closed log per [`open-items.md`](./open-items.md)
- No, or no reply: the line stays parked as it is, with what is missing
- Never re-ask a parked item in the same session
