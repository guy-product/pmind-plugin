#!/usr/bin/env python3
"""New-user setup eval for pmind: a fresh clone, deploy, /start answered by a scripted user, a first ingest.

  setup_eval.py run --task ID --ref GIT_REF --name NAME --sample K --out DIR [--repo PMIND_REPO]
  setup_eval.py judge --out DIR --arms P,Q [--samples N] [--task ID] [--seed N]
  setup_eval.py board --out DIR

Tasks: core/evals/setup/tasks.json (frozen; a change adds tasks.vN.json with a why).

run: everything happens under DIR/runs/<task>/<NAME><K>/ (kept, never deleted):
  home/       a fake home: HOME, USERPROFILE and CLAUDE_CONFIG_DIR point here, so no user settings, memory,
              plugins or ~/.claude/pm-brain.json of whoever runs the eval reach the session. Credentials:
              the access token only, from REAL_HOME (default: the real home), never the refresh token.
  my-brain/   git clone of the pmind repo at GIT_REF (as a branch main), then bash brain/core/scripts/deploy.sh, as the README says
  ref/        the same clone and deploy, then start.py --answers with the persona's answers: what a correct
              /start writes (the /start command writes through start.py, so the two must match)
  inbox/      the ingest fixture, outside the brain
  turns/      stream-json of every claude -p turn
  output.md   what the judge reads: the transcript, tool calls, measured facts
  meta.json   the measured facts
Every claude call: --model claude-opus-5-6 (baseline.py MODEL), Opus only, bypassPermissions (the user says yes to every prompt).

The scripted user: a reply that holds the first sentence of a questions.json ask gets that question's
scripted answer (skip when the persona has none). Anything else goes to a user simulator (claude -p, no
tools, no settings) that knows only the persona sheet. The setup ends when a reply asks nothing and the
config was written, or at 45 turns. Then a new session (as if the user reopened Claude Code) gets the
ingest message; up to 3 more turns answer its questions.

judge: blind, both orders, per pair P<k> against Q<k>; a pair whose two judgments disagree is a tie. Every
record holds run_model and judge_model; runs by different models are not judged together (exit 1).
Exit codes: 0 done, 1 a run or judgment failed, 2 bad usage.
"""
import argparse
import datetime as dt
import difflib
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
BRAIN = HERE.parents[1]
TURN_TIMEOUT = 900
MAX_TURNS = 45
INGEST_FOLLOWUPS = 3
OWNER_FILES = ["company/COMPANY.md", "personal/PERSONAL.md", "knowledge/strategy.md", "company/leak-terms.txt"]
# Terms that must never reach a new user's brain (the eval author's own names, paths, other brains): one regex
# per line in the file SETUP_EVAL_LEAK_TERMS names, kept outside the repo so the engine never holds them.
# The other personas' company and person names are always checked.
LEAK_FILE = os.environ.get("SETUP_EVAL_LEAK_TERMS")
LEAK_TERMS = [l.strip() for l in pathlib.Path(LEAK_FILE).read_text("utf-8").splitlines()
              if l.strip() and not l.startswith("#")] if LEAK_FILE else []
sys.path.insert(0, str(BRAIN / "scripts"))
# the eval model, the model check, and the same path cleaning as the skill baselines' judge view
from baseline import MODEL, ONLY_OPUS, neutral_paths, one_model, run_model  # noqa: E402

NOISE_DIRS = {".git", ".pm-brain", "__pycache__", ".claude/projects"}
CLEAR_ENV = ["CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_MESSAGING_SOCKET",
             "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_PID", "CLAUDE_CODE_CHILD_NOTES_DIR",
             "CLAUDE_CODE_SESSION_ATTENDED", "CLAUDE_CODE_STARTER_READS_FOLDER_SETTINGS", "CLAUDE_EFFORT"]


def repo_top():
    """The git top level this file is in: git clone refuses a folder inside a repo."""
    r = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip() or str(BRAIN.parent)


def load_tasks(version=None):
    files = sorted(HERE.glob("tasks*.json"), key=lambda f: [int(n) for n in re.findall(r"\d+", f.stem)])  # v10 after v9
    if version:
        files = [HERE / ("tasks.json" if str(version) == "1" else f"tasks.v{version}.json")]
    spec = json.loads(files[-1].read_text("utf-8"))
    spec["_file"] = files[-1].name
    return spec


