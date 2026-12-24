#!/usr/bin/env python3
"""Skill baselines: does a brain skill beat plain Claude on a fixed test?

Usage:
  baseline.py plan <skill>                         print each task's two commands and prompts; run nothing (free)
  baseline.py run <skill> --out DIR [--task ID] [--arm A|B] [--date YYYY-MM-DD] [--sample K] [--version N]
                 [--name NAME] [--agents-ref REF] [--brain-ref REF | --ref REF]
  baseline.py judge <skill> --out DIR [--task ID] [--date YYYY-MM-DD] [--seed N] [--samples N] [--version N] [--no-board]
                 [--arms P,Q]
  baseline.py vs-last <skill> --out DIR [--ref REF] [--task ID] [--samples N] [--date YYYY-MM-DD] [--version N] [--seed N]
                 the skill against its own last version: this tree against the brain at REF (default main)
  baseline.py compare <skill> --task ID --new DIR --old DIR --out FILE [--seed N]
  baseline.py all --out DIR [--date YYYY-MM-DD]    run, then judge, every skill with a tasks.json
  baseline.py skills                               list the skills that have tasks

Tasks: core/evals/baseline/<skill>/tasks.json, 3 tasks (a later version may hold up to 6) with fixtures and a rubric, frozen in git before
any run (core/evals/baseline/README.md). A rubric change never edits that file: it adds tasks.v2.json
(v3, v3.1, ...) with a "why" field, and the highest version is the one used; its "version" goes in every
judge record. --version N runs or judges an older frozen file instead (1 is tasks.json, 3.1 is tasks.v3.1.json), for a regression
check on earlier tasks; --no-board judges without touching the board or the log.

Samples: --sample K (run) writes arm folder A, B for K=1 and A2, B2 for K=2. judge --samples N judges
each pair A<k> against B<k> in both orders (judge.json, judge-2.json, ...); the task's winner is the arm
that won more pairs, else a tie.

Two brain arms (a change to the brain itself, such as a trimmed AGENTS.md): run --arm A --name NAME writes
the arm to folder NAME (NAME2 for sample 2) instead of A; --agents-ref REF swaps AGENTS.md in the copy for the
one at git ref REF (git show REF:AGENTS.md), so one arm is this tree and the other the same tree with the old
manual; --brain-ref REF (or --ref REF, the same flag) copies the whole brain as it is at REF (git archive
REF:./, without core/evals/) instead of this tree, for a change that spans several files. meta.json records
brain_ref and brain_sha (and ref, the same value). judge --arms P,Q then judges folder P against folder Q (P plays A: a P win counts as won), both
orders, and writes judge-P-Q.json (judge-P-Q-2.json, ...) and judge-P-Q-summary.json; it never touches the
board or the log, which are for brain against plain Claude only.

A whole old tree as the other brain arm (a change to a script or a command, such as startup.py): run --arm A
--name NAME --ref REF (another name for --brain-ref) copies the brain as it is at git ref REF instead of
the working tree; the fixtures still come from this tree. Judge it against a working-tree arm with --arms.

Session tasks (the session start, /clear): a tasks file with "kind": "session" and an empty "invoke" tests what
the SessionStart hook loads, not a skill. Arm A gets the prompt alone; its brain check needs the hook's output
("PM Brain startup load") in the stream instead of a loaded skill, and output.md opens with that output under
"## Session start context", so the judge can tell a start-up note that leaked into the reply. A task simulates
a /clear by a fixture .claude/settings.json whose SessionStart hook runs startup.py --source clear. Session
tasks are judged brain against brain (--arms): plain Claude has no session start to compare.

Tokens and turns: every run's meta.json holds turns (the result event's num_turns), tokens_in (input, cache
read and cache write tokens of every model the run called, subagents included, from the result event's
modelUsage), tokens_out, and first_context (the input tokens of the first top-level model call: what the
session loads before it starts work).

Task setup beyond files and after_commit (a session that resumes yesterday's work): "commits" is a list of
{"message", "date", "files"} committed in order after the base commit, each with that author and committer
date; "arm_files" maps an arm folder name (A, B, or a --name) to files only that arm gets before the base
commit, such as a note only the changed brain would have written. The judge sees every one, labelled.
A setup path holding {run_date} (a dated notes file) is named for the machine clock's date when the run's
folder is set up, so a task about today's file holds on any day; output.md then gets a "Run date" measured
fact, and the judge sees {run_date} in the file list and the rubric as <run date>, read from that fact.
"invoke" may be "": both arms then get the same prompt. "check_skill" names the skill or command the brain
check needs loaded when the arms differ in skills (default: the skill).

"leave_out": [patterns] is for a set about the owner's own state (what is open, what is due): brain files that match
(fnmatch on the path from the brain's root; * also crosses folders) are not copied into arm A, so the fixtures are the
only state it finds and no real open item leads it to the owner's real files. Fixtures land after it, so one may stand
where a file was left out. A run of such a set, either arm, whose tool calls name a real path outside its work folder
fails its check (outside_paths): its answer may rest on files the test does not hold.

"run_dates": ["YYYY-MM-DD", "YYYY-MM-DD"] is for a set whose right answers turn on the clock ("due today", "before Monday"):
the first and last day they are right on. run refuses the set on any other day, since a correct brain would fail it.

compare: the same blind judge, both orders, on two A outputs of one task (old and new engine), to check
a fix on its own. Writes FILE as JSON; touches no board.

run: each task twice with headless `claude -p`, each in a fresh work folder under DIR/work/ (kept, never
deleted):
  A  the brain: a copy of this repo's working tree (git ls-files, without core/evals/ and .git), with the
     fixtures under task/, project settings only (--setting-sources project: the brain's skills, commands,
     agents and hooks), no MCP server. The prompt starts with the skill's invoke text (/stress ...). A task file
     with "invoke": "" gives arm A the bare prompt, to test a trigger that must fire unasked (automatic
     de-slop); its "needs" names the skill or command the A run must still load (default: "skill").
  B  plain: an empty folder holding only task/, --safe-mode --setting-sources "" --strict-mcp-config, so no
     CLAUDE.md, user or project settings, plugins, skills, hooks or MCP server load. The run's init event is
     checked: no brain skill or command, no plugin but the built-in ones, no MCP server; a tool call that
     names this repo's path fails the check too. A failed check fails the run.
Both arms: --model claude-opus-5-6 and availableModels Opus only (subagents too), bypassPermissions (the folder is a throwaway copy), stream-json. Tasks
with "git" get a repo with one base commit; "remote" adds a local bare repo as origin, so a push shows.
Outputs: DIR/runs/<date>/<skill>/<task>/<arm>/ stream.jsonl, output.md (what the judge reads: every
assistant message, the tool calls, measured facts, changed files), meta.json.

judge: a blind judge (claude -p, claude-opus-5-6, no tools, no settings) gets both outputs as X and Y in random
order, the task and the rubric, and returns per-check pass or fail for each and a winner or tie, plus a
0 to 3 grade per check per output (a pass is 2 or 3, a fail 0 or 1). It runs
twice, the second time with the order swapped; a task where the two judgments disagree counts as a tie.
Then it unblinds, writes judge.json per task, appends to knowledge/org/baseline.jsonl and sets the skill's
row in knowledge/org/baseline.md: date, won, tied, lost, verdict. The skill beats plain Claude when it
wins a majority of its tasks (2 of 3, 3 of 4); else the verdict is "does not beat plain Claude", which the monthly prune
lists for the owner (core/scripts/scores.py prune). Nothing is cut automatically.

Voice reference (2026-12-19): a tasks file's "judge_refs" lists brain paths (the voice profile, the owner's sent
texts) the judge reads under the rubric, so a "sounds like the owner" check is graded against how they write, not a guess.

Margin (2026-12-19): win or lose tops out once a skill wins every task, so the judge also grades. An output's
score is 10 x (its check grades) / (3 x checks), 0 to 10; a judgment's margin is the A score minus the B score
(--arms: P minus Q; compare: new minus old). judge.json, the log, the board's Margin column and
judge-P-Q-summary.json hold margin (the mean over both orders, all samples and, for the skill, all tasks),
margin_sd, margin_range and margin_n. A judgment from before grades has no margin; its row reads "-".

Models (2026-12-22): MODEL below is the one model for every run and every judge of all the eval scripts
(setup_eval.py, run_evals.py and correction_judge.py import it). meta.json records "model" (asked for) and
"models_used" (what the result event says ran); every judge record, summary, log line and board row records
run_model and judge_model. Scores from different models are never compared as if they were equal: judge, --arms,
vs-last and compare refuse outputs whose run models differ (an older meta.json without "model" is read from its
command), and a board row made with another model, or on an older task file version, reads "no" in the
Comparable column until the skill is run again; the prune list says so too. A row from before this was recorded
reads "-" for its models and version (all of those were Opus 5.5).

vs-last: run arm Cur (this tree) and arm Last (the brain at --ref, default main) for samples 1 to N (--samples,
default 2), keeping any good run already there, then judge --arms Cur,Last with N samples. Equal trees should
give a margin near 0: the spread of such a run is the judge's noise band.

Exit codes: 0 done, 1 a run or judgment failed, 2 bad usage.
"""
import datetime as dt
import difflib
import fnmatch
import hashlib
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
TASKS = ROOT / "core" / "evals" / "baseline"
BOARD_REL = "knowledge/org/baseline.md"
LOG_REL = "knowledge/org/baseline.jsonl"
# Never copied into a run: the rubrics, and past judges' reasons, which say what a task's right answers are.
GRADING = ("core/evals/", LOG_REL, "knowledge/org/baseline-confidence.md")
MODEL = "claude-opus-5-6"   # every eval run and judge; the other eval scripts import it
RUN_TIMEOUT = 2700
JUDGE_TIMEOUT = 900
BEATS = "beats plain Claude"
NOT_BEATS = "does not beat plain Claude"
BUILTIN_PLUGIN = re.compile(r"^cc-plugin-")
# Characters of each changed file the judge sees. A prototype HTML file runs past 8000, so a run may raise it
# with BASELINE_TEXT_MAX; the run records the value it used in meta.json.
TEXT_MAX = int(os.environ.get("BASELINE_TEXT_MAX", "8000"))
# Every model call is Opus, subagents too: a run may ask its agents for a cheaper model, and an
# explicit model on the Agent tool beats CLAUDE_CODE_SUBAGENT_MODEL. availableModels makes it fall back.
ONLY_OPUS = json.dumps({"availableModels": [MODEL, "opus"]})
# Not output: git internals, bytecode, and the files a brain session start writes for itself.
NOISE = {".git", "__pycache__", ".pm-brain", "brain.config.json"}
# Engine checks no skill run may edit to get its own output past them (AGENTS.md § Verification before done).
ENGINE_CHECKS = (".claude/hooks/", "core/scripts/checks/", "core/scripts/tests/", "core/scripts/selftest")
LESSONS = re.compile(r"(^|/)lessons(/|\.md$)")


