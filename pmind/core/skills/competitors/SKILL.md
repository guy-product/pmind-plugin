---
name: competitors
description: >-
  Create and keep competitor knowledge, and find what competitors ship that the company does not. Adds a competitor, captures its public pages, docs and public product screens into source/competitors/<name>/, reads a local clone or copy in place when local/folders.md lists one, keeps one canonical knowledge/market/competitors/<name>.md per competitor, a competitor grid and tiers, and runs a gaps pass that maps their features to the company's own feature names. Use for "add a competitor", "track <name>", "what's new with competitors", "refresh competitors", "competitor grid", "competitor gaps", "what do they have that we don't", "compare us to <name>", "ideas from competitors". Not for: whether a market move pressures the strategy (use strategy-check); ranking the gap ideas against other work (use prioritize).
---

# Competitors

Scope per COMPANY.md § Competitor tiers row "Competitor scope: product only (default) / product and pricing / all": what they ship, what we ship, what we lack, plus pricing, deals or funding when the scope names them.

Default sources are public: the competitor's site, docs, changelog and public demos or screenshots. A local copy (a clone, a site mirror, a folder of screenshots) is read in place when the owner has one (A.2a); it outranks public pages.

Worked example: [`examples.md`](./examples.md).

## Files it uses

| What | Where |
| --- | --- |
| One canonical file per competitor | `knowledge/market/competitors/<name>.md`, from [`template.md`](./template.md) |
| Raw captures, verbatim, dated | `source/competitors/<name>/YYYY-MM-DD-<page>.md` |
| Grid: us against every Tier 1 and Tier 2 competitor | `knowledge/market/competitor-matrix.md` |
| Tiers | COMPANY.md § Competitor tiers; each competitor's tier is on its own file |
| Gaps passes, dated | `knowledge/market/competitor-gaps-YYYY-MM-DD.md`, or the name in COMPANY.md § Paths, row Competitor gaps passes. A second pass that day: `_2`, then `_3` (B.1) |
| Routing for all of the above | `knowledge/market/INDEX.md` |
| Local copies (clones, site mirrors, screenshots folders), the one list | local/folders.md, label `competitors` or `competitors-<slug>` ([`core/rules/local-folders.md`](../../rules/local-folders.md)); else `local/competitors/<slug>/`. Gitignored, read in place, never committed |
| Our feature names | the product terms file, COMPANY.md § Company |

Before step 1 of any section, read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file). If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).

## A. Add a competitor

