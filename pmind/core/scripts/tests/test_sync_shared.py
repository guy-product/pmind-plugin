"""Tests for core/scripts/sync_shared.py and core/scripts/new_mod.py.
Run: py -3 core/scripts/tests/test_sync_shared.py   (python3 on Mac and Linux)

Every test works in a temp copy of the engine's core/mods/shared/ and core/mods/_template/, with HOME and
USERPROFILE set to a temp folder. PM_BRAIN_TEST_TMP, when set, is the folder the temp folders go
under, and they are kept (nothing is deleted there); otherwise they go under the system temp
folder and are removed after each test.
"""
import io, json, os, pathlib, shutil, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import new_mod  # noqa: E402
import sync_shared  # noqa: E402

KEEP = os.environ.get("PM_BRAIN_TEST_TMP")


def quiet(fn, *a, **kw):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = fn(*a, **kw)
    return code, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="sync-shared-", dir=KEEP))
        self.root = self.tmp / "engine"
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.env = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}
        os.environ["HOME"] = os.environ["USERPROFILE"] = str(self.home)
        (self.root / "core" / "mods").mkdir(parents=True)
        shutil.copytree(ENGINE / "core" / "mods" / "shared", self.root / "core" / "mods" / "shared",
                        ignore=shutil.ignore_patterns(".claude-plugin"))
        shutil.copytree(ENGINE / "core" / "mods" / "_template", self.root / "core" / "mods" / "_template",
                        ignore=shutil.ignore_patterns("types"))
        (self.root / ".claude-plugin").mkdir()
        (self.root / ".claude-plugin" / "marketplace.json").write_text(
            json.dumps({"name": "engine", "plugins": []}), encoding="utf-8")
        (self.root / "docs").mkdir()
        (self.root / "docs" / "mods.md").write_text(
            "# Mods\n\n## The mods\n\n| Mod | What it does |\n| --- | --- |\n| old | x |\n\n## Next\n", encoding="utf-8")

    def tearDown(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if not KEEP:
            shutil.rmtree(self.tmp, ignore_errors=True)

    def mod(self, name, listed=None, files=None):
        m = self.root / "core" / "mods" / name
        (m / "hooks").mkdir(parents=True)
        (m / "hooks" / "register.ts").write_text("export const register = () => {}\n", encoding="utf-8")
        if listed is not None:
            (m / "hooks" / "shared.list").write_text("# shared files\n" + "".join(f"{n}\n" for n in listed), encoding="utf-8")
        for rel, text in (files or {}).items():
            (m / rel).parent.mkdir(exist_ok=True, parents=True)
            (m / rel).write_text(text, encoding="utf-8")
        return m

    def check(self):
        return quiet(sync_shared.run, self.root, check=True)

    def sync(self, **kw):
        return quiet(sync_shared.run, self.root, **kw)


class SyncShared(Base):
    def test_sync_then_check_passes_clean(self):
        self.mod("a", ["tickets.ts", "correction.ts"])
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("core/mods/a/hooks/shared/tickets.ts: missing", out)
        code, out = self.sync()
        self.assertEqual(code, 0, out)
        got = sorted(p.name for p in (self.root / "core/mods/a/hooks/shared").iterdir())
        # correction.ts imports ./prompt, so the sync copies prompt.ts with it.
        self.assertEqual(got, ["correction.ts", "prompt.ts", "tickets.ts"])
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("0 problems", out)

    def test_check_fails_on_a_planted_diff_and_names_it(self):
        self.mod("a", ["brain-config.ts", "fires.ts"])
        self.assertEqual(self.sync()[0], 0)
        copy = self.root / "core/mods/a/hooks/shared/fires.ts"
        copy.write_bytes(copy.read_bytes() + b"// planted\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("core/mods/a/hooks/shared/fires.ts: differs from core/mods/shared", out)
        self.assertTrue(copy.read_bytes().endswith(b"// planted\n"), "--check must change nothing")
        self.assertEqual(self.sync()[0], 0)
        self.assertEqual(copy.read_bytes(), (self.root / "core/mods/shared/fires.ts").read_bytes())
        self.assertEqual(self.check()[0], 0)

    def test_a_line_ending_change_is_a_diff(self):
        self.mod("a", ["shell.ts"])
        self.sync()
        copy = self.root / "core/mods/a/hooks/shared/shell.ts"
        copy.write_bytes(copy.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.check()[0], 1)

    def test_stale_copy_and_unknown_name(self):
        self.mod("a", ["combine.ts"], {"hooks/shared/python.ts": "old\n"})
        code, out = self.check()
        self.assertIn("core/mods/a/hooks/shared/python.ts: not in shared.list (stale copy)", out)
        code, out = self.sync()
        self.assertFalse((self.root / "core/mods/a/hooks/shared/python.ts").exists())
        self.mod("b", ["nope.ts"])
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("core/mods/b/hooks/shared.list: nope.ts is not in core/mods/shared/", out)

    def test_empty_list_is_fine(self):
        self.mod("display-only", [])
        self.assertEqual(self.check()[0], 0)

    def test_a_mod_with_hooks_and_no_list_fails(self):
        self.mod("unlisted")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("core/mods/unlisted/hooks: no shared.list", out)

    def test_only_one_mod(self):
        self.mod("a", ["tickets.ts"])
        self.mod("b", ["tickets.ts"])
        self.sync(only=["a"])
        self.assertTrue((self.root / "core/mods/a/hooks/shared/tickets.ts").is_file())
        self.assertFalse((self.root / "core/mods/b/hooks/shared").exists())
        self.assertIn("core/mods/zz: no such mod", quiet(sync_shared.run, self.root, check=True, only=["zz"])[1])

    def test_the_engine_itself_is_clean(self):
        code, out = quiet(sync_shared.run, ENGINE, check=True)
        self.assertEqual(code, 0, out)


class NewMod(Base):
    def test_new_mod_copies_syncs_and_lists(self):
        code, out = quiet(new_mod.make, self.root, "word-check", "Denies a Write holding a listed word.")
        self.assertEqual(code, 0, out)
        m = self.root / "core/mods/word-check"
        manifest = json.loads((m / ".claude-plugin/plugin.json").read_text("utf-8"))
        self.assertEqual((manifest["name"], manifest["version"]), ("word-check", "0.1.0"))
        self.assertIn("export const MOD = 'word-check'", (m / "hooks/register.ts").read_text("utf-8"))
        for n in ("brain-config.ts", "fires.ts"):
            self.assertEqual((m / "hooks/shared" / n).read_bytes(), (self.root / "core/mods/shared" / n).read_bytes())
        market = json.loads((self.root / ".claude-plugin/marketplace.json").read_text("utf-8"))
        self.assertEqual(market["plugins"], [{"name": "word-check", "source": "./core/mods/word-check",
                                              "description": "Denies a Write holding a listed word."}])
        self.assertIn("| old | x |\n| [word-check](../core/mods/word-check/README.md) | Denies a Write holding a listed word. |\n\n## Next",
                      (self.root / "docs/mods.md").read_text("utf-8"))
        self.assertFalse((self.root / "core/mods/README.md").exists())
        self.assertEqual(self.check()[0], 0)
        self.assertEqual(quiet(new_mod.make, self.root, "word-check")[0], 1)
        for bad in ("Word", "shared", "_x", "a--b", "-a"):
            self.assertEqual(quiet(new_mod.make, self.root, bad)[0], 1, bad)

    @unittest.skipUnless(shutil.which("claude"), "claude CLI not on PATH")
    def test_new_mod_validates_strict_and_its_tests_pass(self):
        self.assertEqual(quiet(new_mod.make, self.root, "word-check", "Denies a Write holding a listed word.")[0], 0)
        m = self.root / "core/mods/word-check"
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        claude = shutil.which("claude")
        for args in (["plugin", "validate", "--strict", str(m)], ["plugin", "test", str(m)]):
            r = subprocess.run([claude, *args], cwd=self.root, env=env, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            self.assertEqual(r.returncode, 0, f"claude {' '.join(args[:2])}:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")


if __name__ == "__main__":
    unittest.main()
