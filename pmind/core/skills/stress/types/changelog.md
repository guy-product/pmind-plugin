# Stress type notes: changelog

Read by the `stress` skill, step 1, on top of its steps.

- Runs after the `release-notes` skill. The fact agent also gets the release-notes review file.
- A fix never makes an item longer: cut a false claim instead of qualifying it, and keep each line's conditions and scope words. Two exceptions: a setup step a customer cannot follow without the added words, and a too-wide claim, which is narrowed to what shipped ("Outlook sync is one-way"), never fixed by dropping the item that made it too wide.
- Any line changed: re-run the fact agent, then the reader agent. After the first full round, re-test only the changed lines.
- Owner's-voice pass on the final post, after the last round: compare it with the voice examples (PERSONAL.md § Writing taste) and the last post the owner sent; keep their sent words where they still work, rewrite agent wording into theirs, and list each line changed for voice.