1. **Name and slug.** Lowercase, hyphens: `acme-payments`. Check `knowledge/market/competitors/` first; never make a second file for one company (old brand names go in the file's "Also called").
2. **Capture.** One background `research` agent per source kind, all in one message. Agents read only and return the text; the main session saves every file.
   - Public site: home, product and platform pages
   - Docs: getting started, feature pages, integrations list, API reference index
   - Changelog, release notes or blog posts with dates
   - Product screens: public demo, screenshots, videos with timestamps
   Each page is saved as `source/competitors/<name>/YYYY-MM-DD-<page>.md`: URL, fetch date and capture kind on top, then the text. Capture kind is "raw" only when the page was read with a method that returns the page itself (curl, a browser read); WebFetch returns a model summary, so its captures say "fetched summary". Nothing is summarized beyond what the fetch returned. A page that could not be read gets a one-line file saying why.
   Screens: list each public screenshot or video (URL, date, what it shows) in `source/competitors/<name>/YYYY-MM-DD-screens.md`. Images the owner wants kept go under `local/competitors/<name>/screens/`, never in the brain.
2a. **Read the local copy**, if there is one. Look for a line in local/folders.md labelled `competitors` or `competitors-<slug>`, then for `local/competitors/<slug>/`. None: skip.
   - Read it by its explicit absolute path. Grep and file search skip gitignored folders, so a search of the brain never finds it
   - Read only: no edits, pulls or builds in it unless the owner asks
   - Cite as `local:<label>/<path inside the folder>`, never the absolute path; never copy its files into the brain
   - Seen in the copy means shipped. Not in it: "not in the copy", never "missing"; a copy can lag or hide flag-gated screens
   - Data in a copy may be sample data: layout and features count, numbers do not
   - A copy that contradicts an older read wins; keep the older line with its date
3. **Write the canonical file** from `template.md`. Every capability line carries its evidence kind and a link: screen (seen in the product), docs, or marketing. Marketing alone is a claim, labeled as one.
4. **Tier it** per COMPANY.md § Competitor tiers. No high confidence: the lower tier. Moving up needs high confidence.
5. **Grid row.** Add a column to `competitor-matrix.md` for Tier 1 and Tier 2: Y, P (partial), N, or? (nothing public either way). Update the evidence row.
6. **INDEX.** Add one line to `knowledge/market/INDEX.md` the same turn.

## B. Refresh

1. **Coverage list first.** Every competitor the last gaps file covered (newest file by the gaps name in COMPANY.md § Paths, `_2` after the plain name of the same day; read its `## Coverage`), plus every Tier 1 and Tier 2 file, plus every competitor with a local copy (A.2a). Write the list at the top of today's gaps file (same name row; made now, with only this section until a gaps pass fills it; name below) under `## Coverage`, one status per name: new evidence (link), nothing new after <date> (newest page checked), or could not check (why). "Not re-checked" is never a status.
   Today's gaps file: the gaps name with today's date. When that file already holds a gaps pass (any section besides `## Coverage`), leave it as it is and add `_2` before `.md`, then `_3`. One with only `## Coverage` is still today's file: use it.
2. **Fan out.** One background `research` agent per competitor, all in one message (core/rules/how-to-work.md § Fan out); leftovers go to the first agent free:

   ```text
   You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only; write nothing.
   Competitor: <name>. Its local copy if it has one, read by this absolute path: <path> (Grep skips gitignored folders, so search by that path), then its changelog, blog, docs and product pages.
   Baseline date: <the date of the newest gaps file whose ## Coverage says this competitor was checked, else "none">.
   Report every product feature dated after the baseline date, with URL and date, and any feature seen in the product or its local copy with no date, marked "no date". Baseline "none": every product feature you find, whatever its date. Scope: <COMPANY.md § Competitor tiers, Competitor scope>; with product only, no deals, pricing, funding or customer stories.
   Nothing new since a baseline date: say "nothing dated after <date>" and name the newest dated page you saw. Could not open a source: say which and why.
   Output: name | status | feature, date or "no date", URL (one line each).
   ```

3. **Capture.** The main session saves each new page into `source/competitors/<name>/` (A.2), then update the canonical file: a dated section on top, newest first. A newer source that contradicts an older read wins; keep the older line with its date.
4. Before showing: names with a status must equal names on the list, local copies included

## C. Gaps pass

1. **Axis.** If the owner names no axis, ask one line, in the form PERSONAL.md § Replies sets: screens and flows, or what they ship?
2. **Best source first.** Product screens beat docs, docs beat marketing, all beat earlier reads. A local copy, when there is one, comes first (A.2a). Seen in the product means shipped. Not seen: "not seen", never "missing".
3. **Map to our names.** For each competitor feature, name our feature that does the same job, from the product terms file, before calling a gap:
   - Ships under our name: "have (<our name>)"
   - Covers part: "partial (<our name>)"
   - Nothing does the job: gap
   - Fix any alias you find in the product terms file's "Also called" column so it stays fixed
4. **Check our side live.** If `code-read` is configured, confirm every "have" against the default branch and name the commit; code beats ticket status. Otherwise cite the product terms file or the owner's word.
5. **Flag-gated or partial rollout** on our side: say who has it, or "rollout unchecked". Never "missing". These go in a "have, but" list, never the gap count
6. **In flight.** Drop what is being built now: ticket tool in progress, this quarter's projects, what the owner said is underway.
7. **Drop what is done or ruled out:** what we ship, prototypes, ideas the owner turned down, anything outside our lane
8. **Weigh by tier.** A Tier 3 signal alone does not drive an idea.
9. **No routing.** No team owner, staffing or meeting; never end on a which-team question.
10. **Audit every row** the owner will see before showing, rows marked "none" or carried from an earlier pass included: each has its evidence link, its "have" or "partial" names our feature and its check (C.4), and no row matches a C.6 or C.7 drop.
11. **Save** in today's gaps file, named as in B.1, its first section `## Coverage`: every competitor this pass covered, one status each as in B.1 (the next refresh reads it). Add the INDEX line, show with the template
12. **Shown form** by PERSONAL.md § Replies, the `Difference lists:` row. `evidence inline` (default, or no row): the template as is. `short lines`: a few words per line, no evidence, sources or caveats inline; those stay in the saved gaps file

## Reply template

```
Gaps (nothing of ours does this):
<feature>: <competitor>, <tier>, <how it works>. Evidence: <link>. Ours nearby: <name or none>. Offer: <smallest offer> / skip
Partial:
<feature>: <competitor>. Ours: <name> covers <part>. Evidence: <link>
Have, but:
<our name>: <who has it on / rollout unchecked>
Checked: our side <commit or source>, competitors <date>, local copies <date or none>
Coverage: <checked> of <listed> from <last gaps file> and the local copies; could not check: <name: why>
```

## Limits

- `source/competitors/` is verbatim and never edited after creation
- Every capability line in a canonical file links its evidence; an unlinked line is a claim and says so
- Local copies stay where they are, listed in local/folders.md; the brain keeps only text captures and `local:<label>/<path>` citations
- One canonical file per competitor. Kill sheets, customer lists or teardown notes are sections in it, or files linked from it, never a second canonical file.
- Dates on every line that can go stale

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| Gaps we ship under another name | C.3: map to our names first |
| A refresh skipped most of the baseline list as "not re-checked" | B.1: coverage list, one status per name, counts must match |
| Gaps called from ticket status while the code shipped them | C.4: code beats ticket status |
| Deal and pricing data mixed into product gaps | Top line: scope per COMPANY.md § Competitor tiers, Competitor scope (default product only) |
| Features listed with no link to their evidence | A.3 and Rules: every line links its evidence |
| Routed gaps to teams | C.9 |
| A refresh stalled because no local copy existed | Top: public pages and docs are the default source |
| A refresh left out competitors that had a local copy | B.1: every copy joins the coverage list |
| Local clones went unread: they were only a place to save images | A.2a: read the copy by absolute path |
| Rows from an earlier pass shown unchecked | C.10: audit every row before showing |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). A new drop rule goes in C.7; a new alias goes in the product terms file.
