# Decision file format

One file per choice, named `YYYY-MM-DD-<slug>.md`. Open this file before you write or change one.

Before saving, check:
1. Every bullet under Backing evidence and Out of scope ends in a source tag: count bullets, count tags, get the same number
2. A file tag is a markdown link that opens from `decisions/`, so it starts with `../`
3. State holds a single value from the table below
4. Reopen if names something you could see happen: a number crossing a line, a person's signal, a date
5. What nobody knows yet goes under Still unknown; Backing evidence holds only sourced facts

```markdown
# Decision record: <the choice, in one line>

## State
pending | decided | superseded | on hold | closed, not answered

## When
YYYY-MM-DD

## Background
<!-- Two to four sentences on the choice in front of us. -->

## Choices on the table
1.
2.

## Chosen
<!-- Blank until it is decided. -->

## Reasoning

## Backing evidence
- <fact>  [src: ...]

## Out of scope
- <what we will not do>  [src: ...]

## Reopen if

## Still unknown

## Related files
- Strategy: `../knowledge/strategy.md` § <section>
- Feature: `../knowledge/product/features/<slug>.md`
```

## State values

| Value | Use it when |
| --- | --- |
| `pending` | The choice is still open and someone is working it |
| `decided` | We picked an option and it holds today |
| `superseded` | A newer record replaced this one; it stays for the history |
| `on hold` | Opened but parked on the owner's word, no pick yet |
| `closed, not answered` | Dropped with no pick; leave it closed unless someone reopens it |

When the owner words a state differently, keep their words and add the value to this table.

## Source tags

A source tag says where a line came from. Each bullet under Backing evidence and Out of scope ends in one, two spaces after the text. Every tag starts with `[src:` so a search finds them all.

| Tag | Use it for |
| --- | --- |
| `[src: <label>](<relative path>)` | A file in the brain: a `source/` copy, a `knowledge/` file by section, an earlier decision |
| `[src: code, <path:line>, <commit>]` | A line of code at a named commit |
| `[src: measured, <system>, <YYYY-MM-DD>]` | A number or state read off a live system that day |
| `[src: said, <name>, <YYYY-MM-DD>]` | Something a person told you, with no written copy |
| `[src: relayed, <who passed it on>, <YYYY-MM-DD>]` | A customer's words as a colleague passed them on, with no customer copy: it weighs as what colleagues think, not first hand |
| `[src: hunch, <name>, <YYYY-MM-DD>]` | The owner's own judgment, with no outside signal yet |
| `[src: known pattern]` | Common knowledge in the industry, not specific to us |
| `[src: chat only]` | Stated in this chat, written down nowhere else |
| `[src: local:<label>/<path inside the folder>]` | A file in a local folder (`local/folders.md`), read in place and never committed; the label, never the absolute path ([`core/rules/local-folders.md`](../core/rules/local-folders.md)) |

Any other relative link to a brain file also counts as a file tag. A web link does not: copy the page into `source/` and link the copy.

## Upkeep

- Records only grow. To change a choice, write a new record that names the old one, and set the old one to `superseded`.
- A pending record is an open choice that still costs us; `/load` lists them at the start of a session
