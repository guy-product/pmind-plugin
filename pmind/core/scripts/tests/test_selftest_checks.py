"""Tests for core/scripts/selftest_checks.py (leaks, config, rules and the plugin test skip). Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import io, json, os, re, shutil, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _fixture import IN_ENGINE, rmtree  # noqa: E402  also clears the user's git settings
sys.path[:0] = [str(HERE.parent), str(HERE)]

import selftest_checks as sc  # noqa: E402
from test_job_prompts import git_bash  # noqa: E402

TERM = "Quillbrook"   # a made-up leak term

COMPANY = """# Company config

## Company

- Name: Test Co
- Product, one line: a test product

## Write gates

- Needs a yes before any write: {ask}
- Never write at all: {never}
"""

PERSONAL = "# Personal config\n\n## Owner\n\n- Name: Pat\n- Role: product lead\n"


def subprocess_out(cmd, data):
    return subprocess.run(cmd, input=data, capture_output=True, text=True, check=True).stdout.strip()


def scan_hits(matcher, lines):
    """{line number: [terms]} as the scan finds them: through scan_text, the scan's own entry point,
    so the prefilter in front of the matcher is tested on every probe line too."""
    found = {}
    for n, kind, t in sc.scan_text("\n".join(lines), matcher):
        if kind == "term" and t not in found.get(n, []):
            found.setdefault(n, []).append(t)
    return found


def share_names(paths, terms):
    """{path: [terms]} for file names, through the --share command on a brain holding these files."""
    root = Path(tempfile.mkdtemp())
    try:
        (root / "local").mkdir()
        (root / "local/leak-terms.txt").write_text("\n".join(terms) + "\n", encoding="utf-8")
        for rel in paths:
            f = root / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("plain\n", encoding="utf-8")
        code, out = run("leaks", "--root", str(root), "--share")
        found = {}
        for m in re.finditer(r"^  (\S+): file name: term '([^']+)'$", out, re.M):
            found.setdefault(m.group(1), []).append(m.group(2))
        return found
    finally:
        rmtree(root, ignore_errors=True)


def run(*argv: str) -> tuple[int, str]:
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            code = sc.main(list(argv))
    finally:
        sc.SHARE = False
        sc.OWNED = False
        sc.ENGINE = False
        sc.ENGINE_OWNED = False
        sc.TERMS.clear()
        sc.ALLOW.clear()
        sc.ALSO.clear()
        sc.HITS_FILE = None
    return code, out.getvalue()


class LeaksTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "company").mkdir()
        (self.root / "local").mkdir()
        (self.root / "local" / "leak-terms.txt").write_text(f"# terms\n{TERM}\n", encoding="utf-8")

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)

    def put(self, rel: str, text: str):
        p = self.root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def test_cyrillic_and_greek_terms_are_found_in_the_text_as_read(self):
        # normal_text folds look-alike letters to Latin (a Cyrillic letter inside "Max"): the terms fold with it
        for term, lines in (("name:\u0421\u0435\u0440\u0433\u0435\u0439", ["\u0421\u0435\u0440\u0433\u0435\u0439 said", "\u0421\u0415\u0420\u0413\u0415\u0419 SAID"]),
                            ("\u041e\u043b\u0435\u0433", ["\u041e\u043b\u0435\u0433", "\u043e\u043b\u0435\u0433", "\u041e\u041b\u0415\u0413"]),
                            ("\u0438\u0432\u0430\u043d \u043f\u0435\u0442\u0440\u043e\u0432", ["\u0418\u0432\u0430\u043d \u041f\u0435\u0442\u0440\u043e\u0432", "\u0418\u0412\u0410\u041d \u041f\u0415\u0422\u0420\u041e\u0412"]),
                            ("name:\u0391\u03bb\u03ad\u03be\u03b7\u03c2", ["\u0391\u03bb\u03ad\u03be\u03b7\u03c2 called"]),
                            ("re:\u0421\u0431\u0435\u0440", ["\u0421\u0431\u0435\u0440"])):
            m = sc.TermMatcher(["name:Zed", term])
            for line in lines:
                self.assertEqual(scan_hits(m, [sc.normal_text(line)]), {1: [term]}, line)
            self.assertEqual(scan_hits(m, [sc.normal_text("\u0441\u043b\u043e\u0432\u043e, plain text")]), {})
        self.assertEqual(scan_hits(sc.TermMatcher(["name:Max"]), [sc.normal_text("M\u0430x said")]), {1: ["name:Max"]})

    def test_a_name_in_a_script_with_no_letter_case_is_found(self):
        dana = "\u05d3\u05e0\u05d4"
        m = sc.TermMatcher([f"name:{dana}", "name:Dana"])
        self.assertEqual(scan_hits(m, [f"Sync with {dana} about pricing", f"{dana}, call", f"x{dana}\u05d9"]),
                         {1: [f"name:{dana}"], 2: [f"name:{dana}"]})
        wei = "\u738b\u4f1f"
        self.assertEqual(scan_hits(sc.TermMatcher([f"name:{wei}"]), [f"\u548c{wei}\u8ba8\u8bba", "\u738b\u5927"]), {1: [f"name:{wei}"]})

    def test_clean_brain_passes(self):
        self.put("core/rules/a.md", "nothing here\n")
        self.assertEqual(run("leaks", "--root", str(self.root))[0], sc.PASS)

    def test_owner_folder_hit_warns_daily_and_fails_with_share(self):
        self.put("company/notes.md", f"call with {TERM} today\n")
        code, out = run("leaks", "--root", str(self.root))
        self.assertEqual(code, sc.WARN)
        self.assertIn("warn: company/notes.md:1", out)
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL)
        self.assertIn("company/notes.md:1", out)
        self.assertNotIn("warn: company/notes.md", out)

    def test_set_up_brain_leaves_engine_files_to_engleaks_daily(self):
        # A colleague with a common name ("Sam") must not fail the daily run on pmind's own sample text.
        self.put("personal/PERSONAL.md", "## Owner\n\n- Name: Jordan\n")
        self.put("core/mods/gate/hooks/paths.ts", f"// a 1:1 with {TERM}\n")
        code, out = run("leaks", "--root", str(self.root))
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("files that ship with pmind", out)
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("core/mods/gate/hooks/paths.ts:1", out)

    def test_multi_word_term_across_any_gap(self):
        # stranger-5 Should fix 3: a wrapped line, a no-break space, a tab, two spaces or a hyphen
        m = sc.TermMatcher(["Quayside Grocers", "case:Acme Co", "name:Mary Jane"])
        for text, line in (("we met\nQuayside\nGrocers today", 2), ("Quayside\u00a0Grocers", 1),
                           ("Quayside\tGrocers", 1), ("Quayside  Grocers", 1), ("x Quayside-Grocers", 1),
                           ("QUAYSIDE\r\n  grocers", 1), ("Acme\nCo", 1), ("ask Mary\nJane", 1)):
            lines = text.splitlines()
            self.assertEqual(sorted(scan_hits(m, lines)), [line], repr(text))
        self.assertEqual(scan_hits(m, ["Quayside", "", "Grocers"]), {1: ["Quayside Grocers"]})
        self.assertEqual(scan_hits(m, ["Quaysides Grocers", "acme co", "Quayside Grocersx"]), {})
        self.put("source/calls/call.vtt", "WEBVTT\n\n00:01.000 --> 00:04.000\nwe renew with Quayside\nGrocers next week\n")
        self.put("local/leak-terms.txt", "Quayside Grocers\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("source/calls/call.vtt:4: term 'Quayside Grocers'", out)

    def test_multi_word_term_joined_or_encoded(self):
        # stranger-6 Should fix 2: permalinks, slugs, CamelCase, URL and HTML encodings
        m = sc.TermMatcher(["Lantern Parcel", "Harbor Lights Grocers"])
        hit = ["https://lanternparcel.slack.com/archives/C01", "linear.app/lanternparcel/issue/LP-1",
               "slug = 'lantern_parcel'", "LanternParcel", "q=Harbor%20Lights%20Grocers", "q=Harbor+Lights+Grocers",
               "Harbor&nbsp;Lights&nbsp;Grocers", "harbor_lights_grocers\t1", "Harbor­Lights Grocers",
               "Harbor‑Lights​Grocers", '"Harbor Lights\\nGrocers"', "Harbor=20Lights=20Grocers",
               "#lantern-parcel-eng", "lantern_parcel_2026"]
        for line in hit:
            self.assertTrue(scan_hits(m, [line]), line)
        self.assertEqual(scan_hits(m, ["> We met Harbor Lights", "> Grocers today"]), {1: ["Harbor Lights Grocers"]})
        miss = ["a lantern; parcel post", "lanterns parcel", "lantern parcels", "Harbor Lights", "xlanternparcel",
                "lanternparcelx", "harbor lights; grocers", "lanternparcels"]
        self.assertEqual(scan_hits(m, miss), {})

    def test_domain_stem_counts_as_a_word_and_at_a_host_label_start(self):
        # stranger-7 Blocker 3, stranger-8 Should fix 5
        m = sc.TermMatcher(["copperkettle.io"])
        hit = ["https://copperkettle.slack.com/archives/C01/p17", "https://www.notion.so/copperkettle/Roadmap-abc",
               "https://copperkettle.atlassian.net/wiki/spaces/RTE", "copperkettle.sharepoint.com/sites/Sales",
               "linear.app/copperkettle/issue/LP-1", "https://copperkettle.io/team", "see copperkettle.io",
               "Slack workspace: copperkettle", "Copperkettle is our brand", "#copperkettle-eng",
               "https://copperkettlehq.slack.com/x", "https://copperkettle-eng.slack.com/x",
               "s3://copperkettle-prod/exports/a.csv", "Join #copperkettleteam"]
        for line in hit:
            self.assertTrue(scan_hits(m, [line]), line)
        self.assertEqual(scan_hits(m, ["copperkettles", "the copper kettle"]), {})
        self.assertEqual(share_names(["notes/copperkettle-offsite.md"], ["copperkettle.io"]),
                         {"notes/copperkettle-offsite.md": ["copperkettle.io"]})
        # a common-word stem counts as the word too: the owner writes re:monday\.com for the domain only
        self.assertTrue(scan_hits(sc.TermMatcher(["monday.com"]), ["see you monday"]))
        self.assertEqual(scan_hits(sc.TermMatcher([r"re:monday\.com"]), ["see you monday"]), {})

    def test_joined_name_then_a_capital_and_more_gaps(self):
        # stranger-7 Nits 1 and 2
        m = sc.TermMatcher(["Bright Orchard Foods", "Nimbus Ledger"])
        for line in ("BrightOrchardFoodsClient", "NimbusLedgerAccount = 1", "Bright&#xa0;Orchard Foods",
                     "Bright%C2%A0Orchard%C2%A0Foods", "Bright.Orchard.Foods", "Bright/Orchard/Foods"):
            self.assertTrue(scan_hits(m, [line]), line)
        self.assertEqual(scan_hits(m, ["nimbusledgers", "NimbusLedgerx", "brightorchardfoodsclient"]), {})

    def test_look_alike_and_full_width_letters(self):
        # stranger-7 Nit 8
        m = sc.TermMatcher(["name:Max"])
        for line in ("Mаx said", "Ｍａｘ said"):
            self.assertTrue(scan_hits(m, [sc.normal_text(line)]), line)

    def test_an_accept_binds_one_exact_hit(self):
        # stranger-11 Blocker and Nit 3: an accept never covers a line the owner has not seen
        self.put("local/leak-terms.txt", "name:August\nBright Orchard Foods\n")
        self.put("knowledge/a.md", "- The kiosk pilot started in August at two sites.\n| Max length | Bright Orchard Foods |\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        written = (self.root / "local/leak-hits.txt").read_text(encoding="utf-8").splitlines()
        date = "knowledge/a.md :: name:August :: - The kiosk pilot started in August at two sites."
        self.assertIn(date, written)
        self.assertIn("knowledge/a.md :: Bright Orchard Foods :: | Max length | Bright Orchard Foods |", written)
        # the owner moves the date line; the customer stays a hit
        self.put("local/leak-ok.txt", date + "\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertIn("accepted: 1 hits", out)
        self.assertNotIn("knowledge/a.md:1:", out)
        self.assertIn("knowledge/a.md:2: term 'Bright Orchard Foods'", out)
        # new lines with the same words, a moved line and the old forms are never accepted
        self.put("knowledge/a.md", "- Loop in August on the no-show cohort cut before Thursday.\n"
                                   "- Kiosk copy approved by August on Thursday.\n"
                                   "- The kiosk pilot started in August at two sites.\n")
        self.put("local/leak-ok.txt", date + "\nin August\nknowledge/a.md:1\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertIn("knowledge/a.md:1: term 'name:August'", out)
        self.assertIn("knowledge/a.md:2: term 'name:August'", out)
        self.assertNotIn("knowledge/a.md:3:", out, "the same line text, moved, stays accepted")
        self.assertIn("2 lines in local/leak-ok.txt are in the old form", out)
        # whitespace runs do not matter; "*" takes any file
        self.put("local/leak-ok.txt", "* :: name:August ::   - Loop in August on the   no-show cohort cut before Thursday.\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertNotIn("knowledge/a.md:1:", out)

    def test_text_is_read_composed_and_unescaped(self):
        m = sc.TermMatcher(["name:Renée"])
        self.assertTrue(scan_hits(m, [sc.normal_text("Renée owns it")]))
        self.assertTrue(scan_hits(m, [sc.normal_text('{"owner": "Ren\\u00e9e"}')]))
        self.assertEqual(sc.normal_text('a\\u000ab \\u2028'), 'a\\u000ab \\u2028', "an escape never adds a line")

    def test_encoded_email_bodies_are_named(self):
        self.put("source/adhoc/mail.eml", "From: a@example.com\nContent-Transfer-Encoding: base64\n\nUXVpbGxicm9vaw==\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.WARN, out)
        self.assertIn("base64 or quoted-printable", out)
        self.assertIn("source/adhoc/mail.eml", out)

    def test_share_fails_while_a_tracked_term_list_holds_a_term(self):
        # stranger-5 Blocker 1: the term list ships with the copy, every name in one file
        self.put("core/rules/a.md", "nothing here\n")
        for rel in ("company/leak-terms.txt", "personal/leak-terms.txt", "person/leak-terms.txt"):
            self.put(rel, "# terms\nZorvane\n")
            code, out = run("leaks", "--root", str(self.root), "--share")
            self.assertEqual(code, sc.FAIL, out)
            self.assertIn(f"{rel} holds 1 terms", out)
            self.assertIn("blank it before the copy leaves; keep your list in local/leak-terms.txt", out)
            self.assertEqual(run("leaks", "--root", str(self.root))[0], sc.PASS, "the daily run reads the list")
            self.put(rel, "# terms, blank: the list is in local/leak-terms.txt\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("1 terms, 0 hits", out)

    def test_local_list_alone_still_finds_the_names(self):
        self.put("company/leak-terms.txt", "# blank\n")
        self.put("knowledge/x.md", f"call with {TERM}\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn(f"knowledge/x.md:1: term '{TERM}'", out)
        self.assertNotIn("local/leak-terms.txt:", out, "the list itself is never a hit")

    def test_content_folders_skipped_daily_scanned_with_share(self):
        self.put("core/rules/a.md", "nothing here\n")
        self.put("source/calls/2026-01-02.md", f"verbatim: {TERM} said so\n")
        self.put("knowledge/x.md", "mail sam" + "@" + "acme-corp.io\n")
        code, out = run("leaks", "--root", str(self.root))
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("not scanned in the daily run", out)
        self.assertIn("source/ 1", out)
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn(f"source/calls/2026-01-02.md:1: term '{TERM}'", out)
        self.assertIn("knowledge/x.md:1: email", out)
        self.assertNotIn("not scanned", out)

    def test_share_reads_every_text_file_whatever_its_name(self):
        # data-pull writes its raw output as .tsv; exports and transcripts come as .jsonl, .vtt, .log
        # or no suffix at all. Every file that decodes as text is read, whatever it is called.
        mail = "owner" + "@" + "quillbrook-bikes.io"
        self.put("knowledge/data/2026-12-04-bookings/04-accounts.tsv", f"account\temail\n{TERM}\t{mail}\n")
        self.put("source/chat/export.jsonl", f'{{"user": "{TERM}"}}\n')
        self.put("source/calls/call.vtt", f"WEBVTT\n\n00:00.000 --> 00:01.000\n{TERM}: hello\n")
        self.put("notes/run.log", f"pulled for {TERM}\n")
        self.put("knowledge/data/README", f"{TERM}\n")
        (self.root / "knowledge" / "data" / "excel.csv").write_bytes(f"caf\xe9,{TERM}\n".encode("cp1252"))
        (self.root / "knowledge" / "data" / "unicode.txt").write_bytes(f"{TERM}\n".encode("utf-16"))
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        for rel in ("knowledge/data/2026-12-04-bookings/04-accounts.tsv", "source/chat/export.jsonl",
                    "source/calls/call.vtt", "notes/run.log", "knowledge/data/README", "knowledge/data/excel.csv",
                    "knowledge/data/unicode.txt"):
            self.assertIn(f"{rel}:", out, rel)
        self.assertIn("knowledge/data/2026-12-04-bookings/04-accounts.tsv:2: term", out)
        self.assertIn("knowledge/data/2026-12-04-bookings/04-accounts.tsv:2: email", out)

    def test_share_names_the_files_it_cannot_read(self):
        # A .docx or .pdf holds text the scan cannot read, and a binary file of no known kind may too:
        # never passed over in silence. Images and fonts are never read and never named.
        (self.root / "source").mkdir()
        (self.root / "source" / "contract.docx").write_bytes(b"PK\x03\x04" + TERM.encode())
        (self.root / "source" / "dump.dat").write_bytes(b"\x00\x01" + TERM.encode())
        (self.root / "source" / "logo.png").write_bytes(b"\x89PNG\x00" + TERM.encode())
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.WARN, out)
        self.assertIn("source/contract.docx", out)
        self.assertIn("source/dump.dat", out)
        self.assertIn("not read, 1 images", out, "a screenshot can show a name: named, never read")
        self.assertIn("source/logo.png", out)

    def test_share_scans_big_files_and_skips_binary(self):
        self.put("source/big.txt", ("filler line\n" * 500_000) + f"end {TERM}\n")   # over 5 MB
        (self.root / "source" / "blob.md").write_bytes(b"\xff\xfe" + TERM.encode())   # not UTF-8
        self.put("core/rules/big.md", ("filler line\n" * 500_000))
        code, out = run("leaks", "--root", str(self.root))
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("1 text files over 5 MB", out)
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("source/big.txt:500001", out)
        self.assertNotIn("blob.md", out, "a file that is not UTF-8 is binary, not text")

    def test_personal_layer_terms_are_read(self):
        self.put("personal/leak-terms.txt", "Zorvane\n")
        self.put("core/rules/a.md", "Zorvane\n")
        code, out = run("leaks", "--root", str(self.root))
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("term 'Zorvane'", out)
        self.assertNotIn("personal/leak-terms.txt", out, "the term list itself is skipped")

    def test_engine_file_hit_fails_daily(self):
        self.put("core/rules/a.md", f"see {TERM}\n")
        self.assertEqual(run("leaks", "--root", str(self.root))[0], sc.FAIL)

    def test_answers_example_is_skipped(self):
        self.put("core/installer/answers.example.json", f'{{"company.name": "{TERM}"}}\n')
        self.assertEqual(run("leaks", "--root", str(self.root))[0], sc.PASS)
        self.assertEqual(run("leaks", "--root", str(self.root), "--share")[0], sc.PASS)
        self.put("core/installer/questions.json", f'{{"hint": "{TERM}"}}\n')
        self.assertEqual(run("leaks", "--root", str(self.root))[0], sc.FAIL, "only the sample answers file is skipped")

    def test_owned_brain_hit_warns_and_fails_with_share(self):
        self.put("core/rules/a.md", f"see {TERM}\n")
        self.put("person/leak-terms.txt", "Zorvane\n")
        self.put("core/mods/x.ts", "// Zorvane\n")
        code, out = run("leaks", "--owned", "--root", str(self.root))
        self.assertEqual(code, sc.WARN, out)
        self.assertIn("warn: core/mods/x.ts:1: term 'Zorvane'", out, "person/leak-terms.txt is read too")
        self.assertEqual(run("leaks", "--owned", "--root", str(self.root), "--share")[0], sc.FAIL)


    def test_manifest_owner_owned_files_warn(self):
        # brain.config.json is the owner's (core/installer/manifest.json owner_owned), not engine text.
        self.put("core/installer/manifest.json", json.dumps({"exclude": ["core/mods/", "examples/", "CONTRIBUTING.md", "brain.config.json", "local/"],
                         "owner_owned": ["company/", "brain.config.json", "local/", "core/skills/stress/runs.md"]}))
        self.put("brain.config.json", f'{{"people": ["{TERM}"]}}\n')
        code, out = run("leaks", "--root", str(self.root))
        self.assertEqual(code, sc.WARN, out)
        self.assertIn("warn: brain.config.json:1", out)


class CommonNamesTest(unittest.TestCase):
    """Colleagues with ordinary first names (Max, Sam, Will, Mark, Grace, Rose) must not fail the
    leak scan on pmind's own code ("Math.max", "--max-depth") or text it ships unchanged."""

    NAMES = ["Max", "Sam", "Lee", "Morgan", "Will", "Mark", "Grace", "Rose"]

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)

    def put(self, rel: str, text: str):
        p = self.root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def git(self, *args: str):
        import subprocess
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                        *args], check=True, capture_output=True)

    def out(self, *args: str) -> str:
        import subprocess
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                               *args], check=True, capture_output=True, text=True).stdout.strip()

    def test_case_term_matches_the_name_not_the_word(self):
        m = sc.TermMatcher([f"case:{n}" for n in self.NAMES])
        code = ["const w = Math.max(a, b);", "git log --max-depth 2", "you will see the mark",
                "a rose by any name", "grace period", "sample size", "MAX_ROWS = 5"]
        self.assertEqual(scan_hits(m, code), {})
        self.assertEqual(scan_hits(m, ["Ask Max first", "1:1 with Grace", "Max's review"]),
                         {1: ["case:Max"], 2: ["case:Grace"], 3: ["case:Max"]})

    # Lines that hold a common first name as code, a word or an acronym: no hit in any file.
    NOT_A_NAME = [
        "const w = Math.max(a, b);", "git log --max-depth 2", "you will see the mark",
        "a rose by any name", "grace period", "MAX_ROWS = 5", "max_len = 3", "will_retry()",
        "mark_done(x)", "$max", "see mark.md and rose.png", "@maxwell", "Number.MAX",
        "will.", "mail: x@max", "SELECT shop_id, bill_id, max(created_at) AS max_ts FROM bills",
        "max_id", "bill.total", "mark.done()", "self.assertFalse(mark.exists())", "obj.max_x",
        "limits.max.rate", "max-width: 10px", "class=max-w-lg", "max: 5", "will_be", "chase_up",
        # stranger-5 Should fix 1: upper-case SQL and formulas, market-size acronyms, dot attributes
        "SELECT MAX(created_at) FROM loads", "=MAX(A1:A9)", "const MAX = 10", "TAM $2B, SAM $400M, SOM $40M",
        "Our SAM is the mid-market carrier segment", "bill.paid = True", "SELECT bill.carrier FROM bills bill",
        "mark.style", "grace.period", "rose.color", "@mark.skip", "@pytest.mark.parametrize",
        "x = SUM(a) + MAX (b)", "max_x = 3", "lee_z", "sam_y", "max.r", "lee: deal closed",
    ]
    TERMS = [f"name:{n}" for n in NAMES] + ["name:alex.k", "name:Bill"]

    def test_name_as_written_hits_in_every_file_code_never(self):
        m = sc.TermMatcher(self.TERMS)
        self.assertEqual(scan_hits(m, self.NOT_A_NAME), {})
        names = ["@max can you look", "@Grace thanks", "Max asked", "@alex.k", "ALEX.K here", "Ask Will",
                 "MARK: pricing approved", "BILL: pricing approved", "<@rose>", "[[Grace]]", "Max's notes",
                 "Morgan said", "@lee", "ping @sam.", "cc @max.k"]
        hits = scan_hits(m, names)
        self.assertEqual(sorted(hits), list(range(1, len(names) + 1)), hits)
        self.assertEqual(hits[1], ["name:Max"])

    def test_a_month_named_colleague_counts_in_every_date(self):
        # stranger-10: every date-shape rule leaked a person; only a date-column cell skips
        m = sc.TermMatcher(["name:May", "name:June", "name:April", "name:Jan"])
        lines = ["May 1:1 moved to Thursday.", "June 1:1: pricing, hiring.", "Notes from the June 1:1.",
                 "# 1:1 May, 2026-09-08", "# Sync with June, 2026-10-01", "# Design review with April, 2026-11-12",
                 "Met with May 2026-11-03 about the drilldown.", "June, 2026-12-01: pricing one-pager sent",
                 "- Ping June 2 days before the renewal call.", "- Ask April 3 questions about the cohort cut.",
                 "Give May 2 weeks to finish the mockups.", "June 3 PRs merged today.", "Step 2 May reviews the copy.",
                 "In 2027 June takes over pricing.", "We ship in June 2026.", "The review moved to May 12.",
                 "12 June", "the 3rd of May", "May '26", "Q2 retro notes from Jan 12", "Roadmap: April, May, June"]
        self.assertEqual(sorted(scan_hits(m, lines)), list(range(1, len(lines) + 1)), scan_hits(m, lines))
        names = share_names(["knowledge/org/meetings/1on1-may-2026-11-03.md", "notes/2026-05-may-planning.md",
                             "notes/may-2026.md", "notes/12-may-offsite.md"], ["name:May"])
        self.assertEqual(len(names), 4, names)

    def test_a_person_slug_in_a_link_counts_as_in_a_file_name(self):
        # stranger-9 Should fix, stranger-10 Blocker 1 and Nit 2: each line alone, through scan_text
        m = sc.TermMatcher(["name:Will Hart", "name:Will", "name:May", "name:June", "name:Grace"])
        alone = ["[drafts/2026-11-04-prep-will-hart.md](drafts/2026-11-04-prep-will-hart.md)",
                 "- Prep: drafts/2026-11-18-prep-may-okafor.md", "See knowledge/org/stakeholders/june-ashby.md",
                 "[1:1](../knowledge/org/meetings/2026-11-03-1on1-grace.md)",
                 "- Source: source/meetings/2026-11-03-1on1-may.md", "- [notes](2026-11-03-1on1-may.md)",
                 "- Prep for tomorrow: drafts/2026-09-07-prep-may-fenwick.md"]
        for line in alone:
            self.assertTrue(scan_hits(m, [line]), line)
        self.assertEqual(scan_hits(m, ["see willow/notes.md", "[x](mayfair.md)"]), {})

    def test_the_prefilter_never_drops_a_hit(self):
        # stranger-10 Blocker 1, the class: maybe() is at least as wide as file_hits on every probe line
        terms = ["name:May", "name:June", "name:Will", "name:Max", "name:Grace", "name:Will Hart", "name:alex.k",
                 "Bright Orchard Foods", "copperkettle.io", "case:Acme", r"re:acme\.(io|com)", "Nimbus Ledger"]
        probes = [l for l in re.findall(r'"([^"\\]{3,120})"', open(__file__, encoding="utf-8").read())]
        for chat in (False, True):
            m = sc.TermMatcher(terms, chat=chat)
            for line in probes:
                if m.file_hits([line]):
                    self.assertTrue(m.maybe(line), line)
                # the one combined path regex is as wide as the names' own path regexes
                if sc.path_terms(line, line, m.path_rxs):
                    self.assertTrue(m.path_any.search(line), line)

    def test_a_slug_counts_in_every_path_like_form(self):
        # stranger-11 Nit 2: a slug part next to a date or a 1on1/prep/sync word, wherever it stands
        m = sc.TermMatcher(["name:Jun", "name:May"])
        yes = ["[n1]: 2026-09-08-1on1-jun.md", '<a href="2026-09-08-prep-jun-takahashi.md">notes</a>',
               "See 2026-09-08-1on1-jun.md for the notes.", "| 2026-09-08-1on1-jun.md | done |",
               "Open `2026-09-08-1on1-jun.md` first.", "[[2026-09-08-1on1-jun]]", "[notes](<my notes/1on1 jun.md>)",
               "Moved to meetings/2026-09-08-1on1-jun", "sync_jun_2026-09-08 is the folder", "prep-may notes"]
        for line in yes:
            self.assertTrue(scan_hits(m, [line]), line)
            self.assertTrue(m.maybe(line), line)
        no = ["Junior-level hire 2026-09-08", "2026-09-08-prep-junction.md", "Ship by 2026-09-08 with the team."]
        for line in no:
            self.assertFalse(scan_hits(sc.TermMatcher(["name:Jun"]), [line]), line)

    def test_month_in_a_table_counts_unless_its_column_is_a_date(self):
        m = sc.TermMatcher(["name:May", "name:June"])
        people = ["| Name | Role | Reader of |", "|---|---|---|", "| May | design lead | handovers |",
                  "| June | sales lead | deals |", "", "| Team | Lead |", "|---|---|", "| Design | May |",
                  "", "| Month | Owner |", "|---|---|", "| May | June |", "| June: May runs it | 3 |",
                  "", "| Week | Notes |", "|---|---|", "| May 4 | x |"]
        self.assertEqual(sorted(scan_hits(m, people)), [3, 4, 8, 12, 13, 17])
        dates = ["| Month | Signups | Churn |", "| --- | ---: | ---: |", "| May | 10 | 7 |", "| June 2026 | 12 | 5 |",
                 "", "| Item | Due |", "|---|---|", "| Launch | June |", "| Review | May 12 |",
                 "", "| Quarter | Period |", "|---|---|", "| Q2 | May-June |"]
        self.assertEqual(scan_hits(m, dates), {})

    def test_names_count_in_any_path_as_a_slug_part(self):
        # stranger-8 Should fix 3: pmind names 1:1 prep files for the person; through --share
        yes = {"drafts/2026-12-05-prep-will-hart.md": "name:Will", "drafts/2026-12-05-prep-grace.md": "name:Grace",
               "knowledge/org/meetings/2026-12-01-1on1-grace.md": "name:Grace",
               "knowledge/org/meetings/2026-12-01-sync-with-mark.md": "name:Mark",
               "drafts/2026-12-04-what-we-will-ship.md": "name:Will", "knowledge/product/may-release.md": "name:May",
               "knowledge/org/stakeholders/may-cohen.md": "name:May",
               "knowledge/accounts/bright-orchard-foods/README.md": "Bright Orchard Foods"}
        names = share_names(list(yes) + ["drafts/willow.md", "notes/marketing.md"],
                            ["name:Will", "name:May", "name:Grace", "name:Mark", "Bright Orchard Foods"])
        for path, term in yes.items():
            got = names.get(path) or names.get(path.rsplit("/", 1)[0] + "/") or []
            self.assertTrue(term in got or any(term in v for k, v in names.items() if path.startswith(k)), (path, names))
        self.assertNotIn("drafts/willow.md", names)
        self.assertNotIn("notes/marketing.md", names)

    def test_all_caps_counts_everywhere_an_acronym_only_as_a_label(self):
        # stranger-8: an ambiguous hit counts; MAX, SAM and TAM are certainly acronyms
        m = sc.TermMatcher(["name:May", "name:Will", "name:Bill", "name:Max", "name:Sam"])
        self.assertEqual(sorted(scan_hits(m, ["The client MAY retry", "WILL NOT SHIP", "BILL THE CUSTOMER",
                                             "BILL: pricing approved", "WILL : ok"])), [1, 2, 3, 4, 5])
        self.assertEqual(scan_hits(m, ["SELECT MAX(x)", "SAM $400M", "const MAX = 10"]), {})
        self.assertEqual(sorted(scan_hits(m, ["MAX: 5", "SAM: ok"])), [1, 2])

    def test_markdown_speaker_labels_in_chat_files(self):
        chat = sc.TermMatcher(["name:Lee", "name:Sam", "name:Pat"], chat=True)
        lines = ["> [09:07] lee: ok", "**sam**: sounds good", "_pat_: ack"]
        self.assertEqual(sorted(scan_hits(chat, lines)), [1, 2, 3])

    def test_handle_forms_hit_only_in_chat_and_transcript_files(self):
        handles = ["ping max.r", "cc grace.h", "from sam_k", "mark.rodriguez joined", '"max.rodriguez"',
                   "[09:06] sam-k: QA passed", "[09:07] lee: deal closed", "lee: deal closed",
                   "09:07 lee: deal closed", "03/12/2026, 09:07 - lee: deal closed", '"display_name": "max"',
                   "<v sam>hello</v>", "max_rodriguez", "sam_kim", "max_x", "max-z", "lee_z", "sam_y"]
        plain = sc.TermMatcher(self.TERMS)
        chat = sc.TermMatcher(self.TERMS, chat=True)
        self.assertEqual(scan_hits(plain, handles), {})
        hits = scan_hits(chat, handles)
        self.assertEqual(sorted(hits), list(range(1, len(handles) + 1)), hits)
        # in a chat file code still never hits
        self.assertEqual(scan_hits(chat, ["mark.done()", "Math.max(a)", "--max-depth", "$max", "SELECT MAX(x)",
                                         "TAM, SAM, SOM"]), {})

    def test_chat_files_are_the_folders_skills_write_chat_and_meetings_to(self):
        for rel in ("source/chat/a.md", "source/meetings/2026-12-01.md", "source/calls/c.md",
                    "source/interviews/i.txt", "notes/transcripts/t.md", "x/call.vtt", "x/call.SRT"):
            self.assertTrue(sc.is_chat_file(rel), rel)
        for rel in ("knowledge/data/q.sql", "knowledge/product/a.md", "source/docs/a.md", "drafts/transcripts.md"):
            self.assertFalse(sc.is_chat_file(rel), rel)

    def test_share_handle_in_a_chat_file_hits_the_same_line_elsewhere_does_not(self):
        self.put("local/leak-terms.txt", "name:Max\nname:Bill\n")
        self.put("source/chat/t.md", "max.r: ship it\nbill.carrier\n")
        self.put("knowledge/data/q.sql", "SELECT bill.carrier, MAX(x) FROM bills bill\nmax.r\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("source/chat/t.md:1: term 'name:Max'", out)
        self.assertIn("source/chat/t.md:2: term 'name:Bill'", out)
        self.assertNotIn("q.sql", out)

    def test_name_keeps_inner_capitals_any_case_after_the_first_letter(self):
        # Setup capitalizes a name typed in lower case: "mckenzie" is name:Mckenzie, which must still
        # find McKenzie, as "mary-jane" finds Mary-Jane and "o'brien" finds O'Brien.
        m = sc.TermMatcher(["name:Mckenzie", "name:Mary-jane", "name:O'brien"])
        hits = scan_hits(m, ["Ask McKenzie", "Mary-Jane said", "O'Brien agreed", "mckenzie street", "Number.MCKENZIE"])
        self.assertEqual(sorted(hits), [1, 2, 3], hits)

    def test_share_counts_a_chat_file_full_of_handles(self):
        self.put("local/leak-terms.txt", "# terms\n" + "".join(f"name:{n}\n" for n in self.NAMES) + "name:alex\n")
        self.put("core/mods/pane/register.tsx", "const w = Math.max(a, b);\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "upstream")
        self.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        self.put("source/chat/2026-12-01-thread.md", "@max: ship it?\nmax.r: yes\ngrace.h: no\n@alex agreed\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        for n in (1, 2, 3, 4):
            self.assertIn(f"source/chat/2026-12-01-thread.md:{n}:", out)
        self.assertNotIn("register.tsx", out)
        self.assertIn("4 hits", out.splitlines()[-1])

    def test_lines_from_the_version_the_brain_is_on_do_not_count_after_a_fetch(self):
        # Startup fetches upstream: a release that edits a shipped line holding "Sam" must not make
        # the brain's old copy of that line a hit before the owner merges it.
        self.put("local/leak-terms.txt", "name:Sam\n")
        self.put("core/rules/a.md", "Ask Sam in the sample.\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "v1")
        # v2, the fetched release, as a commit on top of v1 that the brain's branch does not hold
        self.put("core/rules/a.md", "Ask Sam in the new sample.\n")
        self.git("add", "-A")
        tree = self.out("write-tree")
        v2 = self.out("commit-tree", tree, "-p", "HEAD", "-m", "v2")
        self.git("update-ref", "refs/remotes/upstream/main", v2)
        self.git("remote", "add", "upstream", "https://example.com/pmind.git")
        self.put("core/rules/a.md", "Ask Sam in the sample.\n")   # the brain is still on v1
        self.git("add", "-A")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("unchanged in upstream/main or merge-base", out)
        self.assertIn("of upstream https://example.com/pmind.git", out)

    def test_share_skips_lines_upstream_ships_unchanged(self):
        self.put("local/leak-terms.txt", "# terms\n" + "".join(f"case:{n}\n" for n in self.NAMES) + "Max\n")
        self.put("core/mods/pane/register.tsx", "const w = Math.max(a, b);\n")
        self.put("company/data.md", "- Limit: <max parallel queries>\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "upstream")
        self.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("hits on lines that ship unchanged in upstream/main", out)
        # The owner's own lines still fail, in an engine file and in their own folder.
        self.put("core/mods/pane/register.tsx", "const w = Math.max(a, b);\n// ask Max about this\n")
        self.put("company/data.md", "- Limit: <max parallel queries>\n- Owner: Grace\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("core/mods/pane/register.tsx:2:", out)
        self.assertIn("company/data.md:2: term 'case:Grace'", out)
        self.assertNotIn("register.tsx:1:", out)
        self.assertNotIn("data.md:1:", out)

    def test_a_deployed_brain_matches_upstream_under_its_brain_folder(self):
        # The public repo keeps the brain in brain/; deploy.sh moves it to the root of the clone.
        self.put("brain/core/rules/a.md", "Ask Sam in the sample.\n")
        self.put("brain/core/evals/sam.md", "A made-up colleague.\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "upstream")
        self.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        self.git("mv", "brain/core", "core")
        self.git("commit", "-q", "-m", "Deploy the brain")
        self.put("local/leak-terms.txt", "name:Sam\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("not counted: 1 hits on lines that ship unchanged in upstream/main", out)
        # The owner's own line and file name still fail.
        self.put("core/rules/a.md", "Ask Sam in the sample.\nSam owns pricing.\n")
        self.put("core/evals/prep-sam.md", "Notes.\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("core/rules/a.md:2: term 'name:Sam'", out)
        self.assertNotIn("core/rules/a.md:1:", out)
        self.assertIn("core/evals/prep-sam.md: file name: term 'name:Sam'", out)

    def test_a_hit_in_a_file_with_one_space_in_its_path(self):
        # git cat-file answers "<ref>:company/brand guide.md missing": three words, like a found file
        self.put("core/rules/a.md", "Rule.\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "upstream")
        self.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        self.put("local/leak-terms.txt", "name:Sam\n")
        self.put("company/brand guide.md", "Sam owns the brand guide.\n")
        self.put("company/zoo.md", "Sam again.\n")
        code, out = run("leaks", "--root", str(self.root))
        self.assertEqual(code, sc.WARN, out)
        self.assertIn("company/brand guide.md:1: term 'name:Sam'", out)
        self.assertIn("company/zoo.md:1: term 'name:Sam'", out)

    def test_no_upstream_remote_counts_every_line(self):
        self.put("local/leak-terms.txt", "Max\n")
        self.put("core/mods/pane/register.tsx", "const w = Math.max(a, b);\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("no upstream remote", out)

    def test_engleaks_skip_in_a_set_up_brain_says_nothing_to_do(self):
        self.put("personal/PERSONAL.md", "## Owner\n\n- Name: Will\n")
        self.put("company/COMPANY.md", "# Company\n")
        (self.root / "core" / "mods").mkdir(parents=True)
        old = os.environ.pop("PM_BRAIN", None)
        try:
            code, out = run("leaks", "--engine", "--root", str(self.root))
        finally:
            if old is not None:
                os.environ["PM_BRAIN"] = old
        self.assertEqual(code, sc.SKIP, out)
        self.assertIn("nothing to do in your brain", out)


class ShareCopyTest(unittest.TestCase):
    """--share reads what a git copy carries: history, file and folder names; share_copy.py makes a
    copy with one commit and no history (stranger-6 Blocker 1, Should fix 1 to 4)."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.git("init", "-q", "-b", "main")
        self.put(".gitignore", "local/\n")
        self.put("company/leak-terms.txt", "# terms, blank in pmind\n")
        self.put("company/COMPANY.md", "# Company\n\n- Name: <name>\n")
        self.put("core/rules/a.md", "Ask Sam in the sample.\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "pmind")
        self.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        self.git("remote", "add", "upstream", "https://example.com/pmind.git")

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)

    def put(self, rel: str, text: str, root=None):
        p = (root or self.root) / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def git(self, *args: str, root=None):
        import subprocess
        return subprocess.run(["git", "-C", str(root or self.root), "-c", "user.name=t", "-c",
                               "user.email=t@example.com", *args], check=True, capture_output=True,
                              text=True).stdout.strip()

    def setup_then_scrub(self):
        # the report's steps: setup fills the list and COMPANY.md, the owner commits, moves the list
        # to local/, puts the files back and commits again
        self.put("company/leak-terms.txt", "# terms, blank in pmind\nQuayside Grocers\nname:Grace\n")
        self.put("company/COMPANY.md", "# Company\n\n- Name: Quayside Grocers\n- Grace: design lead\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "setup")
        self.put("local/leak-terms.txt", "Quayside Grocers\nname:Grace\n")
        self.put("company/leak-terms.txt", "# terms, blank in pmind\n")
        self.put("company/COMPANY.md", "# Company\n\n- Name: <name>\n")
        self.git("commit", "-q", "-am", "scrub")
        return self.git("rev-parse", "--short", "HEAD~1")

    def test_share_fails_on_names_in_history_and_the_fresh_copy_passes(self):
        setup = self.setup_then_scrub()
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn(f"history {setup}: 4 hits; company/COMPANY.md: 'Quayside Grocers'", out)
        self.assertRegex(out, rf"history {setup}: \d+ hits; .*company/leak-terms.txt: [^;]*'name:Grace'")
        self.assertIn("share_copy.py", out)
        self.assertNotIn("core/rules/a.md", out, "pmind's own history is not the owner's")
        self.assertIn("local/leak-terms.txt holds every name", out, "a zipped folder carries it")
        import subprocess
        dest = Path(tempfile.mkdtemp()) / "copy"
        try:
            r = subprocess.run([sys.executable, str(HERE.parent / "share_copy.py"), "--root", str(self.root), str(dest)],
                               capture_output=True, text=True,
                               env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("0 hits", r.stdout)
            self.assertFalse((dest / "local").exists())
            log = self.git("log", "--format=%s", root=dest).splitlines()
            self.assertEqual(log, ["Shared copy of a pmind brain: one commit, no history", "pmind"])
            self.assertNotIn("Quayside", self.git("log", "-p", "--all", root=dest))
        finally:
            rmtree(dest.parent, ignore_errors=True)

    def test_share_copy_is_clean_by_construction(self):
        # stranger-7 Blockers 1 and 2: identity, reflogs, FETCH_HEAD, local paths; the accept list
        self.put("local/leak-terms.txt", "name:Max\nCopper Kettle\n")
        self.put("local/leak-ok.txt", "knowledge/limits.md :: name:Max :: | Field | Max length |\n")
        self.put("knowledge/limits.md", "| Field | Max length |\n")
        self.git("add", "-A")
        self.git("-c", "user.name=Robin Tal", "-c", "user.email=robin.tal" + "@copperkettle.example", "commit", "-q",
                 "-m", "limits")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertRegex(out, r"history \w+: \d+ hits; .*author and committer: .*email")
        self.git("update-ref", "refs/remotes/upstream/side", "HEAD")   # a side branch of the upstream stays out
        import subprocess
        dest = Path(tempfile.mkdtemp()) / "copy"
        try:
            r = subprocess.run([sys.executable, str(HERE.parent / "share_copy.py"), "--root", str(self.root), str(dest)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("accepted: 1 hits", r.stdout)
            who = self.git("log", "-1", "--format=%an <%ae>|%cn <%ce>", root=dest)
            self.assertEqual(who, "pmind brain <brain@example.com>|pmind brain <brain@example.com>")
            gd = dest / ".git"
            self.assertFalse((gd / "logs").exists())
            self.assertFalse((gd / "FETCH_HEAD").exists())
            self.assertFalse((gd / "hooks").exists())
            self.assertNotIn("side", self.git("for-each-ref", root=dest))
            import share_copy  # the brain's own upstream, https://example.com/pmind.git here, can be a private fork
            self.assertEqual(self.git("remote", "get-url", "upstream", root=dest), share_copy.PUBLIC_UPSTREAM)
            for f in gd.rglob("*"):
                if f.is_file() and "objects" not in f.parts:
                    data = f.read_bytes().decode("utf-8", "replace")
                    self.assertNotIn(self.root.name, data, f)
                    self.assertNotIn("Robin", data, f)
            # a folder inside the brain is refused
            r = subprocess.run([sys.executable, str(HERE.parent / "share_copy.py"), "--root", str(self.root),
                                str(self.root / "shared")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn("inside the brain", r.stdout)
        finally:
            rmtree(dest.parent, ignore_errors=True)

    def test_hits_file_lists_each_history_hit_on_its_own_line_apart_from_the_files(self):
        # stranger-12 Should fix 1 and 2: two hits on different lines of one old version
        self.put("local/leak-terms.txt", "name:Nadia\nname:Chase\n")
        self.put("drafts/prd.md", "- Owner: Nadia\n- Review with Chase\n- Beta at two depots by Dec 15\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        self.put("drafts/prd.md", "- Beta at two depots by Dec 15\n- Max list\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "b")
        self.put("knowledge/now.md", "Chase called\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        text = (self.root / "local/leak-hits.txt").read_text(encoding="utf-8")
        head, _, rest = text.partition("# ---- History, refs, commit identities and .git of this folder ----")
        self.assertIn("knowledge/now.md :: name:Chase :: Chase called", head)
        self.assertNotIn("drafts/prd.md", head)
        self.assertIn("drafts/prd.md :: name:Nadia :: - Owner: Nadia", rest)
        self.assertIn("drafts/prd.md :: name:Chase :: - Review with Chase", rest)
        self.assertIn("Do not accept these", rest)
        self.assertIn("needs no accept", out)

    def test_share_copy_drops_tracked_files_git_ignores(self):
        import subprocess
        self.put(".gitignore", "local/\n.env\n")
        self.put("local/private.md", "my own notes\n")
        self.put(".env", "KEY=abc\n")
        self.git("add", "-A")
        self.git("add", "-f", "local/private.md", ".env")
        self.git("commit", "-q", "-m", "forced")
        dest = Path(tempfile.mkdtemp()) / "copy"
        try:
            r = subprocess.run([sys.executable, str(HERE.parent / "share_copy.py"), "--root", str(self.root), str(dest)],
                               capture_output=True, text=True)
            self.assertFalse((dest / "local").exists(), r.stdout)
            self.assertFalse((dest / ".env").exists(), r.stdout)
            self.assertTrue((dest / "core/rules/a.md").is_file())
            self.assertIn("Left out 1 committed file(s) that git ignores: .env", r.stdout)
        finally:
            rmtree(dest.parent, ignore_errors=True)

    def test_share_makes_local_when_missing(self):
        # stranger-12 Should fix 3: right after setup there is no local/
        self.put("knowledge/a.md", "Okapi pull\n")
        self.assertFalse((self.root / "local").exists())
        code, out = run("leaks", "--root", str(self.root), "--share", "--also", "Okapi")
        self.assertIn("knowledge/a.md :: Okapi :: Okapi pull",
                      (self.root / "local/leak-hits.txt").read_text(encoding="utf-8"))

    def test_two_shares_never_accept_a_new_line(self):
        # stranger-11 Blocker: the second share after new lines; every hit lands in local/leak-hits.txt
        import subprocess
        self.put("local/leak-terms.txt", "name:August\n")
        self.put("notes/a.md", "- The kiosk pilot started in August at two sites.\n- Board wants numbers by August next year.\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        base = Path(tempfile.mkdtemp())

        def share(name):
            r = subprocess.run([sys.executable, str(HERE.parent / "share_copy.py"), "--root", str(self.root),
                                str(base / name)], capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr

        try:
            code, out = share("one")
            self.assertEqual(code, 1, out)
            written = [l for l in (self.root / "local/leak-hits.txt").read_text(encoding="utf-8").splitlines()
                       if not l.startswith("#")]
            self.assertEqual(len(written), 2, written)
            self.put("local/leak-ok.txt", "\n".join(written) + "\n")
            code, out = share("two")
            self.assertEqual(code, 0, out)
            self.assertIn("accepted: 2 hits", out)
            self.put("notes/b.md", "- Loop in August on the no-show cohort cut before Thursday.\n"
                                   "- Kiosk copy approved by August on Thursday.\n")
            self.put("notes/a.md", "- The kiosk pilot started in August at three sites.\n- Board wants numbers by August next year.\n")
            self.git("add", "-A")
            self.git("commit", "-q", "-m", "b")
            code, out = share("three")
            self.assertEqual(code, 1, out)
            for hit in ("notes/b.md:1: term 'name:August'", "notes/b.md:2: term 'name:August'",
                        "notes/a.md:1: term 'name:August'"):
                self.assertIn(hit, out)
            self.assertIn("accepted: 1 hits", out)
            written = (self.root / "local/leak-hits.txt").read_text(encoding="utf-8")
            self.assertIn("notes/b.md :: name:August :: - Loop in August on the no-show cohort cut before Thursday.", written)
        finally:
            rmtree(base, ignore_errors=True)

    def test_copy_git_lines_are_skipped_and_git_hits_can_be_accepted(self):
        # stranger-8 Should fix 2: terms such as GitHub, Core or Remote in the copy's own .git/config
        self.put("local/leak-terms.txt", "GitHub\nCore\nRemote\nBrain\nCopper Kettle\n")
        self.put("knowledge/a.md", "plain\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        import subprocess
        dest = Path(tempfile.mkdtemp()) / "copy"
        try:
            r = subprocess.run([sys.executable, str(HERE.parent / "share_copy.py"), "--root", str(self.root), str(dest)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.git("remote", "add", "origin", "https://git.example/copper-kettle/brain.git", root=dest)
            code, out = run("leaks", "--root", str(dest), "--share", "--terms", str(self.root / "local/leak-terms.txt"))
            self.assertEqual(code, sc.FAIL, out)
            self.assertIn("term 'Copper Kettle'", out)
            ok = Path(tempfile.mkdtemp()) / "ok.txt"
            cfg = (dest / ".git/config").read_text(encoding="utf-8").splitlines()
            ok.write_text('.git/config :: Remote :: [remote "origin"]\n'
                          ".git/config :: Copper Kettle :: url = https://git.example/copper-kettle/brain.git\n"
                          ".git/config :: Brain :: url = https://git.example/copper-kettle/brain.git\n",
                          encoding="utf-8")
            code, out = run("leaks", "--root", str(dest), "--share", "--terms", str(self.root / "local/leak-terms.txt"),
                            "--allow", str(ok))
            self.assertNotEqual(code, sc.FAIL, out)
        finally:
            rmtree(dest.parent, ignore_errors=True)

    def test_share_copy_leaves_out_the_labeled_sets(self):
        # the sets under core/evals/checks hold the owner's typed messages; only a made-up set may ship
        for name in ("corrections.gold.jsonl", "opens.v1.jsonl", "rows.v1.jsonl", "rows.made-up.v1.jsonl", "score_rows.py"):
            self.put(f"core/evals/checks/{name}", "{}\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "sets")
        import subprocess
        dest = Path(tempfile.mkdtemp()) / "copy"
        try:
            r = subprocess.run([sys.executable, str(HERE.parent / "share_copy.py"), "--root", str(self.root), str(dest)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(sorted(p.name for p in (dest / "core/evals/checks").iterdir()),
                             ["rows.made-up.v1.jsonl", "score_rows.py"])
            self.assertNotIn("gold", self.git("log", "--name-only", "--format=", root=dest))
            self.assertIn("left out 3 labeled sets", r.stdout)
        finally:
            rmtree(dest.parent, ignore_errors=True)

    def share(self, dest):
        import subprocess
        r = subprocess.run([sys.executable, str(HERE.parent / "share_copy.py"), "--root", str(self.root), str(dest)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode, r.stdout + r.stderr

    def test_share_copy_scans_for_your_git_identity_and_this_folder(self):
        # each one alone in a committed file, with no term list naming it, fails the copy
        base = Path(tempfile.mkdtemp())
        self.git("config", "user.name", "Robin Tal")
        self.git("config", "user.email", "robin.tal" + "@copperkettle.example")
        try:
            self.put("knowledge/a.md", "plain\n")
            self.git("add", "-A")
            self.git("commit", "-q", "-m", "clean")
            code, out = self.share(base / "clean")
            self.assertEqual(code, 0, out)
            for name, line in (("name", "Notes by Robin Tal."),
                               ("email", "Write to robin.tal" + "@copperkettle.example."),
                               ("folder", f"Saved in {self.root.resolve().as_posix()}/drafts.")):
                with self.subTest(name):
                    self.put("knowledge/a.md", line + "\n")
                    self.git("commit", "-q", "-am", name)
                    code, out = self.share(base / name)
                    self.assertEqual(code, 1, out)
                    self.assertIn("knowledge/a.md:1:", out)
        finally:
            rmtree(base, ignore_errors=True)

    def test_share_copy_refuses_a_dirty_tree_and_an_existing_folder(self):
        base = Path(tempfile.mkdtemp())
        try:
            (base / "there").mkdir()
            code, out = self.share(base / "there")
            self.assertEqual(code, 2, out)
            self.assertIn("exists: name a new folder", out)
            self.assertEqual(list((base / "there").iterdir()), [], "nothing is written into it")
            self.put("core/rules/a.md", "Edited, not committed.\n")
            code, out = self.share(base / "dirty")
            self.assertEqual(code, 1, out)
            self.assertIn("Uncommitted changes", out)
            self.assertFalse((base / "dirty").exists())
        finally:
            rmtree(base, ignore_errors=True)

    def test_path_term_is_never_one_bare_word(self):
        sys.path.insert(0, str(HERE.parent))
        import share_copy
        for path, hit, miss in ((r"D:\brain", r"D:\brain\x", "pmind brain <brain@example.com>"),
                                (r"D:\pmind", "/d/pmind/a", "url = https://github.com/x/pmind"),
                                (r"C:\brains\acme", "/c/brains/acme/x", "brains and acme")):
            rx = re.compile(share_copy.path_term(path)[3:])
            self.assertTrue(rx.search(hit), path)
            self.assertFalse(rx.search(miss), path)

    def test_a_version_only_a_stash_holds_is_named_by_its_entry(self):
        # stranger-8 Nit 1
        self.put("local/leak-terms.txt", "Copper Kettle\n")
        self.put("knowledge/a.md", "plain\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        blob = subprocess_out(["git", "-C", str(self.root), "hash-object", "-w", "--stdin"], "Copper Kettle notes\n")
        idx = self.git("commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "index on main")
        self.git("read-tree", "HEAD")
        self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},knowledge/wip.md")
        tree = self.git("write-tree")
        self.git("read-tree", "HEAD")
        wip = self.git("commit-tree", tree, "-p", "HEAD", "-p", idx, "-m", "WIP on main")
        self.git("update-ref", "--create-reflog", "-m", "WIP on main", "refs/stash", wip)
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertIn("history stash@{0}: 1 hits; knowledge/wip.md: 'Copper Kettle'", out)

    def test_share_reads_git_files_and_commit_identity(self):
        self.put("local/leak-terms.txt", "Copper Kettle\n")
        self.put("knowledge/a.md", "plain\n")
        self.git("add", "-A")
        self.git("-c", "user.name=Copper Kettle ops", "commit", "-q", "-m", "a")
        self.git("remote", "add", "origin", "https://git.example/copper-kettle/brain.git")
        self.git("tag", "-a", "release-1", "-m", "Release for Copper Kettle")
        self.git("branch", "copper-kettle-pilot")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertRegex(out, r"history \w+: \d+ hits; .*author and committer: 'Copper Kettle'")
        self.assertIn(".git/config:", out)
        self.assertIn("ref refs/tags/release-1 tag message:1: term 'Copper Kettle'", out)
        self.assertIn("ref refs/heads/copper-kettle-pilot: name: term 'Copper Kettle'", out)

    def test_share_reads_history_and_git_files_with_no_term_too(self):
        for listed in ("# none yet\n", None):
            if listed is None:
                (self.root / "local/leak-terms.txt").unlink()
            else:
                self.put("local/leak-terms.txt", listed)
                self.put("notes.md", "mail jane.doe" + "@corpacme.com\n")
                self.git("add", "-A")
                self.git("commit", "-q", "-m", "a")
                self.put("notes.md", "plain\n")
                self.git("commit", "-q", "-am", "b")
            code, out = run("leaks", "--root", str(self.root), "--share")
            self.assertEqual(code, sc.FAIL, out)
            self.assertRegex(out, r"history \w+: \d+ hits?; .*notes.md: email")

    def test_git_output_is_read_as_utf8(self):
        self.put("a.md", "x\n")
        self.git("add", "-A")
        subject = "caf\u00e9 \u05d0\u05d1 \u0401"        # bytes a Windows code page has no letter for
        (self.root / "msg.txt").write_text(subject, encoding="utf-8")
        self.git("commit", "-q", "-F", "msg.txt")
        self.assertEqual(sc._git_out(self.root, "log", "-1", "--format=%s"), subject)

    def test_commit_messages_and_file_names_count(self):
        self.put("local/leak-terms.txt", "Quayside Grocers\nname:Grace\n")
        self.put("source/interviews/2026-12-01-quayside-grocers.md", "the lockers jam\n")
        self.put("knowledge/org/stakeholders/grace-hollins.md", "# notes\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "call with Quayside Grocers")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("source/interviews/2026-12-01-quayside-grocers.md: file name: term 'Quayside Grocers'", out)
        self.assertIn("knowledge/org/stakeholders/grace-hollins.md: file name: term 'name:Grace'", out)
        self.assertRegex(out, r"history \w+: \d+ hits; .*commit message: 'Quayside Grocers'")
        # a renamed file still sits in history under its old name
        self.git("mv", "knowledge/org/stakeholders/grace-hollins.md", "knowledge/org/stakeholders/design-lead.md")
        self.git("commit", "-q", "-m", "rename")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertRegex(out, r"history \w+: \d+ hits; .*knowledge/org/stakeholders/grace-hollins.md: [^;]*'name:Grace'")

    def test_pmind_paths_never_count(self):
        self.put("local/leak-terms.txt", "name:Sam\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.PASS, out)

    def test_allow_list_accepts_checked_hits(self):
        self.put("local/leak-terms.txt", "name:Max\nname:Mark\n")
        self.put("knowledge/a.md", "| Field | Max length |\nClick Mark as read\nMax said no\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        written = (self.root / "local/leak-hits.txt").read_text(encoding="utf-8").splitlines()
        self.put("local/leak-ok.txt", "# checked\n" + "\n".join(l for l in written if "Max length" in l or "Mark as read" in l) + "\n")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(code, sc.FAIL, out)
        self.assertNotIn("knowledge/a.md:1:", out)
        self.assertNotIn("knowledge/a.md:2:", out)
        self.assertIn("knowledge/a.md:3: term 'name:Max'", out)
        self.assertIn("accepted: 2 hits", out)
        self.assertNotIn("history", out, "the committed copy of an accepted line is accepted too")

    def test_share_prints_every_hit_and_sums_history_per_commit(self):
        # stranger-11 Should fix: no silent cap
        self.put("local/leak-terms.txt", "Okapi\n")
        self.put("knowledge/a.md", "".join(f"Okapi {i}\n" for i in range(120)))
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertEqual(out.count("term 'Okapi'"), 120, out[-400:])
        self.assertNotIn("more", out.replace("moved", ""))
        self.assertEqual(len((self.root / "local/leak-hits.txt").read_text(encoding="utf-8").splitlines()), 120 + 3)

    def test_not_read_line_names_the_files_git_ignores(self):
        self.put("local/leak-terms.txt", "Okapi\n")
        self.put("knowledge/run.log", "Okapi pull\n")
        self.put(".gitignore", "local/\n*.log\n")
        self.git("add", ".gitignore")
        self.git("commit", "-q", "-m", "ignore")
        code, out = run("leaks", "--root", str(self.root), "--share")
        self.assertIn("not read: 1 files git ignores (knowledge/run.log)", out)
        self.assertEqual(sc.ignored_files(self.root), ["knowledge/run.log"])


class StructureLinksTest(unittest.TestCase):
    """structure: every link resolves, a manifest exclude included."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.put("core/installer/manifest.json", json.dumps({"exclude": ["core/mods/", "examples/", "CONTRIBUTING.md", "brain.config.json", "local/"],
                         "owner_owned": ["company/", "brain.config.json", "local/", "core/skills/stress/runs.md"]}))
        self.put("README.md", "[demo](examples/README.md) [how](CONTRIBUTING.md) [mod](core/mods/gate/README.md)\n")
        self.put("docs/a.md", "[up](../examples/README.md) [gone](../nope.md) [cfg](../local/folders.md)\n")

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)

    def put(self, rel: str, text: str):
        p = self.root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def test_every_link_is_checked(self):
        code, out = run("structure", "--root", str(self.root))
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("README.md:1: broken link examples/README.md", out)
        self.assertIn("README.md:1: broken link CONTRIBUTING.md", out)
        self.assertIn("docs/a.md:1: broken link ../nope.md", out)
        self.assertIn("6 problems", out)

    def test_a_link_in_another_letter_case_is_broken(self):
        rmtree(self.root)
        self.put("docs/guide.md", "x\n")
        self.put("docs/a.md", "[a](./Guide.md) [b](../Docs/guide.md) [c](guide.md) [d](../docs/) [e](../docs/guide.md#x)\n")
        code, out = run("structure", "--root", str(self.root))
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("docs/a.md:1: broken link ./Guide.md", out)
        self.assertIn("docs/a.md:1: broken link ../Docs/guide.md", out)
        self.assertIn("2 problems", out)


class ScriptsReadmeTest(unittest.TestCase):
    """structure: every script directly in core/scripts/ has a row in core/scripts/README.md."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for name in ("ship.py", "start.sh", "start.ps1", "_helper.py", "notes.txt"):
            self.put(f"core/scripts/{name}", "")
        self.put("core/scripts/README.md", "| Script | Does |\n| --- | --- |\n| `ship.py <draft>` | ships |\n| `start.sh`, `start.ps1` | starts |\n")

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)

    def put(self, rel: str, text: str):
        p = self.root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def test_every_script_listed_passes(self):
        self.assertEqual(sc.unlisted_scripts(self.root), [])
        code, out = run("structure", "--root", str(self.root))
        self.assertEqual(code, sc.PASS, out)

    def test_a_missing_script_fails_and_is_named(self):
        self.put("core/scripts/upgrade.py", "")
        self.put("core/scripts/ship_more.py", "")
        self.assertEqual(sc.unlisted_scripts(self.root), ["ship_more.py", "upgrade.py"])
        code, out = run("structure", "--root", str(self.root))
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("core/scripts/README.md: no row for upgrade.py", out)

    def test_no_readme_checks_nothing(self):
        (self.root / "core/scripts/README.md").unlink()
        self.put("core/scripts/upgrade.py", "")
        self.assertEqual(sc.unlisted_scripts(self.root), [])

    def test_the_engine_readme_lists_every_script(self):
        self.assertEqual(sc.unlisted_scripts(HERE.parent.parent), [])


class SelftestDocTest(unittest.TestCase):
    """.claude/commands/selftest.md lists the rows core/scripts/selftest.sh prints, in order."""

    def test_doc_rows_match_the_script(self):
        engine = HERE.parents[2]
        script = (engine / "core/scripts/selftest.sh").read_text(encoding="utf-8")
        default = script[script.index("  step deslop "):]
        rows = list(dict.fromkeys(re.findall(r"^\s*step (\w+)|%s' (\w+) SKIP", default, re.M)))
        rows = list(dict.fromkeys(a or b for a, b in rows))
        doc = (engine / ".claude/commands/selftest.md").read_text(encoding="utf-8")
        table = doc.split("| Step | Checks |", 1)[1].split("\n\n", 1)[0]
        self.assertEqual(re.findall(r"^\| (\w+) \|", table, re.M), rows)


class EngineLeaksTest(unittest.TestCase):
    """leaks --engine: the owner's terms live outside the engine (a brain, or local/leak-terms.txt)."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())      # the engine
        self.brain = Path(tempfile.mkdtemp())     # a brain holding the terms
        (self.root / "company").mkdir()
        (self.root / "company" / "leak-terms.txt").write_text("# blank in the engine\n", encoding="utf-8")
        (self.root / "core" / "mods").mkdir(parents=True)
        (self.brain / "company").mkdir(parents=True)
        (self.brain / "company" / "leak-terms.txt").write_text(
            f"# terms\n{TERM}\ncase:Zorv Labs\nzorv-gh  # a check id\n", encoding="utf-8")
        self.terms = str(self.brain / "company" / "leak-terms.txt")

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)
        rmtree(self.brain, ignore_errors=True)

    def put(self, rel: str, text: str):
        p = self.root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def test_listed_term_in_engine_file_fails_and_clean_file_passes(self):
        self.put("core/mods/gate/hooks/rules.ts", f"// ask {TERM} first\n")
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn(f"core/mods/gate/hooks/rules.ts:1: term '{TERM}'", out)
        self.put("core/mods/gate/hooks/rules.ts", "// ask the owner first\n")
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.PASS, out)

    def test_the_brains_untracked_list_is_read_and_a_blank_one_is_a_skip(self):
        from unittest import mock
        self.put("notes.md", "Ask Zelda about it\n")
        (self.brain / "company" / "leak-terms.txt").write_text("# moved to local/\n", encoding="utf-8")
        with mock.patch.dict("os.environ", {"PM_BRAIN": str(self.brain)}):
            self.assertEqual(run("leaks", "--engine", "--root", str(self.root))[0], sc.SKIP)
            (self.brain / "local").mkdir()
            (self.brain / "local" / "leak-terms.txt").write_text("name:Zelda\n", encoding="utf-8")
            code, out = run("leaks", "--engine", "--root", str(self.root))
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("notes.md:1: term 'name:Zelda'", out)

    def test_owner_folders_of_the_engine_fail_too(self):
        # knowledge/ in the engine is template text, shipped to every install: no softening
        self.put("knowledge/strategy.md", f"{TERM} renewal\n")
        self.assertEqual(run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)[0], sc.FAIL)
        code, out = run("leaks", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.WARN, "without --engine: the blank engine list (a warning), and the daily run leaves "
                         "knowledge/ unread (the old gap --engine closes)")
        self.assertIn("knowledge/ 1", out)

    def test_author_credits_pass(self):
        self.put("LICENSE", "MIT License\n\nCopyright (c) 2026 " + TERM + "\n")
        self.put("core/mods/x/.claude-plugin/plugin.json",
                 '{\n  "name": "x",\n  "author": { "name": "' + TERM + '" }\n}\n')
        self.put(".claude-plugin/marketplace.json", '{\n  "owner": {\n    "name": "' + TERM + '"\n  }\n}\n')
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.PASS, out)
        self.put("core/mods/x/.claude-plugin/plugin.json", '{\n  "name": "x",\n  "description": "ask ' + TERM + '"\n}\n')
        self.put("LICENSE", "Ask " + TERM + " for terms\n")
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("plugin.json:3", out)
        self.assertIn("LICENSE:1", out)

    def test_archive_hit_warns(self):
        self.put("archive/mods/old.ts", f"// {TERM}\n")
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.WARN, out)

    def test_inline_comment_and_case_terms(self):
        self.put("a.md", "check id zorv-gh\n")
        self.assertEqual(run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)[0], sc.FAIL,
                         "' #' ends a term line")
        self.put("a.md", "an auth zorv labs note\n")
        self.assertEqual(run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)[0], sc.PASS,
                         "case: terms match that case only")

    def test_whole_word_only(self):
        self.put("a.md", f"x{TERM}y and {TERM.lower()}s\n")
        self.assertEqual(run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)[0], sc.PASS)

    def test_pm_brain_env_and_local_file(self):
        self.put("a.md", f"{TERM}\n")
        old = os.environ.get("PM_BRAIN")
        try:
            os.environ.pop("PM_BRAIN", None)
            code, out = run("leaks", "--engine", "--root", str(self.root))
            self.assertEqual(code, sc.SKIP, out)
            os.environ["PM_BRAIN"] = str(self.brain)
            self.assertEqual(run("leaks", "--engine", "--root", str(self.root))[0], sc.FAIL)
            os.environ["PM_BRAIN"] = str(self.root)   # pointing at the engine itself: no terms
            self.assertEqual(run("leaks", "--engine", "--root", str(self.root))[0], sc.SKIP)
        finally:
            if old is None:
                os.environ.pop("PM_BRAIN", None)
            else:
                os.environ["PM_BRAIN"] = old
        self.put("local/leak-terms.txt", f"{TERM}\n")
        self.assertEqual(run("leaks", "--engine", "--root", str(self.root))[0], sc.FAIL)

    def test_installed_brain_is_not_an_engine_copy(self):
        rmtree(self.root / "core" / "mods")
        self.put("company/COMPANY.md", "# Company" + chr(10))
        self.put("a.md", f"{TERM}" + chr(10))
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.SKIP, out)
        self.assertEqual(out.strip(), "not an engine copy")

    def test_engine_owned_skips_the_owners_files_in_a_brain(self):
        # selftest --brain: a brain carries the engine next to the owner's work. Only the files
        # core/installer/manifest.json makes engine-owned are scanned; owner terms in owner files never count.
        (self.root / "core" / "installer").mkdir(parents=True)
        shutil.copy(HERE.parent.parent / "installer" / "manifest.json", self.root / "core" / "installer" / "manifest.json")
        for rel in ("personal/notes.md", "company/rules/a.md", "knowledge/x.md", "archive/old.md", "INDEX.md",
                    "core/skills/demo/lessons.md", "brain.config.json", ".pm-brain/state.json"):
            self.put(rel, f"{TERM}\n")
        code, out = run("leaks", "--engine", "--engine-owned", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("not scanned: 9 owner-owned files", out, "the 8 above and company/leak-terms.txt")
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.FAIL, "without --engine-owned: the engine repo's run reads them all, as before")
        # Engine files in the same brain still fail, and so does an engine_owned file in an owner folder.
        self.put("knowledge/_SCHEMA.md", f"{TERM}\n")
        self.put("core/scripts/x.py", f"# {TERM}\n")
        code, out = run("leaks", "--engine", "--engine-owned", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn(f"knowledge/_SCHEMA.md:1: term '{TERM}'", out)

    def test_set_up_clone_scans_only_engine_files(self):
        # A clone the owner set up (PERSONAL.md Name filled) is a brain: the plain selftest's
        # engleaks row reads only engine-owned files, so the owner's own name never fails it.
        (self.root / "core" / "installer").mkdir(parents=True)
        shutil.copy(HERE.parent.parent / "installer" / "manifest.json", self.root / "core" / "installer" / "manifest.json")
        self.put("personal/PERSONAL.md", "# Personal config\n\n- Name: <your first name>\n")
        self.put("personal/notes.md", f"{TERM}\n")
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.FAIL, "the engine itself, with a blank PERSONAL.md, still reads every file")
        self.put("personal/PERSONAL.md", f"# Personal config\n\n- Name: {TERM}\n")
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("owner-owned files", out)
        self.put("core/scripts/x.py", f"# {TERM}\n")
        code, out = run("leaks", "--engine", "--root", str(self.root), "--terms", self.terms)
        self.assertEqual(code, sc.FAIL, "an engine file in a set-up clone still fails")
        self.assertIn(f"core/scripts/x.py:1: term '{TERM}'", out)

    def test_brain_config_layers_are_read(self):
        (self.brain / "layers").mkdir()
        (self.brain / "layers" / "brain.config.json").write_text(
            '{"brainRoot": "..", "layers": {"company": "company", "person": "person"}}', encoding="utf-8")
        files = sc.brain_term_files(self.brain)
        self.assertEqual(files, [Path(self.terms).resolve()])


