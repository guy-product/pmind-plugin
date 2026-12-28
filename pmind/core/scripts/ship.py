#!/usr/bin/env python3
"""ship.py: the one command for every outgoing draft.

Usage:
  ship.py <draft> [--config FILE] [--source PATH]... [--kind KIND] [--check] [--json]
                  [--before FILE] [--edit-of SOURCE [--part 12-20,31 | --section HEADING]]
  ship.py <draft> --sent [--config FILE]

The draft's front matter names its kind and where it goes:
  ---
  kind: post            post, ticket, deck, changelog or page (an .html file is page);
                        linear is accepted as another name for ticket
  goes_to: <channel, project or page>
  sources: [notes/a.md, meeting:<id>]
  terms: [Words the reader knows]
  prd: true             ticket only: check the PRD template's sections
  ---

Steps, in order. A kind file (core/templates/kinds/<kind>.md, a layer's kinds/<kind>.md over it)
switches checks on or off and sets the de-slop destination, the floor and the review line.
  1 worklist  deslop.py flags, the items a person cuts, read from the draft as written, before
              any fix; the library's bullet and joined-bullet rows stand in for deslop.py's own
              long-bullet and compound-bullet. Kind key flag_dest: the destination whose flag set
              is read (default dest), so a post keeps its markers and still gets the answer flags
  2 fixes     deslop.py rewrites, applied in place (never on HTML, never with --check)
  3 checks    the check library's ship rows (core/scripts/checks/lib.py) bar the meta scan; the code
              rows ship.py runs itself: word-count, prd-headers, deck slides and layout; and the
              code rows core/scripts/artifact_gate.py measures (ai-voice/measured)
  4 facts     deslop_facts.py against the named sources: numbers, dates, quotes, tickets, links;
              a quote tied to a speaker must sit in that speaker's turns of the transcript it
              names; an "N calls" count must match the list it sums (counts run with no source);
              meeting links are listed by meeting id for the session to fetch live: config
              meetingLinks, a list of regexes whose first group is the id (set it under
              overrides in brain.config.json), default meeting:<id>
  5 names     a person's name one letter off config `people`, and vocab-unknown: a name or
              term in none of the sources, the terms file (config paths.productTerms), config
              people or the draft's `terms:`
  6 meta      the library's meta-scan and placeholder rows
  plus edit-of (with --edit-of), the floor check (with --before) and the review line.

Receipts: one store, config `receiptsDir`, a file per sha256 of the draft's bytes
(core/scripts/checks/SCHEMA.md § Logic). A draft whose sha has a receipt from the same checks and kind
is not re-checked. A draft whose last clean version has a receipt is re-checked on its changed
lines only; whole-file checks (slide count, PRD headers, absent rows, a count against its list) always run. Receipts older
than 30 days are pruned on each run but --check. A receipt is written only when nothing blocks. A run that
blocks removes the receipt ship.py wrote earlier for the same text (never with --check), so the send door
holds it: a wrong --before voids a good receipt too, and a clean run writes it again.

--edit-of SOURCE: every line changed against SOURCE outside the part the owner pointed at
(--part, SOURCE line numbers, or --section, a heading of SOURCE) is listed; no part: every
changed line is listed. Tier from the library's edit-of row.

--sent: after the owner sent it, move the draft from <brain>/<draftsDir>/ to
<brain>/archive/drafts/ (git mv when tracked) and append one dated line to config
`paths.workLog` (default archive/drafts/sent-log.md); both are staged, nothing is committed.

Every run that checks (not a reused receipt, not --check) logs one `ship-run` fire line (answer allow,
detail: the file and kind), hit or not, so core/scripts/scores.py can tell a check that never fired from
one that never ran. Every hit logs one fire line (<brain>/.pm-brain/mod-fires/<YYYY-MM>.jsonl, or config fires.dir;
the core/mods/shared/fires.ts format, mod "ship") and names its rule from config checks.<id>.rule, else
its row's rule; each deslop rewrite applied logs one deslop-rewrite line (detail: the rewrite's
name). --check logs nothing and writes nothing.
Ticket kind: the bullet marker is config ticketTool.bulletMarker ("*" when unset).
Exit 0 shipped (receipt written or reused, or --sent done), 1 a block or an empty check library
(no checks.json rows: nothing would be checked), 2 usage or read error.
Python 3.9+, standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib, hashlib, json, pathlib, re, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[1]
sys.path.insert(0, str(HERE / "checks"))
sys.path.insert(1, str(HERE))
import lib  # noqa: E402
import deslop as D  # noqa: E402
import deslop_facts as F  # noqa: E402  (also the tightening guard, F.verify)
import install  # noqa: E402  (the one front matter reader)

VERSION = "1"
KINDS = ("post", "ticket", "deck", "changelog", "page")
KIND_ALIASES = {"linear": "ticket"}  # the first ticket tool this was written for
KIND_DIR = ENGINE / "core" / "templates" / "kinds"
CONFIG_NAME = "brain.config.json"
KEEP_DAYS = 30
META_IDS = {"meta-scan", "placeholder"}
# deslop.py flags the library holds better (config ceiling, one home): dropped or folded, but only
# when the library has the matching ship row; with no such row deslop.py's own flag stays.
FLAG_DROPPED = {"long-bullet": "bullet-words"}  # bullet-words reads config writing.bulletCeiling
FLAG_SAME = {"compound-bullet": "joined-bullet", "spaced-hyphen": "em-dash", "banlist-word": "banlist",
             "chatbot-line": "ai-voice"}
MEETING_LINKS = [r"\bmeeting:([A-Za-z0-9_-]+)"]
URL = re.compile(r"^https?://", re.I)
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
NAME_TOKEN = re.compile(r"\b[A-Z][a-z]{2,}\b")


class Usage(Exception):
    pass


# --- small readers -------------------------------------------------------------------------

def typed(v):
    """A front matter value with yes/no/true/false as booleans and whole numbers as ints."""
    if isinstance(v, list):
        return [typed(x) for x in v]
    if v.lower() in ("true", "yes"):
        return True
    if v.lower() in ("false", "no"):
        return False
    return int(v) if re.fullmatch(r"-?\d+", v) else v


def front_matter(text: str):
    """(meta, number of lines the front matter takes, 0 when none), from install.py's reader."""
    meta, n = install.front_matter(text)
    return {k: typed(v) for k, v in meta.items()}, n


