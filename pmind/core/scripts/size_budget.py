#!/usr/bin/env python3
"""Size budget: how many tokens the brain's loaded files cost, against a budget per kind.

  size_budget.py [--root DIR] [--person personal] [--company company] [--all] [--json] [--warn]

Tokens here are characters / 4, rounded up: a rough count with no tokenizer, said in the output.

Kinds and default budgets (tokens):
  always   4000  the files every session loads, as one total: the CLAUDE.md chain (.claude/CLAUDE.md,
                 a root CLAUDE.md, <company>/CLAUDE.md, <person>/home-CLAUDE.md) and every file they
                 import with @; AGENTS.md (imported, and the home file asks for it in full);
                 <person>/PERSONAL.md and, unless its Name is none, <company>/COMPANY.md, both as startup.py
                 shortens them (.pm-brain/settings.md); INDEX.md; each rules root's INDEX.md
                 (brain.config.json rulesRoots, default <person>/rules: index lines are always on);
                 .claude/rules/ files with no paths: front matter; a MEMORY.md at the root or in <person>/
  skill    2500  each SKILL.md (core/skills, <person>/skills, <company>/skills, .claude/skills) and each
                 .claude/commands/*.md
  lessons  1500  each lessons file: every lessons.md, <person>/lessons/*.md, .claude/commands/lessons/*.md
  digest    600  each call digest in knowledge/users/voc/calls/

Budgets come from § Check settings rows of <company>/COMPANY.md, then <person>/PERSONAL.md (later
wins), check id `size-budget`, setting `Always loaded`, `Skill`, `Lessons` or `Digest`, value the tokens:
  | size-budget | Rule | `core/scripts/README.md § Size budget` |
  | size-budget | Skill | `2500` |
One file may get its own budget instead of its kind's: setting `File <path from the brain root>`:
  | size-budget | File .claude/commands/deslop.md | `6000` |
(make_config.py wants a Rule row for any setting other than Off and Mode.)

selftest_checks.py alwayson (selftest --brain) is the hard cap in bytes on a narrower set (the CLAUDE.md
chain and the rules index, no PERSONAL.md or INDEX.md) and fails; this budget only warns.

Prints each over-budget item (path, tokens, budget, kind), then one summary line. --all prints every item
measured. Measures and changes nothing; never cuts a file (scores.py prune lists the over-budget items as
candidates for the owner). Exit 0; with --warn, 3 when anything is over budget (selftest's WARN).
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import startup  # noqa: E402  (one reader of sections and fields)

CHECK_ID = "size-budget"
DEFAULTS = {"always": 4000, "skill": 2500, "lessons": 1500, "digest": 600}
SETTING_KIND = {"alwaysloaded": "always", "always": "always", "skill": "skill", "skills": "skill",
                "lessons": "lessons", "lesson": "lessons", "digest": "digest", "digests": "digest"}
SKIP = {"archive", "examples", "editions", "node_modules", ".git", "fixtures", "__pycache__", "drafts", "source"}
IMPORT_RE = re.compile(r"^@(\S+\.md)\s*$", re.M)
TOKENS_NOTE = "tokens = characters / 4"


def tokens(text: str) -> int:
    return math.ceil(len(text) / 4)


def rel(p: pathlib.Path, root: pathlib.Path) -> str:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def budgets(root: pathlib.Path, person: str, company: str) -> dict:
    """The budget per kind: the defaults, then § Check settings rows of COMPANY.md, then PERSONAL.md."""
    out = dict(DEFAULTS)
    for f in (root / company / "COMPANY.md", root / person / "PERSONAL.md"):
        for line in startup.section(startup.read(f), "Check settings").split("\n"):
            cells = [c.strip().strip("`").strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3 or cells[0].lower() != CHECK_ID:
                continue
            kind = SETTING_KIND.get(re.sub(r"[^a-z]", "", cells[1].lower()))
            if kind and re.fullmatch(r"\d+", cells[2].replace(",", "")):
                out[kind] = int(cells[2].replace(",", ""))
    return out


def file_budgets(root: pathlib.Path, person: str, company: str) -> dict:
    """{path: tokens} from § Check settings rows `| size-budget | File <path> | <tokens> |`, PERSONAL.md
    after COMPANY.md (later wins). Such a file is measured against its own budget instead of its kind's."""
    out = {}
    for f in (root / company / "COMPANY.md", root / person / "PERSONAL.md"):
        for line in startup.section(startup.read(f), "Check settings").split("\n"):
            cells = [c.strip().strip("`").strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3 or cells[0].lower() != CHECK_ID:
                continue
            m = re.fullmatch(r"(?i)file\s+`?([^`]+?)`?", cells[1])
            if m and re.fullmatch(r"\d+", cells[2].replace(",", "")):
                out[m.group(1).strip().replace("\\", "/")] = int(cells[2].replace(",", ""))
    return out


def walk(root: pathlib.Path, name: str):
    """Every file called name under root, skipping archive, examples, fixtures and the like."""
    for p in sorted(root.rglob(name)):
        if not any(part in SKIP for part in p.relative_to(root).parts[:-1]):
            yield p


def imports(f: pathlib.Path, seen: set) -> list[pathlib.Path]:
    """f and every file it pulls in with an @path line, depth first, each once."""
    f = f.resolve()
    if f in seen or not f.is_file():
        return []
    seen.add(f)
    out = [f]
    for m in IMPORT_RE.finditer(startup.read(f)):
        out += imports(f.parent / m.group(1), seen)
    return out


def always_files(root: pathlib.Path, person: str, company: str) -> list[pathlib.Path]:
    seen: set = set()
    files: list[pathlib.Path] = []
    for f in (root / ".claude" / "CLAUDE.md", root / "CLAUDE.md", root / company / "CLAUDE.md",
              root / person / "home-CLAUDE.md"):
        files += imports(f, seen)
    company_md = root / company / "COMPANY.md"
    named_none = startup.field(startup.section(startup.read(company_md), "Company"), "Name").lower() == "none"
    more = [root / "AGENTS.md", root / person / "PERSONAL.md", root / "INDEX.md"] + ([] if named_none else [company_md])
    cfg = {}
    try:
        cfg = json.loads(startup.read(root / "brain.config.json") or "{}")
    except ValueError:
        pass
    roots = cfg.get("rulesRoots") if isinstance(cfg.get("rulesRoots"), list) else [f"{person}/rules"]
    more += [root / r / "INDEX.md" for r in roots]
    rules = root / ".claude" / "rules"
    if rules.is_dir():
        more += [p for p in sorted(rules.glob("*.md"))
                 if not re.match(r"---\n(?:(?!---[ \t]*\n).*\n)*?(paths|loads_on):", startup.read(p).replace("\r\n", "\n"))]
    more += [root / "MEMORY.md", root / person / "MEMORY.md"]
    for f in more:
        files += imports(f, seen)
    return files


def measure(root: pathlib.Path, person: str = "personal", company: str = "company") -> dict:
    """{"budgets", "always": {"tokens", "budget", "over", "files": [{path, tokens}]}, "items": [...]};
    items are the skill, lessons and digest files, each {path, kind, tokens, budget, over}."""
    root = root.resolve()
    b = budgets(root, person, company)
    fb = file_budgets(root, person, company)
    config = {(root / person / "PERSONAL.md").resolve(), (root / company / "COMPANY.md").resolve()}
    afiles = [{"path": rel(f, root), "tokens": tokens(startup.set_only(startup.read(f)) if f.resolve() in config
                                                      else startup.read(f))}
              for f in always_files(root, person, company)]
    atotal = sum(f["tokens"] for f in afiles)
    found: dict[str, str] = {}
    for top in ("core/skills", f"{person}/skills", f"{company}/skills", ".claude/skills"):
        if (root / top).is_dir():
            for p in walk(root / top, "SKILL.md"):
                found.setdefault(rel(p, root), "skill")
    cmds = root / ".claude" / "commands"
    if cmds.is_dir():
        for p in sorted(cmds.glob("*.md")):
            if p.name not in ("INDEX.md", "README.md"):
                found.setdefault(rel(p, root), "skill")
        for p in sorted((cmds / "lessons").glob("*.md")) if (cmds / "lessons").is_dir() else []:
            found.setdefault(rel(p, root), "lessons")
    for p in walk(root, "lessons.md"):
        found.setdefault(rel(p, root), "lessons")
    if (root / person / "lessons").is_dir():
        for p in sorted((root / person / "lessons").glob("*.md")):
            found.setdefault(rel(p, root), "lessons")
    calls = root / "knowledge" / "users" / "voc" / "calls"
    if calls.is_dir():
        for p in sorted(calls.glob("*.md")):
            if p.name not in ("README.md", "INDEX.md", "_SCHEMA.md"):
                found.setdefault(rel(p, root), "digest")
    items = []
    for path, kind in found.items():
        t = tokens(startup.read(root / path))
        budget = fb.get(path, b[kind])
        items.append({"path": path, "kind": kind, "tokens": t, "budget": budget, "over": t > budget})
    items.sort(key=lambda i: -i["tokens"])
    return {"budgets": b, "items": items,
            "always": {"tokens": atotal, "budget": b["always"], "over": atotal > b["always"], "files": afiles}}


def over_budget(root: pathlib.Path, person: str = "personal", company: str = "company") -> list[dict]:
    """The over-budget items, largest first: the always-loaded total (path "always-loaded total", its
    largest files in "parts") and each skill, lessons or digest file past its budget."""
    m = measure(root, person, company)
    out = []
    a = m["always"]
    if a["over"]:
        parts = sorted(a["files"], key=lambda f: -f["tokens"])
        out.append({"path": "always-loaded total", "kind": "always", "tokens": a["tokens"], "budget": a["budget"],
                    "parts": ", ".join(f"{f['path']} {f['tokens']}" for f in parts[:4])})
    out += [i for i in m["items"] if i["over"]]
    return sorted(out, key=lambda i: -(i["tokens"] - i["budget"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--person", default="personal")
    ap.add_argument("--company", default="company")
    ap.add_argument("--all", action="store_true", help="print every item measured, not only the over-budget ones")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--warn", action="store_true", help="exit 3 when anything is over budget")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    if not root.is_dir():
        print(f"size_budget: {root} is not a folder", file=sys.stderr)
        return 2
    m = measure(root, a.person.strip("/"), a.company.strip("/"))
    over = over_budget(root, a.person.strip("/"), a.company.strip("/"))
    if a.json:
        print(json.dumps({"note": TOKENS_NOTE, **m, "over": over}, indent=1))
    else:
        al = m["always"]
        print(f"always-loaded total {al['tokens']} / {al['budget']}{'  OVER' if al['over'] else ''}")
        for f in sorted(al["files"], key=lambda f: -f["tokens"]):
            print(f"  {f['tokens']:>6}  {f['path']}")
        shown = m["items"] if a.all else [i for i in m["items"] if i["over"]]
        for i in shown:
            print(f"{'OVER' if i['over'] else 'ok  '}  {i['tokens']:>6} / {i['budget']:<5} {i['kind']:<8} {i['path']}")
        print(f"{len(over)} over size budget of {len(m['items']) + 1} measured ({TOKENS_NOTE})")
    return 3 if a.warn and over else 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
