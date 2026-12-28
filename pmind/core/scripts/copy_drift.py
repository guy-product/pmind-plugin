#!/usr/bin/env python3
"""Say in one line when a hand-made copy of an instruction file has drifted from its canonical source.

  py -3 core/scripts/copy_drift.py <canonical> <copy>

Prints nothing and exits 0 when the two match (line endings and trailing blank lines ignored).
Prints one FAILED line and exits 1 when they differ or either file is missing. Fix by editing the
canonical file and copying it over the copy by hand; this script never writes either file.
Used by personal/home-startup.py for personal/home-CLAUDE.md against ~/CLAUDE.md.
"""
import pathlib, sys


def _norm(text):
    return text.replace("\r\n", "\n").rstrip("\n").splitlines()


def check(canonical, copy):
    """Return None when the copy matches the canonical file, else one FAILED line."""
    canonical, copy = pathlib.Path(canonical), pathlib.Path(copy)
    if not canonical.is_file():
        return f"FAILED: copy drift: canonical {canonical} is missing"
    if not copy.is_file():
        return f"FAILED: copy drift: {copy} is missing; canonical is {canonical}"
    a = _norm(canonical.read_text(encoding="utf-8", errors="replace"))
    b = _norm(copy.read_text(encoding="utf-8", errors="replace"))
    if a == b:
        return None
    first = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return (f"FAILED: copy drift: {copy} differs from {canonical} from line {first + 1} "
            f"({len(a)} vs {len(b)} lines); edit the canonical, then copy it over by hand")


def main(argv):
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    line = check(argv[1], argv[2])
    if line:
        print(line)
        return 1
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main(sys.argv))
