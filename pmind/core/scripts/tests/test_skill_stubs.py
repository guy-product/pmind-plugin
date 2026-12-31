"""Tests for core/scripts/skill_stubs.py, the project skill stubs in .claude/skills/.
Run: py -3 -m unittest scripts.tests.test_skill_stubs   (python3 on Mac and Linux)

PM_BRAIN_TEST_TMP, when set, is the folder the temp folders go under, and they are kept.
"""
import os, pathlib, shutil, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
KEEP = os.environ.get("PM_BRAIN_TEST_TMP")

SKILL = "---\nname: {name}\ndescription: >-\n  {desc}\n---\n\n# {name}\n"


class SkillStubsTest(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp(dir=KEEP))
        if not KEEP:
            self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "core" / "scripts").mkdir(parents=True)
        for f in ("skill_stubs.py", "install.py"):
            shutil.copy2(ENGINE / "core" / "scripts" / f, self.root / "core" / "scripts" / f)
        self.skill("alpha", "Do alpha. Use for \"alpha\".")
        self.skill("beta", "Do beta.")
        (self.root / "core" / "skills" / "_learn.md").write_text("# learn\n")

    def skill(self, name, desc):
        d = self.root / "core" / "skills" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(SKILL.format(name=name, desc=desc), encoding="utf-8")

    def run_it(self, *args):
        r = subprocess.run([sys.executable, str(self.root / "core" / "scripts" / "skill_stubs.py"), *args],
                           capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def test_check_fails_until_written_then_passes(self):
        code, out = self.run_it("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("add     .claude/skills/alpha/SKILL.md", out)
        self.assertFalse((self.root / ".claude").exists())  # --check writes nothing
        self.assertEqual(self.run_it()[0], 0)
        code, out = self.run_it("--check")
        self.assertEqual(code, 0, out)
        self.assertIn("2 skills, 0 stale", out)
        stub = (self.root / ".claude/skills/alpha/SKILL.md").read_text("utf-8")
        self.assertIn("name: alpha\n", stub)
        self.assertIn('Do alpha. Use for "alpha".', stub)
        self.assertIn("Read `core/skills/alpha/SKILL.md` in this brain and follow it", stub)
        self.assertIn("`core/skills/alpha/lessons.md`", stub)
        self.assertFalse((self.root / ".claude/skills/_learn").exists())

    def test_a_changed_description_or_a_removed_skill_is_drift(self):
        self.run_it()
        self.skill("alpha", "Do alpha better.")
        code, out = self.run_it("--check")
        self.assertEqual(code, 1)
        self.assertIn("update  .claude/skills/alpha/SKILL.md", out)
        shutil.rmtree(self.root / "core" / "skills" / "beta")
        mine = self.root / ".claude/skills/mine/SKILL.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("---\nname: mine\n---\nmy own skill\n")
        code, out = self.run_it("--check")
        self.assertIn("remove  .claude/skills/beta/SKILL.md", out)
        self.assertNotIn("mine", out)  # a stub the script did not write is never touched
        self.run_it()
        self.assertFalse((self.root / ".claude/skills/beta").exists())
        self.assertTrue(mine.is_file())
        self.assertEqual(self.run_it("--check")[0], 0)

    def test_lessons_file_comes_from_the_skill_rules_row(self):
        rules = ("## Skill rules\n\n| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |\n"
                 "| --- | --- | --- | --- | --- | --- |\n{rows}\n## Next\n")
        (self.root / "company").mkdir()
        (self.root / "personal").mkdir()
        (self.root / "company" / "COMPANY.md").write_text(
            "# Company\n\n" + rules.format(rows="| <skill> | <kind / none> | <folder / none> | | | <path / blank> |\n"
                                           "| beta | none | none | | | none |"), encoding="utf-8")
        (self.root / "personal" / "PERSONAL.md").write_text(
            "# Personal\n\n" + rules.format(rows="| alpha | none | `personal/rules/a.md` | | | `personal/lessons/alpha.md` |"),
            encoding="utf-8")
        self.run_it()
        alpha = (self.root / ".claude/skills/alpha/SKILL.md").read_text("utf-8")
        self.assertIn("Log lessons in `personal/lessons/alpha.md`, never next to this stub.", alpha)
        self.assertNotIn("core/skills/alpha/lessons.md", alpha)
        beta = (self.root / ".claude/skills/beta/SKILL.md").read_text("utf-8")
        self.assertIn("Log lessons in `core/skills/beta/lessons.md`", beta)  # none, blank, <...>: the default
        self.assertEqual(self.run_it("--check")[0], 0)
        (self.root / "personal" / "PERSONAL.md").write_text("# Personal\n", encoding="utf-8")
        code, out = self.run_it("--check")
        self.assertEqual(code, 1, out)  # the row went away: the stub is stale
        self.assertIn("update  .claude/skills/alpha/SKILL.md", out)

    def test_other_agents_get_a_stub_per_skill_and_command(self):
        cmds = self.root / ".claude" / "commands"
        cmds.mkdir(parents=True)
        (cmds / "INDEX.md").write_text("# Commands\n", encoding="utf-8")
        (cmds / "go.md").write_text('---\ndescription: "Go: do it. Use for \\"go\\"."\n---\n# /go\n', encoding="utf-8")
        (cmds / "alpha.md").write_text('---\ndescription: "a command named like a skill"\n---\n', encoding="utf-8")
        self.assertEqual(self.run_it()[0], 0)
        agents = self.root / ".agents" / "skills"
        self.assertEqual(sorted(p.name for p in agents.iterdir()), ["alpha", "beta", "go"])
        self.assertEqual((agents / "alpha/SKILL.md").read_text("utf-8"),
                         (self.root / ".claude/skills/alpha/SKILL.md").read_text("utf-8"))  # the skill wins
        go = (agents / "go/SKILL.md").read_text("utf-8")
        self.assertIn('name: go\ndescription: >-\n  Go: do it. Use for "go".\n', go)
        self.assertIn("Read `.claude/commands/go.md` in this brain and follow it", go)
        self.assertFalse((self.root / ".claude/skills/go").exists())  # Claude Code runs the command itself
        (cmds / "go.md").unlink()
        self.assertIn("remove  .agents/skills/go/SKILL.md", self.run_it("--check")[1])

    def test_hidden_skills_with_no_company(self):
        (self.root / "company").mkdir()
        (self.root / "personal").mkdir(exist_ok=True)
        company = self.root / "company" / "COMPANY.md"
        company.write_text("# Company config\n\n## Company\n\n- Name: none\n", encoding="utf-8")
        (self.root / "personal" / "PERSONAL.md").write_text(
            "# Personal\n\n- Skills hidden with no company: `alpha` (`beta` stays listed)\n", encoding="utf-8")
        self.assertEqual(self.run_it()[0], 0)
        alpha = (self.root / ".claude/skills/alpha/SKILL.md").read_text("utf-8")
        beta = (self.root / ".claude/skills/beta/SKILL.md").read_text("utf-8")
        self.assertIn("\ndisable-model-invocation: true\n---\n", alpha)
        self.assertNotIn("disable-model-invocation", beta)  # a name inside the note is not hidden
        company.write_text("# Company config\n\n## Company\n\n- Name: Acme\n", encoding="utf-8")
        code, out = self.run_it("--check")
        self.assertEqual(code, 1, out)  # a company set: the stub shows again
        self.assertIn("update  .claude/skills/alpha/SKILL.md", out)
        self.assertEqual(self.run_it()[0], 0)
        self.assertNotIn("disable-model-invocation", (self.root / ".claude/skills/alpha/SKILL.md").read_text("utf-8"))

    def test_the_engine_stubs_are_current(self):
        r = subprocess.run([sys.executable, str(ENGINE / "core" / "scripts" / "skill_stubs.py"), "--check"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
