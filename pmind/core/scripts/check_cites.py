#!/usr/bin/env python3
"""Fails on any cite or file path in the brain's machinery that points at nothing.

Usage: check_cites.py <root> [--repo-root <dir>] [--ignore <file>]

--repo-root DIR (default <root>): the repo a layer folder sits in. Run on a layer such as
layers/person, cites and loads_on globs written for the repo root resolve there: loads_on globs match
under DIR, and a path or § cite is tried next to the citing file, in each folder above it up to
<root>, under <root>, then under DIR. Only files under <root> are scanned.

Scans every text file under core/mods/, core/scripts/, .claude/, core/skills/, prompts/ and core/rules/ of <root>
(node_modules, archive and .git folders skipped; tests/, fixtures/ and core/evals/ folders too, since test
data holds made-up paths on purpose) for:
  section   a "<path>.md § Section" cite (path as text, in backticks or as a markdown link):
            the file must exist and hold the heading. The cite runs to the end of the line, so
            a heading passes when the cite starts with it, or when it starts with the cite's
            first phrase (cut at , ; : | ) or "and"); the part of a heading after ": " counts
            as a heading too. A bare file name with no folder resolves
            to the one file of that name under <root>; a name held by two files is skipped.
  path      a relative markdown link, or a backticked repo path with a "/" and an extension:
            the file must exist next to the citing file, in a folder above it, or under <root>.
            Placeholders (<...>, *, {...}, $, YYYY, ...), URLs, ~, absolute and .git/ paths are
            skipped. Backticks in .ts and .js files are template strings, not paths. A link's
            label is display text: a path or § cite inside [label](target) is not checked, the
            target is.
  pull      a git pull command; brain syncs use `git fetch -q origin && git merge --ff-only '@{u}'`
            (parallel pulls share one FETCH_HEAD). A line that also holds "merge --ff-only",
            or says "never" before the command, is the rule itself and passes. A pull from the
            `upstream` remote is the owner's upgrade (docs/install.md § Upgrade), not a brain
            sync, and passes.
  loads_on  every core/rules/ and .claude/rules/ file's loads_on: front matter: each glob must match
            at least one file under <root>; the value "index" is allowed

--ignore FILE: known exceptions, one fnmatch pattern per line against "<file>: <kind>: <target>",
optionally with " # reason". Example:  core/skills/demo/examples.md: path: *  # sample output
Repeatable: the patterns of every file given count (selftest --brain passes the shared file and
the layer's own).

Output: "<file>:<line>: <kind>: <target>" per failure, then a summary line.
Exit 0 clean, 1 on any failure, 2 on a usage error, 4 when none of the folders exist.
Python 3.9+, standard library only.
"""
from __future__ import annotations

import fnmatch
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from deslop_structural import fence_step  # noqa: E402

SCAN_DIRS = ["mods", "scripts", ".claude", "skills", "prompts", "rules",
             "core/mods", "core/scripts", "core/skills", "core/rules"]
RULE_DIRS = ["rules", ".claude/rules", "core/rules"]
MOVED_TO_CORE = {"scripts", "skills", "rules", "mods", "installer", "templates", "evals"}
SKIP_DIRS = {"node_modules", "archive", ".git", "__pycache__"}
TEST_DIRS = {"tests", "fixtures", "evals"}
TEXT_EXT = {".md", ".txt", ".py", ".sh", ".ps1", ".json", ".yml", ".yaml", ".toml", ".ts", ".tsx",
            ".mts", ".cts", ".js", ".mjs", ".cjs", ".jsx", ".html", ".css", ".ini", ".cfg"}
JS_EXT = {".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs", ".jsx"}

IMPORT_RE = re.compile(r"^@(\S+\.md)\s*$")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
TICK_RE = re.compile(r"`([^`\s]+)`")
LABEL_RE = re.compile(r"(?<!!)\[[^\]]*\](?=\([^)\s]+(?:\s+\"[^\"]*\")?\))")
PATHLIKE_RE = re.compile(r"^[\w.@~+-]*(?:/[\w.@+-]+)*/[\w.@+-]*\.[A-Za-z][A-Za-z0-9]{0,5}$")
PLACEHOLDER_RE = re.compile(r"[<>*{}$|\[\]]|YYYY|MM-DD|\.\.\.")
PULL_RE = re.compile(r"\bgit\s+pull\b")
UPGRADE_RE = re.compile(r"\bgit\s+pull\s+(?:(?:--?[\w-]+|[\w-]+=\S+)\s+)*upstream\b")  # -X subtree=brain allowed
CITE_PATH_RE = re.compile(r"([\w./@+-]+\.md)$")
LINE_SUFFIX_RE = re.compile(r":\d+(?:-\d+)?$")
PHRASE_END_RE = re.compile(r"[|)\]`\[,;:]|\.\s|\.$|\s+(?:and|or)\s")


