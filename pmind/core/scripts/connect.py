#!/usr/bin/env python3
"""Connect your tools: ask one kind of tool at a time, record the pick.

Writes three owner-owned files and nothing else:
  company/COMPANY.md § Work tools   the Tool cell of each category's Domain row (added when missing): the
                               named tool, plus its connector prefix in brackets when the owner picks
                               a route whose prefix the catalog knows ("Jira (mcp__atlassian__)"); the
                               Notes cell when the category names notes (docs: drafts in this brain first)
  company/connectors.md        category, tool, status, date (connected / not tested / later / none)
  company/connectors-extra.json  your own tools and kinds, and what you hid; only on your word

The categories and their tools come from connectors/catalog.json, merged with the owner's
company/connectors-extra.json (same schema; it adds options or categories, an option of the same
name replaces the catalog's, and its hide block hides tools and kinds you did not pick).
connectors/README.md § Add your own tools.
Every category also takes "none" and "later". "later" comes back on the next run and in --pending.

Usage (py -3 on Windows, python3 on Mac and Linux):
  py -3 core/scripts/connect.py                     ask every category not answered yet, plus the later ones
  py -3 core/scripts/connect.py --all               ask every category, showing the current pick
  py -3 core/scripts/connect.py --only tickets      ask one category
  py -3 core/scripts/connect.py --answers FILE      record picks from JSON, no questions:
                                               {"tickets": "Linear", "meetings": "later", "email": "none",
                                                "chat": {"tool": "Slack", "status": "connected"},
                                                "docs": {"tool": "Notion", "route": "claude.ai connector"}}
                                               A tool name may carry its connector prefix: "Jira (mcp__atlassian__)".
                                               route: "MCP server" or "claude.ai connector", for an option
                                               that lists both; an option with one route takes it
                                               "save_extra": true in an answer object, or at the top level
                                               for every answer, saves a tool no file lists to
                                               company/connectors-extra.json
                                               "prune": true at the top level hides what you did not pick
  py -3 core/scripts/connect.py --pending           one line per category left for later; exit 0
  py -3 core/scripts/connect.py --add-category ID --question "..." --domain "..." [--title T] [--why W]
                                               add a kind of tool to company/connectors-extra.json
  py -3 core/scripts/connect.py --add-option CATEGORY NAME [--kind K] [--connect C] [--test T] [--reads R]
                               [--source URL] [--command CMD] [--prefix mcp__x__]
                                               add a tool, or override one of the same name, in
                                               company/connectors-extra.json; --command and --prefix need --source
  py -3 core/scripts/connect.py --unhide all|CATEGORY|TOOL   show hidden kinds or tools again
  py -3 core/scripts/connect.py --check-extra       validate company/connectors-extra.json; exit 1 when broken
  --show-hidden  ask and list hidden kinds and tools too (--all does the same)
  --dry-run   show what would change, write nothing
  --root DIR  the brain folder (default: the folder above core/scripts/)
After a run that changed § Work tools or company/connectors-extra.json, connect.py reruns
core/scripts/make_config.py --brain <root>, so brain.config.json (ticket and chat prefixes, write gates)
follows the new picks; it prints one line, or the exact command when the rebuild fails.
Exit: 0 done, 1 broken extra file (--check-extra), 2 bad input (unknown category, bad status,
missing file, broken extra file), 3 picks saved but brain.config.json not rebuilt (run the command
it prints).
"""
from __future__ import annotations

import argparse, datetime, json, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_config  # noqa: E402  the prefixes brain.config.json will use, so the two agree

PY = make_config.PY  # the launcher in the commands printed

STATUSES = ("connected", "not tested", "later", "none")
SPECIAL = ("none", "later")
PICKED = ("connected", "not tested")
STATE_HEADER = """# Connectors

<!-- Owner-owned. Written by core/scripts/connect.py and /connect; edit by hand any time.
  One row per kind of tool. Status: connected (the read-only test passed), not tested, later (asked again next run), none.
  Connections and credentials live in Claude Code or claude.ai, never in this file. See connectors/README.md. -->

| Category | Tool | Status | Date |
| --- | --- | --- | --- |
"""


class InputError(Exception):
    pass


def out(msg: str = "") -> None:
    print(msg)


# ---------- catalog ----------

def load_catalog(root: Path) -> dict:
    for path in (root / "connectors" / "catalog.json",
                 Path(__file__).resolve().parents[2] / "connectors" / "catalog.json"):
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    raise InputError("connectors/catalog.json not found")


def categories(catalog: dict) -> dict:
    return {c["id"]: c for c in catalog["categories"]}


# ---------- company/connectors-extra.json ----------

EXTRA_REL = "company/connectors-extra.json"
EXTRA_KINDS = ("claude.ai connector", "MCP server", "export/paste", "unknown")
OPTION_FIELDS = ("name", "aliases", "kind", "connect", "command", "prefixes", "test", "reads", "writes",
                 "can_write", "source", "cell")
