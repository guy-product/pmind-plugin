# Install, upgrade, uninstall

Your brain is a clone of this repo. You clone it once, answer the setup questions, and work in the clone from then on. New versions come in with `git pull`. Your files are stored only in your clone and pushed nowhere until you add a private repo of your own; what Claude reads in a session goes to the model, as with any use of your coding agent. What is sent where, for a security review: [Data and privacy](privacy.md).

## Prerequisites

| Tool | Why | Check |
| --- | --- | --- |
| Claude Code, with an account | Runs the brain, in a terminal. Codex and other agents run most of it: § Other agent tools | `claude --version` |
| git, with your name and email set | The brain is a repo; startup and `/save` sync it, and `/save` and an upgrade's merge make commits | `git --version`, `git config user.email`; to set them once: `git config --global user.name "Your Name"` and `git config --global user.email you@example.com` |
| Python 3.9 or later, optional | The startup checks (pull, new-version line, reads due), the source check on saves, and the start, connect, selftest and de-slop scripts; standard library only. Without it the brain still loads and works, and `/start` writes your answers itself | `python3 --version`, Windows: `py -3 --version` |
| Git Bash, Windows only (Git for Windows brings it) | The install, `bash core/scripts/selftest.sh` and the `.sh` helpers | `bash --version` |
| Node 20 or later | Only for the mods (Claude Code plugins with hooks) | `node --version` |

On Windows, use `py -3` wherever this page says `python3`: `python3` there is often a store stub that runs nothing.

Never set your git name and email? Once per machine:

