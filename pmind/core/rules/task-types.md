# Task types

Step 8 of the task loop (AGENTS.md § Task loop) closes differently for each type. There are three.

## Type A: take in and file

- The owner brings something new: a call or interview, meeting notes, a numbers snapshot, news from the market
- Save it to `source/`, then send each point to the `knowledge/` file that owns it. The work is the file edits.
- A point with no obvious home: [`unclear-items.md`](./unclear-items.md)
- Actions, due dates, IDs and numbers: [`dates-and-ids.md`](./dates-and-ids.md)
- Hold the new input against items that are still open: [`open-items.md`](./open-items.md)
- A call that narrows a project keeps the narrowed part in that project. Moving work to another project, or splitting it in two, needs the owner's own words, never one transcript line.
- Done when the material is saved, reliability-tagged if a transcript, and reachable from INDEX.md
- Close with one bullet each: files made or changed, what stays open, what the owner has to judge

## Type B: think it through

- The owner wants a view on material already in the brain; nothing new comes in
- Cues: "walk me through", "pull this together", "make the case", "what don't we know yet", "what's your read"
- The reply is the answer, not a log of steps
- Lookups such as "what did we decide on X": [`AGENTS.md`](../../AGENTS.md) § Lookup asks
- Point at every source by its path (`source/interviews/<date>-<who>.md`)
- Show where sources disagree; never blur them into "mixed feedback"
- Say exactly what is missing: which call, which data pull, which date
- Do not answer in the Type A shape of files changed and items open
- "No decision yet" means give the case for each side and stop short of a pick

## Type C: commit to a choice

- Write it with `decisions/_SCHEMA.md`; each evidence bullet ends in a source tag
- Close with the record's path, one line on the choice, and what still needs the owner's sign-off

## Two types in one ask

- "Pull it together, then decide": do all of Type B, stop for the owner, then Type C
- Type B is never skipped; it is how a later reader sees why the choice was made
