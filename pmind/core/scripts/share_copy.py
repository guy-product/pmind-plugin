#!/usr/bin/env python3
"""Make a copy of this brain to share: the committed files of HEAD as one new commit, with no
history, no local/ folder and nothing git ignores, then run the leak scan on it.

A git copy of the brain itself (a push, a clone, a zip of the folder) carries every commit, and the
first commits hold the filled term list and the setup answers. The copy this writes holds only what
HEAD holds now. Its one commit sits on top of the pmind version the brain is on (the merge base
with upstream), so the copy still upgrades from upstream and the scan still knows pmind's own lines.

The copy's .git is clean by construction: the one commit's author and committer are "pmind brain
<brain@example.com>", never your git identity; no reflog, no FETCH_HEAD, no hooks, no description;
the upstream remote is the public pmind address, never a private fork or a folder on this computer. The scan then
reads every file in the copy, .git included, with this brain's term lists, its accept list
(local/leak-ok.txt), your git name and email, and this brain's folder path as extra terms. A copy
that passes is safe to push to a new repo or to zip whole, .git and all.

The labeled sets in core/evals/checks (*.jsonl) hold the owner's own messages, so the copy leaves
them out; a set with ".made-up." in its name goes along.

Usage: python3 core/scripts/share_copy.py NEW_FOLDER   (Windows: py -3 core/scripts/share_copy.py NEW_FOLDER)
  --root DIR: copy the brain in DIR instead of the one this script sits in
  NEW_FOLDER must not exist yet and must sit outside the brain. Commit what you mean to share first:
  the copy takes HEAD, never uncommitted changes. Exits with the scan's result: 0 the copy is clean
  to share (warnings shown), 1 a leak hit (fix it in the brain, commit, make a new copy).
"""

import io, os, pathlib, re, shutil, subprocess, sys, tarfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TERM_FILES = ("local/leak-terms.txt", "company/leak-terms.txt", "personal/leak-terms.txt", "person/leak-terms.txt")
ALLOW_FILE = "local/leak-ok.txt"
HITS_FILE = "local/leak-hits.txt"
UPSTREAM_REFS = ("upstream/main", "upstream/HEAD", "upstream/master")
PUBLIC_UPSTREAM = "https://github.com/guy-product/pmind"
NEUTRAL = {"GIT_AUTHOR_NAME": "pmind brain", "GIT_AUTHOR_EMAIL": "brain@example.com",
           "GIT_COMMITTER_NAME": "pmind brain", "GIT_COMMITTER_EMAIL": "brain@example.com"}
LABELED_SET = re.compile(r"^core/evals/checks/(?!.*\.made-up\.).*\.jsonl$")
NO_LOG = ("-c", "core.logAllRefUpdates=false")


def git(cwd, *args, data=None, env=None):
    return subprocess.run(["git", "-C", str(cwd), *args], input=data, capture_output=True,
                          env={**os.environ, **env} if env else None)


def out_of(cwd, *args):
    r = git(cwd, *args)
    return r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else ""


def path_term(path):
    """A re: term for this folder's path as any tool may write it: back or forward slashes, any
    case ("/home/me/brain", "C:/brains/acme" and "/c/brains/acme"). With two folders or more the
    drive letter is optional; a brain one folder below a drive root keeps its drive ("D:/brain"),
    so the term is never one bare word."""
    raw = str(path)
    drive = re.match(r"^([A-Za-z]):", raw)
    parts = [p for p in re.split(r"[\\/]+", raw) if p and not re.fullmatch(r"[A-Za-z]:", p)]
    if not parts:
        return None
    body = r"[\\/]+".join(re.escape(p) for p in parts)
    if len(parts) >= 2:
        return "re:(?i)" + body
    if drive:
        d = drive.group(1)
        return rf"re:(?i)(?:{d}:|/{d}(?=[\\/]))[\\/]+" + body
    return rf"re:(?i)(?<![\w.-])/{body}(?![\w.-])"


