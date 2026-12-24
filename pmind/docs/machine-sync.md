# Machine sync (optional)

An add-on for an owner who works on two or more computers. With one computer, skip this page: the brain loads by itself and needs no sync.

## What it is

- A second repo of your own, the sync repo, that carries what lives outside the brain: settings, memory files, scripts you keep in `~/.claude`
- A jobs file in it: one line per job queued for one machine, run there at its next startup
- It is separate from the brain's own copy on GitHub. That copy is `origin` ([`install.md`](./install.md) § Installing, step 5) and keeps the brain itself in step across computers; machine sync is for everything else

## When you need it

- You open the brain on two computers and want the same settings, memory and tools on both
- You queue work for the other computer, such as a job that needs a login only that one has

## Turn it on

Fill `personal/PERSONAL.md` § Machine sync. `none` or a missing row turns it off, and startup never mentions it.

- Sync repo: its path on each machine
- Pull script: the script that pulls the sync repo and reports each repo it keeps, or `none`
- Jobs file: its path, or `none`
- How the brain tells the machines apart: for example a folder that exists on one machine only

## At startup

`core/scripts/startup.py` prints one line when § Machine sync names a sync repo. Claude then runs these steps:

1. Pull the sync repo the way the brain pulls `origin`: only when it has a remote and no tracked file has changes, a fetch plus a fast-forward, never `git pull`, force, stash or reset. Not on disk: one line in the orientation, and the brain still loads
2. Run the pull script, when one is named. Each repo it reports dirty, diverged or behind goes in the orientation, one line each
3. Jobs file: tell this machine from the other by the rule in § Machine sync. Run every open line for this machine, in order, and move each to `## Done` with today's date and its result. A job that fails stays open with its error and goes in the orientation
4. Commit only the jobs file and the files a job wrote, by path, each in its own repo: `git -C <repo> commit -m "jobs: <job> on <machine>" -- <paths>`. Never `git commit -a`

## At save

`/save` commits the files the session changed in the sync repo by name and pushes when the sync repo has a remote ([`/save`](../.claude/commands/save.md) § Steps, Machine sync).

## Turn it off

Set `- Sync repo: none` in PERSONAL.md § Machine sync. Nothing else changes; the sync repo stays where it is.
