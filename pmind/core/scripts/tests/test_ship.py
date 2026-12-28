"""Tests for core/scripts/ship.py and core/templates/kinds/.
Run: py -3 core/scripts/tests/test_ship.py   (python3 on Mac and Linux)

Each case builds a made-up brain in a temp folder: a brain.config.json, a company layer with a
small checks.json, the fixtures from core/scripts/tests/fixtures/ship/ copied into drafts/. HOME,
USERPROFILE, the receipt store and the fire log all point into that folder, so nothing touches
the real home. PM_BRAIN_TEST_TMP, when set, is the folder the temp folders go under, and they are
kept; otherwise they go under the system temp folder and are removed after each test.
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time, unittest

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
SHIP = ENGINE / "core" / "scripts" / "ship.py"
FIX = HERE / "fixtures" / "ship"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SHIP.parent))
import ship as S  # noqa: E402
from _fixture import rmtree, template  # noqa: E402  the shipped checks.json, never a brain's own
KEEP = os.environ.get("PM_BRAIN_TEST_TMP")
R = "core/rules/writing.md § Writing"


def row(**kw):
    base = {"tiers": {"ship": "warn"}, "match": "pattern", "message": "{match}", "rule": R, "source": "test"}
    base.update(kw)
    return base


ROWS = [
    row(id="joined-bullet", patterns=[", and "], scope="bullets", message="joined: {match}"),
    row(id="bullet-words", match="logic", logic="bulletWords", tiers={"ship": "block"}),
    row(id="banlist", match="words", words=["game-changing"], tiers={"ship": "block"}),
    row(id="meta-scan", group="change", patterns=["what changed"], flags="i", scope="text", tiers={"ship": "block"}),
    row(id="meta-scan", group="names", patterns=[r"\bRobin\b"], scope="text", tiers={"ship": "block"}),
    row(id="placeholder", patterns=[r"\[NEEDS? SPECIFIC"], flags="i", scope="text", tiers={"ship": "block"}),
    row(id="vocab-unknown", match="code", **{"in": "core/scripts/ship.py"}),
    row(id="word-count", match="code", tiers={"ship": "report"}, **{"in": "core/scripts/ship.py"}),
    row(id="prd-headers", match="code", **{"in": "core/scripts/ship.py"}),
    row(id="edit-of", match="code", tiers={"ship": "block"}, **{"in": "core/scripts/ship.py"}),
]


class Brain:
    def __init__(self):
        if KEEP:
            pathlib.Path(KEEP).mkdir(exist_ok=True, parents=True)
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="ship-", dir=KEEP or None))
        self.home = self.root / "home"
        self.home.mkdir()
        self.brain = self.root / "brain"
        (self.brain / "company").mkdir(parents=True)
        (self.brain / "drafts" / "2026-11-29-views").mkdir(parents=True)
        (self.brain / "knowledge").mkdir()
        shutil.copy(FIX / "prd-template.md", self.brain / "knowledge" / "prd-template.md")
        (self.brain / "knowledge" / "terms.md").write_text("Saved Views, workspace\n", encoding="utf-8")
        (self.brain / "company" / "checks.json").write_text(json.dumps({"version": 1, "checks": ROWS}), encoding="utf-8")
        self.config = self.brain / "brain.config.json"
        self.config.write_text(json.dumps({
            "brainRoot": ".", "layers": {"company": "company"}, "draftsDir": "drafts",
            "receiptsDir": str(self.root / "receipts"), "fires": {"dir": str(self.root / "fires")},
            "people": ["Robin Reyes"], "writing": {"bulletCeiling": 40, "floorPercent": 15},
            "templates": {"prd": "knowledge/prd-template.md"}, "paths": {"productTerms": "knowledge/terms.md"},
            "checks": {}}), encoding="utf-8")

    def draft(self, name):
        d = self.brain / "drafts" / "2026-11-29-views"
        shutil.copy(FIX / name, d / name)
        if not (d / "notes.md").exists():
            shutil.copy(FIX / "notes.md", d / "notes.md")
        return d / name

    def ship(self, *args):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), PYTHONIOENCODING="utf-8")
        for var in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG", "PM_BRAIN_HOME", "CLAUDE_CONFIG_DIR"):
            env.pop(var, None)
        r = subprocess.run([sys.executable, str(SHIP), *map(str, args), "--config", str(self.config)],
                           capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(self.root))
        return r

    def shipj(self, *args):
        r = self.ship(*args, "--json")
        self.last = r
        try:
            return r.returncode, json.loads(r.stdout)
        except ValueError:
            raise AssertionError(f"no JSON: {r.stdout}\n{r.stderr}")

    def receipts(self):
        d = self.root / "receipts"
        return sorted(p.name for p in d.glob("*.json")) if d.is_dir() else []

    def fires(self):
        d = self.root / "fires"
        return [json.loads(l) for f in sorted(d.glob("*.jsonl")) for l in f.read_text("utf-8").splitlines()] if d.is_dir() else []

    def done(self):
        if not KEEP:
            rmtree(self.root, ignore_errors=True)


def ids(out, step=None):
    return [h["id"] for h in out["hits"] if step is None or h["step"] == step]


class Kinds(unittest.TestCase):
    def setUp(self):
        self.b = Brain()

    def tearDown(self):
        self.b.done()

    def test_kind_files(self):
        for kind in ("post", "ticket", "deck", "changelog", "page"):
            text = (ENGINE / "core" / "templates" / "kinds" / f"{kind}.md").read_text("utf-8")
            self.assertIn(f"kind: {kind}", text)
            self.assertIn("dest:", text)

    def test_post(self):
        f = self.b.draft("post.md")
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0, out)
        text = f.read_text("utf-8")
        self.assertIn("\n- Robin", text, "dest internal: a post keeps its bullets")
        self.assertIn("joined-bullet", ids(out))
        self.assertIn("names", ids(out), "Rboin is one letter off Robin")
        self.assertNotIn("meta-scan", ids(out), "post kind: the names row is off")
        self.assertTrue(any("abc123" in r for r in out["report"]), "meeting listed to fetch live")
        self.assertTrue(out["receipt"])
        self.assertTrue(any(f["mod"] == "ship" and f["check"] == "joined-bullet" for f in self.b.fires()))

    def test_before_takes_the_deslop_pass_named_drops(self):
        """--before runs the fact check; a fact the deslop pass cut on purpose passes with the same --allow-drop."""
        d = self.b.brain / "drafts" / "2026-11-29-views"
        before, after = d / "before.md", d / "after.md"
        before.write_text("As asked by Omar Haddad, group by launches Sunday the 21st for all tenants, and it is very good.\n",
                          encoding="utf-8")
        after.write_text("Group by launches Sunday the 21st for all tenants.\n", encoding="utf-8")
        code, out = self.b.shipj(after, "--kind", "post", "--check", "--before", before)
        self.assertIn("floor", ids(out))
        code, out = self.b.shipj(after, "--kind", "post", "--check", "--before", before, "--allow-drop", "Omar Haddad")
        self.assertNotIn("floor", ids(out), out["report"])

    def test_product_terms_file_named_in_the_report(self):
        f = self.b.draft("post.md")
        _, out = self.b.shipj(f)
        names = [r for r in out["report"] if r.startswith("names:")]
        self.assertEqual(len(names), 1)
        self.assertNotIn("paths.productTerms", names[0], "the terms file is set and found")
        (self.b.brain / "knowledge" / "terms.md").unlink()
        f.write_text(f.read_text("utf-8") + "\nOne more line, so the receipt is not reused.\n", encoding="utf-8")
        _, out = self.b.shipj(f)
        self.assertTrue(any("knowledge/terms.md, which does not exist" in r for r in out["report"]), out["report"])

    def test_ticket(self):
        f = self.b.draft("ticket.md")
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0, out)
        prd = [h for h in out["hits"] if h["id"] == "prd-headers"]
        self.assertEqual([h["match"] for h in prd], ["Success metric"])
        self.assertIn("* One click", f.read_text("utf-8"), "dest ticket: the * marker")
        self.assertTrue(any(r.startswith("review: the stress skill, type prd") for r in out["report"]))

    def test_linear_is_an_alias_for_ticket(self):
        f = self.b.draft("ticket.md")
        f.write_text(f.read_text("utf-8").replace("kind: ticket", "kind: linear"), encoding="utf-8")
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["kind"], "ticket")
        self.assertIn("* One click", f.read_text("utf-8"))

    def test_ticket_marker_from_config(self):
        cfg = json.loads(self.b.config.read_text("utf-8"))
        cfg["ticketTool"] = {"bulletMarker": "-"}
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        f = self.b.draft("ticket.md")
        f.write_text(f.read_text("utf-8").replace("- One click", "* One click"), encoding="utf-8")
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0, out)
        self.assertIn("- One click", f.read_text("utf-8"), "config bulletMarker - wins")

    def test_meeting_links_from_config(self):
        cfg = json.loads(self.b.config.read_text("utf-8"))
        cfg["meetingLinks"] = ["https://notes[.]example[.]com/m/([a-z0-9]+)"]
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        f = self.b.draft("post.md")
        f.write_text(f.read_text("utf-8").replace("meeting:abc123", "https://notes.example.com/m/zz9"),
                     encoding="utf-8")
        code, out = self.b.shipj(f)
        self.assertTrue(any("zz9" in r for r in out["report"]), out["report"])

    def test_empty_library_exits_1(self):
        (self.b.brain / "company" / "checks.json").write_text(json.dumps({"version": 1, "checks": []}),
                                                               encoding="utf-8")
        f = self.b.draft("post.md")
        r = self.b.ship(f)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("check library is empty", r.stderr)
        self.assertEqual(self.b.receipts(), [])

    def test_check_writes_no_fire_and_no_receipt(self):
        f = self.b.draft("post.md")
        before = f.read_bytes()
        code, out = self.b.shipj(f, "--check")
        self.assertTrue(out["hits"], out)
        self.assertEqual(self.b.fires(), [], "--check logs no fire")
        self.assertEqual(self.b.receipts(), [])
        self.assertEqual(f.read_bytes(), before)
        self.assertFalse((self.b.home / ".claude").exists(), "nothing under the home folder")

    def test_a_gate_turned_off_stays_off_with_no_merged_checks_file(self):
        f = self.b.draft("post.md")
        f.write_text(f.read_text("utf-8") + "\nHere is what changed.\n", encoding="utf-8")
        ids_of = lambda: [h["id"] for h in self.b.shipj(f, "--check")[1]["hits"]]
        self.assertIn("meta-scan", ids_of())
        p = self.b.home / ".claude" / "pm-brain.json"
        p.parent.mkdir()
        p.write_text(json.dumps({"brainConfig": self.b.config.as_posix(),
                                 "gates": {"publish-checks": {"state": "off", "date": "2026-11-29"}}}), encoding="utf-8")
        self.assertNotIn("meta-scan", ids_of())

    def test_fires_default_inside_the_brain(self):
        cfg = json.loads(self.b.config.read_text("utf-8"))
        del cfg["fires"]
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        self.b.shipj(self.b.draft("post.md"))
        logs = list((self.b.brain / ".pm-brain" / "mod-fires").glob("*.jsonl"))
        self.assertEqual(len(logs), 1)
        self.assertFalse((self.b.home / ".claude" / "mod-fires").exists())

    def test_deslop_rewrite_logs_one_fire_line_and_a_failed_write_changes_nothing(self):
        d = self.b.brain / "drafts" / "rewrite.md"
        text = "---\nkind: post\n---\nWe moved fast in order to ship, and in order to learn.\n"
        d.write_text(text, encoding="utf-8")
        code, out = self.b.shipj(d)
        self.assertNotIn("in order to", d.read_text("utf-8"))
        got = [{k: v for k, v in f.items() if k not in ("date", "machine", "platform")}
               for f in self.b.fires() if f["check"] == "deslop-rewrite"]
        self.assertEqual(got, [{"mod": "ship", "check": "deslop-rewrite", "answer": "warn", "detail": "in-order-to"}])
        cfg = json.loads(self.b.config.read_text("utf-8"))
        (self.b.root / "blocked").write_text("a file, so no folder can be made under it", encoding="utf-8")
        cfg["fires"] = {"dir": str(self.b.root / "blocked" / "fires")}
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        for f in self.b.root.joinpath("receipts").glob("*.json"):
            f.write_text("{}", encoding="utf-8")  # no reused receipt: the second run checks again
        d.write_text(text, encoding="utf-8")
        code2, out2 = self.b.shipj(d)
        self.assertEqual(code2, code)
        self.assertEqual(out2["hits"], out["hits"])
        self.assertEqual(d.read_text("utf-8"), text.replace("in order to", "to"))

    def test_deslop_bullet_flags_stay_without_library_rows(self):
        rows = [r for r in ROWS if r["id"] not in ("bullet-words", "joined-bullet")]
        (self.b.brain / "company" / "checks.json").write_text(json.dumps({"version": 1, "checks": rows}),
                                                               encoding="utf-8")
        d = self.b.brain / "drafts" / "long.md"
        long = " ".join(["word"] * 45)
        d.write_text("---\nkind: ticket\n---\n- " + long + "\n- The page loads, and the team checks it\n",
                     encoding="utf-8")
        code, out = self.b.shipj(d)
        self.assertIn("long-bullet", ids(out, "worklist"))
        self.assertIn("compound-bullet", ids(out, "worklist"))

    def test_post_bullet_flags_and_order(self):
        # A post's parallel items are bullets (core/skills/slack-post step 6). With dest answer the fix
        # took the markers off and the bullet flags after it saw none; now the markers stay and
        # the worklist runs on the draft before the fixes.
        rows = [r for r in ROWS if r["id"] not in ("bullet-words", "joined-bullet")]
        (self.b.brain / "company" / "checks.json").write_text(json.dumps({"version": 1, "checks": rows}),
                                                               encoding="utf-8")
        d = self.b.brain / "drafts" / "post-long.md"
        long = " ".join(["word"] * 45)
        bold = "".join(f"**Item {n}** shipped\n" for n in range(6))
        d.write_text("---\nkind: post\n---\n- " + long + "\n- The page loads, and the team checks it\n" + bold,
                     encoding="utf-8")
        code, out = self.b.shipj(d)
        wl = ids(out, "worklist")
        self.assertIn("long-bullet", wl)
        self.assertIn("compound-bullet", wl)
        self.assertIn("bold-leadins", wl, "flag_dest answer: the answer flag set")
        self.assertIn("\n- The page loads", d.read_text("utf-8"), "markers stay")
        long_line = [h["line"] for h in out["hits"] if h["id"] == "long-bullet"]
        self.assertEqual(long_line, [4], "line numbers are the lines of the file")
        steps = [r.split(":")[0] for r in out["report"]]
        self.assertLess(steps.index("worklist"), steps.index("fixes"), "worklist runs before the fixes")

    def test_bare_line_dest_still_flags_bullets(self):
        rows = [r for r in ROWS if r["id"] not in ("bullet-words", "joined-bullet")]
        (self.b.brain / "company" / "checks.json").write_text(json.dumps({"version": 1, "checks": rows}),
                                                               encoding="utf-8")
        cfg = json.loads(self.b.config.read_text("utf-8"))
        cfg["writing"]["bareLines"] = True
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        d = self.b.brain / "drafts" / "cl.md"
        d.write_text("---\nkind: changelog\n---\n- " + " ".join(["word"] * 45) + "\n", encoding="utf-8")
        code, out = self.b.shipj(d)
        self.assertNotIn("\n- ", d.read_text("utf-8"), "dest answer with Bare lines yes: the fix makes bare lines")
        self.assertIn("long-bullet", ids(out, "worklist"), "the flag still reads the bullet")

    def test_bare_lines_off_keeps_markers(self):
        # Bare lines is the owner's setting (PERSONAL.md § Writing taste); with no setting the fix keeps them.
        d = self.b.brain / "drafts" / "cl.md"
        d.write_text("---\nkind: changelog\n---\n- The page loads in one second\n", encoding="utf-8")
        self.b.shipj(d)
        self.assertIn("\n- The page loads", d.read_text("utf-8"), "Bare lines off: markers stay")

    def test_em_dash_follows_the_setting(self):
        em = chr(0x2014)
        dash = f"The page loads fast {em} one second on a cold start.\n"
        for setting, rewritten in (("allowed", False), ("avoid", False), ("zero", True)):
            cfg = json.loads(self.b.config.read_text("utf-8"))
            cfg["writing"]["emDashes"] = setting
            self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
            d = self.b.brain / "drafts" / f"dash-{setting}.md"
            d.write_text("---\nkind: changelog\n---\n" + dash, encoding="utf-8")
            code, out = self.b.shipj(d)
            self.assertEqual(em not in d.read_text("utf-8"), rewritten, setting)
            if setting == "avoid":
                self.assertIn("em-dash", ids(out, "worklist"), "avoid: flagged, not rewritten")

    def test_deck(self):
        cfg = json.loads(self.b.config.read_text("utf-8"))
        cfg["deck"] = {"slides": "4-5"}
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        f = self.b.draft("deck.md")
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0, out)
        self.assertNotIn("deck-layout", ids(out), "no word cap on slide lines")
        self.assertIn("deck-slides", ids(out), "2 slides, company/deck.md sets 4 to 5")

    def test_deck_has_no_word_cap_on_a_slide_line(self):
        long = "- " + " ".join(["word"] * 47) + "\n"
        d = self.b.brain / "drafts" / "long-deck.md"
        d.write_text("---\nkind: deck\n---\n# Deck\n\n## One\n" + long, encoding="utf-8")
        code, out = self.b.shipj(d)
        self.assertNotIn("bullet-words", ids(out))
        self.assertNotIn("long-bullet", ids(out))
        p = self.b.brain / "drafts" / "long-ticket.md"
        p.write_text("---\nkind: ticket\n---\n" + long, encoding="utf-8")
        self.assertIn("bullet-words", ids(self.b.shipj(p)[1]), "every other kind keeps the ceiling")

    def test_deck_with_no_slide_count_checks_nothing(self):
        f = self.b.draft("deck.md")
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0, out)
        self.assertNotIn("deck-slides", ids(out), "company/deck.md sets no slide count: no check")

    def test_deck_slide_count_end_to_end(self):
        """company/deck.md row -> make_config.deck_keys -> config deck.slides -> ship.py deck-slides."""
        sys.path.insert(0, str(ENGINE / "core" / "scripts"))
        import make_config
        deck_md = self.b.brain / "company" / "deck.md"
        deck_md.write_text("## Deck look\n\n- Slide count for a meeting deck: 4 to 5 (Pat, 2026-11-05: \"4-5 slides at most\")\n",
                           encoding="utf-8")
        cfg = json.loads(self.b.config.read_text("utf-8"))
        cfg["deck"] = make_config.deck_keys(deck_md)
        self.assertEqual(cfg["deck"], {"slides": "4-5"})
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        d = self.b.brain / "drafts" / "2026-11-29-views"
        for n, fires in ((7, True), (4, False), (5, False), (3, True)):
            f = d / f"deck-{n}.md"
            f.write_text("---\nkind: deck\n---\n\n# Review\n\n" + "".join(f"## Slide {i}\n\n- Point {i}\n\n" for i in range(1, n + 1)),
                         encoding="utf-8")
            code, out = self.b.shipj(f)
            self.assertEqual(code, 0, out)
            hits = [h for h in out["hits"] if h["id"] == "deck-slides"]
            self.assertEqual(bool(hits), fires, f"{n} slides")
            if fires:
                self.assertIn(f"{n} slides; this kind takes 4-5", hits[0]["message"])

    def test_changelog(self):
        f = self.b.draft("changelog.md")
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0, out)
        self.assertNotIn("meta-scan", ids(out), "changelog kind: the change row is off")
        self.assertTrue(any(r.startswith("review: the stress skill, type changelog") for r in out["report"]))

    def test_page_html_blocks(self):
        f = self.b.draft("page.html")
        before = f.read_bytes()
        code, out = self.b.shipj(f)
        self.assertEqual(code, 1)
        self.assertTrue(out["blocked"])
        self.assertIn("placeholder", ids(out, "meta"))
        self.assertEqual(f.read_bytes(), before, "HTML is never rewritten")
        self.assertEqual(self.b.receipts(), [], "no receipt on a block")

    def test_unknown_kind(self):
        d = self.b.brain / "drafts" / "x.md"
        d.write_text("---\nkind: memo\n---\ntext\n", encoding="utf-8")
        self.assertEqual(self.b.ship(d).returncode, 2)


class NotAll(unittest.TestCase):
    """A "not all" of the source: the message, the waiver, and a recheck that sees only the changed lines."""

    def setUp(self):
        self.b = Brain()
        self.addCleanup(self.b.done)

    def facts(self, text, *args):
        src = self.b.root / "source.md"
        src.write_text("Not all plans include SSO.\n", encoding="utf-8")
        f = self.b.draft("post.md")
        f.write_text("---\nkind: post\n---\n" + text, encoding="utf-8")
        _code, out = self.b.shipj(f, "--kind", "post", "--check", "--source", src, *args)
        return [h["message"] for h in out["hits"] if h["id"] == "facts"]

    def test_the_message_says_the_not_changed(self):
        found = self.facts("All plans include SSO.\n")
        self.assertEqual(len(found), 1, found)
        self.assertIn("Not all plans include SSO", found[0])
        self.assertNotIn("in none of", found[0])

    def test_the_same_allow_drop_waives_it(self):
        self.assertEqual(self.facts("All plans include SSO.\n", "--allow-drop", "all plans include sso"), [])

    def test_a_recheck_reads_the_unchanged_lines_too(self):
        text = "Plans include SSO.\n\nNot all plans include SSO.\n"
        found, _notes = S.step_facts(text, ["Not all plans include SSO.\n"], 1, [], [], set(), "warn", {}, ROWS, keep={1})
        self.assertEqual([h["message"] for h in found], [])


class Receipts(unittest.TestCase):
    def setUp(self):
        self.b = Brain()

    def tearDown(self):
        self.b.done()

    def test_reuse_unchanged(self):
        f = self.b.draft("post.md")
        self.b.shipj(f)
        fires = len(self.b.fires())
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0)
        self.assertIsNone(out["receipt"])
        self.assertTrue(any("reused" in r for r in out["report"]), out["report"])
        self.assertEqual(out["hits"], [])
        self.assertEqual(len(self.b.fires()), fires, "a reused receipt checks nothing")
        runs = [x for x in self.b.fires() if x["check"] == "ship-run"]
        self.assertEqual(len(runs), 1, "one ship-run line for the run that checked, none for the reuse")
        self.assertEqual((runs[0]["mod"], runs[0]["answer"]), ("ship", "allow"))
        self.assertIn("post.md", runs[0]["detail"])
        self.assertEqual(len(self.b.receipts()), 1)

    def test_a_byte_order_mark_stays_in_the_draft(self):
        f = self.b.draft("post.md")
        body = f.read_bytes() + b"\nWe utilize the export.\n"
        f.write_bytes(b"\xef\xbb\xbf" + body)
        self.b.shipj(f)
        self.assertEqual(f.read_bytes(), b"\xef\xbb\xbf" + body.replace(b"utilize", b"use"))

    def test_a_crlf_draft_keeps_its_line_ends_and_front_matter(self):
        f = self.b.draft("post.md")
        body = f.read_bytes().replace(b"\r\n", b"\n").replace(b"---\n", b"---\nterms: in order to utilize\n", 1) + b"\nWe utilize the export.\n"
        f.write_bytes(body.replace(b"\n", b"\r\n"))
        self.b.shipj(f)
        self.assertEqual(f.read_bytes(), body.replace(b"We utilize", b"We use").replace(b"\n", b"\r\n"))

    def test_a_failed_check_removes_the_receipt_of_that_text_only(self):
        f, other = self.b.draft("post.md"), self.b.draft("post.md").with_name("other.md")
        other.write_text(f.read_text("utf-8") + "\nDocs link here.\n", encoding="utf-8")
        kept = self.b.shipj(other)[1]["receipt"]
        sha = self.b.shipj(f)[1]["receipt"]
        before = self.b.root / "before.md"
        before.write_text(f.read_text("utf-8") + "\nThe export finishes in 47 minutes.\n", encoding="utf-8")
        code, _out = self.b.shipj(f, "--before", before, "--check")
        self.assertEqual((code, len(self.b.receipts())), (1, 2), "--check writes nothing, so it deletes nothing")
        code, out = self.b.shipj(f, "--before", before)
        self.assertEqual((code, out["sha"]), (1, sha))
        self.assertTrue(any("removed" in r for r in out["report"]), out["report"])
        self.assertEqual(self.b.receipts(), [f"{kept}.json"])
        # A text with no receipt says nothing of one, and a run that passes files it again.
        self.assertFalse(any("removed" in r for r in self.b.shipj(f, "--before", before)[1]["report"]))
        self.assertEqual(self.b.shipj(f)[1]["receipt"], sha)
        # A receipt ship.py did not write is not its to remove.
        p = self.b.root / "receipts" / f"{sha}.json"
        p.write_text(json.dumps(dict(json.loads(p.read_text("utf-8")), by="other")), encoding="utf-8")
        self.b.shipj(f, "--before", before)
        self.assertTrue(p.is_file())

    def test_changed_lines_only(self):
        f = self.b.draft("post.md")
        _c, first = self.b.shipj(f)
        old_line = [h["line"] for h in first["hits"] if h["id"] == "joined-bullet"]
        self.assertTrue(old_line)
        text = f.read_text("utf-8").rstrip("\n") + "\n- Support answers tickets, and docs link here.\n"
        f.write_text(text, encoding="utf-8")
        code, out = self.b.shipj(f)
        self.assertEqual(code, 0, out)
        self.assertTrue(any(r.startswith("recheck: 1 changed line") for r in out["report"]), out["report"])
        # a count is compared with its list on every run: line 7 says 12 over the list that just grew
        lines = {h["line"] for h in out["hits"] if h["line"] and not h["message"].startswith("count:")}
        n = len(text.rstrip("\n").split("\n"))
        self.assertEqual(lines, {n}, "only the new line is re-checked")
        self.assertEqual(len(self.b.receipts()), 2)

    def test_changed_checks_recheck_every_line(self):
        # A receipt's line list counts only under the rows it was made with: a rule added since then
        # reaches the lines that did not change.
        f = self.b.draft("post.md")
        self.b.shipj(f)
        word = "Support"
        f.write_text(f.read_text("utf-8").rstrip("\n") + "\n- Support answers tickets.\n", encoding="utf-8")
        self.b.shipj(f)
        n = len(f.read_text("utf-8").rstrip("\n").split("\n"))
        rows = ROWS + [row(id="added-rule", match="words", words=[word], tiers={"ship": "block"})]
        (self.b.brain / "company" / "checks.json").write_text(json.dumps({"version": 1, "checks": rows}), encoding="utf-8")
        f.write_text(f.read_text("utf-8") + "- Docs link here.\n", encoding="utf-8")
        code, out = self.b.shipj(f)
        self.assertIn(n, [h["line"] for h in out["hits"] if h["id"] == "added-rule"], out["report"])
        self.assertEqual(code, 1, out)
        self.assertFalse([r for r in out["report"] if r.startswith("recheck:")], out["report"])

    def test_a_changed_source_is_checked_again(self):
        f = self.b.draft("post.md")
        self.b.shipj(f)
        notes = f.parent / "notes.md"
        notes.write_text(notes.read_text("utf-8").replace("12", "17"), encoding="utf-8")
        _code, out = self.b.shipj(f)
        self.assertFalse(any("reused" in r for r in out["report"]), out["report"])
        self.assertTrue(any(h["id"] == "facts" and h["match"].startswith("12") for h in out["hits"]), out["hits"])

    def test_a_relative_store_is_under_the_brain_root(self):
        cfg = json.loads(self.b.config.read_text("utf-8"))
        cfg["receiptsDir"] = ".pm-brain/receipts"
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        _code, out = self.b.shipj(self.b.draft("post.md"))  # run from another folder than the brain
        self.assertTrue((self.b.brain / ".pm-brain" / "receipts" / f"{out['receipt']}.json").is_file())

    def test_prune_30_days(self):
        store = self.b.root / "receipts"
        store.mkdir()
        old = store / ("a" * 64 + ".json")
        old.write_text("{}", encoding="utf-8")
        t = time.time() - 31 * 86400
        os.utime(old, (t, t))
        f = self.b.draft("post.md")
        self.b.shipj(f, "--check")
        self.assertTrue(old.exists(), "--check writes nothing, so it deletes nothing")
        self.b.shipj(f)
        self.assertFalse(old.exists())


class EditOf(unittest.TestCase):
    def setUp(self):
        self.b = Brain()
        self.src = self.b.root / "source.md"
        self.src.write_text("# Doc\n\n## Intro\n\nAlpha line.\n\n## Plan\n\nBeta line.\nGamma line.\n",
                            encoding="utf-8")
        self.d = self.b.brain / "drafts" / "edit.md"

    def tearDown(self):
        self.b.done()

    def write(self, body):
        self.d.write_text("---\nkind: post\n---\n" + body, encoding="utf-8")

    def test_part_and_section(self):
        # Changed: line 9 (in Plan, pointed at) and line 5 (Intro, not pointed at).
        self.write("# Doc\n\n## Intro\n\nAlpha line edited.\n\n## Plan\n\nBeta line rewritten.\nGamma line.\n")
        code, out = self.b.shipj(self.d, "--edit-of", self.src, "--part", "7-10")
        edits = [h for h in out["hits"] if h["id"] == "edit-of"]
        self.assertEqual(code, 1, "edit-of is a block")
        self.assertEqual(len(edits), 1)
        self.assertIn("Alpha line edited", edits[0]["match"])
        code, out = self.b.shipj(self.d, "--edit-of", self.src, "--section", "Plan")
        self.assertEqual([h["match"] for h in out["hits"] if h["id"] == "edit-of"], ["Alpha line edited."])

    def test_no_edit_of_row_warns(self):
        # With no edit-of row in the library the code default is a warn, not a block.
        f = self.b.brain / "company" / "checks.json"
        f.write_text(json.dumps({"version": 1, "checks": [r for r in ROWS if r["id"] != "edit-of"]}), encoding="utf-8")
        self.write("# Doc\n\n## Intro\n\nAlpha line edited.\n\n## Plan\n\nBeta line.\nGamma line.\n")
        code, out = self.b.shipj(self.d, "--edit-of", self.src, "--section", "Plan")
        edits = [h for h in out["hits"] if h["id"] == "edit-of"]
        self.assertEqual(len(edits), 1)
        self.assertNotEqual(edits[0].get("answer", edits[0].get("tier")), "block")

    def test_inside_only_passes(self):
        self.write("# Doc\n\n## Intro\n\nAlpha line.\n\n## Plan\n\nBeta line rewritten.\nGamma line.\nDelta line.\n")
        code, out = self.b.shipj(self.d, "--edit-of", self.src, "--section", "Plan")
        self.assertEqual(code, 0, out)
        self.assertNotIn("edit-of", ids(out))

    def test_no_part_lists_all(self):
        self.write("# Doc\n\n## Intro\n\nAlpha line edited.\n\n## Plan\n\nBeta line.\n")
        code, out = self.b.shipj(self.d, "--edit-of", self.src)
        msgs = [h["message"] for h in out["hits"] if h["id"] == "edit-of"]
        self.assertEqual(len(msgs), 2, msgs)
        self.assertTrue(any(m.startswith("deleted") for m in msgs))


class Measured(unittest.TestCase):
    """ship.py runs artifact_gate.py's measured code rows (ai-voice/measured) in its checks step."""

    def setUp(self):
        self.b = Brain()

    def tearDown(self):
        self.b.done()

    def page(self, rows):
        (self.b.brain / "company" / "checks.json").write_text(json.dumps({"version": 1, "checks": rows}),
                                                               encoding="utf-8")
        d = self.b.brain / "drafts" / "2026-11-29-views" / "note.md"
        d.write_text("---\nkind: page\ngoes_to: the wiki\n---\n"
                     "We ship the page today. We test the page first. We send it after the test.\n",
                     encoding="utf-8")
        return d

    def test_measured_row_runs(self):
        measured = row(id="ai-voice", group="measured", match="code", message="measured voice",
                       **{"in": "core/scripts/artifact_gate.py"})
        code, out = self.b.shipj(self.page(ROWS + [measured]))
        self.assertEqual(code, 0, out)
        got = [h for h in out["hits"] if h["id"] == "ai-voice"]
        self.assertEqual(len(got), 1, out["hits"])
        self.assertTrue(got[0]["match"].startswith("SAME_START"), got[0])
        self.assertEqual(got[0]["line"], 5, "line numbers count the front matter")
        self.assertTrue(any(f["mod"] == "ship" and f["check"] == "ai-voice" for f in self.b.fires()))

    def test_no_measured_row_no_hit(self):
        code, out = self.b.shipj(self.page(ROWS))
        self.assertEqual(code, 0, out)
        self.assertNotIn("ai-voice", ids(out))


