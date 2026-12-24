# Design system

Where the company's design system lives. Prototypes build only from what this file points to. Rulings on how to use it live in [`DESIGN-DECISIONS.md`](./DESIGN-DECISIONS.md).

Fill every `<...>` field; `none` when it does not exist. The brain only reads these paths unless COMPANY.md § Write gates says otherwise.

## Where it lives

| What | Where | Notes |
| --- | --- | --- |
| Repo | <path or URL, default branch> | read the default branch on the remote; name the commit |
| Tokens file | <path, e.g. src/theme/tokens.ts> | colour, spacing, type, radius |
| Component library | <path or package name> | the components a prototype may use |
| Docs page | <URL, or an in-app route such as /design-system> | where new pieces get added |
| Design files | <design tool link / none> | |
| Icons | <path or package / none> | |

## What a prototype may use

- Components: everything exported from the component library above
- Colours, spacing, type: tokens from the tokens file only
- Not allowed: hardcoded hex colours, font sizes or pixel spacing; any new UI library
- A single HTML prototype (app copy off): declare the tokens once as CSS variables in a `:root` block at the top; every style below it uses those variables

## Adding a new piece

- Build it from existing components and tokens
- Add it to the docs page in the same round
- One docs entry per new piece: a live example and one usage line
- Skip pieces the docs page already has
- List what was added in the round report
- Tool or script that syncs the docs page: <name and path / none>

## Check a build against it

- Grep the changed files for hardcoded colours: `grep -rnE '#[0-9a-fA-F]{3,8}\b|rgb\(' <changed files>`; in a single HTML file, only the lines below the `:root` token block
- Grep for imports outside the component library: <pattern / none>
- Any hit is listed in the report with the reason it could not use a token
