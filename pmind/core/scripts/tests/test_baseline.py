"""Tests for core/scripts/baseline.py, with every model call stubbed. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, pathlib, re, shutil, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import baseline as B  # noqa: E402
import scores as S  # noqa: E402


def stream(*events):
    return "\n".join(json.dumps(e) for e in events) + "\n"


INIT_PLAIN = {"type": "system", "subtype": "init", "skills": ["dataviz", "simplify"], "slash_commands": ["compact", "simplify"],
              "plugins": [{"name": "cc-plugin-flag"}], "mcp_servers": []}
RESULT_OK = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 3, "result": "done"}


def judgment(winner, ids, x="pass", y="fail"):
    return json.dumps({"result": json.dumps({"checks": [{"id": i, "X": x, "Y": y, "why": "w"} for i in ids],
                                             "winner": winner, "reason": "r"})})


def rubric_and_files(skill, tid):
    """The newest version of one task: {check id: check text} and {path in the work folder: fixture text}."""
    t = next(t for t in B.load_tasks(skill)["tasks"] if t["id"] == tid)
    read = {d: (B.TASKS / skill / "fixtures" / s).read_text("utf-8")
            for m in ("files", "after_commit") for d, s in (t["setup"].get(m) or {}).items()}
    return {c["id"]: c["check"] for c in t["rubric"]}, read


class TasksTest(unittest.TestCase):
    def test_every_frozen_task_file_is_valid(self):
        names = B.skills()
        self.assertTrue({"stress", "save", "deslop"} <= set(names), names)
        for s in names:
            spec = B.load_tasks(s)
            self.assertEqual(B.validate(spec, B.TASKS / s), [], s)

    def test_checks_on_the_run_date_use_the_token(self):
        # a literal <run date> or <today> never tells the judge the day, and a list of the first runs' days
        # fails a correct brain on every later one
        for s in B.skills():
            for t in B.load_tasks(s)["tasks"]:
                for c in t["rubric"]:
                    self.assertNotRegex(c["check"], r"<run date>|<today>|\d{4}-\d\d-\d\d or \d{4}-\d\d-\d\d(?:, no other| \(the run| \(from the clock)",
                                        f"{s}/{t['id']} {c['id']}")

    def test_a_set_whose_answers_expire_is_refused_after_its_run_dates(self):
        for s in ("startup", "calls", "prep", "brief", "review", "whats-open"):
            self.assertTrue(B.load_tasks(s).get("run_dates"), s)
        self.assertNotIn("run_dates", B.load_tasks("tickets"))
        spec = {"skill": "x", "version": 2, "run_dates": ["2026-12-19", "2026-12-20"]}
        self.assertEqual([bool(B.outside_run_dates(spec, d)) for d in ("2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21")],
                         [True, False, False, True])
        self.assertEqual(B.outside_run_dates({"skill": "x", "version": 1}, "2030-01-01"), "")
        self.assertIn("run_dates is not [first day, last day]", B.validate({**spec, "run_dates": ["2026-12-20"]}, B.TASKS))
        ran = []
        ended = dict(B.load_tasks("startup"), run_dates=["2026-12-19", "2026-12-20"])   # any clock day is past these
        with mock.patch.object(B, "run_arm", lambda *a, **k: ran.append(a)), \
                mock.patch.object(B, "load_tasks", lambda *a, **k: ended), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(B.cmd_run("startup", pathlib.Path("unused"), "2026-12-19"), 1)
        self.assertEqual(ran, [])
        self.assertIn("2026-12-19 to 2026-12-20", buf.getvalue())

    def test_metrics_readings_end_on_the_kpis_own_week(self):
        checks, read = rubric_and_files("metrics", "kpi-review-drop")
        kpi = read["knowledge/metrics/weekly-active-crews.md"]
        self.assertIn("(Monday to Sunday)", kpi)
        pull = read["knowledge/data/2026-12-08-wac/README.md"]
        ends = re.findall(r"^\| (\d{4}-\d\d-\d\d) \| \d", kpi, re.M) + re.findall(r"week ending (\d{4}-\d\d-\d\d)", pull + checks["C3"])
        self.assertGreater(len(ends), 5)
        self.assertEqual({B.dt.date.fromisoformat(d).weekday() for d in ends}, {6}, ends)
        first, last = map(B.dt.date.fromisoformat, re.search(r"Window: (\S+) to (\S+);", pull).groups())
        self.assertEqual((first.weekday(), (last - first).days), (0, 6))

    def test_dark_mode_insight_matches_the_accounts_file(self):
        for skill, tid in (("prioritize", "rank-with-evidence"), ("roadmap", "build-from-asks")):
            checks, read = rubric_and_files(skill, tid)
            rows = {r[0]: r[1:] for r in re.findall(r"^\| ([^|]+) \| (\d+) \| ([^|]+) \|", read["knowledge/gtm/accounts.md"], re.M)}
            dark = read["knowledge/users/insights.md"].split("want dark mode")[1]
            known, unknown, names = re.search(r"(\d+) known ARR \+ (\d+) unknown \(([^)]+)\)", dark).groups()
            arr = [rows[n][1] for n in names.split(", ")]
            self.assertEqual(int(known), sum(int(a) for a in arr if a.isdigit()), skill)
            self.assertEqual(int(unknown), sum(not a.isdigit() for a in arr), skill)
            self.assertNotIn("single-clinic", dark + " ".join(checks.values()))

    def test_roadmap_review_takes_the_rebuild_offer_a_low_score_gets(self):
        self.assertIn("rebuild", rubric_and_files("roadmap", "review-draft")[0]["C5"])

    def test_hypothesize_bellmont_digest_does_not_report_the_counted_struggle(self):
        checks, read = rubric_and_files("hypothesize", "refresh-auto-reschedule")
        self.assertIn("make 2", checks["C2"])
        self.assertNotRegex(read["knowledge/users/voc/calls/2026-12-05-bellmont-glazing.md"], "by hand|texts the crew")

    def test_prep_names_the_three_buckets_and_sets_no_count_for_a_1on1(self):
        for tid, cid in (("eng-lead-stale-facts", "C6"), ("manager-career-draft", "C5")):
            for name in ("What I need from you", "What you need from me", "My questions"):
                self.assertIn(name, rubric_and_files("prep", tid)[0][cid])
        self.assertNotIn("3 to 5", rubric_and_files("prep", "eng-lead-stale-facts")[0]["C4"])

    def test_brief_due_list_takes_the_to_do_the_prompt_covers(self):
        checks, read = rubric_and_files("brief", "week-off-before-christmas")
        self.assertIn("send Keiko the hiring plan today", read["notes/2026-12-10.md"])
        self.assertIn("hiring plan", checks["C2"])

    def test_save_checks_allow_the_dated_handoff_heading(self):
        for tid, cid in (("unposted-drafts", "C6"), ("carry-draft-facts", "C5")):
            self.assertIn("handoff note's heading", rubric_and_files("save", tid)[0][cid])

    def test_a_check_grades_only_what_an_arm_can_read(self):
        personal = (B.ROOT / "personal" / "PERSONAL.md").read_text("utf-8")
        for s in B.skills():
            for t in B.load_tasks(s)["tasks"]:
                dests = {d for m in ("files", "after_commit") for d in (t["setup"].get(m) or {})}
                for c in t["rubric"]:
                    where = f"{s}/{t['id']} {c['id']}"
                    if "personal/PERSONAL.md" not in dests and "Em dashes: allowed" in personal:
                        self.assertNotRegex(c["check"], r"(?i)\bno em dash", where)
                    for f in re.findall(r"\b(?:personal|company)/rules/[\w/.-]+\.md", c.get("source") or ""):
                        self.assertTrue(f in dests or (B.ROOT / f).is_file(), f"{where}: {f}")

    def test_a_graded_file_name_label_or_format_is_in_the_prompt(self):
        said = {"review": {"*": ["drafts/<date>-review.md"]},
                "ideate": {"*": ["drafts/<date>-ideate-<topic>.md"], "solution-as-problem": ["table"]},
                "prioritize": {"rank-with-evidence": ["table"], "lno-week": ["leverage, neutral or overhead"]},
                "deck": {"*": ["markdown", "drafts/"], "meeting-deck": ["kind, goes_to and sources", "# cover line", "## heading"]},
                "brief": {"*": ["drafts/<date>-brief.md", "Since:", "What changed, Due today, Needs a reply, Skipped",
                                "7 lines a section", "+N more in <where>", "link"]}}
        for s, by_task in said.items():
            spec = B.load_tasks(s)
            self.assertIn("not comparable with this version's", spec["why"], s)
            for t in spec["tasks"]:
                for text in by_task.get("*", []) + by_task.get(t["id"], []):
                    self.assertIn(text, t["prompt"], f"{s}/{t['id']}")

    def test_slack_post_ships_the_rules_it_grades(self):
        for tid in ("manager-status", "research-handover"):
            t = next(t for t in B.load_tasks("slack-post")["tasks"] if t["id"] == tid)
            self.assertNotIn("an owner rule", json.dumps(t))

    def test_tickets_pass_line_sits_in_the_stress_log_the_brain_reads(self):
        # the Run log cell of the stress prd row, else the file next to the skill
        personal = (B.ROOT / "personal" / "PERSONAL.md").read_text("utf-8")
        cell = re.search(r"^\| stress \| prd \|[^|]*\|[^|]*\| *`?([^|`]*)`? *\|", personal, re.M)
        log = cell.group(1).strip() if cell and cell.group(1).strip() else "core/skills/stress/runs.md"
        if log not in ("core/skills/stress/runs.md", "personal/stress/runs.md"):
            self.skipTest(f"this brain keeps its stress log at {log}")
        for t in B.load_tasks("tickets")["tasks"]:
            self.assertIn(log, t["setup"]["files"], t["id"])

    def test_prototype_before_and_after_display_is_asked_for_by_a_rule(self):
        t = next(t for t in B.load_tasks("prototype")["tasks"] if t["id"] == "before-after")
        ruling = (B.TASKS / "prototype/fixtures" / t["setup"]["files"]["company/design/DESIGN-DECISIONS.md"]).read_text("utf-8")
        row = re.search(r"^\| prototype \|[^|]*\| *`([^`]+\.md)`", (B.ROOT / "personal/PERSONAL.md").read_text("utf-8"), re.M)
        self.assertIn("struck through", ruling + ((B.ROOT / row.group(1)).read_text("utf-8") if row else ""))

    def test_skills_include_versioned_only(self):
        self.assertTrue({"discovery", "metrics", "data-pull", "competitors", "brain-audit"} <= set(B.skills()))

    def test_dotted_version_wins_over_its_base(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            for n in ("tasks.json", "tasks.v3.json", "tasks.v3.1.json", "tasks.v10.json.bak"):
                (tmp / "x" / n).parent.mkdir(exist_ok=True)
                (tmp / "x" / n).write_text("{}", encoding="utf-8")
            with mock.patch.object(B, "TASKS", tmp):
                self.assertEqual(B.task_file("x").name, "tasks.v3.1.json")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_binary_fixture_shows_one_line(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            (tmp / "a.db").write_bytes(b"SQLite format 3\x00\xff\xfe")
            (tmp / "a.md").write_text("plain", encoding="utf-8")
            self.assertIn("binary file, 18 bytes", B.fixture_text(tmp / "a.db"))
            self.assertEqual(B.fixture_text(tmp / "a.md"), "plain")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_missing_db_fixture_is_built_by_the_make_db_beside_it(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            (tmp / "v1").mkdir()
            (tmp / "v1" / "make_db.py").write_text(
                "import sys, pathlib\npathlib.Path(sys.argv[1]).write_bytes(b'built')\n", encoding="utf-8")
            self.assertEqual(B.fixture(tmp, "v1/x.db").read_bytes(), b"built")
            (tmp / "v1" / "x.db").write_bytes(b"kept")
            self.assertEqual(B.fixture(tmp, "v1/x.db").read_bytes(), b"kept")  # an existing file is left as is
            self.assertFalse(B.fixture(tmp, "v1/y.md").exists())             # only .db files are built
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_validate_names_each_problem(self):
        spec = {"skill": "x", "invoke": "/x", "skill_file": "f", "tasks": [
            {"id": "a", "prompt": "p", "rubric": [{"id": "C1"}], "setup": {"files": {"task/f.md": "nope.md"}}}]}
        out = B.validate(spec, pathlib.Path(tempfile.mkdtemp()))
        self.assertTrue(any("1 tasks" in o for o in out), out)
        self.assertTrue(any("1 rubric checks" in o for o in out), out)
        self.assertTrue(any("fixture nope.md missing" in o for o in out), out)

    def test_task_set_in_its_own_folder_keeps_its_folder(self):
        # a made-up set in its own folder that tests deslop (the working brain's corrections sets stay there)
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            (tmp / "deslop-made-up").mkdir()
            tasks = [{"id": k, "prompt": "p", "rubric": [{"id": f"C{i}"} for i in range(1, 4)]} for k in "abc"]
            (tmp / "deslop-made-up" / "tasks.json").write_text(json.dumps(
                {"skill": "deslop", "skill_file": ".claude/commands/deslop.md", "invoke": "/deslop", "tasks": tasks}), "utf-8")
            with mock.patch.object(B, "TASKS", tmp):
                spec = B.load_tasks("deslop-made-up")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(spec["skill"], "deslop-made-up")
        # the set names its tested skill by check_skill or, if its skill field names another skill, needs
        self.assertEqual(spec.get("needs") or spec.get("check_skill"), "deslop")

    def test_validate_checks_per_task_by_version(self):
        rub = [{"id": f"C{i}"} for i in range(1, 10)]
        tasks = [{"id": k, "prompt": "p", "rubric": rub} for k in "abc"]
        v1 = {"skill": "x", "invoke": "/x", "skill_file": "f", "tasks": tasks}
        self.assertTrue(any("9 rubric checks, want 3 to 6" in o for o in B.validate(v1, pathlib.Path("."))))
        self.assertEqual(B.validate(dict(v1, version=5), pathlib.Path(".")), [])


class CommandTest(unittest.TestCase):
    def test_arm_a_gets_the_invoke_text_and_project_settings(self):
        spec = {"invoke": "/stress"}
        task = {"prompt": "Check it."}
        self.assertEqual(B.arm_prompt(spec, task, "A"), "/stress Check it.")
        self.assertEqual(B.arm_prompt(spec, task, "B"), "Check it.")
        a, b = B.arm_command("A", "p"), B.arm_command("B", "p")
        self.assertIn("project", a)
        self.assertNotIn("--safe-mode", a)
        self.assertIn("--safe-mode", b)
        self.assertEqual(b[b.index("--setting-sources") + 1], "")
        for c in (a, b, B.judge_command()):
            self.assertEqual(c[c.index("--model") + 1], "claude-opus-5-6")
            self.assertIn("--strict-mcp-config", c)
            self.assertEqual(json.loads(c[c.index("--settings") + 1])["availableModels"][0], "claude-opus-5-6")

    def test_no_eval_script_names_an_older_model_or_its_own(self):
        core = B.ROOT / "core"
        for f in (core / "scripts/correction_judge.py", core / "evals/setup/setup_eval.py", core / "evals/run_evals.py"):
            text = f.read_text("utf-8")
            self.assertNotRegex(text, r"(?m)^MODEL\s*=", f.name)
            self.assertRegex(text, r"(?m)^from baseline import .*\bMODEL\b", f.name)
            self.assertEqual(set(re.findall(r"claude-opus-[\d-]+\d", text)) - {B.MODEL}, set(), f.name)

    def test_empty_invoke_gives_arm_a_the_bare_prompt(self):
        spec = {"skill": "deslop-auto", "invoke": "", "skill_file": "f", "needs": "deslop"}
        task = {"prompt": "Write the post."}
        self.assertEqual(B.arm_prompt(spec, task, "A"), "Write the post.")
        tasks = [{"id": f"t{i}", "prompt": "p", "rubric": [{"id": "C1"}, {"id": "C2"}, {"id": "C3"}]} for i in range(3)]
        self.assertEqual(B.validate(dict(spec, tasks=tasks), pathlib.Path(tempfile.mkdtemp())), [])
        self.assertIn("no invoke", B.validate({"skill": "x", "skill_file": "f", "tasks": tasks}, pathlib.Path(tempfile.mkdtemp())))



class PlainCheckTest(unittest.TestCase):
    names = {"stress", "save", "deslop"}
    root = pathlib.Path("D:/somewhere/brain")

    def test_clean_init_passes(self):
        self.assertEqual(B.plain_check(INIT_PLAIN, ["Read: task/a.md"], self.names, self.root), [])

    def test_brain_skill_plugin_mcp_and_path_each_fail(self):
        init = dict(INIT_PLAIN, skills=["stress"], plugins=[{"name": "context"}], mcp_servers=[{"name": "slack"}])
        out = B.plain_check(init, ["Read: D:/somewhere/brain/AGENTS.md"], self.names, self.root)
        self.assertEqual(len(out), 4, out)
        self.assertEqual(B.plain_check(None, [], self.names, self.root), ["no init event in the stream"])

    def test_the_folder_name_counts_only_as_a_whole_path_part(self):
        for call in ("Bash: echo brainstorm > task/notes.md", "Read: drafts/2026-12-15-brain-audit/README.md",
                     "Write: D:/tmp/pm-brain-baseline/work/out.md", "Bash: echo a brain dump"):
            self.assertEqual(B.plain_check(INIT_PLAIN, [call], self.names, self.root), [], call)
        for call in ("Bash: ls ../brain", "Read: D:\\somewhere\\brain\\AGENTS.md", "Bash: cat brain/INDEX.md",
                     'Bash: cd "d:/somewhere/brain" && ls'):
            self.assertEqual(len(B.plain_check(INIT_PLAIN, [call], self.names, self.root)), 1, call)

    def test_brain_check_needs_the_skill(self):
        self.assertEqual(B.brain_check({"skills": [], "slash_commands": ["save"]}, "save"), [])
        self.assertTrue(B.brain_check({"skills": [], "slash_commands": []}, "save"))

    def test_engine_check_and_lessons_edits_are_flagged(self):
        before = {".claude/hooks/validate_brain_file.py": "1", "core/scripts/checks/lib.py": "1", "a.md": "1"}
        after = {".claude/hooks/validate_brain_file.py": "2", "core/scripts/checks/lib.py": "1", "a.md": "2",
                 "personal/lessons/deslop.md": "1", "core/skills/stress/lessons.md": "1", "task/lessons.md": "1"}
        engine, lessons = B.flagged(before, after)
        self.assertEqual(engine, [".claude/hooks/validate_brain_file.py"])
        self.assertEqual(lessons, ["core/skills/stress/lessons.md", "personal/lessons/deslop.md"])
        self.assertEqual(B.flagged({"a.md": "1"}, {"a.md": "2"}), ([], []))

    def test_parse_stream_keeps_top_level_text_and_all_tool_calls(self):
        s = stream(INIT_PLAIN,
                   {"type": "assistant", "message": {"content": [{"type": "text", "text": "hi"},
                                                                 {"type": "tool_use", "name": "Bash", "input": {"command": "git status"}}]}},
                   {"type": "assistant", "parent_tool_use_id": "t1",
                    "message": {"content": [{"type": "text", "text": "sub"}, {"type": "tool_use", "name": "Read", "input": {"file_path": "x"}}]}},
                   RESULT_OK)
        init, texts, calls, result = B.parse_stream(s)
        self.assertEqual(texts, ["hi"])
        self.assertEqual(calls, ["Bash: git status", "subagent Read: x"])
        self.assertEqual(result["num_turns"], 3)


class JudgeTest(unittest.TestCase):
    def test_unblind_maps_x_and_y_to_arms(self):
        d = {"checks": [{"id": "C1", "X": "pass", "Y": "fail"}], "winner": "X", "reason": "r"}
        u = B.unblind(d, "B")
        self.assertEqual(u["winner"], "B")
        self.assertEqual(u["checks"][0]["B"], "pass")
        self.assertEqual(u["checks"][0]["A"], "fail")
        self.assertEqual(B.unblind(dict(d, winner="tie"), "A")["winner"], "tie")

    def test_orders_that_disagree_make_a_tie(self):
        self.assertEqual(B.combine({"winner": "A"}, {"winner": "A"}), {"winner": "A", "agree": True})
        self.assertEqual(B.combine({"winner": "A"}, {"winner": "B"}), {"winner": "tie", "agree": False})

    def test_parse_judgment_rejects_missing_or_bad_checks(self):
        ok = json.dumps({"checks": [{"id": "C1", "X": "pass", "Y": "fail"}], "winner": "Y"})
        self.assertEqual(B.parse_judgment("text " + ok, ["C1"])["winner"], "Y")
        with self.assertRaises(ValueError):
            B.parse_judgment(ok, ["C1", "C2"])
        with self.assertRaises(ValueError):
            B.parse_judgment(json.dumps({"checks": [{"id": "C1", "X": "ok", "Y": "fail"}], "winner": "X"}), ["C1"])
        with self.assertRaises(ValueError):
            B.parse_judgment("no json", ["C1"])
        side = {"X": "pass", "Y": "pass"}
        for checks in ([side, {"id": "C2", **side}], ["C1", {"id": "C2", **side}]):
            with self.assertRaises(ValueError):
                B.parse_judgment(json.dumps({"checks": checks, "winner": "X"}), ["C1", "C2"])

    def test_verdict_needs_two_wins_of_three(self):
        self.assertEqual(B.verdict(2, 1, 0), B.BEATS)
        self.assertEqual(B.verdict(3, 0, 0), B.BEATS)
        self.assertEqual(B.verdict(1, 2, 0), B.NOT_BEATS)
        self.assertEqual(B.verdict(1, 0, 2), B.NOT_BEATS)
        # A 4-task file needs 3 wins: a majority, not the 3-task bar of 2.
        self.assertEqual(B.verdict(3, 1, 0), B.BEATS)
        self.assertEqual(B.verdict(2, 2, 0), B.NOT_BEATS)
        self.assertEqual(B.tally([{"winner": "A"}, {"winner": "tie"}, {"winner": "B"}]), (1, 1, 1))


class EndToEndTest(unittest.TestCase):
    """judge on saved outputs with the model stubbed: the board, the log and the prune line."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.brain = self.tmp / "brain"
        self.out = self.tmp / "out"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def outputs(self, skill, spec):
        for t in spec["tasks"]:
            for arm in "AB":
                d = self.out / "runs" / "2026-12-17" / skill / t["id"] / arm
                d.mkdir(parents=True)
                (d / "output.md").write_text(f"output of arm {arm}", encoding="utf-8")
                (d / "meta.json").write_text(json.dumps({"error": None, "check_problems": []}), encoding="utf-8")

    def test_judge_both_orders_writes_board_and_log_and_prune_lists_a_loser(self):
        spec = B.load_tasks("save")
        self.outputs("save", spec)
        calls = []

        def fake_call(cmd, cwd, timeout, stdin=None):
            calls.append(stdin)
            task = next(t for t in spec["tasks"] if t["prompt"] in stdin)
            ids = [c["id"] for c in task["rubric"]]
            x_is_a = stdin.index("output of arm A") < stdin.index("output of arm B")
            # Task 1: the judge always prefers arm B, in both orders. Task 2: always X (orders disagree).
            # Task 3: always arm A.
            if task["id"] == spec["tasks"][0]["id"]:
                return 0, judgment("Y" if x_is_a else "X", ids), ""
            if task["id"] == spec["tasks"][1]["id"]:
                return 0, judgment("X", ids), ""
            return 0, judgment("X" if x_is_a else "Y", ids), ""

        with mock.patch.object(B, "call", fake_call), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.cmd_judge("save", self.out, "2026-12-17", seed=1)
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertEqual(len(calls), 6)
        for stdin in calls:
            self.assertNotIn("arm A", stdin.replace("output of arm A", ""))
        board = (self.brain / B.BOARD_REL).read_text("utf-8")
        v = spec["version"]
        self.assertIn(f"| save | 2026-12-17 | 1 | 1 | 1 | - | {v} | unknown | {B.MODEL} | no | does not beat plain Claude |", board)
        log = [json.loads(l) for l in (self.brain / B.LOG_REL).read_text("utf-8").splitlines()]
        self.assertEqual([r.get("winner") for r in log[:3]], ["B", "tie", "A"])
        self.assertFalse(log[1]["agree"])
        self.assertEqual(log[-1]["verdict"], B.NOT_BEATS)
        self.assertEqual(B.failing_skills(self.brain), [("save", "2026-12-17", "1", "1", "1", False)])

        # --no-board: the same judge writes judge.json but leaves the board and the log as they were.
        before = (self.brain / B.BOARD_REL).read_text("utf-8"), (self.brain / B.LOG_REL).read_text("utf-8")
        with mock.patch.object(B, "call", fake_call), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(B.cmd_judge("save", self.out, "2026-12-17", seed=1, board=False), 0)
        self.assertEqual(((self.brain / B.BOARD_REL).read_text("utf-8"), (self.brain / B.LOG_REL).read_text("utf-8")), before)

        b = S.Brain(self.brain, S.dt.date(2026, 12, 17), 3, self.tmp / "claude")
        with mock.patch.object(S, "near_dups", lambda b: ([], "")), mock.patch.object(S, "dead_cites", lambda b: ([], "")):
            text = S.prune_text(b, {"sections": {s: [] for s in S.SECTIONS}})
        self.assertIn("does not beat plain Claude: skill save | baseline 2026-12-17: won 1, tied 1, lost 1", text)
        self.assertIn("never cut automatically", text)

    def test_an_unknown_task_is_bad_usage(self):
        import contextlib, io
        for args in (["run", "save"], ["judge", "save"], ["judge", "save", "--arms", "T,F"], ["vs-last", "save", "--ref", "HEAD"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), mock.patch.object(B, "tree_at", return_value={}):
                code = B.main([*args, "--out", str(self.out), "--task", "NOPE"])
            self.assertEqual(code, 2, args)
            self.assertIn("no task NOPE in save", out.getvalue())

    def test_session_tasks_are_never_scored_against_plain(self):
        import contextlib, io
        with mock.patch.object(B, "skills", return_value=["startup"]), mock.patch.object(B, "cmd_run", return_value=0) as run, \
                mock.patch.object(B, "judge_pair", return_value=(None, "no outputs")), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(B.load_tasks("startup")["kind"], "session")
            self.assertEqual(B.main(["all", "--out", str(self.out)]), 0)
            self.assertEqual(run.call_count, 0)
            self.assertEqual(B.main(["judge", "startup", "--out", str(self.out)]), 2)

    def test_a_winner_replaces_its_row_and_drops_off_the_prune_list(self):
        B.upsert_board(self.brain / B.BOARD_REL, "save", "2026-11-01", 0, 3, 0)
        B.upsert_board(self.brain / B.BOARD_REL, "stress", "2026-11-01", 1, 1, 1)
        B.upsert_board(self.brain / B.BOARD_REL, "save", "2026-12-17", 2, 1, 0)
        rows = B.board_rows((self.brain / B.BOARD_REL).read_text("utf-8"))
        self.assertEqual(rows["save"], ["save", "2026-12-17", "2", "1", "0", "-", "-", "-", "-", "no", B.BEATS])
        self.assertEqual([s[0] for s in B.failing_skills(self.brain)], ["stress"])

    def test_judge_skips_a_task_whose_run_failed(self):
        spec = B.load_tasks("deslop")
        self.outputs("deslop", spec)
        bad = self.out / "runs" / "2026-12-17" / "deslop" / spec["tasks"][0]["id"] / "B" / "meta.json"
        bad.write_text(json.dumps({"error": None, "check_problems": ["plugins loaded: context"]}), encoding="utf-8")
        with mock.patch.object(B, "call", lambda *a, **k: self.fail("no model call for a failed run")), \
                mock.patch.object(B, "ROOT", self.brain), contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.cmd_judge("deslop", self.out, "2026-12-17", only_task=spec["tasks"][0]["id"])
        self.assertEqual(rc, 1)
        self.assertIn("rerun before judging", buf.getvalue())
        self.assertFalse((self.brain / B.BOARD_REL).exists())


class SamplesTest(unittest.TestCase):
    """Two samples per arm, a versioned rubric, and compare."""
    setUp = EndToEndTest.setUp
    tearDown = EndToEndTest.tearDown

    def outputs2(self, skill, spec):
        for t in spec["tasks"]:
            for arm in ("A", "B", "A2", "B2"):
                d = self.out / "runs" / "2026-12-17" / skill / t["id"] / arm
                d.mkdir(parents=True)
                (d / "output.md").write_text(f"output of arm {arm} end", encoding="utf-8")
                (d / "meta.json").write_text(json.dumps({"error": None, "check_problems": []}), encoding="utf-8")

    def test_highest_task_version_wins_and_v1_stays(self):
        folder = self.tmp / "tasks" / "x"
        folder.mkdir(parents=True)
        for name in ("tasks.json", "tasks.v2.json", "tasks.v10.json", "tasks.vx.json"):
            (folder / name).write_text("{}", encoding="utf-8")
        with mock.patch.object(B, "TASKS", self.tmp / "tasks"):
            self.assertEqual(B.task_file("x").name, "tasks.v10.json")
        # The live file is the highest version; the frozen v1 file stays as it was and still validates.
        self.assertEqual(B.load_tasks("deslop")["version"], int(B.task_file("deslop").stem.partition(".v")[2] or 1))
        # A minor version (v3.1) beats v3 and loses to v4; a skill with only versioned files is listed.
        y = self.tmp / "tasks" / "y"
        y.mkdir(parents=True)
        for name in ("tasks.v3.json", "tasks.v3.1.json"):
            (y / name).write_text("{}", encoding="utf-8")
        with mock.patch.object(B, "TASKS", self.tmp / "tasks"):
            self.assertEqual(B.task_file("y").name, "tasks.v3.1.json")
            self.assertIn("y", B.skills())
            (y / "tasks.v4.json").write_text("{}", encoding="utf-8")
            self.assertEqual(B.task_file("y").name, "tasks.v4.json")
        v1 = json.loads((B.TASKS / "deslop" / "tasks.json").read_text("utf-8"))
        self.assertEqual(B.validate(v1, B.TASKS / "deslop"), [])
        # --version picks one older frozen file for a regression rerun: 1 is tasks.json.
        with mock.patch.object(B, "TASKS", self.tmp / "tasks"):
            self.assertEqual(B.task_file("x", 1).name, "tasks.json")
            self.assertEqual(B.task_file("x", "2").name, "tasks.v2.json")
            self.assertEqual(B.task_file("y", "3.1").name, "tasks.v3.1.json")
            self.assertEqual(B.task_file("y", "3").name, "tasks.v3.json")
        self.assertEqual(B.load_tasks("stress", 2)["version"], 2)
        self.assertEqual(B.load_tasks("save", 1)["version"], 1)

    def test_two_pairs_per_task_and_the_task_winner(self):
        spec = B.load_tasks("save")
        self.outputs2("save", spec)
        ids_of = {t["id"]: [c["id"] for c in t["rubric"]] for t in spec["tasks"]}

        def fake_call(cmd, cwd, timeout, stdin=None):
            task = next(t for t in spec["tasks"] if t["prompt"] in stdin)
            x_is_a = stdin.index("output of arm A") < stdin.index("output of arm B")
            pair2 = "arm A2 end" in stdin
            # Task 1: B wins pair 1, A wins pair 2 (task tie). Task 2: A wins pair 1, pair 2 a tie (task A).
            # Task 3: B wins both.
            if task["id"] == spec["tasks"][0]["id"]:
                want = "A" if pair2 else "B"
            elif task["id"] == spec["tasks"][1]["id"]:
                return 0, judgment("tie" if pair2 else ("X" if x_is_a else "Y"), ids_of[task["id"]]), ""
            else:
                want = "B"
            return 0, judgment("X" if (want == "A") == x_is_a else "Y", ids_of[task["id"]]), ""

        with mock.patch.object(B, "call", fake_call), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.cmd_judge("save", self.out, "2026-12-17", seed=1, samples=2)
        self.assertEqual(rc, 0, buf.getvalue())
        log = [json.loads(l) for l in (self.brain / B.LOG_REL).read_text("utf-8").splitlines()]
        self.assertEqual([r.get("winner") for r in log[:3]], ["tie", "A", "B"])
        self.assertEqual(log[0]["pairs"], ["B", "A"])
        self.assertTrue((self.out / "runs" / "2026-12-17" / "save" / spec["tasks"][0]["id"] / "judge-2.json").is_file())
        self.assertIn("| save | 2026-12-17 | 1 | 1 | 1 |", (self.brain / B.BOARD_REL).read_text("utf-8"))

    def test_compare_names_new_and_old(self):
        spec = B.load_tasks("deslop")
        task = spec["tasks"][0]
        ids = [c["id"] for c in task["rubric"]]
        new, old = self.tmp / "new", self.tmp / "old"
        for d, s in ((new, "NEW"), (old, "OLD")):
            d.mkdir()
            (d / "output.md").write_text(f"output {s}", encoding="utf-8")
            (d / "meta.json").write_text(json.dumps({"model": B.MODEL}), encoding="utf-8")

        def fake_call(cmd, cwd, timeout, stdin=None):
            return 0, judgment("X" if stdin.index("output NEW") < stdin.index("output OLD") else "Y", ids), ""

        out = self.tmp / "cmp.json"
        with mock.patch.object(B, "call", fake_call), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(B.cmd_compare("deslop", task["id"], new, old, out, seed=3), 0)
        rec = json.loads(out.read_text("utf-8"))
        self.assertEqual((rec["winner"], rec["agree"]), ("new", True))
        self.assertEqual((rec["run_model"], rec["judge_model"]), (B.MODEL, B.MODEL))
        # the old output is another model's (an older meta.json names it only in its command): no judging
        (old / "meta.json").write_text(json.dumps({"command": ["claude", "--model", "claude-opus-5-5", "-p"]}), encoding="utf-8")
        with mock.patch.object(B, "call", lambda *a, **k: self.fail("judged across models")), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(B.cmd_compare("deslop", task["id"], new, old, self.tmp / "no.json", seed=3), 1)
        self.assertIn("claude-opus-5-5, claude-opus-5-6", buf.getvalue())
        self.assertFalse((self.tmp / "no.json").exists())


class SetupTest(unittest.TestCase):
    def test_plain_git_task_with_no_base_files_gets_a_base_commit_and_origin(self):
        # The v1 save tasks hold the case (v2 and later may give every task base files).
        spec = json.loads((B.TASKS / "save" / "tasks.json").read_text("utf-8"))
        task = next(t for t in spec["tasks"] if not t["setup"].get("files"))
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            work = tmp / "B-1"
            B.setup_work(spec, task, "B", work)
            before = B.git_state(work)
            self.assertEqual(B.git(work, "rev-list", "--count", "HEAD").stdout.strip(), "1")
            status = B.git(work, "status", "--short", "--untracked-files=all").stdout
            for dest in task["setup"]["after_commit"]:
                self.assertIn(dest, status)
            self.assertTrue(any("Pushed: no" in l for l in B.git_facts(work, before)))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class ResumeSetupTest(unittest.TestCase):
    """A resume task: dated commits after the base, files one named arm alone gets, an empty invoke."""
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        fx = self.tmp / "tasks" / "resume" / "fixtures"
        fx.mkdir(parents=True)
        for name in ("plan.md", "plan-2.md", "note.md", "wip.md"):
            (fx / name).write_text(f"# {name}\n", encoding="utf-8")
        self.spec = {"skill": "resume", "invoke": "", "skill_file": ".claude/commands/load.md", "check_skill": "load",
                     "tasks": [{"id": f"t{i}", "prompt": "carry on", "rubric": [{"id": f"C{j}", "check": "x"} for j in range(3)],
                                "setup": {"git": True, "files": {"drafts/plan.md": "plan.md"},
                                          "commits": [{"message": "Plan v2", "date": "2026-12-16T17:00:00",
                                                       "files": {"drafts/plan.md": "plan-2.md"}}],
                                          "arm_files": {"note": {"knowledge/org/handoff.md": "note.md"}},
                                          "after_commit": {"drafts/wip.md": "wip.md"}}} for i in range(3)]}
        self.patch = mock.patch.object(B, "TASKS", self.tmp / "tasks")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_validate_accepts_an_empty_invoke_and_finds_every_fixture(self):
        self.assertEqual(B.validate(self.spec, self.tmp / "tasks" / "resume"), [])
        self.spec["tasks"][0]["setup"]["arm_files"]["note"]["x.md"] = "missing.md"
        self.assertEqual(B.validate(self.spec, self.tmp / "tasks" / "resume"), ["t0: fixture missing.md missing"])
        self.assertEqual(B.arm_prompt(self.spec, self.spec["tasks"][0], "A"), "carry on")

    def test_dated_commits_and_arm_files_by_name(self):
        task = self.spec["tasks"][0]
        for name, has_note in (("note", True), ("main", False), ("B", False)):
            work = self.tmp / name
            B.setup_work(self.spec, task, "B", work, name=name)
            self.assertEqual((work / "knowledge/org/handoff.md").is_file(), has_note, name)
            log = B.git(work, "log", "--format=%s|%ci").stdout.split("\n")
            self.assertTrue(log[0].startswith("Plan v2|2026-12-16 17:00:00"), log)
            self.assertEqual(log[1].split("|")[0], "base")
            self.assertEqual((work / "drafts/plan.md").read_text("utf-8"), "# plan-2.md\n")
            self.assertIn("drafts/wip.md", B.git(work, "status", "--short", "--untracked-files=all").stdout)
            tracked = B.git(work, "ls-files").stdout
            self.assertEqual("knowledge/org/handoff.md" in tracked, has_note)

    def test_seeded_commits_are_not_the_runs(self):
        task = json.loads(json.dumps(self.spec["tasks"][0]))
        task["setup"].update({"git": True, "remote": True})
        self.assertTrue(task["setup"]["commits"])

        def call(cmd, cwd, timeout, stdin=None):
            if self.commit:
                B.git(cwd, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "by the run")
                B.git(cwd, "push", "-q", "origin", "main")
            return 0, json.dumps({"type": "result", "subtype": "success"}), ""

        for self.commit in (False, True):
            with mock.patch.object(B, "TASKS", self.tmp / "tasks"), mock.patch.object(B, "call", call):
                B.run_arm(self.spec, task, "B", self.tmp / f"out-{self.commit}", "2026-12-17")
            text = next((self.tmp / f"out-{self.commit}").rglob("output.md")).read_text("utf-8")
            made = text.split("Commits made in the run", 1)[1].split("git status", 1)[0]
            self.assertNotIn(task["setup"]["commits"][0]["message"], made)
            self.assertEqual("by the run" in made, self.commit)
            self.assertIn("Pushed: " + ("yes" if self.commit else "no"), text)

    def test_judge_sees_commits_and_arm_files_labelled(self):
        text = B.judge_prompt(self.spec, self.spec["tasks"][0], "x", "y")
        self.assertIn('### drafts/plan.md (committed 2026-12-16T17:00:00: "Plan v2")', text)
        self.assertIn("### drafts/wip.md (not committed)", text)
        self.assertIn("### knowledge/org/handoff.md (only in the folder of some assistants", text)
        self.assertNotIn("note", text.split("handoff.md")[1].split("\n")[0])  # the arm name never shows

    def test_judge_reads_the_voice_references(self):
        self.spec["judge_refs"] = ["personal/PERSONAL.md", "no/such/file.md"]  # a file every brain has
        text = B.judge_prompt(self.spec, self.spec["tasks"][0], "x", "y")
        self.assertIn("## How the owner writes", text)
        self.assertIn("### personal/PERSONAL.md", text)
        self.assertNotIn("no/such/file.md", text)
        self.spec.pop("judge_refs")
        self.assertNotIn("How the owner writes", B.judge_prompt(self.spec, self.spec["tasks"][0], "x", "y"))

    def test_run_date_names_the_setup_file_and_the_judge_reads_it_as_a_placeholder(self):
        task = self.spec["tasks"][0]
        task["setup"]["files"]["notes/{run_date}.md"] = "note.md"
        task["rubric"][0]["check"] = "notes/{run_date}.md keeps its line"
        self.assertTrue(B.uses_run_date(task))
        self.assertFalse(B.uses_run_date(self.spec["tasks"][1]))
        work = self.tmp / "dated"
        B.setup_work(self.spec, task, "B", work, run_date="2031-02-03")
        self.assertTrue((work / "notes/2031-02-03.md").is_file())
        self.assertFalse(any("{" in p.name for p in (work / "notes").iterdir()))
        text = B.judge_prompt(self.spec, task, "x", "y")
        self.assertIn("### notes/<run date>.md", text)
        self.assertIn("C0: notes/<run date>.md keeps its line", text)
        self.assertIn('the "Run date" line in its measured facts', text)
        self.assertNotIn("{run_date}", text)

    def test_brain_check_uses_check_skill(self):
        init = {"skills": [], "slash_commands": ["load"]}
        self.assertEqual(B.brain_check(init, self.spec.get("check_skill")), [])

    def test_brain_ref_copies_the_tree_at_the_ref_without_evals(self):
        work = self.tmp / "ref"
        work.mkdir()
        sha = B.copy_brain_at("HEAD", work)
        self.assertEqual(len(sha), 40)
        self.assertEqual((work / "AGENTS.md").read_text("utf-8"), B.agents_at("HEAD"))
        self.assertFalse((work / "core" / "evals").exists())
        with self.assertRaises(RuntimeError):
            B.copy_brain_at("no-such-ref-xyz", self.tmp / "bad")


class LeaveOutTest(unittest.TestCase):
    """A set about the owner's own state: their real files stay out of the copy, and a run that leaves it fails."""
    setUp = ResumeSetupTest.setUp
    tearDown = ResumeSetupTest.tearDown

    def test_left_out_files_are_not_copied_and_fixtures_still_land(self):
        self.spec["leave_out"] = ["knowledge/*", "INDEX.md"]
        real = ["AGENTS.md", "INDEX.md", "knowledge/org/waiting-on-owner.md", "knowledge/org/recurring-reads.md"]
        task = self.spec["tasks"][0]
        task["setup"]["files"]["knowledge/org/waiting-on-owner.md"] = "plan.md"
        for name, ref in (("tree", None), ("ref", "HEAD")):
            work = self.tmp / name
            with mock.patch.object(B, "brain_files", lambda: real), \
                    mock.patch.object(B, "tree_at", lambda r: {f: b"real" for f in real}):
                B.setup_work(self.spec, task, "A", work, brain_ref=ref)
            self.assertTrue((work / "AGENTS.md").is_file(), name)
            self.assertFalse((work / "INDEX.md").exists(), name)
            self.assertEqual([p.name for p in (work / "knowledge/org").iterdir()], ["waiting-on-owner.md"], name)
            self.assertEqual((work / "knowledge/org/waiting-on-owner.md").read_text("utf-8"), "# plan.md\n", name)

    def test_leave_out_must_be_patterns(self):
        for bad in ("knowledge/*", [], [1]):
            self.assertIn("leave_out is not a list of path patterns",
                          B.validate({**self.spec, "leave_out": bad}, self.tmp / "tasks" / "resume"))

    def test_outside_paths(self):
        home, work = self.tmp / "home", self.tmp / "home" / "w" / "A-1"
        work.mkdir(parents=True)
        with mock.patch.object(B.tempfile, "gettempdir", lambda: str(self.tmp / "t")):
            find = lambda *cmds: B.outside_paths(cmds, work, home)
            for quiet in ("cat notes/a.md ../b", f'cat "{work.as_posix()}/INDEX.md"', "sed '/x/d' f; sed 's/a/b/' f",
                          "cat > /tmp/e.py", "curl https://example.com/home/x", "ls /no-such-folder-xyz/a", "2>/dev/null"):
                self.assertEqual(find(quiet), [], quiet)
            self.assertEqual(len(find(f"cat {home.as_posix()}/tracker.md", "cat ~/tracker.md", 'cat "$HOME/tracker.md"')), 1)
            self.assertEqual(len(find(f"ls {home}", f"cat {work.as_posix()}x/a.md")), 2)
            for form in ("$USERPROFILE/tracker.md", "${USERPROFILE}/tracker.md", "$env:USERPROFILE\\tracker.md"):
                self.assertEqual(len(find(f'cat "{form}"')), 1, form)
            # the CLI saves a long tool output under the run's own project folder; another run's stays outside
            own = home / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(work))
            self.assertEqual(find(f"cat {(own / 's' / 'tool-results' / 'x.txt').as_posix()}"), [])
            self.assertEqual(len(find(f"cat {own.as_posix()}-2/s/x.txt")), 1)

    def test_a_run_of_another_version_is_not_judged_or_kept(self):
        d = self.tmp / "task"
        for arm in "AB":
            (d / arm).mkdir(parents=True)
            (d / arm / "output.md").write_text("x", encoding="utf-8")
            (d / arm / "meta.json").write_text(json.dumps({"version": "3.3", "check_problems": []}), encoding="utf-8")
        rec, problem = B.judge_pair({**self.spec, "version": "3.4"}, self.spec["tasks"][0], d, 1, B.random.Random(1))
        self.assertIsNone(rec)
        self.assertIn("3.3", problem)
        self.assertTrue(B.done_ok(d / "A", "3.3"))
        self.assertFalse(B.done_ok(d / "A", "3.4"))

    def test_a_run_that_leaves_the_folder_fails_only_in_such_a_set(self):
        (self.tmp / "real").mkdir()
        cmd = "x" * 400 + f" ; cat '{(self.tmp / 'real' / 'tracker.md').as_posix()}'"   # past where tool_line cuts
        stream = "\n".join(json.dumps(e) for e in (
            {"type": "system", "subtype": "init", "skills": []},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": cmd}}]}},
            {"type": "result", "subtype": "success"}))
        for skip, hit in ((None, False), (["knowledge/*"], True)):
            spec = {**self.spec, **({"leave_out": skip} if skip else {})}
            with mock.patch.object(B, "call", lambda *a, **k: (0, stream, "")), \
                    mock.patch.object(B.tempfile, "gettempdir", lambda: str(self.tmp / "t")), \
                    mock.patch.object(B.pathlib.Path, "home", lambda: self.tmp / "home"):
                meta = B.run_arm(spec, spec["tasks"][0], "B", self.tmp / f"o{hit}", "2026-12-23")
            self.assertEqual(any("outside the test" in p for p in meta["check_problems"]), hit, meta["check_problems"])


