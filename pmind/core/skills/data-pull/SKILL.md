---
name: data-pull
description: >-
  Answer a product question with a read-only pull from the database or the product analytics tool, saved so anyone can re-run it, and report what we learn with every number sourced. Also reads out an experiment or a feature flag rollout. Use for "pull the numbers", "how many customers", "query the DB", "usage of X", "pull from Amplitude", "analytics numbers", "data pull", "check prod data", "how is the experiment doing", "flag readout", "did the rollout move X". Not for: defining or locking what a KPI means (use metrics); designing an experiment before it starts (use metrics).
---

# Data pull

Turns one question into a saved request (SQL, or an analytics query), raw output and a short readout. The source is read only; the brain keeps the receipts.

Worked example: [`examples.md`](./examples.md).

Config: [`company/data.md`](../../../company/data.md). Schema notes: [`knowledge/data/schema-notes.md`](../../../knowledge/data/schema-notes.md). Number rules: [`core/rules/data.md`](../../rules/data.md) § Before a number is quoted. SQL runs through the `prod-pull` agent ([`.claude/agents/prod-pull.md`](../../../.claude/agents/prod-pull.md)); an analytics pull follows [`reference.md`](./reference.md) § Analytics-tool route.

## Hard limits

- Read only. In an analytics tool: no saved charts, cohorts, dashboards or annotations; query and read only.
- SELECT only. No INSERT, UPDATE, DELETE, DDL, `COPY ... TO`, temp tables or functions that write.
- Connect only with the read-only role in `company/data.md`. Never write a password, API key or connection secret into any file.
- Every customer number excludes every account in `company/data.md` § Test accounts to exclude. Say which filter you used.
- Every analytics query filters on the `Environment filter:` row in that section when it names one (default `none`: no filter); a count without it is suspect.
- Every query you run for the pull, a check or a look at the data included, is a numbered file in the pull folder with its raw output next to it, before its numbers are read. No output to `nul` or `/dev/null`, no SQL typed inline or kept in a temp file, no `scratch/` or other subfolder. A number from a query that was not saved this way is never quoted.
- No number leaves the pull folder without its source line (step 7).
- No PII in saved files: no person names, emails, phone numbers or IP addresses. Customer company names are fine.
- A number you cannot pull is parked with the query that would answer it. Never infer it. If the owner asks for a guess, give one and label it a guess.

## Steps

1. **Load.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then `company/data.md` and `knowledge/data/schema-notes.md`. Then pick the route:
   - SQL: `company/data.md` § Connection names a database. Stop when any field in § Connection or § Read-only role still holds a `<...>` placeholder: name each field and say what to fill. Never connect on a guess.
   - Analytics tool: the question is about events, sessions or funnels, or § Connection says none, and COMPANY.md § Work tools row "Product analytics" (or `company/data.md` § Other data sources) names a tool. Follow [`reference.md`](./reference.md) § Analytics-tool route. That row still a `<...>` placeholder: name it and stop.
   - Warehouse or BI tool: COMPANY.md § Work tools row "Data warehouse and BI" names a connected tool and the question is about the company's own numbers. Same steps as [`reference.md`](./reference.md) § Analytics-tool route, against that tool.
   - Neither: stop. Say no source is configured, and that `/connect` sets up the analytics tool and `company/data.md` § Connection the database.
   If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).
2. **Check first.** `ls knowledge/data/` and grep for the question's metric, then `decisions/` and past session transcripts the agent can read. A numbers question is answered from the brain first, before any query runs. A pull of the same definition newer than company/data.md row "Reuse a pull up to" (default 7 days) answers it: quote that, with its date. Older, a changed definition, or a test-account list changed since the pull: pull again; never quote the old value.
3. **Pin the question.** One line each, written in the folder README before any SQL:
   - Question, in the owner's words
   - Metric definition: numerator, denominator, what each counts. Take it from the metric definitions file in `company/data.md` when one exists; never invent a second definition.
   - Time window and as-of date
   - Grain: per account, per user, per day
   - Answer shape: the rows and columns the question asks for, no more. Rows as `<N> rows` when the question fixes the count (`3 rows` for a top 3, `1 row` for one number or "which X had the most") or `one row per <thing>` (per plan, per arm); then the columns: the key of each row and each number asked for. A row that is an account or other record carries its id (`account_id`) as well as its name: names repeat, ids do not. A row that is a person carries the id alone (Hard limits: no person names in saved files).
   - Falsifier: the result that would prove the expected answer wrong
