#!/usr/bin/env python3
"""Build the done log from git: one section per week, grouped by repo, one row per commit subject.

The done log (knowledge/org/done-log.md) is built by this script when PERSONAL.md § Cadence
settings sets "Done log: built by a script"; /load runs it weekly. Git only: no ticket tool.

Repos: the brain itself, plus every git repo named in local/folders.md, either the listed
path itself or, for a listed folder, its direct subfolders that are git repos. Missing paths
are skipped, and so is a line whose name or description holds the "Done log skip word" of
PERSONAL.md § Cadence settings (or --skip), such as a folder kept out of the log.

Window: the last full 7-day week by default, starting on the first day of PERSONAL.md § Cadence
settings "Work week" (Monday when unset), built on that day for the week just ended, so work
on the days off counts too. --since and --until take YYYY-MM-DD or Nd (N days before today).
Rerunning a week replaces its section.

Rows hold the commit date, the subject line, the repo and a short sha. Never bodies, never
author names or emails: an email-shaped token in a subject is written as <email>.

Usage:
  py -3 core/scripts/build-done-log.py                 # last full week, writes the log
  py -3 core/scripts/build-done-log.py --dry-run       # prints the section, writes nothing
  py -3 core/scripts/build-done-log.py --since 2026-11-30 --until 2026-12-04
  py -3 core/scripts/build-done-log.py --since 7d
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
from pathlib import Path

BRAIN = Path(__file__).resolve().parents[2]
LOG_REL = Path("knowledge/org/done-log.md")

# Commit subjects that are upkeep, not work. PERSONAL.md "Automatic commit subjects" adds to these.
NOISE = [
    r"^Merge\b",
    r"^Done log:",
    r"^(wip|WIP)\b",
]

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
HEADING = re.compile(r"^## Week (\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})\s*$")
TABLE_HEAD = "| Date | Outcome | Type | State | Evidence |"
TABLE_SEP = "| --- | --- | --- | --- | --- |"


DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def last_full_week(today: dt.date, start: int = 0) -> tuple[dt.date, dt.date]:
    """The last 7-day week starting on weekday `start` (0 Monday .. 6 Sunday) that ends before today."""
    last = (start - 1) % 7
    back = (today.weekday() - last) % 7 or 7
    end = today - dt.timedelta(days=back)
    return end - dt.timedelta(days=6), end


# The person layer, as make_config.py Layers finds it: --person, else person/ when it exists, else personal/.
PERSON: str | None = None


def personal_file(brain: Path) -> Path:
    """PERSONAL.md of the person layer (make_config.py Layers)."""
    person = PERSON or ("person" if (brain / "person").is_dir() else "personal")
    return brain / person / "PERSONAL.md"


def personal_row(brain: Path, label: str) -> str | None:
    """The value of a "- <label>: <value>" row in the person layer's PERSONAL.md; None when unset."""
    f = personal_file(brain)
    if not f.is_file():
        return None
    for line in f.read_text(encoding="utf-8").splitlines():
        m = re.match(rf"^- {re.escape(label)}:\s*(.*)$", line.strip(), re.I)
        if m:
            v = m.group(1).strip().strip("`").strip()
            return None if not v or v.startswith("<") or v.lower() == "none" else v
    return None


def week_start(brain: Path) -> int:
    """First day of PERSONAL.md "Work week" (e.g. "Sunday to Thursday"); Monday when unset."""
    v = (personal_row(brain, "Work week") or "").lower()
    for i, d in enumerate(DAYS):
        if v.startswith(d) or v.startswith(d[:3]):
            return i
    return 0


def parse_day(text: str, today: dt.date) -> dt.date:
    m = re.fullmatch(r"(\d+)d", text.strip())
    if m:
        return today - dt.timedelta(days=int(m.group(1)))
    return dt.date.fromisoformat(text.strip())


def is_repo(p: Path) -> bool:
    return (p / ".git").exists()


