---
name: prototype
description: >-
  Build, check and hand off product prototypes from a spec, using only the company's design system and design rulings. Default is one self-contained HTML prototype in drafts/; a copy of the app repo, several bases picked by the kind of ask, a flag per piece, worktree rounds and a publish step are options read from company/prototype.md. Reads company/prototype.md and company/design/DESIGN-DECISIONS.md before any build and writes every new design ruling the owner makes back to DESIGN-DECISIONS.md. Also runs a data check of every element and a QA checklist. Use for "prototype", "build a prototype", "mock this page", "demo build", "fix the prototype", "publish the prototypes", "data check on the prototype", "like <competitor>'s page", "design ruling", "hand off the prototype", "open the prototype", "UI/UX project". Not for: reviewing the spec before the build (use stress); announcing the shipped feature (use slack-post).
---

# Prototype

A prototype shows the spec on screen, built from the company's own design system. Nothing in it is invented, and nothing reaches the owner half done.

Worked example: [`examples.md`](./examples.md).

## Files it uses

| What | Where |
| --- | --- |
| Setup options, then bases, repo, branch, flags, run, publish, demo data, test accounts and opening when an option needs them | [`company/prototype.md`](../../../company/prototype.md) |
| Design rulings, the one home | [`company/design/DESIGN-DECISIONS.md`](../../../company/design/DESIGN-DECISIONS.md) |
| Design system location | [`company/design/design-system.md`](../../../company/design/design-system.md) |
| Product names | the product terms file in [`company/COMPANY.md`](../../../company/COMPANY.md) |
| The spec | [`core/templates/prd.md`](../../templates/prd.md), filled: in the ticket tool, else `knowledge/product/specs/<slug>.md`; in `drafts/` only while it has not passed `stress` |
| Handoff | [`core/templates/prototype-handoff.md`](../../templates/prototype-handoff.md) |
| Round log | `knowledge/product/prototypes.md` (create on first run): items, sources, flags, status |

Sources for the method: GitHub spec-kit, spec then plan then tasks then build, then check against the spec (https://github.com/github/spec-kit); Figma MCP server guide on keeping generated UI tied to the codebase's components and tokens (https://help.figma.com/hc/en-us/articles/32132100833559-Guide-to-the-Figma-MCP-server).

## Setup options

Read from `company/prototype.md` § Options. A missing section, a blank value or `none` means the default.

| Option | Default | When on |
| --- | --- | --- |
| App copy | off: one self-contained HTML file, `drafts/prototypes/<slug>.html`, fake data inline; the design tokens from `design-system.md` declared once as CSS variables in a `:root` block at the top, and every style below uses only those variables | build inside a copy of the app repo per § Base and § Run |
| Flag per piece | off: one file per prototype; a variant is a second file | step 4: each piece behind its own flag per § Flags |
| Worktree rounds | off: the main session, or one background agent, builds each item in turn | steps 7 and 8: one worktree agent per item, then one merge |
| Publish | off: the file opens locally; the owner shares it if they choose | step 9: publish, deploy check and bundle check per § Publish |

- Turn an option on only when `prototype.md` says so or the owner asks; never for one round on your own call
- Default mode needs no field filled in `prototype.md`; skip every step and QA row marked for an option that is off
- Option rows the brain reads: `App copy: yes / no`, `Flag per piece: yes / no`, `Worktree rounds: yes / no`, `Publish: yes / no`
- App copy on with more than one base: `prototype.md` § Bases lists each base by the kind of ask it serves; step 3 picks one per item

## Steps

1. **Load.** Read this skill's rules folder and lessons file, from its Skill rules row ([`../_learn.md`](../_learn.md) § Where a skill's files live; no row: `lessons.md` next to this file), then `company/prototype.md`, `DESIGN-DECISIONS.md` and `design-system.md` in full. If company/COMPANY.md § Company says Name: none, stop: no company set ([`core/rules/no-company.md`](../../rules/no-company.md)).
   - Read § Options first; it sets which steps run
   - Any `<...>` field an option that is on needs is still blank: ask for it once, then stop
   - Read the spec live; the live text beats a brain draft
2. **Gate.** Build only on the owner's go, per AGENTS.md § Design before build.
   - A new idea mid-session follows PERSONAL.md § Autonomy setting, New idea mid-session (default save and ask: not a go; save it to the round log and ask)
   - An extra the owner floats in the ask itself, hedged ("maybe", "might be nice", "not sure yet"), is a new idea too: build none of it, not as a variant file either; save it to the round log and ask
3. **Turn the ask into items.** One item per new prototype, fix or look change.
   - Name the spec, ticket or owner message each item comes from, with the owner's words
   - A fix item changes only what the ask names; other drift found on the way (hardcoded values, layout, QA misses) goes in the report as one line each, never into the file
   - Named reference ("like the old filter bar"): write the exact file, branch or site folder
   - Placement unclear: one owner call ("own page, or a tab on <page>?"), then start the rest
   - Pick each item's base from `prototype.md` § Bases by the kind of ask: the row whose kind matches; an ask that names no base gets the default row; a kind no row covers gets one owner call
   - § Bases blank: § Base applies to every item
