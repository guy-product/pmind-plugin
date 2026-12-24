---
paths:
  - "knowledge/**/*.md"
  - "decisions/**/*.md"
---

## Links and citations

- Every feature file links to its decisions
- Relative markdown links everywhere, relative to the file holding them; count depth before saving (§ Link depth)
- Cite brain files by section (`strategy.md § Open tensions`), never by line number. Code is `path:line` at a named commit.

## Link depth

| Where the file sits | Depth | Prefix to a top folder |
| --- | --- | --- |
| `knowledge/<file>.md`, `decisions/<file>.md` | 1 | `../<area>/...` |
| `source/<kind>/<file>.md`, `knowledge/<area>/<file>.md` | 2 | `../../<area>/...` |
| `knowledge/<area>/<sub>/<file>.md` | 3 | `../../../<area>/...` |

- Example: `knowledge/market/competitors/acme.md` to `decisions/x.md` is `../../../decisions/x.md`
- Example: `knowledge/strategy.md` to `knowledge/metrics/INDEX.md` is `./metrics/INDEX.md`
