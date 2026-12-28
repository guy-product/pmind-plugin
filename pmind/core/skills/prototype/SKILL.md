---
name: prototype
description: >-
  Build, check and hand off product prototypes from a spec, using only the company's design system and design rulings. Default is one self-contained HTML prototype in drafts/; a copy of the app repo, several bases picked by the kind of ask, a flag per piece, worktree rounds and a publish step are options read from company/prototype.md. Reads company/prototype.md and company/design/DESIGN-DECISIONS.md before any build and writes every new design ruling the owner makes back to DESIGN-DECISIONS.md. Also runs a data check of every element and a QA checklist. Use for "prototype", "build a prototype", "mock this page", "demo build", "fix the prototype", "publish the prototypes", "data check on the prototype", "like <competitor>'s page", "design ruling", "hand off the prototype", "open the prototype", "UI/UX project". Not for: reviewing the spec before the build (use stress); announcing the shipped feature (use slack-post).
---

# Prototype

A prototype shows the spec on screen, built from the company's own design system. Nothing in it is invented, and nothing reaches the owner half done. Worked example: [`examples.md`](./examples.md).

## Files it uses

| What | Where |
| --- | --- |
| Options, bases, run, flags, publish, demo data, opening | [`company/prototype.md`](../../../company/prototype.md) |
| Design rulings, the one home | [`company/design/DESIGN-DECISIONS.md`](../../../company/design/DESIGN-DECISIONS.md) |
| Design system | [`company/design/design-system.md`](../../../company/design/design-system.md) |
| Product names | the product terms file in [`company/COMPANY.md`](../../../company/COMPANY.md) |
| The spec | [`core/templates/prd.md`](../../templates/prd.md), filled: in the ticket tool, else `knowledge/product/specs/<slug>.md`; in `drafts/` only while it has not passed `stress` |
| Round log | `knowledge/product/prototypes.md` (create on first run): items, sources, flags, status |

## Setup options

Read from `company/prototype.md` § Options; missing, blank or `none` means off. Turn one on only when that file says so or the owner asks. Skip every step and QA row of an option that is off.

| Option | Off (default) | On |
| --- | --- | --- |
| `App copy: yes / no` | one self-contained HTML file, `drafts/prototypes/<slug>.html`, fake data inline; the tokens from `design-system.md` declared once as CSS variables in a `:root` block at the top, and every style below uses only those | build in a copy of the app repo, § Base and § Run |
| `Flag per piece: yes / no` | one file per prototype; a variant is a second file | each piece (page, graph, tab, column) behind its own flag, § Flags; a child flag works only when its page flag is on; flag off shows today's product, unchanged |
| `Worktree rounds: yes / no` | the main session, or one background agent, builds each item | one worktree agent per item, then one merge |
| `Publish: yes / no` | the file opens locally | publish, deploy check and bundle check, § Publish |

## Steps

1. **Load.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then `company/prototype.md`, `DESIGN-DECISIONS.md` and `design-system.md` in full. If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)). A `<...>` field an option that is on needs is blank: ask once, then stop. Read the spec live; it beats a brain draft.
2. **Gate.** Build only on the owner's go, per AGENTS.md § Design before build. A new idea mid-session follows PERSONAL.md § Autonomy setting. An extra the owner hedges in the ask ("maybe", "might be nice", "not sure yet") is a new idea too: build none of it, not even as a variant file; save it to the round log and ask.
3. **Items.** One per new prototype, fix or look change, each naming its spec, ticket or the owner's words.
   - A fix changes only what the ask names; other drift you find is one report line each, never an edit
   - "Like the old X": write the exact file, branch or site folder
   - Placement unclear: one owner call ("own page, or a tab on <page>?"), then start the rest
   - Base from `prototype.md` § Bases by the kind of ask; none named: the default row; a kind no row covers: one owner call; § Bases blank: § Base
4. **Pieces.** List every piece the owner could show apart. Flag per piece off: each is a section of the one file.
5. **Trace every behavior** to the spec WHAT, a ruling or the owner's words, exploratory variants too. No source: drop it; a timer or auto-action nobody asked for is invented.
6. **Permissions** (app copy or worktree rounds). Ask once for anything missing in `prototype.md` § Permissions a round needs, before fan-out; nothing mid-round.
7. **Build.** Default mode uses the build brief in [`briefs.md`](./briefs.md) without its worktree, flag and push lines. App copy on with worktree rounds off: one item at a time, on a `proto-<item>` branch in the base folder, the brief without its Worktree line and its "Never edit the base folder" sentence; when the item passes QA, fast-forward the base branch to it. Worktree rounds: one background agent per item, all in one message, each in its own worktree; never two in one worktree or file; the base folder is for the merge only. Shared base, machine limits, stalled polish: `briefs.md` § Advanced.
   - "Like X" copies X's component or layout, checked side by side; a port keeps its original fake data and looks like the real page it replaces