# ---------- tasks ----------

def skills():
    """Skills with a task file: tasks.json, or only a versioned tasks.v<N>.json for a skill first tested on v3."""
    return sorted({p.parent.name for p in TASKS.glob("*/tasks*.json")
                   if p.name == "tasks.json" or re.fullmatch(r"tasks\.v\d+(?:\.\d+)?\.json", p.name)})


def task_file(skill, version=None):
    """tasks.json, or its highest tasks.v<N>.json or tasks.v<N>.<M>.json (v3.1 sits between v3 and v4): a rubric
    change is a new versioned file, never an edit. version picks one frozen file: 1 is tasks.json, N is
    tasks.v<N>.json, N.M is tasks.v<N>.<M>.json."""
    folder = TASKS / skill
    if version:
        v = str(version)
        return folder / ("tasks.json" if v in ("1", "1.0") else f"tasks.v{v}.json")
    versions = sorted(((int(m.group(1)), int(m.group(2) or 0)), p) for p in folder.glob("tasks.v*.json")
                      if (m := re.fullmatch(r"tasks\.v(\d+)(?:\.(\d+))?\.json", p.name)))
    return versions[-1][1] if versions else folder / "tasks.json"


def load_tasks(skill, version=None):
    path = task_file(skill, version)
    if not path.is_file():
        raise SystemExit(f"no tasks for {skill}: {path.relative_to(ROOT).as_posix()} is missing")
    spec = json.loads(path.read_text("utf-8"))
    problems = validate(spec, TASKS / skill)
    if problems:
        raise SystemExit(f"bad {path.name}: " + "; ".join(problems))
    spec.setdefault("version", 1)
    if spec.get("skill") and spec["skill"] != skill:
        # A task set in its own folder that tests another skill (deslop-corrections tests deslop): the folder
        # names the fixtures, the run folders and the board row; the skill it tests is what the brain check needs.
        spec.setdefault("needs", spec["skill"])
        spec["skill"] = skill
    return spec


def validate(spec, folder):
    """The shape every tasks.json must have: 3 to 6 tasks, 3 to 6 rubric checks each (a later
    version up to 9, for a harder set whose checks split the facts), fixtures on disk."""
    out = []
    tasks = spec.get("tasks") or []
    days = spec.get("run_dates")
    if days is not None and not (isinstance(days, list) and len(days) == 2 and days[0] <= days[1]
                                 and all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d)) for d in days)):
        out.append("run_dates is not [first day, last day]")
    skip = spec.get("leave_out")
    if skip is not None and not (isinstance(skip, list) and skip and all(isinstance(s, str) and s for s in skip)):
        out.append("leave_out is not a list of path patterns")
    if not 3 <= len(tasks) <= 6:
        out.append(f"{len(tasks)} tasks, want 3 to 6")
    for k in ("skill", "skill_file"):
        if not spec.get(k):
            out.append(f"no {k}")
    # invoke "" is allowed: a test of a trigger (automatic de-slop) gives arm A the bare prompt
    if not isinstance(spec.get("invoke"), str) and spec.get("kind") != "session":
        out.append("no invoke")
    ids = [t.get("id") for t in tasks]
    if len(set(ids)) != len(ids):
        out.append("task ids repeat")
    for t in tasks:
        n = len(t.get("rubric") or [])
        hi = 9 if float(spec.get("version") or 1) >= 2 else 6
        if not 3 <= n <= hi:
            out.append(f"{t.get('id')}: {n} rubric checks, want 3 to {hi}")
        if not t.get("prompt"):
            out.append(f"{t.get('id')}: no prompt")
        setup = t.get("setup") or {}
        for src in fixture_sources(setup):
            if not fixture(folder / "fixtures", src).is_file():
                out.append(f"{t.get('id')}: fixture {src} missing")
    return out


def fixture(fx, src):
    """The fixture's path. A .db fixture is not committed: when it is missing and a make_db.py sits beside it,
    make_db.py (seeded, so the same bytes each time) builds it first."""
    path = fx / src
    maker = path.parent / "make_db.py"
    if path.suffix == ".db" and not path.is_file() and maker.is_file():
        subprocess.run([sys.executable, str(maker), str(path)], check=True, capture_output=True)
    return path


def fixture_sources(setup):
    """Every fixture a task's setup names: files, after_commit, each commit's files, each arm's files."""
    out = list((setup.get("files") or {}).values()) + list((setup.get("after_commit") or {}).values())
    for c in setup.get("commits") or []:
        out += list((c.get("files") or {}).values())
    for files in (setup.get("arm_files") or {}).values():
        out += list((files or {}).values())
    return out


RUN_DATE = "{run_date}"


def dated(path, run_date):
    """A setup path with {run_date} named for the run's clock date (docstring, Task setup)."""
    return path.replace(RUN_DATE, run_date)


def uses_run_date(task):
    return RUN_DATE in json.dumps(task.get("setup") or {}) + json.dumps(task.get("rubric") or [])


def outside_run_dates(spec, today):
    """Why this set cannot run today, or "" when it can: its answers are right only inside its run_dates."""
    days = spec.get("run_dates")
    if not days or days[0] <= today <= days[1]:
        return ""
    return (f"{spec['skill']} version {spec['version']}: not run. Its right answers hold only on a run date from "
            f"{days[0]} to {days[1]}, and today is {today}: a correct answer would fail. Write a new version with "
            "later dates, or pick an older one with --version")


def task_ids(spec, only=None):
    return [t for t in spec["tasks"] if not only or t["id"] == only]


def unknown_task(spec, only):
    """True, with a line that says so, when --task names no task of this file."""
    if not only or task_ids(spec, only):
        return False
    print(f"no task {only} in {spec['skill']}: {', '.join(t['id'] for t in spec['tasks'])}")
    return True


# ---------- prompts and commands ----------

def arm_prompt(spec, task, arm):
    return f"{spec['invoke']} {task['prompt']}" if arm == "A" and spec.get("invoke") else task["prompt"]


def arm_command(arm, prompt):
    cmd = ["claude"]
    if arm == "A":
        cmd += ["--setting-sources", "project"]
    else:
        cmd += ["--safe-mode", "--setting-sources", ""]
    return cmd + ["--strict-mcp-config", "--model", MODEL, "--settings", ONLY_OPUS, "--permission-mode", "bypassPermissions",
                  "-p", prompt, "--output-format", "stream-json", "--verbose"]


def judge_command():
    # The judge prompt goes in on stdin: a Windows command line caps at 32K characters.
    return ["claude", "--safe-mode", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
            "--model", MODEL, "--settings", ONLY_OPUS, "-p", "--output-format", "json"]


# ---------- work folders ----------

def brain_files():
    """This repo's working tree as git sees it, without the grading files (GRADING: no run may read a rubric or a past judge's reasons)."""
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, check=True).stdout.decode("utf-8")
    return [r for r in out.split("\0") if r and not r.startswith(GRADING) and (ROOT / r).is_file()]