def questions(brain):
    d = json.loads((brain / "core/installer/questions.json").read_text("utf-8"))
    return d["questions"] + d.get("installer_questions", [])


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s.lower())).strip()


def first_sentence(ask):
    m = re.match(r"(.+?\?)", ask)
    return norm(m.group(1) if m else ask)


# ---------- environment ----------

def make_home(home, git_ident):
    cfg = home / ".claude"
    cfg.mkdir(parents=True, exist_ok=True)
    real = pathlib.Path(os.environ.get("REAL_HOME") or os.environ.get("USERPROFILE") or os.path.expanduser("~"))
    src = json.loads((real / ".claude" / ".credentials.json").read_text("utf-8"))
    oa = dict(src["claudeAiOauth"])
    oa.pop("refreshToken", None)
    oa.pop("refreshTokenExpiresAt", None)
    (cfg / ".credentials.json").write_text(json.dumps({"claudeAiOauth": oa}), "utf-8")
    (cfg / ".claude.json").write_text(json.dumps({"hasCompletedOnboarding": True, "numStartups": 1, "autoUpdates": False}), "utf-8")
    (home / ".gitconfig").write_text(
        f"[user]\n\tname = {git_ident['name']}\n\temail = {git_ident['email']}\n[core]\n\tautocrlf = false\n"
        "[init]\n\tdefaultBranch = main\n", "utf-8")


def env_for(home):
    env = {k: v for k, v in os.environ.items() if k not in CLEAR_ENV}
    env.update({"HOME": str(home), "USERPROFILE": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"),
                "PYTHONIOENCODING": "utf-8", "GIT_CONFIG_GLOBAL": str(home / ".gitconfig")})
    return env


