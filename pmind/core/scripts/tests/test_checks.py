"""Tests for the check library: core/scripts/checks/lib.py, export.py and parity.py.
Run: py -3 core/scripts/tests/test_checks.py   (python3 on Mac and Linux)

The parity case runs the engine fixture through lib.py and core/mods/shared/checks.ts (node); it
skips when node is not on PATH. Export cases build a made-up brain in a temp folder.
PM_BRAIN_TEST_TMP, when set, is the folder the temp folders go under, and they are kept;
otherwise they go under the system temp folder and are removed after each test.
"""
import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = pathlib.Path(__file__).resolve().parent
CHECKS = HERE.parent / "checks"
sys.path.insert(0, str(CHECKS))
sys.path.insert(1, str(HERE.parent))

import lib  # noqa: E402
import export  # noqa: E402
import parity  # noqa: E402

KEEP = os.environ.get("PM_BRAIN_TEST_TMP")
R = "core/rules/writing.md § Writing"


def row(**kw):
    base = {"id": "x", "tiers": {"ship": "block"}, "match": "pattern", "patterns": ["bad"], "message": "m {match}",
            "rule": R, "source": "test"}
    base.update(kw)
    return base


def run(fn, *a):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = fn(*a)
    return code, buf.getvalue()


class Brain:
    def __init__(self):
        self.root = pathlib.Path(tempfile.mkdtemp(dir=KEEP))
        (self.root / "person" / "rules").mkdir(parents=True)
        (self.root / "company").mkdir()
        (self.root / "core" / "rules").mkdir(parents=True)
        (self.root / "core" / "rules" / "writing.md").write_text("# Writing\n\n## Writing\n\n- no em dash\n", encoding="utf-8")
        self.config = self.root / "brain.config.json"
        self.write_config({})

    def write_config(self, checks):
        self.config.write_text(json.dumps({"brainRoot": ".", "layers": {"person": "person", "company": "company"},
                                           "checks": checks}), encoding="utf-8")

    def layer(self, name, rows):
        (self.root / name / "checks.json").write_text(json.dumps({"version": 1, "checks": rows}), encoding="utf-8")

    def close(self):
        if not KEEP:
            shutil.rmtree(self.root, ignore_errors=True)


class ParityTest(unittest.TestCase):
    def test_engine_fixture_same_hits_in_python_and_ts(self):
        code, out = run(parity.main, [])
        if code == 4:
            self.skipTest(out.strip())
        self.assertEqual(code, 0, out)


