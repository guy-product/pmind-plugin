# Scheduled jobs

Run a brain job with nobody at the keyboard: a weekly digest, a data pull, an ingest. One wrapper per shell, one prompt file per job, one log for every run.

| File | Does |
| --- | --- |
| `run-job.sh <job>` | macOS, Linux, Git Bash: runs `prompts/<job>.md` with `claude -p` |
| `run-job.ps1 <job>` | Windows PowerShell 7: same prompt files, same log |
| `prompts/<job>.md` | The job's prompt, with its tool limits in front matter |
| `logs/jobs.jsonl` | One line per run: job, start, wall seconds, exit, status, cost, duration, turns, session id |
| `logs/<job>-<time>.json` | Claude's full JSON result for that run |

`logs/` is git-ignored. Neither wrapper commits; a job that should commit says so in its prompt and allows only the git commands it needs.

## Jobs that ship

| Job | Does | Writes |
| --- | --- | --- |
| `weekly-digest` | The week's waiting items, done-log rows, decisions and data learnings | `drafts/YYYY-MM-DD-weekly-digest.md` |
| `brief` | [`/brief`](../../../.claude/commands/brief.md) unattended: what changed, what is due today, what needs a reply; `/prep` drafts for tomorrow's 1:1s when PERSONAL.md says `1:1 prep: day before` | `drafts/YYYY-MM-DD-brief.md`, prep drafts, new asks in `knowledge/org/waiting-on-owner.md`, the `Daily brief` and `Chat mentions` rows of `knowledge/org/recurring-reads.md` |
| `prune` | `core/scripts/scores.py score` then `prune`: the monthly ranked list of lessons, rules and checks to archive or promote ([`_learn.md`](../../skills/_learn.md) § Monthly prune); then `core/scripts/progress.py build`, the local progress page; its only shell is those three commands, and it moves nothing | `knowledge/org/scores.md`, `drafts/YYYY-MM-DD-prune.md`, the progress page (PERSONAL.md § Cadence settings, `Progress page:`; outside the repo) |
| `corrections` | `core/scripts/corrections.py export` then a model labels the month's owner messages correction, rule or other and picks each a home (a rule item's `Recurred:` date, a skill lessons file, or a new rule); its only shell is that one command | `local/corrections-export.jsonl`, `drafts/YYYY-MM-DD-corrections.md` |

The `brief` job reads only the files in the brain until you add your tools' read tools to its `allowed-tools`, each by exact name (`claude mcp list` shows them). A tool left out shows under the brief's Skipped. Once it is scheduled, write `runner: core/scripts/jobs brief job` in the `Daily brief` row, so `/load` reads the job's draft instead of running `/brief` again.

## Run one by hand

```bash
bash core/scripts/jobs/run-job.sh --dry-run weekly-digest   # prints the command, calls nothing
bash core/scripts/jobs/run-job.sh weekly-digest
```

```powershell
pwsh -NoProfile -File core\scripts\jobs\run-job.ps1 weekly-digest -DryRun
pwsh -NoProfile -File core\scripts\jobs\run-job.ps1 weekly-digest
```

Always dry-run a new job first, then run it once by hand and read its output, before you schedule it.

Flags (bash `--tools`, PowerShell `-Tools`, and so on) win over the front matter:

| Bash | PowerShell | Front matter key | Default |
| --- | --- | --- | --- |
| `--tools` | `-Tools` | `allowed-tools` | `Read,Glob,Grep,Write,Edit` |
| `--deny` | `-Deny` | `disallowed-tools` | `Bash,WebFetch,WebSearch` |
| `--mode` | `-Mode` | `permission-mode` | `dontAsk` |
| `--budget` | `-Budget` | `max-budget-usd` | none |
| `--model` | `-Model` | `model` | your default |

Words the wrapper swaps in a prompt: `@BRAIN@` (brain root), `@TODAY@`, `@JOB@`.

Exit codes: 0 done, 1 the run failed or reported an error, 2 bad arguments, 3 the job is already running. A stale lock after a crash is `logs/<job>.lock`; delete it.

## Write a job

1. Copy `prompts/weekly-digest.md` to `prompts/<job>.md`
2. Front matter: list only the tools the job needs
3. Name each connector tool exactly, `mcp__<server>__<tool>`, never a whole server; the tests pass only a name with a read verb first, such as get, list or search (`READ_TOOL` in `core/scripts/tests/test_job_prompts.py`)
4. Deny every send, post, write and destructive git tool the job could reach
5. A deny wins over any allow in your settings
6. Body: say nobody answers questions
7. Body: name the one place the job may write
8. Body: list what it must never do
9. Set `max-budget-usd` to stop a runaway run
10. Dry-run, then one real run by hand, then schedule

