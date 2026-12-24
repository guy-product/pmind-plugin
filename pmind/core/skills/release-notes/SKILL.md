---
name: release-notes
description: >-
  Weekly changelog for customer-facing teams first, then customers. Turns a week of launch posts, merged-change lists and tickets into the sections a configurable scope names (default preset: new features and new integrations only), saved as a brain draft with a review list of what was left out. Never posts. Opens a launch watch for each shipped item, gathers evidence in its window and drafts the post-launch review at its check date. Use for "changelog", "weekly changelog", "release notes", "what changed in the product", "tighten the changelog", "X launched", "check the launch", "post-launch review", or when the recurring read is due. Not for: a single announcement or roll-up post (use slack-post); checking a written changelog for holes (use stress).
---

# Release notes

Reads a week of product chat channels and the ticket tool and writes a changelog in the sections its scope names. Also writes a review list of changes that shipped but were not announced, or were left out and why. It never posts: the owner decides where it goes.

Worked example: [`examples.md`](./examples.md).

## Scope

Read the scope from COMPANY.md § Channels, the `Changelog scope:` line. No line, or a name not below: the default preset.

| Preset | Sections, in order | Leaves out |
| --- | --- | --- |
| features-and-integrations (default) | New features, Improvements, Integration improvements | fixes |
| features | New features, Improvements | fixes, integrations as their own section |
| all-customer-visible | New features, Improvements, Integration improvements, Fixes | backend and internal changes |
| custom | the sections the line lists, in its order, with an In and Out rule for each | what the line leaves out |

- "The scope's sections" below means this list; every step uses it
- Changing the scope is the owner's call; a run never widens it on its own
- An item outside the scope goes to the review list with "out of scope" as the reason

## When it runs

- At session start when PERSONAL.md § Cadence settings, the `Recurring reads at session start:` row, names release notes: `/load` starts it weekly, 7 days after the `Release notes` row's last run in `knowledge/org/recurring-reads.md`
- Not named there: it runs only when the owner asks, never at session start and never on a schedule
- The `Weekly changelog:` weekday (PERSONAL.md § Cadence settings) only labels the window (Step 1); it starts no run

## Sources

| What | Where |
| --- | --- |
| Launch posts, customer wording, pictures | COMPANY.md § Channels, "Product launches and updates" |
| Raw list of merged changes | COMPANY.md § Channels, "Raw list of merged changes" |
| Extra chat channels: rollout per customer, connected integrations, plain-word change summaries, customer-reported bugs | COMPANY.md § Channels, every other row that is set (§ Step 2) |
| Ticket state, labels, flags in descriptions | ticket tool, COMPANY.md § Work tools |
| Which ticket states count as shipped | COMPANY.md § Ticket prefixes, the `Shipped states:` line (default: done only) |
| Merged code, for flag and gate checks | COMPANY.md § Work tools, row Code repo; read by the code merges agent or the optional `code-read` agent |
| Names of pages, columns, fields | the product terms file, COMPANY.md § Company |
| Writing guide for each item | COMPANY.md § Templates, row Product update |
| Short post title | COMPANY.md § Channels, the `Changelog post title:` line (default "Release notes, <release date>") |
| Major features not yet open to all | the watch file, COMPANY.md § Paths, row Release notes watch file |
| Launch watches, one per shipped item | `knowledge/product/launches/<slug>.md`, format in `knowledge/product/launches/_SCHEMA.md`; COMPANY.md § Paths, row Launch watches, moves the folder |
| Output | `knowledge/product/release-notes/<end date>.md`, plus `<end date>-post.md` and `<end date>-review.md`; COMPANY.md § Paths, row Release notes output, moves the folder |

A shipped state is the ticket tool's done state, plus each state the `Shipped states:` line names for the teams it names. No line: done only. A ticket in a named state counts as shipped from the day it entered that state (state history), since those teams may leave the completed date empty.

