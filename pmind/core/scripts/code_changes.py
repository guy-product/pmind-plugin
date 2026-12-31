#!/usr/bin/env python3
"""What changed in the product's code, and which product map lines that touches. The product-map skill
runs it; it reads git objects only, never the working tree, and never writes to the repo.

  py -3 core/scripts/code_changes.py log --repo DIR --since 2026-12-30 [--until 2026-12-30]
  py -3 core/scripts/code_changes.py log --repo DIR --from <commit>
  py -3 core/scripts/code_changes.py check knowledge/product/product-map.md --repo DIR
                                                          (python3 on Mac and Linux)

Both take --branch NAME (default: the remote's default branch, else the checked-out one), --fetch
(git fetch origin first; a failed fetch is said and the last fetched copy is read) and --json.

log: the merges on the branch in the window, oldest first (first parent only, so a merged branch is one
entry), each with its date and files, then the net files: the difference between the code before the window
and at its end, so work added and taken out again inside the window is not in it. --since and --until are
whole days on this computer's clock, both included. --from starts right after a commit, for a run that
continues the last one. No author is read or printed.

check: every [src: code, path:line, commit] tag in the file, against the branch now:
  same      the file has not changed since that commit
  touched   the file changed, the cited line is still in it (its line now is given)
  changed   the cited line is no longer in the file
  gone      the file is no longer there
  bad       the tag was never right: no such commit, file or line, or the line is blank
Reread every line that is not `same`. Exit 1 when a tag is bad, 2 when it cannot run, else 0.

Python 3.9 or later, standard library only.
"""
import argparse, datetime, json, re, subprocess, sys

TAG_RE = re.compile(r"\[src:\s*code\s*,\s*([^\s,\]]+):(\d+)(?:-(\d+))?(?:,\d+(?:-\d+)?)*\s*,\s*([0-9a-fA-F]{4,40})\b[^\]]*\]")
STATES = ("bad", "gone", "changed", "touched", "same")
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


class Stop(Exception):
    """Cannot run; the message is for the reader."""