def out(msg: str) -> None:
    sys.stdout.write(msg + "\n")


def scan_files(root: pathlib.Path) -> list[pathlib.Path]:
    files = []
    for d in SCAN_DIRS:
        base = root / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            parts = p.relative_to(root).parts
            if (p.is_file() and p.suffix.lower() in TEXT_EXT and not SKIP_DIRS.intersection(parts)
                    and not TEST_DIRS.intersection(parts[:-1])):
                files.append(p)
    return files


def all_repo_files(root: pathlib.Path) -> list[str]:
    rels = []
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if {".git", "node_modules"}.intersection(rel.parts):
            continue
        if p.is_file():
            rels.append(rel.as_posix())
    return rels


def names_index(files: list[str]) -> dict[str, list[str]]:
    idx: dict[str, list[str]] = {}
    for r in files:
        idx.setdefault(r.rsplit("/", 1)[-1], []).append(r)
    return idx


class Repo:
    """root: the folder scanned. repo_root: where root-relative cites and loads_on globs point
    (the same folder unless a layer folder is checked inside a bigger repo)."""

    def __init__(self, root: pathlib.Path, repo_root: pathlib.Path | None = None):
        self.root = root
        self.repo_root = repo_root or root
        root_files = all_repo_files(root)
        self.files = root_files if self.repo_root == root else all_repo_files(self.repo_root)
        self.bases = [(root, names_index(root_files))]
        if self.repo_root != root:
            self.bases.append((self.repo_root, names_index(self.files)))
        self._headings: dict[pathlib.Path, list[str]] = {}

    def resolve(self, src: pathlib.Path, target: str):
        """The file a relative path names, tried next to the citing file, in each folder above it
        up to the root, under the root, then under the repo root. Returns a path, None when missing, or "ambiguous" for a bare name two files hold."""
        target = LINE_SUFFIX_RE.sub("", target.split("#", 1)[0])
        if not target:
            return None
        root = self.root
        if target.startswith("/"):
            for base, _ in self.bases:
                cand = base / target.lstrip("/")
                if cand.exists():
                    return cand
            return None
        d = src.parent
        while True:
            cand = d / target
            if cand.exists():
                return cand
            if d == root or root not in d.parents:
                break
            d = d.parent
        for base, _ in self.bases:
            cand = base / target
            if cand.exists():
                return cand
        # A cite written before the engine folders moved into core/ (rules/x.md for core/rules/x.md)
        if target.split("/", 1)[0] in MOVED_TO_CORE:
            for base, _ in self.bases:
                cand = base / "core" / target
                if cand.exists():
                    return cand
        if "/" not in target:
            for base, idx in self.bases:
                hits = idx.get(target, [])
                if len(hits) == 1:
                    return base / hits[0]
                if len(hits) > 1:
                    return "ambiguous"
        return None

    def headings(self, path: pathlib.Path, depth: int = 0) -> list[str]:
        """The file's headings, then those of each file it imports with an "@<path>.md" line
        (Claude Code's import syntax: CLAUDE.md is "@AGENTS.md"), up to 5 levels."""
        if path not in self._headings:
            hs, fenced = [], None
            text = path.read_text(encoding="utf-8", errors="replace")
            for line in text.splitlines():
                fenced, mark = fence_step(line, fenced)
                if mark:
                    continue
                m = None if fenced else HEADING_RE.match(line)
                if m:
                    hs.append(m.group(1).strip().strip("*`").strip())
            self._headings[path] = hs
            if depth < 5:
                for line in text.splitlines():
                    imp = IMPORT_RE.match(line.strip())
                    f = (path.parent / imp.group(1)) if imp else None
                    if f is not None and f.is_file() and f.resolve() != path.resolve():
                        hs += self.headings(f, depth + 1)
        return self._headings[path]


