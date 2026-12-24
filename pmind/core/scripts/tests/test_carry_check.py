"""Tests for core/scripts/carry_check.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import carry_check as C  # noqa: E402

OLD = """---
name: sample-rule
type: rule
metadata:
  version: 2
  owner: someone
description: "Keep every line when a file moves"
loads_on: drafts/**
---
# Sample rule

- First line stays
   - Indented line stays too
- Second line moves
"""


class CarryCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.old = self.tmp / "old.md"
        self.old.write_text(OLD, encoding="utf-8")
        self.new = self.tmp / "new"
        self.new.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = C.main([str(a) for a in args])
        return code, buf.getvalue()

    def write_new(self, name, text):
        (self.new / name).write_text(text, encoding="utf-8")

    def test_all_carried_across_two_new_files(self):
        self.write_new("a.md", "Keep every line when a file moves\nloads_on: drafts/**\n# Sample rule\n")
        self.write_new("sub.md", "  - First line stays\n- Indented line stays too\n- Second line moves\n")
        code, text = self.run_main(self.old, "--into", self.new)
        self.assertEqual(code, 0, text)
        self.assertIn("6/6 carried", text)

    def test_missing_lines_reported_with_numbers(self):
        self.write_new("a.md", "# Sample rule\n- First line stays\n")
        code, text = self.run_main(self.old, "--into", self.new / "a.md")
        self.assertEqual(code, 1)
        self.assertIn("2/6 carried", text)
        self.assertIn("L7: Keep every line when a file moves", text)
        self.assertIn("L8: loads_on: drafts/**", text)
        self.assertIn("L14: - Second line moves", text)
        self.assertNotIn("name:", text)
        self.assertNotIn("version", text)

    def test_description_accepted_unquoted_or_quoted(self):
        self.write_new("a.md", '"Keep every line when a file moves"\n')
        need = C.required_lines(OLD.splitlines())
        forms = [f for n, _, f in need if n == 7][0]
        self.assertIn('"Keep every line when a file moves"', forms)
        self.assertIn("Keep every line when a file moves", forms)

    def test_block_description_checks_its_lines(self):
        old = self.tmp / "block.md"
        old.write_text("---\ndescription: >\n  Line one of it\n---\nBody\n", encoding="utf-8")
        self.write_new("a.md", "Body\n")
        code, text = self.run_main(old, "--into", self.new)
        self.assertEqual(code, 1)
        self.assertIn("L3: Line one of it", text)

    def test_allow_file_with_reasons(self):
        self.write_new("a.md", OLD.replace("- Second line moves\n", ""))
        allow = self.tmp / "allow.txt"
        allow.write_text("- Second line moves # merged into the first line\n", encoding="utf-8")
        code, text = self.run_main(self.old, "--into", self.new, "--allow", allow)
        self.assertEqual(code, 0, text)

    def test_allow_line_without_reason_is_usage_error(self):
        self.write_new("a.md", "x\n")
        allow = self.tmp / "allow.txt"
        allow.write_text("- Second line moves\n", encoding="utf-8")
        code, text = self.run_main(self.old, "--into", self.new, "--allow", allow)
        self.assertEqual(code, 2)
        self.assertIn("no reason", text)

    def test_old_folder_reports_each_file(self):
        olds = self.tmp / "olds"
        olds.mkdir()
        (olds / "one.md").write_text("alpha\n", encoding="utf-8")
        (olds / "two.md").write_text("beta\n\n", encoding="utf-8")
        self.write_new("a.md", "alpha\n")
        code, text = self.run_main(olds, "--into", self.new)
        self.assertEqual(code, 1)
        self.assertIn("one.md: 1/1 carried", text)
        self.assertIn("two.md: 0/1 carried", text)

    def test_a_byte_order_mark_does_not_hide_the_front_matter(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        (d / "old.md").write_bytes(b"\xef\xbb\xbf---\nname: x\n---\n# T\n")
        (d / "new.md").write_bytes(b"\xef\xbb\xbf# T\n")
        self.assertEqual(C.required_lines(C.read_lines(d / "old.md")), [(4, "# T", ("# T",))])
        self.assertEqual(C.read_lines(d / "new.md"), ["# T"])

    def test_usage_errors(self):
        self.assertEqual(self.run_main(self.old)[0], 2)
        self.assertEqual(self.run_main(self.old, "--into", self.tmp / "nope")[0], 2)

    def test_loose_ignores_heading_marks_link_targets_and_escaped_quotes(self):
        old = self.tmp / "loose.md"
        old.write_text('# Sample rule\n- See [the guide](old/guide.md) first\n'
                       '- Say \\"no\\" twice\n- Real loss here\n', encoding="utf-8")
        self.write_new("a.md", '### Sample rule\n- See [the guide](../other/guide.md) first\n'
                               '- Say "no" twice\n- Real loss changed\n')
        code, text = self.run_main(old, "--into", self.new)
        self.assertEqual(code, 1)
        self.assertIn("0/4 carried", text)
        code, text = self.run_main(old, "--into", self.new, "--loose")
        self.assertEqual(code, 1)
        self.assertIn("3/4 carried", text)
        self.assertIn("L4: - Real loss here", text)
        self.assertNotIn("L1:", text)

    def test_loose_keeps_link_text(self):
        self.assertEqual(C.loosen("## [a](x) and [b](y)"), "[a]() and [b]()")
        self.assertNotEqual(C.loosen("[a](x)"), C.loosen("[b](x)"))

    def test_selftest(self):
        self.assertEqual(self.run_main("--selftest")[0], 0)

    def test_a_missing_line_prints_on_a_cp1252_pipe(self):
        import os
        import subprocess
        self.old.write_text("- at least ≥ 2 → kept\n", encoding="utf-8")
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        r = subprocess.run([sys.executable, str(HERE.parent / "carry_check.py"), str(self.old), "--into", str(self.new)],
                           capture_output=True, env=env)
        self.assertEqual(r.returncode, 1, r.stderr.decode("utf-8", "replace"))
        self.assertIn("L1: - at least ≥ 2 → kept", r.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
