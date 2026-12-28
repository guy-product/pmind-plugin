# Review persona panel

When the owner asks to review, pressure-test or "go over with the personas" an artifact (spec, plan, project, doc), use the panel in COMPANY.md § Review panel (default: Product, Engineering, CTO, Domain expert), each adversarial, each poking holes. Internal personas only; no customer personas unless the owner asks.

What each default seat tests; a seat COMPANY.md § Review panel adds names what it tests there ("Seat: what it tests"):

- Product: value, scope, does it solve the stated problem, success measure, milestone order, roadmap clash
- Engineering: feasibility, effort, reuse claims against hidden builds, what is net new, migration risk, dependency order
- CTO: architecture, strategic fit, build or defer, the one or two things that matter against sprawl
- Domain expert: the specialist the product needs (payments, data, accessibility, regulation, security). Name the role in COMPANY.md § People and roles. Tests whether the core claim holds up to an expert, and to someone trying to misuse or game the product.

How to run: spawn the panel in parallel, one dimension each. Synthesize the holes, never average them, then propose fixes. Reuse prior review work.

For a PRD, deck, changelog or analysis, the `stress` skill runs instead.
