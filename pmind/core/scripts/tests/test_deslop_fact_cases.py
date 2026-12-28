"""Before and after pairs for the de-slop fact checks (deslop_facts.py, deslop_claims.py): what each check must
refuse, and the honest rewrites all three must pass.
Run: py -3 core/scripts/tests/test_deslop_fact_cases.py   (python3 on Mac and Linux)

NEW: the added-fact check refuses it. LOST: verify refuses it. BOTH: both do. SAME: an honest rewrite, so
verify, the added-fact check and the claims pass all pass it."""

from __future__ import annotations

import contextlib
import io
import os
import pathlib
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import deslop_claims as C  # noqa: E402
import deslop_facts as F  # noqa: E402

NEW, LOST, BOTH, SAME = "new", "lost", "both", "same"

SCALE = [
    (BOTH, "The budget is $1.2M.", "The budget is $1.2B."),
    (BOTH, "The budget is $1.2M.", "The budget is $1.2K."),
    (BOTH, "The budget is $12M.", "The budget is $12."),
    (BOTH, "We have 5M users.", "We have 5K users."),
    (BOTH, "We shipped 12 thousand units.", "We shipped 12 units."),
    (BOTH, "We shipped 1.5K units.", "We shipped 1.5M units."),
    (BOTH, "The deal is worth $1.2 trillion.", "The deal is worth $1.2 billion."),
    (SAME, "The budget is $1.2M.", "The budget is $1.2 million."),
    (SAME, "The budget is $1.2M.", "The budget is $1.2 M."),
    (SAME, "The budget is $1.2M.", "The budget is $1,200,000."),
    (SAME, "The budget of $1.2M is fixed.", "The $1.2M budget is fixed."),
    (SAME, "The budget is $5M.", "The budget is $5m."),
    (SAME, "We have 5M users.", "We have 5m users."),
    (SAME, "The budget is $5 Million.", "The budget is $5M."),
    (SAME, "We have 5K users.", "We have 5,000 users."),
    (SAME, "We have 5,000 users.", "We have 5K users."),
    (SAME, "It needs 1,200 seats.", "It needs 1.2k seats."),
    (SAME, "We have 1.2-1.5M users.", "We have 1.2M to 1.5M users."),
    (SAME, "We have 1.2M to 1.5M users.", "We have 1.2-1.5M users."),
    (SAME, "Between 5 and 10 million users.", "Between 5M and 10M users."),
    (SAME, "The cable is 5m long.", "The cable is 5 m long."),
    (SAME, "It runs on days 1,5,10.", "It runs on days 1, 5 and 10."),
]

NUMBER_WORDS = [
    (LOST, "Two million users joined.", "Two users joined."),
    (BOTH, "Two million users joined.", "Two thousand users joined."),
    (LOST, "Three hundred users joined.", "Three users joined."),
    (BOTH, "We added twenty-one teams.", "We added 20 teams."),
    (BOTH, "We added 12 teams.", "We added fifteen teams."),
    (BOTH, "Half a million rows moved.", "A million rows moved."),
    (SAME, "2 million users joined.", "Two million users joined."),
    (SAME, "Two million users joined.", "2M users joined."),
    (SAME, "A million users joined.", "1M users joined."),
    (SAME, "Half a million rows moved.", "500K rows moved."),
    (SAME, "Two and a half million rows moved.", "2.5M rows moved."),
    (SAME, "Two to three million users joined.", "2M to 3M users joined."),
    (SAME, "300 users joined.", "Three hundred users joined."),
    (SAME, "Three hundred users joined.", "300 users joined."),
    (SAME, "Three hundred and fifty users joined.", "350 users joined."),
    (SAME, "Two thousand five hundred users joined.", "2,500 users joined."),
    (SAME, "One hundred users joined.", "100 users joined."),
    (SAME, "Two dozen teams joined.", "24 teams joined."),
    (SAME, "2 dozen teams joined.", "24 teams joined."),
    (SAME, "We added twenty-one teams.", "We added 21 teams."),
    (SAME, "We added 21 teams.", "We added twenty-one teams."),
    (SAME, "A twenty-minute call fixed it.", "A 20-minute call fixed it."),
    (SAME, "Three teams joined.", "3 teams joined."),
    (SAME, "3 teams joined.", "Three teams joined."),
    (SAME, "Two teams joined and both stayed.", "Both teams stayed."),
    (SAME, "Several hundred users joined.", "Hundreds of users joined."),
]

