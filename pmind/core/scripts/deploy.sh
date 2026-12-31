#!/usr/bin/env bash
# Deploy a brain from a fresh clone of pmind: the brain/ folder becomes the repo root, and the
# public repo becomes the "upstream" remote, so your brain can never push to it.
#   git clone https://github.com/guy-product/pmind my-brain; git -C my-brain -c 'alias.deploy=!bash brain/core/scripts/deploy.sh' deploy
# One line for bash, zsh and PowerShell: git runs the alias with its own bash.
# Upgrades: docs/install.md § Upgrade.
# Needs git with your name and email set. With Python it also writes .pm-brain/install.json, the
# record upgrade.py reads to tell your edits from engine changes.
set -euo pipefail
# Windows cannot move a folder while bash reads a script inside it: run from a temp copy.
if [ -z "${PMIND_DEPLOY_COPY:-}" ]; then
  copy="$(mktemp)"; cp "$0" "$copy"
  PMIND_DEPLOY_COPY="$copy" exec bash "$copy" "$@"
fi
trap 'rm -f "$PMIND_DEPLOY_COPY"' EXIT
root="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "deploy: run this inside the pmind clone" >&2; exit 1; }
cd "$root"
if [ ! -f brain/AGENTS.md ]; then
  [ -f AGENTS.md ] && { echo "deploy: already deployed; open your coding agent here"; exit 0; }
  echo "deploy: no brain/ folder here; run this in a fresh clone of pmind" >&2; exit 1
fi
if [ -n "$(git status --porcelain)" ]; then
  echo "deploy: the clone has changes; run this in a fresh clone" >&2; exit 1
fi
if ! git config user.email >/dev/null || ! git config user.name >/dev/null; then
  echo "deploy: git needs your name and email first (the brain is a repo and makes commits). Once per machine:" >&2
  echo '  git config --global user.name "Your Name"' >&2
  echo '  git config --global user.email "you@example.com"' >&2
  echo "Then run this again." >&2
  exit 1
fi
if git remote get-url origin >/dev/null 2>&1 && ! git remote get-url upstream >/dev/null 2>&1; then
  git remote rename origin upstream
  git remote set-url --push upstream no-push  # fetch only: git push upstream fails
  git branch --unset-upstream 2>/dev/null || true
fi
git rm -q README.md
git rm -r -q --ignore-unmatch tools  # pmind's publish scripts, not part of a brain
shopt -s dotglob nullglob
for f in brain/*; do git mv "$f" .; done
rmdir brain 2>/dev/null || true
git commit -q -m "Deploy the brain: brain/ becomes the root"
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
if [ ${#PY[@]} -gt 0 ]; then
  "${PY[@]}" core/scripts/install.py --record || echo "deploy: no install record; upgrade.py will call every engine file a conflict" >&2
fi
echo "deploy: done. Your brain is $root"
# The start line of each agent found on PATH; of every agent when none is.
lines() {
  while IFS='|' read -r cmd name start; do
    if [ -n "${1:-}" ] || command -v "$cmd" >/dev/null 2>&1; then printf '  %-12s %s\n' "$name" "$start"; fi
  done <<'EOF'
claude|Claude Code|claude "/start"
codex|Codex|codex '$start'
copilot|Copilot CLI|copilot -i "/start"
gemini|Gemini CLI|gemini -i "run the start skill"
EOF
}
found="$(lines)"
echo "Next, start setup with your coding agent. First: cd \"$root\""
printf '%s\n' "${found:-$(lines all)}"
printf '  %-12s %s\n' "Any other" "open it in that folder and say: run the start skill"
case "${found:-Codex}" in *Codex*) echo "Codex: trust the folder when it asks, then trust the startup hook in /hooks." ;; esac
