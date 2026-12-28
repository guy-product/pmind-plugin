"""Tests for core/scripts/deslop.py's command line and its banlist flag. Run: python3 -m unittest discover -s core/scripts/tests

The file is never rewritten without --write; --help prints usage; the AGENTS.md banlist words are flagged.
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _fixture import rmtree  # noqa: E402  also clears the user's git settings
sys.path.insert(0, str(HERE.parent))
import deslop as D  # noqa: E402

DESLOP = str(HERE.parent / "deslop.py")
AUDIT_LINE = ("It is important to note that we leverage a seamless, cutting-edge sync "
              "to delve into synergy in order to ship.\n")


def run(*args, cwd):
    env = {k: v for k, v in os.environ.items() if k not in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG")}
    env.update(HOME=str(cwd), USERPROFILE=str(cwd), PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, DESLOP, *map(str, args)], env=env, capture_output=True,
                       text=True, encoding="utf-8", cwd=cwd)
    return r.returncode, r.stdout, r.stderr


class DeslopCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="pm-brain-deslop-"))
        self.f = self.tmp / "a.md"
        self.f.write_text(AUDIT_LINE, encoding="utf-8")

    def tearDown(self):
        rmtree(self.tmp, ignore_errors=True)

    def test_help_exits_0_with_usage(self):
        for flag in ("--help", "-h"):
            code, out, err = run(flag, cwd=self.tmp)
            self.assertEqual(code, 0, err)
            self.assertIn("Usage:", out)
            self.assertIn("--write", out)

    def test_default_never_rewrites_the_file(self):
        code, _out, err = run(self.f, cwd=self.tmp)
        self.assertEqual(self.f.read_text("utf-8"), AUDIT_LINE)
        self.assertEqual(code, 1)
        self.assertIn("not written", err)

    def test_write_rewrites_in_place(self):
        for flag in ("--write", "--in-place"):
            self.f.write_text(AUDIT_LINE, encoding="utf-8")
            run(flag, self.f, cwd=self.tmp)
            self.assertNotIn("in order to", self.f.read_text("utf-8"))

    def test_one_stray_crlf_does_not_turn_the_file(self):
        self.f.write_bytes(b"One line.\r\nTwo lines.\nWe utilize the export.\n")
        run("--write", self.f, cwd=self.tmp)
        self.assertEqual(self.f.read_bytes(), b"One line.\nTwo lines.\nWe use the export.\n")

    def test_write_keeps_crlf_line_ends_and_front_matter(self):
        self.f.write_bytes(b"---\r\nterms: in order to utilize\r\n---\r\n\r\nWe utilize the export.\r\n")
        run("--write", self.f, cwd=self.tmp)
        self.assertEqual(self.f.read_bytes(), b"---\r\nterms: in order to utilize\r\n---\r\n\r\nWe use the export.\r\n")

    def test_a_stock_phrase_in_a_code_fence_is_code(self):
        self.f.write_text("Sample:\n\n```\nI hope this helps! The export runs on Friday.\n```\n", encoding="utf-8")
        self.assertEqual(run("--check", self.f, cwd=self.tmp)[0], 0)

    def test_check_and_write_conflict(self):
        code, _out, _err = run("--check", "--write", self.f, cwd=self.tmp)
        self.assertEqual(code, 2)
        self.assertEqual(self.f.read_text("utf-8"), AUDIT_LINE)

    def test_audit_line_flags_every_banlist_word(self):
        _new, _applied, flags, _skipped = D.deslop(AUDIT_LINE)
        detail = " ".join(d for name, _l, _e, d in flags if name == "banlist-word").lower()
        for word in ("important to note", "leverage", "seamless", "cutting-edge", "delve", "synergy"):
            self.assertIn(word, detail)

    def test_g28_a_block_inside_a_longer_fence_stays_code(self):
        nested = '````md\n```\nrun  "x" ,  utilize\n```\n````\nWe utilize it.\n'
        self.assertEqual(D.rewrite(nested)[0], nested.replace("We utilize", "We use"))
        self.assertEqual(D.S.fence_mask(nested), {1, 2, 3, 4, 5})
        tilde = "~~~\n```\nutilize\n~~~\nWe utilize it.\n"
        self.assertEqual(D.rewrite(tilde)[0], tilde.replace("We utilize", "We use"))

    def test_g3_since_head_reads_git_as_utf8(self):
        git = shutil.which("git")
        if not git:
            self.skipTest("no git")
        self.f.write_bytes("He said \u201chello there\u201d to all of us.\n".encode("utf-8"))
        for args in (["init", "-q", "."], ["add", "a.md"],
                     ["-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-qm", "x"]):
            subprocess.run([git, *args], cwd=self.tmp, check=True, capture_output=True)
        self.f.write_text("He said hello.\n", encoding="utf-8")
        code, _out, err = run("--since-head", self.f, cwd=self.tmp)
        self.assertEqual(code, 0, err)
        self.assertIn("since HEAD: 8 -> 3 words", err)
        self.assertEqual(D.S.head_text(self.f)[0], "He said \u201chello there\u201d to all of us.\n")

    def test_g6_a_missing_path_is_an_error_not_clean(self):
        for args in (("--copies", "nope.md", "--in", "."), ("--copies", "a.md", "--in", "nodir"),
                     ("--dupes", "nodir"), ("--banlist-copies", "nodir")):
            code, _out, err = run(*args, cwd=self.tmp)
            self.assertEqual(code, 2, (args, err))
            self.assertIn("not found", err)
        self.assertEqual(run("--copies", "a.md", "--in", ".", cwd=self.tmp)[0], 0)
        self.assertEqual(run("--dupes", ".", cwd=self.tmp)[0], 0)

    def test_g9_the_canonical_banlist_is_not_a_copy(self):
        text = " ".join(D.S.BANLIST_MARKERS[:10]) + "\n"
        for rel in ("core/rules/writing.md", "notes/list.md"):
            (self.tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.tmp / rel).write_text(text, encoding="utf-8")
        self.assertEqual([r[0] for r in D.S.banlist_copies(self.tmp)], ["notes/list.md"])
        _code, _out, err = run("--banlist-copies", ".", cwd=self.tmp)
        self.assertIn("link to core/rules/writing.md", err)

    def rewritten(self, pairs, **kw):
        for before, after in pairs:
            self.assertEqual(D.rewrite(before, **kw)[0], after)

    def test_g5_verb_swaps_keep_the_form(self):
        self.rewritten([
            ("The run will commence Monday and we facilitate onboarding.", "The run will start Monday and we help onboarding."),
            ("We endeavour to close it. She endeavors to help.", "We try to close it. She tries to help."),
            ("It commences Monday. Facilitates joins.", "It starts Monday. Helps joins."),
            ("Our endeavour to fix it failed.", "Our endeavour to fix it failed."),
            ("We are aware of the fact that churn rose. Despite the fact that it rained, we ran.",
             "We are aware of the fact that churn rose. Despite the fact that it rained, we ran."),
            ("Nobody flagged the fact that it was empty.", "Nobody flagged that it was empty.")])

    def test_g25_a_leading_dot_stays_off_the_word_before(self):
        same = "Edit the .env file and the .gitignore. It costs .5 credits. Use :tada: here. Built on .NET."
        self.rewritten([(same, same), ("The log , then stops . Really ?", "The log, then stops. Really?"),
                        ("38 ... A full run", "38... A full run"), ('He said "go" , (then stopped .)', 'He said "go", (then stopped.)')])

    def test_g19_em_dash_zero_leaves_cells_and_attributions(self):
        same = "| A | B |\n|---|---|\n| Acme | \u2014 |\n\nQuote here\n\u2014 Jane\n\n- \u2014 Dana\n"
        zero = {"emDashes": "zero"}
        self.rewritten([(same, same), ("It is partial \u2014 two sync late.", "It is partial, two sync late."),
                        ("It is partial \u2014\ntwo sync late.", "It is partial,\ntwo sync late.")], style=zero)
        self.assertEqual([f[1] for f in D.deslop(same, style=zero)[2] if f[0] == "em-dash"], [6, 8])

    def test_g11_a_cut_sentence_leaves_one_space(self):
        self.rewritten([
            ("Coverage is 37 workspaces. I hope this helps. Next we test.\n", "Coverage is 37 workspaces. Next we test.\n"),
            ("Coverage is 40. Great question! The rest are paused.\n", "Coverage is 40. The rest are paused.\n"),
            ("Certainly! It runs.\nI hope this helps.\nDone.\n", "It runs.\nDone.\n"),
            ("It runs.\n\nHappy to help! Let me know if you have any questions.\n", "It runs.\n")])

    def test_g22_a_stock_phrase_beside_a_fact_is_a_flag(self):
        for text in ("Sales is happy to help Acme migrate 40 seats by March. Reps are paid monthly.\n",
                     "Let me know if you approve the $450 spend by Friday.\n"):
            new, _a, flags, _s = D.deslop(text)
            self.assertEqual((new, [f[0] for f in flags]), (text, ["chatbot-line"]))

    def test_g24_a_dot_inside_a_word_does_not_end_the_sentence(self):
        for text in ("We ship Friday. Let me know if you want the v2.1 notes by March 3.\n",
                     "Questions go to Dana. Feel free to reach out to dana@example.com with access requests.\n"):
            self.assertEqual(D.rewrite(text)[0], text)

    def test_g17_code_and_addresses_are_not_rewritten(self):
        same = ("See https://acme.com/docs/leveraging-webhooks and [guide](docs/seat-utilization.md) and `--utilize-cache  x`.\n"
                "Read docs/seat-utilization.md, ``a ` utilize``, [ref][1].\n\n    utilize  (x) ;\n\n[1]: docs/utilize.html\n")
        self.assertEqual(D.rewrite(same)[0], same)
        self.rewritten([
            ("We utilize `utilize` , see https://x.com/utilize .\n", "We use `utilize`, see https://x.com/utilize.\n"),
            ("[we utilize it](docs/utilize.md)\n", "[we use it](docs/utilize.md)\n"),
            ("- one\n\n    we utilize it\n", "- one\n\n    we use it\n"),
            ("- one\n```\nx\n```\n    we utilize it\n", "- one\n```\nx\n```\n    we use it\n")])
        drop = {"bulletPeriods": "drop"}
        self.rewritten([("- Read the guide at https://x.com/a.\n", "- Read the guide at https://x.com/a\n"),
                        ("- Read `a.md`. Then stop.\n", "- Read `a.md`. Then stop.\n")], style=drop)

    def test_g10_report_only_lines_are_the_files_own(self):
        self.f.write_text("one\n\n\n\n\n\nThere are a lot of rows.\n", encoding="utf-8")
        _code, out, _err = run("--worklist", self.f, cwd=self.tmp)
        self.assertEqual([i["line"] for i in json.loads(out)["items"]], [7])
        _code, _out, err = run("--check", self.f, cwd=self.tmp)
        self.assertIn("line 7:", err)
        _code, _out, err = run("--write", self.f, cwd=self.tmp)
        self.assertIn("line 3:", err)
        self.assertEqual(self.f.read_text("utf-8"), "one\n\nThere are a lot of rows.\n")
        page = self.tmp / "p.html"
        page.write_text("<style>\np{}\n</style>\n<p>There are a lot of rows.</p>\n", encoding="utf-8")
        _code, _out, err = run(page, cwd=self.tmp)
        self.assertIn("line 4:", err)

    def test_g26_check_fails_a_page_with_rewrites_left(self):
        page = self.tmp / "p.html"
        page.write_text("<p>We utilize it in order to win.</p>\n", encoding="utf-8")
        code, _out, err = run("--check", page, cwd=self.tmp)
        self.assertEqual(code, 1)
        self.assertIn("fix the source", err)
        self.assertNotIn("--write applies", err)
        page.write_text("<p>We <b>ship</b>, then <i>rest</i>.</p>\n\n\n\n<p>Done.</p>\n", encoding="utf-8")
        code, _out, err = run("--check", page, cwd=self.tmp)
        self.assertEqual(code, 0, err)

    def test_g1_ticket_marker_comes_from_the_config(self):
        cfg = self.tmp / "m.json"
        cfg.write_text('{"ticketTool": {"bulletMarker": "-"}}', encoding="utf-8")
        self.f.write_text("- one item\n* two items\n", encoding="utf-8")
        run("--config", cfg, "--dest", "ticket", "--write", self.f, cwd=self.tmp)
        self.assertEqual(self.f.read_text("utf-8"), "- one item\n- two items\n")
        cfg.write_text("{}", encoding="utf-8")
        run("--config", cfg, "--dest", "ticket", "--write", self.f, cwd=self.tmp)
        self.assertEqual(self.f.read_text("utf-8"), "* one item\n* two items\n")

    def test_a_quotation_or_code_over_a_line_end_is_not_rewritten(self):
        w = "we\nutilize the tool in order to win"
        for same in (f'She said "{w}" and left.\n', f'- She said "we\n  utilize the tool in order to win" and left.\n',
                     'She said "we\nutilize it" and "they\nutilize it" too.\n', f'> x\n\nShe said "{w}, `utilize`" twice.\n',
                     f"Run `a\n{w}` now.\n", f"Run ``a ` b\n{w}`` now.\n", f"- Run `a\n  {w}` now.\n",
                     f"Run `a\nutilize` now and `utilize` then.\n"):
            with self.subTest(text=same):
                self.assertEqual(D.rewrite(same)[0], same)
                self.assertEqual(D.rewrite(same, keep_lines=True)[0], same)
        self.rewritten([
            (f"She said \u201c{w}\u201d and left.\n", f'She said "{w}" and left.\n'),
            ('She said "we\nwon" and we utilize it.\n', 'She said "we\nwon" and we use it.\n'),
            ("Run `a\nb` and utilize it.\n", "Run `a\nb` and use it.\n"),
            ('The 5" screen is up.\n\nWe utilize the 6" tool.\n', 'The 5" screen is up.\n\nWe use the 6" tool.\n'),
            ('The 5" screen is up.\n- We utilize the 6" tool.\n', 'The 5" screen is up.\n- We use the 6" tool.\n'),
            ('The 5" screen is up.\n> 6" it is\nWe utilize it.\n', 'The 5" screen is up.\n> 6" it is\nWe use it.\n'),
            ("A stray ` here.\n\nWe utilize a ` there.\n", "A stray ` here.\n\nWe use a ` there.\n"),
            ("- a stray ` here\n- We utilize a ` there\n", "- a stray ` here\n- We use a ` there\n")])

    def test_flags_read_a_wrapped_quotation_and_keep_their_lines(self):
        text = 'The 5" screen has a lot of rows.\nI hope this helps with 6" ones.\n\n\n\nShe said "we\nwon". There are a lot of rows.\n'
        flags = D.deslop(text, keep_lines=True)[2]
        self.assertEqual(sorted((f[0], f[1]) for f in flags),
                         [("chatbot-line", 2), ("vague-quantifier", 1), ("vague-quantifier", 7)])

    def test_link_targets_with_spaces_are_not_rewritten(self):
        for same in ("[n](./my utilize notes.md)\n", "[x](<./my utilize (old).md>)\n", "[g]: <./my utilize a.md>\n",
                     '[g]: ./utilize/a.md "The title"\n', "[x](./my utilize_(utilize)_b.md)\n",
                     '[x](./my utilize a.md "Title")\n', "![i](./my utilize a.png)\n", "[x](docs/utilize (a.md\n"):
            with self.subTest(text=same):
                self.assertEqual(D.rewrite(same)[0], same)
        self.rewritten([("[Dana]: we utilize it daily\n", "[Dana]: we use it daily\n"),
                        ("[Dana]: utilize it daily\n", "[Dana]: use it daily\n"),
                        ("[^1]: utilize it\n", "[^1]: use it\n"),
                        ("[x](./a.md) (we utilize it)\n", "[x](./a.md) (we use it)\n"),
                        ("[x](./my a.md), we utilize [y](./my b.md)\n", "[x](./my a.md), we use [y](./my b.md)\n")])

    def test_a_byte_order_mark_hides_no_front_matter_or_fence(self):
        bom = "\ufeff"
        head = bom + "---\ntitle: We utilize it\n---\n\n"
        self.rewritten([(head + "We utilize it.\n", head + "We use it.\n"), (bom + "We utilize it.\n", bom + "We use it.\n"),
                        (bom + "```\nutilize  it\n```\n", bom + "```\nutilize  it\n```\n"),
                        (bom + "Additionally, the export runs.\n", bom + "The export runs.\n")])
        self.assertEqual(D.S.fence_mask(bom + "```\nx\n```\ny"), {1, 2, 3})
        self.assertEqual([f[:2] for f in D.deslop(bom + "- There are a lot of rows, and they grow.\n")[2]],
                         [("compound-bullet", 1), ("vague-quantifier", 1)])
        self.f.write_bytes((head + "We utilize it.\n").encode("utf-8"))
        run("--write", self.f, cwd=self.tmp)
        self.assertEqual(self.f.read_bytes(), (head + "We use it.\n").encode("utf-8"))

    def test_em_dash_zero_before_a_clause_is_no_comma_splice(self):
        zero, d = {"emDashes": "zero"}, "\u2014"
        for tail in ("we're on it.", "we\u2019re on it.", "there's a fix coming.", "it's done.", "that's the plan.",
                     "we'll retry.", "they've shipped.", "let's wait.", "here's the plan.", "we know why."):
            with self.subTest(tail=tail):
                straight = tail.replace("\u2019", "'")
                self.rewritten([(f"The export is slow {d} {tail}", f"The export is slow; {straight}"),
                                (f"The export is slow{d}{tail}", f"The export is slow; {straight}"),
                                (f"The export is slow {d}\n{tail}", f"The export is slow;\n{straight}")], style=zero)
                self.rewritten([(f"The export is slow {d} {tail}", f"The export is slow. {straight[0].upper()}{straight[1:]}")],
                               style={"emDashes": "zero", "semicolons": "avoid"})
        self.rewritten([
            (f"The export {d} it's slow {d} is done.", "The export, it's slow, is done."),
            (f"If it breaks {d} we're ready.", "If it breaks, we're ready."),
            (f"It ran. It is slow {d} it's old. Then {d} later {d} it stopped.",
             "It ran. It is slow; it's old. Then, later, it stopped."),
            (f"Two people know {d} she and Dana.", "Two people know, she and Dana."),
            (f"The parser is old {d} with 3 forks.", "The parser is old, with 3 forks.")], style=zero)
        same = f"The export is slow {d} we're on it."
        self.rewritten([(same, same)])

    def test_em_dash_zero_before_a_noun_clause_is_no_comma_splice(self):
        zero, stop, d = {"emDashes": "zero"}, {"emDashes": "zero", "semicolons": "avoid"}, "\u2014"
        for left, right in (("We ship the new export", "the old one is out."),
                            ("The export is slow", "two calendars are down."),
                            ("The export is slow", "customers have left."),
                            ("The export is slow", "the rest of the team is on it."),
                            ("The export is slow", "it is an old bug."),
                            ("The export is slow", "there are 3 forks."),
                            ("When a sync fails, we retry", "the queue will hold it."),
                            ("Use the new export", "the old one is out."),
                            ("The export is slow", "the `sync` flag is off."),
                            ("- **Export:** it is slow", "the parser needs a rewrite.")):
            with self.subTest(left=left, right=right):
                self.rewritten([(f"{left} {d} {right}", f"{left}; {right}"),
                                (f"{left}{d}{right}", f"{left}; {right}"),
                                (f"{left} {d}\n{right}", f"{left};\n{right}")], style=zero)
                self.rewritten([(f"{left} {d} {right}", f"{left}. {right[0].upper()}{right[1:]}")], style=stop)
        self.rewritten([
            (f"The deal is done {d} Acme has signed.", "The deal is done. Acme has signed."),
            (f"The deal is done {d} iPhone sales are up.", "The deal is done. iPhone sales are up."),
            (f"The deal is done {d} **the old** plan is gone.", "The deal is done. **The old** plan is gone."),
            (f"The deal is done {d} `sync.py` is gone.", "The deal is done. `sync.py` is gone."),
            (f"The deal is done {d} I'm happy.", "The deal is done. I'm happy."),
            (f"The deal is done {d} We're happy.", "The deal is done. We're happy.")], style=stop)

    def test_em_dash_zero_keeps_the_comma_for_a_phrase(self):
        d = "\u2014"
        for line in (f"We see one risk {d} the export limit.", f"We cut three {d} the parser, the export and the queue.",
                     f"One risk {d} the export is slow.", f"**Status** {d} the export is out.",
                     f"The problem is {d} the export is slow.", f"What we know {d} the export is slow.",
                     f"We ship it {d} which is late.", f"We ship it {d} the one that is out.",
                     f"We ship it {d} the export we have.", f"We ship it {d} the one thing customers can see.",
                     f"We ship it {d} the features customers have now.", f"We ship it {d} if the queue is empty.",
                     f"We ship it {d} the export customers have asked for.", f"We ship it {d} the export everyone can see.",
                     f"We ship it {d} the export Acme has asked for.", f"We ship it {d} user needs first.",
                     f"Fix the queue; if it is slow {d} the export is late.", f"We retry (the queue is slow {d} the export is late).",
                     f"It stops when it is slow {d} the queue is full, or on Friday.", f"Removed in May, never used {d} the log is empty.",
                     f"We ship it {d} and the queue is empty.", f"We ship it {d} that is, on Friday.",
                     f"We say that when the export is slow {d} the queue is full.",
                     f"It is fine, but if the export is slow {d} the queue is full.",
                     f"If the export is slow {d} the queue is full.", f"We ship it {d} a fix for whoever is late.",
                     f"The parser is old {d} the export is too {d} and slow.",
                     f"The parser is old {d} the export is\nslow {d} and nobody knows."):
            with self.subTest(line=line):
                for style in ({"emDashes": "zero"}, {"emDashes": "zero", "semicolons": "avoid"}):
                    self.rewritten([(line, line.replace(f" {d}", ","))], style=style)

    def test_em_dash_zero_before_a_pronoun_reads_what_comes_before(self):
        d, styles = "\u2014", ({"emDashes": "zero"}, {"emDashes": "zero", "semicolons": "avoid"})
        for mark, lefts in ((":", ("One risk", "- **One risk**", "The open question", "Two risks", "Good news", "Next steps",
                                   "The risk for May", "Closed items", "What we know", "The export we have", "**Status**",
                                   "One risk for the new\nexport", "Dana (the lead)")),
                            (",", ("After the beta", "In May", "During the beta", "For now", "Finally", "Today", "Sure", "Thanks",
                                   "To win the deal", "Happy to help", "Dana: thanks", "The problem is", "The reason is that", "If the queue\nis full",
                                   "It ran; if the queue is full", "It is fine, but if the queue is full"))):
            for left in lefts:
                for style in styles:
                    with self.subTest(left=left, style=style):
                        self.rewritten([(f"{left} {d} we ship Friday.", f"{left}{mark} we ship Friday."),
                                        (f"{left} {d} it's late.", f"{left}{mark} it's late."),
                                        (f"{left} {d}\nI'm late.", f"{left}{mark}\nI'm late.")], style=style)

    def test_em_dash_zero_after_a_sentence_before_a_pronoun_is_no_comma_splice(self):
        zero, stop, d = {"emDashes": "zero"}, {"emDashes": "zero", "semicolons": "avoid"}, "\u2014"
        for left in ("The export is slow", "Nobody answered", "The team agreed", "The sync breaks on Monday", "Customers complain", "Dana left",
                     "Clinics with many sites cannot pull all records at once", "Their tool sends no notice", "In May the queue broke",
                     "Show Dana the list", "Ship it", "They'll leave without it", "We ship the new\nexport", "In May we shipped",
                     "Risks: the export breaks", "The clinics that left are back", "After the beta, the export broke",
                     "No one asked for it", "Please retry", "We looked at the risk", "He had to ask: \"a save point\""):
            with self.subTest(left=left):
                self.rewritten([(f"{left} {d} we know why.", f"{left}; we know why."),
                                (f"{left} {d} it's late.", f"{left}; it's late.")], style=zero)
                self.rewritten([(f"{left} {d} we know why.", f"{left}. We know why.")], style=stop)
        self.rewritten([(f"One risk {d} we ship Friday {d} is open.", "One risk, we ship Friday, is open."),
                        (f"One risk {d} we ship\nFriday {d} is open.", "One risk, we ship\nFriday, is open."),
                        (f"The export {d} I'm told {d} is slow.", "The export, I'm told, is slow.")], style=zero)

    def test_code_and_quoted_blocks_on_a_page_are_not_read(self):
        def fired(page):
            _t, applied, flags, _s = D.deslop(page, fmt="html")
            return {a[0] for a in applied} | {f[0] for f in flags}
        for page in ("<p>Run <code>delve --utilize</code> now.</p>", "<pre><code>I hope this helps!</code></pre>",
                     "<blockquote>We delve into it.</blockquote>", "<p>Sort in <code>x</code> order to win.</p>",
                     "<blockquote>a<blockquote>b</blockquote>We delve into it.</blockquote>",
                     '<PRE class="x">We utilize\nit.</PRE>'):
            with self.subTest(page=page):
                self.assertEqual(fired(page), set())
        for page in ("<code>x</code><p>We delve.</p><code>y</code>", "<p><code>x We delve.</p>",
                     "<blockquote>a</blockquote><p>We delve.</p>", "<codex>We delve.</codex>"):
            with self.subTest(page=page):
                self.assertEqual(fired(page), {"banlist-word"})
        page = "<pre>\na\nb\n</pre>\n<p>We delve.</p>"
        self.assertEqual([f[1] for f in D.deslop(page, fmt="html", keep_lines=True)[2]], [5])
        # ship.py checks names and facts on the whole page, code and quotes included.
        self.assertIn("Dana", D.html_text("<blockquote>Dana</blockquote>"))

    def test_a_config_that_does_not_parse_is_named_once(self):
        cfg = self.tmp / "brain.config.json"
        facts = str(HERE.parent / "deslop_facts.py")
        self.f.write_text("The export runs nightly.\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k not in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG")}
        env.update(HOME=str(self.tmp), USERPROFILE=str(self.tmp), PYTHONIOENCODING="utf-8")
        for body, named in (('{"writing": {"floorPercent": 50},}', 1), ("[]", 1), ('{"writing": {}}', 0), (None, 0)):
            if body is None:
                cfg.unlink()
            else:
                cfg.write_text(body, encoding="utf-8")
            for args in ([facts, "verify", self.f, self.f], [facts, "budget", self.f], [DESLOP, "--dest", "ticket", self.f]):
                with self.subTest(config=body, cmd=args[:2]):
                    r = subprocess.run([sys.executable, *map(str, args)], env=env, capture_output=True, text=True,
                                       encoding="utf-8", cwd=self.tmp)
                    self.assertEqual(r.stderr.count("brain.config.json"), named, r.stderr)

    def test_a_lower_case_name_keeps_its_case(self):
        self.rewritten([
            ("Additionally, iOS ships Friday.", "iOS ships Friday."),
            ("Furthermore, npm 9 is required.", "npm 9 is required."),
            ("Moreover, config.json is read once.", "config.json is read once."),
            ("Moreover, seat_count is null.", "seat_count is null."),
            ("Additionally, the export runs.", "The export runs."),
            ("Additionally, on-call is Dana.", "On-call is Dana."),
            ("It should be noted that eBay pays late.", "eBay pays late."),
            ("It should be noted that the export runs.", "The export runs."),
            ("It should be noted that `x` runs.", "`x` runs."),
            ("Also, it should be noted that the export runs.", "Also, the export runs.")])

    def test_noun_leverage_and_code_are_not_flagged(self):
        for text in ("Order the backlog by leverage, then by cost.\n",
                     "The flag is `seamless_sync`.\n",
                     "```\ndelve\n```\n"):
            _new, _a, flags, _s = D.deslop(text)
            self.assertFalse([f for f in flags if f[0] == "banlist-word"], text)


    def test_two_spaces_before_a_source_tag_stay(self):
        tagged = "- Two accounts lost edits  [src: call](../source/interviews/a.md)\n"
        self.assertEqual(D.deslop(tagged)[0], tagged)
        self.assertEqual(D.deslop("- Two accounts  lost edits   [src: chat only]\n")[0],
                         "- Two accounts lost edits [src: chat only]\n")

if __name__ == "__main__":
    unittest.main()
