# Everyday flows

What to say, and what runs. Terms such as task type: [the overview](./how-it-works.md) § Words used here.

| You say | What runs |
| --- | --- |
| "load the brain", `/load` | Load, sync with your private `origin`, check `upstream` for a new version, due reads, orientation |
| "save", `/save` | Route to canonical files, done log, commit |
| "carry on", "where were we", `/catchup` | The newest handoff note, then what changed since it |
| "tighten this", "deslop", `/deslop` | Six-stage cut (stages 0 to 5) with fact check and fresh review |
| "set up my brain", `/start` | Explains the brain, asks the setup questions, fills the config |
| "connect my tools", `/connect` | Asks which tools you use, one kind at a time, into COMPANY.md § Work tools |
| "morning brief", "what did I miss", `/brief` | Daily brief draft in `drafts/`: what changed, what is due today, what needs a reply; nothing sent. From `/load` once a day when PERSONAL.md § Cadence settings says `Daily brief: on` |
| "gates", `/gates` | Each gate's state; turn one on, off or later |
| "here's a call transcript", "ingest this", `/ingest` | Copy to `source/`, digest, route each point (task type A) |
| "prep my 1:1 with X", `/prep` | What to raise, ask and watch for; read-only |
| "weekly review", `/review` | Ten-check sweep (stale files and evidence, hypothesis and decision hygiene, cadence, promote and archive candidates, promises due or done, launch watches due, old drafts, fixes already shipped), dated report in `drafts/`, safe fixes |
| "ideas for X", `/ideate` | Solution directions traced to evidence, checked against strategy |
| "risk scan", "what could kill this" | Five-area scan, stubs for uncovered risks (`/hypothesize`, risk scan mode) |
| "hypothesize", "why did X drop", `/hypothesize` | Open or refresh the hypothesis file (`discovery` skill § E) |
| "walk me through the case for X" | Synthesis from what is ingested (task type B) |
| "let's decide X", "log the decision" | Decision record from `decisions/_SCHEMA.md`, sign-off asked (`prioritize` skill § B) |
| "plan this objective" | Discovery plan in six blocks (`metrics` skill § B) |
| "break the PRD into tickets", `/tickets` | Issues split from a PRD that passed the stress test, shown as a draft, written to the ticket tool only on your yes |
| "publish the PRD", "put it in Notion", `/publish` | A finished draft as a page in your docs tool, only on your yes; the page link recorded back in the brain |
| "stress test this PRD / deck / changelog / analysis" | `stress` skill, matching checks file |
| "fix the holes" | `stress` skill, step 7 |
| "draft a post" | `slack-post` skill |
| "draft my weekly update", "status update" | `slack-post` skill § Weekly update: shipped, in progress, blocked, asks; a draft, sent only on your yes |
| "what's open" | `whats-open` skill |
| An item with no clear home | Parked, then "Want me to ask?" at the end: [`../core/rules/unclear-items.md`](../core/rules/unclear-items.md) |
| "what can our product do", "can it do X" | `product-map` skill: the map in `knowledge/product/product-map.md`, each line cited to the code |
| "what changed in the product today / this week" | `product-map` skill § C: a file in `knowledge/product/changes/`, read from the merged code |
| "weekly changelog" | `release-notes` skill, then `stress` type changelog |
| "add competitor X", "competitor gaps" | `competitors` skill |
| "take notes" | `notes` skill |
| "write a PRD / kickoff / meeting summary" | The matching file in `core/templates/` |
| "go over this with the personas" | [`../core/rules/review-persona-panel.md`](../core/rules/review-persona-panel.md) |
| "deep research on X" | [`../core/templates/deep-research.md`](../core/templates/deep-research.md) |
| "prep the interview", "synthesize the calls" | `discovery` skill: interviews, hypotheses, opportunity tree |
| "define a KPI", "run an experiment" | `metrics` skill: KPIs, discovery plans, experiments, past KPI work |
| "prioritize", "rank these" | `prioritize` skill: ranking and decision records |
| "strategy check", "are we drifting" | `strategy-check` skill |
| "build / review the roadmap" | `roadmap` skill |
| "audit the brain" | `brain-audit` skill |
| "pull the numbers" | `data-pull` skill |
| "build a prototype" | `prototype` skill: spec, round, live check, then [`../core/templates/prototype-handoff.md`](../core/templates/prototype-handoff.md) |
| "run the tests", `/selftest` | `core/scripts/selftest.sh`: one pass/fail table |
| "schedule a job" | [`../core/scripts/jobs/README.md`](../core/scripts/jobs/README.md) |

## A week

- Once: after the clone and `deploy.sh` ([`install.md`](./install.md)), `core/scripts/start.py` asks the setup questions; `/start` reruns them, `/connect` names your tools
- Every session: `/load`, work, `/save`
- Each new call, meeting or doc: `/ingest`; before a stakeholder talk: `/prep`
- At `/load`, if set in PERSONAL.md § Cadence settings: each due row of [`../knowledge/org/recurring-reads.md`](../knowledge/org/recurring-reads.md) (chat mentions, meeting ingest, open-items check, product changes, release notes, competitor refresh)
- Weekly, or as PERSONAL.md § Cadence settings say: `/review`
- Before any ticket-tool push: `stress`
- Before anything leaves the chat: `/deslop` and the meta scan
- Before quarter planning: `strategy-check`, then a `roadmap` build
- Quarterly: skill audit for skills with new lessons ([`../core/skills/_learn.md`](../core/skills/_learn.md) § Skill audit)
- On request: `brain-audit`
- Every write under `knowledge/` or `decisions/`: the provenance hook checks the title and evidence tags ([`../.claude/hooks/validate_brain_file.py`](../.claude/hooks/validate_brain_file.py))
- Keeping the brain small over time: [`system-evolution.md`](./system-evolution.md)
- Sharing a copy: share a fresh copy from `core/scripts/share_copy.py`, never this folder ([`install.md`](./install.md) § Tests and selftest)
- Changing the shared files to send back upstream: work in a separate clone that holds no company data. The `engleaks` step of `bash core/scripts/selftest.sh` fails on any name from a private term list in a file outside `archive/`. It reads the list from `local/leak-terms.txt` (git ignores `local/`) or from the brain the `PM_BRAIN` folder names; with neither it skips. Never write the terms into a tracked file