PERCENT_AND_MONEY = [
    (BOTH, "We have 40 teams.", "We have 40% of teams."),
    (BOTH, "We have 40 teams.", "We grew 40%."),
    (BOTH, "We reached 40% of teams.", "We reached 40 teams."),
    (BOTH, "It costs $40.", "We have 40 teams."),
    (BOTH, "It costs $40.", "It costs \u20ac40."),
    (BOTH, "The fee is .5% per call.", "The fee is 5% per call."),
    (SAME, "Churn is 40%.", "Churn is 40 percent."),
    (SAME, "Churn is 40%.", "Churn is 40 %."),
    (SAME, "Churn is forty percent.", "Churn is 40%."),
    (SAME, "Churn is 40%.", "Churn is forty percent."),
    (SAME, "The fee is .5% per call.", "The fee is 0.5% per call."),
    (SAME, "Churn went from 8 to 11 percent.", "Churn went from 8% to 11%."),
    (SAME, "Churn went from 8% to 11%.", "Churn went from 8 to 11%."),
    (SAME, "| Team | Churn, % |\n| --- | --- |\n| Core | 40 |\n", "Core churn is 40%."),
    (SAME, "Core churn is 40%.", "| Team | Churn, % |\n| --- | --- |\n| Core | 40 |\n"),
    (SAME, "Churn (%): 40", "Churn: 40%"),
    (SAME, "| Year | Revenue ($M) |\n|---|---|\n| 2026 | 1.2 |\n", "Revenue in 2026: $1.2M"),
    (SAME, "We have 40 teams and 40% of seats.", "40% of seats, 40 teams."),
    (SAME, "Between 40 and 50% of teams use it.", "40% to 50% of teams use it."),
    (SAME, "Churn rose 3 percentage points.", "Churn rose 3pp."),
    (SAME, "It costs $40 a seat.", "It costs 40 dollars a seat."),
    (SAME, "It costs USD 40 a seat.", "It costs $40 a seat."),
    (SAME, "It costs US$40 a seat.", "It costs $40 a seat."),
    (SAME, "It costs 40 \u20ac a seat.", "It costs \u20ac40 a seat."),
    (SAME, "It costs $5-10 a seat.", "It costs $5 to $10 a seat."),
    (SAME, "It is a two million dollar deal.", "It is a $2M deal."),
    (SAME, "The cap is 90% (memory cpu-above-90-crash).", "The cap is 90%."),
    (SAME, "Follow step 4b, then stop.", "Then stop."),
    (SAME, "It starts at 00:00:00 each day.", "Each day it starts at 00:00:00."),
    (SAME, "Set the limit to 40 and pay $40.", "Set the limit to 40, pay $40."),
]

ACCENTED_NAMES = [
    (NEW, "We met Jos\u00e9 in M\u00fcnchen on Friday.", "We met Andr\u00e9 in K\u00f6ln on Friday."),
    (NEW, "We met Jos\u00e9 on Friday.", "We met Jos on Friday."),
    (BOTH, "We met Ren\u00e9e Dupont on Friday.", "We met Marie Dupont on Friday."),
    (BOTH, "We met \u00c5sa Lindstr\u00f6m on Friday.", "We met Lena Lindstr\u00f6m on Friday."),
    (SAME, "We met Jos\u00e9 on Friday.", "We met Jose\u0301 on Friday."),
    (SAME, "We met Jose\u0301 Marti\u0301n on Friday.", "On Friday we met Jos\u00e9 Mart\u00edn."),
    (SAME, "We met Jos\u00e9 in M\u00fcnchen on Friday.", "On Friday we met Jos\u00e9 in M\u00fcnchen."),
    (SAME, "R\u00e9sum\u00e9 uploads rose.", "Uploads of r\u00e9sum\u00e9s rose."),
    (SAME, "The team met \u05d1SSO today.", "The team met SSO today."),
]

