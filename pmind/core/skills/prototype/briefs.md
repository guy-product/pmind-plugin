# Prototype briefs and advanced setups

The agent briefs and optional setups for [`SKILL.md`](./SKILL.md) steps 7 and 8.

## Build brief

Full brief for worktree rounds. Default mode drops the Worktree, Flags and Commit lines and writes `drafts/prototypes/<slug>.html` instead. App copy on with worktree rounds off: drop the Worktree line and the "Never edit the base folder" sentence; the product repo stays read only.

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste.
Goal: <one line>. Source: <spec section or ticket>, owner's words: "<verbatim>".
Reference to match: <file / branch + sha / site folder / none>.
Worktree: git -C <base folder> fetch origin && git -C <base folder> worktree add <parent>/proto-<item> -b proto-<item> origin/<base branch>
Install and run per company/prototype.md § Run: <commands, runtime>.
Flags: <flag name> "<label>", declared per prototype.md § Flags, starting off. Child flags: <list or none>.
Behaviors, each with its source; build no other: <behavior | source>, ...
Design rulings (paste DESIGN-DECISIONS.md rows that apply):
  <rows>
Look rules:
  Design system only: components from <library>, tokens from <tokens file>. No hardcoded colours, font sizes or spacing, no new UI library. Single HTML file: declare the tokens once as CSS variables in a :root block at the top; nothing hardcoded below it. List every spot you could not keep this.
  Flag on and flag off look the same at a glance: same grid, row height, fonts, colours, columns. Only the feature's own pieces differ.
  Port of an old prototype: keep its content and fake data; it must look like the real page it replaces.
  "Like X": reuse X's own component or copy X's page layout; screenshot X next to the result at the same width.
  New piece (app copy on): add it to the design system docs page in the same round.
Demo data per prototype.md § Demo data: fictional company, app enums, every id resolves.
Checks: <type check>; <demo build>; headless browser only, never a visible one.
  Screenshot pairs in <scratchpad>/<item>-compare/: flag off vs on, reference vs result.
Serve checks on a free port in <range>; stop it when done.
Commit on proto-<item> by path (`git commit -m "..." -- <paths>`; `git add` a new file first), never -a; push the branch. Do not merge or publish.
Never edit the base folder. Never stash, reset, restore, checkout or clean there. The product repo is read only.
No writes to chat, ticket tool or sheets.
Report in under 8 lines: what you built, files, branch sha, checks, screenshot folder, gaps, design system spots you could not keep.
```

## Merge brief

Worktree rounds or publish on only. Publish off: drop the Publish and Deploy check lines, and the publish sha and deploy status from the report.

```text
You are a subagent. Do not load the brain AGENTS.md or INDEX.md. Em dashes per PERSONAL.md § Writing taste.
In <base folder>: git fetch origin; git status (stop on changes you did not make); fast-forward to origin/<base branch>.
Merge in order: <branch sha>, ...
Conflicts in flag declarations, the flag panel, design system docs, navigation or demo data registries: keep both sides. Every prototype flag stays off by default.
<type check>; <demo build>; headless check: the flag panel lists every prototype flag and each touched page renders with no page errors.
git push origin <base branch>.
Publish per company/prototype.md § Publish.
Deploy check and bundle check per § Publish; both must pass.
Remove each merged worktree with no changes; stop servers in <range> that serve them.
Never open a visible browser. Never stash, reset, restore, checkout or clean work you did not make.
Report: conflicts, base sha, publish sha, deploy status, flags listed, worktrees removed.
```

## Advanced

Optional setups. Skip this section unless `prototype.md` fills the field it names.

### Two machines share a base

When `prototype.md` § Bases says two machines share a base:

- Step 7: run its sync-before command before the first edit and its sync-after command after every build commit
- A failed sync-before stops the build; a failed sync-after goes in the report
- Build brief: add the line "Sync: <sync-before command> before the first edit, <sync-after command> after each commit."
- Merge brief: add the line "Sync: <sync-before command> before the merge, <sync-after command> after the push."

### Machine limits

When `prototype.md` § Run names a CPU or memory cap: add it to the build brief's Install line, and run no more build agents at once than the cap allows.

### Stalled polish

When a prototype that already works is being improved, and the new route hits setup trouble (sign-in, headless browser, selectors, recording tools):

- After 2 failed attempts on that route, stop and hand over the version that is ready
- Apply the owner's latest small asks (a crop, a label) to the ready version first
- Offer the better route as one owner call; try it again only on the owner's word
