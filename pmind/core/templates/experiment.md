# Experiment: <name>

Copy to `knowledge/metrics/experiments/YYYY-MM-DD-<slug>.md` and add a row to `knowledge/metrics/INDEX.md` § Experiments. The `metrics` skill § C fills it. Write the top half before the experiment starts; never edit it after.

## Before it starts (frozen at start)

- Hypothesis: we believe <change> for <who> will <effect>
- Evidence behind it: <link>
- Hypothesis file: [`<feature-slug>`](../../users/hypotheses/<feature-slug>.md) § <H-id>
- Risk tested: value | usability | feasibility | viability | other
- Success metric: [`<kpi-slug>`](../<kpi-slug>.md) moves from <baseline> to <value> or more
- Guardrails: <metric> stays above <value>; <metric> stays below <value>
- Who is in: <population, size>, test accounts excluded per `company/data.md` § Test accounts to exclude
- Comparison: <control group / before and after / none>
- Why that comparison: <one line>
- Length: <start date> to <end date>, or until <N> in each group
- Stop early if: <a guardrail breaks, harm to users>
- Decision if it wins: <ship, expand, next test>
- Decision if it loses: <stop, change, next test>
- Started: YYYY-MM-DD

## Readout

- Verdict: Met or Not met, against the success metric as written above
- Result: <value>, from <saved query path>, data as of YYYY-MM-DD
- Guardrails: <each one, held or broken, with value>
- Sample: <N per group>
- What we can claim: <cause or correlation, per the comparison>
- What we cannot claim: <one line>
- Else that changed in the window: <launches, outages, seasonality, a big account joining>
- What users said: <digest links, or none>
- Decision: <the branch above it lands on, or the owner's call>
- Decision record: [the record](../../../decisions/YYYY-MM-DD-<slug>.md)

## Limits

- No success metric written before start: the readout is Not met
- Moving the success metric or the threshold after start voids the test
- A shipped change from this experiment gets a post-launch review from `core/templates/post-launch-review.md` about 30 days later
- That review copies the verdict line from this readout as its first answer and the result line as its third (what the measurement shows)
