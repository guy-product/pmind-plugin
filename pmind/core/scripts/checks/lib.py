"""The check library's Python reader: checks.json rows in, hits out (core/scripts/checks/SCHEMA.md).

core/mods/shared/checks.ts is the TS twin; core/scripts/checks/parity.py proves both give the same hits.
Every value comes from the rows and brain.config.json; this file holds no pattern of its own.
It also holds the one Python fire-log writer (§ Fire log), which ship.py, artifact_gate.py,
answer_check.py, pull_check.py and .claude/hooks/validate_brain_file.py call.
Python 3.9+, standard library only.
"""
from __future__ import annotations

import datetime as _dt, json, os, pathlib, platform as _platform, re, sys

PLACES = {"reply": {"block", "warn"}, "ask": {"warn"}, "ship": {"block", "warn", "report"},
          "send": {"block", "ask", "warn"}}
MATCHES = {"pattern", "words", "absent", "logic", "code"}
SCOPES = {"text", "nocode", "prose", "plain", "bullets"}
LOGIC_NAMES = {"bulletWords"}
REGEX_FIELDS = ("unlessLine", "whenPrompt", "unlessPrompt", "whenTool", "unlessTool")
MATCH_CUT = 80

FENCE_OPEN = re.compile(r"^[ \t]*(`{3,}|~{3,})", re.A)
INLINE_CODE = re.compile(r"`[^`\n]*`", re.A)
QUOTE_LINE = re.compile(r"^[ \t]*>", re.A)
DOUBLE_QUOTED = re.compile("\"[^\"\\n]*\"|\u201c[^\u201d\\n]*\u201d", re.A)
SINGLE_QUOTED = re.compile(r"(^|[ \t\r\f\v(])'[^'\n]+'(?=[ \t\r\f\v.,;:!?)]|$)", re.A)
BULLET = re.compile(r"^[ \t]*(?:[*+\u2022\u25e6-]|[0-9]+[.)])[ \t]+", re.A)
WORD = re.compile(r"[^ \t\n\r\f\v]+")
ESCAPE = re.compile(r"([\\^$.|?*+()\[\]{}])")


class RowError(ValueError):
    pass


_CASE_TOKEN = re.compile(r"\\u[0-9a-fA-F]{4}|\\.|\[\^?|\]|-?[^\x00-\x7f]-?", re.S)


def _other_case(src: str) -> str:
    """src with each non-ASCII letter in both cases ("ü" as "[üÜ]"): re.A, which keeps \\w and \\b as
    JavaScript reads them, also stops re.I at the ASCII letters. A letter that ends a range stays."""
    in_class = False

    def both(m):
        nonlocal in_class
        t = m.group(0)
        if t[0] == "[":
            if in_class:
                return t
            in_class = True
        elif t == "]":
            in_class = False
        else:
            c = chr(int(t[2:], 16)) if len(t) == 6 and t[:2] == "\\u" else t.strip("-")
            other = c.lower() if c != c.lower() else c.upper()
            if len(c) != 1 or c.isascii() or other == c or len(other) != 1 or other.isascii():
                return t
            if in_class:
                return t if "-" in t else c + other
            return ("-" if t[0] == "-" else "") + f"[{c}{other}]" + ("-" if t[-1] == "-" and len(t) > 1 else "")
        return t

    return _CASE_TOKEN.sub(both, src)


def compile_rx(src: str, flags: str = "") -> re.Pattern:
    f = re.A
    if "i" in flags:
        f |= re.I
        if not src.isascii() or "\\u" in src:
            src = _other_case(src)
    return re.compile(src, f)


def escape(word: str) -> str:
    return ESCAPE.sub(r"\\\1", word)


def word_pattern(word: str) -> str:
    return f"(?<![A-Za-z0-9]){escape(word)}(?![A-Za-z0-9])"


