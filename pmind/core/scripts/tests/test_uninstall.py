"""Tests for core/scripts/uninstall.py. Run: python3 -m unittest discover -s core/scripts/tests

A temp brain and a temp home; checks that exactly the brain's files leave ~/.claude.
"""
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _fixture import SCRIPTS, make_brain, make_engine, read, run, write  # noqa: E402


class UninstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-uninstall-"))
        engine = make_engine(self.tmp / "engine")
        self.brain = self.tmp / "brain"
        make_brain(engine, self.brain)
        self.home = self.tmp / "home"
        self.claude = self.home / ".claude"
        # things that are not the brain's
        write(self.claude / "commands/other.md", "# other\n")
        write(self.claude / "skills/notes/SKILL.md", "my own notes skill\n")
        write(self.claude / "settings.json", "{}\n")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def home_install(self, *extra):
        code, out, err = run("install.py", "--claude-home", "--yes", "--brain", self.brain, "--home", self.home, *extra)
        self.assertEqual(code, 0, err)

    def register(self):
        write(self.claude / "pm-brain.json",
              json.dumps({"brainConfig": (self.brain / "brain.config.json").resolve().as_posix()}))

    def uninstall(self, *extra):
        return run("uninstall.py", "--brain", self.brain, "--home", self.home, *extra)

    def test_dry_run_removes_nothing(self):
        self.home_install()
        self.register()
        before = sorted(p for p in self.claude.rglob("*"))
        code, out, _ = self.uninstall("--dry-run")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"remove\s+commands/load.md")
        self.assertRegex(out, r"remove\s+pm-brain.json")
        self.assertEqual(before, sorted(p for p in self.claude.rglob("*")))

    def test_removes_exactly_what_the_brain_put_there(self):
        self.home_install()
        self.register()
        code, out, err = self.uninstall()
        self.assertEqual(code, 0, err)
        c = self.claude
        for rel in ["commands/load.md", "commands/save.md", "commands/deslop.md", "skills/stress",
                    "pm-brain-root", "pm-brain.json", "pm-brain-installs.json"]:
            self.assertFalse((c / rel).exists(), rel)
        self.assertEqual(read(c / "commands/other.md"), "# other\n")
        self.assertEqual(read(c / "skills/notes/SKILL.md"), "my own notes skill\n")
        self.assertTrue((c / "settings.json").is_file())
        # the brain folder is untouched
        self.assertTrue((self.brain / "CLAUDE.md").is_file())
        self.assertTrue((self.brain / "core/skills/stress/SKILL.md").is_file())
        self.assertIn("untouched", out)
        self.assertIn("claude plugin uninstall", out)

    def test_keeps_a_file_edited_since_install_unless_forced(self):
        self.home_install()
        write(self.claude / "commands/load.md", "# edited by hand\n")
        code, out, _ = self.uninstall()
        self.assertRegex(out, r"keep\s+commands/load.md")
        self.assertTrue((self.claude / "commands/load.md").is_file())
        self.uninstall("--force")
        self.assertFalse((self.claude / "commands/load.md").exists())

    def test_restores_what_force_replaced(self):
        self.home_install("--force")
        self.assertIn("name: notes", read(self.claude / "skills/notes/SKILL.md"))
        self.uninstall()
        self.assertEqual(read(self.claude / "skills/notes/SKILL.md"), "my own notes skill\n")

    def test_leaves_pointer_of_another_brain(self):
        self.home_install()
        write(self.claude / "pm-brain-root", str(self.tmp / "other-brain") + "\n")
        write(self.claude / "pm-brain.json", json.dumps({"brainConfig": "/elsewhere/brain.config.json"}))
        self.uninstall()
        self.assertTrue((self.claude / "pm-brain-root").is_file())
        self.assertTrue((self.claude / "pm-brain.json").is_file())

    def test_no_record_removes_only_byte_equal_copies(self):
        shutil.copyfile(self.brain / ".claude/commands/load.md", self.claude / "commands/load.md")
        write(self.claude / "commands/save.md", "# a different save\n")
        write(self.claude / "pm-brain-root", str(self.brain.resolve()) + "\n")
        code, out, _ = self.uninstall()
        self.assertEqual(code, 0)
        self.assertFalse((self.claude / "commands/load.md").exists())
        self.assertTrue((self.claude / "commands/save.md").is_file())
        self.assertFalse((self.claude / "pm-brain-root").exists())
        self.assertEqual(read(self.claude / "skills/notes/SKILL.md"), "my own notes skill\n")

    def test_a_recorded_path_outside_claude_is_refused(self):
        self.home_install()
        outside = self.home / "mine.md"
        write(outside, "mine\n")
        rec_path = self.claude / "pm-brain-installs.json"
        rec = json.loads(read(rec_path))
        rec["brains"][self.brain.resolve().as_posix()]["items"]["../mine.md"] = {"kind": "file", "sha256": "0"}
        write(rec_path, json.dumps(rec))
        code, out, err = self.uninstall("--force")
        self.assertNotEqual(code, 0)
        self.assertIn("refusing to remove", err)
        self.assertEqual(read(outside), "mine\n")

    def test_remove_refuses_the_brain_and_unlinks_a_symlink_only(self):
        sys.path.insert(0, str(SCRIPTS))
        import uninstall
        claude = self.claude.resolve()
        for bad in (self.brain / "AGENTS.md", self.brain, self.tmp):
            with self.assertRaises(SystemExit):
                uninstall.remove(bad.resolve(), claude, self.brain)
        inner = claude / "brain"                       # a brain kept inside ~/.claude is still refused
        write(inner / "AGENTS.md", "# mine\n")
        with self.assertRaises(SystemExit):
            uninstall.remove(inner / "AGENTS.md", claude, inner)
        self.assertEqual(read(inner / "AGENTS.md"), "# mine\n")
        link = claude / "skills/linked"
        try:
            link.symlink_to(claude / "skills/notes", target_is_directory=True)
        except OSError:
            self.skipTest("this account cannot make symlinks")
        uninstall.remove(link, claude, self.brain)
        self.assertFalse(link.is_symlink())
        self.assertEqual(read(claude / "skills/notes/SKILL.md"), "my own notes skill\n")

    def test_other_brains_records_survive(self):
        self.home_install()
        rec_path = self.claude / "pm-brain-installs.json"
        rec = json.loads(read(rec_path))
        rec["brains"]["/somewhere/else"] = {"items": {}}
        write(rec_path, json.dumps(rec))
        self.uninstall()
        rec = json.loads(read(rec_path))
        self.assertEqual(list(rec["brains"]), ["/somewhere/else"])

    def pointer_with(self, **keys):
        write(self.brain / "brain.config.json", '{"brainRoot": "."}\n')
        code, out, err = run("install.py", "--brain", self.brain, "--home", self.home)
        self.assertEqual(code, 0, out + err)
        path = self.claude / "pm-brain.json"
        write(path, json.dumps({**json.loads(read(path)), **keys}, indent=2) + "\n")
        return path

    def test_gate_answers_in_the_pointer_do_not_count_as_an_edit(self):
        path = self.pointer_with(gates={"send-door": {"state": "on", "date": "2026-01-01"}})
        code, out, err = run("install.py", "--brain", self.brain, "--home", self.home)
        self.assertEqual(code, 0, out + err)
        self.assertIn("current", out)
        self.assertIn("gates", json.loads(read(path)))
        code, out, err = self.uninstall()
        self.assertEqual(code, 0, out + err)
        self.assertFalse(path.exists())

    def test_force_leaves_a_pointer_another_brain_took_over(self):
        path = self.pointer_with()
        other = json.dumps({"brainConfig": "/elsewhere/brain.config.json", "gatesOff": {"x": {}}})
        write(path, other)
        code, out, err = self.uninstall("--force")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(read(path) if path.exists() else None, other)

    def test_parked_gate_keys_keep_a_registered_pointer(self):
        path = self.claude / "pm-brain.json"
        write(path, json.dumps({"brainConfig": (self.brain / "brain.config.json").resolve().as_posix(),
                                "gatesOff": {"x": {"config": {"a.b": 1}}}}))
        _, out, _ = self.uninstall()
        self.assertTrue(path.exists(), out)
        self.assertRegex(out, r"keep\s+pm-brain.json")
        self.uninstall("--force")
        self.assertFalse(path.exists())

    def test_a_pointer_registered_before_install_goes_too(self):
        write(self.brain / "brain.config.json", '{"brainRoot": "."}\n')
        self.register()
        code, out, err = run("install.py", "--brain", self.brain, "--home", self.home)
        self.assertEqual(code, 0, out + err)
        self.uninstall()
        self.assertFalse((self.claude / "pm-brain.json").exists())

    def test_a_symlinked_command_is_unlinked(self):
        link = self.claude / "commands/load.md"
        target = self.brain / ".claude/commands/load.md"
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("no right to make symlinks here")
        shutil.copyfile(self.brain / ".claude/commands/save.md", self.claude / "commands/save.md")
        code, out, err = self.uninstall()
        self.assertEqual(code, 0, out + err)
        self.assertFalse(link.is_symlink())
        self.assertFalse((self.claude / "commands/save.md").exists())
        self.assertTrue(target.is_file())

    def test_parked_gate_keys_keep_the_pointer(self):
        path = self.pointer_with(gatesOff={"tool-writes": {"config": {"writeGates.ask": {"value": ["x"], "at": 0}}}})
        code, out, err = self.uninstall()
        self.assertEqual(code, 0, out + err)
        self.assertRegex(out, r"keep\s+pm-brain.json")
        self.assertTrue(path.exists())
        self.uninstall("--force")
        self.assertFalse(path.exists())

    def gates_only(self, **keys):
        path = self.claude / "pm-brain.json"
        write(path, json.dumps({"gates": {"send-door": {"state": "on", "date": "2026-01-01"}}, **keys}))
        return path

    def test_gate_answers_with_no_registered_brain_are_removed(self):
        path = self.gates_only()
        code, out, err = self.uninstall()
        self.assertEqual(code, 0, out + err)
        self.assertRegex(out, r"remove\s+pm-brain.json")
        self.assertFalse(path.exists())

    def test_gate_answers_only_with_parked_keys_or_another_brain_stay(self):
        path = self.gates_only(gatesOff={"tool-writes": {"config": {"writeGates.ask": {"value": ["x"], "at": 0}}}})
        self.assertRegex(self.uninstall()[1], r"keep\s+pm-brain.json")
        self.assertTrue(path.exists())
        self.gates_only()
        write(self.claude / "pm-brain-installs.json", json.dumps({"version": 1, "brains": {"/somewhere/else": {"items": {}}}}))
        self.assertRegex(self.uninstall()[1], r"keep\s+pm-brain.json")
        self.assertTrue(path.exists())

    def test_ship_receipts_are_named_and_left(self):
        write(self.claude / "deslop-receipts" / "ab.json", "{}\n")
        code, out, err = self.uninstall()
        self.assertEqual(code, 0, out + err)
        self.assertRegex(out, r"Ship receipts .*deslop-receipts")
        self.assertTrue((self.claude / "deslop-receipts" / "ab.json").is_file())


if __name__ == "__main__":
    unittest.main()