class MatcherTest(unittest.TestCase):
    """TermMatcher: the combined regexes find exactly what one regex per term per line finds."""

    TERMS = ["Quillbrook", "Quill", "Zorv Labs", "case:ACME", "case:Acme Co", "k8s-prod", "İzmir",
             r"re:(?<![\w-])Q-\d{2,6}(?![\w-])", r"re:(?i)(?<![\w])[a-z][a-z0-9]*-sam(?![\w])",
             "re:^Owner:", "re:end$", r"re:(?<![\w])zint(?=[-/])|(?<=[-/])zint(?![\w])",
             r"re:(a)\1b", "re:Harbor,? (?:and )?Ledger"]
    TEXT = """Quillbrook and quill met; QUILLBROOK again
xQuillbrooky is no word, nor quills
Zorv  Labs (two spaces) vs zorv labs
ACME acme Acme Co ACME CO
k8s-prod K8S-PROD k8s-production
izmir İzmir IZMIR
Q-411 and Q-1 and xQ-4111 and Q-41111-x
tell-sam Tell-SAM sam-tell
Owner: Pat
 Owner: not at start
the end
end of it
zint-app /zint zint walk
aab xab
Harbor, and Ledger; Harbor Ledger
\u212a8s-prod with a Kelvin sign; \u017fam-x tell-\u017fam
"""

    def naive(self, lines):
        pats = [(t, sc.term_regex(t)) for t in self.TERMS]
        found = {}
        for n, line in enumerate(lines, 1):
            hit = [t for t, rx in pats if rx.search(line)]
            if hit:
                found[n] = hit
        return found

    def test_same_hits_as_one_regex_per_line(self):
        m = sc.TermMatcher(self.TERMS)
        lines = self.TEXT.splitlines()
        self.assertTrue(m.maybe("\n".join(lines)))
        self.assertEqual(scan_hits(m, lines), self.naive(lines))
        for line in lines:
            self.assertEqual(scan_hits(m, [line]), self.naive([line]), line)
            self.assertEqual(m.maybe(line), bool(self.naive([line])), line)

    def test_required_literals(self):
        self.assertEqual(sc.required_literals(r"(?<![\w#])#team-[a-z]+"), (("#team-",), False))
        self.assertEqual(sc.required_literals(r"(?i)x-pat"), (("x-pat",), True))
        self.assertEqual(sc.required_literals(r"zint(?=-)|(?<=-)zint"), (("zint",), False))
        self.assertIsNone(sc.required_literals(r"(?:Q-)?(?:ABC|XYZ)-\d"))
        self.assertIsNone(sc.required_literals(r"a|bc"))

    def test_pool_gives_the_same_result(self):
        root = Path(tempfile.mkdtemp())
        try:
            files = []
            for i in range(30):
                f = root / f"f{i}.md"
                f.write_text(self.TEXT if i % 3 == 0 else f"line {i}\n", encoding="utf-8")
                files.append(f)
            one = sc.scan_files(files, self.TERMS)
            old_min, old_env = sc.POOL_MIN, os.environ.get("PM_BRAIN_LEAK_JOBS")
            sc.POOL_MIN, os.environ["PM_BRAIN_LEAK_JOBS"] = 5, "2"
            try:
                self.assertEqual(sc.scan_files(files, self.TERMS), one)
            finally:
                sc.POOL_MIN = old_min
                if old_env is None:
                    os.environ.pop("PM_BRAIN_LEAK_JOBS", None)
                else:
                    os.environ["PM_BRAIN_LEAK_JOBS"] = old_env
            self.assertTrue(any(one))
        finally:
            rmtree(root, ignore_errors=True)


class AlwaysOnTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)

    def put(self, rel, n):
        p = self.root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(b"x" * n)

    def args(self):
        cfg = self.root / "layers" / "brain.config.json"
        cfg.parent.mkdir(exist_ok=True, parents=True)
        cfg.write_text('{"rulesIndex": "layers/person/rules/INDEX.md"}', encoding="utf-8")
        return ("alwayson", "--root", str(self.root), "--config", str(cfg), "--person", "layers/person",
                "--company", "layers/company")

    def test_under_the_cap_passes(self):
        self.put("layers/person/home-CLAUDE.md", 3000)
        self.put("layers/company/CLAUDE.md", 4000)
        self.put("layers/person/rules/INDEX.md", sc.ALWAYS_ON_CAP - 7000)
        code, out = run(*self.args())
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("always-on 22,528 of 22,528 bytes", out)

    def test_the_root_claude_md_files_and_agents_md_count_once(self):
        # Claude Code loads .claude/CLAUDE.md and CLAUDE.md in every session, with the AGENTS.md they import
        self.put("AGENTS.md", 12000)
        (self.root / ".claude").mkdir()
        (self.root / ".claude/CLAUDE.md").write_bytes(b"@../AGENTS.md\n")
        (self.root / "CLAUDE.md").write_bytes(b"@AGENTS.md\n")
        code, out = run(*self.args())
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("always-on 12,025 of", out)
        self.put("layers/person/home-CLAUDE.md", sc.ALWAYS_ON_CAP - 12000)
        self.assertEqual(run(*self.args())[0], sc.FAIL)

    @unittest.skipUnless(IN_ENGINE, "a set-up brain: its always-on files are the owner's; the self-test's own row checks them")
    def test_the_brain_as_shipped_fits(self):
        code, out = run("alwayson", "--root", str(HERE.parents[2]), "--person", "personal", "--company", "company")
        self.assertEqual(code, sc.PASS, out)
        self.assertIn(".claude/CLAUDE.md imports ../AGENTS.md", out)

    def test_imports_count(self):
        # CLAUDE.md is "@AGENTS.md": Claude Code loads the import with it, so its bytes count
        self.put("layers/person/home-CLAUDE.md", 3000)
        self.put("layers/person/rules/INDEX.md", sc.ALWAYS_ON_CAP - 7000)
        self.put("layers/company/AGENTS.md", 5000)
        (self.root / "layers/company/CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
        code, out = run(*self.args())
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("layers/company/CLAUDE.md imports AGENTS.md: 5,000 bytes", out)

    def test_over_the_cap_fails(self):
        self.put("layers/person/home-CLAUDE.md", 3000)
        self.put("layers/company/CLAUDE.md", 4000)
        self.put("layers/person/rules/INDEX.md", sc.ALWAYS_ON_CAP - 6999)
        self.assertEqual(run(*self.args())[0], sc.FAIL)


class ConfigGateTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "company").mkdir()
        (self.root / "personal").mkdir()
        (self.root / "personal" / "PERSONAL.md").write_text(PERSONAL, encoding="utf-8")

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)

    def config(self, ask: str, never: str) -> tuple[int, str]:
        (self.root / "company" / "COMPANY.md").write_text(COMPANY.format(ask=ask, never=never), encoding="utf-8")
        return run("config", "--root", str(self.root))

    def test_filled_gates_pass(self):
        self.assertEqual(self.config("ticket tool, team chat", "the production database")[0], sc.PASS)

    def test_an_empty_field_never_takes_the_next_line(self):
        p = self.root / "personal" / "PERSONAL.md"
        filled = p.read_text("utf-8")
        name = re.search(r"(?m)^- Name:.*$", filled).group(0)
        p.write_text(filled.replace(name, "- Name:"), encoding="utf-8")
        code, out = self.config("ticket tool", "the production database")
        self.assertIn("unfilled: personal/PERSONAL.md § Name", out)
        self.assertNotEqual(code, sc.PASS)
        self.assertFalse(sc.set_up_brain(self.root))
        p.write_text(filled, encoding="utf-8")
        self.assertTrue(sc.set_up_brain(self.root))

    def test_open_ask_line_says_nothing_is_gated(self):
        code, out = self.config("<ticket tool>, <team chat>", "the production database")
        self.assertEqual(code, sc.WARN)
        self.assertIn("nothing is gated", out)

    def test_other_open_line_is_named_not_nothing_gated(self):
        code, out = self.config("ticket tool, team chat", "<e.g. the production database>")
        self.assertEqual(code, sc.WARN)
        self.assertNotIn("nothing is gated", out)
        self.assertIn("Write gates line still open: Never write at all", out.splitlines()[-1])

    def test_line_only_more_setup_fills_is_optional_not_a_warning(self):
        # The Quickstart's 25 questions never fill "Never add to a ticket ...": a fresh /selftest
        # must not warn on it, only name it and the step that fills it.
        (self.root / "core" / "installer").mkdir(parents=True)
        shutil.copy(HERE.parent.parent / "installer" / "questions.json", self.root / "core" / "installer" / "questions.json")
        text = COMPANY.format(ask="ticket tool", never="the production database") + \
            "- Never add to a ticket or project without being asked: <dates / assignees / priority / none>\n"
        (self.root / "company" / "COMPANY.md").write_text(text, encoding="utf-8")
        code, out = run("config", "--root", str(self.root))
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("optional, still open: Never add to a ticket or project without being asked", out)
        self.assertIn("more setup", out)
        code, out = self.config("ticket tool", "<e.g. the production database>")
        self.assertEqual(code, sc.WARN, "a line the core interview fills still warns")

    def test_one_yes_covers_row_it_cannot_read_warns(self):
        for row, want in (("that piece of work", sc.PASS), ("that tool for the session, the ticket tool only", sc.PASS), ("whenever", sc.WARN)):
            text = COMPANY.format(ask="ticket tool", never="the production database") + f"- One yes covers: {row}\n"
            (self.root / "company" / "COMPANY.md").write_text(text, encoding="utf-8")
            code, out = run("config", "--root", str(self.root))
            self.assertEqual(code, want, out)
            self.assertEqual("One yes covers" in out, want == sc.WARN)

    def test_no_company_passes_with_blank_company_fields(self):
        text = "## Company\n\n- Name: none\n- Product, one line: <what>\n\n## Write gates\n\n- Needs a yes before any write: <ticket tool>\n"
        (self.root / "company" / "COMPANY.md").write_text(text, encoding="utf-8")
        code, out = run("config", "--root", str(self.root))
        self.assertEqual(code, sc.PASS)
        self.assertIn("no company", out)


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.inbox = Path(tempfile.mkdtemp())
        self.put("rules/a.md", "# A\n")
        self.put("team/rules/b/c.md", "# C\n")
        self.put("rules/INDEX.md", "- [a](a.md)\n- [c](../team/rules/b/c.md): covers c\n")

    def tearDown(self):
        rmtree(self.root, ignore_errors=True)
        rmtree(self.inbox, ignore_errors=True)

    def put(self, rel: str, text: str, base: Path | None = None):
        p = (base or self.root) / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(text, encoding="utf-8")

    def test_an_inbox_line_names_the_whole_file(self):
        self.put("reply.md", "x\n", self.inbox)
        self.put("in-reply.md", "x\n", self.inbox)
        self.put("MEMORY.md", "- [b](in-reply.md)\n", self.inbox)
        code, out = run("rules", "--root", str(self.root), "--inbox", str(self.inbox))
        self.assertEqual(code, sc.FAIL, out)
        self.assertIn("inbox: reply.md has no line", out)
        self.assertNotIn("in-reply.md has no line", out)
        self.put("MEMORY.md", "- [b](in-reply.md)\n- [a](./reply.md): x\n", self.inbox)
        self.assertEqual(run("rules", "--root", str(self.root), "--inbox", str(self.inbox))[0], sc.PASS)

    def test_every_file_indexed_passes(self):
        code, out = run("rules", "--root", str(self.root))
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("2 rules files", out)

    def test_file_with_no_index_line_fails(self):
        self.put("team/rules/b/d.md", "# D\n")
        code, out = run("rules", "--root", str(self.root))
        self.assertEqual(code, sc.FAIL)
        self.assertIn("team/rules/b/d.md: no index line", out)

    def test_exempt_files_need_no_line(self):
        for rel in ("rules/README.md", "rules/lessons.md", "rules/a.full.md", "rules/archive/old.md",
                    "drafts/rules/x.md"):
            self.put(rel, "x\n")
        self.assertEqual(run("rules", "--root", str(self.root))[0], sc.PASS)

    def test_link_in_a_code_block_is_not_an_index_line(self):
        self.put("rules/e.md", "# E\n")
        self.put("rules/INDEX.md", "- [a](a.md)\n- [c](../team/rules/b/c.md)\n```\n[e](e.md)\n```\n")
        self.assertEqual(run("rules", "--root", str(self.root))[0], sc.FAIL)

    def test_inbox_rule_with_no_memory_line_fails(self):
        self.put("one.md", "rule\n", self.inbox)
        self.put("two.md", "rule\n", self.inbox)
        self.put("MEMORY.md", "- [One](one.md): first\n", self.inbox)
        code, out = run("rules", "--root", str(self.root), "--inbox", str(self.inbox))
        self.assertEqual(code, sc.FAIL)
        self.assertIn("inbox: two.md has no line in MEMORY.md", out)
        self.assertNotIn("one.md has no line", out)

    def test_inbox_rule_linked_from_the_home_claude_md_loads(self):
        from unittest import mock
        self.put("one.md", "rule\n", self.inbox)
        self.put("MEMORY.md", "# Index\n", self.inbox)
        home = Path(tempfile.mkdtemp())
        self.addCleanup(rmtree, home, ignore_errors=True)
        for text, want in ((f"- [One](C:/x/{self.inbox.name}/one.md): first\n", sc.PASS), ("- [One](C:/other/one.md)\n", sc.FAIL)):
            (home / "CLAUDE.md").write_text(text, encoding="utf-8")
            with mock.patch.object(sc.pathlib.Path, "home", return_value=home):
                self.assertEqual(run("rules", "--root", str(self.root), "--inbox", str(self.inbox))[0], want, text)

    def test_inbox_with_no_index_fails(self):
        self.put("one.md", "rule\n", self.inbox)
        code, out = run("rules", "--root", str(self.root), "--inbox", str(self.inbox))
        self.assertEqual(code, sc.FAIL)
        self.assertIn("none of its 1 rules load", out)

    def test_inbox_from_environment(self):
        self.put("one.md", "rule\n", self.inbox)
        self.put("MEMORY.md", "- [One](one.md)\n", self.inbox)
        old = sc.os.environ.get("PM_BRAIN_INBOX")
        sc.os.environ["PM_BRAIN_INBOX"] = str(self.inbox)
        try:
            code, out = run("rules", "--root", str(self.root))
        finally:
            if old is None:
                sc.os.environ.pop("PM_BRAIN_INBOX", None)
            else:
                sc.os.environ["PM_BRAIN_INBOX"] = old
        self.assertEqual(code, sc.PASS, out)
        self.assertIn("inbox 1 rules", out)

    def test_nothing_to_check_skips(self):
        empty = Path(tempfile.mkdtemp())
        try:
            self.assertEqual(run("rules", "--root", str(empty))[0], sc.SKIP)
        finally:
            rmtree(empty, ignore_errors=True)