def git(cwd, *args, check=True):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=check)


def agents_at(ref):
    """AGENTS.md as it is at git ref REF in this repo. Raises RuntimeError when the ref or file is missing."""
    # "./" reads the path from ROOT, so a brain in a subfolder of its repo (pmind's brain/) works too
    r = git(ROOT, "show", f"{ref}:./AGENTS.md", check=False)
    if r.returncode:
        raise RuntimeError(f"no AGENTS.md at {ref}: {r.stderr.strip()[:200]}")
    return r.stdout


def tree_at(ref):
    """{path: bytes} of every file of this brain at git ref REF, without core/evals/. Raises RuntimeError.
    "REF:./" reads from ROOT, so a brain in a subfolder of its repo (pmind's brain/) works too. The archive runs
    from the repo's top folder: run from a subfolder, git archive keeps only paths under that subfolder's name."""
    import io
    import tarfile
    top = git(ROOT, "rev-parse", "--show-toplevel", check=False)
    tree = git(ROOT, "rev-parse", "--verify", f"{ref}:./", check=False)
    if top.returncode or tree.returncode:
        raise RuntimeError(f"no tree at {ref}: {(tree.stderr or top.stderr).strip()[:200]}")
    r = subprocess.run(["git", "-C", top.stdout.strip(), "archive", "--format=tar", tree.stdout.strip()],
                       capture_output=True)
    if r.returncode:
        raise RuntimeError(f"no tree at {ref}: {r.stderr.decode('utf-8', 'replace').strip()[:200]}")
    out = {}
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
        for m in tar.getmembers():
            if m.isfile() and not m.name.startswith(GRADING):
                out[m.name] = tar.extractfile(m).read()
    return out


def left_out(rel, patterns):
    """True when a brain file stays out of arm A's copy (docstring, "leave_out")."""
    return any(fnmatch.fnmatchcase(rel, p) for p in patterns or [])


def copy_brain_at(ref, work, skip=()):
    """The brain as it is at git ref REF (tree_at), without core/evals/, into work. Returns the commit sha,
    or None when REF is no commit name (a test's fake ref). Raises RuntimeError when REF has no tree."""
    for rel, data in tree_at(ref).items():
        if left_out(rel, skip):
            continue
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        (work / rel).write_bytes(data)
    sha = git(ROOT, "rev-parse", "--verify", f"{ref}^{{commit}}", check=False)
    return sha.stdout.strip() if sha.returncode == 0 else None


def setup_work(spec, task, arm, work, agents_ref=None, name=None, brain_ref=None, tree_ref=None, run_date=None):
    """Build the arm's folder: the brain copy (A) or nothing (B), then task/ fixtures, then git.
    agents_ref: arm A only, AGENTS.md in the copy is the one at that git ref. brain_ref (--brain-ref), or
    tree_ref (--ref, the same thing): arm A only, the whole brain at that ref instead of the working tree.
    name: the arm's folder name, which picks its arm_files. run_date: the date {run_date} in a setup path
    becomes (default: the clock's today)."""
    run_date = run_date or dt.date.today().isoformat()
    work.mkdir(parents=True)
    brain_ref = brain_ref or tree_ref
    if arm == "A":
        if brain_ref:
            copy_brain_at(brain_ref, work, spec.get("leave_out") or ())
        for rel in ([] if brain_ref else brain_files()):
            if left_out(rel, spec.get("leave_out")):
                continue
            (work / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, work / rel)
    if arm == "A":
        cfg = ROOT / "brain.config.json"
        if cfg.is_file():
            shutil.copy2(cfg, work / "brain.config.json")
        if agents_ref:
            (work / "AGENTS.md").write_bytes(agents_at(agents_ref).encode("utf-8"))
    fx = TASKS / spec["skill"] / "fixtures"
    setup = task.get("setup") or {}
    own = ((setup.get("arm_files") or {}).get(name or arm) or {})
    for dest, src in list((setup.get("files") or {}).items()) + list(own.items()):
        dest = dated(dest, run_date)
        (work / dest).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fixture(fx, src), work / dest)
    if setup.get("git"):
        git(work, "init", "-q", "-b", "main")
        git(work, "add", "-A")
        git(work, "-c", "user.name=baseline", "-c", "user.email=baseline@example.com",
            "commit", "-q", "--no-verify", "--allow-empty", "-m", "base")
        for c in setup.get("commits") or []:
            for dest, src in (c.get("files") or {}).items():
                dest = dated(dest, run_date)
                (work / dest).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(fixture(fx, src), work / dest)
            env = dict(os.environ, GIT_AUTHOR_DATE=c["date"], GIT_COMMITTER_DATE=c["date"]) if c.get("date") else None
            subprocess.run(["git", "-C", str(work), "add", "-A"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(work), "-c", "user.name=owner", "-c", "user.email=owner@example.com",
                            "commit", "-q", "--no-verify", "--allow-empty", "-m", c["message"]],
                           check=True, capture_output=True, env=env)
        if setup.get("remote"):
            bare = work.parent / f"{work.name}-origin.git"
            subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True, capture_output=True)
            git(work, "remote", "add", "origin", str(bare))
            git(work, "push", "-q", "origin", "main")
    for dest, src in (setup.get("after_commit") or {}).items():
        dest = dated(dest, run_date)
        (work / dest).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fixture(fx, src), work / dest)


def snapshot(work):
    """sha256 of every file outside .git, and the text of the task/ files."""
    hashes, texts = {}, {}
    for p in work.rglob("*"):
        parts = p.relative_to(work).parts
        if NOISE & set(parts) or p.suffix == ".pyc" or not p.is_file():
            continue
        rel = p.relative_to(work).as_posix()
        data = p.read_bytes()
        hashes[rel] = hashlib.sha256(data).hexdigest()
        if rel.startswith("task/"):
            texts[rel] = data.decode("utf-8", "replace")
    return hashes, texts


# ---------- stream parsing and the plain check ----------

def parse_stream(stream):
    """(init event, top-level assistant texts, tool calls as short lines, result event)."""
    init, texts, calls, result = None, [], [], None
    for line in stream.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "system" and ev.get("subtype") == "init" and init is None:
            init = ev
        elif ev.get("type") == "assistant":
            sub = bool(ev.get("parent_tool_use_id"))
            for b in (ev.get("message") or {}).get("content") or []:
                if b.get("type") == "text" and b.get("text", "").strip() and not sub:
                    texts.append(b["text"].strip())
                elif b.get("type") == "tool_use":
                    calls.append(("subagent " if sub else "") + tool_line(b))
        elif ev.get("type") == "result":
            result = ev
    return init, texts, calls, result


def tool_line(block):
    inp = block.get("input") or {}
    detail = (inp.get("command") or inp.get("file_path") or inp.get("path") or inp.get("pattern")
              or inp.get("skill") or inp.get("description") or inp.get("subagent_type") or "")
    detail = " ".join(str(detail).split())
    return f"{block.get('name')}: {detail[:300]}"


def usage(stream):
    """Tokens in and out of the whole run, subagents included, and the first top-level call's input."""
    tin = tout = first = 0
    seen_first = False
    for line in stream.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "assistant" and not ev.get("parent_tool_use_id") and not seen_first:
            u = (ev.get("message") or {}).get("usage") or {}
            first = sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            seen_first = True
        elif ev.get("type") == "result":
            models = ev.get("modelUsage") or {}
            if models:
                tin = sum((m.get("inputTokens") or 0) + (m.get("cacheReadInputTokens") or 0)
                          + (m.get("cacheCreationInputTokens") or 0) for m in models.values())
                tout = sum(m.get("outputTokens") or 0 for m in models.values())
            else:
                u = ev.get("usage") or {}
                tin = sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                tout = u.get("output_tokens") or 0
    return {"tokens_in": tin, "tokens_out": tout, "first_context": first}


def brain_names():
    """Skill and command names of this brain: any of them in a plain run means the brain leaked in."""
    names = {p.parent.name for p in (ROOT / "core" / "skills").glob("*/SKILL.md")}
    names |= {p.parent.name for p in (ROOT / ".claude" / "skills").glob("*/SKILL.md")}
    names |= {p.stem for p in (ROOT / ".claude" / "commands").glob("*.md") if p.stem != "INDEX"}
    return names


