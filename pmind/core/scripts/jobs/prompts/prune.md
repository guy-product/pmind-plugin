---
allowed-tools: Read,Glob,Grep,Bash(py -3 core/scripts/scores.py score),Bash(py -3 core/scripts/scores.py prune),Bash(py -3 core/scripts/progress.py build),Bash(python3 core/scripts/scores.py score),Bash(python3 core/scripts/scores.py prune),Bash(python3 core/scripts/progress.py build)
disallowed-tools: Edit,Write,WebFetch,WebSearch
permission-mode: dontAsk
max-budget-usd: 1
---
Monthly prune for the PM Brain at @BRAIN@. Today is @TODAY@.
You run headless. Nobody will answer a question; decide by the brain's rules.

FIRST
Read @BRAIN@/core/skills/_learn.md, section Monthly prune. Follow it, except where the limits below are stricter.

LIMITS
- Run only these three commands, from the brain root, in this order: `py -3 core/scripts/scores.py score`, then `py -3 core/scripts/scores.py prune`, then `py -3 core/scripts/progress.py build` (`python3` in place of `py -3` on Mac and Linux)
- The scripts write the only files this job may change: knowledge/org/scores.md, drafts/@TODAY@-prune.md, and the local progress page outside the repo (PERSONAL.md § Cadence settings, `Progress page:`; progress.py prints its path)
- Write and edit nothing yourself
- Move, archive or delete nothing; the owner picks from the list at the next /load
- A skill the list marks "does not beat plain Claude" (knowledge/org/baseline.md) is the owner's keep, change or cut; never cut, edit or disable it yourself
- No posts, sends, ticket changes or commits
- If drafts/@TODAY@-prune.md already exists, stop and reply "already run today"

When done, reply with one line: the draft's path, how many candidates it lists per kind (keeps breaking, harmful, stale, unused, does not beat plain Claude, near-duplicates, lesson merges, dead cites, over size budget, promote), and the progress page's path. A command failed: its exit code and last error line instead.
