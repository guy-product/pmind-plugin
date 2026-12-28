#!/usr/bin/env python3
"""Brain and skill evals: run saved tasks on a fixed input, grade the output with regex graders.

Usage:
  run_evals.py                  grade the newest saved output of every case (free)
  run_evals.py --run            run each case through `claude -p` first, then grade (costs money)
  run_evals.py --mode MODE      floor, brain (default), oracle, or all
  run_evals.py --plan           print the prompt and command per case and mode; run nothing (free)
  run_evals.py --case NAME      only cases whose folder name contains NAME
  run_evals.py --capability     the capability set (core/evals/<skill>/capability/<case>/) instead
  run_evals.py --results DIR    read and write outputs under DIR instead of core/evals/results
  run_evals.py --grade-file CASE_DIR OUTPUT_FILE   grade one output file against one case

Modes:
  floor   the model with no brain: `claude --bare` in an empty folder holding only input.md
  brain   the model in a temp copy of the brain repo without core/evals/ or .git, with no shell
  oracle  brain, plus the case's oracle file pasted into the prompt (cases without one are skipped)
Every mode gets input.md copied to a temp folder, so no run can read a case's oracle or graders.

Each mode reports its score, plus the cases fixed and broken since that case's previous output
in the same mode. A brain change helped when brain moves toward oracle and breaks nothing.

Layout: core/evals/<skill>/<case>/case.json + input.md (+ optional oracle file). Outputs land in
core/evals/results/<skill>/<case>/<timestamp>.md for brain, and .../<case>/floor/ or .../oracle/.
See core/evals/README.md.

Runs use `claude -p --output-format stream-json --verbose`. The saved .md holds every top-level
assistant text block in order (not only the last message), and that is what gets graded. The raw
stream sits next to it as <timestamp>.jsonl. Every run asks for the one eval model (core/scripts/baseline.py
MODEL) and the .md's header names it; fixed and broken are counted only against a previous output of the same
model, and a case whose previous output is another model's says "not compared". Each run prints its cost (total_cost_usd), and each
mode and the whole run print a total.

Floor runs without ANTHROPIC_API_KEY are skipped, not failed: they count in no score and not in
the exit code.

Exit codes: 0 every graded brain case passed and no run broke, 1 a brain grader failed or a run
broke (claude errored), 2 bad mode, 4 nothing to grade.
"""
import datetime, json, os, pathlib, re, shutil, subprocess, sys, tempfile

# Both paths come from this file's location at runtime; no machine path is written here.
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "core" / "scripts"))
from baseline import MODEL  # noqa: E402  one model for every eval run and judge

EVALS = ROOT / "core" / "evals"
RESULTS = EVALS / "results"
MODES = ("floor", "brain", "oracle")
# Brain and oracle runs: no shell (a shell reads any file, whatever the Read rules say), and no
# Read, Glob or Grep on the real core/evals/ folder by absolute path.
def _rule_path(path):
    """An absolute path in permission-rule form: '//' plus the POSIX path, with a Windows drive
    letter turned into a lowercase first segment (drive C: becomes //c/...)."""
    posix = path.as_posix()
    if path.drive:
        posix = "/" + path.drive[0].lower() + posix[len(path.drive):]
    return "/" + posix


DENY = ["Bash", "PowerShell"] + [f"{tool}({p}/**)" for tool in ("Read", "Glob", "Grep")
                                 for p in (_rule_path(EVALS), "./evals")]

# Skill cases (no "prompt" in case.json) use these. Task cases carry their own "prompt".
PROMPT = (
    "Run the {skill} skill in core/skills/{skill}/SKILL.md, type {type}, on the file {input}. "
    "Do steps 1 to 6 only: report the holes and stop. Do not fix, write, commit or post anything. "
    "No ticket tool or chat sources exist for this run; the file is the live artifact."
)
FLOOR_PROMPT = (
    "Stress-test the {type} in the file {input}: list every hole you find and stop. "
    "Do not fix, write, commit or post anything."
)


def cases(filter_=None, capability=False):
    pattern = "*/capability/*/case.json" if capability else "*/*/case.json"
    for f in sorted(EVALS.glob(pattern)):
        if f.parent.parent.name == "results":
            continue
        if filter_ and filter_ not in f.parent.name:
            continue
        yield f.parent


