#!/usr/bin/env python3
"""Correction pairs: the output the assistant gave, the owner's correction, and what they actually changed.

Usage:
  correction_pairs.py sessions --out FILE [--projects DIR ...] [--brain DIR] [--since YYYY-MM-DD] [--gold FILE]
  correction_pairs.py git      --out FILE --repo DIR [--repo DIR ...] [--since YYYY-MM-DD] [--window DAYS]
  correction_pairs.py disk     --out FILE [--projects DIR ...] [--exclude FILE] [--ext .md .txt ...]
  correction_pairs.py stats    FILE [FILE ...]

sessions reads Claude Code transcripts (<projects dir>/*.jsonl) with corrections.py's reader rules: only the
owner's typed messages count, and a session the exclude list matches (company and local leak-terms,
local/corrections-exclude.txt) is left out whole. An owner message is a correction when corrections.py
classify() says so, or when the gold file (core/evals/checks/corrections.gold.jsonl, hand labels) labels
that session and time "correction". Each pair (one JSON line) holds:
  id, source "session", project, session, ts, skill (the skill or command running), cue (why it counts),
  area (writing, or the skill area: prep, review, tickets, brief, notes, reply, other; see AREA),
  output (the assistant text the owner answered, up to OUT_MAX chars), correction (their words),
  rewrite (their own version when they pasted one back: a long message whose words overlap the output),
  next_output (the assistant text after the correction: the redo), next_files (files the redo wrote or
  edited: path, and content or old/new strings), accepted (the owner's next message is not another
  correction), next_owner (that message, first 300 chars).

git reads each repo with corrections.edit_rows (an owner commit, no Claude trailer, that changes a file an
assistant commit changed at most --window days before): source "git", repo, file, the two commits, before
(the lines they removed) and after (the lines they added), area by the file path.

disk finds the owner's hand edits of files the assistant wrote: every Write and Edit call in the transcripts
(sidechains and excluded sessions too, so a later agent write is not taken for theirs), replayed in time order per
path; a text file whose content on disk now differs from the assistant's last version, with no later assistant
write, is an edit record: source "disk", path, last assistant write time and session, before (the assistant's
version) and after (the file now), and their changed lines. A file whose Edit replay broke (the old string was
not found) is skipped and counted. A file whose path or text matches --exclude (default local/corrections-exclude.txt,
the owner's private-session terms) is left out and counted.

The output holds private text: write it outside git (the round's output folder). stats counts pairs per
source, area and skill.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import difflib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import corrections as C  # noqa: E402

EXCLUDE = HERE.parents[1] / "local" / "corrections-exclude.txt"
OUT_MAX = 8000
FILE_MAX = 6000
REWRITE_MIN = 200          # chars an owner message needs before it can be a pasted rewrite
REWRITE_OVERLAP = 0.35     # share of its words that must sit in the output it answers

WRITING = re.compile(
    r"\b(shorter|short|long|longer|tight|tighten|tighter|wordy|verbose|slop|deslop|de-slop|ai (?:voice|tone|sound)|"
    r"sounds?|tone|voice|em ?dash|dashes|phras\w*|wording|words?|rewrite|reword|simpler|plain|jargon|sentence|"
    r"bullets?|title|trim|dense|human|robotic|robot|linkedin|post|wrote|writing|language|english|fluff|"
    r"filler|cut|less text|too much text|summar\w*|headline|subtitle|caps|bold|emoji|formal|casual|mannerism)\b", re.I)
AREA = [
    ("prep", re.compile(r"\b(prep|interview|1:1|one on one|agenda|meeting)\b", re.I)),
    ("review", re.compile(r"\b(review|feedback on)\b", re.I)),
    ("tickets", re.compile(r"\b(ticket|tickets|jira|linear|issue)\b", re.I)),
    ("brief", re.compile(r"\b(brief|morning|digest)\b", re.I)),
    ("notes", re.compile(r"\b(notes?|note-taking|transcript)\b", re.I)),
    ("outreach", re.compile(r"\b(outreach|cover letter|recruiter|linkedin message|cv|resume)\b", re.I)),
    ("reply", re.compile(r"\b(reply|replies|answer|respond|response|message)\b", re.I)),
]
SKILL_AREA = {"deslop": "writing", "deslop-auto": "writing", "prep": "prep", "review": "review", "tickets": "tickets",
              "brief": "brief", "notes": "notes", "handoff": "handoff", "save": "save", "ingest": "ingest",
              "slack-post": "writing", "release-notes": "writing", "deck": "deck", "prototype": "prototype"}
PATH_AREA = [("writing", re.compile(r"(drafts?/|posts?/|outreach|linkedin|cv|resume|cover|story-bank|answer)", re.I)),
             ("prep", re.compile(r"prep|interview|agenda", re.I)), ("notes", re.compile(r"notes", re.I)),
             ("rules", re.compile(r"rules/|PERSONAL\.md|AGENTS\.md|SKILL\.md|commands/", re.I))]


def area_of(skill, correction, output):
    if skill and skill.split(":")[-1] in SKILL_AREA:
        return SKILL_AREA[skill.split(":")[-1]]
    if WRITING.search(correction):
        return "writing"
    for name, rx in AREA:
        if rx.search(correction) or (skill and rx.search(skill)):
            return name
    return "other"


def word_set(text):
    return set(re.findall(r"[a-z]{3,}", text.lower()))


def is_rewrite(owner_raw, output):
    if len(owner_raw) < REWRITE_MIN or not output:
        return False
    w = word_set(owner_raw)
    return bool(w) and len(w & word_set(output)) / len(w) >= REWRITE_OVERLAP


def refused_calls(path):
    """The ids of the tool calls that failed or were declined: what they would have written is in no file."""
    out = set()
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if '"is_error"' not in line:
                continue
            try:
                m = json.loads(line).get("message")
            except (ValueError, AttributeError):
                continue
            content = m.get("content") if isinstance(m, dict) else None
            out |= {c.get("tool_use_id") for c in content if isinstance(c, dict) and c.get("is_error")} \
                if isinstance(content, list) else set()
    return out - {None}


def tool_files(content, refused=()):
    out = []
    for c in content if isinstance(content, list) else []:
        if not isinstance(c, dict) or c.get("type") != "tool_use" or c.get("id") in refused:
            continue
        name, inp = c.get("name"), c.get("input") or {}
        if name == "Write":
            out.append({"tool": "Write", "path": inp.get("file_path", ""), "content": str(inp.get("content", ""))[:FILE_MAX]})
        elif name == "Edit":
            out.append({"tool": "Edit", "path": inp.get("file_path", ""), "old": str(inp.get("old_string", ""))[:FILE_MAX],
                        "new": str(inp.get("new_string", ""))[:FILE_MAX]})
    return out


def read_turns(path):
    """The session as turns: [{owner, owner_raw, ts, skill, output, files}], output being the assistant text
    and file writes after that owner message, up to the next owner message. Turn 0 has owner None."""
    turns = [{"owner": None, "owner_raw": "", "ts": "", "skill": None, "output": [], "files": []}]
    skill, blob = None, []
    try:
        refused = refused_calls(path)
        fh = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return [], ""
    with fh:
        for line in fh:
            if '"user"' not in line and '"assistant"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            m = d.get("message") if isinstance(d.get("message"), dict) else {}
            content = m.get("content")
            if d.get("type") == "assistant" and not d.get("isSidechain"):
                for c in content if isinstance(content, list) else []:
                    if isinstance(c, dict) and c.get("type") == "text":
                        turns[-1]["output"].append(c.get("text") or "")
                        blob.append(c.get("text") or "")
                    elif isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Skill":
                        s = (c.get("input") or {}).get("skill")
                        if s:
                            skill = str(s).split(":")[-1]
                turns[-1]["files"].extend(tool_files(content, refused))
                continue
            if d.get("type") != "user":
                continue
            text = C.msg_text(content)
            sm = C.SKILL_DIR_RE.search(text or "")
            if sm:
                skill = sm.group(1)
            if not C.is_owner(d, text):
                continue
            cm = C.COMMAND_RE.search(text)
            if cm:
                skill = cm.group(1).split(":")[-1]
                am = C.ARGS_RE.search(text)
                text = am.group(1) if am else ""
            words = C.clean_owner(text)
            blob.append(text)
            if not words:
                continue
            turns.append({"owner": words, "owner_raw": text.strip(), "ts": d.get("timestamp") or "", "skill": skill,
                          "output": [], "files": []})
    return turns, "\n".join(blob)


def load_gold(path):
    gold = {}
    if path and pathlib.Path(path).is_file():
        for ln in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            gold[(r.get("session"), r.get("ts"))] = r.get("label")
    return gold


def session_pairs(path, gold, since="", project=""):
    turns, blob = read_turns(path)
    return pairs_from_turns(turns, gold, path.stem, since, project), blob


def pairs_from_turns(turns, gold, session, since="", project=""):
    pairs = []
    for i in range(1, len(turns)):
        t = turns[i]
        prev = "\n".join(turns[i - 1]["output"]).strip()
        if since and t["ts"][:10] < since:
            continue
        label, cue = C.classify(t["owner"], prev)
        g = gold.get((session, t["ts"]))
        if g:
            label, cue = g, ("gold: " + cue) if g == "correction" else cue
        if label != "correction" or not prev:
            continue
        nxt = turns[i + 1]["owner"] if i + 1 < len(turns) else None
        accepted = nxt is not None and C.classify(nxt, "\n".join(t["output"]))[0] != "correction"
        pairs.append({
            "id": f"s-{session[:8]}-{i}", "source": "session", "project": project, "session": session, "ts": t["ts"],
            "skill": t["skill"], "cue": cue, "area": area_of(t["skill"], t["owner"], prev),
            "output": prev[:OUT_MAX], "correction": t["owner"],
            "rewrite": t["owner_raw"][:OUT_MAX] if is_rewrite(t["owner_raw"], prev) else "",
            "next_output": "\n".join(t["output"]).strip()[:OUT_MAX], "next_files": t["files"][:6],
            "accepted": accepted, "next_owner": (nxt or "")[:300],
        })
    return pairs


def cmd_sessions(a):
    brain = pathlib.Path(a.brain)
    terms = C.exclude_terms(brain)
    gold = load_gold(a.gold)
    out, stats = [], collections.Counter()
    for proj in a.projects:
        for f in sorted(pathlib.Path(proj).glob("*.jsonl")):
            pairs, blob = session_pairs(f, gold, a.since, pathlib.Path(proj).name)
            stats["sessions"] += 1
            if any(t.search(blob) for t in terms):
                stats["excluded"] += 1
                continue
            out.extend(pairs)
    write(a.out, out)
    stats["pairs"] = len(out)
    print(json.dumps(dict(stats)), file=sys.stderr)
    return 0


def cmd_git(a):
    out, stats = [], collections.Counter()
    for repo in a.repo:
        rows, st = C.edit_rows(a.since, pathlib.Path(repo), window=a.window)
        stats[pathlib.Path(repo).name] = len(rows)
        for r in rows:
            area = next((n for n, rx in PATH_AREA if rx.search(r["file"])), "other")
            out.append({**r, "id": f"g-{pathlib.Path(repo).name}-{r['id']}", "source": "git", "repo": str(repo),
                        "area": area})
    write(a.out, out)
    print(json.dumps(dict(stats)), file=sys.stderr)
    return 0


def file_events(path):
    """(ts, file path, op) for every Write and Edit call in one transcript that did not fail and was not declined;
    op is ("w", content) or ("e", old, new, all)."""
    out = []
    try:
        refused = refused_calls(path)
        fh = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return out
    with fh:
        for line in fh:
            if '"tool_use"' not in line or ('"Write"' not in line and '"Edit"' not in line):
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            m = d.get("message") if isinstance(d.get("message"), dict) else {}
            for c in m.get("content") if isinstance(m.get("content"), list) else []:
                if not isinstance(c, dict) or c.get("type") != "tool_use" or c.get("id") in refused:
                    continue
                inp = c.get("input") or {}
                fp = inp.get("file_path")
                if not fp:
                    continue
                if c.get("name") == "Write":
                    out.append((d.get("timestamp") or "", fp, ("w", str(inp.get("content", "")))))
                elif c.get("name") == "Edit":
                    out.append((d.get("timestamp") or "", fp, ("e", str(inp.get("old_string", "")),
                                                               str(inp.get("new_string", "")), bool(inp.get("replace_all")))))
    return out


def norm_path(p):
    return str(pathlib.Path(p)).replace("\\", "/").lower()


def replay(events):
    """The assistant's last version of a file from its Write and Edit calls in time order, or None when an Edit's
    old string is missing (the file was changed between calls, or the replay started mid-file)."""
    text = None
    for _, _, op in events:
        if op[0] == "w":
            text = op[1]
        elif text is not None:
            if op[1] not in text:
                return None
            text = text.replace(op[1], op[2]) if op[3] else text.replace(op[1], op[2], 1)
    return text


def disk_rows(projects, terms, exts):
    """terms match a file's path or its text now: such a file is private and left out (counted)."""
    by_path, stats = collections.defaultdict(list), collections.Counter()
    for proj in projects:
        for f in sorted(pathlib.Path(proj).rglob("*.jsonl")):   # subagent transcripts sit in subfolders
            for ts, fp, op in file_events(f):
                by_path[norm_path(fp)].append((ts, fp, op, f.stem))
    rows = []
    for key, evs in by_path.items():
        if not key.endswith(tuple(exts)):
            continue
        stats["files"] += 1
        evs.sort(key=lambda e: e[0])
        p = pathlib.Path(evs[-1][1])
        try:
            now = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            stats["gone"] += 1
            continue
        if any(t.search(str(p)) or t.search(now) for t in terms):
            stats["private"] += 1
            continue
        mine = replay([(e[0], e[1], e[2]) for e in evs])
        if mine is None:
            stats["replay_broken"] += 1
            continue
        if mine.replace("\r\n", "\n").split() == now.replace("\r\n", "\n").split():
            stats["same"] += 1
            continue
        a, b = mine.splitlines(), now.splitlines()
        removed, added = [], []
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag != "equal":
                removed += a[i1:i2]
                added += b[j1:j2]
        stats["edited"] += 1
        rows.append({"id": f"d-{len(rows) + 1}", "source": "disk", "path": str(p), "last_write": evs[-1][0],
                     "session": evs[-1][3], "area": next((n for n, rx in PATH_AREA if rx.search(str(p))), "other"),
                     "removed": "\n".join(removed)[:FILE_MAX], "added": "\n".join(added)[:FILE_MAX],
                     "before": mine[:OUT_MAX], "after": now[:OUT_MAX]})
    return rows, stats


