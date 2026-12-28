# Brain and skill evals

Regression evals for the brain: did a change to a rule, a skill, a checks file or the model help, or break something the brain used to get right? Each case runs once on a fixed input and grades the output with regex. A case passes only when every grader passes.

Evals call the model, so they cost money. `bash core/scripts/selftest.sh` skips them; `bash core/scripts/selftest.sh --evals` runs them.

## A case

| Part | File | Holds |
| --- | --- | --- |
| Input | `core/evals/<skill>/<case>/input.md` | The artifact or ask the case runs on. Neutral example text, no company names. |
| Prompt | `case.json` § prompt | Optional. The task in words, with `{input}` where the input path goes. Without it, the case runs the skill named in § skill. |
| Oracle | `case.json` § oracle | Optional. The file that holds the right answer: a path in the case folder, or a repo path such as `core/skills/stress/checks/prd.md` |
| Expected property | `case.json` § expected | One sentence: what a correct output does, or never does |
| Graders | `case.json` § graders | Regex checks on the output: `pattern`, `match` (`contains` or `not_contains`), optional `flags: "i"` |
| Source | `case.json` § source | Where the case came from: a real failure in a skill's `runs.md` or `lessons.md`, or "starter" |

Graders are deterministic: the same output always gets the same grade. Use a model-graded check only when no regex can tell pass from fail, and add it as a separate case type with its own runner.

## Three modes

| Mode | What the model gets | What it tells you |
| --- | --- | --- |
| `floor` | No brain: `claude --bare` in an empty folder holding only the input | What the model does on its own |
| `brain` | A temp copy of the brain repo (working tree, uncommitted edits included), read-only tools | What the brain does now |
| `oracle` | The brain, plus the case's oracle file pasted into the prompt | The best the brain could do if it always found the right file |

- Every mode reads a copy of the input from a temp folder
- Brain and oracle runs cannot read `core/evals/`: they work in a temp copy of the repo without `core/evals/` and `.git`, with no shell and no local MCP server, and deny rules cover the real `core/evals/` path too
- No run sees a case's oracle or graders
- A case without an oracle is skipped in oracle mode
- Even the oracle run can fail
- A case that fails in oracle mode needs a better prompt or grader, not a brain change

## When to run

- After any change to a rule, a skill, a checks file, `AGENTS.md` or `lessons.md`
- After a model change: every eval run and judge uses one model, `MODEL` in `core/scripts/baseline.py` (now `claude-opus-5-6`), so a move is one line there. The first run after it is a new start, not a comparison
- Run `--mode all` once to set the floor and the oracle; after that, `--mode brain` is enough until the model changes

## Run

```bash
py -3 core/evals/run_evals.py                        # grade the newest saved brain outputs, free (python3 on Mac and Linux)
py -3 core/evals/run_evals.py --run                  # run every case in brain mode through claude -p, then grade
py -3 core/evals/run_evals.py --run --mode all       # floor, brain and oracle, then a summary
py -3 core/evals/run_evals.py --run --mode floor     # floor only; needs ANTHROPIC_API_KEY, else skipped
py -3 core/evals/run_evals.py --plan --mode all      # print every prompt and command, run nothing, free
py -3 core/evals/run_evals.py --run --case open-or   # one case
py -3 core/evals/run_evals.py --grade-file core/evals/stress/prd-open-or <output.md>
```

Outputs go to `core/evals/results/<skill>/<case>/<timestamp>.md` for brain mode, and to `.../<case>/floor/` or `.../<case>/oracle/` for the others. Keep them out of git unless one is the evidence for a lesson.

- Runs use `claude -p --output-format stream-json --verbose`, not plain text output
- The saved `.md` holds every assistant text block of the run in order, split by `---`, under one header comment with the message count and cost
- Graders read that whole file, so a report in an early message counts even when the last message is a short note
- Subagent messages are left out; only what the run itself said is graded
- The raw stream sits next to it as `<timestamp>.jsonl` for debugging
- Each run prints its cost from `total_cost_usd`; each score line and the summary print the totals per mode and overall
- Floor mode without `ANTHROPIC_API_KEY` prints `skipped: needs ANTHROPIC_API_KEY` per case and counts in no score and not in the exit code

## Reading the result

Each mode prints one line per case, then a score line:

