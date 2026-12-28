#!/usr/bin/env python3
"""artifact_gate.py: scan a rendered artifact before it is handed over.

Usage:
  artifact_gate.py <file>... [--config FILE] [--place ship|send] [--json]
  artifact_gate.py --measure-stdin [--config FILE] [--place ship|send] [--json]
  artifact_gate.py --extract <file>

Reads the text a reader gets from a built file and runs two things on it:
  rows      the check library's rows for --place (default ship) from the merged checks.json
            next to brain.config.json (core/scripts/checks/lib.py), code rows left out
  measured  only when a layer adds a code row whose `in` is core/scripts/artifact_gate.py, group
            `measured` (core/scripts/checks/SCHEMA.md, code rows): on prose paragraphs, SAME_START (3 or more sentences
            in a row open with the same word), EVEN_LENGTH (5 or more sentences, mean 6 words
            or more, lengths within a 0.25 coefficient of variation) and, over the whole text,
            INLINE_HEADER (2 or more bullets that open with a bold label and a colon)

The measured check takes its tier, message and rule from its row, the rule from config
checks.<id>.rule first (core/scripts/checks/SCHEMA.md, `code` rows). With no such row at the place it
does not run, and a note says so. Its thresholds are config checks.<id>.<setting>:
sameStartRun, evenLengthCv, evenLengthMinSentences, evenLengthMinMean, inlineHeaderMin.

Extraction by extension: .md and .txt as is; .html and .htm with tags and styles stripped and
script content kept (a page that renders client side carries its copy in a script blob), its
comments and backticks blanked; .js the same; .pdf through pdftotext; .docx, .pptx and .xlsx
from their XML parts, text split over runs joined. UTF-16 is read by its byte order mark. HTML is measured from its <p> and <li> markup; .js, PDF and office files
are not measured, since their extracted text has lost the paragraph edges.

--measure-stdin runs only the measured check, on markdown from stdin.
--extract prints the extracted text and exits.

Every hit logs one fire line (<brain>/.pm-brain/mod-fires/<YYYY-MM>.jsonl, config fires.dir over
the default; the core/mods/shared/fires.ts format, mod "artifact-gate") and names its rule.
Exit 0 nothing blocks, 1 a block or an empty check library (nothing would be checked), 2 usage or
an unreadable file (an artifact that cannot be read is never cleared: a binary file, a PDF or
office file with no text in it). Python 3.9+, standard library only.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json, pathlib, re, shutil, subprocess, sys, zipfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "checks"))
sys.path.insert(1, str(HERE))
import lib  # noqa: E402
from deslop_structural import fence_step  # noqa: E402

SELF = "core/scripts/artifact_gate.py"
MOD = "artifact-gate"
PLACES = ("ship", "send")
DEFAULTS = {"sameStartRun": 3, "evenLengthCv": 0.25, "evenLengthMinSentences": 5,
            "evenLengthMinMean": 6, "inlineHeaderMin": 2}


class Unreadable(Exception):
    pass


# --- extraction ----------------------------------------------------------------------------

# A / after one of these opens a regex, not a division; so does one after an arrow or at the start.
_REGEX_AFTER = re.compile(r"(?:^|[(,=:\[!&|?{};+*%~^]|=>|\b(?:return|typeof|case|in|of|void|delete|throw|do|else))\s*$")
_REGEX = re.compile(r"/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\[\n])+/")


def strip_js_comments(text: str) -> str:
    """text with its // and /* */ comments blanked, strings, regexes and line count kept. When the
    walk ends inside a string or a comment the text did not parse, so the original comes back whole:
    a misparse over-scans, never under-scans."""
    out, i, n, quote = [], 0, len(text), None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "'\"`":
            quote = ch
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                return text
            out.append(re.sub(r"[^\n]", " ", text[i:end + 2]))
            i = end + 2
            continue
        elif ch == "/" and _REGEX_AFTER.search(text[max(0, i - 40):i]):
            m = _REGEX.match(text, i)
            if m:
                out.append(m.group(0))
                i = m.end()
                continue
        out.append(ch)
        i += 1
    return text if quote else "".join(out)


def script_text(text: str) -> str:
    """A script as the rows read it: comments blanked, and backticks too, since a template literal
    holds copy and the rows would leave `...` out as markdown code."""
    return strip_js_comments(text).replace("`", " ")


_SCRIPT_OR_COMMENT = re.compile(r"<!--.*?-->|<script\b[^>]*>(.*?)</script\s*>", re.S | re.I)
# A whole tag, attributes and all: in a script "i < n" and "a => b" are code, and the text between is no tag.
_ATTRS = r"""(?:\s+[\w:@.-]+(?:\s*=\s*(?:\\?"[^"<>]*"|\\?'[^'<>]*'|[^\s"'=<>]+))?)*\s*/?>"""
_SCRIPT_TAG = re.compile(r"</?[a-z][\w-]*" + _ATTRS, re.I)
# Tags that only style words inside a phrase: "pro<b>gress</b>" reads as one word.
_INLINE_TAG = re.compile(r"</?(?:b|i|em|strong|u|s|mark|small|sub|sup|font|ins|del|wbr)\b" + _ATTRS, re.I)
_PHRASE_TAG = re.compile(r"</?(?:a|span|code|abbr|cite|label|q|kbd|time)\b" + _ATTRS, re.I)


def _strip_tags(text: str, tag) -> str:
    """The words with the tags out: a styled word joins its neighbours, runs of spaces are one, and any
    tag that is not inline leaves two spaces, so no phrase reads across it."""
    text = _PHRASE_TAG.sub(" ", _INLINE_TAG.sub("", text))
    text = re.sub(r"[ \t]{2,}", " ", text)
    return tag.sub("  ", text)


def strip_html(text: str) -> str:
    """The words of a page: styles and tags out, script content in with its comments blanked,
    entities decoded, JSON rows split onto their own lines so a hit names a useful line."""
    text = re.sub(r"<style\b.*?</style\s*>", " ", text, flags=re.S | re.I)
    scripts = []

    def lift(m):
        if m.group(1) is None:
            return ""
        scripts.append(_strip_tags(script_text(m.group(1)), _SCRIPT_TAG))
        return "\0"

    text = _strip_tags(_SCRIPT_OR_COMMENT.sub(lift, text.replace("\0", " ")), re.compile(r"<[^>]+>", re.S))
    text = re.sub("\0", lambda m: f"  {scripts.pop(0)}  ", text)
    text = htmllib.unescape(text).replace("\\n", " ")
    return text.replace('","', '"\n"').replace("},{", "}\n{")


# Office text split over runs: the markup from one text element's end to the next one's start, when no
# paragraph, line break, tab, cell or shared string ends between them.
_RUN_GAP = re.compile(r"</((?:\w+:)?)t>(?:(?!</?\1(?:p|br|cr|tab|si|is|t)\b).)*<\1t(?:\s[^>]*)?>", re.S)


def read_text(path: pathlib.Path) -> str:
    """A text file's text: UTF-16 by its byte order mark, else UTF-8. Raises Unreadable on binary data."""
    data = path.read_bytes()
    utf16 = data.startswith((b"\xff\xfe", b"\xfe\xff"))
    text = data.decode("utf-16" if utf16 else "utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n")
    if "\0" in text:
        raise Unreadable(f"{path}: binary data, not text")
    return text


def extract(path: pathlib.Path) -> str:
    low = path.name.lower()
    try:
        if low.endswith(".pdf"):
            exe = shutil.which("pdftotext")
            if not exe:
                raise Unreadable(f"{path}: pdftotext not on PATH, cannot read a PDF")
            r = subprocess.run([exe, "-enc", "UTF-8", "-layout", str(path), "-"], capture_output=True,
                               text=True, encoding="utf-8", errors="replace")
            if r.returncode:
                raise Unreadable(f"{path}: pdftotext exit {r.returncode}")
            if not r.stdout.strip():
                raise Unreadable(f"{path}: no text layer (a scan or an image), read it by eye")
            return r.stdout
        if low.endswith((".docx", ".pptx", ".xlsx")):
            with zipfile.ZipFile(path) as z:
                parts = [re.sub(r"<[^>]+>", " ", _RUN_GAP.sub("", z.read(n).decode("utf-8", "replace")))
                         for n in sorted(z.namelist()) if n.endswith(".xml")]
            text = "\n".join(htmllib.unescape(p) for p in parts)
            if not text.strip():
                raise Unreadable(f"{path}: no text in it")
            return text
        raw = read_text(path)
    except (OSError, zipfile.BadZipFile) as e:
        raise Unreadable(f"{path}: {e}") from e
    if low.endswith((".html", ".htm")):
        return strip_html(raw)
    if low.endswith(".js"):
        return script_text(raw)
    return raw


# --- measured voice ------------------------------------------------------------------------

_BULLET = re.compile(r"^\s*([*+-]|\d+[.)])\s+\S")
_NONPROSE = re.compile(r"^\s*(#{1,6}\s|\||>|<|-{3,}\s*$|={3,}\s*$)")
_CODE_SPAN = re.compile(r"`[^`\n]*`")
_LINK = re.compile(r"\[([^\]\n]*)\]\([^)\s]*\)")
_BOUND = re.compile(r"[.!?][\"')\]*]{0,3}\s+(?=[A-Z(\"'*])")
_TAIL = re.compile(r"([A-Za-z0-9.]+)$")
_FIRST = re.compile(r"^[\"'(*_\[]*([A-Za-z][A-Za-z'-]*)")
_ABBREV = {"e.g", "i.e", "etc", "vs", "approx", "no", "fig", "cf", "al", "inc", "ltd", "corp", "dr",
           "mr", "ms", "jr", "sr", "st", "q1", "q2", "q3", "q4", "est", "min", "max", "avg", "incl",
           "u.s", "a.m", "p.m"}
INLINE_HEADER = re.compile(r"^[ \t]*(?:[+*-]|[0-9]+[.)])[ \t]+\*\*[^*\n]{1,60}?(?::\*\*|\*\*[ \t]*:)")
INLINE_HEADER_HTML = re.compile(
    r"<li\b[^>]*>\s*(?:<p\b[^>]*>\s*)?<(strong|b)\b[^>]*>[^<]{1,60}?(?::\s*</\1>|</\1>\s*:)", re.I)


def sentences(s: str) -> list[str]:
    """A full stop after an abbreviation, a single letter or a bare number does not end a sentence."""
    out, last = [], 0
    for m in _BOUND.finditer(s):
        if s[m.start()] == ".":
            tail = _TAIL.search(s[:m.start() + 1])
            token = tail.group(1).rstrip(".").lower() if tail else ""
            bare = token.strip(".")
            if not bare or token in _ABBREV or (len(bare) == 1 and bare.isalpha()) or bare.isdigit():
                continue
        if s[last:m.end()].strip():
            out.append(s[last:m.end()].strip())
        last = m.end()
    if s[last:].strip():
        out.append(s[last:].strip())
    return out


def _plain(s: str) -> str:
    # A code span counts as one word with no letters, so it never opens a run of same starts.
    return _LINK.sub(r"\1", _CODE_SPAN.sub("0", s)).replace("**", "").replace("__", "")


def paragraphs(text: str, markup: str | None = None) -> list[tuple[int, str]]:
    """[(line, paragraph)]. Markdown: blank-line blocks, fences, headings, tables, quotes and
    bullet runs left out. HTML (markup given): each <p>, tags stripped."""
    out: list[tuple[int, str]] = []
    if markup is not None:
        for m in re.finditer(r"<p\b[^>]*>(.*?)</p\s*>", markup, flags=re.S | re.I):
            body = " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", m.group(1))).split())
            if body:
                out.append((markup.count("\n", 0, m.start()) + 1, body))
        return out
    run: list[str] = []
    start, fence, in_list = 0, None, False

    def flush():
        if run:
            out.append((start, _plain(" ".join(run))))
        run.clear()

    for n, line in enumerate(text.split("\n"), 1):
        fence, mark = fence_step(line, fence)
        if mark:
            flush()
            continue
        if fence:
            continue
        if not line.strip():
            flush()
            in_list = False
            continue
        if _BULLET.match(line):
            flush()
            in_list = True
            continue
        if in_list and line[:1].isspace():
            continue
        in_list = False
        if _NONPROSE.match(line):
            flush()
            continue
        if not run:
            start = n
        run.append(line.strip())
    flush()
    return out