def repos_from_folders(folders: Path, skip: str | None = None) -> list[Path]:
    """Git repos named in local/folders.md: the path itself, or its direct child repos.
    A line whose name or description holds `skip` (case-blind) is left out."""
    out: list[Path] = []
    if not folders.is_file():
        return out
    for line in folders.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^- ([\w-]+): (.+?)(?: \| (.*))?$", line.strip())
        if not m:
            continue
        name, raw, desc = m.group(1), m.group(2).strip(), (m.group(3) or "")
        if skip and skip.lower() in f"{name} {desc}".lower():
            continue
        p = Path(raw.replace("\\", "/"))
        if not p.is_dir():
            continue
        if is_repo(p):
            out.append(p)
            continue
        try:
            kids = sorted(c for c in p.iterdir() if c.is_dir() and is_repo(c))
        except OSError:
            continue
        out.extend(kids)
    return out


def personal_noise(brain: Path) -> list[str]:
    """The backticked patterns of PERSONAL.md's "Automatic commit subjects" row; none for an unset
    row (a <...> placeholder or none), like make_config's commits.skip."""
    f = personal_file(brain)
    if not f.is_file() or personal_row(brain, "Automatic commit subjects") is None:
        return []
    for line in f.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^- Automatic commit subjects:\s*(.*)$", line.strip(), re.I)
        if m:
            return re.findall(r"`([^`]+)`", m.group(1))
    return []


def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""


def commits(repo: Path, since: dt.date, until: dt.date, authors: list[str]) -> list[tuple[str, str, str]]:
    """(date, short sha, subject) for each non-merge commit in the window, oldest first.

    The window is checked here, not with git's --since: git stops walking at the first commit
    older than --since, so a rebased or back-dated commit would hide newer ones behind it."""
    args = ["log", "--exclude=refs/stash", "--all", "--no-merges", "--date-order", "--reverse", "--date=short",
            "--format=%cd%x09%h%x09%an%x09%ae%x09%s"]
    lo, hi = since.isoformat(), until.isoformat()
    rows = []
    for line in git(repo, *args).splitlines():
        parts = line.split("\t", 4)
        if len(parts) != 5 or not lo <= parts[0] <= hi:
            continue
        # The whole name or email, not git's --author: that is a pattern, so "Dan" also matches "Dana".
        if authors and parts[2] not in authors and parts[3] not in authors:
            continue
        rows.append((parts[0], parts[1], parts[4]))
    rows.sort(key=lambda r: r[0])
    return rows


def clean(subject: str) -> str:
    return EMAIL.sub("<email>", subject).replace("|", "\\|").strip()


def repo_authors(repo: Path, base: list[str]) -> list[str]:
    """The base names plus the git user.name this repo commits as, so each identity the owner
    uses in its own repo counts (one repo may sign as a different account than the brain)."""
    name = git(repo, "config", "user.name").strip()
    return base + [name] if name and name not in base else base


def build_section(since: dt.date, until: dt.date, repos: list[Path], authors: list[str] | None,
                  noise: list[str], base: list[str] | None = None) -> tuple[str, int]:
    """authors None: per repo, the base names plus that repo's own user.name."""
    pats = [re.compile(p) for p in noise]
    seen_sha: set[str] = set()
    seen_subject: set[str] = set()
    blocks: list[str] = []
    total = 0
    for repo in repos:
        rows = []
        who = authors if authors is not None else repo_authors(repo, base or [])
        for date, sha, subject in commits(repo, since, until, who):
            if sha in seen_sha or subject in seen_subject or any(p.search(subject) for p in pats):
                continue
            seen_sha.add(sha)
            seen_subject.add(subject)
            rows.append(f"| {date} | {clean(subject)} | commit | Done | {repo.name}@{sha} |")
        if rows:
            blocks.append("\n".join([f"### {repo.name}", "", TABLE_HEAD, TABLE_SEP, *rows]))
            total += len(rows)
    head = f"## Week {since.isoformat()} to {until.isoformat()}"
    body = "\n\n".join(blocks) if blocks else "No commits."
    return f"{head}\n\n{body}\n", total


