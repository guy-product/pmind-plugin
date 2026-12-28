"""Tests for core/scripts/correction_judge.py, the model call stubbed. Run: python3 core/scripts/tests/test_correction_judge.py"""

from __future__ import annotations

import json, pathlib, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import correction_judge as J  # noqa: E402


def done(stdout):
    return subprocess.CompletedProcess([], 0, stdout=stdout, stderr="")


class BandTest(unittest.TestCase):
    def test_two_groups_or_a_strong_word_is_sure(self):
        self.assertEqual(J.band("x", "", ["corrects: no", "repeats: i said"]), "sure")
        self.assertEqual(J.band("x", "", ["repeats: still not"]), "sure")

    def test_one_weak_word_is_weak(self):
        for h in ("overrides: should be", "corrects: wrong", "repeats: remember", "repeats: i asked for", "overrides: not for"):
            self.assertEqual(J.band("x", "", [h]), "weak", h)

    def test_no_fire_needs_a_cue_and_a_reply_before_it(self):
        self.assertEqual(J.band("why is this here", "reply", []), "cue")
        self.assertEqual(J.band("why is this here", "", []), "none")
        self.assertEqual(J.band("add the chart please", "reply", []), "none")


class CascadeTest(unittest.TestCase):
    def test_judge_decides_unsure_only_and_rules_fill_a_gap(self):
        rows = [{"id": "a", "text": "x", "prev": "r"}, {"id": "b", "text": "why", "prev": "r"},
                {"id": "c", "text": "x", "prev": "r"}, {"id": "d", "text": "plain ask", "prev": "r"},
                {"id": "e", "text": "x", "prev": "r"}]
        hits = [["corrects: no", "repeats: i said"], [], ["overrides: should be"], [], ["overrides: should be"]]
        labels = {"a": "other", "b": "correction", "c": "other", "d": "correction"}
        # a sure (judge ignored), b cue -> judge yes, c weak -> judge no, d none (judge ignored), e weak, unjudged -> rules yes
        self.assertEqual(J.cascade(rows, hits, labels), [True, True, False, False, True])

    def test_prf(self):
        self.assertEqual(J.prf([True, True, False, False], [True, False, True, False]),
                         {"P": 0.5, "R": 0.5, "F1": 0.5, "TP": 1, "FP": 1, "FN": 1})