def _first(s: str) -> str:
    m = _FIRST.match(s)
    return m.group(1).lower() if m else ""


def measure_paragraph(para: str, cfg: dict | None = None) -> list[tuple[str, str]]:
    """[(kind, detail)] for one paragraph: SAME_START, EVEN_LENGTH."""
    c = dict(DEFAULTS, **(cfg or {}))
    hits, sents, i = [], sentences(para), 0
    while i < len(sents):
        w, j = _first(sents[i]), i + 1
        while w and j < len(sents) and _first(sents[j]) == w:
            j += 1
        if w and j - i >= c["sameStartRun"]:
            word = _FIRST.match(sents[i]).group(1)
            hits.append(("SAME_START", f'{j - i} sentences in a row start with "{word}": "{sents[i][:90]}"'))
        i = max(j, i + 1)
    if len(sents) >= c["evenLengthMinSentences"]:
        counts = [len(s.split()) for s in sents]
        mean = sum(counts) / len(counts)
        if mean >= c["evenLengthMinMean"]:
            sd = (sum((x - mean) ** 2 for x in counts) / len(counts)) ** 0.5
            if sd / mean < c["evenLengthCv"]:
                hits.append(("EVEN_LENGTH", f"{len(sents)} sentences all {min(counts)} to {max(counts)} "
                                            f'words long: "{sents[0][:90]}"'))
    return hits


