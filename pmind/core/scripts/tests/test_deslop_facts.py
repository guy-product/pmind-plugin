"""Tests for core/scripts/deslop_facts.py: attributed quotes, counts, the shared quote locate, and
the CLI (deslop_facts.py and deslop_facts.py verify).
Run: py -3 core/scripts/tests/test_deslop_facts.py   (python3 on Mac and Linux)"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SCRIPTS = HERE.parent
sys.path.insert(0, str(SCRIPTS))
import deslop_facts as F  # noqa: E402

CALL = """# Call with Northwind, 2026-10-02

## Transcript

Dana Reyes: The export takes forty minutes every Monday and we hate waiting for it.
Sam Ortiz: We could move the export to Sunday night instead.
Dana Reyes: Then nobody checks it until Tuesday anyway.
"""

UNLABELLED = """## Transcript

[00:01 microphone] The export takes forty minutes every Monday.
"""


def assert_fast(case, work, size, limit, clock=time.perf_counter):
    """work(size) ends within limit seconds, or this machine is slow and work is still linear: a step slower than
    linear takes far more time per unit than at half the size. The best of two tries counts for each."""
    def took(n):
        t = clock()
        work(n)
        return clock() - t

    best = took(size)
    if best > limit:
        best = min(best, took(size))
    if best <= limit:
        return
    half = size // 2
    growth = (best / size) / max(min(took(half), took(half)) / half, 1e-12)
    if best > 5 * limit or growth > 1.5:
        case.fail(f"{best:.2f} s, over the {limit} s limit, and {growth:.2f} times the time per unit at half the size")


class SpeedHelper(unittest.TestCase):
    """The clock counts steps of the work, so these never depend on the machine."""

    def fast(self, cost):
        self.now, self.tries = 0.0, 0

        def work(n):
            self.tries += 1
            self.now += cost(n, self.tries)
        assert_fast(self, work, 1000, 1.0, clock=lambda: self.now)

    def test_a_slow_machine_or_a_slow_first_try_passes(self):
        self.fast(lambda n, _t: n * 2e-3)
        self.fast(lambda n, t: n * 5e-4 * (4 if t == 1 else 1))

    def test_a_step_slower_than_linear_or_far_over_the_limit_fails(self):
        for cost in (lambda n, _t: n * n * 2e-6, lambda n, _t: n * 1e-2):
            with self.assertRaises(self.failureException):
                self.fast(cost)


class Tmp(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="facts-", dir=os.environ.get("PM_BRAIN_TEST_TMP") or None))
        if not os.environ.get("PM_BRAIN_TEST_TMP"):
            self.addCleanup(shutil.rmtree, self.dir, True)
        (self.dir / "source").mkdir()
        self.call = self.dir / "source" / "northwind-call.md"
        self.call.write_text(CALL, encoding="utf-8")

    def claims(self, text, paths=None):
        lib = F.Library([self.call] if paths is None else paths, self.dir)
        return [(no, kind) for no, kind, _i, _m, _l in F.claim_problems(text, lib)]


class Quotes(Tmp):
    def test_quote_in_the_speakers_turn_passes(self):
        self.assertEqual(self.claims('Dana Reyes said "we hate waiting for it" in [the call](source/northwind-call.md).'), [])

    def test_quote_in_another_speakers_turn_fails(self):
        self.assertEqual(self.claims('Dana Reyes said "move the export to Sunday night" ([call](source/northwind-call.md))'),
                         [(1, "speaker")])

    def test_trailing_name_and_no_link_searches_every_source(self):
        self.assertEqual(self.claims('"move the export to Sunday night" (Sam Ortiz)'), [])
        self.assertEqual(self.claims('"move the export to Sunday night" (Dana Reyes)'), [(1, "speaker")])

    def test_role_in_brackets_is_not_the_speaker(self):
        thread = self.dir / "source" / "thread.md"
        thread.write_text("**Lior (CS):** Which is it?\n\n**Omer (Eng):** Also: \"30 days stays.\"\n\n"
                          "Speaker 1 (Dana Reyes): we hate waiting for it\n", encoding="utf-8")
        self.assertEqual(self.claims('Omer said "30 days stays."', [thread]), [])
        self.assertEqual(self.claims('Lior said "30 days stays."', [thread]), [(1, "speaker")])
        self.assertEqual(self.claims('Dana Reyes said "we hate waiting for it"', [thread]), [])

    def test_quote_not_in_the_named_transcript(self):
        other = self.dir / "source" / "other.md"
        other.write_text("Lee Park: Something else entirely was said here.\n", encoding="utf-8")
        text = 'Dana Reyes said "we hate waiting for it" ([call](source/other.md))'
        self.assertEqual(self.claims(text, [self.call, other]), [(1, "quote")])

    def test_entry_line_covers_the_blockquotes_under_it(self):
        text = ("- Northwind call, 2026-10-02, Dana Reyes, [call](source/northwind-call.md)\n"
                '  > "nobody checks it until Tuesday"\n'
                '  > "move the export to Sunday night"\n')
        self.assertEqual(self.claims(text), [(3, "speaker")])

    def test_cut_quote_pieces_in_order(self):
        self.assertEqual(self.claims('Dana Reyes: "The export takes forty minutes ... we hate waiting" '
                                     '[call](source/northwind-call.md)'), [])
        self.assertEqual(self.claims('Dana Reyes: "we hate waiting ... The export takes forty minutes" '
                                     '[call](source/northwind-call.md)'), [(1, "quote")])

    def test_unlabelled_transcript_is_a_note_not_a_failure(self):
        self.call.write_text(UNLABELLED, encoding="utf-8")
        self.assertEqual(self.claims('Dana Reyes said "the export takes forty minutes" [call](source/northwind-call.md)'),
                         [(1, "note")])

    def test_unreadable_named_transcript(self):
        self.assertEqual(self.claims('Dana Reyes said "we hate waiting for it" [call](source/missing.md)'), [(1, "quote")])

    def test_scare_quote_with_no_speaker_or_source_is_skipped(self):
        self.assertEqual(self.claims('The "single pane of glass" pitch did not land.'), [])


    def test_an_empty_quote_is_skipped(self):
        self.assertEqual(self.claims('Heard on 2 calls, the label is "" here.\n> "" and more\n'), [])


class Counts(Tmp):
    def test_inline_list_must_match(self):
        self.assertEqual(self.claims("We heard it on 3 calls (Northwind, Globex, Initech)."), [])
        self.assertEqual(self.claims("We heard it on 3 calls (Northwind, Globex)."), [(1, "count")])

    def test_colon_list_repeats(self):
        self.assertEqual(self.claims("Asked for exports: 3 (Northwind, Globex, Northwind)"), [(1, "count")])

    def test_bullets_under_the_claim(self):
        ok = "Heard on 2 calls:\n- Northwind, 2026-10-02\n  - detail, not an item\n- Globex, 2026-10-05\n"
        bad = "Heard on 3 calls:\n- Northwind, 2026-10-02\n- Globex, 2026-10-05\n"
        self.assertEqual(self.claims(ok), [])
        self.assertEqual(self.claims(bad), [(1, "count")])

    def test_accounts_count_distinct_first_fields(self):
        text = "3 accounts asked:\n- Northwind, call 1\n- Northwind, call 2\n- Globex, call 1\n"
        self.assertEqual(self.claims(text), [(1, "count")])
        self.assertEqual(self.claims(text.replace("3 accounts", "2 accounts")), [])


    def test_g2_a_date_or_note_in_brackets_is_not_a_list(self):
        for ok in ("We ran 12 calls (October 2026).", "5 customers (Q3 pilot) asked.", "Interviews: 5 (Oct 2026)",
                   "We ran 12 calls (in October 2026).", "3 calls (Oct 2, Oct 5, 2026)", "4 accounts (EMEA) asked.",
                   "2 calls (Northwind 2026-10-02, Globex 2026-10-05)"):
            self.assertEqual(self.claims(ok), [], ok)
        self.assertEqual(self.claims("3 calls (Northwind 2026-10-02, Globex 2026-10-05)"), [(1, "count")])

    def test_g14_a_shared_first_name_is_not_the_same_speaker(self):
        call = self.dir / "source" / "two.md"
        call.write_text("# Transcript\nDana Reyes: The price is fine for us this year.\n"
                        "Dana Cohen: We will churn if exports stay broken past March.\n", encoding="utf-8")
        q = '"We will churn if exports stay broken past March."'
        self.assertEqual(self.claims(f"Dana Reyes said {q}", [call]), [(1, "speaker")])
        self.assertEqual(self.claims(f"Dana Cohen said {q}", [call]), [])
        self.assertEqual(self.claims(f"Dana said {q}", [call]), [])
        self.assertEqual(self.claims(f"Dana Levi said {q}", [call]), [])


class Locate(unittest.TestCase):
    def test_whole_words_only(self):
        hay = F.norm("We concatenate the files.")
        self.assertIsNone(F.locate(hay, "cat")[0])
        self.assertIsNotNone(F.locate(hay, "Concatenate THE files")[0])

    def test_added_fact_check_uses_it(self):
        src = F.Sources(["Dana said: we hate waiting for it, every Monday."])
        self.assertEqual(F.check('Dana said "we hate waiting ... every Monday".', src), [])
        self.assertEqual([k for _n, k, _i, _l in F.check('Dana said "we love waiting".', src)], ["quote"])

    def test_g29_a_number_is_sourced_only_where_it_stands_as_one(self):
        src = F.Sources(["Ticket ACME-31, https://x.com/pull/77, 1,200 seats, days 1,5,10, the 29th, 15KB, 90d, 2026-10-16."])
        for n in ("31 seats", "77 seats", "200 seats", "version 5"):
            self.assertEqual([r[1] for r in F.check(f"it has {n}", src)], ["number"], n)
        for n in ("1200 seats", "1.2k seats", "days 1, 5 and 10", "the 29th", "15 KB", "90 days", "in 2026"):
            self.assertEqual(F.check(f"it has {n}", src), [], n)

    def test_has_claims_is_linear(self):
        # The old ship-check regex backtracked exponentially on an unclosed quote of many words.
        assert_fast(self, lambda n: self.assertFalse(F.has_claims('"' + "word " * n)), 40000, 1.0)
        self.assertTrue(F.has_claims('She said "this is four words" today'))
        self.assertTrue(F.has_claims("Heard on 12 calls"))


class Cli(Tmp):
    def run_script(self, name, *args):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", HOME=str(self.dir), USERPROFILE=str(self.dir))
        for var in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG", "PM_BRAIN_HOME", "CLAUDE_CONFIG_DIR"):
            env.pop(var, None)
        return subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True,
                              text=True, encoding="utf-8", env=env, cwd=str(self.dir))

    def test_facts_cli_flags_a_wrong_speaker(self):
        rw = self.dir / "rewrite.md"
        rw.write_text('Sam Ortiz said "we hate waiting for it" ([call](source/northwind-call.md))\n', encoding="utf-8")
        r = self.run_script("deslop_facts.py", rw, self.call)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("WRONG (1)", r.stdout)
        self.assertIn("Dana Reyes's turns", r.stdout)

    def test_verify_runs_from_the_cli(self):
        before, after = self.dir / "before.md", self.dir / "after.md"
        before.write_text("In order to ship, Northwind Bank needs 1,200 seats by 2026-11-01, really.\n", encoding="utf-8")
        after.write_text("Northwind Bank needs 1,200 seats by 2026-11-01.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--floor", "10")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASSED", r.stdout)
        after.write_text("Northwind needs seats soon.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--quiet")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_title_case_title_is_not_a_name(self):
        """A hype title's Title Case words are not names; a heading's are, and a run used in the body is."""
        self.assertEqual(F.name_set("Exciting News: Group By Is Here!\n\nIt was built by Dana Levi.\n"), {"Dana Levi"})
        self.assertIn("Acme Corp", F.name_set("## Plan for Acme Corp\n\nWe ship Friday.\n"))
        self.assertIn("Acme Corp", F.name_set("**We Ship To Acme Corp Today**\n\nThen Acme Corp signs.\n"))

    def test_budget_and_draft_floor(self):
        """budget prints the most a rewrite of a draft may hold; verify --draft fails a cut under 100 minus it."""
        before = self.dir / "draft.md"
        before.write_text(" ".join(["word"] * 50) + " Northwind needs 1,200 seats.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "budget", before, "--target", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Input: 54 words. Write at most 21 words", r.stdout)
        r = self.run_script("deslop_facts.py", "budget", before, "--target", "40", "--cap", "15")
        self.assertIn("Write at most 15 words (the cap for this kind", r.stdout)
        r = self.run_script("deslop_facts.py", "budget", before, "--target", "40", "--cap", "55")
        self.assertIn("Write at most 21 words", r.stdout)
        after = self.dir / "after.md"
        after.write_text(" ".join(["word"] * 20) + " Northwind needs 1,200 seats.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--floor", "0", "--cap", "20")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("the cap is 20", r.stdout)
        r = self.run_script("deslop_facts.py", "verify", before, after, "--floor", "0", "--cap", "23")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        r = self.run_script("deslop_facts.py", "verify", before, after, "--floor", "0", "--cap", "24")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(F.budget("one two three four five six seven eight nine ten", 40), (10, 4))
        # A quote counts toward the length: the reader reads it.
        self.assertEqual(F.budget('one two three "four five six seven" eight nine ten', 40), (10, 4))
        # A fact list lifts a cap that cannot hold its facts, never above the input.
        self.assertEqual(F.budget_k(359, 143, cap=55, facts=11)[0], 88)
        self.assertEqual(F.budget_k(359, 143, cap=55, facts=3)[0], 55)
        self.assertEqual(F.budget_k(30, 12, cap=None, facts=9)[0], 30)
        facts = self.dir / "facts.txt"
        facts.write_text("# facts\nNorthwind\n\n1,200 seats\nFriday\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "budget", before, "--target", "40", "--cap", "15", "--facts", facts)
        self.assertIn("Write at most 24 words (3 facts at 8 words each", r.stdout)
        after = self.dir / "cut.md"
        after.write_text(" ".join(["word"] * 30) + " Northwind needs 1,200 seats.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--draft", "--quiet")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        after.write_text("Northwind needs 1,200 seats.\n", encoding="utf-8")
        r = self.run_script("deslop_facts.py", "verify", before, after, "--draft", "--quiet")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class WarningLine(Cli):
    """verify prints the one line the reply must carry when less came out than the owner's limit asks."""

    def warning(self, kept, *flags):
        b, a = self.dir / "b.md", self.dir / "a.md"
        b.write_text("word " * 100, encoding="utf-8")
        a.write_text("word " * kept, encoding="utf-8")
        p = self.run_script("deslop_facts.py", "verify", b, a, *flags)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return [ln for ln in p.stdout.splitlines() if ln.startswith("WARNING LINE")]

    def test_a_draft_kept_longer_than_the_limit_says_so(self):
        self.assertEqual(self.warning(75, "--draft", "--floor", "25", "--reason", "facts left"),
                         ["WARNING LINE for the reply: Longer than your limit: 25% came out, not 60%, because the rest is facts."])

    def test_another_reason_is_said_as_given(self):
        self.assertEqual(self.warning(75, "--draft", "--floor", "25", "--reason", "the steps must stay whole"),
                         ["WARNING LINE for the reply: Longer than your limit: 25% came out, not 60% (the steps must stay whole)."])

    def test_a_lowered_floor_the_text_did_not_need_says_nothing(self):
        self.assertEqual(self.warning(35, "--draft", "--floor", "25", "--reason", "facts left"), [])

    def test_no_line_when_the_limit_stands_or_is_not_one(self):
        self.assertEqual(self.warning(35, "--draft"), [])
        for reason in ("chat or ticket text", "facts from the notes"):
            self.assertEqual(self.warning(98, "--floor", "0", "--reason", reason), [])

    def test_quiet_prints_it_too(self):
        self.assertEqual(len(self.warning(75, "--draft", "--quiet", "--floor", "25", "--reason", "facts left")), 1)


