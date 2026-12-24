# Open items

How an item in [`knowledge/org/waiting-on-owner.md`](../../knowledge/org/waiting-on-owner.md) § Open opens and closes. An item closes only on a quoted source line.

Source: [track open items, close each only on a quoted line](https://docs.typesafe.ai/cookbooks/intelliprompter.md).

## Open an item

- Line shape: `N. [short ask, who asked] text. Source: <link>`
- Under it, one indented line: `Closes when: <evidence>`
- The evidence is something a source can show: a reply, a ticket status, a doc link
- Example: `Closes when: the owner posts the go in the launch thread`

## Check new input

- New input (meeting, chat, ticket) is checked against still-open items only
- Closed items are never checked: they sit in the closed logs, not the live list
- An item matches on its Closes when line, not on a shared topic

## Close an item

- Tick an item closed only with a verbatim quote and a link from the source
- Write them under the item: `Closed <date>, <who>: "<verbatim quote>" Source: <link>. Was: <item>`
  - `<date>` is the day you close it, from `date +%F`; the date the quote was said goes with `<who>` (`Closed 2026-12-19, Ana on 2026-12-16: ...`)
- A promise row closes in the form of [`promises.md`](../../knowledge/gtm/promises.md) § Row format instead: `Closed <today>: "<verbatim quote>" <source tag>`, nothing between the date and the colon, and it moves to that file's § Closed
- Then move the item, verbatim with its source link, to the end of this month's closed log (COMPANY.md § Paths, row "Waiting list closed lines, monthly"; default `knowledge/org/logs/waiting-closed-<YYYY-MM>.md`) the same turn
- Before adding a new item, search the closed logs of the last <PERSONAL.md § Cadence settings, Closed-log lookback, default 90> days for its source link. Found: add it again only when a source line is newer than the close
- No quote: the item stays open, shown as "likely done, confirm"
- The owner's own word closes an item too, quoted from `notes/` or the chat

## Never reopen

- A closed item never reopens automatically
- A new ask on the same topic is a new item, with its own Closes when line