def skip_target(t: str) -> bool:
    return (bool(re.match(r"^[a-z][a-z0-9+.-]*:", t, re.I)) or t.startswith(("#", "~", "//", ".git/"))
            or bool(re.match(r"^[A-Za-z]:[\\/]", t)) or bool(PLACEHOLDER_RE.search(t)))


def _prefix(a: str, b: str) -> bool:
    """b starts with a, ending at a word boundary."""
    return bool(a) and b.startswith(a) and (len(b) == len(a) or not b[len(a)].isalnum())


def section_ok(headings: list[str], cited: str) -> bool:
    low = cited.strip().lstrip("\"'*`").strip().lower()
    phrase = PHRASE_END_RE.split(low, maxsplit=1)[0].strip()
    names = set()
    for h in headings:  # "Before any commit: meta scan" is cited by its whole text or by "meta scan"
        names.add(h.lower())
        names.update(part.strip().lower() for part in h.split(": ")[1:])
        # "Output style — always apply" or "Output style (always apply)" is cited as "Output style"
        names.add(re.split(r"\s+[—–]\s+|\s+\(", h, maxsplit=1)[0].strip().lower())
    return any(_prefix(h, low) or _prefix(phrase, h) for h in names)


def cite_path_before(prefix: str):
    """The .md path just before a §: a bare path, a backticked one, or a markdown link."""
    p = prefix.rstrip()
    if p.endswith(")"):
        m = re.search(r"\]\(([^)\s]+)\)$", p)
        if m:
            t = m.group(1).split("#", 1)[0]
            return t if t.endswith(".md") else None
        return None
    m = CITE_PATH_RE.search(p.rstrip("`*").rstrip())
    return m.group(1) if m else None


def check_file(repo: Repo, f: pathlib.Path) -> list[tuple[int, str, str]]:
    probs = []
    suffix = f.suffix.lower()
    is_md, is_js = suffix == ".md", suffix in JS_EXT
    fenced = None
    for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        m = PULL_RE.search(line)
        if (m and "merge --ff-only" not in line and "never" not in line[:m.start()].lower()
                and not UPGRADE_RE.search(line)):
            probs.append((n, "pull", "git pull (use git fetch -q origin && git merge --ff-only '@{u}')"))
        fenced, mark = fence_step(line, fenced) if is_md else (None, False)
        if mark:
            continue
        if fenced:
            continue
        labels = [m.span() for m in LABEL_RE.finditer(line)] if is_md else []
        # a markdown heading that names where its text came from is a title, not a cite
        heading = is_md and line.lstrip().startswith("#")
        for i, ch in enumerate("" if heading else line):
            if ch != "§" or any(a < i < b for a, b in labels):  # § in a label: the target is checked
                continue
            t = cite_path_before(line[:i])
            if not t or skip_target(t):
                continue
            dest = repo.resolve(f, t)
            sec = line[i + 1:].strip()
            if dest is None:
                probs.append((n, "section", f"{t} (file missing)"))
            elif dest != "ambiguous" and dest.is_file() and not section_ok(repo.headings(dest), sec):
                probs.append((n, "section", f"{t} § {sec[:60]}"))
        targets = set(LINK_RE.findall(line)) if is_md else set()
        # a link's label is display text: its target is the path checked, so a backticked
        # path in the label (often the old relative path, kept verbatim) is not checked again
        ticked = LABEL_RE.sub("[]", line) if is_md else line
        for t in ([] if is_js else TICK_RE.findall(ticked)):
            t2 = LINE_SUFFIX_RE.sub("", t.rstrip(".,;:"))
            if PATHLIKE_RE.match(t2) and not t2.startswith("/"):  # backticked /abs/path: off-repo
                targets.add(t2)
        for t in sorted(targets):
            if skip_target(t) or not t.split("#", 1)[0] or ("/" not in t and "." not in t):
                continue
            if repo.resolve(f, t) is None:
                probs.append((n, "path", t))
    return probs


