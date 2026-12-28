---
description: "Every command and when to run it"
---
# Command list

| Command | When to run it |
| --- | --- |
| [`/load`](./load.md) | Start of a session: load the brain, sync the repo, orient |
| [`/save`](./save.md) | Save what the session produced to its canonical file, then commit |
| [`/catchup`](./catchup.md) | After `/clear` or in a new tab: resume the last session's thread from its handoff note and what changed since |
| [`/new-window`](./new-window.md) | Hand a task to another Claude window: writes the prompt to paste, with goal, files, limits and the push rule |
| [`/deslop`](./deslop.md) | Any de-slop or tighten ask: cut hard, strip the AI voice, lose no fact |
| [`/selftest`](./selftest.md) | Run every self-test; before sharing a copy and after editing a skill or script |
| [`/start`](./start.md) | Set up or refresh the brain by talking: explains it, asks the setup questions, fills the config |
| [`/ingest`](./ingest.md) | Any new input: call, meeting, doc, chat thread or note. Copies it to `source/`, digests it, routes each point |
| [`/prep`](./prep.md) | Ahead of a 1:1, a leadership review or any talk with a colleague: points to raise, questions, what to watch. Reads only |
| [`/brief`](./brief.md) | Each morning, or from /load when PERSONAL.md § Cadence settings says Daily brief: on: what changed, what is due today, what needs a reply, one line each with its link; a draft only, nothing sent |
| [`/review`](./review.md) | Sweep, when the owner asks (PERSONAL.md § Cadence settings sets the due date it reports): stale files and evidence, hypothesis and decision hygiene, cadence, promote and archive candidates, shipped fixes |
| [`/ideate`](./ideate.md) | You have a problem and want ways to solve it, each tied to evidence and held against the strategy |
| [`/hypothesize`](./hypothesize.md) | Open or refresh a feature's hypothesis file, before launch or from post-launch data; or a five-area risk scan that stubs each risk no hypothesis covers (`discovery` § E) |
| [`/gates`](./gates.md) | Show each gate's state (on, off, later); turn one on, off or later |
| [`/connect`](./connect.md) | Connect your work tools one kind at a time (tickets, meeting recorder, session recorder, chat, docs, analytics...), test each read-only, record the picks in COMPANY.md § Work tools |
| [`/tickets`](./tickets.md) | A PRD passed the stress test: split it into issues (epic and stories, project and issues, or labeled issues), shown as a draft, written to the ticket tool only on your yes |
| [`/publish`](./publish.md) | A finished draft (a PRD that passed the stress test, a decision, a post-launch review) as a page in your docs tool (Notion, Confluence, Google Docs), only on your yes; the page link recorded back in the brain |

Skills live in [`../../core/skills/`](../../core/skills/). Lessons for these commands go in the lessons file of the command's Skill rules row (COMPANY.md or PERSONAL.md), else `<brain>/.claude/commands/lessons/<name>.md`, made at the first lesson.

## Shared behaviour

- Each command reads its files first and writes back what changed when it ends
- Every command respects PERSONAL.md § Autonomy setting and COMPANY.md § Write gates
- `/prep` is read-only; run `/ingest` on the notes after the meeting
- Where a skill already holds the steps, the command runs that skill section and adds only the routing around it
- Writes under `knowledge/` and `decisions/` pass the provenance hook ([`../hooks/validate_brain_file.py`](../hooks/validate_brain_file.py)): a title, and a source link or tag on every evidence row
- A path in a command file starts at the brain root, the folder where this repo's `AGENTS.md` sits
