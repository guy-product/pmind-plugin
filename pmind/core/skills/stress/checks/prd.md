# PRD stress checks

Starter checks for what a team needs from product before it can start, plus the rules of the PRD template. Retros and the owner's corrections add to them or replace them. Read by the `stress` skill, type prd; the only place these checks live.

Sources of checks: engineering retros (transcripts only, never summaries) and the owner's corrections. Each check names its source and date.

Last retro read: <YYYY-MM-DD, or none>

## Reader checks

Starter order, not yet ranked by sources. Once retros are read, order by how many sources raise each check; a point repeated in a later retro moves its check up.

1. Product first: purpose and goal come before technical detail; Success criteria are present
   Source: starter check
2. Decisions written: no open "or", to-be-decided or OPEN line in the doc, outside Open questions (that section holds them by design)
   Source: starter check
3. Meeting decisions are in the doc, not only spoken
   Source: starter check
4. Scope fenced: what is in, and what belongs to another project (Out of scope section, when there is any)
   Source: starter check
5. Scope stable: any change since kickoff has a note (the "Changes since kickoff" line)
   Source: starter check
6. Specific ask: one named use case, not a customer's whole wish list
   Source: starter check
7. Done-lines: each success criterion is something an engineer can mark pass or fail
   Source: starter check
8. Outcome is one deliverable, not a list of tickets
   Source: starter check
9. The "Checked with" line is present and filled (a team and a date, or "bet, not checked", as the template gives). A missing or empty line is the hole; never ask whether the use case was confirmed, whether customers want it, or whether the project is a bet
   Source: starter check. Not run on a bet project (the Why section says it is a bet)

Ready to start: every check passes.

## Template checks (T)

One row each, after the reader checks. Sections in order, headers verbatim from [`core/templates/prd.md`](../../../templates/prd.md) (in the case PERSONAL.md § Writing taste, PRD headers, sets; any case matches): Desired outcome, User story, Why, What, How, Success criteria. A section may be dropped when truly irrelevant. Success metric may follow Success criteria. Out of scope is optional and comes before Open questions. Open questions may be last. Header order is the first output row.

Desired outcome
- T1. The end state the customer wants, in their terms, not the thing we build
- T2. General, for the whole project, at any length (length is never a hole): no named customer, no specific rule, no "for example". A specific outcome fails. A missing example is never a T2 hole; the specific case goes in User story
- T3. Plain product words, never a command, flag or tool syntax
- T4. Internal projects still write the outcome: what the work changes

User story
- T5. The specific case (customer, rule, what happens) lives here, only from a case on record (the owner's words, a customer ask, a meeting). No real case: drop the section
- T6. Name the customer only when the deal drives the project; otherwise "A customer"
- T7. User story in the form PERSONAL.md § Writing taste row "User story" sets (default: steps from the trigger to the result, one line per step, each tracing to a source; or "As a ...")

Why
- T8. What set the project off: who asked, what broke, the evidence
- T9. The customer or go-to-market problem, not our internal pain
- T10. Why this project against what we already have: name the existing capability and what it misses
- T11. Customer examples only when the ask is on record and verified
- T12. A bet project says it is a bet; no demand proof needed

What and How
- T13. The What section is the customer's action in plain product words; how we do it goes in How
- T14. A What or How line needs the owner's word or a decision; one remark in a meeting is context, not a line
- T15. Lines in What say what to do, as actions, never what not to do
- T16. The How section gives the team direction in plain words; never empty after a cut; no table names or code terms
- T17. Unknowns stay out: no "open:", "to be chosen" or guessed picks

Success criteria and metric
- T18. Plain lines, each true for the customer when done; no labels, no read-from lines
- T19. Success metric is one metric with its period (a count, rate or time), defined per [`core/rules/metric-definition-lock.md`](../../../rules/metric-definition-lock.md); the count form is the template's example

Open questions
- T20. Engineering or product questions only, never manpower or who owns what; no ticket ids, names, dates or guessed answers. A guesswork question (an engineering choice nobody asked product about, such as which database) is a hole: cut it, although this section may hold open questions

Milestones
- T21. No milestones unless clearly relevant; never add or rename milestones the owner did not give
- T22. Research, when there is any, is its own milestone, not bullets inside a build milestone. Research is only what has to be found out or proved (vendor behavior, feasibility, a proof of concept); data mapping, dedupe, or reading a field or the code is build work.
- T23. Milestones trace to a source, ordered by what must exist first, named in the COMPANY.md § Ticket defaults Milestone names style (default "M1: <outcome>")
- T24. A few lines each, only what is sure; no competitor or customer names

Every line
- T25. Every line is on the path to the outcome: does the outcome fail without it? If not, cut it
- T26. A fix to one PRD in a set is listed for its sibling PRDs in the report
- T27. Lines the owner edited in the ticket tool are frozen; build around them
- T28. Enforcement and prevention stop the action as it happens. A clean-up after the fact (removing old access, deleting old links) is remediation. A clean-up called enforcement or prevention is a hole that says "this is remediation, not enforcement", also when the same line has another hole

## Fact checks

Run by the fact agent on every line. Each names the source that would prove the line wrong.

1. Customer named, ask on record: each customer or account named has a call, ticket or post that holds the ask; a quote matches its `source/` file word for word
   Source: starter check
2. Numbers traced: each count, percentage or size traces to a saved pull, a KPI file or a cited source with its date; a number with no source is cut
   Source: starter check
3. Existing capability true: what the Why section says we have today, and what it misses, matches the product terms file and the code or live product. A done ticket does not prove a capability ships: when the owner or the account owner says it does not exist, their word wins and it is a new build.
   Source: starter check
4. Decisions current: each decided line matches the newest decision in `decisions/` or the owner's later word; a superseded decision fails
   Source: starter check
5. Not built already: nothing in the What section ships today or sits in progress in the ticket tool under another name
   Source: starter check
6. Names real: every page, field, setting and feature name is in the product terms file, or is marked new
   Source: starter check
7. Scope matches the project: in and out of scope agree with the ticket-tool project and its linked issues
   Source: starter check
8. Dates and owners sourced: any date or team named traces to the plan of record or the owner's word; none added
   Source: starter check

## Owner's rulings

Do not flag these.

* <ruling, owner's words, date>

## Proposed, not run until the owner keeps them

None.

## Not checks

* Customer, deal or data justification for the feature: not this test's job
* Screen layout and design: design owns it
* Who builds or researches what: not a product question
