#!/usr/bin/env python3
"""Make a new mod from core/mods/_template/.

Usage: new_mod.py <name> [--root DIR] [--description TEXT]
  <name>         the mod's folder and plugin name: lower case letters, digits and dashes
  --root         the engine (or brain) root that holds core/mods/ (default: the repo that holds this script)
  --description  one line for plugin.json, the marketplace row and the docs/mods.md row

Steps:
  1. copies core/mods/_template/ to core/mods/<name>/ (not its hooks/shared/ copies), naming the plugin
     <name> wherever the template says mod-template
  2. runs sync_shared.py for the new mod, so hooks/shared/ holds the files hooks/shared.list names
  3. adds the mod's row to .claude-plugin/marketplace.json (when that file exists)
  4. adds a row to the table in docs/mods.md § The mods (when that file has one)

Refuses a bad name or a mod folder that exists. Exit 0 on success, 1 on a refusal or failure.
Then: write the mod's check in hooks/register.ts, and run
  claude plugin validate --strict core/mods/<name>
  claude plugin test core/mods/<name>
Python 3, standard library only.
"""
import argparse
import json
import pathlib
import re
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sync_shared  # noqa: E402

TEMPLATE_NAME = "mod-template"
NAME_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
TEXT = {".ts", ".tsx", ".json", ".md", ".list", ".txt"}
DEFAULT_DESCRIPTION = "<one line: what the mod checks and what it answers>"


def copy_template(template, dest, name, description):
    def ignore(folder, names):
        rel = pathlib.Path(folder).relative_to(template).as_posix()
        skip = {"node_modules"}
        if rel == "hooks":
            skip.add("shared")
        if rel == ".claude-plugin":
            skip.add("types")
        return [n for n in names if n in skip]

    shutil.copytree(template, dest, ignore=ignore)
    for p in sorted(dest.rglob("*")):
        if p.is_file() and p.suffix in TEXT:
            text = p.read_text(encoding="utf-8")
            new = text.replace(TEMPLATE_NAME, name)
            if new != text:
                p.write_bytes(new.encode("utf-8"))  # write_text(newline=) needs Python 3.10
    manifest = dest / ".claude-plugin" / "plugin.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["name"] = name
    data["version"] = "0.1.0"
    data["description"] = description
    data["keywords"] = [k for k in data.get("keywords", []) if k != "template"] or ["pm-brain"]
    manifest.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def add_market_row(root, name, description):
    market = root / ".claude-plugin" / "marketplace.json"
    if not market.is_file():
        return f"no {market.relative_to(root).as_posix()}: no marketplace row added"
    data = json.loads(market.read_text(encoding="utf-8"))
    plugins = data.setdefault("plugins", [])
    if any(p.get("name") == name for p in plugins):
        return f"marketplace already lists {name}"
    plugins.append({"name": name, "source": f"./core/mods/{name}", "description": description})
    market.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return f"marketplace row added: {name}"


def add_docs_row(root, name, description):
    doc = root / "docs" / "mods.md"
    lines = doc.read_text(encoding="utf-8").splitlines(keepends=True) if doc.is_file() else []
    link = f"[{name}](../core/mods/{name}/README.md)"
    if any(link in l for l in lines):
        return f"docs/mods.md already names {name}"
    last, inside = None, False
    for i, l in enumerate(lines):
        if l.startswith("## "):
            inside = l.strip() == "## The mods"
        elif inside and l.startswith("|"):
            last = i
    if last is None:
        return "no table under docs/mods.md § The mods: no row added"
    cell = description.replace("|", "\\|")
    lines.insert(last + 1, f"| {link} | {cell} |\n")
    doc.write_bytes("".join(lines).encode("utf-8"))
    return f"docs/mods.md row added: {name}"


def make(root, name, description=DEFAULT_DESCRIPTION, say=print):
    mods = root / "core" / "mods"
    template = mods / "_template"
    if not NAME_RE.match(name) or name in {"shared", "_template", TEMPLATE_NAME}:
        say(f"new_mod: bad name {name!r}: lower case letters, digits and single dashes, not shared or the template")
        return 1
    if not template.is_dir():
        say(f"new_mod: no {template.as_posix()}")
        return 1
    dest = mods / name
    if dest.exists():
        say(f"new_mod: core/mods/{name} exists; pick another name")
        return 1
    copy_template(template, dest, name, description)
    say(f"core/mods/{name}: copied from core/mods/_template")
    if sync_shared.run(root, only=[name], say=say) != 0:
        say(f"new_mod: sync_shared.py failed for core/mods/{name}")
        return 1
    say(add_market_row(root, name, description))
    say(add_docs_row(root, name, description))
    say(f"next: write the check in core/mods/{name}/hooks/register.ts, then "
        f"claude plugin validate --strict core/mods/{name} and claude plugin test core/mods/{name}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("name")
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[2])
    ap.add_argument("--description", default=DEFAULT_DESCRIPTION)
    a = ap.parse_args(argv)
    return make(a.root.resolve(), a.name, a.description)


if __name__ == "__main__":
    sys.exit(main())
