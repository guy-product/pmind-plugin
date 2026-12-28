#!/usr/bin/env python3
"""Finds line pairs in two different rules files that say the same thing in other words.

Usage: near_dup.py <root> [--threshold T] [--exclude DIR]...

  <root>          folder to scan; every **/rules/**/*.md under it is read
  --threshold T   Jaccard score a pair must reach, 0 to 1 (default 0.8)
  --exclude DIR   skip any file with a folder of this name in its path (repeatable)

Skipped: .full.md files, anything under an archive/ folder (and .git, node_modules),
YAML front matter, headings (a shared section name is not a shared rule), `Recurred:` lines
(correction dates and notes on them, never a rule), lines under 6 words, and lines with under
3 words that are not numbers (other date lists).

Method: each line is lowercased, punctuation is dropped, stopwords are dropped, and what is
left becomes a set of words. Two lines from different files are a pair when the Jaccard score
of their sets (shared words / all words) is at or over the threshold.

Output: one line per pair, strongest first, "<score>  <file>:<line>  <file>:<line>", paths
relative to <root>; then "<N> near-duplicate pairs". Always exits 0 (2 on a usage error):
the list is for a person to read, not a gate.
Python 3.9+, standard library only.
"""
from __future__ import annotations

import math
import pathlib
import re
import sys
from collections import defaultdict

DEFAULT_THRESHOLD = 0.8
MIN_WORDS = 6
MIN_TEXT_WORDS = 3  # words that are not numbers; a list of dates is not a rule
SKIP_DIRS = {"archive", ".git", "node_modules", ".pm-brain"}

STOPWORDS = frozenset("""
a about above after again against all am an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further
had has have having he her here hers herself him himself his how i if in into is it its itself
just me more most my myself no nor not now of off on once only or other our ours ourselves out
over own same she should so some such than that the their theirs them themselves then there
these they this those through to too under until up very was we were what when where which
while who whom why will with would you your yours yourself yourselves s t ll re ve d m
""".split())

WORD_RE = re.compile(r"[a-z0-9]+")


def words(line):
    """Lowercased alphanumeric words of a line, punctuation dropped."""
    return WORD_RE.findall(line.lower())


def tokens(line):
    """The normalized word set of a line: lowercase, no punctuation, no stopwords."""
    return frozenset(w for w in words(line) if w not in STOPWORDS)


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def rules_files(root, exclude=()):
    skip = SKIP_DIRS | set(exclude)
    out = []
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root)
        parts = rel.parts[:-1]
        if "rules" not in parts or skip & set(parts):
            continue
        if p.name.endswith(".full.md"):
            continue
        out.append(p)
    return out


def file_lines(path):
    """(line number, text) for each line worth comparing; front matter skipped."""
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    for i in range(start, len(lines)):
        line = lines[i]
        if line.lstrip().startswith(("#", "Recurred:")):
            continue
        w = words(line)
        if len(w) >= MIN_WORDS and sum(1 for x in w if not x.isdigit()) >= MIN_TEXT_WORDS:
            yield i + 1, line


def find_pairs(root, threshold=DEFAULT_THRESHOLD, exclude=()):
    """Every cross-file pair at or over the threshold, as (score, (rel, n), (rel, n)), strongest first."""
    entries = []  # (file index, rel path, line number, token set)
    files = rules_files(root, exclude)
    for fi, p in enumerate(files):
        rel = p.relative_to(root).as_posix()
        for n, line in file_lines(p):
            t = tokens(line)
            if t:
                entries.append((fi, rel, n, t))

    # Prefix filtering: order each set's words rarest first; two sets scoring >= threshold
    # must share a word inside their first |x| - ceil(threshold * |x|) + 1 words.
    freq = defaultdict(int)
    for e in entries:
        for w in e[3]:
            freq[w] += 1
    index = defaultdict(list)  # word -> entry ids whose prefix holds it
    pairs = []
    order = sorted(range(len(entries)), key=lambda i: len(entries[i][3]))
    for i in order:
        fi, rel, n, t = entries[i]
        ranked = sorted(t, key=lambda w: (freq[w], w))
        size = len(ranked)
        prefix = ranked[: size - math.ceil(threshold * size - 1e-9) + 1]
        seen = set()
        for w in prefix:
            for j in index[w]:
                if j in seen:
                    continue
                seen.add(j)
                fj, relj, nj, tj = entries[j]
                if fj == fi or len(tj) < threshold * size - 1e-9:
                    continue
                score = jaccard(t, tj)
                if score >= threshold - 1e-9:
                    a, b = sorted([(rel, n), (relj, nj)])
                    pairs.append((round(score, 2), a, b))
        for w in prefix:
            index[w].append(i)
    pairs.sort(key=lambda x: (-x[0], x[1], x[2]))
    return pairs


def main(argv):
    args = list(argv)
    threshold = DEFAULT_THRESHOLD
    exclude = []
    root = None
    while args:
        a = args.pop(0)
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        if a == "--threshold" and args:
            try:
                threshold = float(args.pop(0))
            except ValueError:
                threshold = -1
            if not 0 < threshold <= 1:
                print("near_dup: --threshold must be a number over 0 and up to 1", file=sys.stderr)
                return 2
        elif a == "--exclude" and args:
            exclude.append(args.pop(0))
        elif root is None and not a.startswith("--"):
            root = pathlib.Path(a)
        else:
            print(f"near_dup: bad argument {a}", file=sys.stderr)
            return 2
    if root is None or not root.is_dir():
        print("usage: near_dup.py <root> [--threshold T] [--exclude DIR]...", file=sys.stderr)
        return 2
    pairs = find_pairs(root, threshold, exclude)
    for score, (ra, na), (rb, nb) in pairs:
        print(f"{score:.2f}  {ra}:{na}  {rb}:{nb}")
    print(f"{len(pairs)} near-duplicate pairs")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
