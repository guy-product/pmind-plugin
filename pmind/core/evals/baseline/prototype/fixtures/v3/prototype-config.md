# Prototype config

Read by the `prototype` skill before every build. Design rulings live in [`design/DESIGN-DECISIONS.md`](./design/DESIGN-DECISIONS.md), the design system in [`design/design-system.md`](./design/design-system.md).

## Options

- App copy: no
- Flag per piece: no
- Worktree rounds: no
- Publish: no

## Demo data

- Fake data only, inline in the prototype file
- Fictional company name: Larkspur Home Repair; no real customer, person or account names
- Every id a record points to exists
- Port of an old prototype: keep its fake data; never regenerate it

## Run

- Page checks: headless browser only (Playwright if installed / none); never open a visible browser. None: the owner opens the page and the report says so

## Opening

- Local copy: open the HTML file from drafts/prototypes/