class LiftedBudget(Cli):
    def test_g21_text_inside_a_lifted_budget_passes_the_printed_command(self):
        before, after = self.dir / "d.md", self.dir / "o.md"
        before.write_text(" ".join(["word"] * 100) + "\n", encoding="utf-8")
        after.write_text(" ".join(["word"] * 72) + "\n", encoding="utf-8")
        out = self.run_script("deslop_facts.py", "budget", before, "--facts", "10").stdout
        cmd = F.re.search(r"<after> (.*?) \(fails", out).group(1)
        r = self.run_script("deslop_facts.py", "verify", before, after, *__import__("shlex").split(cmd))
        self.assertEqual(r.returncode, 0, cmd + r.stdout)
        out = self.run_script("deslop_facts.py", "budget", before, "--facts", "3").stdout
        self.assertIn("--draft --cap 40 (fails over 40 words, and a cut under 60%", out)

    def test_text_inside_a_budget_with_its_own_target_passes_the_printed_command(self):
        before, after = self.dir / "d.md", self.dir / "o.md"
        before.write_text(" ".join(["word"] * 100) + "\n", encoding="utf-8")
        for target, fits, over in (("60", 58, 61), ("30", 30, 31)):
            out = self.run_script("deslop_facts.py", "budget", before, "--target", target).stdout
            cmd = F.re.search(r"<after> (.*?) \(fails", out).group(1)
            for n, rc in ((fits, 0), (over, 2)):
                after.write_text(" ".join(["word"] * n) + "\n", encoding="utf-8")
                r = self.run_script("deslop_facts.py", "verify", before, after, *__import__("shlex").split(cmd))
                self.assertEqual(r.returncode, rc, cmd + r.stdout)


