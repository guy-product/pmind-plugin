"""Tests for correction_pairs.py: correction pairs read from a fixture transcript.
Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import json, sys, tempfile, unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import correction_pairs as P  # noqa: E402

DRAFT = ("Excited to share that our team has shipped a powerful new export feature that empowers every user "
         "to seamlessly move their data. " * 6)


def user(text, ts):
    return {"type": "user", "timestamp": ts, "uuid": ts, "message": {"role": "user", "content": text}}


def assistant(text, files=()):
    content = [{"type": "text", "text": text}]
    for path, body in files:
        content.append({"type": "tool_use", "name": "Write", "input": {"file_path": path, "content": body}})
    return {"type": "assistant", "message": {"role": "assistant", "content": content}}


class PairsTest(unittest.TestCase):
    def session(self, events):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = Path(tmp.name) / "abcdef12-0000.jsonl"
        p.write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
        return p

    def test_writing_correction_pairs_output_redo_and_file(self):
        p = self.session([
            user("write the launch post", "2026-12-10T10:00:00Z"),
            assistant(DRAFT),
            user("too long, and it sounds like AI", "2026-12-10T10:01:00Z"),
            assistant("Shorter now.", files=[("drafts/post.md", "Export shipped. Try it.")]),
            user("good, send me the link", "2026-12-10T10:02:00Z"),
        ])
        pairs, _ = P.session_pairs(p, {})
        self.assertEqual(len(pairs), 1)
        r = pairs[0]
        self.assertEqual(r["area"], "writing")
        self.assertIn("powerful new export", r["output"])
        self.assertEqual(r["correction"], "too long, and it sounds like AI")
        self.assertEqual(r["next_output"], "Shorter now.")
        self.assertEqual(r["next_files"][0]["content"], "Export shipped. Try it.")
        self.assertTrue(r["accepted"])

    def test_pasted_rewrite_is_kept(self):
        mine = ("no, use this: our team shipped the export feature so every user can move their data. "
                "That is the whole post, nothing about empowers or seamlessly, and keep the shipped line short. ") * 2
        p = self.session([user("draft it", "2026-12-10T10:00:00Z"), assistant(DRAFT),
                          user(mine, "2026-12-10T10:01:00Z"), assistant("Done.")])
        pairs, _ = P.session_pairs(p, {})
        self.assertEqual(len(pairs), 1)
        self.assertTrue(pairs[0]["rewrite"].startswith("no, use this"))

    def test_gold_label_overrides_and_plain_ask_is_not_a_pair(self):
        p = self.session([user("draft it", "2026-12-10T10:00:00Z"), assistant(DRAFT),
                          user("can you add the date", "2026-12-10T10:01:00Z"), assistant("Added.")])
        self.assertEqual(P.session_pairs(p, {})[0], [])
        gold = {("abcdef12-0000", "2026-12-10T10:01:00Z"): "correction"}
        pairs, _ = P.session_pairs(p, gold)
        self.assertEqual(len(pairs), 1)
        self.assertTrue(pairs[0]["cue"].startswith("gold"))

    def test_a_refused_write_is_no_file_of_the_assistant(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "own.md").write_text("original text\n", encoding="utf-8")
        (root / "proj").mkdir()
        call = {"type": "assistant", "timestamp": "2026-12-20T10:00:00Z", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Write", "input": {"file_path": str(root / "own.md"), "content": "never written"}}]}}
        said_no = {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "t1", "is_error": True, "content": "declined"}]}}
        f = root / "proj" / "s.jsonl"
        f.write_text("\n".join(json.dumps(e) for e in (call, said_no)), encoding="utf-8")
        self.assertEqual(P.disk_rows([str(root / "proj")], [], [".md"])[0], [])
        self.assertEqual(P.read_turns(f)[0][0]["files"], [])
        f.write_text(json.dumps(call), encoding="utf-8")
        self.assertEqual(len(P.disk_rows([str(root / "proj")], [], [".md"])[0]), 1)

    def test_disk_runs_without_the_optional_exclude_file(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        args = ["disk", "--out", str(root / "o.jsonl"), "--projects", str(root)]
        # the parser's default is this brain's own list, which may exist: point the constant at none
        with mock.patch.object(P, "HERE", root / "core" / "scripts"), \
                mock.patch.object(P, "EXCLUDE", root / "local" / "corrections-exclude.txt", create=True):
            self.assertEqual(P.main(args), 0)
            self.assertEqual(P.main(args + ["--exclude", str(root / "typo.txt")]), 2)

    def test_repo_can_be_repeated_or_listed(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for form in (["--repo", "a", "--repo", "b"], ["--repo", "a", "b"]):
            with mock.patch.object(P.C, "edit_rows", return_value=([], {})) as rows:
                self.assertEqual(P.main(["git", "--out", str(Path(tmp.name) / "g.jsonl"), *form]), 0)
            self.assertEqual([c.args[1].name for c in rows.call_args_list], ["a", "b"])

    def test_skill_sets_area(self):
        self.assertEqual(P.area_of("prep", "no, the questions are wrong", ""), "prep")
        self.assertEqual(P.area_of(None, "the ticket is missing the repro", ""), "tickets")


    def test_disk_finds_owner_hand_edit_and_skips_agent_rewrites(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        draft, kept = root / "draft.md", root / "kept.md"
        draft.write_text("Hello team.\nShort line.\n", encoding="utf-8")       # the owner changed it by hand
        kept.write_text("Final words.\n", encoding="utf-8")                      # same as the assistant's last edit
        proj = root / "proj"
        (proj / "s1" / "subagents").mkdir(parents=True)
        def call(ts, name, inp):
            return {"type": "assistant", "timestamp": ts,
                    "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}
        (proj / "s1.jsonl").write_text("\n".join(json.dumps(e) for e in [
            call("2026-12-01T10:00:00Z", "Write", {"file_path": str(draft), "content": "Hello team.\nA very long line that leverages synergy.\n"}),
            call("2026-12-01T10:01:00Z", "Write", {"file_path": str(kept), "content": "First words.\n"}),
        ]), encoding="utf-8")
        # a subagent's later edit of kept.md is the assistant's, not the owner's
        (proj / "s1" / "subagents" / "agent-1.jsonl").write_text(json.dumps(
            call("2026-12-01T10:02:00Z", "Edit", {"file_path": str(kept), "old_string": "First", "new_string": "Final"})), encoding="utf-8")
        rows, stats = P.disk_rows([str(proj)], [], [".md"])
        self.assertEqual([Path(r["path"]).name for r in rows], ["draft.md"])
        self.assertIn("leverages synergy", rows[0]["removed"])
        self.assertEqual(rows[0]["added"], "Short line.")
        self.assertEqual(stats["same"], 1)


if __name__ == "__main__":
    unittest.main()
