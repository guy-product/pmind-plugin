"""Tests for core/scripts/startup.py, the startup load the SessionStart hook runs, and the hook entry.
Run: py -3 -m unittest scripts.tests.test_startup   (python3 on Mac and Linux)

Each case builds a small brain in a temp folder: the real startup.py, a stand-in make_config.py
that logs its calls, and git repos for origin and upstream. HOME and USERPROFILE point into the
temp folder. PM_BRAIN_TEST_TMP, when set, is the folder the temp folders go under, and they are
kept; otherwise they go under the system temp folder and are removed after each test.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
sys.path.insert(0, str(HERE))
from _fixture import IN_ENGINE, rmtree  # noqa: E402
STARTUP = ENGINE / "core" / "scripts" / "startup.py"
KEEP = os.environ.get("PM_BRAIN_TEST_TMP")
TODAY = "2027-02-10"
HAS_GIT = shutil.which("git") is not None

FAKE_CONFIG = """import pathlib, sys
root = pathlib.Path(__file__).resolve().parents[2]
log = root / ".pm-brain" / "make_config.log"
log.parent.mkdir(exist_ok=True)
with open(log, "a") as fh:
    fh.write(" ".join(sys.argv[1:]) + "\\n")
if "--check" in sys.argv:
    if (root / "PROBLEM").exists():
        print("make_config: FAILED: check my-check has no rule", file=sys.stderr)
        sys.exit(3)
    sys.exit(1 if (root / "STALE").exists() else 0)
(root / "brain.config.json").write_text("{}")
"""

COMPANY = "# Company config\n\n## Company\n\n- Name: {name}\n- Product, one line: x\n"
PERSONAL = """# Personal config

## Owner

- Name: Pat

## Autonomy setting

Act and tell.

## Cadence settings

- Recurring reads at session start: {reads}
<!-- Each read is one row of knowledge/org/recurring-reads.md -->
- Daily brief: {brief}

## Machine sync

- Sync repo: {sync}
"""
READS = """# Recurring reads

