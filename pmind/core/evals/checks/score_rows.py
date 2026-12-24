#!/usr/bin/env python3
"""Score the pattern, words and logic rows of checks.json on a frozen labeled set of lines.

  py -3 core/evals/checks/score_rows.py [--set core/evals/checks/rows.made-up.v2.jsonl] [--brain DIR]
                                        [--config brain.config.json] [--real-only] [--show N] [--json OUT]

Each set line is one line of assistant text with a label for one check id (README.md here).
An item runs the id's rows whose tiers fit its context: a reply line runs the reply tier; a draft line
runs the ship tier, plus send when `send` is true. Kind files (core/templates/kinds, a layer's kinds/)
turn rows off per kind, as ship.py does, and a row's `kinds` list (if any) limits it to those kinds.
whenConfig and unlessConfig are ignored so a row the owner's config turns off is still measured;
minWords is ignored, since an item is one line. Prints precision and recall per id, the misses and the
false hits. The set is frozen: a fix changes checks.json, never the set.
"""
import argparse, json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "core" / "scripts" / "checks"))
import lib  # noqa: E402

KINDS = ("post", "ticket", "deck", "changelog", "page")


def front_off(path):
    if not path.is_file():
        return None
    m = re.search(r"^checks_off:\s*\[(.*)\]\s*$", path.read_text(encoding="utf-8-sig"), re.M)
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()] if m else None


def kind_off(brain, config, kind):
    if kind not in KINDS:
        return set()
    off = front_off(brain / "core" / "templates" / "kinds" / f"{kind}.md") or []
    layers = config.get("layers") or {}
    for name in ("company", "person"):
        if isinstance(layers.get(name), str):
            o = front_off(brain / layers[name] / "kinds" / f"{kind}.md")
            if o is not None:
                off = o
    return set(off)


def rows_of(brain, config):
    layers = config.get("layers") or {"company": "company", "person": "personal"}
    out = []
    for name in ("company", "person"):
        f = brain / layers.get(name, name) / "checks.json"
        if f.is_file():
            out += [r for r in lib.load_checks(f) if r["match"] != "code"]
    for r in out:
        r.pop("whenConfig", None); r.pop("unlessConfig", None); r.pop("minWords", None)
    return out


def item_text(it):
    return "```\n" + it["line"] + "\n```" if it.get("in_fence") else it["line"]


def fires(rows, it, brain, config):
    """None when no row of the id runs in the item's context, else True or False."""
    places = ["reply"] if it["ctx"] == "reply" else ["ship"] + (["send"] if it.get("send") else [])
    off = kind_off(brain, config, it.get("kind")) if it["ctx"] == "draft" else set()
    ran = False
    for r in rows:
        if r["id"] in off or f"{r['id']}/{r.get('group', '')}" in off:
            continue
        if r.get("kinds") and it["ctx"] == "draft" and it.get("kind") not in r["kinds"]:
            continue
        for p in places:
            if p in r["tiers"]:
                ran = True
                if lib.run_checks([r], item_text(it), p, prompt="", tools=(), config=config):
                    return True
    return False if ran else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default=str(HERE / "rows.made-up.v2.jsonl"))
    ap.add_argument("--brain", default=str(ROOT))
    ap.add_argument("--config")
    ap.add_argument("--real-only", action="store_true")
    ap.add_argument("--show", type=int, default=0, help="print up to N misses and false hits per id")
    ap.add_argument("--json")
    a = ap.parse_args()
    if not pathlib.Path(a.set).is_file():
        ap.exit(2, f"no labeled set at {a.set}: pass your own with --set <jsonl> (README.md here)\n")
    brain = pathlib.Path(a.brain)
    cfgp = pathlib.Path(a.config) if a.config else brain / "brain.config.json"
    config = json.loads(cfgp.read_text(encoding="utf-8")) if cfgp.is_file() else {}
    config.setdefault("writing", {}).setdefault("neverWords", ["estate size"])
    rows = rows_of(brain, config)
    items = [json.loads(l) for l in open(a.set, encoding="utf-8") if l.strip()]
    if a.real_only:
        items = [x for x in items if not x["made_up"]]
    res, detail = {}, {}
    for cid in dict.fromkeys(x["id"] for x in items):
        rr = [r for r in rows if r["id"] == cid]
        s = {"tp": 0, "fp": 0, "fn": 0, "tn": 0, "out": 0, "out_pos": 0}
        d = {"fp": [], "fn": []}
        for it in (x for x in items if x["id"] == cid):
            f = fires(rr, it, brain, config)
            if f is None:
                s["out"] += 1; s["out_pos"] += it["label"]; continue
            k = ("tp" if it["label"] else "fp") if f else ("fn" if it["label"] else "tn")
            s[k] += 1
            if k in ("fp", "fn"):
                d[k].append(f'{it["key"]} {it["ctx"]}/{it.get("kind")}: {it["line"][:110]}')
        s["p"] = round(s["tp"] / (s["tp"] + s["fp"]), 3) if s["tp"] + s["fp"] else None
        s["r"] = round(s["tp"] / (s["tp"] + s["fn"]), 3) if s["tp"] + s["fn"] else None
        res[cid], detail[cid] = s, d
    print(f"set {a.set} ({len(items)} items{', real only' if a.real_only else ''})")
    print("| check | P | R | TP | FP | FN | TN | not run here (of them positive) |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for cid, s in res.items():
        print(f"| {cid} | {s['p']} | {s['r']} | {s['tp']} | {s['fp']} | {s['fn']} | {s['tn']} | {s['out']} ({s['out_pos']}) |")
        if a.show:
            for k in ("fp", "fn"):
                for line in detail[cid][k][:a.show]:
                    print(f"    {k.upper()} {line}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({"scores": res, "detail": detail}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
