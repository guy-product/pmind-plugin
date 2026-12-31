"""Tests for core/scripts/deploy.sh. Run: python3 -m unittest discover -s core/scripts/tests"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1]


class DeployTest(unittest.TestCase):
    def test_the_install_record_is_written_with_a_python_new_enough(self):
        # An old python3 first on PATH, as on macOS: it runs, but fails the version test. A good one stands later.
        bash, git = shutil.which("bash"), shutil.which("git")
        if not bash or not git:
            self.skipTest("no bash or git")
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        log = (tmp / "log").as_posix()
        for name, body in (("old", "exit 1"), ("new", "exit 0")):
            (tmp / name).mkdir()
            (tmp / name / "python3").write_bytes(
                f'#!/usr/bin/env bash\ncase "$*" in *version_info*) {body} ;; *install.py*) echo {name} >> "{log}" ;; esac\n'
                .encode())
            (tmp / name / "python3").chmod(0o755)
        clone = tmp / "clone"
        (clone / "brain" / "core" / "scripts").mkdir(parents=True)
        shutil.copy(SCRIPTS / "deploy.sh", clone / "brain" / "core" / "scripts" / "deploy.sh")
        (clone / "brain" / "AGENTS.md").write_text("# Manual\n", encoding="utf-8")
        (clone / "README.md").write_text("# Read me\n", encoding="utf-8")
        dirs = [str(tmp / "old"), str(tmp / "new"), str(pathlib.Path(bash).parent), str(pathlib.Path(git).parent)]
        env = {k: v for k, v in os.environ.items() if k.upper() != "PATH" and not k.startswith(("GIT_", "PMIND_"))}
        env.update(PATH=os.pathsep.join(dirs), GIT_CONFIG_GLOBAL=os.devnull)
        for args in (["init", "-q"], ["config", "user.email", "you@example.com"], ["config", "user.name", "You"],
                     ["config", "core.autocrlf", "false"], ["add", "-A"], ["commit", "-q", "-m", "clone"],
                     ["remote", "add", "origin", "https://example.com/pmind.git"]):
            subprocess.run([git, *args], cwd=clone, check=True, env=env, capture_output=True)
        if subprocess.run([bash, "-c", "command -v py"], capture_output=True, env=env).returncode == 0:
            self.skipTest("a py launcher sits next to bash or git here")
        # As the README's one line runs it: git starts its own bash, from outside the clone.
        r = subprocess.run([git, "-C", str(clone), "-c", "alias.deploy=!bash brain/core/scripts/deploy.sh", "deploy"],
                           cwd=tmp, capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("run the start skill", r.stdout)
        self.assertTrue((clone / "AGENTS.md").is_file())
        self.assertEqual(pathlib.Path(log).read_text("utf-8").split(), ["new"])
        # The public repo is for new versions only: fetched from, never pushed to.
        remotes = subprocess.run([git, "remote", "-v"], cwd=clone, capture_output=True, text=True, env=env).stdout.split("\n")
        self.assertEqual([r.split("\t")[1] for r in remotes if r], ["https://example.com/pmind.git (fetch)", "no-push (push)"])


if __name__ == "__main__":
    unittest.main()