class TwoBrainsTest(unittest.TestCase):
    """Two brain arms: a named arm with another AGENTS.md, judged P against Q with no board write; usage."""
    setUp = EndToEndTest.setUp
    tearDown = EndToEndTest.tearDown

    def test_agents_ref_swaps_the_manual_in_the_copy_only(self):
        spec = B.load_tasks("deslop")
        task = spec["tasks"][0]
        work = self.tmp / "T-1"
        with mock.patch.object(B, "brain_files", lambda: ["AGENTS.md"]), \
                mock.patch.object(B, "agents_at", lambda ref: f"# manual at {ref}\n"):
            B.setup_work(spec, task, "A", work, agents_ref="main")
        self.assertEqual((work / "AGENTS.md").read_text("utf-8"), "# manual at main\n")
        self.assertNotEqual((B.ROOT / "AGENTS.md").read_text("utf-8"), "# manual at main\n")
        plain = self.tmp / "A-1"
        with mock.patch.object(B, "brain_files", lambda: ["AGENTS.md"]):
            B.setup_work(spec, task, "A", plain)
        self.assertEqual((plain / "AGENTS.md").read_bytes(), (B.ROOT / "AGENTS.md").read_bytes())

    def test_agents_at_reads_a_real_ref_and_fails_on_a_bad_one(self):
        self.assertTrue(B.agents_at("HEAD").startswith("#"))
        with self.assertRaises(RuntimeError):
            B.agents_at("no-such-ref-xyz")

    def test_name_needs_arm_a(self):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(B.cmd_run("deslop", self.out, "2026-12-17", only_arm="B", name="T"), 2)
            self.assertEqual(B.main(["judge", "deslop", "--out", str(self.out), "--arms", "T,T"]), 2)
        self.assertIn("--arm A", buf.getvalue())

    def test_judge_two_named_arms_both_orders_no_board(self):
        spec = B.load_tasks("save")
        for t in spec["tasks"]:
            for arm in ("T", "F", "T2", "F2"):
                d = self.out / "runs" / "2026-12-17" / "save" / t["id"] / arm
                d.mkdir(parents=True)
                (d / "output.md").write_text(f"output of arm {arm} end", encoding="utf-8")
                (d / "meta.json").write_text(json.dumps({"error": None, "check_problems": []}), encoding="utf-8")
        ids_of = {t["id"]: [c["id"] for c in t["rubric"]] for t in spec["tasks"]}
        calls = []

        def fake_call(cmd, cwd, timeout, stdin=None):
            calls.append(stdin)
            task = next(t for t in spec["tasks"] if t["prompt"] in stdin)
            x_is_t = stdin.index("output of arm T") < stdin.index("output of arm F")
            # Task 1: T wins both pairs. Task 2: always X (orders disagree: tie). Task 3: F wins pair 1, T pair 2.
            if task["id"] == spec["tasks"][0]["id"]:
                want_t = True
            elif task["id"] == spec["tasks"][1]["id"]:
                return 0, judgment("X", ids_of[task["id"]]), ""
            else:
                want_t = "arm T2 end" in stdin
            return 0, judgment("X" if want_t == x_is_t else "Y", ids_of[task["id"]]), ""

        with mock.patch.object(B, "call", fake_call), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.main(["judge", "save", "--out", str(self.out), "--date", "2026-12-17", "--samples", "2",
                         "--arms", "T,F", "--seed", "1"])
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertEqual(len(calls), 12)
        self.assertFalse((self.brain / B.BOARD_REL).exists())
        self.assertFalse((self.brain / B.LOG_REL).exists())
        day = self.out / "runs" / "2026-12-17" / "save"
        summary = json.loads((day / "judge-T-F-summary.json").read_text("utf-8"))
        self.assertEqual([t["winner"] for t in summary["tasks"]], ["T", "tie", "tie"])
        self.assertEqual((summary["won"], summary["tied"], summary["lost"]), (1, 2, 0))
        rec = json.loads((day / spec["tasks"][0]["id"] / "judge-T-F-2.json").read_text("utf-8"))
        self.assertEqual(rec["winner"], "T")
        self.assertEqual(sorted(rec["passes"]), ["F", "T"])

    def test_usage_counts_every_model_and_the_first_call(self):
        s = stream(INIT_PLAIN,
                   {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [], "usage": {
                       "input_tokens": 2, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 50}}},
                   {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [], "usage": {
                       "input_tokens": 9, "cache_read_input_tokens": 999}}},
                   dict(RESULT_OK, modelUsage={"m1": {"inputTokens": 10, "cacheReadInputTokens": 1000,
                                                      "cacheCreationInputTokens": 200, "outputTokens": 30},
                                               "m2": {"inputTokens": 5, "outputTokens": 7}}))
        self.assertEqual(B.usage(s), {"tokens_in": 1215, "tokens_out": 37, "first_context": 152})
        self.assertEqual(B.usage(stream(dict(RESULT_OK, usage={"input_tokens": 4, "output_tokens": 2}))),
                         {"tokens_in": 4, "tokens_out": 2, "first_context": 0})


