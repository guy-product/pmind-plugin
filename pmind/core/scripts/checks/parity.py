#!/usr/bin/env python3
"""Run one fixture through the Python and TS check readers and fail on any difference.

Usage:
  parity.py                                  the engine fixture, core/scripts/checks/fixtures/parity.json
  parity.py --fixture FILE                   another fixture of the same shape
  parity.py --rows CHECKS.JSON --config BRAIN.CONFIG.JSON TEXT...
                                             real rows on real texts: each text at every place

A fixture is {"rows": [...], "config": {...}, "cases": [{"name", "place", "text", "prompt"?, "tools"?,
"expect"?: [[id, line], ...]}]}. "expect", when given, is checked against the Python hits too, so the
fixture proves the readers right and not only equal.

Needs node 23.6 or newer on PATH (it runs core/mods/shared/checks.ts with type stripping); without node
it exits 4 (skip).
Exit 0 same hits, 1 a difference or a failed expect, 2 usage.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib  # noqa: E402

PLACES = ("reply", "ask", "ship", "send")


def ts_hits(rows, config, cases):
    node = shutil.which("node")
    if not node:
        return None
    job = json.dumps({"rows": rows, "config": config, "cases": cases})
    r = subprocess.run([node, str(HERE / "parity.mjs")], input=job, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"node exit {r.returncode}: {r.stderr.strip()[:400]}")
    out = json.loads(r.stdout)
    if "error" in out:
        raise RuntimeError(f"checks.ts: {out['error']}")
    return out["hits"]


def compare(rows, config, cases) -> int:
    rows = lib.parse_rows({"checks": rows})
    py = [lib.run_checks(rows, c["text"], c["place"], c.get("prompt"), c.get("tools") or (), config) for c in cases]
    ts = ts_hits(rows, config, cases)
    if ts is None:
        print("parity: node not on PATH, TS side not run")
        return 4
    bad = 0
    for c, p, t in zip(cases, py, ts):
        name = c.get("name", "?")
        if p != t:
            bad += 1
            print(f"DIFF {name} ({c['place']}):")
            print(f"  python: {json.dumps(p, ensure_ascii=False)[:1500]}")
            print(f"  ts:     {json.dumps(t, ensure_ascii=False)[:1500]}")
        if "expect" in c:
            got = [[h["id"], h["line"]] for h in p]
            if got != c["expect"]:
                bad += 1
                print(f"EXPECT {name}: want {c['expect']}, got {got}")
    hits = sum(len(p) for p in py)
    print(f"parity: {len(cases)} cases, {len(rows)} rows, {hits} hits, {bad} problems")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fixture", default=str(HERE / "fixtures" / "parity.json"))
    ap.add_argument("--rows")
    ap.add_argument("--config")
    ap.add_argument("texts", nargs="*")
    a = ap.parse_args(argv)
    if a.rows:
        if not a.texts:
            print("parity: --rows needs one or more text files", file=sys.stderr)
            return 2
        rows = json.loads(pathlib.Path(a.rows).read_text(encoding="utf-8-sig"))["checks"]
        config = json.loads(pathlib.Path(a.config).read_text(encoding="utf-8-sig")) if a.config else {}
        cases = []
        for t in a.texts:
            text = pathlib.Path(t).read_text(encoding="utf-8", errors="replace")
            cases += [{"name": f"{t} @ {p}", "place": p, "text": text} for p in PLACES]
        return compare(rows, config, cases)
    if not pathlib.Path(a.fixture).is_file():
        print(f"parity: no fixture at {a.fixture}", file=sys.stderr)
        return 2
    fx = json.loads(pathlib.Path(a.fixture).read_text(encoding="utf-8"))
    return compare(fx["rows"], fx.get("config") or {}, fx["cases"])


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