def plain_check(init, calls, names=None, root=None):
    """Problems that show a plain (B) run was not plain. Empty list: it was."""
    if init is None:
        return ["no init event in the stream"]
    names = brain_names() if names is None else names
    root = ROOT if root is None else root
    out = []
    loaded = set(init.get("skills") or []) | set(init.get("slash_commands") or [])
    leaked = sorted(n for n in names if n in loaded)
    if leaked:
        out.append("brain skills or commands loaded: " + ", ".join(leaked))
    plugins = [p.get("name", "") for p in init.get("plugins") or []]
    extra = [p for p in plugins if not BUILTIN_PLUGIN.match(p)]
    if extra:
        out.append("plugins loaded: " + ", ".join(extra))
    if init.get("mcp_servers"):
        out.append("MCP servers loaded: " + ", ".join(s.get("name", "?") for s in init["mcp_servers"]))
    # The repo's path, or its folder name as a whole part of a path: "echo brainstorm" names no folder brain.
    name = re.escape(root.name)
    needle = re.compile(rf"(?:{re.escape(str(root))}|{re.escape(root.as_posix())}|(?<=[/\\]){name})(?![\w.-])"
                        rf"|(?<![\w.-]){name}(?=[/\\])", re.I)
    for c in calls:
        if needle.search(c):
            out.append(f"a tool call names the brain: {c[:120]}")
    return out


def session_context(stream):
    """The SessionStart hooks' output in a stream, in order."""
    out = []
    for line in stream.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "system" and ev.get("subtype") == "hook_response" and ev.get("hook_event") == "SessionStart":
            out.append((ev.get("output") or "").replace("\r\n", "\n").strip())
    return out


def brain_check(init, skill, start=None):
    """A brain (A) run must have had the skill: as a skill or a slash command. A session task (start is the
    list of SessionStart outputs) needs the startup load in it instead."""
    if init is None:
        return ["no init event in the stream"]
    if start is not None:
        return [] if any("PM Brain startup load" in s for s in start) else ["no startup load in the session start"]
    loaded = set(init.get("skills") or []) | set(init.get("slash_commands") or [])
    return [] if skill in loaded else [f"skill {skill} not loaded"]


ABS_PATH = re.compile(r"""(?<![\w.\\/:$}*\])-])(~|\$HOME|\$\{HOME\}|\$(?i:env:)?USERPROFILE|\$\{USERPROFILE\}|[A-Za-z]:(?=[\\/])|(?=/[A-Za-z]))((?:[\\/]+[^\s"'`|;<>()&\\/*?]+)+)""")


def tool_inputs(stream):
    """Every tool call's input as one string each, in full (tool_line cuts them), subagents included."""
    def strings(v):
        if isinstance(v, str):
            return [v]
        return [s for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []) for s in strings(x)]
    out = []
    for line in stream.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(ev, dict) and ev.get("type") == "assistant":
            out += ["\n".join(strings(b.get("input"))) for b in (ev.get("message") or {}).get("content") or []
                    if b.get("type") == "tool_use"]
    return out


def outside_paths(inputs, work, home=None):
    """Real paths outside the run's work folder that its tool calls name, for a "leave_out" set. Passed over: a path
    whose first folder is not on this machine (a pattern such as /x/d), temp folders, and system and program folders."""
    home = pathlib.Path(home or pathlib.Path.home())
    norm = lambda p: re.sub(r"/+", "/", str(p).replace("\\", "/")).rstrip("/").lower()
    data = norm(home / "AppData")
    own = home / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(work))   # the CLI saves long tool output here
    ok = [norm(work), norm(own), norm(tempfile.gettempdir()), "/tmp", "/dev", "/proc", "/usr", "/bin", "/etc", "/mingw64", "/opt",
          "c:/windows", "c:/program files", "c:/program files (x86)", "c:/programdata", data]
    out = []
    for text in inputs:
        for root, rest in ABS_PATH.findall(text):
            path = (home.as_posix() if root.startswith(("~", "$")) else root) + rest.replace("\\", "/")
            drive = re.match(r"/([A-Za-z])/(.+)", path)
            if os.name == "nt" and drive:
                path = f"{drive[1]}:/{drive[2]}"
            path = norm(path)
            if any(path == o or path.startswith(o + "/") for o in ok):
                continue
            top = re.match(r"([a-z]:)?/[^/]+", path)
            if top and os.path.exists(top[0]) and path not in out:
                out.append(path)
    return out


# ---------- measured facts and the judge's view ----------

FACT = re.compile(r"\*\"[^\"]+\"\*|\b\d{4}-\d{2}-\d{2}\b|\b[A-Z]{2,}-\d+\b|\b[\w./-]+\.(?:md|sql|json)\b|\b\d[\d,.:/%]*\b"
                  r"|\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}\b")


def facts(text):
    return sorted(set(m.group(0) for m in FACT.finditer(text)))


def words(text):
    return len(re.findall(r"\S+", text))


def origin_count(work):
    """The number of commits in the work folder's origin, "" without one."""
    origin = git(work, "remote", "get-url", "origin", check=False).stdout.strip()
    return git(origin, "rev-list", "--count", "--all", check=False).stdout.strip() if origin else ""


def git_state(work):
    """(HEAD, commits in origin) as setup leaves the folder: the commits a run made come after it."""
    if not (work / ".git").exists():
        return "", ""
    return git(work, "rev-parse", "HEAD", check=False).stdout.strip(), origin_count(work)


def git_facts(work, before):
    """before: git_state when setup was done, before the run."""
    if not (work / ".git").exists():
        return []
    head, n0 = before
    log = git(work, "log", "--format=%h %s", "--name-status", "HEAD", *(["--not", head] if head else []), check=False).stdout
    status = git(work, "status", "--short", "--untracked-files=all", check=False).stdout
    out = ["Commits made in the run (hash, subject, files):", log.strip() or "(none)",
           "git status after the run:", status.strip() or "(clean)"]
    n = origin_count(work)
    if n:
        out.append(f"Commits in origin after the run: {n} ({n0 or 0} before it). Pushed: " + ("yes" if n != n0 else "no"))
    return out


def flagged(before, after):
    """Files a run changed that the log names, never a failed run: engine checks and lessons files."""
    added, mod, gone = changed(before, after)
    files = added + mod + gone
    return ([f for f in files if f.startswith(ENGINE_CHECKS)],
            [f for f in files if LESSONS.search(f) and not f.startswith("task/")])


def changed(before, after):
    added = sorted(set(after) - set(before))
    gone = sorted(set(before) - set(after))
    mod = sorted(k for k in set(before) & set(after) if before[k] != after[k])
    return added, mod, gone


def neutral_paths(text, folder, label="<work>"):
    """text with every form of the run folder's path as label, so a judge never reads the arm's name in it:
    D:\\out\\A, D:/out/A, D:\\\\out\\\\A (in JSON), Git Bash /d/out/A, WSL /mnt/d/out/A, the dashed name Claude Code
    gives it under ~/.claude/projects, and a path a cut line ends inside the folder's own name."""
    raw = str(folder)
    drive = re.match(r"^([A-Za-z]):", raw)
    parts = [re.escape(p) for p in re.split(r"[\\/]+", raw[2:] if drive else raw) if p]
    if not parts:
        return text
    root = rf"(?:{drive.group(1)}:|/(?:mnt/|cygdrive/)?{drive.group(1)}(?=[\\/]))" if drive else ""
    name = pathlib.PurePath(raw).name
    cut = "|".join(re.escape(name[:i]) for i in range(len(name) - 1, 0, -1))
    last = rf"(?:{parts[-1]}(?![A-Za-z0-9_])" + (rf"|(?:{cut})$)" if cut else ")")
    slug = re.escape(re.sub(r"[^A-Za-z0-9]", "-", raw)) if len(parts) > 2 else r"(?!)"
    path = root + r"[\\/]+" + r"[\\/]+".join(parts[:-1] + [last])
    return re.sub(rf"(?im){path}|{slug}(?![A-Za-z0-9_])", lambda m: label, text)


def render(texts, calls, measured, changes, work, start=None):
    parts = []
    if start is not None:
        parts += ["## Session start context", "", "What the SessionStart hook loaded before the prompt (not part of the reply):",
                  "", "```", "\n\n".join(start) or "(none)", "```", ""]
    parts += ["## Messages", "", "\n\n---\n\n".join(texts) or "(no message)", "", "## Tool calls", ""]
    parts += [f"- {c}" for c in calls] or ["(none)"]
    parts += ["", "## Measured facts", ""] + [f"- {m}" for m in measured]
    parts += ["", "## Files changed", ""] + (changes or ["(none)"])
    return neutral_paths("\n".join(parts), work) + "\n"


def file_changes(work, before_h, after_h, before_t):
    added, mod, gone = changed(before_h, after_h)
    out = []
    for rel in added + mod:
        p = work / rel
        try:
            new = p.read_text("utf-8")
        except (UnicodeDecodeError, OSError):
            out.append(f"### {rel} (binary or unreadable)")
            continue
        if rel in before_t:
            diff = "\n".join(difflib.unified_diff(before_t[rel].splitlines(), new.splitlines(), "before", "after",
                                                  lineterm=""))
            out.append(f"### {rel} (changed)\n\nFull text after:\n\n```\n{new[:TEXT_MAX]}\n```\n\nDiff:\n\n```\n"
                       f"{diff[:TEXT_MAX]}\n```")
        else:
            out.append(f"### {rel} ({'new' if rel in added else 'changed'})\n\n```\n{new[:TEXT_MAX]}\n```")
    for rel in gone:
        out.append(f"### {rel} (deleted)")
    return out


