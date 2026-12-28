"""Tests for core/scripts/corrections.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import contextlib, io, json, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import corrections as C  # noqa: E402
import scores as S  # noqa: E402

LONG = "Here is the full draft. " + "It covers every part of the plan in detail. " * 30

RULES = """---
layer: person
---

## M/tight-drafts

"As short as reasonably possible, keep the context"

Owner, 2026-10-01: "too long, tighten it, keep it short"

Recurred: 2026-10-01

## M/open-pages-in-browser

"Open pages in the browser, never the side pane"

Recurred: 2026-11-02

## Plain section with no memory id

Words about tightening and short drafts that must never be a home.
"""


def user(text, ts, uuid, **extra):
    d = {"type": "user", "uuid": uuid, "timestamp": ts, "origin": {"kind": "human"}, "promptSource": "typed",
         "message": {"role": "user", "content": text}}
    d.update(extra)
    return d


def reply(text, ts):
    return {"type": "assistant", "timestamp": ts, "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


def skill_call(name, ts):
    return {"type": "assistant", "timestamp": ts,
            "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": name}}]}}


class CorrectionsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.brain = self.root / "brain"
        self.proj = self.root / "projects"
        self.proj.mkdir()
        self.put("personal/rules/writing/style.md", RULES)
        self.put("core/skills/stress/SKILL.md", "---\nname: stress\n---\n")

    def tearDown(self):
        self._tmp.cleanup()

    def put(self, rel, text):
        p = self.brain / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def session(self, name, records):
        p = self.proj / f"{name}.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
        return p

    def run_main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = C.main(list(args))
        return code, buf.getvalue()

    # ---- classify

    def test_short_pushback_after_long_draft_is_a_correction(self):
        for text in ("no, too long", "why did you add a table?", "I said only the summary", "this is not what I asked",
                     "again with the wall of text", "stop resizing the chart"):
            self.assertEqual(C.classify(text, LONG)[0], "correction", text)

    def test_stated_rules(self):
        for text in ("from now on put drafts in drafts/", "always open pages in the browser", "never push without my ok"):
            self.assertEqual(C.classify(text, LONG)[0], "rule", text)

    def test_plain_asks_and_approvals_are_other(self):
        for text in ("ok go", "can you open the page", "thanks, looks good", "what is next on the list?", "do 2 and 3"):
            self.assertEqual(C.classify(text, LONG)[0], "other", text)

    def test_first_message_of_a_session_is_not_a_correction(self):
        self.assertEqual(C.classify("no that is wrong", "")[0], "other")

    def test_always_on_is_not_a_rule(self):
        self.assertNotEqual(C.classify("do it so its always on", LONG)[0], "rule")

    def test_question_about_always_is_not_a_rule(self):
        self.assertEqual(C.classify("does it always run at startup?", "short")[0], "other")

    def test_pasted_block_is_dropped(self):
        text = "summarize this\n```\nnever do X, always do Y\n```"
        self.assertEqual(C.classify(C.clean_owner(text), LONG)[0], "other")

    # ---- reading transcripts

    def test_reader_keeps_only_typed_owner_messages(self):
        recs = [
            user("write the plan", "2026-12-11T08:00:00Z", "u1"),
            reply(LONG, "2026-12-11T08:01:00Z"),
            user([{"type": "tool_result", "content": "no, wrong file"}], "2026-12-11T08:01:30Z", "t1"),
            user("<system-reminder>never do this</system-reminder>", "2026-12-11T08:01:40Z", "s1", isMeta=True),
            user("<task-notification>no</task-notification>", "2026-12-11T08:01:50Z", "n1",
                 origin={"kind": "task-notification"}, promptSource="system"),
            user("no, too long", "2026-12-11T08:02:00Z", "u2"),
        ]
        owner, _ = C.read_session(self.session("a", recs), "2026-12-10")
        self.assertEqual([o["uuid"] for o in owner], ["u1", "u2"])
        self.assertTrue(owner[1]["prev"].startswith("Here is the full draft"))

    def test_since_drops_older_messages(self):
        recs = [user("no, too long", "2026-12-01T08:00:00Z", "old"), reply(LONG, "2026-12-11T08:00:00Z"),
                user("no, too long", "2026-12-11T09:00:00Z", "new")]
        owner, _ = C.read_session(self.session("b", recs), "2026-12-10")
        self.assertEqual([o["uuid"] for o in owner], ["new"])

    def test_command_args_are_the_owner_words_and_set_the_skill(self):
        recs = [reply(LONG, "2026-12-11T08:00:00Z"),
                user("<command-message>stress</command-message>\n<command-name>/stress</command-name>\n"
                     "<command-args>check the deck</command-args>", "2026-12-11T08:01:00Z", "c1")]
        owner, _ = C.read_session(self.session("c", recs), "2026-12-10")
        self.assertEqual(owner[0]["text"], "check the deck")
        self.assertEqual(owner[0]["skill"], "stress")

    # ---- homes

    def test_home_is_a_matching_memory_item(self):
        items = C.rule_items(self.brain)
        self.assertEqual({i["item"] for i in items}, {"M/tight-drafts", "M/open-pages-in-browser"})
        home = C.home_for({"text": "too long again, tighten it and keep it short", "skill": None},
                          self.brain, items, C.idf(items))
        self.assertEqual(home["kind"], "recurred")
        self.assertIn("M/tight-drafts", home["target"])

    def test_home_is_the_running_skill_lessons_file(self):
        items = C.rule_items(self.brain)
        home = C.home_for({"text": "the risk section misses the budget", "skill": "stress"}, self.brain, items, C.idf(items))
        self.assertEqual((home["kind"], home["target"]), ("lesson", "core/skills/stress/lessons.md"))

    def test_skill_the_brain_lacks_gets_no_lessons_file(self):
        items = C.rule_items(self.brain)
        home = C.home_for({"text": "the risk section misses the budget", "skill": "dataviz"}, self.brain, items, C.idf(items))
        self.assertEqual(home["kind"], "new rule?")

    def test_lessons_file_from_skill_rules_row(self):
        self.put("personal/PERSONAL.md", "## Skill rules\n\n| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |\n"
                 "| --- | --- | --- | --- | --- | --- |\n| stress | none | none | | | `personal/lessons/stress.md` |\n")
        self.assertEqual(C.lessons_file(self.brain, "stress"), "personal/lessons/stress.md")

    def test_lessons_file_cell_without_backticks(self):
        self.put("personal/PERSONAL.md", "## Skill rules\n\n| Skill | Kind | Rules folder | Checks file | Run log | Lessons file |\n"
                 "| --- | --- | --- | --- | --- | --- |\n| `stress` | a \\| b | none | | | personal/lessons/stress.md |\n"
                 "| <skill> | <kind> | <folder> | <path> | <path> | <path / blank> |\n")
        self.assertEqual(C.lessons_file(self.brain, "stress"), "personal/lessons/stress.md")

    def test_config_with_a_byte_order_mark_is_read(self):
        self.put("brain.config.json", "\ufeff" + json.dumps({"rulesRoots": ["core/rules"], "corrections": {"projects": ["x"]}}))
        self.assertEqual(len(C.rule_roots(self.brain)), 2)
        self.assertEqual(C.config_projects(self.brain), [Path("x")])

    # ---- exclude list and propose

    def test_excluded_session_is_skipped(self):
        self.put("local/corrections-exclude.txt", "# private\nsecret-project\n")
        self.session("x", [user("work on secret-project", "2026-12-11T08:00:00Z", "x1"), reply(LONG, "2026-12-11T08:01:00Z"),
                           user("no, too long", "2026-12-11T08:02:00Z", "x2")])
        self.session("y", [user("draft it", "2026-12-11T08:00:00Z", "y1"), reply(LONG, "2026-12-11T08:01:00Z"),
                           user("no, too long", "2026-12-11T08:02:00Z", "y2")])
        hits, stats = C.scan("2026-12-10", [self.proj], self.brain)
        self.assertEqual(stats["excluded"], 1)
        self.assertEqual([h["uuid"] for h in hits], ["y2"])

    def test_a_private_term_counts_inside_a_word_and_a_domain_by_its_stem(self):
        self.put("local/corrections-exclude.txt", "acme\n")
        self.put("local/leak-terms.txt", "zorb.io\n")
        for name, text in (("a", "no, the AcmeCorp offer is wrong"), ("b", "ask Zorb about it"), ("c", "see zorbhq.slack.com"),
                           ("d", "zorbing is a sport")):
            self.session(name, [user(text, "2026-12-11T08:00:00Z", name)])
        rows, stats = C.export_rows("2026-12-10", [self.proj], self.brain)
        self.assertEqual(([r["session"] for r in rows], stats["excluded"]), (["d"], 3))

    def test_a_term_in_a_quoted_or_pasted_part_leaves_the_session_out(self):
        self.put("local/corrections-exclude.txt", "zorblax\n")
        for name, text in (("quote", "> Zorblax wants the discount\nplease draft a reply"),
                           ("paste", "<pasted_content>Zorblax</pasted_content> summarize it"),
                           ("long", "one\n\n" + "Zorblax " * 300 + "\n\nlast")):
            self.session(name, [user(text, "2026-12-11T08:00:00Z", name)])
        rows, stats = C.export_rows("2026-12-10", [self.proj], self.brain)
        self.assertEqual((rows, stats["excluded"]), ([], 3))

    def test_default_folders_follow_claude_config_dir(self):
        from unittest import mock
        d = self.root / "cfg" / "projects" / C.slug(self.brain)
        d.mkdir(parents=True)
        with mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(self.root / "cfg")}):
            self.assertEqual(C.default_projects(self.brain), [d])

    def test_leak_term_forms(self):
        self.assertTrue(C.term_regex("Acme Co").search("we met acme-co today"))
        self.assertFalse(C.term_regex("max").search("Math.maximum"))
        self.assertFalse(C.term_regex("case:Bill").search("the bill is due"))

    def test_propose_writes_one_ranked_draft_and_nothing_else(self):
        self.session("p", [user("write it", "2026-12-11T08:00:00Z", "p1"), reply(LONG, "2026-12-11T08:01:00Z"),
                           user("too long, tighten it and keep it short", "2026-12-11T08:02:00Z", "p2"),
                           reply(LONG, "2026-12-11T08:03:00Z"),
                           user("from now on keep it short and tight", "2026-12-11T08:04:00Z", "p3")])
        before = sorted(p for p in self.brain.rglob("*") if p.is_file())
        code, out = self.run_main("propose", "--since", "2026-12-10", "--projects", str(self.proj),
                                  "--brain", str(self.brain), "--today", "2026-12-17")
        self.assertEqual(code, 0)
        draft = self.brain / "drafts" / "2026-12-17-corrections.md"
        after = sorted(p for p in self.brain.rglob("*") if p.is_file())
        self.assertEqual(set(after) - set(before), {draft})
        text = draft.read_text(encoding="utf-8")
        self.assertIn("1. Add `Recurred: 2026-12-11` to personal/rules/writing/style.md § M/tight-drafts", text)
        self.assertIn("too long, tighten it", text)

    def test_propose_keeps_a_draft_that_is_there(self):
        self.put("drafts/2026-12-17-corrections.md", "# job draft\n")
        self.session("p", [user("from now on keep it short", "2026-12-11T08:00:00Z", "p1")])
        for n in (2, 3):
            code, out = self.run_main("propose", "--since", "2026-12-10", "--projects", str(self.proj),
                                      "--brain", str(self.brain), "--today", "2026-12-17")
            self.assertEqual(code, 0)
            self.assertIn(f"2026-12-17-corrections-{n}.md", out)
        self.assertEqual((self.brain / "drafts/2026-12-17-corrections.md").read_text("utf-8"), "# job draft\n")

    # ---- export for the model judge

    def test_export_writes_every_owner_message_with_context(self):
        self.session("e", [user("write the plan", "2026-12-11T08:00:00Z", "e1"), skill_call("stress", "2026-12-11T08:00:30Z"),
                           reply(LONG, "2026-12-11T08:01:00Z"),
                           user("ok thanks " + "x" * 900, "2026-12-11T08:02:00Z", "e2")])
        out = self.root / "export.jsonl"
        code, _ = self.run_main("export", "--since", "2026-12-10", "--projects", str(self.proj),
                                "--brain", str(self.brain), "--out", str(out))
        self.assertEqual(code, 0)
        rows = [json.loads(ln) for ln in out.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(rows), 2)  # no regex filter: plain asks are kept for the judge
        self.assertEqual(set(rows[0]), {"id", "session", "ts", "date", "text", "prev", "skill", "excerpt", "recorded", "applied"})
        self.assertEqual(rows[0]["prev"], "")
        self.assertEqual(rows[1]["ts"], "2026-12-11T08:02:00Z")
        local = C.dt.datetime.fromisoformat("2026-12-11T08:02:00+00:00").astimezone().date().isoformat()
        self.assertEqual(rows[1]["date"], local)   # the local calendar day, as rule files write dates
        self.assertEqual(len(rows[1]["text"]), C.EXPORT_TEXT)
        self.assertEqual(rows[1]["prev"], LONG.strip()[:C.EXPORT_PREV])
        self.assertEqual(rows[1]["skill"], "stress")
        self.assertEqual(rows[1]["session"], "e")
        self.assertEqual(len({r["id"] for r in rows}), 2)

    def test_export_leaves_out_excluded_sessions_and_old_messages(self):
        self.put("local/corrections-exclude.txt", "secret-project\n")
        self.session("x", [user("work on secret-project", "2026-12-11T08:00:00Z", "x1")])
        self.session("y", [user("old one", "2026-12-01T08:00:00Z", "y0"), user("new one", "2026-12-11T08:00:00Z", "y1")])
        rows, stats = C.export_rows("2026-12-10", [self.proj], self.brain)
        self.assertEqual([r["text"] for r in rows], ["new one"])
        self.assertEqual((stats["excluded"], stats["messages"]), (1, 1))

    def test_export_default_out_is_git_ignored_local(self):
        self.session("d", [user("hi", "2099-01-01T08:00:00Z", "d1")])
        code, out = self.run_main("export", "--projects", str(self.proj), "--brain", str(self.brain))
        self.assertEqual(code, 0)
        self.assertTrue((self.brain / "local" / "corrections-export.jsonl").is_file())
        self.assertFalse((self.brain / "drafts").exists())

    # ---- what each home already holds

    def test_homes_lists_every_item_with_dates_and_quotes(self):
        self.put("personal/rules/work/proto.md", "## Plain heading\n\nOwner, 2026-12-11: \"the prototype should be the end state\"\n")
        mem = self.proj / "memory"
        mem.mkdir()
        (mem / "MEMORY.md").write_text("- index line\n", encoding="utf-8")
        (mem / "browser.md").write_text("---\nname: open-in-browser\n---\nOwner, 2026-12-10: \"can you show it in the browser instead\"\n",
                                       encoding="utf-8")
        homes = C.known_homes(self.brain, C.memory_dirs([self.proj]))
        by = {h["item"]: h for h in homes}
        self.assertIn("Plain heading", by)                       # any heading, not only M/ items
        self.assertEqual(by["M/open-pages-in-browser"]["recurred"], ["2026-11-02"])
        self.assertEqual(by["Plain heading"]["dates"], ["2026-12-11"])
        self.assertEqual(by["open-in-browser"]["file"], "memory/browser.md")
        self.assertEqual(by["open-in-browser"]["quotes"], ["can you show it in the browser instead"])
        self.assertNotIn("index line", json.dumps(C.public_homes(homes)))

    def test_message_a_rule_already_quotes_is_recorded(self):
        self.put("personal/rules/work/proto.md",
                 "## Hold still\n\nRecurred: 2026-12-11\nOwner: \"theres still the flicker\"; \"the legend colors are not in the same order\"\n")
        homes = C.known_homes(self.brain, [])
        rec = C.recorded_in("theres stillt he flicker of the header on every reload", homes)   # typos in the message, fixed in the quote
        self.assertEqual([r["home"] for r in rec], ["personal/rules/work/proto.md \u00a7 Hold still"])
        self.assertEqual(rec[0]["recurred"], ["2026-12-11"])
        self.assertEqual(C.recorded_in("the legend colors in before and after are not in the same order", homes)[0]["recurred"],
                         ["2026-12-11"])
        self.assertEqual(C.recorded_in("the header flickers around when I scroll the page", homes), [])

    def test_short_generic_quote_marks_nothing(self):
        self.put("personal/rules/work/kick.md", "## Kickoff\n\nOwner: \"what we want\"; \"stop resizing\"\n")
        homes = C.known_homes(self.brain, [])
        self.assertEqual(C.recorded_in("have the KPIs more real, this is what we want from the plan", homes), [])
        self.assertEqual(C.recorded_in("you can stop resizing the chart each round please", homes), [])

    def test_quote_cut_with_ellipsis_matches_by_piece(self):
        self.put("personal/rules/work/sum.md",
                 "## Summary\n\nOwner: \"a status note should be the goal, the blocker ... and the next step we will take\"\n")
        homes = C.known_homes(self.brain, [])
        rec = C.recorded_in("this is not a status note, a status note should be the goal, the blocker/owner, and the next step we will take",
                            homes)
        self.assertEqual([r["home"] for r in rec], ["personal/rules/work/sum.md \u00a7 Summary"])

    def test_short_quote_keeps_the_marks_paired(self):
        self.put("personal/rules/work/rows.md", '## Rows\n\n"Brief" means fewer sections. Owner: "brief means fewer sections, not fewer facts".\n')
        homes = C.known_homes(self.brain, [])
        h = [x for x in homes if x["item"] == "Rows"][0]
        self.assertEqual(h["quotes"], ["brief means fewer sections, not fewer facts"])
        self.assertTrue(C.recorded_in("make it longer, brief means fewer sections, not fewer facts", homes))

    def test_lessons_and_stress_checks_are_homes(self):
        self.put("personal/stress/checks/launch-plan.md",
                 "# Checks\n\n## Owner's rulings\n\n- Owner, 2026-12-11: \"the spec is the source of truth, not the mockup\"\n")
        self.put("core/skills/stress/lessons.md", "2026-12-11 | check | \"the risk section misses the budget every time\" | name it | count 1\n")
        homes = C.known_homes(self.brain, [])
        self.assertEqual(C.recorded_in("the spec is the sourec of truth, not the mockup", homes)[0]["home"],
                         "personal/stress/checks/launch-plan.md \u00a7 Owner's rulings")
        self.assertEqual(C.recorded_in("again: the risk section misses the budget every time", homes)[0]["home"],
                         "core/skills/stress/lessons.md \u00a7 lessons")

    def test_rules_root_listed_twice_gives_each_item_once(self):
        self.put("brain.config.json", json.dumps({"rulesRoots": ["personal/rules"]}))
        self.assertEqual(len(C.rule_items(self.brain)), 2)
        self.assertEqual(len(C.known_homes(self.brain, [])), 3)

    def test_export_marks_recorded_rows_and_writes_homes(self):
        self.put("personal/rules/writing/style.md", RULES)
        self.session("r", [user("write it", "2026-12-11T08:00:00Z", "r1"), reply(LONG, "2026-12-11T08:01:00Z"),
                           user("too long, tighten it, keep it short", "2026-12-11T08:02:00Z", "r2")])
        out = self.root / "x" / "export.jsonl"
        code, _ = self.run_main("export", "--since", "2026-12-10", "--projects", str(self.proj),
                                "--brain", str(self.brain), "--out", str(out))
        self.assertEqual(code, 0)
        rows = [json.loads(ln) for ln in out.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(rows[0]["recorded"], [])
        self.assertEqual(rows[1]["recorded"][0]["home"], "personal/rules/writing/style.md \u00a7 M/tight-drafts")
        homes = json.loads((out.parent / "corrections-homes.json").read_text(encoding="utf-8"))
        self.assertIn("M/tight-drafts", {h["item"] for h in homes})

    def test_propose_lists_recorded_corrections_apart_from_picks(self):
        self.session("q", [user("write it", "2026-12-11T08:00:00Z", "q1"), reply(LONG, "2026-12-11T08:01:00Z"),
                           user("too long, tighten it, keep it short", "2026-12-11T08:02:00Z", "q2")])
        self.run_main("propose", "--since", "2026-12-10", "--projects", str(self.proj),
                      "--brain", str(self.brain), "--today", "2026-12-17")
        text = (self.brain / "drafts" / "2026-12-17-corrections.md").read_text(encoding="utf-8")
        self.assertIn("No corrections or stated rules found.", text)
        self.assertIn("Already recorded, not picks (1)", text)

    def test_homes_command_writes_local_json(self):
        code, out = self.run_main("homes", "--projects", str(self.proj), "--brain", str(self.brain))
        self.assertEqual(code, 0)
        data = json.loads((self.brain / "local" / "corrections-homes.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data), 3)   # two M/ items and the plain section

    # ---- excerpt

    def test_short_message_is_its_own_excerpt(self):
        self.assertEqual(C.excerpt("no,  too long\nagain"), "no, too long again")

    def test_excerpt_of_a_long_message_is_the_cue_sentence(self):
        text = ("Here is some context about the deck and the meeting with the team on Tuesday. " * 4 +
                "The summary is too long and it keeps the numbers I asked you to cut. " +
                "Anyway the other parts can wait until after lunch today, fine by me. " * 3)
        ex = C.excerpt(text)
        self.assertIn("The summary is too long", ex)
        self.assertTrue(ex.startswith("... ") and ex.endswith(" ..."))
        self.assertLessEqual(len(ex), C.EXCERPT_MAX + 10)

    def test_excerpt_keeps_a_quality_verdict(self):
        text = ("is chart two meant to sit there? the line under it, \"" + "Average setup time fell from 21 days to 17. " * 6 +
                "\" reads like slop, nobody learns a thing from it")
        self.assertIn("reads like slop", C.excerpt(text))

    def test_excerpt_windows_a_run_on_sentence(self):
        text = "word " * 120 + "why did you add the table there " + "more " * 120
        ex = C.excerpt(text)
        self.assertIn("why did you add the table", ex)
        self.assertLessEqual(len(ex), C.EXCERPT_MAX + 10)

    def test_excerpt_with_no_cue_is_the_opening(self):
        ex = C.excerpt("plain words here " * 40)
        self.assertTrue(ex.startswith("plain words here") and ex.endswith(" ..."))

    def test_export_excerpt_reads_past_the_cut(self):
        self.session("z", [reply(LONG, "2026-12-11T08:00:00Z"),
                           user("context " * 100 + ". why did you drop the table?", "2026-12-11T08:01:00Z", "z1")])
        rows, _ = C.export_rows("2026-12-10", [self.proj], self.brain)
        self.assertNotIn("why did you drop", rows[0]["text"])
        self.assertIn("why did you drop the table?", rows[0]["excerpt"])

    # ---- apply the owner's picks

    DRAFT = """# Corrections since 2026-12-10