4. **Split into pieces.** List every piece the owner could show apart: page, graph, tab, column.
   - Flag per piece off: each piece is a section of the file; a variant is its own file
   - Flag per piece on:
     - Each piece gets its own flag, named per `prototype.md` § Flags
     - A child flag works only when its page flag is on
     - Flag off shows today's product, unchanged
5. **Trace every behavior.** List each behavior with its source: the spec WHAT, a ruling or the owner's words.
   - Drop any behavior with no source; a timer or auto-action nobody asked for is invented
   - Exploratory variants still start from the spec
6. **Check permissions.** App copy or worktree rounds on: list the file and shell access in `prototype.md` § Permissions a round needs. Default mode needs write access to `drafts/` only.
   - Ask once for anything missing, before fan-out; nothing gets asked mid-round
7. **Build.** Default: build each item yourself, or one background agent per item, writing `drafts/prototypes/<slug>.html`; use the build brief without its worktree, flag and push lines.
   - Worktree rounds on: one background agent per item, all in one message, each in its own git worktree; [`briefs.md`](./briefs.md) § Build brief
   - Never two agents in one worktree or one file
   - The base folder is for the merge only
   - Optional setups (two machines share a base, machine limits, stalled polish): [`briefs.md`](./briefs.md) § Advanced
8. **Merge and publish once** (worktree rounds or publish on), when the round's items are in. One background agent, [`briefs.md`](./briefs.md) § Merge brief. Publish off: it merges and publishes nothing. Default mode skips this step.
9. **Live check yourself** (publish on). Run the deploy check and bundle check from `prototype.md` § Publish. Default mode: open the file in a headless browser (Playwright if installed) and check it renders with no page errors; no headless browser: the owner opens it, and the report says the render check was theirs.
   - Both must match the merge report before the word "live"
   - Until then, say plainly the round is not live
10. **QA.** Run § QA checklist on the live site, a headless local build of the merged base, or the HTML file.
11. **Report.** One "ready" line with the link or file path, opening on the changed page, then a short list: what changed per piece or flag, what is not in this round, any owner call.
    - No plan or progress narration during the round
    - Open a browser per PERSONAL.md § Browser, the `Open pages after a build:` row ([`AGENTS.md`](../../../AGENTS.md)); when opening, compare the published build with the base first. Same: open the live page with the item's flag on, no local build. Different: say so in one line and build
    - Open the page or tab the item changed, never the landing page: find each route from the diff, one tab per changed page, and one report line naming what each tab shows
    - The default end state is published (publish on), not a local server
12. **Write rulings back.** Every design rule the owner states during the round goes to `DESIGN-DECISIONS.md` the same turn.
    - Copy the words to `source/`, add one row with date, who and source
    - A replaced rule moves to § Rejected
    - A ruling that conflicts with an existing row: ask the owner once
13. **Clean up.** Merged worktrees removed and test servers stopped (when used); round log marks items live and lists what is left.
14. **Stop.** One round per go. Report what is left; build again only on the owner's word.
    - On "enough": stop agents, leave partial edits uncommitted in their worktree, list them
15. **Learn.** Log per [`../_learn.md`](../_learn.md). Commit the brain.

## Data check

On "do we have the data for this prototype". It covers every element on screen, not only the spec WHAT.

1. Target is the goal end state.
   - Every element in the published build, newer code and any reference it copies
2. Two background agents in one message:
   - Prototype element list: screens, columns, cards, tabs, filters, actions, empty states
   - Today's page element list from the product repo default branch, commit named
3. Data coverage per field: reuse an existing pull first; the optional `prod-pull` agent pulls only fields not already pulled
4. Diff both ways, each element once:
   - In the prototype, not on today's page
   - On today's page, dropped by the prototype
5. Answer as can or can't: what works with today's data, what needs data we lack
   - Save it to the round log; no menu of follow-ups

## QA checklist

Every item passes before the report says ready.

- [ ] Flag per piece on: each flag is in the flag panel and starts off
- [ ] Flag per piece on: flag off, the page matches today's product
- [ ] Flag per piece on: flag on vs off, same look at a glance; only the feature's pieces differ (screenshot pair)
- [ ] Flag per piece on: child flags do nothing while their page flag is off
- [ ] Every behavior traces to a source in the step 5 list; nothing extra
- [ ] Every DESIGN-DECISIONS.md row that applies holds on screen
- [ ] Hardcoded colour grep from `design-system.md` is clean, or each hit has a reason; in a single HTML file, grep only below the `:root` token block
- [ ] App copy on: new pieces are on the design system docs page
- [ ] Every name on screen is in the product terms file
- [ ] Demo data is fake and uses the fictional company
- [ ] App copy on: every link in demo data opens a real record
- [ ] App copy on: cut columns are hidden, not removed
- [ ] Each touched page renders with no page errors, headless (Playwright if installed; else the owner opens it and the report says so)
- [ ] Reference copies: a screenshot pair per section, same order
- [ ] A mode or before/after toggle sits in one place, under the page title, in every mode
- [ ] Tables keep the same columns, order and widths in every mode; only cell contents change, and per-item detail opens in a drawer so nothing above the list shifts
- [ ] The click-through check toggles every mode and asserts the toggle and each column header stay at equal positions
- [ ] A change to defaults or saved state is checked with the state a returning browser already holds (old values in localStorage or sessionStorage), not only a fresh one
- [ ] Publish on: the live link opens on the changed page and serves the new bundle
- [ ] Default mode: the HTML file opens offline, with no outside requests except fonts the design system names