class SelftestShTest(unittest.TestCase):
    """selftest.sh itself, with stand-ins for python, node and claude on PATH: each step only prints its command."""

    def setUp(self):
        self.bash = git_bash()
        if not self.bash:
            self.skipTest("no bash to run selftest.sh")
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(rmtree, self.root, ignore_errors=True)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.fake("python", 'echo "ran $*"')
        for d in ("person", "company"):
            (self.root / "mine" / d).mkdir(parents=True)

    def fake(self, name: str, body: str):
        f = self.bin / name
        f.write_bytes(f"#!/bin/sh\n{body}\n".encode("utf-8"))
        f.chmod(0o755)

    def selftest(self, *args: str) -> tuple[int, str]:
        # only the stand-ins and the shell's own tools: no real py, python3 or node
        path = os.pathsep.join([str(self.bin), str(Path(self.bash).parent)] + ([] if os.name == "nt" else ["/usr/bin", "/bin"]))
        for name in ("py", "python3"):
            if not (self.bin / name).exists():
                self.fake(name, "exit 49")   # what the Windows Store stub does
        r = subprocess.run([self.bash, str(HERE.parent / "selftest.sh"), *args], cwd=self.root, capture_output=True,
                           text=True, encoding="utf-8", env={**os.environ, "PATH": path})
        return r.returncode, r.stdout + r.stderr

    def test_a_python3_that_does_not_run_falls_back_to_python(self):
        code, out = self.selftest("--brain", str(self.root / "mine"))
        self.assertIn("ran ", out)
        self.assertEqual(code, 0, out)

    def test_relative_brain_and_inbox_are_the_callers(self):
        (self.root / "box").mkdir()
        code, out = self.selftest("--brain", "mine", "--inbox", "box")
        self.assertNotIn("is not a folder", out)
        self.assertRegex(out, r"--inbox (?:/|[A-Za-z]:)[^\n]*/box")
        self.assertEqual(code, 0, out)

    def test_a_node_that_cannot_run_ts_skips_the_loader(self):
        self.fake("python3", 'echo "ran $*"')
        self.fake("node", 'case "$1" in --version) echo v20.1.0; exit 0;; esac\necho ERR_UNKNOWN_FILE_EXTENSION; exit 1')
        code, out = self.selftest("--brain", str(self.root / "mine"))
        self.assertRegex(out, r"(?m)^loader +SKIP")
        self.assertEqual(code, 0, out)

    def test_quick_leaves_out_only_the_unit_tests(self):
        self.fake("python3", 'echo "ran $*"')
        code, out = self.selftest("--quick")
        self.assertNotIn("selftest_checks.py tests", out)
        self.assertRegex(out, r"(?m)^tests +SKIP")
        for row in ("structure", "config", "leaks", "rules"):
            self.assertRegex(out, rf"(?m)^{row} +PASS")
        self.assertEqual(code, 0, out)
        self.assertIn("selftest_checks.py tests", self.selftest()[1])

    def test_baseline_writes_outside_the_brain(self):
        self.fake("python3", 'echo "ran $*"')
        self.fake("claude", "exit 0")
        _code, out = self.selftest("--baseline")
        m = re.search(r"baseline\.py all --out (\S+)", out)
        self.assertTrue(m, out)
        self.assertRegex(m.group(1), r"^(?:/|[A-Za-z]:)", "a path of its own, never one in the brain")