1. Add `Recurred: 2026-12-11, 2026-12-12` to personal/rules/writing/style.md \u00a7 M/tight-drafts (no filler) | "too long" (2026-12-11)
2. Add `Recurred: 2026-12-14` to memory `short-names-check.md` (index line "Short names") | "not orion" (2026-12-14)
3. New rule? A diagram carries a key for every line style | "the map should show what dashed arrwos mean" (2026-12-17)
4. Add `Recurred: 2026-12-11` to personal/stress/checks/launch-plan.md \u00a7 Reader checks, check 13 (not tasks) | "goals and taks are different things" (2026-12-11)
5. New lesson in `core/skills/stress/lessons.md`: `2026-12-12 | 2. Run the checks | "you missed the budget risk" | name every budget risk in the risk section | count 1 helpful 0 harmful 0 last 2026-12-12` | "you missed the budget risk" (2026-12-12)
6. New lesson in `core/skills/stress/lessons.md`: `2026-12-15 | 2. Run the checks | "again no budget risk" | name every budget risk in the risk section | count 1 helpful 0 harmful 0 last 2026-12-15` | "again no budget risk" (2026-12-15)
7. Add `Recurred: 2026-12-12` to personal/rules/writing/style.md \u00a7 M/open-pages-in-browser | "open new charts in the browser" (2026-12-12)
8. Add `Recurred: 2026-11-02` to personal/rules/writing/style.md \u00a7 M/open-pages-in-browser | "already there" (2026-11-02)
9. Add `Recurred: 2026-12-12` to ../outside.md \u00a7 M/x | "outside" (2026-12-12)

