#!/usr/bin/env python3
"""The gate picker: turn each gate in core/installer/gates.json on, off or later.

  gates.py list [--json]                    every gate with its state (on, off, later, unanswered) and date
  gates.py next [--include-later] [--after <id>] [--json]
                                            the first gate, in list order, still unanswered (with
                                            --include-later: unanswered or later; with --after: only
                                            gates after that one, so a walk never asks one twice); prints nothing and
                                            exits 0 when none is left. --json prints one object,
                                            "id" first: {"id", "name", "state", "date", "pick", "stops",
                                            "example", "question"}
  gates.py set <id> on|off|later [--dry-run]
                                            save the answer and apply it; prints one line of what changed.
                                            --dry-run prints the claude plugin command instead of running it
  gates.py ask-text <id>                    the question for one gate

Answers live in ~/.claude/pm-brain.json under "gates": {"<id>": {"state", "date"}}; every other key
in that file is kept. Applying a switch (core/installer/gates.json "about"):
  mod         claude plugin enable|disable <mod>@<marketplace>; already in that state is a success
  configKeys  off moves each dotted key out of brain.config.json into pm-brain.json "gatesOff";
              on puts it back. A missing key turns its check off.
  checks      off moves the rows with those ids out of brain.config.json "locks" and out of the
              checks.json next to it into "gatesOff"; on puts them back at the same place. Then
              checks.json is rebuilt from the layers' rows, so it exists and holds what the gate says.
  configOff   off writes false at each dotted key, on removes it. For a check that is on with no key.
A gate turned on with no rows or keys behind it says so: nothing is guarded until they are filled in.
make_config.py and checks/export.py call strip_off(), so a regenerated file keeps a gate off.
Later changes nothing; /load full asks it again.
A gate is enforced by mods ("enforcedBy", else the switch's mod). "set <id> on" and "list" say so when
one is not installed (<claude folder>/plugins/installed_plugins.json): the answer is saved, and
nothing is stopped until the mod is there.

The brain config: PM_BRAIN_CONFIG, else the pointer's "brainConfig", else brain.config.json in this
brain (PM_BRAIN_ROOT, else the folder above core/scripts/). A missing one is built with make_config.py
from that brain's company/COMPANY.md; when it cannot be, the error names the exact command.

Env: PM_BRAIN_HOME for <home>/.claude, else CLAUDE_CONFIG_DIR, else ~/.claude (claude_config.py); PM_BRAIN_CONFIG (a
brain.config.json, or the folder holding one) over the pointer's "brainConfig"; PM_BRAIN_GATES for
another gates list; PM_BRAIN_MARKETPLACE over the marketplace name. Python 3.9+, standard library only.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import sys

# argparse, shutil and subprocess load only where used: the context mod runs `next --json` on every
# prompt, and those imports were a third of its time

ROOT = pathlib.Path(__file__).resolve().parents[2]
POINTER = "pm-brain.json"
CHECKS_FILE = "checks.json"
STATES = ("on", "off", "later")
DEFAULT_MARKETPLACE = "pmind"
PLUGIN_MARKETPLACE, PLUGIN_REPO = "pmind-plugin", "guy-product/pmind-plugin"  # a brain /pmind:deploy made


class GateError(Exception):
    pass


# ---------- where things are ----------

def pointer_path(home: pathlib.Path | None = None) -> pathlib.Path:
    """<home>/.claude/pm-brain.json for home or PM_BRAIN_HOME, else CLAUDE_CONFIG_DIR, else ~/.claude."""
    sys.path.insert(0, str(ROOT / "core" / "scripts"))
    import claude_config
    return claude_config.claude_dir(home or os.environ.get("PM_BRAIN_HOME") or None) / POINTER


def gates_path() -> pathlib.Path:
    return pathlib.Path(os.environ.get("PM_BRAIN_GATES") or ROOT / "core" / "installer" / "gates.json")


def read_json(path: pathlib.Path, default=None):
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as err:
        raise GateError(f"{path} does not parse ({err}); fix it, then run this again")


def write_json(path: pathlib.Path, data, indent=2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(data, indent=indent, ensure_ascii=False) + "\n")


def load_gates() -> list[dict]:
    data = read_json(gates_path())
    if not isinstance(data, dict) or not isinstance(data.get("gates"), list):
        raise GateError(f"{gates_path()} has no gates list")
    seen_ids, seen_keys = set(), {}
    for g in data["gates"]:
        gid = g.get("id")
        if not isinstance(gid, str) or not gid or gid in seen_ids:
            raise GateError(f"{gates_path()}: gate id {gid!r} is missing or twice")
        seen_ids.add(gid)
        if g.get("pick") not in ("on", "off"):
            raise GateError(f"{gates_path()}: gate {gid} pick must be on or off")
        sw = g.get("switch")
        if not isinstance(sw, dict) or not ({"mod", "configKeys", "configOff", "checks"} & set(sw)):
            raise GateError(f"{gates_path()}: gate {gid} has no mod, configKeys, configOff or checks switch")
        for kind in ("configKeys", "configOff", "checks"):
            for k in sw.get(kind, []):
                other = seen_keys.get((kind, k))
                if other:
                    raise GateError(f"{gates_path()}: {kind} {k} is in both {other} and {gid}")
                seen_keys[(kind, k)] = gid
    return data["gates"]


def gate_of(gates: list[dict], gid: str) -> dict:
    for g in gates:
        if g["id"] == gid:
            return g
    raise GateError(f"no gate named {gid!r}; the gates are: {', '.join(g['id'] for g in gates)}")


def load_pointer(home: pathlib.Path | None = None) -> dict:
    data = read_json(pointer_path(home), {})
    if not isinstance(data, dict):
        raise GateError(f"{pointer_path(home)} is not a JSON object")
    return data


def brain_dir() -> pathlib.Path:
    """The brain this script belongs to: PM_BRAIN_ROOT, else the folder above core/scripts/."""
    return pathlib.Path(os.environ.get("PM_BRAIN_ROOT") or ROOT)


def config_path(pointer: dict) -> pathlib.Path:
    """PM_BRAIN_CONFIG, else the pointer's brainConfig, else <brain>/brain.config.json."""
    raw = os.environ.get("PM_BRAIN_CONFIG") or pointer.get("brainConfig")
    if not raw:
        return brain_dir() / "brain.config.json"
    p = pathlib.Path(raw).expanduser()
    return p / "brain.config.json" if p.is_dir() else p


