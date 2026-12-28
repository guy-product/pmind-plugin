"""Tests for core/scripts/mod_versions.py. Run: python3 core/scripts/tests/test_mod_versions.py"""

import io, json, os, shutil, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _fixture import rmtree  # noqa: E402  also clears the user's git settings
sys.path.insert(0, str(HERE.parent))

import mod_versions as mv  # noqa: E402


class ModVersionsTest(unittest.TestCase):
    def setUp(self):
        self.brain = Path(tempfile.mkdtemp())
        self.plugins = self.brain / "installed.json"
        self.write(".claude-plugin/marketplace.json", {
            "name": "market",
            "plugins": [{"name": "a", "source": "./core/mods/a"}, {"name": "b", "source": "./core/mods/b"},
                        {"name": "c", "source": "./core/mods/c"}]})
        for mod, ver in (("a", "1.0.0"), ("b", "2.0.0"), ("c", "1.0.0")):
            self.write(f"core/mods/{mod}/.claude-plugin/plugin.json", {"name": mod, "version": ver})
        self.installed({"a": "1.0.0", "b": "1.9.0"})

    def tearDown(self):
        rmtree(self.brain, ignore_errors=True)

    def write(self, rel, data):
        p = self.brain / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(json.dumps(data), encoding="utf-8")

    def installed(self, versions):
        rec = {"version": 2, "plugins": {f"{m}@market": [{"version": v}] for m, v in versions.items()}}
        rec["plugins"]["a@other"] = [{"version": "9.9.9"}]
        self.plugins.write_text(json.dumps(rec), encoding="utf-8")

    def run_it(self, *extra, updater=None):
        out = io.StringIO()
        with redirect_stdout(out):
            code = mv.main(["--brain", str(self.brain), "--plugins", str(self.plugins), *extra],
                           updater=updater or (lambda m, k: None))
        return code, out.getvalue()

    def test_mismatch_reported_without_fix(self):
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL)
        self.assertIn("b: MISMATCH installed 1.9.0, brain 2.0.0", out)
        self.assertIn("a: same (1.0.0)", out)
        self.assertIn("c: not installed", out)
        self.assertNotIn("lower", out)

    def test_brain_lower_than_installed_says_so(self):
        self.installed({"a": "1.0.10", "b": "2.0.0"})
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL)
        self.assertIn("a: MISMATCH installed 1.0.10, brain 1.0.0 (brain version is lower", out)

    def test_fix_updates_and_passes(self):
        def updater(mod, market):
            self.assertEqual((mod, market), ("b", "market"))
            self.installed({"a": "1.0.0", "b": "2.0.0"})
        code, out = self.run_it("--fix", updater=updater)
        self.assertEqual(code, mv.PASS, out)
        self.assertIn("b: updated to 2.0.0", out)

    def test_failed_update_prints_failed_line(self):
        code, out = self.run_it("--fix", updater=lambda m, k: "exit 1: not found")
        self.assertEqual(code, mv.FAIL)
        self.assertIn("FAILED: b reinstall: exit 1: not found", out)

    def test_update_that_leaves_old_version_is_failed(self):
        code, out = self.run_it("--fix")
        self.assertEqual(code, mv.FAIL)
        self.assertIn("FAILED: b reinstall: still 1.9.0, brain 2.0.0", out)

    def test_claude_config_dir_is_where_the_installed_mods_are_read(self):
        cfg = self.brain / "cfg"
        self.write("cfg/plugins/installed_plugins.json", {"plugins": {"b@market": [{"version": "1.9.0"}]}})
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(cfg)}), redirect_stdout(out):
            code = mv.main(["--brain", str(self.brain)])
        self.assertIn("b: MISMATCH installed 1.9.0, brain 2.0.0", out.getvalue())
        self.assertEqual(code, mv.FAIL)

    def test_all_same_passes(self):
        self.installed({"a": "1.0.0", "b": "2.0.0"})
        self.assertEqual(self.run_it()[0], mv.PASS)

    def test_no_marketplace_skips(self):
        (self.brain / ".claude-plugin" / "marketplace.json").unlink()
        self.assertEqual(self.run_it()[0], mv.SKIP)


