#!/usr/bin/env python3
"""The brain's scoreboard of rules, checks and lessons, and the monthly prune list.

Usage:
  scores.py score [--brain DIR] [--out PATH] [--json] [--months 3] [--today YYYY-MM-DD]
  scores.py score --check [--brain DIR] [--out PATH] [--today YYYY-MM-DD]
  scores.py prune [--brain DIR] [--out PATH] [--months 3] [--today YYYY-MM-DD]
  scores.py history [--backfill] [--since YYYY-MM-DD] [--scratch DIR] [--brain DIR] [--today YYYY-MM-DD]
  scores.py bump <ref>... helpful|harmful [--run SKILL [--kind KIND]] [--session ID] [--brain DIR] [--today YYYY-MM-DD]
  scores.py applied <skill> [<ref>...] [--all-active] [--kind KIND] [--session ID] [--brain DIR] [--today YYYY-MM-DD]

score writes the scoreboard, default knowledge/org/scores.md: a summary of counts per verdict, then
one table per kind (item | uses | helpful | harmful | last used | verdict), worst first:
  Pattern checks   each check id of the merged check library (checks.json next to brain.config.json,
                   else built from the layers): fires in the fire logs, last fire, answers
  Rule files       every .md under core/rules/, .claude/rules/, <person layer>/rules/ and config
                   rulesRoots: loads, the context mod's `loader` fire lines whose detail is the file
  Rule items       each `## ` item with a `Recurred:` line: its correction dates (a date inside a
                   parenthesized note on the line is not one); 3 or more in the last 30 days is
                   `keeps breaking`, else not measured (corrections, not uses)
  Lessons          every lessons file (§ Skill rules Lessons file cells in COMPANY.md and PERSONAL.md,
                   core/skills/*/lessons.md, <layer>/skills/*/lessons.md, .claude/commands/lessons/*.md):
                   `<date> | <step> | <what> | <rule> | count N [helpful H harmful M] [last D] [in skill]`;
                   a line with only `count N` has helpful and harmful unknown (blank); a file of free
                   bullets is listed as "unscored format, N bullets"
  Stress checks    the stress run logs (§ Skill rules Run log cells of the stress rows, and
                   core/skills/stress/runs.md): runs per type; per check, the optional trailing field
                   `checks <n>:kept|dropped,...` (kept is helpful, dropped is harmful)
--check writes nothing: exit 1 when the scoreboard is missing or its Generated date is older than
CHECK_MAX_DAYS days. --json also prints the scores as JSON.

prune runs score (so it writes the scoreboard too), then drafts/<today>-prune.md: one ranked list,
keeps breaking (first, with its dates: needs a check or a sharper rule), harmful, stale, unused, skills that do not
beat plain Claude (knowledge/org/baseline.md, from baseline.py; the owner keeps, changes or cuts), near-duplicate rule lines (near_dup.py), lesson merges (lesson lines of every
lessons file, same file or not, whose rules are one rule: the survivor and the summed counts), dead cites
(check_cites.py, plus files a lesson line names that no longer exist), over size budget (size_budget.py: the
always-loaded total or a skill, lessons or digest file past its token budget; never cut automatically), ready to promote; each line is what | evidence | proposed action. It moves, archives and deletes nothing: the
owner picks, and archiving follows .claude/rules/drafts-and-archiving.md. Then it sets the Last run cell of the
Brain prune row of knowledge/org/recurring-reads.md to today, and changes nothing else there.

score and prune also merge one dated row into knowledge/org/scores-history.md (not when score has --out):
counts per verdict, lessons and lessons in skill, then Recurred dates, stress runs, their open holes and fire
lines dated in the row's calendar month, then Corrections: the `correction` fire lines of the context mod
(answer allow in log mode, warn in on mode) in the 7 days up to the row's date. A history file with fewer
columns keeps its rows; a column they lack stays blank. One row per day; a second run replaces it. history --backfill adds a
row for each Sunday from --since up to today, scored on a git archive of the last commit before that day and
the live fire logs up to that day; days with no commit before them are named and skipped.

Lesson refs: `<lessons file>#<key>`, the key the first 8 hex digits of the sha1 of the line's date and rule
cells, so a ref survives lines added, merged or archived above it (a rule edit gives a new key, and an old ref
to it fails as not found rather than bumping a neighbour). `<lessons file>:<line>` is accepted as input and
stored as its key.

bump raises helpful or harmful by 1 on each lesson line named and sets its `last` to today (apply --counts:
the session's date; `last` never moves back); a line with only `count N` gets `helpful H harmful M last D`
after the count. Only those lines change; every ref is checked
before any file is written. --run SKILL adds the refs of that skill's last `applied` line, scored for the session
on that line. A ref its session recorded as applied gets a `counted` line too, and one already counted for that
session is skipped, so apply --counts never scores the same use again.
applied appends `<date> | applied | <ref>, ... | session <id> skill <skill>` to the skill's run log (its § Skill
rules Run log cell, else runs.md next to its SKILL.md, else <lessons stem>-runs.md next to its lessons file): the
lessons a run used, so the owner's later keep or correction bumps them. --all-active records every lesson line
of the skill's lessons file not scored harmful (the skill's step 1 runs it after reading its lessons). --kind
picks the § Skill rules row of that kind (stress: prd, deck); a skill whose kinds have different files needs it. The
session is --session, else $CLAUDE_CODE_SESSION_ID (Claude Code sets it in every shell; it is the transcript's
file name, so corrections.py export joins the owner's messages to it), else $CLAUDE_SESSION_ID, else today's
date. A ref the session already recorded is not written twice. corrections.py apply --counts bumps them and
appends `<date> | counted | <ref> helpful|harmful | session <id>` so no session's use is counted twice.

Fire logs: the configured fires dir (config fires.dir, relative to the brain root, else
<brain>/.pm-brain/mod-fires; the same as ship.py resolve_fires) and <claude dir>/mod-fires (older
lines and other mods write there), the <YYYY-MM>.jsonl files of the last --months months. Identical
lines are counted once. Both line shapes are read: {date, mod, check, answer, ...} and the older
{ts, mod, check, result}.

Verdicts, worst first (thresholds are the constants below):
  keeps breaking  a rule item with BREAK_DATES or more `Recurred:` dates in the last BREAK_DAYS days: the
                rule is written and still broken, so it needs a check or a sharper rule
  harmful       a lesson with harmful >= 1 and harmful >= helpful; a stress check dropped in the
                last HARMFUL_STREAK runs that name it
  stale         used, but not in the last N days (PERSONAL.md § Cadence settings `Prune stale after:
                <N> days`, default STALE_DAYS); a lesson at count 1, helpful under
                PROMOTE_HELPFUL, older than LESSON_STALE_DAYS days, not in skill
  unused        measurable, its tier running, no use in the window (a check that runs only in ship.py: no
                hit in the last SHIP_UNUSED_RUNS or more ship.py runs, counted from its `ship-run` fire lines,
                so a check that never ran is not called unused); a stress check named in none of
                the last UNUSED_RUNS runs that carry the checks field
  promote       a lesson not in skill with harmful 0 or blank and count PROMOTE_COUNT or more, or helpful
                PROMOTE_HELPFUL or more (kept that often counts as verified)
  healthy
  not measured  with the reason: tier not running (every tier's mod is off in enabledPlugins), the
                fire log covers fewer than MIN_COVERAGE_DAYS days, loads on index or judgment only,
                no checks field yet, mod state unknown (no readable settings.json)
Nothing is ever called dead. A malformed line is skipped and counted in the summary.

Exit 0 on success, 1 on --check failing, 2 on bad arguments. Python 3.9+, standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "checks"))

import startup  # noqa: E402  (section, field, front matter, rules roots: one reader of each)
import baseline  # noqa: E402  (the skill-baseline board: skills that do not beat plain Claude)
import size_budget  # noqa: E402  (loaded files past their token budget)

STALE_DAYS = 60          # PERSONAL.md § Cadence settings "Prune stale after: <N> days" overrides
LESSON_STALE_DAYS = 90   # a count-1 lesson not in skill, older than this and helpful under PROMOTE_HELPFUL, is stale
MIN_COVERAGE_DAYS = 30   # zero uses count as unused only when the fire log covers this many days
HARMFUL_STREAK = 3       # a stress check dropped in this many runs in a row is harmful
UNUSED_RUNS = 5          # a stress check that found nothing in this many runs is unused
SHIP_UNUSED_RUNS = 10    # a ship-only check with no hit is unused only after this many ship.py runs
SHIP_RUN = "ship-run"    # ship.py's one fire line per run
CHECK_MAX_DAYS = 35      # score --check fails on a scoreboard older than this
PROMOTE_COUNT = 2        # a lesson seen this many times, harmful 0, is ready to promote ...
PROMOTE_HELPFUL = 3      # ... and so is one kept this many times, harmful 0
BREAK_DATES = 3          # a rule item with this many Recurred dates ...
BREAK_DAYS = 30          # ... in this many days keeps breaking
CORRECTION = ("context", "correction")   # the context mod's correction fire line
CORRECTION_ANSWERS = ("allow", "warn")   # log mode writes allow, on mode warn
CORRECTION_DAYS = 7      # the history row's Corrections column: fire lines in this many days up to its date
DEFAULT_MONTHS = 3
NEAR_DUP_MAX = 20        # near-duplicate pairs listed in the prune list; the rest are counted
SCORES_REL = "knowledge/org/scores.md"
FIRES_DEFAULT = ".pm-brain/mod-fires"
CONFIG_NAME = "brain.config.json"
VERDICTS = ("keeps breaking", "harmful", "stale", "unused", "promote", "healthy", "not measured")
# Where each check-library tier runs (core/scripts/checks/SCHEMA.md): None is a script, run on call.
TIER_MODS = {"ship": None, "send": "gate", "reply": "reply-check", "ask": "reply-check"}
CHECK_MODS = {"ship", "artifact-gate", "gate", "reply-check", "context"}
# A code row whose `in` names core/mods/<mod> runs in that mod, whatever its tier (the context mod's
# open-unasked and reply-length rows, say): its fires and its on or off state are that mod's.
IN_MOD = re.compile(r"^core/mods/([a-z0-9-]+)/?$")
LOADER = ("context", "loader")
ENDING = "Nothing moved. The owner picks; archiving follows .claude/rules/drafts-and-archiving.md."

DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
PARENS = re.compile(r"\([^()]*\)")


def recurred_dates(line: str) -> list[str]:
    """The correction dates of a `Recurred:` line: dates in the list itself, not dates quoted inside a
    parenthesized note ("2026-12-11 (reopened it; first seen 2026-11-23)" is one date)."""
    prev = None
    while prev != line:
        prev, line = line, PARENS.sub("", line)
    return DATE.findall(line)
LESSON = re.compile(r"^\s*(\d{4}-\d{2}-\d{2})\s*\|")
RUN = re.compile(r"^\s*(\d{4}-\d{2}-\d{2})\s*\|\s*([^|]+?)\s*\|")
CHECKS_FIELD = re.compile(r"^checks\s+(.+)$", re.I)
CHECK_MARK = re.compile(r"^([A-Za-z]*\d+)\s*:\s*(kept|dropped)$", re.I)
NUMBERED = re.compile(r"^\s*(?:-\s*)?([A-Z]{0,3}\d+)\.\s+\S")
COMMENT = re.compile(r"<!--.*?-->", re.S)
PLACEHOLDER = re.compile(r"^<[^>]*>$")
GENERATED = re.compile(r"Generated (\d{4}-\d{2}-\d{2})")


class Usage(Exception):
    pass


# ---------- small readers ----------

def read(p) -> str:
    try:
        return pathlib.Path(p).read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return ""


def day(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return None



def cells_of(line: str) -> list[str]:
    """The cells of a table row as written: an escaped pipe is text, not a cell edge."""
    s = line.strip()
    s = s[1:] if s.startswith("|") else s
    s = s[:-1] if s.endswith("|") and not s.endswith("\\|") else s
    return re.split(r"(?<!\\)\|", s)


def rel(p: pathlib.Path, brain: pathlib.Path) -> str:
    try:
        return p.resolve().relative_to(brain.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def no_comments(text: str) -> str:
    """The text with HTML comments blanked, line numbers kept."""
    return COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text.replace("\r\n", "\n"))


def cell_path(cell: str):
    """The path in a table cell: the first backticked value, else the text before a space; None when blank,
    a placeholder or none."""
    c = (cell or "").strip()
    m = re.search(r"`([^`]+)`", c)
    v = (m.group(1) if m else c.split(" (")[0].split(", ")[0]).strip()
    if not v or PLACEHOLDER.match(v) or re.match(r"none\b", v, re.I) or "<" in v:
        return None
    return v


def table(body: str) -> list[dict]:
    """The rows of the first markdown table in a section body, keyed by lower-case header."""
    rows, head = [], None
    for line in body.split("\n"):
        s = line.strip()
        if not s.startswith("|"):
            if head is not None and rows:
                break
            continue
        cells = [c.strip() for c in cells_of(s)]
        if head is None:
            head = [c.lower() for c in cells]
        elif all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        else:
            rows.append(dict(zip(head, cells)))
    return rows


def cut(s: str, n: int = 80) -> str:
    s = " ".join(str(s).split()).replace("\u2014", ",")
    return s if len(s) <= n else s[: n - 3].rstrip() + "..."


# ---------- the brain ----------

class Brain:
    def __init__(self, root: pathlib.Path, today: dt.date, months: int, claude_dir: pathlib.Path):
        self.root, self.today, self.months, self.claude_dir = root, today, months, claude_dir
        self.skips: dict[str, int] = {}
        self.more_fires: list[pathlib.Path] = []  # history backfill: the live brain's fire logs
        self.early_fires: list[dict] = []  # read_fires: lines of the 7-day week before the window, for Corrections
        self.notes: list[str] = []
        self.config_path = root / CONFIG_NAME if (root / CONFIG_NAME).is_file() else None
        try:
            self.config = json.loads(read(self.config_path)) if self.config_path else {}
        except ValueError:
            self.config, self.config_path = {}, None
            self.notes.append(f"{CONFIG_NAME} is not valid JSON: read as empty")
        layers = self.config.get("layers") if isinstance(self.config.get("layers"), dict) else {}
        self.person = str(layers.get("person") or "personal").strip("/")
        self.company = str(layers.get("company") or "company").strip("/")
        self.personal_md = read(root / self.person / "PERSONAL.md")
        self.company_md = read(root / self.company / "COMPANY.md")
        self.stale_days = self.stale_setting()
        y, m = today.year, today.month - (months - 1)
        while m < 1:
            y, m = y - 1, m + 12
        self.start = dt.date(y, m, 1)

    def skip(self, what: str, n: int = 1) -> None:
        self.skips[what] = self.skips.get(what, 0) + n

    def stale_setting(self) -> int:
        v = startup.field(startup.section(self.personal_md, "Cadence settings"), "Prune stale after")
        m = re.match(r"\s*(\d+)", v)
        return int(m.group(1)) if m else STALE_DAYS

    def skill_rows(self) -> list[dict]:
        out = []
        for text in (self.company_md, self.personal_md):
            for r in table(startup.section(text, "Skill rules")):
                if cell_path(r.get("skill", "")) is None:
                    continue
                out.append(r)
        return out

    def age(self, d) -> int | None:
        return (self.today - d).days if d else None


# ---------- fire logs ----------

def fires_dirs(b: Brain) -> list[pathlib.Path]:
    d = str(((b.config.get("fires") or {}) if isinstance(b.config.get("fires"), dict) else {}).get("dir") or "")
    if d.startswith("~/") or d.startswith("~\\") or d == "~":
        import claude_config
        p = claude_config.home_folder() / d[2:]
    else:
        p = pathlib.Path(d) if d else b.root / FIRES_DEFAULT
        if not p.is_absolute():
            p = b.root / p
    out = []
    for q in (p, b.claude_dir / "mod-fires", *b.more_fires):
        if q.resolve() not in [o.resolve() for o in out]:
            out.append(q)
    return out


def read_fires(b: Brain) -> tuple[list[dict], dict]:
    seen, out = set(), []
    b.early_fires = []
    since = min(b.start, week_start(b))
    stats = {"dirs": [], "files": 0, "lines": 0, "duplicates": 0}
    for d in fires_dirs(b):
        stats["dirs"].append(d.as_posix())
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.jsonl")):
            m = re.fullmatch(r"(\d{4})-(\d{2})(?:-\d+)?\.jsonl", f.name)   # -2: the month's next part
            # a file named for a UTC month can hold the first local hours of the next one
            if not m or dt.date(int(m.group(1)), int(m.group(2)), 1) + dt.timedelta(days=31) < since:
                continue
            stats["files"] += 1
            for line in read(f).split("\n"):
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                    if not isinstance(raw, dict):
                        raise ValueError
                    when = day(startup.local_day(raw.get("date") or raw.get("ts")))   # UTC time, the owner's own day
                    if when is None or not isinstance(raw.get("check"), str) or not isinstance(raw.get("mod"), str):
                        raise ValueError
                except ValueError:
                    b.skip("fire lines")
                    continue
                key = json.dumps(raw, sort_keys=True, ensure_ascii=False)
                if key in seen:
                    stats["duplicates"] += 1
                    continue
                seen.add(key)
                if when < since or when > b.today:
                    continue
                stats["lines"] += when >= b.start
                detail = str(raw.get("detail") or "").replace("\\", "/")
                (out if when >= b.start else b.early_fires).append({"date": when, "mod": raw["mod"], "check": raw["check"],
                            "answer": str(raw.get("answer") or raw.get("result") or ""), "detail": detail,
                            "rule": str(raw.get("rule") or "").strip()})
    return out, stats


def week_start(b: Brain) -> dt.date:
    """The first day of the history row's Corrections column."""
    return b.today - dt.timedelta(days=CORRECTION_DAYS - 1)


