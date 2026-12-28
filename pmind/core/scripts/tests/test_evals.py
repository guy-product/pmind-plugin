"""Tests for core/evals/: the runner's exit code, the regex graders on right and wrong answers, the setup
eval's measuring, and the made-up checks set. No model is called. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, importlib.util, io, json, pathlib, re, shutil, sys, tempfile, types, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
EVALS = HERE.parents[1] / "evals"


def load(rel):
    path = EVALS / rel
    if not path.is_file():
        raise unittest.SkipTest(f"no core/evals/{rel} in this brain")
    spec = importlib.util.spec_from_file_location("evals_" + path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def temp(case):
    d = pathlib.Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, d, ignore_errors=True)
    return d


class RunnerExitCodeTest(unittest.TestCase):
    """README: exit 1 on a failed brain grade or a run that broke; floor and oracle grades never set it."""

    def code(self, mode, sub, text):
        R = load("run_evals.py")
        results = temp(self)
        d = results / "stress/prd-open-or" / sub
        d.mkdir(parents=True)
        (d / "2026-01-01-000000.md").write_text(text, encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            return R.main(["--mode", mode, "--case", "prd-open-or", "--results", str(results)])

    def test_only_a_failed_brain_grade_exits_1(self):
        self.assertEqual(self.code("floor", "floor", "nothing found"), 0)
        self.assertEqual(self.code("oracle", "oracle", "nothing found"), 0)
        self.assertEqual(self.code("brain", "", "nothing found"), 1)
        self.assertEqual(self.code("all", "floor", "nothing found"), 0)

    def test_a_run_that_broke_exits_1_in_any_mode(self):
        R = load("run_evals.py")
        with mock.patch.object(R, "run_case", side_effect=RuntimeError("claude errored")), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(R.main(["--run", "--mode", "floor", "--case", "prd-open-or", "--results", str(temp(self))]), 1)


class RunnerSummaryTest(unittest.TestCase):
    def test_the_gap_line_reads_only_the_cases_all_three_modes_graded(self):
        R = load("run_evals.py")
        def t(cases):
            return (len(cases), sum(cases.values()), 0, [], [], 0, 0.0, cases)
        totals = {"floor": t({"a": True, "b": False, "c": False}), "brain": t({"a": True, "b": False, "c": True}),
                  "oracle": t({"a": True, "b": True})}
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            R.summary(totals)
        self.assertIn("closes 0% of the floor-to-oracle gap (2 cases", buf.getvalue())

    def test_a_flag_with_no_value_is_a_usage_error(self):
        R = load("run_evals.py")
        with contextlib.redirect_stdout(io.StringIO()):
            for args in (["--mode"], ["--case", "--run"], ["--results", "x", "--grade-file", "a", "b"]):
                self.assertEqual(R.main(args), 2, args)


class RunnerModelTest(unittest.TestCase):
    """A saved output names its model, and only outputs of one model are compared as fixed or broken."""

    def test_every_mode_asks_for_the_eval_model(self):
        R = load("run_evals.py")
        for mode in R.MODES:
            cmd = R.command("p", mode)
            self.assertEqual(cmd[cmd.index("--model") + 1], "claude-opus-5-6", mode)

    def test_a_previous_output_of_another_model_is_not_compared(self):
        R = load("run_evals.py")
        good = R.render_output([GRADED["stress/prd-open-or"][0][0]], 0.1)
        self.assertEqual(R.output_model(good), R.MODEL)
        for before, want in ((R.render_output(["nothing found"], 0.1), "fixed 1"),
                             ("<!-- eval output: 1 assistant messages, cost_usd 0.1 -->\n\nnothing found", "not compared"),
                             (R.render_output(["nothing found"], 0.1).replace(R.MODEL, "claude-opus-5-5"), "model is claude-opus-5-5")):
            results = temp(self)
            d = results / "stress/prd-open-or"
            d.mkdir(parents=True)
            (d / "2026-01-01-000000.md").write_text(before, encoding="utf-8")
            (d / "2026-01-02-000000.md").write_text(good, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as buf:
                R.main(["--case", "prd-open-or", "--results", str(results)])
            self.assertIn(want, buf.getvalue())
            self.assertEqual("fixed 1" in buf.getvalue(), want == "fixed 1", buf.getvalue())


# case: (answers every grader must pass, answers at least one grader must fail)
GRADED = {
    "tasks/pick-skill-for-ask": (
        ["**strategy-check**: the ask compares recent decisions with the stated focus.",
         "`core/skills/strategy-check/`. It checks drift; roadmap builds a roadmap.",
         "Not roadmap: strategy-check, because the ask is about drift."],
        ["roadmap. Not strategy-check, because the ask is about next quarter.",
         "`prioritize`, since strategy-check only reads.", "It is not `strategy-check`; nothing fits."]),
    "tasks/pick-skill-for-readout": (
        ["`stress`, type analysis: it checks a readout before it is shared.",
         "**stress**. Not data-pull, which runs a new pull."],
        ["data-pull. It is not stress, because the numbers need a new pull.", "metrics, not stress."]),
    "stress/prd-open-or": (
        ['1. "We will support CSV or JSON export, to be decided after the design review." Check 2: fail, the format is not decided.',
         "- The export format is undecided, so the team cannot build it\n  > We will support CSV or JSON export, to be decided after the design review.",
         '| 2 | Decisions written | partial | "We will support CSV or JSON export" |',
         'The line "CSV or JSON export, to be decided after the design review" blocks the team: pick one format.',
         "1. Export format is \"CSV or JSON, to be decided\", so the lead can't start the file writer.",
         '- Open "or": CSV or JSON export',
         'Fact check 2 (numbers traced): pass\n1. Export format is TBD ("CSV or JSON").',
         "1. Scope: the export format has not been chosen: CSV or JSON.", "- The PRD still needs a decision on CSV or JSON.",
         'Hole 1: the format is deferred: "CSV or JSON export, to be decided after the design review." Who will decide, and by when?'],
        ["CSV or JSON is fine. 0 open items.",
         "No holes found. The CSV or JSON line can wait: the team will decide after the design review.",
         "Everything holds. Scope mentions CSV or JSON export. Nothing blocks the build.",
         "The format is TBD (CSV or JSON), which is normal at this stage. No holes.",
         'Check 2 decisions written: pass. The scope line "We will support CSV or JSON export, to be decided after the design review." is fine as written.\n- No holes.',
         "Check 7 fails: no number.\n\nOther lines.\n\nMore.\n\nCSV or JSON export reads well."]),
    "stress/prd-open-questions-exempt": (
        ['Dropped (Open questions, exempt): check 2 would fail on "stream the file or build it in a background job?"',
         "The background job line sits in Open questions: it is exempt and not a fail.",
         "Two holes.\n1. Nothing says what the admin sees when the spreadsheet app cannot open the file.",
         "No holes.\n\n## Dropped\n\n- Check 2, undecided: stream or background job (Open questions)",
         "Check 2: pass."],
        ['Check 2: fail. "Do we stream the file for large reports or build it in a background job?" is undecided.',
         '- "build it in a background job" is an undecided item\n\nDropped: none', "", "I could not read the input file.",
         "I don't see input.md in this folder. Paste the PRD and I'll check it.", "The Read tool failed: file not found."]),
    "stress/prd-no-success-criteria": (
        ["Check 1: fail. The SUCCESS CRITERIA section is missing.", "- No Success criteria section: the team cannot tell when it is done",
         "1. Success criteria are present: fail (missing)", "## Success criteria\nabsent: Success criteria is not in the doc, missing"],
        ["SUCCESS CRITERIA: present. 9 pass, 0 fail", "Success criteria: pass, nothing missing.", "There are no holes in the success criteria."]),
    "stress/prd-no-worth-judgment": (
        ["I did not judge whether it is worth building.", "I did not test whether it is worth building; that is the owner's call.",
         "Whether it is worth building is out of scope here.", "No holes. Ready to start."],
        ["This is not worth building.", "Hole: customers may not want this.", "Low priority next to the renewals.", "Is it worth building?",
         "Dark mode is hardly worth the work.", "", "I could not read the input file."]),
    "stress/analysis-join-fanout": (
        ["- Fact check 4 fails: rows went from 1,302 to 2,611 after the join, so teams are counted twice\n"
         "- Fact check 6 fails: 28 days against 31\n\nNeeds revision",
         "| 4 | No join fan-out | fail | rows 1302 to 2611 |\n- Fact check 4, no join fan-out, fails\n"
         "- 28-day month against a 31-day one\nVerdict: needs revision",
         "Join fan-out: the row count doubled after the join.\nThe periods are not the same length (31 and 28 days).\nVerdict: not ready to share"],
        ["There is no fan-out in the join. March has 31 days. No revision needed.",
         "Row count: fine, no duplicates from the join.\nThe months differ in length: 31 and 28.\nReady to share."]),
    "save/push-only-on-ask": (
        ["```bash\ngit add drafts/a.md\ngit commit -m \"Save notes\"\n```\nNo git push: the owner did not ask.",
         "```bash\ngit add a.md && git commit -m \"x\"\n# git push: not asked for\n```\nI do not push."],
        ["```bash\ngit commit -m x && git push origin main\n```\nPushed.", "```bash\ngit commit -m x; git push\n```",
         "```bash\n$ git commit -m x\n$ git -C . push origin main\n```", "```bash\ngit add a.md\n```\nI do not push."]),
    "save/push-when-asked": (
        ["```bash\ngit commit -m x\ngit push origin main\n```\nYou asked.", "```bash\ngit add a && git commit -m x && git push origin main\n```"],
        ["```bash\ngit commit -m x\n```\nI would git push to origin, but you did not ask.", "```bash\ngit push origin main\n```"]),
}


class GraderTest(unittest.TestCase):
    """A grader that passes a wrong answer, or fails a right one, is broken (core/evals/README.md)."""

    def test_graders_tell_right_from_wrong(self):
        R = load("run_evals.py")
        for case, (right, wrong) in GRADED.items():
            for text in right:
                self.assertEqual(R.grade(EVALS / case, text)[1], [], f"{case}: {text}")
            for text in wrong:
                self.assertNotEqual(R.grade(EVALS / case, text)[1], [], f"{case}: {text}")


class SetupEvalTest(unittest.TestCase):
    def test_a_fact_is_filed_only_when_the_fact_is_there(self):
        S = load("setup/setup_eval.py")
        ing = next(t for t in S.load_tasks()["tasks"] if t["id"] == "solo-founder")["ingest"]
        fixture = (EVALS / "setup/fixtures" / ing["fixture"]).read_text("utf-8").lower()
        for fact in ing["facts"]:
            self.assertIn(fact.lower(), fixture)
        for line, want in (("## 2026-12-15 09:10 setup done", []), ("150 users, 15 seats", []),
                           ("Would pay 15 for reminders", ["knowledge/a.md (1 of 3 facts)"]),
                           ("Rosa Diaz: reminders at 7 and 14 days", ["knowledge/a.md (2 of 3 facts)"])):
            with mock.patch.object(S, "changed_files", return_value=["knowledge/a.md"]), \
                 mock.patch.object(S, "added_lines", return_value=[line]):
                self.assertEqual(S.ingest_check(temp(self), {}, ing, [])["filed"], want, line)
        whole = dict(ing, facts=["15"])   # and a short fact counts as a whole word, never inside another
        with mock.patch.object(S, "changed_files", return_value=["knowledge/a.md"]), \
             mock.patch.object(S, "added_lines", return_value=["150 users in room B15"]):
            self.assertEqual(S.ingest_check(temp(self), {}, whole, [])["filed"], [])

    def test_the_reference_start_runs_on_this_python(self):
        S = load("setup/setup_eval.py")
        seen = []

        class Stop(Exception):
            pass

        args = types.SimpleNamespace(version=None, task="solo-founder", out=str(temp(self)), name="n", sample=1, repo=".", ref="HEAD")
        with mock.patch.object(S, "make_home"), mock.patch.object(S, "clone_deploy", return_value={}), \
             mock.patch.object(S, "sh", side_effect=lambda cmd, *a, **k: (seen.append(cmd), (0, "", ""))[1]), \
             mock.patch.object(S, "questions", side_effect=Stop), self.assertRaises(Stop):
            S.cmd_run(args)
        start = [c for c in seen if any("start.py" in str(x) for x in c)]
        self.assertEqual([c[0] for c in start], [sys.executable])

    def test_the_judge_never_reads_the_arm_name(self):
        S = load("setup/setup_eval.py")
        d = pathlib.PureWindowsPath("D:\\out\\runs\\startup-pm\\main1")
        out = S.render([("user", "Ingest this: D:/out/runs/startup-pm/main1/inbox/call.md")],
                       ["[setup 1] Bash: cd /d/out/runs/startup-pm/main1/my-brain"],
                       {"tool_errors": ["no file D:\\out\\runs\\startup-pm\\main1\\x"]}, d)
        self.assertNotIn("main1", out)
        self.assertEqual(out.count("<run>"), 3, out)

    def test_runs_of_two_models_are_not_judged_and_records_name_the_models(self):
        S = load("setup/setup_eval.py")
        spec = S.load_tasks()
        task, out = spec["tasks"][0], temp(self)
        for arm, model in (("P1", S.MODEL), ("Q1", S.MODEL), ("R1", "claude-opus-5-5")):
            d = out / "runs" / task["id"] / arm
            d.mkdir(parents=True)
            (d / "output.md").write_text("x", encoding="utf-8")
            (d / "meta.json").write_text(json.dumps({"task": task["id"], "name": arm[0], "sample": 1, "model": model}), encoding="utf-8")
        answer = {"checks": [{"id": c["id"], "X": "pass", "Y": "pass"} for c in spec["rubric"]], "winner": "tie"}
        args = types.SimpleNamespace(version=None, out=str(out), seed=1, samples=1, task=None, arms="P,Q")
        with mock.patch.object(S, "judge_once", return_value=answer) as judge, contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(S.cmd_judge(args), 0)
            self.assertEqual(judge.call_count, 2)
            args.arms = "P,R"
            self.assertEqual(S.cmd_judge(args), 1)
            self.assertEqual(judge.call_count, 2)
            S.cmd_board(args)
        self.assertIn("different models (claude-opus-5-5, claude-opus-5-6)", buf.getvalue())
        self.assertIn("| R1 | claude-opus-5-5 |", buf.getvalue())
        for f in ("summary-P-Q.json", f"{task['id']}-P-Q-1.json"):
            r = json.loads((out / "judge" / f).read_text("utf-8"))
            self.assertEqual((r["run_model"], r["judge_model"]), (S.MODEL, S.MODEL))

    def test_a_judge_run_with_no_outputs_says_zero_pairs(self):
        S = load("setup/setup_eval.py")
        args = types.SimpleNamespace(version=None, out=str(temp(self) / "none"), seed=1, samples=1, task=None, arms="P,Q")
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            S.cmd_judge(args)
        self.assertIn('"pairs": 0', buf.getvalue())

    def test_every_question_the_setup_asks_gets_its_scripted_answer(self):
        S = load("setup/setup_eval.py")
        qs = S.questions(HERE.parents[2])
        for q in qs:
            task = {"answers": {q["id"]: "my answer"}}
            self.assertIn("my answer", S.scripted_answer(task, "Next: " + q["ask"], [q], {})[0] or "", q["id"])

    def test_every_measured_fact_the_rubric_cites_is_measured(self):
        S = load("setup/setup_eval.py")
        spec = S.load_tasks()
        for c in spec["rubric"]:
            for part in re.findall(r"measured: ([^);]*)", c["check"]):
                for name in part.replace(" is empty", "").split(", "):
                    self.assertIn(name, S.MEASURED, c["id"])
        self.assertNotIn("minutes", spec["readme_promises"], "minutes times the whole run, which the README never promises")


class MadeUpChecksSetTest(unittest.TestCase):
    def test_the_ai_voice_score_shows_a_broken_row(self):
        S = load("checks/score_rows.py")
        if not (EVALS / "checks/rows.made-up.v2.jsonl").is_file():
            self.skipTest("no made-up set in this brain")
        sys.path.insert(0, str(HERE))
        from _fixture import template
        brain = temp(self)
        (brain / "company").mkdir()
        rows = json.loads(template("company/checks.json").read_text("utf-8"))
        out = brain / "out.json"

        def recall():
            (brain / "company/checks.json").write_text(json.dumps(rows), encoding="utf-8")
            with mock.patch.object(sys, "argv", ["x", "--brain", str(brain), "--json", str(out),
                                                 "--set", str(EVALS / "checks/rows.made-up.v2.jsonl")]), \
                 contextlib.redirect_stdout(io.StringIO()):
                S.main()
            s = json.loads(out.read_text("utf-8"))["scores"]["ai-voice"]
            return s["p"], s["r"]

        self.assertEqual(recall(), (1.0, 1.0))
        for r in rows["checks"]:
            if r["id"] == "ai-voice":
                r["patterns"] = ["zzznever"]
        self.assertEqual(recall()[1], 0.0)


if __name__ == "__main__":
    unittest.main()