4. **Make the folder.** `knowledge/data/<YYYY-MM-DD>-<slug>/` with:
   - `README.md` from [`reference.md`](./reference.md) § README template; its `- Answer query:` line names the one query file whose output answers the question
   - one `NN-<name>.sql` per query, numbered in run order; on the analytics route one `NN-<name>.request.md` per request instead. Check queries (row counts before and after a filter, duplicates, nulls, a sanity count) are numbered files too, in the same run order.
   - one `NN-<name>.tsv` (or `.csv`, or `.json` as the tool returned it) per query, the raw output, header row included
   - nothing else but `answer.md` (step 8) and the reviewer's `NN-<name>.rerun.<ext>` files (step 6): no subfolders, no unnumbered files. The README's Files it uses table names every query file.
5. **Write and run the SQL** through the `prod-pull` agent. Brief it with the folder path, the file names, the test-account filter and the limits above, and say: every query it runs, checks included, is saved as the next numbered file with its output.
   - Before the first query, check the login and session with one small read: an expired login can make a pull skip silently and still exit 0
   - The answer query returns exactly the Answer shape from step 3. No total, subtotal, "all", overall, difference or info row; no ROLLUP, CUBE or GROUPING SETS; no rows past the top N; no split the question did not ask for (per plan under a total, a window split, other countries); no helper columns (rank, sort key, check counts); the row's id is not a helper column. A top N is `ORDER BY` with a tie-break and `LIMIT N`; a tie at the cut-off is shown by a supporting query and said in the answer.
   - Context the readout uses (totals, shares of a total, the full ranking, a breakdown, a before-and-after-filter count) is its own numbered supporting query, never extra rows or columns in the answer query.
   - Keep predicates on indexed columns. Never scan a large log or event table without a time bound.
   - A big query is split (per account, per week), never skipped and never given a timeout that drops it
   - An empty output file is a failure, not a zero. A zero is a header row plus a row that says 0.
   - Cannot connect: stop and report the error. Never hand the owner a command you can run.