def git(repo, *args, ok_fail=False):
    r = subprocess.run(["git", "-C", str(repo), "-c", "core.quotePath=false", *args],
                       stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode:
        if ok_fail:
            return None
        raise Stop(f"git {args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "replace")


def commit_id(repo, name):
    """The full hash of a commit, or None. A name that starts with a dash is never an option."""
    if not name or name.startswith("-"):
        return None
    out = git(repo, "rev-parse", "--verify", "--quiet", name + "^{commit}", ok_fail=True)
    return out.strip() if out else None


def resolve_branch(repo, branch, fetch):
    """(ref name, its commit, a note when the fetch failed)."""
    if git(repo, "rev-parse", "--git-dir", ok_fail=True) is None:
        raise Stop(f"not a git repo: {repo}")
    note = ""
    if fetch and git(repo, "remote").strip():
        if git(repo, "fetch", "-q", "origin", ok_fail=True) is None:
            note = "fetch failed: this reads the last fetched copy"
    if branch:
        names = [f"refs/remotes/origin/{branch}", f"refs/heads/{branch}"]
    else:
        head = git(repo, "symbolic-ref", "-q", "refs/remotes/origin/HEAD", ok_fail=True)
        names = [head.strip()] if head else []
        names += ["refs/remotes/origin/main", "refs/remotes/origin/master", "HEAD"]
    for name in names:
        cid = commit_id(repo, name)
        if cid:
            return re.sub(r"^refs/(remotes|heads)/", "", name), cid, note
    raise Stop(f"no such branch: {branch}" if branch else "the repo has no commits")


def name_status(repo, *args):
    """[{state, path, was}] of a diff, renames followed."""
    parts = git(repo, *args, "--no-ext-diff", "--no-textconv", "--name-status", "-M", "-z").split("\0")
    out, i = [], 0
    words = {"A": "added", "D": "removed", "R": "renamed", "C": "copied"}
    while i < len(parts) and parts[i].strip():
        code = parts[i].strip()[0]
        if code in "RC":
            out.append({"state": words[code], "path": parts[i + 2], "was": parts[i + 1]})
            i += 3
        else:
            out.append({"state": words.get(code, "changed"), "path": parts[i + 1]})
            i += 2
    return out


def day(text):
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise Stop(f"not a date (YYYY-MM-DD): {text}")


def window(repo, head, since=None, until=None, start=None):
    """The window as a dict: base and end commits, merges oldest first, net files."""
    spec = head
    if start:
        base = commit_id(repo, start)
        if not base:
            raise Stop(f"no such commit: {start}")
        if git(repo, "merge-base", "--is-ancestor", base, head, ok_fail=True) is None:
            raise Stop(f"{start} is not in the branch's history (rewritten?): use --since instead")
        spec = f"{base}..{head}"
    rows = []
    for line in git(repo, "log", "--first-parent", "--format=%H%x1f%ct%x1f%P%x1f%s", spec, "--").splitlines():
        cid, when, parents, subject = line.split("\x1f", 3)
        rows.append((cid, datetime.datetime.fromtimestamp(int(when)).date(), parents.split(), subject))
    first, last = day(since) if since else None, day(until) if until else None
    if first and last and last < first:
        raise Stop("--until is before --since")
    picked = [r for r in rows if (not first or r[1] >= first) and (not last or r[1] <= last)]
    merges = []
    for cid, when, parents, subject in reversed(picked):
        files = name_status(repo, "diff", parents[0] if parents else EMPTY_TREE, cid)
        merges.append({"commit": cid[:10], "date": when.isoformat(), "subject": subject, "files": files})
    if not picked:
        return {"base": None, "end": None, "merges": [], "net": []}
    base, end = (picked[-1][2] or [EMPTY_TREE])[0], picked[0][0]
    return {"base": None if base == EMPTY_TREE else base[:10], "end": end[:10], "merges": merges,
            "net": name_status(repo, "diff", base, end)}


def file_lines(repo, commit, path):
    out = git(repo, "show", f"{commit}:{path}", ok_fail=True)
    return None if out is None else out.splitlines()


def check(repo, head, text):
    """One dict per source tag: state, tag parts, the line it cites and where that line is now."""
    out, cache = [], {}

    def lines_at(commit, path):
        if (commit, path) not in cache:
            cache[(commit, path)] = file_lines(repo, commit, path)
        return cache[(commit, path)]

    for n, row in enumerate(text.splitlines(), 1):
        for m in TAG_RE.finditer(row):
            path, line, commit = m.group(1), int(m.group(2)), m.group(4)
            item = {"at": n, "path": path, "line": line, "commit": commit}
            out.append(item)
            cid = commit_id(repo, commit)
            then = lines_at(cid, path) if cid else None
            if then is None or not 1 <= line <= len(then) or not then[line - 1].strip():
                item["state"] = "bad"
                item["why"] = ("no such commit" if not cid else "no such file at that commit" if then is None
                               else "the line is blank" if 1 <= line <= len(then) else "no such line")
                continue
            now = lines_at(head, path)
            cited = item["text"] = then[line - 1].strip()
            if now is None:
                item["state"] = "gone"
            elif now == then:
                item["state"] = "same"
            else:
                hits = [i for i, t in enumerate(now, 1) if t.strip() == cited]
                item["state"] = "touched" if hits else "changed"
                if hits:
                    item["now"] = min(hits, key=lambda i: abs(i - line))
    return out


def show_files(files, limit):
    for f in files[:limit]:
        print(f"    {f['state']:<8} {f['path']}" + (f" (was {f['was']})" if f.get("was") else ""))
    if len(files) > limit:
        print(f"    +{len(files) - limit} more files (--json lists all)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("log", "check"):
        p = sub.add_parser(name)
        if name == "check":
            p.add_argument("map")
        else:
            p.add_argument("--since")
            p.add_argument("--until")
            p.add_argument("--from", dest="start")
        p.add_argument("--repo", required=True)
        p.add_argument("--branch")
        p.add_argument("--fetch", action="store_true")
        p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        if a.cmd == "log" and not (a.since or a.start):
            raise Stop("log needs --since or --from")
        branch, head, note = resolve_branch(a.repo, a.branch, a.fetch)
        top = {"branch": branch, "head": head[:10], "note": note}
        if a.cmd == "log":
            res = {**top, **window(a.repo, head, a.since, a.until, a.start)}
        else:
            try:
                with open(a.map, encoding="utf-8-sig") as f:
                    text = f.read()
            except OSError as e:
                raise Stop(f"cannot read {a.map}: {e.strerror}")
            res = {**top, "tags": check(a.repo, head, text)}
    except Stop as e:
        print(f"code_changes: {e}", file=sys.stderr)
        return 2
    bad = any(t["state"] == "bad" for t in res.get("tags", []))
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 1 if bad else 0
    print(f"{branch} at {head[:10]}" + (f" ({note})" if note else ""))
    if a.cmd == "log":
        if not res["merges"]:
            print("nothing merged in this window")
            return 0
        print(f"{len(res['merges'])} merges, {res['base'] or 'the start'}..{res['end']}")
        for m in res["merges"]:
            print(f"\n{m['date']} {m['commit']} {m['subject']}")
            show_files(m["files"], 15)
        print(f"\nnet: {len(res['net'])} files differ between the start and the end of the window")
        show_files(res["net"], 60)
        return 0
    counts = {s: sum(t["state"] == s for t in res["tags"]) for s in STATES}
    print(f"{len(res['tags'])} source tags: " + ", ".join(f"{counts[s]} {s}" for s in STATES))
    for s in STATES[:-1]:
        for t in (t for t in res["tags"] if t["state"] == s):
            extra = t.get("why") or (f"now line {t['now']}" if "now" in t else f"was: {t['text'][:100]}")
            print(f"  {s:<8} map line {t['at']}: {t['path']}:{t['line']} at {t['commit']}, {extra}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