def first_line(fires, mod: str, check: str | None = None):
    ds = [f["date"] for f in fires if f["mod"] == mod and (check is None or f["check"] == check)]
    return min(ds) if ds else None


def plugins(b: Brain):
    """enabledPlugins from <claude dir>/settings.json, or None when there is none to read."""
    try:
        data = json.loads((b.claude_dir / "settings.json").read_text("utf-8-sig"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    ep = data.get("enabledPlugins") if isinstance(data, dict) else None
    return ep if isinstance(ep, dict) else {}


def mod_on(ep, mod: str):
    """True or False for a mod in enabledPlugins (absent is off); None when the settings were unreadable."""
    if ep is None:
        return None
    return any(k.split("@")[0] == mod and v is True for k, v in ep.items())


# ---------- verdict helpers ----------

def item(section, name, uses="", helpful="", harmful="", last=None, verdict="healthy", where="", why="", action=""):
    return {"section": section, "item": name, "uses": uses, "helpful": helpful, "harmful": harmful,
            "last": last.isoformat() if isinstance(last, dt.date) else (last or ""), "verdict": verdict,
            "where": where, "why": why, "action": action}


def use_verdict(b: Brain, n: int, last, covered_from, on, what: str):
    """Verdict for an item measured by uses in the fire log."""
    if on is None:
        return "not measured (mod state unknown: no readable settings.json)"
    if on is False:
        return "not measured (tier not running)"
    if n:
        return "stale" if b.age(last) > b.stale_days else "healthy"
    days = b.age(covered_from) if covered_from else 0
    if days < MIN_COVERAGE_DAYS:
        return f"not measured ({what} log covers {days} days)"
    return "unused"


def base(verdict: str) -> str:
    return verdict.split(" (")[0]


# ---------- the five kinds ----------

def check_rows(b: Brain) -> list[dict]:
    if b.config_path is None:
        b.notes.append("no brain.config.json: no pattern checks read")
        return []
    import lib
    f = b.config_path.parent / "checks.json"
    try:
        if f.is_file():
            return lib.load_checks(f)
        import export
        import gates
        _c, rows, _p, _b = export.build(b.config_path)
        return gates.strip_off(b.config_path, rows, "checks")
    except Exception as err:  # noqa: BLE001
        b.notes.append(f"check library not read: {err}")
        return []


def score_checks(b: Brain, fires, ep) -> list[dict]:
    runs_of_ship = sum(1 for f in fires if f["mod"] == "ship" and f["check"] == SHIP_RUN)
    tiers: dict[str, set] = {}
    in_mod: dict[str, str] = {}
    for r in check_rows(b):
        if isinstance(r, dict) and isinstance(r.get("id"), str):
            tiers.setdefault(r["id"], set()).update((r.get("tiers") or {}).keys())
            m = IN_MOD.match(str(r.get("in") or "").replace("\\", "/")) if r.get("match") == "code" else None
            if m:
                in_mod[r["id"]] = m.group(1)
    out = []
    for cid in sorted(tiers):
        hits = [f for f in fires if f["check"] == cid and f["mod"] in CHECK_MODS]
        answers: dict[str, int] = {}
        for h in hits:
            answers[h["answer"] or "?"] = answers.get(h["answer"] or "?", 0) + 1
        last = max((h["date"] for h in hits), default=None)
        states, starts = [], []
        for t in sorted(tiers[cid]):
            mod = in_mod.get(cid, TIER_MODS.get(t))
            states.append(True if mod is None else mod_on(ep, mod))
            if mod is None:
                starts.append(first_line(fires, "ship"))
            elif states[-1]:
                starts.append(first_line(fires, mod))
        on = True if True in states else (None if None in states else False)
        starts = [s for s in starts if s]
        verdict = use_verdict(b, len(hits), last, min(starts) if starts else None, on, "fire")
        live_mods = [m for t in tiers[cid] for m in [in_mod.get(cid, TIER_MODS.get(t))] if m is not None and mod_on(ep, m)]
        if not hits and "ship" in tiers[cid] and not live_mods and on is not None:
            ran = runs_of_ship
            if ran >= SHIP_UNUSED_RUNS:
                verdict = "unused"
            elif ran:
                verdict = f"not measured ({ran} ship runs, fewer than {SHIP_UNUSED_RUNS})"
            else:
                verdict = "not measured (no ship-run lines: ship.py runs not counted yet)"
        uses = str(len(hits)) + (" (" + ", ".join(f"{k} {v}" for k, v in sorted(answers.items())) + ")" if answers else "")
        out.append(item("Pattern checks", f"{cid} ({', '.join(sorted(tiers[cid]))})", uses, last=last,
                        verdict=verdict, where="checks.json",
                        why=f"{len(hits)} fires since {b.start}, last {last or 'none'}",
                        action="archive the row verbatim, or keep"))
    return out


def rules_files(b: Brain) -> list[pathlib.Path]:
    roots = ["core/rules", ".claude/rules", f"{b.person}/rules", *startup.rules_roots(b.config)]
    seen, out = set(), []
    for r in roots:
        d = b.root / r
        if not d.is_dir():
            continue
        for f in sorted(d.rglob("*.md")):
            parts = {p.lower() for p in f.relative_to(b.root).parts}
            if parts & {"archive", "node_modules", ".git"} or f.resolve() in seen:
                continue
            seen.add(f.resolve())
            out.append(f)
    return out


def score_rule_files(b: Brain, fires, ep) -> list[dict]:
    loaded_roots = startup.rules_roots(b.config)
    loads: dict[str, list] = {}
    for f in fires:
        if (f["mod"], f["check"]) == LOADER and f["detail"]:
            d = f["detail"]
            root = b.root.as_posix().rstrip("/") + "/"
            if d.lower().startswith(root.lower()):
                d = d[len(root):]
            loads.setdefault(d.lower(), []).append(f["date"])
    since = first_line(fires, *LOADER)
    on = mod_on(ep, LOADER[0])
    out = []
    for f in rules_files(b):
        r = rel(f, b.root)
        fm = startup.front_matter(read(f))
        globs = [g for g in ((fm[0].get("loads_on") or []) + (fm[0].get("paths") or [])) if g.lower() != "index"] if fm else []
        under = any(r == x or r.startswith(x.rstrip("/") + "/") for x in loaded_roots)
        ds = loads.get(r.lower(), [])
        last = max(ds, default=None)
        if not under:
            v = "not measured (outside the rules roots the loader reads)"
        elif not globs:
            v = "not measured by loads (loads on index or judgment only)"
        else:
            v = use_verdict(b, len(ds), last, since, on, "loader")
        out.append(item("Rule files", r, str(len(ds)) if under and globs else "", last=last, verdict=v, where=r,
                        why=f"{len(ds)} loads since {b.start}, last {last or 'none'}",
                        action="archive verbatim, or keep"))
    return out


def score_rule_items(b: Brain, fires=()) -> list[dict]:
    """Rule items by their Recurred dates; the fire lines whose rule names the item (a check's
    checks.<id>.rule, log mode included) are counted beside them."""
    by_rule: dict[str, int] = {}
    for f in fires:
        if f.get("rule"):
            by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
    out = []
    for f in rules_files(b):
        r = rel(f, b.root)
        heading, hline, found = "", 0, {}
        for n, line in enumerate(no_comments(read(f)).split("\n"), 1):
            h = re.match(r"^#{2,4}\s+(.+?)\s*$", line)
            if h:
                heading, hline = h.group(1), n
                continue
            if not line.lstrip().startswith("Recurred:"):   # indented under a numbered check (corrections.py apply)
                continue
            ds = {d for d in recurred_dates(line) if day(d)}
            if not ds:
                b.skip("Recurred lines")
                continue
            found.setdefault((heading or "(top)", hline or n), set()).update(ds)
        for (heading, hline), ds in found.items():
            ds = sorted(ds)
            word = "correction" if len(ds) == 1 else "corrections"
            recent = [d for d in ds if 0 <= b.age(day(d)) < BREAK_DAYS]
            if len(recent) >= BREAK_DATES:
                v, act = "keeps breaking", "needs a check or a sharper rule"
                why = f"Recurred {len(recent)} times in the last {BREAK_DAYS} days: {', '.join(recent)}"
            else:
                v, act, why = "not measured (corrections, not uses)", "", f"recurred {len(ds)} times, last {ds[-1]}"
            n = by_rule.get(f"{r} § {heading}", 0)
            if n:
                why += f"; {n} check {'fire' if n == 1 else 'fires'} name it"
            out.append(item("Rule items", f"{r} § {heading}", f"{len(ds)} {word}" + (f", {n} fires" if n else ""), last=ds[-1],
                            verdict=v, where=f"{r}:{hline}", why=why, action=act))
    return out


def lessons_files(b: Brain) -> list[pathlib.Path]:
    found = []
    for r in b.skill_rows():
        p = cell_path(r.get("lessons file", ""))
        if p:
            found.append(b.root / p)
    for pat in ("core/skills/*/lessons.md", f"{b.person}/skills/*/lessons.md",
                f"{b.company}/skills/*/lessons.md", ".claude/commands/lessons/*.md"):
        found += sorted(b.root.glob(pat))
    # a command's run log sits next to its lessons file (skill_paths)
    found = [f for f in found if not (f.parent.name == "lessons" and f.stem.endswith("-runs")
                                      and f.with_name(f"{f.stem[:-5]}.md").is_file())]
    seen, out = set(), []
    for f in found:
        if f.is_file() and f.resolve() not in seen:
            seen.add(f.resolve())
            out.append(f)
    return out


def num(rx: str, s: str):
    m = re.search(rx, s, re.I)
    return int(m.group(1)) if m else None


def score_lessons(b: Brain) -> list[dict]:
    out = []
    for f in lessons_files(b):
        r = rel(f, b.root)
        lines = no_comments(read(f)).split("\n")
        scored, bullets = 0, 0
        for n, line in enumerate(lines, 1):
            if re.match(r"^\s*[-*]\s+\S", line):
                bullets += 1
            if not LESSON.match(line):
                continue
            cells = [c.strip() for c in line.split("|")]
            tail = cells[-1] if cells else ""
            count = num(r"\bcount\s+(\d+)", tail)
            if len(cells) < 5 or count is None:
                b.skip("lesson lines")
                continue
            scored += 1
            helpful, harmful = num(r"\bhelpful\s+(\d+)", tail), num(r"\bharmful\s+(\d+)", tail)
            lm = re.search(r"\blast\s+(\d{4}-\d{2}-\d{2})", tail, re.I)
            when, last = day(cells[0]), day(lm.group(1)) if lm else None
            in_skill = bool(re.search(r"\bin skill\b", tail, re.I))
            rule = cells[3] if len(cells) > 3 else ""
            ev = (f"count {count}, helpful {'?' if helpful is None else helpful}, harmful "
                  f"{'?' if harmful is None else harmful}, dated {cells[0]}" + (", in skill" if in_skill else ""))
            if harmful is not None and harmful >= 1 and harmful >= (helpful or 0):
                v, act = "harmful", "take it out of its step if promoted, or archive the lesson verbatim (owner's word)"
            elif last and (helpful or 0) > 0 and b.age(last) > b.stale_days:
                v, act = "stale", "archive verbatim, or keep"
            elif (count == 1 and not in_skill and when and b.age(when) > LESSON_STALE_DAYS
                  and (helpful or 0) < PROMOTE_HELPFUL):
                v, act = "stale", "archive verbatim, or keep"
            elif not harmful and not in_skill and (count >= PROMOTE_COUNT or (helpful or 0) >= PROMOTE_HELPFUL):
                v, act = "promote", f"promote into step {cut(cells[1], 30)}"
            else:
                v, act = "healthy", "keep"
            out.append(item("Lessons", f"{r}:{n} {cut(rule, 70)}", str(count),
                            "" if helpful is None else str(helpful), "" if harmful is None else str(harmful),
                            last or when, v, f"{r}:{n}", ev, act))
        if not scored:
            out.append(item("Lessons", r, verdict=f"not measured (unscored format, {bullets} bullets)", where=r,
                            why=f"no scored lesson line, {bullets} bullets"))
    return out


def stress_inputs(b: Brain):
    """(run log files, {type: checks file}) from the stress rows of § Skill rules and the engine defaults."""
    logs, files = [], {}
    for r in b.skill_rows():
        if cell_path(r.get("skill", "")) != "stress":
            continue
        kind = cell_path(r.get("kind", ""))
        log = cell_path(r.get("run log", ""))
        if log:
            logs.append(b.root / log)
        chk = cell_path(r.get("checks file", ""))
        if kind and chk:
            files[kind] = chk
    for f in sorted((b.root / "core/skills/stress/checks").glob("*.md")):
        files.setdefault(f.stem, None)
    for r in b.skill_rows():
        if cell_path(r.get("skill", "")) == "stress" and cell_path(r.get("kind", "")):
            files.setdefault(cell_path(r.get("kind", "")), None)
    logs.append(b.root / "core/skills/stress/runs.md")
    out, seen = [], set()
    for p in logs:
        if p.is_file() and p.resolve() not in seen:
            seen.add(p.resolve())
            out.append(p)
    return out, files


def check_ids(path: pathlib.Path) -> dict[str, str]:
    ids = {}
    for line in no_comments(read(path)).split("\n"):
        m = NUMBERED.match(line)
        if m and m.group(1) not in ids:
            ids[m.group(1)] = cut(line.split(".", 1)[1], 60)
    return ids


def score_stress(b: Brain) -> list[dict]:
    logs, files = stress_inputs(b)
    runs: dict[str, list] = {}
    seen = set()
    for log in logs:
        for line in no_comments(read(log)).split("\n"):
            m = RUN.match(line)
            if not m or line.count("|") < 5:
                continue
            if line.strip() in seen:
                continue
            seen.add(line.strip())
            marks = None
            last_cell = line.split("|")[-1].strip()
            cm = CHECKS_FIELD.match(last_cell)
            if cm:
                marks = {}
                for part in re.split(r"\s*,\s*", cm.group(1).strip()):
                    pm = CHECK_MARK.match(part.strip())
                    if not pm:
                        b.skip("stress checks fields")
                        marks = None
                        break
                    marks[pm.group(1)] = pm.group(2).lower()
            runs.setdefault(m.group(2), []).append((day(m.group(1)), marks))
    out = []
    for kind in sorted(set(runs) | set(files)):
        cf = files.get(kind) or f"core/skills/stress/checks/{kind}.md"
        ks = sorted(runs.get(kind, []), key=lambda x: x[0] or dt.date.min)
        marked = [x for x in ks if x[1] is not None]
        last_run = ks[-1][0] if ks else None
        if not marked:
            out.append(item("Stress checks", f"{cf} (type {kind}, all checks)", f"{len(ks)} runs", last=last_run,
                            verdict=f"not measured (no checks field in {len(ks)} runs)", where=cf,
                            why=f"{len(ks)} runs, none with a checks field"))
            continue
        ids = check_ids(b.root / cf)
        for x in marked:
            for k in x[1]:
                ids.setdefault(k, "")
        for cid, text in ids.items():
            seq = [(d, mk[cid]) for d, mk in marked if cid in mk]
            kept = sum(1 for _d, s in seq if s == "kept")
            dropped = len(seq) - kept
            last = seq[-1][0] if seq else None
            recent = [mk for _d, mk in marked[-UNUSED_RUNS:]]
            if len(seq) >= HARMFUL_STREAK and all(s == "dropped" for _d, s in seq[-HARMFUL_STREAK:]):
                v, act = "harmful", "archive the check verbatim, or rewrite it"
            elif len(marked) >= UNUSED_RUNS and not any(cid in mk for mk in recent):
                v, act = "unused", "archive the check verbatim, or keep (ask the owner once)"
            elif seq and b.age(last) > b.stale_days:
                v, act = "stale", "archive verbatim, or keep"
            elif not seq:
                v, act = f"not measured ({len(marked)} runs with the checks field)", ""
            else:
                v, act = "healthy", "keep"
            out.append(item("Stress checks", f"{cf} #{cid} {text}".rstrip(), str(len(seq)), str(kept), str(dropped),
                            last, v, cf, f"{len(marked)} of {len(ks)} {kind} runs carry the field; kept {kept}, "
                            f"dropped {dropped}, last {last or 'none'}", act))
    return out


# ---------- score ----------

SECTIONS = ("Pattern checks", "Rule files", "Rule items", "Lessons", "Stress checks")


def rank(it: dict) -> tuple:
    v = base(it["verdict"])
    order = VERDICTS.index(v) if v in VERDICTS else len(VERDICTS)
    try:
        uses = -int(str(it["uses"]).split()[0])
    except (ValueError, IndexError):
        uses = 0
    natural = [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", it["item"])]
    return (order, uses, natural)


def score(b: Brain) -> dict:
    fires, stats = read_fires(b)
    ep = plugins(b)
    if ep is None:
        b.notes.append(f"no readable {b.claude_dir.as_posix()}/settings.json: mod tiers not measured")
    items = (score_checks(b, fires, ep) + score_rule_files(b, fires, ep) + score_rule_items(b, fires)
             + score_lessons(b) + score_stress(b))
    by = {s: sorted([i for i in items if i["section"] == s], key=rank) for s in SECTIONS}
    counts = {v: sum(1 for i in items if base(i["verdict"]) == v) for v in VERDICTS}
    return {"today": b.today.isoformat(), "since": b.start.isoformat(), "stale_days": b.stale_days,
            "fires": stats, "skips": dict(b.skips), "notes": list(b.notes), "counts": counts, "sections": by,
            "trend": trend(b, fires)}


# ---------- the trend: knowledge/org/scores-history.md ----------

HISTORY_REL = "knowledge/org/scores-history.md"
HISTORY_COLS = ("Date", "Keeps breaking", "Harmful", "Stale", "Unused", "Promote", "Healthy", "Not measured", "Lessons",
                "In skill", "Recurred", "Stress runs", "Holes", "Fire lines", "Corrections")
HOLES = re.compile(r"holes open\s+(\d+)", re.I)


def trend(b: Brain, fires) -> dict:
    """The month-to-date numbers of the trend row: lessons (scored lines plus bullets of unscored files) and
    those in skill; Recurred dates, stress runs and their open holes, and fire lines dated this month."""
    month = (b.today.year, b.today.month)

    def this_month(d):
        return d is not None and (d.year, d.month) == month and d <= b.today
    lessons = in_skill = 0
    for f in lessons_files(b):
        text = no_comments(read(f)).split("\n")
        scored = [l for l in text if LESSON.match(l) and num(r"\bcount\s+(\d+)", l.rsplit("|", 1)[-1]) is not None]
        rows = scored or [l for l in text if re.match(r"^\s*[-*]\s+\S", l)]
        lessons += len(rows)
        in_skill += sum(1 for l in rows if re.search(r"\bin skill\b", l, re.I))
    recurred = 0
    for f in rules_files(b):
        for line in no_comments(read(f)).split("\n"):
            if line.lstrip().startswith("Recurred:"):
                recurred += sum(1 for d in set(recurred_dates(line)) if this_month(day(d)))
    runs = holes = 0
    seen = set()
    for log in stress_inputs(b)[0]:
        for line in no_comments(read(log)).split("\n"):
            m = RUN.match(line)
            if not m or line.count("|") < 4 or line.strip() in seen or not this_month(day(m.group(1))):
                continue
            if m.group(2).strip().lower() in ("applied", "counted"):
                continue
            seen.add(line.strip())
            runs += 1
            h = HOLES.search(line)
            holes += int(h.group(1)) if h else 0
    week = week_start(b)
    return {"lessons": lessons, "in_skill": in_skill, "recurred": recurred, "stress_runs": runs, "holes": holes,
            "fire_lines": sum(1 for f in fires if this_month(f["date"])),
            "corrections": sum(1 for f in [*b.early_fires, *fires] if (f["mod"], f["check"]) == CORRECTION
                               and f["answer"] in CORRECTION_ANSWERS and week <= f["date"] <= b.today)}


def history_row(res: dict) -> str:
    c, t = res["counts"], res["trend"]
    vals = [res["today"], *(c[v] for v in VERDICTS), t["lessons"], t["in_skill"], t["recurred"], t["stress_runs"],
            t["holes"], t["fire_lines"], t["corrections"]]
    return "| " + " | ".join(str(v) for v in vals) + " |"


HISTORY_HEAD = ["# Scores history", "",
                "One row per day, appended by `core/scripts/scores.py score` (a second run the same day replaces "
                "that day's row); rows before the script wrote it are backfilled from git (`scores.py history "
                "--backfill`). Do not edit by hand.",
                "Verdict columns: item counts of knowledge/org/scores.md. Lessons: scored lesson lines plus bullets "
                "of unscored lessons files; In skill: those marked in skill. Recurred, Stress runs, Holes (open holes "
                "on the run lines) and Fire lines: dated in the row's calendar month, up to its date. Corrections: the "
                "context mod's correction fire lines (log or on mode) in the 7 days up to its date; blank in rows from "
                "before the column.", "",
                "| " + " | ".join(HISTORY_COLS) + " |", "|" + " --- |" * len(HISTORY_COLS)]


def write_history(path: pathlib.Path, rows: list[str]) -> int:
    """Merge rows into the history table by date (a new row replaces the same date's); returns the row count.
    Old rows are mapped onto the current columns by the file's own header; a column they lack stays blank."""
    have, head = {}, None
    for line in read(path).replace("\r\n", "\n").split("\n"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells and cells[0] == "Date":
            head = cells
            continue
        m = re.match(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|", line)
        if m:
            if head and head != list(HISTORY_COLS):
                old = dict(zip(head, cells))
                line = "|" + "|".join(f" {old[c]} " if old.get(c) else " " for c in HISTORY_COLS) + "|"
            have[m.group(1)] = line.strip()
    for r in rows:
        have[re.match(r"^\|\s*(\d{4}-\d{2}-\d{2})", r).group(1)] = r
    write(path, "\n".join(HISTORY_HEAD + [have[d] for d in sorted(have)]) + "\n")
    return len(have)


def sundays(since: dt.date, before: dt.date) -> list[dt.date]:
    d = since + dt.timedelta(days=(6 - since.weekday()) % 7)
    out = []
    while d < before:
        out.append(d)
        d += dt.timedelta(days=7)
    return out


def backfill(brain: pathlib.Path, since: dt.date, today: dt.date, months: int, cdir: pathlib.Path,
             scratch: pathlib.Path) -> tuple[list[str], list[str]]:
    """(rows, notes): a trend row for each Sunday from since to before today, scored on the brain as it stood
    at the last commit before that day (git archive into scratch), with the live fire logs up to that day."""
    import tarfile
    rows, notes = [], []
    live = Brain(brain, today, months, cdir)
    for d in sundays(since, today):
        sha = subprocess.run(["git", "rev-list", "-1", f"--before={d.isoformat()}T00:00:00", "HEAD"], cwd=str(brain),
                             capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
        if not sha:
            notes.append(f"{d}: no commit before it")
            continue
        out = scratch / f"{d.isoformat()}-{sha[:8]}"
        if not out.is_dir():
            out.mkdir(parents=True)
            tar = scratch / f"{d.isoformat()}-{sha[:8]}.tar"
            with open(tar, "wb") as fh:
                subprocess.run(["git", "archive", "--format=tar", sha], cwd=str(brain), stdout=fh, check=True)
            with tarfile.open(tar) as tf:
                tf.extractall(out, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
        b = Brain(out, d, months, cdir)
        b.more_fires = [p for p in fires_dirs(live)]
        rows.append(history_row(score(b)))
    return rows, notes


def esc(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def render(res: dict) -> str:
    c, f = res["counts"], res["fires"]
    skips = ", ".join(f"{k} {v}" for k, v in sorted(res["skips"].items())) or "none"
    out = [f"# Scores", "",
           f"Generated {res['today']} by `core/scripts/scores.py score`. Do not edit by hand; run the script again.",
           f"Window: fire logs since {res['since']}; stale after {res['stale_days']} days. Verdicts and their "
           "rules: the script's docstring. Nothing here is ever called dead.", "",
           f"- Keeps breaking {c['keeps breaking']}, harmful {c['harmful']}, stale {c['stale']}",
           f"- Unused {c['unused']}, promote {c['promote']}",
           f"- Healthy {c['healthy']}, not measured {c['not measured']}",
           f"- Fire lines read {f['lines']} from {f['files']} files, {f['duplicates']} duplicates counted once",
           f"- Malformed lines skipped: {skips}"]
    for n in res["notes"]:
        out.append(f"- Note: {n}")
    for s in SECTIONS:
        rows = res["sections"][s]
        out += ["", f"## {s}", ""]
        if not rows:
            out.append("None found.")
            continue
        out += ["| Item | Uses | Helpful | Harmful | Last used | Verdict |", "| --- | --- | --- | --- | --- | --- |"]
        out += [f"| {esc(i['item'])} | {esc(i['uses'])} | {esc(i['helpful'])} | {esc(i['harmful'])} | "
                f"{esc(i['last'])} | {esc(i['verdict'])} |" for i in rows]
    return "\n".join(out) + "\n"


# ---------- prune ----------

def run_tool(args, cwd) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", *args], cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    return p.returncode, p.stdout


def near_dups(b: Brain) -> tuple[list, str]:
    try:
        code, text = run_tool([str(HERE / "near_dup.py"), str(b.root), "--exclude", "editions"], b.root)
    except Exception as err:  # noqa: BLE001
        return [], f"near_dup.py failed: {err}"
    if code != 0:
        return [], f"near_dup.py exited {code}"
    pairs = []
    for line in text.split("\n"):
        m = re.match(r"^\s*([0-9.]+)\s+(\S.*?):(\d+)\s{2,}(\S.*?):(\d+)\s*$", line)   # a path may hold spaces
        if m:
            pairs.append((float(m.group(1)), m.group(2), int(m.group(3)), m.group(4), int(m.group(5))))
    return pairs, ""


def dead_cites(b: Brain) -> tuple[list, str]:
    runs = [(".", [b.root / "core/scripts/check_cites-ignore.txt", b.root / "check_cites-ignore.txt"], "")]
    for layer in (b.company, b.person):
        if (b.root / layer).is_dir():
            runs.append((layer, [b.root / "check_cites-ignore.txt", b.root / layer / "check_cites-ignore.txt"], layer + "/"))
    tool = HERE / "check_cites.py"
    if not tool.is_file():
        return [], "check_cites.py not found"
    out, notes = [], []
    for root, ignores, prefix in runs:
        args = [str(tool), root] + (["--repo-root", "."] if root != "." else [])
        for ig in ignores:
            if ig.is_file():
                args += ["--ignore", str(ig)]
        try:
            code, text = run_tool(args, b.root)
        except Exception as err:  # noqa: BLE001
            notes.append(f"check_cites.py on {root} failed: {err}")
            continue
        if code not in (0, 1, 4):
            notes.append(f"check_cites.py on {root} exited {code}")
            continue
        for line in text.split("\n"):
            m = re.match(r"^(\S.*?):(\d+): (\w+): (.+)$", line)
            if m:
                out.append((prefix + m.group(1), int(m.group(2)), m.group(3), m.group(4).strip()))
    return out, "; ".join(notes)


LESSON_DUP = 0.5       # stemmed Jaccard of two lessons' rule cells that makes them one rule on its own
LESSON_ANCHOR_DUP = 0.15  # the lower score that does when both rule cells name the same file
FILE_NAME = re.compile(r"\.(?:md|json|py|js|ts|html|txt|sh|yml|yaml)$")
CITE = re.compile(r"`([^`\s]+)`|((?:\.{0,2}/)?(?:[\w.-]+/)+[\w.-]+\.(?:md|json|py|js|ts|html|txt|sh|yml|yaml)\b"
                  r"|\b[\w-]+\.(?:md|json|py|js|ts|html|txt|sh|yml|yaml)\b|\b[a-z0-9]+(?:-[a-z0-9]+){2,}\b)")


def stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def lesson_entries(b: Brain) -> list[dict]:
    """Every scored lesson line of every lessons file, with its rule's word set and the files it names."""
    import near_dup
    out = []
    for f in lessons_files(b):
        r = rel(f, b.root)
        for n, line in enumerate(no_comments(read(f)).split("\n"), 1):
            if not LESSON.match(line):
                continue
            cells = [c.strip() for c in line.split("|")]
            count = num(r"\bcount\s+(\d+)", cells[-1]) if cells else None
            if len(cells) < 5 or count is None:
                continue
            rule = cells[3]
            out.append({"file": r, "line": n, "date": cells[0], "count": count, "rule": rule, "text": line,
                         "helpful": num(r"\bhelpful\s+(\d+)", cells[-1]) or 0,
                         "harmful": num(r"\bharmful\s+(\d+)", cells[-1]) or 0,
                         "in_skill": bool(re.search(r"\bin skill\b", cells[-1], re.I)),
                         "words": frozenset(stem(w) for w in near_dup.tokens(rule)),
                         "names": {m.group(1) or m.group(2) for m in CITE.finditer(rule)} - {""}})
    return out


def lesson_merges(b: Brain, entries: list[dict]) -> list[list[dict]]:
    """Groups of lesson lines that state one rule, same file or not: two lines pair when their stemmed rule
    words reach LESSON_DUP, or LESSON_ANCHOR_DUP when both rule cells name the same file; pairs chain into
    groups. Each group is ordered survivor first: highest count, then in skill, then latest date."""
    import near_dup
    parent = list(range(len(entries)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            a, c = entries[i], entries[j]
            s = near_dup.jaccard(a["words"], c["words"])
            if s >= LESSON_DUP or (a["names"] & c["names"] and s >= LESSON_ANCHOR_DUP):
                parent[find(i)] = find(j)
    groups: dict[int, list] = {}
    for i, e in enumerate(entries):
        groups.setdefault(find(i), []).append(e)
    out = [sorted(g, key=lambda e: (-e["count"], not e["in_skill"], [-int(x) for x in e["date"].split("-")]))
           for g in groups.values() if len(g) > 1]
    return sorted(out, key=lambda g: (-len(g), g[0]["file"], g[0]["line"]))


def lesson_dead_cites(b: Brain, entries: list[dict]) -> list[tuple]:
    """(file, line, name, hint) for each file a lesson line names that no longer exists in the brain. A path
    is checked from the brain root and from the lessons file; a bare name ending in an extension by file
    name anywhere; a bare hyphenated name only when the brain names it as a file somewhere (`<name>.md`),
    so a hyphenated phrase is not read as a cite. A template or glob path (check_cites.py PLACEHOLDER_RE) names
    no one file. The hint is a current file whose name starts the same."""
    import check_cites
    files = []
    for p in b.root.rglob("*"):
        parts = p.relative_to(b.root).parts
        if p.is_file() and not ({".git", "node_modules"} & set(parts)) and parts[0] != "archive":
            files.append(p.relative_to(b.root).as_posix())
    names = {f.rsplit("/", 1)[-1] for f in files}
    stems = {n.rsplit(".", 1)[0] for n in names}
    corpus = None
    out, seen = [], set()
    for e in entries:
        for m in CITE.finditer(e["text"]):
            name = (m.group(1) or m.group(2) or "").strip().rstrip(".,;:)")
            if not name or "://" in name or check_cites.PLACEHOLDER_RE.search(name) or DATE.fullmatch(name):
                continue
            here = (b.root / e["file"]).parent
            if "/" in name:
                if not re.search(r"\.\w+$", name) or (b.root / name).exists() or (here / name).exists():
                    continue
            elif "." in name:
                if name in names or not FILE_NAME.search(name):     # os.environ, 3.9: no file
                    continue
            else:
                if name in stems or name.count("-") < 2:
                    continue
                if corpus is None:
                    corpus = "\n".join(read(b.root / f) for f in files if f.endswith(".md"))
                    corpus += "\n".join(read(p) for p in (b.root / "archive").rglob("*.md")) if (b.root / "archive").is_dir() else ""
                if f"{name}.md" not in corpus:
                    continue
            key = (e["file"], e["line"], name)
            if key in seen:
                continue
            seen.add(key)
            base_ = name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            lead = "-".join(base_.split("-")[:2])
            # a test or eval fixture is a copy, never the file the lesson meant: list it last
            hint = sorted((f for f in files if f.rsplit("/", 1)[-1].startswith(lead) and lead != base_),
                          key=lambda f: (f.startswith("core/evals/") or "/fixtures/" in f, f))[:1]
            out.append((e["file"], e["line"], name, hint[0] if hint else ""))
    return out


def merge_target(a: str, c: str) -> tuple[str, str]:
    """(keep, point) for a near-duplicate pair: an engine file under core/ is canonical."""
    return (c, a) if c.startswith("core/") and not a.startswith("core/") else (a, c)


def prune_text(b: Brain, res: dict) -> str:
    lines = []

    def add(what, evidence, action):
        lines.append(f"{len(lines) + 1}. {what} | {evidence} | {action}")

    items = [i for s in SECTIONS for i in res["sections"][s]]
    for v in ("keeps breaking", "harmful", "stale", "unused"):
        for i in sorted([i for i in items if base(i["verdict"]) == v], key=rank):
            add(f"{v}: {i['section']}: {i['item']}", f"{i['why']}; {i['where']}", i["action"] or "keep")
    for skill, date, won, tied, lost, comparable in baseline.failing_skills(b.root):
        add(f"does not beat plain Claude: skill {skill}",
            f"baseline {date}: won {won}, tied {tied}, lost {lost} against plain Claude"
            + ("" if comparable else ", on another model or an older task set, not comparable with new scores")
            + f"; {baseline.BOARD_REL}",
            ("" if comparable else "run its baseline again first; then ")
            + "owner: keep, change or cut the skill; never cut automatically")
    pairs, note1 = near_dups(b)
    for score_, fa, la, fc, lc in pairs[:NEAR_DUP_MAX]:
        keep, point = merge_target(fa, fc)
        add(f"near-duplicate: {fa}:{la} and {fc}:{lc}", f"Jaccard {score_:.2f}",
            f"merge into {keep}; {point} points to it")
    entries = lesson_entries(b)
    for g in lesson_merges(b, entries):
        keep, rest = g[0], g[1:]
        total = sum(e["count"] for e in g)
        h, m = sum(e["helpful"] for e in g), sum(e["harmful"] for e in g)
        refs = ", ".join(f"{e['file']}:{e['line']}" for e in g)
        add(f"lesson merge: {refs}", f"one rule in {len(g)} lessons: {cut(keep['rule'], 70)}",
            f"keep {keep['file']}:{keep['line']} as count {total} helpful {h} harmful {m}; archive "
            + ", ".join(f"{e['file']}:{e['line']}" for e in rest) + " verbatim")
    cites, note2 = dead_cites(b)
    for f, n, kind, target in cites:
        add(f"dead cite: {f}:{n}", f"{kind}: {cut(target, 80)}", "fix cite")
    for f, n, name, hint in lesson_dead_cites(b, entries):
        add(f"dead cite: {f}:{n}", f"lesson names {name}, no such file now" + (f"; nearest {hint}" if hint else ""),
            f"repoint to {hint}" if hint else "fix or drop the name")
    for o in size_budget.over_budget(b.root, b.person, b.company):
        where = f"; largest: {o['parts']}" if o.get("parts") else ""
        add(f"over size budget: {o['path']}",
            f"{o['tokens']} tokens, budget {o['budget']} ({o['kind']}; {size_budget.TOKENS_NOTE}){where}",
            "owner: move rarely used sections behind a pointer to a sibling file or merge repeated text; "
            "never cut automatically")
    for i in sorted([i for i in items if base(i["verdict"]) == "promote"], key=rank):
        add(f"promote: {i['item']}", f"{i['why']}; {i['where']}", i["action"])
    head = [f"# Prune candidates {b.today.isoformat()}", "",
            f"From `core/scripts/scores.py prune`, scoreboard {SCORES_REL} of the same run. Ranked: keeps breaking, harmful, stale, "
            "unused, skills that do not beat plain Claude, near-duplicates, lesson merges, dead cites, over size budget, ready to promote. "
            "Each line: what | evidence | proposed action.", ""]
    extra = []
    if len(pairs) > NEAR_DUP_MAX:
        extra.append(f"{len(pairs) - NEAR_DUP_MAX} more near-duplicate pairs: run core/scripts/near_dup.py.")
    for n in (note1, note2):
        if n:
            extra.append(f"Not read: {n}.")
    body = lines or ["No candidates."]
    return "\n".join(head + body + ([""] + extra if extra else []) + ["", ENDING]) + "\n"


# ---------- bump and applied: the counters in code ----------

REF = re.compile(r"^(.+):(\d+)$")
KEY_REF = re.compile(r"^(.+)#([0-9a-f]{8})$")
TAIL_FIELDS = (("helpful", r"\d+"), ("harmful", r"\d+"), ("last", r"\d{4}-\d{2}-\d{2}"))


def lesson_key(line: str) -> str:
    """A lesson line's stable key: the first 8 hex digits of the sha1 of its date and rule cells. Lines added,
    merged or archived above it do not change it; its count fields changing do not either."""
    import hashlib
    cells = [c.strip() for c in line.split("|")]
    return hashlib.sha1(f"{cells[0]}|{cells[3] if len(cells) > 3 else ''}".encode("utf-8")).hexdigest()[:8]


def parse_ref(b: Brain, ref: str) -> tuple[pathlib.Path, int]:
    """(lessons file, line number) of `<file>#<key>` (found by key wherever the line is now) or `<file>:<line>`."""
    ref = ref.strip()
    m = KEY_REF.match(ref) or REF.match(ref)
    if not m:
        raise Usage(f"{ref}: give <lessons file>#<key> or <lessons file>:<line>")
    p = pathlib.Path(m.group(1))
    p = p if p.is_absolute() else b.root / p
    if m.re is REF:
        return p, int(m.group(2))
    try:
        lines = no_comments(p.read_bytes().decode("utf-8")).split("\n")
    except (OSError, UnicodeDecodeError):
        raise Usage(f"{p.as_posix()}: no readable file")
    for n, line in enumerate(lines, 1):
        if LESSON.match(line) and line.count("|") >= 4 and lesson_key(line) == m.group(2):
            return p, n
    raise Usage(f"{ref}: no lesson line with that key now (its rule or date changed, or it was archived)")


def canon_ref(b: Brain, ref: str) -> str:
    """The stored form of a ref: `<file relative to the brain>#<key>`; Usage when it names no lesson line."""
    path, n = parse_ref(b, ref)
    _lines, line = lesson_at(path, n)
    return f"{rel(path, b.root)}#{lesson_key(line)}"


def canon_or_raw(b: Brain, ref: str) -> str:
    try:
        return canon_ref(b, ref)
    except Usage:
        return ref.strip()


def lesson_at(path: pathlib.Path, n: int) -> tuple[list[str], str]:
    """(the file's lines with their endings, line n) when line n is a scored lesson line; else Usage."""
    try:
        raw = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise Usage(f"{path.as_posix()}: no readable file")
    lines = re.findall(r"[^\n]*\n|[^\n]+$", raw)     # numbered as parse_ref numbers them: only \n ends a line
    if not 1 <= n <= len(lines):
        raise Usage(f"{path.as_posix()}:{n}: the file has {len(lines)} lines")
    line = lines[n - 1]
    if not LESSON.match(line) or line.count("|") < 4 or num(r"\bcount\s+(\d+)", line.rsplit("|", 1)[1]) is None:
        raise Usage(f"{path.as_posix()}:{n}: not a lesson line (<date> | <step> | <what> | <rule> | count N ...)")
    return lines, line


def bumped(line: str, verdict: str, today: dt.date) -> str:
    """The lesson line with helpful or harmful raised by 1 and last set to today (the session's date when
    counted later), never earlier than the last it has; the fields are added after `count N` when the line has
    only that; nothing else on the line changes."""
    head, tail = line.rsplit("|", 1)
    end = re.search(r"\r?\n$", tail)
    eol = end.group(0) if end else ""
    tail = tail[: len(tail) - len(eol)]
    vals = {"helpful": num(r"\bhelpful\s+(\d+)", tail) or 0, "harmful": num(r"\bharmful\s+(\d+)", tail) or 0}
    vals[verdict] += 1
    had = re.search(r"\blast\s+(\d{4}-\d{2}-\d{2})", tail, re.I)
    vals["last"] = max(today.isoformat(), had.group(1) if had else "")
    at = re.search(r"\bcount\s+\d+", tail, re.I).end()
    for name, pat in TAIL_FIELDS:
        m = re.search(rf"\b{name}\s+{pat}", tail, re.I)
        if m:
            tail = tail[: m.start()] + f"{name} {vals[name]}" + tail[m.end():]
            at = m.start() + len(f"{name} {vals[name]}")
        else:
            tail = tail[:at] + f" {name} {vals[name]}" + tail[at:]
            at += len(f" {name} {vals[name]}")
    return head + "|" + tail + eol


def bump(b: Brain, refs: list[str], verdict: str, when: dt.date | None = None) -> list[str]:
    """Raise helpful or harmful on each lesson line named and set its last to `when` (default today); every ref
    is checked before any file is written."""
    for ref in refs:
        lesson_at(*parse_ref(b, ref))
    when = when or b.today
    out = []
    for ref in refs:
        path, n = parse_ref(b, ref)
        lines, line = lesson_at(path, n)
        new = bumped(line, verdict, when)
        lines[n - 1] = new
        path.write_bytes("".join(lines).encode("utf-8"))
        out.append(f"{rel(path, b.root)}#{lesson_key(line)} (line {n}): {verdict} +1, last "
                   f"{num_last(new)}")
    return out


def num_last(line: str) -> str:
    m = re.search(r"\blast\s+(\d{4}-\d{2}-\d{2})", line.rsplit("|", 1)[1], re.I)
    return m.group(1) if m else ""


def row_kind(r: dict) -> str:
    return (cell_path(r.get("kind", "")) or "").lower()


def skill_paths(b: Brain, skill: str, kind: str | None = None) -> tuple[pathlib.Path | None, pathlib.Path | None]:
    """(run log, lessons file) of a skill: its § Skill rules row cells, else the files next to its SKILL.md
    (_learn.md § Where a skill's files live); a command or skill with neither keeps its run log next to its
    lessons file as <lessons stem>-runs.md. With a kind: that kind's rows, else the rows that name no kind."""
    log = lessons = None
    rows = [r for r in b.skill_rows() if cell_path(r.get("skill", "")) == skill]
    if kind:
        k = kind.strip().lower()
        rows = [r for r in rows if row_kind(r) == k] or [r for r in rows if not row_kind(r)]
    for r in rows:
        log = log or cell_path(r.get("run log", ""))
        lessons = lessons or cell_path(r.get("lessons file", ""))
    log_p = b.root / log if log else None
    les_p = b.root / lessons if lessons else None
    if log_p is None or les_p is None:
        for d in ("core/skills", f"{b.company}/skills", f"{b.person}/skills", ".claude/skills"):
            if (b.root / d / skill / "SKILL.md").is_file():
                log_p = log_p or b.root / d / skill / "runs.md"
                les_p = les_p or b.root / d / skill / "lessons.md"
                break
    if les_p is None and (b.root / ".claude/commands" / f"{skill}.md").is_file():
        les_p = b.root / ".claude/commands/lessons" / f"{skill}.md"
    if log_p is None and les_p is not None:
        log_p = les_p.with_name(f"{les_p.stem}-runs.md")
    return log_p, les_p


def need_kind(b: Brain, skill: str, which: int) -> None:
    """Usage when the skill's kinds have different files (which: 0 run log, 1 lessons file) and none was named:
    the first row's file would stand in for the kind that ran."""
    kinds = sorted({row_kind(r) for r in b.skill_rows() if cell_path(r.get("skill", "")) == skill} - {""})
    if len({skill_paths(b, skill, k)[which] for k in kinds}) > 1:
        raise Usage(f"{skill}: its kinds have different {('run logs', 'lessons files')[which]}; add --kind <{' | '.join(kinds)}>")


SESSION_ENVS = ("CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID")   # Claude Code sets the first in every shell it runs
APPLIED = re.compile(r"^\s*(\d{4}-\d{2}-\d{2})\s*\|\s*applied\s*\|([^|]*)(?:\|(.*))?$")
COUNTED = re.compile(r"^\s*(\d{4}-\d{2}-\d{2})\s*\|\s*counted\s*\|\s*(\S+)\s+(helpful|harmful)\s*\|\s*session\s+(\S+)")


def session_id(given: str | None, today: dt.date) -> str:
    """The session an applied line belongs to: --session, else the id Claude Code puts in every shell it
    starts (CLAUDE_CODE_SESSION_ID, the transcript file's name), else today's date."""
    import os
    if given:
        return given.strip()
    for name in SESSION_ENVS:
        v = os.environ.get(name, "").strip()
        if v:
            return v
    return today.isoformat()


def active_lessons(b: Brain, skill: str, kind: str | None = None) -> list[str]:
    """Every scored lesson line of the skill's lessons file whose verdict is not harmful (harmful 1 or more and
    at least helpful), as <file>:<line> refs."""
    _log, les = skill_paths(b, skill, kind)
    if les is None or not les.is_file():
        return []
    out = []
    for n, line in enumerate(no_comments(read(les)).split("\n"), 1):
        if not LESSON.match(line) or line.count("|") < 4:
            continue
        tail = line.rsplit("|", 1)[1]
        if num(r"\bcount\s+(\d+)", tail) is None:
            continue
        helpful, harmful = num(r"\bhelpful\s+(\d+)", tail) or 0, num(r"\bharmful\s+(\d+)", tail) or 0
        if harmful >= 1 and harmful >= helpful:
            continue
        out.append(f"{rel(les, b.root)}#{lesson_key(line)}")
    return out


def run_logs(b: Brain) -> list[pathlib.Path]:
    """Every run log an applied line can sit in: the Run log cells of § Skill rules, runs.md next to each
    SKILL.md, and <lessons stem>-runs.md next to each lessons file."""
    found = [b.root / p for r in b.skill_rows() for p in [cell_path(r.get("run log", ""))] if p]
    for d in ("core/skills", f"{b.company}/skills", f"{b.person}/skills", ".claude/skills"):
        found += sorted((b.root / d).glob("*/runs.md"))
    found += [f.with_name(f"{f.stem}-runs.md") for f in lessons_files(b)]
    seen, out = set(), []
    for f in found:
        if f.is_file() and f.resolve() not in seen:
            seen.add(f.resolve())
            out.append(f)
    return out


def applied_records(b: Brain) -> tuple[list[dict], set]:
    """(applied, counted): each `applied` line of every run log as {date, session, skill, refs, log}, and the
    (session, ref) pairs a `counted` line already bumped. Refs come back in their stored `<file>#<key>` form; an
    older `<file>:<line>` ref is read as the lesson on that line now, and one that names no lesson stays as
    written. An applied line from before sessions were recorded has session None."""
    recs, counted = [], set()
    for log in run_logs(b):
        for line in read(log).split("\n"):
            m = APPLIED.match(line)
            if m:
                extra = m.group(3) or ""
                sm, km = re.search(r"\bsession\s+(\S+)", extra), re.search(r"\bskill\s+(\S+)", extra)
                recs.append({"date": m.group(1), "session": sm.group(1) if sm else None,
                             "skill": km.group(1) if km else None, "log": rel(log, b.root),
                             "refs": [canon_or_raw(b, x) for x in m.group(2).split(",") if x.strip()]})
                continue
            c = COUNTED.match(line)
            if c:
                counted.add((c.group(4), canon_or_raw(b, c.group(2))))
    return recs, counted


def applied(b: Brain, skill: str, refs: list[str], session: str | None = None, all_active: bool = False,
            kind: str | None = None) -> str:
    """Append `<date> | applied | <ref>, <ref> | session <id> skill <skill>` to the skill's run log: the lessons
    a run used, so the owner's later keep or correction bumps them (corrections.py apply --counts). --all-active
    adds every lesson of the skill not scored harmful. A ref this session already recorded is not written again."""
    if not kind:
        need_kind(b, skill, 0)
        if all_active:
            need_kind(b, skill, 1)
    log, _les = skill_paths(b, skill, kind)
    if log is None:
        raise Usage(f"{skill}: no Skill rules row, SKILL.md or command found, so no run log")
    sid = session_id(session, b.today)
    if all_active:
        refs = list(refs) + active_lessons(b, skill, kind)
    names = []
    for ref in refs:
        name = canon_ref(b, ref)
        if name not in names:
            names.append(name)
    done = {r for rec in applied_records(b)[0] if rec["session"] == sid and rec["skill"] in (skill, None)
            for r in rec["refs"]}
    names = [x for x in names if x not in done]
    if not names:
        return f"{rel(log, b.root)}: nothing new to record for session {sid}" + ("" if refs else " (no active lessons)")
    entry = f"{b.today.isoformat()} | applied | {', '.join(names)} | session {sid} skill {skill}\n"
    old = log.read_bytes().decode("utf-8") if log.is_file() else f"# Runs: {skill}\n\n"
    if old and not old.endswith("\n"):
        old += "\n"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_bytes((old + entry).encode("utf-8"))
    return f"{rel(log, b.root)}: {entry.strip()}"


def counted_line(b: Brain, log: pathlib.Path, ref: str, verdict: str, session: str) -> None:
    """Append `<date> | counted | <ref> <verdict> | session <id>` to a run log: that session's use of the lesson
    is scored, so a rerun of apply --counts does not count it twice."""
    old = log.read_bytes().decode("utf-8") if log.is_file() else ""
    if old and not old.endswith("\n"):
        old += "\n"
    log.write_bytes((old + f"{b.today.isoformat()} | counted | {ref} {verdict} | session {session}\n").encode("utf-8"))


def bump_by_hand(b: Brain, uses: list[tuple[str, str]], verdict: str) -> list[str]:
    """bump for (ref, session) pairs named on the command line: each use its session recorded as applied also gets
    its `counted` line, and a pair already counted is skipped, so a session scores a lesson once whether by hand
    or by apply --counts. Every ref is checked before any file is written."""
    uses = [(canon_ref(b, ref), sid) for ref, sid in uses]
    recs, counted = applied_records(b)
    out = []
    for ref, sid in uses:
        if (sid, ref) in counted:
            out.append(f"{ref}: already counted for session {sid}, not bumped")
            continue
        counted.add((sid, ref))
        out += bump(b, [ref], verdict)
        rec = next((r for r in recs if r["session"] == sid and ref in r["refs"]), None)
        if rec:
            counted_line(b, b.root / rec["log"], ref, verdict, sid)
    return out


def last_applied(b: Brain, skill: str, kind: str | None = None) -> tuple[list[str], str | None]:
    """(refs, session) of the skill's last `applied` line, for `bump --run <skill>`; session None on an old line."""
    if not kind:
        need_kind(b, skill, 0)
    log, _les = skill_paths(b, skill, kind)
    for line in reversed(read(log).split("\n") if log else []):
        m = APPLIED.match(line)
        if m:
            sm = re.search(r"\bsession\s+(\S+)", m.group(3) or "")
            return [x.strip() for x in m.group(2).split(",") if x.strip()], sm.group(1) if sm else None
    raise Usage(f"{skill}: no applied line in its run log")


# ---------- the prune row's own Last run ----------

READS_REL = "knowledge/org/recurring-reads.md"
PRUNE_ROW = "Brain prune"


def stamp_last_run(brain: pathlib.Path, row: str, today: dt.date) -> bool:
    """Set the Last run cell of one row of the recurring reads table to today; every other byte stays. False
    when the file, the row or a Last run column is missing."""
    path = brain / READS_REL
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    lines = text.splitlines(keepends=True)
    col = None
    for i, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("|"):
            col = None
            continue
        cells = cells_of(s)
        if col is None:
            heads = [c.strip().lower() for c in cells]
            col = next((k for k, h in enumerate(heads) if h.startswith("last")), -1)
            continue
        if col < 0 or len(cells) <= col or cells[0].strip().lower() != row.lower():
            continue
        cells[col] = f" {today.isoformat()} "
        eol = line[len(line.rstrip("\r\n")):]
        lead = line[: len(line) - len(line.lstrip())]
        lines[i] = lead + "|" + "|".join(cells) + "|" + eol
        path.write_bytes("".join(lines).encode("utf-8"))
        return True
    return False


# ---------- main ----------

def write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def parse(argv):
    ap = argparse.ArgumentParser(prog="scores.py", description="The brain's rule and check scoreboard and prune list.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("score", "prune", "history"):
        p = sub.add_parser(name)
        p.add_argument("--brain", default=str(HERE.parents[1]))
        p.add_argument("--out")
        p.add_argument("--months", type=int, default=DEFAULT_MONTHS)
        p.add_argument("--today")
        p.add_argument("--claude-dir", help="where settings.json and mod-fires live (default: the Claude config folder)")
        if name == "history":
            p.add_argument("--backfill", action="store_true", help="add a row per Sunday from --since, from git")
            p.add_argument("--since", default="2026-11-01")
            p.add_argument("--scratch", help="folder for the git archives of the backfill (default: a new temp folder)")
        if name == "score":
            p.add_argument("--json", action="store_true")
            p.add_argument("--check", action="store_true")
    p = sub.add_parser("bump")
    p.add_argument("refs", nargs="*", help="<lessons file>#<key>, or <lessons file>:<line>")
    p.add_argument("verdict", choices=("helpful", "harmful"))
    p.add_argument("--run", help="bump every lesson of this skill's last applied line")
    p = sub.add_parser("applied")
    p.add_argument("skill")
    p.add_argument("refs", nargs="*", help="<lessons file>#<key>, or <lessons file>:<line>")
    p.add_argument("--all-active", action="store_true", help="every lesson of the skill not scored harmful")
    for p in (sub.choices["bump"], sub.choices["applied"]):
        p.add_argument("--session", help="the session id (default: $CLAUDE_CODE_SESSION_ID, else today; bump --run: "
                                         "the applied line's)")
        p.add_argument("--kind", help="the kind that ran, for a skill with a § Skill rules row per kind (stress: prd, deck)")
        p.add_argument("--brain", default=str(HERE.parents[1]))
        p.add_argument("--today")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):     # a pipe on Windows is cp1252: an arrow in a lesson ended the run
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        a = parse(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        return 2 if e.code not in (0, None) else 0
    try:
        brain = pathlib.Path(a.brain).expanduser().resolve()
        if not brain.is_dir():
            raise Usage(f"--brain {a.brain}: not a folder")
        today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
        since = dt.date.fromisoformat(a.since) if a.cmd == "history" else None
        if getattr(a, "months", 1) < 1:
            raise Usage("--months must be 1 or more")
        if a.cmd in ("bump", "applied"):
            b = Brain(brain, today, DEFAULT_MONTHS, pathlib.Path("."))
            if a.cmd == "applied":
                if not a.refs and not a.all_active:
                    raise Usage("applied: give <lessons file>#<key> or :<line>, or --all-active")
                print(applied(b, a.skill, a.refs, a.session, a.all_active, a.kind))
                return 0
            sid = session_id(a.session, b.today)
            uses = [(r, sid) for r in a.refs]
            if a.run:
                refs, ran = last_applied(b, a.run, a.kind)
                uses += [(r, a.session or ran or sid) for r in refs]
            if not uses:
                raise Usage("bump: give <lessons file>#<key> or :<line>, or --run <skill>")
            print("\n".join(bump_by_hand(b, uses, a.verdict)))
            return 0
    except (Usage, ValueError) as err:
        print(f"scores.py: {err}", file=sys.stderr)
        return 2
    if a.claude_dir:
        cdir = pathlib.Path(a.claude_dir).expanduser()
    else:
        import claude_config
        cdir = claude_config.claude_dir()
    b = Brain(brain, today, a.months, cdir)
    scores_path = pathlib.Path(a.out) if (a.cmd == "score" and a.out) else brain / SCORES_REL
    if a.cmd == "score" and a.check:
        m = GENERATED.search(read(scores_path))
        d = day(m.group(1)) if m else None
        if d is None or (today - d).days > CHECK_MAX_DAYS:
            print(f"scores: {rel(scores_path, brain)} " + (f"is from {d}, over {CHECK_MAX_DAYS} days old" if d else "missing or has no Generated date")
                  + ": run core/scripts/scores.py score")
            return 1
        print(f"scores: {rel(scores_path, brain)} from {d}")
        return 0
    if a.cmd == "history":
        hist = brain / HISTORY_REL
        rows, notes = [], []
        if a.backfill:
            import tempfile
            scratch = pathlib.Path(a.scratch) if a.scratch else pathlib.Path(tempfile.mkdtemp(prefix="scores-history-"))
            rows, notes = backfill(brain, since, today, a.months, cdir, scratch)
        n = write_history(hist, rows)
        for x in notes:
            print(f"history: {x}")
        print(f"history: {rel(hist, brain)}: {len(rows)} rows written, {n} in all")
        return 0
    res = score(b)
    write(scores_path, render(res))
    if not (a.cmd == "score" and a.out):
        write_history(brain / HISTORY_REL, [history_row(res)])
    c = res["counts"]
    summary = ", ".join(f"{v} {c[v]}" for v in VERDICTS)
    if a.cmd == "score":
        if a.json:
            print(json.dumps(res, indent=1, ensure_ascii=False))
        else:
            print(f"scores: {rel(scores_path, brain)}: {summary}")
        return 0
    prune_path = pathlib.Path(a.out) if a.out else brain / "drafts" / f"{today.isoformat()}-prune.md"
    text = prune_text(b, res)
    write(prune_path, text)
    n = sum(1 for line in text.split("\n") if re.match(r"^\d+\. ", line))
    print(f"scores: {rel(scores_path, brain)}: {summary}\nprune: {rel(prune_path, brain)}: {n} candidates")
    if stamp_last_run(brain, PRUNE_ROW, today):
        print(f"prune: {READS_REL} row {PRUNE_ROW}: Last run {today.isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