6. **Review.** A fresh `audit` agent that did not write the SQL or the request checks joins (or the tool's event and property filters), date window, grain, the test-account filter and the definition against step 3.
   - It re-runs every saved query read-only with the client in `company/data.md`, output to `NN-<name>.rerun.<ext>` next to the saved `NN-<name>.<ext>` in the pull folder (`01-active.sql` re-runs to `01-active.rerun.tsv`), and compares the two there. On the analytics route it repeats the saved request and saves the result the same way. A result that differs from the saved output is a fail. A reviewer that could not re-run a query says so in its verdict, and that is a fail, not a pass by reading, except a pasted export with no second export ([`reference.md`](./reference.md) § Analytics-tool route): the rest is reviewed and the answer goes out as a lead.
   - It stays read-only on the data and on the rest of the brain: the re-run files in that one pull folder are the only files it writes. Never the saved output, no other file, no subfolder, no temp folder.
   - A check of its own that needs a new query comes back in the verdict as the SQL to run; the writer saves it as the next numbered file in step 5 before any number from it is quoted, and the reviewer then re-runs it to `NN-<name>.rerun.<ext>` like every other query.
   - It returns its verdict: pass or fail, and why.
   - The main session writes the `- Checked by:` line in the README, all on that one line: `<agent>, <date>, <pass or fail>: <the verdict's reason in one line>`. The full verdict, word for word, goes in a quote block under it. A second review replaces the line; the first one's fail moves to Known errors.
   - The writer never signs off its own number. A fail goes back to step 5.
7. **Source every number.** Each quoted number carries: query or request file, newest date in the data, filters, reviewer, pulled date. Example: `412 active accounts (01-active.sql, data to 2026-05-03, test accounts out, checked by audit agent, pulled 2026-05-04)`.
8. **Check, then report.** Write the answer to `<pull folder>/answer.md` and run `py -3 core/scripts/pull_check.py <pull folder> --answer <pull folder>/answer.md` (`python3` on Mac and Linux). The answer goes out only when the last line is `pull check: passed`: a filled `Checked by` line with a pass, every query numbered with non-empty output, every output with a matching re-run file (rows in any order; a pasted export whose answer says "not re-run: pasted export" needs none), no subfolder, every cited file present, the answer query named and cited, and its output only the rows the Answer shape pins (no total or context row, the pinned row count; TSV and CSV only, so on the analytics route the reviewer checks the JSON rows against the shape). Each `note:` line names a number no saved output holds: show how it is worked out from saved output, or save the query it came from (step 5) and run the check again, or cut it. Then report. Lead with what we learn. Counts are the appendix.
   - One learning per line, the number that backs it after it
   - A learning from one account or one session is a lead, not a pattern; say so
   - Then the evidence checks from `core/rules/data.md` § How strong the evidence is: N, confounders, correlation only unless the method shows cause
   - Then the appendix: the table, or a link to the output file
   - A number going to leadership also passes [`core/rules/metric-definition-lock.md`](../../rules/metric-definition-lock.md)
9. **Update the schema notes.** A new table, join or trap you found goes into `knowledge/data/schema-notes.md` with the pull folder as its source.
10. **Learn,** per [`../_learn.md`](../_learn.md). Commit the brain: the pull folder, schema notes and lessons only.

## Read when it applies

In [`reference.md`](./reference.md), read only the section the pull needs:

- An experiment or a feature flag rollout: § Experiment and feature-flag readout, same steps with those on top
- The analytics tool, or a warehouse or BI tool: § Analytics-tool route, which replaces step 5
- Pulls going to someone else (a new owner, an analyst, a team taking over a metric): § Data handoff
- Step 4's folder README: § README template

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| A count included internal test accounts and inflated every percentage | Hard limit: test-account filter on every query, named in the README |
| A pull exited 0 with an empty file and was read as zero | Step 5: empty output is a failure |
| A summary was a list of counts per account; the reader asked what we learn | Step 8: learnings first, counts as appendix |
| A number pulled before a definition change was quoted later | Step 2: a changed definition means pull again |
| The writer checked its own SQL and missed a join that doubled rows | Step 6: a separate reviewer signs off |
| A big query was given a timeout and silently skipped | Step 5: split it, never skip it |
| A pull went ahead with the read-only role still a `<...>` placeholder | Step 1: any placeholder in § Connection or § Read-only role stops the pull and names the field |
| The analytics tool was the only source, and the skill stopped at "database not configured" | Step 1 route pick; `reference.md` § Analytics-tool route |
| The review brief told the `audit` agent to write into the README, and that agent changes nothing | Step 6: the agent returns its verdict; the main session writes Checked by |
| An answer quoted numbers from a check query whose output went to `nul` and was never saved | Hard limit and step 4: every query, checks included, is a numbered file with its output; step 8's `pull_check.py` notes a number no saved output holds |
| Numbers came from check queries in a `scratch/` subfolder outside the numbered list | Step 4: no subfolders, checks are numbered files; `pull_check.py` fails a subfolder |
| The audit agent was called, but Checked by was left empty with the verdict in sub-bullets | Step 6: one `Checked by` line with the verdict on it; step 8: `pull_check.py` must pass before the answer goes out |
| The query named as the answer returned more than was asked: a total row, a per-plan or window split, every country for a top-3 question, ten rows for a top 5 | Step 3 pins the Answer shape; step 5: the answer query returns exactly that, context goes in a separate numbered supporting query; `pull_check.py` fails a total or context row, ROLLUP, or a row count off the pinned one |
| The reviewer signed off by reading only, since the client writes its output to a file and the reviewer changes nothing | Step 6: the reviewer re-runs every query and compares; could not re-run is a fail |
| The sandbox blocked the reviewer from reading its own re-run output in a temp folder outside the brain, so a right answer failed review | Step 6: re-run output goes to `NN-<name>.rerun.<ext>` in the pull folder, the only files the reviewer writes; `pull_check.py` fails a missing or different re-run |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md).
