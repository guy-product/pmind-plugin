# Outside skill packs

The brain ships the skills that keep your files true: ingest, decisions, metrics, posts, tickets. Framework skills (a pre-mortem, a battlecard, user stories, a pricing model, a cohort analysis) come in open-source packs. Add one next to the brain; do not copy it into `core/skills/`.

## Add a pack

A pack is a Claude Code plugin marketplace: a repo that lists plugins, each holding skills.

1. Read the repo first: its license, and what its plugins add (skills, agents, hooks, MCP servers). A plugin can run hooks and servers
2. Add the marketplace once: `/plugin marketplace add <owner>/<repo>`
3. Install one plugin, not the whole pack: `/plugin install <plugin>@<marketplace>`
4. Pick local scope ("in this repo only") so the pack loads in the brain and nowhere else
5. Check it with `claude plugin list`; its skills show as `/<plugin>:<skill>`

Packs checked on 2026-12-01 against each repo's README:

| Pack | License | Holds | Add |
| --- | --- | --- | --- |
| [deanpeters/Product-Manager-Skills](https://github.com/deanpeters/Product-Manager-Skills) | CC BY-NC-SA 4.0, non-commercial | battlecards, user stories, pricing, retention, split into lifecycle bundles | `/plugin marketplace add deanpeters/Product-Manager-Skills` |

- Two packs that register the same marketplace name cannot be added side by side; pick one
- Check the license before using one at work: a non-commercial license may not fit a company brain

## What pairs well

- Frameworks the brain has no skill for: a pre-mortem, a battlecard, a pricing model, a story map
- Analysis methods run on numbers the brain already pulled: cohort or retention cuts on a `data-pull` folder
- Not a second copy of a brain skill. Where a pack and the brain cover the same ground (metrics, competitors, stress, posts, tickets), use the brain skill: it reads the brain and writes back to it

## The rules still apply

- Output from a pack is a draft. It goes to `drafts/`, through `/deslop`, and through `core/scripts/ship.py` before it leaves the chat
- Every claim it keeps in the brain ends in a source tag (`decisions/_SCHEMA.md` § Source tags); a framework's example numbers are never ours
- The write gates hold: a pack never sends, posts or files a ticket without the owner's yes (COMPANY.md § Write gates)
- Lessons and corrections go to the brain skill that used the result, not into the pack's files
- Never copy a pack's text into the brain; link the repo