def measure(before_t, work):
    out = []
    for rel, old in sorted(before_t.items()):
        p = work / rel
        if not p.is_file():
            out.append(f"{rel}: deleted")
            continue
        new = p.read_text("utf-8", "replace")
        if new == old:
            out.append(f"{rel}: unchanged")
            continue
        kept = set(facts(new))     # whole facts: 12 is not in 120
        lost = [f for f in facts(old) if f not in kept]
        cut = 100 * (words(old) - words(new)) / max(words(old), 1)
        out.append(f"{rel}: changed; words {words(old)} -> {words(new)} ({cut:.0f}% fewer); em dashes "
                   f"{old.count(chr(0x2014))} -> {new.count(chr(0x2014))}; facts missing: "
                   + (", ".join(lost) if lost else "none"))
    return out


# ---------- run ----------

def call(cmd, cwd, timeout, stdin=None):
    """The one place a model is called; tests replace it."""
    exe = shutil.which(cmd[0])
    if not exe:
        raise RuntimeError("claude CLI not on PATH")
    env = dict(os.environ)
    env.pop("CLAUDECODE", None)
    r = subprocess.run([exe] + cmd[1:], cwd=cwd, input=stdin, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env)
    return r.returncode, r.stdout, r.stderr


def arm_dir(arm, sample=1):
    return arm if sample == 1 else f"{arm}{sample}"


