#!/usr/bin/env python3
"""Check a data-pull folder before its answer goes out (data-pull skill, step 8).

  py -3 core/scripts/pull_check.py <pull folder> [--answer <answer.md>]   (python3 on Mac and Linux)

Fails when:
  - README.md is missing, or its "- Checked by:" line is empty, a <...> placeholder, spread over
    sub-bullets, or its verdict, the first pass or fail after the date, is not a pass (step 6 not done)
  - the folder holds a subfolder (a scratch/ folder of check queries) or a file not named
    NN-<name>.<ext>, README.md, answer.md and hidden system files (.DS_Store) aside
  - a query file (NN-<name>.sql, or NN-<name>.request.md on the analytics route) has no raw output
    next to it (NN-<name>.tsv, .csv or .json), or the output is empty or a header with no row
  - an output file has no query file
  - an output has no re-run file next to it (NN-<name>.rerun.tsv next to NN-<name>.tsv: step 6, the
    reviewer's re-run of the saved query), or the re-run differs from the saved output. TSV and CSV
    compare the header and the rows in any order (a query without ORDER BY may return rows in another
    order); JSON compares the parsed value. A re-run file is a review file only: never a source of an
    answer number, and a re-run file with no saved output fails. One exception: an analytics request whose
    answer says "not re-run: pasted export" needs no re-run file; that answer goes out as a lead
  - the README does not name every query file
  - the README has no "- Answer query:" line naming a query file of the folder, or no "- Answer shape:"
    line; the answer query's output has a context row (a total, subtotal, "all", overall, difference
    or info row) or uses ROLLUP, CUBE or GROUPING SETS; or the shape pins a row count ("3 rows",
    "1 row") and the output holds a different number of rows. Totals, breakdowns and the full
    ranking go in a separate numbered supporting query
  - with --answer: the answer does not name the answer query, names no file of the folder, names a query or output file the folder
    does not hold, cites a re-run file, or points at output that was thrown away (nul, /dev/null, a temp
    or scratch path)

With --answer it also lists, as "note:" lines, numbers in the answer that no saved output holds as a
value, a column total, or a percent or ratio of two values, and that the README fields above
"## What we learn" (filters, window, definition) do not name. A note does not fail the check; each one
is either worked out from saved output (say how on its source line) or cut: it came from a query that
was not saved.

Prints one line per problem, then "pull check: passed" or "pull check: failed (N)".
A failed run logs one fire line per problem kind (check pull-check, answer block; detail: the kind,
its count and the folder); notes log one warn line (core/scripts/checks/lib.py § Fire log, the
brain.config.json found from the pull folder). A pass logs nothing.
Exit 0 passed, 1 failed, 2 usage error. Python 3, standard library only.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

QUERY_EXT = (".sql", ".request.md")
OUTPUT_EXT = (".tsv", ".csv", ".json")
RERUN = ".rerun"  # NN-<name>.rerun.<ext>: the reviewer's re-run of NN-<name>.sql, next to NN-<name>.<ext>
NAME_RE = re.compile(r"^\d{2}-[A-Za-z0-9][A-Za-z0-9_.-]*$")
CHECKED_RE = re.compile(r"(?im)^\s*-\s*Checked by:[ \t]*(.*)$")
CITED_RE = re.compile(r"\b(\d{2}-[A-Za-z0-9_.-]+?(?:\.request\.md|\.sql|\.tsv|\.csv|\.json))\b")
NUM_RE = re.compile(r"(?<![\w.-])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w])|(?<![\w.-])\d+(?:\.\d+)?(?![\w])")
SKIP_RE = re.compile(r"`[^`]*`|\b\d{4}-\d{2}(?:-\d{2})?(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b|\b\d{2}-[A-Za-z0-9_.-]+|"
                     r"\b\d{1,2}:\d{2}\b")
ANSWER_Q_RE = re.compile(r"(?im)^\s*-\s*Answer query:[ \t]*(.*)$")
SHAPE_RE = re.compile(r"(?im)^\s*-\s*Answer shape:[ \t]*(.*)$")
SHAPE_N_RE = re.compile(r"(?i)^`?(\d+|one)\s+rows?\b(?!\s+per\b)")
# A context word joined by "_" counts only with a unit after it ("difference_pp", "total_users"): an event
# name such as all_items_opened or note_created is a row asked for.
CONTEXT_ROW_RE = re.compile(r"(?i)^(?:grand[ _]?total|sub[ _]?total|total|overall|all|difference|diff|delta|info|note)"
                            r"(?:_(?:pp|pct|percent|rows?|count|sum|n|value|users|accounts|customers))?(?:\s*$|\s*[(:\[])")
VERDICT_RE = re.compile(r"(?i)\b(?:(not\s+pass(?:ed)?|fail(?:s|ed|ure)?)|pass(?:ed)?)\b")
ROLLUP_RE = re.compile(r"(?i)\b(?:rollup|cube|grouping\s+sets)\b")
THROWN_RE = re.compile(r"(?i)(?<![\w/])(?:nul|/dev/null)(?![\w.])|\bscratch/|[\\/]te?mp[\\/]|/var/folders/|%te?mp%|\$tmpdir")


def stem(name: str) -> str:
    for ext in QUERY_EXT + OUTPUT_EXT:
        if name.endswith(ext):
            return name[: -len(ext)]
    return name


def rerun_of(name: str) -> str | None:
    """NN-<name>.rerun.tsv -> NN-<name>.tsv; None for a file that is not a re-run file."""
    for ext in OUTPUT_EXT:
        if name.endswith(RERUN + ext):
            return name[: -len(RERUN + ext)] + ext
    return None


def read_rows(path: Path) -> list[list[str]]:
    import csv
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        return [r for r in csv.reader(f, delimiter="\t" if path.suffix == ".tsv" else ",") if any(c.strip() for c in r)]


def same_output(saved: Path, rerun: Path) -> str | None:
    """None when the re-run matches the saved output, else why not. Rows compare in any order."""
    if saved.suffix == ".json":
        try:
            a, b = (json.loads(x.read_text(encoding="utf-8-sig", errors="replace")) for x in (saved, rerun))
        except ValueError as e:
            return f"not valid JSON ({e})"
        return None if a == b else "a different result"
    a, b = read_rows(saved), read_rows(rerun)
    if not b:
        return "the re-run is empty"
    if a[:1] != b[:1]:
        return "a different header"
    if len(a) != len(b):
        return f"{len(b) - 1} rows, the saved output {len(a) - 1}"
    return None if sorted(a[1:]) == sorted(b[1:]) else "different rows"


def output_rows(path: Path) -> int:
    """Data rows in an output file: lines after the header for TSV and CSV, 1 for non-empty JSON."""
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if not text:
        return 0
    if path.suffix == ".json":
        return 0 if text in ("[]", "{}", "null") else 1
    return len([ln for ln in text.splitlines()[1:] if ln.strip()])


def json_values(data, key: str, values: set[float], cols: dict[str, list[float]]) -> None:
    """Adds every number in parsed JSON to values, and to cols under the keys that lead to it (list places left out)."""
    if isinstance(data, dict):
        for k, v in data.items():
            json_values(v, f"{key}/{k}", values, cols)
    elif isinstance(data, list):
        for i, v in enumerate(data):
            # a list of rows that are lists: each place in the row is a column
            json_values(v, f"{key}/#{i}" if not isinstance(v, (dict, list)) and key.endswith("/row") else
                        f"{key}/row" if isinstance(v, list) else key, values, cols)
    elif isinstance(data, str):
        for n in NUM_RE.findall(data):
            v = float(n.replace(",", ""))
            values.add(v)
            if n == data.strip():
                cols.setdefault(key, []).append(v)
    elif isinstance(data, (int, float)) and not isinstance(data, bool) and math.isfinite(data):
        values.add(float(data))
        cols.setdefault(key, []).append(float(data))


def output_values(folder: Path) -> tuple[set[float], list[list[float]]]:
    """Every number in the folder's TSV, CSV and JSON outputs, and each output column's numbers."""
    import csv
    values, columns = set(), []
    for o in sorted(folder.glob("*")):
        if o.suffix not in OUTPUT_EXT or not o.is_file() or rerun_of(o.name):
            continue  # a re-run file is the review's copy, never a source of a number
        if o.suffix == ".json":
            by_key: dict[str, list[float]] = {}
            try:
                json_values(json.loads(o.read_text(encoding="utf-8-sig", errors="replace")), "", values, by_key)
            except ValueError:
                pass  # not JSON: same_output names it
            columns.extend(by_key.values())
            continue
        with open(o, encoding="utf-8", errors="replace", newline="") as f:
            rows = list(csv.reader(f, delimiter="\t" if o.suffix == ".tsv" else ","))
        cols: dict[int, list[float]] = {}
        for row in rows[1:]:
            for i, cell in enumerate(row):
                for n in NUM_RE.findall(cell):
                    v = float(n.replace(",", ""))
                    values.add(v)
                    if n == cell.strip():
                        cols.setdefault(i, []).append(v)
        columns.extend(cols.values())
    return values, columns


def shown_as(value: float, text: str) -> bool:
    """value read at the precision text shows."""
    places = len(text.split(".")[1]) if "." in text else 0
    return round(value, places) == float(text.replace(",", "")) or (
        places == 0 and abs(value - float(text.replace(",", ""))) < 0.5 + 1e-9)


def untraced(answer: str, folder: Path) -> list[str]:
    values, columns = output_values(folder)
    pool = values | {sum(c) for c in columns if len(c) > 1}
    vals = sorted(values)[:400]
    derived = {a / b * k for a in vals for b in vals if b for k in (1, 100)}
    readme = folder / "README.md"
    head = readme.read_text(encoding="utf-8", errors="replace").split("## What we learn")[0] if readme.exists() else ""
    pinned = set(NUM_RE.findall(head))  # ids, thresholds and windows pinned in the README fields
    out = []
    for n in NUM_RE.findall(SKIP_RE.sub(" ", answer)):
        if n in pinned:
            continue
        v = float(n.replace(",", ""))
        if v < 10 and "." not in n:  # small whole numbers: counts of things, too easy to match
            continue
        if any(shown_as(x, n) for x in pool) or any(shown_as(x, n) for x in derived):
            continue
        if n not in out:
            out.append(n)
    return out


def passed(value: str) -> bool:
    """True when the verdict of "<reviewer>, <date>, <pass or fail>: <reason>" is a pass: the first verdict word
    after the date (from the start with no date), so a word in the reason never counts."""
    date = re.search(r"\d{4}-\d{2}-\d{2}", value)
    m = VERDICT_RE.search(value, date.end() if date else 0)
    return bool(m) and not m.group(1)


def check_readme(readme: Path, problems: list[str]) -> str:
    if not readme.exists():
        problems.append("README.md missing: step 4 makes it from the template")
        return ""
    text = readme.read_text(encoding="utf-8", errors="replace")
    m = CHECKED_RE.search(text)
    if not m:
        problems.append('README.md has no "- Checked by:" line: step 6 not done')
        return text
    value = m.group(1).strip()
    if not value:
        problems.append('"Checked by" is empty on its line (a verdict in sub-bullets does not count): '
                        "write the reviewer, date and verdict on that one line")
    elif value.startswith("<"):
        problems.append('"Checked by" still holds the template placeholder: step 6 not done')
    elif not passed(value):
        problems.append(f'"Checked by" has no pass verdict ({value[:80]}): a fail goes back to step 5')
    return text


def check_answer_query(folder: Path, readme_text: str, queries: dict[str, Path], outputs: dict[str, list[Path]],
                       problems: list[str]) -> Path | None:
    """The README names the answer query and its shape; its output holds only the rows asked for."""
    if not readme_text:
        return None
    m = ANSWER_Q_RE.search(readme_text)
    named = CITED_RE.findall(m.group(1)) if m else []
    q = next((queries[stem(n)] for n in named if stem(n) in queries and queries[stem(n)].name == n), None)
    if not m or not m.group(1).strip() or m.group(1).strip().startswith("<"):
        problems.append('README.md has no filled "- Answer query:" line: name the one query whose output answers '
                        "the question (step 4)")
    elif q is None:
        problems.append(f'"Answer query" names no query file of the folder ({m.group(1).strip()[:80]})')
    shape = SHAPE_RE.search(readme_text)
    want = None
    if not shape or not shape.group(1).strip() or shape.group(1).strip().startswith("<"):
        problems.append('README.md has no filled "- Answer shape:" line: pin the rows and columns asked for, '
                        'as "<N> rows" or "one row per <thing>" (step 3)')
    else:
        n = SHAPE_N_RE.match(shape.group(1).strip())
        if n:
            want = 1 if n.group(1).lower() == "one" else int(n.group(1))
    if q is None:
        return None
    sql = q.read_text(encoding="utf-8", errors="replace")
    if ROLLUP_RE.search(re.sub(r"--[^\n]*", " ", sql)):
        problems.append(f"{q.name}: the answer query uses ROLLUP, CUBE or GROUPING SETS; it returns only the rows "
                        "asked for, totals go in a supporting query (step 5)")
    import csv
    for o in outputs.get(stem(q.name), []):
        if o.suffix not in (".tsv", ".csv"):
            continue
        with open(o, encoding="utf-8", errors="replace", newline="") as f:
            rows = [r for r in csv.reader(f, delimiter="\t" if o.suffix == ".tsv" else ",") if any(c.strip() for c in r)]
        data = rows[1:]
        for row in data:
            label = next((c.strip() for c in row if CONTEXT_ROW_RE.match(c.strip())), None)
            if label:
                problems.append(f'{o.name}: row "{label[:40]}" is a total or context row; the answer query returns '
                                "only the rows asked for, context goes in a separate numbered supporting query (step 5)")
                break
        if want is not None and len(data) != want:
            problems.append(f"{o.name}: {len(data)} rows, but the Answer shape pins {want}; a top N returns N rows, "
                            "the full ranking or breakdown goes in a supporting query (step 5)")
    return q


def check(folder: Path, answer: str | None = None) -> list[str]:
    problems: list[str] = []
    readme_text = check_readme(folder / "README.md", problems)
    queries, outputs, reruns = {}, {}, {}
    for p in sorted(folder.iterdir()):
        if p.is_dir():
            problems.append(f"{p.name}/: no subfolders; every query that feeds a number is a numbered file "
                            "in the pull folder (step 4)")
            continue
        if p.name in ("README.md", "answer.md", "Thumbs.db", "desktop.ini") or p.name.startswith("."):
            continue
        if rerun_of(p.name) and NAME_RE.match(stem(rerun_of(p.name))):
            reruns[rerun_of(p.name)] = p
            continue
        s = stem(p.name)
        if s == p.name or not NAME_RE.match(s):
            problems.append(f"{p.name}: not a numbered query or output file (NN-<name>.sql and its .tsv)")
            continue
        if p.name.endswith(QUERY_EXT):
            queries[s] = p
        else:
            outputs.setdefault(s, []).append(p)
    if not queries:
        problems.append("no query file: every query is saved as NN-<name>.sql (or .request.md)")
    for s, q in queries.items():
        outs = outputs.get(s)
        if not outs:
            problems.append(f"{q.name}: no raw output next to it ({s}.tsv, .csv or .json)")
            continue
        for o in outs:
            if output_rows(o) == 0:
                problems.append(f"{o.name}: empty, or a header with no row; an empty result is a failure, "
                                "a zero is a row that says 0")
        if q.name not in readme_text:
            problems.append(f"{q.name}: not named in the README table of files it uses")
    for s, outs in outputs.items():
        if s not in queries:
            problems.extend(f"{o.name}: output with no query file ({s}.sql)" for o in outs)
            continue
        for o in outs:
            r = reruns.get(o.name)
            if r is None and queries[s].name.endswith(".request.md") and "not re-run: pasted export" in (answer or "").lower():
                continue  # reference.md § Analytics-tool route: a paste with no second export goes out as a lead
            if r is None:
                problems.append(f"{o.name}: no re-run file next to it ({s}{RERUN}{o.suffix}): step 6, the reviewer "
                                "re-runs every saved query into the pull folder and compares")
            elif output_rows(o) and (why := same_output(o, r)):
                problems.append(f"{r.name}: the re-run does not match {o.name} ({why}): a fail, back to step 5")
    saved = {o.name for outs in outputs.values() for o in outs}
    for name, r in reruns.items():
        if name not in saved:
            problems.append(f"{r.name}: re-run file with no saved output ({name})")
    answer_q = check_answer_query(folder, readme_text, queries, outputs, problems)
    if answer is not None:
        names = {p.name for p in folder.iterdir() if p.is_file()}
        cited = set(CITED_RE.findall(answer))
        if answer_q is not None and answer_q.name not in cited:
            problems.append(f"answer does not name its answer query {answer_q.name} (step 7 source line)")
        if not cited:
            problems.append("answer names no query or output file of the pull folder (step 7 source line)")
        for c in sorted(cited - names):
            problems.append(f"answer cites {c}, which the pull folder does not hold")
        for c in sorted(c for c in cited if rerun_of(c)):
            problems.append(f"answer cites {c}, the reviewer's re-run: cite the saved query and its output")
        for m in sorted(set(THROWN_RE.findall(answer))):
            problems.append(f"answer points at output that was not saved ({m}): save that query as a numbered file")
    return problems


# The kind of each problem, for its fire line: first match wins, on the problem text check() writes.
KINDS = (
    ("answer-cite", re.compile(r"^answer ")),
    ("readme", re.compile(r"^README\.md (missing|has no \"- Checked by)")),
    ("checked-by", re.compile(r'^"Checked by"')),
    ("answer-query", re.compile(r'"Answer query"|"- Answer query:"|answer query uses ROLLUP')),
    ("answer-shape", re.compile(r'"- Answer shape:"|but the Answer shape pins')),
    ("context-row", re.compile(r"is a total or context row")),
    ("layout", re.compile(r"no subfolders|not a numbered query or output file")),
    ("no-query", re.compile(r"^no query file|output with no query file")),
    ("no-output", re.compile(r"no raw output next to it")),
    ("empty-output", re.compile(r"empty, or a header with no row")),
    ("readme-files", re.compile(r"not named in the README")),
    ("rerun", re.compile(r"re-run")),
)


def problem_kind(problem: str) -> str:
    return next((k for k, rx in KINDS if rx.search(problem)), "other")


def log_fires(folder: Path, problems: list[str], notes: int) -> None:
    """The fire lines for one run (lib.fire_lines). Never raises, prints nothing."""
    try:
        kinds: dict[str, int] = {}
        for p in problems:
            k = problem_kind(p)
            kinds[k] = kinds.get(k, 0) + 1
        fires = [("pull-check", "block", f"{k} x{n}: {folder.name}") for k, n in kinds.items()]
        if notes:
            fires.append(("pull-check", "warn", f"untraced-number x{notes}: {folder.name}"))
        if not fires:
            return
        checks = str(Path(__file__).resolve().parent / "checks")
        if checks not in sys.path:
            sys.path.insert(1, checks)
        import lib
        lib.fire_lines([folder], "pull_check", fires)
    except Exception:  # noqa: BLE001  a failed log changes no answer
        pass


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):  # a cp1252 pipe on Windows cannot print every line
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = list(argv)
    answer_file = None
    if "--answer" in args:
        i = args.index("--answer")
        if i + 1 >= len(args):
            print("--answer needs a file", file=sys.stderr)
            return 2
        answer_file = Path(args[i + 1])
        del args[i:i + 2]
        if not answer_file.is_file():
            print(f"no such answer file: {answer_file}", file=sys.stderr)
            return 2
    if len(args) != 1 or args[0] in ("-h", "--help"):
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    folder = Path(args[0])
    if not folder.is_dir():
        print(f"no such folder: {folder}", file=sys.stderr)
        return 2
    answer = answer_file.read_text(encoding="utf-8", errors="replace") if answer_file else None
    problems = check(folder, answer)
    for p in problems:
        print(f"- {p}")
    notes = untraced(answer, folder) if answer is not None else []
    for n in notes:
        print(f"note: {n} is in no saved output (as a value, a column total, or a ratio or percent of "
              "two values): show how it is worked out from saved output, or save the query it came from")
    log_fires(folder.resolve(), problems, len(notes))
    print("pull check: passed" if not problems else f"pull check: failed ({len(problems)})")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
