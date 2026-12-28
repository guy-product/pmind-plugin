#!/bin/bash
# run-job.sh: run one brain job unattended with `claude -p`, log cost and duration, exit non-zero on failure.
#
#   bash core/scripts/jobs/run-job.sh weekly-digest              # runs core/scripts/jobs/prompts/weekly-digest.md
#   bash core/scripts/jobs/run-job.sh --dry-run weekly-digest    # prints the command, calls nothing
#   bash core/scripts/jobs/run-job.sh --tools "Read,Grep" --budget 1 weekly-digest
#
# The prompt file may start with a front matter block that sets the job's limits:
#   ---
#   allowed-tools: Read,Glob,Grep,Write
#   disallowed-tools: Bash,WebFetch,WebSearch
#   permission-mode: dontAsk
#   max-budget-usd: 2
#   model: sonnet
#   ---
# Flags on the command line win over the front matter. Without either, the defaults below apply.
# Placeholders in the prompt: @BRAIN@ (brain root), @TODAY@ (YYYY-MM-DD), @JOB@ (job name).
#
# Writes: core/scripts/jobs/logs/<job>-<timestamp>.json (claude's JSON result) and one line per run in
# core/scripts/jobs/logs/jobs.jsonl. logs/ is git-ignored.
# Exit: 0 done, 1 the run failed or reported an error, 2 bad arguments, 3 another run of the job holds the lock.
set -uo pipefail

usage() {
  echo "usage: run-job.sh [--dry-run] [--tools LIST] [--deny LIST] [--mode MODE] [--budget USD] [--model NAME] <job>" >&2
  echo "  <job> is a file name in core/scripts/jobs/prompts/ without .md" >&2
  exit 2
}

HERE=$(cd "$(dirname "$0")" && pwd)
BRAIN=$(cd "$HERE/../../.." && pwd)
PROMPTS="$HERE/prompts"
LOGS="$HERE/logs"

DRY_RUN=0; JOB=""
CLI_TOOLS=""; CLI_DENY=""; CLI_MODE=""; CLI_BUDGET=""; CLI_MODEL=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --tools)   [ $# -ge 2 ] || usage; CLI_TOOLS="$2"; shift ;;
    --deny)    [ $# -ge 2 ] || usage; CLI_DENY="$2"; shift ;;
    --mode)    [ $# -ge 2 ] || usage; CLI_MODE="$2"; shift ;;
    --budget)  [ $# -ge 2 ] || usage; CLI_BUDGET="$2"; shift ;;
    --model)   [ $# -ge 2 ] || usage; CLI_MODEL="$2"; shift ;;
    -h|--help) usage ;;
    -*)        echo "unknown flag: $1" >&2; usage ;;
    *)         [ -z "$JOB" ] || { echo "one job per run, got '$JOB' and '$1'" >&2; usage; }; JOB="$1" ;;
  esac
  shift
done
[ -n "$JOB" ] || usage
case "$JOB" in *[!A-Za-z0-9._-]*) echo "job name may hold only letters, digits, dot, dash, underscore" >&2; exit 2 ;; esac
PROMPT_FILE="$PROMPTS/$JOB.md"
[ -f "$PROMPT_FILE" ] || { echo "no prompt file: $PROMPT_FILE" >&2; exit 2; }

# Front matter: lines between a first-line '---' and the next '---'.
fm() { awk -v k="$1" 'NR==1 && $0!="---"{exit} NR>1 && $0=="---"{exit} NR>1 { i=index($0,":"); if (i && substr($0,1,i-1)==k) { v=substr($0,i+1); sub(/^[ \t]+/,"",v); sub(/[ \t\r]+$/,"",v); print v } }' "$PROMPT_FILE"; }
body() { awk 'NR==1 && $0=="---"{fm=1; next} fm && $0=="---"{fm=0; next} !fm' "$PROMPT_FILE"; }

# Defaults: read and write files in the brain, nothing else. No shell, no web, no connectors.
TOOLS=${CLI_TOOLS:-$(fm allowed-tools)};      TOOLS=${TOOLS:-Read,Glob,Grep,Write,Edit}
DENY=${CLI_DENY:-$(fm disallowed-tools)};     DENY=${DENY:-Bash,WebFetch,WebSearch}
MODE=${CLI_MODE:-$(fm permission-mode)};      MODE=${MODE:-dontAsk}
BUDGET=${CLI_BUDGET:-$(fm max-budget-usd)}
MODEL=${CLI_MODEL:-$(fm model)}