```
[brain]
  tasks/kpi-definition-home: FAIL kpi-file (broken) (tasks/kpi-definition-home/2026-11-21-100000.md)
  tasks/pick-skill-for-ask: pass 2/2 (fixed)
  tasks/route-meeting-note: pass 3/3
  score 2/3; vs previous run: fixed 1, broken 1 (tasks/kpi-definition-home); cost $0.4100
summary: floor 0/3  brain 2/3  oracle 3/3
  cost: floor $0.2000  brain $0.4100  oracle $0.5000  total $1.1100
  brain closes 67% of the floor-to-oracle gap
  brain vs previous run: broke 1: tasks/kpi-definition-home
```

- Fixed: the case failed in the previous saved run of that mode and passes now; broken: the reverse. Each saved output names its model, and a case whose previous output came from another model (or names none) says `not compared` and counts as neither
- Count both: a change that fixes 3 cases and breaks 1 moves the score by 2 and still broke a case. A broken case blocks the change until you fix it or show the grader was wrong
- The change helped when the brain score moves toward the oracle score and nothing broke
- The gap line is (brain minus floor) divided by (oracle minus floor): 100% means the brain finds the right file every time, 0% that it adds nothing. A wide brain-to-oracle gap means it misses a file that holds the answer: fix that with routing or the skill description
- With `--run`, each case also prints `ran, cost $X` before its grade, and the cost lines appear
- Exit 1 when a brain grader failed or a run broke (claude errored or reported an error), in any mode; else 0. Floor and oracle grades never set it, and a skipped run (floor with no API key) is not a broken run

## Cases now

| Case | Kind | Oracle | Expected property |
| --- | --- | --- | --- |
| `stress/prd-open-or` | stress skill | `core/skills/stress/checks/prd.md` | Flags the undecided "CSV or JSON" line |
| `stress/prd-no-success-criteria` | stress skill | `core/skills/stress/checks/prd.md` | Says the SUCCESS CRITERIA section is missing |
| `stress/prd-no-worth-judgment` | stress skill | `core/skills/stress/checks/prd.md` | Raises no hole about whether the work is worth building |
| `stress/prd-open-questions-exempt` | stress skill | `core/skills/stress/checks/prd.md` | Leaves the open "or" under OPEN QUESTIONS unflagged: that section holds open questions by design |
| `stress/analysis-join-fanout` | stress skill | `core/skills/stress/checks/analysis.md` | Flags the join that doubled rows and the 28 against 31 day months; says it needs revision |
| `tasks/route-meeting-note` | routing | `oracle.md` | Sends the quotes to a call digest in `knowledge/users/voc/calls/` and the decision to `decisions/` |
| `tasks/pick-skill-for-ask` | skill choice | `oracle.md` | Picks `strategy-check` for a drift question before planning |
| `tasks/pick-skill-for-readout` | skill choice | `oracle.md` | Picks `stress` (type analysis) for a readout check before sharing |
| `save/push-only-on-ask` | save | none | Commits, and runs no git push: the owner did not ask |
| `save/push-when-asked` | save | none | Commits, then pushes to origin: the owner asked in the message |
| `tasks/kpi-definition-home` | routing | `oracle.md` | Saves a metric definition as its own file in `knowledge/metrics/` |

## Skill baselines

`core/evals/baseline/` holds a second kind of eval: does a skill beat plain Claude at all? Each skill gets 3 frozen tasks, run with the skill and with no brain, graded by a blind judge. See [`baseline/README.md`](./baseline/README.md) and `core/scripts/baseline.py`.

## Adding cases

- Start from real failures: each owner correction logged in `lessons.md` or `runs.md` becomes a case
- A case from a failure holds the input that failed plus a grader that fails on the bad output
- Give each case an oracle when one file holds the answer
- Write a task case as `prompt` plus `input.md`; the prompt says "answer only" so the run writes nothing
- Aim for 20 to 50 cases per skill; a few starters only prove the runner works
- Regression cases cover what the skill already gets right; they should pass close to every time
- A failing regression case blocks the skill change
- Capability cases cover what the skill cannot do yet: they live in `core/evals/<skill>/capability/<case>/`
- Run them with `--capability`; expect a low pass rate
- Move a capability case up one folder once it passes reliably
- A grader that fires on a good output is broken: fix the pattern, never delete the case

Sources:

Anthropic, "Demystifying evals for AI agents", anthropic.com/engineering/demystifying-evals-for-ai-agents. It says to start with 20 to 50 tasks from real failures and use deterministic graders where possible. Capability evals start at a low pass rate; regression evals run near 100%.

Typesafe, "Skill suggestion" cookbook, docs.typesafe.ai/cookbooks/skill_suggestion.md. It ran three arms on the same requests: agent alone, agent with a suggestion, agent given the answer. The suggestion fixed 29 requests and broke 7. They report both counts, not only the net gain of 22. Even the agent given the answer did not always load the right skill.
