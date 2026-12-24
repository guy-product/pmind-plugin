#!/usr/bin/env bash
# One command runs every brain self-test and prints a pass/fail table.
#
#   bash core/scripts/selftest.sh           de-slop fixtures, structure, shared hook copies, config, tests, leaks,
#                                      rules, loader (every rules folder loads), carry check,
#                                      near-duplicate rules (warns), cites and paths
#   bash core/scripts/selftest.sh --quick   without the unit tests (about two minutes); /start uses it
#   bash core/scripts/selftest.sh --evals   also the skill regression evals (calls the model, costs money)
#   bash core/scripts/selftest.sh --baseline   also the skill baselines against plain Claude (calls the
#                                      model, costs money; outputs outside the brain, in BASELINE_OUT
#                                      or pm-brain-baseline in the temp folder)
#   bash core/scripts/selftest.sh --share   before a copy leaves the machine: leak hits in your own
#                                      folders and on your own name fail instead of warn
#   bash core/scripts/selftest.sh --inbox DIR   the rules check also covers the session memory
#                                      folder DIR: every rule file there has a MEMORY.md line
#   bash core/scripts/selftest.sh --brain PATH [--person DIR] [--company DIR] [--inbox DIR]
#                                      a brain other than the engine, its layers DIR relative
#                                      to PATH (default person, company): config (make_config
#                                      --check, export.py --check), rules, cites (each layer,
#                                      repo root PATH), leaks, loader (every rules folder of its
#                                      config loads) and alwayson (home-CLAUDE.md, each CLAUDE.md, its
#                                      imports and the rules index together under 22,528 bytes). The config
#                                      file is brain.config.json in the folder that holds both
#                                      layers; check_cites-ignore.txt there, and each layer's own
#                                      (company/check_cites-ignore.txt), are used when present.
#                                      engleaks: the engine-owned files (core/installer/manifest.json)
#                                      against that brain's leak-terms.txt files (local/ too); a hit outside
#                                      archive/ fails, the owner's own files are never scanned
#   PM_BRAIN=DIR bash core/scripts/selftest.sh   the engleaks step reads DIR's leak-terms.txt files
#                                      (local/leak-terms.txt, untracked, works too); without
#                                      either it is a skip
#
# The table gives each step's wall time in seconds (TIME), the total under it.
# Exit 0 when nothing failed (warnings and skips pass), 1 when any step failed.
# Works from any folder; Git Bash on Windows, bash on Mac and Linux.

set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CALLER="$PWD"
cd "$ROOT" || exit 1
export PYTHONIOENCODING=utf-8

# from_caller <path>: a relative path as the caller's folder reads it, not the engine's.
from_caller() {
  case "$1" in
    /*|[A-Za-z]:*|\\*) printf '%s\n' "$1" ;;
    *) printf '%s\n' "$CALLER/$1" ;;
  esac
}

RUN_EVALS=0
RUN_BASELINE=0
QUICK=0
SHARE=()
INBOX=()
BRAIN=""
PERSON=person
COMPANY=company
while [ $# -gt 0 ]; do
  case "$1" in
    --evals) RUN_EVALS=1 ;;
    --baseline) RUN_BASELINE=1 ;;
    --quick) QUICK=1 ;;
    --share) SHARE=(--share) ;;
    --inbox) [ $# -ge 2 ] || { echo "--inbox needs a folder" >&2; exit 2; }; INBOX=(--inbox "$(from_caller "$2")"); shift ;;
    --brain) [ $# -ge 2 ] || { echo "--brain needs a folder" >&2; exit 2; }; BRAIN="$(from_caller "$2")"; shift ;;
    --person) [ $# -ge 2 ] || { echo "--person needs a folder" >&2; exit 2; }; PERSON="$2"; shift ;;
    --company) [ $# -ge 2 ] || { echo "--company needs a folder" >&2; exit 2; }; COMPANY="$2"; shift ;;
    -h|--help) sed -n 2,36p "$ROOT/core/scripts/selftest.sh"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

# Python 3.9 or later: the Windows launcher first (python3 there is often a stub that runs nothing),
# then every python3 and python on PATH, since an old one often stands first (macOS).
new_enough() { "$@" -I -S -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; }
PY=()
if command -v py >/dev/null 2>&1 && new_enough py -3; then
  PY=(py -3)
else
  while IFS= read -r p; do
    if [ -n "$p" ] && new_enough "$p"; then PY=("$p"); break; fi
  done <<<"$(type -aP python3; type -aP python)"
fi
[ ${#PY[@]} -gt 0 ] || { echo "selftest: no Python 3.9 or later found (py -3, python3 or python)" >&2; exit 1; }

ROWS=()
FAILED=0

# step <name> <command...>: runs it, shows its output indented, records one table row.
# Exit codes: 0 pass, 3 warn, 4 skip, anything else fail. The last output line is the detail.
# now_ms: wall clock in milliseconds (EPOCHREALTIME, bash 5; whole seconds on older bash).
now_ms() {
  if [ -n "${EPOCHREALTIME:-}" ]; then
    local t="${EPOCHREALTIME/[.,]/}"
    echo $(( 10#$t / 1000 ))
  else
    echo $(( SECONDS * 1000 ))
  fi
}
START_MS="$(now_ms)"

# secs <ms>: 1234 -> 1.2
secs() { printf '%d.%d' $(( $1 / 1000 )) $(( ($1 % 1000) / 100 )); }

step() {
  local name="$1"; shift
  echo "== $name"
  local outp code t0 took
  t0="$(now_ms)"
  outp="$("$@" 2>&1)"; code=$?
  took="$(secs $(( $(now_ms) - t0 )))s"
  [ -n "$outp" ] && printf '%s\n' "$outp" | sed 's/^/   /'
  local detail status
  detail="$(printf '%s\n' "$outp" | sed '/^[[:space:]]*$/d' | tail -n 1 | sed 's/^[[:space:]]*//' | cut -c1-90)"
  case "$code" in
    0) status=PASS ;;
    3) status=WARN ;;
    4) status=SKIP ;;
    *) status=FAIL; FAILED=1 ;;
  esac
  ROWS+=("$(printf '%-12s %-5s %7s %s' "$name" "$status" "$took" "$detail")")
}