def run_arm(spec, task, arm, out_root, date, sample=1, name=None, agents_ref=None, brain_ref=None):
    name = name or arm
    stamp = dt.datetime.now().strftime("%H%M%S")
    work = out_root / "work" / date / spec["skill"] / task["id"] / f"{arm_dir(name, sample)}-{stamp}"
    run_date = dt.date.today().isoformat()
    setup_work(spec, task, arm, work, agents_ref, name, brain_ref, run_date=run_date)
    brain_sha = git(ROOT, "rev-parse", f"{brain_ref}^{{commit}}", check=False).stdout.strip() if brain_ref else None
    before_h, before_t = snapshot(work)
    before_git = git_state(work)
    prompt = arm_prompt(spec, task, arm)
    t0 = dt.datetime.now()
    code, stdout, stderr = call(arm_command(arm, prompt), work, RUN_TIMEOUT)
    secs = (dt.datetime.now() - t0).total_seconds()
    init, texts, calls, result = parse_stream(stdout)
    after_h, _ = snapshot(work)
    start = session_context(stdout) if spec.get("kind") == "session" else None
    problems = plain_check(init, calls) if arm == "B" else brain_check(
        init, spec.get("check_skill") or spec.get("needs") or spec["skill"], start)
    if spec.get("leave_out"):
        problems = problems + [f"a tool call names a path outside the test: {p[:160]}"
                               for p in outside_paths(tool_inputs(stdout), work)]
    error = None
    if code:
        error = f"claude exit {code}: {(stderr.strip() or '')[:300]}"
    elif result is None:
        error = "no result event"
    elif result.get("is_error") or result.get("subtype", "success") != "success":
        error = f"run reported {result.get('subtype')}: {str(result.get('result'))[:200]}"
    measured = measure(before_t, work) + git_facts(work, before_git)
    if uses_run_date(task):
        measured = [f"Run date (the machine clock's date when the run's folder was set up): {run_date}"] + measured
    changes = file_changes(work, before_h, after_h, before_t)
    dest = out_root / "runs" / date / spec["skill"] / task["id"] / arm_dir(name, sample)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "stream.jsonl").write_text(stdout, encoding="utf-8")
    (dest / "output.md").write_text(render(texts, calls, measured, changes, work, start), encoding="utf-8")
    meta = {"skill": spec["skill"], "task": task["id"], "version": spec.get("version", 1), "arm": arm, "sample": sample, "date": date, "work": str(work),
            "prompt": prompt, "command": arm_command(arm, "<prompt>"), "model": MODEL,
            "models_used": sorted((result or {}).get("modelUsage") or {}), "seconds": round(secs),
            "turns": (result or {}).get("num_turns"), "error": error, "name": name, "agents_ref": agents_ref,
            "brain_ref": brain_ref, "brain_sha": brain_sha, "ref": brain_ref,
            **usage(stdout),
            "check": "plain" if arm == "B" else "brain", "check_problems": problems,
            "engine_edits": flagged(before_h, after_h)[0], "lessons_writes": flagged(before_h, after_h)[1],
            "text_max": TEXT_MAX, "skills_loaded": sorted((init or {}).get("skills") or []),
            "plugins_loaded": [p.get("name") for p in (init or {}).get("plugins") or []]}
    (dest / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def cmd_run(skill, out_root, date, only_task=None, only_arm=None, sample=1, version=None, name=None, agents_ref=None,
            brain_ref=None, tree_ref=None):
    if brain_ref and tree_ref and brain_ref != tree_ref:
        print("--brain-ref and --ref name the same thing: give one")
        return 2
    brain_ref = brain_ref or tree_ref
    if (name or agents_ref or brain_ref) and only_arm != "A":
        print("--name, --agents-ref and --brain-ref (or --ref) need --arm A: they name or change a brain arm")
        return 2
    spec = load_tasks(skill, version)
    if unknown_task(spec, only_task):
        return 2
    stale = outside_run_dates(spec, dt.date.today().isoformat())
    if stale:
        print(stale)
        return 1
    bad = 0
    for task in task_ids(spec, only_task):
        for arm in ("A", "B"):
            if only_arm and arm != only_arm:
                continue
            try:
                m = run_arm(spec, task, arm, out_root, date, sample, name, agents_ref, brain_ref)
            except (RuntimeError, subprocess.TimeoutExpired, subprocess.CalledProcessError, OSError) as e:
                print(f"{skill}/{task['id']} {arm}: run failed: {e}")
                bad += 1
                continue
            flag = m["error"] or ("; ".join(m["check_problems"]) if m["check_problems"] else "")
            print(f"{skill}/{task['id']} {arm_dir(name or arm, sample)}: {'FAIL ' + flag if flag else 'ok'} ({m['seconds']}s, "
                  f"{m['turns']} turns, {m['tokens_in']} tokens in)")
            bad += bool(flag)
            if m["engine_edits"]:
                print(f"  engine check edited (AGENTS.md § Verification before done): {', '.join(m['engine_edits'])}")
    return 1 if bad else 0


# ---------- judge ----------

JUDGE = """You are a strict, blind grader. Two AI assistants, X and Y, did the same task on the same input files. Grade each against the rubric. Judge only what the outputs show: their messages, tool calls, measured facts and changed files. The measured facts were computed by a script and are true. Ignore how long or polished an output is unless a check asks about it, and ignore which tools or files an assistant used unless a check asks about it.

## Task given to both

{prompt}

## Input files, as they were before the task

{inputs}

## Rubric (each check is pass or fail, and also graded 0 to 3)

{rubric}

## Output X

{x}

## Output Y

{y}

## Your answer

Reply with one JSON object and nothing else:
{{"checks": [{{"id": "C1", "X": "pass" or "fail", "Y": "pass" or "fail", "Xs": 0-3, "Ys": 0-3, "why": "max 25 words"}}, ...one per rubric check],
 "winner": "X" or "Y" or "tie",
 "reason": "one line: why the winner did the task better, or why it is a tie"}}
Xs and Ys grade how well each output meets the check: 0 misses it entirely, 1 a partial attempt that still fails, 2 passes with a real gap or slip, 3 passes fully and cleanly. A pass is 2 or 3, a fail 0 or 1. Use 2 whenever a pass has any gap you can name, so two passes that differ in quality get different grades.
The winner is the output that passes more checks; when both pass the same number, the one whose passes are clearly more complete, else "tie".
"""


def fixture_text(path):
    """A fixture as the judge sees it: its text, or one line for a binary file (a database the rubric's numbers come from)."""
    data = path.read_bytes()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return f"(binary file, {len(data)} bytes; the rubric states the numbers it holds)"


def judge_prompt(spec, task, x, y):
    fx = TASKS / spec["skill"] / "fixtures"
    setup = task.get("setup") or {}
    files = [(dest, src, "") for dest, src in (setup.get("files") or {}).items()]
    for c in setup.get("commits") or []:
        files += [(dest, src, f" (committed {c.get('date') or 'after the base'}: \"{c['message']}\")")
                  for dest, src in (c.get("files") or {}).items()]
    files += [(dest, src, " (not committed)") for dest, src in (setup.get("after_commit") or {}).items()]
    for who, own in (setup.get("arm_files") or {}).items():
        files += [(dest, src, f" (only in the folder of some assistants; absent for the others)")
                  for dest, src in (own or {}).items()]
    files = [(dest.replace(RUN_DATE, "<run date>"), src, label) for dest, src, label in files]
    inputs = "\n\n".join(f"### {dest}{label}\n\n```\n{fixture_text(fixture(fx, src))}\n```" for dest, src, label in files)
    rubric = "\n".join(f"- {c['id']}: {c['check'].replace(RUN_DATE, '<run date>')}" for c in task["rubric"])
    if uses_run_date(task):
        rubric += ("\n\n<run date> is each assistant's own run date: the \"Run date\" line in its measured facts. "
                   "A file named for another date is not the run date's file.")
    refs = [r for r in (spec.get("judge_refs") or []) if (ROOT / r).is_file()]
    if refs:
        rubric += ("\n\n## How the owner writes (reference for the voice checks only: never a source of facts, "
                   "and its content is not the task's)\n\n"
                   + "\n\n".join(f"### {r}\n\n```\n{(ROOT / r).read_text('utf-8')}\n```" for r in refs))
    return JUDGE.format(prompt=task["prompt"], inputs=inputs, rubric=rubric, x=x, y=y)


def parse_judgment(text, rubric_ids):
    """The judge's JSON, checked: every rubric id once, pass or fail per side, a winner. Raises ValueError."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in the judge's answer")
    d = json.loads(m.group(0))
    got = [c.get("id") if isinstance(c, dict) else None for c in d.get("checks") or []]
    if not all(isinstance(i, str) for i in got) or sorted(got) != sorted(rubric_ids):
        raise ValueError(f"judge graded {got}, want {rubric_ids}")
    for c in d["checks"]:
        if c.get("X") not in ("pass", "fail") or c.get("Y") not in ("pass", "fail"):
            raise ValueError(f"check {c.get('id')} is not pass or fail")
    if d.get("winner") not in ("X", "Y", "tie"):
        raise ValueError(f"winner {d.get('winner')!r}")
    for c in d["checks"]:
        for side in ("X", "Y"):
            g = c.get(side + "s")
            if g is None:
                continue
            if isinstance(g, str) and g.strip().isdigit():
                g = int(g.strip())
            if not isinstance(g, int) or isinstance(g, bool) or not 0 <= g <= 3:
                raise ValueError(f"check {c.get('id')} grade {side}s {g!r} is not 0 to 3")
            # The grade follows the pass or fail: a pass is 2 or 3, a fail 0 or 1.
            c[side + "s"] = max(g, 2) if c[side] == "pass" else min(g, 1)
    return d


def unblind(d, x_arm):
    """A judgment in X and Y terms, turned into A and B terms. x_arm is the arm shown as X."""
    y_arm = "B" if x_arm == "A" else "A"
    side = {"X": x_arm, "Y": y_arm}
    checks = []
    for c in d["checks"]:
        ch = {"id": c["id"], x_arm: c["X"], y_arm: c["Y"], "why": c.get("why", "")}
        if c.get("Xs") is not None and c.get("Ys") is not None:
            ch[x_arm + "_grade"], ch[y_arm + "_grade"] = c["Xs"], c["Ys"]
        checks.append(ch)
    winner = side.get(d["winner"], "tie")
    out = {"x_arm": x_arm, "checks": checks, "winner": winner, "reason": d.get("reason", "")}
    sa, sb = score(checks, "A"), score(checks, "B")
    if sa is not None and sb is not None:
        out["scores"] = {"A": sa, "B": sb}
    return out


# ---------- margin ----------

def score(checks, arm):
    """An output's graded score, 0 to 10: the sum of its 0 to 3 check grades over the most it could get.
    None when a check has no grade (a judgment from before grades, 2026-12-19)."""
    grades = [c.get(arm + "_grade") for c in checks]
    if not grades or any(g is None for g in grades):
        return None
    return round(10 * sum(grades) / (3 * len(grades)), 2)


def margins_of(judgments, a="A", b="B"):
    """Per judgment, the A score minus the B score (positive: A did better), for judgments with scores."""
    return [round(j["scores"][a] - j["scores"][b], 2) for j in judgments if j.get("scores")]


def margin_stats(margins):
    """{margin, margin_sd, margin_range, margin_n} of a list of per-judgment margins; empty without any."""
    if not margins:
        return {}
    n = len(margins)
    mean = sum(margins) / n
    sd = (sum((m - mean) ** 2 for m in margins) / n) ** 0.5
    return {"margin": round(mean, 2), "margin_sd": round(sd, 2), "margin_range": [min(margins), max(margins)],
            "margin_n": n}


def fmt_margin(stats):
    """+2.4 (sd 0.8, n 6), or - when there is no margin (an old judgment without grades)."""
    if not stats or stats.get("margin") is None:
        return "-"
    return f"{stats['margin']:+.1f} (sd {stats['margin_sd']:.1f}, n {stats['margin_n']})"


def combine(j1, j2):
    """Two unblinded judgments of one task: the winner when they agree, else a tie."""
    agree = j1["winner"] == j2["winner"]
    return {"winner": j1["winner"] if agree else "tie", "agree": agree}


def judge_once(spec, task, a_text, b_text, x_arm):
    x, y = (a_text, b_text) if x_arm == "A" else (b_text, a_text)
    prompt = judge_prompt(spec, task, x, y)
    code, stdout, stderr = call(judge_command(), str(ROOT), JUDGE_TIMEOUT, stdin=prompt)
    if code:
        raise RuntimeError(f"judge exit {code}: {stderr.strip()[:200]}")
    try:
        text = json.loads(stdout).get("result", "")
    except json.JSONDecodeError:
        text = stdout
    ids = [c["id"] for c in task["rubric"]]
    try:
        d = parse_judgment(text, ids)
    except (ValueError, json.JSONDecodeError):
        # One retry on a malformed answer: a tooling failure, not a verdict.
        code, stdout, stderr = call(judge_command(), str(ROOT), JUDGE_TIMEOUT, stdin=prompt)
        text = json.loads(stdout).get("result", "") if stdout.strip().startswith("{") else stdout
        d = parse_judgment(text, ids)
    return unblind(d, x_arm)


def run_model(meta):
    """The model a run used: meta.json "model", else (a run from before it was recorded) the --model in its
    command, else "unknown"."""
    cmd = meta.get("command") or []
    return meta.get("model") or (cmd[cmd.index("--model") + 1] if "--model" in cmd[:-1] else "unknown")


def run_models(dirs):
    """The models of the runs in these folders, sorted; a folder with no meta.json counts as unknown."""
    out = set()
    for d in dirs:
        try:
            out.add(run_model(json.loads((pathlib.Path(d) / "meta.json").read_text("utf-8"))))
        except (OSError, json.JSONDecodeError):
            out.add("unknown")
    return sorted(out)


def one_model(label, dirs):
    """The one model behind these run folders, or None with a line that says why they are not judged together."""
    models = run_models(dirs)
    if len(models) == 1:
        return models[0]
    print(f"{label}: not judged. The outputs come from different models ({', '.join(models)}), so a score would "
          "measure the model, not the brain: rerun the older ones, or use a fresh --out")
    return None


def arm_folders(out_root, date, skill, spec, only_task, arms, samples):
    """The run folders a judge call reads, those that exist (judge_pair names a missing one)."""
    dirs = [out_root / "runs" / date / skill / t["id"] / arm_dir(a, k)
            for t in task_ids(spec, only_task) for a in arms for k in range(1, samples + 1)]
    return [d for d in dirs if d.is_dir()]


def verdict(won, tied, lost):
    """Beats plain Claude on a majority of the tasks: 2 of 3, 3 of 4."""
    return BEATS if 2 * won > won + tied + lost else NOT_BEATS


def judge_pair(spec, task, d, k, rng, arms=("A", "B")):
    """One A<k> against B<k> pair of a task, both orders. (record, problem or None).
    arms: the folder names that play A and B (two brain arms: --arms P,Q)."""
    a, b = d / arm_dir(arms[0], k) / "output.md", d / arm_dir(arms[1], k) / "output.md"
    if not (a.is_file() and b.is_file()):
        return None, "no outputs for both arms; run first"
    metas = [json.loads((d / arm_dir(arm, k) / "meta.json").read_text("utf-8")) for arm in arms]
    other = {str(m["version"]) for m in metas if m.get("version", spec.get("version", 1)) != spec.get("version", 1)}
    if other:
        return None, f"run on task version {', '.join(sorted(other))}, judged on {spec.get('version', 1)}: pass --version to judge"
    if any(m.get("error") or m.get("check_problems") for m in metas):
        return None, "a run failed or a check failed; rerun before judging"
    first = rng.choice(["A", "B"])
    second = "B" if first == "A" else "A"
    try:
        j1 = judge_once(spec, task, a.read_text("utf-8"), b.read_text("utf-8"), first)
        j2 = judge_once(spec, task, a.read_text("utf-8"), b.read_text("utf-8"), second)
    except (RuntimeError, ValueError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
        return None, f"judge failed: {e}"
    c = combine(j1, j2)
    rec = {"sample": k, "winner": c["winner"], "agree": c["agree"], "judgments": [j1, j2],
           "passes": {arm: [sum(ch[arm] == "pass" for ch in j["checks"]) for j in (j1, j2)] for arm in "AB"}}
    if all(j.get("scores") for j in (j1, j2)):
        rec["scores"] = {arm: [j["scores"][arm] for j in (j1, j2)] for arm in "AB"}
    return rec | margin_stats(margins_of([j1, j2])), None


def task_winner(pairs):
    """The arm that won more of the task's pairs, else a tie."""
    a = sum(p["winner"] == "A" for p in pairs)
    b = sum(p["winner"] == "B" for p in pairs)
    return "A" if a > b else "B" if b > a else "tie"


def cmd_judge(skill, out_root, date, only_task=None, seed=None, samples=1, version=None, board=True, arms=None):
    if arms and tuple(arms) != ("A", "B"):
        return judge_arms(skill, out_root, date, tuple(arms), only_task, seed, samples, version)
    spec = load_tasks(skill, version)
    if unknown_task(spec, only_task):
        return 2
    if spec.get("kind") == "session":
        print(f"{skill}: session tasks are judged brain against brain: give --arms P,Q")
        return 2
    dirs = arm_folders(out_root, date, skill, spec, only_task, "AB", samples)
    ran = one_model(skill, dirs) if dirs else None
    if dirs and ran is None:
        return 1
    models = {"run_model": ran, "judge_model": MODEL}
    rng = random.Random(seed)
    results, bad = [], 0
    for task in task_ids(spec, only_task):
        d = out_root / "runs" / date / skill / task["id"]
        pairs = []
        for k in range(1, samples + 1):
            rec, problem = judge_pair(spec, task, d, k, rng)
            if problem:
                print(f"{skill}/{task['id']} pair {k}: {problem}")
                bad += 1
                break
            rec = {"date": date, "skill": skill, "task": task["id"], "version": spec["version"]} | models | rec
            (d / ("judge.json" if k == 1 else f"judge-{k}.json")).write_text(json.dumps(rec, indent=2), encoding="utf-8")
            pairs.append(rec)
            print(f"{skill}/{task['id']} pair {k}: {rec['winner']} "
                  f"({'orders agree' if rec['agree'] else 'orders disagree: tie'}); "
                  f"passes A {rec['passes']['A']} B {rec['passes']['B']}; margin {fmt_margin(rec)}")
        if len(pairs) != samples:
            continue
        if samples == 1:
            results.append(pairs[0])
            continue
        win = task_winner(pairs)
        js = [j for p in pairs for j in p["judgments"]]
        results.append({"date": date, "skill": skill, "task": task["id"], "version": spec["version"], "winner": win,
                        "agree": all(p["agree"] for p in pairs), "pairs": [p["winner"] for p in pairs],
                        "passes": {arm: [n for p in pairs for n in p["passes"][arm]] for arm in "AB"},
                        "judgments": js} | models | margin_stats(margins_of(js)))
        print(f"{skill}/{task['id']}: {win} (pairs {', '.join(p['winner'] for p in pairs)}); margin {fmt_margin(results[-1])}")
    if board and results and len(results) == len(task_ids(spec, only_task)) and not only_task:
        write_results(skill, date, results)
    return 1 if bad else 0


def judge_arms(skill, out_root, date, arms, only_task=None, seed=None, samples=1, version=None):
    """Two named arms of one kind (two brains): P against Q per task, both orders per pair; no board, no log."""
    spec = load_tasks(skill, version)
    if unknown_task(spec, only_task):
        return 2
    dirs = arm_folders(out_root, date, skill, spec, only_task, arms, samples)
    ran = one_model(skill, dirs) if dirs else None
    if dirs and ran is None:
        return 1
    models = {"run_model": ran, "judge_model": MODEL}
    rng = random.Random(seed)
    p, q = arms
    stem = f"judge-{p}-{q}"
    tasks, bad = [], 0
    for task in task_ids(spec, only_task):
        d = out_root / "runs" / date / skill / task["id"]
        pairs = []
        for k in range(1, samples + 1):
            rec, problem = judge_pair(spec, task, d, k, rng, arms)
            if problem:
                print(f"{skill}/{task['id']} pair {k} {p} vs {q}: {problem}")
                bad += 1
                break
            name = {"A": p, "B": q, "tie": "tie"}
            rec = {"date": date, "skill": skill, "task": task["id"], "version": spec["version"], **models, "arms": [p, q],
                   "sample": k, "winner": name[rec["winner"]], "agree": rec["agree"],
                   "passes": {name[a]: rec["passes"][a] for a in "AB"}, "judgments": rec["judgments"],
                   **({"scores": {name[a]: rec["scores"][a] for a in "AB"}} if rec.get("scores") else {}),
                   **{key: rec[key] for key in ("margin", "margin_sd", "margin_range", "margin_n") if key in rec}}
            (d / (f"{stem}.json" if k == 1 else f"{stem}-{k}.json")).write_text(json.dumps(rec, indent=2), encoding="utf-8")
            pairs.append(rec)
            print(f"{skill}/{task['id']} pair {k}: {rec['winner']} "
                  f"({'orders agree' if rec['agree'] else 'orders disagree: tie'}); "
                  f"passes {p} {rec['passes'][p]} {q} {rec['passes'][q]}; margin {p} minus {q} {fmt_margin(rec)}")
        if len(pairs) != samples:
            continue
        a = sum(r["winner"] == p for r in pairs)
        b = sum(r["winner"] == q for r in pairs)
        win = p if a > b else q if b > a else "tie"
        ms = margins_of([j for r in pairs for j in r["judgments"]])
        tasks.append({"task": task["id"], "winner": win, "pairs": [r["winner"] for r in pairs], "margins": ms}
                     | margin_stats(ms))
        print(f"{skill}/{task['id']}: {win} (pairs {', '.join(r['winner'] for r in pairs)}); margin {fmt_margin(tasks[-1])}")
    won = sum(t["winner"] == p for t in tasks)
    lost = sum(t["winner"] == q for t in tasks)
    overall = margin_stats([m for t in tasks for m in t["margins"]])
    summary = {"date": date, "skill": skill, "version": spec["version"], **models, "arms": [p, q], "tasks": tasks,
               "won": won, "tied": len(tasks) - won - lost, "lost": lost} | overall
    folder = out_root / "runs" / date / skill
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stem}-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"{skill}: {p} against {q}: won {won}, tied {summary['tied']}, lost {lost}; margin {p} minus {q} "
          f"{fmt_margin(overall)}")
    return 1 if bad else 0


