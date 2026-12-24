"""The pristine template copies under core/scripts/tests/fixtures/templates/ match the engine.

The tests read blank config templates; in a brain, setup has filled the real ones, so the tests
read these copies instead. In the engine this test fails when a template changed and its copy did
not; refresh them with: py -3 core/scripts/tests/_fixture.py --refresh (python3 on Mac and Linux).
"""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _fixture import ENGINE, IN_ENGINE, TEMPLATE_FILES, TEMPLATES  # noqa: E402


def lf(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


class FixtureTest(unittest.TestCase):
    def test_every_template_has_a_copy(self):
        for rel in TEMPLATE_FILES:
            self.assertTrue((TEMPLATES / rel).is_file(), f"missing core/scripts/tests/fixtures/templates/{rel}")

    def test_every_question_target_file_is_a_template(self):
        data = json.loads((ENGINE / "core/installer/questions.json").read_text(encoding="utf-8"))
        for q in data["questions"] + data.get("installer_questions", []):
            for t in q["targets"]:
                f = t.get("file")
                if f and not f.endswith("/"):
                    self.assertIn(f, TEMPLATE_FILES, f"{q['id']}: add {f} to _fixture.TEMPLATE_FILES")

    @unittest.skipUnless(IN_ENGINE, "installed brain: its config is filled, so there is nothing to compare")
    def test_copies_match_the_engine_templates(self):
        stale = [rel for rel in TEMPLATE_FILES if lf(ENGINE / rel) != lf(TEMPLATES / rel)]
        self.assertEqual(stale, [], "stale template copies; run py -3 core/scripts/tests/_fixture.py --refresh")


if __name__ == "__main__":
    unittest.main()