- A bot post is never a rollout source: rollout state comes from people's posts and threads, tickets or code
- The ticket tool's release field is not a release record: use tickets for customers named and flag names, not release state

## Step 0. Learn from the last runs

1. Read the ask. "Tighten the changelog" means cut the posts already sent, not a new week. For that ask skip to Step 4 and cut. "X launched", "check the launch" or "post-launch review" skips to § Launch watch. If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).
2. Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file)
3. Find the owner's edits to the last changelog: `git log -p -- knowledge/product/release-notes/<last>.md`. Each cut, added or rewritten item is a lesson
4. Check what the last run missed: launch posts inside its window that are not in it. Read every reply to the last posted changelog; each note is feedback.

## Step 1. Set the window

- One week, both end days included, starting on the end date of the last changelog. An item in the last changelog is removed from this one.
- A run whose end date already has a file is a re-run: it keeps the window in that file's title. The last changelog, here and in Step 6.1, is then the one before it, so the week's items stay in. Ask before writing over that day's files.
- A run on another day than the `Weekly changelog:` weekday (PERSONAL.md § Cadence settings): the window still covers one week, ending on the run day and labelled with it; the next window starts there.
- More than a week since the last end date: the newest week is this post; the older days go in their own catch-up post

## Step 2. Fan out, one background `research` agent per source

All reads in one message; each writes a CSV to the scratchpad and reports in under 8 lines. Every agent below that applies is required and covers the whole window; a run that skips one says so at the top of the review list.

- Never build a week from a fork. A fork cannot spawn agents, so it skips sources and ships wrong claims. Run this step from the main session, or from an agent that can spawn agents.
- Agents 1 and 2 always run
- Agent 3 runs once per extra Channels row: every row of COMPANY.md § Channels other than launches, merged changes and competitor news whose value is set (not `none`, blank or a `<...>` placeholder)
- Agent 4 runs when COMPANY.md § Work tools, row Code repo, is set
- Agent 5, tickets, runs last on the ids the others found

```text
Agent 1, launch posts
Read every top-level post in <launch channel> in the window, then every thread in full.
One row per launch post: date, permalink, poster, title, customers named or "all",
rollout state with its date (latest from the thread), where in the product, picture yes/no,
customer action, ticket ids.

Agent 2, merged changes
Read <merged-changes channel> in the window. One row per item: date, ticket id, line text.
Mark rows with flag words (flag, beta, opt-in, behind, staging, demo, region).
List days with no post; for those days take shipped work from the ticket tool: tickets that
reached a shipped state (<shipped states>) in the window, by completed date or state history.
Skip bulk-close dates (many tickets closed in one sweep); on those days trust merge dates and
merge summaries over the ticket's completed date.

Agent 3, one per extra channel row
Read <channel> (purpose: <the row's Purpose cell>) in the window, threads in full.
Keep only: rollout state per customer ("turned on", "enabled for", "opened to"), who connected
an integration, a plain-word summary of a merged change, a customer-reported bug and its fix ticket.
One row per signal: channel, date, permalink, ticket id or feature name, customer, state.
A channel with none of these in the window returns no rows and says so.

Agent 4, code merges
Read only <code repo> at origin/<default branch>: git fetch origin first (a stale ref misses the window's
merges), then git log and git show, nothing else; name the commit read. Fetch failed: say so and give the
date of the newest commit you could see. Never stash, checkout, restore, reset, clean, pull or write in that repo.
Walk first-parent merges in the window. Keep changes customers can see: screens, pages, columns,
records, settings, integration actions, data an integration adds to a page.
Gate check per kept merge: feature flag files, allowlists, plan or tier limits, per-user switches.
A merge that removes a flag: read the allowlist behind the screen and check the merge was not reverted.
Every integration candidate: read its gate (tier, visibility) on the default branch.
One row per merge: date, commit, ticket id, what customers see, gate found (name) or "none".

Agent 5, tickets
For every ticket id the other agents found: status, state history, labels, project,
customers named, bug label, flag names in the description. Mark "shipped" per <shipped states>.
Skip bulk-close dates (many tickets closed in one sweep): on those days do not mark a ticket shipped by its completed date; say so on the row.
```

