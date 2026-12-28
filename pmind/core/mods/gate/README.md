# gate

- One PreToolUse door: the lock table from config `locks`, the read-time blocks (stale reads of the read-only repos, the private `self/` folder), git discard denies in shared and code trees, machine denies from config `machines`, denied agent types
- brain-guard warns before the write; PII and test-account data hand-offs stay denied; no message after a Write
- The send door (`hooks/send-door.ts`, `hooks/send/`): the ticket guard and PRD checks, write gates, ship.py receipts on sends, ticket writes and clipboard copies, the `send` rows of `checks.json`
- The ticket guard's field and create checks cover Linear's `save_*` tools and Jira's `createJiraIssue`, `editJiraIssue` and `transitionJiraIssue` (Atlassian Rovo MCP, fields read one level into `fields` and `additional_fields`); read-live-first and the PRD checks are Linear only
- A publish denied only by meta-scan rows passes once when the owner's own prompt says "publish anyway" (or send, post, ship, share anyway); the hits ride along as warns ([core/rules/published-artifact-gate.md](../../rules/published-artifact-gate.md) § When a hit is subject matter)
- How far one yes to a write reaches follows the `One yes covers:` row in COMPANY.md § Write gates (`writeGates.yesCovers`, `hooks/yes.ts`): the write it was given for (default), later writes to that tool in the session, or that for the named tools only
  - A write you approved that then failed runs again with no second ask while the call is the same; changed text is a new write
  - Your own prompt naming the tool with a go word is a yes too: for the session where the row says so, else for the next write to it, until your next prompt. A chat send takes its yes only from its own dialog
  - A delete, and a ticket's date, owner or status change, asks each time
- `hooks/decide.ts` is the one permission decider and logs each dialog that reaches the owner to `~/.claude/permission-watch/log.jsonl` (`hooks/permission-log.ts`), with the narrowest allow rule that prompt would need: in a chain, that of its riskiest command your settings do not allow yet. A command no rule can safely let through is logged as it is, marked `no rule`; the value of a variable named like a secret is left out
- Acts only in a session whose folder is the brain root or below it, or the home folder itself (the same test the context mod uses, `hooks/shared/scope.ts`). Anywhere else every hook passes the call on untouched: no deny, ask, note, automatic yes or log line. That covers the brain's own files too: an edit or delete there from a session in another folder is not checked. The session folder is where the session started, or where `/cd` or a worktree move took it; a shell `cd` does not change it, so the checks stay on when the shell leaves the brain and stay off when the shell of a session started elsewhere enters it
- To have it act in every project, put `"scope": "global"` under `overrides` in `brain.config.json` and run `core/scripts/make_config.py`
- Every value comes from `brain.config.json` through `hooks/data.ts`; the gate's own keys sit under `gate` (see `GateKeys` there)
- Tests: `claude plugin test core/mods/gate` on the acme fixture in `tests/`; which checks a real config turns on: `node core/mods/gate/tests/status.mjs <brain.config.json>`

## Setup

```bash
claude plugin install gate@pmind
```
