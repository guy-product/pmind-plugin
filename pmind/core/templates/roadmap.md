# Roadmap template

Themes over features, laid across Now, Next and Later. Built and checked by the [`roadmap`](../skills/roadmap/SKILL.md) skill. Method from *Product Roadmaps Relaunched* (Lombardo, McCarthy, Ryan, Connors), in our words.

A roadmap is a statement of intent: the value the product will deliver over time to reach its vision. It is not a release plan, a dated feature list, a backlog or a promise.

## 1. Vision

Pick one form, then rewrite it in the owner's words.

```
For        <target customer>
Who        <need or problem>
The        <product>
Is a       <product category>
That       <key benefit>
Unlike     <main alternative>
Our product <key difference>
Supports   <objectives below>
```

Short forms:

```
A world where <target customer> no longer suffers from <problem> because of <product or difference>.
To <benefit> by <product difference>.
```

## 2. Objectives

Under 5. Each one is qualitative, has a numeric key result and ladders to one of the 10 business objectives below. Every theme ties to at least one objective.

```
Objective: <what better means>   [business objective: <one of the 10>]
  KR1: <metric> from <baseline> to <target> by <timeframe>
  KR2: <metric> from <baseline> to <target> by <timeframe>
```

The 10 business objectives:
- Sustainable value: (1) support the core value, (2) create barriers to competition
- Growth: (3) grow market share, (4) fulfill more existing demand, (5) develop new markets, (6) grow recurring revenue
- Profit: (7) support higher prices, (8) raise customer lifetime value, (9) lower costs, (10) use existing assets

Metrics and baselines come from `knowledge/strategy.md` and the data rules. Never invent a baseline: write `[NEED SPECIFIC: baseline for <metric>]`.

## 3. Themes

A theme is a customer need, not a feature.

```
Ensure <result> for <stakeholder>.
```

Turn a proposed feature into a theme by asking why until you reach the need:

```
<proposed feature> -> why? -> <reason> -> theme: Ensure <result> for <stakeholder>
```

Back each theme with a story before committing to it:

```
As <user>, I want <desire>, so I can <result>.
When <situation>, I need <desire>, so I can <result>.
```

A theme with no objective gets reframed, deferred or dropped.

## 4. The grid

Timeframes set order, not dates. Confidence falls from left to right. Only Now carries feature detail; Next and Later stay problem only.

```
| NOW (70 to 90%)            | NEXT (40 to 60%)          | LATER (20 to 40%)         |
| -------------------------- | ------------------------- | ------------------------- |
| Theme: Ensure ... for ...  | Theme: Ensure ... for ... | Theme: Ensure ... for ... |
|   objective: <name>        |   objective: <name>       |   objective: <name>       |
|   likely: <feature>        |   (problem only)          |   (problem only)          |
| - - - confidence line - - -|                           |                           |
| below: carryover, not yet  |                           |                           |
| committed                  |                           |                           |
```

- Validated need and known solution: confidence near the top of the column's band
- Thin signal or unproven build: near the bottom
- Above the confidence line in Now: committed for the next release
- Below it: aspirational or carryover
- Swim-lane variant: one row per customer type or product area, same three columns

## 5. Disclaimer

Required on every copy that leaves the core team.

```
This roadmap shows <product>'s direction and intent, not a commitment or a delivery schedule.
Themes are intended outcomes, not promised features or dates. Confidence falls from Now to
Later and any of it may change. Exact scope and timing live in the release plan.
```

## 6. Prioritization

Pick by situation:

| Situation | Use |
| --- | --- |
| Find the one thing; MVP or a big expansion | Critical path: the must-work steps of the user journey |
| Customer value once essentials are covered | Kano: expected needs, more-is-better needs, delighters |
| Quick ranking of a few items, team alignment | DFV: desirability, feasibility, viability, 1 to 3 each, summed |
| Rank a long list | ROI scorecard, below |
| Agree what "shipped" means for a settled set | MoSCoW: must, should, could, won't |

