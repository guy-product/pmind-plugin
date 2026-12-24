"""Tests for deslop.py's kind-aware bold-leadins: a PRD's ## sections and a deck's ## slides are the
kind's shape, so kinds prd and deck skip ## headings; every other kind still counts them.
Run: py -3 core/scripts/tests/test_deslop_kinds.py   (python3 on Mac and Linux)
"""
import os, pathlib, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
sys.path.insert(0, str(ENGINE / "core" / "scripts"))
import deslop as D  # noqa: E402

PRD = "# Offline edits\n\n" + "\n".join(
    f"## {s}\nOne short line.\n" for s in
    ("DESIRED OUTCOME", "USER STORY", "WHY", "WHAT", "HOW", "SUCCESS CRITERIA", "SUCCESS METRIC", "OPEN QUESTIONS"))


def leadins(text, **kw):
    _t, _a, flags, _s = D.deslop(text, dest="ticket", **kw)
    return [f for f in flags if f[0] == "bold-leadins"]


class BoldLeadinKinds(unittest.TestCase):
    def test_no_kind_flags_headings(self):
        self.assertTrue(leadins(PRD))

    def test_prd_and_deck_skip_h2(self):
        self.assertEqual(leadins(PRD, kind="prd"), [])
        self.assertEqual(leadins(PRD, kind="deck"), [])

    def test_other_kind_still_flags(self):
        self.assertTrue(leadins(PRD, kind="ticket"))

    def test_bold_leadins_still_count_in_a_prd(self):
        text = PRD + "\n".join(f"**Point {n}** short." for n in range(7))
        self.assertTrue(leadins(text, kind="prd"))

    def test_h3_still_counts_in_a_prd(self):
        text = "## WHAT\n" + "\n".join(f"### Part {n}\nShort.\n" for n in range(7))
        self.assertTrue(leadins(text, kind="prd"))

    def test_cli_kind(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "prd.md"
            f.write_text(PRD, encoding="utf-8")
            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            run = lambda *a: subprocess.run([sys.executable, str(ENGINE / "core" / "scripts" / "deslop.py"), "--check",
                                             "--dest", "ticket", *a, str(f)],
                                            capture_output=True, text=True, encoding="utf-8", env=env)
            self.assertIn("bold-leadins", run().stdout + run().stderr)
            out = run("--kind", "prd")
            self.assertNotIn("bold-leadins", out.stdout + out.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)