def inline_headers(text: str, markup: str | None = None, cfg: dict | None = None) -> list[tuple[int, str]]:
    """[(line, bullet)] when inlineHeaderMin or more bullets open with a bold label, else []."""
    c = dict(DEFAULTS, **(cfg or {}))
    if markup is not None:
        found = [(markup.count("\n", 0, m.start()) + 1, " ".join(m.group(0).split()))
                 for m in INLINE_HEADER_HTML.finditer(markup)]
    else:
        found, fence = [], None
        for n, line in enumerate(text.split("\n"), 1):
            fence, mark = fence_step(line, fence)
            if mark:
                continue
            m = None if fence else INLINE_HEADER.match(line)
            if m:
                found.append((n, m.group(0).strip()))
    return found if len(found) >= c["inlineHeaderMin"] else []


def measure(text: str, markup: str | None = None, cfg: dict | None = None) -> list[dict]:
    """Measured hits [{kind, line, match}] on markdown text, or on HTML markup when given."""
    out = [{"kind": k, "line": n, "match": d}
           for n, para in paragraphs(text, markup) for k, d in measure_paragraph(para, cfg)]
    out += [{"kind": "INLINE_HEADER", "line": n, "match": b} for n, b in inline_headers(text, markup, cfg)]
    return out


# --- config, rows, fires -------------------------------------------------------------------

