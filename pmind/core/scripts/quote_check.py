#!/usr/bin/env python3
"""Check every quoted customer or participant line against its transcript.

  py -3 core/scripts/quote_check.py <file or folder> ... [--source <file>]... [--root <brain>]
                                     [--threshold 0.75] [--fails]          (python3 on Mac and Linux)

For a call digest, insight, VOC row, PRD or deck draft. A quote is
  - an inline "..." or curly-quoted span of 20+ characters (the provenance hook's QUOTE_RE and
    QUOTE_MIN), or
  - a > blockquote block of 20+ characters with no inline quote of its own,
and it is checked when it is attributed: its line or block links a source/ file, carries a
[src: said|relayed, <speaker>, ...] tag whose speaker is not the owner (personal/PERSONAL.md
"- Name:"; the owner's own chat words are not a participant quote), or a participant cite like [P02 ~14:30], or (blockquote) holds or
is followed by a by-line ("-- Name", or the Name after an en or em dash). In a call or meeting
digest every source/ link in the file counts for every line, as in the hook; every --source file
counts for every quote of the file, attributed or not.

Each quote gets one status:
  VERIFIED    word for word in one transcript after the hook's fold (case, spacing, curly quotes,
              dashes, niqqud). "..." or [...] may cut it into parts: each part must be found, in
              order, each within 400 characters of the one before (one passage, never stitched
              from across the call).
  PARAPHRASE  not word for word, but a window of the transcript matches above --threshold
              (difflib ratio on words, default 0.75); the closest span is shown. Parts that are all
              in the transcript but out of order or far apart are a stitched quote: PARAPHRASE too.
  NOT FOUND   below the threshold in every transcript, or no transcript linked or given.
A PARAPHRASE shown as a quote fails unless its line says "paraphrase".

Prints one table (file, line, status, quote, source, closest span or note) and a count line.
Exit 0 when nothing fails, 1 on any NOT FOUND or unlabelled PARAPHRASE, 2 on a usage error.
--fails prints only the failing rows (brain-audit). Python 3, standard library only.

The verbatim rule at write time stays in .claude/hooks/validate_brain_file.py (it blocks a quote
missing word for word from the source/ file its line links); this script reuses its parsing and
adds the fuzzy match, blockquotes, the stitch rule, --source and the report.
"""
from __future__ import annotations

import argparse, difflib, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / ".claude" / "hooks"))
import validate_brain_file as hook  # noqa: E402

THRESHOLD = 0.75
STITCH_GAP = 400
SAID_RE = re.compile(r"\[src:\s*(?:said|relayed)\s*,\s*([^,\]]+)", re.I)
CITE_RE = re.compile(r"\[P\d+\b[^\]]*\]")
OWNER_RE = re.compile(r"^- Name:[ \t]*(.+?)\s*$", re.M)
OWNERS = {}
BY_LINE_RE = re.compile(r"^\s*(?:--|\u2014|\u2013)\s*\**[A-Z\u0590-\u05FF][^|]{0,60}$")
# The same by-line at the end of a quote's last line, after its closing mark: > "We pay double." -- Dana, Acme
END_BY_LINE_RE = re.compile(r"(?<=[\"'\u201d\u2019.!?*_])\s+(?:--|\u2014|\u2013)\s*\**[A-Z\u0590-\u05FF][^|]{0,59}[^|.!?\s]\s*$")
WORD_RE = re.compile(r"\w+(?:'\w+)?")
PARA_RE = re.compile(r"\bparaphras", re.I)


def strip_line(line):
    """The hook's cleaning: no closing-post quotes, code spans or link targets; table pipes unescaped."""
    text = re.sub(r"`[^`]*`", "", hook.CLOSED_RE.sub("", line)).replace("\\|", "|")
    return re.sub(r"\]\([^)]*\)", "]", text)


def owner(root):
    """The brain owner's first name from personal/PERSONAL.md "- Name:", folded; "" when unset."""
    if root not in OWNERS:
        try:
            m = OWNER_RE.search((root / "personal" / "PERSONAL.md").read_text(encoding="utf-8-sig"))
        except OSError:
            m = None
        name = m.group(1) if m and "<" not in m.group(1) else ""
        OWNERS[root] = hook.fold(name.split()[0]) if name.strip() else ""
    return OWNERS[root]


