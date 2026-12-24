"""Tests for core/scripts/progress.py, the local progress page. Run: py -3 -m unittest scripts.tests.test_progress
(python3 on Mac and Linux), from core/.

PM_BRAIN_TEST_TMP, when set, is the folder the temp folders go under, and they are kept.
"""
import contextlib, io, json, os, pathlib, shutil, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import progress as P  # noqa: E402

KEEP = os.environ.get("PM_BRAIN_TEST_TMP")
TODAY = "2026-12-17"

HISTORY = """# Scores history

| Date | Keeps breaking | Harmful | Stale | Unused | Promote | Healthy | Not measured | Lessons | In skill | Recurred | Stress runs | Holes | Fire lines | Corrections |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-06 | 5 | 0 | 0 | 0 | 0 | 21 | 124 | 21 | 2 | 0 | 0 | 0 | 32 | 0 |
| 2026-12-17 | 1 | 0 | 0 | 0 | 0 | 34 | 107 | 33 | 8 | 3 | 30 | 237 | 5262 | |
"""

PERSONAL = """# Personal

## Cadence settings

{row}

## Skill rules

| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |
| --- | --- | --- | --- | --- | --- |
| stress | prd | none | | `personal/stress/runs.md` | |
"""


def fire(date, check, mod="context", answer="allow"):
    return json.dumps({"date": f"{date}T10:00:00.000Z", "mod": mod, "check": check, "answer": answer})


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp(dir=KEEP))
        if not KEEP:
            self.addCleanup(shutil.rmtree, self.root, True)
        self.write("knowledge/org/scores-history.md", HISTORY)
        self.write("personal/PERSONAL.md", PERSONAL.format(row=""))
        self.write("personal/rules/a.md", "# A\n\n## Rule\n\nRecurred: 2026-12-08 (seen first 2026-10-01)\n\n1. A check\n   Recurred: 2026-12-15\n")
        self.write("personal/stress/runs.md", "# Runs\n\n2026-12-11 | prd | a.md (round 1) | sha256 x | holes open 4 | listed\n"
                   "2026-12-12 | prd | a.md (round 2) | sha256 y | pass | fixed\n")
        self.write(".pm-brain/mod-fires/2026-12.jsonl", "\n".join([
            fire("2026-12-14", "correction"), fire("2026-12-16", "correction", answer="warn"),
            fire("2026-12-07", "correction"), fire("2026-12-16", "loader"), fire("2026-12-16", "fan-out", answer="warn"),
            fire("2026-12-16", "correction", answer="block")]) + "\n")
        self.cdir = self.root / "claude"
        self.cdir.mkdir()

    def write(self, rel, text):
        f = self.root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")

    def run_it(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = P.main(["--brain", str(self.root), "--today", TODAY, "--claude-dir", str(self.cdir), *args])
        return code, buf.getvalue()

    def test_numbers(self):
        code, out = self.run_it("--stdout-json")
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertEqual([r["date"] for r in d["history"]], ["2026-12-06", "2026-12-17"])
        self.assertEqual(d["history"][1]["in skill"], 8)
        self.assertIsNone(d["history"][1]["corrections"])  # a blank cell
        weeks = {w["week"]: w["count"] for w in d["corrections"]}
        self.assertEqual(weeks["2026-12-06"], 1)
        self.assertEqual(weeks["2026-12-13"], 2)  # allow and warn count; block does not
        rec = {w["week"]: w["count"] for w in d["recurred"]}
        self.assertEqual((rec["2026-12-06"], rec["2026-12-13"]), (1, 1))  # a date in parentheses is a note
        self.assertEqual(d["stress"], [{"month": "2026-12", "runs": 2, "holes": 4, "passes": 1}])
        checks = {c["check"]: c["counts"] for c in d["fires"]["checks"]}
        self.assertEqual(checks["context correction"], [4])
        self.assertEqual(d["fires"]["months"], ["2026-12"])

    def test_default_path_is_ignored_local_output(self):
        code, out = self.run_it()
        self.assertEqual(code, 0)
        page = self.root / ".pm-brain/progress/progress.html"
        self.assertTrue(page.is_file(), out)
        html = page.read_text("utf-8")
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("Is the brain getting better?", html)
        self.assertIn("2 &rarr; 8", html)
        self.assertNotIn(chr(0x2014), html)

    def test_personal_row_sets_the_path(self):
        target = self.root / "elsewhere" / "p.html"
        self.write("personal/PERSONAL.md", PERSONAL.format(row=f"- Progress page: `{target.as_posix()}`, monthly"))
        code, out = self.run_it("build")
        self.assertEqual(code, 0)
        self.assertTrue(target.is_file())
        self.assertIn(target.as_posix(), out)
        self.assertFalse((self.root / ".pm-brain/progress").exists())

    def test_empty_brain_still_builds(self):
        for rel in ("knowledge/org/scores-history.md", ".pm-brain/mod-fires/2026-12.jsonl", "personal/stress/runs.md"):
            (self.root / rel).unlink()
        code, out = self.run_it("--out", str(self.root / "o.html"))
        self.assertEqual(code, 0, out)
        self.assertIn("No score rows yet.", (self.root / "o.html").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