class UnbumpedTest(unittest.TestCase):
    """--unbumped: a mod whose files changed since a commit with the same version is named."""

    def setUp(self):
        import subprocess
        self.sp = subprocess
        self.brain = Path(tempfile.mkdtemp())
        ModVersionsTest.write(self, ".claude-plugin/marketplace.json", {
            "name": "market", "plugins": [{"name": "a", "source": "./core/mods/a"}, {"name": "b", "source": "./core/mods/b"}]})
        for mod in ("a", "b"):
            ModVersionsTest.write(self, f"core/mods/{mod}/.claude-plugin/plugin.json", {"name": mod, "version": "1.0.0"})
            (self.brain / "core" / "mods" / mod / "hook.ts").write_text("x\n", encoding="utf-8")
        self.git("init", "-q")
        self.git("add", "--", ".")
        self.git("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "init")

    def tearDown(self):
        rmtree(self.brain, ignore_errors=True)

    def git(self, *a):
        self.sp.run(["git", "-C", str(self.brain), *a], check=True, capture_output=True)

    def run_it(self, *extra):
        out = io.StringIO()
        with redirect_stdout(out):
            code = mv.main(["--brain", str(self.brain), "--unbumped", *extra])
        return code, out.getvalue()

    def test_clean_passes(self):
        code, out = self.run_it()
        self.assertEqual(code, mv.PASS, out)
        self.assertIn("a: unchanged", out)

    def test_changed_without_bump_fails(self):
        (self.brain / "core" / "mods" / "a" / "hook.ts").write_text("y\n", encoding="utf-8")
        (self.brain / "core" / "mods" / "b" / "new.ts").write_text("z\n", encoding="utf-8")
        ModVersionsTest.write(self, "core/mods/b/.claude-plugin/plugin.json", {"name": "b", "version": "1.0.1"})
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL, out)
        self.assertIn("a: CHANGED, no version bump", out)
        self.assertIn("b: bumped 1.0.0 -> 1.0.1", out)

    def test_untracked_file_counts(self):
        (self.brain / "core" / "mods" / "a" / "extra.ts").write_text("y\n", encoding="utf-8")
        self.assertEqual(self.run_it()[0], mv.FAIL)

    def test_bad_rev(self):
        self.assertEqual(self.run_it("--since", "nope")[0], mv.FAIL)

    def test_lowered_version_with_changes_fails(self):
        (self.brain / "core" / "mods" / "a" / "hook.ts").write_text("y\n", encoding="utf-8")
        ModVersionsTest.write(self, "core/mods/a/.claude-plugin/plugin.json", {"name": "a", "version": "0.9.9"})
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL, out)
        self.assertIn("a: LOWERED 1.0.0 -> 0.9.9", out)
        self.assertNotIn("bumped", out)

    def test_lowered_version_alone_fails(self):
        ModVersionsTest.write(self, "core/mods/a/.claude-plugin/plugin.json", {"name": "a", "version": "0.1.0"})
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL, out)
        self.assertIn("a: LOWERED", out)

    def test_compares_numbers_not_text(self):
        # 1.0.10 is above 1.0.9 though it sorts lower as text; 1.0.9 is below 1.0.10.
        ModVersionsTest.write(self, "core/mods/a/.claude-plugin/plugin.json", {"name": "a", "version": "1.0.10"})
        self.git("add", "--", ".")
        self.git("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "a 1.0.10")
        (self.brain / "core" / "mods" / "a" / "hook.ts").write_text("y\n", encoding="utf-8")
        ModVersionsTest.write(self, "core/mods/a/.claude-plugin/plugin.json", {"name": "a", "version": "1.0.9"})
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL, out)
        self.assertIn("a: LOWERED 1.0.10 -> 1.0.9", out)
        ModVersionsTest.write(self, "core/mods/a/.claude-plugin/plugin.json", {"name": "a", "version": "1.0.11"})
        code, out = self.run_it()
        self.assertEqual(code, mv.PASS, out)
        self.assertIn("a: bumped 1.0.10 -> 1.0.11", out)

    def test_same_version_other_spelling_is_no_bump(self):
        (self.brain / "core" / "mods" / "a" / "hook.ts").write_text("y\n", encoding="utf-8")
        ModVersionsTest.write(self, "core/mods/a/.claude-plugin/plugin.json", {"name": "a", "version": "1.0"})
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL, out)
        self.assertIn("a: CHANGED, no version bump", out)

    def test_unreadable_version_fails(self):
        ModVersionsTest.write(self, "core/mods/a/.claude-plugin/plugin.json", {"name": "a", "version": "next"})
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL, out)
        self.assertIn("a: version not comparable", out)

    def move_a(self, version=None, edit=False):
        """Move mod a from core/mods/a to core/mods/x/a in the working tree, as a folder move would."""
        old, new = self.brain / "core" / "mods" / "a", self.brain / "core" / "mods" / "x" / "a"
        new.parent.mkdir(parents=True)
        old.rename(new)
        ModVersionsTest.write(self, ".claude-plugin/marketplace.json", {
            "name": "market", "plugins": [{"name": "a", "source": "./core/mods/x/a"}, {"name": "b", "source": "./core/mods/b"}]})
        if version:
            ModVersionsTest.write(self, "core/mods/x/a/.claude-plugin/plugin.json", {"name": "a", "version": version})
        if edit:
            (new / "hook.ts").write_text("y\n", encoding="utf-8")

    def test_moved_mod_with_lowered_version_fails(self):
        self.move_a(version="0.9.0")
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL, out)
        self.assertIn("a: LOWERED 1.0.0 -> 0.9.0", out)
        self.assertNotIn("new (", out)

    def test_moved_mod_changed_without_bump_fails(self):
        self.move_a(edit=True)
        code, out = self.run_it()
        self.assertEqual(code, mv.FAIL, out)
        self.assertIn("a: CHANGED, no version bump", out)
        self.assertIn("first core/mods/x/a/hook.ts", out)

    def test_moved_mod_same_files_is_unchanged(self):
        self.move_a()
        code, out = self.run_it()
        self.assertEqual(code, mv.PASS, out)
        self.assertIn("a: unchanged (moved from core/mods/a)", out)

    def test_moved_mod_bumped_passes(self):
        self.move_a(version="1.1.0", edit=True)
        code, out = self.run_it()
        self.assertEqual(code, mv.PASS, out)
        self.assertIn("a: bumped 1.0.0 -> 1.1.0 (moved from core/mods/a)", out)

    def test_version_key(self):
        self.assertEqual(mv.version_key("1.2.3"), (1, 2, 3))
        self.assertEqual(mv.version_key("1.2.0-beta+7"), (1, 2))
        self.assertIsNone(mv.version_key("x.1"))
        self.assertIsNone(mv.version_key(None))
        self.assertEqual(mv.compare("0.9.8", "0.9.10"), 1)
        self.assertEqual(mv.compare("0.9.8", "0.9.7"), -1)


if __name__ == "__main__":
    unittest.main()