Why `dontAsk`: in a `-p` run nobody answers a permission prompt. `dontAsk` denies every call your allow list does not cover, so a job cannot do more than you listed.

## Schedule it

A weekly job runs on the first day of PERSONAL.md § Cadence settings, the `Work week:` row (default Monday to Friday, so Monday, as in the examples below). Another first day: change the day in the cron line (`1` is Monday, `0` Sunday), the launchd `Weekday` and the `-DaysOfWeek` value to match. With a script-built done log, schedule the digest after the first `/load full` of the week, which builds the log.

### cron (Linux, macOS)

```cron
# Mondays 08:30. cron has a short PATH: give the full path to claude's folder.
30 8 * * 1  PATH=/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin  /bin/bash /path/to/brain/core/scripts/jobs/run-job.sh weekly-digest >> /path/to/brain/core/scripts/jobs/logs/cron.log 2>&1
```

cron does not run a job the machine was off for. On a laptop, use launchd or a catch-up check in the job.

### macOS launchd

Save as `~/Library/LaunchAgents/com.example.brain.weekly-digest.plist`, then `launchctl load ~/Library/LaunchAgents/com.example.brain.weekly-digest.plist`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.example.brain.weekly-digest</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>/path/to/brain/core/scripts/jobs/run-job.sh</string>
    <string>weekly-digest</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin</string></dict>
  <key>StartCalendarInterval</key>
  <dict><key>Weekday</key><integer>1</integer><key>Hour</key><integer>8</integer><key>Minute</key><integer>30</integer></dict>
  <key>StandardOutPath</key><string>/tmp/brain-weekly-digest.out.log</string>
  <key>StandardErrorPath</key><string>/tmp/brain-weekly-digest.err.log</string>
  <key>ProcessType</key><string>Background</string>
</dict>
</plist>
```

launchd runs a missed calendar job when the Mac wakes from sleep, but not after it was shut down. For a job that must land weekly, fire it daily and let the job skip when this week's output already exists.

### Windows Task Scheduler

Run it headless. If Windows Terminal is the default terminal, `-WindowStyle Hidden` still opens a window; launch through `conhost.exe --headless` instead.

```powershell
$brain  = 'C:\path\to\brain'
$action = New-ScheduledTaskAction -Execute 'conhost.exe' `
  -Argument "--headless pwsh.exe -NoProfile -NonInteractive -File `"$brain\core\scripts\jobs\run-job.ps1`" weekly-digest" `
  -WorkingDirectory $brain
$trigger  = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 8:30am
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries
Register-ScheduledTask -TaskName 'Brain weekly digest' -Action $action -Trigger $trigger -Settings $settings
```

- `-StartWhenAvailable` runs a missed start once the machine is back on
- Test with `Start-ScheduledTask -TaskName 'Brain weekly digest'`, then check that no terminal window opened and that `logs\jobs.jsonl` has a new line
- The task runs as you and `claude` uses your login
- No API key goes in the task

### Daily brief

The same three schedulers, daily before your workday starts. Each line swaps `weekly-digest` for `brief` and the weekly trigger for a daily one:

- cron: `0 8 * * 1-5  PATH=/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin  /bin/bash /path/to/brain/core/scripts/jobs/run-job.sh brief >> /path/to/brain/core/scripts/jobs/logs/cron.log 2>&1`
- launchd: Label `com.example.brain.brief`, the job argument `brief`, and `StartCalendarInterval` with only `Hour` 8 and `Minute` 0
- Task Scheduler: the job argument `brief`, `$trigger = New-ScheduledTaskTrigger -Daily -At 8:00am`, task name `'Brain daily brief'`

Set the weekdays to your work week. A missed run is caught by the next `/load`, which starts the job when the row is overdue (its § Recurring reads).

## Check the runs

```bash
tail -n 5 core/scripts/jobs/logs/jobs.jsonl                          # last runs
grep -v '"status":"ok"' core/scripts/jobs/logs/jobs.jsonl            # failures only
```

A run with status `no_result` exited 0 but wrote no JSON result: read `logs/<job>-<time>.err`.

Sources: Claude Code docs, "Run Claude Code programmatically", https://code.claude.com/docs/en/headless (read 2026-11-21): `-p`, `--allowedTools` rule syntax, `--permission-mode dontAsk`, `--output-format json` with `total_cost_usd`, exit code non-zero on failure, stdin prompt.
