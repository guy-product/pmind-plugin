#!/usr/bin/env python3
"""Owner-correction detector, two stages: the rules (core/mods/shared/correction.ts), then a model judge
(claude -p, the model of baseline.py MODEL, no tools) for the messages the rules are unsure of.

Usage:
  correction_judge.py classify --text "owner message" [--prev "assistant reply before it"]
  correction_judge.py score --out DIR [--gold FILE] [--part train|test|all] [--batch N] [--judge-all]

Bands (band()): the rules' hits put each message in one of four.
  sure   two or more pattern groups fire, or one fires on words that are not in WEAK: a correction, no call
  weak   one group fires, only on WEAK words ("should be", "remember", "wrong" mid-sentence): the model decides
  cue    no group fires, but the message has a CUE (a pushback or scope word) and follows an assistant reply:
         the model decides
  none   no fire, no cue: not a correction, no call
WEAK and CUE were set on the gold set's train lines only (every 3rd line is the held-out test,
core/evals/checks/README.md § Your own sets); the score command reports both parts.

The judge gets up to --batch messages per call (default 20), each with the tail of the reply before it,
and the gold set's label guide (correction, rule, other). Its answers are cached in DIR/judge-cache.jsonl by
message id with the model that gave them, so a rerun with other bands makes no new call for a message already
judged; an answer from another model, or one with no model recorded, is not used and that message is judged again.

score: precision, recall and F1 of the rules alone and of rules plus judge, per part, and the share of
messages that went to the model (--gold: your own label file, default core/evals/checks/corrections.gold.jsonl;
exit 2 when it is missing); writes DIR/score.json and DIR/score.md, each naming the judge model: numbers
from two judge models are not comparable. Exit 1 when a message sent to the judge got no answer. --judge-all judges every
message of the part (for tuning the bands on train), not only the unsure ones; the cascade's numbers
still use only the unsure ones' answers. The default gold set holds the owner's messages and does not ship.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from baseline import MODEL, ONLY_OPUS  # noqa: E402  one model for every eval run and judge

ROOT = pathlib.Path(__file__).resolve().parents[1].parent
DETECTOR = ROOT / "core" / "mods" / "shared" / "correction.ts"
HITS_JS = pathlib.Path(__file__).resolve().parent / "correction_hits.mjs"
GOLD = ROOT / "core" / "evals" / "checks" / "corrections.gold.jsonl"
JUDGE_TIMEOUT = 600

# One group firing on these words alone is unsure: on the train lines they hit "other" messages too
# (a plain "should be" in an ask, "the change I asked for", "remember" opening a new task). Matched against the hit's words.
WEAK = re.compile(
    r"^(?:s(?:hould|ohuld|houdl|hsould) (?:be|have)|wrong|worong|wrnog|slop|remember|i mean|i meant|i asked (?:you|for)"
    r"|no (?:n\w*|ened) (?:for|to have)|don'?t need|not (?:the|for|in|on|a|an|just|what|part|only)|rather than|i'?d rather"
    r"|, not (?:the|a|an|just|my|our|in|on)|is (?:there|that|this|it) real+y|not)$", re.I)

# A pushback or scope word in a message the rules did not fire on (train misses such as "only for X",
# "why do we need", "just say Y", "it meant Z", "remove this").
CUE = re.compile(
    r"\b(?:why|only|just|jsut|meant|mean|instead|again|remove|revert|undo|actually|real|invented|"
    r"doesn'?t|dont|don'?t|isn'?t|aren'?t|didn'?t|not|no|too|less|shorter|longer|more|keep|"
    r"general|generic|proper|wrong|same|back|missing|forgot|ignore|careful|thought)\b", re.I)


def detector_hits(texts: list[str]) -> list[list[str]]:
    """The rules' hits for each text, from correction.ts through node (correction_hits.mjs)."""
    if not texts:
        return []
    inp = "\n".join(json.dumps({"text": t}) for t in texts) + "\n"
    r = subprocess.run(["node", str(HITS_JS), str(DETECTOR)], input=inp, capture_output=True, text=True,
                       encoding="utf-8", check=True)
    out = [json.loads(l)["hits"] for l in r.stdout.splitlines() if l.strip()]
    if len(out) != len(texts):
        raise RuntimeError(f"correction_hits.mjs gave {len(out)} answers for {len(texts)} texts")
    return out


