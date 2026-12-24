# Design system

Where the company's design system lives. Prototypes build only from what this file lists. Rulings on how to use it live in [`DESIGN-DECISIONS.md`](./DESIGN-DECISIONS.md).

## Tokens

| Token | Value |
| --- | --- |
| --q-bg | #FFFFFF |
| --q-surface | #F5F6F8 |
| --q-border | #D9DDE3 |
| --q-text | #1B2330 |
| --q-muted | #5C6676 |
| --q-primary | #2F5BEA |
| --q-primary-text | #FFFFFF |
| --q-success | #1E7F52 |
| --q-warning | #A86500 |
| --q-danger | #B42318 |
| --q-highlight | #FFF3BF |
| --q-space-1 | 4px |
| --q-space-2 | 8px |
| --q-space-3 | 16px |
| --q-space-4 | 24px |
| --q-radius | 6px |
| --q-font | system-ui, -apple-system, "Segoe UI", sans-serif |
| --q-font-size | 14px |
| --q-font-size-title | 20px |

## Components

- Button: `.q-btn` (secondary) and `.q-btn.q-btn--primary`; padding var(--q-space-2) var(--q-space-3), radius var(--q-radius)
- Chip: `.q-chip` with a modifier per state (`--success`, `--warning`, `--danger`, `--neutral`); always holds its text
- Table: `.q-table`, header row on var(--q-surface)
- Tabs: `.q-tabs`, the active tab underlined in var(--q-primary)
- Segmented toggle: `.q-toggle`, for modes on one page
- Drawer: `.q-drawer`, opens from the right over the page, 400px wide
- Empty state: `.q-empty`, a line of text and an optional button

## What a prototype may use

- Components above, colours, spacing and type from the tokens only
- Not allowed: hardcoded hex colours, font sizes or pixel spacing below the `:root` block; any UI library or outside file
- A single HTML prototype declares the tokens once as CSS variables in a `:root` block at the top; every style below uses those variables

## Check a build against it

- `grep -nE '#[0-9a-fA-F]{3,8}\b|rgb\(' <file>` below the `:root` block: every hit needs a reason
