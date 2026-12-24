#!/usr/bin/env bash
# SessionStart wrapper for core/scripts/startup.py: runs it with the first working Python 3.9+.
# Python is optional. With none, it prints what to read and exits 0, so the brain still loads.
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"; [ "$here" = "$src" ] && here=.
script="$here/../../core/scripts/startup.py"
# Python 3.9 or later. The Windows launcher first: python3 there is often a store stub that runs nothing.
# Then every python3 and python on PATH: an old one often stands first (macOS).
new_enough() { "$@" -I -S -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; }
PY=()
if command -v py >/dev/null 2>&1 && new_enough py -3; then
  PY=(py -3)
else
  while IFS= read -r p; do
    if [ -n "$p" ] && new_enough "$p"; then PY=("$p"); break; fi
  done <<<"$(type -aP python3; type -aP python)"
fi
[ ${#PY[@]} -gt 0 ] && exec "${PY[@]}" "$script"
# Turned off for this machine: a hook run (its input names a source) prints nothing, as startup.py does; /load still loads.
case "${PM_BRAIN_STARTUP:-}" in
  [Oo][Ff][Ff])
    payload=""
    [ -t 0 ] || IFS= read -r -t 1 -d '' payload
    case "$payload" in *'"source"'*) exit 0 ;; esac ;;
esac
echo "PM Brain startup: no Python 3.9+ found, so the pull, the new-version check and the reads due today were skipped. Read AGENTS.md and INDEX.md (and personal/PERSONAL.md) before the first reply, then give a short orientation from INDEX.md. Python is optional; installing it turns these checks on."
exit 0