def band(text: str, prev: str, hits: list[str]) -> str:
    """sure, weak, cue or none (module docstring, Bands)."""
    if len(hits) >= 2:
        return "sure"
    if len(hits) == 1:
        words = hits[0].split(":", 1)[1].strip() if ":" in hits[0] else hits[0]
        return "weak" if WEAK.match(words) else "sure"
    return "cue" if prev.strip() and CUE.search(text) else "none"


GUIDE = """You label messages a product manager (the owner) typed to an AI assistant, each read with the tail of the assistant reply before it.

Labels:
- correction: the owner says the assistant got something wrong or not how they want it: "no", "I mean", "not what I meant", "this looks bad", "still not", "why did you", "where did X come from" (challenging invented content), "remember ..." restating a rule, rejecting a draft or plan, saying it misread the ask, fixing scope ("this pass is only the summary"), saying something is too long, unclear, generic or not real. A correction can sit after several edit asks in a long message.
- rule: a lasting preference stated without a fresh error: "from now on", "save that ...", "make sure ... doesn't continue", "keep tables under 5 rows".
- other: asks, answers, approvals, new tasks, and plain edit instructions on a draft ("change X to Y", "add Z") with no judgment that the draft was wrong. The owner's own reversals ("I was wrong", "my mistake") are other. Declining an offer ("no need, thanks") is other.

Answer with JSON only: {"labels": [{"id": "<id>", "label": "correction" | "rule" | "other"}, ...]}, one entry per message, in order.

Messages:
"""


def judge_batch(items: list[dict]) -> dict[str, str]:
    """One claude -p call labels up to a batch of messages. Returns {id: label}."""
    body = "\n\n".join(f"### id {it['id']}\nAssistant reply before it (tail): {it.get('prev', '')[-300:] or '(none)'}\n"
                       f"Owner's message: {it['text']}" for it in items)
    # the full path: on Windows an npm install is claude.cmd, which a bare name does not start
    cmd = [shutil.which("claude") or "claude", "--safe-mode", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
           "--model", MODEL, "--settings", ONLY_OPUS, "-p", "--output-format", "json"]
    r = subprocess.run(cmd, input=GUIDE + body, capture_output=True, text=True, encoding="utf-8",
                       timeout=JUDGE_TIMEOUT)
    if r.returncode:
        raise RuntimeError(f"claude exit {r.returncode}: {r.stderr[:300]}")
    result = json.loads(r.stdout).get("result", "")
    m = re.search(r"\{.*\}", result, re.S)
    if not m:
        raise RuntimeError(f"no JSON in the judge's answer: {result[:200]}")
    got = {str(x.get("id")): x.get("label") for x in json.loads(m.group(0)).get("labels", [])}
    return {it["id"]: got[it["id"]] for it in items if got.get(it["id"]) in ("correction", "rule", "other")}


def judged(items: list[dict], cache: pathlib.Path | None, batch: int) -> dict[str, str]:
    """Model labels for items, from the cache when there, else by batched calls (appended to the cache)."""
    have: dict[str, str] = {}
    if cache and cache.is_file():
        for l in cache.read_text("utf-8").splitlines():
            if l.strip():
                o = json.loads(l)
                if o.get("model") == MODEL:
                    have[o["id"]] = o["label"]
    todo = [it for it in items if it["id"] not in have]
    for k in range(0, len(todo), batch):
        part = todo[k:k + batch]
        for attempt in range(2):
            try:
                got = judge_batch(part)
                break
            except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as e:
                print(f"judge batch {k // batch + 1}: {e}", file=sys.stderr)
                got = {}
        have.update(got)
        if cache:
            with cache.open("a", encoding="utf-8") as f:
                for i, lab in got.items():
                    f.write(json.dumps({"id": i, "label": lab, "model": MODEL}) + "\n")
        print(f"judged {min(k + batch, len(todo))}/{len(todo)}", file=sys.stderr)
    return have


def cascade(rows: list[dict], hits: list[list[str]], labels: dict[str, str]) -> list[bool]:
    """The two-stage answer per row: sure fires yes, none no, weak and cue the judge's label (rules on a gap)."""
    out = []
    for r, h in zip(rows, hits):
        b = band(r["text"], r.get("prev", ""), h)
        if b in ("weak", "cue") and r["id"] in labels:
            out.append(labels[r["id"]] != "other")
        else:
            out.append(b in ("sure", "weak"))
    return out


