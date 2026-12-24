"""Tests for core/scripts/check_cites.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, shutil, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import check_cites as K  # noqa: E402

SYNC = "git fetch -q origin && git merge --ff-only '@{u}'"
PULL = "git " + "pull"


class CheckCitesTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.put("core/rules/writing.md", "---\nloads_on: drafts/**, index\n---\n# Writing\n\n"
                 "## Stale text, the rule\n\n## Before a share: meta scan\n")
        self.put("core/rules/data.md", "---\nloads_on:\n  - knowledge/**/*.md\n---\n# Data\n\n## How strong the evidence is\n")
        self.put("drafts/a.md", "x\n")
        self.put("knowledge/metrics/m.md", "x\n")
        self.put("company/COMPANY.md", "# Company\n\n## Work tools\n")
        self.put("core/skills/demo/SKILL.md", "# Demo\n")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def run_main(self, *extra):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = K.main([str(self.root), *[str(e) for e in extra]])
        return code, buf.getvalue()

    def test_clean_tree_passes(self):
        self.put("core/skills/demo/SKILL.md",
                 "# Demo\n\n- Read `core/rules/writing.md` § Stale text, then act\n"
                 "- See [data](../../rules/data.md) § How strong the evidence is.\n"
                 "- Tools: COMPANY.md § Work tools\n"
                 "- Scan per `core/rules/writing.md` § meta scan on the files\n"
                 "- Output goes to `drafts/<slug>.md` and `notes/YYYY-MM-DD.md`\n"
                 "- Sync: " + SYNC + "\n"
                 "- Never `" + PULL + "` here\n")
        code, text = self.run_main()
        self.assertEqual(code, 0, text)
        self.assertIn("0 failures", text)

    def test_missing_section(self):
        self.put("core/skills/demo/SKILL.md", "Use core/rules/writing.md § Tone of voice\n")
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("core/skills/demo/SKILL.md:1: section: core/rules/writing.md § Tone of voice", text)

    def test_section_in_an_imported_file(self):
        # CLAUDE.md is "@AGENTS.md": a cite of CLAUDE.md § X passes when AGENTS.md holds X
        self.put("AGENTS.md", "# Manual\n\n## Output style\n")
        self.put("CLAUDE.md", "# Claude Code entry\n\n@AGENTS.md\n")
        self.put("core/skills/demo/SKILL.md", "- Per CLAUDE.md § Output style\n- Per CLAUDE.md § Gone\n")
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertNotIn("Output style", text)
        self.assertIn("core/skills/demo/SKILL.md:2: section: CLAUDE.md § Gone", text)

    def test_heading_name_before_a_dash_or_parenthesis(self):
        self.assertTrue(K.section_ok(["Output style — always apply"], "Output style first.**"))
        self.assertTrue(K.section_ok(["Output style (always apply)"], "Output style before a pass"))
        self.assertTrue(K.section_ok(["Output style — always apply"], "Output style — always apply"))
        self.assertFalse(K.section_ok(["Output style — always apply"], "Input style"))

    def test_missing_cited_file(self):
        self.put("core/mods/m/README.md", "See `core/rules/gone.md` § Anything\n")
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("core/mods/m/README.md:1: section: core/rules/gone.md (file missing)", text)

    def test_missing_paths_links_and_backticks(self):
        self.put("core/skills/demo/SKILL.md", "# Demo\n\nRun `core/scripts/nope.py` and read [x](./missing.md)\n"
                 "Fine: `core/skills/demo/SKILL.md`, [y](SKILL.md), https://example.com/a.md\n")
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("core/skills/demo/SKILL.md:3: path: core/scripts/nope.py", text)
        self.assertIn("core/skills/demo/SKILL.md:3: path: ./missing.md", text)
        self.assertNotIn(":4:", text)

    def test_manifest_excludes_pass_nothing(self):
        # Every brain is a full clone: a path the manifest excludes still has to exist.
        self.put("core/installer/manifest.json", json.dumps({"exclude": ["core/mods/", "examples/", "CONTRIBUTING.md", "brain.config.json", "local/"],
                         "owner_owned": ["company/", "brain.config.json", "local/", "core/skills/stress/runs.md"]}))
        self.put("core/scripts/SCHEMA.md", "Reads `core/mods/shared/checks.ts` and [demo](../examples/README.md)\n")
        code, text = self.run_main()
        self.assertEqual(code, 1, text)
        self.assertIn("core/scripts/SCHEMA.md:1: path: core/mods/shared/checks.ts", text)
        self.assertIn("core/scripts/SCHEMA.md:1: path: ../examples/README.md", text)

    def test_link_label_path_is_not_checked(self):
        # a rebased link keeps its old label word for word; only the target must resolve
        self.put("core/skills/demo/SKILL.md", "# Demo\n\nSee [`../old/place.md`](../../rules/data.md) § How strong the evidence is\n"
                 "Dead: [`core/rules/data.md`](../../nope/gone.md)\n"
                 "Also [`old/x.md` § Gone heading](../../rules/data.md#evidence-quality)\n")
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertNotIn(":3:", text)
        self.assertIn("core/skills/demo/SKILL.md:4: path: ../../nope/gone.md", text)
        self.assertNotIn(":5:", text)

    def test_pull_fails_in_code_and_fences(self):
        self.put("core/scripts/sync.sh", "#!/bin/sh\n" + PULL + " --rebase\n")
        self.put("core/skills/demo/SKILL.md", "# Demo\n\n```\ncd brain && " + PULL + "\n```\n")
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("core/scripts/sync.sh:2: pull:", text)
        self.assertIn("core/skills/demo/SKILL.md:4: pull:", text)

    def test_upstream_upgrade_pull_passes(self):
        self.put("core/scripts/notice.py", "msg = 'merge it with " + PULL + " --no-rebase upstream main'\n"
                 "sync = '" + PULL + " origin main'\n"
                 "shifted = '" + PULL + " --no-rebase -X subtree=brain upstream main'\n")
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertNotIn("core/scripts/notice.py:1:", text)
        self.assertIn("core/scripts/notice.py:2: pull:", text)
        self.assertNotIn("core/scripts/notice.py:3:", text)

    def test_loads_on_glob_with_no_match(self):
        self.put("core/rules/x.md", "---\nloads_on: [\"prototypes/**\", index]\n---\n# X\n")
        code, text = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("core/rules/x.md:2: loads_on: prototypes/** matches no file", text)
        self.assertNotIn("index matches", text)

    def test_skipped_folders(self):
        for rel in ("core/skills/demo/node_modules/p/README.md", "core/skills/archive/old.md",
                    "core/scripts/tests/fixture.md", "core/mods/m/tests/fixtures/x.md", "core/mods/m/evals/case/prompt.md"):
            self.put(rel, "`core/rules/gone.md` § X and " + PULL + "\n")
        code, text = self.run_main()
        self.assertEqual(code, 0, text)

    def test_js_backticks_are_not_paths(self):
        self.put("core/mods/m/hooks/h.ts", "const s = `notes/x.md`;\n")
        self.assertEqual(self.run_main()[0], 0)

    def test_ignore_file(self):
        self.put("core/skills/demo/SKILL.md", "Run `core/scripts/nope.py`\n")
        ign = self.root / "ignore.txt"
        ign.write_text("core/skills/demo/*: path: core/scripts/* # made at run time\nunused: *\n", encoding="utf-8")
        code, text = self.run_main("--ignore", ign)
        self.assertEqual(code, 0, text)
        self.assertIn("1 ignored", text)
        self.assertIn("matched nothing: unused: *", text)

    def test_ignore_files_add_up(self):
        # selftest --brain passes the shared ignore file and the layer's own: both count.
        self.put("core/skills/demo/SKILL.md", "Run `core/scripts/nope.py` and `patches/out.diff`\n")
        shared = self.root / "shared.txt"
        shared.write_text("core/skills/demo/*: path: core/scripts/*\n", encoding="utf-8")
        layer = self.root / "layer.txt"
        layer.write_text("core/skills/demo/SKILL.md: path: patches/*  # the skill writes them\n", encoding="utf-8")
        code, text = self.run_main("--ignore", shared)
        self.assertEqual(code, 1, text)
        code, text = self.run_main("--ignore", shared, "--ignore", layer)
        self.assertEqual(code, 0, text)
        self.assertIn("2 ignored", text)

    def test_repo_root_for_a_layer_folder(self):
        layer = self.root / "layers" / "person"
        self.put("layers/person/rules/r.md", "---\nloads_on: drafts/**\n---\n# R\n\n"
                 "- See `core/rules/data.md` § How strong the evidence is and [w](core/rules/writing.md)\n"
                 "- Local: `rules/r.md`; repo: `knowledge/metrics/m.md`; COMPANY.md § Work tools\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            alone = K.main([str(layer)])
        self.assertEqual(alone, 1)
        self.assertIn("rules/r.md:2: loads_on: drafts/** matches no file", buf.getvalue())
        self.assertIn("section: core/rules/data.md (file missing)", buf.getvalue())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = K.main([str(layer), "--repo-root", str(self.root)])
        self.assertEqual(code, 0, buf.getvalue())
        self.put("layers/person/rules/r.md", "---\nloads_on: prototypes/**\n---\n# R\n"
                 "`core/rules/data.md` § Tone and `core/scripts/gone.py`\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = K.main([str(layer), "--repo-root", str(self.root)])
        text = buf.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("loads_on: prototypes/** matches no file", text)
        self.assertIn("section: core/rules/data.md § Tone", text)
        self.assertIn("path: core/scripts/gone.py", text)

    def test_heading_naming_its_source_is_not_a_cite(self):
        self.put("core/rules/carried.md", "## core/skills/demo/SKILL.md § Steps that moved\n\n- a carried line\n")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)
        self.put("core/rules/carried.md", "- see `core/skills/demo/SKILL.md` § Steps that moved\n")
        code, out = self.run_main()
        self.assertEqual(code, 1, out)

    def test_no_folders_is_skip(self):
        empty = Path(tempfile.mkdtemp())
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(K.main([str(empty)]), 4)
        finally:
            shutil.rmtree(empty, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