class Sent(unittest.TestCase):
    def setUp(self):
        self.b = Brain()

    def tearDown(self):
        self.b.done()

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.b.brain), *a], capture_output=True, text=True, check=True)

    def test_sent_on_temp_clone(self):
        f = self.b.draft("post.md")
        self.b.shipj(f)
        origin = self.b.brain
        self.git("init", "-q")
        self.git("-c", "user.email=t@example.com", "-c", "user.name=t", "add", "--", ".")
        self.git("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "init")
        clone = self.b.root / "clone"
        # core.autocrlf=false: with no global git config (selftest's temp HOME), Git for Windows'
        # system default (true) checks the draft out with CRLF, a new sha with no receipt
        subprocess.run(["git", "clone", "-q", "-c", "core.autocrlf=false", str(origin), str(clone)],
                       check=True, capture_output=True)
        cfg = json.loads((clone / "brain.config.json").read_text("utf-8"))
        cfg["paths"]["workLog"] = "knowledge/work-log.md"
        (clone / "brain.config.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.b.config = clone / "brain.config.json"
        draft = clone / "drafts" / "2026-11-29-views" / "post.md"
        r = self.b.ship(draft, "--sent")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(draft.exists())
        moved = clone / "archive" / "drafts" / "2026-11-29-views" / "post.md"
        self.assertTrue(moved.is_file())
        log = (clone / "knowledge" / "work-log.md").read_text("utf-8").splitlines()
        self.assertEqual(len(log), 1)
        self.assertIn("sent post to #launches", log[0])
        self.assertIn("receipt ", log[0])
        self.assertNotIn("receipt none", log[0], "the shipped text kept its receipt")
        st = subprocess.run(["git", "-C", str(clone), "status", "--porcelain"], capture_output=True, text=True).stdout
        self.assertIn("R  drafts/2026-11-29-views/post.md -> archive/drafts/2026-11-29-views/post.md", st)
        self.assertIn("A  knowledge/work-log.md", st)
        self.assertTrue((origin / "drafts" / "2026-11-29-views" / "post.md").is_file(), "origin untouched")
        self.assertIn("commit by path", r.stdout)

    def test_sent_with_a_work_log_per_machine_or_outside_the_brain(self):
        outside = self.b.root / "logs" / "work.md"
        for i, value in enumerate(({"windows": "knowledge/log.md", "mac": "knowledge/log.md"}, str(outside))):
            cfg = json.loads(self.b.config.read_text("utf-8"))
            cfg["paths"]["workLog"] = value
            self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
            f = self.b.brain / "drafts" / f"p{i}.md"
            f.write_text("---\nkind: post\n---\n\nShort note.\n", encoding="utf-8")
            r = self.b.ship(f, "--sent")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertFalse(f.exists())
        self.assertIn("p0.md", (self.b.brain / "knowledge" / "log.md").read_text("utf-8"))
        self.assertIn("p1.md", outside.read_text("utf-8"))

    def test_sent_outside_drafts(self):
        d = self.b.brain / "knowledge" / "x.md"
        d.write_text("---\nkind: post\n---\nx\n", encoding="utf-8")
        self.assertEqual(self.b.ship(d, "--sent").returncode, 2)


class StarterLibrary(unittest.TestCase):
    """The company/checks.json the engine ships: its rules resolve here, and it blocks a raw draft."""

    def test_rules_resolve_in_the_engine(self):
        sys.path.insert(0, str(ENGINE / "core" / "scripts"))
        import make_config  # noqa: E402
        rows = json.loads((template("company/checks.json")).read_text("utf-8"))["checks"]
        self.assertTrue(rows)
        for r in rows:
            rel, _, section = (x.strip() for x in r["rule"].partition("§"))
            f = ENGINE / rel
            self.assertTrue(f.is_file(), r["rule"])
            self.assertTrue(make_config.section_found(f, f.read_text("utf-8"), section), r["rule"])

    def test_the_prd_kickoff_line_passes_and_other_change_talk_does_not(self):
        b = Brain()
        try:
            shutil.copy(template("company/checks.json"), b.brain / "company" / "checks.json")
            d = b.brain / "knowledge" / "spec.md"
            for line in ("none", "dropped phone sync on 2026-12-10, no longer needed by the pilot"):
                d.write_text(f"# Offline edits\n\nChanges since kickoff: {line}\n\n## Why\nTwo accounts lost edits.\n",
                             encoding="utf-8")
                code, out = b.shipj(d, "--kind", "page", "--check")
                self.assertEqual((code, ids(out, "meta")), (0, []), out)
            d.write_text("# Offline edits\n\nChanges since last week: none\n", encoding="utf-8")
            code, out = b.shipj(d, "--kind", "page", "--check")
            self.assertEqual((code, ids(out, "meta")), (1, ["meta-scan"]), out)
        finally:
            b.done()

    def test_blocks_a_raw_draft(self):
        b = Brain()
        try:
            shutil.copy(template("company/checks.json"), b.brain / "company" / "checks.json")
            d = b.brain / "drafts" / "raw.md"
            d.write_text("---\nkind: post\n---\n\nTODO: the export ships Monday (draft v2).\nHope this helps!\n",
                         encoding="utf-8")
            code, out = b.shipj(d, "--check")
            self.assertEqual(code, 1, out)
            blocked = {(h["id"], h["match"]) for h in out["hits"] if h["answer"] == "block"}
            self.assertIn(("placeholder", "TODO"), blocked)
            self.assertIn(("meta-scan", "draft v2"), blocked)
            self.assertIn(("meta-scan", "Hope this helps"), blocked)
        finally:
            b.done()


class PrdTemplate(unittest.TestCase):
    """prd-headers reads which template sections are optional, and a PRD's ## sections are not
    bold-leadins. The engine's own core/templates/prd.md must pass its own header check."""

    BODY = {
        "DESIRED OUTCOME": "No one loses work they did offline.",
        "USER STORY": "1. A designer edits a brief offline\n2. The note keeps both versions",
        "WHY": "Two accounts lost offline edits in one week.",
        "WHAT": "* Save the second edit as a conflict copy next to the note",
        "HOW": "Keep the losing edit and write it as a new note in the same space.",
        "SUCCESS CRITERIA": "* An edit made offline is never lost",
        "SUCCESS METRIC": "Number of conflict copies per week, across all customers.",
        "OUT OF SCOPE": "* Phone sync, next milestone",
        "OPEN QUESTIONS": "* Does a conflict copy count toward the note limit?",
    }

    def setUp(self):
        self.b = Brain()
        shutil.copy(ENGINE / "core" / "templates" / "prd.md", self.b.brain / "knowledge" / "prd-template.md")

    def tearDown(self):
        self.b.done()

    def prd(self, sections, prd_flag=True):
        d = self.b.brain / "drafts" / "prd.md"
        head = "---\nkind: ticket\n" + ("prd: true\n" if prd_flag else "") + "---\n\n# Offline edits\n\n"
        d.write_text(head + "\n\n".join(f"## {s}\n{self.BODY[s]}" for s in sections) + "\n", encoding="utf-8")
        return d

    def missing(self, out):
        return sorted(h["match"] for h in out["hits"] if h["id"] == "prd-headers")

    def test_optional_sections_not_required(self):
        code, out = self.b.shipj(self.prd(["DESIRED OUTCOME", "WHY", "WHAT", "HOW", "SUCCESS CRITERIA"]), "--check")
        self.assertEqual(self.missing(out), [], out["report"])
        note = next(r for r in out["report"] if r.startswith("prd-headers:"))
        # The draft writes ALL CAPS against the template's Sentence case: any case matches.
        for opt in ("User story", "Success metric", "Out of scope", "Open questions"):
            self.assertIn(opt, note)

    def test_required_section_still_flagged(self):
        code, out = self.b.shipj(self.prd(["DESIRED OUTCOME", "WHAT", "HOW", "SUCCESS CRITERIA"]), "--check")
        self.assertEqual(self.missing(out), ["Why"])

    def test_auto_mode_counts_optional_sections(self):
        code, out = self.b.shipj(self.prd(["DESIRED OUTCOME", "WHY", "WHAT", "HOW", "SUCCESS CRITERIA"],
                                          prd_flag=False), "--check")
        self.assertTrue(any(r.startswith("prd-headers: 5 of 9") for r in out["report"]), out["report"])

    def test_config_optional_adds_a_section(self):
        cfg = json.loads(self.b.config.read_text("utf-8"))
        cfg["gate"] = {"prd": {"optional": ["HOW"]}}
        self.b.config.write_text(json.dumps(cfg), encoding="utf-8")
        code, out = self.b.shipj(self.prd(["DESIRED OUTCOME", "WHY", "WHAT", "SUCCESS CRITERIA"]), "--check")
        self.assertEqual(self.missing(out), [])

    def test_template_marks(self):
        sys.path.insert(0, str(ENGINE / "core" / "scripts"))
        import ship
        secs = dict(ship.template_sections((ENGINE / "core" / "templates" / "prd.md").read_text("utf-8")))
        self.assertEqual([n for n, o in secs.items() if not o],
                         ["Desired outcome", "Why", "What", "How", "Success criteria"])
        self.assertEqual(list(secs)[-1], "Open questions")

    def test_prd_headings_not_bold_leadins(self):
        code, out = self.b.shipj(self.prd(list(self.BODY)), "--check")
        self.assertNotIn("bold-leadins", ids(out), out["hits"])

    def test_non_prd_ticket_headings_still_flagged(self):
        d = self.b.brain / "drafts" / "issue.md"
        d.write_text("---\nkind: ticket\n---\n\n" + "\n".join(f"## Part {n}\nShort line {n}.\n" for n in range(8)),
                     encoding="utf-8")
        code, out = self.b.shipj(d, "--check")
        self.assertIn("bold-leadins", ids(out), out["hits"])


class Claims(unittest.TestCase):
    """deslop_facts.claim_problems runs in the facts step: a count that does not match its list."""

    def setUp(self):
        self.b = Brain()

    def tearDown(self):
        self.b.done()

    def test_a_line_added_under_a_count_is_compared_on_a_recheck(self):
        d = self.b.brain / "drafts" / "post.md"
        body = "---\nkind: post\n---\n\nWe heard this in 3 calls:\n\n- Alpha call\n- Beta call\n- Gamma call\n"
        d.write_text(body, encoding="utf-8")
        code, out = self.b.shipj(d)
        self.assertEqual(code, 0, out)
        self.assertFalse([h for h in out["hits"] if h["message"].startswith("count:")], out["hits"])
        d.write_text(d.read_text("utf-8").rstrip("\n") + "\n- Delta call\n", encoding="utf-8")
        code, out = self.b.shipj(d)
        self.assertTrue(any(r.startswith("recheck:") for r in out["report"]), out["report"])
        self.assertTrue([h for h in out["hits"] if h["message"].startswith("count: says 3")], out["hits"])

    def test_count_mismatch_is_a_facts_hit(self):
        d = self.b.brain / "drafts" / "post.md"
        d.write_text("---\nkind: post\n---\n\nWe heard it on 3 calls (Northwind, Globex).\n", encoding="utf-8")
        code, out = self.b.shipj(d, "--check")
        msgs = [h["message"] for h in out["hits"] if h["id"] == "facts"]
        self.assertTrue(any(m.startswith("count: says 3") for m in msgs), out["hits"])


class Pointer(unittest.TestCase):
    """The --register pointer is found in brain-config.ts pointerFiles order: PM_BRAIN_HOME/.claude,
    else CLAUDE_CONFIG_DIR, else ~/.claude; then ~/.claude. ship.py and deslop.py read it the same way."""

    def setUp(self):
        self.b = Brain()
        self.cfg = self.b.root / "cfgdir"
        self.given = self.b.root / "given"

    def tearDown(self):
        self.b.done()

    def find(self, **env):
        base = dict(os.environ, HOME=str(self.b.home), USERPROFILE=str(self.b.home), PYTHONIOENCODING="utf-8")
        for var in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG", "PM_BRAIN_HOME", "CLAUDE_CONFIG_DIR"):
            base.pop(var, None)
        base.update(env)
        code = ("import sys, pathlib; sys.path.insert(0, sys.argv[1]); import ship, deslop; "
                "a = ship.find_config(None, pathlib.Path(sys.argv[2])); b = deslop.find_config(sys.argv[2]); "
                "print(a); print(b)")
        r = subprocess.run([sys.executable, "-c", code, str(SHIP.parent), str(self.b.root / "x.md")],
                           capture_output=True, text=True, encoding="utf-8", env=base, cwd=str(self.b.root))
        lines = r.stdout.split("\n")
        self.assertEqual(lines[0], lines[1], r.stderr)
        return lines[0]

    def point(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "pm-brain.json").write_text(json.dumps({"brainConfig": str(self.b.config)}), encoding="utf-8")

    def test_none(self):
        self.assertEqual(self.find(), "None")

    def test_home_pointer(self):
        self.point(self.b.home / ".claude")
        self.assertEqual(self.find(), str(self.b.config.resolve()))

    def test_claude_config_dir(self):
        self.point(self.cfg)
        self.assertEqual(self.find(CLAUDE_CONFIG_DIR=str(self.cfg)), str(self.b.config.resolve()))
        self.assertEqual(self.find(), "None")

    def test_pm_brain_home_wins_over_config_dir(self):
        self.point(self.given / ".claude")
        self.assertEqual(self.find(PM_BRAIN_HOME=str(self.given), CLAUDE_CONFIG_DIR=str(self.cfg)),
                         str(self.b.config.resolve()))


if __name__ == "__main__":
    unittest.main(verbosity=1)