```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

## Installing

An agent asked to install pmind from this page: check the table above first. Ask the owner once to install what is missing, and name it: git (Windows `winget install -e --id Git.Git`, Mac `brew install git`) and Python (Windows `winget install -e --id Python.Python.3.13`, Mac `brew install python`); on Linux use the system's package manager. No git name or email: ask for both and set them. Then do step 1 only, into `my-brain` in the current folder, and tell the owner to leave this session and run the start line it prints. In a desktop app, tell them to open `my-brain` in a new session and say: run the start skill.

1. Clone the repo into the folder that will be your brain, and deploy it:

   ```bash
   git clone https://github.com/guy-product/pmind my-brain; git -C my-brain -c 'alias.deploy=!bash brain/core/scripts/deploy.sh' deploy
   ```

   One line for PowerShell, Mac, Linux and Git Bash: git runs `deploy.sh` with its own bash, so `bash` need not be on the path. For another folder name, change `my-brain` in both places. It ends by printing the line that starts setup in each coding agent it finds. Stopped because git has no name or email: set them, then run the same line again; the clone step says the folder exists and the deploy goes on.

   The repo keeps the brain in `brain/`. `deploy.sh` moves it to the root of your clone in one commit, and renames `origin` to `upstream` with no upstream branch set. Your brain will hold company data, and the public repo must never be a place it can push to. `upstream` is only where new versions come from (§ Upgrade). A bare `git pull` or `git push` does nothing until you add a private remote (step 5).

2. Optional, and only with Python 3.9+: answer the setup questions from the terminal instead of with `/start` in Claude Code.

   ```bash
   py -3 core/scripts/start.py        # Windows
   python3 core/scripts/start.py      # Mac, Linux
   ```

   25 short questions (12 with no company), an offer of 22 more, a review screen, then it fills `company/COMPANY.md`, `personal/PERSONAL.md`, `knowledge/strategy.md` and `company/leak-terms.txt`. A filled field is never replaced without your yes, so a second run is safe.

   - `--dry-run`: show what would change, write nothing
   - `--answers file.json`: answer from a file, one key per question id in [`core/installer/questions.json`](../core/installer/questions.json), a list answer as a JSON list, a missing key as a skip. A filled sample: [`core/installer/answers.example.json`](../core/installer/answers.example.json). Copy it outside the brain and put in your answers
   - The same script from PowerShell, finding the first Python 3 itself: `powershell -ExecutionPolicy Bypass -File core/scripts/start.ps1`. From bash: `bash core/scripts/start.sh`
   - Prefer talking: skip this step and type `/start` in Claude Code later; it asks the same questions and writes through `start.py`
   - No employer right now: answer `none` to the company name (§ No-company mode)
   - Defaults worth a look in `personal/PERSONAL.md`: autonomy mode, § Writing taste (em dashes, bare lines, bold, your own banlist), § Chat posts, and the § Replies lines. Each shows its options next to it; change any to your taste

3. Optional: register the config. `start.py` already wrote `brain.config.json` and `checks.json` at the brain root (git ignores both), which the gates and mods read. If you start Claude Code sessions in your home folder, also write the pointer `~/.claude/pm-brain.json`. It does not turn the gate on in your other projects ([`mods.md`](./mods.md) § Where a mod acts):

   ```bash
   py -3 core/scripts/make_config.py --register      # Windows; python3 on Mac
   py -3 core/scripts/make_config.py --check         # exit 1 when the file is missing or stale, 3 when a check has a problem
   ```

   Run `make_config.py` again after you change COMPANY.md or PERSONAL.md.

4. Open Claude Code in the brain folder. It loads by itself (§ Startup); the first time, Claude Code asks whether to trust the folder: say yes, or the startup hook does not run. Then:

   - `/selftest`: every row should pass, warn or skip
   - A first ingest: paste one real call or doc, or `/ingest <file>`
   - `/connect`: names the tools you use, one kind at a time (§ Connect your tools)

   Check `company/COMPANY.md` § Write gates for any `<...>` still left: it names the tools the brain must not write to without your yes.

5. Optional: a **private** copy on GitHub (or any git host), never the public repo. With one computer the brain needs no copy; it is a backup, and the way a second computer gets the brain:

   ```bash
   git remote add origin <url of your private repo>
   git push -u origin main
   ```

   From then on startup pulls from `origin`. `/save` only commits, so the copy goes stale, until you set `Push after commit: to origin when it exists` in `personal/PERSONAL.md` § Commits; then each `/save` pushes too. With no `origin`, nothing pulls or pushes, and `/save` says once per session that the brain lives on this computer only. Nothing in the brain ever pushes to `upstream`. A second computer that clones the private copy gets `origin` only: add `upstream` there too (§ Upgrade), or it never hears of new versions.

## Startup

Opening Claude Code in the brain folder runs the load; there is no command to type. The SessionStart hook in `.claude/settings.json` runs `core/scripts/startup.py` on a new session, after `/clear` and after a compaction:

- It tells Claude to read `company/COMPANY.md`, `personal/PERSONAL.md` and `INDEX.md` (PERSONAL.md alone with no company)
- It pulls `origin` when you added one and no tracked file has changes: a fetch plus a fast-forward, never a force, stash or reset
- It prints one line when `upstream` has a new version (§ Upgrade), checking `upstream` at most once a day; it never merges
- It fetches `origin` and `upstream` at the same time and waits 3 seconds at most in all; with no answer it prints one "offline or slow network ... skipped" line and goes on
- It rebuilds `brain.config.json` and `checks.json` when `make_config.py --check` finds one stale or missing
- It names the recurring reads due today, from `knowledge/org/recurring-reads.md` and PERSONAL.md § Cadence settings, so Claude starts them in the background
- It asks Claude for the orientation: what is open and due today
- It writes only inside the brain, never commits or pushes, and exits 0 with one `FAILED:` line when something breaks

The hook runs `.claude/hooks/startup.sh`, which starts `startup.py` with the first working Python 3.9+: the Windows launcher first, then `python3`, then `python`. With no Python it prints one line telling Claude to read `AGENTS.md` and `INDEX.md`, and the session goes on. Run it by hand to see what Claude gets: `py -3 core/scripts/startup.py` (`python3` on Mac). `--offline` skips the fetches.

- `/load`: the same load again, mid-session
- `/load full`: also the upkeep steps, each only when its setting is on or its check finds something broken: the rules check, learning from silent edits, the done-log build, later gates, mod versions
- Turn startup off for one machine: put `{"env": {"PM_BRAIN_STARTUP": "off"}}` in `.claude/settings.local.json` (git ignores it); the hook then prints nothing, and `/load` still loads on demand
- A session started in the home folder or a brain subfolder does not run the hook, so the brain is not pulled there; run `/load` to pull and load it
- Such a session also skips the provenance hook on brain writes. To run it there, add two hooks to `~/.claude/settings.json`, both with command `bash "<brain>/.claude/hooks/validate_brain_file_home.sh"`: PostToolUse with matcher `Write|Edit|MultiEdit`, and PreToolUse with matcher `Write|Edit|MultiEdit|NotebookEdit|Bash` for the lock on scoring files during a skill run. It finds the brain from its own location, checks only that brain's `knowledge/`, `decisions/` and `source/` files and its scoring files, and skips when the session's folder is the brain

## Machine sync

Optional, for a second computer: [`machine-sync.md`](./machine-sync.md). With one computer, leave PERSONAL.md § Machine sync as `none`; startup never mentions it.

## Connect your tools

`/connect` (or `py -3 core/scripts/connect.py`, `python3` on Mac) asks which tools you use, one kind at a time, from tickets and the meeting recorder to whiteboards and the code host; answer `none` or `later` to any. Each answer goes into `company/COMPANY.md` § Work tools and `company/connectors.md`. How it works: [`connectors/README.md`](../connectors/README.md). Per tool, what it needs and how to connect it: [`connectors/catalog.json`](../connectors/catalog.json), which `/connect` reads out when you pick one.

A tool or kind the catalog lacks goes in `company/connectors-extra.json`, which upgrades never touch: [`connectors/README.md` § Add your own tools](../connectors/README.md#add-your-own-tools).

## No-company mode

No employer right now (between jobs, before a first day)? Answer `none` to the company name in `start.py` or `/start`. COMPANY.md then says `Name: none`, the company, tools and gates questions are skipped (12 questions instead of 25), and the brain reads only `personal/PERSONAL.md`. It skips every `company/` file and the company skills: competitors, prototype, data-pull, deck, release notes. Fill COMPANY.md later, or run `start.py` again, when you join a company. Rules: [`core/rules/no-company.md`](../core/rules/no-company.md).

## Local folders

Folders the brain may read in place but never commits, such as competitor clones or a downloads folder: copy [`core/installer/local-folders.example.md`](../core/installer/local-folders.example.md) to `local/folders.md` and add one line per folder. Git ignores `local/`. Rules: [`core/rules/local-folders.md`](../core/rules/local-folders.md).

## Mods

Optional. Mods are Claude Code plugins whose hooks turn rules the model can forget into checks on every tool call, such as a lock on sends and deletes, a check on each reply, or a pane listing the session's agents. Each is a plugin from the brain's `core/mods/` folder; the brain folder itself is the marketplace, named `pmind`. Node 20 or later is needed.

```bash
claude plugin marketplace add <path to your brain folder>
claude plugin install gate@pmind             # one line per mod, by folder name
claude plugin install context@pmind
```

- Every mod reads `brain.config.json` at the brain root; run `make_config.py` again after you change the config (§ Installing, step 3)
- Hand edits go under `"overrides"` in `brain.config.json`; every run keeps them
- Only the Slack send tool names are confirmed. For Teams, Google Chat, Discord and Mattermost, pass `--tools <file>` with the session's real tool names, or set `chat.sendTools` under `"overrides"`
- The 8 mods, what each does, where each looks for the config and the files they keep: [`mods.md`](./mods.md) § The mods

## Gates

A gate stops one kind of action until you say yes, such as a send to team chat. The list lives in [`core/installer/gates.json`](../core/installer/gates.json).

- A mod does the stopping, so install it first (§ Mods): `gate` for most gates, `gate` and `context` for the publish checks, `reply-check` for the reply checks, `save-check` for the save check. Without it an on gate stops nothing; `/gates` names the missing mod
- The `gate` mod acts in sessions opened in the brain folder or in your home folder itself, not in your other projects ([`mods.md`](./mods.md) § Where a mod acts)
- In the first sessions the picker (the `context` mod) asks about each gate one at a time: on, off or later
- A gate set to later comes back at the next `/load full`
- [`/gates`](../.claude/commands/gates.md) shows where each gate stands and changes one
- A new gate is one entry in `core/installer/gates.json`; the picker, `/gates` and `/load full` pick it up with no other edit

## What lands outside the brain folder

| Path | Written by | Removed by |
| --- | --- | --- |
| `~/.claude/commands/load.md`, `save.md`, `catchup.md`, `deslop.md`, `gates.md` | `core/scripts/install.py --claude-home`, which you run yourself, after your yes | `core/scripts/uninstall.py` |
| `~/.claude/skills/<name>/SKILL.md`, a short stub per brain skill that points at `<brain>/core/skills/<name>/SKILL.md`; lessons stay in the brain copy | same | same |
| `~/.claude/pm-brain-root` | same | same, when it points at this brain |
| `~/.claude/pm-brain-installs.json`, the record of the rows above | same | same, once no brain is left in it |
| `~/.claude/pm-brain-backups/` | `install.py --claude-home --force`, before it replaces a file it did not write | left for you to delete |
| `~/.claude/pm-brain.json` | `core/scripts/make_config.py --register`; `core/scripts/gates.py`, your gate answers | `core/scripts/uninstall.py`, when it points at this brain, or holds only gate answers and no other brain is on record |
| `~/.claude/deslop-receipts/` (config `receiptsDir`) | `core/scripts/ship.py`, a receipt per draft that passes | left for you to delete; `uninstall.py` names it |
| Plugins | `claude plugin install` | `claude plugin uninstall`, below |

`~/.claude` here is Claude Code's config folder: `CLAUDE_CONFIG_DIR` when you set it, else `.claude` in your home folder (`USERPROFILE` on Windows, `HOME` elsewhere). The scripts and the mods follow the same rule, so the commands and skills land where Claude Code reads them. A `pm-brain.json` written to the home folder before you set `CLAUDE_CONFIG_DIR` is still found there.

Nothing in the first rows is needed in the brain folder: its commands are in `.claude/commands/` and a stub per skill is in `.claude/skills/` (`core/scripts/skill_stubs.py` writes them from `core/skills/`). Run `py -3 core/scripts/install.py --claude-home` (`python3` on Mac) only to use the commands and skills from other folders; startup and `/load` never run it or ask about it. With both, a skill shows twice in the brain folder: the brain's own copy and the home stub point at the same file.

`install.py --claude-home` asks before it writes any of the rows above:

- No answer on record: it prints what it would write, writes nothing and exits 3. Read the list, then run it again with `--yes` or `--no`
- Yes (`--yes`): it records the yes in `.pm-brain/claude-home-consent` in the brain (git ignores it, so each machine answers for itself), then copies. Later runs update what changed without asking
- No (`--no`): it records the no and writes nothing, until you run `install.py --claude-home --ask` or `--yes`
- `--dry-run` never asks and never records; it only lists

It never overwrites a file it did not put there: a `~/.claude/skills/notes/` of your own stays, and the run names it. `--force` backs it up first, and uninstall puts the backup back.

## Schedule the daily brief

Set `Daily brief: on` in `personal/PERSONAL.md` § Cadence settings and startup names it as due once a day, so Claude runs `/brief`. To have it ready before you open Claude Code, schedule `bash core/scripts/jobs/run-job.sh brief` (macOS and Linux, with cron or launchd) or `core\scripts\jobs\run-job.ps1 brief` (Windows Task Scheduler) daily before your workday. The commands are in [`core/scripts/jobs/README.md`](../core/scripts/jobs/README.md) § Daily brief. The job runs `claude -p` with read and draft tools only. It writes `drafts/YYYY-MM-DD-brief.md` and never sends or commits. Add your tools' read tools to `core/scripts/jobs/prompts/brief.md` allowed-tools by exact name, then write `runner: core/scripts/jobs brief job` in the Daily brief row of `knowledge/org/recurring-reads.md`.

## Upgrade

```bash
git fetch upstream
git log --oneline HEAD..upstream/main      # what is new
git pull --no-rebase -X subtree=brain upstream main
```

- No `upstream` remote, as in a brain cloned from your own private copy on a second computer: add it once with `git remote add upstream https://github.com/guy-product/pmind`, then run the lines above. Startup says so in one line until you do
- Startup checks `upstream` each session and puts one line in the orientation when a new version is out. It never merges on its own
- The pull makes a merge commit when your brain has commits of its own, so git needs your name and email (§ Prerequisites); without them it stops with "unable to auto-detect email address"
- Read the [CHANGELOG](CHANGELOG.md) entries newer than your `core/VERSION` first; each names any step you must take
- The merge happens in your clone only. Your history keeps your commits and the new version's; nothing goes to the public repo
- `-X subtree=brain` lines the repo's `brain/` folder up with your brain's root. A brain deployed before the `brain/` folder existed needs it too, from the first upgrade after it
- `--no-rebase` makes git merge, which is what you want here: newer git refuses a pull on a branch with your own commits unless you say how to combine them
- Files you own are config and content. They are `owner_owned` in [`core/installer/manifest.json`](../core/installer/manifest.json): `company/`, `personal/`, `knowledge/`, `decisions/`, `source/`, `drafts/`, `notes/`, `archive/`, `self/`, the root `INDEX.md` and `README.md`, every `lessons.md`, `.claude/commands/lessons/`, and the stress skill's `runs.md` and `checks/`
- A merge conflict in a file you own: keep your version. In any other file: take the new version, unless you changed it on purpose
- A skill that learned a step edits its own `core/skills/<name>/SKILL.md`. A conflict there holds your learned lines on one side: keep them and the new version's changes both
- After the merge: `py -3 core/scripts/make_config.py`, then `/selftest`, then `/save`