## Step 3. Join and sort

1. Start from the launch posts. Match each to its merged changes and tickets by id, then by title. The launch post is the source of record; merge every post and ticket for one feature into one item. Compare each ticket's title with the line: an id whose ticket says something else is dropped from the match.
2. Fill gaps from threads and tickets. A later dated state beats an earlier one. Ticket and merged-change summary disagree on what the customer sees: the item goes to the review list with the difference as the open question.
3. Merged changes and code merges with no launch post go to the review list unless they name a screen or data customers see, have no flag or gate in code, and reached a shipped state inside the window
4. Keep only changes every customer can get, live in production, that fit the scope. With the default preset:
   - In: new or improved screens, pages, settings or behavior for every customer
   - In: integrations: a new one, a new action in one, or new data from one, open to every customer who connects it. Live means open to every customer who connects it (not locked, hidden or tiered), with its guide published when the product has integration guides.
   - Out: fixes of any kind (a bug label or fix wording makes it a fix), unless the scope has a Fixes section
   - Out: anything for named customers only, behind a flag, staging, demo or one region only, docs-only
   - Out: a rollout to the company's own or test accounts (`company/data.md` § Test accounts to exclude); they never count as customers
   - In: a change one customer asked for, once it is open to everyone
   - A post that says "now" or "new" and names no flag counts as live, still subject to the code gate check
   - A flag shown as on in the flag tool is live only with a post, a thread or an account list naming customers
5. Leave out backend and internal changes
6. Sort into the scope's sections, in order, each ranked by how many customers notice it day to day. No cap. A major feature live for everyone this week goes first. Fewer qualify: write what qualifies and say so; never pad. Before writing that nothing qualified, read every customer-visible shipped ticket in the window by id, plus a code check for flags.
7. Read the watch file (§ Sources) every run. A major feature is a new page or product area with its own project.
   - Still for named customers only or behind a flag: one line in the watch file with its state, date and source link
   - Enters the changelog this week: remove its line
   - No watch file row: keep these lines at the top of the review list instead

## Step 4. Write each item

```text
<Area>: <what you can now do, as an action>
You can now <what the customer can do and why it helps>. [To turn on: <exact step and place>.] (link)
[screenshot]
```

- Title: the product area from the product terms file, a colon, the action in a few words
- Improvements to an existing feature: "<Area> improvements"
- The value is plain in every item, from the launch post or docs; never invented
- Never assume the reader knows a new feature: say the outcome and why it matters
- No note on what an existing feature is: the reader uses the product
- About the word count COMPANY.md § Channels row "Changelog item length" sets (default 25 words) per item; detail lives behind the link
- Customer action: end with "To turn on:" or, for integrations, "To connect:", then the exact step and place. No action: say nothing about it.
- A link only where one URL works for every customer; otherwise none. Docs links come from the docs site customers reach today, never a new site that is not live.
- Name actions, buttons and settings by their exact label in the launch post
- Written to "you", the customer reading what is new in their own account
- Nothing that shows internals or past gaps
- One term per thing across title and description; nothing said twice
- Each new feature gets the launch post's picture as a "[screenshot]" line; no picture: no marker

## Step 5. Write the files

All three go in `knowledge/product/release-notes/`.

- Long version, `<end>.md`: "# Changelog, <start> to <end>", then the scope's sections in order, in the item format
- Short post, `<end>-post.md`: the title from the `Changelog post title:` line (§ Sources) with `<release date>` filled in, the release date only, never the window; no line: "Release notes, <release date>". Then every section as one bullet per item: bold "<Area>: <action>.", a few words on what the customer gets, the setup step, the link
- Review list, `<end>-review.md`, brain only: for each item its post link, live date and picture source; then one line each, with a source link, for what was left out and why

## Step 6. Check, save, report

