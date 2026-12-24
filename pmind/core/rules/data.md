# Working with data

Which system owns each number, what counts as evidence, and the checks a number passes before anyone quotes it.

> Number looks wrong? Trace it to source; never hand-tweak the output.

## Which system owns each number

<!-- One row per tracked metric or domain. When two systems give different values, treat the gap as a finding, not as rounding. Tools come from company/COMPANY.md § Work tools. -->

| Domain | Source of truth | Notes |
| --- | --- | --- |
| Delivery | <ticket tool> | read-only without a yes |
| Product docs and specs | this brain, `knowledge/` | |
| Customer interviews | <transcript tool> | see [`discovery.md`](./discovery.md) |
| Product usage | <analytics tool> | test accounts excluded, `company/data.md` § Test accounts to exclude |

- A data-availability answer checks every source that holds that data, one line per source

## How strong the evidence is

- Usage numbers, surveys and totals show things moving together, not one causing the other, unless the method proves cause
- Before adding one as evidence, check:
  - How many: write the real N. A small N goes on the watch list; it confirms nothing
  - What else moved: a launch, an outage, a season or a big account landing in the same weeks
  - Truly separate: the same group saying the same thing in two places counts once
- In doubt, land it as a watch item with its caveats: N, correlation only, what would make it causal
- Never raise confidence on one correlational signal
- A pattern across samples names each sample's type; never label them all by the majority
- A data quirk our sources cannot explain: park the cause in one line, with what would settle it, and use the clean part of the data
- A number that moved between two dated files is not a discrepancy: report the latest, note the earlier one is superseded, and stop. On the same fact, the most recent data pull beats older engineering comments, sales sheets, ticket-tool text and brain prose.

## Before a number is quoted

- A separate agent that did not write the query reviews it: joins, date window, grain, test accounts excluded. It re-runs the saved query read-only, output to `NN-<name>.rerun.<ext>` next to the saved output in the pull folder (the only files it writes), and compares the two
- Every query whose numbers reach the answer, checks included, is saved as a file with its output; a number from an unsaved query is never quoted
- The writer never signs off its own number
- Every reported number carries a footer: query or tool call (file path), newest date in the data, filters, reviewer, pulled date
- AI summaries from an analytics tool are leads, never counts
