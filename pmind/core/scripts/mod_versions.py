#!/usr/bin/env python3
"""Compare each brain mod's version with the installed plugin, and reinstall on a mismatch.

Usage: mod_versions.py [--brain DIR] [--plugins FILE] [--fix]
       mod_versions.py --unbumped [--since REV] [--brain DIR]
  --brain    the brain root (default: the repo that holds this script)
  --plugins  Claude Code's installed plugin record (default: plugins/installed_plugins.json
             in ~/.claude, or in CLAUDE_CONFIG_DIR when set)
  --fix      update every mismatched mod with `claude plugin update <mod>@<marketplace>`, then
             read the record again; a mod still on the old version gets a FAILED line

The mods are the plugins in <brain>/.claude-plugin/marketplace.json; each version is read from
<source>/.claude-plugin/plugin.json. A mod that is not installed is optional: one "not installed"
line, never a failure.

--unbumped: no installed record read; a mod whose files differ from REV (default
HEAD, so uncommitted changes) while its plugin.json version is the same as at REV gets a
"CHANGED, no version bump" line; a mod whose version is lower than at REV gets a "LOWERED" line
(changed files or not: a plugin update never picks a lower version up), and one whose version does
not read as numbers gets "version not comparable"; a mod new since REV counts as bumped. Mods match
by name across folders: one whose folder moved is compared with its old folder, file by file.
Exit 1 on any such line.
Needs git; the brain must be a git repo.

Prints one line per mod: "same", "MISMATCH", "updated" or "FAILED: <why>", then a summary. A brain
version lower than the installed one is a MISMATCH that says so: --fix cannot move a plugin down.
Exit 0 when every installed mod matches (or was updated), 1 on a mismatch left or a FAILED line,
4 when the brain has no marketplace. Python 3, standard library only.
"""
import argparse, json, pathlib, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import claude_config  # noqa: E402

PASS, FAIL, SKIP = 0, 1, 4


def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return None


def brain_mods(brain):
    """(marketplace name, {mod: version}) from the brain's marketplace file."""
    market = read_json(brain / ".claude-plugin" / "marketplace.json")
    if not market:
        return None, {}
    mods = {}
    for entry in market.get("plugins", []):
        name, source = entry.get("name"), entry.get("source")
        if not name or not isinstance(source, str):
            continue
        meta = read_json(brain / source / ".claude-plugin" / "plugin.json") or {}
        mods[name] = entry.get("version") or meta.get("version")
    return market.get("name"), mods


def installed_versions(plugins_file, marketplace):
    """{mod: version} for the plugins installed from this marketplace."""
    record = read_json(plugins_file) or {}
    out = {}
    for key, rows in (record.get("plugins") or {}).items():
        name, _, market = key.partition("@")
        if market != marketplace:
            continue
        rows = rows if isinstance(rows, list) else [rows]
        if rows and isinstance(rows[0], dict):
            out[name] = rows[0].get("version")
    return out


