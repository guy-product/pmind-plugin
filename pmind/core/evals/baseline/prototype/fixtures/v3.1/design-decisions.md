# Design decisions

The one home for the company's design rulings. Every prototype reads this file before it builds; the `prototype` skill adds each new ruling here the same turn it is made.

One ruling per table row, with its date, who decided and a source. A ruling with no source is not a ruling yet.

## How a ruling gets here

- The owner or the design lead states a design rule
- Copy their words verbatim to `source/` first, then add one row under its area
- A ruling that replaces an older one: move the old row to § Rejected with the date

## Look and tokens

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| Design system components and tokens only; a single HTML prototype declares the tokens once as CSS variables at the top | 2026-01-10 | design lead | `company/design/design-system.md` |

## Page layout

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| A change to an existing view keeps its look | 2026-01-10 | design lead | `company/design/design-system.md` |

## Tables and lists

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| Cutting a column means hide it by default; it stays in the Columns panel | 2026-01-10 | design lead | `source/design/2026-01-10-tables.md` |
| A status is a chip that holds its text, never colour alone | 2026-02-02 | design lead | `source/design/2026-02-02-status.md` |
| In a before and after prototype, After shows each change in the row itself: the old value struck through, the new value highlighted, and a label naming the change. Before carries no change marks: it looks like the page does today | 2026-03-02 | design lead | `source/design/2026-03-02-before-after.md` |
| The full detail of a row opens in a drawer, never above the list | 2026-03-02 | design lead | `source/design/2026-03-02-before-after.md` |

## Names and labels

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |
| Page, column and field names come from the product terms file; never invent one | 2026-01-10 | design lead | `company/product-terms.md` |

## Scales and states

| Ruling | Date | Who | Source |
| --- | --- | --- | --- |

## Rejected

| Ruling | Date rejected | Who | Why, their words |
| --- | --- | --- | --- |