class VerifyFacts(unittest.TestCase):
    """verify: what may not leave the text."""

    def lost(self, before, after, *drop):
        ok, rc, lines = F.verify(before, after, -1000, drop)
        self.assertEqual(ok, rc == 0)
        out, kind = [], None
        for ln in lines:
            m = F.re.match(r"LOST (\w+)", ln)
            if m:
                kind = m.group(1)
            elif kind and ln.startswith("    "):
                out.append((kind, ln.strip()))
            else:
                kind = None
        return rc, out

    def test_g8_short_numbers_money_and_written_dates(self):
        before = ("We signed 45 customers at $450 on October 29 in Q4. It ends on Friday the 6th at 09:30, "
                  "costs $5, runs 5x faster and may 12 teams ask, 9/10 said yes on 3/14.\n")
        rc, out = self.lost(before, "We signed customers.\n")
        self.assertEqual(rc, 1)
        self.assertEqual(set(out), {("number", "45"), ("number", "$450"), ("date", "October 29"), ("date", "Q4"),
                                    ("date", "6th"), ("number", "09:30"), ("number", "$5"), ("number", "5x"),
                                    ("number", "12"), ("date", "9/10"), ("date", "3/14")})
        self.assertEqual(self.lost(before, before), (0, []))

    def test_g8_the_same_value_in_another_form_is_kept(self):
        for b, a in (("1,200 seats", "1.2k seats"), ("on October 29, 2026", "on 2026-10-29"), ("on Oct 29", "on 29 October"),
                     ("at 09:00", "at 9:00"), ("9/10 customers", "9 of 10 customers"), ("the 6th", "January 6"),
                     ("Q4", "Q4 2026"), ("one bullet, 1 idea", "one idea"), ("10. Ship it", "Ship it"), ("open 24/7", "open")):
            self.assertEqual(self.lost(b, a), (0, []), (b, a))
        for b, a in (("in Q4 2026", "in Q4"), ("October 29, 2026", "October 29"), ("October 29", "the 29th"), ("45 seats", "ACME-45")):
            self.assertEqual(self.lost(b, a)[0], 1, (b, a))
        self.assertEqual(self.lost("45 customers, $450", "none", "45 customers", "$450"), (0, []))

    def test_g15_a_fact_inside_a_longer_one_is_not_kept(self):
        b = "Fixed ACME-12 and ACME-123 for 1,200 of 11,200 at 12% and 112%, see https://x.com/a and https://x.com/a/b."
        a = "Fixed ACME-123 for 11,200 at 112%, see https://x.com/a/b."
        self.assertEqual(self.lost(b, a), (1, [("number", "1,200"), ("pct", "12%"), ("ticket", "ACME-12"), ("url", "https://x.com/a")]))
        self.assertEqual(self.lost("The Power User of Acme Bank, *ACME-12*", "Power Users at Acme Bank's desk, ACME-12."), (0, []))
        self.assertEqual(self.lost("It is at Acme Bank", "It is at Acme Banking")[0], 1)

    def test_g37_a_link_that_ended_a_sentence(self):
        self.assertEqual(self.lost("The guide is at https://x.com/a. Read it.", "Read the guide at https://x.com/a first."), (0, []))
        self.assertEqual(self.lost("Read https://x.com/a, then go.", "Read **https://x.com/a**"), (0, []))

    def test_g4_a_deleted_quote_is_lost(self):
        q = "we will churn if exports stay broken"
        self.assertEqual(self.lost(f'Dana said "{q}" on the call.', "Dana spoke on the call."), (1, [("quote", q)]))
        self.assertEqual(self.lost(f"Dana:\n> {q}\n", "Dana spoke."), (1, [("quote", q)]))
        self.assertEqual(self.lost(f'Dana said "{q}" on the call.', f"Dana: \u201c{q}\u201d"), (0, []))
        self.assertEqual(self.lost(f'Dana said "{q}" on the call.', "Dana spoke.", q), (0, []))
        self.assertEqual(self.lost('The "beta plan" is out.', "It is out."), (0, []))

    def test_a_text_keeps_every_fact_of_itself(self):
        for t in ('Say "run the `save "x"` step before you go" to him.', 'Use `"` and "we wait for the `sync` job" here.',
                  '**"Restore" is no  licence.** Then in order to "go"*'):
            self.assertEqual(self.lost(t, t), (0, []), t)
        self.assertEqual(F.verify('**"Restore" is no  licence.** Then "go"*', '**"Restore" is no licence.** Then "go"*', 0)[1], 0)

    def test_g7_the_owners_quote_survives_byte_for_byte(self):
        b = '*"ship it \u2014 now"* then wait more.'
        for a in ("ship it, now then wait.", '*"ship it, now"* then wait.', '"ship it \u2014 now" then wait.'):
            self.assertEqual(F.verify(b, a, 0)[1], 1, a)
        self.assertEqual(F.verify(b, '*"ship it \u2014 now"* then wait.', 0)[1], 0)


