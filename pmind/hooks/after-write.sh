#!/usr/bin/env bash
# pmind plugin, PostToolUse and PreToolUse: the brain's own source check on writes under knowledge/, decisions/ and source/, and the lock on scoring files in a skill run.
dir="${CLAUDE_PROJECT_DIR:-$PWD}"
check="$dir/.claude/hooks/validate_brain_file.sh"
[ -f "$check" ] || exit 0
exec bash "$check"
