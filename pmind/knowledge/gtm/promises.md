# Promises to customers

What we told a customer or partner we would do, kept until it ships, slips or is dropped. Not what waits on the owner: that is [`../org/waiting-on-owner.md`](../org/waiting-on-owner.md).

- Who writes rows: `/ingest` adds one when a source holds a promise, quoted. Never infer one: "we're looking at X" or an ask from the customer is not a promise
- Who reads them: `/review` flags open rows past due or due in 7 days, and rows whose linked ticket is done; `whats-open` lists rows due in 7 days; the `release-notes` skill marks rows shipped, or shipped and still owed, when the item ships
- No company (`core/rules/no-company.md`): the tables stay empty and every step that reads this file skips

## Row format

`| N | Account | Who promised | What, quoted | Said | Due | Linked | State | Source | Closes when |`

- N: the next free number, never reused
- Who promised: name or role exactly as the source gives it
- What, quoted: the promise in the source's own words, in double quotes; a `|` inside a quote is written `\|`
- Said and Due: `YYYY-MM-DD`. Due is the date the source states, made absolute per [`../../core/rules/dates-and-ids.md`](../../core/rules/dates-and-ids.md) with the stated words after it, or `none stated`
- Linked: the feature file and the ticket IDs, or `none`; `/tickets` adds the IDs of the issues it creates for the promised work
- State: `open`, `shipped, still owed`, `shipped`, `slipped` or `dropped`. `shipped, still owed`: the item shipped but the launch post does not meet Closes when (an email, a call, a platform still to come); the row stays in § Open with `; shipped <date> <post link>` after its Closes when. `slipped`: past due and still owed, set on the owner's yes or a source line saying so
- Source: a tag from `decisions/_SCHEMA.md` § Source tags, usually a link to the `source/` copy
- Closes when: the evidence that would close it; only that evidence closes the row, never a launch quote that does not meet it. On close: `Closed YYYY-MM-DD: "<verbatim quote>" <source tag>`, then the row moves verbatim to § Closed the same turn ([`../../core/rules/open-items.md`](../../core/rules/open-items.md))

The provenance hook blocks a row with no source tag, no quote, a state outside the five, or a shipped or dropped row with no quoted close, or a `shipped, still owed` row with no `shipped YYYY-MM-DD` in its Closes when.

## Open

| N | Account | Who promised | What, quoted | Said | Due | Linked | State | Source | Closes when |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## Closed

| N | Account | Who promised | What, quoted | Said | Due | Linked | State | Source | Closes when |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
