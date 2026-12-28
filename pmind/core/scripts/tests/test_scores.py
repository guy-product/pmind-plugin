"""Tests for core/scripts/scores.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, shutil, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _fixture import rmtree  # noqa: E402  also clears the user's git settings
sys.path.insert(0, str(HERE.parent))

import scores as S  # noqa: E402

TODAY = "2026-12-17"


def row(cid, tiers):
    return {"id": cid, "tiers": tiers, "match": "pattern", "patterns": ["zzz"], "message": "m",
            "source": "test", "rule": "core/rules/a.md § A"}


def fire(date, check, mod="ship", answer="warn", detail=None):
    d = {"date": f"{date}T10:00:00.000Z", "machine": "M", "platform": "windows", "mod": mod, "check": check,
         "answer": answer}
    if detail:
        d["detail"] = detail
    return json.dumps(d)


PERSONAL = """# Personal

## Cadence settings

- Work week: Sunday to Thursday
{stale}

## Skill rules

| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |
| --- | --- | --- | --- | --- | --- |
| save | none | none | | | `personal/lessons/save.md` |
| stress | essay | none | `personal/stress/checks/essay.md` | `personal/stress/runs.md` | |
| <skill> | <kind> | <folder> | <path> | <path> | <path> |
"""

LESSONS = """# Lessons: save

<!-- <date> | <step> | <what happened> | <rule it implies> | count N helpful H harmful M last YYYY-MM-DD [in skill] -->
<!--
2026-01-01 | 1 | inside a comment | not a lesson | count 9
-->