def blank_front(text: str, n: int) -> str:
    if not n:
        return text
    lines = text.split("\n")
    return "\n".join([""] * n + lines[n:])


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def line_key(line: str) -> str:
    return hashlib.sha1(line.rstrip("\r").encode("utf-8")).hexdigest()[:12]


def home() -> pathlib.Path:
    import claude_config  # one home-folder rule for every script
    return claude_config.home_folder()


def expand(p: str) -> pathlib.Path:
    p = str(p)
    if p == "~" or p.startswith("~/") or p.startswith("~\\"):
        return home() / p[2:]
    return pathlib.Path(p)


# --- config --------------------------------------------------------------------------------

def find_config(arg, draft: pathlib.Path):
    """Same order as core/mods/shared/brain-config.ts: flag, PM_BRAIN_CONFIG, BRAIN_CONFIG, a
    brain.config.json in the draft's folder or above (then the cwd's), the --register pointer
    (claude_config.pointer_files: PM_BRAIN_HOME, else CLAUDE_CONFIG_DIR, else ~/.claude; then ~/.claude)."""
    if arg:
        p = pathlib.Path(arg).expanduser()
        if not p.is_file():
            raise Usage(f"--config {arg}: not found")
        return p.resolve()
    return lib.find_config(draft)


def brain_root(config_path, config) -> pathlib.Path | None:
    if config_path is None:
        return None
    root = expand(str(config.get("brainRoot") or "."))
    return (root if root.is_absolute() else (config_path.parent / root)).resolve()


def load_rows(config_path):
    """The merged checks.json next to the config; built from the layers when it is missing."""
    if config_path is None:
        return [], "no brain.config.json found: no check library rows"
    f = config_path.parent / "checks.json"
    if f.is_file():
        return lib.load_checks(f), f"checks.json: {f.as_posix()}"
    import export  # noqa: E402  (core/scripts/checks/export.py)
    import gates  # noqa: E402  (a gate turned off keeps its rows out, as in a checks.json export.py writes)
    _c, rows, problems, _b = export.build(config_path)
    gates.strip_off(config_path, rows, "checks")
    note = f"no {f.as_posix()}; built from the layers ({len(problems)} problems)"
    return rows, note


def load_kind(kind: str, config: dict, brain) -> dict:
    """The engine's kind file, then each layer's kinds/<kind>.md over it (company, then person)."""
    files = [KIND_DIR / f"{kind}.md"]
    layers = config.get("layers") or {}
    if brain is not None and isinstance(layers, dict):
        for name in ("company", "person"):
            if isinstance(layers.get(name), str):
                files.append(brain / layers[name] / "kinds" / f"{kind}.md")
    out = {}
    for f in files:
        if f.is_file():
            meta, _n = front_matter(f.read_text(encoding="utf-8-sig"))
            out.update(meta)
            out.setdefault("_files", []).append(f.as_posix())
    if not out:
        raise Usage(f"no kind file for {kind!r} ({files[0].as_posix()})")
    floor = out.get("floor", 0)
    if floor == "config":
        floor = ((config.get("writing") or {}).get("floorPercent"))
    out["floor"] = floor if isinstance(floor, (int, float)) else 0
    out["checks_off"] = [x for x in (out.get("checks_off") or []) if isinstance(x, str)]
    return out


def rule_for(cid: str, config: dict, rows) -> str | None:
    c = ((config.get("checks") or {}).get(cid) or {})
    if isinstance(c, dict) and isinstance(c.get("rule"), str) and c["rule"].strip():
        return c["rule"].strip()
    for r in rows:
        if r["id"] == cid and r.get("rule"):
            return r["rule"]
    return None


def tier_for(cid: str, rows, default: str) -> str:
    for r in rows:
        if r["id"] == cid and "ship" in r.get("tiers", {}):
            return r["tiers"]["ship"]
    return default


# --- fire log ------------------------------------------------------------------------------

FIRES_DEFAULT = ".pm-brain/mod-fires"  # inside the brain; .pm-brain/ is gitignored


def resolve_fires(config: dict, brain) -> None:
    """Pin config fires.dir to an absolute folder: config fires.dir (a relative one is read from
    the brain root), else <brain>/.pm-brain/mod-fires. No brain and no absolute dir: no fire log."""
    config["fires"] = dict(config.get("fires") or {}, dir=lib.fires_dir(config, brain))


def meeting_patterns(config: dict) -> list:
    """config meetingLinks (regexes whose first group is the meeting id), else MEETING_LINKS."""
    raw = config.get("meetingLinks")
    pats = [x for x in raw if isinstance(x, str) and x] if isinstance(raw, list) else []
    out = []
    for p in pats or MEETING_LINKS:
        try:
            rx = re.compile(p)
        except re.error as err:
            raise Usage(f"config meetingLinks: {p!r} is not a regex ({err})") from None
        if rx.groups < 1:
            raise Usage(f"config meetingLinks: {p!r} needs one group, the meeting id")
        out.append(rx)
    return out


def meeting_ids(text: str, pats) -> list:
    return [m.group(1) for rx in pats for m in rx.finditer(text) if m.group(1)]


def fire(config: dict, check: str, answer: str, rule, detail: str = "") -> None:
    """One line in the fire log, the core/mods/shared/fires.ts format (lib.write_fire). Never raises."""
    lib.write_fire((config.get("fires") or {}).get("dir"), "ship", check, answer, rule, detail)


# --- receipts ------------------------------------------------------------------------------