LINKS_AND_PATHS = [
    (BOTH, "Edit config/app.js now.", "Edit config/app.json now."),
    (BOTH, "Read docs/setup.md now.", "Read docs/setup.mdx now."),
    (BOTH, "See https://a.test/guide now.", "See https://a.test/guide-old now."),
    (BOTH, "See https://a.test/guide-old now.", "See https://a.test/guide now."),
    (BOTH, "Open C:\\logs\\export.txt now.", "Open C:\\logs\\import.txt now."),
    (BOTH, "Open C:\\logs\\export now.", "Open C:\\logs\\import now."),
    (BOTH, "Open .\\docs\\guide.md now.", "Open .\\docs\\setup.md now."),
    (BOTH, "Open C:/logs/export.txt now.", "Open D:/logs/export.txt now."),
    (NEW, "The export runs nightly.", "The export runs nightly. See docs/plan/roadmap.md."),
    (NEW, "The export runs nightly.", "The export runs nightly in `cron.d`."),
    (NEW, "The export runs nightly.", "The export runs nightly. Run `rm`."),
    (NEW, "The export runs nightly.", "The export runs nightly. Run `rm -rf build`."),
    (LOST, "Set `guide` now.", "Set guide-old now."),
    (SAME, "See https://a.test/guide now.", "See **https://a.test/guide**."),
    (SAME, "See https://a.test/guide now.", "See https://a.test/guide/ now."),
    (SAME, "See https://a.test/guide/ now.", "See https://a.test/guide now."),
    (SAME, "See https://a.test/guide.", "See [it](https://a.test/guide)."),
    (SAME, "See <https://a.test/guide|the guide> now.", "See https://a.test/guide now."),
    (SAME, "Edit config/app.js now.", "Now edit _config/app.js_."),
    (SAME, "Edit config/app.js now.", "Edit `config/app.js`."),
    (SAME, "Edit config/app.js now.", "Edit ./config/app.js."),
    (SAME, "Edit ./config/app.js now.", "Edit config/app.js."),
    (SAME, "Edit docs\\setup.md now.", "Edit docs/setup.md now."),
    (SAME, "Run npm install and read docs/setup.md.", "Run `npm install`, read `docs/setup.md`."),
    (SAME, "Run `npm install` and read `docs/setup.md`.", "Run npm install, read docs/setup.md."),
    (SAME, "Please open C:\\logs\\export.txt now.", "Open C:\\logs\\export.txt."),
    (SAME, "Run `py -3 a/b.py --fix` and `ls`, then stop.", "Run `py -3 a/b.py --fix` and `ls`."),
    (SAME, "First run `git clone https://a.test/x my-x` here.", "Run `git clone https://a.test/x my-x`."),
    (SAME, "It needs 5,000 rows.", "It needs `5K` rows."),
    (SAME, 'Run `echo "hi there now"` first.', 'First run `echo "hi there now"`.'),
    (SAME, "Set `created_at` first.", "Set created_at first."),
]


# A figure moved to another item: the claims pass refuses it.
MOVED = [
    ("Hosting costs $400 a month. The audit was a one-time $9,000 fee.", "Hosting costs $9,000 a month. The audit was a one-time $400 fee."),
    ("The nightly sync starts at 02:15. Finance gets the revenue report at 06:40.", "The nightly sync starts at 06:40. Finance gets the revenue report at 02:15."),
    ("The plan holds twelve seats. The trial lasts ninety days.", "The plan holds ninety seats. The trial lasts twelve days."),
    ("Files must not be larger than 20 MB.", "Files must be 20 MB or larger."),
]

# From a review of the checks above, most of them honest rewrites they refused.
REVIEWED = [
    (SAME, "The fix has not shipped yet.", "The fix has yet to ship."),
    (SAME, "The report has not been reviewed yet.", "The report is still to be reviewed."),
    (SAME, "We found no security issues.", "Security issues found: none."),
    (SAME, "SSO is not included in Starter.", "SSO included in Starter: no."),
    (BOTH, "Security issues found: none.", "Security issues were found."),
    (SAME, "Acme cut prices 10% and raised wages 10%.", "Acme raised wages 10% and cut prices 10%."),
    (BOTH, "Acme cut prices 10% and raised wages 10%.", "Acme raised prices 10% and raised wages 10%."),
    (SAME, "Files must not be larger than 20 MB.", "Files must be 20 MB or smaller."),
    (SAME, "Teams of 12+ get a discount.", "Teams of 12 or more get a discount."),
    (SAME, "We walked through two risks.", "We talked about two risks."),
    (SAME, "In the past three sprints the team shipped SSO.", "Over three sprints the team shipped SSO."),
]


