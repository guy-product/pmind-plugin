"""Tests for corrections.py edits: the owner's edits of the assistant's files, read from a fixture git repo.
Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _fixture import HERE as _  # noqa: E402  clears the user's git settings
sys.path.insert(0, str(HERE.parent))

import corrections as C  # noqa: E402

TRAILER = "\n\nCo-Authored-By: Claude Opus <noreply@anthropic.com>"


@unittest.skipUnless(shutil.which("git"), "git not installed")
class EditsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.brain = Path(self.tmp.name) / "brain"
        self.brain.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Owner")
        self.git("config", "user.email", "owner@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.autocrlf", "false")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, date=None):
        env = dict(os.environ)
        if date:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"{date}T12:00:00+00:00"
        subprocess.run(["git", "-C", str(self.brain), *args], check=True, capture_output=True, env=env)

    def commit(self, date, msg, files=None, delete=(), assistant=False):
        for rel, body in (files or {}).items():
            p = self.brain / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))
            self.git("add", "--", rel)
        for rel in delete:
            self.git("rm", "-q", "--", rel)
        self.git("commit", "-q", "-m", msg + (TRAILER if assistant else ""), date=date)

    def rows(self, since="2026-12-01", **kw):
        return C.edit_rows(since, self.brain, **kw)

    def test_owner_change_of_an_assistant_file_is_an_edit_record(self):
        self.commit("2026-12-02", "Draft the plan", {"drafts/plan.md": "# Plan\n\nWe will ship in Q1 with a big launch.\nKeep this line.\n"}, assistant=True)
        self.commit("2026-12-05", "tone down the plan", {"drafts/plan.md": "# Plan\n\nWe will ship in Q1.\nKeep this line.\n"})
        rows, stats = self.rows()
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r["kind"], "edit")
        self.assertEqual((r["file"], r["date"], r["assistant_date"], r["owner_date"], r["days"]),
                         ("drafts/plan.md", "2026-12-05", "2026-12-02", "2026-12-05", 3))
        self.assertEqual(r["before"], "We will ship in Q1 with a big launch.")
        self.assertEqual(r["after"], "We will ship in Q1.")
        self.assertEqual(r["subject"], "tone down the plan")
        self.assertEqual(r["hunks"], 1)
        self.assertEqual(stats["owner_commits"], 1)

    def test_neutral_trailer_and_note_mark_the_assistant(self):
        # Claude Code's attribution setting off: no Co-Authored-By line (2026-12-29)
        self.commit("2026-12-02", "a", {"a.md": "one\n"}, assistant=True)
        self.commit("2026-12-03", "a again\n\nAssistant: yes", {"a.md": "two\n"})
        self.commit("2026-12-04", "a by note", {"a.md": "three\n"})
        self.assertEqual(len(self.rows()[0]), 1)       # no mark yet: reads as the owner's
        self.git("notes", "add", "-m", "Assistant: yes", "HEAD")
        rows, stats = self.rows()
        self.assertEqual((rows, stats["owner_commits"]), ([], 0))
        self.commit("2026-12-05", "Assistant: yes or no wording", {"a.md": "four\n"})
        self.assertEqual([r["after"] for r in self.rows()[0]], ["four"])      # the owner's own, after a marked one

    def test_assistant_changes_and_late_owner_changes_are_not_edits(self):
        self.commit("2026-12-01", "a", {"a.md": "one\n"}, assistant=True)
        self.commit("2026-12-02", "a again", {"a.md": "two\n"}, assistant=True)     # the assistant's own change
        self.commit("2026-12-20", "owner, late", {"a.md": "three\n"})                # 18 days after: past the window
        rows, _ = self.rows()
        self.assertEqual(rows, [])
        self.assertEqual(len(self.rows(window=30)[0]), 1)

    def test_owner_file_and_old_commits_are_not_edits(self):
        self.commit("2026-11-01", "a", {"a.md": "one\n"}, assistant=True)
        self.commit("2026-11-03", "owner before the date", {"a.md": "two\n"})
        self.commit("2026-12-02", "owner writes his own", {"mine.md": "x\n"})
        self.commit("2026-12-03", "owner edits his own", {"mine.md": "y\n"})
        self.assertEqual(self.rows()[0], [])

    def test_generated_binary_deleted_and_whitespace_are_skipped_and_counted(self):
        self.commit("2026-12-02", "assistant writes", {
            "logs/jobs.jsonl": '{"a": 1}\n', "core/skills/stress/runs.md": "| run |\n", "knowledge/org/scores.md": "x\n",
            "pic.png": b"\x89PNG\x00\x01", "blob.dat": b"\x00\x01\x02", "drafts/gone.md": "draft\n", "drafts/ws.md": "a b\n"},
            assistant=True)
        self.commit("2026-12-03", "owner", {
            "logs/jobs.jsonl": '{"a": 2}\n', "core/skills/stress/runs.md": "| run 2 |\n", "knowledge/org/scores.md": "y\n",
            "pic.png": b"\x89PNG\x00\x02", "blob.dat": b"\x00\x01\x03", "drafts/ws.md": "a  b \n"}, delete=["drafts/gone.md"])
        rows, stats = self.rows()
        self.assertEqual(rows, [])
        self.assertEqual((stats["skipped_generated"], stats["skipped_binary"], stats["skipped_deleted"], stats["skipped_whitespace"]),
                         (4, 1, 1, 1))

    def test_owner_rename_with_a_change_keeps_the_new_path(self):
        body = "".join(f"line {i} of the draft\n" for i in range(20))
        self.commit("2026-12-02", "draft", {"drafts/old.md": body}, assistant=True)
        self.git("mv", "drafts/old.md", "drafts/new.md")
        self.commit("2026-12-04", "rename and fix", {"drafts/new.md": body.replace("line 3 of", "line three of")})
        rows, _ = self.rows()
        self.assertEqual([(r["file"], r["before"], r["after"]) for r in rows],
                         [("drafts/new.md", "line 3 of the draft", "line three of the draft")])

    def test_a_name_past_ascii_is_read(self):
        self.commit("2026-12-02", "d", {"drafts/caf\u00e9.md": "a\n"}, assistant=True)
        self.commit("2026-12-03", "o", {"drafts/caf\u00e9.md": "b\n"})
        self.assertEqual([(r["file"], r["before"], r["after"]) for r in self.rows()[0]], [("drafts/caf\u00e9.md", "a", "b")])

    def test_lines_that_open_with_dashes_or_pluses_are_kept(self):
        self.commit("2026-12-02", "d", {"d.md": "title\n---\nline one\n-- signed\n"}, assistant=True)
        self.commit("2026-12-03", "o", {"d.md": "title\nline one changed\n++ more\n"})
        r = self.rows()[0][0]
        self.assertEqual((r["before"], r["after"]), ("---\nline one\n-- signed", "line one changed\n++ more"))

    def test_the_window_reaches_back_before_since(self):
        self.commit("2026-11-20", "d", {"d.md": "nine\n"}, assistant=True)
        self.commit("2026-12-12", "o", {"d.md": "three\n"})
        self.assertEqual([r["days"] for r in self.rows("2026-12-12", window=30)[0]], [22])
        self.assertEqual(self.rows("2026-12-12")[0], [])

    def test_a_moved_line_break_is_whitespace(self):
        self.commit("2026-12-02", "d", {"d.md": "a b c d\n"}, assistant=True)
        self.commit("2026-12-03", "o", {"d.md": "a b\nc d\n"})
        rows, stats = self.rows()
        self.assertEqual((rows, stats["skipped_whitespace"]), ([], 1))

    def test_excerpts_are_cut(self):
        self.commit("2026-12-02", "d", {"d.md": "x" * 2000 + "\n"}, assistant=True)
        self.commit("2026-12-03", "o", {"d.md": "y" * 2000 + "\n"})
        r = self.rows()[0][0]
        self.assertEqual(len(r["before"]), C.EDIT_EXCERPT)
        self.assertTrue(r["after"].endswith("..."))

    def test_a_folder_inside_another_repo_or_no_repo_gives_none(self):
        self.commit("2026-12-02", "d", {"sub/d.md": "a\n"}, assistant=True)
        self.commit("2026-12-03", "o", {"sub/d.md": "b\n"})
        self.assertEqual(C.edit_rows("2026-12-01", self.brain / "sub")[0], [])
        bare = Path(self.tmp.name) / "plain"
        bare.mkdir()
        self.assertEqual(C.edit_rows("2026-12-01", bare)[0], [])

    def run_main(self, *argv):
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            code = C.main(list(argv))
        return code, buf.getvalue(), err.getvalue()

    def test_edits_command_and_export_carry_the_edit_lines(self):
        self.commit("2026-12-02", "d", {"d.md": "a\n"}, assistant=True)
        self.commit("2026-12-03", "o", {"d.md": "b\n"})
        code, out, err = self.run_main("edits", "--since", "2026-12-01", "--brain", str(self.brain))
        self.assertEqual(code, 0)
        self.assertEqual([json.loads(ln)["kind"] for ln in out.splitlines()], ["edit"])
        self.assertIn("'edits': 1", err)
        proj = Path(self.tmp.name) / "proj"
        proj.mkdir()
        dest = Path(self.tmp.name) / "export.jsonl"
        code, _, err = self.run_main("export", "--since", "2026-12-01", "--projects", str(proj), "--brain", str(self.brain), "--out", str(dest))
        self.assertEqual(code, 0)
        rows = [json.loads(ln) for ln in dest.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(r["kind"], r["file"]) for r in rows], [("edit", "d.md")])
        self.assertIn("'edits': 1", err)

    def test_job_prompt_labels_edit_lines(self):
        body = (HERE.parent / "jobs" / "prompts" / "corrections.md").read_text(encoding="utf-8")
        self.assertIn("STEP 1B: EDITS", body)
        self.assertIn('"kind": "edit"', body)
        self.assertIn('before: "<line>" / after: "<line>"', body)
        self.assertIn("assistant commit", body)


if __name__ == "__main__":
    unittest.main()