Already recorded, not picks (1): a rule item already holds these messages.
- personal/rules/writing/style.md \u00a7 M/tight-drafts: "too long" (2026-10-01)
"""

    def apply(self, picks, *extra):
        self.put("drafts/2026-12-17-corrections.md", self.DRAFT)
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            code = C.main(["apply", "drafts/2026-12-17-corrections.md", "--pick", picks, "--brain", str(self.brain),
                           "--today", "2026-12-17", *extra])
        return code, buf.getvalue() + err.getvalue()

    def test_apply_appends_only_missing_dates_to_the_recurred_line(self):
        code, out = self.apply("1")
        self.assertEqual(code, 0, out)
        text = (self.brain / "personal/rules/writing/style.md").read_text(encoding="utf-8")
        self.assertIn("Recurred: 2026-10-01, 2026-12-11, 2026-12-12 (applied 2026-12-17, 2026-12-17-corrections pick 1)", text)
        self.assertEqual(text.count("Recurred:"), 2)
        self.assertIn("before: Recurred: 2026-10-01", out)
        code, out = self.apply("1")          # a second run adds nothing
        self.assertIn("every date is already on its Recurred line", out)
        self.assertEqual(text, (self.brain / "personal/rules/writing/style.md").read_text(encoding="utf-8"))

    def apply_text(self, draft, picks):
        self.put("drafts/x-corrections.md", draft)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = C.main(["apply", "drafts/x-corrections.md", "--pick", picks, "--brain", str(self.brain), "--today", "2026-12-17"])
        return code, out.getvalue() + err.getvalue()

    def test_apply_writes_the_file_however_the_draft_spells_its_path(self):
        rel = "personal/rules/s.md"
        spellings = ["./" + rel, str(self.brain / "personal" / "rules" / "s.md")]
        if sys.platform == "win32":
            spellings.append(rel.replace("/", "\\"))
        for path in spellings:
            self.put(rel, "## M/short\n\nKeep it short.\n")
            code, out = self.apply_text(f"1. Add `Recurred: 2026-12-10` to {path} \u00a7 M/short | \"x\"\n", "1")
            self.assertEqual(code, 0, out)
            self.assertIn(f"Files written: {rel}", out)
            self.assertIn("Recurred: 2026-12-10", (self.brain / rel).read_text("utf-8"), path)

    def test_the_closing_list_is_never_a_pick(self):
        rel = "personal/rules/s.md"
        self.put(rel, "## M/short\n\nKeep it short.\n\n## M/tables\n\nFew rows.\n")
        one = f"1. Add `Recurred: 2026-12-10` to {rel} \u00a7 M/short | \"x\"\n"
        two = f"1. Add `Recurred: 2026-01-01` to {rel} \u00a7 M/tables\n"
        code, out = self.apply_text(one + "\n## Already recorded, not picks (1)\n" + two, "1")
        text = (self.brain / rel).read_text("utf-8")
        self.assertEqual((code, "2026-12-10" in text, "2026-01-01" in text), (0, True, False), out)
        code, out = self.apply_text(one + "\n## Other lines\n" + two, "1")       # one number, two picks: whose?
        self.assertEqual(code, 2, out)
        self.assertEqual((self.brain / rel).read_text("utf-8"), text)

    def test_apply_puts_the_line_before_the_first_subheading(self):
        rel = "personal/rules/f.md"
        self.put(rel, "## M/tables\n\n\"Few rows\"\n\n### Example\n\n| a | b |\n\n## Other\n")
        self.apply_text(f"1. Add `Recurred: 2026-12-10` to {rel} \u00a7 M/tables | \"x\"\n", "1")
        self.assertEqual((self.brain / rel).read_text("utf-8"), "## M/tables\n\n\"Few rows\"\n\nRecurred: 2026-12-10 (applied 2026-12-17, "
                         "x-corrections pick 1)\n\n### Example\n\n| a | b |\n\n## Other\n")

    def test_apply_names_the_lines_as_the_written_file_has_them(self):
        rel = "personal/rules/c.md"
        self.put(rel, "## M/a\n\"quote\"\n\n## M/b\nx\n")
        code, out = self.apply_text(f"1. Add `Recurred: 2026-12-10` to {rel} \u00a7 M/b | \"x\"\n"
                                    f"2. Add `Recurred: 2026-12-11` to {rel} \u00a7 M/a | \"x\"\n", "1,2")
        lines = (self.brain / rel).read_text("utf-8").split("\n")
        for n, date in ((1, "2026-12-10"), (2, "2026-12-11")):
            at = next(i for i, l in enumerate(lines, 1) if l.startswith(f"Recurred: {date}"))
            self.assertIn(f"- pick {n}: {rel}:{at} added", out)

    def test_apply_note_dates_are_not_recurred_dates(self):
        self.apply("1")
        h = next(x for x in C.known_homes(self.brain, []) if x["item"] == "M/tight-drafts")
        self.assertEqual(h["recurred"], ["2026-10-01", "2026-12-11", "2026-12-12"])
        self.assertEqual(h["dates"], ["2026-10-01", "2026-12-11", "2026-12-12"])

    def test_apply_date_already_listed_changes_nothing(self):
        code, out = self.apply("8")
        self.assertIn("Files written: none", out)

    def test_apply_makes_a_recurred_line_when_missing(self):
        self.put("personal/rules/work/proto.md", "## Mode toggle holds still\n\nThe page never jumps.\n\n## Next item\n\nText.\n")
        self.put("drafts/x-corrections.md", "1. Add `Recurred: 2026-12-10` to personal/rules/work/proto.md \u00a7 Mode toggle holds still | \"jumps\" (2026-12-10)\n")
        with contextlib.redirect_stdout(io.StringIO()):
            C.main(["apply", "drafts/x-corrections.md", "--pick", "1", "--brain", str(self.brain), "--today", "2026-12-17"])
        text = (self.brain / "personal/rules/work/proto.md").read_text(encoding="utf-8")
        self.assertEqual(text, "## Mode toggle holds still\n\nThe page never jumps.\n\nRecurred: 2026-12-10 "
                               "(applied 2026-12-17, x-corrections pick 1)\n\n## Next item\n\nText.\n")

    def test_apply_numbered_check_gets_its_own_line(self):
        self.put("personal/stress/checks/launch-plan.md", "## Reader checks\n\n11. Not dense\n\n13. Goals are not tasks\n\n14. Names the subject\n")
        code, out = self.apply("4")
        text = (self.brain / "personal/stress/checks/launch-plan.md").read_text(encoding="utf-8")
        self.assertIn("13. Goals are not tasks\n    Recurred: 2026-12-11 (applied", text)
        self.assertIn("\n\n14. Names the subject", text)
        # an item with continuation lines: the Recurred line takes their indent, after them
        self.put("personal/stress/checks/launch-plan.md", "## Reader checks\n\n13. Goals are not tasks\n"
                 "   Source: owner, 2026-12-12\n\n14. Names the subject\n")
        self.apply("4")
        text = (self.brain / "personal/stress/checks/launch-plan.md").read_text(encoding="utf-8")
        self.assertIn("   Source: owner, 2026-12-12\n   Recurred: 2026-12-11 (applied", text)

    def test_apply_memory_and_new_rule_picks_touch_nothing(self):
        self.put("drafts/2026-12-17-corrections.md", self.DRAFT)
        before = {p: p.read_bytes() for p in self.brain.rglob("*") if p.is_file()}
        code, out = self.apply("2,3,9")
        self.assertEqual(code, 0)
        after = {p: p.read_bytes() for p in self.brain.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        self.assertIn("For the memory folder", out)
        self.assertIn("short-names-check.md", out)
        self.assertIn("../outside.md is outside the brain", out)
        self.assertIn("New rule? (the owner writes rules; nothing touched):\n- 3. New rule? A diagram", out)

    def test_apply_lesson_adds_then_raises_the_same_rule(self):
        code, out = self.apply("5,6")
        self.assertEqual(code, 0, out)
        text = (self.brain / "core/skills/stress/lessons.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Lessons: stress\n"))
        lines = [l for l in text.splitlines() if l.startswith("2026-")]
        self.assertEqual(lines, ['2026-12-12 | 2. Run the checks | "you missed the budget risk" | name every budget risk '
                                 'in the risk section | count 2 helpful 0 harmful 0 last 2026-12-15'])
        self.assertIn("added:", out)
        self.assertIn("after:  2026-12-12", out)

    def test_a_lesson_pick_counts_once_however_often_it_is_applied(self):
        head, tail = "1. New lesson in `core/skills/stress/lessons.md`: `", " | count 1 helpful 0 harmful 0 last 2026-12-12` | \"x\""
        draft = head + '2026-12-12 | 2. Run the checks | "x" | name every risk' + tail + "\r\n"
        lessons = self.brain / "core/skills/stress/lessons.md"
        path = self.brain / "drafts/y-corrections.md"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(draft.encode("utf-8"))
        run = lambda *x: self.run_main("apply", "drafts/y-corrections.md", "--pick", "1,1", "--brain", str(self.brain), "--today", "2026-12-17", *x)
        run("--dry-run")
        self.assertEqual(path.read_bytes(), draft.encode("utf-8"))      # a dry run notes nothing
        code, out = run()
        self.assertEqual(code, 0, out)
        self.assertIn("Noted in y-corrections.md as applied: 1", out)
        self.assertEqual(path.read_bytes().count(b"\r\n"), path.read_bytes().count(b"\n"))
        first = lessons.read_bytes()
        self.assertIn(b"count 1 ", first)
        code, out = run()
        self.assertEqual((code, lessons.read_bytes()), (0, first))
        self.assertIn("already applied on 2026-12-17", out)

    def test_apply_unknown_pick_number_writes_nothing(self):
        before = {p: p.read_bytes() for p in self.brain.rglob("*") if p.is_file() and "drafts" not in p.parts}
        code, out = self.apply("1,42")
        self.assertEqual(code, 2)
        self.assertIn("no pick 42", out)
        after = {p: p.read_bytes() for p in self.brain.rglob("*") if p.is_file() and "drafts" not in p.parts}
        self.assertEqual(before, after)

    def test_apply_dry_run_writes_nothing(self):
        before = (self.brain / "personal/rules/writing/style.md").read_bytes()
        code, out = self.apply("1,5", "--dry-run")
        self.assertIn("dry run", out)
        self.assertEqual(before, (self.brain / "personal/rules/writing/style.md").read_bytes())
        self.assertFalse((self.brain / "core/skills/stress/lessons.md").exists())

    def test_apply_keeps_crlf(self):
        p = self.brain / "personal/rules/writing/style.md"
        p.write_bytes(RULES.replace("\n", "\r\n").encode("utf-8"))
        self.apply("7")
        raw = p.read_bytes().decode("utf-8")
        self.assertNotIn("\n", raw.replace("\r\n", ""))
        self.assertIn("Recurred: 2026-11-02, 2026-12-12 (applied", raw)

    def test_propose_lesson_line_has_every_field(self):
        self.put("core/skills/stress/SKILL.md", "---\nname: stress\n---\n\n## Steps\n\n1. **Load.** Read.\n"
                 "2. **Risk section.** Write the risks.\n3. **Review.** Check it.\n")
        self.session("q", [user("write it", "2026-12-11T08:00:00Z", "q1"), skill_call("stress", "2026-12-11T08:00:30Z"),
                           reply(LONG, "2026-12-11T08:01:00Z"),
                           user("why is the risk section missing the budget", "2026-12-11T08:02:00Z", "q2"),
                           reply(LONG, "2026-12-11T08:03:00Z"),
                           user("no, the budget is wrong", "2026-12-11T08:04:00Z", "q3")])
        self.run_main("propose", "--since", "2026-12-10", "--projects", str(self.proj), "--brain", str(self.brain),
                      "--today", "2026-12-17")
        text = (self.brain / "drafts/2026-12-17-corrections.md").read_text(encoding="utf-8")
        self.assertNotIn("<step>", text)
        self.assertNotIn("<rule it implies>", text)
        self.assertIn("| 2. Risk section | why is the risk section missing the budget | ? | count 1", text)
        self.assertIn("| ? (stress) | no, the budget is wrong | ? | count 1", text)
        # the draft's lesson picks are ready for apply
        n = next(l.split(".")[0] for l in text.splitlines() if "Risk section" in l)
        code, out = self.run_main("apply", "drafts/2026-12-17-corrections.md", "--pick", n, "--brain", str(self.brain))
        self.assertEqual(code, 0)
        self.assertIn("2. Risk section", (self.brain / "core/skills/stress/lessons.md").read_text(encoding="utf-8"))

    # ---- lessons a run applied: joined in export, counted by apply --counts

    STRESS_LESSONS = ("# Lessons: stress\n\n"
                      "2026-12-01 | 2. Run the checks | \"you missed the budget risk\" | name every budget risk | count 1 helpful 0 harmful 0 last 2026-12-01\n"
                      "2026-12-02 | 4. Fix | \"keep the table\" | keep the full findings table | count 1\n")

    def k(self, n):
        """The stored ref of line n of STRESS_LESSONS."""
        return f"core/skills/stress/lessons.md#{S.lesson_key(self.STRESS_LESSONS.splitlines()[n - 1])}"

    def applied_brain(self):
        self.put("core/skills/stress/lessons.md", self.STRESS_LESSONS)
        self.put("core/skills/stress/runs.md", "# Runs: stress\n\n"
                 "2026-12-11 | applied | core/skills/stress/lessons.md:3, core/skills/stress/lessons.md:4 | session sess-a skill stress\n"
                 "2026-12-12 | applied | core/skills/stress/lessons.md:3 | session 2026-12-12 skill stress\n"
                 "2026-12-05 | applied | core/skills/stress/lessons.md:3\n")

    def test_export_joins_each_message_to_its_sessions_applied_lessons(self):
        self.applied_brain()
        self.session("sess-a", [user("stress this", "2026-12-11T08:00:00Z", "a1"), reply(LONG, "2026-12-11T08:01:00Z"),
                                user("too long, drop the table", "2026-12-11T08:02:00Z", "a2")])
        self.session("sess-b", [skill_call("stress", "2026-12-12T08:00:00Z"), reply(LONG, "2026-12-12T08:01:00Z"),
                                user("good, ship it", "2026-12-12T08:02:00Z", "b1")])
        self.session("sess-c", [user("unrelated", "2026-12-12T09:00:00Z", "c1")])
        rows, _ = C.export_rows("2026-12-10", [self.proj], self.brain)
        a = [r for r in rows if r["session"] == "sess-a"]
        self.assertEqual([u["ref"] for u in a[0]["applied"]], [self.k(3), self.k(4)])   # older file:line refs read as keys
        self.assertEqual(a[0]["applied"][1]["rule"], "keep the full findings table")
        self.assertEqual(a[0]["applied"][0]["session"], "sess-a")
        self.assertEqual(a[1]["applied"], [])                      # one message per session carries the list
        b = [r for r in rows if r["session"] == "sess-b"][0]       # recorded under its date: joined by skill and date
        self.assertEqual(b["skill"], "stress")
        self.assertEqual([(u["ref"], u["session"]) for u in b["applied"]], [(self.k(3), "2026-12-12")])
        c = [r for r in rows if r["session"] == "sess-c"][0]       # same date, no skill running: not joined
        # the list sits on the first message while the skill runs, not on an earlier one
        with open(self.brain / "core/skills/stress/runs.md", "a", encoding="utf-8") as fh:
            fh.write("2026-12-13 | applied | core/skills/stress/lessons.md:4 | session sess-d skill stress\n")
        self.session("sess-d", [user("morning ask", "2026-12-13T07:00:00Z", "d1"), reply("ok", "2026-12-13T07:01:00Z"),
                                skill_call("stress", "2026-12-13T08:00:00Z"), reply(LONG, "2026-12-13T08:01:00Z"),
                                user("keep the table", "2026-12-13T08:02:00Z", "d2")])
        d = [r for r in C.export_rows("2026-12-10", [self.proj], self.brain)[0] if r["session"] == "sess-d"]
        self.assertEqual((d[0]["applied"], [u["ref"] for u in d[1]["applied"]]), ([], [self.k(4)]))
        self.assertEqual(c["applied"], [])
        # a counted pair drops out of the export
        with open(self.brain / "core/skills/stress/runs.md", "a", encoding="utf-8") as fh:
            fh.write("2026-12-17 | counted | core/skills/stress/lessons.md:4 harmful | session sess-a\n")
        rows, _ = C.export_rows("2026-12-10", [self.proj], self.brain)
        a = [r for r in rows if r["session"] == "sess-a"]
        self.assertEqual([u["ref"] for u in a[0]["applied"]], [self.k(3)])

    COUNTS_DRAFT = """# Corrections

