"""Tests for core/scripts/near_dup.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, shutil, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import near_dup as N  # noqa: E402

LINE = "Read the checks file in full before every stress run starts"
REWORD = "Before every stress run starts, read the checks file in full."


class NearDupTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def run_main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            code = N.main([str(self.root), *args])
        return code, buf.getvalue().splitlines()

    def test_tokens_drop_case_punctuation_and_stopwords(self):
        self.assertEqual(N.tokens("The Checks, in FULL!"), {"checks", "full"})

    def test_reworded_pair_across_files_is_found(self):
        self.put("core/rules/a.md", "# A\n\n- " + LINE + "\n")
        self.put("core/rules/sub/b.md", "# B\n\nSome other line that is long enough here\n" + REWORD + "\n")
        pairs = N.find_pairs(self.root)
        self.assertEqual(pairs, [(1.0, ("core/rules/a.md", 3), ("core/rules/sub/b.md", 4))])

    def test_same_file_pair_is_not_flagged(self):
        self.put("core/rules/a.md", LINE + "\n" + REWORD + "\n")
        self.assertEqual(N.find_pairs(self.root), [])

    def test_skips_full_archive_short_lines_front_matter_and_non_rules(self):
        self.put("core/rules/a.md", LINE + "\n")
        self.put("core/rules/a.full.md", REWORD + "\n")
        self.put("core/rules/archive/old.md", REWORD + "\n")
        self.put("notes/b.md", REWORD + "\n")
        self.put("core/rules/c.md", "---\ndescription: " + REWORD + "\n---\nRead checks in full\n")
        self.assertEqual(N.find_pairs(self.root), [])

    def test_threshold_flag(self):
        self.put("core/rules/a.md", "alpha beta gamma delta epsilon zeta\n")
        self.put("core/rules/b.md", "alpha beta gamma delta epsilon theta\n")  # 5/7 = 0.71
        self.assertEqual(N.find_pairs(self.root), [])
        code, out = self.run_main("--threshold", "0.7")
        self.assertEqual(code, 0)
        self.assertEqual(out, ["0.71  core/rules/a.md:1  core/rules/b.md:1", "1 near-duplicate pairs"])

    def test_exclude_flag(self):
        self.put("core/rules/a.md", LINE + "\n")
        self.put("copy/rules/a.md", LINE + "\n")
        self.assertEqual(len(N.find_pairs(self.root)), 1)
        self.assertEqual(N.find_pairs(self.root, exclude=["copy"]), [])

    def test_prefix_filter_matches_brute_force(self):
        import random
        rng = random.Random(7)
        vocab = [f"w{i}" for i in range(14)]
        for f in range(4):
            lines = [" ".join(rng.sample(vocab, rng.randint(6, 9))) for _ in range(25)]
            self.put(f"core/rules/f{f}.md", "\n".join(lines) + "\n")
        for t in (0.5, 0.6, 0.8):
            fast = {(a, b) for _, a, b in N.find_pairs(self.root, t)}
            entries = []
            for p in N.rules_files(self.root):
                rel = p.relative_to(self.root).as_posix()
                entries += [(rel, n, N.tokens(s)) for n, s in N.file_lines(p)]
            slow = set()
            for i, (ra, na, ta) in enumerate(entries):
                for rb, nb, tb in entries[i + 1:]:
                    if ra != rb and N.jaccard(ta, tb) >= t - 1e-9:
                        slow.add(tuple(sorted([(ra, na), (rb, nb)])))
            self.assertEqual(fast, slow, t)

    def test_exit_zero_with_pairs_and_count_last(self):
        self.put("core/rules/a.md", LINE + "\n")
        self.put("core/rules/b.md", LINE + "\n")
        code, out = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(out[-1], "1 near-duplicate pairs")

    def test_headings_and_date_lists_are_not_rules(self):
        self.put("core/rules/a.md", "## Announcing a doc, project or proposal\n"
                 "Recurred: 2026-10-15, 2026-10-28, 2026-11-01, 2026-11-08\n")
        self.put("core/rules/b.md", "## Announcing a doc, project or proposal\n"
                 "Recurred: 2026-10-15, 2026-10-28, 2026-11-01, 2026-11-11\n")
        self.assertEqual(N.find_pairs(self.root), [])

    def test_recurred_lines_with_notes_are_not_rules(self):
        self.put("core/rules/a.md", "Recurred: 2026-12-10 (corrections job, pick 15 from the monthly run)\n")
        self.put("core/rules/b.md", "Recurred: 2026-12-17 (corrections job, pick 14 from the monthly run)\n")
        self.assertEqual(N.find_pairs(self.root), [])

    def test_usage_errors(self):
        self.assertEqual(self.run_main("--threshold", "2")[0], 2)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(N.main([str(self.root / "missing")]), 2)


if __name__ == "__main__":
    unittest.main()
