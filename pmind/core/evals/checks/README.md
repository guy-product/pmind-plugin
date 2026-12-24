# Check evals: frozen labeled sets

Do the checks catch what they should, with few false hits? Each set here is frozen: a fix changes the check, never the set. A new label or a new item goes in a new versioned file with a line in § Versions saying why.

The working brain this engine comes from scores its checks on sets built from its owner's own sessions. Those sets are personal and do not ship. This copy ships the scorers and one small made-up set; build your own sets from your sessions in the same format.

## Sets

| File | What | Items | Built |
| --- | --- | --- | --- |
| `rows.made-up.v2.jsonl` | made-up lines for the placeholder, exclamation, em-dash, ai-voice, bullet-words and joined-bullet rows of company/checks.json, one label per check id | 26 | 2026-12-22 |
| `rows.made-up.v1.jsonl` | the first set, kept to compare against | 26 | 2026-12-17 |

### rows.made-up.v2.jsonl

- Fields: `id`, `key` (line hash), `origin`, `task`, `ctx` (`reply` runs the reply tier; `draft` runs ship, plus send when `send`), `kind` (ship kind, for kind files and a row's `kinds`), `in_fence`, `line`, `label` (1 breaks the rule), `why`, `by`, `made_up`.
- Score: `py -3 core/evals/checks/score_rows.py --config <brain.config.json> [--show N]`.
- Limits: every item is made up, so the numbers say whether the rows catch the clear cases, not how they do on real text.

### Your own sets

`core/scripts/share_copy.py` leaves your sets out of a shared copy: every `.jsonl` here without `.made-up.` in its name.

- `score_rows.py --set <jsonl>`: lines from your own assistant text, in the fields above.
- `node core/evals/checks/score_corrections.mjs --gold <jsonl> [--detector <correction.ts>] [--show train|test]`: your typed messages, one per line with `id`, `text` and `label` (correction, rule or other). Every 3rd line is held out as test; tune on train only.
- Rules plus model judge: `py -3 core/scripts/correction_judge.py score --gold <jsonl> --out DIR [--part train|test|all]` sends only the messages the rules are unsure of to Opus, 20 per call, and reports precision, recall and F1 of the rules alone and of rules plus judge.
- `node core/evals/checks/score_opens.mjs --set <jsonl> [--browser <name>] [--show]`: tool calls that may open a page, with `key`, `tool`, `input`, `prompt` (your latest typed message) and `label` (1 = an open your opening rule forbids). `--browser` is your `checks.open-unasked.browser`, if you set one.

## Versions

- v2, 2026-12-22: made-up rows set, the five ai-voice lines replaced. v1 labeled banlist words (robust, pivotal, leverage) as ai-voice, but the shipped ai-voice row matches only chatbot phrases, so its recall was 0 with the row working and with it broken. The other 21 lines are v1's.
- v1, 2026-12-17: made-up rows set, taken from the working brain's v1 freeze (its made-up items for the rows above).