Upgrading from before the `core/` folder (see CHANGELOG): the engine folders `scripts/`, `skills/`, `rules/`, `mods/`, `installer/`, `templates/` and `evals/` now sit under `core/`. The merge moves them and keeps your edits, `lessons.md` files included, since git reads the move as a rename. A file you added inside one of them shows as a "file location" conflict: git has already put it under `core/`, so `git add` it there. What lives outside the brain does not move with it: run `py -3 core/scripts/install.py --claude-home` once if you copied the commands and skills into `~/.claude`, and `py -3 core/scripts/mod_versions.py --fix` if you installed mods. Startup says so in one line while either is out of date. A daily brief job you scheduled names the old `scripts/jobs/` path: point it at `core/scripts/jobs/`. A brain you upgrade with `core/scripts/upgrade.py` instead of git gets its old folders moved into `core/` by that script.

## Tests and selftest

- `/selftest` in Claude Code, or `bash core/scripts/selftest.sh` (Git Bash on Windows), runs every check and prints one pass/fail table: de-slop fixtures, structure and links, config, tests, leak scan. Every row should pass, warn or skip
- To share the brain, share a fresh copy, never this folder: keep your term list in `local/leak-terms.txt` (git ignores `local/`, and the scan reads it) and leave `company/leak-terms.txt` blank, commit, then run `py -3 core/scripts/share_copy.py <new folder>` (`python3` on Mac and Linux). It writes your committed files as one commit with no history, no `local/` and nothing git ignores, by "pmind brain <brain@example.com>" rather than your git identity, with no reflog, no hooks and the public `upstream` address, then runs `--share` on the copy, its `.git` folder included (the lines `share_copy.py` writes there itself are skipped, and `local/leak-ok.txt` accepts the rest by their exact line), with your term list, your `local/leak-ok.txt`, your git name and email and the brain's folder path. A copy that passes is safe to push to a new empty repo or to zip whole. The folder must sit outside the brain. To clear your own name from the brain before sharing, blank the value after `- Name:` in `personal/PERSONAL.md` (and in `company/COMPANY.md` for the company); do not put whole files back to the templates, which fails the engine checks. A git copy of this folder (a push, a clone, a zip) carries every commit, and the first ones hold the filled term list and your setup answers.
- `bash core/scripts/selftest.sh --share` before you share: a leak hit anywhere fails. It reads every file, every file and folder name, and what a git copy carries: each file version, file name, commit message and author and committer name and email on every branch, tag and stash that the `upstream` pmind does not hold, naming the commit, branch and tag names, tag messages and taggers, and every file in `.git` but the object store (config, refs, reflogs). It names images, and office, PDF and archive versions in the history, to check by hand. It fails while a tracked term list holds a term, names the files git ignores (a zipped folder keeps them, `local/` first), and names an office file, PDF, archive or encoded email body to check by hand. The daily run reads only the files that are yours outside your content folders (`company/`, `personal/`, `decisions/`, `INDEX.md` and the like) and only warns on a hit; it does not read `knowledge/`, `source/`, `notes/`, `drafts/`, `archive/`, `self/` or the files that ship with pmind, and says how many it left. `--share` reads them all. A line that ships unchanged in `upstream`, at its tip or in the version your brain is on, is pmind's own text and never counts, so a colleague named Max does not match `Math.max`; the line that says so names the version and the `upstream` URL. With no `upstream` remote every line counts: add it as § Upgrade says
- How the leak scan matches names and how you accept a hit:
  - Setup writes people and your chat handle as `name:Max`
  - In every file a name matches as a whole word as written, first letter in its case (`Max`), and `@max` or `@max.k`; the all-caps form counts too (`GRACE`, "WILL NOT SHIP"), except a name that is also an acronym (`SAM`, `TAM`, `SOM`, `MAX`, `MIN`, `SUM`, `AVG`, `ED`, `AL`), which counts only as a label with `:` after it, so `MAX(` and `SAM $4M` never count
  - A person of two words or more also gets the first name on the list (`name:Dana` for Dana Reed), your own too
  - When a hit is not certain to be something else, it counts: a false hit costs one line in `local/leak-ok.txt`, a missed name leaks
  - A colleague named for a month (May, June, April, Jan, full or short) counts wherever the month stands, dates too (`in May`, `June 2026`, `May 12`, `# 1:1 May, 2026-09-08`), in text and in file names. The one exception is a table cell that holds only the month or a date, in a column headed Month, Date, When, Due, Quarter or Period. "Loop in May" and "approved by June" are people, so check each hit and accept the dates by their exact line, as below; a line you add or change later shows again. Setup says so when it writes a month-named colleague
  - In a file or folder name a person counts as a whole slug part in any folder (`prep-will-hart.md`, `1on1-grace.md`, and `what-we-will-ship.md` too, which you accept), and the same in a path written in a file: a link target with or without a `/` (`[notes](2026-11-03-1on1-may.md)`), `- Source: source/meetings/2026-11-03-1on1-may.md`, any token with a `/` that ends in a file extension, a `<...>` target, and any slug that holds a date or a `1on1`, `1-1`, `prep`, `sync` or `with` part wherever it stands: a reference link, an `href`, a bare file name in prose, backticks or a table cell, `[[2026-09-08-1on1-may]]`, a folder path
  - The lower-case handle forms count only in chat and transcript files (`source/chat/`, `source/meetings/`, `source/calls/`, `source/interviews/`, any `transcripts/` folder, `.vtt` and `.srt`): `max.r`, `max.rodriguez`, `max_r`, `max_rodriguez`, `max-r` (any letter a to z), a speaker label (`lee:`, `[09:07] lee:`, `03/12/2026, 09:07 - lee:`, `> lee:`, `**sam**:`), `<v max>` and a quoted `"max"`. So code anywhere else (`Math.max`, `max_id`, `bill.total`, `mark.style`) and `will` in prose never count; a capitalized word ("Will this ship?", "Max length") counts, and you accept it
  - A term of several words matches across any gap and joined: spaces, a tab, a line break, a no-break space, a hyphen, an underscore, a dot, a slash, `%20`, `+`, `&nbsp;`, or nothing (`AcmeCo`, `AcmeCoClient`, an `acmeco` workspace in a permalink)
  - A domain (`acme.io`) also matches its stem as a word in any case (`acme.slack.com`, `notion.so/acme/`, `#acme-eng`, `s3://acme-prod`, `acme-offsite.md`, "workspace: acme") and at the start of a host or channel name (`acmehq.slack.com`); a stem that is a common word counts as that word too, so write `re:monday\.com` to match only that domain
  - A one-word term never matches split (`Ship Wise` for `Shipwise`): add that spelling
  - Look-alike Cyrillic and Greek letters and full-width letters read as Latin
  - `--share` prints every hit in the files, file names and `.git`, then one line per commit for the history, and writes every hit to `local/leak-hits.txt` (it makes `local/`, which git ignores), one line each as `FILE :: TERM :: LINE` (`knowledge/a.md :: name:Max :: | Field | Max length |`; a file name hit has the line `(file name)`)
  - The file lists the hits in your files and file names first; a last part, marked, lists the hits in this folder's history, refs, commit identities and `.git`, which `share_copy.py` leaves out, so you accept none of those
  - Check each line of the first part and move the ones that name nobody into `local/leak-ok.txt` (git ignores both): each accepts that one hit on that exact line text, whitespace aside, in that file (`*` for any file), never another name, a new line or a changed one
  - Lines in the old forms (`path:12`, a phrase such as `in May`) accept nothing now and `--share` names them: run it, move the checked lines from `local/leak-hits.txt`, delete the old ones
  - `share_copy.py` passes `local/leak-ok.txt` to the copy's scan and writes the copy's hits to the brain's `local/leak-hits.txt`
