# How to contribute

This repo is generic: it is what every new brain is cloned from. Anything company-specific belongs in a brain's config files, never here. Send changes from a separate clone that holds no company data, never from your own brain.

## Before you open a pull request

- Run `bash core/scripts/selftest.sh`; every row must pass, warn or skip
- Changed a mod: run `claude plugin validate --strict core/mods/<name>` and `claude plugin test core/mods/<name>`, and bump its version
- Changed a skill, rule or checks file: run `py -3 core/evals/run_evals.py --run` (`python3` on Mac and Linux) if you can spend the model cost, and say which cases moved
- No company, customer or real person names; use the fictional Acme Notes from [`examples/`](../examples/README.md)
- No em dashes; write in the style of [`AGENTS.md`](../AGENTS.md) § Output style

## Where things go

- A new skill: `core/skills/<name>/` with `SKILL.md`, a "Not for:" clause, and `tests/expect.json` (no `lessons.md`: the first lesson creates it). A skill is a playbook: numbered steps built from real commands and files. A summary of principles is not a skill.
- A new mod: `core/mods/<name>/` with `.claude-plugin/plugin.json` and `.claude-plugin/icon.png` (a 512x512 PNG; every mod has one, though strict validate passes without it), tests, and a row in [`.claude-plugin/marketplace.json`](../.claude-plugin/marketplace.json)
- A new template: `core/templates/` plus a row in [`core/templates/INDEX.md`](../core/templates/INDEX.md)
- A rule: one line in `AGENTS.md`, longer text in `core/rules/`

## Skill tests

One shared test, `core/skills/_tests/test_skill.py`, runs once per skill (`py -3 core/skills/_tests/test_skill.py <name>`). What a skill must hold (sections, extra files, write targets) goes in its `expect.json`. A gap you cannot fix in the same change goes under `known_gaps` with the exact problem line; the test fails once it is fixed, so remove it then.

## Licensing

By contributing you agree your work is released under the MIT license (`LICENSE` at the repo root).
