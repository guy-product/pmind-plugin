"""Tests for core/scripts/claude_config.py and the scripts that use it. Run: python3 -m unittest discover -s core/scripts/tests

CLAUDE_CONFIG_DIR points at a temp folder; a home given on purpose (--home, PM_BRAIN_HOME) still
wins. Never touches the real home.
"""
import json
import os
import pathlib
import shutil
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from _fixture import run, write  # noqa: E402

import claude_config  # noqa: E402
import gates  # noqa: E402
import make_config  # noqa: E402
import ship  # noqa: E402
import artifact_gate  # noqa: E402


class ConfigDirEnv(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-ccd-"))
        self.cfg = self.tmp / "config"
        self.saved = dict(os.environ)
        for k in ("CLAUDE_CONFIG_DIR", "PM_BRAIN_HOME", "PM_BRAIN_CONFIG"):
            os.environ.pop(k, None)
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.cfg)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved)
        shutil.rmtree(self.tmp, ignore_errors=True)


class HelperTest(ConfigDirEnv):
    def test_env_set(self):
        self.assertEqual(claude_config.claude_dir(), self.cfg)

    def test_env_unset_is_home_dot_claude(self):
        os.environ.pop("CLAUDE_CONFIG_DIR")
        self.assertEqual(claude_config.claude_dir(), pathlib.Path(os.path.expanduser("~")) / ".claude")

    def test_given_home_wins(self):
        self.assertEqual(claude_config.claude_dir(self.tmp / "h"), self.tmp / "h" / ".claude")


class GatesAndMakeConfigTest(ConfigDirEnv):
    def test_gates_pointer_follows_env(self):
        self.assertEqual(gates.pointer_path(), self.cfg / "pm-brain.json")

    def test_gates_pm_brain_home_still_wins(self):
        os.environ["PM_BRAIN_HOME"] = str(self.tmp / "h")
        self.assertEqual(gates.pointer_path(), self.tmp / "h" / ".claude" / "pm-brain.json")

    def test_make_config_register_writes_under_env(self):
        config = self.tmp / "brain" / "brain.config.json"
        write(config, "{}\n")
        pointer, changed = make_config.register(config, None)
        self.assertEqual(pointer, self.cfg / "pm-brain.json")
        self.assertTrue(changed)
        self.assertTrue(json.loads(pointer.read_text("utf-8"))["brainConfig"])


class PointerLookupTest(ConfigDirEnv):
    """ship.py (and artifact_gate.py, which calls it) reads the pointer where make_config --register
    writes it, and still finds one an older install left in the home folder's .claude."""

    def setUp(self):
        super().setUp()
        self.home = self.tmp / "home"
        os.environ["HOME"] = os.environ["USERPROFILE"] = str(self.home)
        self.old = self.home / ".claude" / "pm-brain.json"
        self.outside = self.tmp / "elsewhere" / "draft.md"
        write(self.outside, "x\n")
        self.cwd = os.getcwd()
        os.chdir(self.outside.parent)
        self.brain = self.tmp / "brain" / "brain.config.json"
        self.other = self.tmp / "other" / "brain.config.json"
        write(self.brain, "{}\n")
        write(self.other, "{}\n")

    def tearDown(self):
        os.chdir(self.cwd)
        super().tearDown()

    def point(self, ptr, target):
        write(ptr, json.dumps({"brainConfig": target.as_posix()}) + "\n")

    def find(self):
        return ship.find_config(None, self.outside)

    def test_order_config_dir_then_old_home(self):
        self.assertEqual(claude_config.pointer_files(), [self.cfg / "pm-brain.json", self.old])

    def test_order_pm_brain_home_wins(self):
        os.environ["PM_BRAIN_HOME"] = str(self.tmp / "given")
        self.assertEqual(claude_config.pointer_files(), [self.tmp / "given" / ".claude" / "pm-brain.json", self.old])

    def test_order_no_env_lists_home_once(self):
        os.environ.pop("CLAUDE_CONFIG_DIR")
        self.assertEqual(len(claude_config.pointer_files()), 1)

    def test_register_then_ship_finds_it(self):
        make_config.register(self.brain, None)
        self.assertEqual(self.find(), self.brain.resolve())

    def test_old_home_pointer_still_works(self):
        self.point(self.old, self.brain)
        self.assertEqual(self.find(), self.brain.resolve())

    def test_config_dir_pointer_wins_over_old(self):
        self.point(self.cfg / "pm-brain.json", self.brain)
        self.point(self.old, self.other)
        self.assertEqual(self.find(), self.brain.resolve())

    def test_dead_config_dir_pointer_falls_through(self):
        self.point(self.cfg / "pm-brain.json", self.tmp / "gone" / "brain.config.json")
        self.point(self.old, self.brain)
        self.assertEqual(self.find(), self.brain.resolve())

    def test_pm_brain_home_skips_config_dir(self):
        os.environ["PM_BRAIN_HOME"] = str(self.tmp / "given")
        self.point(self.cfg / "pm-brain.json", self.other)
        self.point(self.tmp / "given" / ".claude" / "pm-brain.json", self.brain)
        self.assertEqual(self.find(), self.brain.resolve())

    def test_no_pointer_no_config(self):
        self.assertIsNone(self.find())

    def test_artifact_gate_home_is_the_shared_rule(self):
        # The gate's fire log reads `~/` through the check library's writer (checks/lib.py § Fire log).
        self.assertEqual(artifact_gate.lib.home_folder(), self.home)
        self.assertEqual(artifact_gate.lib.expand_home("~/x"), self.home / "x")


if __name__ == "__main__":
    unittest.main()