# near_dup.py always exits 0; any pair found turns into a warning, never a failure.
near_dup_step() {
  local outp
  outp="$("${PY[@]}" core/scripts/near_dup.py . --exclude editions 2>&1)" || { printf '%s\n' "$outp"; return 1; }
  printf '%s\n' "$outp"
  [ "$(printf '%s\n' "$outp" | tail -n 1)" = "0 near-duplicate pairs" ] && return 0
  return 3
}

# The context mod's loader on examples/acme-notes: a home session gets the writing rules on drafts/,
# a subagent the discovery rules on knowledge/users/, and the fixture per rules folder fails a
# folder that never loads. Needs a node that runs .ts as is (22.18, 23.6, 24 or newer); skipped without it.
node_runs_ts() {
  command -v node >/dev/null 2>&1 || { echo "node not on PATH; skipped"; return 1; }
  node -e "process.exit(process.features.typescript ? 0 : 1)" >/dev/null 2>&1 \
    || { echo "node $(node --version 2>/dev/null) does not run .ts files as is, 24 or newer does; skipped"; return 1; }
}
loader_step() {
  node_runs_ts || return 4
  node core/mods/context/tests/acme.mjs
}

# --brain: the rows that read a brain's own files, against that brain; the engine's rows are skipped.
if [ -n "$BRAIN" ]; then
  [ -d "$BRAIN" ] || { echo "--brain: $BRAIN is not a folder" >&2; exit 2; }
  BRAIN="$(cd "$BRAIN" && pwd)"
  PERSON="${PERSON%/}"; COMPANY="${COMPANY%/}"
  for d in "$PERSON" "$COMPANY"; do
    [ -d "$BRAIN/$d" ] || { echo "--brain: no layer folder $BRAIN/$d" >&2; exit 2; }
  done
  # The folder that holds both layers: layers for layers/person and layers/company, . for person and company.
  LAYERS="$(dirname "$PERSON")"
  [ "$LAYERS" = "$(dirname "$COMPANY")" ] || { echo "--brain: --person and --company must share a parent folder" >&2; exit 2; }
  CONFIG="$BRAIN/$LAYERS/brain.config.json"
  IGNORE=()
  [ -f "$BRAIN/$LAYERS/check_cites-ignore.txt" ] && IGNORE=(--ignore "$BRAIN/$LAYERS/check_cites-ignore.txt")
  config_brain() {
    "${PY[@]}" "$ROOT/core/scripts/make_config.py" --brain "$BRAIN" --person "$PERSON" --company "$COMPANY" \
      --out "$CONFIG" --check || return 1
    "${PY[@]}" "$ROOT/core/scripts/checks/export.py" --check --config "$CONFIG"
  }
  cites_brain() {
    local rc=0 d
    for d in "$COMPANY" "$PERSON"; do
      # Exit 4 means the layer has no cite targets yet (a fresh install's blank company/): skip it.
      # The ignore files: the shared one next to brain.config.json, then the layer's own; paths in
      # both read against the layer folder, as check_cites prints them.
      local r=0 ign=(${IGNORE[@]+"${IGNORE[@]}"})
      [ -f "$BRAIN/$d/check_cites-ignore.txt" ] && ign+=(--ignore "$BRAIN/$d/check_cites-ignore.txt")
      (cd "$BRAIN" && "${PY[@]}" "$ROOT/core/scripts/check_cites.py" "$d" --repo-root . ${ign[@]+"${ign[@]}"}) || r=$?
      [ "$r" = 0 ] || [ "$r" = 4 ] || rc=1
    done
    return $rc
  }
  loader_brain() {
    node_runs_ts || return 4
    node "$ROOT/core/mods/context/tests/brain.mjs" "$CONFIG"
  }
  step config  config_brain
  step rules   "${PY[@]}" core/scripts/selftest_checks.py rules --root "$BRAIN/$LAYERS" ${INBOX[@]+"${INBOX[@]}"}
  step cites   cites_brain
  step leaks   "${PY[@]}" core/scripts/selftest_checks.py leaks --owned --root "$BRAIN/$LAYERS" ${SHARE[@]+"${SHARE[@]}"}
  # The engine itself, against this brain's terms: any hit outside archive/ fails. Only the files
  # core/installer/manifest.json makes engine-owned: the owner's own work is the leaks row's to warn on.
  step engleaks "${PY[@]}" core/scripts/selftest_checks.py leaks --engine --engine-owned --terms "$BRAIN/$COMPANY/leak-terms.txt" --terms "$BRAIN/$PERSON/leak-terms.txt" --terms "$BRAIN/local/leak-terms.txt"
  step loader  loader_brain
  # Loaded files past their token budget (core/scripts/README.md § Size budget): a warning, never a failure.
  step size    "${PY[@]}" core/scripts/size_budget.py --root "$BRAIN" --person "$PERSON" --company "$COMPANY" --warn
  step alwayson "${PY[@]}" core/scripts/selftest_checks.py alwayson --root "$BRAIN" --config "$CONFIG" \
    --person "$PERSON" --company "$COMPANY"
