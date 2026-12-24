# Examples

## Acme Notes

[`acme-notes/`](acme-notes/) is a small filled brain for a made-up company: Acme Notes, a shared note-taking app for small teams. Every company, customer and person in it is fictional. It shows one thread end to end, from two raw inputs to a shipped changelog, so you can see what each step writes and where.

The folders mirror a real brain. Only the files this thread touches are filled; the rest of the engine (rules, skills, templates) is the one at the repo root.

## 1. Config

The installer interview fills these two files. Every skill reads them first.

- [`company/COMPANY.md`](acme-notes/company/COMPANY.md): people and roles, tools, channels, quarters, write gates
- [`company/product-terms.md`](acme-notes/company/product-terms.md): the real feature names skills must use
- [`personal/PERSONAL.md`](acme-notes/personal/PERSONAL.md): Kestrin, the product lead; act-and-tell mode, zero em dashes

## 2. Two inputs, copied verbatim

Ingest (task type A, the brain's name for filing a new input; terms are explained in [Words used here](../docs/how-it-works.md#words-used-here)) copies each input into `source/` before anything else. Nothing in `source/` is edited after.

- [Customer call, Fernhill Studio](acme-notes/source/interviews/2026-11-03-fernhill-studio.md): offline edits lost, missing from Version history
- [Support thread, Larkspur Tutoring](acme-notes/source/chat/2026-11-05-support-larkspur-sync.md): the same loss at a second account, plus the engineering lead's sizing

What you say: "here's a call transcript", then "here's a support thread".

## 3. What ingest writes

The `discovery` skill turns the call into a digest and routes each point to its one canonical home.

| Output | File | Why it is there |
| --- | --- | --- |
| Call digest | [`voc/calls/2026-11-03-fernhill-studio.md`](acme-notes/knowledge/users/voc/calls/2026-11-03-fernhill-studio.md) | Story, struggles with quotes and timestamps, asks, our read, where each point went |
| Voice-of-customer (VOC) row | [`voc/INDEX.md`](acme-notes/knowledge/users/voc/INDEX.md) | One line per digest |
| Insight | [`insights.md`](acme-notes/knowledge/users/insights.md) | Seen in 2 independent sources, so it is promoted, one named row per source |
| Hypotheses | [`hypotheses/offline-edits.md`](acme-notes/knowledge/users/hypotheses/offline-edits.md) | Value and usability beliefs with a test and a decision trigger; every risk area covered |
| Feature hub | [`features/offline-edits.md`](acme-notes/knowledge/product/features/offline-edits.md) | Links the evidence, decision, hypotheses and PRD |

Things to notice:

- Every claim links its `source/` file
- Quotes are verbatim; inferences are labelled Interpretation
- The unrelated calendar remark in the call is routed to "no change", not dropped silently

## 4. The decision

"Let's decide how to handle collisions" runs task type C (a decision) with [`decisions/_SCHEMA.md`](../decisions/_SCHEMA.md).

- [`decisions/2026-11-06-offline-edits-keep-both.md`](acme-notes/decisions/2026-11-06-offline-edits-keep-both.md): three options, the pick, evidence bullets each ending in a source tag (where the line came from and how sure it is), what is not being done, and what would reverse it
- [`decisions/INDEX.md`](acme-notes/decisions/INDEX.md): its row, added in the same turn

## 5. The PRD and its stress test

"Write a PRD" fills [`core/templates/prd.md`](../core/templates/prd.md). "Stress test this PRD" runs the [`stress`](../core/skills/stress/SKILL.md) skill, type prd.

- [Stress report](acme-notes/drafts/2026-11-09-stress-prd-offline-edits.md): five gaps worst first, the checks that failed with their quotes, each fix as BEFORE and AFTER, the one call asked of Kestrin, and the run log line
- [PRD after the fixes](acme-notes/drafts/2026-11-07-prd-offline-edits.md): general outcome, a specific user story, no open picks, done-lines an engineer can mark pass or fail

## 6. Release notes

The feature ships on 2026-11-18 and the launch post is copied to [`source/`](acme-notes/source/chat/2026-11-18-launch-conflict-copies.md). "Weekly changelog" runs the [`release-notes`](../core/skills/release-notes/SKILL.md) skill.

- [Changelog draft](acme-notes/knowledge/product/release-notes/2026-11-20.md): one new feature, one integration improvement, about 25 words each, written to "you"
- [Review list](acme-notes/knowledge/product/release-notes/2026-11-20-review.md): post link and live date per item, and what was left out (phone, not live yet)

The draft is posted nowhere. Slack is a write gate in COMPANY.md, so sending it needs Kestrin's yes.

- [Launch watch](acme-notes/knowledge/product/launches/offline-edits.md): what the launch should change, copied from the feature file, hypothesis and PRD; evidence lines from the window; checked on 2026-12-16
- [Promises](acme-notes/knowledge/gtm/promises.md): three promises quoted from the Larkspur support reply; one closed on the launch post's quote, one past due, one with no date
- [Accounts](acme-notes/knowledge/gtm/accounts.md): value per account, filled from a pasted CRM export; it weighs the insight in `knowledge/users/insights.md`

## Try it

In a scratch folder, not your real brain (on Windows, write `py -3` for `python3`):

1. Clone a blank copy: `git clone <this repo's URL> acme-demo && cd acme-demo && bash brain/core/scripts/deploy.sh`. It moves the brain to the root of the clone and renames the remote to `upstream`; in PowerShell run it as [`docs/install.md`](../docs/install.md) § Installing says
2. Copy the demo over it: `cp -r examples/acme-notes/. .` (PowerShell: `Copy-Item -Recurse -Force examples\acme-notes\* .`)
3. Build its config: `python3 core/scripts/make_config.py`. It reads the demo's company and personal files into `brain.config.json`, so the checks `ship.py` and the mods run are the demo's; without it, a ship run reports an empty check library
4. Commit it: `git add -A && git commit -m "Acme Notes demo"`
5. Open Claude Code there and run `/load`; it loads that config
6. Ask "what did customers say about offline edits?"; the answer should cite the digest and both `source/` files
7. Ask "stress test drafts/2026-11-07-prd-offline-edits.md"; it should pass

`/load` never asks about or copies anything into `~/.claude` ([`.claude/commands/load.md`](../.claude/commands/load.md)): inside the demo folder its commands and `.claude/skills/` stubs already work. If you ran `core/scripts/install.py` in the demo to use it from other folders, run `python3 core/scripts/uninstall.py` there when you are done, then delete the folder.