OPTION_REQUIRED = ("name", "kind", "connect", "test", "reads", "writes")
CATEGORY_FIELDS = ("id", "title", "domain", "question", "why", "notes", "prefix_needed", "used_by", "options")
PREFIX_PAT = re.compile(r"mcp__(?:[A-Za-z0-9-]|_(?!_))+__")
SERVER_URL = re.compile(r"https://mcp\.|/mcp\b")
UNKNOWN_TEST = "Ask for one recent item, read only."
UNKNOWN_READS = "not known yet; fill in what the brain reads"
EXTRA_ABOUT = ("Owner-owned. Your own tools and kinds of tools, in the schema of connectors/catalog.json. "
               "core/scripts/connect.py merges this file over the catalog: an option here with the same name "
               "replaces the catalog's; a category with a new id is asked after the catalog's. hide lists "
               "the tools (per category) and kinds you chose not to see; --unhide shows them again. Upgrades "
               "never touch this file. A command, server URL or prefix goes in only with a source page that "
               "states it. See connectors/README.md § Add your own tools.")


def line_of(text: str, pattern: str) -> int:
    """1-based line of the first regex match, 0 when none."""
    m = re.search(pattern, text)
    return text.count("\n", 0, m.start()) + 1 if m else 0


def name_line(text: str, key: str, value: str) -> int:
    return line_of(text, '"' + re.escape(key) + r'"\s*:\s*' + re.escape(json.dumps(value)))


def check_option(o, cid: str, text: str) -> list:
    if not isinstance(o, dict) or not isinstance(o.get("name"), str) or not o["name"].strip():
        return [f"line {line_of(text, re.escape(json.dumps(cid)))}: {cid}: every option needs a name"]
    where = f"line {name_line(text, 'name', o['name'])}: {cid}/{o['name']}"
    problems = []
    if o["name"].lower() in SPECIAL:
        problems.append(f"{where}: none and later are offered already; remove this option")
    problems += [f"{where}: unknown field {k!r}" for k in o if k not in OPTION_FIELDS]
    problems += [f"{where}: needs {k}" for k in OPTION_REQUIRED
                 if not isinstance(o.get(k), str) or not o[k].strip()]
    if o.get("kind") and o["kind"] not in EXTRA_KINDS:
        problems.append(f"{where}: kind must be one of {', '.join(EXTRA_KINDS)}")
    if o.get("writes") and o["writes"] != "ask":
        problems.append(f"{where}: writes must be ask")
    pre = o.get("prefixes")
    if pre is not None and not isinstance(pre, dict):
        problems.append(f"{where}: prefixes must map a route to a prefix")
        pre = None
    for route, v in (pre or {}).items():
        if route not in ("MCP server", "claude.ai connector"):
            problems.append(f"{where}: prefix route {route!r} must be MCP server or claude.ai connector")
        if v and not PREFIX_PAT.fullmatch(str(v)):
            problems.append(f"{where}: prefix {v!r} must look like mcp__<server>__")
    has_prefix = any((pre or {}).values())
    if (o.get("command") or has_prefix or SERVER_URL.search(str(o.get("connect", "")))) \
            and not str(o.get("source", "")).startswith("https://"):
        what = "command" if o.get("command") else "prefix" if has_prefix else "server URL"
        problems.append(f"{where}: a {what} needs a source, the https:// page that states it")
    return problems


def validate_extra(text: str, base: dict | None = None) -> tuple:
    """(problems, warnings) for a connectors-extra.json text. Problems name the line to fix.

    Empty text passes. base: the catalog, to tell new categories from catalog ones and to check
    hide names; hide names no file lists are warnings, not problems."""
    if not text.strip():
        return [], []
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return [f"line {e.lineno}: not valid JSON: {e.msg}"], []
    if not isinstance(data, dict):
        return ["line 1: the file must hold one JSON object"], []
    base_cats = categories(base) if base else {}
    cats = data.get("categories", [])
    if not isinstance(cats, list):
        return ["line %d: categories must be a list" % line_of(text, '"categories"')], []
    problems, warnings, seen = [], [], set()
    for c in cats:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not c["id"].strip():
            problems.append("line 1: every category needs an id")
            continue
        cid = c["id"]
        at = f"line {name_line(text, 'id', cid)}"
        if not re.fullmatch(r"[a-z0-9_]+", cid):
            problems.append(f"{at}: category id {cid!r}: lower case letters, digits and _ only")
        if cid in seen:
            problems.append(f"{at}: category id {cid!r} is listed twice; merge them into one")
        seen.add(cid)
        problems += [f"{at}: category {cid}: unknown field {k!r}" for k in c if k not in CATEGORY_FIELDS]
        if cid not in base_cats:
            problems += [f"{at}: new category {cid}: needs {k}" for k in ("domain", "question")
                         if not isinstance(c.get(k), str) or not c[k].strip()]
        if "used_by" in c and not (isinstance(c["used_by"], list) and all(isinstance(u, str) for u in c["used_by"])):
            problems.append(f"{at}: category {cid}: used_by must be a list of file paths")
        opts = c.get("options", [])
        if not isinstance(opts, list):
            problems.append(f"{at}: category {cid}: options must be a list")
            continue
        names = set()
        for o in opts:
            problems += check_option(o, cid, text)
            if isinstance(o, dict) and isinstance(o.get("name"), str):
                if o["name"].lower() in names:
                    problems.append(f"line {name_line(text, 'name', o['name'])}: {cid}/{o['name']}: listed twice")
                names.add(o["name"].lower())
    hide = data.get("hide")
    if hide is not None:
        at = "line %d" % line_of(text, '"hide"')
        if not isinstance(hide, dict) or not isinstance(hide.get("categories", []), list) \
                or not isinstance(hide.get("options", {}), dict) \
                or not all(isinstance(v, list) for v in hide.get("options", {}).values()) \
                or not all(isinstance(n, str) for v in [hide.get("categories", []), *hide.get("options", {}).values()]
                           for n in v):
            problems.append(f'{at}: hide must be {{"categories": [ids], "options": {{"id": [names]}}}}')
        else:
            known = {cid: {o["name"].lower() for o in c["options"]} for cid, c in base_cats.items()}
            for c in cats:
                if isinstance(c, dict) and isinstance(c.get("id"), str):
                    known.setdefault(c["id"], set()).update(
                        o["name"].lower() for o in c.get("options", []) if isinstance(o, dict) and isinstance(o.get("name"), str))
            for cid in hide.get("categories", []):
                if base and cid not in known:
                    warnings.append(f"{at}: hide names category {cid!r}, which no file lists")
            for cid, names in hide.get("options", {}).items():
                for n in names:
                    if base and n.lower() not in known.get(cid, set()):
                        warnings.append(f"{at}: hide names {cid}/{n}, which no file lists")
    return problems, warnings