def attributed(text, root):
    """A participant cite, or a said/relayed tag naming someone other than the owner (the owner's
    own chat words are not a customer or participant quote)."""
    if CITE_RE.search(text):
        return True
    skip = {owner(root), "owner", "the owner", ""}
    for m in SAID_RE.finditer(text):
        who = hook.fold(m.group(1))
        if who not in skip and (who.split() or [""])[0] not in skip:
            return True
    return False


def quotes_in(lines, path, root, extra):
    """(line no, quote, targets, labelled) for every attributed quote in the file."""
    rel = None
    try:
        rel = path.resolve().relative_to(root)
    except ValueError:
        pass
    digest = bool(rel) and any(rel.parts[:len(d)] == d for d in hook.DIGEST_DIRS)
    file_wide = [f for ln in lines for f in hook.source_targets(ln, path, root)] if digest else []
    out = []
    i, start = 0, hook.body_start(lines)
    while i < len(lines):
        if i < start:
            i += 1
            continue
        line = lines[i]
        if line.lstrip().startswith(">"):
            j = i
            while j < len(lines) and lines[j].lstrip().startswith(">"):
                j += 1
            block = lines[i:j]
            after = lines[j] if j < len(lines) else ""
            out += block_quotes(i + 1, block, after, path, root, file_wide, extra)
            i = j
            continue
        out += inline_quotes(i + 1, line, line, path, root, file_wide, extra)
        i += 1
    return out


def missing_sources(line, path, root):
    """Links on the line into source/ whose file is gone: the quote names a source, and it cannot be checked."""
    out = []
    for t in hook.LINK_RE.findall(line):
        if re.match(r"^[a-z][a-z0-9+.-]*:", t, re.I) or t.startswith("#"):
            continue
        f = (path.parent / t.split("#", 1)[0]).resolve()
        if (root / "source").resolve() in f.parents and not f.exists():
            out.append(f)
    return out


def inline_quotes(n, line, context, path, root, file_wide, extra):
    targets = list(dict.fromkeys(hook.source_targets(context, path, root) + file_wide + extra)) or missing_sources(context, path, root)
    if not (targets or attributed(context, root)):
        return []
    labelled = bool(PARA_RE.search(context))
    out = []
    for m in hook.QUOTE_RE.finditer(strip_line(line)):
        quote = m.group(1) or m.group(2)
        if len(hook.fold(quote)) >= hook.QUOTE_MIN:
            out.append((n, quote, targets, labelled))
    return out


def block_quotes(n, block, after, path, root, file_wide, extra):
    body = [re.sub(r"^\s*>\s?", "", b) for b in block]
    by_line = bool(BY_LINE_RE.match(after))
    context = " ".join(body) + " " + (after if (by_line or hook.source_targets(after, path, root)
                                                 or attributed(after, root)) else "")
    targets = list(dict.fromkeys(hook.source_targets(context, path, root) + file_wide + extra)) or missing_sources(context, path, root)
    by_in = any(BY_LINE_RE.match(b) or END_BY_LINE_RE.search(b) for b in body)
    if not (targets or attributed(context, root) or by_line or by_in):
        return []
    inner = [q for b in body for q in inline_quotes(n, b, context, path, root, file_wide, extra)]
    if inner:
        return inner
    kept = [END_BY_LINE_RE.sub("", b) for b in body if not BY_LINE_RE.match(b)]
    text = strip_line(" ".join(kept))
    text = re.sub(r"\[\s*(?:\.{3}|\u2026)\s*\]", "...", text)     # left-out text, not a tag
    text = re.sub(r"\[[^\]]*\]", " ", text)
    text = re.sub(r"[*_]{1,3}", "", text).strip().strip('"\u201c\u201d').strip()
    if len(hook.fold(text)) < hook.QUOTE_MIN:
        return []
    return [(n, text, targets, bool(PARA_RE.search(context)))]


def words(text):
    return WORD_RE.findall(hook.fold(text))


def in_order(parts, body):
    """True when every part is in body, in order, each within STITCH_GAP of the one before."""
    def fits(k, after):
        if k == len(parts):
            return True
        at = body.find(parts[k], 0 if k == 0 else after)
        while at != -1:
            if k > 0 and at - after > STITCH_GAP:
                return False
            if fits(k + 1, at + len(parts[k])):
                return True
            at = body.find(parts[k], at + 1)
        return False
    return fits(0, 0)


