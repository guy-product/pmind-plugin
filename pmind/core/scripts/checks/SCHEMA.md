# checks.json schema

The check library's one data format. Pattern rows live here as data, never as code. Read by `core/scripts/checks/lib.py` (Python: ship.py, export.py) and `core/mods/shared/checks.ts` (hooks: gate, reply-check). Both give the same hits on the same input; `core/scripts/checks/parity.py` proves it.

## Files in this folder

| File | Written by | Holds |
| --- | --- | --- |
| `<company layer>/checks.json` | by hand | the company's rows |
| `<person layer>/checks.json` | by hand | the person's rows |
| `checks.json` next to `brain.config.json` | `core/scripts/checks/export.py`, which `make_config.py` runs too | both layers merged, each row's rule resolved |

- Layers come from `brain.config.json` `layers` (`company`, `personal` by default), relative to `brainRoot`
- One id may have several rows, each with its own `group`; an id and group in both layers fails export
- Every row of one id shares its rule: the fire log and `checks.<id>.rule` key on the id
- `export.py --check` exits 1 when the merged file is stale or a rule does not resolve
- The merged file adds `layer` and `ruleFrom` (`config`, `row` or `none`) to each row

## Layer file

```json
{ "version": 1, "checks": [ <row>, ... ] }
```

## Row

| Field | Required | Type | Meaning |
| --- | --- | --- | --- |
| `id` | yes | string, lower-kebab | the check id; the fire log's `check` |
| `group` | no | string | tells rows of one id apart; `""` in the hit when absent |
| `tiers` | yes | object | where the check runs and its answer there (below) |
| `match` | yes | `pattern`, `words`, `absent`, `logic` or `code` | how it matches (below) |
| `patterns` | pattern, absent | [regex] | any one matching a line is a hit |
| `words` | words | [string] | literal words or phrases, matched whole-word, case-blind |
| `configWords` | no | dotted key | more words from brain.config.json at run time: `testAccounts.id` is every `id` in the `testAccounts` list |
| `logic` | logic | string | a function name in `LOGIC` (below) |
| `params` | no | object | arguments for the logic function |
| `in` | code | string | the mod or script whose code runs the check |
| `flags` | no | string | `i` case-blind, `u` for a pattern with characters outside the BMP; nothing else |
| `scope` | no | `prose` (default), `text`, `nocode`, `plain`, `bullets` | which lines are read (below) |
| `unlessLine` | no | regex | a line matching it is blanked |
| `whenPrompt` | no | regex | the check runs only when a line of the owner's prompt matches |
| `unlessPrompt` | no | regex | the check is off when a line of the owner's prompt matches |
| `whenTool` | no | regex | runs only when a tool called this turn matches by name |
| `unlessTool` | no | regex | off when a tool called this turn matches by name |
| `kinds` | no | [string] | ship tier only: the row runs only on drafts of these ship.py kinds (`post`, `ticket`, `deck`, `changelog`, `page`); the hook readers ignore it |
| `minWords` | no | int | runs only when the scoped text has more words than this |
| `whenConfig` | no | {dotted key: [string]} | runs only when each brain.config.json value named (lower-cased; a bool reads `true` or `false`) is one of the listed values; a missing value never matches. The em dash rows use `writing.emDashes` |
| `unlessConfig` | no | {dotted key: [string]} | off when a brain.config.json value named is one of the listed values; a missing value never matches, so the row runs. The emoji row uses `writing.emoji` |
| `message` | yes | string | the note shown; `{match}` is replaced by the matched text |
| `rule` | yes | string or null | `<file> § <section>`, brain-relative, the rule's home (below) |
| `noHome` | when `rule` is null | string | why no rules section holds it; the row goes on the no-home list |
| `source` | yes | string | where the check came from: a live file and function, or a person's words with the date |

Other keys (`about`, `version`) are ignored.

## Tiers

`tiers` maps a place to an answer. A check with no entry for a place does not run there.

| Place | Who reads it | Answers |
| --- | --- | --- |
| `reply` | reply-check on Stop | `block`, `warn` |
| `ask` | reply-check before AskUserQuestion | `warn` |
| `ship` | ship.py | `block` (ship fails), `warn`, `report` (shown, never fails) |
| `send` | gate's send door, PreToolUse | `block` (deny), `ask`, `warn` |

Fire log answers (`core/mods/shared/fires.ts`): `block`, `ask` and `warn` log as themselves, `report` logs as `allow` (`fireAnswer`).

## Match

- `pattern`: each regex runs on each scoped line; the first pattern that matches a line gives one hit
- `words`: each word becomes `(?<![A-Za-z0-9])<escaped word>(?![A-Za-z0-9])`, case-blind, then runs as `pattern`
- `absent`: one hit, line 0, when no pattern matches any scoped line
- `logic`: the named function runs on the scoped lines with `params`; it returns hits
- `code`: the readers skip it; the mod or script in `in` runs it and takes its tier, message and rule from the row

