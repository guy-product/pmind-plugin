"""Tests for core/scripts/gates.py. Run: py -3 -m unittest core/scripts/tests/test_gates.py

Every test runs under a temp HOME with a temp brain config; never on the real home or a real brain.
"""
import datetime, json, os, pathlib, shutil, subprocess, sys, tempfile, unittest

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent
GATES = SCRIPTS / "gates.py"
ENGINE = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "tests"))
import gates  # noqa: E402
import make_config  # noqa: E402
from _fixture import template  # noqa: E402

ORDER = ["send-door", "tool-writes", "publish-checks", "reply-checks", "rule-locks",
         "hard-blocks", "brain-guard", "build-gate", "save-check"]

CONFIG = {
    "brainRoot": ".",
    "owner": {"name": "Pat"},
    "chat": {"connectorPrefix": "mcp__chat__", "sendTools": ["mcp__chat__send_message"]},
    "ticketTool": {"connectorPrefix": "mcp__tickets__", "bulletMarker": "-"},
    "writeGates": {"ask": ["mcp__sheets__"], "deny": ["mcp__chat__"]},
    "locks": [
        {"id": "pdf-write", "tool": "^Write$", "answer": "ask", "rule": "r.md § A", "quote": "a"},
        {"id": "strategy-edit", "tool": "^Edit$", "answer": "ask", "rule": "r.md § B", "quote": "b", "code": True},
        {"id": "eng-gh", "bash": "gh ", "answer": "deny", "rule": "r.md § C", "quote": "c", "code": True},
        {"id": "mod-remove", "bash": "plugin", "answer": "ask", "rule": "r.md § D", "quote": "d", "code": True},
    ],
    "gate": {"sendTools": ["mcp__mail__send"], "strategyFiles": ["knowledge/strategy.md"]},
    "overrides": {"gate": {"sendTools": ["mcp__mail__send"]}},
}
CHECKS = {"version": 1, "generatedBy": "core/scripts/checks/export.py", "checks": [
    {"id": "em-dash", "tiers": {"reply": "block", "send": "block"}},
    {"id": "meta-scan", "tiers": {"send": "block"}},
    {"id": "placeholder", "tiers": {"send": "block"}},
]}


class GatesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-gates-"))
        self.home = self.tmp / "home"
        self.brain = self.tmp / "brain"
        self.brain.mkdir()
        self.config = self.brain / "brain.config.json"
        gates.write_json(self.config, CONFIG)
        gates.write_json(self.brain / "checks.json", CHECKS, indent=1)
        self.pointer = self.home / ".claude" / "pm-brain.json"
        gates.write_json(self.pointer, {"brainConfig": self.config.as_posix(), "other": {"keep": [1, 2]}})
        self.env = {k: v for k, v in os.environ.items() if k not in ("PM_BRAIN_CONFIG", "PM_BRAIN_MARKETPLACE", "PM_BRAIN_GATES")}
        self.env.update({"PM_BRAIN_HOME": str(self.home), "HOME": str(self.home)})
        self.saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.env)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_gates(self, *args, env=None):
        r = subprocess.run([sys.executable, str(GATES), *args], capture_output=True, text=True, env={**self.env, **(env or {})})
        return r.returncode, r.stdout, r.stderr

    def read(self, path):
        return json.loads(path.read_text("utf-8"))

    # ---------- the list ----------

    def test_list_holds_the_nine_gates_in_order(self):
        data = json.loads((ENGINE / "core" / "installer" / "gates.json").read_text("utf-8"))
        self.assertEqual([g["id"] for g in data["gates"]], ORDER)
        for g in data["gates"]:
            for k in ("name", "stops", "example"):
                self.assertTrue(g[k].strip(), (g["id"], k))
            self.assertNotIn("\u2014", json.dumps(g, ensure_ascii=False))
        self.assertEqual(len(gates.load_gates()), 9)

    def test_mod_switches_name_mods_that_exist(self):
        for g in gates.load_gates():
            if "mod" in g["switch"]:
                self.assertTrue((ENGINE / "core" / "mods" / g["switch"]["mod"] / ".claude-plugin" / "plugin.json").is_file(), g["id"])

    def test_list_shows_states(self):
        self.run_gates("set", "tool-writes", "later")
        code, out, _ = self.run_gates("list", "--json")
        self.assertEqual(code, 0)
        rows = json.loads(out)
        self.assertEqual([r["id"] for r in rows], ORDER)
        self.assertEqual(rows[1]["state"], "later")
        self.assertEqual(rows[0]["state"], "unanswered")
        code, out, _ = self.run_gates("list")
        self.assertRegex(out, r"tool-writes\s+later\s+\d{4}-\d\d-\d\d")

    # ---------- next ----------

    def test_next_returns_gates_in_order_and_skips_answered(self):
        code, out, _ = self.run_gates("next", "--json")
        self.assertEqual(code, 0)
        first = json.loads(out)
        self.assertEqual(list(first)[0], "id")
        self.assertEqual(first["id"], "send-door")
        self.run_gates("set", "send-door", "on")
        self.run_gates("set", "tool-writes", "later")
        self.assertEqual(json.loads(self.run_gates("next", "--json")[1])["id"], "publish-checks")

    def test_next_prints_nothing_when_all_answered(self):
        for gid in ORDER[:-1]:
            self.run_gates("set", gid, "later")
        self.run_gates("set", "save-check", "off", "--dry-run")
        code, out, _ = self.run_gates("next", "--json")
        self.assertEqual((code, out), (0, ""))
        code, out, _ = self.run_gates("next")
        self.assertEqual((code, out), (0, ""))

    def test_include_later_returns_later_ones(self):
        for gid in ORDER:
            self.run_gates("set", gid, "on", "--dry-run")
        self.run_gates("set", "rule-locks", "later")
        self.assertEqual(self.run_gates("next", "--json")[1], "")
        self.assertEqual(json.loads(self.run_gates("next", "--include-later", "--json")[1])["id"], "rule-locks")

    def test_after_walks_later_gates_one_by_one(self):
        for gid in ORDER:
            self.run_gates("set", gid, "later", "--dry-run")
        seen, last = [], None
        for _ in range(20):
            args = ["next", "--include-later", "--json"] + (["--after", last] if last else [])
            out = self.run_gates(*args)[1]
            if not out:
                break
            last = json.loads(out)["id"]
            seen.append(last)
        self.assertEqual(seen, ORDER)
        code, _, err = self.run_gates("next", "--after", "nope")
        self.assertEqual(code, 2)
        self.assertIn("no gate named 'nope'", err)

    # ---------- set ----------

    def test_set_writes_state_with_date_and_keeps_other_keys(self):
        today = datetime.date.today().isoformat()
        for answer, gid in (("on", "publish-checks"), ("off", "tool-writes"), ("later", "build-gate")):
            code, out, err = self.run_gates("set", gid, answer)
            self.assertEqual(code, 0, err)
            self.assertEqual(len(out.strip().splitlines()), 1, out)
        p = self.read(self.pointer)
        self.assertEqual(p["brainConfig"], self.config.as_posix())
        self.assertEqual(p["other"], {"keep": [1, 2]})
        self.assertEqual(p["gates"]["publish-checks"], {"state": "on", "date": today})
        self.assertEqual(p["gates"]["tool-writes"], {"state": "off", "date": today})
        self.assertEqual(p["gates"]["build-gate"], {"state": "later", "date": today})

    def test_off_parks_config_keys_and_on_restores_them_unchanged(self):
        before_cfg = self.config.read_text("utf-8")
        before_chk = (self.brain / "checks.json").read_text("utf-8")
        code, out, err = self.run_gates("set", "send-door", "off")
        self.assertEqual(code, 0, err)
        self.assertIn("parked", out)
        cfg = self.read(self.config)
        self.assertNotIn("sendTools", cfg["chat"])
        self.assertNotIn("connectorPrefix", cfg["ticketTool"])
        self.assertNotIn("deny", cfg["writeGates"])
        self.assertIn("ask", cfg["writeGates"])
        self.assertEqual(cfg["overrides"], CONFIG["overrides"])  # hand edits untouched
        parked = self.read(self.pointer)["gatesOff"]["send-door"]["config"]
        self.assertEqual(parked["chat.sendTools"]["value"], ["mcp__chat__send_message"])
        code, out, err = self.run_gates("set", "send-door", "on")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.config.read_text("utf-8"), before_cfg)
        self.assertEqual((self.brain / "checks.json").read_text("utf-8"), before_chk)
        self.assertNotIn("gatesOff", self.read(self.pointer))

    def test_off_parks_lock_and_check_rows_and_on_puts_them_back_in_place(self):
        before_cfg = self.config.read_text("utf-8")
        before_chk = (self.brain / "checks.json").read_text("utf-8")
        self.run_gates("set", "rule-locks", "off")
        self.run_gates("set", "publish-checks", "off")
        ids = [r["id"] for r in self.read(self.config)["locks"]]
        self.assertEqual(ids, ["pdf-write", "eng-gh"])
        self.assertEqual([r["id"] for r in self.read(self.brain / "checks.json")["checks"]], ["em-dash", "placeholder"])
        self.run_gates("set", "rule-locks", "on")
        self.run_gates("set", "publish-checks", "on")
        self.assertEqual(self.config.read_text("utf-8"), before_cfg)
        self.assertEqual((self.brain / "checks.json").read_text("utf-8"), before_chk)

    def test_off_twice_keeps_the_parked_value(self):
        self.run_gates("set", "tool-writes", "off")
        self.run_gates("set", "tool-writes", "off")
        self.run_gates("set", "tool-writes", "later")
        self.assertEqual(self.read(self.pointer)["gatesOff"]["tool-writes"]["config"]["writeGates.ask"]["value"], ["mcp__sheets__"])
        self.run_gates("set", "tool-writes", "on")
        self.assertEqual(self.read(self.config)["writeGates"]["ask"], ["mcp__sheets__"])

    def test_mod_switch_prints_the_plugin_command_under_dry_run(self):
        code, out, err = self.run_gates("set", "reply-checks", "off", "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("would run: claude plugin disable reply-check@pmind", out)
        code, out, _ = self.run_gates("set", "save-check", "on", "--dry-run")
        self.assertIn("would run: claude plugin enable save-check@pmind", out)
        code, out, _ = self.run_gates("set", "save-check", "later", "--dry-run")
        self.assertNotIn("claude plugin", out)
        self.assertEqual(self.config.read_text("utf-8"), json.dumps(CONFIG, indent=2, ensure_ascii=False) + "\n")

    def test_marketplace_name_can_be_overridden(self):
        self.env["PM_BRAIN_MARKETPLACE"] = "local-mods"
        out = self.run_gates("set", "reply-checks", "on", "--dry-run")[1]
        self.assertIn("reply-check@local-mods", out)

    def claude_says(self, text, code):
        """A stand-in claude, alone on PATH, that prints text on stderr and exits with code."""
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / "said.txt").write_bytes(text.encode("utf-8"))
        if os.name == "nt":
            (bin_dir / "claude.cmd").write_text(f'@type "%~dp0said.txt" 1>&2\n@exit /b {code}\n')
            rest = os.path.join(os.environ["SystemRoot"], "System32")
        else:
            (bin_dir / "claude").write_text(f'#!/bin/sh\ncat "$(dirname "$0")/said.txt" >&2\nexit {code}\n')
            (bin_dir / "claude").chmod(0o755)
            rest = "/usr/bin:/bin"
        self.env["PATH"] = str(bin_dir) + os.pathsep + rest
        self.env["USERPROFILE"] = str(self.home)

    def install_mods(self, *mods):
        market = gates.marketplace(None)
        gates.write_json(self.home / ".claude" / "plugins" / "installed_plugins.json",
                         {"version": 2, "plugins": {f"{m}@{market}": [{"version": "1.0.0"}] for m in mods}})

    def test_a_mod_already_in_the_asked_state_is_a_success(self):
        for answer in ("off", "on"):
            word = "disabled" if answer == "off" else "enabled"
            self.claude_says(f'\u2718 Failed: Plugin "save-check@pmind" is already {word}', 1)
            code, out, err = self.run_gates("set", "save-check", answer)
            self.assertEqual(code, 0, out + err)
            self.assertIn(f"already {word}", out)
            self.assertNotIn("failed", out)

    def test_another_claude_failure_still_fails_and_reads_as_utf8(self):
        self.claude_says("\u2718 Failed: no settings file", 1)
        r = subprocess.run([sys.executable, str(GATES), "set", "save-check", "off"], capture_output=True,
                           encoding="utf-8", env=self.env)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("failed (\u2718 Failed: no settings file)", r.stdout)

    def test_a_gate_turned_on_without_its_mod_says_nothing_enforces_it(self):
        market = gates.marketplace(None)
        code, out, _ = self.run_gates("set", "send-door", "on")
        self.assertEqual(code, 0)
        self.assertIn("not enforced yet: the gate mod is not installed", out)
        self.assertIn(f"claude plugin install gate@{market}", out)
        out = self.run_gates("set", "send-door", "on", env={"PM_BRAIN_MARKETPLACE": "pmind-plugin"})[1]
        self.assertIn('claude plugin marketplace add "guy-product/pmind-plugin", then claude plugin install gate@pmind-plugin', out)
        self.assertRegex(self.run_gates("list")[1], r"send-door\s+on\s+\S+\s+not enforced: gate mod not installed")
        self.assertEqual(json.loads(self.run_gates("list", "--json")[1])[0]["missingMods"], ["gate"])
        self.assertNotIn("not enforced", self.run_gates("set", "send-door", "off")[1])
        self.install_mods("gate")
        self.assertNotIn("not enforced", self.run_gates("set", "send-door", "on")[1])
        self.assertNotIn("not enforced", self.run_gates("list")[1])
        # publish checks need two mods: the one still missing is named
        self.assertIn("the context mod is not installed", self.run_gates("set", "publish-checks", "on")[1])

    def test_every_gate_names_the_mods_that_enforce_it(self):
        for g in gates.load_gates():
            mods = gates.enforcing_mods(g)
            self.assertTrue(mods, g["id"])
            for m in mods:
                self.assertTrue((ENGINE / "core" / "mods" / m / ".claude-plugin" / "plugin.json").is_file(), (g["id"], m))

    def test_unknown_id_fails_clearly(self):
        for args in (("set", "nope", "on"), ("ask-text", "nope")):
            code, out, err = self.run_gates(*args)
            self.assertEqual(code, 2)
            self.assertIn("no gate named 'nope'", err)
            self.assertIn("send-door", err)
        self.assertNotIn("gates", self.read(self.pointer))

    def test_bad_answer_fails(self):
        code, _, err = self.run_gates("set", "send-door", "maybe")
        self.assertEqual(code, 2)
        self.assertIn("invalid choice", err)

    def test_config_switch_with_no_brain_config_fails_clearly(self):
        gates.write_json(self.pointer, {"other": 1})
        self.env["PM_BRAIN_ROOT"] = str(self.tmp / "empty")
        code, _, err = self.run_gates("set", "tool-writes", "off")
        self.assertEqual(code, 2)
        self.assertIn("no brain.config.json was found", err)
        self.assertIn("make_config.py --brain", err, "the error names the exact command")
        self.assertNotIn("gates", self.read(self.pointer))

    def test_missing_brain_config_is_built_from_the_brain(self):
        gates.write_json(self.pointer, {"other": 1})
        new = self.tmp / "fresh"
        (new / "company").mkdir(parents=True)
        (new / "personal").mkdir()
        shutil.copyfile(ENGINE / "core/scripts/tests/fixtures/templates/company/COMPANY.md", new / "company/COMPANY.md")
        shutil.copyfile(ENGINE / "core/scripts/tests/fixtures/templates/personal/PERSONAL.md", new / "personal/PERSONAL.md")
        self.env["PM_BRAIN_ROOT"] = str(new)
        code, out, err = self.run_gates("set", "tool-writes", "off")
        self.assertEqual(code, 0, out + err)
        self.assertIn("built", out)
        self.assertTrue((new / "brain.config.json").is_file())
        self.assertEqual(self.read(self.pointer)["gates"]["tool-writes"]["state"], "off")

    def test_ask_text(self):
        code, out, _ = self.run_gates("ask-text", "send-door")
        self.assertEqual(code, 0)
        self.assertIn("Send door", out)
        self.assertIn("Example:", out)
        self.assertIn("Suggested pick: on.", out)
        self.assertTrue(out.strip().endswith("on, off or later?"))

    # ---------- a switch does what the gate says ----------

    def layered(self):
        """A temp brain whose layers hold check rows, with its config built, and no checks.json yet."""
        for rel in ("company", "personal", "core/rules"):
            shutil.copytree(ENGINE / rel, self.brain / rel, ignore=shutil.ignore_patterns("*.py", "lessons", "skills"))
        for f in ("AGENTS.md", "CLAUDE.md"):
            if (ENGINE / f).is_file():
                shutil.copyfile(ENGINE / f, self.brain / f)
        rows = [{"id": i, "tiers": {"send": "block"}, "match": "words", "words": ["x"], "message": "m", "rule": None,
                 "noHome": "test", "source": "test"} for i in ("meta-scan", "artifact-publish", "placeholder")]
        gates.write_json(self.brain / "company/checks.json", {"version": 1, "checks": rows})
        gates.write_json(self.brain / "personal/checks.json", {"version": 1, "checks": []})
        self.config.unlink()
        (self.brain / "checks.json").unlink()

    def check_ids(self):
        return [r["id"] for r in self.read(self.brain / "checks.json")["checks"]]

    def test_make_config_writes_the_merged_checks_file(self):
        self.layered()
        self.assertEqual(make_config.main(["--brain", str(self.brain), "--home", str(self.home)]), 0)
        self.assertEqual(self.check_ids(), ["meta-scan", "artifact-publish", "placeholder"])

    def test_checks_gate_off_then_on_with_no_checks_file(self):
        self.layered()
        make_config.main(["--brain", str(self.brain), "--home", str(self.home)])
        (self.brain / "checks.json").unlink()
        code, out, err = self.run_gates("set", "publish-checks", "off")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.check_ids(), ["placeholder"])
        code, out, err = self.run_gates("set", "publish-checks", "on")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.check_ids(), ["meta-scan", "artifact-publish", "placeholder"])
        self.assertNotIn("not guarded yet", out)

    def test_on_with_no_rows_behind_it_says_so(self):
        gates.write_json(self.config, {**CONFIG, "locks": [], "writeGates": {}, "gate": {}})
        for gid, want in (("rule-locks", "no row for: strategy-edit"), ("hard-blocks", "no row for: prod-cluster"),
                          ("tool-writes", "nothing is set for: writeGates.ask")):
            code, out, err = self.run_gates("set", gid, "on")
            self.assertEqual(code, 0, err)
            self.assertIn("not guarded yet, " + want, out, gid)
            self.assertEqual(len(out.strip().splitlines()), 1, out)
        gates.write_json(self.config, CONFIG)
        out = self.run_gates("set", "tool-writes", "on")[1]
        self.assertNotIn("not guarded yet", out)
        self.assertNotIn("not guarded yet", self.run_gates("set", "rule-locks", "off")[1])

    def test_hard_blocks_off_turns_git_discard_off(self):
        before = self.config.read_text("utf-8")
        self.run_gates("set", "hard-blocks", "off")
        self.assertIs(self.read(self.config)["gate"]["gitDiscard"], False)
        fresh = gates.strip_off(self.config, json.loads(json.dumps(CONFIG)), "config", self.home)
        self.assertIs(fresh["gate"]["gitDiscard"], False, "a rebuilt config keeps it off")
        self.run_gates("set", "hard-blocks", "on")
        self.assertEqual(self.config.read_text("utf-8"), before)

    def test_plugin_brain_switches_the_plugins_marketplace(self):
        # /pmind:deploy copies marketplace.json (name pmind) and records the plugin's marketplace in
        # COMPANY.md § Gate; the row wins.
        write_market = self.brain / ".claude-plugin/marketplace.json"
        write_market.parent.mkdir()
        write_market.write_text('{"name": "pmind", "plugins": []}\n', encoding="utf-8")
        kit = ENGINE / "core/installer/plugin/commands/deploy.md"
        if not kit.is_file():
            self.skipTest("a brain set up from the plugin: deploy.md is not in it")
        deploy = kit.read_text("utf-8")
        row = "| `mods.marketplace` | `pmind-plugin` |"
        self.assertIn(row, deploy)
        text = (ENGINE / "core/scripts/tests/fixtures/templates/company/COMPANY.md").read_text("utf-8")
        head = "## Gate\n"
        self.assertIn(head, text)
        at = text.index("| --- | --- |\n", text.index(head)) + len("| --- | --- |\n")
        (self.brain / "company").mkdir()
        (self.brain / "company/COMPANY.md").write_text(text[:at] + row + "\n" + text[at:], encoding="utf-8")
        shutil.copytree(SCRIPTS, self.brain / "core/scripts", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        shutil.copytree(ENGINE / "core/installer", self.brain / "core/installer")
        self.config.unlink()
        make_config.main(["--brain", str(self.brain), "--home", str(self.home)])
        r = subprocess.run([sys.executable, str(self.brain / "core/scripts/gates.py"), "set", "reply-checks", "off", "--dry-run"],
                           capture_output=True, text=True, env=self.env)
        self.assertIn("claude plugin disable reply-check@pmind-plugin", r.stdout, r.stderr)

    def test_examples_match_the_shipped_checks(self):
        if not (ENGINE / "core/installer/plugin").is_dir() or (ENGINE / ".pm-brain/install.json").is_file():
            self.skipTest("an installed brain: its check rows are the owner's")
        shipped = json.loads(template("company/checks.json").read_text("utf-8"))["checks"]
        by = {g["id"]: g for g in gates.load_gates()}
        if any(r["id"] == "meta-scan" for r in shipped):
            sys.path.insert(0, str(SCRIPTS / "checks"))
            import lib
            hits = lib.run_checks(shipped, "Launch: FIXME", place="send")
            self.assertIn("FIXME", by["publish-checks"]["example"])
            self.assertTrue({h["id"] for h in hits} & set(by["publish-checks"]["switch"]["checks"]), hits)
        self.assertIn("em dash", by["reply-checks"]["example"])
        self.assertNotIn("banned list. The reply is held", by["reply-checks"]["example"])
        self.assertTrue([r for r in shipped if r["id"] == "never-words" and r["tiers"]["reply"] == "warn"])

    # ---------- regenerated files keep a gate off ----------

    def test_claude_is_run_by_the_path_found(self):
        folder = self.tmp / "bin"
        folder.mkdir()
        if sys.platform == "win32":
            (folder / "claude.cmd").write_text("@echo %*> \"%~dp0ran.txt\"\r\n", encoding="utf-8")
        else:
            (folder / "claude").write_text('#!/bin/sh\necho "$@" > "${0%/*}/ran.txt"\n', encoding="utf-8")
            (folder / "claude").chmod(0o755)
        self.env["PATH"] = str(folder)
        code, out, err = self.run_gates("set", "reply-checks", "off")
        self.assertEqual(code, 0, out + err)
        self.assertIn("plugin disable reply-check@", (folder / "ran.txt").read_text("utf-8"))

    def test_strip_off_drops_keys_of_an_off_gate_for_this_config_only(self):
        self.run_gates("set", "send-door", "off")
        self.run_gates("set", "rule-locks", "off")
        fresh = json.loads(json.dumps(CONFIG))
        out = gates.strip_off(self.config, fresh, "config", self.home)
        self.assertNotIn("sendTools", out["chat"])
        self.assertEqual([r["id"] for r in out["locks"]], ["pdf-write", "eng-gh"])
        other = json.loads(json.dumps(CONFIG))
        self.assertEqual(gates.strip_off(self.tmp / "other.json", other, "config", self.home), CONFIG)
        rows = json.loads(json.dumps(CHECKS))["checks"]
        self.run_gates("set", "publish-checks", "off")
        gates.strip_off(self.config, rows, "checks")
        self.assertEqual([r["id"] for r in rows], ["em-dash", "placeholder"])

    def test_make_config_register_keeps_gate_answers(self):
        gates.write_json(self.pointer, {"brainConfig": "/old/brain.config.json", "gates": {"send-door": {"state": "on", "date": "2026-01-01"}}})
        make_config.register(self.config, self.home)
        p = self.read(self.pointer)
        self.assertEqual(p["gates"]["send-door"]["state"], "on")
        self.assertEqual(pathlib.Path(p["brainConfig"]), self.config.resolve())


if __name__ == "__main__":
    unittest.main()