def loads_on_values(text: str) -> list[tuple[int, str]]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    vals, inblock = [], False
    for n, line in enumerate(lines[1:], 2):
        s = line.strip()
        if s == "---":
            break
        if inblock:
            if s.startswith("- "):
                vals.append((n, s[2:]))
                continue
            inblock = False
        if s.startswith("loads_on:"):
            v = s[len("loads_on:"):].strip()
            if not v:
                inblock = True
                continue
            vals += [(n, x) for x in v.strip("[]").split(",")]
    return [(n, v.strip().strip("\"'")) for n, v in vals if v.strip().strip("\"'")]


def glob_re(pattern: str) -> re.Pattern:
    rx, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            rx, i = rx + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            rx, i = rx + ".*", i + 2
        elif pattern[i] == "*":
            rx, i = rx + "[^/]*", i + 1
        elif pattern[i] == "?":
            rx, i = rx + "[^/]", i + 1
        else:
            rx, i = rx + re.escape(pattern[i]), i + 1
    return re.compile(rx + "$")


def check_loads_on(repo: Repo) -> list[tuple[str, int, str, str]]:
    probs = []
    for d in RULE_DIRS:
        base = repo.root / d
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*.md")):
            if SKIP_DIRS.intersection(f.relative_to(repo.root).parts):
                continue
            for n, g in loads_on_values(f.read_text(encoding="utf-8", errors="replace")):
                if g == "index":
                    continue
                pat = g[2:] if g.startswith("./") else g
                rx = glob_re(pat)
                if not any(rx.match(r) for r in repo.files):
                    probs.append((f.relative_to(repo.root).as_posix(), n, "loads_on",
                                  f"{g} matches no file"))
    return probs


def load_ignore(path: pathlib.Path) -> list[str]:
    pats = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.split(" # ", 1)[0].strip()
        if s and not s.startswith("#"):
            pats.append(s)
    return pats


def run(root: pathlib.Path, pats: list[str], repo_root: pathlib.Path | None = None) -> int:
    if not any((root / d).is_dir() for d in SCAN_DIRS):
        out("none of " + ", ".join(SCAN_DIRS) + " exist; nothing to check")
        return 4
    repo = Repo(root, repo_root)
    files = scan_files(root)
    rows = []
    for f in files:
        rel = f.relative_to(root).as_posix()
        rows += [(rel, n, k, t) for n, k, t in check_file(repo, f)]
    rows += check_loads_on(repo)
    used, fails = set(), []
    for rel, n, kind, target in rows:
        key = f"{rel}: {kind}: {target}"
        hit = next((p for p in pats if fnmatch.fnmatchcase(key, p)), None)
        if hit:
            used.add(hit)
        else:
            fails.append((rel, n, kind, target))
    for rel, n, kind, target in fails:
        out(f"{rel}:{n}: {kind}: {target}")
    for p in pats:
        if p not in used:
            out(f"note: ignore entry matched nothing: {p}")
    kinds: dict[str, int] = {}
    for _, _, k, _ in fails:
        kinds[k] = kinds.get(k, 0) + 1
    detail = ", ".join(f"{v} {k}" for k, v in sorted(kinds.items())) or "none"
    out(f"{len(files)} files, {len(fails)} failures ({detail}), {len(rows) - len(fails)} ignored")
    return 1 if fails else 0


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args, ignores, repo_root = [], [], None
    i = 0
    while i < len(argv):
        if argv[i] == "--ignore" and i + 1 < len(argv):
            ignores.append(pathlib.Path(argv[i + 1]))
            i += 2
            continue
        if argv[i] == "--repo-root" and i + 1 < len(argv):
            repo_root = pathlib.Path(argv[i + 1]).resolve()
            i += 2
            continue
        if argv[i] in ("-h", "--help"):
            out(__doc__.strip())
            return 0
        args.append(argv[i])
        i += 1
    if len(args) != 1:
        out("usage: check_cites.py <root> [--repo-root <dir>] [--ignore <file>]")
        return 2
    root = pathlib.Path(args[0]).resolve()
    if not root.is_dir():
        out(f"check_cites: no such folder: {root}")
        return 2
    for ignore in ignores:
        if not ignore.is_file():
            out(f"check_cites: no such ignore file: {ignore}")
            return 2
    if repo_root and not repo_root.is_dir():
        out(f"check_cites: no such folder: {repo_root}")
        return 2
    pats: list[str] = []
    for ignore in ignores:
        pats += [p for p in load_ignore(ignore) if p not in pats]
    return run(root, pats, repo_root)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
