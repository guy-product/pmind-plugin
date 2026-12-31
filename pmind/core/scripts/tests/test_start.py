"""Tests for core/scripts/start.py. Run: python3 -m unittest discover -s core/scripts/tests

Each test works on a temp copy of the blank config templates (_fixture.template), never on the
repo itself and never on a brain's own filled config.
"""
import json, pathlib, shutil, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _fixture import ENGINE, copy_templates, template  # noqa: E402

MORE_NO = "\n"  # the "More setup ... Answer them now? [y/N]" prompt after the core questions

START = ENGINE / "core" / "scripts" / "start.py"
CONFIG = ["company/COMPANY.md", "personal/PERSONAL.md", "company/leak-terms.txt", "knowledge/strategy.md"]
COPY = CONFIG + ["core/installer/questions.json"]

ANSWERS = {
    "company.name": "Acme Notes",
    "company.sells": "A note-taking app for sales teams",
    "company.customers": "Sales teams of 20 to 200 people",
    "company.stage": "Series A, 60 people",
    "company.teams": "Capture, Insights",
    "company.people": ["Priya; engineering lead, Capture; PRDs for Capture", "Lee; design lead; design handovers"],
    "tools.chat": "Slack",
    "tools.docs": "Notion",
    "me.name": "Sam",
    "me.role": "Product manager for Capture",
    "me.reports_to": "Rae; head of product",
    "me.never_words": "leverage, utilize",
    "goals.quarter": ["Half of new teams record a call in week one", "Setup under 10 minutes"],
}


def headings(text):
    return [ln for ln in text.splitlines() if ln.startswith("#")]


class StartTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-start-"))
        copy_templates(self.tmp, CONFIG)
        (self.tmp / "core" / "installer").mkdir(parents=True)
        shutil.copyfile(ENGINE / "core/installer/questions.json", self.tmp / "core/installer/questions.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def read(self, rel):
        return (self.tmp / rel).read_text("utf-8")

    def run_start(self, answers=None, *extra, stdin=None):
        args = [sys.executable, "-I", str(START), "--root", str(self.tmp), "--no-intro", *extra]
        if answers is not None:
            f = self.tmp / "answers.json"
            f.write_text(json.dumps(answers), encoding="utf-8")
            args += ["--answers", str(f)]
        r = subprocess.run(args, input=stdin, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def snapshot(self):
        return {rel: (self.tmp / rel).read_bytes() for rel in COPY}

    def test_list_prints_every_core_question_and_writes_nothing(self):
        self.run_start({"me.name": "Sam"})
        before = self.snapshot()
        data = json.loads((self.tmp / "core/installer/questions.json").read_text("utf-8"))
        core, more = self.run_start(None, "--list"), self.run_start(None, "--list", "more")
        for q in data["questions"]:
            self.assertIn(f"\n{q['id']}", "\n" + core)
            self.assertIn(q["ask"], core)
        self.assertIn("[now: Sam]", core)
        for q in data["installer_questions"]:
            self.assertIn(q["ask"], more)
            self.assertNotIn(q["ask"], core)
        self.assertEqual(before, self.snapshot())

    def test_fresh_fill(self):
        before = {rel: self.read(rel) for rel in COPY}
        self.run_start(ANSWERS)
        company = self.read("company/COMPANY.md")
        personal = self.read("personal/PERSONAL.md")
        self.assertIn("- Name: Acme Notes", company)
        self.assertIn("- Product, one line: A note-taking app for sales teams", company)
        self.assertIn("- Customers: Sales teams of 20 to 200 people", company)
        self.assertIn("- Teams, in display order: Capture, Insights", company)
        self.assertIn("| Priya | engineering lead, Capture | PRDs for Capture |", company)
        self.assertIn("| Rae | manager of the owner, head of product |  |", company)
        self.assertNotIn("| <name> |", company)
        self.assertIn("| Team chat | Slack |", company)
        self.assertIn("| Docs and specs | Notion | drafts are written in this brain first |", company)
        self.assertIn("- Name: Sam", personal)
        self.assertIn("- Reports to: Rae; head of product", personal)
        self.assertIn("- Words I never use: leverage, utilize", personal)
        self.assertIn("- Em dashes: allowed", personal, "no answer: the neutral default")
        strategy = self.read("knowledge/strategy.md")
        self.assertIn("1. Half of new teams record a call in week one\n2. Setup under 10 minutes", strategy)
        terms = [ln for ln in self.read("company/leak-terms.txt").splitlines() if ln and not ln.startswith("#")]
        self.assertEqual(terms, ["Acme Notes", "name:Priya", "name:Lee", "name:Sam", "name:Rae"], "people as name: terms")
        for rel in COPY[:4]:
            self.assertEqual(headings(before[rel]), headings(self.read(rel)), rel)

    def test_skipped_questions_keep_placeholders(self):
        self.run_start({"company.name": "Acme Notes", "me.handle": ""})
        self.assertIn("- Chat handle: <@handle", self.read("personal/PERSONAL.md"))
        self.assertIn("| <name> | <manager of the owner> |", self.read("company/COMPANY.md"))

    def test_dry_run_writes_nothing(self):
        before = self.snapshot()
        out = self.run_start(ANSWERS, "--dry-run")
        self.assertEqual(before, self.snapshot())
        self.assertIn("dry run, nothing written", out)
        self.assertIn("fill     company/COMPANY.md § Company > Name: Acme Notes", out)
        self.assertIn("Dry run: nothing written", out)
        self.assertNotIn("run /load", out)
        self.assertIn("Names would go to company/leak-terms.txt", out)
        self.assertNotIn("Names went", out)

    def test_rerun_changes_nothing(self):
        self.run_start(ANSWERS)
        first = self.snapshot()
        out = self.run_start(ANSWERS)
        self.assertEqual(first, self.snapshot())
        self.assertIn("Wrote 0 files", out)

    def test_filled_field_kept_without_a_yes(self):
        self.run_start({"company.name": "Acme Notes", "me.role": "PM"})
        out = self.run_start({"company.name": "Acme Labs", "me.role": "Lead PM"})
        self.assertIn("- Name: Acme Notes", self.read("company/COMPANY.md"))
        self.assertIn("- Role: PM", self.read("personal/PERSONAL.md"))
        self.assertIn("kept", out)
        self.run_start({"company.name": "Acme Labs", "me.role": "Lead PM", "_overwrite": ["me.role"]})
        self.assertIn("- Name: Acme Notes", self.read("company/COMPANY.md"))
        self.assertIn("- Role: Lead PM", self.read("personal/PERSONAL.md"))
        self.run_start({"company.name": "Acme Labs"}, "--overwrite")
        self.assertIn("- Name: Acme Labs", self.read("company/COMPANY.md"))

    def test_a_comma_list_with_no_semicolon_stays_one_list(self):
        self.run_start({"install.competitors": "Globex, Initech",
                        "install.cadence": "daily chat mentions, weekly release notes"})
        company, personal = self.read("company/COMPANY.md"), self.read("personal/PERSONAL.md")
        self.assertIn("- Tier 1 names: Globex, Initech\n", company)
        self.assertNotIn("- Tier 2 names: Initech", company)
        self.assertIn("- Recurring reads at session start: daily chat mentions, weekly release notes\n", personal)
        self.assertNotIn("- Floor: daily", personal)

    def test_a_floor_first_still_splits_on_the_comma(self):
        self.run_start({"install.cadence": "15%, daily chat mentions"})
        personal = self.read("personal/PERSONAL.md")
        self.assertIn("- Floor: 15%\n", personal)
        self.assertIn("- Recurring reads at session start: daily chat mentions\n", personal)

    def test_a_yes_to_one_row_leaves_the_other_rows_of_its_question(self):
        self.run_start({"install.writing_taste": "yes; title only; none"})
        out = self.run_start({"install.writing_taste": "no; none; none"})
        self.assertIn("kept     personal/PERSONAL.md § Writing taste > Bold: already", out)
        self.run_start({"install.writing_taste": "no; none; none",
                        "_overwrite": ["personal/PERSONAL.md § Writing taste > Bold"]})
        personal = self.read("personal/PERSONAL.md")
        self.assertIn("- Bold: none\n", personal)
        self.assertIn("- Bare lines: yes\n", personal)

    def test_a_declined_manager_goes_in_no_file(self):
        self.run_start({"me.reports_to": "Rae; VP product"})
        self.run_start({"me.reports_to": "Orla; head of product"})
        self.assertIn("- Reports to: Rae", self.read("personal/PERSONAL.md"))
        self.assertNotIn("Orla", self.read("company/COMPANY.md"))
        self.assertNotIn("Orla", self.read("company/leak-terms.txt"))
        self.run_start({"me.reports_to": "Orla; head of product"}, "--overwrite")
        self.assertIn("Orla", self.read("company/COMPANY.md"))
        self.assertIn("name:Orla", self.read("company/leak-terms.txt"))

    def test_crlf_and_utf8_kept(self):
        p = self.tmp / "personal/PERSONAL.md"
        p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.run_start({"me.name": "Zoë", "me.good_week": "Two calls, one spec"})
        raw = p.read_bytes()
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        self.assertIn("- Name: Zoë".encode("utf-8"), raw)
        self.assertIn(b"- A good week: Two calls, one spec\r\n", raw)

    def test_unknown_id_is_an_error(self):
        f = self.tmp / "bad.json"
        f.write_text(json.dumps({"company.nmae": "x"}), encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", str(START), "--root", str(self.tmp), "--answers", str(f)],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)
        self.assertIn("company.nmae", r.stderr)

    def test_a_broken_answers_file_is_one_line(self):
        f = self.tmp / "bad.json"
        for text in ("", '{"company.name": "x",}', "[1]"):
            f.write_text(text, encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(START), "--root", str(self.tmp), "--answers", str(f)],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("is not valid JSON", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_interactive_one_answer_then_write(self):
        n = len(json.loads(self.read("core/installer/questions.json"))["questions"])
        stdin = "Acme Notes\n" + "\n" * (n - 1) + MORE_NO + "w\n"
        out = self.run_start(None, stdin=stdin)
        self.assertIn("[1/%d]" % n, out)
        self.assertIn("== More setup", out)
        self.assertIn("== Review", out)
        self.assertIn("- Name: Acme Notes", self.read("company/COMPANY.md"))
        self.assertIn("- Name: <your first name>", self.read("personal/PERSONAL.md"))

    def test_interactive_quit_writes_nothing(self):
        before = self.snapshot()
        out = self.run_start(None, stdin="Acme Notes\n")
        self.assertIn("Nothing written", out)
        self.assertEqual(before, self.snapshot())

    def test_interactive_conflict_asks(self):
        self.run_start({"company.name": "Acme Notes"})
        n = len(json.loads(self.read("core/installer/questions.json"))["questions"])
        out = self.run_start(None, stdin="Acme Labs\n" + "\n" * (n - 1) + MORE_NO + "w\nn\n")
        self.assertIn("Replace it with 'Acme Labs'?", out)
        self.assertIn("- Name: Acme Notes", self.read("company/COMPANY.md"))

    def test_question_targets_exist_in_templates(self):
        data = json.loads((ENGINE / "core/installer/questions.json").read_text("utf-8"))
        ids = [q["id"] for q in data["questions"]]
        self.assertEqual(len(ids), len(set(ids)))
        for q in data["questions"]:
            for t in q["targets"]:
                if "section" in t:
                    text = (self.tmp / t["file"]).read_text("utf-8")
                    self.assertIn("## " + t["section"], text, q["id"])

    def test_partly_filled_row_is_never_dropped_without_a_yes(self):
        p = self.tmp / "company/COMPANY.md"
        text = p.read_text("utf-8")
        hand = "| Tess Ng | VP Product, my manager | <planning-period review deck> |"
        text = text.replace("| <name> | <manager of the owner> | <planning-period review deck> |", hand)
        p.write_text(text, encoding="utf-8")
        out = self.run_start({"company.people": ["Sam Park; design lead; design handovers"]})
        company = self.read("company/COMPANY.md")
        self.assertIn(hand, company)
        self.assertIn("| Sam Park | design lead | design handovers |", company)
        self.assertNotIn("| <name> | <engineering lead, team X> |", company)
        self.assertIn("3 template rows", out)
        self.assertRegex(out, r"kept\s+company/COMPANY.md § People and roles > row 'Tess Ng'")
        self.run_start({"company.people": ["Sam Park; design lead; design handovers"],
                        "_overwrite": ["company.people"]})
        self.assertIn(hand, self.read("company/COMPANY.md"), "no row added, so nothing is dropped")
        self.run_start({"company.people": ["Rae; head of product; planning deck"],
                        "_overwrite": ["company.people"]})
        self.assertNotIn("Tess Ng", self.read("company/COMPANY.md"))

    def test_declined_name_never_goes_to_leak_terms(self):
        self.run_start({"company.name": "Acme Notes"})
        n = len(json.loads(self.read("core/installer/questions.json"))["questions"])
        out = self.run_start(None, stdin="Acme Labs\n" + "\n" * (n - 1) + MORE_NO + "w\nn\n")
        self.assertIn("- Name: Acme Notes", self.read("company/COMPANY.md"))
        self.assertNotIn("Acme Labs", self.read("company/leak-terms.txt"))
        self.assertNotRegex(out, r"add\s+company/leak-terms.txt: Acme Labs")
        self.run_start({"company.name": "Acme Labs"})
        self.assertNotIn("Acme Labs", self.read("company/leak-terms.txt"))
        self.run_start({"company.name": "Acme Labs"}, "--overwrite")
        self.assertIn("Acme Labs", self.read("company/leak-terms.txt"))

    def manager_rows(self):
        return [ln for ln in self.read("company/COMPANY.md").splitlines() if "manager of the owner" in ln]

    def test_a_kept_manager_adds_no_second_manager_row(self):
        self.run_start(ANSWERS)
        out = self.run_start({"me.reports_to": "Odile; VP product"})
        self.assertRegex(out, r"kept .*Reports to")
        self.assertIn("- Reports to: Rae; head of product", self.read("personal/PERSONAL.md"))
        self.assertEqual(self.manager_rows(), ["| Rae | manager of the owner, head of product |  |"])
        self.assertNotIn("Odile", self.read("company/leak-terms.txt"))

    def test_a_replaced_manager_keeps_the_row_without_the_manager_role(self):
        self.run_start(ANSWERS)
        self.run_start({"me.reports_to": "Odile; VP product", "_overwrite": ["me.reports_to"]})
        self.assertIn("- Reports to: Odile; VP product", self.read("personal/PERSONAL.md"))
        self.assertEqual(self.manager_rows(), ["| Odile | manager of the owner, VP product |  |"])
        self.assertIn("| Rae | head of product |  |", self.read("company/COMPANY.md"))

    def test_write_gates_are_asked_and_written(self):
        self.run_start({"gates.ask": "ticket tool, team chat", "gates.never": "the production database"})
        company = self.read("company/COMPANY.md")
        self.assertIn("- Needs a yes before any write: ticket tool, team chat", company)
        self.assertIn("- Never write at all: the production database", company)

    def test_open_sections_are_named(self):
        out = self.run_start({"company.name": "Acme Notes"})
        self.assertNotIn("Still holding", out)
        self.assertIn("Needed before a skill can run:", out)
        self.assertIn("company/COMPANY.md § Write gates > Needs a yes before any write: the gate mod", out)
        self.assertIn("personal/PERSONAL.md § Owner > Chat handle: /brief chat sweep, whats-open, slack-post", out)
        self.assertIn("company/COMPANY.md § Work tools > Calendar: /brief, 1:1 prep", out)
        self.assertNotIn("§ Company > Name:", out.split("Needed before")[1])
        self.assertRegex(out, r"\n\d+ optional sections left; see docs/install.md")
        self.assertNotIn("company/COMPANY.md § Design and prototypes", out)
        self.assertNotIn("§ Skill triggers", out)

    def test_no_team_chat_needs_no_chat_handle(self):
        out = self.run_start({"company.name": "Acme Notes", "tools.chat": "none"})
        self.assertNotIn("Chat handle", out.split("Wrote ")[1])

    def test_end_report_is_short_once_the_needed_fields_are_filled(self):
        answers = dict(ANSWERS, **{"tools.tickets": "Linear", "tools.calendar": "none", "me.handle": "@sam",
                                   "gates.ask": "ticket tool", "install.quarters": "calendar; 2 weeks"})
        out = self.run_start(answers, "--today", "2026-12-01")
        self.assertNotIn("Needed before a skill can run", out)
        tail = out.split("Wrote ")[1].split("Next steps")[0]
        self.assertEqual(len([ln for ln in tail.splitlines() if "optional sections left" in ln]), 1)

    def test_no_company_lists_no_company_fields(self):
        out = self.run_start({"company.name": "none", "me.name": "Sam"})
        self.assertNotIn("company/COMPANY.md §", out.split("Wrote ")[1])
        self.assertIn("personal/PERSONAL.md § Owner > Role", out)

    def test_next_steps_are_the_three_start_md_names(self):
        out = self.run_start({"company.name": "Acme Notes"})
        steps = out.split("Next steps")[1]
        self.assertIn("1. Open Claude Code in this folder; it loads by itself", steps)
        self.assertIn("2. Run /selftest", steps)
        self.assertNotIn("ingest this", steps)
        self.assertNotIn("4.", steps)
        self.assertIn("run /connect", steps)

    def test_calendar_quarters_fill_the_table(self):
        out = self.run_start({"install.quarters": "calendar; 2 weeks"}, "--today", "2026-12-01")
        company = self.read("company/COMPANY.md")
        self.assertIn("| Q4 2026 | 2026-10-01 | 2026-12-31 |\n| Q1 2027 | 2027-01-01 | 2027-03-31 |\n"
                      "| Q2 2027 | 2027-04-01 | 2027-06-30 |", company)
        self.assertNotIn("| <Q1> |", company)
        self.assertNotIn("§ Quarter dates:", out.split("Wrote ")[1])
        again = self.run_start({"install.quarters": "calendar; 2 weeks"}, "--today", "2026-12-01")
        self.assertIn("Wrote 0 files", again)

    def test_month_quarters_leave_the_table(self):
        self.run_start({"install.quarters": "Q1 starts in February; none"}, "--today", "2026-12-01")
        company = self.read("company/COMPANY.md")
        self.assertIn("- Quarters: Q1 starts in February", company)
        self.assertIn("| <Q1> |", company)

    def test_calendar_question_writes_the_tool_cell(self):
        self.run_start({"tools.calendar": "Google Calendar"})
        self.assertIn("| Calendar | Google Calendar |", self.read("company/COMPANY.md"))

    def test_numbered_list_replace_keeps_notes_between_items(self):
        p = self.tmp / "knowledge/strategy.md"
        self.run_start({"goals.quarter": ["Old one", "Old two"]})
        text = p.read_text("utf-8").replace("1. Old one\n", "1. Old one\n   - a note I wrote\n")
        p.write_text(text, encoding="utf-8")
        self.run_start({"goals.quarter": ["New one"], "_overwrite": ["goals.quarter"]})
        text = p.read_text("utf-8")
        self.assertIn("1. New one", text)
        self.assertNotIn("Old two", text)
        self.assertIn("   - a note I wrote", text)

    def test_company_none_is_never_a_leak_term(self):
        self.run_start({"company.name": "none", "me.name": "Sam"})
        terms = [ln for ln in self.read("company/leak-terms.txt").splitlines() if ln and not ln.startswith("#")]
        self.assertNotIn("none", [t.lower() for t in terms])
        self.assertIn("name:Sam", terms)

    def test_people_go_in_their_own_case_other_names_any_case(self):
        # A colleague named Max must never match "Math.max" or "--max-depth" (the leak scan).
        self.run_start({"company.name": "Harbor Lane", "me.name": "Will", "me.handle": "@will.b",
                        "company.people": ["Max; engineer; specs", "lee; designer; mocks"],
                        "me.reports_to": "Grace; head of product"})
        terms = [ln for ln in self.read("company/leak-terms.txt").splitlines() if ln and not ln.startswith("#")]
        self.assertEqual(terms, ["Harbor Lane", "name:Max", "name:Lee", "name:Will", "name:will.b", "name:Grace"],
                         "people as name: terms, a lower-case name capitalized, the handle without its @")
        self.run_start({"company.people": ["Max; engineer; specs"], "me.name": "Will"})
        again = [ln for ln in self.read("company/leak-terms.txt").splitlines() if ln and not ln.startswith("#")]
        self.assertEqual(terms, again, "a rerun adds no second line for a name already listed")

    def test_a_full_name_adds_the_first_name_too(self):
        # stranger-8 Should fix 1: "Thanks, Dana" names the owner
        self.run_start({"company.name": "Harbor Lane", "me.name": "Dana Reed",
                        "company.people": ["May Cohen; designer; mocks", "Lee; engineer; specs"],
                        "install.deck_kinds": ["quarterly review; none; Orla Finn"]})
        terms = [ln for ln in self.read("company/leak-terms.txt").splitlines() if ln and not ln.startswith("#")]
        for t in ("name:Dana Reed", "name:Dana", "name:May Cohen", "name:May", "name:Lee", "name:Orla Finn",
                  "name:Orla"):
            self.assertIn(t, terms)
        self.assertEqual(len(terms), len(set(terms)))

    def test_a_month_named_colleague_gets_the_accept_warning(self):
        out = self.run_start({"company.name": "Harbor Lane", "company.people": ["May Cohen; designer; mocks"]})
        self.assertIn("Named for a month: May.", out)
        self.assertIn("local/leak-ok.txt", out)
        self.assertNotIn('("in May", "by June")', out, "no bare phrase is advised")

    def test_every_month_named_colleague_is_named(self):
        # stranger-11 Nit 1: "every August" said for two colleagues
        out = self.run_start({"company.name": "Harbor Lane",
                              "company.people": ["August Lind; designer; mocks", "Jun Takahashi; engineer; specs"]})
        self.assertIn("Named for a month: August and Jun. The leak scan counts every August and Jun as these people", out)

    def test_handle_equal_to_the_name_adds_no_second_line(self):
        # name:Alex already matches @alex, so the handle question adds nothing; "none" never goes in.
        self.run_start({"company.name": "Harbor Lane", "me.name": "Alex", "me.handle": "@alex"})
        terms = [ln for ln in self.read("company/leak-terms.txt").splitlines() if ln and not ln.startswith("#")]
        self.assertEqual(terms, ["Harbor Lane", "name:Alex"])
        self.run_start({"me.handle": "none"})
        self.assertNotIn("none", self.read("company/leak-terms.txt").lower().splitlines())

    def test_company_none_skips_company_tools_and_gates(self):
        answers = dict(ANSWERS, **{"company.name": "None", "gates.ask": "team chat"})
        out = self.run_start(answers)
        company = self.read("company/COMPANY.md")
        self.assertIn("- Name: none", company)
        self.assertNotIn("A note-taking app", company)
        self.assertNotIn("Priya", company)
        self.assertNotIn("| Team chat | Slack |", company)
        self.assertNotIn("before any write: team chat", company)
        self.assertIn("- Name: Sam", self.read("personal/PERSONAL.md"))
        self.assertIn("No company: skipped the company, tools, gates questions", out)
        self.assertNotIn("none", self.read("company/leak-terms.txt").lower().splitlines())

    def test_interactive_company_none_skips_those_groups(self):
        data = json.loads(self.read("core/installer/questions.json"))
        qs = data["questions"]
        asked = [q for q in qs if q["id"] == "company.name" or q["group"] not in ("company", "tools", "gates")]
        stdin = "none\n" + "\n" * (len(asked) - 1) + MORE_NO + "w\n"
        out = self.run_start(None, stdin=stdin)
        self.assertNotIn("== Your tools", out)
        self.assertNotIn("== Write gates", out)
        self.assertIn("== You", out)
        self.assertIn("- Name: none", self.read("company/COMPANY.md"))

    def test_a_real_name_ends_no_company_mode(self):
        self.run_start({"company.name": "none"})
        self.run_start({"company.name": "Acme Notes"})
        self.assertIn("- Name: Acme Notes", self.read("company/COMPANY.md"))
        self.assertIn("Acme Notes", self.read("company/leak-terms.txt"))

    def test_question_text_names_no_company_mode(self):
        data = json.loads((ENGINE / "core/installer/questions.json").read_text("utf-8"))
        q = next(q for q in data["questions"] if q["id"] == "company.name")
        self.assertIn("none", q["ask"])
        self.assertIn("core/rules/no-company.md", q["ask"])

    def test_writes_brain_config(self):
        out = self.run_start({"company.name": "Acme Notes"})
        self.assertTrue((self.tmp / "brain.config.json").is_file(), out)
        json.loads(self.read("brain.config.json"))

    def test_dry_run_builds_no_config(self):
        self.run_start({"company.name": "Acme Notes"}, "--dry-run")
        self.assertFalse((self.tmp / "brain.config.json").exists())

    def test_an_answer_outside_the_choices_is_named(self):
        out = self.run_start({"company.name": "Acme Notes", "me.em_dashes": "sometimes"})
        self.assertIn("'sometimes' is not one of", out)

    def test_no_missing_installer_skill_named(self):
        out = self.run_start({"company.name": "Acme Notes", "install.quarters": "Calendar quarters"})
        self.assertNotIn("pm-brain-install", out)
        self.assertIn("run /connect", out)
        self.assertNotIn("not written", out)
        for rel in ("core/scripts/start.py", "core/installer/questions.json", "core/installer/answers.example.json"):
            self.assertNotIn("pm-brain-install", (ENGINE / rel).read_text("utf-8"), rel)


class AnswersExampleTest(unittest.TestCase):
    """core/installer/answers.example.json answers every question id, and start.py takes it as is."""

    def test_example_covers_every_question_id(self):
        data = json.loads((ENGINE / "core/installer/questions.json").read_text("utf-8"))
        example = json.loads((ENGINE / "core/installer/answers.example.json").read_text("utf-8"))
        every = data["questions"] + data["installer_questions"]
        want = {q["id"] for q in every}
        got = {k for k in example if not k.startswith("_")}
        self.assertEqual(want - got, set(), "ids with no example answer")
        self.assertEqual(got - want, set(), "example answers with no question")
        multi = {q["id"] for q in every if q.get("multi")}
        for k in got:
            self.assertEqual(isinstance(example[k], list), k in multi, k)
            self.assertTrue(example[k], k)

    def test_start_takes_the_example(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-example-"))
        try:
            copy_templates(tmp)
            r = subprocess.run([sys.executable, "-I", str(START), "--root", str(tmp), "--no-intro",
                                "--questions", str(ENGINE / "core/installer/questions.json"),
                                "--answers", str(ENGINE / "core/installer/answers.example.json")],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("not written", r.stdout)
            self.assertNotIn("kept  ", r.stdout)
            self.assertNotIn("skipped  ", r.stdout)
            self.assertNotIn("Skipped (", r.stdout)
            company = (tmp / "company/COMPANY.md").read_text("utf-8")
            self.assertIn("- Needs a yes before any write: ", company)
            self.assertNotIn("| <name> |", company)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class MoreSetupTest(unittest.TestCase):
    """The more-setup answers (installer_questions, install.*) are written to their home sections."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-more-"))
        copy_templates(self.tmp)
        (self.tmp / "core" / "installer").mkdir(parents=True)
        shutil.copyfile(ENGINE / "core/installer/questions.json", self.tmp / "core/installer/questions.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def read(self, rel):
        return (self.tmp / rel).read_text("utf-8")

    def run_start(self, answers=None, *extra, stdin=None):
        args = [sys.executable, "-I", str(START), "--root", str(self.tmp), "--no-intro", *extra]
        if answers is not None:
            f = self.tmp / "answers.json"
            f.write_text(json.dumps(answers), encoding="utf-8")
            args += ["--answers", str(f)]
        r = subprocess.run(args, input=stdin, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def example(self):
        return json.loads((ENGINE / "core/installer/answers.example.json").read_text("utf-8"))

    def test_every_more_setup_answer_is_written(self):
        ex = self.example()
        out = self.run_start(ex)
        # Names come from the example file, so this test file never holds them (the leak scan).
        tier1, tier2 = [x.strip() for x in ex["install.competitors"].split(";")]
        kind, model, reader = [x.strip() for x in ex["install.deck_kinds"][0].split(";")]
        company, personal = self.read("company/COMPANY.md"), self.read("personal/PERSONAL.md")
        data, deck = self.read("company/data.md"), self.read("company/deck.md")
        want = {
            "install.product_terms": (company, "- Feature names come from: The help center and the left navigation"),
            "install.quarters": (company, "- Quarters: calendar\n- Planning period length: 2 weeks"),
            "install.name_teams": (company, "- Name the team, never a person, in anything shared outside the owner: yes"),
            "install.slides": (company, "| Slides | Google Slides |"),
            "install.channels": (company, "| Customer-reported bugs | #bugs |\n| Competitor news | none |"),
            "install.ticket_prefixes": (company, "- Projects: PRJ-\n- Issues by team: RTE-, DRV-"),
            "install.code_repo": (company, "| Code repo | none |"),
            "install.database": (data, "- Database: none"),
            "install.ticket_fields": (company, "- Never add to a ticket or project without being asked: dates, assignees, priority"),
            "install.test_accounts": (data, "| Sandbox account | 1001 | internal demo |"),
            "install.competitors": (company, f"- Tier 1 names: {tier1}\n- Tier 2 names: {tier2}"),
            "install.deck_theme": (deck, "- Slides theme or master deck: none"),
            "install.deck_kinds": (deck, f"| {kind} | {model} |  | {reader} |  |"),
            "install.deck_roadmap": (deck, "- Roadmap sheet: none"),
            "install.design_system": (self.read("company/design/design-system.md"), "| Repo | none |"),
            "install.prototype": (self.read("company/prototype.md"), "| Prototype repo | none |"),
            "install.autonomy": (personal, "## Autonomy setting\n\nAct and tell."),
            "install.writing_taste": (personal, "- Bare lines: yes"),
            "install.cadence": (personal, "- Recurring reads at session start: daily chat mentions"),
            "install.routines": (personal, "- Daily brief: on\n"),
            "install.voice": (self.read("personal/voice-examples.md"), "Shipped the new route export today."),
            "install.leak_terms": (self.read("company/leak-terms.txt"), ex["install.leak_terms"][0]),
        }
        data_q = json.loads(self.read("core/installer/questions.json"))
        self.assertEqual(set(want), {q["id"] for q in data_q["installer_questions"]}, "a more-setup id with no check")
        for qid, (text, line) in want.items():
            self.assertIn(line, text, qid)
        self.assertIn("- Bold: title only", personal)
        self.assertIn("- 1:1 prep: day before\n", personal)
        self.assertIn("- Weekly changelog: Monday\n", personal)
        self.assertIn("- Work week: Monday to Friday\n", personal)
        self.assertIn("| Calendar | Google Calendar |", company)
        self.assertNotIn("| <Q1> |", company)
        terms = self.read("company/leak-terms.txt").splitlines()
        self.assertIn(tier1, terms)
        self.assertIn(tier2, terms)
        self.assertNotIn("<paste the post exactly as sent>", self.read("personal/voice-examples.md"))
        self.assertNotIn("not written", out)
        self.assertNotIn("skipped  ", out)
        again = self.run_start(self.example())
        self.assertIn("Wrote 0 files", again)

    def test_ticket_field_gate_passes_the_config_check(self):
        answers = {k: v for k, v in self.example().items() if not k.startswith("install.")}
        answers["install.ticket_fields"] = "never"
        self.run_start(answers)
        self.assertIn("- Never add to a ticket or project without being asked: dates, assignees, priority",
                      self.read("company/COMPANY.md"))
        r = subprocess.run([sys.executable, "-I", str(ENGINE / "core/scripts/selftest_checks.py"), "config",
                            "--root", str(self.tmp)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Never add", r.stdout)

    def test_docs_tool_goes_in_the_tool_cell(self):
        for tool in ("Notion", "Confluence", "Google Docs"):
            copy_templates(self.tmp, ["company/COMPANY.md"])
            self.run_start({"tools.docs": tool})
            company = self.read("company/COMPANY.md")
            self.assertIn(f"| Docs and specs | {tool} | drafts are written in this brain first |", company)
        copy_templates(self.tmp, ["company/COMPANY.md"])
        self.run_start({"tools.docs": "this brain"})
        self.assertIn("| Docs and specs | this brain, `knowledge/` | |", self.read("company/COMPANY.md"))
        out = self.run_start({"tools.docs": "Notion"})
        self.assertIn("| Docs and specs | Notion |", self.read("company/COMPANY.md"), "the default fills without a yes")
        out = self.run_start({"tools.docs": "Confluence"})
        self.assertIn("| Docs and specs | Notion |", self.read("company/COMPANY.md"), "a filled cell needs a yes")
        self.assertIn("kept", out)

    def test_tool_questions_all_write_the_tool_cell(self):
        data = json.loads(self.read("core/installer/questions.json"))
        for q in data["questions"] + data["installer_questions"]:
            for t in q["targets"]:
                if t.get("section") == "Work tools":
                    if t["column"] != "Tool":
                        self.assertIn("value", t, f"{q['id']}: a Tools answer goes in the Tool cell")

    def test_routines_map_yes_no_and_fill_the_work_week_default(self):
        self.run_start({"install.routines": "yes; yes; none; Tuesday to Saturday"})
        personal = self.read("personal/PERSONAL.md")
        self.assertIn("- Daily brief: on\n", personal)
        self.assertIn("- 1:1 prep: day before\n", personal)
        self.assertIn("- Weekly changelog: none\n", personal)
        self.assertIn("- Work week: Tuesday to Saturday\n", personal)

    def test_autonomy_default_fills_then_needs_a_yes(self):
        self.run_start({"install.autonomy": "propose and wait"})
        self.assertIn("## Autonomy setting\n\nPropose and wait.\n", self.read("personal/PERSONAL.md"))
        out = self.run_start({"install.autonomy": "act and tell"})
        self.assertIn("Propose and wait.", self.read("personal/PERSONAL.md"))
        self.assertIn("kept", out)

    def test_no_company_skips_the_company_part_of_more_setup(self):
        self.run_start({"company.name": "none", "install.channels": "#launches", "install.autonomy": "propose and wait",
                        "install.leak_terms": ["my-laptop"]})
        self.assertIn("| Product launches and updates | <#channel> |", self.read("company/COMPANY.md"))
        self.assertIn("Propose and wait.", self.read("personal/PERSONAL.md"))
        self.assertIn("my-laptop", self.read("company/leak-terms.txt"))

    def test_interactive_more_setup_after_a_yes(self):
        n = len(json.loads(self.read("core/installer/questions.json"))["questions"])
        m = len(json.loads(self.read("core/installer/questions.json"))["installer_questions"])
        stdin = "\n" * n + "y\n" + "The help center\n" + "\n" * (m - 1) + "w\n"
        out = self.run_start(None, stdin=stdin)
        self.assertIn(f"[{n + 1}/{n + m}]", out)
        self.assertIn("- Feature names come from: The help center", self.read("company/COMPANY.md"))

    def test_deck_questions_fill_deck_md(self):
        deck = template("company/deck.md").read_text("utf-8")
        self.assertNotIn("does not ask about decks", deck)
        data = json.loads(self.read("core/installer/questions.json"))
        files = {t.get("file") for q in data["installer_questions"] for t in q["targets"]}
        self.assertIn("company/deck.md", files)


if __name__ == "__main__":
    unittest.main()
