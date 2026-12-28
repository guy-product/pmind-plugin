"""Tests for core/scripts/copy_drift.py. Run: python3 -m unittest discover -s core/scripts/tests"""
import contextlib, importlib.util, io, pathlib, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("copy_drift", HERE.parent / "copy_drift.py")
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


class CopyDrift(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.tmp = pathlib.Path(box.name)
        self.canon = self.tmp / "canon.md"
        self.copy = self.tmp / "copy.md"
        self.canon.write_bytes(b"# Home\n\n- rule one\n- rule two\n")

    def test_same(self):
        self.copy.write_bytes(b"# Home\n\n- rule one\n- rule two\n")
        self.assertIsNone(D.check(self.canon, self.copy))

    def test_crlf_and_trailing_blank_lines_ignored(self):
        self.copy.write_bytes(b"# Home\r\n\r\n- rule one\r\n- rule two\r\n\r\n")
        self.assertIsNone(D.check(self.canon, self.copy))

    def test_changed_line(self):
        self.copy.write_bytes(b"# Home\n\n- rule one\n- rule 2\n")
        line = D.check(self.canon, self.copy)
        self.assertTrue(line.startswith("FAILED: copy drift:"))
        self.assertIn("from line 4", line)
        self.assertEqual(line.count("\n"), 0)

    def test_added_line(self):
        self.copy.write_bytes(b"# Home\n\n- rule one\n")
        line = D.check(self.canon, self.copy)
        self.assertIn("from line 4", line)
        self.assertIn("(4 vs 3 lines)", line)

    def test_missing_canonical(self):
        self.copy.write_bytes(b"x\n")
        self.assertTrue(D.check(self.tmp / "none.md", self.copy).startswith("FAILED: copy drift: canonical"))

    def test_missing_copy(self):
        self.assertIn("is missing", D.check(self.canon, self.copy))

    def test_cli_exit_codes(self):
        self.copy.write_bytes(b"# Home\n\n- rule one\n- rule two\n")
        self.assertEqual(D.main(["x", str(self.canon), str(self.copy)]), 0)
        self.copy.write_bytes(b"other\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(D.main(["x", str(self.canon), str(self.copy)]), 1)
        self.assertTrue(out.getvalue().startswith("FAILED: copy drift:"))


if __name__ == "__main__":
    unittest.main()
