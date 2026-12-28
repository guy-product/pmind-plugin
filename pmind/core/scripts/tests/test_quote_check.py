"""Tests for core/scripts/quote_check.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, shutil, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import quote_check as Q  # noqa: E402

FILLER = "Interviewer: Okay, and what happens on the other days of the week, walk me through it? " * 8
TRANSCRIPT = (
    "# Acme call, 2026-01-05\n\n"
    "[00:01] Dana: Honestly the export is the worst part of my week, I dread Fridays.\n"
    "[00:02] Interviewer: Why?\n"
    "[00:03] Dana: Because the CSV comes out broken and I have to fix every row by hand in Excel.\n"
    "[00:04] Dana: I don't trust the numbers anymore, so I check them twice.\n"
    f"{FILLER}\n"
    "[00:20] Dana: We would pay more if the sync just worked without me checking it.\n"
)
LINK = "[src: acme call](../../../../source/interviews/2026-01-05-acme.md)"


class QuoteCheckTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for d in ("knowledge/users/voc/calls", "decisions", "source/interviews", "drafts"):
            (self.root / d).mkdir(parents=True)
        (self.root / "AGENTS.md").write_text("# Brain\n", encoding="utf-8")
        (self.root / "source/interviews/2026-01-05-acme.md").write_text(TRANSCRIPT, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def rows(self, body, rel="knowledge/users/voc/calls/2026-01-05-acme.md", extra=()):
        f = self.root / rel
        f.write_text("# Digest\n\n" + body, encoding="utf-8")
        return Q.check_file(f.resolve(), self.root.resolve(), [Path(e).resolve() for e in extra], Q.THRESHOLD, {})

    def one(self, body, **kw):
        rows = self.rows(body, **kw)
        self.assertEqual(len(rows), 1, rows)
        return rows[0]

    def test_verbatim(self):
        r = self.one(f'- Observation: "the export is the worst part of my week" {LINK}\n')
        self.assertEqual((r[1], r[5]), ("VERIFIED", False))

    def test_curly_quotes_and_apostrophe(self):
        r = self.one(f"- Observation: \u201cI don\u2019t trust the numbers anymore, so I check them twice\u201d {LINK}\n")
        self.assertEqual(r[1], "VERIFIED")

    def test_a_by_line_on_the_quote_line_is_checked(self):
        rel = "knowledge/users/note.md"
        r = self.one('> "We would pay double for this tomorrow if you ship it" -- Dana, Acme\n', rel=rel)
        self.assertEqual(r[1], "NOT FOUND")
        self.assertEqual(self.one("> We would pay double for this tomorrow. \u2014 Dana, Acme\n", rel=rel)[1], "NOT FOUND")
        r = self.one("> I don't trust the numbers anymore, so I check them twice. -- Dana, Acme\n", rel=rel,
                     extra=[self.root / "source/interviews/2026-01-05-acme.md"])
        self.assertEqual(r[1], "VERIFIED")
        self.assertEqual(self.rows("> We ship on Friday. -- Then we rest for a week.\n", rel=rel), [])

    def test_a_quote_whose_source_file_is_gone(self):
        r = self.one('- "We would pay double for this tomorrow" [src: call](../../source/calls/gone.md)\n', rel="knowledge/users/note.md")
        self.assertEqual((r[1], r[4], r[5]), ("NOT FOUND", "the linked source file is missing", True))

    def test_a_quote_of_bracketed_text_only(self):
        self.assertEqual(self.one(f'- "[inaudible] [crosstalk] [laughter here]" {LINK}\n')[1], "NOT FOUND")

    def test_a_hebrew_abbreviation_mark_is_no_quote_mark(self):
        body = '- \u05de\u05e0\u05db"\u05dc said "the export is the worst part of my week" ' + LINK + "\n"
        self.assertEqual(self.one(body)[1], "VERIFIED")

    def test_a_blockquote_cut_with_bracketed_dots(self):
        r = self.one(f"> Because the CSV comes out broken [...] fix every row by hand in Excel. {LINK}\n")
        self.assertEqual(r[1], "VERIFIED")

    def test_paraphrase_shown_as_quote_fails(self):
        r = self.one(f'- "the CSV comes out broken and I fix each row by hand in Excel" {LINK}\n')
        self.assertEqual((r[1], r[5]), ("PARAPHRASE", True))
        self.assertIn("the csv comes out broken and i have to fix every row by hand", r[4])

    def test_labelled_paraphrase_passes(self):
        r = self.one(f'- Dana (paraphrase): "the CSV comes out broken and I fix each row by hand in Excel" {LINK}\n')
        self.assertEqual((r[1], r[5]), ("PARAPHRASE", False))

    def test_invented_quote(self):
        r = self.one(f'- "I would switch to a competitor tomorrow if I could" {LINK}\n')
        self.assertEqual((r[1], r[5]), ("NOT FOUND", True))
        self.assertLess(float(r[4].split()[1].rstrip(":")), Q.THRESHOLD)

    def test_ellipsis_joining_two_close_spans(self):
        r = self.one(f'- "the CSV comes out broken ... fix every row by hand in Excel" {LINK}\n')
        self.assertEqual(r[1], "VERIFIED")

    def test_ellipsis_stitching_far_spans(self):
        r = self.one(f'- "the export is the worst part of my week ... the sync just worked without me checking it" {LINK}\n')
        self.assertEqual((r[1], r[5]), ("PARAPHRASE", True))
        self.assertIn("stitched", r[4])

    def test_ellipsis_out_of_order(self):
        r = self.one(f'- "I dread Fridays ... the export is the worst part" {LINK}\n')
        self.assertIn("stitched", r[4])

    def test_blockquote_with_by_line(self):
        r = self.one(f"{LINK}\n\n> We would pay more if the sync just worked without me checking it.\n\u2014 Dana, ops lead\n")
        self.assertEqual(r[1], "VERIFIED")

    def test_unattributed_quote_in_plain_file_skipped(self):
        self.assertEqual(self.rows('- The button says "Export all rows to a CSV file" today.\n', rel="drafts/prd.md"), [])

    def test_said_tag_with_no_transcript(self):
        r = self.one('- "We need SSO before we can sign anything" [src: said, Dana, 2026-01-05]\n', rel="drafts/prd.md")
        self.assertEqual((r[1], r[4]), ("NOT FOUND", "no transcript linked or given"))

    def test_owner_said_tag_is_not_a_participant_quote(self):
        (self.root / "personal").mkdir()
        (self.root / "personal/PERSONAL.md").write_text("# Me\n\n- Name: Robin Lee\n", encoding="utf-8")
        self.assertEqual(self.rows('- "lets ship it on Monday and not before" [src: said, Robin, 2026-01-05]\n',
                                   rel="decisions/2026-01-05-ship.md"), [])
        r = self.one('- "lets ship it on Monday and not before" [src: said, Dana, 2026-01-05]\n',
                     rel="decisions/2026-01-05-ship.md")
        self.assertEqual(r[1], "NOT FOUND")

    def test_source_argument(self):
        src = self.root / "source/interviews/2026-01-05-acme.md"
        r = self.one('- Dana said "Honestly the export is the worst part of my week".\n', rel="drafts/deck.md", extra=[src])
        self.assertEqual(r[1], "VERIFIED")

    def test_short_and_code_quotes_skipped(self):
        self.assertEqual(self.rows(f'- "too short" and `"the export is not in the source at all"` {LINK}\n'), [])

    def test_main_exit_codes_and_table(self):
        good = self.root / "knowledge/users/voc/calls/good.md"
        good.write_text(f'# D\n\n- "the export is the worst part of my week" {LINK}\n', encoding="utf-8")
        bad = self.root / "knowledge/users/voc/calls/bad.md"
        bad.write_text(f'# D\n\n- "I would switch to a competitor tomorrow if I could" {LINK}\n', encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(Q.main([str(good)]), 0)
            self.assertEqual(Q.main([str(self.root / "knowledge"), "--fails"]), 1)
            self.assertEqual(Q.main([str(self.root / "nope.md")]), 2)
        text = out.getvalue()
        self.assertIn("| File | Line | Status |", text)
        self.assertIn("1 quotes: 1 verified, 0 paraphrase (0 not labelled), 0 not found", text)
        self.assertIn("bad.md | 3 | NOT FOUND", text)
        self.assertNotIn("good.md | 3 | VERIFIED", text.split("not found", 1)[1])


if __name__ == "__main__":
    unittest.main()
