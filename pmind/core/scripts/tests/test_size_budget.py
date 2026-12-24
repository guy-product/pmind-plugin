"""Tests for core/scripts/size_budget.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, shutil, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import size_budget as SB  # noqa: E402


class SizeBudgetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "brain"
        self.put(".claude/CLAUDE.md", "# entry\n\n@../AGENTS.md\n")
        self.put("AGENTS.md", "a" * 400)
        self.put("personal/PERSONAL.md", "# Personal\n\n## Check settings\n\n| Check | Setting | Value |\n| --- | --- | --- |\n")
        self.put("INDEX.md", "i" * 40)
        self.put("company/COMPANY.md", "# Company\n\n## Company\n\n- Name: none\n")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def run_main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = SB.main(["--root", str(self.root), *args])
        return code, buf.getvalue()

    def test_tokens_are_characters_over_four_rounded_up(self):
        self.assertEqual(SB.tokens(""), 0)
        self.assertEqual(SB.tokens("abcd"), 1)
        self.assertEqual(SB.tokens("abcde"), 2)

    def test_always_loaded_follows_imports_and_skips_company_named_none(self):
        self.put("personal/rules/INDEX.md", "r" * 8)
        self.put(".claude/rules/on.md", "always on")
        self.put(".claude/rules/paths.md", "---\npaths:\n  - \"drafts/**\"\n---\nonly on drafts")
        m = SB.measure(self.root)
        paths = [f["path"] for f in m["always"]["files"]]
        self.assertEqual(paths[:2], [".claude/CLAUDE.md", "AGENTS.md"])
        for p in ("personal/PERSONAL.md", "INDEX.md", "personal/rules/INDEX.md", ".claude/rules/on.md"):
            self.assertIn(p, paths)
        self.assertNotIn(".claude/rules/paths.md", paths)
        self.assertNotIn("company/COMPANY.md", paths)
        self.assertEqual(m["always"]["tokens"], sum(f["tokens"] for f in m["always"]["files"]))
        self.put("company/COMPANY.md", "# Company\n\n## Company\n\n- Name: Acme\n")
        self.assertIn("company/COMPANY.md", [f["path"] for f in SB.measure(self.root)["always"]["files"]])

    def test_a_body_line_starting_paths_does_not_take_a_rule_off_the_list(self):
        self.put(".claude/rules/body.md", "---\ntitle: x\n---\nThe rule.\npaths: src and docs\n")
        self.put(".claude/rules/late.md", "---\ntitle: x\npaths: drafts/**\n---\nOnly there.\n")
        paths = [f["path"] for f in SB.measure(self.root)["always"]["files"]]
        self.assertIn(".claude/rules/body.md", paths)
        self.assertNotIn(".claude/rules/late.md", paths)

    def test_kinds_and_default_budgets(self):
        self.put("core/skills/big/SKILL.md", "s" * 10004)
        self.put("core/skills/small/SKILL.md", "s" * 100)
        self.put(".claude/commands/load.md", "c" * 100)
        self.put(".claude/commands/INDEX.md", "c" * 99999)
        self.put("core/skills/big/lessons.md", "l" * 6004)
        self.put("personal/lessons/save.md", "l" * 10)
        self.put("knowledge/users/voc/calls/2026-12-01-acme.md", "d" * 2404)
        self.put("knowledge/users/voc/calls/README.md", "d" * 9999)
        self.put("archive/core/skills/old/SKILL.md", "s" * 99999)
        m = SB.measure(self.root)
        kinds = {i["path"]: (i["kind"], i["budget"], i["over"]) for i in m["items"]}
        self.assertEqual(kinds, {
            "core/skills/big/SKILL.md": ("skill", 2500, True),
            "core/skills/small/SKILL.md": ("skill", 2500, False),
            ".claude/commands/load.md": ("skill", 2500, False),
            "core/skills/big/lessons.md": ("lessons", 1500, True),
            "personal/lessons/save.md": ("lessons", 1500, False),
            "knowledge/users/voc/calls/2026-12-01-acme.md": ("digest", 600, True),
        })

    def test_check_settings_rows_change_budgets_person_wins(self):
        self.put("company/COMPANY.md", "# Company\n\n## Company\n\n- Name: none\n\n## Check settings\n\n"
                 "| Check | Setting | Value |\n| --- | --- | --- |\n| size-budget | Skill | `100` |\n"
                 "| size-budget | Digest | `50` |\n")
        self.put("personal/PERSONAL.md", "# Personal\n\n## Check settings\n\n| Check | Setting | Value |\n| --- | --- | --- |\n"
                 "| size-budget | Rule | `core/scripts/README.md § Size budget` |\n"
                 "| size-budget | Always loaded | `1,000` |\n| size-budget | Skill | `200` |\n| other | Skill | `5` |\n")
        self.assertEqual(SB.budgets(self.root, "personal", "company"),
                         {"always": 1000, "skill": 200, "lessons": 1500, "digest": 50})

    def test_a_file_row_gives_one_file_its_own_budget_and_leaves_its_kind_alone(self):
        self.put(".claude/commands/deslop.md", "d" * 16000)
        self.put(".claude/commands/save.md", "s" * 16000)
        self.put("personal/PERSONAL.md", "# Personal\n\n## Check settings\n\n| Check | Setting | Value |\n| --- | --- | --- |\n"
                 "| size-budget | Rule | `core/scripts/README.md § Size budget` |\n"
                 "| size-budget | File .claude/commands/deslop.md | `5,000` |\n| other | File .claude/commands/save.md | `9000` |\n")
        self.assertEqual(SB.file_budgets(self.root, "personal", "company"), {".claude/commands/deslop.md": 5000})
        self.assertEqual(SB.budgets(self.root, "personal", "company")["skill"], 2500)
        items = {i["path"]: (i["budget"], i["over"]) for i in SB.measure(self.root)["items"]}
        self.assertEqual(items[".claude/commands/deslop.md"], (5000, False))
        self.assertEqual(items[".claude/commands/save.md"], (2500, True))

    def test_over_budget_lists_the_total_with_its_largest_parts_and_never_writes(self):
        self.put("AGENTS.md", "a" * 20000)
        self.put("core/skills/big/SKILL.md", "s" * 12000)
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        over = SB.over_budget(self.root)
        self.assertEqual([o["path"] for o in over], ["always-loaded total", "core/skills/big/SKILL.md"])
        self.assertTrue(over[0]["parts"].startswith("AGENTS.md 5000"))
        after = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_exit_codes_and_output(self):
        code, out = self.run_main()
        self.assertEqual(code, 0)
        self.assertTrue(out.rstrip().endswith("0 over size budget of 1 measured (tokens = characters / 4)"), out)
        self.assertEqual(self.run_main("--warn")[0], 0)
        self.put("core/skills/big/SKILL.md", "s" * 12000)
        code, out = self.run_main("--warn")
        self.assertEqual(code, 3)
        self.assertIn("OVER    3000 / 2500  skill    core/skills/big/SKILL.md", out)
        self.assertEqual(self.run_main("--root", str(self.tmp / "nowhere"))[0], 2)


if __name__ == "__main__":
    unittest.main()