def spec_of(case_dir):
    return json.loads((case_dir / "case.json").read_text("utf-8"))


def grade(case_dir, text):
    spec = spec_of(case_dir)
    fails = []
    for g in spec["graders"]:
        flags = re.I if "i" in g.get("flags", "") else 0
        found = re.search(g["pattern"], text, flags | re.M) is not None
        ok = found if g.get("match", "contains") == "contains" else not found
        if not ok:
            fails.append(g["name"])
    return len(spec["graders"]), fails


def oracle_path(case_dir):
    """The case's oracle file: a path relative to the case folder, else to the repo root."""
    name = spec_of(case_dir).get("oracle")
    if not name:
        return None
    for base in (case_dir, ROOT):
        p = base / name
        if p.is_file():
            return p
    raise RuntimeError(f"oracle file not found: {name}")


def build_prompt(case_dir, mode, tmp="<temp>"):
    """The input is copied to a temp folder so no mode can find the case's oracle or graders."""
    spec = spec_of(case_dir)
    rel_input = "input.md" if mode == "floor" else f"{pathlib.Path(tmp).as_posix()}/input.md"
    if "prompt" in spec:
        template = spec["prompt"]
    else:
        template = FLOOR_PROMPT if mode == "floor" else PROMPT
    prompt = template.format(skill=spec.get("skill", ""), type=spec.get("type", ""), input=rel_input)
    if mode == "oracle":
        op = oracle_path(case_dir)
        rel = op.relative_to(ROOT).as_posix()
        prompt += (f"\n\nThe file that holds what you need is {rel}. Its full text:\n\n"
                   f"<oracle>\n{op.read_text(encoding='utf-8')}\n</oracle>")
    return prompt


def command(prompt, mode, tmp="<temp>"):
    cmd = ["claude"]
    if mode == "floor":
        cmd.append("--bare")  # skips CLAUDE.md, hooks, auto-memory and plugins
    else:
        # The run works in a copy of the brain without core/evals/ (see brain_copy). The deny list also
        # takes away the shell, so no command can print the real core/evals/ by absolute path or from git.
        # --strict-mcp-config with no config loads no local MCP server (a browser tool can open file:// URLs).
        cmd += ["--add-dir", str(tmp), "--strict-mcp-config", "--disallowedTools", *DENY]
    # stream-json needs --verbose with -p; it carries every assistant message plus the cost.
    return cmd + ["--model", MODEL, "-p", prompt, "--output-format", "stream-json", "--verbose",
                  "--allowedTools", "Read Glob Grep Agent"]


MESSAGE_SEP = "\n\n---\n\n"


def parse_stream(stream):
    """Every top-level assistant text block in order, the cost, and the result event's error flag.
    Subagent messages (parent_tool_use_id set) are left out: they are not the run's answer.
    Returns (texts, cost_usd or None, error text or None)."""
    texts, cost, error, result = [], None, None, None
    for line in stream.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "assistant" and not ev.get("parent_tool_use_id"):
            for block in (ev.get("message") or {}).get("content") or []:
                if block.get("type") == "text" and block.get("text", "").strip():
                    texts.append(block["text"].strip())
        elif ev.get("type") == "result":
            result = ev
            cost = ev.get("total_cost_usd")
            if ev.get("is_error") or ev.get("subtype", "success") != "success":
                error = str(ev.get("result") or ev.get("subtype") or "error")[:200]
    if result is None:
        error = error or "no result event in the stream"
    elif not texts and result.get("result"):
        texts.append(str(result["result"]).strip())
    return texts, cost, error


def render_output(texts, cost):
    """The saved, graded output: one header comment, then each assistant message, split by ---."""
    cost_s = f"{cost:.4f}" if isinstance(cost, (int, float)) else "unknown"
    return (f"<!-- eval output: {len(texts)} assistant messages, cost_usd {cost_s}, model {MODEL} -->\n\n"
            + MESSAGE_SEP.join(texts) + "\n")


def output_model(text):
    """The model a saved output's header names, else "unrecorded" (an output from before it was written there)."""
    m = re.match(r"<!-- eval output: [^\n]*, model (\S+) -->", text)
    return m.group(1) if m else "unrecorded"


class Skip(Exception):
    """A run that cannot happen here (floor with no API key). Not a failure."""