def ensure_config(cfg_path: pathlib.Path) -> str | None:
    """Build a missing brain.config.json with make_config.py, from the company/COMPANY.md next to
    it. Returns a note when it built one; raises GateError with the exact command when it cannot."""
    if cfg_path.is_file():
        return None
    brain = cfg_path.parent
    launcher = "py -3" if os.name == "nt" else "python3"
    cmd = f"{launcher} {(ROOT / 'core' / 'scripts' / 'make_config.py').as_posix()} --brain {brain.as_posix()}"
    if not (brain / "company" / "COMPANY.md").is_file():
        raise GateError(f"no brain.config.json was found ({cfg_path}), and no company/COMPANY.md next to it "
                        f"to build one from; point PM_BRAIN_CONFIG at your brain's config, or run: {cmd}")
    import contextlib
    import io
    sys.path.insert(0, str(ROOT / "core" / "scripts"))
    import make_config
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            home = os.environ.get("PM_BRAIN_HOME")
            code = make_config.main(["--brain", str(brain)] + (["--home", home] if home else []))
    except Exception as err:  # noqa: BLE001
        raise GateError(f"brain.config.json is missing and make_config.py failed ({err}); run: {cmd}")
    if code != 0 or not cfg_path.is_file():
        raise GateError(f"brain.config.json is missing and make_config.py exited {code}; run: {cmd}")
    return f"built {cfg_path.as_posix()}"