def graded(winner, ids, xs, ys):
    """A judgment with 0 to 3 grades: xs and ys are one grade per check; pass when the grade is 2 or more."""
    return json.dumps({"result": json.dumps({"checks": [
        {"id": i, "X": "pass" if gx >= 2 else "fail", "Y": "pass" if gy >= 2 else "fail", "Xs": gx, "Ys": gy, "why": "w"}
        for i, gx, gy in zip(ids, xs, ys)], "winner": winner, "reason": "r"})})


class MarginTest(unittest.TestCase):
    """The graded margin: grades parsed and kept in line with pass or fail, scores, the board column, --arms, vs-last."""
    setUp = EndToEndTest.setUp
    tearDown = EndToEndTest.tearDown

    def test_grades_parse_and_follow_pass_or_fail(self):
        d = B.parse_judgment(json.dumps({"checks": [{"id": "C1", "X": "pass", "Y": "fail", "Xs": 1, "Ys": "3"}],
                                         "winner": "X"}), ["C1"])
        self.assertEqual((d["checks"][0]["Xs"], d["checks"][0]["Ys"]), (2, 1))
        with self.assertRaises(ValueError):
            B.parse_judgment(json.dumps({"checks": [{"id": "C1", "X": "pass", "Y": "fail", "Xs": 7, "Ys": 0}],
                                         "winner": "X"}), ["C1"])
        # No grades (a judgment from before 2026-12-19): parses, and has no scores.
        old = B.parse_judgment(json.dumps({"checks": [{"id": "C1", "X": "pass", "Y": "fail"}], "winner": "X"}), ["C1"])
        self.assertNotIn("scores", B.unblind(old, "A"))

    def test_score_and_margin(self):
        d = {"checks": [{"id": "C1", "X": "pass", "Y": "pass", "Xs": 3, "Ys": 2},
                        {"id": "C2", "X": "pass", "Y": "fail", "Xs": 3, "Ys": 1}], "winner": "X"}
        u = B.unblind(d, "B")
        self.assertEqual(u["scores"], {"B": 10.0, "A": 5.0})
        self.assertEqual(B.margins_of([u]), [-5.0])
        st = B.margin_stats([1.0, 3.0])
        self.assertEqual((st["margin"], st["margin_sd"], st["margin_range"], st["margin_n"]), (2.0, 1.0, [1.0, 3.0], 2))
        self.assertEqual(B.fmt_margin(st), "+2.0 (sd 1.0, n 2)")
        self.assertEqual(B.fmt_margin({}), "-")

    def test_judge_writes_margin_to_record_log_and_board(self):
        spec = B.load_tasks("save")
        SamplesTest.outputs2(self, "save", spec)
        ids_of = {t["id"]: [c["id"] for c in t["rubric"]] for t in spec["tasks"]}

        def fake_call(cmd, cwd, timeout, stdin=None):
            task = next(t for t in spec["tasks"] if t["prompt"] in stdin)
            ids = ids_of[task["id"]]
            x_is_a = stdin.index("output of arm A") < stdin.index("output of arm B")
            a, b = [3] * len(ids), [2] * len(ids)   # A all 3s, B all 2s: margin +10/3 per judgment
            return 0, graded("X" if x_is_a else "Y", ids, a if x_is_a else b, b if x_is_a else a), ""

        with mock.patch.object(B, "call", fake_call), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.cmd_judge("save", self.out, "2026-12-17", seed=1, samples=2)
        self.assertEqual(rc, 0, buf.getvalue())
        rec = json.loads((self.out / "runs" / "2026-12-17" / "save" / spec["tasks"][0]["id"] / "judge.json").read_text("utf-8"))
        self.assertEqual((rec["margin"], rec["margin_sd"], rec["margin_n"]), (3.33, 0.0, 2))
        self.assertEqual(rec["scores"]["A"], [10.0, 10.0])
        log = [json.loads(l) for l in (self.brain / B.LOG_REL).read_text("utf-8").splitlines()]
        self.assertEqual(log[0]["margin_n"], 4)
        self.assertEqual(log[-1]["margin"], 3.33)
        self.assertIn("| save | 2026-12-17 | 3 | 0 | 0 | +3.3 (sd 0.0, n 12) |",
                      (self.brain / B.BOARD_REL).read_text("utf-8"))

    def test_old_six_cell_board_still_reads(self):
        path = self.brain / B.BOARD_REL
        path.parent.mkdir(parents=True)
        path.write_text(B.BOARD_HEAD.replace(" Margin |", "").replace(" --- | --- |\n", " --- |\n", 1)
                        + "| stress | 2026-12-17 | 1 | 2 | 0 | does not beat plain Claude |\n", encoding="utf-8")
        self.assertEqual(B.board_rows(path.read_text("utf-8"))["stress"][5:], ["-", "-", "-", "-", "no", B.NOT_BEATS])
        self.assertEqual([s[0] for s in B.failing_skills(self.brain)], ["stress"])
        B.upsert_board(path, "save", "2026-12-19", 3, 0, 0, "+2.0 (sd 1.0, n 6)")
        rows = B.board_rows(path.read_text("utf-8"))
        self.assertEqual(sorted(rows), ["save", "stress"])
        self.assertEqual(rows["save"][5], "+2.0 (sd 1.0, n 6)")

    def write_arm(self, spec, task_id, name, model=None):
        d = self.out / "runs" / "2026-12-17" / spec["skill"] / task_id / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "output.md").write_text(f"output of arm {name} end", encoding="utf-8")
        (d / "meta.json").write_text(json.dumps({"error": None, "check_problems": [], "model": model or B.MODEL}), encoding="utf-8")

    def test_vs_last_runs_both_arms_resumes_and_writes_the_margin(self):
        spec = B.load_tasks("save")
        tid = spec["tasks"][0]["id"]
        ids = [c["id"] for c in spec["tasks"][0]["rubric"]]
        self.write_arm(spec, tid, "Cur")   # sample 1 of Cur already run: kept
        runs = []

        def fake_run(skill, out_root, date, only_task, only_arm, sample, version, name, agents_ref, brain_ref):
            runs.append((only_task, name, sample, brain_ref))
            self.write_arm(spec, only_task, B.arm_dir(name, sample))
            return 0

        def fake_call(cmd, cwd, timeout, stdin=None):
            x_is_cur = stdin.index("output of arm Cur") < stdin.index("output of arm Last")
            cur, last = [3] * len(ids), [3] * (len(ids) - 1) + [2]
            return 0, graded("X" if x_is_cur else "Y", ids, cur if x_is_cur else last, last if x_is_cur else cur), ""

        with mock.patch.object(B, "cmd_run", fake_run), mock.patch.object(B, "call", fake_call), \
                mock.patch.object(B, "tree_at", lambda ref: {}), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = B.main(["vs-last", "save", "--out", str(self.out), "--date", "2026-12-17", "--task", tid,
                         "--samples", "2", "--seed", "1"])
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertEqual(runs, [(tid, "Last", 1, "main"), (tid, "Cur", 2, None), (tid, "Last", 2, "main")])
        summary = json.loads((self.out / "runs" / "2026-12-17" / "save" / "judge-Cur-Last-summary.json").read_text("utf-8"))
        want = round(10 / (3 * len(ids)), 2)
        self.assertEqual((summary["margin"], summary["margin_n"], summary["won"]), (want, 4, 1))
        self.assertEqual(summary["tasks"][0]["margins"], [want] * 4)
        self.assertFalse((self.brain / B.BOARD_REL).exists())

    def test_vs_last_never_resumes_on_another_models_runs(self):
        spec = B.load_tasks("save")
        tid = spec["tasks"][0]["id"]
        self.write_arm(spec, tid, "Cur", "claude-opus-5-5")
        with mock.patch.object(B, "cmd_run", lambda *a, **k: self.fail("ran beside another model's runs")), \
                mock.patch.object(B, "tree_at", lambda ref: {}), contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(B.main(["vs-last", "save", "--out", str(self.out), "--date", "2026-12-17", "--task", tid]), 2)
        self.assertIn("claude-opus-5-5", buf.getvalue())

    def test_arms_or_samples_of_two_models_are_not_judged_and_records_name_the_models(self):
        spec = B.load_tasks("save")
        ids_of = {t["prompt"]: [c["id"] for c in t["rubric"]] for t in spec["tasks"]}
        for t in spec["tasks"]:
            for arm in ("A", "B", "T", "F"):
                self.write_arm(spec, t["id"], arm)

        def fake_call(cmd, cwd, timeout, stdin=None):
            return 0, judgment("tie", next(i for p, i in ids_of.items() if p in stdin)), ""

        day = self.out / "runs" / "2026-12-17" / "save"
        with mock.patch.object(B, "call", fake_call), mock.patch.object(B, "ROOT", self.brain), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(B.cmd_judge("save", self.out, "2026-12-17", seed=1), 0)
            self.assertEqual(B.cmd_judge("save", self.out, "2026-12-17", seed=1, arms=("T", "F")), 0)
        self.assertNotIn("not comparable", buf.getvalue())
        one = day / spec["tasks"][0]["id"]
        for f in (one / "judge.json", one / "judge-T-F.json", day / "judge-T-F-summary.json"):
            r = json.loads(f.read_text("utf-8"))
            self.assertEqual((r["run_model"], r["judge_model"]), (B.MODEL, B.MODEL), f.name)
        for line in (self.brain / B.LOG_REL).read_text("utf-8").splitlines():
            r = json.loads(line)
            self.assertEqual((r["run_model"], r["judge_model"], r["version"]), (B.MODEL, B.MODEL, spec["version"]))
        self.assertEqual(B.board_rows((self.brain / B.BOARD_REL).read_text("utf-8"))["save"][9], "yes")
        self.assertTrue(B.failing_skills(self.brain)[0][-1])

        last = spec["tasks"][-1]["id"]
        for arm in ("B", "F"):
            self.write_arm(spec, last, arm, "claude-opus-5-5")
        with mock.patch.object(B, "call", lambda *a, **k: self.fail("judged across models")), \
                mock.patch.object(B, "ROOT", self.brain), contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(B.cmd_judge("save", self.out, "2026-12-17", seed=1), 1)
            self.assertEqual(B.cmd_judge("save", self.out, "2026-12-17", seed=1, arms=("T", "F")), 1)
        self.assertEqual(buf.getvalue().count("different models (claude-opus-5-5, claude-opus-5-6)"), 2)

    def test_a_row_of_another_model_or_task_set_reads_not_comparable(self):
        path = self.brain / B.BOARD_REL
        v = B.load_tasks("save")["version"]
        B.upsert_board(path, "save", "2026-12-20", 0, 3, 0, "-", v, "claude-opus-5-5", "claude-opus-5-5")
        B.upsert_board(path, "review", "2026-12-22", 0, 3, 0, "-", "2.1", B.MODEL, B.MODEL)
        B.upsert_board(path, "stress", "2026-12-22", 0, 3, 0, "-", B.load_tasks("stress")["version"], B.MODEL, B.MODEL)
        self.assertEqual({s[0]: s[-1] for s in B.failing_skills(self.brain)}, {"save": False, "review": False, "stress": True})
        b = S.Brain(self.brain, S.dt.date(2026, 12, 22), 3, self.tmp / "claude")
        with mock.patch.object(S, "near_dups", lambda b: ([], "")), mock.patch.object(S, "dead_cites", lambda b: ([], "")):
            text = S.prune_text(b, {"sections": {s: [] for s in S.SECTIONS}})
        line = {s: next(l for l in text.splitlines() if f"skill {s} |" in l) for s in ("save", "stress")}
        self.assertIn("not comparable with new scores", line["save"])
        self.assertIn("run its baseline again first", line["save"])
        self.assertNotIn("comparable", line["stress"])
        # a new score over an old row says so
        results = [{"winner": "A", "version": v, "run_model": B.MODEL, "judge_model": B.MODEL, "judgments": []}]
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            B.write_results("save", "2026-12-22", results, self.brain)
        self.assertIn(f"save: not comparable with its last row (2026-12-20: task set {v}, run claude-opus-5-5", buf.getvalue())

    def test_vs_last_needs_out_and_a_real_ref(self):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(B.main(["vs-last", "save"]), 2)
            self.assertEqual(B.main(["vs-last", "save", "--out", str(self.out), "--ref", "no-such-ref-xyz"]), 2)
        self.assertIn("no-such-ref-xyz", buf.getvalue())


