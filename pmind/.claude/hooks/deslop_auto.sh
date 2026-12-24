#!/usr/bin/env bash
# Wrapper for deslop_auto.py (UserPromptSubmit: prompt, Stop: stop, PreToolUse: pretool). Passes the payload through.
# No Python: exit 0, the hook is skipped and the rule in AGENTS.md § De-slop, the banlist still holds.
payload="$(cat)"
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"; [ "$here" = "$src" ] && here=.
event="$1"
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
[ ${#PY[@]} -gt 0 ] || exit 0
printf '%s' "$payload" | "${PY[@]}" -I -S "$here/deslop_auto.py" "$event"
exit 0
