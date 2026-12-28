#!/usr/bin/env python3
"""Build the progress page: is the brain getting better? One local HTML file, rebuilt monthly by the
prune job (core/scripts/jobs/prompts/prune.md), or by hand any time.

  py -3 core/scripts/progress.py [build]         write the page where PERSONAL.md says (the prune job runs `build`)
  py -3 core/scripts/progress.py --out FILE      write it to FILE
  py -3 core/scripts/progress.py --stdout-json   print the numbers, write nothing

Where it goes: PERSONAL.md § Cadence settings, the `Progress page:` line, its first backticked path
(a leading ~ is the home folder). No line: <brain>/.pm-brain/progress/progress.html, which git ignores.
The page lives outside the repo: it is local output, never committed.

What it reads, all through core/scripts/scores.py (one reader of each):
- knowledge/org/scores-history.md: one row per score day (lessons, in skill, healthy, not measured,
  stress runs, holes, corrections)
- the fire logs (config fires.dir, else .pm-brain/mod-fires): the context mod's correction lines per
  week (log or on mode), and fire lines per check per month
- the rules files' `Recurred:` lines: the dates a rule broke again, per week
- the stress run logs (PERSONAL.md § Skill rules, stress rows): runs, holes found and passes per month
Weeks start on Sunday. Months covered: --months (default 3). Plain Python 3, standard library only.
"""
import argparse
import collections
import datetime as dt
import html
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import claude_config  # noqa: E402
import scores  # noqa: E402  (Brain, fire logs, Recurred dates, stress logs: one reader of each)
import startup  # noqa: E402

DEFAULT_REL = ".pm-brain/progress/progress.html"
DEFAULT_MONTHS = 3


def out_path(b: scores.Brain) -> pathlib.Path:
    v = startup.field(startup.section(b.personal_md, "Cadence settings"), "Progress page")
    m = re.search(r"`([^`]+)`", v)
    if not m:
        return b.root / DEFAULT_REL
    p = m.group(1).strip()
    if p == "~" or p.startswith(("~/", "~\\")):
        return claude_config.home_folder() / p[2:]
    q = pathlib.Path(p)
    return q if q.is_absolute() else b.root / q