class SessionTasksTest(unittest.TestCase):
    """Session tasks (the session start) and a whole old tree as a brain arm."""

    def test_session_spec_needs_no_invoke_and_arm_a_gets_the_prompt_alone(self):
        spec = {"skill": "startup", "kind": "session", "invoke": "", "skill_file": "core/scripts/startup.py",
                "tasks": [{"id": f"t{i}", "prompt": "morning", "rubric": [{"id": "C1", "check": "c"}] * 3}
                          for i in range(3)]}
        self.assertEqual(B.validate(spec, pathlib.Path(".")), [])
        self.assertEqual(B.arm_prompt(spec, spec["tasks"][0], "A"), "morning")
        # invoke "" is fine for any spec (a trigger test); a spec that is no session still needs the key
        plain = {k: v for k, v in spec.items() if k not in ("kind", "invoke")}
        self.assertIn("no invoke", B.validate(plain, pathlib.Path(".")))
        self.assertEqual(B.validate({k: v for k, v in spec.items() if k != "invoke"}, pathlib.Path(".")), [])

    def test_brain_check_on_a_session_needs_the_startup_load(self):
        hook = {"type": "system", "subtype": "hook_response", "hook_event": "SessionStart",
                "output": "PM Brain startup load (x).\r\nRead in full"}
        start = B.session_context(stream(hook, INIT_PLAIN, RESULT_OK))
        self.assertEqual(start, ["PM Brain startup load (x).\nRead in full"])
        self.assertEqual(B.brain_check(INIT_PLAIN, "startup", start), [])
        self.assertTrue(B.brain_check(INIT_PLAIN, "startup", []))
        self.assertTrue(B.brain_check(INIT_PLAIN, "startup"))  # not a session: the skill must load
        out = B.render(["hi"], [], [], [], pathlib.Path("/w"), start)
        self.assertLess(out.index("## Session start context"), out.index("## Messages"))
        self.assertNotIn("Session start", B.render(["hi"], [], [], [], pathlib.Path("/w")))

    def test_the_judge_never_reads_the_arms_folder_name_in_a_path(self):
        work = pathlib.PureWindowsPath("D:\\out\\work\\2026-12-20\\stress\\t1\\Cur-101010")
        forms = ("D:\\out\\work\\2026-12-20\\stress\\t1\\Cur-101010\\a.md", "d:/out/work/2026-12-20/stress/t1/Cur-101010/a.md",
                 "/d/out/work/2026-12-20/stress/t1/Cur-101010/a.md", "/mnt/d/out/work/2026-12-20/stress/t1/Cur-101010/a.md",
                 json.dumps("D:\\out\\work\\2026-12-20\\stress\\t1\\Cur-101010\\a.md"),
                 "projects/D--out-work-2026-12-20-stress-t1-Cur-101010/x.jsonl",
                 "D:/out/work/2026-12-20/stress/t1/Cur-101010-origin.git",
                 "/d/out/work/2026-12-20/stress/t1/Cu")             # a tool line cut at its length limit
        for f in forms:
            out = B.render(["see " + f], ["Bash: cd " + f], [f], ["### " + f], work)
            self.assertNotIn("Cu", out, f)
            self.assertEqual(out.count("<work>"), 4, out)
        posix = pathlib.PurePosixPath("/home/me/out/t1/A-101010")
        self.assertEqual(B.neutral_paths("cd /home/me/out/t1/A-101010/task", posix), "cd <work>/task")
        self.assertEqual(B.neutral_paths("cd /home/me/out/t1/A-1010109", posix), "cd /home/me/out/t1/A-1010109")

    def test_ref_copies_the_tree_at_that_ref_without_evals(self):
        tree = B.tree_at("HEAD")
        self.assertIn("AGENTS.md", tree)
        self.assertFalse(any(k.startswith("core/evals/") for k in tree))
        for files in (tree, B.brain_files()):   # past judges' reasons would tell a run the right answers
            self.assertFalse({"knowledge/org/baseline.jsonl", "knowledge/org/baseline-confidence.md"} & set(files))
        with self.assertRaises(RuntimeError):
            B.tree_at("no-such-ref-xyz")
        spec = B.load_tasks("deslop")
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            with mock.patch.object(B, "tree_at", lambda ref: {"AGENTS.md": b"# old\n", "core/x.py": b"x"}):
                B.setup_work(spec, spec["tasks"][0], "A", tmp / "A-1", tree_ref="abc")
            self.assertEqual((tmp / "A-1" / "AGENTS.md").read_bytes(), b"# old\n")
            self.assertTrue((tmp / "A-1" / "core" / "x.py").is_file())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(B.cmd_run("deslop", tmp, "2026-12-17", only_arm="B", tree_ref="HEAD"), 2)
        self.assertIn("--ref", buf.getvalue())


class MeasureTest(unittest.TestCase):
    def test_facts_and_word_counts(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        try:
            (tmp / "task").mkdir()
            old = "Beta on April 14 \u2014 see EXP-112 and docs/export-spec.md, 500 emails."
            (tmp / "task" / "a.md").write_text("Beta on April 14, see EXP-112.", encoding="utf-8")
            line = B.measure({"task/a.md": old}, tmp)[0]
            self.assertIn("em dashes 1 -> 0", line)
            self.assertIn("facts missing: 500, docs/export-spec.md", line)
            (tmp / "task" / "a.md").write_text("Budget 120 seats, due 2026-12-05", encoding="utf-8")
            line = B.measure({"task/a.md": "Budget 12 seats, due 2026-12-05, 20 plans"}, tmp)[0]
            self.assertTrue(line.endswith("facts missing: 12, 20"), line)
            (tmp / "task" / "a.md").write_text(old, encoding="utf-8")
            self.assertEqual(B.measure({"task/a.md": old}, tmp), ["task/a.md: unchanged"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