date | step | what happened | rule | count
2026-12-01 | 1 Route | old style seen twice | old rule twice | count 2
2026-12-02 | 2 Stage | new style hurt | harmful rule | count 1 helpful 1 harmful 2 last 2026-12-10
2026-12-03 | 3 Commit | new style good | promoted rule | count 3 helpful 3 harmful 0 last 2026-12-15 in skill
2026-08-01 | 1 Route | one old line | lonely rule | count 1
2026-12-04 | 1 Route | broken line with no count | nothing
2026-12-05 | 2 Stage | ready new style | ready rule | count 2 helpful 2 harmful 0 last 2026-12-16
"""


class ScoresTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "brain"
        self.cdir = self.tmp / "claude"
        self.root.mkdir()
        self.cdir.mkdir()
        self.put("brain.config.json", json.dumps({
            "brainRoot": ".", "layers": {"person": "personal", "company": "company"},
            "rulesRoots": ["personal/rules"], "fires": {"dir": ".pm-brain/mod-fires"}}))
        self.put("checks.json", json.dumps({"checks": [
            row("em-dash", {"ship": "block"}), row("em-dash", {"reply": "block"}) | {"group": "reply"},
            row("slack-send", {"send": "block"}), row("never-words", {"ship": "warn"}),
            row("old-one", {"ship": "warn"})]}))
        self.put("personal/PERSONAL.md", PERSONAL.format(stale=""))
        self.put("company/COMPANY.md", "# Company\n\n## Skill rules\n\n| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |\n| --- | --- | --- | --- | --- | --- |\n| <skill> | <kind> | <folder> | <path> | <path> | <path> |\n")
        self.settings({"context@pmind": True, "gate@pmind": False})

    def tearDown(self):
        rmtree(self.tmp, ignore_errors=True)

    def put(self, rel, text, root=None):
        p = (root or self.root) / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")
        return p

    def settings(self, plugins):
        self.put("settings.json", json.dumps({"enabledPlugins": plugins}), root=self.cdir)

    def run_main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            code = S.main([args[0], "--brain", str(self.root), "--claude-dir", str(self.cdir), "--today", TODAY, *args[1:]]
                          if args and args[0] in ("score", "prune") else list(args))
        return code, buf.getvalue()

    def score(self):
        b = S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir)
        return S.score(b)

    def find(self, res, section, start):
        hits = [i for i in res["sections"][section] if i["item"].startswith(start)]
        self.assertTrue(hits, f"{start} not in {section}: {[i['item'] for i in res['sections'][section]]}")
        return hits[0]

    def test_rows_of_a_gate_turned_off_are_left_out_with_no_merged_checks_file(self):
        import os
        from unittest import mock
        (self.root / "checks.json").unlink()
        self.put("company/checks.json", json.dumps({"version": 1, "checks": [
            {"id": i, "tiers": {"ship": "warn"}, "match": "pattern", "patterns": ["x"], "message": "m",
             "rule": "core/rules/writing.md § Writing", "source": "test"} for i in ("meta-scan", "em-dash")]}))
        self.put("home/.claude/pm-brain.json", json.dumps({
            "brainConfig": (self.root / "brain.config.json").as_posix(),
            "gates": {"publish-checks": {"state": "off", "date": "2026-11-29"}}}), root=self.tmp)
        with mock.patch.dict(os.environ, {"PM_BRAIN_HOME": str(self.tmp / "home")}):
            b = S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir)
            self.assertEqual([r["id"] for r in S.check_rows(b)], ["em-dash"], b.notes)

    # ---------- fire logs ----------

    def test_both_fire_dirs_read_and_identical_lines_counted_once(self):
        same = fire("2026-12-10", "em-dash")
        self.put(".pm-brain/mod-fires/2026-12.jsonl", same + "\n" + fire("2026-12-11", "em-dash", answer="block") + "\n")
        self.put("mod-fires/2026-12.jsonl", same + "\nnot json\n"
                 + json.dumps({"ts": "2026-12-12T00:00:00Z", "mod": "ship", "check": "em-dash", "result": "warn"}) + "\n",
                 root=self.cdir)
        res = self.score()
        self.assertEqual(res["fires"]["duplicates"], 1)
        self.assertEqual(res["fires"]["lines"], 3)
        self.assertEqual(res["skips"].get("fire lines"), 1)
        it = self.find(res, "Pattern checks", "em-dash")
        self.assertEqual(it["uses"], "3 (block 1, warn 2)")
        self.assertEqual(it["last"], "2026-12-12")

    def test_fire_files_before_the_window_are_not_read(self):
        self.put(".pm-brain/mod-fires/2026-08.jsonl", fire("2026-08-10", "em-dash") + "\n")
        self.assertEqual(self.score()["fires"]["files"], 0)

    def test_fire_lines_count_on_the_owners_own_day(self):
        import datetime as dt
        lines = []
        for h in (0, 23):       # first and last hour of today here: another UTC day in most time zones
            when = dt.datetime.fromisoformat(f"{TODAY}T{h:02d}:30:00").astimezone().astimezone(dt.timezone.utc)
            lines.append(json.dumps({**json.loads(fire(TODAY, f"c{h}")), "date": when.strftime("%Y-%m-%dT%H:%M:%S.000Z")}))
        self.put(".pm-brain/mod-fires/2026-12.jsonl", "\n".join(lines) + "\n")
        fires, _ = S.read_fires(S.Brain(self.root, dt.date.fromisoformat(TODAY), 3, self.cdir))
        self.assertEqual([f["date"].isoformat() for f in fires], [TODAY, TODAY])

    def test_corrections_cover_the_week_before_a_short_window(self):
        self.put(".pm-brain/mod-fires/2026-11.jsonl", fire("2026-11-28", "correction", "context", "allow") + "\n"
                 + fire("2026-11-20", "correction", "context", "allow") + "\n")
        for months in ("1", "3"):
            self.assertEqual(self.run_main("score", "--months", months, "--today", "2026-12-02")[0], 0)
            row = self.history_rows()[-1]
            self.assertEqual(dict(zip(S.HISTORY_COLS, [c.strip() for c in row.strip("|").split("|")]))["Corrections"], "1", months)
        b = S.Brain(self.root, S.dt.date(2026, 12, 2), 1, self.cdir)
        self.assertEqual((S.read_fires(b)[0], S.read_fires(b)[1]["lines"]), ([], 0))

    # ---------- pattern checks ----------

    def test_check_verdicts(self):
        self.put(".pm-brain/mod-fires/2026-10.jsonl", fire("2026-10-01", "old-one") + "\n")
        runs = [fire(f"2026-11-{d:02d}", "ship-run", answer="allow") for d in range(1, 11)]
        self.put(".pm-brain/mod-fires/2026-12.jsonl", "\n".join([fire("2026-12-15", "em-dash")] + runs) + "\n")
        res = self.score()
        self.assertEqual(self.find(res, "Pattern checks", "em-dash")["verdict"], "healthy")
        self.assertIn("reply", self.find(res, "Pattern checks", "em-dash")["item"])
        self.assertEqual(self.find(res, "Pattern checks", "old-one")["verdict"], "stale")
        self.assertEqual(self.find(res, "Pattern checks", "never-words")["verdict"], "unused")
        self.assertEqual(self.find(res, "Pattern checks", "slack-send")["verdict"], "not measured (tier not running)")
        self.assertFalse([i for i in res["sections"]["Pattern checks"] if "ship-run" in i["item"]])

    def test_ship_only_check_is_unused_only_after_enough_ship_runs(self):
        self.put(".pm-brain/mod-fires/2026-10.jsonl", fire("2026-10-01", "old-one") + "\n")
        verdict = lambda: self.find(self.score(), "Pattern checks", "never-words")["verdict"]
        self.assertEqual(verdict(), "not measured (no ship-run lines: ship.py runs not counted yet)")
        runs = [fire(f"2026-12-{d:02d}", "ship-run", answer="allow") for d in range(1, 4)]
        self.put(".pm-brain/mod-fires/2026-12.jsonl", "\n".join(runs) + "\n")
        self.assertEqual(verdict(), "not measured (3 ship runs, fewer than 10)")
        runs = [fire(f"2026-12-{d:02d}", "ship-run", answer="allow") for d in range(1, 11)]
        self.put(".pm-brain/mod-fires/2026-12.jsonl", "\n".join(runs) + "\n")
        self.assertEqual(verdict(), "unused")
        self.put(".pm-brain/mod-fires/2026-12.jsonl", "\n".join(runs + [fire("2026-12-12", "never-words")]) + "\n")
        self.assertEqual(verdict(), "healthy")

    def test_short_fire_log_is_not_measured_and_no_settings_is_unknown(self):
        self.put(".pm-brain/mod-fires/2026-12.jsonl", fire("2026-12-10", "em-dash") + "\n")
        (self.cdir / "settings.json").unlink()
        res = self.score()
        self.assertEqual(self.find(res, "Pattern checks", "never-words")["verdict"],
                         "not measured (no ship-run lines: ship.py runs not counted yet)")
        self.assertTrue(self.find(res, "Pattern checks", "slack-send")["verdict"].startswith("not measured (mod state unknown"))
        self.assertFalse([i for s in S.SECTIONS for i in res["sections"][s] if "dead" in i["verdict"]])

    # ---------- rule files and items ----------

    def rules(self):
        self.put("personal/rules/a.md", "---\nloads_on: drafts/**\n---\n# A\n\n## M/one\n\nRecurred: 2026-11-01, 2026-11-05\n\n### Sub\n\nRecurred: 2026-11-09\n")
        self.put("personal/rules/b.md", "---\nloads_on: knowledge/**\n---\n# B\n")
        self.put("personal/rules/c.md", "---\nloads_on: index\n---\n# C\n")
        self.put("core/rules/d.md", "---\nloads_on: decisions/**\n---\n# D\n\n## M/two\n\nRecurred: 2026-12-01\nRecurred: 2026-12-02 (pick 3 of the 2026-12-17 run; first seen (2026-10-01))\n")
        self.put("personal/rules/archive/e.md", "---\nloads_on: x/**\n---\n")

    def test_rule_file_verdicts(self):
        self.rules()
        self.put(".pm-brain/mod-fires/2026-11.jsonl",
                 fire("2026-11-01", "loader", "context", "allow", "personal/rules/a.md") + "\n")
        self.put(".pm-brain/mod-fires/2026-12.jsonl",
                 fire("2026-12-16", "loader", "context", "allow", "personal/rules/a.md") + "\n")
        res = self.score()
        a = self.find(res, "Rule files", "personal/rules/a.md")
        self.assertEqual((a["uses"], a["last"], a["verdict"]), ("2", "2026-12-16", "healthy"))
        self.assertEqual(self.find(res, "Rule files", "personal/rules/b.md")["verdict"], "unused")
        self.assertIn("index or judgment only", self.find(res, "Rule files", "personal/rules/c.md")["verdict"])
        self.assertIn("outside the rules roots", self.find(res, "Rule files", "core/rules/d.md")["verdict"])
        self.assertFalse([i for i in res["sections"]["Rule files"] if "archive" in i["item"]])
        self.assertEqual(res["sections"]["Rule files"][0]["verdict"], "unused")  # worst first

    def test_rule_files_with_a_short_loader_log_or_context_off(self):
        self.rules()
        self.put(".pm-brain/mod-fires/2026-12.jsonl",
                 fire("2026-12-10", "loader", "context", "allow", "personal/rules/a.md") + "\n")
        res = self.score()
        self.assertEqual(self.find(res, "Rule files", "personal/rules/b.md")["verdict"], "not measured (loader log covers 7 days)")
        self.settings({"context@pmind": False})
        self.assertEqual(self.find(self.score(), "Rule files", "personal/rules/b.md")["verdict"], "not measured (tier not running)")

    def test_rule_items_from_recurred_lines(self):
        self.rules()
        res = self.score()
        one = self.find(res, "Rule items", "personal/rules/a.md § M/one")
        self.assertEqual((one["uses"], one["last"]), ("2 corrections", "2026-11-05"))
        self.assertEqual(self.find(res, "Rule items", "personal/rules/a.md § Sub")["uses"], "1 correction")
        self.assertEqual(self.find(res, "Rule items", "core/rules/d.md § M/two")["uses"], "2 corrections")

    def test_recurred_line_indented_under_a_check_counts(self):
        self.put("personal/rules/t.md", "## Ticket checks\n\n1. Every ticket names its owner\n"
                 "   Recurred: 2026-12-10, 2026-12-12, 2026-12-15 (applied 2026-12-16)\n")
        res = self.score()
        self.assertEqual(self.find(res, "Rule items", "personal/rules/t.md § Ticket checks")["verdict"], "keeps breaking")
        self.assertEqual(res["trend"]["recurred"], 3)

    # ---------- lessons ----------

    def test_a_commands_run_log_is_not_a_lessons_file(self):
        self.put(".claude/commands/lessons/go.md", LESSONS)
        self.put(".claude/commands/lessons/go-runs.md", "# Runs: go\n\n2026-12-15 | applied | x#12345678 | session a skill go\n")
        self.put(".claude/commands/lessons/dry-runs.md", LESSONS)    # a command of that name, no run log
        names = [f.name for f in S.lessons_files(S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir))]
        self.assertEqual(sorted(names), ["dry-runs.md", "go.md"])

    def test_json_prints_any_letter_to_a_pipe(self):
        import os, subprocess
        self.put("personal/lessons/save.md", LESSONS.replace("ready rule", "use A \u2192 B"))
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
        r = subprocess.run([sys.executable, "-B", str(HERE.parent / "scores.py"), "score", "--json", "--today", TODAY,
                            "--brain", str(self.root), "--claude-dir", str(self.cdir)],
                           capture_output=True, env={**env, "PYTHONIOENCODING": "", "PYTHONCOERCECLOCALE": "0", "LC_ALL": "C"})
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace")[-300:])
        self.assertIn("A \u2192 B", r.stdout.decode("utf-8"))

    def test_lessons_both_formats_and_verdicts(self):
        self.put("personal/lessons/save.md", LESSONS)
        self.put("core/skills/demo/lessons.md", "# Lessons\n\n- a free bullet\n- another\n")
        res = self.score()
        rows = {i["item"].split(" ", 1)[1]: i for i in res["sections"]["Lessons"] if ":" in i["item"].split(" ")[0]}
        self.assertNotIn("not a lesson", rows)
        self.assertEqual((rows["old rule twice"]["helpful"], rows["old rule twice"]["harmful"]), ("", ""))
        self.assertEqual(rows["old rule twice"]["verdict"], "promote")
        self.assertEqual(rows["harmful rule"]["verdict"], "harmful")
        self.assertEqual(rows["promoted rule"]["verdict"], "healthy")
        self.assertEqual(rows["lonely rule"]["verdict"], "stale")
        self.assertEqual(rows["ready rule"]["verdict"], "promote")
        self.assertEqual(rows["ready rule"]["last"], "2026-12-16")
        self.assertEqual(res["skips"]["lesson lines"], 1)
        self.assertEqual(self.find(res, "Lessons", "core/skills/demo/lessons.md")["verdict"],
                         "not measured (unscored format, 2 bullets)")
        self.assertEqual(res["sections"]["Lessons"][0]["verdict"], "harmful")

    def test_lessons_stale_after_setting(self):
        self.put("personal/PERSONAL.md", PERSONAL.format(stale="- Prune stale after: 5 days"))
        self.put("personal/lessons/save.md", "2026-12-01 | 1 | x | used once long ago | count 1 helpful 1 harmful 0 last 2026-12-01\n")
        res = self.score()
        self.assertEqual(res["stale_days"], 5)
        self.assertEqual(res["sections"]["Lessons"][0]["verdict"], "stale")

    # ---------- stress ----------

    def test_stress_without_checks_field_counts_runs(self):
        self.put("personal/stress/runs.md", "<!-- 2026-01-01 | essay | x | sha256 a | pass | kept -->\n"
                 "2026-12-01 | essay | a | sha256 1 | pass | kept\n2026-12-02 | essay | b | sha256 2 | holes open 1 | owner call\n")
        it = self.find(self.score(), "Stress checks", "personal/stress/checks/essay.md (type essay")
        self.assertEqual((it["uses"], it["verdict"]), ("2 runs", "not measured (no checks field in 2 runs)"))

    def test_stress_checks_field_verdicts(self):
        self.put("personal/stress/checks/essay.md", "# Essay\n\n1. First check\n2. Second check\n3. Third check\n- T1. Template check\n")
        runs = [f"2026-12-0{d} | essay | a{d} | sha256 {d} | pass | kept | checks 1:dropped,2:kept" for d in range(1, 6)]
        runs.append("2026-12-06 | essay | bad | sha256 6 | pass | kept | checks 1:maybe")
        self.put("personal/stress/runs.md", "\n".join(runs) + "\n")
        res = self.score()
        self.assertEqual(self.find(res, "Stress checks", "personal/stress/checks/essay.md #1 ")["verdict"], "harmful")
        two = self.find(res, "Stress checks", "personal/stress/checks/essay.md #2 ")
        self.assertEqual((two["helpful"], two["harmful"], two["verdict"]), ("5", "0", "healthy"))
        self.assertEqual(self.find(res, "Stress checks", "personal/stress/checks/essay.md #3 ")["verdict"], "unused")
        self.assertEqual(self.find(res, "Stress checks", "personal/stress/checks/essay.md #T1")["verdict"], "unused")
        self.assertEqual(res["skips"]["stress checks fields"], 1)

    # ---------- commands ----------

    def snapshot(self):
        return {p.relative_to(self.tmp).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
                for p in self.tmp.rglob("*") if p.is_file()}

    def test_score_writes_only_the_scoreboard(self):
        self.put("personal/lessons/save.md", LESSONS)
        before = self.snapshot()
        code, out = self.run_main("score")
        self.assertEqual(code, 0)
        after = self.snapshot()
        self.assertEqual(set(after) - set(before), {"brain/knowledge/org/scores.md", "brain/" + S.HISTORY_REL})
        self.assertEqual({k for k in before if before[k] != after.get(k)}, set())
        text = (self.root / S.SCORES_REL).read_text("utf-8")
        self.assertIn("Generated 2026-12-17 by `core/scripts/scores.py score`. Do not edit by hand", text)
        for s in S.SECTIONS:
            self.assertIn(f"## {s}\n", text)
        self.assertIn("| Item | Uses | Helpful | Harmful | Last used | Verdict |", text)
        self.assertNotIn("\u2014", text)

    def test_prune_writes_two_files_ranked(self):
        self.put("personal/lessons/save.md", LESSONS)
        self.rules()
        line = "Read the checks file in full before every stress run starts today"
        self.put("personal/rules/f.md", "# F\n\n- " + line + "\n")
        self.put("core/rules/g.md", "# G\n\n" + line + ".\n\nSee [missing](nowhere/missing.md).\n")
        self.put(".pm-brain/mod-fires/2026-10.jsonl",
                 fire("2026-10-02", "loader", "context", "allow", "personal/rules/a.md") + "\n")
        before = self.snapshot()
        code, out = self.run_main("prune")
        self.assertEqual(code, 0, out)
        after = self.snapshot()
        self.assertEqual(set(after) - set(before), {"brain/knowledge/org/scores.md", "brain/drafts/2026-12-17-prune.md",
                                                    "brain/" + S.HISTORY_REL})
        self.assertEqual({k for k in before if before[k] != after.get(k)}, set())
        text = (self.root / "drafts/2026-12-17-prune.md").read_text("utf-8")
        items = [l for l in text.split("\n") if l[:1].isdigit()]
        kinds = [l.split(". ", 1)[1].split(":")[0] for l in items]
        order = ["harmful", "stale", "unused", "near-duplicate", "lesson merge", "dead cite", "over size budget", "promote"]
        self.assertEqual(kinds, sorted(kinds, key=order.index), kinds)
        for k in [k for k in order if k not in ("lesson merge", "over size budget")]:
            self.assertIn(k, kinds)
        self.assertTrue(all(l.count(" | ") == 2 for l in items), items)
        self.assertIn("merge into core/rules/g.md; personal/rules/f.md points to it", text)
        self.assertIn("nowhere/missing.md | fix cite", text)
        self.assertIn("promote into step 1 Route", text)
        self.assertTrue(text.rstrip().endswith(S.ENDING))

    def test_prune_lists_files_over_size_budget_and_changes_none(self):
        big = self.put("core/skills/big/SKILL.md", "s" * 12000)
        self.put("AGENTS.md", "a" * 20000)
        code, out = self.run_main("prune")
        self.assertEqual(code, 0, out)
        text = (self.root / "drafts/2026-12-17-prune.md").read_text("utf-8")
        items = [l for l in text.split("\n") if "over size budget" in l and l[:1].isdigit()]
        self.assertEqual(len(items), 2, items)
        self.assertIn("over size budget: always-loaded total | 5", items[0])
        self.assertIn("largest: AGENTS.md 5000", items[0])
        self.assertIn("over size budget: core/skills/big/SKILL.md | 3000 tokens, budget 2500 (skill; tokens = "
                      "characters / 4) | owner:", items[1])
        self.assertTrue(all(l.count(" | ") == 2 for l in items), items)
        self.assertIn("never cut automatically", items[1])
        self.assertEqual(big.read_text("utf-8"), "s" * 12000)

    # ---------- the trend file ----------

    def history_rows(self):
        text = (self.root / S.HISTORY_REL).read_text("utf-8")
        return [l for l in text.split("\n") if l.startswith("| 2")]

    def test_score_writes_one_trend_row_per_day(self):
        self.put("personal/lessons/save.md", LESSONS)
        self.put("personal/rules/r.md", "# R\n\n## Item\n\nRecurred: 2026-11-30, 2026-12-02, 2026-12-09\n")
        self.put("personal/stress/runs.md", "# Runs\n\n"
                 "2026-12-02 | essay | a | sha256 abc | holes open 3 | kept\n"
                 "2026-12-05 | essay | b | sha256 abd | pass | fixed\n"
                 "2026-11-28 | essay | c | sha256 abe | holes open 9 | kept\n"
                 "2026-12-06 | applied | personal/lessons/save.md:9\n")
        self.put(".pm-brain/mod-fires/2026-12.jsonl", "\n".join([fire("2026-12-03", "em-dash"), fire("2026-12-16", "em-dash", answer="block"),
                                                                 fire("2026-12-20", "em-dash")]) + "\n")
        self.put(".pm-brain/mod-fires/2026-11.jsonl", fire("2026-11-20", "em-dash") + "\n")
        self.assertEqual(self.run_main("score")[0], 0)
        rows = self.history_rows()
        self.assertEqual(len(rows), 1)
        cells = [c.strip() for c in rows[0].strip("|").split("|")]
        got = dict(zip(S.HISTORY_COLS, cells))
        self.assertEqual(got["Date"], "2026-12-17")
        res = self.score()
        for v, col in zip(S.VERDICTS, S.HISTORY_COLS[1:8]):
            self.assertEqual(got[col], str(res["counts"][v]))
        self.assertEqual((got["Lessons"], got["In skill"]), ("5", "1"))
        self.assertEqual((got["Recurred"], got["Stress runs"], got["Holes"], got["Fire lines"]), ("2", "2", "3", "2"))
        self.put("personal/stress/runs.md", "# Runs\n")
        self.assertEqual(self.run_main("score")[0], 0)
        rows = self.history_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(dict(zip(S.HISTORY_COLS, [c.strip() for c in rows[0].strip("|").split("|")]))["Stress runs"], "0")
        code, _ = self.run_main("score", "--today", "2026-12-18")
        self.assertEqual([r.split("|")[1].strip() for r in self.history_rows()], ["2026-12-17", "2026-12-18"])
        with contextlib.redirect_stdout(io.StringIO()):
            S.main(["score", "--brain", str(self.root), "--claude-dir", str(self.cdir), "--today", "2026-12-19",
                    "--out", str(self.tmp / "elsewhere.md")])
        self.assertEqual(len(self.history_rows()), 2)

    def test_context_code_rows_count_their_fires_and_rule_items_count_fires_naming_them(self):
        rule = "personal/rules/k.md § M/often"
        code = {"id": "reply-length", "tiers": {"reply": "warn"}, "match": "code", "in": "core/mods/context",
                "message": "m", "source": "test", "rule": rule}
        rows = json.loads((self.root / "checks.json").read_text("utf-8"))["checks"] + [code]
        self.put("checks.json", json.dumps({"checks": rows}))
        self.put("personal/rules/k.md", "# K\n\n## M/often\n\nRecurred: 2026-12-01, 2026-12-10, 2026-12-16\n")
        lines = [json.loads(fire(f"2026-12-{d:02d}", "reply-length", mod="context", answer="allow")) | {"rule": rule}
                 for d in (11, 12)]
        self.put(".pm-brain/mod-fires/2026-12.jsonl", "\n".join(json.dumps(x) for x in lines)
                 + "\n" + fire("2026-10-01", "loader", mod="context", answer="allow") + "\n")
        res = self.score()
        check = self.find(res, "Pattern checks", "reply-length")
        self.assertEqual(check["uses"], "2 (allow 2)")                    # context fires count; reply-check is off
        self.assertNotEqual(check["verdict"], "not measured (tier not running)")
        often = self.find(res, "Rule items", rule)
        self.assertEqual(often["uses"], "3 corrections, 2 fires")
        self.assertIn("2 check fires name it", often["why"])
        self.assertEqual(often["verdict"], "keeps breaking")

    def test_rule_item_with_three_recent_dates_keeps_breaking_and_leads_the_prune_list(self):
        self.put("personal/lessons/save.md", LESSONS)
        self.put("personal/rules/k.md", "# K\n\n## M/often\n\nRecurred: 2026-10-01, 2026-12-01, 2026-12-10 "
                 "(applied 2026-12-17, x pick 1, first seen 2026-11-20), 2026-12-16\n\n## M/old\n\n"
                 "Recurred: 2026-09-01, 2026-09-02, 2026-09-03, 2026-11-17\n\n## M/two\n\nRecurred: 2026-12-10, 2026-12-11\n")
        res = self.score()
        often = self.find(res, "Rule items", "personal/rules/k.md § M/often")
        self.assertEqual(often["verdict"], "keeps breaking")
        self.assertIn("2026-12-01, 2026-12-10, 2026-12-16", often["why"])
        self.assertNotIn("2026-11-20", often["why"])          # a date in a note is not a recurrence
        self.assertEqual(self.find(res, "Rule items", "personal/rules/k.md § M/old")["verdict"], "not measured (corrections, not uses)")
        self.assertEqual(self.find(res, "Rule items", "personal/rules/k.md § M/two")["verdict"], "not measured (corrections, not uses)")
        self.assertEqual(res["counts"]["keeps breaking"], 1)
        self.run_main("prune")
        text = (self.root / "drafts" / f"{TODAY}-prune.md").read_text("utf-8")
        first = next(l for l in text.split("\n") if l.startswith("1. "))
        self.assertTrue(first.startswith("1. keeps breaking: Rule items: personal/rules/k.md § M/often"), first)
        self.assertIn("2026-12-01, 2026-12-10, 2026-12-16", first)
        self.assertTrue(first.endswith("| needs a check or a sharper rule"), first)
        self.assertIn("Keeps breaking 1", (self.root / S.SCORES_REL).read_text("utf-8"))

    def test_history_counts_correction_fires_of_the_week_and_keeps_old_rows(self):
        self.put(S.HISTORY_REL, "# Scores history\n\n| Date | Harmful | Stale | Unused | Promote | Healthy | Not measured | Lessons | "
                 "In skill | Recurred | Stress runs | Holes | Fire lines |\n| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
                 "| 2026-12-06 | 0 | 0 | 0 | 0 | 21 | 129 | 21 | 2 | 0 | 0 | 0 | 16 |\n")
        self.put(".pm-brain/mod-fires/2026-12.jsonl", "\n".join([
            fire("2026-12-17", "correction", "context", "allow", "no, the other one"),
            fire("2026-12-11", "correction", "context", "allow", "too long"),
            fire("2026-12-12", "correction", "context", "warn"),
            fire("2026-12-10", "correction", "context", "allow", "a week and a day ago"),
            fire("2026-12-15", "fan-out", "context", "allow"),
            fire("2026-12-15", "correction", "reply-check", "warn")]) + "\n")
        self.assertEqual(self.run_main("score")[0], 0)
        text = (self.root / S.HISTORY_REL).read_text("utf-8")
        self.assertIn("| " + " | ".join(S.HISTORY_COLS) + " |", text)
        rows = {r.split("|")[1].strip(): dict(zip(S.HISTORY_COLS, [c.strip() for c in r.strip("|").split("|")]))
                for r in self.history_rows()}
        self.assertEqual(rows[TODAY]["Corrections"], "3")
        old = rows["2026-12-06"]
        self.assertEqual((old["Keeps breaking"], old["Harmful"], old["Healthy"], old["Fire lines"], old["Corrections"]),
                         ("", "0", "21", "16", ""))
        self.assertTrue(all(r.count("|") == len(S.HISTORY_COLS) + 1 for r in self.history_rows()))

    def test_history_backfill_from_git(self):
        import subprocess
        if shutil.which("git") is None:
            self.skipTest("no git")
        git = lambda *a, **kw: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=str(self.root),
                                              capture_output=True, text=True, env={**__import__("os").environ, **kw})
        git("init", "-q")
        self.put("personal/lessons/save.md", "# L\n\n2026-11-02 | 1 | a | rule one | count 1\n")
        git("add", "-A")
        git("commit", "-q", "-m", "one", GIT_AUTHOR_DATE="2026-11-03T10:00:00", GIT_COMMITTER_DATE="2026-11-03T10:00:00")
        self.put("personal/lessons/save.md", "# L\n\n2026-11-02 | 1 | a | rule one | count 1\n"
                 "2026-11-10 | 1 | b | rule two | count 1 in skill\n")
        git("add", "-A")
        git("commit", "-q", "-m", "two", GIT_AUTHOR_DATE="2026-11-12T10:00:00", GIT_COMMITTER_DATE="2026-11-12T10:00:00")
        code, out = self.run_main("history", "--backfill", "--since", "2026-11-01", "--brain", str(self.root),
                                  "--claude-dir", str(self.cdir), "--today", "2026-11-20", "--scratch", str(self.tmp / "s"))
        self.assertEqual(code, 0, out)
        self.assertIn("2026-11-01: no commit before it", out)
        rows = {r.split("|")[1].strip(): [c.strip() for c in r.strip("|").split("|")] for r in self.history_rows()}
        self.assertEqual(sorted(rows), ["2026-11-08", "2026-11-15"])
        self.assertEqual(rows["2026-11-08"][8:10], ["1", "0"])
        self.assertEqual(rows["2026-11-15"][8:10], ["2", "1"])

    # ---------- lesson merges and dead lesson cites ----------

    def test_prune_merges_lessons_in_one_file_and_across_files_and_flags_dead_cites(self):
        self.put("personal/lessons/save.md", "# Lessons: save\n\ndate | step | what | rule | count\n"
                 "2026-11-19 | 1 Route | two asks left | park leftover asks on the owner in waiting-on-me, add the done-log row | count 1\n"
                 "2026-11-19 | Save point | one call left | park the leftover call in waiting-on-me, outcome in the knowledge file | count 2\n"
                 "2026-11-26 | Save point | ticket pending | pending yes parks as one waiting-on-me line naming the ticket | count 1 helpful 1 harmful 0 last 2026-12-01\n"
                 "2026-11-25 | 1 Route | a lookup | a request list goes to its own file with an INDEX line | count 1\n")
        self.put("personal/PERSONAL.md", PERSONAL.format(stale="").replace(
            "| <skill> |", "| deck | none | none | | | `personal/lessons/deck.md` |\n| <skill> |"))
        self.put("personal/lessons/deck.md", "# Lessons: deck\n\n"
                 "2026-12-01 | 2 Build | copied slides | copy the last deck of the same kind slide for slide always | count 1\n"
                 "2026-12-02 | 2 Build | copied slides again | always copy the last deck of the same kind, slide for slide | count 1\n"
                 "2026-12-03 | 3 Fill | see `personal/gone.md` and keep.md | fill from tickets | count 1\n")
        self.put("knowledge/org/waiting-on-owner.md", "# Waiting\n")
        self.put("core/evals/baseline/save/fixtures/v3/waiting-on-owner.md", "# a fixture copy, sorts first\n")
        self.put("archive/old.md", "the list lived in waiting-on-me.md once; who-asked-for is a phrase\n")
        self.put("personal/keep.md", "x\n")
        code, out = self.run_main("prune")
        self.assertEqual(code, 0, out)
        text = (self.root / "drafts/2026-12-17-prune.md").read_text("utf-8")
        merges = [l for l in text.split("\n") if ". lesson merge: " in l]
        self.assertEqual(len(merges), 2, text)
        save = next(l for l in merges if "save.md" in l)
        self.assertIn("one rule in 3 lessons", save)
        self.assertIn("keep personal/lessons/save.md:5 as count 4 helpful 1 harmful 0; archive personal/lessons/save.md:6, "
                      "personal/lessons/save.md:4 verbatim", save)
        self.assertNotIn("save.md:7", save)
        deck = next(l for l in merges if "deck.md" in l)
        self.assertIn("keep personal/lessons/deck.md:4 as count 2", deck)
        self.assertIn("dead cite: personal/lessons/save.md:4 | lesson names waiting-on-me, no such file now; nearest "
                      "knowledge/org/waiting-on-owner.md | repoint to knowledge/org/waiting-on-owner.md", text)
        self.assertIn("dead cite: personal/lessons/deck.md:5 | lesson names personal/gone.md", text)
        self.assertNotIn("keep.md, no such", text)
        self.assertNotIn("who-asked-for", text)
        self.assertNotIn("done-log", text.split("lesson merge")[0])

    def test_dead_cites_skip_templates_globs_and_dotted_words(self):
        self.put("personal/lessons/save.md", "# L\n\n2026-12-01 | 1 | w | Append to `notes/YYYY-MM-DD.md`, search `knowledge/**/*.md`, "
                 "read `os.environ` on Python `3.9`, see `gone/file.md` and `lost.md` | count 1\n")
        b = S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir)
        self.assertEqual([c[2] for c in S.lesson_dead_cites(b, S.lesson_entries(b))], ["gone/file.md", "lost.md"])

    def test_prune_reads_paths_with_a_space(self):
        from unittest import mock
        b = S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir)
        with mock.patch.object(S, "run_tool", return_value=(0, "0.90  personal/My Rules/a.md:3  personal/b c.md:4\n1 near-duplicate pairs\n")):
            self.assertEqual(S.near_dups(b)[0], [(0.9, "personal/My Rules/a.md", 3, "personal/b c.md", 4)])
        with mock.patch.object(S, "run_tool", return_value=(1, "My Rules/a.md:3: dead: no file x.md\n")):
            self.assertIn(("My Rules/a.md", 3, "dead", "no file x.md"), S.dead_cites(b)[0])

    # ---------- bump and applied ----------

    def test_key_finds_its_line_below_an_odd_line_break(self):
        self.put("personal/lessons/save.md", "# L\n\n2026-12-01 | 1 | \"no.\u2028again\" | Rule A | count 1\n"
                 "2026-12-02 | 2 | y | Rule B | count 1\n2026-12-03 | 3 | z | Rule C | count 1\n")
        ref = "personal/lessons/save.md#" + S.lesson_key("2026-12-03 | 3 | z | Rule C | count 1")
        self.assertEqual(self.run_main("bump", ref, "helpful", "--brain", str(self.root), "--today", TODAY)[0], 0)
        text = (self.root / "personal/lessons/save.md").read_text("utf-8")
        self.assertIn("Rule B | count 1\n", text)
        self.assertIn(f"Rule C | count 1 helpful 1 harmful 0 last {TODAY}", text)
        self.assertIn("\u2028", text)

    def lesson_lines(self):
        return (self.root / "personal/lessons/save.md").read_bytes().decode("utf-8").splitlines()

    def key(self, n):
        return f"personal/lessons/save.md#{S.lesson_key(self.lesson_lines()[n - 1])}"

    def test_refs_are_stable_keys_and_survive_lines_moving(self):
        self.put("personal/lessons/save.md", LESSONS)
        lines = self.lesson_lines()
        n = next(i for i, l in enumerate(lines, 1) if l.startswith("2026-12-05"))
        ref = self.key(n)
        # a file:line ref is stored as its key
        self.assertEqual(self.run_main("applied", "save", f"personal/lessons/save.md:{n}", "--session", "k",
                                       "--brain", str(self.root), "--today", TODAY)[0], 0)
        self.assertIn(f"| applied | {ref} | session k", (self.root / "personal/lessons/save-runs.md").read_text("utf-8"))
        # a merge or archive above it shifts the line; the key still finds it, and bump --run bumps the right lesson
        lines.insert(8, "2026-12-09 | 1 Route | added later | a new rule | count 1")
        del lines[9]                                                  # the 2026-12-01 line archived
        self.put("personal/lessons/save.md", "\n".join(lines) + "\n")
        self.assertEqual(self.run_main("bump", "helpful", "--run", "save", "--brain", str(self.root), "--today", TODAY)[0], 0)
        moved = next(l for l in self.lesson_lines() if l.startswith("2026-12-05"))
        self.assertTrue(moved.endswith("count 2 helpful 3 harmful 0 last 2026-12-17"), moved)
        self.assertTrue(next(l for l in self.lesson_lines() if l.startswith("2026-12-09")).endswith("count 1"))
        # counts and last do not change the key; a rule edit does, and the old key fails rather than bump a neighbour
        self.assertEqual(self.key(self.lesson_lines().index(moved) + 1), ref)
        self.put("personal/lessons/save.md", "\n".join(self.lesson_lines()).replace("ready rule", "ready rule, sharper") + "\n")
        before = self.lesson_lines()
        self.assertEqual(self.run_main("bump", ref, "helpful", "--brain", str(self.root))[0], 2)
        self.assertEqual(self.lesson_lines(), before)

    def test_every_command_lessons_line_reaches_the_applied_step(self):
        """Commands read their lessons in their own steps; their Lessons line must link the _learn.md section that
        runs `scores.py applied` (core/skills/_tests/test_skill.py check 11 holds the skills to the same)."""
        repo = HERE.parents[2]
        learn = (repo / "core/skills/_learn.md").read_text(encoding="utf-8")
        self.assertIn("scores.py applied <skill> --all-active", learn.split("## Where a skill's files live", 1)[1].split("\n## ", 1)[0])
        cmds = [f for f in sorted((repo / ".claude/commands").glob("*.md")) if f.name != "INDEX.md"]
        self.assertTrue(cmds)
        for f in cmds:
            line = next((l for l in f.read_text(encoding="utf-8").splitlines() if l.startswith("Lessons:")), "")
            self.assertIn("(../../core/skills/_learn.md)", line, f.name)
            self.assertIn("§ Where a skill's files live", line, f.name)

    def test_bump_last_never_moves_back(self):
        self.put("personal/lessons/save.md", LESSONS)
        b = S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir)
        n = next(i for i, l in enumerate(self.lesson_lines(), 1) if l.startswith("2026-12-05"))
        S.bump(b, [self.key(n)], "helpful", S.dt.date(2026, 12, 11))     # a session older than last 2026-12-16
        self.assertTrue(self.lesson_lines()[n - 1].endswith("helpful 3 harmful 0 last 2026-12-16"))
        n = next(i for i, l in enumerate(self.lesson_lines(), 1) if l.startswith("2026-12-01"))
        S.bump(b, [self.key(n)], "helpful", S.dt.date(2026, 12, 11))     # no last yet: the session's date
        self.assertTrue(self.lesson_lines()[n - 1].endswith("last 2026-12-11"))

    def test_helpful_three_promotes_a_count_one_lesson(self):
        self.put("personal/lessons/save.md", "# Lessons: save\n\n"
                 "2026-12-10 | 1 Route | kept often | kept rule | count 1 helpful 3 harmful 0 last 2026-12-16\n"
                 "2026-12-10 | 1 Route | kept but hurt once | hurt rule | count 1 helpful 3 harmful 1 last 2026-12-16\n"
                 "2026-12-10 | 1 Route | kept twice | twice rule | count 1 helpful 2 harmful 0 last 2026-12-16\n")
        rows = {i["item"].split(" ", 1)[1]: i for i in self.score()["sections"]["Lessons"]}
        self.assertEqual(rows["kept rule"]["verdict"], "promote")
        self.assertEqual(rows["hurt rule"]["verdict"], "healthy")
        self.assertEqual(rows["twice rule"]["verdict"], "healthy")

    def test_an_old_count_one_lesson_kept_three_times_is_promoted_not_stale(self):
        self.put("personal/lessons/save.md", "# Lessons: save\n\n"
                 "2026-08-01 | 1 Route | kept often | kept rule | count 1 helpful 3 harmful 0 last 2026-12-10\n"
                 "2026-08-01 | 1 Route | kept, no date | undated rule | count 1 helpful 3 harmful 0\n"
                 "2026-08-01 | 1 Route | kept twice | twice rule | count 1 helpful 2 harmful 0 last 2026-12-10\n"
                 "2026-08-01 | 1 Route | kept, then unused | unused rule | count 1 helpful 3 harmful 0 last 2026-09-01\n")
        rows = {i["item"].split(" ", 1)[1]: i["verdict"] for i in self.score()["sections"]["Lessons"]}
        self.assertEqual(rows, {"kept rule": "promote", "undated rule": "promote", "twice rule": "stale", "unused rule": "stale"})

    def test_bump_adds_fields_to_a_count_only_line_and_changes_nothing_else(self):
        self.put("personal/lessons/save.md", LESSONS)
        before = self.lesson_lines()
        n = before.index("2026-12-01 | 1 Route | old style seen twice | old rule twice | count 2") + 1
        code, out = self.run_main("bump", f"personal/lessons/save.md:{n}", "helpful", "--brain", str(self.root),
                                  "--today", TODAY)
        self.assertEqual(code, 0, out)
        after = self.lesson_lines()
        self.assertEqual(after[n - 1], "2026-12-01 | 1 Route | old style seen twice | old rule twice | "
                                       "count 2 helpful 1 harmful 0 last 2026-12-17")
        self.assertEqual([l for i, l in enumerate(after) if i != n - 1], [l for i, l in enumerate(before) if i != n - 1])

    def test_bump_raises_existing_fields_in_place(self):
        self.put("personal/lessons/save.md", LESSONS)
        lines = self.lesson_lines()
        n = next(i for i, l in enumerate(lines, 1) if l.startswith("2026-12-03"))
        self.run_main("bump", f"personal/lessons/save.md:{n}", "harmful", "--brain", str(self.root), "--today", TODAY)
        self.assertEqual(self.lesson_lines()[n - 1], "2026-12-03 | 3 Commit | new style good | promoted rule | "
                                                     "count 3 helpful 3 harmful 1 last 2026-12-17 in skill")

    def test_bump_keeps_trailing_notes_and_crlf(self):
        self.put("personal/lessons/save.md", "")
        (self.root / "personal/lessons/save.md").write_bytes(
            b"# L\r\n2026-11-12 | 1 | x | y | count 1; moved to step 3\r\n")
        self.run_main("bump", "personal/lessons/save.md:2", "helpful", "--brain", str(self.root), "--today", TODAY)
        self.assertEqual((self.root / "personal/lessons/save.md").read_bytes(),
                         b"# L\r\n2026-11-12 | 1 | x | y | count 1 helpful 1 harmful 0 last 2026-12-17; moved to step 3\r\n")

    def test_bump_refuses_a_non_lesson_line_and_writes_nothing(self):
        self.put("personal/lessons/save.md", LESSONS)
        before = self.lesson_lines()
        good = next(i for i, l in enumerate(before, 1) if l.startswith("2026-12-01"))
        broken = next(i for i, l in enumerate(before, 1) if l.startswith("2026-12-04"))
        for refs in ([f"personal/lessons/save.md:{good}", "personal/lessons/save.md:1"],
                     [f"personal/lessons/save.md:{good}", f"personal/lessons/save.md:{broken}"],
                     ["personal/lessons/save.md:999"], ["nofile.md:3"], ["no-line-number"]):
            code, _ = self.run_main("bump", *refs, "helpful", "--brain", str(self.root))
            self.assertEqual(code, 2, refs)
        self.assertEqual(self.lesson_lines(), before)

    def test_applied_logs_the_run_and_bump_run_uses_it(self):
        self.put("personal/lessons/save.md", LESSONS)
        lines = self.lesson_lines()
        a = next(i for i, l in enumerate(lines, 1) if l.startswith("2026-12-01"))
        c = next(i for i, l in enumerate(lines, 1) if l.startswith("2026-12-05"))
        code, out = self.run_main("applied", "save", f"personal/lessons/save.md:{a}", f"personal/lessons/save.md:{c}",
                                  "--session", "s-1", "--brain", str(self.root), "--today", TODAY)
        self.assertEqual(code, 0, out)
        log = (self.root / "personal/lessons/save-runs.md").read_text("utf-8")
        self.assertTrue(log.endswith(f"2026-12-17 | applied | {self.key(a)}, {self.key(c)} | session s-1 skill save\n"), log)
        code, out = self.run_main("bump", "harmful", "--run", "save", "--brain", str(self.root), "--today", TODAY)
        self.assertEqual(code, 0, out)
        after = self.lesson_lines()
        self.assertTrue(after[a - 1].endswith("count 2 helpful 0 harmful 1 last 2026-12-17"))
        self.assertTrue(after[c - 1].endswith("count 2 helpful 2 harmful 1 last 2026-12-17"))
        # the stress run log row: applied lines go to its Run log cell and are not read as stress runs
        self.put("personal/stress/runs.md", "# Runs\n")
        self.put("personal/lessons/stress.md", LESSONS)
        self.assertEqual(self.run_main("applied", "stress", f"personal/lessons/save.md:{a}", "--brain", str(self.root))[0], 0)
        self.assertIn("| applied | ", (self.root / "personal/stress/runs.md").read_text("utf-8"))
        self.assertEqual(self.find(self.score(), "Stress checks", "personal/stress/checks/essay.md")["uses"], "0 runs")
        self.assertEqual(self.run_main("applied", "nosuchskill", f"personal/lessons/save.md:{a}", "--brain", str(self.root))[0], 2)

    def test_applied_all_active_records_every_lesson_not_harmful_once_per_session(self):
        self.put("personal/lessons/save.md", LESSONS)
        lines = self.lesson_lines()
        at = lambda d: next(i for i, l in enumerate(lines, 1) if l.startswith(d))
        code, out = self.run_main("applied", "save", "--all-active", "--session", "abc", "--brain", str(self.root),
                                  "--today", TODAY)
        self.assertEqual(code, 0, out)
        log = (self.root / "personal/lessons/save-runs.md").read_text("utf-8")
        want = ", ".join(self.key(at(d)) for d in ("2026-12-01", "2026-12-03", "2026-08-01", "2026-12-05"))
        self.assertIn(f"2026-12-17 | applied | {want} | session abc skill save\n", log)
        self.assertNotIn(self.key(at("2026-12-02")), log)       # harmful 2 over helpful 1: not applied
        self.assertNotIn(S.lesson_key("2026-01-01 | 1 | inside a comment | not a lesson | count 9"), log)   # commented out
        # a second run in the same session adds nothing; a new session adds its own line
        self.run_main("applied", "save", "--all-active", "--session", "abc", "--brain", str(self.root), "--today", TODAY)
        self.assertEqual((self.root / "personal/lessons/save-runs.md").read_text("utf-8"), log)
        self.run_main("applied", "save", "--all-active", "--session", "def", "--brain", str(self.root), "--today", TODAY)
        self.assertEqual((self.root / "personal/lessons/save-runs.md").read_text("utf-8").count("| applied |"), 2)
        recs, counted = S.applied_records(S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir))
        self.assertEqual([r["session"] for r in recs], ["abc", "def"])
        self.assertEqual(counted, set())
        # bump --run still reads the last line's refs
        self.assertEqual(self.run_main("bump", "helpful", "--run", "save", "--brain", str(self.root), "--today", TODAY)[0], 0)
        self.assertIn("helpful 1", self.lesson_lines()[at("2026-08-01") - 1])
        # no lessons file: nothing written, exit 0; neither refs nor --all-active: exit 2
        self.put("core/skills/deck/SKILL.md", "---\nname: deck\n---\n")
        self.assertEqual(self.run_main("applied", "deck", "--all-active", "--brain", str(self.root))[0], 0)
        self.assertFalse((self.root / "core/skills/deck/runs.md").exists())
        self.assertEqual(self.run_main("applied", "save", "--brain", str(self.root))[0], 2)

    def test_applied_kind_picks_that_kinds_lessons_file(self):
        head = "| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |\n| --- | --- | --- | --- | --- | --- |\n"
        self.put("company/COMPANY.md", "# Company\n\n## Skill rules\n\n" + head +
                 "| report | prd | none | | `company/runs.md` | `company/lessons/prd.md` |\n"
                 "| report | deck | none | | `company/runs.md` | `company/lessons/deck.md` |\n")
        prd = "2026-12-01 | 1 | what | prd rule | count 1"
        deck = "2026-12-01 | 1 | what | deck rule | count 1"
        self.put("company/lessons/prd.md", prd + "\n")
        self.put("company/lessons/deck.md", deck + "\n")
        end = ("--session", "k-1", "--brain", str(self.root), "--today", TODAY)
        # no kind named while the kinds differ: refused, never the first row's lessons
        self.assertEqual(self.run_main("applied", "report", "--all-active", *end)[0], 2)
        self.assertFalse((self.root / "company/runs.md").exists())
        code, out = self.run_main("applied", "report", "--all-active", "--kind", "deck", *end)
        self.assertEqual(code, 0, out)
        self.assertIn(f"company/lessons/deck.md#{S.lesson_key(deck)}", out)
        self.assertNotIn("prd.md", out)

    def test_bump_by_hand_logs_the_use_as_counted_once(self):
        self.put("personal/lessons/save.md", LESSONS)
        n = next(i for i, l in enumerate(self.lesson_lines(), 1) if l.startswith("2026-12-01"))
        ref, end = f"personal/lessons/save.md:{n}", ("--brain", str(self.root), "--today", TODAY)
        self.run_main("applied", "save", ref, "--session", "h-1", *end)
        self.assertEqual(self.run_main("bump", "helpful", "--run", "save", *end)[0], 0)
        log = (self.root / "personal/lessons/save-runs.md").read_text("utf-8")
        self.assertIn(f"2026-12-17 | counted | {self.key(n)} helpful | session h-1\n", log)
        # the same use again, by run or by ref: skipped; the monthly pass reads the pair as counted
        self.run_main("bump", "helpful", "--run", "save", *end)
        code, out = self.run_main("bump", ref, "helpful", "--session", "h-1", *end)
        self.assertEqual(code, 0)
        self.assertIn("already counted for session h-1", out)
        self.assertIn("count 2 helpful 1 harmful 0", self.lesson_lines()[n - 1])
        self.assertIn(("h-1", self.key(n)), S.applied_records(S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir))[1])
        # another session's use counts
        self.run_main("applied", "save", ref, "--session", "h-2", *end)
        self.run_main("bump", "helpful", "--run", "save", *end)
        self.assertIn("count 2 helpful 2 harmful 0", self.lesson_lines()[n - 1])

    def test_applied_session_comes_from_claude_code_env_else_the_date(self):
        import os
        from unittest import mock
        b = S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir)
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "5d6c-uuid", "CLAUDE_SESSION_ID": "other"}):
            self.assertEqual(S.session_id(None, b.today), "5d6c-uuid")
            self.assertEqual(S.session_id("given", b.today), "given")
        with mock.patch.dict(os.environ, {"CLAUDE_SESSION_ID": "other"}):
            os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
            self.assertEqual(S.session_id(None, b.today), "other")
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
            os.environ.pop("CLAUDE_SESSION_ID", None)
            self.assertEqual(S.session_id(None, b.today), TODAY)

    def test_counted_lines_are_read_and_not_scored_as_runs(self):
        self.put("personal/lessons/save.md", LESSONS)
        self.put("personal/stress/runs.md", "# Runs\n2026-12-17 | applied | personal/lessons/save.md:9 | session x skill stress\n"
                                            "2026-12-17 | counted | personal/lessons/save.md:9 helpful | session x\n")
        b = S.Brain(self.root, S.dt.date.fromisoformat(TODAY), 3, self.cdir)
        recs, counted = S.applied_records(b)
        self.assertEqual(counted, {("x", self.key(9))})       # an older file:line ref is read as its key
        self.assertEqual(recs[0]["skill"], "stress")
        self.assertEqual(self.find(self.score(), "Stress checks", "personal/stress/checks/essay.md")["uses"], "0 runs")
        self.assertEqual(self.score()["trend"]["stress_runs"], 0)

    def test_prune_stamps_its_own_row_only(self):
        reads = ("# Recurring reads\n\n| Read | Due when | Writes | Last run |\n| --- | --- | --- | --- |\n"
                 "| Chat mentions | daily | x | <YYYY-MM-DD HH:MM> |\n"
                 "| Brain prune | monthly | knowledge/org/scores.md, drafts/YYYY-MM-DD-prune.md | <YYYY-MM-DD> |\n\nAfter.\n")
        p = self.root / S.READS_REL
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(reads.encode("utf-8"))
        self.assertEqual(self.run_main("prune")[0], 0)
        self.assertEqual(p.read_bytes().decode("utf-8"), reads.replace("| <YYYY-MM-DD> |", "| 2026-12-17 |"))
        self.assertEqual(self.run_main("prune", "--today", "2026-12-20")[0], 0)
        self.assertIn("| Brain prune | monthly | knowledge/org/scores.md, drafts/YYYY-MM-DD-prune.md | 2026-12-20 |",
                      p.read_text("utf-8"))
        self.assertEqual(self.run_main("score", "--today", "2026-12-21")[0], 0)
        self.assertNotIn("2026-12-21", p.read_text("utf-8"))

    def test_prune_stamp_reads_an_escaped_pipe_as_text(self):
        p = self.put(S.READS_REL, "| Read | Due when | Writes | Last run |\n| --- | --- | --- | --- |\n"
                     "| Brain prune | monthly \\| quarterly | drafts/x.md | 2026-11-01 |\n")
        self.assertTrue(S.stamp_last_run(self.root, S.PRUNE_ROW, S.dt.date.fromisoformat(TODAY)))
        self.assertIn(f"| Brain prune | monthly \\| quarterly | drafts/x.md | {TODAY} |", p.read_text("utf-8"))
        rows = S.table("| Skill | Kind | Run log |\n| --- | --- | --- |\n| save | a \\| b | `r.md` |")
        self.assertEqual(rows[0]["run log"], "`r.md`")

    def test_check_mode(self):
        self.assertEqual(self.run_main("score", "--check")[0], 1)
        self.put(S.SCORES_REL, "# Scores\n\nGenerated 2026-12-01 by x\n")
        self.assertEqual(self.run_main("score", "--check")[0], 0)
        self.put(S.SCORES_REL, "# Scores\n\nGenerated 2026-11-01 by x\n")
        self.assertEqual(self.run_main("score", "--check")[0], 1)
        self.assertEqual(self.run_main("score", "--check", "--today", "2026-11-20")[0], 0)

    def test_bad_args_exit_2(self):
        self.assertEqual(self.run_main("nope")[0], 2)
        self.assertEqual(self.run_main("score", "--today", "2026-13-40")[0], 2)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(S.main(["score", "--brain", str(self.tmp / "missing")]), 2)
        self.assertEqual(self.run_main("score", "--months", "x")[0], 2)
        self.assertEqual(self.run_main("history", "--backfill", "--since", "2026-13-01", "--brain", str(self.root))[0], 2)


if __name__ == "__main__":
    unittest.main()
