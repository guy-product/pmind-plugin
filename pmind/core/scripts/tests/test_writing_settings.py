"""The owner's writing settings drive the engine's rules: company/checks.json em dash, emoji,
exclamation and never-words rows, deslop.py rewrites and flags, and the deslop_facts.py verify floor.
Nothing here is one person's taste: the defaults are neutral (PERSONAL.md § Writing taste)."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ENGINE = HERE.parents[2]
sys.path.insert(0, str(ENGINE / "core" / "scripts"))
sys.path.insert(0, str(ENGINE / "core" / "scripts" / "checks"))
sys.path.insert(0, str(HERE))
from _fixture import template  # noqa: E402
import deslop as D  # noqa: E402
import deslop_facts as V  # noqa: E402  (the tightening guard)
import lib  # noqa: E402

DASH = "Coverage is partial — four calendars return nothing.\n"


class CheckRows(unittest.TestCase):
    # The shipped starter rows, never a brain's own company/checks.json (setup and the owner grow it).
    rows = lib.load_checks(template("company/checks.json"))

    def hits(self, text, place, writing):
        cfg = None if writing is None else {"writing": writing}
        return [(h["id"], h["group"], h["answer"]) for h in lib.run_checks(self.rows, text, place, config=cfg)
                if h["id"] in ("em-dash", "never-words", "exclamation") or h["group"] == "emoji"]

    def test_em_dash_rows_follow_the_setting(self):
        for place in ("reply", "ship", "send"):
            self.assertEqual(self.hits(DASH, place, None), [], f"{place}: no setting, no em dash row")
            self.assertEqual(self.hits(DASH, place, {"emDashes": "allowed"}), [], place)
            self.assertEqual(self.hits(DASH, place, {"emDashes": "avoid"}), [("em-dash", "emdash-avoid", "warn")], place)
            self.assertEqual(self.hits(DASH, place, {"emDashes": "zero"}), [("em-dash", "emdash", "block")], place)

    def test_em_dash_hits_after_bold_code_punctuation_and_other_letters(self):
        d = "\u2014"
        for t in (f"word {d} word", f"word{d}word", f'"word" {d} (word)', "word &mdash; word",
                  f"- **Cache** {d} stores the result", f"1. *Cache* {d} **stores** the result",
                  f"[docs](https://example.com/a/very/long/path/to/a/page) {d} read them",
                  f"`foo()` {d} runs it", f"- `foo()` {d} runs it", f"Run it {d} `npm test`", f"`a` {d} `b`",
                  f"It works! {d} but slowly", f"done. {d} next", f"caf\u00e9 {d} open",
                  f"\u05e9\u05dc\u05d5\u05dd {d} \u05e2\u05d5\u05dc\u05dd", f"Shipped \U0001F389 {d} enjoy",
                  f"| **Cache** {d} stores it | yes |"):
            for place in ("reply", "ship", "send"):
                for setting, want in (("zero", ("em-dash", "emdash", "block")),
                                      ("avoid", ("em-dash", "emdash-avoid", "warn"))):
                    got = self.hits(t, place, {"emDashes": setting, "emoji": "allowed"})
                    self.assertEqual(got, [want], (t, place, setting))

    def test_em_dash_passes_an_empty_cell_a_leading_dash_and_code(self):
        d = "\u2014"
        for t in (f"| a | {d} | b |", f"| a  |   {d}   |   {d}   |", f"|{d}|{d}|", f"| `a` | {d} |", f"{d} Author",
                  f"> {d} Author", f"*{d} Author*", f"- {d}", f"`a {d} b` stays in code", f"```\na {d} b\n```",
                  "well-known, a -- b, 10\u201320"):
            for place in ("reply", "ship", "send"):
                self.assertEqual(self.hits(t, place, {"emDashes": "zero"}), [], (t, place))

    def test_spaced_hyphen_only_when_zero(self):
        t = "The scheduler reads the log - then stops.\n"
        self.assertEqual(self.hits(t, "ship", {"emDashes": "allowed"}), [])
        self.assertEqual(self.hits(t, "ship", {"emDashes": "zero"}), [("em-dash", "spaced-hyphen", "block")])
        self.assertEqual(len(self.hits("\u05d4\u05d9\u05d5\u05dd - \u05de\u05d7\u05e8\n", "ship", {"emDashes": "zero"})), 1, "any alphabet")
        self.assertEqual(self.hits("Rows 10 - 20\n", "ship", {"emDashes": "zero"}), [])

    def test_emoji_exclamation_and_own_words(self):
        t = "We shipped it! \U0001F389 Time to circle back.\n"
        self.assertEqual(self.hits(t, "ship", None), [("meta-scan", "emoji", "block")], "emoji none is the default")
        self.assertEqual(self.hits(t, "ship", {"emoji": "allowed"}), [])
        got = self.hits(t, "ship", {"emoji": "allowed", "exclamation": "none", "neverWords": ["circle back"]})
        self.assertEqual(got, [("never-words", "", "warn"), ("exclamation", "", "warn")])

    def test_no_personal_word_in_the_ai_tell_rows(self):
        ai = next(r for r in self.rows if r["id"] == "meta-scan" and r.get("group") == "ai")
        self.assertNotIn("here.s", ai["patterns"][0], "\"here's\" is a taste, not an AI tell: Words I never use")


class Deslop(unittest.TestCase):
    def test_defaults_touch_no_dash_marker_or_period(self):
        text = "- One sentence bullet with a period.\n\n" + DASH
        out, applied, _flags, _s = D.deslop(text, dest="answer")
        self.assertEqual(out, text)
        self.assertEqual([a[0] for a in applied], [])
        self.assertEqual(D.STYLE_DEFAULT["emDashes"], "allowed")

    def test_settings_turn_the_rules_on(self):
        text = "- One sentence bullet with a period.\n\n" + DASH
        st = {"emDashes": "zero", "bareLines": True, "bulletPeriods": "drop"}
        out, applied, _f, _s = D.deslop(text, dest="answer", style=st)
        self.assertEqual(out, "One sentence bullet with a period\n\nCoverage is partial, four calendars return nothing.\n")
        self.assertEqual({a[0] for a in applied}, {"em-dash-spaced", "dash-bullet", "bullet-trailing-period"})

    def test_avoid_flags_and_never_rewrites(self):
        out, applied, flags, _s = D.deslop(DASH, style={"emDashes": "avoid"})
        self.assertEqual((out, applied, [f[0] for f in flags]), (DASH, [], ["em-dash"]))

    def test_cli_reads_the_config(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("PM_BRAIN_TEST_TMP")) as tmp:
            tmp = pathlib.Path(tmp)
            cfg = tmp / "brain.config.json"
            cfg.write_text(json.dumps({"writing": {"emDashes": "zero"}}), encoding="utf-8")
            f = tmp / "a.md"
            f.write_text(DASH, encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if k not in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG")}
            env.update(HOME=str(tmp), USERPROFILE=str(tmp), PYTHONIOENCODING="utf-8")
            deslop = str(ENGINE / "core" / "scripts" / "deslop.py")
            subprocess.run([sys.executable, deslop, "--write", str(f)], env=env, capture_output=True, cwd=tmp)
            self.assertNotIn("—", f.read_text("utf-8"), "zero in the config: rewritten")
            cfg.write_text(json.dumps({"writing": {"emDashes": "avoid"}}), encoding="utf-8")
            f.write_text(DASH, encoding="utf-8")
            r = subprocess.run([sys.executable, deslop, "--check", str(f)], env=env, capture_output=True,
                               text=True, encoding="utf-8", cwd=tmp)
            self.assertIn("—", f.read_text("utf-8"), "avoid: never rewritten")
            self.assertIn("em-dash", r.stdout + r.stderr)
            self.assertEqual(r.returncode, 1)
            cfg.write_text(json.dumps({"writing": {}}), encoding="utf-8")
            r = subprocess.run([sys.executable, deslop, "--check", str(f)], env=env, capture_output=True,
                               text=True, encoding="utf-8", cwd=tmp)
            self.assertEqual(r.returncode, 0, "no setting: em dashes allowed")

    def test_floor_reads_the_config(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("PM_BRAIN_TEST_TMP")) as tmp:
            cfg = pathlib.Path(tmp) / "brain.config.json"
            cfg.write_text(json.dumps({"writing": {"floorPercent": 25}}), encoding="utf-8")
            self.assertEqual(V.configured_floor(None, str(cfg)), 25.0)
            cfg.write_text(json.dumps({"writing": {}}), encoding="utf-8")
            self.assertEqual(V.configured_floor(None, str(cfg)), V.DEFAULT_FLOOR)
            self.assertEqual(V.DEFAULT_FLOOR, 10.0)


if __name__ == "__main__":
    unittest.main()