def closest(quote_words, body_words):
    """(ratio, span) of the window of body_words most like quote_words."""
    n = len(quote_words)
    if not n or not body_words:
        return 0.0, ""
    sm = difflib.SequenceMatcher(None, autojunk=False)
    sm.set_seq2(quote_words)
    best, span = 0.0, ""
    for size in sorted({n, max(1, n - n // 4), n + n // 4}):
        for s in range(0, max(1, len(body_words) - size + 1)):
            window = body_words[s:s + size]
            sm.set_seq1(window)
            if sm.real_quick_ratio() <= best or sm.quick_ratio() <= best:
                continue
            r = sm.ratio()
            if r > best:
                best, span = r, " ".join(window)
    return best, span


def judge(quote, targets, cache, threshold):
    """(status, target name or "", note)."""
    if not targets:
        return "NOT FOUND", "", "no transcript linked or given"
    if not any(f.is_file() for f in targets):
        return "NOT FOUND", targets[0].name, "the linked source file is missing"
    for f in targets:
        if f not in cache:
            try:
                raw = f.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                raw = ""
            cache[f] = (hook.fold(raw), words(raw))
    parts = [p for p in (hook.fold(x) for x in hook.QUOTE_CUT_RE.split(quote)) if p]
    if not parts:
        return "NOT FOUND", "", "nothing but bracketed text"
    for f in targets:
        if in_order(parts, cache[f][0]):
            return "VERIFIED", f.name, ""
    for f in targets:
        if all(p in cache[f][0] for p in parts):
            return "PARAPHRASE", f.name, "stitched: its parts are out of order or far apart in the source"
    qw = words(" ".join(parts))
    best = (0.0, "", None)
    for f in targets:
        r, span = closest(qw, cache[f][1])
        if r > best[0]:
            best = (r, span, f)
    r, span, f = best
    if r >= threshold:
        return "PARAPHRASE", f.name, f"{r:.2f} closest: {span[:90]}"
    return "NOT FOUND", (f.name if f else targets[0].name), f"best {r:.2f}" + (f": {span[:70]}" if span else "")


def md_files(paths):
    for p in paths:
        if p.is_dir():
            yield from sorted(x for x in p.rglob("*.md") if x.is_file())
        elif p.is_file():
            yield p


def check_file(path, root, extra, threshold, cache):
    """Rows (line, status, quote, source, note, fails) for one file."""
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    rows = []
    for n, quote, targets, labelled in quotes_in(hook.clean_lines(text), path, root, extra):
        status, src, note = judge(quote, targets, cache, threshold)
        fails = status == "NOT FOUND" or (status == "PARAPHRASE" and not labelled)
        if status == "PARAPHRASE" and labelled:
            note = ("labelled paraphrase; " + note).strip("; ")
        rows.append((n, status, quote, src, note, fails))
    return rows


def cell(s, width):
    s = re.sub(r"\s+", " ", s).replace("|", "\\|")
    return s if len(s) <= width else s[:width - 3] + "..."


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--source", action="append", type=Path, default=[], help="a transcript for every quote")
    ap.add_argument("--root", type=Path, help="brain root (default: found from each file up, else cwd)")
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--fails", action="store_true", help="print only failing rows")
    a = ap.parse_args(argv)
    missing = [p for p in a.paths + a.source if not p.exists()]
    if missing:
        print(f"quote_check: no such file or folder: {missing[0]}", file=sys.stderr)
        return 2
    extra = [s.resolve() for s in a.source]
    cache, rows = {}, []
    for f in md_files(a.paths):
        f = f.resolve()
        root = (a.root.resolve() if a.root else None) or hook.find_root(f) or Path.cwd().resolve()
        try:
            name = f.relative_to(root).as_posix()
        except ValueError:
            name = f.name
        rows += [(name, *r) for r in check_file(f, root, extra, a.threshold, cache)]
    shown = [r for r in rows if r[-1]] if a.fails else rows
    if shown:
        print("| File | Line | Status | Quote | Source | Closest span or note |")
        print("| --- | --- | --- | --- | --- | --- |")
        for name, n, status, quote, src, note, _f in shown:
            print(f"| {cell(name, 60)} | {n} | {status} | \"{cell(quote, 70)}\" | {cell(src, 40)} | {cell(note, 110)} |")
    count = lambda s: sum(1 for r in rows if r[2] == s)
    para_fail = sum(1 for r in rows if r[2] == "PARAPHRASE" and r[-1])
    print(f"{len(rows)} quotes: {count('VERIFIED')} verified, {count('PARAPHRASE')} paraphrase "
          f"({para_fail} not labelled), {count('NOT FOUND')} not found")
    return 1 if any(r[-1] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