def same_file(a: pathlib.Path, b: pathlib.Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return False


def marketplace(config: dict | None) -> str:
    if os.environ.get("PM_BRAIN_MARKETPLACE"):
        return os.environ["PM_BRAIN_MARKETPLACE"]
    # The owner's row first: a brain set up from the plugin also holds marketplace.json (name pmind),
    # while its mods come from the plugin's marketplace.
    mods = ((config or {}).get("gate") or {}).get("mods") or {}
    mp = read_json(ROOT / ".claude-plugin" / "marketplace.json", None)
    for name in (mods.get("marketplace") if isinstance(mods, dict) else None,
                 mp.get("name") if isinstance(mp, dict) else None):
        if isinstance(name, str) and name:
            return name
    return DEFAULT_MARKETPLACE


# ---------- the mods that enforce a gate ----------

def enforcing_mods(g: dict) -> list[str]:
    return g.get("enforcedBy") or ([g["switch"]["mod"]] if "mod" in g["switch"] else [])


def missing_mods(g: dict, config: dict | None) -> list[str]:
    """The mods this gate needs that Claude Code's installed plugin record does not hold."""
    sys.path.insert(0, str(ROOT / "core" / "scripts"))
    import mod_versions
    have = mod_versions.installed_versions(pointer_path().parent / "plugins" / "installed_plugins.json",
                                           marketplace(config))
    return [m for m in enforcing_mods(g) if m not in have]


def mods_phrase(mods: list[str]) -> str:
    return f"{' and '.join(mods)} mod{'s' if len(mods) > 1 else ''}"


# ---------- dotted keys ----------

MISSING = object()


def pop_key(data: dict, dotted: str):
    """Remove a dotted key; returns (value, its place among its siblings) or MISSING."""
    *parents, last = dotted.split(".")
    cur = data
    for part in parents:
        if not isinstance(cur, dict) or part not in cur:
            return MISSING
        cur = cur[part]
    if not isinstance(cur, dict) or last not in cur:
        return MISSING
    at = list(cur).index(last)
    return cur.pop(last), at


def put_key(data: dict, dotted: str, value, at: int | None = None) -> None:
    """Set a dotted key back at its place among its siblings, so the file reads as before."""
    *parents, last = dotted.split(".")
    cur = data
    for part in parents:
        if not isinstance(cur.get(part), dict):
            cur[part] = {}
        cur = cur[part]
    items = [(k, v) for k, v in cur.items() if k != last]
    at = len(items) if at is None else min(at, len(items))
    items.insert(at, (last, value))
    cur.clear()
    cur.update(items)


def take_rows(rows: list, ids: list[str]) -> list:
    """Remove the rows whose id is in ids; return [[index, row], ...] in the original order."""
    taken = [[i, r] for i, r in enumerate(rows) if isinstance(r, dict) and r.get("id") in ids]
    for i, _ in reversed(taken):
        del rows[i]
    return taken


def put_rows(rows: list, taken: list) -> None:
    for i, r in sorted(taken, key=lambda x: x[0]):
        rows.insert(min(i, len(rows)), r)


def checks_rows(doc):
    if isinstance(doc, dict) and isinstance(doc.get("checks"), list):
        return doc["checks"]
    return doc if isinstance(doc, list) else None


# ---------- state ----------

def state_of(pointer: dict, gid: str) -> tuple[str, str]:
    s = (pointer.get("gates") or {}).get(gid) or {}
    st = s.get("state") if s.get("state") in STATES else "unanswered"
    return st, s.get("date", "") if st != "unanswered" else ""


def question(g: dict) -> str:
    return (f"{g['name']}: stops {g['stops'][0].lower() + g['stops'][1:]}\n"
            f"Example: {g['example']}\n"
            f"Suggested pick: {g['pick']}.\n"
            f"Turn {g['name']} on, off or later?")


def row(g: dict, pointer: dict) -> dict:
    st, date = state_of(pointer, g["id"])
    return {"id": g["id"], "name": g["name"], "state": st, "date": date, "pick": g["pick"],
            "stops": g["stops"], "example": g["example"], "question": question(g)}


# ---------- applying a switch ----------

def apply_config(g: dict, on: bool, pointer: dict, cfg_path: pathlib.Path | None) -> list[str]:
    """Move configKeys and checks rows between the brain's files and pointer gatesOff. Returns notes."""
    sw = g["switch"]
    keys, ids, flags = sw.get("configKeys", []), sw.get("checks", []), sw.get("configOff", [])
    if not keys and not ids and not flags:
        return []
    built = ensure_config(cfg_path)
    if built:
        print(f"gates: {built}")
    config = read_json(cfg_path)
    chk_path = cfg_path.parent / CHECKS_FILE
    chk_doc = read_json(chk_path, None) if ids else None
    chk = checks_rows(chk_doc) if chk_doc is not None else None
    parked_all = pointer.setdefault("gatesOff", {})
    parked = parked_all.get(g["id"], {})
    notes = []
    for k in flags:
        had = pop_key(config, k)
        if not on:
            put_key(config, k, False)
        if not on or had is not MISSING:
            notes.append(k)
    if not on:
        pc = parked.setdefault("config", {})
        for k in keys:
            v = pop_key(config, k)
            if v is not MISSING:
                pc[k] = {"value": v[0], "at": v[1]}
                notes.append(k)
        if ids:
            locks = config.get("locks")
            if isinstance(locks, list):
                t = take_rows(locks, ids)
                if t:
                    parked.setdefault("locks", []).extend(t)
                    notes.append(f"{len(t)} lock row(s)")
            if chk is not None:
                t = take_rows(chk, ids)
                if t:
                    parked.setdefault(CHECKS_FILE, []).extend(t)
                    notes.append(f"{len(t)} {CHECKS_FILE} row(s)")
        parked = {k: v for k, v in parked.items() if v}
        if parked:
            parked_all[g["id"]] = parked
    else:
        for k, v in parked.get("config", {}).items():
            put_key(config, k, v.get("value"), v.get("at"))
            notes.append(k)
        if parked.get("locks"):
            if not isinstance(config.get("locks"), list):
                config["locks"] = []
            put_rows(config["locks"], parked["locks"])
            notes.append(f"{len(parked['locks'])} lock row(s)")
        if parked.get(CHECKS_FILE):
            if chk is None:
                chk_doc = read_json(chk_path, None)
                chk = checks_rows(chk_doc) if chk_doc is not None else None
            if chk is None:
                chk_doc = {"version": 1, "checks": []}
                chk = chk_doc["checks"]
            put_rows(chk, parked[CHECKS_FILE])
            notes.append(f"{len(parked[CHECKS_FILE])} {CHECKS_FILE} row(s)")
        parked_all.pop(g["id"], None)
    if not parked_all:
        pointer.pop("gatesOff", None)
    if notes:
        write_json(cfg_path, config, indent=2)
        if chk_doc is not None and any(CHECKS_FILE in n for n in notes):
            write_json(chk_path, chk_doc, indent=1)
    return notes


def refresh_checks(g: dict, cfg_path: pathlib.Path) -> str | None:
    """Rebuild checks.json from the layers after a checks gate switched; a line when it could not."""
    if not g["switch"].get("checks"):
        return None
    sys.path.insert(0, str(ROOT / "core" / "scripts"))
    import make_config
    home = os.environ.get("PM_BRAIN_HOME")
    why = make_config.refresh_checks(cfg_path, pathlib.Path(home) if home else None)
    return f"{CHECKS_FILE} not rebuilt: {why}" if why else None


def nothing_behind(g: dict, cfg_path: pathlib.Path) -> str | None:
    """What a gate that is on has no row or key for, or None: a lock or check id with no row, or a
    gate of config keys with none of them set."""
    sw = g["switch"]
    config = read_json(cfg_path, {})
    rows = [*(config.get("locks") or []), *(checks_rows(read_json(cfg_path.parent / CHECKS_FILE, None)) or [])]
    have = {r.get("id") for r in rows if isinstance(r, dict)}
    missing = [i for i in sw.get("checks", []) if i not in have]
    if missing:
        return f"not guarded yet, no row for: {', '.join(missing)}; add the lock rows in company/COMPANY.md § Locks, the check rows in checks.json of company/ or personal/"
    keys = sw.get("configKeys", [])
    if keys and all(pop_key(json.loads(json.dumps(config)), k) is MISSING for k in keys):
        return f"not guarded yet, nothing is set for: {', '.join(keys)}"
    return None


def plugin_command(g: dict, on: bool, config: dict | None) -> list[str]:
    return ["claude", "plugin", "enable" if on else "disable", f"{g['switch']['mod']}@{marketplace(config)}"]


def set_gate(gid: str, answer: str, dry_run: bool = False, out=sys.stdout) -> int:
    if answer not in STATES:
        raise GateError(f"answer must be on, off or later, not {answer!r}")
    gates = load_gates()
    g = gate_of(gates, gid)
    pointer = load_pointer()
    before, _ = state_of(pointer, gid)
    cfg_path = config_path(pointer)
    what = []
    cmd = None
    if answer in ("on", "off"):
        on = answer == "on"
        notes = apply_config(g, on, pointer, cfg_path)
        if notes:
            what.append(("put back " if on else "parked ") + ", ".join(notes))
        if "mod" in g["switch"]:
            cfg = read_json(cfg_path, None) if cfg_path else None
            cmd = plugin_command(g, on, cfg if isinstance(cfg, dict) else None)
    pointer.setdefault("gates", {})[gid] = {"state": answer, "date": datetime.date.today().isoformat()}
    write_json(pointer_path(), pointer)
    if answer in ("on", "off") and cfg_path.is_file():
        what += [x for x in (refresh_checks(g, cfg_path), nothing_behind(g, cfg_path) if answer == "on" else None) if x]
    code = 0
    if cmd:
        line = " ".join(cmd)
        if dry_run:
            what.append(f"would run: {line}")
        elif not (exe := __import__("shutil").which(cmd[0])):
            what.append(f"claude is not on PATH; run: {line}")
            code = 1
        else:
            sub = __import__("subprocess")
            state = "already enabled" if answer == "on" else "already disabled"
            try:  # the full path: Windows cannot start claude.cmd by its bare name
                r = sub.run([exe, *cmd[1:]], capture_output=True, encoding="utf-8", errors="replace")
            except OSError as err:
                r = sub.CompletedProcess(cmd, 1, "", str(err))
            if r.returncode == 0:
                what.append(f"ran: {line}")
            elif state in r.stdout + r.stderr:
                what.append(f"{g['switch']['mod']} mod {state}")
            else:
                what.append(f"failed ({(r.stderr or r.stdout).strip()[:200]}); run: {line}")
                code = 1
    if answer == "on":
        cfg = read_json(cfg_path, None)
        cfg = cfg if isinstance(cfg, dict) else None
        gone = missing_mods(g, cfg)
        if gone:
            mp = marketplace(cfg)
            what.append(f"not enforced yet: the {mods_phrase(gone)} {'is' if len(gone) == 1 else 'are'} not installed; run: "
                        + ", then ".join([f'claude plugin marketplace add "{PLUGIN_REPO if mp == PLUGIN_MARKETPLACE else ROOT.as_posix()}"']
                                         + [f"claude plugin install {m}@{mp}" for m in gone]))
    if answer == "later":
        what.append("nothing switched; /load full asks again")
    print(f"{g['name']}: {before} -> {answer}" + (f" ({'; '.join(what)})" if what else ""), file=out)
    return code


# ---------- regenerated files keep a gate off ----------

def strip_off(cfg_path, data, kind: str = "config", home: pathlib.Path | None = None):
    """For each gate that is off for this brain config, drop its keys and rows from a freshly
    generated brain.config.json (kind "config") or checks.json (kind "checks"). The parked
    values in gatesOff stay as they are. Any problem leaves data as it was."""
    try:
        pointer = load_pointer(home)
        cp = config_path(pointer) if home is None else (
            pathlib.Path(pointer["brainConfig"]) if pointer.get("brainConfig") else None)
        if cp is None or not same_file(cp, pathlib.Path(cfg_path)):
            return data
        gates = load_gates()
    except (GateError, OSError, KeyError):
        return data
    for g in gates:
        if state_of(pointer, g["id"])[0] != "off":
            continue
        sw = g["switch"]
        if kind == "config":
            for k in sw.get("configKeys", []):
                pop_key(data, k)
            for k in sw.get("configOff", []):
                put_key(data, k, False)
            if sw.get("checks") and isinstance(data.get("locks"), list):
                take_rows(data["locks"], sw["checks"])
        elif kind == "checks" and sw.get("checks"):
            rows = checks_rows(data)
            if rows is not None:
                take_rows(rows, sw["checks"])
    return data


# ---------- command line ----------

def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Turn each PM Brain gate on, off or later.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("next")
    p.add_argument("--include-later", action="store_true")
    p.add_argument("--after", metavar="ID")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("set")
    p.add_argument("id")
    p.add_argument("answer", choices=STATES)
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("ask-text")
    p.add_argument("id")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "set":
            return set_gate(a.id, a.answer, a.dry_run)
        gates = load_gates()
        if a.cmd == "ask-text":
            print(question(gate_of(gates, a.id)))
            return 0
        pointer = load_pointer()
        rows = [row(g, pointer) for g in gates]
        if a.cmd == "list":
            cfg = read_json(config_path(pointer), None)
            for g, r in zip(gates, rows):
                r["missingMods"] = missing_mods(g, cfg if isinstance(cfg, dict) else None)
            if a.json:
                print(json.dumps(rows, indent=2, ensure_ascii=False))
            else:
                width = max(len(r["id"]) for r in rows)
                for r in rows:
                    note = (f"not enforced: {mods_phrase(r['missingMods'])} not installed"
                            if r["state"] == "on" and r["missingMods"] else "")
                    print(f"{r['id']:<{width}}  {r['state']:<10}  {r['date']:<10}  {note}".rstrip())
            return 0
        want = ("unanswered", "later") if a.include_later else ("unanswered",)
        if a.after:
            gate_of(gates, a.after)
            rows = rows[[r["id"] for r in rows].index(a.after) + 1:]
        nxt = next((r for r in rows if r["state"] in want), None)
        if nxt:
            print(json.dumps(nxt, ensure_ascii=False) if a.json else f"{nxt['id']}  {nxt['state']}")
        return 0
    except GateError as err:
        print(f"gates: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