def cmd_disk(a):
    terms = []
    exclude = pathlib.Path(a.exclude) if a.exclude else None
    if exclude and not exclude.is_file():
        if exclude != EXCLUDE:
            print(f"no exclude file {exclude}", file=sys.stderr)
            return 2
        exclude = None   # the default list is optional, as in corrections.py
    for ln in exclude.read_text(encoding="utf-8-sig").splitlines() if exclude else []:
        ln = ln.strip()
        if ln and not ln.startswith("#") and C.term_regex(ln, whole=False):
            terms.append(C.term_regex(ln, whole=False))
    rows, stats = disk_rows(a.projects, terms, a.ext)
    write(a.out, rows)
    print(json.dumps(dict(stats)), file=sys.stderr)
    return 0


def write(path, rows):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def cmd_stats(a):
    rows = []
    for f in a.files:
        rows += [json.loads(x) for x in pathlib.Path(f).read_text(encoding="utf-8").splitlines() if x.strip()]
    for key in ("source", "area", "skill"):
        print(key, dict(collections.Counter(str(r.get(key)) for r in rows).most_common()))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sessions")
    s.add_argument("--out", required=True)
    s.add_argument("--projects", nargs="+", default=[str(p) for p in C.default_projects(HERE.parents[1])])
    s.add_argument("--brain", default=str(HERE.parents[1]))
    s.add_argument("--since", default="")
    s.add_argument("--gold", default=str(HERE.parents[1] / "core" / "evals" / "checks" / "corrections.gold.jsonl"))
    g = sub.add_parser("git")
    g.add_argument("--out", required=True)
    g.add_argument("--repo", nargs="+", action="extend", required=True)
    g.add_argument("--since", default="2026-10-01")
    g.add_argument("--window", type=int, default=30)
    k = sub.add_parser("disk")
    k.add_argument("--out", required=True)
    k.add_argument("--projects", nargs="+", default=[str(p) for p in C.default_projects(HERE.parents[1])])
    k.add_argument("--ext", nargs="+", default=[".md", ".txt"])
    k.add_argument("--exclude", default=str(EXCLUDE),
                   help="terms file (corrections-exclude.txt format) whose hits in a path or its text make it private")
    t = sub.add_parser("stats")
    t.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    return {"sessions": cmd_sessions, "git": cmd_git, "disk": cmd_disk, "stats": cmd_stats}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
