"""Tests for core/scripts/code_changes.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

import code_changes as C  # noqa: E402
from _fixture import rmtree  # noqa: E402  (also turns this user's git settings off)


class CodeChangesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(rmtree, self.tmp)
        self.repo = self.tmp / "app"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.first = self.commit("2026-03-01", "Start", {"export.py": "def export():\n    return csv\n",
                                                         "old.py": "OLD = 1\n"})

    def git(self, *args, day="2026-03-01"):
        env = {**os.environ, "GIT_AUTHOR_NAME": "Dana Roe", "GIT_AUTHOR_EMAIL": "d@example.com",
               "GIT_COMMITTER_NAME": "Dana Roe", "GIT_COMMITTER_EMAIL": "d@example.com",
               "GIT_AUTHOR_DATE": f"{day}T12:00:00", "GIT_COMMITTER_DATE": f"{day}T12:00:00"}
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True, env=env,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, day, subject, files):
        for name, body in files.items():
            p = self.repo / name
            if body is None:
                p.unlink()
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(body.encode("utf-8"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", subject, day=day)
        return self.git("rev-parse", "HEAD")

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = C.main([*args, "--repo", str(self.repo)])
        return code, out.getvalue(), err.getvalue()

    def log(self, *args):
        code, out, err = self.run_cli("log", "--json", *args)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def check(self, *tags):
        m = self.tmp / "map.md"
        m.write_text("# Product map\n\n" + "\n".join(f"- a line [src: code, {t}]" for t in tags), encoding="utf-8")
        code, out, _ = self.run_cli("check", str(m), "--json")
        return code, json.loads(out)["tags"]

    def test_window_holds_whole_days_both_ends(self):
        self.commit("2026-03-02", "Two", {"a.py": "a\n"})
        self.commit("2026-03-03", "Three", {"b.py": "b\n"})
        self.commit("2026-03-04", "Four", {"c.py": "c\n"})
        res = self.log("--since", "2026-03-02", "--until", "2026-03-03")
        self.assertEqual([m["subject"] for m in res["merges"]], ["Two", "Three"])
        self.assertEqual({f["path"] for f in res["net"]}, {"a.py", "b.py"})

    def test_added_then_removed_is_not_in_net(self):
        self.commit("2026-03-02", "Add share", {"share.py": "x\n"})
        self.commit("2026-03-03", 'Revert "Add share"', {"share.py": None})
        res = self.log("--since", "2026-03-02")
        self.assertEqual(len(res["merges"]), 2)
        self.assertEqual(res["net"], [])

    def test_a_merged_branch_is_one_entry_with_its_files(self):
        self.git("checkout", "-q", "-b", "feat")
        self.commit("2026-03-02", "wip 1", {"x.py": "1\n"})
        self.commit("2026-03-02", "wip 2", {"y.py": "2\n"})
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "Merge feat", "feat", day="2026-03-05")
        res = self.log("--since", "2026-03-05")
        self.assertEqual([m["subject"] for m in res["merges"]], ["Merge feat"])
        self.assertEqual({f["path"] for f in res["merges"][0]["files"]}, {"x.py", "y.py"})

    def test_from_continues_after_the_last_commit(self):
        two = self.commit("2026-03-02", "Two", {"a.py": "a\n"})
        self.commit("2026-03-02", "Two again", {"b.py": "b\n"})
        self.assertEqual([m["subject"] for m in self.log("--from", two)["merges"]], ["Two again"])

    def test_first_commit_and_empty_window(self):
        res = self.log("--since", "2026-03-01")
        self.assertIsNone(res["base"])
        self.assertEqual(len(res["net"]), 2)
        self.assertEqual(self.log("--since", "2026-04-01")["merges"], [])

    def test_author_is_never_printed(self):
        for extra in ((), ("--json",)):
            self.assertNotIn("Dana", self.run_cli("log", "--since", "2026-03-01", *extra)[1])

    def test_check_states(self):
        c = self.first[:8]
        self.commit("2026-03-02", "Move", {"export.py": "import csv\n\ndef export():\n    return xlsx\n", "old.py": None,
                                           "new.py": "n\n"})
        code, tags = self.check(f"export.py:1, {c}", f"export.py:2, {c}", f"old.py:1, {c}")
        self.assertEqual([t["state"] for t in tags], ["touched", "changed", "gone"])
        self.assertEqual((code, tags[0]["now"]), (0, 3))

    def test_check_same_and_range(self):
        code, tags = self.check(f"export.py:1-2, {self.first[:8]}")
        self.assertEqual((code, tags[0]["state"]), (0, "same"))

    def test_check_bad_tags_fail(self):
        c = self.first[:8]
        code, tags = self.check(f"export.py:99, {c}", f"nope.py:1, {c}", "export.py:1, deadbeef")
        self.assertEqual((code, {t["state"] for t in tags}), (1, {"bad"}))

    def test_cannot_run(self):
        self.assertEqual(self.run_cli("log")[0], 2)
        self.assertEqual(self.run_cli("log", "--since", "yesterday")[0], 2)
        self.assertEqual(self.run_cli("log", "--from=--output=x")[0], 2)
        self.assertEqual(self.run_cli("log", "--since", "2026-03-01", "--branch", "nope")[0], 2)
        self.assertEqual(self.run_cli("check", str(self.tmp / "none.md"))[0], 2)

    def test_reads_the_remote_branch_not_the_checkout(self):
        clone = self.tmp / "clone"
        subprocess.run(["git", "clone", "-q", str(self.repo), str(clone)], check=True, capture_output=True)
        self.commit("2026-03-02", "Remote work", {"r.py": "r\n"})
        self.repo = clone
        self.assertEqual(self.log("--since", "2026-03-02")["merges"], [])
        self.assertEqual([m["subject"] for m in self.log("--since", "2026-03-02", "--fetch")["merges"]], ["Remote work"])


if __name__ == "__main__":
    unittest.main()