### ROI scorecard

```
Priority = (Value / Effort) x Confidence
Value    = sum of need columns + sum of objective columns
```

| Idea | Need A | Need B | Obj X | Obj Y | Value | Effort (1 to 5) | Confidence | Priority |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <idea> | 0-2 | 0-2 | 0-2 | -2 to 2 | sum | XS=1... XL=5 | % | (V/E) x C |

- One column per prioritized customer need, one per objective
- Score 0, 1 or 2; 0 is valid; an objective cell can be negative when the idea hurts it
- Effort is whole-company (build, design, launch, support), T-shirt sized, then 1 to 5
- Confidence is the inverse of risk: how sure the value and effort hold
- Compare like with like: theme with theme, feature with feature
- Estimate effort first, then check it with an engineer
- Score in the column form above; collapse to one needs sum and one objectives sum only to present
- Sequencing notes beside the score: dependencies, people or systems not ready, promises already made

The score aids the call; it does not make it.

## 7. Health check

Score each question 0, 1 or 2. Add 1 to 11, subtract 12 to 14. Maximum 22.

| # | Question | Score |
| --- | --- | --- |
| 1 | Is there a clear vision most people can explain? | |
| 2 | Are there measurable objectives most people know? | |
| 3 | Does it focus on customer needs? | |
| 4 | Is everything tied to needs or objectives? | |
| 5 | Is it updated regularly by a set process? | |
| 6 | Is there time to learn whether a solution works before committing? | |
| 7 | Is there an accepted, objective prioritization method? | |
| 8 | Is there a process to align stakeholders? | |
| 9 | Is it shared with stakeholders regularly? | |
| 10 | Is it shared with customers regularly? | |
| 11 | Is customer feedback sought and used? | |
| 12 | Subtract: are specific features or fixes on it? | |
| 13 | Subtract: are precise or best-case dates on it? | |
| 14 | Subtract: are solutions fully designed, or project detail embedded, before it goes on? | |
| | Total (1 to 11 minus 12 to 14) | |

- 18 or more, healthy: small course corrections
- 12 to 17, reasonable: fix the weakest part first, one at a time
- 11 or less, broken: rebuild from the inputs

## 8. Sharing by audience

One common core (vision, objectives, themes, timeframes) plus one layer per audience. Never a separate roadmap per audience. The further an audience sits from the product team, the less feature and date detail it gets.

| Audience | Add |
| --- | --- |
| Engineering | Likely features framed as asks for feasibility, stage, product areas, platform and project detail |
| Sales and marketing | Stage, target customers, confidence, outside drivers; features hedged |
| Leadership and board | Vision, objectives, themes only; money detail; brief them before the meeting |
| Customers | Value only, by customer type; no dates, no differentiating themes |

Before any presentation: name the audience, say whether you want input, alignment or just to inform, list what they care about, pick the layers that fit. Open with the why: vision and recent progress, then near-term needs tied to objectives, then later themes.

## 9. Change

Say it as why, what, when.

```
Why:  <what changed; the vision did not>
What: <small: a subtheme or date moved | broad: a theme pulled forward or dropped | fundamental: strategy changed>
When: <when it takes effect; what moves in the release plan>
```

- When something slips, name the lever that gives: schedule, scope, people or quality
- Quality is the lever that gives silently when the other three are held

A one-off ask ("just slip it in for this deal") answers three questions before it goes on:
1. What problem does it solve for the real user?
2. Which objective does it serve?
3. Is it worth more than what is already on the roadmap?

If it goes on, name the lever that gives.

| Trigger | Rework |
| --- | --- |
| Small change | Re-align stakeholders only |
| New priorities, same vision | Re-prioritize |
| Needs or customers changed | Re-pick themes |
| Vision or strategy changed | Rebuild from the inputs |
