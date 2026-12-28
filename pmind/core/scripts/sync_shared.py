#!/usr/bin/env python3
"""Copy the shared hook files from core/mods/shared/ into every mod that lists them, or check the copies.

Usage: sync_shared.py [--root DIR] [--check] [--mod NAME]...
  --root   the engine (or brain) root that holds core/mods/ (default: the repo that holds this script)
  --check  change nothing; exit 1 when any copy differs, is missing or is stale
  --mod    only this mod; repeat it for more (default: every mod)

Plugins cannot import each other, so each mod carries its own copy of the shared files. The one
copy to edit is core/mods/shared/<file>.ts. A mod names the files it uses in hooks/shared.list, one
file name per line (# starts a comment; an empty list is fine). The sync writes each named file,
plus every shared file it imports (`from './x'`), to core/mods/<mod>/hooks/shared/<file>, byte for
byte, and removes a file there that the list no longer needs.

A mod with .ts hooks and no hooks/shared.list fails.
core/mods/shared/ itself is skipped: its hooks/ only lets `claude plugin test` run its tests.

Prints one line per problem or change, then a summary. Exit 0 when clean, 1 otherwise.
Python 3, standard library only.
"""
import argparse, pathlib, re, sys

PASS, FAIL = 0, 1
IMPORT_RE = re.compile(r"""(?:from|import)\s+['"]\./([A-Za-z0-9_-]+)(?:\.tsx?)?['"]""")


def shared_files(shared):
    """{name: bytes} of the shared files: the .ts files at the top of core/mods/shared/."""
    return {p.name: p.read_bytes() for p in sorted(shared.glob("*.ts")) if p.is_file() and not p.name.endswith(".test.ts")}


def imports_of(data):
    """The shared files a file imports: `from './x'` or `from './x.ts'` reads as x.ts."""
    return [f"{n}.ts" for n in IMPORT_RE.findall(data.decode("utf-8", errors="replace"))]


def closure(names, files):
    """The names plus every shared file they import, in sorted order; unknown names apart."""
    want, unknown, todo = set(), [], list(names)
    while todo:
        n = todo.pop()
        if n in want:
            continue
        if n not in files:
            unknown.append(n)
            continue
        want.add(n)
        todo += imports_of(files[n])
    return sorted(want), sorted(set(unknown))


def read_list(path):
    names = []
    for line in path.read_text("utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.append(line)
    return names


def mod_dirs(mods, only):
    out = []
    for p in sorted(mods.iterdir()):
        if not p.is_dir() or p.name == "shared" or p.name.startswith("."):
            continue
        if only and p.name not in only:
            continue
        out.append(p)
    return out


def run(root, check=False, only=None, say=print):
    mods = root / "core" / "mods"
    shared = mods / "shared"
    if not shared.is_dir():
        say(f"no {shared.as_posix()}: nothing to sync")
        return FAIL
    files = shared_files(shared)
    only = set(only or [])
    problems, changes, synced = [], [], 0
    known = {p.name for p in mods.iterdir() if p.is_dir()}
    for name in sorted(only - known):
        problems.append(f"core/mods/{name}: no such mod")
    for m in mod_dirs(mods, only):
        hooks = m / "hooks"
        listed = hooks / "shared.list"
        if not listed.is_file():
            if hooks.is_dir() and any(hooks.glob("*.ts*")):
                problems.append(f"core/mods/{m.name}/hooks: no shared.list (list the core/mods/shared files it uses; an empty list is fine)")
            continue
        synced += 1
        want, unknown = closure(read_list(listed), files)
        for n in unknown:
            problems.append(f"core/mods/{m.name}/hooks/shared.list: {n} is not in core/mods/shared/")
        dest = hooks / "shared"
        for n in want:
            target = dest / n
            have = target.read_bytes() if target.is_file() else None
            if have == files[n]:
                continue
            what = "missing" if have is None else "differs from core/mods/shared"
            if check:
                problems.append(f"core/mods/{m.name}/hooks/shared/{n}: {what}")
            else:
                dest.mkdir(exist_ok=True, parents=True)
                target.write_bytes(files[n])
                changes.append(f"core/mods/{m.name}/hooks/shared/{n}: {'written' if have is None else 'updated'}")
        if dest.is_dir():
            for extra in sorted(q for q in dest.iterdir() if q.is_file() and q.name not in want):
                if check:
                    problems.append(f"core/mods/{m.name}/hooks/shared/{extra.name}: not in shared.list (stale copy)")
                else:
                    extra.unlink()
                    changes.append(f"core/mods/{m.name}/hooks/shared/{extra.name}: removed, not in shared.list")
    for line in changes + problems:
        say("  " + line)
    verb = "checked" if check else "synced"
    say(f"{len(files)} shared files, {synced} mods {verb}, {len(changes)} changes, {len(problems)} problems")
    return FAIL if problems else PASS


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[2])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--mod", action="append", default=[])
    a = ap.parse_args(argv)
    return run(a.root.resolve(), check=a.check, only=a.mod)


if __name__ == "__main__":
    raise SystemExit(main())