def prf(pred: list[bool], gold: list[bool]) -> dict:
    tp = sum(p and g for p, g in zip(pred, gold))
    fp = sum(p and not g for p, g in zip(pred, gold))
    fn = sum(g and not p for p, g in zip(pred, gold))
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"P": round(p, 3), "R": round(r, 3), "F1": round(2 * p * r / (p + r), 3) if p + r else 0.0,
            "TP": tp, "FP": fp, "FN": fn}


def score(a) -> int:
    if not pathlib.Path(a.gold).is_file():
        print(f"no labeled set at {a.gold}: pass your own with --gold FILE (core/evals/checks/README.md)", file=sys.stderr)
        return 2
    rows = [json.loads(l) for l in pathlib.Path(a.gold).read_text("utf-8").splitlines() if l.strip()]
    for i, r in enumerate(rows):
        r["part"] = "test" if (i + 1) % 3 == 0 else "train"
    hits = detector_hits([r["text"] for r in rows])
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    parts = ("train", "test") if a.part == "all" else (a.part,)
    pick = [i for i, r in enumerate(rows) if r["part"] in parts]
    unsure = [i for i in pick if band(rows[i]["text"], rows[i].get("prev", ""), hits[i]) in ("weak", "cue")]
    send = pick if a.judge_all else unsure
    labels = judged([rows[i] for i in send], out / "judge-cache.jsonl", a.batch)
    res = {"detector": str(DETECTOR.relative_to(ROOT).as_posix()), "judge_model": MODEL, "parts": {}}
    for part in ("train", "test"):
        idx = [i for i in range(len(rows)) if rows[i]["part"] == part]
        if not any(i in pick for i in idx):
            continue
        gold = [rows[i]["label"] != "other" for i in idx]
        rules = [len(hits[i]) > 0 for i in idx]
        both = cascade([rows[i] for i in idx], [hits[i] for i in idx], labels)
        bands = {b: sum(band(rows[i]["text"], rows[i].get("prev", ""), hits[i]) == b for i in idx)
                 for b in ("sure", "weak", "cue", "none")}
        miss = sum(1 for i in idx if i in unsure and rows[i]["id"] not in labels)
        res["parts"][part] = {"lines": len(idx), "positives": sum(gold), "rules": prf(rules, gold),
                              "rules+judge": prf(both, gold), "bands": bands,
                              "to model": bands["weak"] + bands["cue"], "unjudged": miss}
        if a.judge_all:
            res["parts"][part]["judge alone"] = prf([labels.get(rows[i]["id"], "other") != "other" for i in idx], gold)
    (out / "score.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    lines = [f"Judge model: {MODEL}", "", "| part | lines | to model | unjudged | rules P/R/F1 | rules+judge P/R/F1 |",
             "| --- | --- | --- | --- | --- | --- |"]
    for part, v in res["parts"].items():
        f = lambda s: f"{s['P']:.3f} / {s['R']:.3f} / {s['F1']:.3f}"
        lines.append(f"| {part} | {v['lines']} | {v['to model']} | {v['unjudged']} | {f(v['rules'])} | {f(v['rules+judge'])} |")
    (out / "score.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    missed = sum(rows[i]["id"] not in labels for i in send)
    if missed:
        print(f"FAILED: {missed} messages sent to the judge got no answer; rules+judge uses the rules alone for them",
              file=sys.stderr)
        return 1
    return 0


def classify(a) -> int:
    h = detector_hits([a.text])[0]
    b = band(a.text, a.prev or "", h)
    label = None
    if b in ("weak", "cue"):
        label = judged([{"id": "m", "text": a.text, "prev": a.prev or ""}], None, 1).get("m")
    yes = (label != "other") if label else b in ("sure", "weak")
    print(json.dumps({"hits": h, "band": b, "judge": label, "correction": yes}))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("classify")
    c.add_argument("--text", required=True)
    c.add_argument("--prev", default="")
    s = sub.add_parser("score")
    s.add_argument("--out", required=True)
    s.add_argument("--gold", default=str(GOLD))
    s.add_argument("--part", choices=("train", "test", "all"), default="all")
    s.add_argument("--batch", type=int, default=20)
    s.add_argument("--judge-all", action="store_true")
    a = ap.parse_args(argv)
    return classify(a) if a.cmd == "classify" else score(a)


if __name__ == "__main__":
    sys.exit(main())