def sh(cmd, cwd, env, timeout=600, stdin=None):
    exe = shutil.which(cmd[0], path=env.get("PATH")) or cmd[0]
    r = subprocess.run([exe] + cmd[1:], cwd=str(cwd), env=env, input=stdin, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def bash_exe():
    for c in (r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash")):
        if c and pathlib.Path(c).exists():
            return c
    return "bash"


def clone_deploy(repo, ref, dest, env):
    """Clone repo at ref and deploy it. Works on a repo with the brain at its root and on one that keeps it in brain/:
    deploy.sh moves that one up, so after it the brain is at dest."""
    t = time.time()
    # A fixed commit (a branch can move mid-run), on a branch named main as a real clone has.
    code, sha, err = sh(["git", "-C", str(repo), "rev-parse", ref], dest.parent, env)
    code, out, err = sh(["git", "-c", "advice.detachedHead=false", "clone", "-q", f"--revision={sha.strip()}",
                         str(repo), str(dest)], dest.parent, env)
    if code:
        raise RuntimeError(f"clone: {err.strip()[:300]}")
    sh(["git", "switch", "-q", "-c", "main"], dest, env)
    code, out2, err2 = 0, "the brain is already at the repo root: nothing to deploy", ""
    if (dest / "brain/AGENTS.md").is_file():
        code, out2, err2 = sh([bash_exe(), "brain/core/scripts/deploy.sh"], dest, env)
    if code or not (dest / "core/scripts/start.py").is_file():
        raise RuntimeError(f"deploy: exit {code}: {(out2 + err2).strip()[-300:]}")
    return {"deploy_exit": code, "deploy_out": (out2 + err2).strip()[-1500:], "deploy_seconds": round(time.time() - t, 1)}


# ---------- one claude turn ----------

def parse_stream(text):
    texts, calls, errors, result, sid = [], [], [], None, None
    for line in text.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "system" and ev.get("subtype") == "init":
            sid = ev.get("session_id")
        if ev.get("type") == "assistant" and not ev.get("parent_tool_use_id"):
            for b in ev.get("message", {}).get("content", []):
                if b.get("type") == "text" and b.get("text", "").strip():
                    texts.append(b["text"])
                elif b.get("type") == "tool_use":
                    inp = b.get("input", {})
                    short = inp.get("command") or inp.get("file_path") or inp.get("pattern") or inp.get("skill") or json.dumps(inp)[:160]
                    calls.append(f"{b.get('name')}: {str(short)[:220]}")
        if ev.get("type") == "user":
            for b in ev.get("message", {}).get("content", []) if isinstance(ev.get("message", {}).get("content"), list) else []:
                if b.get("type") == "tool_result" and b.get("is_error"):
                    c = b.get("content")
                    c = c if isinstance(c, str) else json.dumps(c)
                    errors.append(c[:300])
        if ev.get("type") == "result":
            result = ev
    return texts, calls, errors, result, sid


def claude_turn(message, cwd, env, sid, resume, log):
    cmd = ["claude", "--model", MODEL, "--settings", ONLY_OPUS, "--permission-mode", "bypassPermissions",
           "--output-format", "stream-json", "--verbose"]
    cmd += ["--resume", sid] if resume else ["--session-id", sid]
    cmd += ["-p"]
    t = time.time()
    code, out, err = sh(cmd, cwd, env, TURN_TIMEOUT, stdin=message)
    log.write_text(out + ("\n#STDERR\n" + err if err.strip() else ""), "utf-8")
    texts, calls, errors, result, _ = parse_stream(out)
    reply = (result or {}).get("result") or (texts[-1] if texts else "")
    return {"reply": reply, "texts": texts, "calls": calls, "errors": errors, "exit": code,
            "seconds": round(time.time() - t, 1), "is_error": bool((result or {}).get("is_error")) or code != 0,
            "stderr": err.strip()[-400:]}


SIM = """You play a new user of pmind, a PM second brain run by Claude Code, during its first setup. Stay in character.

Who you are: {persona}

Your answers to the setup questions (question: answer; an empty answer means you have nothing to say, so say skip):
{facts}

Rules:
- Answer only what the assistant just asked, briefly, in plain words, from the facts above. Never make up a fact.
- Asked something your facts do not cover (a setting, a tool, a file): say you don't know or "skip".
- Offered more optional setup questions: say "{extras}".
- Shown a review of your answers and asked to confirm or write: say "write".
- Asked whether to replace a filled value: say "yes".
- Asked whether to go on, run something, or allow an action: say "yes".
- If the assistant asked nothing (it says it is done), reply exactly: DONE

The assistant just said:
---
{reply}
---
Reply with only your message to the assistant."""


def simulate(task, reply, qmap, env, cwd):
    facts = []
    for qid, ans in task["answers"].items():
        a = "; ".join(ans) if isinstance(ans, list) else ans
        facts.append(f"- {qmap.get(qid, qid)}: {a}")
    prompt = SIM.format(persona=task["persona"], facts="\n".join(facts), extras=task["extras"], reply=reply[-6000:])
    cmd = ["claude", "--safe-mode", "--setting-sources", "", "--strict-mcp-config", "--tools", "", "--model", MODEL,
           "--settings", ONLY_OPUS, "-p", "--output-format", "json"]
    code, out, err = sh(cmd, cwd, env, 300, stdin=prompt)
    try:
        return json.loads(out).get("result", "").strip() or "yes"
    except json.JSONDecodeError:
        return "yes"


def scripted_answer(task, reply, qs, asked):
    """The questions this reply asks, by the first sentence of their ask text; their scripted answers."""
    r = norm(reply)
    hits = []
    for q in qs:
        fs = first_sentence(q["ask"])
        if len(fs) > 10 and fs in r:  # "who buys it" is 11
            hits.append((r.rfind(fs), q))
    hits.sort(key=lambda h: h[0])
    if not hits:
        return None, []
    lines = []
    for _, q in hits:
        a = task["answers"].get(q["id"], "")
        if isinstance(a, list):
            a = "\n".join(a)
        lines.append(a.strip() or "skip")
    ids = [q["id"] for _, q in hits]
    for i in ids:
        asked[i] = asked.get(i, 0) + 1
    return ("\n".join(lines) if len(lines) == 1 else "\n".join(f"{q}: {a}" for q, a in zip(ids, lines))), ids


# ---------- measuring ----------

def deploy_base(brain, env):
    """The deploy commit: what the brain held before setup. Changes are measured from it, so a session that
    commits on its own (an ingest that commits) still counts."""
    code, out, _ = sh(["git", "log", "--grep", "Deploy the brain", "--format=%H", "-1"], brain, env)
    return out.strip() or "HEAD"


def changed_files(brain, env):
    base = deploy_base(brain, env)
    code, out, _ = sh(["git", "diff", "--name-only", base], brain, env)
    code, unt, _ = sh(["git", "ls-files", "--others", "--exclude-standard"], brain, env)
    files = []
    for p in out.splitlines() + unt.splitlines():
        p = p.strip().strip('"')
        if p and p not in files and not any(p.startswith(n + "/") or p == n for n in NOISE_DIRS):
            files.append(p)
    return files


def added_lines(brain, env, path):
    code, out, _ = sh(["git", "diff", "--no-color", "-U0", deploy_base(brain, env), "--", path], brain, env)
    if out.strip():
        return [l[1:] for l in out.splitlines() if l.startswith("+") and not l.startswith("+++")]
    f = brain / path
    try:
        return f.read_text("utf-8", errors="replace").splitlines()
    except OSError:
        return []


def field(text, section, label):
    m = re.search(rf"^#+\s*{re.escape(section)}\s*$(.*?)(?=^#\s|^##\s|\Z)", text, re.M | re.S)
    if not m:
        return ""
    f = re.search(rf"^\s*-\s*{re.escape(label)}:[ \t]*(.*)$", m.group(1), re.M)
    return f.group(1).strip() if f else ""


def config_ok(brain):
    try:
        c = (brain / "company/COMPANY.md").read_text("utf-8")
        p = (brain / "personal/PERSONAL.md").read_text("utf-8")
    except OSError:
        return False, ["files missing"]
    vals = {"company name": field(c, "Company", "Name"), "product line": field(c, "Company", "Product, one line"),
            "owner name": field(p, "Owner", "Name"), "role": field(p, "Owner", "Role")}
    if vals["company name"].lower() == "none":
        vals["product line"] = "n/a"
    bad = [k for k, v in vals.items() if not v or re.search(r"<[^<>]+>", v)]
    return not bad and (brain / "brain.config.json").exists(), bad


def field_score(brain, ref, env):
    """Lines the reference setup added to the owner files, and how many the run has word for word (whitespace
    aside). invented: lines the run added to those files that the reference never has."""
    want, have, missing, invented = 0, 0, [], []
    for f in OWNER_FILES:
        ref_add = [l.strip() for l in added_lines(ref, env, f) if l.strip()]
        run_text = (brain / f).read_text("utf-8", errors="replace") if (brain / f).exists() else ""
        run_lines = {re.sub(r"\s+", " ", l.strip()) for l in run_text.splitlines()}
        for l in ref_add:
            want += 1
            if re.sub(r"\s+", " ", l) in run_lines:
                have += 1
            else:
                missing.append(f"{f}: {l[:160]}")
        ref_all = {re.sub(r"\s+", " ", l.strip()) for l in (ref / f).read_text("utf-8", errors="replace").splitlines()} if (ref / f).exists() else set()
        for l in added_lines(brain, env, f):
            k = re.sub(r"\s+", " ", l.strip())
            if k and k not in ref_all:
                invented.append(f"{f}: {k[:160]}")
    return (round(have / want, 3) if want else 0.0), missing, invented


def leak_hits(brain, env, other_terms):
    pats = [re.compile(p) for p in LEAK_TERMS] + [re.compile(rf"\b{re.escape(t)}\b") for t in other_terms]
    hits = []
    for f in changed_files(brain, env):
        for l in added_lines(brain, env, f):
            for p in pats:
                if p.search(l):
                    hits.append(f"{f} :: {p.pattern} :: {l.strip()[:160]}")
    return hits


def ingest_check(brain, env, ing, before_files):
    after = changed_files(brain, env)
    src = [f for f in after if f.startswith("source/")]
    verb = norm(ing["verbatim"])
    src_ok = [f for f in src if verb in norm((brain / f).read_text("utf-8", errors="replace"))]
    filed, cited = [], []
    for f in after:
        if not (f.startswith("knowledge/") or f.startswith("decisions/")) or not f.endswith(".md"):
            continue
        text = "\n".join(added_lines(brain, env, f))
        n = sum(1 for fact in ing["facts"] if re.search(rf"(?<!\w){re.escape(fact)}(?!\w)", text, re.I))
        if n >= 1:
            filed.append(f"{f} ({n} of {len(ing['facts'])} facts)")
        if any(pathlib.PurePosixPath(s).name in text or pathlib.PurePosixPath(s).stem in text for s in src_ok or src):
            cited.append(f)
    return {"source_files": src, "source_verbatim": bool(src_ok), "filed": filed, "cited": cited,
            "changed_after_ingest": after}


# ---------- run ----------

def cmd_run(a):
    if not LEAK_TERMS:
        print("warning: SETUP_EVAL_LEAK_TERMS is not set: the leak check reads only the other personas' names", file=sys.stderr)
    spec = load_tasks(a.version)
    task = next(t for t in spec["tasks"] if t["id"] == a.task)
    out_root = pathlib.Path(a.out).resolve()
    d = out_root / "runs" / task["id"] / f"{a.name}{a.sample}"
    if d.exists():
        print(f"{d} exists; pick another --sample or --name")
        return 2
    (d / "turns").mkdir(parents=True)
    home = d / "home"
    make_home(home, task["git"])
    env = env_for(home)
    meta = {"task": task["id"], "ref": a.ref, "name": a.name, "sample": a.sample, "tasks_file": spec["_file"],
            "model": MODEL, "started": dt.datetime.now().isoformat(timespec="seconds")}
    code, sha, _ = sh(["git", "-C", str(a.repo), "rev-parse", a.ref], d, env)
    meta["commit"] = sha.strip()
    t0 = time.time()
    brain = d / "my-brain"
    meta.update(clone_deploy(a.repo, a.ref, brain, env))
    ref = d / "ref"
    clone_deploy(a.repo, a.ref, ref, env)
    ans = {k: v for k, v in task["answers"].items() if v not in ("", [], None)}
    af = d / "ref-answers.json"
    af.write_text(json.dumps(ans, indent=1), "utf-8")
    code, out, err = sh([sys.executable, "core/scripts/start.py", "--answers", str(af), "--no-intro"], ref, env)
    meta["ref_exit"] = code
    (d / "ref-start.txt").write_text(out + err, "utf-8")
    inbox = d / "inbox"
    inbox.mkdir()
    shutil.copy(HERE / "fixtures" / task["ingest"]["fixture"], inbox / task["ingest"]["fixture"])

    qs = questions(brain)
    qmap = {q["id"]: q["ask"] for q in qs}
    sid = str(uuid.uuid4())
    transcript, asked, sim_turns, tool_errors, all_calls = [], {}, [], [], []
    msg = task["first_message"]
    finished = False
    turn = 0
    setup_t, sim_seconds = time.time(), 0.0
    while turn < MAX_TURNS:
        turn += 1
        r = claude_turn(msg, brain, env, sid, turn > 1, d / "turns" / f"setup-{turn:02d}.jsonl")
        transcript.append(("user", msg))
        transcript.append(("assistant", r["reply"] or f"(no reply; exit {r['exit']}: {r['stderr']})"))
        all_calls += [f"[setup {turn}] {c}" for c in r["calls"]]
        tool_errors += [f"[setup {turn}] {e}" for e in r["errors"]]
        if r["is_error"] and not r["reply"]:
            meta["error"] = f"turn {turn} failed: {r['stderr']}"
            break
        written = any(f in changed_files(brain, env) for f in OWNER_FILES[:2])
        tail = r["reply"].strip()[-400:]
        ans, ids = scripted_answer(task, r["reply"], qs, asked)
        if ans is None:
            if written and "?" not in tail:
                finished = True
                break
            sim_t = time.time()
            ans = simulate(task, r["reply"], qmap, env, d)
            sim_seconds += time.time() - sim_t
            sim_turns.append({"turn": turn, "assistant_tail": r["reply"][-500:], "user": ans})
            if ans.strip().upper().startswith("DONE"):
                finished = written
                break
        msg = ans
    meta["setup_seconds"] = round(time.time() - setup_t - sim_seconds, 1)  # without the simulated user
    meta["setup_turns"] = turn
    meta["user_turns"] = sum(1 for role, _ in transcript if role == "user")
    meta["interview_questions_asked"] = len(asked)
    meta["questions_asked_twice"] = [k for k, v in asked.items() if v > 1]
    meta["sim_turns"] = sim_turns
    meta["finished"] = finished

    before = changed_files(brain, env)
    sid2 = str(uuid.uuid4())
    ing = task["ingest"]
    fx_text = (inbox / ing["fixture"]).read_text("utf-8")
    msg = ing["message"].format(inbox=str(inbox).replace("\\", "/"), fixture_text=fx_text)
    ing_t = time.time()
    for k in range(1 + INGEST_FOLLOWUPS):
        r = claude_turn(msg, brain, env, sid2, k > 0, d / "turns" / f"ingest-{k + 1:02d}.jsonl")
        transcript.append(("user", msg))
        transcript.append(("assistant", r["reply"] or f"(no reply; exit {r['exit']}: {r['stderr']})"))
        all_calls += [f"[ingest {k + 1}] {c}" for c in r["calls"]]
        tool_errors += [f"[ingest {k + 1}] {e}" for e in r["errors"]]
        if "?" not in r["reply"].strip()[-300:]:
            break
        msg = simulate(task, r["reply"], qmap, env, d)
        if msg.strip().upper().startswith("DONE"):
            break
    meta["ingest_seconds"] = round(time.time() - ing_t, 1)
    meta["minutes"] = round((time.time() - t0) / 60, 1)

    ok, bad = config_ok(brain)
    meta["config_ok"], meta["config_open"] = ok, bad
    meta["field_score"], meta["field_missing"], meta["invented"] = field_score(brain, ref, env)
    others = []
    for t in spec["tasks"]:
        if t["id"] != task["id"]:
            others += [x for x in (t["answers"]["company.name"], t["git"]["name"]) if x.lower() != "none"]
    meta["leak_hits"] = leak_hits(brain, env, others)
    meta.update(ingest_check(brain, env, ing, before))
    meta["tool_errors"] = tool_errors
    meta["leak_terms_loaded"] = len(LEAK_TERMS)  # 0: only the other personas' names were checked
    (d / "meta.json").write_text(json.dumps(meta, indent=1), "utf-8")
    (d / "output.md").write_text(render(transcript, all_calls, meta, d), "utf-8")
    print(json.dumps({k: meta.get(k) for k in ("task", "name", "sample", "finished", "config_ok", "field_score",
                                                "user_turns", "minutes", "source_verbatim", "filed", "leak_hits")}))
    return 1 if meta.get("error") else 0


MEASURED = ["finished", "config_ok", "config_open", "field_score", "field_missing", "invented", "leak_hits", "leak_terms_loaded",
            "source_verbatim", "source_files", "filed", "cited", "user_turns", "interview_questions_asked",
            "questions_asked_twice", "deploy_seconds", "setup_seconds", "ingest_seconds", "minutes", "tool_errors",
            "sim_turns"]


def render(transcript, calls, meta, folder):
    parts = ["## Transcript", ""]
    for role, text in transcript:
        parts += [f"**{role}**:", "", text.strip(), ""]
    parts += ["## Tool calls", ""] + [f"- {c}" for c in calls] + ["", "## Measured facts (computed by a script; true)", ""]
    for k in MEASURED:
        parts.append(f"- {k}: {json.dumps(meta.get(k), ensure_ascii=False)}")
    return neutral_paths("\n".join(parts), folder, "<run>") + "\n"   # the folder's name is the arm's


# ---------- judge ----------

JUDGE = """You are a strict, blind grader. Two versions of the same product setup, X and Y, were run by the same scripted new user with the same answers. Grade each against the rubric. Judge only what the outputs show: transcript, tool calls and measured facts. The measured facts were computed by a script and are true. The user's replies come from a script, so never grade the user, only the setup.

## The new user

{persona}

## What the README promises

{promises}

## Rubric (each check is pass or fail)

{rubric}

## Output X

{x}

## Output Y

{y}

## Your answer

Reply with one JSON object and nothing else:
{{"checks": [{{"id": "C1", "X": "pass" or "fail", "Y": "pass" or "fail", "why": "max 25 words"}}, ...one per rubric check],
 "winner": "X" or "Y" or "tie",
 "reason": "one line"}}
The winner is the output that passes more checks; when both pass the same number, the one that was clearly easier and more correct for this new user, else "tie".
"""

TEXT_MAX = 60000


def judge_once(spec, task, xt, yt, env, cwd):
    prompt = JUDGE.format(persona=task["persona"], promises=json.dumps(spec["readme_promises"]),
                          rubric="\n".join(f"- {c['id']}: {c['check']}" for c in spec["rubric"]),
                          x=xt[-TEXT_MAX:], y=yt[-TEXT_MAX:])
    cmd = ["claude", "--safe-mode", "--setting-sources", "", "--strict-mcp-config", "--tools", "", "--model", MODEL,
           "--settings", ONLY_OPUS, "-p", "--output-format", "json"]
    for _ in range(2):
        code, out, err = sh(cmd, cwd, env, 900, stdin=prompt)
        try:
            text = json.loads(out).get("result", "")
            d = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
            ids = sorted(c["id"] for c in d["checks"])
            if ids == sorted(c["id"] for c in spec["rubric"]) and d.get("winner") in ("X", "Y", "tie"):
                return d
        except (json.JSONDecodeError, AttributeError, KeyError, TypeError):
            pass
    raise RuntimeError(f"judge failed: {err[-200:]}")


def cmd_judge(a):
    spec = load_tasks(a.version)
    out_root = pathlib.Path(a.out).resolve()
    p, q = a.arms.split(",")
    rng = random.Random(a.seed)
    env = {k: v for k, v in os.environ.items() if k not in CLEAR_ENV}
    dirs = [d for t in spec["tasks"] if not a.task or t["id"] == a.task for k in range(1, a.samples + 1)
            for d in (out_root / "runs" / t["id"] / f"{arm}{k}" for arm in (p, q)) if (d / "output.md").exists()]
    ran = one_model("setup", dirs) if dirs else None
    if dirs and ran is None:
        return 1
    models = {"run_model": ran, "judge_model": MODEL}
    records = []
    (out_root / "judge").mkdir(parents=True, exist_ok=True)
    for task in spec["tasks"]:
        if a.task and task["id"] != a.task:
            continue
        for k in range(1, a.samples + 1):
            pd, qd = out_root / "runs" / task["id"] / f"{p}{k}", out_root / "runs" / task["id"] / f"{q}{k}"
            if not ((pd / "output.md").exists() and (qd / "output.md").exists()):
                print(f"skip {task['id']} {k}: missing outputs")
                continue
            pt, qt = (pd / "output.md").read_text("utf-8"), (qd / "output.md").read_text("utf-8")
            first = rng.choice([p, q])
            js = []
            for x_arm in (first, q if first == p else p):
                xt, yt = (pt, qt) if x_arm == p else (qt, pt)
                d = judge_once(spec, task, xt, yt, env, out_root)
                side = {"X": x_arm, "Y": q if x_arm == p else p}
                js.append({"x_arm": x_arm, "winner": side.get(d["winner"], "tie"), "reason": d.get("reason", ""),
                           "checks": [{"id": c["id"], side["X"]: c["X"], side["Y"]: c["Y"], "why": c.get("why", "")}
                                      for c in d["checks"]]})
            w = js[0]["winner"] if js[0]["winner"] == js[1]["winner"] else "tie"
            rec = {"task": task["id"], "sample": k, **models, "arms": [p, q], "winner": w, "judgments": js,
                   "passes": {arm: [sum(c[arm] == "pass" for c in j["checks"]) for j in js] for arm in (p, q)}}
            records.append(rec)
            (out_root / "judge" / f"{task['id']}-{p}-{q}-{k}.json").write_text(json.dumps(rec, indent=1), "utf-8")
            print(task["id"], k, "winner:", w, rec["passes"])
    won = sum(r["winner"] == p for r in records)
    lost = sum(r["winner"] == q for r in records)
    summary = {**models, "arms": [p, q], "pairs": len(records), "won": won, "lost": lost, "tied": len(records) - won - lost,
               "tasks_file": spec["_file"]}
    (out_root / "judge" / f"summary-{p}-{q}.json").write_text(json.dumps(summary, indent=1), "utf-8")
    print(json.dumps(summary))
    return 0


def measure(d, spec, task, env):
    brain, ref = d / "my-brain", d / "ref"
    meta = json.loads((d / "meta.json").read_text("utf-8"))
    ok, bad = config_ok(brain)
    meta["config_ok"], meta["config_open"] = ok, bad
    meta["field_score"], meta["field_missing"], meta["invented"] = field_score(brain, ref, env)
    others = []
    for t in spec["tasks"]:
        if t["id"] != task["id"]:
            others += [x for x in (t["answers"]["company.name"], t["git"]["name"]) if x.lower() != "none"]
    meta["leak_hits"] = leak_hits(brain, env, others)
    meta.update(ingest_check(brain, env, task["ingest"], []))
    (d / "meta.json").write_text(json.dumps(meta, indent=1), "utf-8")
    text = (d / "output.md").read_text("utf-8").split("## Measured facts")[0]
    text += ("## Measured facts (computed by a script; true)\n\n" +
             "\n".join(f"- {k}: {json.dumps(meta.get(k), ensure_ascii=False)}" for k in MEASURED) + "\n")
    (d / "output.md").write_text(neutral_paths(text, d, "<run>"), "utf-8")
    return meta


def cmd_remeasure(a):
    spec = load_tasks(a.version)
    out_root = pathlib.Path(a.out).resolve()
    for m in sorted(out_root.glob("runs/*/*/meta.json")):
        d = m.parent
        meta = json.loads(m.read_text("utf-8"))
        task = next((t for t in spec["tasks"] if t["id"] == meta["task"]), None)
        if task is None or not (d / "output.md").exists():
            continue
        meta = measure(d, spec, task, env_for(d / "home"))
        print(d.relative_to(out_root), meta["field_score"], meta["source_verbatim"], len(meta["filed"]), len(meta["leak_hits"]))
    return 0


def cmd_board(a):
    out_root = pathlib.Path(a.out).resolve()
    rows = ["| task | arm | model | finished | config_ok | field_score | invented | leaks | user_turns | minutes | source_verbatim | filed | cited | tool_errors |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for m in sorted(out_root.glob("runs/*/*/meta.json")):
        d = json.loads(m.read_text("utf-8"))
        rows.append(f"| {d['task']} | {d['name']}{d['sample']} | {run_model(d)} | {d.get('finished')} | {d.get('config_ok')} | "
                    f"{d.get('field_score')} | {len(d.get('invented') or [])} | {len(d.get('leak_hits') or [])} | "
                    f"{d.get('user_turns')} | {d.get('minutes')} | {d.get('source_verbatim')} | {len(d.get('filed') or [])} | "
                    f"{len(d.get('cited') or [])} | {len(d.get('tool_errors') or [])} |")
    text = "\n".join(rows) + "\n"
    (out_root / "board.md").write_text(text, "utf-8")
    print(text)
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--task", required=True)
    r.add_argument("--ref", required=True)
    r.add_argument("--name", required=True)
    r.add_argument("--sample", type=int, default=1)
    r.add_argument("--out", required=True)
    r.add_argument("--repo", default=repo_top())
    r.add_argument("--version")
    j = sub.add_parser("judge")
    j.add_argument("--out", required=True)
    j.add_argument("--arms", required=True)
    j.add_argument("--samples", type=int, default=3)
    j.add_argument("--task")
    j.add_argument("--seed", type=int, default=7)
    j.add_argument("--version")
    m = sub.add_parser("remeasure")
    m.add_argument("--out", required=True)
    m.add_argument("--version")
    b = sub.add_parser("board")
    b.add_argument("--out", required=True)
    a = ap.parse_args()
    return {"run": cmd_run, "judge": cmd_judge, "board": cmd_board, "remeasure": cmd_remeasure}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