def merge_catalog(base: dict, extra: dict, show_hidden: bool = True) -> dict:
    """The catalog with the extra file over it: catalog categories first, then extra-only ones.
    An extra option replaces the catalog option of the same name; new ones go last.
    show_hidden False drops what the extra file's hide block lists."""
    merged = dict(base)
    cats = [dict(c, options=list(c["options"])) for c in base["categories"]]
    index = {c["id"]: c for c in cats}
    for ec in extra.get("categories", []):
        cat = index.get(ec["id"])
        if cat is None:
            cat = {"id": ec["id"], "title": ec.get("title") or ec.get("domain", ec["id"]), "why": "", "options": []}
            cats.append(cat)
            index[ec["id"]] = cat
        for k, v in ec.items():
            if k not in ("id", "options"):
                cat[k] = v
        for eo in ec.get("options", []):
            key = eo["name"].lower()
            hit = next((i for i, o in enumerate(cat["options"]) if o["name"].lower() == key), None)
            if hit is None:
                cat["options"].append(dict(eo))
            else:
                cat["options"][hit] = dict(eo)
    if not show_hidden:
        hide = extra.get("hide") or {}
        gone = set(hide.get("categories", []))
        cats = [c for c in cats if c["id"] not in gone]
        for c in cats:
            names = {n.lower() for n in hide.get("options", {}).get(c["id"], [])}
            if names:
                c["options"] = [o for o in c["options"] if o["name"].lower() not in names]
    merged["categories"] = cats
    return merged


def unknown_option(name: str, unverified: str) -> dict:
    """A tool the owner named that no file lists, saved until the owner fills it."""
    return {"name": name, "kind": "unknown", "connect": unverified, "test": UNKNOWN_TEST,
            "reads": UNKNOWN_READS, "writes": "ask"}


class Extra:
    """company/connectors-extra.json, written only on the owner's word."""

    def __init__(self, path: Path, base: dict):
        self.path = path
        text = path.read_text(encoding="utf-8-sig") if path.is_file() else ""
        problems, _ = validate_extra(text, base)
        if problems:
            raise InputError(f"{EXTRA_REL} is broken; fix it ({PY} core/scripts/connect.py --check-extra):\n  "
                             + "\n  ".join(problems))
        self.data = json.loads(text) if text.strip() else {"about": EXTRA_ABOUT, "categories": []}
        self.data.setdefault("categories", [])
        self.dirty = False

    def category(self, cid: str) -> dict:
        c = next((c for c in self.data["categories"] if c["id"] == cid), None)
        if c is None:
            c = {"id": cid, "options": []}
            self.data["categories"].append(c)
        return c

    def add_category(self, cat: dict) -> None:
        self.data["categories"].append(cat)
        self.dirty = True

    def add_option(self, cid: str, option: dict) -> None:
        opts = self.category(cid).setdefault("options", [])
        key = option["name"].lower()
        hit = next((i for i, o in enumerate(opts) if o["name"].lower() == key), None)
        if hit is None:
            opts.append(option)
        else:
            opts[hit] = option
        self.dirty = True

    def hide(self) -> dict:
        h = self.data.setdefault("hide", {})
        h.setdefault("categories", [])
        h.setdefault("options", {})
        return h

    def set_hidden(self, cid: str, names: list | None, whole: bool) -> None:
        """whole: hide the category; else hide these option names in it (none: show them all)."""
        h = self.hide()
        if whole:
            if cid not in h["categories"]:
                h["categories"].append(cid)
            h["options"].pop(cid, None)
        else:
            if cid in h["categories"]:
                h["categories"].remove(cid)
            if names:
                h["options"][cid] = names
            else:
                h["options"].pop(cid, None)
        self.dirty = True

    def unhide(self, what: str) -> list:
        """Remove what from hide: all, a category id, or a tool name. -> what was shown again."""
        h = self.data.get("hide") or {}
        shown = []
        if what.lower() == "all":
            shown = list(h.get("categories", [])) + [f"{c}/{n}" for c, ns in h.get("options", {}).items() for n in ns]
            self.data.pop("hide", None)
        else:
            if what in h.get("categories", []):
                h["categories"].remove(what)
                shown.append(what)
            if what in h.get("options", {}):
                shown += [f"{what}/{n}" for n in h["options"].pop(what)]
            for cid, names in list(h.get("options", {}).items()):
                keep = [n for n in names if n.lower() != what.lower()]
                if len(keep) != len(names):
                    shown.append(f"{cid}/{what}")
                    h["options"][cid] = keep
                    if not keep:
                        del h["options"][cid]
        if shown:
            self.dirty = True
        return shown

    def text(self) -> str:
        return json.dumps(self.data, indent=2, ensure_ascii=False) + "\n"

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8", newline="\n") as f:
            f.write(self.text())


