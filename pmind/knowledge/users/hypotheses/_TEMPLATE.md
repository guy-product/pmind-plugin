# Hypothesis file: <feature name>

Copy this to `knowledge/users/hypotheses/<feature-slug>.md`: one file per feature, plus its INDEX row in the same turn. From that file, `source/` is `../../../source/` and `decisions/` is `../../../decisions/`.

## Before saving

1. Every row under an Evidence label has a source tag: rows and tags come out the same count
2. Tags follow `decisions/_SCHEMA.md` § Source tags
3. File tags are links that open, and cite a brain file by section, never by line
4. Guesses, inferences and searches that came back empty go under Unknowns, not under Evidence
5. A row that rolls up other rows is not evidence: move it to Unknowns, or break it into one tagged row per source
6. An empty list stays empty or says _(nothing so far)_; no bullet explains the gap

## File facts

- Feature: [`<slug>`](../../product/features/<slug>.md)
- State: open | partly backed | promoted | demoted | archived
- Created: YYYY-MM-DD
- Updated: YYYY-MM-DD

## Do users want it

Is the problem real, does it come up often, and does solving it matter to them?

### D1. <the belief, in one sentence>

- Came from: before launch | after launch, from <which data>
- How sure: low | medium | high
- Evidence for it:
  - <fact>  [src: ...]
- Evidence against it:
  - _(nothing so far)_
- Unknowns:
  - <what we would need to learn to be more or less sure>
- How to test: <interview, experiment, analysis>
- Moves when: <the result that promotes it; the result that demotes it>
- State: open | promoted | demoted | killed
- Closed by: <link to the decision record, once there is one>

## Can they use it

Can the people it is for get through the main flow on their own? Same fields, ids U1, U2.

## Can we build it

Can the team ship it with the people, time and tech it has? Same fields, ids B1, B2.

## Does it pay off

Does the business gain: revenue, running cost, sales motion, legal exposure? Same fields, ids M1, M2.

## Anything else

Whatever the four above miss, such as regulation, ethics, a partner we depend on, brand, security or timing. Put the kind in the heading; ids X1, X2.

## Keeping this file

- Before launch, fill all five sections; "nothing found, watching" is an answer, an empty section is not
- After launch, beliefs come from the numbers, for example a drop in week-2 retention, and Came from names that data
- A new belief starts open and low; nothing is promoted on the day it is written
- The owner's belief with no outside signal is the hypothesis to test, never a row under Evidence: tag it [src: hunch, <owner>, YYYY-MM-DD] on the belief or its Came from; never make up a source
- On promotion: mark it, write the decision record with the `prioritize` skill § B, and link it under Closed by
- States: open, promoted, demoted (keep it, say why), killed (the feature changed shape), archived (shipped, measured, moved to `archive/`)