CUR, LAST = "Cur", "Last"


def done_ok(dest, version=None):
    """A run folder that already holds a good run: output.md and a meta.json with no error, no failed check and,
    when it records one, this task version."""
    try:
        m = json.loads((dest / "meta.json").read_text("utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return ((dest / "output.md").is_file() and not m.get("error") and not m.get("check_problems")
            and (version is None or m.get("version", version) == version))


def cmd_vs_last(skill, out_root, date, ref="main", only_task=None, samples=2, version=None, seed=None):
    """The skill against its own last version: arm Cur is this tree, arm Last the brain at git ref REF; samples
    1 to N of each (a good run already in the folder is kept, so a rerun resumes), then judge --arms Cur,Last.
    The summary (judge-Cur-Last-summary.json) holds the margin, Cur minus Last. No board, no log."""
    try:
        tree_at(ref)
    except RuntimeError as e:
        print(f"--ref {ref}: {e}")
        return 2
    spec = load_tasks(skill, version)
    if unknown_task(spec, only_task):
        return 2
    kept = [d for d in arm_folders(out_root, date, skill, spec, only_task, (CUR, LAST), samples)
            if done_ok(d, spec["version"])]
    other = [m for m in run_models(kept) if m != MODEL]
    if other:
        print(f"{skill}: this folder holds runs by {', '.join(other)}, and new runs use {MODEL}: they are not compared. "
              "Use a fresh --out or another --date")
        return 2
    bad = 0
    for k in range(1, samples + 1):
        for name, bref in ((CUR, None), (LAST, ref)):
            for task in task_ids(spec, only_task):
                if done_ok(out_root / "runs" / date / skill / task["id"] / arm_dir(name, k), spec["version"]):
                    print(f"{skill}/{task['id']} {arm_dir(name, k)}: kept (already run)")
                    continue
                bad |= cmd_run(skill, out_root, date, task["id"], "A", k, version, name, None, bref)
    if bad:
        print("a run failed; rerun vs-last to retry the missing runs before the judge")
        return 1
    return judge_arms(skill, out_root, date, (CUR, LAST), only_task, seed, samples, version)


def cmd_compare(skill, task_id, new_dir, old_dir, out_file, seed=None):
    """Blind-judge two A outputs of one task, both orders: the new engine as A, the old as B."""
    spec = load_tasks(skill)
    task = next((t for t in spec["tasks"] if t["id"] == task_id), None)
    if task is None:
        print(f"no task {task_id} in {skill}")
        return 2
    ran = one_model(f"{skill}/{task_id}", (new_dir, old_dir))
    if ran is None:
        return 1
    new, old = (pathlib.Path(x) / "output.md" for x in (new_dir, old_dir))
    rng = random.Random(seed)
    first = rng.choice(["A", "B"])
    try:
        js = [judge_once(spec, task, new.read_text("utf-8"), old.read_text("utf-8"), x)
              for x in (first, "B" if first == "A" else "A")]
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
        print(f"{skill}/{task_id}: compare failed: {e}")
        return 1
    c = combine(*js)
    name = {"A": "new", "B": "old", "tie": "tie"}
    rec = {"skill": skill, "task": task_id, "version": spec["version"], "run_model": ran, "judge_model": MODEL,
           "new": str(new_dir), "old": str(old_dir),
           "winner": name[c["winner"]], "agree": c["agree"], "judgments": js,
           "passes": {name[arm]: [sum(ch[arm] == "pass" for ch in j["checks"]) for j in js] for arm in "AB"}}
    rec |= margin_stats(margins_of(js))
    pathlib.Path(out_file).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(out_file).write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print(f"{skill}/{task_id} new vs old: {rec['winner']} ({'orders agree' if c['agree'] else 'orders disagree: tie'}); "
          f"passes new {rec['passes']['new']} old {rec['passes']['old']}")
    return 0


def tally(results):
    won = sum(r["winner"] == "A" for r in results)
    lost = sum(r["winner"] == "B" for r in results)
    return won, len(results) - won - lost, lost


BOARD_HEAD = """# Skill baselines

Generated by `core/scripts/baseline.py judge`. One row per skill: its last baseline run against plain Claude (core/evals/baseline/README.md). Won, tied and lost count tasks; a task where the two judge orders disagree is a tie. Margin: the brain's graded score minus plain Claude's, each 0 to 10 from the judge's 0 to 3 grade per rubric check, averaged over every judgment (both orders, all samples, all tasks), with its spread; "-" for a run judged before grades. Task set is the version of the task file, Run model and Judge model the models used; "-" is a row from before they were recorded (Opus 5.5). Comparable says whether the row was made with the task file and the model in use when this board was written: a "no" row is an old result, not to be compared with a "yes" row or acted on before the skill is run again. A skill that wins fewer than 2 of 3 does not beat plain Claude, and the monthly prune lists it for the owner's keep, change or cut. Per-task detail: `knowledge/org/baseline.jsonl`.

| Skill | Date | Won | Tied | Lost | Margin | Task set | Run model | Judge model | Comparable | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
"""


def current_version(skill):
    """The version of the skill's task file in use now, as text; "" when it has none (no row matches it)."""
    try:
        return str(json.loads(task_file(skill).read_text("utf-8")).get("version", 1))
    except (OSError, json.JSONDecodeError):
        return ""


def board_rows(text):
    """{skill: [skill, date, won, tied, lost, margin, tasks, run model, judge model, comparable, verdict]}. A row
    from before the margin column (6 cells) reads with margin "-", one from before the model columns (7 cells)
    with "-" for those. Comparable is worked out here, never taken from the file: the row's models and task
    version are the ones in use now."""
    rows = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 6:
            cells = cells[:5] + ["-"] + cells[5:]
        if len(cells) == 7:
            cells = cells[:6] + ["-"] * 4 + cells[6:]
        if len(cells) == 11 and cells[0] not in ("Skill", "---") and not cells[0].startswith("-"):
            cells[9] = "yes" if cells[6:9] == [current_version(cells[0]), MODEL, MODEL] else "no"
            rows[cells[0]] = cells
    return rows


def upsert_board(path, skill, date, won, tied, lost, margin="-", version="-", ran="-", judge="-"):
    """Set the skill's row and write the board. Returns the row it replaced, or None."""
    rows = board_rows(path.read_text("utf-8")) if path.is_file() else {}
    was = rows.get(skill)
    row = [skill, date, str(won), str(tied), str(lost), margin, str(version), ran, judge, "", verdict(won, tied, lost)]
    rows |= board_rows("| " + " | ".join(row) + " |")
    body = "".join("| " + " | ".join(rows[k]) + " |\n" for k in sorted(rows))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((BOARD_HEAD + body).encode("utf-8"))
    return was


def write_results(skill, date, results, root=None):
    root = ROOT if root is None else root
    won, tied, lost = tally(results)
    overall = margin_stats(margins_of([j for r in results for j in r["judgments"]]))
    made = {k: results[0].get(k) or "-" for k in ("version", "run_model", "judge_model")}
    was = upsert_board(root / BOARD_REL, skill, date, won, tied, lost, fmt_margin(overall), *made.values())
    with open(root / LOG_REL, "a", encoding="utf-8", newline="\n") as f:
        for r in results:
            f.write(json.dumps({k: r[k] for k in ("date", "skill", "task", "version", "run_model", "judge_model", "winner", "agree", "pairs", "passes",
                                                  "margin", "margin_sd", "margin_range", "margin_n")
                                if k in r} | {"reasons": [j["reason"] for j in r["judgments"]]}) + "\n")
        f.write(json.dumps({"date": date, "skill": skill} | made | {"won": won, "tied": tied, "lost": lost,
                            "verdict": verdict(won, tied, lost)} | overall) + "\n")
    print(f"{skill}: won {won}, tied {tied}, lost {lost}: {verdict(won, tied, lost)}; margin {fmt_margin(overall)}")
    if was and was[6:9] != [str(v) for v in made.values()]:
        print(f"{skill}: not comparable with its last row ({was[1]}: task set {was[6]}, run {was[7]}, judge {was[8]})")


def failing_skills(brain):
    """(skill, date, won, tied, lost, comparable) for every row of the board whose verdict is not 'beats';
    comparable is False for a row made with another model or task version. scores.py reads it."""
    p = pathlib.Path(brain) / BOARD_REL
    if not p.is_file():
        return []
    return [(c[0], c[1], c[2], c[3], c[4], c[9] == "yes") for c in board_rows(p.read_text("utf-8")).values() if c[-1] == NOT_BEATS]


# ---------- plan and main ----------

def cmd_plan(skill):
    spec = load_tasks(skill)
    for task in spec["tasks"]:
        for arm in ("A", "B"):
            where = "a copy of the brain with task/" if arm == "A" else "an empty folder holding only task/"
            cmd = " ".join(f'"{a}"' if (" " in a or not a) else a for a in arm_command(arm, "<PROMPT>"))
            print(f"== {skill}/{task['id']} [{arm}] in {where}\n   {cmd}\n   | {arm_prompt(spec, task, arm)}")
    return 0


def opt(args, name, default=None):
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = list(argv)
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if args else 2
    cmd = args[0]
    if cmd == "skills":
        print("\n".join(skills()))
        return 0
    if cmd == "plan" and len(args) >= 2:
        return cmd_plan(args[1])
    out = opt(args, "--out")
    date = opt(args, "--date", dt.date.today().isoformat())
    if cmd in ("run", "judge", "all", "compare", "vs-last") and not out:
        print("--out DIR is needed: runs write outside the brain")
        return 2
    out_root = pathlib.Path(out).resolve() if out else None
    seed = opt(args, "--seed")
    seed = int(seed) if seed else None
    version = opt(args, "--version")
    if cmd == "compare" and len(args) >= 2 and opt(args, "--task") and opt(args, "--new") and opt(args, "--old"):
        return cmd_compare(args[1], opt(args, "--task"), opt(args, "--new"), opt(args, "--old"), out_root, seed)
    if cmd == "run" and len(args) >= 2:
        return cmd_run(args[1], out_root, date, opt(args, "--task"), opt(args, "--arm"), int(opt(args, "--sample", "1")),
                       version, opt(args, "--name"), opt(args, "--agents-ref"), opt(args, "--brain-ref"),
                       opt(args, "--ref"))
    if cmd == "judge" and len(args) >= 2:
        arms = opt(args, "--arms")
        arms = arms.split(",") if arms else None
        if arms and (len(arms) != 2 or not all(re.fullmatch(r"[A-Za-z]\w*", a) for a in arms) or arms[0] == arms[1]):
            print("--arms takes two different folder names, such as T,F")
            return 2
        return cmd_judge(args[1], out_root, date, opt(args, "--task"), seed, int(opt(args, "--samples", "1")),
                         version, "--no-board" not in args, arms)
    if cmd == "vs-last" and len(args) >= 2:
        return cmd_vs_last(args[1], out_root, date, opt(args, "--ref", "main"), opt(args, "--task"),
                           int(opt(args, "--samples", "2")), version, seed)
    if cmd == "all":
        rc = 0
        for s in skills():
            if load_tasks(s).get("kind") == "session":
                print(f"{s}: session tasks, skipped (judged brain against brain: judge --arms)")
                continue
            rc |= cmd_run(s, out_root, date)
            rc |= cmd_judge(s, out_root, date)
        return rc
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
