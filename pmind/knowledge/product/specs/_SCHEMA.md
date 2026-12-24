# Finished PRD format

One file per PRD that passed the `stress` skill, named `<slug>.md` with the feature file's slug. It is the canonical PRD: `drafts/` holds a PRD only while it is being written and stressed, and `drafts/` is never canonical.

`/tickets` and `/publish` read the PRD from here. Post-launch reviews do not live here: they move to `knowledge/product/launches/<slug>-review.md`, linked from the launch watch's § Verdict (`knowledge/product/launches/_SCHEMA.md`).

## Rules

1. The file is the exact text the last passing stress run tested, byte for byte: `sha256sum knowledge/product/specs/<slug>.md` (macOS: `shasum -a 256`) gives the sha of a `prd` line with result `pass` in the stress run log (`core/skills/stress/runs.md` § Line format, or the Run log of the stress row in COMPANY.md § Skill rules). The provenance hook blocks a spec whose sha has no such line
2. Nothing is added to the file after the run: no front matter, no published link, no stress note. Those go in the feature file
3. It gets here by `git mv` from `drafts/` once its run logs `pass` (`core/skills/stress/SKILL.md` step 8); the text is not touched on the way
4. A change: copy the spec to `drafts/`, edit it there, stress it, then copy it back over the spec. Never edit the spec in place; the hook blocks the new sha until a run passes it
5. The feature file's § Related files holds one PRD line: `- PRD: [<slug>](../specs/<slug>.md), stress pass YYYY-MM-DD, sha256 <first 12>`, plus `, published <link>` once `/publish` writes it and `, issues <IDs>` once `/tickets` writes them

```markdown
# <Project name>

Checked with: <customer-facing team, YYYY-MM-DD; or "bet, not checked">
Changes since kickoff: <none, or what changed, why and when>

## Desired outcome
...
```

The sections are those of `core/templates/prd.md`, or the PRD row in COMPANY.md § Templates.