def merge(text: str, section: str) -> str:
    """Put the section in the log: replace the same week, else add it; weeks newest first.
    A week ends at any "## " heading: a section the owner wrote there is kept.

    The preamble is everything before the first week heading; an empty table at its end
    (header and separator, no rows) is dropped, since rows now live in the week sections."""
    lines = text.splitlines()
    first = next((i for i, l in enumerate(lines) if HEADING.match(l)), len(lines))
    pre = lines[:first]
    while pre and not pre[-1].strip():
        pre.pop()
    if len(pre) >= 2 and pre[-2].strip() == TABLE_HEAD and pre[-1].strip() == TABLE_SEP:
        pre = pre[:-2]
        while pre and not pre[-1].strip():
            pre.pop()
    sections: dict[str, list[str]] = {}
    own: dict[str, list[str]] = {}  # the owner's own "## " sections, kept after the week they follow
    cur, buf = None, []
    for l in lines[first:]:
        m = HEADING.match(l)
        if m:
            cur = m.group(1) + m.group(2)
            buf = sections[cur] = [l]
            own.setdefault(cur, [])
        else:
            if l.startswith("## "):
                buf = own[cur]
            buf.append(l)
    m = HEADING.match(section.splitlines()[0])
    sections[m.group(1) + m.group(2)] = section.splitlines()
    ordered = ["\n".join(part).rstrip() + "\n" for k in sorted(sections, reverse=True)
               for part in (sections[k], own.get(k)) if part]
    return "\n".join(pre).rstrip() + "\n\n" + "\n".join(ordered)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the done log from git, one section per week.")
    ap.add_argument("--brain", default=str(BRAIN), help="brain root (default: this script's brain)")
    ap.add_argument("--since", help="first day, YYYY-MM-DD or Nd (default: the last full work week)")
    ap.add_argument("--until", help="last day, YYYY-MM-DD or Nd (default: that week's last day, or today with --since)")
    ap.add_argument("--skip", help="skip folders.md lines holding this word (default: PERSONAL.md \"Done log skip word\")")
    ap.add_argument("--person", help="person layer folder, relative to the brain (default: person/, else personal/)")
    ap.add_argument("--today", help=argparse.SUPPRESS)
    ap.add_argument("--folders", help="folders file (default: <brain>/local/folders.md)")
    ap.add_argument("--repo", action="append", default=[], help="extra repo path; repeatable")
    ap.add_argument("--author", action="append", default=None,
                    help="author name to keep; repeatable (default: the brain's git user.name plus each repo's own)")
    ap.add_argument("--any-author", action="store_true", help="keep every author")
    ap.add_argument("--out", help="log file (default: <brain>/knowledge/org/done-log.md)")
    ap.add_argument("--dry-run", action="store_true", help="print the section, write nothing")
    a = ap.parse_args(argv)
    global PERSON
    PERSON = a.person

    brain = Path(a.brain).resolve()
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    if a.since:
        since = parse_day(a.since, today)
        until = parse_day(a.until, today) if a.until else today
    else:
        since, until = last_full_week(today, week_start(brain))
        if a.until:
            until = parse_day(a.until, today)
    if since > until:
        print(f"FAILED: --since {since} is after --until {until}", file=sys.stderr)
        return 2

    folders = Path(a.folders) if a.folders else brain / "local" / "folders.md"
    # The brain last, even when folders.md lists it among the tools: a tool repo's commits
    # merged into the brain count once, under the tool.
    repos: list[Path] = []
    skip = a.skip or personal_row(brain, "Done log skip word")
    for p in [*repos_from_folders(folders, skip), *(Path(r) for r in a.repo)]:
        if (p.is_dir() and is_repo(p) and not os.path.samefile(p, brain)
                and not any(os.path.samefile(p, q) for q in repos)):
            repos.append(p)
    if is_repo(brain):
        repos.append(brain)
    authors: list[str] | None
    if a.any_author:
        authors = []
    elif a.author:
        authors = a.author
    else:
        authors = None
    name = git(brain, "config", "user.name").strip()
    base = [name] if name else []

    section, n = build_section(since, until, repos, authors, NOISE + personal_noise(brain), base)
    if a.dry_run:
        print(f"Repos: {', '.join(r.name for r in repos)}")
        print(section, end="")
        print(f"\n{n} rows (dry run, nothing written)")
        return 0
    out = Path(a.out) if a.out else brain / LOG_REL
    old = out.read_text(encoding="utf-8") if out.is_file() else "# Done log\n"
    new = merge(old, section)
    if new != old:
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
    print(f"{out}: week {since} to {until}, {n} rows. Commit: git commit -m \"Done log: {since} to {until}\" -- {LOG_REL.as_posix()}")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