- `bash core/scripts/selftest.sh --evals` adds the skill evals; they call the model and cost money

## Uninstall

```bash
python3 core/scripts/uninstall.py --dry-run    # run in the brain; lists what would go (py -3 on Windows)
python3 core/scripts/uninstall.py
```

It removes exactly what the brain put in `~/.claude`, from the table above, plus the yes `install.py --claude-home` recorded, and nothing else:

- Each command and skill recorded in `~/.claude/pm-brain-installs.json`. One you edited since install stays; `--force` removes it too
- A file `--force` replaced gets its backup back
- `~/.claude/pm-brain-root` and `~/.claude/pm-brain.json`, only when they point at this brain. A `pm-brain.json` that names no brain and holds only gate answers goes too, unless another brain is on record or it holds config of a gate turned off
- `~/.claude/deslop-receipts/`, the ship receipts, stays and is named: every brain on this machine shares it
- No record (copies made before records existed): commands and skills byte-equal to the brain's copy go; others stay and are named
- The yes recorded in `.pm-brain/claude-home-consent`, so the next `install.py --claude-home` asks before it copies again. A recorded no stays

It never touches your files in the brain folder. To drop the brain too, delete its folder yourself once you are sure you have a copy you want. It prints the plugin commands for the mods:

```bash
claude plugin list
claude plugin uninstall <mod>@pmind
claude plugin marketplace remove pmind
```