def measured_rows(rows, place: str) -> list[dict]:
    return [r for r in rows if r["match"] == "code" and r.get("in") == SELF
            and r.get("group", "measured") == "measured" and place in r.get("tiers", {})]


def settings(config: dict, cid: str) -> dict:
    c = ((config.get("checks") or {}).get(cid) or {})
    return {k: c[k] for k in DEFAULTS if isinstance(c, dict) and isinstance(c.get(k), (int, float))}


def fire(config: dict, check: str, answer: str, rule, detail: str = "") -> None:
    """One line in the fire log, the core/mods/shared/fires.ts format (lib.write_fire). Never raises."""
    lib.write_fire(str((config.get("fires") or {}).get("dir") or ""), MOD, check, answer, rule, detail)


# --- the scan ------------------------------------------------------------------------------

def measured_source(path: pathlib.Path | None, text: str):
    """(text, markup) to measure, or None when this kind of file is not measured."""
    low = path.name.lower() if path else ""
    if low.endswith((".html", ".htm")):
        return text, read_text(path)
    if low.endswith((".js", ".pdf", ".docx", ".pptx", ".xlsx")):
        return None
    if re.search(r"<\s*(!doctype|html|body|div|section|main)\b", text, re.I):
        return None
    return text, None


def scan(text: str, rows, config: dict, place: str = "ship", path: pathlib.Path | None = None,
         library: bool = True) -> tuple[list[dict], list[str]]:
    """(hits, notes). Each hit: id, group, answer, line, match, message, rule."""
    hits, notes = [], []
    if library:
        for h in lib.run_checks(rows, text, place, config=config):
            hits.append({k: h[k] for k in ("id", "group", "answer", "line", "match", "message", "rule")})
    mrows = measured_rows(rows, place)
    if not mrows:
        notes.append(f"no code row with in {SELF} at place {place}: measured check not run")
    src = measured_source(path, text) if mrows else None
    if mrows and src is None:
        notes.append(f"{path.name if path else 'text'}: not measured (no paragraph edges)")
    for row in mrows if src is not None else ():
        for m in measure(src[0], src[1], settings(config, row["id"])):
            hits.append({"id": row["id"], "group": row.get("group", "measured"), "answer": row["tiers"][place],
                         "line": m["line"], "match": f'{m["kind"]}: {m["match"]}',
                         "message": row["message"].replace("{match}", m["match"]),
                         "rule": lib.rule_of(row, config)})
    return hits, notes


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="artifact_gate.py", add_help=True)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--config")
    ap.add_argument("--place", default="ship", choices=PLACES)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--measure-stdin", action="store_true")
    ap.add_argument("--extract")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2
    if a.extract:
        try:
            sys.stdout.write(extract(pathlib.Path(a.extract)))
        except Unreadable as e:
            print(f"artifact_gate: {e}", file=sys.stderr)
            return 2
        return 0  # the extracted text is on stdout
    if not a.files and not a.measure_stdin:
        print("artifact_gate: name a file, or --measure-stdin", file=sys.stderr)
        return 2
    import ship  # the one config lookup and row loader (core/mods/shared/brain-config.ts order)
    try:
        cpath = ship.find_config(a.config, pathlib.Path(a.files[0]).resolve() if a.files else pathlib.Path.cwd() / "x")
    except Exception as e:  # noqa: BLE001  ship.Usage on a missing --config
        print(f"artifact_gate: {e}", file=sys.stderr)
        return 2
    config = json.loads(cpath.read_text("utf-8-sig")) if cpath else {}
    ship.resolve_fires(config, ship.brain_root(cpath, config))
    rows, rows_note = ship.load_rows(cpath)
    if not rows:
        print(f"artifact_gate: NOT CLEARED: the check library is empty ({rows_note}), so nothing would be "
              "checked. Add rows to company/checks.json (core/scripts/checks/SCHEMA.md).", file=sys.stderr)
        return 1
    results, code = [], 0
    if a.measure_stdin and hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    targets = [(None, sys.stdin.read())] if a.measure_stdin else []
    for f in a.files:
        p = pathlib.Path(f)
        try:
            targets.append((p, extract(p)))
        except Unreadable as e:
            results.append({"file": f, "error": str(e), "hits": [], "notes": []})
            code = 2
    for p, text in targets:
        hits, notes = scan(text, rows, config, a.place, p, library=not a.measure_stdin)
        name = p.as_posix() if p else "<stdin>"
        for h in hits:
            fire(config, h["id"], h["answer"], h["rule"], f"{name}:{h['line']} {h['match']}")
            if h["answer"] == "block" and code == 0:
                code = 1
        results.append({"file": name, "hits": hits, "notes": notes})
    if a.json:
        print(json.dumps({"rows": rows_note, "place": a.place, "results": results}, ensure_ascii=False, indent=1))
        return code
    print(f"artifact_gate: {rows_note}; place {a.place}")
    for r in results:
        if r.get("error"):
            print(f"{r['file']}: UNREADABLE, not cleared: {r['error']}")
            continue
        for n in r["notes"]:
            print(f"{r['file']}: note: {n}")
        for h in r["hits"]:
            print(f"{r['file']}:{h['line']}: {h['answer']}: {h['id']}"
                  f"{'/' + h['group'] if h['group'] else ''}: {h['message']} [{h['match']}]"
                  f"{'  (' + h['rule'] + ')' if h['rule'] else ''}")
        if not r["hits"]:
            print(f"{r['file']}: clean")
    print({0: "artifact_gate: nothing blocks", 1: "artifact_gate: BLOCKED, do not hand over",
           2: "artifact_gate: a file could not be read, not cleared"}[code])
    return code


if __name__ == "__main__":
    raise SystemExit(main())