TODAY=$(date +%F)
STAMP=$(date +%Y%m%d-%H%M%S)
PROMPT=$(body)
# Quoted: bash 5.2+ reads a bare & in the replacement as the matched text.
PROMPT=${PROMPT//@BRAIN@/"$BRAIN"}
PROMPT=${PROMPT//@TODAY@/"$TODAY"}
PROMPT=${PROMPT//@JOB@/"$JOB"}

ARGS=(-p --output-format json --permission-mode "$MODE" --allowedTools "$TOOLS" --disallowedTools "$DENY")
[ -n "$BUDGET" ] && ARGS+=(--max-budget-usd "$BUDGET")
[ -n "$MODEL" ] && ARGS+=(--model "$MODEL")

if [ "$DRY_RUN" = "1" ]; then
  echo "job: $JOB"
  echo "prompt: $PROMPT_FILE ($(printf '%s' "$PROMPT" | wc -c | tr -d ' ') chars after front matter, sent on stdin)"
  echo "cwd: $BRAIN"
  printf 'would run: claude'
  for a in "${ARGS[@]}"; do case "$a" in *[!A-Za-z0-9_./=-]*) printf " '%s'" "$a" ;; *) printf ' %s' "$a" ;; esac; done
  printf ' < <prompt>\n'
  echo "would log: $LOGS/$JOB-$STAMP.json and one line in $LOGS/jobs.jsonl"
  echo "prompt head:"; printf '%s\n' "$PROMPT" | sed -n '1,3p' | sed 's/^/  | /'
  exit 0
fi

CLAUDE=$(command -v claude) || { echo "claude CLI not on PATH" >&2; exit 1; }
mkdir -p "$LOGS"

# One run per job at a time. mkdir is atomic on every platform.
LOCK="$LOGS/$JOB.lock"
mkdir "$LOCK" 2>/dev/null || { echo "$JOB already running (lock $LOCK); remove it if no run is live" >&2; exit 3; }
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

OUT="$LOGS/$JOB-$STAMP.json"
ERR="$LOGS/$JOB-$STAMP.err"
START_ISO=$(date +%Y-%m-%dT%H:%M:%S%z); T0=$(date +%s)
( cd "$BRAIN" && printf '%s' "$PROMPT" | "$CLAUDE" "${ARGS[@]}" ) >"$OUT" 2>"$ERR" </dev/null
RC=$?
WALL=$(( $(date +%s) - T0 ))

# Pull fields from the JSON result without jq or python. Missing field = null.
num() { v=$(grep -o "\"$1\"[[:space:]]*:[[:space:]]*[-0-9.eE+]*" "$OUT" | head -1 | sed 's/.*:[[:space:]]*//'); echo "${v:-null}"; }
boo() { v=$(grep -o "\"$1\"[[:space:]]*:[[:space:]]*\(true\|false\)" "$OUT" | head -1 | sed 's/.*:[[:space:]]*//'); echo "${v:-null}"; }
str() { v=$(grep -o "\"$1\"[[:space:]]*:[[:space:]]*\"[^\"]*\"" "$OUT" | head -1 | sed 's/.*:[[:space:]]*//'); echo "${v:-null}"; }
COST=$(num total_cost_usd); DUR=$(num duration_ms); TURNS=$(num num_turns)
ISERR=$(boo is_error); SESSION=$(str session_id); SUBTYPE=$(str subtype)

STATUS=ok
if [ "$RC" -ne 0 ]; then STATUS=failed
elif [ ! -s "$OUT" ] || [ "$COST" = "null" ]; then STATUS=no_result
elif [ "$ISERR" = "true" ]; then STATUS=error
fi

printf '{"job":"%s","start":"%s","wall_s":%s,"exit":%s,"status":"%s","subtype":%s,"is_error":%s,"cost_usd":%s,"duration_ms":%s,"turns":%s,"session_id":%s,"output":"%s"}\n' \
  "$JOB" "$START_ISO" "$WALL" "$RC" "$STATUS" "$SUBTYPE" "$ISERR" "$COST" "$DUR" "$TURNS" "$SESSION" "logs/$(basename "$OUT")" >> "$LOGS/jobs.jsonl"
[ -s "$ERR" ] || rm -f "$ERR"

echo "$JOB: $STATUS, ${WALL}s, log $OUT"
[ "$STATUS" = "ok" ] || exit 1
exit 0