class MissingSetTest(unittest.TestCase):
    """The labeled sets hold the owner's own messages and do not ship: a scorer whose set is not there says so."""

    def check(self, *cmd):
        r = subprocess.run([*map(str, cmd)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("no labeled set at", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotIn("ENOENT", r.stderr)

    def test_each_scorer_names_the_missing_set(self):
        checks = HERE.parents[1] / "evals" / "checks"
        gone = pathlib.Path(tempfile.gettempdir()) / "no-such-folder" / "set.jsonl"
        self.check(sys.executable, HERE.parent / "correction_judge.py", "score", "--out", gone.parent, "--gold", gone)
        self.check(sys.executable, checks / "score_rows.py", "--set", gone)
        if shutil.which("node"):
            self.check("node", checks / "score_corrections.mjs", "--gold", gone)
            self.check("node", checks / "score_opens.mjs", "--set", gone)
        self.assertFalse(gone.parent.exists(), "nothing is written when the set is missing")


class ScoreTest(unittest.TestCase):
    def test_a_judge_that_never_answers_is_a_failure(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        gold = tmp / "gold.jsonl"
        gold.write_text(json.dumps({"id": "a", "text": "why is this here", "prev": "r", "label": "correction"}) + "\n",
                        encoding="utf-8")
        args = mock.Mock(gold=str(gold), out=str(tmp / "out"), part="all", judge_all=False, batch=20)
        with mock.patch.object(J, "detector_hits", return_value=[[]]):
            with mock.patch.object(J, "judge_batch", side_effect=RuntimeError("no login")):
                self.assertEqual(J.score(args), 1)
            with mock.patch.object(J, "judge_batch", return_value={"a": "correction"}):
                self.assertEqual(J.score(args), 0)


class JudgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_batches_cache_and_drop_bad_labels(self):
        calls = []

        def fake(cmd, input, **kw):
            calls.append(input)
            ids = [l.split("### id ")[1] for l in input.splitlines() if l.startswith("### id ")]
            labs = [{"id": i, "label": "maybe" if i == "m3" else "correction"} for i in ids]
            return done(json.dumps({"result": "ok " + json.dumps({"labels": labs})}))

        items = [{"id": f"m{i}", "text": f"t{i}", "prev": ""} for i in range(5)]
        cache = self.tmp / "c.jsonl"
        with mock.patch.object(J.subprocess, "run", side_effect=fake):
            got = J.judged(items, cache, batch=2)
            self.assertEqual(len(calls), 3)
            self.assertEqual(sorted(got), ["m0", "m1", "m2", "m4"])
            self.assertIn(J.MODEL, " ".join(J.subprocess.run.call_args.args[0]))
            J.judged(items, cache, batch=2)
            self.assertEqual(len(calls), 3 + 1, "only m3, never labeled, goes again")

    def test_a_label_from_another_model_is_judged_again(self):
        cache = self.tmp / "c.jsonl"
        cache.write_text('{"id": "a", "label": "other"}\n{"id": "b", "label": "other", "model": "claude-opus-5-5"}\n'
                         + json.dumps({"id": "c", "label": "other", "model": J.MODEL}) + "\n", encoding="utf-8")
        sent = []

        def fake(items):
            sent.extend(it["id"] for it in items)
            return {it["id"]: "correction" for it in items}

        with mock.patch.object(J, "judge_batch", fake):
            got = J.judged([{"id": i, "text": "t"} for i in "abc"], cache, 5)
            self.assertEqual((sent, got), (["a", "b"], {"a": "correction", "b": "correction", "c": "other"}))
            J.judged([{"id": i, "text": "t"} for i in "abc"], cache, 5)
        self.assertEqual(sent, ["a", "b"], "the new labels are cached with the model")

    def test_score_names_the_judge_model(self):
        gold = self.tmp / "g.jsonl"
        gold.write_text('{"id": "a", "text": "no", "prev": "r", "label": "correction"}\n', encoding="utf-8")
        with mock.patch.object(J, "detector_hits", return_value=[["x: a", "y: b"]]):
            self.assertEqual(J.main(["score", "--out", str(self.tmp), "--gold", str(gold)]), 0)
        self.assertEqual(json.loads((self.tmp / "score.json").read_text("utf-8"))["judge_model"], J.MODEL)
        self.assertIn(J.MODEL, (self.tmp / "score.md").read_text("utf-8"))

    def test_claude_starts_by_its_full_path_and_a_missing_one_is_no_crash(self):
        items = [{"id": "m", "text": "t", "prev": ""}]
        ok = done(json.dumps({"result": '{"labels": [{"id": "m", "label": "other"}]}'}))
        with mock.patch("shutil.which", return_value="C:/npm/claude.CMD"), \
                mock.patch.object(J.subprocess, "run", return_value=ok) as run:
            self.assertEqual(J.judged(items, None, 1), {"m": "other"})
            self.assertEqual(run.call_args.args[0][0], "C:/npm/claude.CMD")
        with mock.patch.object(J.subprocess, "run", side_effect=FileNotFoundError("claude")):
            self.assertEqual(J.judged(items, None, 1), {})

    def test_score_without_a_gold_file_is_a_usage_error(self):
        self.assertEqual(J.main(["score", "--out", str(self.tmp), "--gold", str(self.tmp / "none.jsonl")]), 2)

    def test_detector_hits_runs_the_rules(self):
        if not shutil.which("node"):
            self.skipTest("no node")
        hits = J.detector_hits(["no, I said shorter", "thanks, ship it"])
        self.assertTrue(hits[0])
        self.assertEqual(hits[1], [])


if __name__ == "__main__":
    unittest.main()
