# Stress type notes: analysis

Read by the `stress` skill, step 1, on top of its steps.

- A data pull, KPI readout, experiment or flag readout, or the story under a dashboard. Runs after `data-pull` (or the `metrics` readout); the fact agent also gets the pull folder (README, query or request files, raw output) and the KPI file in `knowledge/metrics/`
- Never edit a number by hand. A number that fails a fact check goes back to `data-pull` and is pulled again; the fix here is the text around it, or a cut
- The report ends on the verdict line in `checks/analysis.md` § Verdict: Ready to share, Share with caveats, or Needs revision