class PluginTestSkipTest(unittest.TestCase):
    """claude plugin test runs only on mods whose hooks/hooks.json names modules."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for name, hooks in (("withmods", '{"modules":["./register.ts"]}'),
                            ("cmdonly", '{"hooks":{"Stop":[{"hooks":[{"type":"command","command":"true"}]}]}}'),
                            ("emptymods", '{"modules":[]}'),
                            ("nohooks", None)):
            d = self.root / "core" / "mods" / name
            (d / ".claude-plugin").mkdir(parents=True)
            (d / ".claude-plugin" / "plugin.json").write_text('{"name":"%s"}' % name, encoding="utf-8")
            if hooks is not None:
                (d / "hooks").mkdir()
                (d / "hooks" / "hooks.json").write_text(hooks, encoding="utf-8")
        self.calls = []
        self.old_run, self.old_which = sc.subprocess.run, sc.shutil.which

        def fake_run(cmd, **kw):
            self.calls.append(cmd)
            return sc.subprocess.CompletedProcess(cmd, 0, "", "")
        sc.subprocess.run = fake_run
        sc.shutil.which = lambda name: "claude-fake"

    def tearDown(self):
        sc.subprocess.run, sc.shutil.which = self.old_run, self.old_which
        rmtree(self.root, ignore_errors=True)

    def test_only_the_mod_with_modules_is_tested(self):
        code, out = run("tests", "--root", str(self.root))
        self.assertEqual(code, sc.PASS, out)
        tested = [Path(c[-1]).name for c in self.calls if c[1:3] == ["plugin", "test"]]
        self.assertEqual(tested, ["withmods"])
        for name in ("cmdonly", "emptymods", "nohooks"):
            self.assertIn(f"core/mods/{name}: claude plugin test skipped", out)
        self.assertIn("1 test runs, 0 failed", out)

    def test_no_claude_cli_skips_mod_tests_and_still_runs_the_rest(self):
        sc.shutil.which = lambda name: None
        t = self.root / "core" / "scripts" / "tests"
        t.mkdir(parents=True)
        (t / "test_x.py").write_text("print('ok')\n", encoding="utf-8")
        code, out = run("tests", "--root", str(self.root))
        self.assertEqual(code, sc.PASS, out)
        self.assertEqual([c for c in self.calls if c[1:3] == ["plugin", "test"]], [])
        self.assertIn("claude CLI not on PATH: claude plugin test skipped for 1 mods (core/mods/withmods)", out)
        self.assertIn("1 test runs, 0 failed, 1 mod tests skipped (no claude CLI)", out)

    def test_no_claude_cli_and_nothing_else_is_a_skip(self):
        sc.shutil.which = lambda name: None
        code, out = run("tests", "--root", str(self.root))
        self.assertEqual(code, sc.SKIP, out)
        self.assertIn("1 mod tests skipped (no claude CLI), nothing else to run", out)

    def test_hook_modules_reads_the_list(self):
        mods = self.root / "core" / "mods"
        self.assertEqual(sc.hook_modules(mods / "withmods"), ["./register.ts"])
        self.assertEqual(sc.hook_modules(mods / "cmdonly"), [])
        self.assertEqual(sc.hook_modules(mods / "nohooks"), [])
        (mods / "cmdonly" / "hooks" / "hooks.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(sc.hook_modules(mods / "cmdonly"), [])


if __name__ == "__main__":
    unittest.main()
