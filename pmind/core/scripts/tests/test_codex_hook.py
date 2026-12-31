"""Tests for .codex/hooks.json, the Codex startup load. Run: python3 -m unittest discover -s core/scripts/tests"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]


class CodexHookTest(unittest.TestCase):
    def test_the_command_runs_the_startup_hook_from_a_subfolder(self):
        if not shutil.which("git") or not shutil.which("bash"):
            self.skipTest("no bash or git")
        group = json.loads((ROOT / ".codex" / "hooks.json").read_text("utf-8"))["hooks"]["SessionStart"][0]
        self.assertEqual(group["matcher"], "startup|clear|compact")  # as in .claude/settings.json
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q", str(tmp)], check=True, env=env)
        hook = tmp / ".claude" / "hooks" / "startup.sh"
        hook.parent.mkdir(parents=True)
        hook.write_bytes(b"echo loaded; cat\n")
        (tmp / "knowledge").mkdir()
        # shell=True is what Codex uses by default: cmd.exe on Windows, sh elsewhere.
        r = subprocess.run(group["hooks"][0]["command"], shell=True, cwd=tmp / "knowledge", env=env,
                           input='{"source":"startup"}', capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stdout.split("\n")), (0, ["loaded", '{"source":"startup"}']), r.stderr)


if __name__ == "__main__":
    unittest.main()
