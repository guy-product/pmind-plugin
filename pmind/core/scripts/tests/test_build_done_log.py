"""Tests for core/scripts/build-done-log.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, datetime as dt, importlib.util, io, os, subprocess, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(HERE))
from _fixture import HERE as _  # noqa: E402  clears the user's git settings
_spec = importlib.util.spec_from_file_location("build_done_log", HERE.parent / "build-done-log.py")
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)

ME = "Owner Name"


def git(repo: Path, *args: str, date: str | None = None, author: str = ME) -> None:
    env = dict(os.environ, GIT_AUTHOR_NAME=author, GIT_AUTHOR_EMAIL="a@example.com",
               GIT_COMMITTER_NAME=author, GIT_COMMITTER_EMAIL="a@example.com")
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"{date}T12:00:00"
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


def make_repo(path: Path, commits: list[tuple[str, str]], author: str = ME) -> Path:
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.name", ME)
    git(path, "config", "user.email", "a@example.com")
    for i, (date, subject) in enumerate(commits):
        (path / f"f{i}.txt").write_text(subject, encoding="utf-8")
        git(path, "add", f"f{i}.txt")
        git(path, "commit", "-q", "-m", subject, "-m", "Body line secret@example.com", date=date, author=author)
    return path


class DoneLogTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self._tmp.name)
        tools = self.root / "tools"
        make_repo(tools / "alpha", [
            ("2026-11-29", "Alpha: first feature"),
            ("2026-12-02", "Alpha: second | piped, mail me at x@example.com"),
            ("2026-12-04", "Alpha: friday work"),
            ("2026-12-05", "Alpha: saturday work"),
            ("2026-12-06", "Alpha: after the week"),
            ("2026-11-27", "Alpha: before the week"),
        ])
        make_repo(tools / "beta", [("2026-12-01", "Done log: 2026-11-22 to 2026-11-26"),
                                   ("2026-12-01", "Archive pass 3"),
                                   ("2026-12-01", "Brain audit 2026-12-01: roll-up"),
                                   ("2026-12-01", "Beta: real work")])
        (tools / "not-a-repo").mkdir()
        make_repo(self.root / "clones" / "theirs", [("2026-12-01", "Someone else's commit")], author="Stranger")
        make_repo(self.root / "secret", [("2026-12-01", "Private work")])
        self.brain = make_repo(self.root / "brain", [("2026-12-03", "Brain: rule fix")])
        (self.brain / "local").mkdir()
        (self.brain / "local" / "folders.md").write_text(
            "# Local folders\n\n"
            f"- tools: {tools} | the tools\n"
            f"- clones: {self.root / 'clones'} | competitor clones\n"
            f"- missing: {self.root / 'nope'} | gone\n"
            f"- side-brain: {self.root / 'secret'} | private, keep out of the log\n",
            encoding="utf-8")
        (self.brain / "personal").mkdir()
        (self.brain / "personal" / "PERSONAL.md").write_text(
            "# Personal config\n\n## Cadence settings\n\n- Work week: Sunday to Thursday\n"
            "<!-- comment -->\n- Done log skip word: keep out of the log\n"
            "\n## Commits\n\n- Automatic commit subjects: `^Archive`, `^Brain audit`\n", encoding="utf-8")
        self.log = self.brain / "knowledge" / "org" / "done-log.md"
        self.log.parent.mkdir(parents=True)
        self.log.write_text("# Done log\n\nIntro line.\n\n| Date | Outcome | Type | State | Evidence |\n"
                            "| --- | --- | --- | --- | --- |\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def run_main(self, *args: str) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = B.main(["--brain", str(self.brain), "--today", "2026-12-06", *args])
        self.assertEqual(rc, 0)
        return out.getvalue()

    def test_last_full_week_starts_on_the_work_week_first_day(self):
        # Sunday start: built on Sunday for the week just ended; any other day still means the last full week.
        sun = 6
        self.assertEqual(B.last_full_week(dt.date(2026, 12, 6), sun), (dt.date(2026, 11, 29), dt.date(2026, 12, 5)))
        self.assertEqual(B.last_full_week(dt.date(2026, 12, 5), sun), (dt.date(2026, 11, 22), dt.date(2026, 11, 28)))
        self.assertEqual(B.last_full_week(dt.date(2026, 12, 12), sun), (dt.date(2026, 11, 29), dt.date(2026, 12, 5)))
        self.assertEqual(B.last_full_week(dt.date(2026, 12, 13), sun), (dt.date(2026, 12, 6), dt.date(2026, 12, 12)))
        # Monday start, the default.
        self.assertEqual(B.last_full_week(dt.date(2026, 12, 7)), (dt.date(2026, 11, 30), dt.date(2026, 12, 6)))
        self.assertEqual(B.last_full_week(dt.date(2026, 12, 6)), (dt.date(2026, 11, 23), dt.date(2026, 11, 29)))

    def test_personal_noise_reads_the_row_and_skips_a_placeholder(self):
        self.assertEqual(B.personal_noise(self.brain), ["^Archive", "^Brain audit"])
        (self.brain / "personal" / "PERSONAL.md").write_text(
            "- Automatic commit subjects: <`^regex`, `^regex` / none>\n", encoding="utf-8")
        self.assertEqual(B.personal_noise(self.brain), [], "the template placeholder filters nothing")
        (self.brain / "personal" / "PERSONAL.md").write_text("- Automatic commit subjects: none\n", encoding="utf-8")
        self.assertEqual(B.personal_noise(self.brain), [])

    def test_week_start_reads_personal_work_week(self):
        self.assertEqual(B.week_start(self.brain), 6)
        (self.brain / "personal" / "PERSONAL.md").write_text("- Work week: Monday to Friday\n", encoding="utf-8")
        self.assertEqual(B.week_start(self.brain), 0)
        (self.brain / "personal" / "PERSONAL.md").unlink()
        self.assertEqual(B.week_start(self.brain), 0)

    def test_person_layer_wins_over_personal(self):
        (self.brain / "person").mkdir()
        (self.brain / "person" / "PERSONAL.md").write_text("- Work week: Tuesday to Saturday\n", encoding="utf-8")
        self.assertEqual(B.week_start(self.brain), 1, "person/ is the layer when it exists, as in make_config")
        B.PERSON = "personal"
        try:
            self.assertEqual(B.week_start(self.brain), 6, "--person names the layer")
        finally:
            B.PERSON = None

    def test_relative_since(self):
        self.assertEqual(B.parse_day("7d", dt.date(2026, 12, 6)), dt.date(2026, 11, 29))

    def test_repos_from_folders_skips_the_skip_word_missing_and_files(self):
        folders = self.brain / "local" / "folders.md"
        names = [p.name for p in B.repos_from_folders(folders, "keep out of the log")]
        self.assertEqual(names, ["alpha", "beta", "theirs"])
        names = [p.name for p in B.repos_from_folders(folders)]
        self.assertEqual(names, ["alpha", "beta", "theirs", "secret"])

    def test_dry_run_writes_nothing_and_filters(self):
        before = self.log.read_text(encoding="utf-8")
        out = self.run_main("--dry-run")
        self.assertEqual(self.log.read_text(encoding="utf-8"), before)
        self.assertIn("## Week 2026-11-29 to 2026-12-05", out)
        self.assertIn("### alpha", out)
        self.assertIn("Alpha: first feature", out)
        self.assertIn("Alpha: second \\| piped, mail me at <email>", out)
        self.assertIn("Beta: real work", out)
        self.assertIn("Alpha: friday work", out)
        self.assertIn("Alpha: saturday work", out)
        self.assertIn("Brain: rule fix", out)
        for gone in ("after the week", "before the week", "Done log:", "Archive pass", "Brain audit",
                     "Someone else", "Private work", "secret@example.com", "x@example.com", "Body line"):
            self.assertNotIn(gone, out)
        self.assertLess(out.index("### alpha"), out.index("### brain"))

    def test_repo_own_identity_counts(self):
        other = make_repo(self.root / "tools" / "gamma", [("2026-12-02", "Gamma: signed as my other account")],
                          author="Other Me")
        git(other, "config", "user.name", "Other Me")
        out = self.run_main("--dry-run")
        self.assertIn("Gamma: signed as my other account", out)
        self.assertNotIn("Someone else", out)

    def test_a_colleague_whose_name_holds_the_owners_is_left_out(self):
        make_repo(self.root / "tools" / "delta", [("2026-12-02", "Delta: her work")], author=ME + "son")
        self.assertNotIn("Delta: her work", self.run_main("--dry-run"))
        self.assertIn("Delta: her work", self.run_main("--dry-run", "--author", ME + "son"))

    def test_any_author_keeps_others(self):
        self.assertIn("Someone else", self.run_main("--dry-run", "--any-author"))

    def test_write_is_idempotent_and_orders_weeks(self):
        self.run_main()
        first = self.log.read_text(encoding="utf-8")
        self.run_main()
        self.assertEqual(self.log.read_text(encoding="utf-8"), first)
        self.assertEqual(first.count("## Week 2026-11-29 to 2026-12-05"), 1)
        self.assertIn("Intro line.", first)
        self.assertNotIn("| Date | Outcome | Type | State | Evidence |\n| --- | --- | --- | --- | --- |\n\n## Week", first)
        self.run_main("--since", "2026-11-22", "--until", "2026-11-28")
        text = self.log.read_text(encoding="utf-8")
        self.assertLess(text.index("## Week 2026-11-29"), text.index("## Week 2026-11-22"))
        self.assertIn("Alpha: before the week", text)
        # A new commit in the same week replaces the section, never adds a second one.
        (self.brain / "late.txt").write_text("x", encoding="utf-8")
        git(self.brain, "add", "late.txt")
        git(self.brain, "commit", "-q", "-m", "Brain: late fix", date="2026-12-02")
        self.run_main()
        text = self.log.read_text(encoding="utf-8")
        self.assertEqual(text.count("## Week 2026-11-29 to 2026-12-05"), 1)
        self.assertIn("Brain: late fix", text)

    def test_a_stash_is_not_done_work(self):
        alpha = self.root / "tools" / "alpha"
        (alpha / "f0.txt").write_text("half done", encoding="utf-8")
        (alpha / "new.txt").write_text("untracked", encoding="utf-8")
        git(alpha, "stash", "-u", date="2026-12-03")
        out = self.run_main("--dry-run")
        self.assertIn("Alpha: first feature", out)
        self.assertNotIn("index on", out)
        self.assertNotIn("untracked files on", out)

    def test_the_owners_own_section_after_a_week_is_kept(self):
        self.run_main()
        self.run_main("--since", "2026-11-22", "--until", "2026-11-28")
        text = self.log.read_text(encoding="utf-8").replace("## Week 2026-11-22", "## My notes\n\nkeep me\n\n## Week 2026-11-22")
        self.log.write_text(text, encoding="utf-8")
        self.run_main()
        self.assertEqual(self.log.read_text(encoding="utf-8"), text)

    def test_commit_in_two_repos_counts_once(self):
        # The brain pulls a tool repo: the same commit lives in both; it counts under the tool.
        # folders.md lists the brain first: it still goes last, so the tool keeps its commit.
        git(self.brain, "fetch", "-q", str(self.root / "tools" / "beta"), "main:refs/remotes/beta/main")
        f = self.brain / "local" / "folders.md"
        f.write_text(f"- self: {self.brain} | the brain\n" + f.read_text(encoding="utf-8"), encoding="utf-8")
        out = self.run_main("--dry-run")
        self.assertIn("Repos: alpha, beta, theirs, brain", out)
        self.assertEqual(out.count("Beta: real work"), 1)
        self.assertIn("beta@", out)


if __name__ == "__main__":
    unittest.main()