def bare(name: str) -> str:
    """A tool name without a trailing "(mcp__prefix__)"."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()


def routes(opt) -> dict:
    """Connection route -> tool name prefix (None when no source states it)."""
    return (opt or {}).get("prefixes", {})


def pick_route(opt, route):
    """The route an answer means: the one given, else the option's only route, else none."""
    r = routes(opt)
    if route:
        want = route.strip().lower()
        hit = next((k for k in r if k.lower() == want or (want == "mcp" and k == "MCP server")), None)
        if r and hit is None:
            raise InputError(f"{opt['name']}: route must be one of {', '.join(r)}")
        return hit or route
    return next(iter(r)) if len(r) == 1 else None


def find_option(cat: dict, name: str):
    key = bare(name).lower()
    for opt in cat["options"]:
        if key == opt["name"].lower() or key in [a.lower() for a in opt.get("aliases", [])] \
                or key == str(opt.get("cell") or "").lower():  # the cell text comes back as the current pick
            return opt
    return None


# ---------- COMPANY.md ----------

def read(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def section_bounds(lines: list, heading: str):
    start = next((i for i, l in enumerate(lines) if l.rstrip("\r\n").strip() == heading), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return start, end


def cells(line: str) -> list:
    """The cells of a table row, as written: a pipe escaped as \\| is text and keeps its backslash."""
    inner = line.strip().removeprefix("|")
    if inner.endswith("|") and not inner.endswith("\\|"):
        inner = inner[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", inner)]


def is_placeholder(value: str) -> bool:
    return not value or bool(re.fullmatch(r"<[^>]*>", value))


def no_company(company: str) -> bool:
    lines = company.splitlines(True)
    b = section_bounds(lines, "## Company")
    if not b:
        return False
    return any(re.fullmatch(r"-\s*Name:\s*none", l.strip(), re.I) for l in lines[b[0]:b[1]])


def tools_rows(company: str) -> dict:
    """Domain (lower case) -> Tool cell, from COMPANY.md § Work tools."""
    lines = company.splitlines(True)
    b = section_bounds(lines, "## Work tools")
    rows = {}
    if b:
        for l in lines[b[0]:b[1]]:
            if l.lstrip().startswith("|"):
                c = cells(l)
                if len(c) >= 2 and c[0].lower() != "domain" and not set(c[0]) <= set("-: "):
                    rows[c[0].lower()] = c[1]
    return rows


def set_tool(company: str, domain: str, tool: str, notes: str | None = None, clear: str | None = None) -> str:
    """Fill the Tool cell of the Domain row; add the row after the table's last row when missing.

    notes fills an empty or <...> Notes cell; clear empties a Notes cell that holds exactly that text."""
    nl = "\r\n" if "\r\n" in company else "\n"
    lines = company.splitlines(True)
    b = section_bounds(lines, "## Work tools")
    if not b:
        raise InputError("company/COMPANY.md has no ## Work tools section")
    tool = tool.replace("|", "/")
    last = None
    for i in range(b[0], b[1]):
        l = lines[i]
        if not l.lstrip().startswith("|"):
            continue
        last = i
        c = cells(l)
        if c and c[0].lower() == domain.lower():
            c[1] = tool
            while len(c) < 3:
                c.append("")
            if notes and is_placeholder(c[2]):
                c[2] = notes
            elif clear and c[2] == clear:
                c[2] = ""
            end = l[len(l.rstrip("\r\n")):] or nl
            lines[i] = "|" + "|".join(f" {x} " if x else " " for x in c) + "|" + end
            return "".join(lines)
    if last is None:
        raise InputError("company/COMPANY.md § Work tools has no table")
    end = lines[last][len(lines[last].rstrip("\r\n")):] or nl
    if not lines[last].endswith(("\n", "\r")):
        lines[last] += nl
    lines.insert(last + 1, f"| {domain} | {tool} | {notes} |{end}" if notes else f"| {domain} | {tool} | |{end}")
    return "".join(lines)


# ---------- company/connectors.md ----------

def state_rows(text: str) -> dict:
    rows = {}
    for l in text.splitlines():
        if l.lstrip().startswith("|"):
            c = cells(l)
            if len(c) >= 4 and c[0].lower() != "category" and not set(c[0]) <= set("-: "):
                rows[c[0]] = {"tool": c[1], "status": c[2], "date": c[3]}
    return rows


def set_state(text: str, cat_id: str, tool: str, status: str, date: str) -> str:
    if not text.strip():
        text = STATE_HEADER
    nl = "\r\n" if "\r\n" in text else "\n"
    row = f"| {cat_id} | {tool.replace('|', '/')} | {status} | {date} |"
    lines = text.splitlines(True)
    for i, l in enumerate(lines):
        if l.lstrip().startswith("|") and cells(l)[0] == cat_id:
            lines[i] = row + (l[len(l.rstrip("\r\n")):] or nl)
            return "".join(lines)
    last = max((i for i, l in enumerate(lines) if l.lstrip().startswith("|")), default=None)
    if last is None:
        return text.rstrip("\r\n") + nl + nl + STATE_HEADER.split("\n\n", 2)[2].replace("\n", nl) + row + nl
    if not lines[last].endswith(("\n", "\r")):
        lines[last] += nl
    lines.insert(last + 1, row + nl)
    return "".join(lines)


# ---------- the brain ----------

class Brain:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.company_path = self.inside("company/COMPANY.md")
        self.state_path = self.inside("company/connectors.md")
        if not self.company_path.is_file():
            raise InputError(f"{self.root} has no company/COMPANY.md; point --root at a brain")
        self.company = read(self.company_path)
        self.state = read(self.state_path) if self.state_path.is_file() else ""
        self.company_before, self.state_before = self.company, self.state
        self.notes: list = []
        self.base = load_catalog(self.root)
        self.extra = Extra(self.inside(EXTRA_REL), self.base)
        self.refresh()

    def refresh(self) -> None:
        """The merged catalog, all of it (full) and without what hide lists (view)."""
        self.full = merge_catalog(self.base, self.extra.data, show_hidden=True)
        self.view = merge_catalog(self.base, self.extra.data, show_hidden=False)
        self.cats = categories(self.full)

    def hidden_categories(self) -> set:
        return set((self.extra.data.get("hide") or {}).get("categories", []))

    def inside(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if self.root != p and self.root not in p.parents:
            raise InputError(f"{rel} resolves outside the brain")
        return p

    def current(self, cat: dict) -> str:
        cell = tools_rows(self.company).get(cat["domain"].lower(), "")
        if not is_placeholder(cell):
            return cell
        st = state_rows(self.state).get(cat["id"])
        return st["tool"] if st and st["tool"] not in ("", "-") else ""

    def record(self, cat: dict, tool: str, status: str, date: str, route: str | None = None) -> None:
        if status not in STATUSES:
            raise InputError(f"{cat['id']}: status must be one of {', '.join(STATUSES)}")
        if status != "none" and cat["id"] in self.hidden_categories():  # answered again: the kind shows again
            self.extra.data["hide"]["categories"].remove(cat["id"])
            self.extra.dirty = True
        notes = cat.get("notes")
        if status == "none":
            self.company = set_tool(self.company, cat["domain"], "none", clear=notes)
            tool = "none"
        elif tool == "later":
            tool = "-"
        elif tool:
            opt = find_option(cat, tool)
            cell = opt.get("cell", opt["name"]) if opt else bare(tool)
            own = tool[len(bare(tool)):].strip()
            route = pick_route(opt, route) if opt else route
            prefix = routes(opt).get(route) if route else None
            if own:                                 # keep a connector prefix the owner gave
                cell = f"{cell} {own}"
            elif prefix:
                cell = f"{cell} ({prefix})"
            elif cat.get("prefix_needed") and not self.confirmed_prefix(cell, route):
                assumed = self.assumed_prefix(cell)
                if assumed and route != "MCP server":
                    # make_config.py gates the bare name with its own default; say that, not "unknown"
                    head = (f"{cat['title']}: brain.config.json gates {cell} as {assumed} (the claude.ai "
                            "connector). If you connected it another way")
                else:
                    head = (f"{cat['title']}: no known connector prefix for {cell}"
                            + (f" ({route})" if route else "") + ". To fix it")
                self.notes.append(
                    head + ", run `claude mcp list` (or /mcp), find its server name, and add the prefix in brackets"
                    f" to its Tool cell in the Tools table of company/COMPANY.md: {cell} (mcp__<server>__).")
            in_brain = bool(opt and opt.get("cell"))
            self.company = set_tool(self.company, cat["domain"], cell,
                                    notes=None if in_brain else notes, clear=notes if in_brain else None)
        self.state = set_state(self.state, cat["id"], tool or "-", status, date)

    def assumed_prefix(self, name: str) -> str | None:
        """The prefix make_config.py gives this bare name (its CONNECTORS table), or None."""
        return make_config.connector_for(name, make_config.extra_connectors(self.root / "company"))

    def confirmed_prefix(self, name: str, route: str | None = None) -> bool:
        """The Tool cell needs no bracket and the owner no claude mcp list: make_config.py maps the
        bare name to a claude.ai connector prefix and the owner picked that route, or the prefix's
        send tools are confirmed live (SEND_TOOLS: the claude.ai Slack connector)."""
        prefix = self.assumed_prefix(name)
        if not prefix:
            return False
        if prefix in make_config.SEND_TOOLS:
            return make_config.SEND_TOOLS[prefix][0]
        return route == "claude.ai connector" and prefix.startswith("mcp__claude_ai_")

    def work_tools_changed(self) -> bool:
        def body(text):
            lines = text.splitlines()
            b = section_bounds(lines, "## Work tools")
            return lines[b[0]:b[1]] if b else []
        return body(self.company_before) != body(self.company) or self.extra.dirty

    def is_unknown(self, cat: dict, tool: str) -> bool:
        return tool not in SPECIAL and bool(bare(tool)) and find_option(self.cats[cat["id"]], tool) is None

    def save_unknown(self, cat: dict, tool: str) -> None:
        """Offer a tool no file lists next time: kind unknown, the unverified connect text."""
        self.extra.add_option(cat["id"], unknown_option(bare(tool), self.base.get("unverified", "")))
        self.refresh()
        out(f"Saved {bare(tool)} to {EXTRA_REL} under {cat['id']}; fill in how to connect it there.")

    def has_pick(self) -> bool:
        return any(r["status"] in PICKED for r in state_rows(self.state).values())

    def prune(self) -> list:
        """Hide the options not picked in each picked category, and each category answered none.
        Later and unanswered categories stay as they are. -> one line per change."""
        lines = []
        for cid, row in state_rows(self.state).items():
            cat = self.cats.get(cid)
            if not cat:
                continue
            if row["status"] in PICKED:
                pick = find_option(cat, row["tool"])
                others = [o["name"] for o in cat["options"] if o is not pick]
                self.extra.set_hidden(cid, others, whole=False)
                if others:
                    lines.append(f"{cid}: hid {', '.join(others)}")
            elif row["status"] == "none":
                self.extra.set_hidden(cid, None, whole=True)
                lines.append(f"{cid}: hid the whole kind (answered none)")
        self.refresh()
        return lines

    def changes(self) -> list:
        return [p for p, a, b in ((self.company_path, self.company_before, self.company),
                                  (self.state_path, self.state_before, self.state)) if a != b] \
            + ([self.extra.path] if self.extra.dirty else [])

    def save(self) -> list:
        changed = self.changes()
        if self.company != self.company_before:
            write(self.company_path, self.company)
        if self.state != self.state_before:
            write(self.state_path, self.state)
        if self.extra.dirty:
            self.extra.save()
        return changed


def parse_answer(cat: dict, value) -> tuple:
    """-> (tool, status, route) from an answers-file value."""
    route = None
    if isinstance(value, dict):
        tool, status = str(value.get("tool", "")).strip(), str(value.get("status", "")).strip().lower()
        route = str(value["route"]).strip() if value.get("route") else None
    elif isinstance(value, str):
        tool, status = value.strip(), ""
    else:
        raise InputError(f"{cat['id']}: answer must be a tool name, none, later, or an object")
    if tool.lower() in SPECIAL:
        return tool.lower(), tool.lower(), None
    if not tool:
        if status in SPECIAL:
            return status, status, None
        raise InputError(f"{cat['id']}: no tool given")
    status = status or "not tested"
    if status not in STATUSES:
        raise InputError(f"{cat['id']}: status must be one of {', '.join(STATUSES)}")
    return tool, status, route


def show_option(cat: dict, catalog: dict, tool: str) -> None:
    opt = find_option(cat, tool)
    if not opt:
        out(f"  {bare(tool)} is not in the catalog. {catalog.get('unverified', '')}")
        out("  Test: ask for one recent item, read only.")
        return
    out(f"  How to connect ({opt['kind']}): {opt['connect']}")
    if opt.get("command"):
        out(f"  Command: {opt['command']}")
    out(f"  Test, read only: {opt['test']}")
    out(f"  The brain reads: {opt['reads']}. Writes: "
        + (f"{opt['can_write']}." if opt.get("can_write") else "only with your yes."))
    if opt.get("source"):
        out(f"  Source: {opt['source']}")


def ask(prompt: str) -> str:
    return input(prompt).strip()


def yes(answer: str) -> bool:
    return answer.strip().lower() in ("y", "yes")


def interactive(brain: Brain, catalog: dict, cats: list, date: str) -> None:
    """cats: the categories as shown (hidden options left out); records use the full category."""
    for n, cat in enumerate(cats, 1):
        full = brain.cats.get(cat["id"], cat)
        cur = brain.current(cat)
        out()
        out(f"[{n}/{len(cats)}] {cat['title']}")
        out(cat["question"])
        if cat.get("why"):
            out(f"Why: {cat['why']}")
        if cur:
            out(f"Current pick: {cur}")
        for i, opt in enumerate(cat["options"], 1):
            out(f"  {i}. {opt['name']} ({opt['kind']})")
        out("  n. none   l. later   or type another tool's name" + ("   Enter keeps the current pick" if cur else ""))
        while True:
            a = ask("> ")
            if not a and cur:
                tool = cur
            elif a.isdigit() and 1 <= int(a) <= len(cat["options"]):
                tool = cat["options"][int(a) - 1]["name"]
            elif a.isdigit():
                out(f"  Pick 1 to {len(cat['options'])}, n, l, or type the tool's name.")
                continue
            elif a.lower() in ("n", "none"):
                tool = "none"
            elif a.lower() in ("l", "later"):
                tool = "later"
            elif a:
                tool = a
            else:
                continue
            break
        if tool in SPECIAL:
            brain.record(full, tool, tool, date)
            continue
        if tool == cur and state_rows(brain.state).get(cat["id"], {}).get("status") == "connected":
            continue
        show_option(full, catalog, tool)
        c = ask("Connected? (y/n/later) ").lower()
        status = {"y": "connected", "yes": "connected", "later": "later", "l": "later"}.get(c, "not tested")
        route = None
        r = list(routes(find_option(full, tool)))
        if len(r) > 1 and bare(tool) == tool and status != "later":
            got = ask("How is it connected? " + "   ".join(f"{i}. {k}" for i, k in enumerate(r, 1))
                      + "   Enter: not sure ")
            route = r[int(got) - 1] if got.isdigit() and 1 <= int(got) <= len(r) else None
        unknown = brain.is_unknown(full, tool)
        brain.record(full, tool, status, date, route)
        if unknown and status != "later" and \
                yes(ask(f"Save {bare(tool)} to {EXTRA_REL} so it is offered next time? (y/n) ")):
            brain.save_unknown(full, tool)


PRUNE_Q = "Hide the tools and categories you did not pick, so /connect shows only yours? (y/n) "


def pending(brain: Brain, cats: dict) -> list:
    lines = []
    hidden = brain.hidden_categories()
    for cid, row in state_rows(brain.state).items():
        if row["status"] == "later" and cid not in hidden:
            title = cats[cid]["title"] if cid in cats else cid
            lines.append(f"Connect later: {title} ({PY} core/scripts/connect.py --only {cid})")
    return lines


def check_extra(root: Path) -> int:
    path = root / EXTRA_REL
    if not path.is_file():
        out(f"{EXTRA_REL}: none; nothing to check")
        return 0
    problems, warnings = validate_extra(path.read_text(encoding="utf-8-sig"), load_catalog(root))
    for p in problems:
        out(f"  {EXTRA_REL} {p}")
    for w in warnings:
        out(f"  {EXTRA_REL} {w} (warning)")
    out(f"{EXTRA_REL}: {len(problems)} problems, {len(warnings)} warnings")
    return 1 if problems else 0


def add_category(brain: Brain, args) -> str:
    cid = args.add_category
    if not re.fullmatch(r"[a-z0-9_]+", cid):
        raise InputError(f"category id {cid!r}: lower case letters, digits and _ only")
    if cid in brain.cats:
        raise InputError(f"category {cid} exists already; add tools with --add-option {cid} NAME")
    if not args.question or not args.domain:
        raise InputError("--add-category needs --question and --domain")
    cat = {"id": cid, "title": args.title or args.domain, "domain": args.domain,
           "question": args.question, "why": args.why or "", "options": []}
    brain.extra.add_category(cat)
    return f"Added category {cid} ({args.domain}) to {EXTRA_REL}; it is asked after the catalog's."


def add_option(brain: Brain, args) -> str:
    cid, name = args.add_option
    if cid not in brain.cats:
        raise InputError(f"unknown category {cid}; known: {', '.join(brain.cats)}")
    if (args.command or args.prefix) and not args.source:
        raise InputError("--command and --prefix need --source: the vendor's or Anthropic's page that states them")
    opt = unknown_option(name.strip(), brain.base.get("unverified", ""))
    if args.kind:
        opt["kind"] = args.kind
    for key in ("connect", "test", "reads", "command", "source"):
        if getattr(args, key):
            opt[key] = getattr(args, key)
    if args.prefix:
        opt["prefixes"] = {"MCP server": args.prefix}
    problems = check_option(opt, cid, "")
    if problems:
        raise InputError("; ".join(p.split(": ", 1)[1] for p in problems))
    over = find_option(brain.cats[cid], name) is not None
    brain.extra.add_option(cid, opt)
    return (f"{'Overrode' if over else 'Added'} {name} in {cid}, in {EXTRA_REL}.")


def rebuild_config(root: Path) -> bool:
    """Rerun make_config so brain.config.json follows the new picks. One line out; on failure the
    exact command goes to stderr. -> True when brain.config.json is current."""
    script = root / "core" / "scripts" / "make_config.py"
    if not script.is_file():
        script = Path(__file__).resolve().parent / "make_config.py"
    cmd = [sys.executable, str(script), "--brain", str(root)]
    shown = f'{PY} "{script}" --brain "{root}"'
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as err:
        print(f"connect.py: brain.config.json NOT rebuilt ({err}); the mods still use the old tools. Run: {shown}",
              file=sys.stderr)
        return False
    if r.returncode != 0:
        print(f"connect.py: brain.config.json NOT rebuilt (make_config exit {r.returncode}); the mods still use "
              f"the old tools. Run: {shown}", file=sys.stderr)
        for line in r.stderr.strip().splitlines():
            print("  " + line, file=sys.stderr)
        return False
    warned = sum(1 for line in r.stderr.splitlines() if "warning:" in line)
    out("brain.config.json rebuilt for the new tools" + (f" ({warned} make_config warning(s): run {shown} to read them)"
                                                         if warned else ""))
    return True


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Connect your tools, one kind at a time.")
    ap.add_argument("--answers", metavar="FILE")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", metavar="CATEGORY")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--show-hidden", action="store_true")
    ap.add_argument("--pending", action="store_true")
    ap.add_argument("--check-extra", action="store_true")
    ap.add_argument("--unhide", metavar="all|CATEGORY|TOOL")
    ap.add_argument("--add-category", metavar="ID")
    ap.add_argument("--add-option", nargs=2, metavar=("CATEGORY", "NAME"))
    for flag in ("question", "domain", "title", "why", "kind", "connect", "test", "reads", "source", "command", "prefix"):
        ap.add_argument(f"--{flag}")
    ap.add_argument("--root", metavar="DIR", default=str(Path(__file__).resolve().parents[2]))
    args = ap.parse_args(argv)
    try:
        if args.check_extra:
            return check_extra(Path(args.root).resolve())
        brain = Brain(Path(args.root))
        catalog = brain.full
        cats = brain.cats
        if args.pending:
            for line in pending(brain, cats):
                out(line)
            return 0
        edit = None
        if args.add_category:
            edit = add_category(brain, args)
        elif args.add_option:
            edit = add_option(brain, args)
        elif args.unhide:
            shown = brain.extra.unhide(args.unhide)
            if not shown:
                raise InputError(f"nothing hidden matches {args.unhide}")
            edit = "Shown again: " + ", ".join(shown)
        if edit:
            out(edit)
            if args.dry_run:
                out("Dry run, nothing written. Would change: " + EXTRA_REL)
            else:
                brain.extra.save()
                out("Changed: " + EXTRA_REL)
                if not rebuild_config(brain.root):
                    return 3
            return 0
        if args.only and args.only not in cats:
            raise InputError(f"unknown category {args.only}; known: {', '.join(cats)}")
        if no_company(brain.company):
            out("No company set (COMPANY.md § Company says Name: none): recording your personal tools.")
        date = datetime.date.today().isoformat()
        prune = None
        if args.answers:
            path = Path(args.answers)
            if not path.is_file():
                raise InputError(f"answers file not found: {path}")
            answers = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(answers, dict):
                raise InputError("answers file must hold one JSON object")
            save_all = bool(answers.pop("save_extra", False))
            prune = answers.pop("prune", None)
            unknown = [k for k in answers if k not in cats]
            if unknown:
                raise InputError(f"unknown category {', '.join(unknown)}; known: {', '.join(cats)}")
            if args.only:
                answers = {k: v for k, v in answers.items() if k == args.only}
            parsed = [(cats[k], *parse_answer(cats[k], v),
                       save_all or (isinstance(v, dict) and bool(v.get("save_extra"))))
                      for k, v in answers.items()]
            for cat, tool, status, route, save in parsed:
                unknown_tool = brain.is_unknown(cat, tool)
                brain.record(cat, tool, status, date, route)
                out(f"{cat['id']}: {tool} ({status})")
                if save and unknown_tool and status != "later":
                    brain.save_unknown(cat, tool)
        else:
            show_all = args.all or args.show_hidden
            shown = categories(brain.full if show_all else brain.view)
            done = state_rows(brain.state)
            if args.only:
                todo = [shown.get(args.only, cats[args.only])]
            else:
                todo = [c for c in (brain.full if show_all else brain.view)["categories"]
                        if args.all or done.get(c["id"], {}).get("status") in (None, "later")]
            if not todo:
                out("Every category is answered. --all asks again; --only CATEGORY asks one.")
                return 0
            try:
                interactive(brain, catalog, todo, date)
                if brain.has_pick():
                    prune = yes(ask(PRUNE_Q))
            except (EOFError, KeyboardInterrupt):
                out()
                out("Stopped. Answers so far are kept.")
        if prune and brain.has_pick():
            for line in brain.prune():
                out(f"Hidden: {line}")
            out("Hidden in company/connectors-extra.json; --show-hidden lists them, --unhide all shows them again.")
        for note in brain.notes:
            out(note)
        rels = [p.relative_to(brain.root).as_posix() for p in brain.changes()]
        if args.dry_run:
            out("Dry run, nothing written. Would change: " + (", ".join(rels) or "nothing"))
        else:
            rebuild = brain.work_tools_changed()
            brain.save()
            out("Changed: " + (", ".join(rels) or "nothing"))
            if pending(brain, cats):
                out("Categories left for later come back on the next run and in --pending.")
            if rebuild and not rebuild_config(brain.root):
                return 3
        return 0
    except InputError as e:
        print(f"connect.py: {e}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"connect.py: bad JSON: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