1. Every item has a post link and a live date in the review file; missing either moves it to the review list. Compare every item with the last sent post: an item already sent stays out.
2. Meta scan: [`../../rules/published-artifact-gate.md`](../../rules/published-artifact-gate.md) on the changelog. Grep each customer name from the review file.
3. Run `/deslop` on the changelog (AGENTS.md § De-slop). It is feature copy, so a pass that runs is the full one ([`core/rules/writing.md`](../../rules/writing.md) § De-slop, the banlist)
4. Run the `stress` skill, type changelog, on the post
5. Save the three files and the watch file. Test runs write to `drafts/` only and are not committed.
6. Open a launch watch for every item in the changelog: § Launch watch, step W1. List each watch opened, and each item with no watch and why, at the end of the review list.
7. Promises, when an item ships. No company: skip. Find the open rows in `knowledge/gtm/promises.md` whose Linked cell names the item's feature file or ticket. Read each row's Closes when before you touch it:
   - The launch post meets the Closes when (it says the thing the row waits for, on the platforms and for the accounts the row names): State `shipped`, Closes when becomes `Closed <live date>: "<quote from the launch post>" <post link>`, and the row moves verbatim to § Closed
   - It does not (the row waits on an email, a call, a date sent, or a platform or account the post leaves out): State `shipped, still owed`, keep the Closes when text and add `; shipped <live date> <post link>` after it. The row stays in § Open until its own evidence comes in, quoted
   - Never close a row on the launch quote alone
   - A tell note per account with a shipped or still-owed row: `drafts/YYYY-MM-DD-tell-<account slug>.md` with what shipped (the changelog item), each promise quoted with who made it and when, and the post link. Run `/deslop` on it (AGENTS.md § De-slop). Never sent: it goes out through the `slack-post` skill or email only on the owner's yes, as COMPANY.md § Write gates says
   - List every row touched, its new state and its tell note at the end of the review list
8. Reply with the short post in a fence; one line on the review list. The post is formal and final: no process lines, no closing ask. Post nowhere.

## Launch watch

One file per launch in `knowledge/product/launches/` (format: its `_SCHEMA.md`): W1 opens it when an item ships, W2 adds evidence in its window, W3 gives the verdict and drafts the post-launch review at the check date. Steps: [`launch-watch.md`](./launch-watch.md).

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Keyword sorting of the merged-change list misfiled items | The main list comes from launch posts; merge-only items go to review |
| First samples were far too long | Step 4: the Changelog item length setting (default 25 words); detail behind the link |
| A flag note in the launch post was lost | Rollout state comes from the post and its thread |
| A run from a fork skipped sources and shipped wrong claims | Step 2: never build from a fork; all reads, whole window |
| Rollout turned on per customer in side channels was missed | Step 2: one agent per extra Channels row |
| Shipped work with no launch post or merged-list line was missed | Step 2: code merges agent; shipped states read from config |
| Teams that leave shipped work in a non-done state with no completed date were missed | § Sources: shipped states, by state history |
| A major feature open to a few customers was forgotten by the week it opened to all | Step 3.7: the watch file |
| "Tighten the changelog" started a new week | Step 0.1 |
| One product's "features and integrations only" rule cut what another company's readers needed | § Scope: presets, set per company |
| The post-launch review was a template run by hand, so launches went unchecked | § Launch watch: opened on ship, evidence through the window, review drafted at the check date |
| Every promise row on a shipped item closed on the launch quote, including "I'll email you the day it's live" | Step 6.7: close only when the post meets the row's Closes when; else `shipped, still owed` and a tell note |
| Launch readings were tagged measured with no saved query or review | W3.1: through `data-pull`, or the query saved in the watch first |
| Finished reviews stayed in `drafts/`, which is never canonical | W3.4: the review moves to `knowledge/product/launches/<slug>-review.md` |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). A run problem (a source that failed, a step that took too long) goes in the reply, and is a lesson only with a cause from [`../_learn.md`](../_learn.md) § After each run.