class LibTest(unittest.TestCase):
    def test_the_shipped_receipt_row_is_off_for_on_ask_and_on_release(self):
        shipped = json.loads((HERE / "fixtures/templates/company/checks.json").read_text("utf-8"))["checks"]
        receipt = next(r for r in shipped if r.get("id") == "draft-receipt")
        for deslop, want in (("on ask", False), ("on release", False), ("always", True)):
            self.assertEqual(lib.config_allows(receipt, {"writing": {"deslop": deslop}}), want, deslop)

    def test_scopes_keep_line_numbers(self):
        text = "a `x` b\n```\ncode\n```\n> quoted\n\"said\" it\n- bullet"
        self.assertEqual(lib.scoped_lines(text, "text"), text.split("\n"))
        self.assertEqual(lib.scoped_lines(text, "prose"), ["a   b", "", "", "", "", "\"said\" it", "- bullet"])
        self.assertEqual(lib.scoped_lines(text, "plain")[5], "  it")
        self.assertEqual(lib.scoped_lines(text, "bullets"), ["", "", "", "", "", "", "- bullet"])

    def test_words_are_whole_words_case_blind(self):
        rows = lib.parse_rows([row(match="words", words=["a.b"], patterns=None)])
        hits = lib.run_checks(rows, "A.B here\naxb and a.bc", "ship")
        self.assertEqual([(h["line"], h["match"]) for h in hits], [(1, "A.B")])

    def test_case_blind_past_ascii(self):
        rows = lib.parse_rows([row(match="words", words=["über", "Zoë"], patterns=None)])
        self.assertEqual([h["line"] for h in lib.run_checks(rows, "Über alles\nZOË\nüberall\n", "ship")], [1, 2])
        rows = lib.parse_rows([row(patterns=["caf[éè]s?", "[à-ü]x", "\\u00fcz-Ä"], flags="i")])
        self.assertEqual([h["line"] for h in lib.run_checks(rows, "CAFÉ\ncafÈs\nñx\nÜZ-ä\ncafe\n", "ship")], [1, 2, 3, 4])

    def test_a_fence_closes_at_its_length_or_longer_and_with_a_cr(self):
        rows = lib.parse_rows([row()])
        for text, line in (("````\n```\nbad\n````\nbad\n", 5), ("```\nbad\n````\nbad\n", 4), ("~~~~\nbad\n~~~~\nbad\n", 4),
                           ("```\r\nbad\r\n```\r\nbad\r\n", 4)):
            self.assertEqual([h["line"] for h in lib.run_checks(rows, text, "ship")], [line], repr(text))

    def test_every_reader_keeps_a_block_inside_a_longer_fence_as_code(self):
        # ``` lines inside a ```` block do not close it, and a longer mark closes a shorter one.
        import importlib.util
        import artifact_gate, check_cites, corrections, selftest_checks
        spec = importlib.util.spec_from_file_location("validate_brain_file", HERE.parents[2] / ".claude/hooks/validate_brain_file.py")
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        inside = "````\n```\n## In one\n```\n## In two\n````\n## Out\n"
        for text in (inside, inside.replace("`", "~"), "```\n## In\n````\n## Out\n"):
            for name, lines in (("lib", lib._blank_fences(text.split("\n"))), ("selftest_checks", selftest_checks.strip_code(text)),
                                ("validate_brain_file", hook.clean_lines(text))):
                self.assertEqual([x for x in lines if x.strip()], ["## Out"], (name, text))
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a.md"
            f.write_text(inside, encoding="utf-8")
            self.assertEqual(check_cites.Repo(pathlib.Path(d)).headings(f), ["Out"])
        bold = "\n".join(f"- **Label {i}:** text" for i in range(9))
        self.assertEqual(artifact_gate.inline_headers(f"````\n```\nx\n```\n{bold}\n````\n"), [])
        self.assertTrue(artifact_gate.inline_headers(f"````\n```\nx\n````\n{bold}\n"))
        self.assertEqual(corrections.clean_owner("a\n````\n```\nx\n```\ny\n````\nb").split(), ["a", "b"])

    def test_config_rule_wins_and_report_logs_allow(self):
        rows = lib.parse_rows([row(tiers={"ship": "report"})])
        hits = lib.run_checks(rows, "bad", "ship", config={"checks": {"x": {"rule": "core/rules/other.md § Other"}}})
        self.assertEqual(hits[0]["rule"], "core/rules/other.md § Other")
        self.assertEqual(lib.fire_answer(hits[0]["answer"]), "allow")

    def test_bad_rows_raise(self):
        for bad in (row(id="Bad"), row(tiers={"reply": "ask"}), row(patterns=["("]), row(rule=None),
                    row(match="logic", logic="nope"), row(match="code"), row(scope="all"), row(flags="g")):
            with self.assertRaises(lib.RowError, msg=bad):
                lib.parse_rows([bad])
        with self.assertRaises(lib.RowError):
            lib.parse_rows([row(), row()])
        self.assertEqual(len(lib.parse_rows([row(), row(group="b"), row(id="w", rule=None, noHome="why")])), 3)

    def test_receipt_for(self):
        d = pathlib.Path(tempfile.mkdtemp(dir=KEEP))
        try:
            sha = "a" * 64
            self.assertIsNone(lib.receipt_for(d, sha))
            (d / f"{sha}.json").write_text(json.dumps({"sha": sha, "file": "drafts/x.md"}), encoding="utf-8")
            self.assertEqual(lib.receipt_for(d, sha)["file"], "drafts/x.md")
            (d / f"{'b' * 64}.json").write_text(json.dumps({"sha": "other"}), encoding="utf-8")
            self.assertIsNone(lib.receipt_for(d, "b" * 64))
            self.assertIsNone(lib.receipt_for(d, "../x"))
        finally:
            if not KEEP:
                shutil.rmtree(d, ignore_errors=True)


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.b = Brain()

    def tearDown(self):
        self.b.close()

    def cfg(self, *flags):
        return run(export.main, ["--config", str(self.b.config), *flags])

    def test_a_config_that_does_not_parse_is_one_line(self):
        self.b.config.write_text("{,}", encoding="utf-8")
        code, out = self.cfg("--check")
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", out)

    def test_write_then_check_clean_then_stale(self):
        self.b.layer("company", [row(id="em-dash")])
        self.b.layer("person", [row(id="banned"), row(id="vague", rule=None, noHome="no section yet")])
        code, out = self.cfg()
        self.assertEqual(code, 0, out)
        merged = json.loads((self.b.root / "checks.json").read_text(encoding="utf-8"))["checks"]
        self.assertEqual([(r["id"], r["layer"], r["ruleFrom"]) for r in merged],
                         [("em-dash", "company", "row"), ("banned", "person", "row"), ("vague", "person", "none")])
        code, out = self.cfg("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("1 with no rule home", out)
        self.b.layer("person", [row(id="banned")])
        code, out = self.cfg("--check")
        self.assertEqual(code, 1)
        self.assertIn("stale", out)

    def test_missing_heading_or_file_fails(self):
        self.b.layer("person", [row(rule="core/rules/writing.md § Nowhere"), row(id="y", rule="core/rules/gone.md § Writing")])
        code, out = self.cfg("--check")
        self.assertEqual(code, 1)
        self.assertIn("no heading 'Nowhere'", out)
        self.assertIn("not found", out)

    def test_rule_in_code_resolves_by_its_text(self):
        (self.b.root / "hooks").mkdir()
        (self.b.root / "hooks" / "rules.ts").write_text("  { name: 'zsh-glob' },\n", encoding="utf-8")
        self.b.layer("person", [row(rule="hooks/rules.ts § zsh-glob"), row(id="y", rule="hooks/rules.ts § bsd-sed")])
        code, out = self.cfg("--check")
        self.assertEqual(code, 1)
        self.assertNotIn("'zsh-glob'", out)
        self.assertIn("no heading 'bsd-sed'", out)

    def test_config_rule_must_agree_with_the_row(self):
        self.b.layer("person", [row()])
        self.b.write_config({"x": {"rule": "core/rules/writing.md § Writing"}})
        self.assertEqual(self.cfg()[0], 0)
        self.b.write_config({"x": {"rule": "core/rules/writing.md § Other"}})
        code, out = self.cfg("--check")
        self.assertEqual(code, 1)
        self.assertIn("config says", out)

    def test_same_id_and_group_in_two_layers_fails(self):
        self.b.layer("person", [row()])
        self.b.layer("company", [row()])
        code, out = self.cfg("--check")
        self.assertEqual(code, 1)
        self.assertIn("in both", out)

    def test_homes_and_no_home_lists(self):
        self.b.layer("person", [row(), row(id="z", rule="core/rules/writing.md § Writing, more"),
                                row(id="n", rule=None, noHome="archived")])
        code, out = self.cfg("--homes")
        self.assertEqual(code, 0)
        self.assertIn('core/rules/writing.md: checks: ["x § Writing", "z § Writing, more"]', out)
        import install  # make_config reads the quoted item back whole
        self.assertIn("z § Writing, more", install.split_list('"x § Writing", "z § Writing, more"'))
        code, out = self.cfg("--no-home")
        self.assertIn("n: archived", out)
        self.assertIn("1 rows with no rule home", out)


if __name__ == "__main__":
    unittest.main()