def receipts_dir(config: dict, brain=None) -> pathlib.Path:
    """config receiptsDir; a relative one is under the brain root, as the mods read it."""
    p = expand(str(config.get("receiptsDir") or "~/.claude/deslop-receipts"))
    return p if p.is_absolute() or brain is None else brain / p


def own_receipt(data) -> bool:
    return isinstance(data, dict) and data.get("by") == "ship.py"


def last_receipt(store: pathlib.Path, file_key: str, kind: str, checks_key: str):
    """The newest ship.py receipt for this file, kind and checks, or None."""
    best = None
    if not store.is_dir():
        return None
    for f in store.glob("*.json"):
        if not re.fullmatch(r"[0-9a-f]{64}\.json", f.name):
            continue
        try:
            data = json.loads(f.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        if (own_receipt(data) and data.get("file") == file_key and data.get("kind") == kind
                and data.get("checksKey") == checks_key and isinstance(data.get("lines"), list)):
            if best is None or str(data.get("at", "")) > str(best.get("at", "")):
                best = data
    return best


def changed_lines(prev_keys, cur_lines) -> set[int]:
    """1-based line numbers of cur_lines not in an equal block against the last version."""
    cur_keys = [line_key(l) for l in cur_lines]
    sm = difflib.SequenceMatcher(None, prev_keys, cur_keys, autojunk=False)
    same = set()
    for a, b, size in sm.get_matching_blocks():
        same.update(range(b + 1, b + size + 1))
    return {n for n in range(1, len(cur_keys) + 1) if n not in same}


# --- steps ---------------------------------------------------------------------------------

def hit(step, cid, answer, line, match, message, rule):
    return {"step": step, "id": cid, "answer": answer, "line": line, "match": (match or "")[:80],
            "message": message, "rule": rule}


def writing_style(config: dict) -> dict:
    """The owner's writing settings (config writing: em dashes, bare lines, ceiling, bullet periods)."""
    return D.style_of(config.get("writing"))


def ticket_marker(config: dict) -> str:
    m = (config.get("ticketTool") or {}).get("bulletMarker")
    return m if m in ("*", "-") else "*"


def step_worklist(text, fmt, dest, rows, config, off=(), kind=None, keep_lines=False):
    _t, _a, flags, skipped = D.deslop(text, fmt=fmt, dest=dest, marker=ticket_marker(config), kind=kind,
                                      style=writing_style(config), keep_lines=keep_lines)
    rule = rule_for("word-count", config, rows)
    have = {r["id"] for r in rows if "ship" in r.get("tiers", {}) and not is_off(r, off)}
    out = []
    for name, line_no, excerpt, detail in flags:
        if FLAG_DROPPED.get(name) in have or name in off:
            continue
        out.append(hit("worklist", name, "warn", line_no, excerpt, f"{name}: {detail}", rule))
    return out, skipped


def is_off(row_or_hit, off) -> bool:
    """checks_off holds an id, or id/group for one row of an id."""
    cid, group = row_or_hit["id"], row_or_hit.get("group", "")
    return cid in off or (bool(group) and f"{cid}/{group}" in off)


def as_bullets(text: str) -> str:
    """For a bare-line destination: every prose line read as a bullet, so the bullet rows still
    see one idea per line after the fix step took the markers off."""
    out = []
    for l in text.split("\n"):
        s = l.strip()
        if s and not lib.BULLET.match(l) and not s.startswith(("#", "|", ">")):
            out.append("- " + s)
        else:
            out.append(l)
    return "\n".join(out)


def step_checks(rows, text, config, off, bare=False, place="ship"):
    use = [r for r in rows if not is_off(r, off)]
    if bare:
        per_line = [r for r in use if r.get("scope") == "bullets" or r.get("logic") == "bulletWords"]
        rest = [r for r in use if r not in per_line]
        found = lib.run_checks(rest, text, place, config=config) + \
            lib.run_checks(per_line, as_bullets(text), place, config=config)
        order = {id(r): n for n, r in enumerate(use)}
        idx = {(r["id"], r.get("group", "")): order[id(r)] for r in use}
        found.sort(key=lambda h: (idx.get((h["id"], h["group"]), 0), h["line"]))
    else:
        found = lib.run_checks(use, text, place, config=config)
    return [dict(h, step="meta" if h["id"] in META_IDS else "checks") for h in found]


def step_measured(rows, text, config, off, html_path=None):
    """The code rows core/scripts/artifact_gate.py runs (ai-voice/measured: same starts, even lengths,
    inline headers), on the front-matter-blanked text, or on the HTML file's markup."""
    import artifact_gate as G  # its own lookups import ship lazily, so no import loop
    use = [r for r in rows if not is_off(r, off)]
    if not G.measured_rows(use, "ship"):
        return [], []
    found, notes = G.scan(text, use, config, "ship", path=html_path, library=False)
    out = []
    for h in found:
        out.append(dict(hit("checks", h["id"], h["answer"], h["line"], h["match"], h["message"], h["rule"]),
                        group=h.get("group", "measured")))
    return out, [n for n in notes if "not measured" in n]


# A template section is optional when its body opens with "Optional" or says "drop this section":
# core/templates/prd.md marks SUCCESS METRIC, OUT OF SCOPE and OPEN QUESTIONS the first way and USER
# STORY the second. Config gate.prd.optional (COMPANY.md § Gate, row prd.optional) adds more.
OPTIONAL_BODY = re.compile(r"^\s*optional\b", re.I)


def template_sections(tpl_text):
    """[(name, optional)] for each ## heading of a template, in order."""
    out, name, body = [], None, []
    lines = tpl_text.splitlines()

    def close():
        if name is not None:
            first = next((l for l in body if l.strip()), "")
            out.append((name, bool(OPTIONAL_BODY.search(first)) or any("drop this section" in l.lower() for l in body)))

    for l in lines:
        m = HEADING.match(l)
        if m and len(m.group(1)) >= 2:
            close()
            name, body = m.group(2).strip().strip("*").strip(), []
        elif m:
            close()
            name, body = None, []
        elif name is not None:
            body.append(l)
    close()
    return out


def config_optional(config):
    prd = ((config.get("gate") or {}).get("prd") or {})
    vals = prd.get("optional") or []
    if isinstance(vals, str):
        vals = [vals]
    return {str(v).strip().lower() for v in vals if str(v).strip()}


def prd_template(config, brain):
    """(sections, note): the PRD template's [(name, optional)], or [] and why it was skipped."""
    tpl_rel = ((config.get("templates") or {}).get("prd"))
    if not tpl_rel or brain is None:
        return [], "prd-headers: config templates.prd not set; skipped"
    tpl = brain / tpl_rel
    if not tpl.is_file():
        return [], f"prd-headers: {tpl_rel} not found; skipped"
    secs = template_sections(tpl.read_text("utf-8", "replace"))
    if not secs:
        return [], "prd-headers: the template has no ## headings; skipped"
    extra = config_optional(config)
    return [(n, opt or n.lower() in extra) for n, opt in secs], ""


def headings_of(text):
    return {m.group(2).strip().strip("*").strip().lower() for m in (HEADING.match(l) for l in text.splitlines()) if m}


def prd_on(text, config, brain, meta, kind_cfg):
    """True when the draft is a PRD: prd: true, or half the template's sections already there."""
    if kind_cfg.get("prd_headers") in (False, "off"):
        return False
    if meta.get("prd") is True:
        return True
    secs, _note = prd_template(config, brain)
    if not secs or kind_cfg.get("prd_headers") != "auto":
        return False
    have = headings_of(text)
    return sum(1 for n, _o in secs if n.lower() in have) * 2 >= len(secs)


def prd_headers(text, config, brain, rows, meta, kind_cfg):
    secs, note = prd_template(config, brain)
    if not secs:
        return [], note
    tpl_rel = (config.get("templates") or {}).get("prd")
    have = headings_of(text)
    want = [n for n, _o in secs]
    present = [w for w in want if w.lower() in have]
    if not prd_on(text, config, brain, meta, kind_cfg):
        return [], "prd-headers: not a PRD (prd: true not set, under half the template headings)"
    answer = tier_for("prd-headers", rows, "warn")
    rule = rule_for("prd-headers", config, rows)
    optional = [n for n, o in secs if o]
    tail = f"; optional: {', '.join(optional)}" if optional else ""
    return [hit("checks", "prd-headers", answer, 0, n, f"PRD section missing: {n} (template {tpl_rel})", rule)
            for n, o in secs if not o and n.lower() not in have], f"prd-headers: {len(present)} of {len(want)} sections{tail}"


def deck_checks(text, kind_cfg, config, rows):
    lines = text.split("\n")
    slides = [n for n, l in enumerate(lines, 1) if re.match(r"^##[ \t]+\S", l)]
    out = []
    span = str(kind_cfg.get("slides") or "")
    if span == "config":
        span = str((config.get("deck") or {}).get("slides") or "")
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", span)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
        if not lo <= len(slides) <= hi:
            out.append(hit("checks", "deck-slides", "warn", 0, f"{len(slides)} slides",
                           f"{len(slides)} slides; this kind takes {span} (one ## heading per slide)",
                           rule_for("deck-slides", config, rows)))
    return out


def resolve_sources(items, draft: pathlib.Path, brain, pats=None):
    """(paths on disk, meeting ids, other items not on disk)."""
    pats = pats if pats is not None else [re.compile(p) for p in MEETING_LINKS]
    paths, meetings, missing = [], [], []
    for s in items:
        s = str(s).strip()
        if not s:
            continue
        g = meeting_ids(s, pats)
        if g:
            meetings.append(g[0])
            continue
        if URL.match(s):
            missing.append(s)
            continue
        cands = [pathlib.Path(s)] if pathlib.Path(s).is_absolute() else \
            [draft.parent / s] + ([brain / s] if brain is not None else [])
        hitp = next((c for c in cands if c.exists()), None)
        if hitp is None:
            missing.append(s)
        else:
            paths.append(hitp)
    return paths, meetings, missing


def masked(text: str, keep: set[int] | None) -> str:
    if keep is None:
        return text
    return "\n".join(l if n in keep else "" for n, l in enumerate(text.split("\n"), 1))


def step_facts(text, sources_texts, n_paths, meetings, missing, names, answer, config, rows,
               src_paths=(), base=None, keep=None, allow=()):
    """`keep`: the changed lines, on a recheck. A count and its list can be on different lines, and so can
    two halves of a "not all", so those checks read the whole text. `allow`: --allow-drop."""
    rule = rule_for("facts", config, rows)
    out, notes = [], []
    for no, kind, item, msg, _line in F.claim_problems(text, F.Library(src_paths, base)):
        if kind != "count" and keep is not None and no not in keep:
            continue
        if kind == "note":
            notes.append(f"facts: line {no}: {msg}")
        else:
            out.append(hit("facts", "facts", answer, no, item, f"{kind}: {msg}", rule))
    for mid in meetings:
        notes.append(f"facts: meeting {mid}: fetch it live in the session and check its quotes")
    for s in missing:
        out.append(hit("facts", "sources", "warn", 0, s, f"source not on disk: {s}; save it to a file and name that",
                       rule_for("sources", config, rows)))
    if not n_paths:
        out.append(hit("facts", "sources", "warn", 0, "", "no source on disk named (front matter sources: or "
                       "--source): the fact check did not run", rule_for("sources", config, rows)))
        return out, notes
    srcs = F.Sources(sources_texts)
    for no, _kind, claim, msg in F.turned_claims(text, srcs, allow):
        if keep is None or no in keep:
            out.append(hit("facts", "facts", answer, no, claim, msg, rule))
    for no, kind, item, line in F.check(masked(text, keep), srcs, names):
        if kind == "name" or kind in F.FLIP_KINDS.values():
            continue  # the names step reads names, against the terms file too; turned_claims is read above
        out.append(hit("facts", "facts", answer, no, item, f"{kind} \"{item}\" is in none of the {n_paths} source(s)", rule))
    return out, notes


def edit_distance_one(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                                  and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    s, t = (a, b) if len(a) < len(b) else (b, a)
    i = 0
    while i < len(s) and s[i] == t[i]:
        i += 1
    return s[i:] == t[i + 1:]


def step_names(text, known_text, people, terms, rows, config):
    out = []
    tokens = {w for p in people for w in re.findall(r"[A-Z][a-z]{2,}", str(p))}
    lower = {t.lower() for t in tokens}
    name_rule = rule_for("names", config, rows)
    seen = set()
    prose = lib.scoped_lines(text, "plain")
    for n, l in enumerate(prose, 1):
        for m in NAME_TOKEN.finditer(l):
            w = m.group(0)
            if w.lower() in lower or (w, n) in seen:
                continue
            near = next((t for t in sorted(tokens) if len(t) >= 4 and edit_distance_one(w.lower(), t.lower())), None)
            if near:
                seen.add((w, n))
                out.append(hit("names", "names", "warn", n, w, f"\"{w}\" is one letter off \"{near}\" (config people)", name_rule))
    if any(r["id"] == "vocab-unknown" and "ship" in r.get("tiers", {}) for r in rows):
        answer = tier_for("vocab-unknown", rows, "warn")
        rule = rule_for("vocab-unknown", config, rows)
        hay = F.Sources([known_text, "\n".join(str(p) for p in people), "\n".join(str(t) for t in terms)])
        names = {t.lower() for t in tokens}
        flagged = set()
        plain = "\n".join(prose)
        for no, kind, item, _key, _line in F.extract(plain, names):
            if kind != "name" or item.lower() in flagged or hay.has_text(item):
                continue
            flagged.add(item.lower())
            out.append(hit("names", "vocab-unknown", answer, no, item,
                           f"\"{item}\" is in none of the sources, the terms file, config people or terms:", rule))
        for n, l in enumerate(prose, 1):
            for m in re.finditer(r"\b[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+\b", l):
                w = m.group(0)
                if not re.search(r"[A-Z]", w) or w.lower() in flagged or hay.has_text(w) or re.fullmatch(r"[A-Z]{2,5}-\d+", w):
                    continue
                flagged.add(w.lower())
                out.append(hit("names", "vocab-unknown", answer, n, w,
                               f"\"{w}\" is in none of the sources, the terms file, config people or terms:", rule))
    return out


def part_ranges(source_text: str, part, section):
    """Set of 1-based SOURCE line numbers the owner pointed at, or None for none."""
    if part:
        keep = set()
        for chunk in str(part).split(","):
            m = re.fullmatch(r"[ \t]*(\d+)(?:[ \t]*-[ \t]*(\d+))?[ \t]*", chunk)
            if not m:
                raise Usage(f"--part {part!r}: use line numbers like 12-20,31")
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            keep.update(range(min(a, b), max(a, b) + 1))
        return keep
    if section:
        lines = source_text.split("\n")
        start = level = None
        for n, l in enumerate(lines, 1):
            m = HEADING.match(l)
            if not m:
                continue
            title = m.group(2).strip().strip("*").strip()
            if start is None and title.lower() == section.strip().lower():
                start, level = n, len(m.group(1))
            elif start is not None and len(m.group(1)) <= level:
                return set(range(start, n))
        if start is None:
            raise Usage(f"--section {section!r}: no such heading in the source")
        return set(range(start, len(lines) + 1))
    return None


def step_edit_of(draft_text, draft_off, source_text, source_off, keep, rows, config):
    """Every change against the source outside the pointed part. Front matter is left out of
    both sides; hits carry draft file line numbers, messages the source file line numbers."""
    answer = tier_for("edit-of", rows, "warn")
    rule = rule_for("edit-of", config, rows)
    a = [l.rstrip("\r") for l in source_text.split("\n")[source_off:]]
    b = [l.rstrip("\r") for l in draft_text.split("\n")[draft_off:]]
    out = []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        s1, s2 = i1 + source_off, i2 + source_off  # source file lines s1+1 .. s2
        if keep is not None:
            if op == "insert":
                inside = s1 in keep or (s1 + 1) in keep  # added next to a pointed line
            else:
                inside = set(range(s1 + 1, s2 + 1)) <= keep
            if inside:
                continue
        where = f"source {s1 + 1}-{s2}" if s2 > s1 + 1 else (f"source {s1 + 1}" if s2 > s1 else f"after source {s1}")
        if j2 > j1:
            for j in range(j1, j2):
                out.append(hit("edit-of", "edit-of", answer, j + 1 + draft_off, b[j],
                               f"{op} outside the part pointed at ({where}): {b[j].strip()[:60]}", rule))
        else:
            for i in range(i1, i2):
                out.append(hit("edit-of", "edit-of", answer, 0, a[i],
                               f"deleted outside the part pointed at (source {i + 1 + source_off}): {a[i].strip()[:60]}", rule))
    return out


def review_line(kind_cfg, words):
    stress = kind_cfg.get("stress")
    if stress and stress != "none":
        return f"review: the stress skill, type {stress}, is the review; no second de-slop run after it"
    n = kind_cfg.get("review_from")
    if isinstance(n, int) and words >= n:
        return f"review: one fresh review agent ({words} words, from {n})"
    return f"review: none ({words} words, under {n})"


# --- sent ----------------------------------------------------------------------------------

def git(brain, *args):
    return subprocess.run(["git", "-C", str(brain), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def work_log(config, brain) -> pathlib.Path:
    """config paths.workLog: a path in the brain, a full path, or one per machine ({windows, mac})."""
    p = (config.get("paths") or {}).get("workLog")
    if isinstance(p, dict):
        p = p.get("windows" if sys.platform == "win32" else "mac")
    return (brain / expand(str(p or "archive/drafts/sent-log.md"))).resolve()  # a full path stays as it is


def do_sent(draft: pathlib.Path, config, brain, meta, store) -> int:
    if brain is None:
        raise Usage("--sent needs a brain.config.json with brainRoot")
    drafts = brain / str(config.get("draftsDir") or "drafts")
    try:
        rel = draft.resolve().relative_to(drafts.resolve())
    except ValueError:
        raise Usage(f"--sent: {draft} is not under {drafts}") from None
    dest = brain / "archive" / "drafts" / rel
    if dest.exists():
        raise Usage(f"--sent: {dest} already exists")
    log = work_log(config, brain)
    log.parent.mkdir(exist_ok=True, parents=True)  # before the move: a bad path must leave the draft in place
    sha = sha256(draft.read_bytes())
    rec = lib.receipt_for(store, sha)
    dest.parent.mkdir(exist_ok=True, parents=True)
    tracked = git(brain, "ls-files", "--error-unmatch", "--", draft.resolve().relative_to(brain).as_posix()).returncode == 0
    if tracked:
        r = git(brain, "mv", "--", draft.resolve().relative_to(brain).as_posix(), dest.relative_to(brain).as_posix())
        if r.returncode:
            raise Usage(f"--sent: git mv failed: {r.stderr.strip()}")
    else:
        shutil.move(str(draft), str(dest))
    try:
        draft.parent.rmdir()  # only when the folder is now empty
    except OSError:
        pass
    today = dt.date.today().isoformat()
    to = meta.get("goes_to") or "?"
    kind = meta.get("kind") or ("page" if draft.suffix.lower() in (".html", ".htm") else "?")
    line = (f"- {today}: sent {kind} to {to}; draft archived to "
            f"{dest.relative_to(brain).as_posix()} (receipt {sha[:12] if rec else 'none'})\n")
    old = log.read_text("utf-8") if log.is_file() else ""
    with open(log, "a", encoding="utf-8", newline="\n") as fh:
        if old and not old.endswith("\n"):
            fh.write("\n")
        fh.write(line)
    log_rel = log.relative_to(brain).as_posix() if brain in log.parents else None  # None: outside, never staged
    paths = [dest.relative_to(brain).as_posix()] + ([log_rel] if log_rel else [])
    in_git = git(brain, "rev-parse", "--is-inside-work-tree").returncode == 0
    if in_git:
        git(brain, "add", "--", *paths)
    print(f"sent: {rel.as_posix()} -> {paths[0]}")
    print(f"logged: {log_rel or log.as_posix()}: {line.strip()}")
    if not rec:
        print("note: no ship receipt for the text that went out")
    if in_git:
        old_path = draft.resolve().relative_to(brain).as_posix()
        print(f"staged; commit by path: git -C \"{brain.as_posix()}\" commit -m \"sent: {rel.as_posix()}\" -- "
              + " ".join(f'"{p}"' if " " in p else p for p in ([old_path] if tracked else []) + paths))
    return 0


# --- entry point ---------------------------------------------------------------------------

def run(a) -> int:
    draft = pathlib.Path(a.draft).expanduser()
    if not draft.is_file():
        raise Usage(f"{a.draft}: not found")
    draft = draft.resolve()
    config_path = find_config(a.config, draft)
    config = {}
    if config_path:
        config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    brain = brain_root(config_path, config)
    resolve_fires(config, brain)
    store = receipts_dir(config, brain)
    raw = draft.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Usage(f"{draft}: not UTF-8 text") from None
    crlf = text.count("\r\n") * 2 > text.count("\n")  # worked on as LF text, written back with the line end most lines use
    text = text.replace("\r\n", "\n")
    fmt = "html" if draft.suffix.lower() in (".html", ".htm") else "md"
    meta, front_n = front_matter(text) if fmt == "md" else ({}, 0)
    if a.sent:
        return do_sent(draft, config, brain, meta, store)
    kind = a.kind or meta.get("kind") or ("page" if fmt == "html" else None)
    kind = KIND_ALIASES.get(kind, kind) if isinstance(kind, str) else kind
    if kind not in KINDS:
        raise Usage(f"{draft.name}: front matter kind {kind!r}; use one of {', '.join(KINDS)}")
    kind_cfg = load_kind(kind, config, brain)
    rows, rows_note = load_rows(config_path)
    if not rows:
        print(f"ship: NOT SHIPPED: the check library is empty ({rows_note}), so nothing would be checked. "
              "Add rows to company/checks.json (core/scripts/checks/SCHEMA.md), then run ship.py again.",
              file=sys.stderr)
        return 1
    off = set(kind_cfg["checks_off"])
    rows = [r for r in rows if not r.get("kinds") or kind in r["kinds"]]  # a row's `kinds` limits it to those kinds
    dest = str(kind_cfg.get("dest") or "internal")
    try:
        file_key = draft.relative_to(brain).as_posix() if brain else draft.as_posix()
    except ValueError:
        file_key = draft.as_posix()
    sources_items = list(meta.get("sources") or []) if isinstance(meta.get("sources"), list) else \
        ([meta["sources"]] if isinstance(meta.get("sources"), str) else [])
    sources_items += list(a.source or [])
    # The writing settings change what the fixes and flags do, so a receipt is only reused under the same ones.
    # So is a source or --before file: its content counts, not only its name.
    src_shas = [sha256(t.encode("utf-8")) for t in F.read_sources(
        resolve_sources(sources_items, draft, brain, meeting_patterns(config))[0])]
    before_p = pathlib.Path(a.before).expanduser() if a.before else None
    before_sha = sha256(before_p.read_bytes()) if before_p and before_p.is_file() else None
    checks_key = sha256(json.dumps({"v": VERSION, "rows": rows, "kind": kind_cfg, "sources": sources_items,
                                    "sourceShas": src_shas, "before": [a.before, before_sha], "writing": writing_style(config)},
                                   sort_keys=True, ensure_ascii=False).encode("utf-8"))
    report, hits = [], []
    gone = F.prune_receipts(store, KEEP_DAYS) if store.is_dir() and not a.check else 0
    if gone:
        report.append(f"receipts: pruned {gone} older than {KEEP_DAYS} days")
    report.append(f"ship: {file_key}  kind {kind}, goes to {meta.get('goes_to') or '?'}  ({rows_note})")

    def edit_of_hits(body_text):
        if not a.edit_of:
            return []
        src_p = pathlib.Path(a.edit_of).expanduser()
        if not src_p.is_file():
            raise Usage(f"--edit-of {a.edit_of}: not found")
        src = src_p.read_text(encoding="utf-8-sig", errors="replace")
        _sm, sn = front_matter(src)
        keep = part_ranges(src, a.part, a.section)
        found = step_edit_of(body_text, front_n, src, sn, keep, rows, config)
        report.append(f"edit-of: {len(found)} changed line(s) outside the part pointed at"
                      + ("" if keep is not None else " (no --part or --section: every change listed)"))
        return found

    sha = sha256(raw)
    rec = lib.receipt_for(store, sha)
    if rec and own_receipt(rec) and rec.get("kind") == kind and rec.get("checksKey") == checks_key:
        report.append(f"receipt {sha[:12]} reused: this exact text passed on {rec.get('at')}; nothing re-checked")
        hits += edit_of_hits(text)
        return finish(a, report, hits, config, None, sha, file_key, kind, checks_key, meta, store, text, fmt, front_n)
    if not a.check:  # one line per run that checks, hit or not: scores.py tells never fired from never ran
        fire(config, "ship-run", "allow", None, f"{file_key} {kind}")

    # 1 worklist, on the draft as written: no fix has taken a marker or a line off yet.
    # deslop.py makes the same rewrites in memory before it flags, so the line numbers are the
    # lines of the fixed file below; --check fixes nothing, so there they are the draft's own.
    # A PRD's ## sections and a deck's ## slides are the shape of the kind, not a template doing
    # the thinking: deslop's bold-leadins skips them for these two.
    pre_checked = blank_front(text, front_n) if fmt == "md" else D.html_text(text)
    flag_kind = kind
    if kind == "ticket" and "prd-headers" not in off and prd_on(pre_checked, config, brain, meta, kind_cfg):
        flag_kind = "prd"
    flag_dest = str(kind_cfg.get("flag_dest") or dest)
    wl, skipped = step_worklist(text, fmt, flag_dest, rows, config, off, kind=flag_kind, keep_lines=a.check)
    wl_at = len(report)
    report.append("worklist:")  # filled in once the changed lines are known

    # 2 fixes
    before_words = D.words(blank_front(text, front_n)) if fmt == "md" else D.words(D.html_text(text))
    if fmt == "md" and not a.check:
        new, applied = D.rewrite(text, fmt="md", dest=dest, marker=ticket_marker(config), style=writing_style(config))
        if new != text:
            draft.write_bytes((b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + (new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
            text = new
        report.append("fixes: " + (", ".join(f"{n} x{c}" for n, c, _w in applied) if applied else "nothing to rewrite"))
        for n in dict.fromkeys(n for n, c, _w in applied if c):  # one fire line per rewrite applied
            fire(config, "deslop-rewrite", "warn", rule_for("deslop-rewrite", config, rows), n)
    elif fmt == "md":
        _new, applied = D.rewrite(text, fmt="md", dest=dest, marker=ticket_marker(config), style=writing_style(config))
        report.append("fixes (--check, not applied): " + (", ".join(f"{n} x{c}" for n, c, _w in applied) if applied else "nothing"))
    else:
        report.append("fixes: none on HTML; fix the source or the generator")
    sha = sha256(draft.read_bytes())  # after the fix step: the receipt names the bytes on disk
    checked = blank_front(text, front_n) if fmt == "md" else D.html_text(text)
    cur_lines = checked.split("\n")
    words_now = D.words(checked)

    # changed lines since the last clean version
    keep = None
    prev = last_receipt(store, file_key, kind, checks_key)
    if prev and prev.get("sha") != sha:
        keep = changed_lines(prev["lines"], cur_lines)
        report.append(f"recheck: {len(keep)} changed line(s) of {len(cur_lines)} since receipt {prev['sha'][:12]}; "
                      f"whole-file checks run in full")

    def scoped(found):
        return [h for h in found if keep is None or h["line"] == 0 or h["line"] in keep]

    lib_hits = step_checks(rows, checked, config, off, bare=dest in D.BARE_LINE_DESTS and writing_style(config)["bareLines"])
    lines_by_id = {}
    for h in lib_hits:
        lines_by_id.setdefault(h["id"], set()).add(h["line"])
    if fmt == "md" and front_n:
        wl = [h for h in wl if h["line"] > front_n]
    wl = [h for h in wl if h["line"] not in lines_by_id.get(FLAG_SAME.get(h["id"], ""), set())]
    hits += scoped(wl)
    report[wl_at] = (f"worklist: {len(scoped(wl))} item(s), read before the fixes"
                     + (f"; markdown-only skipped on HTML: {', '.join(skipped)}" if skipped else ""))

    # 3 checks
    hits += scoped([h for h in lib_hits if h["step"] == "checks"])
    if "word-count" not in off:
        report.append(f"word-count: {before_words} -> {words_now} words")
        if not a.check:
            fire(config, "word-count", tier_for("word-count", rows, "report"), rule_for("word-count", config, rows),
                 f"{before_words} -> {words_now}")
    if kind == "ticket" and "prd-headers" not in off:
        found, note = prd_headers(checked, config, brain, rows, meta, kind_cfg)
        hits += found
        report.append(note)
    if kind == "deck":
        hits += [h for h in deck_checks(checked, kind_cfg, config, rows) if h["id"] not in off and (h["line"] == 0 or keep is None or h["line"] in keep)]
    measured, m_notes = step_measured(rows, checked, config, off, draft if fmt == "html" else None)
    hits += scoped(measured)
    report += m_notes
    if a.before:
        bp = pathlib.Path(a.before).expanduser()
        if not bp.is_file():
            raise Usage(f"--before {a.before}: not found")
        ok, _rc, vlines = F.verify(bp.read_text(encoding="utf-8-sig"), text, float(kind_cfg["floor"]),
                                   tuple(getattr(a, "allow_drop", None) or ()))
        report.append(f"floor {kind_cfg['floor']}%: " + (vlines[-1] if vlines else ""))
        if not ok:
            hits.append(hit("checks", "floor", "block", 0, "", vlines[-1] if vlines else "verify failed",
                            rule_for("word-count", config, rows)))

    # 4 facts and 5 names, on the changed lines only
    if "facts" not in off:
        pats = meeting_patterns(config)
        paths, meetings, missing = resolve_sources(sources_items, draft, brain, pats)
        body_links = set(meeting_ids(checked, pats))
        meetings = list(dict.fromkeys(meetings + sorted(body_links)))
        src_texts = F.read_sources(paths) if paths else []
        people = [p for p in (config.get("people") or []) if isinstance(p, str)]
        names = {w.lower() for p in people for w in re.findall(r"[A-Z][a-z]+", p)}
        found, notes = step_facts(checked, src_texts, len(src_texts), meetings, missing, names,
                                  str(kind_cfg.get("facts") or "warn"), config, rows, paths, draft.parent, keep,
                                  tuple(getattr(a, "allow_drop", None) or ()))
        hits += found
        report += notes
        report.append(f"facts: {len(src_texts)} source file(s), {len(meetings)} meeting(s) to fetch live")
    else:
        src_texts, people = [], [p for p in (config.get("people") or []) if isinstance(p, str)]
    if "names" not in off:
        terms_text = ""
        tp = ((config.get("paths") or {}).get("productTerms"))
        if tp and brain is not None and (brain / tp).is_file():
            terms_text = (brain / tp).read_text("utf-8", "replace")
        terms = meta.get("terms") if isinstance(meta.get("terms"), list) else []
        found = step_names(masked(checked, keep), "\n".join(src_texts) + "\n" + terms_text, people, terms,
                           [r for r in rows if not is_off(r, off)], config)
        hits += [h for h in found if keep is None or h["line"] in keep]
        report.append(f"names: {len(found)} item(s)" + (
            "; config paths.productTerms not set" if not tp
            else "" if terms_text or (brain is not None and (brain / tp).is_file())
            else f"; config paths.productTerms names {tp}, which does not exist, so no product names were checked"))

    # 6 meta
    meta_hits = scoped([h for h in lib_hits if h["step"] == "meta"])
    hits += meta_hits
    report.append(f"meta: {len(meta_hits)} hit(s)")

    hits += edit_of_hits(text)
    report.append(review_line(kind_cfg, words_now))
    return finish(a, report, hits, config, cur_lines, sha, file_key, kind, checks_key, meta, store, text, fmt, front_n)


def finish(a, report, hits, config, cur_lines, sha, file_key, kind, checks_key, meta, store, text, fmt, front_n) -> int:
    for h in hits if not a.check else ():
        fire(config, h["id"], h["answer"], h["rule"], f"{file_key}:{h['line']} {h['match']}")
    blocks = [h for h in hits if h["answer"] == "block"]
    wrote = None
    if blocks and not a.check and own_receipt(lib.receipt_for(store, sha)):
        (store / f"{sha}.json").unlink(missing_ok=True)
        report.append(f"receipt {sha[:12]} removed: an earlier run passed this text, this one blocks it")
    if not blocks and cur_lines is not None and not a.check:
        worst = {}
        order = {"report": 0, "warn": 1, "block": 2}
        for h in hits:
            if order.get(h["answer"], 0) >= order.get(worst.get(h["id"], "report"), 0):
                worst[h["id"]] = h["answer"]
        rec = {"sha": sha, "file": file_key, "kind": kind, "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
               "checks": worst, "by": "ship.py", "checksKey": checks_key, "goesTo": meta.get("goes_to"),
               "lines": [line_key(l) for l in cur_lines]}
        store.mkdir(exist_ok=True, parents=True)
        (store / f"{sha}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        wrote = sha
    if a.json:
        print(json.dumps({"file": file_key, "kind": kind, "sha": sha, "receipt": wrote, "report": report,
                          "hits": hits, "blocked": bool(blocks)}, ensure_ascii=False, indent=1))
    else:
        for r in report:
            print(r)
        for h in hits:
            where = f"line {h['line']}" if h["line"] else "file"
            print(f"  {h['answer'].upper():6} {h['step']}/{h['id']} {where}: {h['message']}"
                  + (f"  [{h['rule']}]" if h["rule"] else "  [no rule home]"))
        if blocks:
            print(f"NOT SHIPPED: {len(blocks)} block(s); fix them and run ship.py again")
        elif wrote:
            print(f"shipped: receipt {wrote[:12]} for this exact text ({len(hits)} warn or report item(s))")
        elif cur_lines is None:
            print("shipped: receipt reused")
        else:
            print(f"checked (--check): {len(hits)} item(s); no receipt written")
    return 1 if blocks else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("draft")
    ap.add_argument("--config")
    ap.add_argument("--kind", choices=KINDS + tuple(KIND_ALIASES))
    ap.add_argument("--source", action="append", default=[])
    ap.add_argument("--check", action="store_true", help="report only: no fixes written, no receipt")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--before", help="the text before this pass: deslop_facts.py verify at the kind's floor")
    ap.add_argument("--allow-drop", action="append", default=[], metavar="TEXT",
                    help="a fact the deslop pass cut or a \"not all\" it changed on purpose (the same --allow-drop it passed "
                         "deslop_facts.py verify); repeatable")
    ap.add_argument("--edit-of", dest="edit_of")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--part")
    g.add_argument("--section")
    ap.add_argument("--sent", action="store_true")
    a = ap.parse_args(argv)
    if (a.part or a.section) and not a.edit_of:
        ap.error("--part and --section go with --edit-of")
    try:
        return run(a)
    except Usage as err:
        print(f"ship: {err}", file=sys.stderr)
        return 2
    except (OSError, ValueError, lib.RowError) as err:
        print(f"ship: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    sys.exit(main())