def main(argv):
    global ROOT
    argv = list(argv)
    if "--root" in argv:          # the brain to copy; default: the brain this script sits in
        i = argv.index("--root")
        if i + 1 >= len(argv):
            print("--root needs a folder")
            return 2
        ROOT = pathlib.Path(argv[i + 1]).resolve()
        del argv[i:i + 2]
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__)
        return 2
    dest = pathlib.Path(argv[0]).resolve()
    if dest.exists():
        print(f"{dest} exists: name a new folder")
        return 2
    if dest == ROOT or ROOT in dest.parents:
        print(f"{dest} is inside the brain: name a folder outside {ROOT}")
        return 2
    head = out_of(ROOT, "rev-parse", "--verify", "--quiet", "HEAD")
    if not head:
        print("No commit yet: commit what you mean to share first")
        return 1
    dirty = out_of(ROOT, "status", "--porcelain", "--untracked-files=no")
    if dirty:
        print("Uncommitted changes to tracked files: the copy takes HEAD only. Commit them first "
              "(or leave them out on purpose):\n" + dirty)
        return 1
    ref = next((r for r in UPSTREAM_REFS if out_of(ROOT, "rev-parse", "--verify", "--quiet", r + "^{commit}")), None)
    base = out_of(ROOT, "merge-base", "HEAD", ref) if ref else ""

    archive = git(ROOT, "archive", "--format=tar", "HEAD")
    if archive.returncode != 0:
        print(archive.stderr.decode("utf-8", "replace"))
        return 1
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        keep = [m for m in tar.getmembers() if not LABELED_SET.match(m.name)]
        left_out = len(tar.getmembers()) - len(keep)
        if hasattr(tarfile, "data_filter"):
            tar.extractall(dest, members=keep, filter="data")
        else:
            tar.extractall(dest, members=keep)

    # An empty template: no hooks, no description, no info/exclude. No reflog, and a fetch that
    # writes no FETCH_HEAD: nothing in .git names this computer or its owner.
    steps = [("init", "-q", "--template=", "-b", "main"), ("config", "core.logAllRefUpdates", "false")]
    if base:
        full = out_of(ROOT, "rev-parse", "--symbolic-full-name", ref)
        steps.append((*NO_LOG, "fetch", "-q", "--no-tags", "--no-write-fetch-head", str(ROOT),
                      f"+{full}:{full}"))   # that one ref: a side branch of a private fork stays out
    for step in steps:
        r = git(dest, *step)
        if r.returncode != 0:
            print(f"git {' '.join(a for a in step if not a.startswith('core.'))} failed in {dest}:\n"
                  + r.stderr.decode("utf-8", "replace"))
            return 1
    # HEAD can track a file git ignores (added by force, or before the rule): the commit and the scan
    # would skip it, and a zip of the folder would carry it.
    shutil.rmtree(dest / "local", ignore_errors=True)
    ignored = [f for f in out_of(dest, "ls-files", "-z", "-o", "-i", "--exclude-standard").split("\0") if f]
    for f in ignored:
        (dest / f).unlink()
    if ignored:
        print(f"Left out {len(ignored)} committed file(s) that git ignores: " + ", ".join(ignored))
    r = git(dest, "add", "-A")
    tree = out_of(dest, "write-tree") if r.returncode == 0 else ""
    msg = "Shared copy of a pmind brain: one commit, no history"
    commit = git(dest, "commit-tree", tree, *(["-p", base] if base else []), "-m", msg, env=NEUTRAL) if tree else None
    if not commit or commit.returncode != 0:
        print("git commit-tree failed" + (": " + commit.stderr.decode("utf-8", "replace") if commit else ""))
        return 1
    git(dest, *NO_LOG, "update-ref", "refs/heads/main", commit.stdout.decode().strip())
    if base:  # never this brain's own upstream address: it can be a private fork or mirror
        git(dest, "remote", "add", "upstream", PUBLIC_UPSTREAM)
    print(f"Wrote {dest}: HEAD {head[:7]} as one commit by \"pmind brain\"" +
          (f" on top of pmind {base[:7]}" if base else " (no upstream remote: no pmind history under it)") +
          "; no local/, nothing git ignores, no reflog, no hooks" +
          (f"; left out {left_out} labeled sets of your own messages (core/evals/checks)." if left_out else "."))

    args = [a for f in TERM_FILES if (ROOT / f).is_file() for a in ("--terms", str(ROOT / f))]
    if (ROOT / ALLOW_FILE).is_file():
        args += ["--allow", str(ROOT / ALLOW_FILE)]
    # every hit goes to this brain's local/leak-hits.txt in the accept form; the copy has no local/
    args += ["--hits-file", str(ROOT / HITS_FILE)]
    if path_term(ROOT):
        args += ["--also", path_term(ROOT)]
    for key in ("user.name", "user.email"):
        value = out_of(ROOT, "config", key)
        if value and len(value) >= 4 and value not in NEUTRAL.values():
            args += ["--also", value]
    print("Leak scan of the copy, .git included, with this brain's term lists, its accept list, "
          "your git name and email and this folder's path:")
    sys.stdout.flush()
    code = subprocess.run([sys.executable, str(HERE / "selftest_checks.py"), "leaks", "--share",
                           "--root", str(dest), *args]).returncode
    if code in (0, 3):
        print(("Passed with warnings above: check them, then share " if code == 3 else "Clean: share ") +
              f"{dest}: push it to a new empty repo, or zip the whole folder.")
        code = 0
    else:
        print(f"Not clean: fix the hits in this brain, commit, and make a new copy. {dest} is not for sharing."
              f" Every hit is in {ROOT / HITS_FILE}, one accept line each: move the lines that name nobody"
              f" into {ROOT / ALLOW_FILE}.")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
