"""Tests for core/scripts/artifact_gate.py.
Run: py -3 core/scripts/tests/test_artifact_gate.py   (python3 on Mac and Linux)

Each CLI case builds a made-up brain in a temp folder: a brain.config.json and a merged
checks.json next to it, with one meta-scan pattern row and the ai-voice/measured code row. HOME,
USERPROFILE and the fire log point into that folder. PM_BRAIN_TEST_TMP, when set, is the folder
the temp folders go under, and they are kept; otherwise they are removed after each test.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, unittest, zipfile

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
GATE = ENGINE / "core" / "scripts" / "artifact_gate.py"
sys.path.insert(0, str(ENGINE / "core" / "scripts"))
import artifact_gate as G  # noqa: E402

KEEP = os.environ.get("PM_BRAIN_TEST_TMP")
R = "core/rules/writing.md § Writing"
ROWS = [
    {"id": "meta-scan", "group": "change", "tiers": {"ship": "block", "send": "block"}, "match": "pattern",
     "patterns": ["what changed"], "flags": "i", "scope": "text", "message": "meta: {match}", "rule": R,
     "source": "test"},
    {"id": "ai-voice", "group": "measured", "tiers": {"ship": "warn"}, "match": "code",
     "in": "core/scripts/artifact_gate.py", "message": "measured voice", "rule": R, "source": "test"},
]
SAME = "We ship the page today. We test the page first. We send it after the test.\n"
EVEN = ("The team built the new import page this week. The page reads every file the owner drops. "
        "Each file goes into the queue for the nightly run. The run writes one row per file read. "
        "The owner checks the rows on the next morning.\n")
HEADERS = "- **Status:** done\n- **Owner:** the team\n"


class MeasureTest(unittest.TestCase):
    def kinds(self, text, markup=None, cfg=None):
        return [h["kind"] for h in G.measure(text, markup, cfg)]

    def test_same_start_run(self):
        self.assertEqual(self.kinds(SAME), ["SAME_START"])

    def test_two_same_starts_pass(self):
        self.assertEqual(self.kinds("We ship it. We test it. Then it goes out.\n"), [])

    def test_even_lengths(self):
        self.assertEqual(self.kinds(EVEN), ["EVEN_LENGTH"])

    def test_varied_lengths_pass(self):
        text = ("It shipped. The page reads every file the owner drops into the folder on any day. "
                "Rows land. The nightly run writes one row per file it reads from the queue. Done.\n")
        self.assertEqual(self.kinds(text), [])

    def test_inline_headers_need_two(self):
        self.assertEqual(self.kinds(HEADERS), ["INLINE_HEADER", "INLINE_HEADER"])
        self.assertEqual(self.kinds("- **Status:** done\n- plain bullet\n"), [])

    def test_bullets_fences_and_headings_are_not_prose(self):
        text = "# We\n\n- We one. We two. We three.\n\n```\nWe a. We b. We c.\n```\n"
        self.assertEqual(self.kinds(text), [])

    def test_abbreviation_does_not_end_a_sentence(self):
        self.assertEqual(len(G.sentences("Ask Dr. Smith. It reads files. Then J. Doe signs.")), 3)

    def test_question_and_exclamation_marks_end_a_sentence(self):
        self.assertEqual(len(G.sentences("Why now? Why here! Why us? Why today?")), 4)
        self.assertEqual(self.kinds("Why do we ship now? Why do we ship here? Why do we ship this?\n"), ["SAME_START"])

    def test_settings_override_thresholds(self):
        self.assertEqual(self.kinds(SAME, cfg={"sameStartRun": 4}), [])
        self.assertEqual(self.kinds(HEADERS, cfg={"inlineHeaderMin": 3}), [])

    def test_html_measured_from_markup(self):
        markup = "<html><body><p>" + SAME.strip() + "</p><ul><li><b>Status:</b> done</li>" \
                 "<li><strong>Owner</strong>: team</li></ul></body></html>"
        self.assertEqual(sorted(self.kinds(G.strip_html(markup), markup)),
                         ["INLINE_HEADER", "INLINE_HEADER", "SAME_START"])


class ExtractTest(unittest.TestCase):
    def test_html_keeps_script_data_drops_comments_and_style(self):
        page = ("<style>.x{content:'what changed'}</style><p>Hi &amp; bye</p>"
                "<script>// what changed\nvar d = {\"t\": \"row one\"};</script><!-- note -->")
        text = G.strip_html(page)
        self.assertIn("Hi & bye", text)
        self.assertIn("row one", text)
        self.assertNotIn("what changed", text)
        self.assertNotIn("note", text)

    def test_js_comments_blanked_lines_kept(self):
        js = "var a = 'x // y';\n/* one\ntwo */\nvar b = 1; // tail\n"
        out = G.strip_js_comments(js)
        self.assertEqual(out.count("\n"), js.count("\n"))
        self.assertIn("'x // y'", out)
        self.assertNotIn("tail", out)
        self.assertNotIn("two", out)

    def test_script_text_between_an_operator_and_an_arrow_is_kept(self):
        page = ("<script>\nfor (let i = 0; i < n; i++) {\n  label = \"what changed\";\n  rows.map(r => r);\n"
                "  if (i<a && t(\"row one\")) x = y=>y;\n}\n</script><p>after</p>")
        text = G.strip_html(page)
        for want in ("what changed", "row one", "rows.map(r => r)", "after"):
            self.assertIn(want, text)
        self.assertEqual(G.strip_html("<script>h = \"<li class=\\\"x\\\">what</li>\"</script>").split(), ["h", "=", '"', "what", '"'])

    def test_a_phrase_split_by_inline_tags_reads_as_one(self):
        for page in ("work in <b>progress</b>", "work in <span class='x'>progress</span>", "work in pro<em>gress</em>",
                     "work in <!-- x -->progress"):
            self.assertIn("work in progress", G.strip_html(f"<p>{page}.</p>"), page)
        self.assertNotIn("work in progress", G.strip_html("<p>work in</p><p>progress</p>"))
        self.assertNotIn("TBDowner", G.strip_html("<span>TBD</span><span>owner</span>"))

    def test_office_runs_of_one_paragraph_join(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for name, part, xml in (
                ("a.docx", "word/document.xml", "<w:p><w:pPr/><w:r><w:t>work in pro</w:t></w:r><w:proofErr/><w:r><w:rPr><w:b/>"
                 '</w:rPr><w:t xml:space="preserve">gress.</w:t></w:r></w:p><w:p><w:r><w:t>Next</w:t></w:r></w:p>'),
                ("a.pptx", "ppt/slides/slide1.xml", "<a:p><a:r><a:t>work in pro</a:t></a:r><a:r><a:t>gress.</a:t></a:r></a:p>"
                 "<a:p><a:r><a:t>Next</a:t></a:r></a:p>"),
                ("a.xlsx", "xl/sharedStrings.xml", "<si><r><t>work in pro</t></r><r><t>gress.</t></r></si><si><t>Next</t></si>")):
            with zipfile.ZipFile(tmp / name, "w") as z:
                z.writestr(part, xml)
            text = G.extract(tmp / name)
            self.assertIn("work in progress. ", text, name)
            self.assertIn(" Next", text, name)

    def test_a_quote_in_a_js_regex_opens_no_string(self):
        js = ('const esc = s => s.replace(/"/g, "&quot;");\n'
              'const D = {"url":"https://x.example.com","text":"what changed"};\nconst r = a / b; // tail\n')
        out = G.strip_js_comments(js)
        self.assertIn("what changed", out)
        self.assertNotIn("tail", out)
        self.assertEqual(G.strip_js_comments('x = /[/"]/; // tail\n'), 'x = /[/"]/;        \n')

    def test_unterminated_js_is_scanned_whole(self):
        js = "var a = 'open\n// what changed"
        self.assertEqual(G.strip_js_comments(js), js)


class GateRuleTest(unittest.TestCase):
    """The grep in core/rules/published-artifact-gate.md covers its own banned list."""

    def test_grep_catches_every_quoted_banned_phrase(self):
        text = (HERE.parents[1] / "rules" / "published-artifact-gate.md").read_text(encoding="utf-8")
        banned = text.split("Banned in rendered output:", 1)[1].split("- Internal names", 1)[0]
        phrases = re.findall(r'"([^"]+)"', banned) + ["draft", "WIP", "audience", "purpose", "methodology",
                                                      "goal of this doc", "diff summary", "TODO", "TBD", "placeholder"]
        self.assertGreater(len(phrases), 15)
        rx = re.compile(re.search(r'grep -niE "([^"]+)"', text).group(1), re.I)
        self.assertEqual([p for p in phrases if not rx.search(f"The page {p} here.")], [])


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(dir=KEEP) if KEEP else tempfile.mkdtemp())
        self.fires = self.tmp / "fires"
        (self.tmp / "brain.config.json").write_text(json.dumps(
            {"brainRoot": ".", "fires": {"dir": str(self.fires)}, "checks": {}}), encoding="utf-8")
        (self.tmp / "checks.json").write_text(json.dumps({"checks": ROWS}), encoding="utf-8")
        self.env = dict(os.environ, HOME=str(self.tmp), USERPROFILE=str(self.tmp), PYTHONIOENCODING="utf-8")
        for v in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG"):
            self.env.pop(v, None)

    def tearDown(self):
        if not KEEP:
            shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, name, text):
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return p

    def gate(self, *args, stdin=None):
        r = subprocess.run([sys.executable, "-I", str(GATE), *args, "--config", str(self.tmp / "brain.config.json")],
                           capture_output=True, text=True, encoding="utf-8", env=self.env, input=stdin)
        return r.returncode, r.stdout + r.stderr

    def fire_lines(self):
        return [json.loads(l) for f in self.fires.glob("*.jsonl") for l in f.read_text("utf-8").splitlines()]

    def test_clean_file_passes(self):
        code, out = self.gate(str(self.put("a.md", "It shipped on Monday.\n")))
        self.assertEqual(code, 0, out)
        self.assertIn("clean", out)

    def test_meta_hit_blocks_and_fires(self):
        code, out = self.gate(str(self.put("a.md", "What changed since the last version.\n")))
        self.assertEqual(code, 1, out)
        fires = self.fire_lines()
        self.assertEqual([(f["mod"], f["check"], f["answer"], f["rule"]) for f in fires],
                         [("artifact-gate", "meta-scan", "block", R)])

    def test_measured_warns_with_its_row(self):
        code, out = self.gate(str(self.put("a.md", SAME)), "--json")
        self.assertEqual(code, 0, out)
        hits = json.loads(out)["results"][0]["hits"]
        self.assertEqual([(h["id"], h["group"], h["answer"]) for h in hits], [("ai-voice", "measured", "warn")])
        self.assertTrue(hits[0]["match"].startswith("SAME_START"))

    def test_config_rule_wins_over_row_rule(self):
        cfg = json.loads((self.tmp / "brain.config.json").read_text("utf-8"))
        cfg["checks"] = {"ai-voice": {"rule": "core/rules/voice.md § Voice", "sameStartRun": 4}}
        (self.tmp / "brain.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        code, out = self.gate(str(self.put("a.md", SAME + "\n" + HEADERS)), "--json")
        hits = json.loads(out)["results"][0]["hits"]
        self.assertEqual({h["rule"] for h in hits}, {"core/rules/voice.md § Voice"})
        self.assertTrue(all(h["match"].startswith("INLINE_HEADER") for h in hits), hits)

    def test_no_measured_row_at_place_is_named(self):
        code, out = self.gate(str(self.put("a.md", SAME)), "--place", "send")
        self.assertEqual(code, 0, out)
        self.assertIn("measured check not run", out)

    def test_measure_stdin_runs_only_measured(self):
        code, out = self.gate("--measure-stdin", "--json", stdin="What changed. " + SAME)
        hits = json.loads(out)["results"][0]["hits"]
        self.assertEqual(code, 0, out)
        self.assertEqual([h["id"] for h in hits], ["ai-voice"])

    def test_unreadable_file_is_not_cleared(self):
        code, out = self.gate(str(self.tmp / "missing.md"))
        self.assertEqual(code, 2, out)
        self.assertIn("not cleared", out)

    def test_a_file_with_no_readable_text_is_not_cleared(self):
        (self.tmp / "old.doc").write_bytes(b"\xd0\xcf\x11\xe0\x00\x00\x01what")
        with zipfile.ZipFile(self.tmp / "pics.docx", "w") as z:
            z.writestr("word/document.xml", "<w:p><w:drawing/></w:p>")
        for name in ("old.doc", "pics.docx"):
            code, out = self.gate(str(self.tmp / name))
            self.assertEqual(code, 2, out)
            self.assertIn("not cleared", out)
        from unittest import mock
        with mock.patch.object(G.shutil, "which", return_value="pdftotext"), \
                mock.patch.object(G.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="\f")):
            with self.assertRaises(G.Unreadable):
                G.extract(self.tmp / "scan.pdf")
        (self.tmp / "u16.md").write_bytes("What changed since then.\n".encode("utf-16"))
        self.assertEqual(self.gate(str(self.tmp / "u16.md"))[0], 1)

    def test_copy_in_a_template_literal_is_scanned(self):
        rows = [dict(ROWS[0], scope="prose")]
        (self.tmp / "checks.json").write_text(json.dumps({"checks": rows}), encoding="utf-8")
        for name, text in (("t.js", "const c=`what changed`;\n"), ("t.html", "<script>const c=`what changed`;</script>")):
            code, out = self.gate(str(self.put(name, text)))
            self.assertEqual(code, 1, name + out)

    def test_a_config_with_a_byte_order_mark_is_read(self):
        cfg = self.tmp / "brain.config.json"
        cfg.write_bytes(b"\xef\xbb\xbf" + cfg.read_bytes())
        code, out = self.gate(str(self.put("a.md", "It shipped on Monday.\n")))
        self.assertEqual(code, 0, out)

    def test_docx_text_is_scanned(self):
        p = self.tmp / "a.docx"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("word/document.xml", "<w:t>What changed</w:t><w:t>this week</w:t>")
        code, out = self.gate(str(p))
        self.assertEqual(code, 1, out)

    def test_js_data_scanned_not_measured(self):
        code, out = self.gate(str(self.put("data.js", 'var rows = ["what changed"]; // fine\n')))
        self.assertEqual(code, 1, out)
        self.assertIn("not measured", out)

    def test_usage(self):
        self.assertEqual(self.gate()[0], 2)

    def test_empty_library_is_not_cleared(self):
        (self.tmp / "checks.json").write_text(json.dumps({"checks": []}), encoding="utf-8")
        code, out = self.gate(str(self.put("a.md", "TODO: (draft v2) Hope this helps!\n")))
        self.assertEqual(code, 1, out)
        self.assertIn("check library is empty", out)

    def test_fires_default_inside_the_brain(self):
        cfg = json.loads((self.tmp / "brain.config.json").read_text("utf-8"))
        del cfg["fires"]
        (self.tmp / "brain.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        code, out = self.gate(str(self.put("a.md", "What changed since the last version.\n")))
        self.assertEqual(code, 1, out)
        self.assertEqual(len(list((self.tmp / ".pm-brain" / "mod-fires").glob("*.jsonl"))), 1)
        self.assertFalse((self.tmp / ".claude").exists())


if __name__ == "__main__":
    unittest.main()