| Read | Due when | Writes | Last run |
| --- | --- | --- | --- |
| Chat mentions | daily | knowledge/org/waiting-on-owner.md | 2027-02-09 |
| Meeting ingest | daily | knowledge/org/meetings/ | 2027-02-10 |
| Open-items check | weekly | knowledge/org/waiting-on-owner.md | 2027-01-30 |
| Release notes | weekly | knowledge/product/release-notes/ | 2027-02-07 |
| Competitor refresh | <monthly / none> | knowledge/market/ | <YYYY-MM-DD> |
| Daily brief | daily; runner: {runner} | drafts/ | 2027-02-08 08:00 |
| Brain prune | monthly | drafts/YYYY-MM-DD-prune.md | 2027-01-02 |
"""


def tmpdir():
    return pathlib.Path(tempfile.mkdtemp(dir=KEEP))


class Brain:
    def __init__(self, name="Acme", reads="daily chat mentions / daily meeting ingest / weekly open-items check / "
                 "weekly release notes", brief="off", sync="none", runner="<none / core/scripts/jobs brief job>", git=True):
        self.top = tmpdir()
        self.root = self.top / "brain"
        self.home = self.top / "home"
        self.home.mkdir()
        files = {
            "CLAUDE.md": "# CLAUDE\n",
            "INDEX.md": "# Index\n",
            "VERSION": "0.1.0\n",
            "company/COMPANY.md": COMPANY.format(name=name),
            "personal/PERSONAL.md": PERSONAL.format(reads=reads, brief=brief, sync=sync),
            "knowledge/org/recurring-reads.md": READS.format(runner=runner),
            "core/scripts/make_config.py": FAKE_CONFIG,
            ".gitignore": ".pm-brain/\nbrain.config.json\n",
        }
        for rel, text in files.items():
            f = self.root / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        for script in ("startup.py", "install.py", "claude_config.py"):  # install.py: the front matter reader
            shutil.copy2(STARTUP.parent / script, self.root / "core" / "scripts" / script)
        (self.root / "brain.config.json").write_text("{}", encoding="utf-8")
        if git:
            self.git("init", "-q", "-b", "main")
            self.commit("Set up")

    def env(self, path=None):
        e = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home),
             "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(self.home / ".gitconfig")}
        if path is not None:
            e["PATH"] = path
        return e

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args],
                              cwd=str(cwd or self.root), capture_output=True, text=True, env=self.env(), check=True)

    def commit(self, msg, cwd=None):
        self.git("add", "-A", cwd=cwd)
        self.git("commit", "-q", "-m", msg, cwd=cwd)

    def remote_clone(self, name, bare=False):
        """A clone of the brain, added to the brain as remote <name>."""
        dest = self.top / name
        self.git("clone", "-q", *(["--bare"] if bare else []), str(self.root), str(dest), cwd=self.top)
        self.git("remote", "add", name, str(dest))
        return dest

    def run(self, *args, path=None, stdin="{\"source\": \"startup\"}"):
        cmd = [sys.executable, str(self.root / "core" / "scripts" / "startup.py"), "--today", TODAY, *args]
        r = subprocess.run(cmd, input=stdin, capture_output=True, text=True, encoding="utf-8",
                           env=self.env(path), cwd=str(self.home))
        return r.returncode, r.stdout, r.stderr

    def config_calls(self):
        log = self.root / ".pm-brain" / "make_config.log"
        return log.read_text().split("\n")[:-1] if log.is_file() else []

    def cleanup(self):
        if not KEEP:
            rmtree(self.top, ignore_errors=True)


def snapshot(folder):
    out = {}
    for p in pathlib.Path(folder).rglob("*"):
        if p.is_file() and ".git" not in p.relative_to(folder).parts:
            out[p.relative_to(folder).as_posix()] = p.read_bytes()
    return out


class StartupTest(unittest.TestCase):
    def brain(self, **kw):
        b = Brain(**kw)
        self.addCleanup(b.cleanup)
        return b

    def test_company_brain_reads_the_config_and_asks_for_the_orientation(self):
        b = self.brain(git=HAS_GIT)
        code, out, err = b.run()
        self.assertEqual(code, 0, err)
        self.assertIn("session startup", out)
        self.assertIn("company/COMPANY.md and personal/PERSONAL.md. Read INDEX.md only when a lookup needs it.", out)
        self.assertIn("give the orientation", out)
        self.assertIn("PERSONAL.md § Autonomy setting", out)
        self.assertIn("do only that; no notes", out)  # a skill's reply carries no start-up notes
        self.assertNotIn("\nFAILED:", out)
        self.assertNotIn("Machine sync", out)  # no sync repo named: never mentioned
        self.assertNotIn("origin", out)        # no origin: the pull says nothing
        self.assertLess(len(out), 10000)       # under the hook's inline context limit

    @unittest.skipUnless(HAS_GIT, "needs git")
    def test_a_brain_not_set_up_offers_start(self):
        b = self.brain()
        self.assertNotIn("Not set up yet", b.run()[1])
        f = b.root / "personal" / "PERSONAL.md"
        f.write_text(f.read_text("utf-8").replace("- Name: Pat", "- Name: <first name>"), "utf-8")
        out = b.run()[1]
        self.assertIn("Not set up yet", out)
        self.assertIn("/start", out)
        self.assertNotIn("Read in full", out)  # nothing is filled: no config file is read

    def test_the_session_reads_a_short_copy_of_the_settings(self):
        b = self.brain()
        f = b.root / "personal" / "PERSONAL.md"
        f.write_text(f.read_text("utf-8") + "\n## Extra\n\n- Kept: yes\n<!-- an option\n  note -->\n- 1:1 prep: <day before / off>\n"
                     "- Milestone names: M1: <outcome>\n\n## Blank\n\n| A | B |\n| --- | --- |\n| <a> | <b> |\n\n"
                     "## Table\n\n| A | B | C |\n| --- | --- | --- |\n| Row | `x\\|y` | <c> |\n| Open | <b> | |\n", "utf-8")
        before = f.read_bytes()
        out = b.run()[1]
        self.assertIn("before the first reply: .pm-brain/settings.md, what is set in", out)
        got = (b.root / ".pm-brain" / "settings.md").read_text("utf-8")
        for kept in ("- Name: Pat", "- Kept: yes", "- Milestone names: M1: <outcome>", "| Row | `x\\|y` | <c> |", "company/COMPANY.md"):
            self.assertIn(kept, got)
        for cut in ("note -->", "1:1 prep", "## Blank", "| Open |"):
            self.assertNotIn(cut, got)
        self.assertEqual(before, f.read_bytes())  # the owner's file is never changed

    def test_the_full_files_are_read_when_the_short_copy_cannot_be_written(self):
        b = self.brain()
        target = b.root / ".pm-brain" / "settings.md"
        target.mkdir(parents=True)  # a folder in its place: the write fails
        code, out, _ = b.run()
        self.assertEqual(code, 0)
        self.assertIn("before the first reply: company/COMPANY.md and personal/PERSONAL.md.", out)

    def test_no_company_reads_personal_only(self):
        b = self.brain(name="none", git=HAS_GIT)
        out = b.run()[1]
        self.assertIn("personal/PERSONAL.md. Read INDEX.md only when a lookup needs it.", out)
        self.assertIn("Name: none", out)
        self.assertNotIn("company/COMPANY.md,", out)

    def test_stale_config_is_rebuilt_and_a_current_one_is_left(self):
        b = self.brain(git=HAS_GIT)
        out = b.run()[1]
        self.assertNotIn("config:", out)
        self.assertEqual(b.config_calls(), ["--check"])
        (b.root / "STALE").write_text("x")
        out = b.run()[1]
        self.assertIn("config: brain.config.json or checks.json was stale or missing; rebuilt it", out)
        self.assertEqual(b.config_calls(), ["--check", "--check", ""])

    def test_a_check_problem_is_named_and_nothing_is_rebuilt(self):
        b = self.brain(git=HAS_GIT)
        (b.root / "PROBLEM").write_text("x")
        out = b.run()[1]
        self.assertIn("FAILED: config check: check my-check has no rule", out)
        self.assertNotIn("rebuilt it", out)
        self.assertEqual(b.config_calls(), ["--check"])

    def test_config_that_cannot_build_is_one_failed_line(self):
        b = self.brain(git=HAS_GIT)
        (b.root / "core" / "scripts" / "make_config.py").write_text("import sys\nprint('bad heading')\nsys.exit(2)\n")
        code, out, _ = b.run()
        self.assertEqual(code, 0)
        self.assertIn("FAILED: make_config.py --check exited 2: bad heading", out)
        self.assertIn("give the orientation", out)

    def test_due_reads_follow_the_table_and_the_cadence_settings(self):
        b = self.brain(git=HAS_GIT)
        out = b.run()[1]
        line = next(l for l in out.split("\n") if l.startswith("Recurring reads due today"))
        self.assertIn("Chat mentions (last run 2027-02-09)", line)       # daily, yesterday
        self.assertIn("Open-items check (last run 2027-01-30)", line)    # weekly, 11 days
        self.assertNotIn("Meeting ingest", line)                         # daily, ran today
        self.assertNotIn("Release notes", line)                          # weekly, 3 days
        self.assertNotIn("Competitor refresh", line)                     # not turned on, no cadence
        self.assertNotIn("Daily brief", out)                             # Daily brief: off

    @unittest.skipUnless(IN_ENGINE, "a set-up brain owns its recurring-reads.md")
    def test_every_read_setup_offers_is_due_once_turned_on(self):
        root = ENGINE
        questions = json.loads((root / "core" / "installer" / "questions.json").read_text("utf-8"))
        ask = next(q["ask"] for q in questions["installer_questions"] if q["id"] == "install.cadence")
        offered = re.search(r"session start \(none, ([^)]*)\)", ask).group(1).split(", ")
        b = self.brain(reads=" / ".join(offered), git=HAS_GIT)
        shutil.copyfile(root / "knowledge" / "org" / "recurring-reads.md", b.root / "knowledge" / "org" / "recurring-reads.md")
        out = b.run()[1].lower()
        for read in offered:
            self.assertIn(read.split(" ", 1)[1] + " (never run)", out)

    def test_brain_prune_runs_in_the_session_not_as_an_agent(self):
        b = self.brain(reads="daily chat mentions / monthly brain prune", git=HAS_GIT)
        out = b.run()[1]
        agents = next(l for l in out.split("\n") if l.startswith("Recurring reads due today"))
        self.assertNotIn("Brain prune", agents)
        self.assertIn("Recurring read due today: Brain prune (last run 2027-01-02): runs in the session, not as an "
                      "agent: py -3 core/scripts/scores.py prune, then py -3 core/scripts/progress.py build", out)
        # The orientation stays short: the prune gets one line there, its list waits for the owner's ask.
        self.assertIn("one line: how many candidates and the drafts/ file", out)
        self.assertIn("show the list only when the owner asks", out)
        self.assertIn("short (10 lines or fewer)", out)
        # The skip for a task or skill comes before the orientation steps, and names the Autonomy line.
        self.assertLess(out.index("First message a task"), out.index("give the orientation"))
        self.assertIn("no orientation and no Autonomy line", out)
        self.assertNotIn("Brain prune", self.brain(git=HAS_GIT).run()[1])  # not turned on

    def test_correction_fires_since_the_last_corrections_draft_print_one_line_at_10(self):
        b = self.brain(git=HAS_GIT)
        fire = lambda d, answer="allow", mod="context", check="correction": json.dumps(
            {"date": f"{d}T09:00:00.000Z", "mod": mod, "check": check, "answer": answer, "detail": "no, the other one"})
        logs = b.root / ".pm-brain" / "mod-fires"
        logs.mkdir(parents=True)
        (b.root / "drafts").mkdir()
        (b.root / "drafts" / "2027-01-20-corrections.md").write_text("# picks\n", encoding="utf-8")
        old = [fire("2027-01-19")] * 3 + [fire("2027-01-20", "warn")]              # before or on the draft day
        new = [fire(f"2027-01-{d}") for d in range(21, 30)]                         # 9 after it
        noise = [fire("2027-02-01", mod="reply-check"), fire("2027-02-01", check="fan-out"), fire("2027-02-11")]
        (logs / "2027-01.jsonl").write_text("\n".join(old + new) + "\n", encoding="utf-8")
        (logs / "2027-02.jsonl").write_text("\n".join(noise) + "\n", encoding="utf-8")
        self.assertNotIn("corrections logged", b.run()[1])
        (logs / "2027-02.jsonl").write_text("\n".join(noise + [fire("2027-02-09", "warn")]) + "\n", encoding="utf-8")
        out = b.run()[1]
        lines = [l for l in out.split("\n") if "corrections logged" in l]
        self.assertEqual(lines, ["10 corrections logged since 2027-01-20; the monthly corrections pass will read them"])
        self.assertLess(out.index("corrections logged"), out.index("First message a task"))
        self.assertNotIn("corrections logged", b.run(stdin=json.dumps({"source": "clear"}))[1])

    def test_no_reads_turned_on_lists_none(self):
        b = self.brain(reads="<none / daily chat mentions>", git=HAS_GIT)
        self.assertNotIn("Recurring reads due", b.run()[1])

    def test_daily_brief_on_with_a_runner_is_left_to_the_runner(self):
        b = self.brain(brief="on", runner="core/scripts/jobs brief job", git=HAS_GIT)
        out = b.run()[1]
        self.assertIn("Recurring read overdue: Daily brief (last run 2027-02-08): its runner, core/scripts/jobs brief job", out)
        self.assertNotIn("Chat mentions", out)  # the brief's chat sweep covers it today
        b2 = self.brain(brief="on", git=HAS_GIT)
        line = b2.run()[1].split("Recurring reads due today")[1].split("\n")[0]
        self.assertIn("Daily brief (last run 2027-02-08)", line)
        self.assertNotIn("Chat mentions", line)
        self.assertIn("Open-items check", line)

    def test_machine_sync_is_named_only_when_a_sync_repo_is(self):
        b = self.brain(sync="~/sync", git=HAS_GIT)
        self.assertIn("Machine sync is on (sync repo ~/sync)", b.run()[1])

    def test_clear_gives_the_reads_only(self):
        b = self.brain(git=HAS_GIT)
        out = b.run(stdin='{"source": "clear"}')[1]
        self.assertIn("session clear", out)
        self.assertIn("personal/PERSONAL.md", out)
        self.assertNotIn("First message a task", out)
        self.assertNotIn("Recurring reads", out)
        # Asked where things stand after /clear: short, live-checked, and no draft passed off as the cleared talk.
        self.assertIn("Context was cleared: no orientation now", out)
        self.assertIn("where were we", out)
        self.assertIn("source live", out)
        self.assertIn("never present a draft as what was said", out)
        self.assertNotIn("Python on this machine", out)  # load.md holds the launcher
        # The live-check rules print on /clear only when an open item waits to be checked.
        self.assertNotIn("A live source can change", out)
        org = b.root / "knowledge" / "org"
        org.mkdir(parents=True, exist_ok=True)
        (org / "waiting-on-owner.md").write_text(
            "# Waiting\n\n## Open\n\n<!-- 1. [shape] example -->\n\n## Unclear\n", encoding="utf-8")
        self.assertNotIn("A live source can change", b.run(stdin='{"source": "clear"}')[1])
        (org / "waiting-on-owner.md").write_text(
            "# Waiting\n\n## Open\n\n1. [Go on the launch, Ana] Source: x\n", encoding="utf-8")
        self.assertEqual(b.run(stdin='{"source": "clear"}')[1].count("A live source can change"), 1)
        # Startup prints them once, inside the orientation.
        self.assertEqual(b.run()[1].count("A live source can change"), 1)

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_upstream_ahead_prints_one_new_version_line(self):
        b = self.brain()
        up = b.remote_clone("upstream")
        (up / "NEW.md").write_text("new\n")
        b.commit("Engine change", cwd=up)
        out = b.run()[1]
        lines = [l for l in out.split("\n") if l.startswith("New version available")]
        self.assertEqual(len(lines), 1, out)
        self.assertIn("upstream has 1 commit this brain lacks", lines[0])
        self.assertIn("git pull --no-rebase upstream main", lines[0])
        self.assertFalse((b.root / "NEW.md").exists())  # never merged
        self.assertNotIn("New version", b.run("--offline")[1])

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_upstream_with_no_shared_history_never_names_a_pull_git_refuses(self):
        b = self.brain()
        up = b.remote_clone("upstream")
        b.git("checkout", "-q", "--orphan", "rewritten", cwd=up)
        b.commit("History rewritten", cwd=up)
        b.git("branch", "-M", "main", cwd=up)
        out = b.run()[1]
        self.assertIn("upstream shares no history with this brain", out)
        self.assertIn("core/scripts/upgrade.py", out)
        self.assertNotIn("New version available", out)
        self.assertNotIn("git pull", out)

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_upstream_is_fetched_at_most_once_a_day(self):
        b = self.brain()
        up = b.remote_clone("upstream")
        (up / "NEW.md").write_text("new\n")
        b.commit("Engine change", cwd=up)
        self.assertIn("upstream has 1 commit", b.run()[1])
        stamp = b.root / ".git" / "pmind-upstream-checked"
        self.assertTrue(stamp.is_file())
        (up / "NEW2.md").write_text("new\n")
        b.commit("Second engine change", cwd=up)
        self.assertIn("upstream has 1 commit", b.run()[1], "checked today: the refs of the last fetch")
        stamp.write_text("2000-01-01\n")
        self.assertIn("upstream has 2 commits", b.run()[1])

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_fetches_run_at_once_and_a_slow_network_is_one_skipped_line(self):
        b = self.brain()
        b.remote_clone("origin", bare=True)
        b.remote_clone("upstream")
        import importlib.util
        spec = importlib.util.spec_from_file_location("startup_under_test", b.root / "core" / "scripts" / "startup.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        old = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL")}
        os.environ.update({k: v for k, v in b.env().items() if k in old})
        try:
            m.FETCH_S = 0   # no answer in time: both fetches give up together
            f = m.Fetches(b.root, False)
            self.assertEqual(set(f.procs), {"origin", "upstream"}, "both started before either is read")
            self.assertIn("offline or slow network", m.pull_origin(b.root, False, f))
            self.assertIn("version check: offline or slow network", m.upstream_notice(b.root, False, f))
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_a_remote_that_never_answers_does_not_hold_the_start(self):
        import time
        b = self.brain()
        b.remote_clone("origin", bare=True)
        b.git("config", "remote.origin.uploadpack", "sleep 14; git-upload-pack")
        t = time.monotonic()
        out = b.run()[1]
        self.assertIn("offline or slow network", out)
        self.assertLess(time.monotonic() - t, 11)

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_set_up_clone_with_no_upstream_says_how_to_add_it(self):
        # A second computer cloned from the owner's private copy has origin but no upstream:
        # startup names the one command that brings new versions back, and adds nothing itself.
        b = self.brain()
        (b.root / ".claude-plugin").mkdir()
        (b.root / ".claude-plugin" / "marketplace.json").write_text("{}\n")
        b.commit("Marketplace")
        out = b.run()[1]
        lines = [l for l in out.split("\n") if l.startswith("No upstream remote")]
        self.assertEqual(len(lines), 1, out)
        self.assertIn("git remote add upstream https://github.com/guy-product/pmind", lines[0])
        self.assertIn("No upstream remote", b.run("--offline")[1], "a local check: offline too")
        self.assertNotIn("upstream", b.git("remote").stdout, "never adds the remote")
        b.remote_clone("upstream")
        self.assertNotIn("No upstream remote", b.run()[1])

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_engine_work_clone_and_installed_brain_get_no_upstream_line(self):
        b = self.brain()
        self.assertNotIn("No upstream remote", b.run()[1], "no marketplace: an older brain /pmind:deploy made")
        (b.root / ".claude-plugin").mkdir()
        (b.root / ".claude-plugin" / "marketplace.json").write_text("{}\n")
        company = b.root / "company" / "COMPANY.md"
        before = company.read_text("utf-8") if company.is_file() else None
        company.parent.mkdir(exist_ok=True)
        company.write_text("# Company\n\n## Gate\n\n| Key | Value |\n| --- | --- |\n"
                           "| `mods.marketplace` | `pmind-plugin` |\n", encoding="utf-8")
        self.assertNotIn("No upstream remote", b.run()[1], "/pmind:deploy brings its new versions")
        company.write_text(before or "# Company\n", encoding="utf-8")
        (b.root / "personal" / "PERSONAL.md").write_text("# Personal config\n\n## Owner\n\n- Name: <your first name>\n")
        b.commit("Blank template")
        self.assertNotIn("No upstream remote", b.run()[1], "the engine itself: PERSONAL.md is the blank template")

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_origin_behind_is_fast_forwarded_and_dirty_is_left(self):
        b = self.brain()
        origin = b.remote_clone("origin", bare=True)
        work = b.top / "other"
        b.git("clone", "-q", str(origin), str(work), cwd=b.top)
        (work / "knowledge" / "a.md").write_text("from the other machine\n")
        b.commit("Other machine", cwd=work)
        b.git("push", "-q", "origin", "HEAD:main", cwd=work)
        (b.root / "INDEX.md").write_text("# Index\nedited\n")
        out = b.run()[1]
        self.assertIn("origin: not pulled, a tracked file has changes (INDEX.md)", out)
        self.assertFalse((b.root / "knowledge" / "a.md").exists())
        (b.root / "INDEX.md").write_text("# Index\n")  # back to the committed text
        out = b.run()[1]
        self.assertIn("origin: pulled 1 commit from origin/main", out)
        self.assertTrue((b.root / "knowledge" / "a.md").is_file())

    def test_local_commits_not_on_origin_are_named(self):
        b = self.brain()
        b.remote_clone("origin", bare=True)
        b.git("fetch", "-q", "origin")
        out = b.run()[1]
        self.assertNotIn("not on origin/main", out)
        (b.root / "INDEX.md").write_text("# Index\nlocal only\n")
        b.commit("Local only")
        (b.root / "INDEX.md").write_text("# Index\nlocal only 2\n")
        b.commit("Local only 2")
        out = b.run()[1]
        self.assertIn("origin: 2 local commits not on origin/main (a push failed or none ran)", out)

    def test_git_missing_is_one_line_and_the_rest_runs(self):
        b = self.brain(git=False)
        code, out, _ = b.run(path=str(pathlib.Path(sys.executable).parent))
        self.assertEqual(code, 0)
        self.assertIn("git: git not found; no pull and no version check", out)
        self.assertIn("give the orientation", out)

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_never_writes_outside_the_brain_commits_or_pushes(self):
        b = self.brain()
        origin = b.remote_clone("origin", bare=True)
        b.git("fetch", "-q", "origin")
        up = b.remote_clone("upstream")
        (b.root / "STALE").write_text("x")
        head = b.git("rev-parse", "HEAD").stdout
        refs = b.git("for-each-ref", cwd=origin).stdout
        outside = {p: snapshot(p) for p in (b.home, up)}
        before = snapshot(b.root)
        code, out, _ = b.run()
        self.assertEqual(code, 0)
        self.assertEqual(b.git("rev-parse", "HEAD").stdout, head)                # no commit
        self.assertEqual(b.git("for-each-ref", cwd=origin).stdout, refs)         # no push
        for p, snap in outside.items():
            self.assertEqual(snapshot(p), snap, p)                                # nothing outside
        after = snapshot(b.root)
        changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
        self.assertLessEqual(changed, {"brain.config.json", ".pm-brain/make_config.log", ".pm-brain/settings.md"})

    def test_turned_off_for_a_machine_prints_nothing_from_the_hook_but_load_still_runs(self):
        b = self.brain(git=HAS_GIT)
        os.environ["PM_BRAIN_STARTUP"] = "off"
        self.addCleanup(os.environ.pop, "PM_BRAIN_STARTUP", None)
        code, out, _ = b.run()
        self.assertEqual((code, out), (0, ""))
        self.assertIn("give the orientation", b.run(stdin="")[1])

    def test_bad_arguments_and_a_missing_brain_still_exit_zero(self):
        b = self.brain(git=False)
        code, out, _ = b.run("--no-such-flag")
        self.assertEqual(code, 0)
        self.assertIn("FAILED: startup.py: bad arguments", out)
        code, out, _ = b.run("--root", str(b.top / "nowhere"))
        self.assertEqual(code, 0)
        self.assertIn("give the orientation", out)


class UnsetTest(unittest.TestCase):
    def test_none_with_a_note_is_unset(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("startup", ENGINE / "core" / "scripts" / "startup.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        for v in ("none", "None", "none (second laptop retired 2027-01-05)", "`none`", "<sync repo / none>", ""):
            self.assertTrue(m.unset(v), v)
        for v in ("E:/sync/laptop-files", "nonesuch-repo"):
            self.assertFalse(m.unset(v), v)

    def test_a_blank_value_never_takes_the_next_line(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("startup", ENGINE / "core" / "scripts" / "startup.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        self.assertEqual(m.field("- Name:\n- Role: PM\n", "Name"), "")
        self.assertEqual(m.field("- Name: Sam\n- Role: PM\n", "Name"), "Sam")


class HookEntryTest(unittest.TestCase):
    def test_project_settings_run_startup_on_session_start(self):
        settings = json.loads((ENGINE / ".claude" / "settings.json").read_text("utf-8"))
        groups = settings["hooks"]["SessionStart"]
        self.assertEqual(len(groups), 1)
        self.assertIn("startup", groups[0]["matcher"].split("|"))
        hook = groups[0]["hooks"][0]
        self.assertEqual(hook["type"], "command")
        self.assertRegex(hook["command"], r'^bash ".*\.claude/hooks/startup\.sh"$')
        self.assertLessEqual(hook["timeout"], 60)
        # The wrapper runs startup.py with the first working Python, and exits 0 without one.
        wrapper = (ENGINE / ".claude" / "hooks" / "startup.sh").read_text("utf-8")
        self.assertIn("core/scripts/startup.py", wrapper)
        for launcher in ("py -3", "python3", "python"):
            self.assertIn(launcher, wrapper)

    def test_wrapper_without_python_says_what_to_read(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        env = {k: v for k, v in os.environ.items() if k.upper() != "PATH"}
        env["PATH"] = str(pathlib.Path(bash).parent)
        r = subprocess.run([bash, str(ENGINE / ".claude" / "hooks" / "startup.sh")], input="{}",
                           capture_output=True, text=True, env=env, timeout=30)
        if "PM Brain startup load" in r.stdout:
            self.skipTest("a Python sits next to bash here")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no Python 3.9+ found", r.stdout)
        self.assertIn("INDEX.md", r.stdout)

    def test_wrapper_passes_over_an_old_python(self):
        # An old python3 first on PATH, as on macOS: it runs, but fails the version test. A good one stands
        # later. The hook input reaches startup.py.
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(rmtree, tmp, ignore_errors=True)
        for name, body in (("old", 'case "$*" in *version_info*) exit 1 ;; esac'),
                           ("new", 'case "$*" in *startup.py*) echo "ran with $(cat)" ;; esac')):
            (tmp / name).mkdir()
            (tmp / name / "python3").write_bytes(f"#!/usr/bin/env bash\n{body}\n".encode())
            (tmp / name / "python3").chmod(0o755)
        env = {k: v for k, v in os.environ.items() if k.upper() != "PATH"}
        env["PATH"] = os.pathsep.join([str(tmp / "old"), str(tmp / "new"), str(pathlib.Path(bash).parent)])
        if subprocess.run([bash, "-c", "command -v py"], capture_output=True, env=env).returncode == 0:
            self.skipTest("a py launcher sits next to bash here")
        r = subprocess.run([bash, str(ENGINE / ".claude" / "hooks" / "startup.sh")], input='{"source": "startup"}',
                           capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ran with {"source": "startup"}'), r.stderr)

    def test_wrapper_without_python_prints_nothing_when_startup_is_off(self):
        # docs/install.md § Startup: with PM_BRAIN_STARTUP=off the hook prints nothing; /load, which
        # runs the same wrapper with no hook input, still says what to read.
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        env = {k: v for k, v in os.environ.items() if k.upper() != "PATH"}
        env.update({"PATH": str(pathlib.Path(bash).parent), "PM_BRAIN_STARTUP": "off"})
        go = lambda text: subprocess.run([bash, str(ENGINE / ".claude" / "hooks" / "startup.sh")], input=text,
                                         capture_output=True, text=True, env=env, timeout=30)
        load = go("")
        if "no Python 3.9+ found" not in load.stdout:
            self.skipTest("a Python sits next to bash here")
        r = go('{"hook_event_name": "SessionStart", "source": "startup"}')
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def test_open_pipe_with_no_input_does_not_hang(self):
        # A bare run from a tool gets a pipe that never closes; startup must not wait on it.
        # Output goes to DEVNULL: an undrained stdout pipe blocks the child once the load text
        # passes the pipe buffer (4 KB on Windows), which reads as a hang that is not startup's.
        p = subprocess.Popen([sys.executable, str(ENGINE / "core" / "scripts" / "startup.py"), "--offline"],
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            p.wait(timeout=20)
        finally:
            if p.poll() is None:
                p.kill()
            p.stdin.close()
        self.assertEqual(p.returncode, 0)


class OutsideCopiesTest(unittest.TestCase):
    """After the engine folders moved into core/: copies in ~/.claude that still name the old paths."""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("startup_outside", ENGINE / "core" / "scripts" / "startup.py")
        self.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.m)
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-outside-"))
        self.brain = self.tmp / "brain"
        self.home = self.tmp / "home"
        self.claude = self.home / ".claude"
        (self.brain / "core" / "skills" / "notes").mkdir(parents=True)
        (self.brain / "core" / "scripts").mkdir(parents=True)
        (self.brain / "core" / "mods" / "gate" / ".claude-plugin").mkdir(parents=True)
        (self.brain / "core" / "mods" / "gate" / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": "gate", "version": "0.1.1"}), encoding="utf-8")
        (self.brain / ".claude-plugin").mkdir()
        (self.brain / ".claude-plugin" / "marketplace.json").write_text(json.dumps(
            {"name": "pmind", "plugins": [{"name": "gate", "source": "./core/mods/gate"}]}), encoding="utf-8")
        self.claude.mkdir(parents=True)

    def tearDown(self):
        rmtree(self.tmp, ignore_errors=True)

    def record(self, items):
        key = self.brain.resolve().as_posix()
        (self.claude / "pm-brain-installs.json").write_text(json.dumps({"brains": {key: {"items": items}}}),
                                                            encoding="utf-8")

    def lines(self):
        return self.m.outside_copies(self.brain, self.home)

    def test_nothing_outside_says_nothing(self):
        self.assertEqual(self.lines(), [])

    def test_stub_to_the_old_skills_folder_names_the_install_command(self):
        self.record({"skills/notes/SKILL.md": {"stub": True, "source": (self.brain / "skills/notes/SKILL.md").as_posix()}})
        out = self.lines()
        self.assertEqual(len(out), 1)
        self.assertIn("core/scripts/install.py --claude-home", out[0])

    def test_command_copy_naming_an_old_path_is_stale_and_a_current_one_is_not(self):
        (self.claude / "commands").mkdir()
        self.record({"commands/load.md": {"kind": "file"}})
        (self.claude / "commands" / "load.md").write_text("Run py -3 core/scripts/startup.py\n", encoding="utf-8")
        self.assertEqual(self.lines(), [])
        (self.claude / "commands" / "load.md").write_text("Run py -3 scripts/startup.py\n", encoding="utf-8")
        self.assertIn("--claude-home", self.lines()[0])

    def test_claude_config_dir_is_where_the_copies_are_read(self):
        self.record({"skills/notes": {"source": (self.brain / "skills" / "notes").as_posix()}})
        old = os.environ.get("CLAUDE_CONFIG_DIR")
        os.environ["CLAUDE_CONFIG_DIR"] = str(self.claude)
        try:
            self.assertEqual(len(self.m.outside_copies(self.brain)), 1)
        finally:
            os.environ.pop("CLAUDE_CONFIG_DIR") if old is None else os.environ.update(CLAUDE_CONFIG_DIR=old)

    def test_old_layout_brain_is_left_alone(self):
        (self.brain / "skills").mkdir()
        (self.brain / "scripts").mkdir()
        self.record({"skills/notes/SKILL.md": {"stub": True, "source": (self.brain / "gone").as_posix()}})
        self.assertEqual([l for l in self.lines() if "claude-home" in l], [])

    def test_installed_mod_older_than_the_brain_copy_names_mod_versions(self):
        (self.claude / "plugins").mkdir()
        (self.claude / "plugins" / "known_marketplaces.json").write_text(json.dumps(
            {"pmind": {"source": {"source": "directory", "path": str(self.brain)}}}), encoding="utf-8")
        plugins = self.claude / "plugins" / "installed_plugins.json"
        plugins.write_text(json.dumps({"plugins": {"gate@pmind": [{"version": "0.1.0"}]}}), encoding="utf-8")
        out = self.lines()
        self.assertEqual(len(out), 1)
        self.assertIn("gate", out[0])
        self.assertIn("core/scripts/mod_versions.py --fix", out[0])
        plugins.write_text(json.dumps({"plugins": {"gate@pmind": [{"version": "0.1.1"}]}}), encoding="utf-8")
        self.assertEqual(self.lines(), [])

    def test_marketplace_of_another_folder_is_not_compared(self):
        (self.claude / "plugins").mkdir()
        (self.claude / "plugins" / "known_marketplaces.json").write_text(json.dumps(
            {"pmind": {"source": {"source": "directory", "path": str(self.tmp / "other")}}}), encoding="utf-8")
        (self.claude / "plugins" / "installed_plugins.json").write_text(json.dumps(
            {"plugins": {"gate@pmind": [{"version": "9.9.9"}]}}), encoding="utf-8")
        self.assertEqual(self.lines(), [])


def rule(globs, body):
    return "---\nloads_on:\n" + "".join(f'  - "{g}"\n' for g in globs) + "---\n\n" + body


class StartListsTest(unittest.TestCase):
    """The top recurring rules and the brain's commits, moved here from the context mod with the
    same text and config keys (rulesRoots, commits.skip, checks.commits.rule)."""

    CONFIG = {"rulesRoots": ["rules"], "commits": {"skip": ["^autosave: (snapshot|copy)", "^Weekly digest:", "^Tidy"]},
              "checks": {"commits": {"rule": "rules/general/how-i-work.md § Tie work to the active project"}}}
    FILES = {
        "rules/general/owner-text.md": rule(["index"], "## Faithful copy\n\nMatch the original.\nRecurred: 2026-10-28, 2026-10-29, 2026-11-02\n\n## Quotes\n\nRecurred: 2026-11-01"),
        "rules/writing/voice.md": rule(["drafts/**"], "## Tightening\n\nRecurred: 2026-11-01, 2026-11-05, 2026-11-05, 2026-11-20\n"),
        "rules/writing/voice.full.md": "## Tightening\n\nRecurred: 2026-11-01, 2026-11-05, 2026-11-05, 2026-11-20, 2026-11-21\n",
        "rules/archive/old.md": rule(["drafts/**"], "## Old\n\nRecurred: 2026-01-01, 2026-01-02, 2026-01-03, 2026-01-04, 2026-01-05, 2026-01-06"),
    }

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("startup_lists", STARTUP)
        self.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.m)
        self.brain = tmpdir()
        if not KEEP:
            self.addCleanup(rmtree, self.brain, True)
        for rel, text in self.FILES.items():
            f = self.brain / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")

    def test_top_recurring_rules_same_text_as_the_mod(self):
        self.assertEqual(self.m.recurring_line(self.brain, self.CONFIG),
                         "RECURRING CORRECTIONS, top 3 by Recurred count (read the file before work it covers): "
                         "Tightening (rules/writing/voice.md § Tightening); Faithful copy (rules/general/owner-text.md "
                         "§ Faithful copy); Quotes (rules/general/owner-text.md § Quotes)")
        self.assertIsNone(self.m.recurring_line(self.brain, {}))  # no rulesRoots: .claude/rules, absent

    def test_top_5_only_most_dates_first_the_latest_date_breaking_a_tie(self):
        rules = [(f"r/f{i}.md", f"## R{i}\n\nRecurred: " + ", ".join(f"2026-11-0{d + 1 + i % 2}" for d in range(i % 3 + 1)))
                 for i in range(7)]
        top = self.m.recurring(rules)
        self.assertEqual([r["count"] for r in top], [3, 3, 2, 2, 1])
        self.assertEqual([r["path"] for r in top[:2]], ["r/f5.md", "r/f2.md"])

    def test_a_date_inside_a_note_is_not_a_correction(self):
        top = self.m.recurring([("r/a.md", "## A\n\nRecurred: 2026-11-11 (reopened (again); first seen 2026-10-23), 2026-11-12\n")])
        self.assertEqual((top[0]["count"], top[0]["latest"]), (2, "2026-11-12"))

    def test_commits_cap_at_15_lines(self):
        many = "\n".join(f"c{i} commit {i}" for i in range(45))
        t = self.m.commits_block(self.brain, {}, many)
        self.assertIn("c14 commit 14", t)
        self.assertNotIn("c15 commit", t)
        self.assertIn("...and 30 more", t)
        self.assertIsNone(self.m.commits_block(self.brain, {}, "\n"))

    def test_commits_skip_and_rule_same_text_as_the_mod(self):
        log = "\n".join(["aaaa001 autosave: snapshot notes, b.md", "aaaa002 autosave: copy 2 files", "aaaa003 Weekly digest: 6 items",
                         "aaaa004 Tidy old drafts", "aaaa005 Reminder copy uses the booking time zone"])
        t = self.m.commits_block(self.brain, self.CONFIG, log)
        self.assertEqual(t, "BRAIN COMMITS SINCE YESTERDAY (git log --since=yesterday --oneline, automatic commits left out). "
                            "Before scoping a research ask, find the project it feeds here and answer for "
                            "that project (rules/general/how-i-work.md § Tie work to the active project):\n"
                            "aaaa005 Reminder copy uses the booking time zone")
        self.assertIsNone(self.m.commits_block(self.brain, self.CONFIG, "aaaa001 autosave: snapshot b.md"))
        self.assertIn("aaaa004", self.m.commits_block(self.brain, {"commits": {"skip": ["(bad"]}}, log))

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_commits_leave_out_the_deploy_and_the_pmind_history(self):
        def g(*args):
            return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", "-C",
                                   str(self.brain), *args], check=True, capture_output=True, text=True).stdout.strip()
        g("init", "-q", "-b", "main")
        for msg in ("pmind fix one", "pmind fix two", "Deploy the brain: brain/ becomes the root"):
            g("commit", "-q", "--allow-empty", "-m", msg)
        deploy = g("rev-parse", "HEAD")
        g("commit", "-q", "--allow-empty", "-m", "My first note")
        t = self.m.commits_block(self.brain, {})   # no upstream ref yet: only the deploy commit cuts the history
        self.assertIn("My first note", t)
        self.assertNotRegex(t, "pmind fix|Deploy the brain")
        later = g("commit-tree", f"{deploy}^{{tree}}", "-p", deploy, "-m", "pmind fix three")
        g("update-ref", "refs/remotes/upstream/main", later)
        g("merge", "-q", "--no-edit", later)
        t = self.m.commits_block(self.brain, {})
        self.assertIn("My first note", t)
        self.assertNotRegex(t, "pmind fix|Deploy the brain")

    @unittest.skipUnless(HAS_GIT, "git not on PATH")
    def test_startup_and_clear_print_both_lists_after_the_reads(self):
        b = Brain()
        self.addCleanup(b.cleanup)
        for rel, text in self.FILES.items():
            f = b.root / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        (b.root / "brain.config.json").write_text(json.dumps(self.CONFIG), encoding="utf-8")
        b.commit("Rules with Recurred lines")
        for source in ("startup", "clear"):
            out = b.run(stdin=json.dumps({"source": source}))[1]
            self.assertIn("RECURRING CORRECTIONS, top 3", out)
            self.assertIn("BRAIN COMMITS SINCE YESTERDAY", out)
            self.assertIn("Rules with Recurred lines", out)
            self.assertLess(out.index("RECURRING CORRECTIONS"), out.index("BRAIN COMMITS"))
        full = b.run()[1]
        self.assertLess(full.index("BRAIN COMMITS"), full.index("First message a task"))

    def test_not_a_git_repo_prints_no_commits(self):
        b = Brain(git=False)
        self.addCleanup(b.cleanup)
        self.assertNotIn("BRAIN COMMITS", b.run()[1])


HANDOFF = """# Session handoff

