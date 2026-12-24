# Design decisions

The one home for the company's design rulings. Every prototype reads this file before it builds; the `prototype` skill adds each new ruling here the same turn it is made. Other files link here and never keep their own copy.

One ruling per table row, with its date, who decided and a source (file, ticket, message or meeting). A ruling with no source is not a ruling yet: ask, then add it.

## How a ruling gets here

- The owner or the design lead in COMPANY.md § People and roles states a design rule
- Copy their words verbatim to `source/` first, then add one row under its area
- A ruling that replaces an older one: move the old row to § Rejected with the date
- A ruling that contradicts a row here: ask the owner once; never keep both
- Engine default rows are a starting point; the owner keeps, edits or rejects each one

## Source of truth

- Tokens and components: [`design-system.md`](./design-system.md); prototypes use only what it lists
- Product names on screens: the product terms file in [`../COMPANY.md`](../COMPANY.md) § Company
- Prototype setup (repo, flags, publish, demo data): [`../prototype.md`](../prototype.md)

## Look and tokens

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| Design system components and tokens only: no hardcoded colours, font sizes or spacing, no new UI library. A single HTML prototype declares the tokens once as CSS variables at the top and uses only those | 2026-11-21 | engine default | `core/skills/prototype/SKILL.md` |
| A new piece is built from design system parts; in an app copy build it is added to the design system docs that round | 2026-11-21 | engine default | `core/skills/prototype/SKILL.md` |
| <ruling> | <YYYY-MM-DD> | <who> | <source> |

## Page layout

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| A change to an existing view keeps its look: flag on and off look the same at a glance | 2026-11-21 | engine default | `core/skills/prototype/SKILL.md` |
| Extra views meant to be shown together go in the page's top row, not a second tab row | 2026-11-21 | engine default | `core/skills/prototype/SKILL.md` |
| A new list page copies the layout of <the closest existing list page> | <YYYY-MM-DD> | <who> | <source> |
| <ruling> | <YYYY-MM-DD> | <who> | <source> |

## Tables and lists

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| Cutting a column means hide it by default; it stays in the columns panel | 2026-11-21 | engine default | `core/skills/prototype/SKILL.md` |
| Remove a column only when its data is wrong on nearly every row or copies another column | 2026-11-21 | engine default | `core/skills/prototype/SKILL.md` |
| <ruling> | <YYYY-MM-DD> | <who> | <source> |

## Names and labels

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| Page, column, tile and field names come from the product terms file; never invent one | 2026-11-21 | engine default | `AGENTS.md` § Output style |
| <title pattern, e.g. "Booking History"> | <YYYY-MM-DD> | <who> | <source> |

## Scales and states

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| <score scale and bands, e.g. 1 to 5 stars, whole numbers, what each star means> | <YYYY-MM-DD> | <who> | <source> |
| <empty, loading and error states> | <YYYY-MM-DD> | <who> | <source> |

## Copying another product

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| A page like a competitor's copies its layout, sections, order and density; only the look changes | 2026-11-21 | engine default | `core/skills/prototype/SKILL.md` |
| The reference is the competitor's real page or its screenshots, never an older page inspired by it | 2026-11-21 | engine default | `core/skills/prototype/SKILL.md` |

## Rejected

Rulings the owner turned down or replaced. They stay so nobody proposes them again.

| Ruling | Date rejected | Who | Why, their words |
| --- | --- | --- | --- |
| <ruling> | <YYYY-MM-DD> | <who> | <why> |