def sunday(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def weeks(start: dt.date, end: dt.date) -> list[dt.date]:
    out, d = [], sunday(start)
    while d <= end:
        out.append(d)
        d += dt.timedelta(days=7)
    return out


def history(b: scores.Brain) -> list[dict]:
    rows, cols = [], None
    for line in scores.read(b.root / scores.HISTORY_REL).split("\n"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|"):
            continue
        if cells and cells[0] == "Date":
            cols = [c.lower() for c in cells]
            continue
        if cols and re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[0]):
            r = {"date": cells[0]}
            for k, v in zip(cols[1:], cells[1:]):
                r[k] = int(v) if v.isdigit() else None
            rows.append(r)
    return rows


def collect(b: scores.Brain) -> dict:
    fires, _ = scores.read_fires(b)
    wk = weeks(b.start, b.today)
    corr = collections.Counter(sunday(f["date"]) for f in fires
                               if (f["mod"], f["check"]) == scores.CORRECTION and f["answer"] in scores.CORRECTION_ANSWERS)
    rec = collections.Counter()
    for f in scores.rules_files(b):
        for line in scores.no_comments(scores.read(f)).split("\n"):
            if line.lstrip().startswith("Recurred:"):
                for d in set(scores.recurred_dates(line)):
                    when = scores.day(d)
                    if when and b.start <= when <= b.today:
                        rec[sunday(when)] += 1
    months = sorted({(f["date"].year, f["date"].month) for f in fires})
    by_check = collections.Counter((f["date"].year, f["date"].month, f"{f['mod']} {f['check']}") for f in fires)
    checks = sorted({k[2] for k in by_check}, key=lambda c: -sum(v for k, v in by_check.items() if k[2] == c))
    stress = collections.defaultdict(lambda: {"runs": 0, "holes": 0, "passes": 0})
    seen = set()
    for log in scores.stress_inputs(b)[0]:
        for line in scores.no_comments(scores.read(log)).split("\n"):
            m = scores.RUN.match(line)
            if not m or line.count("|") < 4 or line.strip() in seen:
                continue
            when = scores.day(m.group(1))
            if not when or not (b.start <= when <= b.today) or m.group(2).strip().lower() in ("applied", "counted"):
                continue
            seen.add(line.strip())
            s = stress[f"{when.year}-{when.month:02d}"]
            s["runs"] += 1
            h = scores.HOLES.search(line)
            s["holes"] += int(h.group(1)) if h else 0
            s["passes"] += 1 if re.search(r"\|\s*pass\s*(\||$)", line) else 0
    return {
        "built": b.today.isoformat(), "start": b.start.isoformat(),
        "history": history(b),
        "corrections": [{"week": w.isoformat(), "count": corr.get(w, 0)} for w in wk],
        "recurred": [{"week": w.isoformat(), "count": rec.get(w, 0)} for w in wk],
        "fires": {"months": [f"{y}-{m:02d}" for y, m in months],
                  "checks": [{"check": c, "counts": [by_check.get((y, m, c), 0) for y, m in months]} for c in checks]},
        "stress": [dict(month=k, **v) for k, v in sorted(stress.items())],
        "fire_lines": len(fires),
    }


# ---------- the page ----------

CSS = """
:root{--bg:#fff;--fg:#1a1a1a;--muted:#555;--line:#d6d6d6;--card:#f6f7f9;--accent:#1f5fbf;--accent2:#8fb3e8}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:20px/1.5 "Segoe UI",system-ui,sans-serif}
main{max-width:920px;margin:0 auto;padding:28px 24px 60px}
h1{font-size:40px;margin:0 0 12px}
details{border-top:1px solid var(--line);padding:6px 0}
summary{font-size:28px;font-weight:600;cursor:pointer;padding:12px 0}
.num{background:var(--card);border-radius:12px;padding:16px 20px;margin:10px 0;display:flex;gap:22px;align-items:baseline}
.num b{font-size:40px;color:var(--accent);min-width:220px;white-space:nowrap}
h3{font-size:22px;margin:22px 0 6px}
svg{display:block;width:100%;height:auto}
svg text{font-family:"Segoe UI",system-ui,sans-serif;fill:var(--fg)}
table{border-collapse:collapse;font-size:17px;margin:8px 0}
td,th{border-bottom:1px solid var(--line);padding:4px 10px;text-align:left}
.src{font-size:17px;color:var(--muted)}
"""

E = html.escape


def fmt(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}"


def bars(labels: list[str], values: list[int], color="var(--accent)", y_title="") -> str:
    """A vertical bar chart, one bar per label, its value on top; labels thinned to fit."""
    if not values:
        return "<p>No data yet.</p>"
    W, H, L, R, T, B = 900, 320, 60, 10, 20, 70
    top = max(values) or 1
    step = (W - L - R) / len(values)
    every = max(1, round(len(values) / 12))
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{E(y_title)}">']
    for i, (lab, v) in enumerate(zip(labels, values)):
        h = (H - T - B) * v / top
        x = L + i * step
        out.append(f'<rect x="{x + step * .15:.1f}" y="{H - B - h:.1f}" width="{step * .7:.1f}" height="{h:.1f}" fill="{color}" rx="3"/>')
        if v:
            out.append(f'<text x="{x + step / 2:.1f}" y="{H - B - h - 6:.1f}" text-anchor="middle" font-size="16">{v}</text>')
        if i % every == 0:
            out.append(f'<text x="{x + step / 2:.1f}" y="{H - B + 24}" text-anchor="middle" font-size="15" fill="#555">{E(lab)}</text>')
    out.append(f'<line x1="{L}" y1="{H - B}" x2="{W - R}" y2="{H - B}" stroke="#999"/>')
    out.append(f'<text x="{(W + L) / 2:.0f}" y="{H - 12}" text-anchor="middle" font-size="16" fill="#555">{E(y_title)}</text>')
    out.append("</svg>")
    return "".join(out)


def table_html(head: list[str], rows: list[list]) -> str:
    th = "".join(f"<th>{E(str(h))}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{E('' if c is None else str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><tr>{th}</tr>{tr}</table>"


def page(d: dict) -> str:
    h = d["history"]
    nums = []
    if h:
        a, z = h[0], h[-1]
        for key, what in (("in skill", "Lessons written into skills"), ("healthy", "Brain items scored healthy"),
                          ("not measured", "Brain items not measured yet")):
            if a.get(key) is not None and z.get(key) is not None:
                nums.append(f'<div class="num"><b>{a[key]} &rarr; {z[key]}</b><span>{what}, {fmt(a["date"])} vs {fmt(z["date"])}</span></div>')
    c = d["corrections"]
    if len(c) >= 2:
        last4, prev4 = sum(w["count"] for w in c[-4:]), sum(w["count"] for w in c[-8:-4])
        nums.append(f'<div class="num"><b>{prev4} &rarr; {last4}</b><span>Your corrections the context mod logged, the 4 weeks before vs the last 4</span></div>')
    wk = lambda rows: [fmt(w["week"]) for w in rows]
    fm = d["fires"]
    stress = d["stress"]
    parts = [
        "<!DOCTYPE html>", '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>Is the brain getting better?</title><style>{CSS}</style></head><body><main>",
        "<h1>Is the brain getting better?</h1>",
        "<details open><summary>The numbers</summary>", ("" if h else "<p>No score rows yet.</p>") + "".join(nums), "</details>",
        "<details><summary>Corrections over time</summary>",
        "<h3>Your corrections, by week</h3>",
        bars(wk(c), [w["count"] for w in c], y_title="Week starting (Sunday)"),
        "<h3>Rules broken again (Recurred dates), by week</h3>",
        bars(wk(d["recurred"]), [w["count"] for w in d["recurred"]], y_title="Week starting (Sunday)"),
        "</details>",
        "<details><summary>What the brain learned</summary>",
        "<h3>Lessons written into skills, by score date</h3>",
        bars([fmt(r["date"]) for r in h], [r.get("in skill") or 0 for r in h], y_title="Score date"),
        table_html(["Date", "Lessons", "In skill", "Healthy", "Not measured", "Corrections (7 days)"],
                   [[r["date"], r.get("lessons"), r.get("in skill"), r.get("healthy"), r.get("not measured"), r.get("corrections")] for r in h]),
        "</details>",
        "<details><summary>Stress runs</summary>",
        table_html(["Month", "Runs", "Holes found", "Passes"], [[s["month"], s["runs"], s["holes"], s["passes"]] for s in stress])
        if stress else "<p>No stress runs in these months.</p>",
        "</details>",
        "<details><summary>Checks that fired</summary>",
        table_html(["Check", *fm["months"]], [[r["check"], *r["counts"]] for r in fm["checks"]]) if fm["checks"] else "<p>No fire lines.</p>",
        "</details>",
        '<details class="src"><summary>Where the numbers come from</summary>',
        f"<p>Built {E(d['built'])} by <code>core/scripts/progress.py</code>, from {E(d['start'])}. "
        "Score rows: <code>knowledge/org/scores-history.md</code> (written by <code>scores.py score</code>). "
        "Corrections: the context mod's <i>correction</i> fire lines, log or on mode. "
        "Recurred: every date on a <i>Recurred:</i> line in the rules files. "
        "Stress: the run logs PERSONAL.md § Skill rules names, \"holes open N\" read as N. "
        f"Checks: {d['fire_lines']} fire lines in the fire logs. Weeks start on Sunday.</p>",
        "</details></main></body></html>",
    ]
    return "\n".join(parts) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="progress.py", description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", choices=["build"], default="build")
    ap.add_argument("--brain", default=str(HERE.parents[1]))
    ap.add_argument("--out")
    ap.add_argument("--months", type=int, default=DEFAULT_MONTHS)
    ap.add_argument("--today")
    ap.add_argument("--claude-dir")
    ap.add_argument("--stdout-json", action="store_true")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    brain = pathlib.Path(a.brain).expanduser().resolve()
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    cdir = pathlib.Path(a.claude_dir).expanduser() if a.claude_dir else claude_config.claude_dir()
    b = scores.Brain(brain, today, max(1, a.months), cdir)
    d = collect(b)
    if a.stdout_json:
        print(json.dumps(d, indent=1, ensure_ascii=False))
        return 0
    out = pathlib.Path(a.out).expanduser() if a.out else out_path(b)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page(d))
    print(f"progress page: {out.as_posix()}")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
