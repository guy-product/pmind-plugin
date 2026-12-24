"""Tests for core/scripts/hook-cost.py. Run: python3 -m unittest discover -s core/scripts/tests

Synthetic transcripts in a temp projects folder: the older attachment shapes and the newer
hook_success shape (SessionStart stdout recorded as "content").
"""
import contextlib, importlib.util, io, json, os, pathlib, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("hook_cost", HERE.parent / "hook-cost.py")
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)

START = "BRAIN LOAD: read AGENTS.md first\n"  # 33 chars
OLD_CTX = "rules-loader: two rules apply"      # 29 chars

RECORDS = [
    {"type": "user", "message": {"role": "user", "content": "hi"}},
    # newer shape: SessionStart plain stdout, recorded as hook_success
    {"type": "attachment", "attachment": {
        "type": "hook_success", "hookName": "SessionStart:startup", "hookEvent": "SessionStart",
        "content": START, "stdout": START + "\n", "stderr": "", "exitCode": 0, "hookKinds": ["SettingsHookText"]}},
    # hook_success for a tool event: its stdout never reaches the model
    {"type": "attachment", "attachment": {
        "type": "hook_success", "hookName": "PostToolUse:Write", "hookEvent": "PostToolUse",
        "content": "ok", "stdout": "ok", "exitCode": 0}},
    # hook_success with JSON stdout: counted through its hook_additional_context record instead
    {"type": "attachment", "attachment": {
        "type": "hook_success", "hookName": "UserPromptSubmit", "hookEvent": "UserPromptSubmit",
        "content": '{"hookSpecificOutput": {"additionalContext": "x"}}', "exitCode": 0}},
    # older shapes
    {"type": "attachment", "attachment": {
        "type": "hook_additional_context", "hookName": "UserPromptSubmit", "hookEvent": "UserPromptSubmit",
        "content": [OLD_CTX]}},
    {"type": "attachment", "attachment": {
        "type": "hook_blocking_error", "hookEvent": "PreToolUse", "blockingError": {"blockingError": "GATE: no"}}},
    {"type": "system", "subtype": "stop_hook_summary", "hookAdditionalContext": ["STOP: saved"]},
]


class HookCostTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-hookcost-"))
        proj = self.tmp / "projects" / "C--brain"
        proj.mkdir(parents=True)
        (proj / "s1.jsonl").write_text("\n".join(json.dumps(r) for r in RECORDS) + "\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_csv(self, *extra):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = H.main(["--projects-dir", str(self.tmp / "projects"), "--csv", *extra])
        self.assertEqual(code, 0)
        return buf.getvalue()

    def test_new_hook_success_shape_counts_session_start(self):
        got = list(H.injections(RECORDS[1]))
        self.assertEqual(got, [("SessionStart", START, "context")])

    def test_tool_event_and_json_stdout_are_not_counted(self):
        self.assertEqual(list(H.injections(RECORDS[2])), [])
        self.assertEqual(list(H.injections(RECORDS[3])), [])

    def test_old_shapes_still_read(self):
        self.assertEqual(list(H.injections(RECORDS[4])), [("UserPromptSubmit", OLD_CTX, "context")])
        self.assertEqual(list(H.injections(RECORDS[5])), [("PreToolUse", "GATE: no", "block")])
        self.assertEqual(list(H.injections(RECORDS[6])), [("Stop", "STOP: saved", "context")])

    def test_report_totals_both_shapes(self):
        out = self.run_csv("--by", "event")
        rows = {(r.split(",")[1], r.split(",")[2]): r for r in out.splitlines()[1:]}
        self.assertIn(("SessionStart", "context"), rows)
        self.assertTrue(rows[("SessionStart", "context")].endswith(f",1,{len(START)},{len(START)},{len(START)},1"))
        self.assertIn(("UserPromptSubmit", "context"), rows)
        self.assertIn(("PreToolUse", "block"), rows)
        self.assertNotIn(("PostToolUse", "context"), rows)


class CsvFileTest(HookCostTest):
    def test_claude_config_dir_is_where_the_transcripts_are_read(self):
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.tmp)}), contextlib.redirect_stdout(buf), \
                contextlib.redirect_stderr(buf):
            self.assertEqual(H.main([]), 0, buf.getvalue())
        self.assertIn("1 sessions", buf.getvalue())

    def test_csv_rows_end_once(self):
        r = subprocess.run([sys.executable, str(HERE.parent / "hook-cost.py"), "--projects-dir",
                            str(self.tmp / "projects"), "--csv"], capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(b"\r\r\n", r.stdout)
        self.assertNotIn("\r", self.run_csv())


if __name__ == "__main__":
    unittest.main()