class Cases(unittest.TestCase):
    def lost(self, before, after, allow=()):
        return [ln for ln in F.verify(before, after, -1000, allow)[2] if ln.startswith("LOST")]

    def run_cases(self, cases):
        for kind, before, after in cases:
            with self.subTest(kind=kind, before=before, after=after):
                new, lost = F.check(after, F.Sources([before])), self.lost(before, after)
                if kind == SAME:
                    self.assertEqual((new, lost, C.check(after, [before])), ([], [], []))
                if kind in (NEW, BOTH):
                    self.assertTrue(new, "the added-fact check passed it")
                if kind in (LOST, BOTH):
                    self.assertTrue(lost, "verify passed it")

    def test_a_number_keeps_its_scale(self):
        self.run_cases(SCALE)

    def test_a_spelled_number_is_one_number(self):
        self.run_cases(NUMBER_WORDS)

    def test_a_percent_and_a_price_are_no_count(self):
        self.run_cases(PERCENT_AND_MONEY)

    def test_an_accented_name_is_read(self):
        self.run_cases(ACCENTED_NAMES)

    def test_links_paths_and_code(self):
        self.run_cases(LINKS_AND_PATHS)

    def test_a_link_to_a_source_file_is_no_new_path(self):
        folder = pathlib.Path(tempfile.mkdtemp(prefix="facts-", dir=os.environ.get("PM_BRAIN_TEST_TMP") or None)) / "source"
        self.addCleanup(shutil.rmtree, folder.parent, True)
        folder.mkdir()
        (folder / "call.md").write_text("The export runs nightly.\n", encoding="utf-8")
        srcs = F.Sources(F.read_sources([folder / "call.md"]))
        for link in ("source/call.md", "../source/call.md", "source\\call.md"):
            self.assertEqual(F.check(f"The export runs nightly ([call]({link})).", srcs), [], link)
        self.assertEqual([r[1] for r in F.check("The export runs nightly ([call](source/recall.md)).", srcs)], ["path"])

    def test_an_accented_speaker_is_read(self):
        self.assertEqual(F.parse_turns("\u00c5sa Berg: We ship today."), [("\u00c5sa Berg", "We ship today.")])
        self.assertTrue(F.looks_like_name("Jos\u00e9 Mart\u00edn"))

    def test_the_owners_words_are_compared_as_typed(self):
        self.assertEqual(F.verify('*"Jos\u00e9 ships it"* now, please.', '*"Jose\u0301 ships it"* now.', 0)[1], 1)

    def test_the_value_of_a_spelled_number(self):
        for text, want in (("twenty five", 25), ("one hundred", 100), ("a dozen", 12), ("half a dozen", 6),
                           ("two hundred thousand", 200000), ("one million two hundred thousand and five", 1200005),
                           ("ninety-nine", 99)):
            with self.subTest(text=text):
                self.assertEqual([set(n.keys) for n in F.number_hits(text)], [{str(want)}])
        for text in ("millions", "a few hundred", "the twenty-first", "often", "a quarter of a million", "someone"):
            self.assertEqual(F.number_hits(text), [], text)


class SharedDates(unittest.TestCase):
    PAY = "Pay Acme on {}. Pay Globex on {}. Pay Initech on {}."

    def noted(self, before, after):
        ok, _rc, lines = F.verify(before, after, -1000)
        self.assertTrue(ok, lines)
        return any("DATE MAY HAVE MOVED" in ln for ln in lines)

    def test_a_shared_date_given_to_one_item_less_is_noted_and_passes(self):
        for x, y in (("March 3, 2026", "April 7, 2026"), ("Feb 9", "Feb 12"), ("Q1 2027", "Q2 2027")):
            self.assertTrue(self.noted(self.PAY.format(x, x, y), self.PAY.format(x, y, y)), x)
        self.assertTrue(self.noted("- Acme: Feb 9\n- Globex: Feb 9\n- Initech: Feb 12",
                                   "- Acme: Feb 9\n- Globex: Feb 12\n- Initech: Feb 12"))

    def test_an_honest_rewrite_is_not_noted(self):
        x, y = "March 3, 2026", "April 7, 2026"
        before = self.PAY.format(x, x, y)
        for after in ("Pay Acme and Globex on March 3, 2026. Pay Initech on April 7, 2026.",
                      self.PAY.format("3 March 2026", "March 3", y), self.PAY.format(x, "2026-03-03", "April 7")):
            self.assertFalse(self.noted(before, after), after)
        self.assertFalse(self.noted(self.PAY.format("3/4/2026", "3/4/2026", y),
                                    self.PAY.format("3/4/2026", "March 4, 2026", y)))


