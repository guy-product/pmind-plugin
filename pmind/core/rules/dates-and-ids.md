# Dates and IDs at ingest

When ingest pulls an action item or a deadline, write an absolute date. Copy IDs, numbers and names from the source.

Sources: [resolve dates against the source's own date](https://docs.typesafe.ai/cookbooks/date_extraction_cookbook.md), [copy pre-parsed values, never retype them](https://docs.typesafe.ai/cookbooks/pre_parsed_value_extraction_cookbook.md).

## Dates

- Work the date out from the source's own date: meeting date, message date, comment date
- Never from today's date or the ingest date
- Write it as `YYYY-MM-DD` and keep the source phrase next to it
- Shape: `Due: 2026-03-19 ("next Thursday", meeting 2026-03-12)`
- No date in the source: write `Due: no date stated`
- Never guess a date

## Phrase conventions

| Phrase | Date |
| --- | --- |
| "today", "tomorrow" | The source date, or the day after it |
| "<weekday>", "this <weekday>", "next <weekday>" | The first such day after the source date |
| "in N days", "in N weeks" | The source date plus N days, or N times 7 days |
| "end of month" | The last day of the source date's month |
| "end of quarter" | The Ends date in COMPANY.md § Quarter dates |
| "end of week", "soon", "next sprint", "ASAP" | `no date stated`, phrase kept |

- Every month up to the Ends date in COMPANY.md § Quarter dates is "this quarter", never "next quarter" or the next quarter's name
- Source date unknown: keep the phrase and write `no date stated`
- A phrase not in the table: `no date stated`, phrase kept

## IDs, numbers and names

- Copy ticket IDs, numbers and names character for character from the source
- Never retype them from memory or from another brain file
- Not in the source: write `[NEED SPECIFIC: what is missing]`
- Low-reliability transcripts: [`discovery.md`](./discovery.md) § Transcript reliability
