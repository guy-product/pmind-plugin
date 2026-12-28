---
description: "Run every brain self-test in one command: de-slop fixtures, structure and links, config placeholders, skill and mod tests, leak check. Use for /selftest, \"run the tests\", \"check the brain\", before sharing a copy, and after editing a skill, script or rule."
---
# /selftest

One command, one pass/fail table. Brain root: see [`load.md`](./load.md).

## Steps

1. Run it from the brain root:

   ```bash
   bash core/scripts/selftest.sh
   ```

   Add `--share` before a copy of the brain leaves the machine: every leak hit fails instead of warning. Add `--quick` to leave out the unit tests, about two minutes; `/start` does. Add `--evals` only when the owner asks for evals or a skill change needs them: evals call the model and cost money ([`core/evals/README.md`](../../core/evals/README.md)).
2. Show the table as printed, in a code fence
3. For each FAIL row, show the lines printed under its step and fix what the brain owns:
   - `deslop`: a check or fixture broke. Fix the check in `core/scripts/deslop.py`; never delete a fixture to make it pass
   - `structure`: add the missing `SKILL.md` or Learn and improve section; fix or remove each broken link
   - `config`: fill the named fields in `company/COMPANY.md` or `personal/PERSONAL.md`, or ask the owner for them
   - `tests`: read the failing test's output and fix the code it tests. A fix in a file the provenance hook locks during a skill run (`.claude/hooks/`, `core/scripts/checks/`, a test; [`core/rules/how-to-work.md`](../../core/rules/how-to-work.md) § Verification before done): park it and name it as an owner call
   - `shared`: run `core/scripts/sync_shared.py` to copy the shared hook files again
   - `leaks`, `engleaks`: replace each hit with a generic word; a hit in the owner's or a teammate's text goes to the owner instead
   - `rules`: add the missing index line, or show the owner each inbox rule that is not loading
   - `loader`: read the failing case; the fix is in `core/mods/context/`
4. Rerun until no FAIL is left but the parked ones. WARN and SKIP rows pass; name them in one line each
5. The reply names the check: "selftest.sh: N passed, N warned, N skipped"

## The steps it runs

Fifteen rows, in this order. `loader` needs Node on PATH and skips without it.

| Step | Checks |
| --- | --- |
| deslop | `core/scripts/deslop.py --selftest`: every fixture in `core/scripts/deslop-fixtures.txt` |
| structure | Every skill has `SKILL.md` and a Learn and improve pointer; every markdown link in README.md, AGENTS.md, .claude/CLAUDE.md, INDEX.md, `core/rules/`, `core/skills/`, `core/templates/`, `docs/`, `.claude/commands/` resolves |
| shared | `core/scripts/sync_shared.py --check`: each mod's copy of the shared hook files in `core/mods/shared/` matches the original |
| config | Required fields in COMPANY.md and PERSONAL.md are filled; a fresh clone warns, and so does a COMPANY.md § Write gates that still holds `<...>`. With `Name: none`, only PERSONAL.md is checked |
| tests | Every `tests/` folder under `core/skills/`, `core/mods/`, `core/scripts/` and `.claude/hooks/`, and the shared skill test once per skill; `claude plugin test` for each mod whose hooks name modules |
| leaks | No term from `company/leak-terms.txt`, no email, no home-folder path in any repo file. Daily run, once setup ran: reads only your files outside the content folders (`company/`, `personal/`, `decisions/`, `INDEX.md` and the like), and a hit warns; `knowledge/`, `source/`, `notes/`, `drafts/`, `archive/`, `self/` and the files that ship with pmind are counted, not read. `--share`: every hit fails |
| engleaks | For people who change the shared files to send back upstream: no name from a private term list in any file outside your own folders. Reads the list from a `leak-terms.txt` in the git-ignored `local/` folder or the brain `PM_BRAIN` names. A cloned brain has neither, so this row is a SKIP |
| rules | Every `.md` under a `core/rules/` folder has a line in a `core/rules/INDEX.md`; a rule with no index line never loads. With `--inbox DIR`, also every rule file in the session memory folder has a line in its `MEMORY.md` |
| loader | The context mod's rules loader on `examples/acme-notes/`: each rules folder loads on a matching file |
| carry | `core/scripts/carry_check.py --selftest`: a dropped line is caught and an allowed one passes |
| neardup | `core/scripts/near_dup.py`: pairs of near-duplicate rules. Any pair warns, never fails |
| size | `core/scripts/size_budget.py --root . --warn`: each loaded file against its token budget ([`core/scripts/README.md`](../../core/scripts/README.md) § Size budget). Over budget warns, never fails |
| cites | `core/scripts/check_cites.py . --ignore core/scripts/check_cites-ignore.txt`: every `<file>.md § Section` cite and file path in `core/mods/`, `core/scripts/`, `.claude/`, `core/skills/`, `prompts/`, `core/rules/` resolves, no pull command, every `loads_on:` glob matches a file |
| evals | Only with `--evals`: [`core/evals/run_evals.py`](../../core/evals/run_evals.py) `--run`. Otherwise a SKIP |
| baseline | Only with `--baseline`: `core/scripts/baseline.py all`, which calls the model and costs money. Otherwise a SKIP |

Before sharing a copy of the brain: [`docs/install.md`](../../docs/install.md) § Tests and selftest.

Hook cost per turn is a separate report: [`docs/hook-cost.md`](../../docs/hook-cost.md).

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/selftest.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
