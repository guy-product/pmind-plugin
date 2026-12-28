#!/usr/bin/env python3
"""Keep only the answer lines that cite a source; "Not in the sources." when none is left.

  py -3 core/scripts/answer_check.py <answer.md> [--brain <root>] [--write]   (python3 on Mac and Linux)

For a lookup answer (core/rules/sources-and-homes.md § Lookup asks). Each bullet, each table row, and each
sentence of a plain paragraph, wrapped lines joined, is kept only when it cites at least one source that
holds up (a source written after a sentence's full stop is that sentence's; a sentence that opens with a
lowercase Latin letter counts as part of the one before it):
  - a relative markdown link to a file that exists (resolved from the answer file, then the brain root)
  - a backticked brain path with a folder and an extension that exists, optionally with "§ Section"
    inside or after the backticks
  - a tag that names an outside source: [src: said|relayed|measured, ...], [src: code, ...],
    [src: local:...]
[src: hunch], [src: chat only] and [src: known pattern] are not sources for a lookup, nor is a web
link, which stays as written in a kept line. A link whose target does not exist is struck from the
line; a line left with no source is dropped. A table with a kept row keeps its header rows. A heading
with nothing kept under it goes too. A gap line, "Not in the
sources: <what>", stays beside a cited line: a partial answer has to name what is missing. When no
cited line is kept, the answer is "Not in the sources."

Prints the kept answer on stdout and one line per drop on stderr; --write puts the kept answer
back into the file. Exit 0 when something is kept, 1 when the answer is "Not in the sources.",
2 on a usage error. A run that drops lines logs one fire line per drop reason (check answer-check,
answer warn); "Not in the sources." logs one block line (core/scripts/checks/lib.py § Fire log,
the brain.config.json found from the answer file, then --brain). Python 3, standard library only.
"""
import re, sys
from pathlib import Path
from urllib.parse import unquote

NOT_IN = "Not in the sources."
LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
TICK_RE = re.compile(r"`([^`\s]+/[^`\s]+\.[A-Za-z0-9]+)(?:\s+§[^`]*)?`")
TAG_RES = (
    re.compile(r"\[src:\s*(?:said|relayed|measured)\s*,\s*[^,\]]+,\s*\d{4}-\d{2}-\d{2}\s*\]", re.I),
    re.compile(r"\[src:\s*code\s*,\s*[^\s,\]]+:\d+[^\]]*\]", re.I),
    re.compile(r"\[src:\s*local:[A-Za-z0-9_-]+/[^\]\s][^\]]*\]", re.I),
)
BULLET_RE = re.compile(r"^(\s*)(?:[-*+]|\d+\.)\s+")
HEADING_RE = re.compile(r"^#{1,6}\s")
GAP_RE = re.compile(r"^\s*(?:(?:[-*+]|\d+\.)\s+)?\**not in the sources:\**\s*\S", re.I)
# A new sentence opens with a digit, a quote or bracket, or any letter but a lowercase Latin one (Hebrew included).
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[^\Wa-z_]|[\"'(\[`])")
NUMBER_ABBREV_RE = re.compile(r"(?:^|[\s(])(?:[Nn]os?|[Ff]igs?|[Aa]pprox|vs|ca|cf|v|ver|vol|[Ss]ec|pp?|[Cc]h|min|max|avg|est|incl|etc|al"
                              r"|e\.g|i\.e|a\.m|p\.m|U\.S|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\.$")
# Sources at the start of a split-off sentence, with nothing or a new sentence after them: they close the one before.
TRAILING_CITE_RE = re.compile(
    r"(?:\(?(?:\[src:[^\]]*\]|\[[^\]]*\]\([^)]*\)|`[^`\s]+/[^`]+`(?:\s+§[^.\n\[]*)?)\)?[.,;]?\s*)+(?=$|[^\Wa-z_]|[\"'(])")
TABLE_RULE_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*(?::?-+:?\s*)?$")
BREAK_RE = re.compile(r"^\s*(?:$|#{1,6}\s|\||```|~~~)")   # a line that never continues the one above it
URL_RE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


def resolves(target, base, root, allowed=None):
    if URL_RE.match(target) or target.startswith("#"):
        return False
    path = unquote(target.split("#", 1)[0])
    return bool(path) and any(p.exists() and (allowed is None or allowed(p)) for p in (base / path, root / path))


def judge(unit, base, root, allowed=None):
    """(kept text or None, reason). allowed(path), when given, says which existing files count as sources."""
    broken = []

    def strike(m):
        if URL_RE.match(m.group(2)) or resolves(m.group(2), base, root, allowed):
            return m.group(0)
        broken.append(m.group(2))
        return m.group(1)

    text = LINK_RE.sub(strike, unit)
    cites = sum(1 for _, target in LINK_RE.findall(text) if resolves(target, base, root, allowed))
    cites += sum(1 for t in TICK_RE.findall(text) if resolves(t, base, root, allowed))
    cites += sum(1 for rx in TAG_RES if rx.search(text))
    if cites:
        return text, ""
    return None, f"broken link {broken[0]}" if broken else "no source"


