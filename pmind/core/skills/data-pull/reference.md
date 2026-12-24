# Data pull: reference

The sections of [`SKILL.md`](./SKILL.md) a pull needs only in some runs, moved here word for word. Read the one a step names.

## Experiment and feature-flag readout

Same steps, with these on top.

- Step 3 also pins: the flag or experiment name, the exposure rule (who counts as in each arm), start date, the primary metric, and the guardrail metrics. Write them before looking at results.
- One query counts exposure per arm. Arms that fail the sample-ratio check in company/data.md (default: more than 10% off the planned split): say so first; the readout may be broken.
- A chi-square threshold there: work out the test from that output (chi-square goodness of fit against the planned split) and put the counts, expected counts and p-value on its source line.
- Compare arms on the same window and the same population. A before and after on one group is correlation, never cause; label it.
- Report per metric: arm A, arm B, difference, N per arm. Small N or a short window is a watch item, not a result.
- Name what else changed in the window (releases, pricing, an outage, a big account joining). Find them by date, not by topic: grep `knowledge/`, `decisions/` and `source/` for every month the window spans (`2026-11-`), launches and release notes in any file included. "None found" names where you looked.
- End with one line: keep, roll back, extend, or not enough data. That line is a recommendation; the owner decides.
- Flag state comes from the flag tool's live state, not from a ticket that says it shipped. A flag shown as on may be on for the company's own account only: name the accounts it is on for.

## Analytics-tool route

Same steps, folder, review and footer as a SQL pull; these replace step 5.

- **Tool.** The connector `/connect` set up for COMPANY.md § Work tools row "Product analytics" (Amplitude, Mixpanel, PostHog, Google Analytics or another in `connectors/catalog.json`). No connector, or the call fails: ask the owner to export the chart or report and paste it, once, plus a second export of the same saved chart as `NN-<name>.rerun.<ext>`; with no second export the answer says "not re-run: pasted export" and goes out as a lead, not a checked number.
- **Request file.** `NN-<name>.request.md` before the call: tool and project, report or chart type, event and property names, filters, window and time zone, the exact call with its arguments (or, for a paste, the chart name and where the owner exported it from, with the date).
- **Raw output.** `NN-<name>.json` or `.csv`, as the tool returned it or as pasted, unedited. An empty result is a failure, never a zero.
- **Counts** come from the tool's query or metric API, never from its AI summary or a chart's caption
- **Test accounts.** Exclude them with the tool's own filter (an existing cohort only, or a property on the account id) and name it in the README. The tool cannot filter them: say so under Known errors and label every number with it.
- **Definitions.** An event-based count follows the metric definition the same way SQL does; a tool's built-in metric with another definition is named as such, never quoted as the KPI.
- Footer: `41 conflict copies made (01-conflict-copies.request.md, Amplitude, data to 2026-11-24, test accounts out by cohort, checked by audit agent, pulled 2026-11-25)`

## Data handoff

When pulls go to someone else (a new owner, an analyst, a team taking over a metric).

- Send only what a fresh query cannot give: past values the source no longer holds, traps that make a new query wrong, and why numbers moved
- One history CSV per measure, one row per pull date, same definition only; a changed definition starts a new series
- Readying the data means listing its errors under Known errors in each README, not pulling again or chasing causes

## README template

```markdown
# <Question in the owner's words>

- Date pulled: <YYYY-MM-DD>
- Asked by: <owner or teammate role>
- Definition: <numerator / denominator, or link to the metric definition>
- Window: <start> to <end>; newest date in the data: <date>
- Filters: test accounts out (<filter used>); <other filters>
- Answer shape: <N rows, or one row per thing>: <the columns asked for>
- Answer query: <NN-name.sql, the one query whose output answers the question>
- Checked by: <reviewer agent or person>, <date>, <pass or fail>: <why, one line>

  > <the reviewer's verdict, word for word>

## What we learn

- <learning> (<number>, <file>)

## Known errors

- <what is wrong, which file, how to correct for it>

## Files it uses

| File | What it holds |
| --- | --- |
| 01-<name>.sql | <query> (analytics route: 01-<name>.request.md) |
| 01-<name>.tsv | <raw output> (analytics route: .json or .csv as returned) |

## Queries

<each query in a sql block, same text as the .sql file>
```
