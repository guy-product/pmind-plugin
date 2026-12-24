#!/usr/bin/env python3
"""Confirms every line of an old file made it into its new home, word for word.

Usage: carry_check.py <old> [<old>...] --into <new> [<new>...] [--allow <file>] [--loose]
       carry_check.py --selftest

  <old>, <new>   files or folders (folders are read recursively, .git and node_modules skipped)
  --allow FILE   lines allowed to go missing, one per line, each with its reason after " # ":
                     Old heading we dropped # merged into the section above
                 A line with no " # reason" is a usage error.
  --loose        before comparing, on both sides: drop leading "#" heading marks, turn each
                 markdown link [text](target) into [text](), and turn \\" into ".
                 Use it when the new home moved headings, repointed links or re-escaped quotes.

Every non-blank line of each old file must appear as a line in one of the new files, after
stripping surrounding whitespace. In the old file's YAML front matter the "---" delimiters and
the name:, metadata: and type: keys (with their indented sub-lines) are skipped; a description:
value must itself appear as a line (quoted or not; the whole
description: line, kept as it was, also counts). Other front matter lines are checked like any line.

Output: per old file, "<path>: <carried>/<total> carried", then each missing line as
"  L<n>: <text>". Exit 0 when every line is carried, 1 when any is missing, 2 on a usage error.
Python 3.9+, standard library only.
"""
from __future__ import annotations

import pathlib
import re
import sys
import tempfile

SKIP_DIRS = {".git", "node_modules", "__pycache__"}
SKIP_KEYS = ("name:", "metadata:", "type:")
HEADING = re.compile(r"^#+\s*")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def loosen(text: str) -> str:
    """Loose form of a stripped line: no heading marks, link targets emptied, \\" read as "."""
    text = HEADING.sub("", text.strip())
    text = LINK.sub(lambda m: "[" + m.group(1) + "]()", text)
    return text.replace('\\"', '"').strip()


def out(msg: str) -> None:
    sys.stdout.write(msg + "\n")


def walk(path: pathlib.Path) -> list[pathlib.Path]:
    if path.is_file():
        return [path]
    files = []
    for p in sorted(path.rglob("*")):
        if p.is_file() and not SKIP_DIRS.intersection(p.relative_to(path).parts):
            files.append(p)
    return files


def read_lines(path: pathlib.Path) -> list[str]:
    return path.read_text(encoding="utf-8-sig", errors="replace").splitlines()


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def required_lines(lines: list[str]) -> list[tuple[int, str, tuple[str, ...]]]:
    """(line number, text shown, accepted forms) for every line that must be carried."""
    need = []
    end = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end = i
                break
    skipping = False
    for i, raw in enumerate(lines):
        n = i + 1
        text = raw.strip()
        if not text:
            continue
        if end and i <= end:
            if i == 0 or i == end:
                continue
            indented = raw[:1] in (" ", "\t")
            if indented and skipping:
                continue
            skipping = False
            if not indented and text.startswith(SKIP_KEYS):
                skipping = True
                continue
            if not indented and text.startswith("description:"):
                value = text[len("description:"):].strip()
                if value in ("", ">", "|", ">-", "|-", ">+", "|+"):
                    continue  # block scalar: its indented lines are checked one by one
                need.append((n, unquote(value), (value, unquote(value), text)))
                continue
        need.append((n, text, (text,)))
    return need


def load_allow(path: pathlib.Path) -> set[str]:
    allowed = set()
    for n, raw in enumerate(read_lines(path), 1):
        if not raw.strip():
            continue
        if " # " not in raw:
            raise ValueError(f"{path}:{n}: no reason after ' # ': {raw.strip()}")
        line, reason = raw.rsplit(" # ", 1)
        if not reason.strip() or not line.strip():
            raise ValueError(f"{path}:{n}: empty line or reason: {raw.strip()}")
        allowed.add(line.strip())
    return allowed


def check(olds: list[pathlib.Path], news: list[pathlib.Path], allowed: set[str],
          loose: bool = False) -> int:
    new_files = [f for p in news for f in walk(p)]
    have = {line.strip() for f in new_files for line in read_lines(f)}
    if loose:
        have = {loosen(line) for line in have}
        allowed = {loosen(line) for line in allowed}
    missing_total = 0
    used = set()
    for old in olds:
        for f in walk(old):
            need = required_lines(read_lines(f))
            missing = []
            for n, shown, forms in need:
                if loose:
                    forms = tuple(loosen(form) for form in forms)
                if any(form in have for form in forms):
                    continue
                if any(form in allowed for form in forms):
                    used.update(form for form in forms if form in allowed)
                    continue
                missing.append((n, shown))
            out(f"{f.as_posix()}: {len(need) - len(missing)}/{len(need)} carried")
            for n, shown in missing:
                out(f"  L{n}: {shown}")
            missing_total += len(missing)
    for line in sorted(allowed - used):
        out(f"  note: allowed line not needed: {line}")
    out(f"{missing_total} line(s) missing" if missing_total else "every line carried")
    return 1 if missing_total else 0


def selftest() -> int:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="carry_check_"))
    old = tmp / "old.md"
    new = tmp / "new"
    new.mkdir()
    old.write_text("---\nname: x\nmetadata:\n  v: 1\ndescription: \"Says what it does\"\n---\n"
                   "# Title\n\n- one rule\n- dropped rule\n", encoding="utf-8")
    (new / "a.md").write_text("Says what it does\n  # Title\n", encoding="utf-8")
    (new / "b.md").write_text("- one rule\n", encoding="utf-8")
    allow = tmp / "allow.txt"
    allow.write_text("- dropped rule # merged into one rule\n", encoding="utf-8")
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fail = check([old], [new], set())
        ok = check([old], [new], load_allow(allow))
    if fail != 1 or ok != 0 or "L10: - dropped rule" not in buf.getvalue():
        out(buf.getvalue())
        out("selftest: carry_check broken")
        return 1
    out("selftest: missing line caught, allow list honored")
    return 0


def main(argv: list[str]) -> int:
    if argv == ["--selftest"]:
        return selftest()
    if not argv or "-h" in argv or "--help" in argv:
        out(__doc__.strip())
        return 0 if argv else 2
    olds, news, allow, loose = [], [], None, False
    target = olds
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--into":
            target = news
        elif a == "--loose":
            loose = True
        elif a == "--allow":
            if i + 1 >= len(argv):
                out("carry_check: --allow needs a file")
                return 2
            allow = pathlib.Path(argv[i + 1])
            i += 1
        else:
            target.append(pathlib.Path(a))
        i += 1
    if not olds or not news:
        out("carry_check: need at least one <old> and --into <new>")
        return 2
    for p in olds + news + ([allow] if allow else []):
        if not p.exists():
            out(f"carry_check: no such file or folder: {p}")
            return 2
    try:
        allowed = load_allow(allow) if allow else set()
    except ValueError as e:
        out(f"carry_check: {e}")
        return 2
    return check(olds, news, allowed, loose)


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