## Handoff

When the owner asks whether a project is ready for its team, fill [`core/templates/prototype-handoff.md`](../../templates/prototype-handoff.md).

1. Read the project live: spec text, lead, status, links, issues
2. Compare the spec with what the live prototype does, line by line; gaps first in the reply
3. Code handoff only if the owner asks for it; by default the team gets the spec plus the prototype link
4. Any write to the ticket tool follows COMPANY.md § Write gates. Ticket fields (bullet marker, priority, team, labels) come from COMPANY.md § Ticket defaults, with the bullet marker falling back to PERSONAL.md § Writing taste; a field set nowhere is left unset, never filled with the tool's default or a guess.

## UI/UX project flow

For a project that changes how a product page looks or works. The spec comes after the build, so it describes what the prototype shows.

1. **Research.**
   - The owner names a competitor: read that competitor's page (what it shows, layout, flow), mapped to the company's names, each part marked have or lack
   - The owner's own idea, no competitor named: search for new competitors only when the owner asks. Check only the ones already in `knowledge/market/competitors/`, one background agent each, each reporting whether it has the page or pattern and how it shows it
   - Save the findings to `drafts/`
2. **Build** per § Steps, close to the reference when there is one, with the company's data and names. Check a screenshot pair yourself before telling the owner it is ready.
3. **Design system** (app copy on). New pieces go on the design system docs page in the same round.
4. **Publish** (publish on) or hand over the file path. Open per PERSONAL.md § Browser, the `Open pages after a build:` row (default no: open nothing until the owner asks); `prototype.md` § Opening sets the compare-first and changed-page rows.
5. **Draft the spec** from [`core/templates/prd.md`](../../templates/prd.md), short:
   - First line: the prototype link
   - Outcome: what the customer sees and does
   - Why: what is wrong with today's page, in the owner's words, then sourced customer examples
   - What: only what the prototype shows
   - Success: done-lines
6. **Stress it.** Run the stress skill, kind prd, on the draft; fix the holes it finds. Show the draft. Any write to the ticket tool waits for the owner's word, per COMPANY.md § Write gates.

## What went wrong before, and the fix

| Problem | Fix |
| --- | --- |
| A prototype added a mechanic nobody asked for | Step 5: each behavior needs a source |
| One flag covered a page and its graph | Step 4: one flag per piece, when flags are on |
| A first prototype stalled on an app copy and flags the owner did not need | § Setup options: one HTML file by default |
| A flag changed the whole look of a view when switched on | Look rule and QA: same look at a glance |
| Prototypes drifted from the design system | Brief look rule, colour grep, QA row |
| One HTML file could not use tokens, so the colour grep always failed | § Setup options: tokens once as CSS variables at the top; grep below that block |
| A port matched the old prototype but not the real page it replaces | Brief: a port looks like the real page |
| "Like X" came back as something only inspired by X | Reuse X's component or screenshot X side by side |
| A data check covered only the spec WHAT | § Data check: every element, both directions |
| The owner kept seeing old versions | Step 9: not live until the deploy and bundle checks pass |
| Agents stopped on permission prompts mid-round | Step 6: one ask before fan-out |
| Two agents edited one folder | One worktree per agent; base folder is merge only |
| A local build was started only to show a flag | Live site matches the base: open it with the flag on |
| Round replies narrated progress | Step 11: one ready line plus link |
| A port regenerated fake data and counts went to zero | Keep the original fake data |
| Design rulings got lost in chat | Step 12: every ruling goes to DESIGN-DECISIONS.md that turn |
| A build ran on one machine without the other machine's last commits | [`briefs.md`](./briefs.md) § Advanced: sync before and after each build when two machines share a base |
| A new prototype went to the wrong base | Step 3: pick the base by the kind of ask from § Bases |
| The owner was shown the landing page and could not tell what changed | Step 11 and § Opening: compare first, open the changed page |
| A spec written before the build promised more than the prototype showed | § UI/UX project flow: spec after the build, then stress kind prd |
| A hedged extra in the ask ("maybe", "not sure yet") was built as a variant file | Step 2: a hedged extra is a new idea, saved and asked, never built |
| A fix also changed layout and shared styles the ask never named | Step 3: a fix item changes only what the ask names; other drift goes in the report |
| Minutes of polish debugging held back a version that was ready | [`briefs.md`](./briefs.md) § Advanced, Stalled polish: 2 failed attempts, then ship what is ready |

## Learn and improve

Lessons: the lessons file in this skill's Skill rules row, else `lessons.md` next to this file. Loop: [`../_learn.md`](../_learn.md). Design rulings go to `DESIGN-DECISIONS.md`, not lessons; lessons cover how the skill runs.
