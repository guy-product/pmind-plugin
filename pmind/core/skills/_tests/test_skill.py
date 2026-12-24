#!/usr/bin/env python3
"""Model-free checks for one skill. core/scripts/selftest.sh runs it once per skill through
selftest_checks.py tests:  py -3 core/skills/_tests/test_skill.py <name>  (python3 on Mac and Linux).

One shared copy for every skill; what differs per skill is core/skills/<name>/tests/expect.json.

Checks:
 1. SKILL.md frontmatter: name equals the folder, description is a folded scalar (>-), under 1024 chars
 2. The description ends with a "Not for:" clause; every "(use X)" names a skill or command that exists
 3. One H1, and every H2 listed in expect.json "sections" is present, in that order
 4. "## Learn and improve" is the last H2 and links ../_learn.md
 5. lessons.md, once a first lesson made it, starts with "# Lessons: <name>"
 6. Every relative markdown link in the skill folder resolves
 7. Every backticked repo file path in SKILL.md exists (expect.json "path_ok" lists write targets)
 8. Every subagent brief ("You are a subagent") says not to load the brain and follows the em dash setting
 9. No em dash in any file of the skill folder
10. Files listed in expect.json "files" exist; "file_sections" lists H2s each must hold
11. The step that reads the lessons file links ../_learn.md § Where a skill's files live, and that section
    names `scores.py applied <skill> --all-active`, so every run records the lessons it read
expect.json "known_gaps": exact problem lines parked for a fix elsewhere; they print and pass,
and fail once fixed so the list is kept true.

Standard library only. Exit 0 pass, 1 fail. Prints one line per problem, then a summary.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "core" / "scripts"))
from deslop_structural import fence_step  # noqa: E402
if len(sys.argv) != 2:
    sys.exit("usage: test_skill.py <skill name>")
NAME = sys.argv[1]
SKILL = ROOT / "core" / "skills" / NAME
HERE = SKILL / "tests"
EM_DASH = chr(0x2014)
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
PATH_RE = re.compile(r"`(\.{0,2}/?[A-Za-z_.][A-Za-z0-9_./-]*/[A-Za-z0-9_.-]+\.(?:md|py|sh|ps1|txt|json))`")
PLACEHOLDER = re.compile(r"<|YYYY|\*|x\.md$")

problems = []


def bad(msg):
    problems.append(msg)


def read(p):
    return p.read_text(encoding="utf-8")


def outside_code(text):
    lines, fenced = [], None
    for line in text.splitlines():
        fenced, mark = fence_step(line, fenced)
        if mark:
            lines.append("")
            continue
        lines.append("" if fenced else line)
    return lines


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, None, None
    fm = m.group(1)
    name = re.search(r"^name:\s*(\S+)\s*$", fm, re.M)
    desc = re.search(r"^description:\s*(.*?)\n((?:[ \t]+.*\n?)*)", fm + "\n", re.M)
    if not desc:
        return (name.group(1) if name else None), None, None
    style = desc.group(1).strip()
    body = " ".join(l.strip() for l in desc.group(2).splitlines()).strip()
    return (name.group(1) if name else None), style, body


def known_targets():
    names = {p.name for p in (ROOT / "core" / "skills").iterdir() if (p / "SKILL.md").is_file()}
    cmds = ROOT / ".claude" / "commands"
    if cmds.is_dir():
        names |= {p.stem for p in cmds.glob("*.md")}
        names |= {"/" + p.stem for p in cmds.glob("*.md")}
    return names


def h_headings(text, level):
    tag = "#" * level + " "
    return [l[len(tag):].strip() for l in outside_code(text) if l.startswith(tag)]


def main():
    expect_file = HERE / "expect.json"
    expect = json.loads(read(expect_file)) if expect_file.is_file() else {}
    skill_md = SKILL / "SKILL.md"
    if not skill_md.is_file():
        bad("no SKILL.md")
        return finish()
    text = read(skill_md)

    # 1, 2
    name, style, desc = frontmatter(text)
    if name != NAME:
        bad(f"frontmatter name {name!r} is not the folder name {NAME!r}")
    if style != ">-":
        bad(f"description is not a folded scalar (description: >-), got {style!r}")
    if not desc:
        bad("no description")
    else:
        if len(desc) > 1024:
            bad(f"description is {len(desc)} chars, over 1024")
        m = re.search(r"Not for:\s*(.+)$", desc)
        if not m:
            bad("description has no closing 'Not for:' clause")
        else:
            uses = re.findall(r"\(use ([^)]+)\)", m.group(1))
            if not uses:
                bad("'Not for:' clause names no '(use <skill>)'")
            targets = known_targets()
            for u in uses:
                u = u.strip().strip("`")
                if u not in targets:
                    bad(f"'Not for:' points at {u!r}, which is no skill or command")
                if u == NAME:
                    bad("'Not for:' points at the skill itself")

    # 3, 4
    h1 = h_headings(text, 1)
    if len(h1) != 1:
        bad(f"{len(h1)} H1 headings outside code, want 1")
    h2 = h_headings(text, 2)
    want = expect.get("sections", [])
    pos = -1
    for s in want:
        hits = [i for i, h in enumerate(h2) if h == s or h.startswith(s)]
        if not hits:
            bad(f"missing section '## {s}'")
            continue
        if hits[0] < pos:
            bad(f"section '## {s}' is out of order")
        pos = max(pos, hits[0])
    if not h2 or h2[-1] != "Learn and improve":
        bad("'## Learn and improve' is not the last H2")
    tail = text.split("## Learn and improve")[-1]
    if "../_learn.md" not in tail:
        bad("'## Learn and improve' does not link ../_learn.md")

    # 5
    lessons = SKILL / "lessons.md"
    if lessons.is_file() and not read(lessons).startswith(f"# Lessons: {NAME}\n"):
        bad(f"lessons.md does not start with '# Lessons: {NAME}'")

    md_files = sorted(SKILL.rglob("*.md"))

    # 6
    for f in md_files:
        for n, line in enumerate(outside_code(read(f)), 1):
            for target in LINK_RE.findall(re.sub(r"`[^`]*`", "", line)):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#") or "<" in target:
                    continue
                path = target.split("#", 1)[0]
                if not path:
                    continue
                if not (f.parent / path).exists():
                    bad(f"{f.relative_to(SKILL).as_posix()}:{n}: broken link {target}")

    # 7
    ok = set(expect.get("path_ok", []))
    for n, line in enumerate(text.splitlines(), 1):
        for p in PATH_RE.findall(line):
            if p in ok or PLACEHOLDER.search(p):
                continue
            rel = p.startswith(("./", "../"))
            if not ((SKILL / p).exists() if rel else ((ROOT / p).exists() or (SKILL / p).exists())):
                bad(f"SKILL.md:{n}: names `{p}`, which does not exist")

    # 8
    for f in md_files:
        t = read(f)
        for block in re.findall(r"```text\n(.*?)```", t, re.S):
            if "You are a subagent" in block:
                if "Do not load the brain" not in block:
                    bad(f"{f.relative_to(SKILL).as_posix()}: subagent brief does not say 'Do not load the brain'")
                if "Em dashes per PERSONAL.md" not in block:
                    bad(f"{f.relative_to(SKILL).as_posix()}: subagent brief does not say 'Em dashes per PERSONAL.md'")

    # 9
    for f in sorted(SKILL.rglob("*")):
        if f.is_file() and f.suffix in {".md", ".json", ".py", ".txt"}:
            if EM_DASH in read(f):
                bad(f"{f.relative_to(SKILL).as_posix()}: em dash")

    # 10
    for rel in expect.get("files", []):
        if not (SKILL / rel).exists():
            bad(f"missing file {rel}")
    for rel, sections in expect.get("file_sections", {}).items():
        f = SKILL / rel
        if not f.is_file():
            bad(f"missing file {rel}")
            continue
        heads = h_headings(read(f), 2)
        for s in sections:
            if not any(h == s or h.startswith(s) for h in heads):
                bad(f"{rel}: missing section '## {s}'")

    # 11
    learn = read(ROOT / "core" / "skills" / "_learn.md")
    section = learn.split("## Where a skill's files live", 1)[-1].split("\n## ", 1)[0]
    if "scores.py applied <skill> --all-active" not in section:
        bad("_learn.md § Where a skill's files live does not name `scores.py applied <skill> --all-active`")
    body = text.split("## Learn and improve")[0]
    reads = [l for l in body.splitlines() if "lessons file" in l]
    if not any("(../_learn.md) § Where a skill's files live" in l for l in reads):
        bad("no step that reads the lessons file links ../_learn.md § Where a skill's files live, "
            "so the run would not record the lessons it read")

    return finish(expect.get("known_gaps", []))


def finish(known=()):
    # known_gaps in expect.json: problems seen and parked for a fix outside this test.
    # A parked gap prints but passes; a parked gap that no longer shows fails, so the list stays true.
    open_known = [p for p in problems if p in known]
    real = [p for p in problems if p not in known]
    stale = [k for k in known if k not in problems]
    for p in real:
        sys.stdout.write(f"  core/skills/{NAME}: {p}\n")
    for p in open_known:
        sys.stdout.write(f"  core/skills/{NAME}: known gap, parked: {p}\n")
    for k in stale:
        sys.stdout.write(f"  core/skills/{NAME}: known gap is fixed, remove it from expect.json: {k}\n")
    sys.stdout.write(f"core/skills/{NAME}: {len(real) + len(stale)} problems, {len(open_known)} known gaps\n")
    return 1 if real or stale else 0


if __name__ == "__main__":
    sys.exit(main())