def blocks(lines):
    """The lines, each bullet and each paragraph joined with the lines it wraps over."""
    out, open_ = [], False
    for line in lines:
        if open_ and not BREAK_RE.match(line) and not BULLET_RE.match(line):
            out[-1] += "\n" + line
            continue
        out.append(line)
        open_ = not BREAK_RE.match(line)
    return out


def split_sentences(para):
    """Cut at each sentence start; "No. 5" and "approx. 40" are not one."""
    out, last = [], 0
    for m in SENTENCE_RE.finditer(para):
        if para[m.end()].isdigit() and NUMBER_ABBREV_RE.search(para[last:m.start()]):
            continue
        out.append(para[last:m.start()])
        last = m.end()
    return out + [para[last:]]


def sentences(para):
    """The sentences of a paragraph; a source after a sentence's full stop stays with that sentence."""
    out = []
    for part in split_sentences(para):
        m = TRAILING_CITE_RE.match(part) if out else None
        if m:
            out[-1] += " " + m.group(0).rstrip()
            part = part[m.end():]
        if part:
            out.append(part)
    return out


def check(text, base, root, allowed=None):
    """(kept lines, drops)."""
    kept, drops, cited = [], [], False

    def keep(u):
        nonlocal cited
        k, why = judge(u, base, root, allowed)
        if k is None and GAP_RE.match(u):
            return LINK_RE.sub(r"\1", u)
        cited = cited or k is not None
        if k is None:
            drops.append(f"dropped ({why}): {' '.join(u.split())[:80]}")
        return k

    units = blocks(text.splitlines())
    head = []     # the header and separator rows of the table being read, until a row of it is kept
    for i, block in enumerate(units):
        table = block.lstrip().startswith("|")
        if table and i + 1 < len(units) and TABLE_RULE_RE.match(units[i + 1]) and not TABLE_RULE_RE.match(block):
            head = [block, units[i + 1]]
            continue
        if table and TABLE_RULE_RE.match(block) and len(head) == 2 and head[1] == block:
            continue
        if not table:
            head = []
        if not block.strip() or HEADING_RE.match(block):
            kept.append(block)
            continue
        parts = [k for k in map(keep, [block] if table or BULLET_RE.match(block) else sentences(block)) if k is not None]
        if parts:
            kept += head
            head = []
            kept.append(" ".join(parts))
    # a heading with nothing kept under it goes too
    out = []
    for i, line in enumerate(kept):
        if HEADING_RE.match(line):
            level = len(line) - len(line.lstrip("#"))
            rest = kept[i + 1:]
            body = []
            for nxt in rest:
                if HEADING_RE.match(nxt) and len(nxt) - len(nxt.lstrip("#")) <= level:
                    break
                body.append(nxt)
            if not any(b.strip() and not HEADING_RE.match(b) for b in body):
                continue
        out.append(line)
    if not cited:
        return [NOT_IN], drops
    while out and not out[-1].strip():
        out.pop()
    return out, drops


def log_fires(starts, kept, drops, name):
    """The fire lines for one run (lib.fire_lines). Never raises, prints nothing."""
    if kept == [NOT_IN]:
        fires = [("answer-check", "block", f"not in the sources: {name}")]
    else:
        kinds = {}
        for d in drops:
            m = re.match(r"dropped \((broken link|no source)", d)
            k = m.group(1) if m else "dropped"
            kinds[k] = kinds.get(k, 0) + 1
        fires = [("answer-check", "warn", f"{k} x{n}: {name}") for k, n in kinds.items()]
    if not fires:
        return
    try:
        checks = str(Path(__file__).resolve().parent / "checks")
        if checks not in sys.path:
            sys.path.insert(1, checks)
        import lib
        lib.fire_lines(starts, "answer_check", fires)
    except Exception:  # noqa: BLE001  a failed log changes no answer
        pass


def main(argv):
    args = list(argv)
    write = "--write" in args
    if write:
        args.remove("--write")
    root = Path.cwd()
    if "--brain" in args:
        i = args.index("--brain")
        if i + 1 >= len(args):
            print(__doc__, file=sys.stderr)
            return 2
        root = Path(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1 or not Path(args[0]).is_file():
        print(__doc__, file=sys.stderr)
        return 2
    f = Path(args[0]).resolve()
    kept, drops = check(f.read_text(encoding="utf-8-sig"), f.parent, root.resolve())
    for d in drops:
        print(d, file=sys.stderr)
    log_fires([f, root], kept, drops, f.name)
    result = "\n".join(kept) + "\n"
    if write:
        f.write_text(result, encoding="utf-8")
    sys.stdout.write(result)
    return 1 if kept == [NOT_IN] else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    raise SystemExit(main(sys.argv[1:]))