class Weekdays(unittest.TestCase):
    """A weekday named with a date must be that date's weekday (plain Opus caught a wrong one, deslop did not)."""
    TODAY = __import__("datetime").date(2026, 12, 18)

    def probs(self, text):
        return [(p[1], p[2], p[3]) for p in F.weekday_problems(text, self.TODAY)]

    def test_wrong_weekday_flagged(self):
        self.assertEqual(self.probs("- Launches Tuesday the 6th (January)"),
                         [("Tuesday the 6th", "Tuesday", "Wednesday")])
        self.assertEqual(self.probs("Dev starts Monday the 29th"), [("Monday the 29th", "Monday", "Tuesday")])
        self.assertEqual(len(self.probs("Tuesday, January 6, 2027 and Tue 2027-01-06")), 2)

    def test_right_weekday_and_no_date_pass(self):
        for ok in ("Launches Wednesday the 6th", "Monday, December 21, 2026", "Sunday the 20th",
                   "handed over in Tuesday's review", "Friday 9:30 standup",
                   "Launches Wednesday the 6th. Vela, muted since March, unmuted."):
            self.assertEqual(self.probs(ok), [], ok)

    def test_g16_a_time_or_count_after_a_weekday_is_no_date(self):
        for ok in ("On Monday 3 customers asked for exports.", "Standup is Tuesday 9 am in the office.",
                   "On Monday the 3 customers left."):
            self.assertEqual(self.probs(ok), [], ok)
        for bad in ("Dev starts Monday 29 Dec", "Dev starts Monday the 29.", "Dev starts Monday 29th", "Monday the 29th of December"):
            self.assertEqual(len(self.probs(bad)), 1, bad)

    def test_a_one_word_name_and_a_short_time_may_not_be_cut(self):
        for before, after, want in (
                ("The budget was approved by Dana on Monday.", "The budget was approved on Monday.", 1),
                ("Last week we signed Acme.", "Last week we signed a customer.", 1),
                ("The alert goes to admins in the EU.", "The alert goes to admins.", 1),
                ("All Enterprise plans include SSO.", "All plans include SSO.", 1),
                ("Admins can undo a delete within 7 days.", "Admins can undo a delete.", 1),
                ("Retry after 5-minute waits.", "Retry after waits.", 1),
                ("Yesterday Priya approved the budget.", "The budget was approved yesterday.", 1),
                ("Only Enterprise plans include SSO.", "Only some plans include SSO.", 1),
                ("Paid seats are billed, and Free is not.", "Paid seats are billed.", 1),
                ("Refunds take 5 business days.", "Refunds take days.", 1),
                ("The job runs for 1 min.", "The job runs for a minute.", 0),
                ("We sell in the USA.", "We sell in the US.", 0),
                ("Click the Export button to export.", "Click the button to export.", 0),
                ("Click the Export button.", "Click Export.", 0),
                ("Ask Dana's team first.", "Dana first.", 0),
                ("The alert goes to admins in the EU.", "Admins in Europe get the alert.", 0),
                ("It costs US$40 a seat.", "It costs $40 a seat.", 0),
                ("All plans except Free include SSO.", "Every paid plan includes SSO.", 0),
                ("We meet on Monday, 6 April.", "We meet on 6 April.", 0),
                ("Refunds take 7 days.", "Refunds take a week.", 0),
                ("The job runs every 1 day.", "The job runs daily.", 0),
                ("We shipped 3 fixes.", "We shipped fixes.", 0),
                ("It retries for 2 minutes.", "It retries for two minutes.", 0)):
            with self.subTest(before=before, after=after):
                self.assertEqual(F.verify(before, after, -1000)[1], want)
        self.assertEqual(F.verify("We signed Acme.", "We signed a customer.", -1000, ["Acme"])[1], 0)

    def test_name_in_a_cut_hype_title_still_counts(self):
        before = "Welcome Maren Holt Today!\n\nShe joins the team on the platform today and will be working with us here."
        after = "She joins the platform team today."
        ok, rc, lines = F.verify(before, after, 10)
        self.assertEqual(rc, 1)
        self.assertTrue(any("Maren Holt" in ln for ln in lines))

    def test_verify_notes_it_without_failing(self):
        before = "Alert digest launches Tuesday the 6th (January) for every tenant we have today, all of them."
        after = "Alert digest launches Tuesday the 6th (January)."
        ok, rc, lines = F.verify(before, after, 10, today=self.TODAY)
        self.assertTrue(ok)
        self.assertTrue(any("is a Wednesday, not a Tuesday" in ln for ln in lines))
        self.assertTrue(lines[-1].startswith("PASSED"))


