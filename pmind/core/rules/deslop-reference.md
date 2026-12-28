# /deslop reference: the parts a pass reads only when they apply

[`/deslop`](../../.claude/commands/deslop.md) points here by heading. Read a section when its case comes up, not before.

## Fat pass

§ Tightening strength `Fat pass:` row: `show the list first` (default) shows cut or keep for each line before cutting; `cut and name` cuts and names the lines cut. Lines the owner wrote need their yes either way.

## Named cut

An ask that names its cut ("cut the filler", "fix the tone", "just the opener") is that cut only: no budget, rewrite or new form; working lines stay, bold lead-ins and closers too; each cut is a whole phrase (no stray adjective left). Filler: what the reader already has (a number a chart, table or earlier line shows), a trend or aside that does not change the point, a repeat. Verify with `--floor 0 --reason "named cut: <the ask>"` and `--allow-drop` per number cut.

## The owner's own text

Editing the owner's own document: (1) list and count their stock phrases and reuse them where one does the job; (2) match their formatting exactly (bold labels, bullet form, closers); (3) measure each change against their original, not an outside spec; (4) lines they did not ask to change stay; spec-driven findings go to them as options.

## 4a. Section only

Frozen text (owner lines, a live ticket's before block, a finished section) drags a good cut under the floor, since verify measures the whole file. Floor on the section, fact check on the file:

```bash
B=$(basename <file>); H="## <exact heading of the section that may change>"
section(){ awk -v h="$H" '{l=$0;sub(/\r$/,"",l)} l==h{on=1;print;next} on&&/^##? /{on=0} on' "$1"; }
section /tmp/deslop-before-$B > /tmp/deslop-section-before-$B
section <file> > /tmp/deslop-section-after-$B
python3 <brain>/core/scripts/deslop_facts.py verify /tmp/deslop-section-before-$B /tmp/deslop-section-after-$B
python3 <brain>/core/scripts/deslop_facts.py verify /tmp/deslop-before-$B <file> --floor 0 --reason "only $H may change; section cut <N>%"
```

The section call must exit 0; its percent goes in `--reason` and the reply. One section call per changed section. Never `--floor 0` without a passing section call, except chat or ticket text.

## 4b. Run by a subagent, or a skill on its own output

When a pass runs (AGENTS.md § De-slop; on feature or marketing copy it is always the full one): stages 1 to 5 on every `drafts/` file the run wrote. The report ends with one line per file: path, sha256 of its final bytes, the verifier's `words before -> after`, and `CLEAN`, the rejects left, or "review skipped: under the short-text limit". No line, not done. A subagent that cannot spawn the stage 5 reviewer says so there, and the main session runs stage 5 before showing or committing the file.

## 5. The reviewer prompt

Spawn an `audit` agent on the `Fresh review model:` row's model (default: any model but the writer's), given only the final text, `<brain>/core/rules/writing.md` § De-slop, the banlist, `<brain>/personal/voice-examples.md` and the voice profile's path if any. No drafting history.

```text
Read <brain>/AGENTS.md, section "De-slop, the banlist". Then review the text below against it.
Read <brain>/personal/voice-examples.md and the voice profile, if one is named. For each line, ask: does it sound like the owner wrote it? Flag each line that does not, with the exact quote and a few words on why.
Only flag. Never write replacement text. No praise.
For each problem return: the exact quote, and the rule it breaks.
Flag any fact, number, name or example that looks invented or unsourced.
Flag any line any company could have written, with nothing specific to this case.
Flag filler: would anything be lost if this line were deleted?
If nothing breaks a rule, return exactly: CLEAN

<the final text>
```

- Fix every flag yourself; the reviewer's words never go in. A flag on a sourced fact, an owner line, or an earlier round's fix is a reject
- After fixes: rerun stages 1 to 4, then a new reviewer; stop at `CLEAN` or when only rejects are left, and list them. Rerun stage 0 and list the voice changes, before and after

## 6. Before a send

`py -3 core/scripts/ship.py <draft>` (`python3` on Mac and Linux), with `--before` and stage 4's `--allow-drop`s. It runs the check library and writes the receipt the gate mod reads; exit 1 blocks.

## Edits after a pass

The full cycle runs once. After it: owner-dictated text goes in as written; any other changed line gets stage 2's rules and the stage 5 fact check on that line; six or more changed lines not the owner's rerun the full cycle.

## What the verifier refuses

Every number (one digit only with a time unit or a currency: "7 days", "$5"), percentage, date, ticket id, URL, path, backticked identifier and proper name in the original must still be present (a one-word name only inside a sentence; check by eye one that opens a sentence, bullet or table cell), by value: "$1.2M" may become "$1.2 million", and code may lose its backticks. A "not all" may not become "all", "only managers" may not become "everyone" (nor the other way round), and "before" a clock time, weekday or date may not become "after" it; "before the migration" turned into "after" is a printed note. Any span in `*"..."*` (the brain's form for quoting the owner) must survive byte for byte. A fact cut or a claim changed on purpose passes only by name with `--allow-drop`.

## Scope

Markdown and text. HTML is report-only: fix the source or generator, then rebuild. Code, JSON, SQL and config are exempt. The gate mod blocks a send, ticket write or clipboard copy of draft text until a ship receipt names the exact text: [`docs/mods.md`](../../docs/mods.md).
