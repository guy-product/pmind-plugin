#!/usr/bin/env bash
# Start a PM Brain: runs core/scripts/start.py with the first Python 3 it finds.
#   bash core/scripts/start.sh [--dry-run] [--answers FILE] [--root DIR] [--overwrite] [--no-intro]
# Mac, Linux and Git Bash on Windows.

set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONIOENCODING=utf-8

# Python 3.9 or later. The Windows launcher first: python3 there is often a stub that opens the store.
# Then every python3 and python on PATH, since an old one often stands first (macOS).
new_enough() { "$@" -I -S -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; }
PY=()
if command -v py >/dev/null 2>&1 && new_enough py -3; then
  PY=(py -3)
else
  while IFS= read -r p; do
    if [ -n "$p" ] && new_enough "$p"; then PY=("$p"); break; fi
  done <<<"$(type -aP python3; type -aP python)"
fi
[ ${#PY[@]} -gt 0 ] && exec "${PY[@]}" "$HERE/start.py" "$@"
echo "start: no Python 3.9 or later found. Install it from python.org, then run this again." >&2
exit 1