class VersionAndSignTest(unittest.TestCase):
    """A version and a minus sign are facts: "v2.1" is no v2.2, and "-5%" is no 5%."""
    CASES = (  # before, after, a fact is lost, a fact is new
        ("We ran v2.1 on the server.", "We ran v2.2 on the server.", True, True),
        ("Use v14.2.1 or later.", "Use v14.2.3 or later.", True, True),
        ("The v2 launch slipped.", "The v3 launch slipped.", True, True),
        ("We ran v2.1 on the server.", "The server ran version 2.1.", False, False),
        ("Version 2.1 is out.", "v2.1 is out.", False, False),
        ("Growth was -5% in May.", "Growth was 5% in May.", True, False),
        ("Growth was 5% in May.", "Growth was -5% in May.", False, True),
        ("Profit was -$3M.", "Profit was $3M.", True, False),
        ("| Churn | \u22125% |", "Churn: -5%.", False, False),
        ("Growth was -5% in May.", "Growth fell 5% in May.", False, False),
        ("Revenue dropped 5%.", "Revenue: -5%.", False, False),
        ("Range is 3-5% of users.", "Range is 3 to 5% of users.", False, False),
        ("Range is 3%-5% of users.", "Range is 3% to 5% of users.", False, False),
        ("- 5% of users left", "5% of users left", False, False),
        ("Run `head -5` on it.", "Run `head -5` on it.", False, False),
    )

    def test_both_directions(self):
        for before, after, lost, new in self.CASES:
            self.assertEqual(bool(F.lost_values(before, after)), lost, ("lost", before, after))
            self.assertEqual(bool(F.check(after, F.Sources([before]))), new, ("new", before, after))


if __name__ == "__main__":
    unittest.main(verbosity=1)
