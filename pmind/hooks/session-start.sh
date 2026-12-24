#!/usr/bin/env bash
# pmind plugin, SessionStart: run the brain's own startup load in the folder this session works in.
# No brain there yet: one line telling Claude to offer /pmind:deploy.
dir="${CLAUDE_PROJECT_DIR:-$PWD}"
if [ -f "$dir/AGENTS.md" ] && [ -f "$dir/.claude/hooks/startup.sh" ]; then
  exec bash "$dir/.claude/hooks/startup.sh"
fi
echo "pmind: this folder holds no brain yet. Tell the owner in one line: /pmind:deploy sets one up here."
exit 0
