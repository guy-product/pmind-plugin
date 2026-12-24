# Templates

Starting shapes for recurring artifacts. A filled copy goes where the artifact lives (ticket tool, chat, `drafts/`); the template stays here. A real example the owner sent beats the template: save it next to the template as `<name>-example.md`.

| Template | Use |
| --- | --- |
| [prd.md](./prd.md) | Project requirements, checked by the `stress` skill, type prd |
| [issue.md](./issue.md) | One issue split from a PRD by `/tickets` |
| [kickoff-brief.md](./kickoff-brief.md) | Chat post before a kickoff; `/tickets` offers it when no kickoff exists |
| [kickoff.md](./kickoff.md) | Ticket-tool status update at kickoff |
| [post-launch-review.md](./post-launch-review.md) | Review posted about 30 days after launch |
| [product-update.md](./product-update.md) | One launch: post, customer note, in-product note |
| [quarter-outcomes.md](./quarter-outcomes.md) | Outcomes set at quarter planning; `metrics` skill § D |
| [quarter-retro.md](./quarter-retro.md) | Outcomes checked at quarter end; `metrics` skill § D |
| [meeting-post.md](./meeting-post.md) | Summary posted in chat after a meeting; the brain's own digest shape is `knowledge/org/meetings/README.md` |
| [design-handover.md](./design-handover.md) | What design gets with a project |
| [prototype-handoff.md](./prototype-handoff.md) | Spec, prototype and tasks for the building team, from the `prototype` skill |
| [one-on-one.md](./one-on-one.md) | 1:1 agenda, sent a day ahead |
| [stakeholder.md](./stakeholder.md) | One file per stakeholder; read before a 1:1, buy-in meeting or roadmap share |
| [roadmap.md](./roadmap.md) | Themes over features across Now, Next, Later; built and scored by the `roadmap` skill |
| [deep-research.md](./deep-research.md) | Long autonomous research run |
| [interview-guide.md](./interview-guide.md) | Customer or user interview, plus the call digest shape; `discovery` skill |
| [personas.md](./personas.md) | Personas, copy to `knowledge/users/personas.md` once one has sourced behavior |
| [segments.md](./segments.md) | Segments, observable groups with a definition and a sized pull |
| [discovery-plan.md](./discovery-plan.md) | Six-block plan for a new objective; `metrics` skill § B |
| [kpi-definition.md](./kpi-definition.md) | One KPI: question, formula, source, exclusions, owner, lock, review; `metrics` skill § A |
| [experiment.md](./experiment.md) | Hypothesis, success metric, guardrails and readout; feeds post-launch-review.md |
| [agent-lines.md](./agent-lines.md) | Starter lines every subagent gets: name it in PERSONAL.md § Agents, Agent lines file (default none) |
| [kinds/](./kinds/) | One file per outgoing kind (post, ticket, deck, changelog, page) read by `core/scripts/ship.py`: front matter sets dest, floor, review, stress and checks off; a layer's `kinds/<kind>.md` overrides it |
