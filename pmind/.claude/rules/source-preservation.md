---
paths:
  - "source/**"
---

## Keep the original first

- An incoming document, call or thread is saved word for word as a new file in `source/<kind>/`, named `YYYY-MM-DD-<slug>.md`, and only then summarized or filed. No shortcut skips this
- Live sources (chat threads, meeting notes, tickets, shared docs, calendar events): COMPANY.md § Source order, the `Live sources:` row. `copy` (default, or no row): as above. `pointer`: fetch them live by id or link, never copy them; the brain keeps the id or link. Two things are still saved word for word to source/ first: a line quoted into knowledge/ or decisions/, since the provenance hook checks quotes there, and a meeting or call that gets a digest, since the hook blocks a digest with no source/ link.
- `source/` files are never edited after creation. The one exception is retargeting a link to an archived draft, link target only.
- Every claim that traces to the artifact links its `source/` file
