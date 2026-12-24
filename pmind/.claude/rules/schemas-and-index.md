---
paths:
  - "decisions/**"
  - "knowledge/**/INDEX.md"
  - "knowledge/users/insights.md"
  - "knowledge/product/features/**"
---

## Format files

- An area's `_SCHEMA.md` decides which fields a file needs, how it tags sources and how it links
- Before editing a decision or feature file, load its `_SCHEMA.md` if it is not in context
- Other formats: competitors [`template.md`](../../core/skills/competitors/template.md), insights the [`insights.md`](../../knowledge/users/insights.md) header and [`memory-promotion.md`](../../core/rules/memory-promotion.md), lessons [`_learn.md`](../../core/skills/_learn.md) § Lesson file header, stress checks one checks file per type in [`stress`](../../core/skills/stress/SKILL.md), source files [`source/README.md`](../../source/README.md)

## INDEX upkeep, hard rule

- A new file under `decisions/` or a `knowledge/<area>/` with an INDEX: update that INDEX in the same turn. A file with no INDEX row is half saved.
- On a status change, update the INDEX row, not only the file body