def parse_rows(data) -> list[dict]:
    """The rows of a layer or merged checks.json, checked against the schema. Raises RowError."""
    rows = data.get("checks") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise RowError("checks.json: no checks list")
    seen = set()
    for n, row in enumerate(rows):
        where = f"row {n} ({row.get('id') if isinstance(row, dict) else '?'})"
        if not isinstance(row, dict):
            raise RowError(f"{where}: not an object")
        cid = row.get("id")
        if not isinstance(cid, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", cid):
            raise RowError(f"{where}: id must be lower-kebab")
        key = (cid, row.get("group", ""))
        if key in seen:
            raise RowError(f"{where}: id and group {key} twice")
        seen.add(key)
        tiers = row.get("tiers")
        if not isinstance(tiers, dict) or not tiers:
            raise RowError(f"{where}: tiers missing")
        for place, answer in tiers.items():
            if place not in PLACES or answer not in PLACES[place]:
                raise RowError(f"{where}: tier {place}: {answer} not allowed")
        match = row.get("match")
        if match not in MATCHES:
            raise RowError(f"{where}: match {match!r} not allowed")
        flags = row.get("flags", "")
        if not isinstance(flags, str) or set(flags) - {"i", "u"}:
            raise RowError(f"{where}: flags may be i and u only")
        if match in ("pattern", "absent"):
            pats = row.get("patterns")
            if not isinstance(pats, list) or not pats or not all(isinstance(p, str) and p for p in pats):
                raise RowError(f"{where}: patterns missing")
            for p in pats:
                try:
                    compile_rx(p, flags)
                except re.error as err:
                    raise RowError(f"{where}: pattern {p!r}: {err}") from None
        if match == "words":
            words = row.get("words")
            cw = row.get("configWords")
            if not (isinstance(words, list) and words) and not isinstance(cw, str):
                raise RowError(f"{where}: words or configWords missing")
        if match == "logic" and row.get("logic") not in LOGIC_NAMES:
            raise RowError(f"{where}: logic {row.get('logic')!r} unknown")
        if match == "code" and not isinstance(row.get("in"), str):
            raise RowError(f"{where}: code row names no mod or script in `in`")
        if row.get("scope", "prose") not in SCOPES:
            raise RowError(f"{where}: scope {row.get('scope')!r} not allowed")
        for field in REGEX_FIELDS:
            if field in row:
                try:
                    compile_rx(row[field], flags)
                except (re.error, TypeError) as err:
                    raise RowError(f"{where}: {field}: {err}") from None
        if "kinds" in row and not (isinstance(row["kinds"], list) and row["kinds"] and all(isinstance(k, str) and k for k in row["kinds"])):
            raise RowError(f"{where}: kinds must be a list of ship kinds")
        if "minWords" in row and not isinstance(row["minWords"], int):
            raise RowError(f"{where}: minWords must be an int")
        for field in ("whenConfig", "unlessConfig"):
            if field not in row:
                continue
            wc = row[field]
            if not isinstance(wc, dict) or not wc or not all(
                    isinstance(k, str) and k and isinstance(v, list) and v and all(isinstance(x, str) for x in v)
                    for k, v in wc.items()):
                raise RowError(f"{where}: {field} maps a dotted config key to a list of values")
        for field in ("message", "source"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise RowError(f"{where}: {field} missing")
        rule = row.get("rule")
        if rule is not None and not isinstance(rule, str):
            raise RowError(f"{where}: rule must be a string or null")
        if rule is None and not isinstance(row.get("noHome"), str):
            raise RowError(f"{where}: a row with no rule says why in noHome")
    return rows


def load_checks(path) -> list[dict]:
    p = pathlib.Path(path)
    return parse_rows(json.loads(p.read_text("utf-8-sig")))


def checks_for(rows, place: str) -> list[dict]:
    return [r for r in rows if place in r.get("tiers", {})]


def rule_of(row: dict, config: dict | None = None):
    c = ((config or {}).get("checks") or {}).get(row["id"]) or {}
    rule = c.get("rule") if isinstance(c, dict) else None
    if isinstance(rule, str) and rule.strip():
        return rule.strip()
    return row.get("rule")


def fire_answer(answer: str) -> str:
    return "allow" if answer == "report" else answer


def _blank_fences(lines: list[str]) -> list[str]:
    out, marker = [], None
    for line in lines:
        if marker is None:
            m = FENCE_OPEN.match(line)
            if m:
                marker = m.group(1)
                out.append("")
                continue
            out.append(line)
        else:
            # a fence closes on the same mark, as long as the opening one or longer (a CRLF file keeps its CR)
            if re.fullmatch(r"[ \t]*" + re.escape(marker) + re.escape(marker[0]) + r"*[ \t]*\r?", line):
                marker = None
            out.append("")
    return out


def scoped_lines(text: str, scope: str = "prose") -> list[str]:
    """The text's lines for a scope, one per original line; a removed line is ''."""
    lines = text.split("\n")
    if scope == "text":
        return lines
    lines = [INLINE_CODE.sub(" ", l) for l in _blank_fences(lines)]
    if scope == "nocode":
        return lines
    lines = ["" if QUOTE_LINE.match(l) else l for l in lines]
    if scope == "plain":
        lines = [SINGLE_QUOTED.sub(r"\1 ", DOUBLE_QUOTED.sub(" ", l)) for l in lines]
    if scope == "bullets":
        lines = [l if BULLET.match(l) else "" for l in lines]
    return lines


def word_count(lines) -> int:
    return sum(len(WORD.findall(l)) for l in lines)


def _any_line(rx: re.Pattern, lines) -> bool:
    return any(rx.search(l) for l in lines)


def _config_path(config: dict | None, dotted: str) -> list[str]:
    cur = [config or {}]
    for part in dotted.split("."):
        nxt = []
        for c in cur:
            if isinstance(c, list):
                nxt += [x.get(part) for x in c if isinstance(x, dict)]
            elif isinstance(c, dict):
                nxt.append(c.get(part))
        cur = nxt
    out = []
    for c in cur:
        if isinstance(c, list):
            out += [x for x in c if isinstance(x, str) and x]
        elif isinstance(c, str) and c:
            out.append(c)
    return out


def config_value(config: dict | None, dotted: str):
    """The config value at a dotted key as a lower-case string ("true"/"false" for a bool), or None."""
    cur = config or {}
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    if isinstance(cur, bool):
        return "true" if cur else "false"
    if isinstance(cur, (int, float)):
        return str(cur)
    return cur.strip().lower() if isinstance(cur, str) and cur.strip() else None


def config_allows(row: dict, config: dict | None) -> bool:
    """False when the row's whenConfig names a value the config does not hold (a missing value never
    matches), or its unlessConfig names one it does hold (a missing value never matches either)."""
    for key, values in (row.get("whenConfig") or {}).items():
        if config_value(config, key) not in {v.lower() for v in values}:
            return False
    for key, values in (row.get("unlessConfig") or {}).items():
        if config_value(config, key) in {v.lower() for v in values}:
            return False
    return True


def _patterns(row: dict, config: dict | None) -> list[re.Pattern]:
    flags = row.get("flags", "")
    if row["match"] == "words":
        words = list(row.get("words") or []) + (_config_path(config, row["configWords"]) if row.get("configWords") else [])
        return [compile_rx(word_pattern(w), "i") for w in words]
    return [compile_rx(p, flags) for p in row.get("patterns", [])]


def _cut(s: str) -> str:
    return s if len(s) <= MATCH_CUT else s[: MATCH_CUT - 3] + "..."


def _bullet_words(row, lines, config):
    ceiling = (row.get("params") or {}).get("ceiling")
    if not isinstance(ceiling, int):
        ceiling = ((config or {}).get("writing") or {}).get("bulletCeiling")
    if not isinstance(ceiling, int):
        ceiling = 40
    if ceiling <= 0:  # 0 turns the ceiling off (PERSONAL.md § Tightening strength)
        return []
    out = []
    for n, l in enumerate(lines, 1):
        if not BULLET.match(l):
            continue
        k = len(WORD.findall(BULLET.sub("", l, count=1)))
        if k > ceiling:
            out.append((n, f"{k} words"))
    return out


LOGIC = {"bulletWords": _bullet_words}


def run_checks(rows, text: str, place: str, prompt: str | None = None, tools=(), config: dict | None = None):
    """Hits for one text at one place, in row order, then line order (SCHEMA.md § Hit)."""
    hits = []
    prompt_lines = scoped_lines(prompt, "nocode") if prompt is not None else None
    tools = list(tools or [])
    for row in rows:
        answer = row.get("tiers", {}).get(place)
        if answer is None or row["match"] == "code":
            continue
        if not config_allows(row, config):
            continue
        flags = row.get("flags", "")
        if "whenPrompt" in row and (prompt_lines is None or not _any_line(compile_rx(row["whenPrompt"], flags), prompt_lines)):
            continue
        if "unlessPrompt" in row and prompt_lines is not None and _any_line(compile_rx(row["unlessPrompt"], flags), prompt_lines):
            continue
        if "whenTool" in row and not _any_line(compile_rx(row["whenTool"], flags), tools):
            continue
        if "unlessTool" in row and _any_line(compile_rx(row["unlessTool"], flags), tools):
            continue
        lines = scoped_lines(text, row.get("scope", "prose"))
        if "unlessLine" in row:
            skip = compile_rx(row["unlessLine"], flags)
            lines = ["" if skip.search(l) else l for l in lines]
        if "minWords" in row and word_count(lines) <= row["minWords"]:
            continue
        found = []
        if row["match"] == "logic":
            found = LOGIC[row["logic"]](row, lines, config)
        else:
            pats = _patterns(row, config)
            any_hit = False
            for n, l in enumerate(lines, 1):
                for rx in pats:
                    m = rx.search(l)
                    if m:
                        any_hit = True
                        if row["match"] != "absent":
                            found.append((n, m.group(0)))
                        break
            if row["match"] == "absent" and not any_hit:
                found = [(0, "")]
        for n, m in found:
            m = _cut(m)
            hits.append({"id": row["id"], "group": row.get("group", ""), "place": place, "answer": answer,
                         "line": n, "match": m, "message": row["message"].replace("{match}", m),
                         "rule": rule_of(row, config)})
    return hits


def receipt_for(receipts_dir, sha: str):
    """The ship.py receipt for a sha (SCHEMA.md § Logic), or None."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha or ""):
        return None
    p = pathlib.Path(str(receipts_dir)).expanduser() / f"{sha}.json"
    try:
        data = json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("sha") == sha else None


# --- Fire log ------------------------------------------------------------------------------
# One JSON line per check that fired, the core/mods/shared/fires.ts format, in
# <fires dir>/<YYYY-MM>.jsonl (UTC month). Fires dir: config fires.dir (a relative one is read
# from the brain root, `~/` from home), else <brain>/.pm-brain/mod-fires; no config, no log.

CONFIG_NAME = "brain.config.json"
FIRES_DEFAULT = ".pm-brain/mod-fires"  # inside the brain; .pm-brain/ is gitignored
FIRE_ANSWERS = ("block", "ask", "warn", "allow")


def home_folder() -> pathlib.Path:
    """claude_config.home_folder(), the one home-folder rule (core/scripts/claude_config.py)."""
    here = str(pathlib.Path(__file__).resolve().parent.parent)
    if here not in sys.path:
        sys.path.append(here)
    import claude_config
    return claude_config.home_folder()


def expand_home(p) -> pathlib.Path:
    p = str(p)
    if p == "~" or p.startswith("~/") or p.startswith("~\\"):
        return home_folder() / p[2:]
    return pathlib.Path(p)


def find_config(*starts, cwd: bool = True, pointer: bool = True):
    """The brain.config.json for a file: PM_BRAIN_CONFIG, BRAIN_CONFIG, one in each start's folder
    or above (a file starts at its folder), then the cwd's, then the make_config.py --register
    pointer (core/mods/shared/brain-config.ts order). None when there is none."""
    for var in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG"):
        v = os.environ.get(var)
        if v and pathlib.Path(v).is_file():
            return pathlib.Path(v).resolve()
    dirs = []
    for s in starts:
        if s is None:
            continue
        s = pathlib.Path(s).resolve()
        dirs.append(s if s.is_dir() else s.parent)
    if cwd:
        dirs.append(pathlib.Path.cwd())
    for start in dirs:
        for d in [start, *start.parents]:
            if (d / CONFIG_NAME).is_file():
                return (d / CONFIG_NAME).resolve()
    if not pointer:
        return None
    here = str(pathlib.Path(__file__).resolve().parent.parent)
    if here not in sys.path:
        sys.path.append(here)
    import claude_config
    return claude_config.read_pointer()


def brain_root_of(config_path, config: dict):
    """The brain root a config names (brainRoot, read from the config's folder); None without a config."""
    if config_path is None:
        return None
    root = expand_home(str(config.get("brainRoot") or "."))
    return (root if root.is_absolute() else (pathlib.Path(config_path).parent / root)).resolve()


def fires_dir(config: dict, brain) -> str:
    """config fires.dir (a relative one read from the brain root), else <brain>/.pm-brain/mod-fires;
    "" when there is no brain and no absolute dir (no fire log)."""
    d = str((config.get("fires") or {}).get("dir") or "") if isinstance(config.get("fires"), dict) else ""
    p = expand_home(d) if d else None
    if p is not None and not p.is_absolute():
        p = pathlib.Path(brain) / p if brain is not None else None
    if p is None and brain is not None:
        p = pathlib.Path(brain) / FIRES_DEFAULT
    return str(p) if p is not None else ""


def check_rule(config: dict, check: str):
    """config checks.<id>.rule, the rule a fire line names (fires.ts checkRule); None when unset."""
    c = ((config or {}).get("checks") or {}).get(check) if isinstance((config or {}).get("checks"), dict) else None
    rule = c.get("rule") if isinstance(c, dict) else None
    return rule.strip() if isinstance(rule, str) and rule.strip() else None


def write_fire(folder, mod: str, check: str, answer: str, rule=None, detail: str = "") -> bool:
    """Appends one fire line to <folder>/<YYYY-MM>.jsonl. True when written; never raises, prints nothing."""
    try:
        answer = fire_answer(answer)
        if not folder or not mod or not check or answer not in FIRE_ANSWERS:
            return False
        now = _dt.datetime.now(_dt.timezone.utc)
        d = expand_home(str(folder))
        d.mkdir(exist_ok=True, parents=True)
        plat = {"win32": "windows", "darwin": "darwin"}.get(sys.platform, sys.platform)
        line = {"date": now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z",
                "machine": (os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or _platform.node() or plat).strip(),
                "platform": plat, "mod": mod, "check": check, "answer": answer}
        if rule:
            line["rule"] = rule
        if detail:
            line["detail"] = " ".join(str(detail).split())[:200]
        with open(d / f"{now.strftime('%Y-%m')}.jsonl", "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(line, ensure_ascii=False) + "\n")
        return True
    except Exception:  # noqa: BLE001  a failed write changes no answer
        return False


def fires_for(*starts, cwd: bool = True, pointer: bool = True):
    """(config, fires dir) for the brain that holds the starts; ({}, "") when none. Never raises."""
    try:
        cpath = find_config(*starts, cwd=cwd, pointer=pointer)
        if cpath is None:
            return {}, ""
        config = json.loads(pathlib.Path(cpath).read_text("utf-8-sig"))
        if not isinstance(config, dict):
            return {}, ""
        return config, fires_dir(config, brain_root_of(cpath, config))
    except Exception:  # noqa: BLE001
        return {}, ""


def fire_lines(starts, mod: str, fires, cwd: bool = True, pointer: bool = True) -> int:
    """Logs each (check, answer, detail) in fires for the brain the starts sit in, the rule from
    config checks.<check>.rule. Returns the lines written; never raises, prints nothing."""
    try:
        fires = list(fires)
        if not fires:
            return 0
        config, d = fires_for(*starts, cwd=cwd, pointer=pointer)
        if not d:
            return 0
        return sum(write_fire(d, mod, c, a, check_rule(config, c), det) for c, a, det in fires)
    except Exception:  # noqa: BLE001
        return 0