8. **Merge and publish once** (worktree rounds or publish on), when the round's items are in: one background agent, `briefs.md` § Merge brief.
9. **Live check yourself.** Publish on: run the deploy and bundle checks; both must match the merge report before you say "live", and until then say plainly it is not live. Default mode: open the file headless (Playwright if installed) and check it renders with no page errors; no headless browser: the owner opens it, and the report says so.
10. **QA.** Run § QA checklist on the live site, a headless local build of the merged base, or the HTML file.
11. **Report.** One "ready" line with the link or file path, on the changed page, then a short list: what changed per piece, what is not in this round, any owner call. No plan or progress narration during the round. Publish on: the end state is the published build, not a local server.
    - Open a browser only per PERSONAL.md § Browser, the `Open pages after a build:` row. When opening, compare the published build with the base first: same, open the live page with the flag on, no local build; different, say so in one line and build
    - Open each changed page or tab, never the landing page, its route found from the diff, one browser tab each, with one line on what each shows
12. **Write rulings back.** Every design rule the owner states goes to `DESIGN-DECISIONS.md` the same turn: copy the words verbatim to a file in `source/`, add one row with date, who and that source. A replaced rule moves to § Rejected; a conflict with an existing row: ask once.
13. **Clean up.** Remove merged worktrees, stop test servers; the round log records each item, marks what is live and lists what is left.
14. **Stop.** One round per go. On "enough": stop agents, leave partial edits uncommitted in their worktree, list them.
15. **Learn** per § Learn and improve. Commit the brain.

## Data check

On "do we have the data for this prototype": every element in the published build, newer code and any reference it copies, not only the spec WHAT. The target is the goal end state.

1. Two background agents in one message: the prototype's elements (screens, columns, cards, tabs, filters, actions, empty states), and today's page's from the product repo default branch, commit named
2. Data per field: reuse an existing pull first; the optional `prod-pull` agent pulls only the rest
3. Diff both ways, each element once: in the prototype and not on today's page; on today's page and dropped
4. Answer can or can't: what works with today's data, what needs data we lack. Save it to the round log; no menu of follow-ups

## QA checklist

Every item passes before the report says ready.

- [ ] Flags on: each is in the flag panel and starts off; off matches today's product; on looks the same at a glance, only the feature's pieces differ (screenshot pair); child flags do nothing while the page flag is off
- [ ] Every behavior traces to a step 5 source; nothing extra
- [ ] Every DESIGN-DECISIONS.md row that applies holds on screen
- [ ] Hardcoded colour grep from `design-system.md` is clean, or each hit has a reason; in a single HTML file, grep only below the `:root` block
- [ ] Every name on screen is in the product terms file
- [ ] Demo data is fake and uses the fictional company
- [ ] App copy on: new pieces are on the design system docs page, every demo link opens a real record, cut columns are hidden, not removed
- [ ] Each touched page renders headless with no page errors
- [ ] Reference copies: a screenshot pair per section, same order
- [ ] A mode or before/after toggle sits in one place, under the page title, in every mode
- [ ] Tables keep the same columns, order and widths in every mode; only cell contents change, and per-item detail opens in a drawer so nothing above the list shifts
- [ ] The click-through check toggles every mode and asserts the toggle and each column header stay at equal positions
- [ ] A change to defaults or saved state is checked with old values in localStorage or sessionStorage, not only fresh
- [ ] Publish on: the live link opens on the changed page and serves the new bundle
- [ ] Default mode: the file opens offline, with no outside requests except fonts the design system names

## Handoff

When the owner asks whether a project is ready for its team, fill [`core/templates/prototype-handoff.md`](../../templates/prototype-handoff.md).

- Read the project live (spec text, lead, status, links, issues), compare the spec with the live prototype line by line; gaps first in the reply
- The team gets the spec plus the prototype link; code only if the owner asks
- Ticket writes follow COMPANY.md § Write gates. Ticket fields come from COMPANY.md § Ticket defaults, the bullet marker falling back to PERSONAL.md § Writing taste; a field set nowhere is left unset, never the tool's default or a guess

## UI/UX project flow

For a project that changes how a product page looks or works. The spec comes after the build and describes what the prototype shows.

1. **Research**, saved to `drafts/`. Competitor named: read its page (what it shows, layout, flow), mapped to the company's names, each part marked have or lack. The owner's own idea: check only the ones in `knowledge/market/competitors/`, one background agent each, reporting whether it has the page or pattern and how it shows it; search for new ones only when the owner asks.
2. **Build** per § Steps, close to the reference, with the company's data and names. Check a screenshot pair before saying it is ready. App copy on: new pieces go on the design system docs page.
3. **Publish** (publish on) or hand over the file path, opened as in step 11.
4. **Draft the spec** from [`core/templates/prd.md`](../../templates/prd.md), short: first line the prototype link; Outcome: what the customer sees and does; Why: what is wrong today in the owner's words, then sourced customer examples; What: only what the prototype shows; Success: done-lines.
5. **Stress it** (stress skill, kind prd), fix the holes, show the draft. Ticket writes wait for the owner's word, per COMPANY.md § Write gates.

## Learn and improve

Loop and lessons file: [`../_learn.md`](../_learn.md). Design rulings go to `DESIGN-DECISIONS.md`; lessons cover how the skill runs.
