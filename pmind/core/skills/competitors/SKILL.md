---
name: competitors
description: >-
  Create and keep competitor knowledge, and find what competitors ship that the company does not. Adds a competitor, captures its public pages, docs and public product screens into source/competitors/<name>/, reads a local clone or copy in place when local/folders.md lists one, keeps one canonical knowledge/market/competitors/<name>.md per competitor, a competitor grid and tiers, and runs a gaps pass that maps their features to the company's own feature names. Use for "add a competitor", "track <name>", "what's new with competitors", "refresh competitors", "competitor grid", "competitor gaps", "what do they have that we don't", "compare us to <name>", "ideas from competitors". Not for: whether a market move pressures the strategy (use strategy-check); ranking the gap ideas against other work (use prioritize).
---

# Competitors

Scope per COMPANY.md § Competitor tiers row "Competitor scope: product only (default) / product and pricing / all". Product only: no deals, pricing, funding or customer stories.

Default sources are public pages, docs, changelogs, demos and screenshots. A local copy (A.2a) outranks them. Worked example: [`examples.md`](./examples.md).

## Files it uses

| What | Where |
| --- | --- |
| One canonical file per competitor, its tier on it | `knowledge/market/competitors/<name>.md`, from [`template.md`](./template.md) |
| Raw captures, verbatim, dated | `source/competitors/<name>/YYYY-MM-DD-<page>.md` |
| Grid, us against Tier 1 and 2 | `knowledge/market/competitor-matrix.md` |
| Tiers | COMPANY.md § Competitor tiers |
| Gaps passes | `knowledge/market/competitor-gaps-YYYY-MM-DD.md`, or the name in COMPANY.md § Paths, row Competitor gaps passes |
| Routing | `knowledge/market/INDEX.md` |
| Local copies | local/folders.md, label `competitors` or `competitors-<slug>` ([`core/rules/local-folders.md`](../../rules/local-folders.md)); else `local/competitors/<slug>/`. Gitignored, never committed |
| Our feature names | the product terms file, COMPANY.md § Company |

Before any section, read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file). If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).

## A. Add a competitor

1. **Slug.** Lowercase, hyphens. Check `knowledge/market/competitors/` first, old brands too: never a second file for one company; other names go in "Also called".
2. **Capture.** One background `research` agent per source kind, all in one message. Agents return the text; the main session saves each page to `source/competitors/<name>/`: URL, fetch date and capture kind on top, then the text unchanged.
   - Site: home, product and platform pages. Docs: getting started, feature pages, integrations list, API reference index. Changelog, release notes or blog posts with dates. Product screens: public demo, screenshots, videos with timestamps
   - Kind is "raw" only when the method returned the page itself (curl, a browser read); WebFetch captures say "fetched summary"
   - A page that could not be read gets a one-line file saying why
   - Public screenshots and videos: list URL, date and what each shows in `YYYY-MM-DD-screens.md`. Images the owner wants kept go under `local/competitors/<name>/screens/`, never in the brain
2a. **Read the local copy**, if there is one.
   - Use its explicit absolute path: Grep and file search skip gitignored folders
   - Read only; cite as `local:<label>/<path inside the folder>`, never the absolute path; never copy its files into the brain
   - Seen in the copy means shipped; not in it: "not in the copy", never "missing"
   - Its data may be samples: layout and features count, numbers do not
3. **Write the canonical file.** Every capability line carries its evidence kind (screen, docs or marketing) and a link. Marketing alone, or a line with no link, is a claim, labeled as one.
4. **Tier it** per COMPANY.md § Competitor tiers. No high confidence: the lower tier.
5. **Grid** (Tier 1 and 2): add a column of Y, P (partial), N, or ? (nothing public either way); update the evidence row.
6. **INDEX.** One line in `knowledge/market/INDEX.md` the same turn.

## B. Refresh

1. **Coverage list first**, at the top of today's gaps file under `## Coverage`: every name in the newest gaps file's `## Coverage`, every Tier 1 and 2 file, every competitor with a local copy. One status each: new evidence (link), nothing new after <date> (newest page checked), or could not check (why). Never "not re-checked".
   - Today's gaps file: the gaps name with today's date. If it already holds more than `## Coverage`, leave it and add `_2` before `.md`, then `_3`; the highest number is the newest
2. **Fan out.** One background `research` agent per competitor, all in one message (core/rules/how-to-work.md § Fan out):

   ```text
   You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste. Read only; write nothing.
   Competitor: <name>. Read its local copy at <absolute path, if any> (Grep skips gitignored folders, so search by that path), then its changelog, blog, docs and product pages.
   Baseline date: <date of the newest gaps file whose ## Coverage says it was checked, else "none">. Scope: <Competitor scope>; with product only, no deals, pricing, funding or customer stories.
   Report every product feature dated after the baseline, with URL and date, and any undated one marked "no date". Baseline "none": every feature.
   Nothing new: "nothing dated after <date>" and the newest dated page you saw. Could not open a source: which and why.
   Output: name | status | feature, date or "no date", URL (one line each).
   ```

3. **Save** each new page (A.2), then add a dated section to the canonical file, newest first. A newer source or local copy that contradicts an older read wins; keep the older line with its date.
4. Before showing: names with a status equal names on the list.

## C. Gaps pass

1. **Axis.** None named: ask one line, in the form PERSONAL.md § Replies sets: screens and flows, or what they ship?
2. **Best source first.** Local copy, product screens, docs, marketing, earlier reads. Seen in the product means shipped. Not seen: "not seen", never "missing".
3. **Map to our names** from the product terms file before calling a gap: "have (<our name>)", "partial (<our name>)", or gap. A new alias goes in its "Also called" column.
4. **Check our side live.** `code-read` configured: confirm every "have" on the default branch and name the commit; code beats ticket status. Else cite the product terms file or the owner's word.
5. **Flag-gated or partial rollout** on our side: say who has it, or "rollout unchecked". It goes under "Have, but", never in the gap count.
6. **Drop what is in flight:** tickets in progress, this quarter's projects, what the owner said is underway.
7. **Drop what is done or ruled out:** what we ship, prototypes, ideas the owner turned down, anything outside our lane.
8. A Tier 3 signal alone does not drive an idea.
9. **No routing.** No team, owner, staffing or meeting, and no which-team question.
10. **Audit every row** before showing, carried rows and "none" rows included: evidence link, our feature and its check, no C.6 or C.7 match.
11. **Save** in today's gaps file (B.1), `## Coverage` first with a status for every competitor covered. Add the INDEX line.
12. **Show** by PERSONAL.md § Replies, the `Difference lists:` row. `evidence inline` (default): the template. `short lines`: a few words per line; evidence and caveats stay in the file.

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
- Kill sheets, customer lists or teardown notes are sections in the canonical file or files linked from it, never a second canonical file
- Dates on every line that can go stale

## Learn and improve

Loop and lessons file: [`../_learn.md`](../_learn.md). A new drop rule goes in C.7; a new alias in the product terms file.