def brain_copy():
    """A temp copy of the brain's working tree as git sees it (tracked plus untracked, not ignored),
    without core/evals/ and without .git, so neither the files nor the git history hold an oracle."""
    dest = pathlib.Path(tempfile.mkdtemp(prefix="eval-brain-"))
    files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others",
                            "--exclude-standard"], capture_output=True, check=True).stdout
    for rel in files.decode("utf-8").split("\0"):
        if not rel or rel == "evals" or rel.startswith("core/evals/"):
            continue
        src = ROOT / rel
        if src.is_file():
            (dest / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(src, dest / rel)
    return dest


def case_key(case_dir):
    return case_dir.relative_to(EVALS).as_posix()


def out_dir(case_dir, mode, results):
    d = results / case_key(case_dir)
    return d if mode == "brain" else d / mode


def run_case(case_dir, mode, results):
    claude = shutil.which("claude")
    if not claude:
        raise RuntimeError("claude CLI not on PATH")
    if mode == "floor" and not os.environ.get("ANTHROPIC_API_KEY"):
        raise Skip("needs ANTHROPIC_API_KEY")
    tmp = tempfile.mkdtemp(prefix=f"eval-{mode}-")
    brain = None
    try:
        shutil.copy(case_dir / "input.md", pathlib.Path(tmp) / "input.md")
        cmd = command(build_prompt(case_dir, mode, tmp), mode, tmp)
        cmd[0] = claude
        if mode != "floor":
            brain = brain_copy()
        r = subprocess.run(cmd, cwd=tmp if mode == "floor" else brain, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1800)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if brain:
            shutil.rmtree(brain, ignore_errors=True)
    texts, cost, error = parse_stream(r.stdout)
    if r.returncode:
        raise RuntimeError(f"claude -p exit {r.returncode}: {(r.stderr.strip() or error or '')[:200]}")
    if error:
        raise RuntimeError(f"claude -p reported an error: {error}")
    d = out_dir(case_dir, mode, results)
    d.mkdir(exist_ok=True, parents=True)
    stamp = f"{datetime.datetime.now():%Y-%m-%d-%H%M%S}"
    out = d / f"{stamp}.md"
    out.write_text(render_output(texts, cost), encoding="utf-8")
    out.with_suffix(".jsonl").write_text(r.stdout, encoding="utf-8")
    return out, cost


def saved_outputs(case_dir, mode, results):
    d = out_dir(case_dir, mode, results)
    return sorted(d.glob("*.md")) if d.is_dir() else []


def run_mode(mode, selected, do_run, results):
    """Run (optional) and grade one mode.
    Returns graded, passed, run errors, fixed, broken, skipped, cost in USD, {case: passed}."""
    print(f"[{mode}]")
    graded = passed = errors = skipped = 0
    cost = 0.0
    fixed, broken, by_case = [], [], {}
    for c in selected:
        name = case_key(c)
        if mode == "oracle" and not spec_of(c).get("oracle"):
            print(f"  {name}: skipped, no oracle in case.json")
            continue
        if do_run:
            try:
                _, run_cost = run_case(c, mode, results)
            except Skip as e:
                print(f"  {name}: skipped: {e}")
                skipped += 1
                continue
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                print(f"  {name}: run failed: {e}")
                errors += 1
                continue
            cost += run_cost or 0.0
            print(f"  {name}: ran, cost " + (f"${run_cost:.4f}" if run_cost is not None else "unknown"))
        outs = saved_outputs(c, mode, results)
        if not outs:
            print(f"  {name}: no saved output; run with --run")
            continue
        text = outs[-1].read_text("utf-8")
        n, fails = grade(c, text)
        graded += 1
        by_case[name] = not fails
        before, change = None, ""
        if len(outs) > 1:
            prev = outs[-2].read_text("utf-8")
            if output_model(prev) == output_model(text):
                before = not grade(c, prev)[1]
            else:
                change = f" (not compared: the previous run's model is {output_model(prev)})"
        if before is False and not fails:
            fixed.append(name)
            change = " (fixed)"
        elif before is True and fails:
            broken.append(name)
            change = " (broken)"
        if fails:
            print(f"  {name}: FAIL {', '.join(fails)}{change} ({outs[-1].relative_to(results).as_posix()})")
        else:
            passed += 1
            print(f"  {name}: pass {n}/{n}{change}")
    print(f"  score {passed}/{graded}; vs previous run: fixed {len(fixed)}, broken {len(broken)}"
          + (f" ({', '.join(broken)})" if broken else "")
          + (f"; skipped {skipped}" if skipped else "")
          + (f"; cost ${cost:.4f}" if do_run else ""))
    return graded, passed, errors, fixed, broken, skipped, cost, by_case


def plan(modes, selected):
    for c in selected:
        for mode in modes:
            if mode == "oracle" and not spec_of(c).get("oracle"):
                print(f"== {case_key(c)} [oracle] skipped, no oracle in case.json")
                continue
            where = ("an empty temp folder holding input.md" if mode == "floor"
                     else "a temp copy of the repo without core/evals/ and .git")
            cmd = " ".join(f'"{a}"' if " " in a else a for a in command("<PROMPT>", mode))
            print(f"== {case_key(c)} [{mode}] runs in {where}")
            print(f"   {cmd}")
            for line in build_prompt(c, mode).splitlines():
                print(f"   | {line}")
    return 0


def summary(totals, do_run=False):
    print("summary: " + "  ".join(f"{m} skipped" if t[5] and not t[0] else f"{m} {t[1]}/{t[0]}"
                                   for m, t in totals.items()))
    if do_run:
        print("  cost: " + "  ".join(f"{m} ${t[6]:.4f}" for m, t in totals.items())
              + f"  total ${sum(t[6] for t in totals.values()):.4f}")
    if set(MODES) <= totals.keys():  # only the cases graded in all three: a case with no oracle would tilt the line
        shared = set.intersection(*(set(totals[m][7]) for m in MODES))
        won = {m: sum(totals[m][7][c] for c in shared) for m in MODES}
        if won["oracle"] > won["floor"]:
            gap = (won["brain"] - won["floor"]) / (won["oracle"] - won["floor"])
            print(f"  brain closes {gap:.0%} of the floor-to-oracle gap ({len(shared)} cases graded in all three modes)")
    if "brain" in totals:
        fixed, broken = totals["brain"][3], totals["brain"][4]
        verdict = f"broke {len(broken)}: {', '.join(broken)}" if broken else (
            f"helped, fixed {len(fixed)}" if fixed else "no change")
        print(f"  brain vs previous run: {verdict}")


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = list(argv)
    if "-h" in args or "--help" in args:
        print(__doc__)
        return 0
    if args[:1] == ["--grade-file"] and len(args) == 3:
        n, fails = grade(pathlib.Path(args[1]), pathlib.Path(args[2]).read_text("utf-8"))
        print(f"{n - len(fails)}/{n} graders passed" + (f"; failed: {', '.join(fails)}" if fails else ""))
        return 1 if fails else 0
    bare = [f for f in ("--mode", "--case", "--results") if f in args and args[args.index(f) + 1:args.index(f) + 2] in ([], ["--run"], ["--plan"])]
    if bare or "--grade-file" in args:
        print(f"{bare[0]} needs a value" if bare else "usage: run_evals.py --grade-file CASE_FOLDER OUTPUT_FILE, and nothing else")
        return 2
    mode = args[args.index("--mode") + 1] if "--mode" in args else "brain"
    if mode not in MODES + ("all",):
        print(f"unknown mode {mode}; use floor, brain, oracle or all")
        return 2
    modes = MODES if mode == "all" else (mode,)
    filt = args[args.index("--case") + 1] if "--case" in args else None
    results = pathlib.Path(args[args.index("--results") + 1]).resolve() if "--results" in args else RESULTS
    selected = list(cases(filt, capability="--capability" in args))
    if "--plan" in args:
        return plan(modes, selected)
    do_run = "--run" in args
    totals = {m: run_mode(m, selected, do_run, results) for m in modes}
    graded = sum(t[0] for t in totals.values())
    errors = sum(t[2] for t in totals.values())
    if graded == 0 and errors == 0:
        print("no case has an output to grade")
        return 4
    summary(totals, do_run)
    # Exit code follows the brain run; floor and oracle are reference points, not gates.
    # Skipped runs are not errors; a run where claude errored is, in any mode.
    # A floor-only or oracle-only run has no gate, so only errors set its exit code.
    brain = totals.get("brain")
    return 1 if errors or (brain and brain[0] - brain[1]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
