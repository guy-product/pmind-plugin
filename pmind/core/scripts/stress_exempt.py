#!/usr/bin/env python3
"""Lines of an artifact where some stress holes are dropped (core/skills/stress/SKILL.md step 5).

Usage:
  stress_exempt.py <artifact> [<source> ...]

Prints one line per exempt artifact line: `<line no> | <why> | <text>`. Two kinds:
  open-questions  the line sits under a heading named Open questions (any case, any level):
                  a hole about being open or undecided is dropped there; a hole from a check on
                  that section itself stays
  matches-source  the line says word for word what a line of a source says (case, punctuation,
                  markdown emphasis and list markers aside): a hole that only wants more detail is
                  dropped there; a hole that shows the line is false from another source stays
Step 5 reads each hole on these lines, drops only those kinds, and lists the drops in the report.
A line of 3 words or fewer never counts as a source match (a bare heading or label).

Exit 0 always on a readable input; 3 on a usage or read error.
"""
from __future__ import annotations

import pathlib
import re
import sys

HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
OPEN_Q = re.compile(r"^open\s+questions?\b", re.I)
MIN_WORDS = 4


def norm(line: str) -> str:
    """Words and comparison signs, lower case: quote and list markers, emphasis, punctuation and table pipes
    fold away. An underscore inside a word stays (an identifier)."""
    line = re.sub(r"^\s*(?:>\s*)*(?:(?:[-*+]|\d+[.)])\s+)?", "", line)
    line = re.sub(r"(?<!\w)_+|_+(?!\w)", "", line)
    tokens = (t.rstrip(".:") for t in re.findall(r"[\w%$.:/-]+|!?[<>=\u2260\u2264\u2265]+", line.lower()))
    return " ".join(t for t in tokens if t)


def word_count(key: str) -> int:
    return sum(1 for w in key.split() if re.search(r"\w", w))


def open_question_lines(lines):
    out, level, fence = set(), None, False
    for no, line in enumerate(lines, 1):
        if re.match(r"\s*(?:```|~~~)", line):
            fence = not fence
            continue
        h = None if fence else HEADING.match(line)
        if h:
            depth = len(h.group(1))
            title = re.sub(r"[*_`]", "", h.group(2)).strip()
            if OPEN_Q.match(title):
                level = depth
                continue
            if level is not None and depth <= level:
                level = None
            continue
        if level is not None and line.strip():
            out.add(no)
    return out


def source_lines(texts):
    """Normalised source lines, plus each table cell, so a row's Detail cell matches a prose line."""
    keys = set()
    for text in texts:
        for line in text.splitlines():
            parts = [line] + (line.strip().strip("|").split("|") if "|" in line else [])
            for part in parts:
                k = norm(part)
                if word_count(k) >= MIN_WORDS:
                    keys.add(k)
    return keys


def exempt(artifact: str, sources=()):
    """[(line_no, why, text)] for every line where step 5 drops some holes."""
    lines = artifact.splitlines()
    oq = open_question_lines(lines)
    keys = source_lines(sources)
    out = []
    for no, line in enumerate(lines, 1):
        if no in oq:
            out.append((no, "open-questions", line.strip()))
            continue
        k = norm(line)
        if word_count(k) >= MIN_WORDS and k in keys:
            out.append((no, "matches-source", line.strip()))
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 3
    try:
        art = pathlib.Path(argv[0]).read_text("utf-8-sig", "replace")
        srcs = [pathlib.Path(p).read_text("utf-8-sig", "replace") for p in argv[1:]]
    except OSError as e:
        print(f"stress_exempt: {e}", file=sys.stderr)
        return 3
    rows = exempt(art, srcs)
    if not rows:
        print("No exempt lines.")
    for no, why, text in rows:
        print(f"{no} | {why} | {text[:160]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
