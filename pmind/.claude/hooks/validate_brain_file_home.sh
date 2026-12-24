#!/usr/bin/env bash
# PostToolUse and PreToolUse wrapper for sessions opened outside the brain (the home folder
# settings, ~/.claude/settings.json). After a write, runs the provenance hook only when the payload
# names a .md file under this brain's knowledge/ or decisions/, or any file under source/. Before a write or a Bash
# call, runs the scoring-file lock only when the payload names this brain. Every other call exits 0.
# Inside the brain the project settings already run validate_brain_file.sh, so a session
# whose project folder is this brain skips here to avoid a double run.
# Wire it with: bash "<brain>/.claude/hooks/validate_brain_file_home.sh"
payload="$(cat)"
# Most calls name none of these and cost one bash start. The later words are the lock's own.
case "$payload" in
  *knowledge*|*decisions*|*source*|*evals*|*checks*|*hooks*|*selftest*|*baseline.py*|*tests*) ;;
  *) exit 0 ;;
esac
# tr, not ${s,,}: macOS ships bash 3.2, which has no case expansion.
# Lowercase, forward slashes, no drive prefix: "C:\x", "C:/x" and "/c/x" all become "/x".
norm() {
  local s
  s="$(printf '%s' "$1" | tr '\\' '/' | tr -s '/' | tr '[:upper:]' '[:lower:]')"
  case "$s" in
    [a-z]:/*) s="${s:2}" ;;
    /[a-z]/*) s="${s:2}" ;;
  esac
  printf '%s' "$s"
}
bs='\'; src="${BASH_SOURCE[0]//"$bs"//}"; here="${src%/*}"
brain="${here%/*}"; brain="${brain%/*}"
nbrain="$(norm "$brain")"
[ -n "$nbrain" ] || exit 0
if [ -n "$CLAUDE_PROJECT_DIR" ] && [ "$(norm "$CLAUDE_PROJECT_DIR")" = "$nbrain" ]; then
  exit 0
fi
np="$(norm "$payload")"
case "$np" in
  *'"hook_event_name":"pretooluse"'*|*'"hook_event_name": "pretooluse"'*)
    case "$np" in *"$nbrain"*) ;; *) exit 0 ;; esac ;;
  *"$nbrain/knowledge/"*.md*|*"$nbrain/decisions/"*.md*|*"$nbrain/source/"*) ;;
  *) exit 0 ;;
esac
printf '%s' "$payload" | bash "$here/validate_brain_file.sh"
exit $?
