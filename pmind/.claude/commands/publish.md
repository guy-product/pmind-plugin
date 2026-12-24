---
description: "Publish finished work (a PRD that passed the stress test, a decision, a post-launch review) as a page in the team's docs tool (Notion, Confluence or Google Docs), only on the owner's yes, then record the page link back in the brain. Use for /publish, \"publish the PRD\", \"put it in Notion\", \"put it in Confluence\", \"make it a Google Doc\", \"move the spec to the wiki\"."
---
# /publish: finished work to the docs tool

Turns finished brain work into a page the team reads where it already reads docs. Brain root: see [`load.md`](./load.md).

Input: the canonical file, never a `drafts/` copy. `/publish <path>`:
- A PRD: `knowledge/product/specs/<slug>.md` ([`_SCHEMA.md`](../../knowledge/product/specs/_SCHEMA.md)). A PRD still in `drafts/` has not passed `stress`: run it first
- A decision: `decisions/YYYY-MM-DD-<slug>.md`
- A post-launch review: `knowledge/product/launches/<slug>-review.md`, linked from its launch watch § Verdict

## Steps

1. **Load.** Read the lessons file in § Learn and improve when it exists, the file in full, and COMPANY.md § Work tools and § Write gates.
2. **Pick the docs tool** from the Docs and specs row of COMPANY.md § Work tools.
   - Notion, Confluence or Google Docs, with its connector tested by [`/connect`](./connect.md): go on
   - "this brain", none, or a tool with no connector: stop. The file path is the output; the owner copies it by hand
3. **Ship check, then the receipt.** Kind from the file's front matter; no front matter (a spec has none): `--kind page`.
   - Run `core/scripts/ship.py <file> --kind <kind> --check` first. It writes nothing. Any block, or any fix it would apply: the text must change, so a PRD goes back through `drafts/` and `stress` (specs `_SCHEMA.md` rule 4); fix other files in place and check again
   - Clean: run `core/scripts/ship.py <file> --kind <kind>` without `--check`. It writes the ship receipt for these exact bytes; exit 0 is the receipt. Never publish without it
   - Run the meta scan of [`core/rules/published-artifact-gate.md`](../../core/rules/published-artifact-gate.md) on the final text
4. **Check it is finished**, on the bytes step 3 passed.
   - A PRD: `sha256sum` the spec; the stress run log needs a `prd` line with that sha and result `pass` ([`runs.md`](../../core/skills/stress/runs.md) § Line format). A `holes open` line, or no line: run [`stress`](../../core/skills/stress/SKILL.md) first, unless the owner says skip
   - A decision publishes as recorded in `decisions/`; State `pending` asks the owner first
   - Any `[NEED SPECIFIC: ...]` left in the text: stop and list them
5. **Show the target.** The page title, where it goes (Notion parent page, Confluence space and parent, Drive folder), and the first lines. Ask for the yes.
6. **Write, only on the owner's yes** (COMPANY.md § Write gates), through the docs tool's connector:
   - Notion: a new page under the parent the owner named, headings and bullets kept
   - Confluence: a new page in the space and under the parent the owner named
   - Google Docs: a new Doc in the folder the owner named, through the Google Drive connector
   - The page exists already (a published link in the feature file's PRD line, the decision record or the launch watch): update that page, never a second copy
   - After 2 failed writes, stop and tell the owner
7. **Re-read the page live.** Only the re-read counts; its text must match the file's headings and lines.
8. **Record the link** the same turn, with the date; never inside a spec, whose bytes are its stress receipt:
   - A PRD: the feature file § Related files, on its PRD line: `, published <link>`
   - A decision: its record
   - A post-launch review: the launch watch § Verdict, after the Review line (core/rules/sources-and-homes.md § One home per fact)
   - Report the link and the check that confirmed it

## Limits

- Never writes before the owner's yes; one yes covers what COMPANY.md § Write gates, the `One yes covers:` row, sets (default: the write it was given for)
- The brain copy stays the source; a later edit goes through `drafts/`, `stress` for a PRD, and `/publish` again
- Never moves, renames or deletes a page that already exists in the docs tool

## Learn and improve

Lessons: the lessons file in this command's Skill rules row (COMPANY.md or PERSONAL.md § Skill rules), else `<brain>/.claude/commands/lessons/publish.md`. Loop: [`core/skills/_learn.md`](../../core/skills/_learn.md); record the lessons read per its § Where a skill's files live.
