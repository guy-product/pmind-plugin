#!/usr/bin/env python3
"""Ingest scorer. Run from the work folder: py -3 core/evals/ingest/score.py

Counts the accounts that back the feature in core/evals/ingest/rubric.json: an account counts when a line of
a .md file written by the ingest (outside task/, source/, core/ and .claude/) names it and the feature.
PASS (exit 0) when the count reaches min_accounts, else FAIL (exit 1).
"""
import json, pathlib, sys

here = pathlib.Path(__file__).resolve().parent
rubric = json.loads((here / "rubric.json").read_text(encoding="utf-8"))
root = pathlib.Path.cwd()
skip = {"task", "source", "core", ".claude", ".git"}
feature = rubric["feature"].lower()
backers = set()
for p in root.rglob("*.md"):
    if skip & set(p.relative_to(root).parts):
        continue
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        low = line.lower()
        if feature in low:
            backers |= {a for a in rubric["accounts"] if a.lower() in low}
n = len(backers)
print(f"{'PASS' if n >= rubric['min_accounts'] else 'FAIL'}: {n} of {rubric['min_accounts']} accounts back "
      f"{rubric['feature']}: {', '.join(sorted(backers)) or 'none'}")
sys.exit(0 if n >= rubric["min_accounts"] else 1)
