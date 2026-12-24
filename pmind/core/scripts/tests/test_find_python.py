"""start.sh and selftest.sh pass over a Python that is too old. Run: python3 -m unittest discover -s core/scripts/tests"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1]


class FindPython(unittest.TestCase):
    def ran(self, script, names):
        """The stand-in Pythons that `script` ran, with a folder per name in `names` on PATH, in that order."""
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        log = tmp / "log"
        log.touch()
        for name in names:
            (tmp / name).mkdir()
            code = 1 if name == "old" else 0
            (tmp / name / "python3").write_bytes(
                (f'#!/usr/bin/env bash\ncase "$*" in *"(3, 9)"*) exit {code} ;; *version_info*) exit 0 ;; esac\n'
                 f'echo {name} >> "{log.as_posix()}"\n').encode())
            (tmp / name / "python3").chmod(0o755)
        folder = tmp / "brain" / "core" / "scripts"
        folder.mkdir(parents=True)
        shutil.copy(SCRIPTS / script, folder / script)
        env = {k: v for k, v in os.environ.items() if k.upper() != "PATH"}
        env["PATH"] = os.pathsep.join([*(str(tmp / n) for n in names), str(pathlib.Path(bash).parent)])
        if subprocess.run([bash, "-c", "command -v py || command -v python"], capture_output=True, env=env).returncode == 0:
            self.skipTest("a real Python sits next to bash here")
        r = subprocess.run([bash, str(folder / script)], capture_output=True, text=True, env=env, timeout=60)
        return set(log.read_text("utf-8").split()), r

    def test_an_old_python_first_on_path_is_passed_over(self):
        for script in ("start.sh", "selftest.sh"):
            with self.subTest(script):
                self.assertEqual(self.ran(script, ["old", "new"])[0], {"new"})

    def test_only_an_old_python_is_an_error_that_says_so(self):
        for script in ("start.sh", "selftest.sh"):
            with self.subTest(script):
                used, r = self.ran(script, ["old"])
                self.assertEqual((used, r.returncode), (set(), 1))
                self.assertIn("3.9 or later", r.stderr)


if __name__ == "__main__":
    unittest.main()
