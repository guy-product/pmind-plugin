---
name: release-notes
description: >-
  Weekly changelog for customer-facing teams first, then customers. Turns a week of launch posts, merged-change lists and tickets into the sections a configurable scope names (default preset: new features and new integrations only), saved as a brain draft with a review list of what was left out. Never posts. Opens a launch watch for each shipped item, gathers evidence in its window and drafts the post-launch review at its check date. Use for "changelog", "weekly changelog", "release notes", "tighten the changelog", "X launched", "check the launch", "post-launch review", or when the recurring read is due. Not for: what changed in the code by day or week, for the owner only (use product-map); a single announcement or roll-up post (use slack-post); checking a written changelog for holes (use stress).
---

# Release notes

Reads a week of product chat channels and the ticket tool and writes a changelog in the sections its scope names, plus a review list of what shipped and was left out, and why. It never posts. Worked example: [`examples.md`](./examples.md).

## Scope

From COMPANY.md § Channels, the `Changelog scope:` line. No line, or an unknown name: the default.

| Preset | Sections, in order | Leaves out |
| --- | --- | --- |
| features-and-integrations (default) | New features, Improvements, Integration improvements | fixes |
| features | New features, Improvements | fixes, integrations as their own section |
| all-customer-visible | New features, Improvements, Integration improvements, Fixes | backend and internal changes |
| custom | the sections the line lists, in its order, with an In and Out rule for each | what the line leaves out |

Only the owner changes the scope. An item outside it goes to the review list as "out of scope".

## When it runs

`/load` starts it at session start, 7 days after the `Release notes` row's last run in `knowledge/org/recurring-reads.md`, only when PERSONAL.md § Cadence settings, `Recurring reads at session start:`, names release notes. Otherwise only when the owner asks. The `Weekly changelog:` weekday there only labels the window.

## Sources

| What | Where |
| --- | --- |
| Launch posts, customer wording, pictures | COMPANY.md § Channels, "Product launches and updates" |
| Merged changes | COMPANY.md § Channels, "Raw list of merged changes" |
| Rollout per customer, connected integrations, customer bugs | every other COMPANY.md § Channels row that is set |
| Ticket state, labels, flags | ticket tool, COMPANY.md § Work tools |
| Shipped states | COMPANY.md § Ticket prefixes, the `Shipped states:` line: done, plus the states it names, each only for the teams it names (default: done only) |
| Merged code, for flag and gate checks | COMPANY.md § Work tools, row Code repo; read by agent 4 or the optional `code-read` agent |
| Names of pages, columns, fields | the product terms file, COMPANY.md § Company |
| Writing guide | COMPANY.md § Templates, row Product update |
| Short post title | COMPANY.md § Channels, `Changelog post title:` (default "Release notes, <release date>") |
| Major features not yet open to all | the watch file, COMPANY.md § Paths, row Release notes watch file |
| Launch watches | `knowledge/product/launches/<slug>.md`, format in its `_SCHEMA.md`; COMPANY.md § Paths, row Launch watches, moves the folder |
| Output | `knowledge/product/release-notes/`; COMPANY.md § Paths, row Release notes output, moves the folder |

- A ticket in a named shipped state counts from the day it entered that state (state history); its completed date may be empty
- A bot post is never a rollout source; people's posts and threads, tickets or code are
- The ticket tool's release field is not a release record

## Step 0. Learn from the last runs

1. If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)). "Tighten the changelog" means cut the posts already sent, not a new week: skip to Step 4. "X launched", "check the launch" or "post-launch review": skip to § Launch watch.
2. Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file)
3. The owner's edits to the last changelog (`git log -p -- knowledge/product/release-notes/<last>.md`), the replies to it, and launch posts it missed are lessons

## Step 1. Set the window

- One week, both end days included, starting on the end date of the last changelog, whose items are removed from this one
- An end date that already has a file is a re-run: keep that file's window, compare with the changelog before it, and ask before writing over it
- Run on another day than the `Weekly changelog:` weekday: one week ending on the run day; the next window starts there
- More than a week since the last end date: the newest week is this post; the older days go in their own catch-up post

## Step 2. Fan out, one background `research` agent per source

All reads in one message, each writing a CSV to the scratchpad and reporting in under 8 lines. Every agent that applies covers the whole window; a skipped one is named at the top of the review list. Never build a week from a fork: it cannot spawn agents, so it skips sources.

| Agent | Runs | Returns, one row each |
| --- | --- | --- |
| 1 Launch posts | always | every top-level post, thread read in full: date, permalink, poster, title, customers named or "all", latest rollout state and its date, where in the product, picture yes/no, customer action, ticket ids |
| 2 Merged changes | always | date, ticket id, line text, flag words (flag, beta, opt-in, behind, staging, demo, region). Days with no post: tickets that reached a shipped state |
| 3 Extra channels | one per other § Channels row that is set, except competitor news | threads read in full: rollout per customer, integration connected, plain-word summary of a merged change, customer bug and its fix ticket: channel, date, permalink, ticket or feature, customer, state. None in the window: say so |
| 4 Code merges | Code repo is set | first-parent merges customers can see (screens, pages, columns, records, settings, integration actions, data an integration adds): date, commit, ticket id, what they see, gate found or "none" |
| 5 Tickets | last, on the ids found | status, state history, labels, project, customers named, flags in the description, shipped or not |