What each saved session left for the next one; /save adds a note.

## 2027-02-08 17:05 Pricing FAQ
- Done: sections 1 to 3
- Next: section 4
## 2027-02-09 9:30 Onboarding email
- Next: write option B
## 2027-02-10 08:15 Churn table
- Done: the table
- Open: one
- Open: two
- Open: three
- Open: four
- Open: six, past the cap
## 2027-02-01 10:00 Oldest note
- Next: nothing
## Not a note
- stray line
"""


class HandoffTest(unittest.TestCase):
    def test_newest_three_newest_first_capped_on_startup_and_clear(self):
        b = Brain()
        self.addCleanup(b.cleanup)
        (b.root / "knowledge" / "org" / "handoff.md").write_text(HANDOFF, encoding="utf-8")
        b.commit("Handoff")
        for source in ("startup", "clear", "compact"):
            out = b.run(stdin=json.dumps({"source": source}))[1]
            self.assertIn("LAST SESSION HANDOFFS (knowledge/org/handoff.md, the 3 newest", out)
            heads = [l for l in out.split("\n") if l.startswith("## ")]
            self.assertEqual(heads, ["## 2027-02-10 08:15 Churn table", "## 2027-02-09 9:30 Onboarding email",
                                     "## 2027-02-08 17:05 Pricing FAQ"])
            self.assertIn("- Open: four", out)
            self.assertNotIn("past the cap", out)
            self.assertNotIn("Oldest note", out)
            self.assertNotIn("stray line", out)
            self.assertLess(out.index("BRAIN COMMITS"), out.index("LAST SESSION HANDOFFS"))
        full = b.run()[1]
        self.assertLess(full.index("LAST SESSION HANDOFFS"), full.index("First message a task"))
        self.assertIn("the newest handoff note's next step, one line", full)

    def test_no_file_or_no_note_prints_no_block(self):
        b = Brain()
        self.addCleanup(b.cleanup)
        self.assertNotIn("LAST SESSION HANDOFFS", b.run()[1])
        (b.root / "knowledge" / "org" / "handoff.md").write_text("# Session handoff\n\nNone yet.\n", encoding="utf-8")
        self.assertNotIn("LAST SESSION HANDOFFS", b.run()[1])

    def test_works_outside_git(self):
        b = Brain(git=False)
        self.addCleanup(b.cleanup)
        (b.root / "knowledge" / "org" / "handoff.md").write_text(HANDOFF, encoding="utf-8")
        self.assertIn("## 2027-02-10 08:15 Churn table", b.run()[1])


if __name__ == "__main__":
    unittest.main()
