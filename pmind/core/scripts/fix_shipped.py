#!/usr/bin/env python3
"""Open customer pains whose fix already shipped: a list for a person to answer, never a close.

  py -3 core/scripts/fix_shipped.py [<brain>]        (python3 on Mac and Linux)

A pain is a theme in knowledge/users/insights.md (a '### <theme>' under '## Patterns in play')
whose Status is not retired. A fix is a feature file, knowledge/product/features/<slug>.md, at
Stage rolling out, live or measuring that links the theme, by anchor (insights.md#<theme anchor>)
or by section, the brain's cite style: a link or bare name ending insights.md, then the section
sign and the theme. A section names a theme when its words start with the theme's title.

A theme is flagged when a shipped feature links it, the theme's newest dated evidence (the
YYYY-MM-DD in its source links) is on or before the feature's Updated date (a theme with no
dated evidence counts), and no '- Checked YYYY-MM-DD: ...' line under the theme is dated on or
after that Updated date.

The person answers each flag in the theme itself:
  Closed      set '- Status: retired'
  Still open  add '- Checked YYYY-MM-DD: still open after <feature>'
  Wrong       add '- Checked YYYY-MM-DD: wrong link to <feature>'
A Checked line hides the flag until the feature's Updated date moves past it.

Exit 0 with the list (or "none"); exit 2 when the brain has no knowledge/ folder.
Python 3, standard library only.
"""
import argparse, re, sys
from pathlib import Path

SHIPPED = {"rolling out", "live", "measuring"}
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
LINK_RE = re.compile(r"\]\(([^)\s]+)")
# insights.md, as a link target or a bare name, then "§ <theme>" to the end of the line or a cell
SECTION_RE = re.compile(r"insights\.md(?:#[^)\s`]*)?[)`]*[ \t]*§[ \t]*([^|\n]+)")
CHECKED_RE = re.compile(r"^\s*[-*]\s*Checked\s+(\d{4}-\d{2}-\d{2})\b", re.I)


def anchor(title):
    """GitHub's heading anchor: lower case, punctuation dropped, spaces to hyphens."""
    a = re.sub(r"[^\w\- ]", "", title.strip().lower())
    return a.replace(" ", "-")


def field(lines, name):
    rx = re.compile(r"^\s*[-*]\s*" + re.escape(name) + r"(?:\s*\([^)]*\))?\s*:\s*(.+)$", re.I)
    for ln in lines:
        m = rx.match(ln)
        if m:
            return m.group(1).strip()
    return ""


def themes(insights):
    """{anchor: {title, status, newest, checked}} from '## Patterns in play'."""
    text = re.sub(r"<!--.*?-->", "", insights.read_text(encoding="utf-8-sig"), flags=re.S)
    out, cur, inside = {}, None, False
    for ln in text.splitlines():
        if ln.startswith("## "):
            inside = ln[3:].strip().lower() == "patterns in play"
            cur = None
            continue
        if not inside:
            continue
        if ln.startswith("### "):
            title = ln[4:].strip()
            cur = out.setdefault(anchor(title), {"title": title, "lines": []})
            continue
        if cur is not None:
            cur["lines"].append(ln)
    for t in out.values():
        lines = t.pop("lines")
        t["status"] = field(lines, "Status").strip("`* ").lower()
        dates = [d for ln in lines if not CHECKED_RE.match(ln)
                 for target in LINK_RE.findall(ln) for d in DATE_RE.findall(target)]
        t["newest"] = max(dates) if dates else ""
        t["checked"] = max((m.group(1) for ln in lines if (m := CHECKED_RE.match(ln))), default="")
    return out


def section_anchors(text, theme_anchors):
    """Theme anchors named in the § style: the longest theme whose title starts the section text."""
    out = set()
    for rest in SECTION_RE.findall(text):
        a = anchor(re.sub(r"[`*_]", "", rest))
        hits = [t for t in theme_anchors if a == t or a.startswith(t + "-")]
        if hits:
            out.add(max(hits, key=len))
    return out


def features(folder, theme_anchors=()):
    """[(name, stage, updated, {theme anchors}, path)] for every shipped feature file."""
    out = []
    for f in sorted(folder.glob("*.md")):
        if f.name.startswith("_") or f.name in ("INDEX.md", "README.md"):
            continue
        text = f.read_text(encoding="utf-8-sig")
        lines = text.splitlines()
        stage = field(lines, "Stage").strip("`* ").lower()
        if stage not in SHIPPED:
            continue
        updated = (DATE_RE.findall(field(lines, "Updated")) or [""])[0]
        links = {t.split("#", 1)[1] for t in LINK_RE.findall(text)
                 if "#" in t and t.split("#", 1)[0].endswith("insights.md")}
        links |= section_anchors(text, theme_anchors)
        title = next((ln[2:].strip() for ln in lines if ln.startswith("# ")), f.stem)
        out.append((title, stage, updated, links, f))
    return out


def flags(root):
    insights = root / "knowledge" / "users" / "insights.md"
    folder = root / "knowledge" / "product" / "features"
    if not insights.is_file() or not folder.is_dir():
        return []
    ts, out = themes(insights), []
    for title, stage, updated, links, f in features(folder, ts):
        for a in sorted(links):
            t = ts.get(a)
            if not t or t["status"] == "retired":
                continue
            if updated and t["newest"] and t["newest"] > updated:
                continue  # heard again after the fix: still a live pain, nothing to ask
            if t["checked"] and (not updated or t["checked"] >= updated):
                continue
            out.append((t["title"], title, stage, updated or "no Updated date",
                        f.relative_to(root).as_posix()))
    return out


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):  # a cp1252 pipe on Windows cannot print every title
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="fix_shipped.py", formatter_class=argparse.RawDescriptionHelpFormatter,
        description=__doc__.split("\n\n")[0],
        epilog="\n\n".join(__doc__.split("\n\n")[1:]))
    ap.add_argument("brain", nargs="?", default=".", help="the brain folder (default: the current folder)")
    root = Path(ap.parse_args(argv).brain).resolve()
    if not (root / "knowledge").is_dir():
        print(f"fix_shipped: no knowledge/ folder in {root}", file=sys.stderr)
        return 2
    found = flags(root)
    if not found:
        print("fix shipped: none")
        return 0
    print(f"fix shipped: {len(found)} open pain(s) whose fix shipped; answer each in insights.md")
    for theme, feat, stage, updated, path in found:
        print(f"- {theme} | fix: {feat} ({stage}, updated {updated}) [{path}]")
    print("Closed: set '- Status: retired'. Still open or Wrong: add "
          "'- Checked YYYY-MM-DD: still open after <feature>' or '... wrong link to <feature>'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