- Agents 2 and 5: on a bulk-close date (many tickets closed in one sweep), trust merge dates, never the completed date; say so on the row
- Agent 4: `git fetch origin`, then only git log and git show at origin/<default branch>, commit named; fetch failed: say so with the newest commit's date. Never stash, checkout, restore, reset, clean, pull or write there. Gates: flag files, allowlists, plan or tier limits, per-user switches, and each integration's tier and visibility. A merge that removes a flag: check the allowlist behind the screen and that it was not reverted

## Step 3. Join and sort

1. Start from the launch posts, the source of record. Match merged changes and tickets by id, then title; one feature is one item. A matched ticket whose title says something else is dropped.
2. Fill gaps from threads and tickets. A later dated state beats an earlier one. Ticket and merged-change summary disagree on what the customer sees: review list, with the difference as the open question.
3. A merge with no launch post goes to the review list, unless it names a screen or data customers see, has no flag or gate in code, and reached a shipped state in the window
4. Keep only changes live in production for every customer that fit the scope. Default preset:
   - In: new or improved screens, pages, settings or behavior, also when one customer asked for it
   - In: a new integration, action or data, open to every customer who connects it (not locked, hidden or tiered), its guide published when the product has integration guides
   - Out: fixes of any kind (bug label or fix wording), unless the scope has Fixes
   - Out: named customers only, behind a flag, staging, demo or one region only, docs-only
   - Out: rollout to the company's own or test accounts (`company/data.md` § Test accounts to exclude)
   - A post that says "now" or "new" and names no flag is live, subject to the code gate check. A flag shown as on in the flag tool is live only with a post, thread or account list naming customers
5. Leave out backend and internal changes
6. Sort into the scope's sections, ranked by how many customers notice it day to day; a major feature newly live for everyone goes first. No cap, no padding: say so when few qualify. Before writing that nothing did, read every customer-visible shipped ticket in the window by id and check code for flags.
7. Update the watch file every run. A major feature (a new page or area with its own project) still for named customers only or behind a flag: one line with state, date and source link. Enters the changelog: remove its line. No watch file row: put these lines at the top of the review list.

## Step 4. Write each item

```text
<Area>: <what you can now do, as an action>
You can now <what the customer can do and why it helps>. [To turn on: <exact step and place>.] (link)
[screenshot]
```

- Area from the product terms file; improvements to an existing feature: "<Area> improvements"
- The value is plain in every item, from the launch post or docs, never invented
- Say the outcome of a new feature; never explain what an existing one is
- About the words COMPANY.md § Channels row "Changelog item length" sets (default 25); detail lives behind the link
- Customer action: end with "To turn on:" or, for integrations, "To connect:", then the exact step and place. None: say nothing
- A link only where one URL works for every customer; docs links from the live docs site only
- Actions, buttons and settings by their exact label in the launch post
- Written to "you"; no internals, no past gaps; one term per thing; nothing said twice
- "[screenshot]" only when the launch post of a new feature has a picture

## Step 5. Write the files

- `<end>.md`: "# Changelog, <start> to <end>", then the sections in order, in the item format
- `<end>-post.md`: the post title with the release date only, never the window. Then each section, one bullet per item: bold "<Area>: <action>.", a few words on what the customer gets, the setup step, the link
- `<end>-review.md`, brain only: each item's post link, live date and picture source; then one line, with source link and reason, for everything left out

## Step 6. Check, save, report

1. An item with no post link or live date moves to the review list. An item in the last sent post stays out.
2. Meta scan the changelog: [`../../rules/published-artifact-gate.md`](../../rules/published-artifact-gate.md). Grep it for each customer name in the review file.
3. Run `/deslop` on it (AGENTS.md § De-slop), the full pass ([`core/rules/writing.md`](../../rules/writing.md) § De-slop, the banlist)
4. Run the `stress` skill, type changelog, on the post
5. Save the three files and the watch file. Test runs write to `drafts/` only and are not committed.
6. Open a launch watch for every item (§ Launch watch, W1). List each, and each item with none and why, at the end of the review list.
7. Promises. No company: skip. For each open row in `knowledge/gtm/promises.md` whose Linked cell names the item's feature file or ticket, read its Closes when first:
   - The launch post meets it, on the platforms and for the accounts the row names: State `shipped`, Closes when becomes `Closed <live date>: "<quote from the launch post>" <post link>`, and the row moves verbatim to § Closed
   - It does not (an email, a call, a date sent, a platform or account the post leaves out): State `shipped, still owed`, keep the Closes when text and add `; shipped <live date> <post link>`. The row stays in § Open until its own evidence comes in, quoted
   - A tell note per account with a touched row, `drafts/YYYY-MM-DD-tell-<account slug>.md`: what shipped, each promise quoted with who made it and when, the post link. Run `/deslop` on it. It goes out only on the owner's yes, through `slack-post` or email, per COMPANY.md § Write gates
   - List every row touched, its new state and its tell note at the end of the review list
8. Reply with the short post in a fence, then one line on the review list. The post is formal and final: no process lines, no closing ask. Post nowhere.

## Launch watch

One file per launch in `knowledge/product/launches/`: W1 opens it when an item ships, W2 adds evidence in its window, W3 gives the verdict and drafts the post-launch review at the check date. Steps: [`launch-watch.md`](./launch-watch.md).

## Learn and improve

Loop and lessons file: [`../_learn.md`](../_learn.md). A run problem (a source that failed, a slow step) goes in the reply, and is a lesson only with a cause from its § After each run.
