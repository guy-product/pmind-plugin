#!/usr/bin/env python3
"""What each hook costs per turn: characters of context hooks injected, read from Claude Code transcripts.

Usage:
  hook-cost.py                       last 20 sessions, every project
  hook-cost.py --sessions 50         last 50 sessions
  hook-cost.py --project brain       only project folders whose name contains "brain"
  hook-cost.py --by event            group by hook event only (SessionStart, UserPromptSubmit, ...)
  hook-cost.py --top 10 --csv        first 10 rows, as CSV
  hook-cost.py --projects-dir DIR    transcripts somewhere other than ~/.claude/projects (CLAUDE_CONFIG_DIR/projects when set)

Reads both transcript shapes: hook_additional_context and hook_blocking_error attachments, the
Stop summary's hookAdditionalContext, and hook_success attachments (newer Claude Code), whose
"content" is the plain stdout a SessionStart or UserPromptSubmit hook adds to context.

Prints counts only, never transcript text. Python 3, standard library only. See docs/hook-cost.md.
"""
import argparse, collections, csv, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import claude_config  # noqa: E402

# Events whose plain stdout Claude Code adds to the model's context; other events' stdout is not.
STDOUT_EVENTS = {"SessionStart", "UserPromptSubmit"}

# The label a hook puts at the start of its text: "FAN-OUT GATE (...)", "rules-loader: ...".
LABEL_RE = re.compile(r"^\s*(?:<[^>]{1,60}>\s*)?\[?([A-Za-z][A-Za-z0-9 _./-]{1,40}?)\]?\s*[:(\n]")


def label_of(text):
    m = LABEL_RE.match(text or "")
    if not m:
        return "(no label)"
    label = m.group(1).strip()
    # A label is a tag, not a sentence: more than 4 words means the hook has no tag.
    return label if len(label.split()) <= 4 else "(no label)"


def is_prompt(rec):
    """A turn the person started: a user record with text, not a tool result or a meta line."""
    if rec.get("type") != "user" or rec.get("isMeta") or rec.get("isCompactSummary"):
        return False
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, str):
        return bool(content.strip())
    if isinstance(content, list):
        kinds = {c.get("type") for c in content if isinstance(c, dict)}
        return "text" in kinds and "tool_result" not in kinds
    return False


def injections(rec):
    """Yield (event, text, kind) for each piece of hook text this record carries."""
    a = rec.get("attachment")
    if rec.get("type") == "attachment" and isinstance(a, dict):
        event = str(a.get("hookEvent") or a.get("hookName") or "?").split(":")[0]
        if a.get("type") == "hook_additional_context":
            content = a.get("content")
            for t in (content if isinstance(content, list) else [content]):
                if isinstance(t, str) and t:
                    yield event, t, "context"
        elif a.get("type") == "hook_success" and event in STDOUT_EVENTS:
            text = a.get("content")
            if not isinstance(text, str):
                text = a.get("stdout")
            # JSON stdout carries its context in hookSpecificOutput, which Claude Code records
            # again as a hook_additional_context attachment; count that one, not the JSON.
            if isinstance(text, str) and text.strip() and not text.lstrip().startswith("{"):
                yield event, text, "context"
        elif a.get("type") == "hook_blocking_error":
            err = a.get("blockingError")
            text = err.get("blockingError") if isinstance(err, dict) else err
            if isinstance(text, str) and text:
                yield event, text, "block"
    if rec.get("type") == "system" and rec.get("subtype") == "stop_hook_summary":
        for t in rec.get("hookAdditionalContext") or []:
            if isinstance(t, str) and t:
                yield "Stop", t, "context"


def sessions(projects_dir, project_filter, n):
    files = [f for f in projects_dir.glob("*/*.jsonl")
             if not project_filter or project_filter.lower() in f.parent.name.lower()]
    files.sort(key=lambda f: f.stat().st_mtime)
    return files[-n:]


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Characters of context each hook injected, per prompt and per session.")
    ap.add_argument("--sessions", type=int, default=20)
    ap.add_argument("--projects-dir", default=str(claude_config.claude_dir() / "projects"))
    ap.add_argument("--project", default="", help="only project folders whose name contains this")
    ap.add_argument("--by", choices=["source", "event"], default="source")
    ap.add_argument("--top", type=int, default=0, help="print only the first N rows")
    ap.add_argument("--csv", action="store_true")
    a = ap.parse_args(argv)

    pdir = pathlib.Path(a.projects_dir).expanduser()
    if not pdir.is_dir():
        print(f"hook-cost: no transcripts folder at {pdir}", file=sys.stderr)
        return 1
    files = sessions(pdir, a.project, a.sessions)
    if not files:
        print("hook-cost: no sessions found", file=sys.stderr)
        return 1

    prompts = 0
    chars = collections.Counter()
    count = collections.Counter()
    seen_in = collections.defaultdict(set)
    bad_lines = 0
    for f in files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    bad_lines += 1
                    continue
                if not isinstance(rec, dict):
                    continue
                if is_prompt(rec):
                    prompts += 1
                for event, text, kind in injections(rec):
                    key = (event, kind) if a.by == "event" else (event, kind, label_of(text))
                    chars[key] += len(text)
                    count[key] += 1
                    seen_in[key].add(f.name)

    n_sess = len(files)
    rows = []
    for key, total in chars.most_common():
        event, kind = key[0], key[1]
        source = key[2] if a.by == "source" else "*"
        rows.append({
            "source": source, "event": event, "kind": kind,
            "injections": count[key], "chars": total,
            "chars_per_prompt": round(total / prompts) if prompts else 0,
            "chars_per_session": round(total / n_sess),
            "sessions_hit": len(seen_in[key]),
        })
    if a.top:
        rows = rows[:a.top]

    total = sum(chars.values())
    if a.csv:
        w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]) if rows else ["source"],
                           lineterminator="\n")  # stdout adds the \r on Windows
        w.writeheader()
        w.writerows(rows)
        return 0
    print(f"{n_sess} sessions, {prompts} prompts, {sum(count.values())} injections, {total:,} chars "
          f"(~{total // 4:,} tokens at 4 chars a token)"
          + (f", {bad_lines} unreadable lines" if bad_lines else ""))
    print(f"per prompt {round(total / prompts) if prompts else 0:,} chars; per session {round(total / n_sess):,} chars")
    print()
    hdr = f"{'source':<30} {'event':<18} {'kind':<7} {'count':>6} {'chars':>10} {'/prompt':>8} {'/session':>9} {'sessions':>8}"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r['source'][:30]:<30} {r['event'][:18]:<18} {r['kind']:<7} {r['injections']:>6} "
              f"{r['chars']:>10,} {r['chars_per_prompt']:>8,} {r['chars_per_session']:>9,} {r['sessions_hit']:>8}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
