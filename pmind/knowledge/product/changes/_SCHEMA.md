# Product map and change file formats

Written by the `product-map` skill from the code. Every line ends with its source tag, `[src: code, <path>:<line>, <commit>]`. `core/scripts/code_changes.py check <file> --repo <repo>` tests the tags.

## The map

`knowledge/product/product-map.md`, one file, always today's product; git holds the older versions.

```markdown
# Product map

- Repo: <name>, <branch>
- Read at: <commit>, YYYY-MM-DD
- Not read: <areas, or none>

## <Area, as the navigation names it>

- <What a user can do, in their words>. For: everyone | <plan, role or flag>. [src: code, <path>:<line>, <commit>]

## Does not do

- <What it does not do>: <the rule that blocks it> [src: code, <path>:<line>, <commit>]
- <What it does not do>: no match for "<term>", "<term>" at <commit>

## Terms to confirm

- <a capability with no name in the product terms file>
```

## A change file

`YYYY-MM-DD.md` for a day's read, `YYYY-MM-DD-week.md` for a week, dated by its last day. A section with nothing in it is left out.

```markdown
# Product changes, <YYYY-MM-DD, or start to end>

- Code: <repo>, <base commit>..<end commit>, <N> merges

## What users can see

- New | Changed | Removed | Opened up: <before, then after, in a user's words>. For: <who gets it>. [src: code, <path>:<line>, <commit>]

## Merged, not open yet

- <what it will do, and the flag, plan or environment check in front of it> [src: code, <path>:<line>, <commit>]

## Undone

- <added and taken out inside the window>

## Behind the scenes

<one line: refactors, tests, tooling, dependencies>
```
