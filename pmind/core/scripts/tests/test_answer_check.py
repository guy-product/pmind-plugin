"""Tests for core/scripts/answer_check.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, os, shutil, sys, tempfile, unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import answer_check as A  # noqa: E402


class AnswerCheckTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "decisions").mkdir()
        (self.root / "decisions/2026-01-05-export.md").write_text("# Decision record: export\n", encoding="utf-8")
        (self.root / "drafts").mkdir()
        # The fire log goes into this folder, never the real brain's (lib.find_config reads PM_BRAIN_CONFIG first).
        self.config = self.root / "brain.config.json"
        self.set_fires(self.root / "fires")
        env = mock.patch.dict(os.environ, {"PM_BRAIN_CONFIG": str(self.config)})
        env.start()
        self.addCleanup(env.stop)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def set_fires(self, d):
        self.config.write_text(json.dumps({"brainRoot": ".", "fires": {"dir": str(d)}}), encoding="utf-8")

    def fires(self):
        d = self.root / "fires"
        return [json.loads(l) for f in sorted(d.glob("*.jsonl")) for l in f.read_text("utf-8").splitlines()] if d.is_dir() else []

    def run_on(self, text, *extra):
        f = self.root / "drafts/answer.md"
        f.write_text(text, encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = A.main([str(f), "--brain", str(self.root), *extra])
        return code, out.getvalue(), err.getvalue(), f

    def test_keeps_cited_lines_and_drops_the_rest(self):
        code, out, err, _ = self.run_on(
            "## Answer\n"
            "- We ship export first  [src: decision](../decisions/2026-01-05-export.md)\n"
            "- Customers love it\n"
            "- Birch asked for it  [src: said, Birch CSM, 2026-01-02]\n"
            "- See `decisions/2026-01-05-export.md` § Background\n")
        self.assertEqual(code, 0)
        self.assertIn("We ship export first", out)
        self.assertIn("Birch asked for it", out)
        self.assertIn("decisions/2026-01-05-export.md` § Background", out)
        self.assertNotIn("Customers love it", out)
        self.assertIn("dropped (no source): - Customers love it", err)

    def test_a_sentence_opening_with_a_digit_or_a_hebrew_letter_needs_its_own_source(self):
        cite = "`decisions/2026-01-05-export.md`"
        _, out, err, _ = self.run_on(f"Export shipped in May {cite}. 40 customers churned after it. Nobody objected.\n")
        self.assertEqual(out.strip(), f"Export shipped in May {cite}.")
        self.assertEqual(err.count("dropped"), 2)
        _, out, _, _ = self.run_on(f"\u05d4\u05dc\u05e7\u05d5\u05d7 \u05d0\u05de\u05e8 {cite}. \u05d6\u05d4 \u05d1\u05dc\u05d9 \u05de\u05e7\u05d5\u05e8.\n")
        self.assertNotIn("\u05d1\u05dc\u05d9", out)
        for s in (f"Ticket No. 5 took approx. 40 days {cite}.", f"It shipped. {cite} 40 customers asked {cite}."):
            self.assertEqual(self.run_on(s + "\n")[1].strip(), s)

    def test_local_tag_path_may_hold_a_space(self):
        out = self.run_on("- Birch pays yearly  [src: local:docs-export/Team Wiki/a.md]\n- Customers love it\n")[1]
        self.assertIn("Birch pays yearly", out)
        self.assertNotIn("Customers love it", out)

    def test_broken_link_is_struck_and_its_line_dropped(self):
        code, out, err, _ = self.run_on("- Export is late  [src: plan](../knowledge/nowhere.md)\n"
                                        "- Export ships first  [src: d](../decisions/2026-01-05-export.md)\n")
        self.assertIn("broken link ../knowledge/nowhere.md", err)
        self.assertNotIn("Export is late", out)

    def test_hunch_and_chat_only_are_no_source(self):
        code, out, _, _ = self.run_on("- I think so  [src: hunch, Sam, 2026-01-05]\n- Said here  [src: chat only]\n")
        self.assertEqual(code, 1)
        self.assertEqual(out.strip(), A.NOT_IN)

    def test_sentences_in_a_paragraph_are_judged_one_by_one(self):
        code, out, _, _ = self.run_on(
            "Export goes first [d](../decisions/2026-01-05-export.md). Everyone agrees. "
            "Sam said so [src: said, Sam, 2026-01-04].\n")
        self.assertEqual(code, 0)
        self.assertIn("Export goes first", out)
        self.assertIn("Sam said so", out)
        self.assertNotIn("Everyone agrees", out)

    def test_a_named_gap_stays_beside_a_cited_line(self):
        code, out, err, _ = self.run_on(
            "- We ship export first  [src: decision](../decisions/2026-01-05-export.md)\n"
            "- Not in the sources: who approved the date\n\n"
            "Not in the sources: the price. Dana set it at 40.\n")
        self.assertEqual(code, 0)
        self.assertIn("- Not in the sources: who approved the date", out)
        self.assertIn("Not in the sources: the price.", out)
        self.assertNotIn("Dana", out)
        self.assertNotIn("who approved", err)

    def test_a_gap_alone_is_no_answer(self):
        code, out, _, _ = self.run_on("- Not in the sources: who approved the date\n- Customers love it\n")
        self.assertEqual((code, out.strip()), (1, A.NOT_IN))

    def test_empty_heading_goes_and_write_puts_it_back(self):
        code, out, _, f = self.run_on("## Kept\n- ok [d](../decisions/2026-01-05-export.md)\n\n## Empty\n- nope\n",
                                      "--write")
        self.assertNotIn("## Empty", out)
        self.assertEqual(f.read_text(encoding="utf-8"), out)

    def test_fire_line_per_drop_reason_and_a_failed_write_changes_nothing(self):
        text = "- ok [d](../decisions/2026-01-05-export.md)\n- Customers love it\n- And more\n"
        code, out, err, _ = self.run_on(text)
        got = self.fires()
        self.assertEqual(len(got), 1, got)
        line = {k: v for k, v in got[0].items() if k not in ("date", "machine", "platform")}
        self.assertEqual(line, {"mod": "answer_check", "check": "answer-check", "answer": "warn",
                                "detail": "no source x2: answer.md"})
        self.assertRegex(got[0]["date"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
        code2, _, _, _ = self.run_on("- nope\n")
        self.assertEqual(code2, 1)
        self.assertEqual({k: self.fires()[-1][k] for k in ("answer", "detail")},
                         {"answer": "block", "detail": "not in the sources: answer.md"})
        blocked = self.root / "blocked"
        blocked.write_text("a file, so no folder can be made under it", encoding="utf-8")
        self.set_fires(blocked / "fires")
        self.assertEqual(self.run_on(text)[:3], (code, out, err))

    def note(self):
        (self.root / "drafts/notes.md").write_text("n\n", encoding="utf-8")

    def test_a_source_after_the_full_stop_belongs_to_the_sentence_before(self):
        self.note()
        text = ("Churn rose to 4% in Q3. [src: said, Dana Levi, 2026-11-02]\n\nThe pilot ended early. [notes](notes.md)\n\n"
                "Trials are long. [notes](notes.md) Everyone agrees. [The notes](notes.md) say why.\n")
        code, out, err, _ = self.run_on(text)
        self.assertEqual(code, 0)
        self.assertEqual(out, text.replace(" Everyone agrees.", ""))
        self.assertEqual(err.strip(), "dropped (no source): Everyone agrees.")

    def test_wrapped_lines_are_one_bullet_or_sentence(self):
        self.note()
        text = ("- We chose Postgres because the\n  team knew it ([d](notes.md))\n- Customers\n  love it\n\n"
                "We picked the short trial after\nthe March test, per [d](notes.md).\n")
        code, out, err, _ = self.run_on(text)
        self.assertEqual(code, 0)
        self.assertEqual(out, text.replace("- Customers\n  love it\n", ""))
        self.assertEqual(err.strip(), "dropped (no source): - Customers love it")

    def test_section_in_the_code_span_and_an_encoded_link_are_sources(self):
        (self.root / "drafts/two words.md").write_text("n\n", encoding="utf-8")
        text = "- Moved, `decisions/2026-01-05-export.md § Background`\n- Trials are 14 days, [src](two%20words.md)\n"
        self.assertEqual(self.run_on(text)[:3], (0, text, ""))

    def test_a_table_with_a_kept_row_keeps_its_header(self):
        self.note()
        head = "| Account | Source |\n| --- | --- |\n"
        code, out, err, _ = self.run_on(head + "| Harbor | [notes](notes.md) |\n| Birch | none |\n")
        self.assertEqual((code, out), (0, head + "| Harbor | [notes](notes.md) |\n"))
        self.assertEqual(err.strip(), "dropped (no source): | Birch | none |")
        self.assertEqual(self.run_on(head + "| Birch | none |\n")[:2], (1, A.NOT_IN + "\n"))

    def test_a_web_link_stays_in_a_kept_line_and_is_no_source(self):
        self.note()
        text = "- It starts in May ([notes](notes.md)), see [the page](https://example.com/pilot)\n"
        self.assertEqual(self.run_on(text)[:3], (0, text, ""))
        code, _, err, _ = self.run_on("- It starts in May, see [the page](https://example.com/pilot)\n")
        self.assertEqual(code, 1)
        self.assertIn("dropped (no source)", err)

    def test_a_number_after_an_abbreviation_is_the_same_sentence(self):
        self.note()
        for said in ("The release shipped on Dec. 24 after two delays", "We spoke to e.g. 40 customers", "See item no. 5 in the list"):
            text = said + " [notes](notes.md).\n"
            self.assertEqual(self.run_on(text)[:3], (0, text, ""))

    def test_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(A.main([]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