class NotAll(unittest.TestCase):
    """"Not all", "not every" and "not always" that lose or gain their "not", or are cut whole."""

    def both(self, before, after, allow=()):
        """(verify passes, the added-fact check passes)."""
        return F.verify(before, after, -1000, allow)[0], not F.check(after, F.Sources([before]), allow=allow)

    LOST = [("Not all plans include SSO.", "All plans include SSO."),
            ("Not every team needs SSO.", "Every team needs SSO."),
            ("Not every team needs SSO.", "All teams need SSO."),
            ("The export does not always finish.", "The export always finishes."),
            ("The export doesn\u2019t always finish.", "The export always finishes."),
            ("Plans don't all include SSO.", "Plans all include SSO."),
            ("Not all of the jobs finished.", "All of the jobs finished."),
            ("Not all plans\ninclude SSO yet.", "All plans include SSO."),
            ("- Not all plans include SSO\n- Exports run nightly", "- All plans include SSO\n- Exports run nightly"),
            ("Not all plans include SSO. All plans include export.", "All plans include SSO. All plans include export."),
            ("Not all plans include SSO. Not all plans include SCIM.",
             "All plans include SSO. Not all plans include SCIM.")]

    ADDED = [("All plans include SSO.", "Not all plans include SSO."),
             ("Every team needs SSO.", "Not every team needs SSO."),
             ("Each team needs SSO.", "Not every team needs SSO."),
             ("The export always finishes.", "The export does not always finish."),
             ("The export always finishes.", "The export doesn\u2019t always finish."),
             ("- All plans include SSO\n- Exports run nightly", "- Not all plans include SSO\n- Exports run nightly"),
             ("All plans include SSO. All plans include export.",
              "Not all plans include SSO. All plans include export.")]

    CUT = [("Not all plans include SSO.", "Plans include SSO."),
           ("Not all plans include SSO yet.", "Plans include SSO and exports run nightly."),
           ("Not every team needs SSO.", "Teams need SSO."),
           ("Not every job has finished.", "Jobs have finished."),
           ("Not all of the jobs finished.", "The jobs finished."),
           ("Not all data is encrypted.", "Data is encrypted."),
           ("The export does not always finish.", "The export finishes."),
           ("- Not all plans include SSO\n- Exports run nightly", "- Plans include SSO\n- Exports run nightly"),
           ("Not all plans include SSO: only Enterprise plans do.", "Plans include SSO.")]

    # What BEFORE already says of a part, said as "not all".
    PARTLY = ["All plans except Free include SSO.", "All plans include SSO, but Free does not.",
              "All plans include SSO. Free does not.", "All plans include SSO. The Free plan is the exception.",
              "Some plans don't include SSO.", "Most plans include SSO.",
              "Only some plans include SSO. All plans include export."]

    # A bare plural that is another claim, or that says its limit itself.
    LIMITED = ["Most plans include SSO.", "All plans except Free include SSO.", "Enterprise plans include SSO.",
               "Plans may include SSO.", "Plans include SSO, but not Free.", "Plans include SSO, except on Free.",
               "Plans include SSO. Free does not.", "Plans include SSO: Pro and Enterprise.",
               "Plans include SSO (Pro and up).", "On Enterprise, plans include SSO.",
               "Plans include SSO, starting with Pro.", "Do plans include SSO?", "Plans with SSO.",
               "Check which plans include SSO.", "Plans that include SSO cost more.", "| Plans include SSO | Partly |",
               "Plans include export.", "Pro, Business and Enterprise plans include SSO."]

    KEPT = [("Not all plans include SSO.", "Some plans don't include SSO."),
            ("Not all plans include SSO.", "Only some plans include SSO."),
            ("Not all plans include SSO.", "Some plans include SSO."),
            ("Not all plans include SSO. All plans include export.",
             "Only some plans include SSO. Every plan includes export."),
            ("Not all plans include SSO: only Enterprise plans do.", "All Enterprise plans include SSO."),
            ("The export does not always finish. It finishes when retries are on.",
             "The export always finishes when retries are on."),
            ("The export does not always finish.", "The export usually finishes."),
            ("Not every team needs SSO. Teams need training.", "Some teams need SSO. All teams need training."),
            ("It is not at all slow and all teams use it.", "It is fast and all teams use it."),
            ("Not all jobs finish. Exports run nightly.", "Exports run nightly."),
            ("Not only admins can export.", "Admins can export.")]

    def test_the_lost_not_is_refused_in_both_checks(self):
        for before, after in self.LOST + self.ADDED + self.CUT:
            with self.subTest(before=before, after=after):
                self.assertEqual(self.both(before, after), (False, False))

    def test_an_honest_rewrite_passes(self):
        for before, after in self.KEPT:
            with self.subTest(before=before, after=after):
                self.assertEqual(self.both(before, after), (True, True))

    def test_a_narrowed_or_asked_universal_is_no_flip(self):
        for after in ("All plans except Free include SSO.", "All plans but Free include SSO.",
                      "Do all plans include SSO?", "Almost all plans include SSO."):
            with self.subTest(after=after):
                self.assertEqual(F._universal_flips("Not all plans include SSO.", after), [])

    def test_a_part_said_as_not_all_or_a_limited_plural_is_no_flip(self):
        for before in self.PARTLY:
            with self.subTest(before=before):
                # The claim is not turned. Cutting the plan's name is a lost name, let through here.
                self.assertEqual(F._universal_flips(before, "Not all plans include SSO."), [])
                self.assertEqual(F.verify(before, "Not all plans include SSO.", -1000, ["Free"])[1], 0)
                self.assertTrue(self.both(before, "Not all plans include SSO.")[1])
        for after in self.LIMITED:
            with self.subTest(after=after):
                self.assertEqual(F._universal_flips("Not all plans include SSO.", after), [])
        for before, after in (
                ("Not all plans include SSO. Plans include export.", "Only some plans include SSO. Plans include export."),
                ("Not all plans include SSO. Plans include export.", "Plans include export."),
                ("Not all export jobs finish.", "Export jobs."), ("Not every team needs SSO.", "Team needs SSO."),
                ("SSO is on Enterprise. All plans include export.", "Not all plans include SSO."),
                ("All Enterprise plans include SSO.", "Not all plans include SSO.")):
            with self.subTest(before=before, after=after):
                self.assertEqual(F._universal_flips(before, after), [])

    def test_the_printed_flag_clears_that_claim_only(self):
        hedged = "Not all plans include SSO. Not every team needs training."
        stated = "All plans include SSO. Every team needs training."
        universal = ("all plans include sso", "every team needs training")
        for before, after, flags in ((hedged, stated, universal), (stated, hedged, universal),
                                     (hedged, "Plans include SSO. Teams need training.",
                                      ("plans include sso", "teams need training"))):
            out = "\n".join(F.verify(before, after, -1000)[2])
            rows = F.check(after, F.Sources([before]))
            self.assertEqual([(kind, item) for _no, kind, item, _l in rows], [("negation", f) for f in flags])
            self.assertIn("--allow-drop", "\n".join(F.report(rows, "after", 1)))
            for f in flags:
                with self.subTest(after=after, flag=f):
                    self.assertIn(f'--allow-drop "{f}"', out)
                    self.assertEqual(self.both(before, after, (f,)), (False, False))
            self.assertEqual(self.both(before, after, flags), (True, True))

    def test_only_some_is_no_added_qualifier(self):
        self.assertEqual(C.check("Only some plans include SSO.", ["Not all plans include SSO."]), [])
        self.assertTrue(C.check("Only plans include SSO.", ["All plans include SSO."]))

    def test_the_row_names_the_line_it_is_on(self):
        rows = F.check("Exports run nightly.\n- All plans include SSO.", F.Sources(["Not all plans include SSO.", "Exports run nightly."]))
        self.assertEqual([(r[0], r[3]) for r in rows], [(2, "- All plans include SSO.")])