Regex dialect, the subset Python `re` and JS `RegExp` read the same way:
- No named groups, global inline flags such as `(?i)`, `\A`, `\Z`, `\U` escapes, `\p{...}`, atomic or possessive groups
- Scoped modifiers `(?-i:...)` and `(?i:...)` are fine (Python 3.6+, Node 23+)
- Lookbehind only of fixed width; an alternation of fixed-width lookbehinds is fine
- Python compiles with `re.ASCII`; JS with no `g` flag, so `\w`, `\b`, `\d` are ASCII in both
- Each line is matched alone: no pattern spans lines
- `\s` and `\S` differ on non-ASCII spaces (JS matches U+00A0, Python does not): parity on real text has found none so far; write `[ \t]` where it matters

## Scope

The text is split on `\n`. Line numbers count from 1 in the original text: removed lines are blanked, never dropped.

| Scope | Lines read |
| --- | --- |
| `text` | every line |
| `nocode` | minus fenced code blocks (```` ``` ```` or `~~~`, fence lines included; an unclosed fence runs to the end) and inline code spans (each replaced by one space) |
| `prose` | `nocode`, minus lines starting with `>` |
| `plain` | `prose`, with quoted spans replaced by one space: straight or curly double quotes, and `'...'` opened after a space or `(` |
| `bullets` | `prose` lines that start with `-`, `*`, `+`, `•`, `◦`, `1.` or `1)` after optional spaces |

- `unlessLine` blanks the lines it matches, before the match and before `minWords`
- `minWords` counts runs of characters other than space, tab, CR, LF, FF and VT
- `whenPrompt` and `unlessPrompt` read the prompt's `nocode` lines; with no prompt, a `whenPrompt` row does not run and an `unlessPrompt` row does
- `whenTool` and `unlessTool` match the names of this turn's tool calls one by one

## Logic

Functions both readers hold, same name, same hits:

| Name | Params | Hit when |
| --- | --- | --- |
| `bulletWords` | `ceiling` (int; default config `writing.bulletCeiling`, else 40; 0 is off) | a bullet, marker cut, has more words than the ceiling; match is `<n> words` |

Receipts are not a check row; both readers expose the lookup:
- A receipt is `<receiptsDir>/<sha256 of the file's UTF-8 bytes, lower hex>.json`, written by ship.py
- `{ "sha": ..., "file": "<brain-relative path>", "kind": ..., "at": "<ISO time>", "checks": { "<id>": "<answer>" } }`
- `receipt_for` and `receiptFor` return it when its `sha` matches the name, else nothing
- ship.py prunes receipts older than 30 days, and removes its own receipt of a text a later run blocks; the readers never delete

## Rule

- The rule's home comes from config `checks.<id>.rule` (make_config.py, from each rules file's `checks:` front matter)
- The row's own `rule` is the planned home: export.py writes the config value when there is one, else the row's
- export.py `--check` fails when either value names a missing file or heading (read as make_config.py `heading_body` and check_cites.py `section_ok` read them); a section that is no heading still resolves as a table row's first cell in a markdown file, or as text anywhere in a code file (make_config.py `section_anchor`), or when they name different files, or the config section is not the start of the row's
- `export.py --homes` prints the `checks:` front matter line each rules file needs, so make_config reads the same home; each item is quoted, so a comma in a section stays in it
- A check whose home section does not exist has `rule: null` and a `noHome` reason, and goes on `export.py --no-home`, the list for the owner; it is never given an invented home

## Hit

Both readers return hits in row order, then line order:

```json
{ "id": "em-dash", "group": "reply", "place": "reply", "answer": "block", "line": 3, "match": "...", "message": "...", "rule": "<file> § <section>" }
```

- `match` is cut to 80 characters
- `line` is 0 for `absent` hits

## Reader names

| Python `core/scripts/checks/lib.py` | TS `core/mods/shared/checks.ts` |
| --- | --- |
| `load_checks(path)` | `loadChecks($, loaded)`: reads `checks.json` in `loaded.dir`; `[]` when missing or bad |
| `parse_rows(data)` | `parseRows(data)` |
| `checks_for(rows, place)` | `checksFor(rows, place)` |
| `run_checks(rows, text, place, prompt=None, tools=(), config=None)` | `runChecks(rows, text, { place, prompt, tools, config })` |
| `scoped_lines(text, scope)` | `scopedLines(text, scope)` |
| `rule_of(row, config)` | `ruleOf(row, config)` |
| `receipt_for(receipts_dir, sha)` | `receiptFor($, receiptsDir, sha)`: `receiptsDir` already expanded; `sha256Hex(text)` gives the key |
| `fire_answer(answer)` | `fireAnswer(answer)` |