def update(mod, marketplace):
    """Run the update; return an error line, or None when the command exited 0."""
    claude = shutil.which("claude")
    if not claude:
        return "no claude command on PATH"
    try:
        r = subprocess.run([claude, "plugin", "update", f"{mod}@{marketplace}"],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
    if r.returncode != 0:
        last = (r.stderr or r.stdout or "").strip().splitlines()
        return f"exit {r.returncode}: {last[-1] if last else 'no output'}"
    return None


def git_out(brain, *args):
    r = subprocess.run(["git", "-C", str(brain), *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.returncode, r.stdout


def version_at(brain, rev, rel):
    code, text = git_out(brain, "show", f"{rev}:./{rel}")  # ./: relative to the brain, which may sit in a subfolder
    if code:
        return None
    try:
        return json.loads(text).get("version")
    except (ValueError, AttributeError):
        return None


def version_key(v):
    """A version as a tuple of numbers ("1.0.10" -> (1, 0, 10)); build and pre-release tails after
    + or - are dropped. None when it does not read as dot-separated numbers."""
    if not isinstance(v, str):
        return None
    core = v.strip().split("+", 1)[0].split("-", 1)[0]
    parts = core.split(".")
    if not core or not all(x.isdigit() for x in parts):
        return None
    key = [int(x) for x in parts]
    while len(key) > 1 and key[-1] == 0:
        key.pop()  # 1.0 and 1.0.0 are the same version
    return tuple(key)


def compare(old, new):
    """-1 when new is lower than old, 0 when equal, 1 when higher, None when either does not read."""
    a, b = version_key(old), version_key(new)
    if a is None or b is None:
        return None
    return (b > a) - (b < a)


def rel_of(source):
    return source[2:] if source.startswith("./") else source


def sources_at(brain, rev):
    """{mod name: folder} from the marketplace file at rev; {} when it is not there."""
    code, text = git_out(brain, "show", f"{rev}:./.claude-plugin/marketplace.json")
    try:
        market = json.loads(text) if not code else {}
    except ValueError:
        market = {}
    return {e.get("name"): rel_of(e.get("source")) for e in (market.get("plugins") or [])
            if isinstance(e, dict) and e.get("name") and isinstance(e.get("source"), str)}


def moved_files(brain, since, old_rel, rel):
    """Files that differ between old_rel at `since` and rel in the working tree, by content,
    as paths under rel (or old_rel, for a file gone from the new folder)."""
    _c, tree = git_out(brain, "ls-tree", "-r", f"{since}:./{old_rel}")
    then = {}
    for line in tree.splitlines():
        meta, _, path = line.partition("\t")
        if path:
            then[path] = meta.split()[-1]
    _c, listed = git_out(brain, "ls-files", "-c", "-o", "--exclude-standard", "--", rel)
    paths = [f for f in dict.fromkeys(listed.splitlines()) if f.strip() and (brain / f).is_file()]
    now = {}
    if paths:
        r = subprocess.run(["git", "-C", str(brain), "hash-object", "--stdin-paths"], input="\n".join(paths) + "\n",
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        for f, sha in zip(paths, r.stdout.split()):
            now[f[len(rel) + 1:]] = sha
    diff = [f"{rel}/{f}" for f in sorted(now) if then.get(f) != now[f]]
    return diff + [f"{old_rel}/{f}" for f in sorted(then) if f not in now]


def unbumped(brain, since):
    """Mods changed since `since` (commits and the working tree) with the same version."""
    code, _ = git_out(brain, "rev-parse", "--verify", "--quiet", f"{since}^{{commit}}")
    if code:
        print(f"--unbumped: {since} is not a commit in {brain}")
        return FAIL
    market = read_json(brain / ".claude-plugin" / "marketplace.json")
    if not market:
        print(f"no .claude-plugin/marketplace.json in {brain}: no mods to compare")
        return SKIP
    old_sources = sources_at(brain, since)
    bad = ok = 0
    for entry in market.get("plugins", []):
        name, source = entry.get("name"), entry.get("source")
        if not name or not isinstance(source, str):
            continue
        rel = rel_of(source)
        pj = f"{rel}/.claude-plugin/plugin.json"
        # Matched by name: a mod whose folder moved since `since` is compared with its old folder,
        # so a move never passes as a new mod (a lowered version would slip through).
        old_rel = old_sources.get(name, rel)
        if old_rel != rel:
            files = moved_files(brain, since, old_rel, rel)
        else:
            _c, changed = git_out(brain, "diff", "--name-only", since, "--", rel)
            _c, untracked = git_out(brain, "ls-files", "--others", "--exclude-standard", "--", rel)
            files = [f for f in (changed + untracked).splitlines() if f.strip()]
        now = (read_json(brain / pj) or {}).get("version")
        then = version_at(brain, since, f"{old_rel}/.claude-plugin/plugin.json")
        cmp = compare(then, now) if then is not None else 1
        if then is not None and now != then and cmp is None:
            bad += 1
            print(f"{name}: version not comparable ({then} at {since}, now {now})")
        elif cmp is not None and cmp < 0:
            bad += 1
            print(f"{name}: LOWERED {then} -> {now}: a version must go up, never down")
        elif files and then is not None and (now == then or cmp == 0):
            bad += 1
            print(f"{name}: CHANGED, no version bump ({now}; {len(files)} file(s) differ from {since}, "
                  f"first {files[0]})")
        else:
            ok += 1
            moved = f" (moved from {old_rel})" if old_rel != rel and then is not None else ""
            print(f"{name}: " + ("unchanged" if not files else f"bumped {then} -> {now}" if then else f"new ({now})")
                  + moved)
    print(f"{ok} fine, {bad} changed with no version bump, or lowered, since {since}")
    return FAIL if bad else PASS


def main(argv=None, updater=update):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--brain", default=str(pathlib.Path(__file__).resolve().parents[2]))
    p.add_argument("--plugins", default=str(claude_config.claude_dir() / "plugins" / "installed_plugins.json"))
    p.add_argument("--fix", action="store_true")
    p.add_argument("--unbumped", action="store_true", help="list mods changed since --since with no version bump")
    p.add_argument("--since", default="HEAD", help="with --unbumped: the commit to compare with (default HEAD)")
    a = p.parse_args(argv)
    brain = pathlib.Path(a.brain).resolve()
    if a.unbumped:
        return unbumped(brain, a.since)
    marketplace, mods = brain_mods(brain)
    if not marketplace:
        print(f"no .claude-plugin/marketplace.json in {brain}: no mods to compare")
        return SKIP
    have = installed_versions(a.plugins, marketplace)
    mismatched, failed, updated, same, absent = [], [], [], 0, 0
    for mod, want in sorted(mods.items()):
        got = have.get(mod)
        if mod not in have:
            absent += 1
            print(f"{mod}: not installed")
        elif got == want:
            same += 1
            print(f"{mod}: same ({want})")
        else:
            mismatched.append(mod)
            lower = " (brain version is lower: a version must go up, never down)" if compare(got, want) == -1 else ""
            print(f"{mod}: MISMATCH installed {got}, brain {want}{lower}")
    if a.fix and mismatched:
        for mod in mismatched:
            err = updater(mod, marketplace)
            if err:
                failed.append(mod)
                print(f"FAILED: {mod} reinstall: {err}")
        after = installed_versions(a.plugins, marketplace)
        for mod in mismatched:
            if mod in failed:
                continue
            if after.get(mod) == mods[mod]:
                updated.append(mod)
                print(f"{mod}: updated to {mods[mod]}")
            else:
                failed.append(mod)
                print(f"FAILED: {mod} reinstall: still {after.get(mod)}, brain {mods[mod]}")
    left = [m for m in mismatched if m not in updated and m not in failed]
    print(f"{same} same, {len(updated)} updated, {len(left)} mismatched, {len(failed)} failed, {absent} not installed")
    return FAIL if (left or failed) else PASS


if __name__ == "__main__":
    raise SystemExit(main())