Some mods keep their own files under `~/.claude`, such as `~/.claude/permission-watch/`; [`mods.md`](./mods.md) names them. Delete those folders by hand after removing the mod. Fire logs sit in the brain, under config `fires.dir`, else `<brain>/.pm-brain/mod-fires/` (gitignored), and go with it.

## Other agent tools

The operating manual is `AGENTS.md`, which [Codex](https://learn.chatgpt.com/docs/agent-configuration/agents-md), [Cursor](https://cursor.com/docs/rules), [GitHub Copilot](https://docs.github.com/en/copilot/reference/custom-instructions-support) and [OpenCode](https://opencode.ai/docs/rules/) read. Gemini CLI reads it through [`.gemini/settings.json`](https://geminicli.com/docs/cli/gemini-md/). They all find the skills and commands in `.agents/skills/`. To start setup, type `$start` in Codex, `/start` in Cursor and Copilot, `@start` in OpenCode, and ask Gemini CLI to run the start skill.

Codex runs the startup load once you trust the folder, then [the hook](https://learn.chatgpt.com/docs/hooks) in `/hooks`. In the others, `AGENTS.md` tells the agent to run it. Codex [asks you first](https://learn.chatgpt.com/docs/agent-approvals-security) before a commit or a pull.

The provenance hook, the automatic de-slop, the gates, the mods, the helper agents, the scheduled jobs and rules that load by file path are built for Claude Code, so do not count on them elsewhere. This section comes from each agent's own docs on 2026-12-31. We have not run pmind in these agents yet.