else
  step deslop    "${PY[@]}" core/scripts/deslop.py --selftest
  step structure "${PY[@]}" core/scripts/selftest_checks.py structure
  step shared    "${PY[@]}" core/scripts/sync_shared.py --check
  step config    "${PY[@]}" core/scripts/selftest_checks.py config
  if [ "$QUICK" = 1 ]; then
    ROWS+=("$(printf '%-12s %-5s %7s %s' tests SKIP - 'left out by --quick')")
  else
    step tests     "${PY[@]}" core/scripts/selftest_checks.py tests
  fi
  step leaks     "${PY[@]}" core/scripts/selftest_checks.py leaks ${SHARE[@]+"${SHARE[@]}"}
  # Owner terms in engine files, when a term list is at hand (PM_BRAIN or local/leak-terms.txt);
  # a hit outside archive/ fails, no list is a skip.
  step engleaks  "${PY[@]}" core/scripts/selftest_checks.py leaks --engine
  step rules     "${PY[@]}" core/scripts/selftest_checks.py rules ${INBOX[@]+"${INBOX[@]}"}
  step loader    loader_step
  step carry     "${PY[@]}" core/scripts/carry_check.py --selftest
  step neardup near_dup_step
  # Loaded files past their token budget (core/scripts/README.md § Size budget): a warning, never a failure.
  step size      "${PY[@]}" core/scripts/size_budget.py --root . --warn
  step cites     "${PY[@]}" core/scripts/check_cites.py . --ignore core/scripts/check_cites-ignore.txt
  if [ "$RUN_EVALS" = 1 ]; then
    if command -v claude >/dev/null 2>&1; then
      step evals   "${PY[@]}" core/evals/run_evals.py --run
    else
      ROWS+=("$(printf '%-12s %-5s %7s %s' evals SKIP - 'claude CLI not on PATH; the evals run the model through it')")
    fi
  else
    ROWS+=("$(printf '%-12s %-5s %7s %s' evals SKIP - 'costs money; run with --evals')")
  fi
  if [ "$RUN_BASELINE" = 1 ]; then
    if command -v claude >/dev/null 2>&1; then
      # Outside the brain: a plain run whose own files sit under the brain's path fails the plain check.
      step baseline "${PY[@]}" core/scripts/baseline.py all --out "$(from_caller "${BASELINE_OUT:-${TMPDIR:-/tmp}/pm-brain-baseline}")"
    else
      ROWS+=("$(printf '%-12s %-5s %7s %s' baseline SKIP - 'claude CLI not on PATH; the baselines run the model through it')")
    fi
  else
    ROWS+=("$(printf '%-12s %-5s %7s %s' baseline SKIP - 'costs money; run with --baseline')")
  fi
fi

echo
printf '%-12s %-5s %7s %s\n' STEP RESULT TIME DETAIL
printf '%-12s %-5s %7s %s\n' ------------ ----- ------- ------
printf '%s\n' "${ROWS[@]}"
echo
echo "total $(secs $(( $(now_ms) - START_MS )))s"
if [ "$FAILED" = 1 ]; then
  echo "selftest: FAILED"
  exit 1
fi
echo "selftest: passed"
exit 0
