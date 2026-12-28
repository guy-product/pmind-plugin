# Prototype config

Read by the `prototype` skill before every build. Fill every `<...>` field; `none` when it does not apply. Never delete a heading; the skill looks for them by name. Design rulings live in [`design/DESIGN-DECISIONS.md`](./design/DESIGN-DECISIONS.md), the design system in [`design/design-system.md`](./design/design-system.md).

The installer interview can fill this file. Edit by hand any time.

## Options

<!-- Each option is yes or no. All no: one self-contained HTML file per prototype in drafts/prototypes/ (core/skills/prototype/SKILL.md § Setup options). -->

- App copy: no
- Flag per piece: no
- Worktree rounds: no
- Publish: no

## Base

Read only when App copy or Worktree rounds is yes.

| What | Value | Notes |
| --- | --- | --- |
| Prototype repo | <path or URL> | a copy of the app, never the product repo itself |
| Base branch | <branch, e.g. proto-base> | build agents branch from it; worktree rounds on: only the merge step writes to it |
| Base folder | <local path of the base checkout> | worktree rounds on: merge only, build agents never edit it |
| Item worktrees | <parent folder>/proto-<item> | one per prototype or fix |
| App folder inside the repo | <path, e.g. apps/web> | where install and build run |
| Product repo | <path or URL / none> | read only; read the remote default branch and name the commit |
| Product repo commit the base was copied from | <sha and date> | the base shows an idea, not what ships today |

## Bases

Read only when the company keeps more than one base. One base: leave the table blank and § Base applies to every build.

| Kind of ask | Base | Folder | Branch | Port | Machines | Setup notes |
| --- | --- | --- | --- | --- | --- | --- |
| <e.g. new prototype> | <base name> | <local path> | <branch> | <port> | <which machines build and publish> | <file / none> |
| <e.g. change a real product page> | <base name> | <local path> | <branch> | <port> | <machines> | <file / none> |

- Default base when the ask names none: <base name>
- Two machines share a base (optional, core/skills/prototype/briefs.md § Advanced): <yes, which machines / no>
- Sync before each build: <command that pulls the other machine's commits / none>
- Sync after each build commit: <command that pushes so the other machine can pull / none>
- What the sync leaves out or scrubs: <folders, file patterns, secret shapes / none>

## Flags

- Every prototype piece sits behind its own flag; flag off shows today's product, unchanged
- Flag prefix: <proto->
- Flag name: <prefix><item>, label "<Page>: <what it adds>"
- Where a new flag is declared: <files and what goes in each>
- Every prototype flag starts off: <file and setting>
- How a viewer turns a flag on: <toolbar, URL parameter or browser storage key>
- Example commit to copy: <sha / none>

## Run

- Node or runtime version: <version, install path>
- Install: <command, e.g. pnpm install --frozen-lockfile>
- Type check: <command>
- Demo build: <command>
- Serve locally: <command>, base port <port>; build agents use free ports <range>
- Page checks: headless browser only (<tool, e.g. Playwright / none>); never open a visible browser. None: the owner opens the page and the report says so
- Machine limits (optional, core/skills/prototype/briefs.md § Advanced): <CPU or memory cap, how to hold it / none>
- Commands known to fail and safe to ignore: <list / none>

## Publish

- Publish command: <command or script>
- Live URL: <URL pattern, e.g. https://<host>/<site-slug>/>
- Who can see it: <public / sign-in required / internal>
- Deploy check: <command that shows the deploy finished, e.g. gh run list -R <repo> --limit 1>
- Bundle check: <command that shows the live site serves the new build>
- Secrets scrub before publish: <what the script swaps or blocks / none>
- One merge and one publish per round: <yes / no>

## Demo data

- Fake data only, in <path>; endpoint or handler files hold routing only
- Fictional company name: <name>; no real customer, person or account names
- Use the app's own enums and types for values, never bare strings
- Every id a record points to exists
- Port of an old prototype: keep its fake data; never regenerate it
- Thin demo screens may get more made-up rows so they read real: <yes / no>

## Test accounts

Sign-in for the prototype, if any. Never real customer accounts. Passwords never go in this file; name where they are kept.

| Account | Use | Where the sign-in is kept |
| --- | --- | --- |
| <demo user / none> | <skip sign-in, or which role it shows> | <password manager entry / env var name> |

- Skip sign-in in demo builds: <setting / none>
- Analytics and error tracking off in demo builds: <setting / none>

## Permissions a round needs

Check these before fan-out so build agents never stop on a prompt.

- File edit, write and read on: <base folder>, <worktree parent folder>
- Shell commands: git, <package manager>, <runtime>, <publish script>, <deploy check tool>

## Opening

Read when the owner asks to see a prototype. Opening after a build follows PERSONAL.md § Browser, the `Open pages after a build:` row.

- Compare first: <command that shows the published commit>; <command that shows the base commit and local changes>
- Same: open <live URL> with the item's flag on (<how>); no local build
- Different: say so in one line, then build
- Find the changed page: <from the branch diff, route format / none>
- Local copy: <URL / none>
- Names the owner uses for the prototype site: <e.g. "the demo" / none>