QUARTERS = [
    (SAME, "The second quarter of 2027 is when we ship.", "We ship in Q2 2027."),
    (SAME, "We ship in Q2 2027.", "We ship in the second quarter of 2027."),
    (SAME, "Hiring opens in the first half of 2027.", "Hiring opens in H1 2027."),
    (SAME, "Hiring opens in H2 2027.", "Hiring opens in the second half of 2027."),
    (SAME, "Sales in the third quarter\nof 2027 were flat.", "Sales in Q3 2027 were flat."),
    (SAME, "Revenue grew in the last quarter of FY27.", "Revenue grew in Q4 FY27."),
    (SAME, "Second-quarter revenue rose.", "Q2 revenue rose."),
    (SAME, "A banner fills the first quarter of the page.", "The banner fills a part of the page."),
    (BOTH, "We ship in the second quarter of 2027.", "We ship in Q3 2027."),
    (BOTH, "We ship in Q2 2027.", "We ship in the third quarter of 2027."),
    (BOTH, "We ship in the second quarter of 2027.", "We ship in Q2 2028."),
    (BOTH, "Hiring opens in the first half of 2027.", "Hiring opens in H2 2027."),
]


class LimitsAndOrder(unittest.TestCase):
    """A limit lifted or added, and "before" turned into "after"."""

    LIMITS = [("Only managers may approve refunds.", "Everyone may approve refunds."),
              ("Only managers may approve refunds.", "Any member may approve refunds."),
              ("Only managers may approve refunds.", "Refunds may be approved by anyone."),
              ("Only managers may approve refunds.", "Managers may approve refunds."),
              ("Only admins see the audit log.", "Everyone sees the audit log."),
              ("Just the finance lead can close the books.", "Anybody can close the books."),
              ("Billing contacts alone can cancel a contract.", "All members can cancel a contract."),
              ("Weekly digests go only to workspace admins.", "Weekly digests go to all workspace members."),
              ("Access is limited to owners.", "Access is open to everyone."),
              ("Exports are available only on paid plans.", "Exports are available on paid plans."),
              ("Some regions had slow checkouts.", "All regions had slow checkouts."),
              ("On the free plan, only the owner can add seats.", "On the free plan, everyone can add seats.")]

    ORDER = [("Send the draft before 9am.", "Send the draft after 9am."),
             ("Send the draft before 9am.", "Send the draft after 9:00."),
             ("Restart the job before 23:00.", "Restart the job after 11 pm."),
             ("Finish the import before noon.", "Finish the import after noon."),
             ("The backup ends before midnight.", "The backup ends after midnight."),
             ("Reply by Friday.", "Reply after Friday."),
             ("Send it prior to the 9:30 am standup.", "Send it following the 9:30 am standup."),
             ("The price changes before April.", "The price changes after April."),
             ("Legal needs it before March 3.", "Legal needs it after March 3."),
             ("Pay the supplier before the end of March.", "Pay the supplier after the end of March."),
             ("Collect feedback before Q3 2027.", "Collect feedback after the third quarter of 2027."),
             ("Deadline: before 18:00.", "Deadline: after 18:00."),
             ("Do not deploy after 5 pm.", "Do not deploy before 5 pm.")]

    NOTED = [("Take a backup before the migration.", "Take a backup after the migration."),
             ("Train support ahead of the rollout.", "Train support following the rollout."),
             ("The office is closed before 9am.", "The office opens after 9am."),
             ("Do not deploy before Friday.", "Deploy after Friday.")]

    HONEST = [("Only managers may approve refunds.", "Refunds may be approved only by managers."),
              ("Only managers may approve refunds.", "Nobody except managers may approve refunds."),
              ("Only managers may approve refunds.", "Refund approval is limited to managers."),
              ("Members cannot invite guests. Admins can.", "Only admins can invite guests."),
              ("Anyone who owns a workspace can change the plan.", "Only workspace owners can change the plan."),
              ("Only owners can delete a workspace. Everyone can leave a workspace.",
               "Everyone can leave a workspace; only owners can delete one."),
              ("Only admins could see the log at first. Later everyone could see the log.", "Everyone could see the log."),
              ("Only the support team can see tickets.", "Everyone on the support team can see tickets."),
              ("The tool not only saves time but also helps everyone plan.", "The tool saves time and helps everyone plan."),
              ("Only 3 teams replied.", "3 teams replied."),
              ("The import only took a moment.", "The import took a moment."),
              ("The sync only runs at night.", "The sync runs every night."),
              ("Fix every defect.", "Fix as found covers only the rows of the table."),
              ("Read all of these yourself.", "Read the list, and the answers only after you have your own."),
              ("Send the draft before 9 am.", "Send the draft by 9:00."),
              ("The call is at 3pm. After the call we send notes.", "We send notes after the 3pm call."),
              ("Ship before Monday.", "Ship no later than Monday."),
              ("The team met after lunch. Before lunch we shipped.", "We shipped before lunch and met after it."),
              ("Run the tests before you merge.", "Merge after you run the tests."),
              ("We ship before Monday. The review is on Friday.", "We ship before Monday; the review follows on Friday.")]

    # A plain "not", an exception, "some" and a direction, turned.
    TURNED = [("The export does not include deleted users.", "The export includes deleted users."),
              ("Never restart the server during a deploy.", "Restart the server during a deploy."),
              ("No customer reported data loss.", "A customer reported data loss."),
              ("Guests can\u2019t see billing.", "Guests can see billing."),
              ("The job did not fail.", "The job failed."),
              ("The job runs unless the queue is empty.", "The job runs if the queue is empty."),
              ("Unless the queue is empty, the job runs.", "If the queue is empty, the job runs."),
              ("Guests can't see billing, but admins can.", "Guests can see billing, and admins can."),
              ("Exports no longer include deleted users.", "Exports include deleted users."),
              ("Churn fell 12% in Q3.", "Churn rose 12% in Q3."),
              ("Costs were up 5% in May.", "Costs were down 5% in May.")]

    CUT_SHORT = [("All plans except the trial plan include audit logs.", "All plans include audit logs."),
                 ("All regions except EU are live.", "All regions are live."),
                 ("Some customers asked for SSO.", "Most customers asked for SSO.")]

    SAME_CLAIM = [("We do not store passwords or log emails.", "We do not store passwords. We do not log emails."),
                  ("Unless the queue is empty, the job runs.", "If the queue is empty, the job does not run."),
                  ("The job runs unless the queue is empty.", "The job runs if the queue is not empty."),
                  ("Viewers cannot export without an admin role.", "Viewers can export with an admin role."),
                  ("We won't ship until Friday.", "We ship Friday."),
                  ("There is no doubt the rollout slipped.", "The rollout slipped."),
                  ("Not only admins but also editors can publish.", "Admins and editors can publish."),
                  ("Isn't the export slow?", "The export is slow."),
                  ("Write it plainly, no bold lead-ins.", "Write it plainly. Bold lead-ins are cut."),
                  ("Churn fell 12% this quarter.", "Retention rose 12% this quarter."),
                  ("Churn dropped by 12% in Q3.", "Q3 churn was down 12%."),
                  ("Revenue grew 8% while churn fell 8%.", "Churn fell 8% and revenue grew 8%."),
                  ("All plans except the legacy ones include logs.", "All current plans include logs."),
                  ("All plans except Free include SSO.", "All plans include SSO. Free does not.")]

    both = NotAll.both

    def test_a_turned_claim_is_refused_in_both_checks(self):
        for x, y in self.TURNED:
            for before, after in ((x, y), (y, x)):
                with self.subTest(before=before, after=after):
                    self.assertEqual(self.both(before, after), (False, False))
        for before, after in self.CUT_SHORT:
            with self.subTest(before=before, after=after):
                self.assertEqual(self.both(before, after), (False, False))

    def test_the_same_claim_said_another_way_passes(self):
        for before, after in self.SAME_CLAIM:
            with self.subTest(before=before, after=after):
                self.assertEqual(self.both(before, after), (True, True))

    def test_a_limit_on_a_number(self):
        for before, after in (("Uploads must be smaller than 20 MB.", "Uploads must be larger than 20 MB."),
                              ("At least two reviewers must approve.", "At most two reviewers must approve."),
                              ("Files are at most 20 MB.", "Files are 20 MB or larger.")):
            with self.subTest(before=before, after=after):
                self.assertEqual([r[1] for r in C.check(after, [before])], ["range"])
        for before, after in (("Uploads must be smaller than 20 MB.", "Uploads must be under 20 MB."),
                              ("12 or more reviewers approve.", "At least 12 reviewers approve."),
                              ("Files are 20 MB or smaller.", "Files are at most 20 MB."),
                              ("Files are no larger than 20 MB.", "Files are up to 20 MB."),
                              ("The cache expires after 15 minutes.", "The cache expires after 15 min."),
                              ("It took two or more tries.", "It took at least 2 tries.")):
            with self.subTest(before=before, after=after):
                self.assertEqual(C.check(after, [before]), [])

    def noted(self, before, after):
        self.assertEqual(self.both(before, after), (True, True))
        self.assertEqual(any("TURNED ROUND" in ln for ln in F.verify(before, after, -1000)[2]),
                         bool(F.order_report(before, after)))
        return bool(F.order_report(before, after))

    def test_a_limit_lifted_or_added_is_refused_in_both_checks(self):
        for x, y in self.LIMITS:
            for before, after in ((x, y), (y, x)):
                with self.subTest(before=before, after=after):
                    self.assertEqual(self.both(before, after), (False, False))

    def test_before_a_time_turned_into_after_is_refused_in_both_checks(self):
        for x, y in self.ORDER:
            for before, after in ((x, y), (y, x)):
                with self.subTest(before=before, after=after):
                    self.assertEqual(self.both(before, after), (False, False))

    def test_an_event_or_a_word_that_turns_it_back_is_noted_and_passes(self):
        for before, after in self.NOTED:
            with self.subTest(before=before, after=after):
                self.assertTrue(self.noted(before, after))

    def test_an_honest_rewrite_passes_with_no_note(self):
        for before, after in self.HONEST:
            with self.subTest(before=before, after=after):
                self.assertFalse(self.noted(before, after))

    def test_figures_moved_and_honest_rewrites(self):
        Cases.run_cases(self, REVIEWED)
        for before, after in MOVED:
            with self.subTest(before=before, after=after):
                self.assertTrue(C.check(after, [before]))
                self.assertEqual(C.check(before, [before]), [])

    def test_a_quarter_in_words(self):
        Cases.run_cases(self, QUARTERS)

    lost = Cases.lost

    def test_the_printed_flag_clears_that_claim_only(self):
        before = "Only managers may approve refunds. Send the draft before 9am."
        after = "Everyone may approve refunds. Send the draft after 9am."
        flags = ("everyone may approve refunds", "after 9am")
        rows = F.check(after, F.Sources([before]))
        self.assertEqual([(kind, item) for _no, kind, item, _l in rows], [("limit", flags[0]), ("order", flags[1])])
        out = "\n".join(F.verify(before, after, -1000)[2])
        for f in flags:
            self.assertIn(f'--allow-drop "{f}"', out)
            self.assertEqual(self.both(before, after, (f,)), (False, False))
        self.assertEqual(self.both(before, after, flags), (True, True))

    def test_the_flag_also_clears_the_added_claim_of_the_same_words(self):
        folder = pathlib.Path(tempfile.mkdtemp(prefix="facts-", dir=os.environ.get("PM_BRAIN_TEST_TMP") or None))
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "before.md").write_text("Only managers may approve refunds.\n", encoding="utf-8")
        (folder / "after.md").write_text("Anyone may approve refunds.\n", encoding="utf-8")
        args = [str(folder / "after.md"), str(folder / "before.md")]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(F.main(args), 1)
            self.assertEqual(F.main(args + ["--allow-drop", "anyone may approve refunds"]), 0)

    def test_a_long_text_stays_fast(self):
        before = "".join(f"Only owners can change plan w{chr(97 + i % 26)}{chr(97 + i // 26 % 26)}x before {i % 12 + 1}:{i % 60:02d} pm.\n"
                         for i in range(4000))
        start = time.time()
        F._flips(before, before.replace("Only owners", "Anyone").replace("before", "after"))
        self.assertLess(time.time() - start, 20)


if __name__ == "__main__":
    unittest.main(verbosity=1)