1. New rule? x | "y" (2026-12-11)

## Counts

- bump core/skills/stress/lessons.md:4 harmful session sess-a because "too long, drop the table"
- bump core/skills/stress/lessons.md:3 helpful session sess-a because kept
- bump core/skills/stress/lessons.md:3 helpful session 2026-12-12 because "good, ship it"
- bump core/skills/stress/lessons.md:3 helpful session never-applied because kept
- bump core/skills/stress/lessons.md:1 helpful session sess-a because kept
- bump core/skills/stress/lessons.md:3 maybe session sess-a because kept
"""

    def counts(self, *extra):
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            code = C.main(["apply", "--counts", "drafts/2026-12-17-corrections.md", "--brain", str(self.brain),
                           "--today", "2026-12-17", *extra])
        return code, buf.getvalue() + err.getvalue()

    def test_apply_counts_bumps_each_applied_lesson_once(self):
        self.applied_brain()
        self.put("drafts/2026-12-17-corrections.md", self.COUNTS_DRAFT)
        lessons = self.brain / "core/skills/stress/lessons.md"
        code, out = self.counts("--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("Counted (3)", out)
        self.assertEqual(lessons.read_text(encoding="utf-8"), self.STRESS_LESSONS)
        code, out = self.counts()
        self.assertEqual(code, 0, out)
        lines = lessons.read_text(encoding="utf-8").splitlines()
        # last is the session's date (its applied line's), not the counting day 2026-12-17
        self.assertTrue(lines[2].endswith("count 1 helpful 2 harmful 0 last 2026-12-12"), lines[2])
        self.assertTrue(lines[3].endswith("count 1 helpful 0 harmful 1 last 2026-12-11"), lines[3])
        self.assertIn("never-applied: no applied line records it", out)
        self.assertIn("lessons.md:1", out.split("Skipped")[1])           # not a lesson line
        self.assertIn("not in the Counts form", out.split("Skipped")[1])
        log = (self.brain / "core/skills/stress/runs.md").read_text(encoding="utf-8")
        self.assertIn(f"2026-12-17 | counted | {self.k(4)} harmful | session sess-a\n", log)
        self.assertEqual(log.count("| counted |"), 3)
        # a rerun counts nothing
        code, out = self.counts()
        self.assertIn("Counted (0)", out)
        self.assertEqual(lessons.read_text(encoding="utf-8").splitlines(), lines)
        self.assertEqual(out.count("already counted"), 3)
        # the picks still apply in the same call, and apply needs one of the two
        code, out = self.run_main("apply", "drafts/2026-12-17-corrections.md", "--pick", "1", "--brain", str(self.brain))
        self.assertEqual(code, 0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(C.main(["apply", "--brain", str(self.brain)]), 2)

    def test_harmful_path_end_to_end(self):
        """A run applies its lessons, the owner corrects one lesson's point in that session, the job's Counts line
        says harmful, apply --counts bumps it on the session's date, the scorer calls it harmful, and the next run
        no longer applies it."""
        self.put("core/skills/stress/lessons.md", self.STRESS_LESSONS)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(S.main(["applied", "stress", "--all-active", "--session", "sess-h", "--brain", str(self.brain),
                                     "--today", "2026-12-14"]), 0)
        self.session("sess-h", [user("stress the plan", "2026-12-14T08:00:00Z", "h1"), skill_call("stress", "2026-12-14T08:00:10Z"),
                                reply(LONG, "2026-12-14T08:01:00Z"),
                                user("no, stop cutting the findings table, keep it whole", "2026-12-14T08:02:00Z", "h2")])
        rows, _ = C.export_rows("2026-12-10", [self.proj], self.brain)
        row = next(r for r in rows if r["session"] == "sess-h" and r["applied"])
        self.assertEqual([u["ref"] for u in row["applied"]], [self.k(3), self.k(4)])
        corr = next(r for r in rows if r["session"] == "sess-h" and "findings table" in r["text"])
        self.assertEqual((corr["skill"], C.classify(corr["text"], corr["prev"])[0]), ("stress", "correction"))
        # the job's STEP 3: the correction is on lesson 4's point (the findings table); lesson 3's never came up
        ref = next(u["ref"] for u in row["applied"] if "findings table" in u["rule"])
        self.put("drafts/2026-12-17-corrections.md", "# Corrections\n\n## Counts\n\n"
                 f"- bump {ref} harmful session sess-h because \"no, stop cutting the findings table, keep it whole\"\n")
        code, out = self.counts()
        self.assertEqual(code, 0, out)
        self.assertIn("Counted (1)", out)
        line = (self.brain / "core/skills/stress/lessons.md").read_text(encoding="utf-8").splitlines()[3]
        self.assertTrue(line.endswith("count 1 helpful 0 harmful 1 last 2026-12-14"), line)
        b = S.Brain(self.brain, S.dt.date(2026, 12, 17), 3, self.root / "claude")
        verdicts = {i["item"].split(" ", 1)[1]: i["verdict"] for i in S.score_lessons(b)}
        self.assertEqual(verdicts["keep the full findings table"], "harmful")
        self.assertEqual(verdicts["name every budget risk"], "healthy")
        # the next session applies only the lesson not scored harmful; the counted pair is out of the export
        with contextlib.redirect_stdout(io.StringIO()):
            S.main(["applied", "stress", "--all-active", "--session", "sess-i", "--brain", str(self.brain), "--today", "2026-12-17"])
        last = (self.brain / "core/skills/stress/runs.md").read_text(encoding="utf-8").splitlines()[-1]
        self.assertEqual(last, f"2026-12-17 | applied | {self.k(3)} | session sess-i skill stress")
        rows, _ = C.export_rows("2026-12-10", [self.proj], self.brain)
        self.assertEqual([u["ref"] for r in rows if r["session"] == "sess-h" for u in r["applied"]], [self.k(3)])

    def test_job_prompt_counts_form_is_the_one_apply_reads(self):
        prompt = (HERE.parents[1] / "scripts/jobs/prompts/corrections.md").read_text(encoding="utf-8")
        form = next(ln.strip().strip("`") for ln in prompt.splitlines() if ln.strip().startswith("`- bump <ref>"))
        line = (form.replace("<ref>", "core/skills/stress/lessons.md:3").replace("helpful|harmful", "harmful")
                .replace("<session>", "0a1b2c3d-4e5f").replace('<their words verbatim, or "kept">', '"no table"'))
        m = C.COUNT_LINE.match(line)
        self.assertIsNotNone(m, line)
        self.assertEqual(m.groups(), ("core/skills/stress/lessons.md:3", "harmful", "0a1b2c3d-4e5f", '"no table"'))
        m = C.COUNT_LINE.match(line.replace("lessons.md:3", "lessons.md#8db28143"))     # the export's key form
        self.assertEqual(m.group(1), "core/skills/stress/lessons.md#8db28143")
        self.assertIn("scores.py applied <skill> --all-active",
                      (HERE.parents[1] / "skills/_learn.md").read_text(encoding="utf-8"))

    def test_bad_since_exits_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(C.main(["scan", "--since", "yesterday", "--projects", str(self.proj)]), 2)


if __name__ == "__main__":
    unittest.main()
