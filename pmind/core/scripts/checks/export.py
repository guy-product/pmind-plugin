#!/usr/bin/env python3
"""Merge the layers' checks.json files into one checks.json next to brain.config.json.

Usage:
  export.py [--config FILE]           write <config dir>/checks.json
  export.py --check [--config FILE]   write nothing; exit 1 when the file is stale, a row is bad,
                                      or a rule names a missing file or heading
  export.py --homes [--config FILE]   print the `checks:` front matter each rules file needs, so
                                      make_config.py reads the same homes (checks.<id>.rule)
  export.py --no-home [--config FILE] print the rows with no rule home, the list for the owner

--config defaults to brain.config.json in the current folder. Layers come from its `layers`
key (company first, then person), each relative to `brainRoot`; a layer with no checks.json adds
no rows. Each row's rule is config `checks.<id>.rule` when set, else the row's own `rule`
(core/scripts/checks/SCHEMA.md § Rule). A rule resolves when its file exists under brainRoot and its
section is a heading there, read the way make_config.py and check_cites.py read headings.

Exit 0 clean, 1 a problem, 2 usage. --check prints a warning line, not a failure, per row with
no home; the last line counts them. Python 3.9+, standard library only.
"""
from __future__ import annotations

import argparse, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent))
import lib  # noqa: E402
import check_cites  # noqa: E402
from deslop_structural import fence_step  # noqa: E402
import make_config  # noqa: E402

OUT_NAME = "checks.json"


def brain_of(config_path: pathlib.Path, config: dict) -> pathlib.Path:
    root = pathlib.Path(str(config.get("brainRoot") or ".")).expanduser()
    return (root if root.is_absolute() else (config_path.parent / root)).resolve()


def layer_dirs(config: dict) -> list[tuple[str, str]]:
    layers = config.get("layers") or {}
    out = []
    for name in ("company", "person"):
        layer = layers.get(name) if isinstance(layers, dict) else None
        if isinstance(layer, str) and layer:
            out.append((name, layer))
    return out


def split_rule(rule: str) -> tuple[str, str]:
    path, _, section = rule.partition(" § ")
    return path.strip(), section.strip()


def rule_problem(brain: pathlib.Path, rule: str):
    """None when the rule resolves, else why not."""
    path, section = split_rule(rule)
    f = brain / path
    if not path or not f.is_file():
        return f"file {path!r} not found under the brain root"
    if not section:
        return None
    text = make_config.read_with_imports(f)
    hs = []
    fenced = None
    for line in text.splitlines():
        fenced, mark = fence_step(line, fenced)
        if mark:
            continue
        m = None if fenced else check_cites.HEADING_RE.match(line)
        if m:
            hs.append(m.group(1).strip().strip("*`").strip())
    is_heading = make_config.heading_body(text, section) is not None and check_cites.section_ok(hs, section)
    if not is_heading and not make_config.section_anchor(f, text, section):
        return f"{path} has no heading {section!r}"
    return None


def same_home(config_rule: str, row_rule: str | None) -> bool:
    if row_rule is None:
        return True
    cp, cs = split_rule(config_rule)
    rp, rs = split_rule(row_rule)
    return cp == rp and rs.startswith(cs)


def build(config_path: pathlib.Path):
    """(merged rows, problems, brain root)."""
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    brain = brain_of(config_path, config)
    rows, problems, seen = [], [], {}
    for name, rel in layer_dirs(config):
        f = brain / rel / OUT_NAME
        if not f.is_file():
            continue
        try:
            layer_rows = lib.load_checks(f)
        except (ValueError, lib.RowError) as err:
            problems.append(f"{rel}/{OUT_NAME}: {err}")
            continue
        for row in layer_rows:
            key = (row["id"], row.get("group", ""))
            if key in seen:
                problems.append(f"check {row['id']} group {key[1]!r} is in both {seen[key]} and {rel}")
                continue
            seen[key] = rel
            out = dict(row)
            out["layer"] = name
            rule = lib.rule_of(row, config)
            cfg_rule = rule if rule != row.get("rule") else None
            out["ruleFrom"] = "config" if cfg_rule else ("row" if rule else "none")
            out["rule"] = rule
            if cfg_rule and not same_home(cfg_rule, row.get("rule")):
                problems.append(f"check {row['id']}: config says {cfg_rule!r}, the row says {row.get('rule')!r}")
            for r in {x for x in (rule, row.get("rule")) if x}:
                why = rule_problem(brain, r)
                if why:
                    problems.append(f"check {row['id']}: rule {r!r}: {why}")
            rows.append(out)
    return config, rows, problems, brain


def merged(config_path: pathlib.Path, home=None):
    """build(), with the rows of each gate turned off (core/scripts/gates.py) left out."""
    config, rows, problems, brain = build(config_path)
    try:
        import gates
        gates.strip_off(config_path, rows, "checks", home)
    except ImportError:
        pass
    return config, rows, problems, brain


def render(rows) -> str:
    return json.dumps({"version": 1, "generatedBy": "core/scripts/checks/export.py", "checks": rows},
                      ensure_ascii=False, indent=1) + "\n"


def homes(rows) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for row in rows:
        r = row.get("rule")
        if not r:
            continue
        path, section = split_rule(r)
        item = f"{row['id']} § {section}" if section else row["id"]
        out.setdefault(path, [])
        if item not in out[path]:
            out[path].append(item)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", default="brain.config.json")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true")
    g.add_argument("--homes", action="store_true")
    g.add_argument("--no-home", action="store_true")
    a = ap.parse_args(argv)
    cp = pathlib.Path(a.config).resolve()
    if not cp.is_file():
        print(f"export: {a.config} not found", file=sys.stderr)
        return 2
    try:
        config, rows, problems, _brain = merged(cp)
    except json.JSONDecodeError as err:
        print(f"export: {a.config} is not valid JSON ({err})", file=sys.stderr)
        return 2
    if a.homes:
        for path, items in sorted(homes(rows).items()):
            print(f"{path}: checks: [{', '.join(json.dumps(i, ensure_ascii=False) for i in items)}]")
        return 0
    nohome = [r for r in rows if not r.get("rule")]
    if a.no_home:
        for r in nohome:
            g_ = f" ({r['group']})" if r.get("group") else ""
            print(f"{r['id']}{g_}: {r.get('noHome', '')}")
        print(f"{len(nohome)} rows with no rule home")
        return 0
    out = cp.parent / OUT_NAME
    text = render(rows)
    for p in problems:
        print(f"export: FAILED: {p}")
    if a.check:
        if not out.is_file() or out.read_text("utf-8") != text:
            problems.append("stale")
            print(f"export: FAILED: {out} is missing or stale; run core/scripts/checks/export.py --config {a.config}")
        for r in nohome:
            print(f"export: warning: {r['id']} {r.get('group', '')} has no rule home: {r.get('noHome', '')}".replace("  ", " "))
        print(f"export: {len(rows)} rows, {len(problems)} problems, {len(nohome)} with no rule home")
        return 1 if problems else 0
    if problems:
        print(f"export: {len(problems)} problems; nothing written")
        return 1
    out.write_bytes(text.encode("utf-8"))
    print(f"export: wrote {out} ({len(rows)} rows, {len(nohome)} with no rule home)")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
