"""Tests for core/scripts/connect.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import io, json, re, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import connect  # noqa: E402
from _fixture import ENGINE, copy_templates  # noqa: E402

CATALOG = ENGINE / "connectors" / "catalog.json"


def run(*argv):
    o, e = io.StringIO(), io.StringIO()
    with redirect_stdout(o), redirect_stderr(e):
        code = connect.main(list(argv))
    return code, o.getvalue(), e.getvalue()


def tool_cell(company: str, domain: str):
    return connect.tools_rows(company).get(domain.lower())


class ConnectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        copy_templates(self.root, ["company/COMPANY.md"])
        (self.root / "connectors").mkdir()
        (self.root / "connectors" / "catalog.json").write_bytes(CATALOG.read_bytes())
        self.company = self.root / "company" / "COMPANY.md"
        self.state = self.root / "company" / "connectors.md"

    def tearDown(self):
        self.tmp.cleanup()

    def answers(self, data, *extra):
        f = self.root / "answers.json"
        f.write_text(json.dumps(data), encoding="utf-8")
        return run("--root", str(self.root), "--answers", str(f), *extra)

    def test_answers_fill_rows(self):
        code, _, err = self.answers({"tickets": "linear", "session_recording": "LogRocket",
                                     "chat": {"tool": "Slack", "status": "connected"},
                                     "docs": "this brain only"})
        self.assertEqual(code, 0, err)
        text = self.company.read_text("utf-8")
        self.assertEqual(tool_cell(text, "Tickets and projects"), "Linear")
        self.assertEqual(tool_cell(text, "Team chat"), "Slack")
        self.assertEqual(tool_cell(text, "Session recordings"), "LogRocket (mcp__logrocket__)")   # added row
        self.assertEqual(tool_cell(text, "Docs and specs"), "this brain, `knowledge/`")
        rows = connect.state_rows(self.state.read_text("utf-8"))
        self.assertEqual(rows["chat"]["status"], "connected")
        self.assertEqual(rows["tickets"]["status"], "not tested")
        # Added row sits inside the Work tools table, before the next heading.
        tools = text.split("## Work tools", 1)[1].split("\n## ", 1)[0]
        self.assertIn("| Session recordings | LogRocket (mcp__logrocket__) | |", tools)

    def test_connector_prefix_kept(self):
        code, _, err = self.answers({"tickets": "Jira (mcp__atlassian__)"})
        self.assertEqual(code, 0, err)
        self.assertEqual(tool_cell(self.company.read_text("utf-8"), "Tickets and projects"),
                         "Jira (mcp__atlassian__)")

    def test_none_and_later_recorded(self):
        code, _, err = self.answers({"email": "none", "meetings": "later"})
        self.assertEqual(code, 0, err)
        text = self.company.read_text("utf-8")
        self.assertEqual(tool_cell(text, "Email"), "none")
        self.assertEqual(tool_cell(text, "Meeting transcripts"), "<any meeting tool / none (paste transcripts)>")
        rows = connect.state_rows(self.state.read_text("utf-8"))
        self.assertEqual(rows["email"]["status"], "none")
        self.assertEqual(rows["meetings"]["status"], "later")

    def test_pending_lists_later(self):
        self.answers({"meetings": "later", "design": "later", "tickets": "Linear"})
        code, out, _ = run("--root", str(self.root), "--pending")
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(any("--only meetings" in l for l in lines))
        self.assertFalse(any("tickets" in l for l in lines))
        # A later category answered on a rerun leaves --pending.
        self.answers({"meetings": "Granola"})
        _, out, _ = run("--root", str(self.root), "--pending")
        self.assertNotIn("meetings", out)

    def test_pending_empty_without_state(self):
        code, out, _ = run("--root", str(self.root), "--pending")
        self.assertEqual((code, out), (0, ""))

    def test_unknown_category_rejected(self):
        before = self.company.read_bytes()
        code, _, err = self.answers({"tickets": "Linear", "fax": "none"})
        self.assertEqual(code, 2)
        self.assertIn("unknown category fax", err)
        self.assertEqual(self.company.read_bytes(), before)
        self.assertFalse(self.state.exists())
        code, _, _ = run("--root", str(self.root), "--only", "fax")
        self.assertEqual(code, 2)

    def test_bad_status_rejected(self):
        code, _, err = self.answers({"tickets": {"tool": "Linear", "status": "maybe"}})
        self.assertEqual(code, 2, err)
        self.assertFalse(self.state.exists())

    def test_rerun_keeps_other_rows(self):
        self.answers({"tickets": "Linear", "chat": "Slack"})
        before = self.company.read_text("utf-8")
        self.answers({"tickets": "Jira"})
        after = self.company.read_text("utf-8")
        self.assertEqual(tool_cell(after, "Tickets and projects"), "Jira (mcp__atlassian__)")
        self.assertEqual(tool_cell(after, "Team chat"), "Slack")
        self.assertEqual(tool_cell(after, "Code repo"), tool_cell(before, "Code repo"))
        # Only the one line changed.
        diff = [(a, b) for a, b in zip(before.splitlines(), after.splitlines()) if a != b]
        self.assertEqual(len(diff), 1)
        self.assertEqual(len(before.splitlines()), len(after.splitlines()))
        rows = connect.state_rows(self.state.read_text("utf-8"))
        self.assertEqual((rows["tickets"]["tool"], rows["chat"]["tool"]), ("Jira", "Slack"))

    def test_crlf_kept(self):
        self.company.write_bytes(self.company.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.answers({"tickets": "Linear", "design": "Figma"})
        raw = self.company.read_bytes()
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))

    def test_dry_run_writes_nothing(self):
        before = self.company.read_bytes()
        code, out, _ = self.answers({"tickets": "Linear", "email": "later"}, "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("Dry run", out)
        self.assertIn("company/COMPANY.md", out)
        self.assertEqual(self.company.read_bytes(), before)
        self.assertFalse(self.state.exists())

    def test_no_company_mode_says_so_once(self):
        text = self.company.read_text("utf-8").replace("- Name: <Company name>", "- Name: none")
        self.company.write_text(text, encoding="utf-8")
        code, out, _ = self.answers({"email": "Gmail"})
        self.assertEqual(code, 0)
        self.assertEqual(out.count("No company set"), 1)
        self.assertEqual(tool_cell(self.company.read_text("utf-8"), "Email"), "Gmail")

    def test_current_pick_shown(self):
        self.answers({"tickets": "Linear"})
        inputs = iter(["", "y", "", "n"])   # keep Linear, connected, route not sure, no prune
        with mock.patch.object(connect, "ask", lambda _p: next(inputs)):
            code, out, _ = run("--root", str(self.root), "--only", "tickets")
        self.assertEqual(code, 0)
        self.assertIn("Current pick: Linear", out)
        self.assertIn("mcp.linear.app", out)
        rows = connect.state_rows(self.state.read_text("utf-8"))
        self.assertEqual(rows["tickets"]["status"], "connected")

    def test_interactive_later_then_asked_again(self):
        inputs = iter(["l"] + ["n"] * 20)
        with mock.patch.object(connect, "ask", lambda _p: next(inputs)):
            run("--root", str(self.root))
        rows = connect.state_rows(self.state.read_text("utf-8"))
        first = json.loads(CATALOG.read_text("utf-8"))["categories"][0]["id"]
        self.assertEqual(rows[first]["status"], "later")
        asked = []
        with mock.patch.object(connect, "ask", lambda p: asked.append(p) or "none"):
            _, out, _ = run("--root", str(self.root))
        self.assertEqual(len(asked), 1)   # only the later one comes back
        self.assertNotIn("Connect later", run("--root", str(self.root), "--pending")[1])

    def test_interactive_eof_keeps_answers(self):
        inputs = iter(["1", "n", ""])   # Linear, not connected, route not sure

        def fake(_p):
            try:
                return next(inputs)
            except StopIteration:
                raise EOFError
        with mock.patch.object(connect, "ask", fake):
            code, out, _ = run("--root", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("Stopped", out)
        self.assertEqual(len(connect.state_rows(self.state.read_text("utf-8"))), 1)


class PrefixAndNotesTest(unittest.TestCase):
    """The Tool cell names the tool and, on a known route, its prefix; docs Notes say drafts start here."""

    setUp, tearDown, answers = ConnectTest.setUp, ConnectTest.tearDown, ConnectTest.answers

    def cell(self, domain):
        return tool_cell(self.company.read_text("utf-8"), domain)

    def test_single_route_writes_its_prefix(self):
        code, out, err = self.answers({"tickets": "Jira"})
        self.assertEqual(code, 0, err)
        self.assertEqual(self.cell("Tickets and projects"), "Jira (mcp__atlassian__)")
        self.assertNotIn("claude mcp list", out)

    def test_two_routes_need_the_owner_pick(self):
        code, out, err = self.answers({"tickets": "Linear"})
        self.assertEqual(code, 0, err)
        self.assertEqual(self.cell("Tickets and projects"), "Linear")
        self.assertIn("claude mcp list", out)
        # make_config.py gates a bare Linear as the claude.ai connector: say so, never "no known prefix"
        self.assertNotIn("no known connector prefix", out)
        self.assertIn("gates Linear as mcp__claude_ai_Linear__", out)
        self.assertEqual(connect.make_config.connector_for("Linear"), "mcp__claude_ai_Linear__")
        self.answers({"tickets": {"tool": "Linear", "route": "MCP server"}})
        self.assertEqual(self.cell("Tickets and projects"), "Linear (mcp__linear-server__)")
        code, out, _ = self.answers({"tickets": {"tool": "Linear", "route": "claude.ai connector"}})
        self.assertEqual(self.cell("Tickets and projects"), "Linear")
        self.assertNotIn("claude mcp list", out, "route and make_config agree: nothing to fix")
        code, _, err = self.answers({"tickets": {"tool": "Linear", "route": "carrier pigeon"}})
        self.assertEqual(code, 2)
        self.assertIn("route must be one of", err)

    def test_interactive_route_pick(self):
        inputs = iter(["1", "y", "1", "n"])   # Linear, connected, MCP server, no prune
        with mock.patch.object(connect, "ask", lambda _p: next(inputs)):
            code, _, _ = run("--root", str(self.root), "--only", "tickets")
        self.assertEqual(code, 0)
        self.assertEqual(self.cell("Tickets and projects"), "Linear (mcp__linear-server__)")

    def test_unknown_tool_in_a_prefix_category_says_check(self):
        code, out, _ = self.answers({"tickets": "Trackly"})
        self.assertEqual(self.cell("Tickets and projects"), "Trackly")
        self.assertIn("claude mcp list", out)
        _, out, _ = self.answers({"analytics": "Heapish"})
        self.assertNotIn("claude mcp list", out, "only categories make_config reads a prefix from")

    def row(self, domain):
        text = self.company.read_text("utf-8")
        return next(connect.cells(ln) for ln in text.splitlines() if ln.startswith(f"| {domain} |"))

    def test_docs_tool_cell_and_notes(self):
        for tool in ("Notion", "Confluence", "Google Docs"):
            self.answers({"docs": {"tool": tool, "route": "MCP server"} if tool == "Notion" else tool})
            row = self.row("Docs and specs")
            self.assertTrue(row[1].startswith(tool), row)
            self.assertEqual(row[2], "drafts are written in this brain first", row)
        self.assertEqual(self.row("Docs and specs")[1], "Google Docs")
        self.answers({"docs": "this brain only"})
        self.assertEqual(self.row("Docs and specs")[1:3], ["this brain, `knowledge/`", ""])
        self.answers({"docs": "Notion"})
        self.answers({"docs": "none"})
        self.assertEqual(self.row("Docs and specs")[1:3], ["none", ""])

    def test_slides_says_it_writes(self):
        o = io.StringIO()
        with redirect_stdout(o):
            cat = connect.categories(json.loads(CATALOG.read_text("utf-8")))["slides"]
            connect.show_option(cat, {}, "Google Slides")
        self.assertIn("creates and edits decks", o.getvalue())
        self.assertIn("your yes", o.getvalue())


class CatalogTest(unittest.TestCase):
    def test_prefixes_match_the_command_and_make_config(self):
        import make_config
        cat = json.loads(CATALOG.read_text("utf-8"))
        for c in cat["categories"]:
            for o in c["options"]:
                pre = o.get("prefixes")
                cmd = o.get("command", "")
                if cmd.startswith("claude mcp add") and "plugin" not in cmd:
                    self.assertIn("MCP server", pre or {}, o["name"])
                if not pre:
                    continue
                for route, prefix in pre.items():
                    self.assertIn(route, ("MCP server", "claude.ai connector"), o["name"])
                    if prefix:
                        self.assertRegex(prefix, make_config.PREFIX_RE.pattern + "$", o["name"])
                if pre.get("MCP server"):
                    server = pre["MCP server"][len("mcp__"):-2]
                    plugin = re.match(r"claude plugin install (\S+)$", cmd)
                    if plugin:   # a plugin's server: mcp__plugin_<plugin>_<server>__ (catalog about)
                        self.assertTrue(server.startswith(f"plugin_{plugin.group(1)}_"), o["name"])
                    else:
                        self.assertRegex(cmd, rf"(^|\s){re.escape(server)}(\s|$)", o["name"])
                # A bare name means the claude.ai connector when the option lists one; else its one route.
                if "claude.ai connector" not in pre and o["name"].lower() in make_config.CONNECTORS:
                    self.assertEqual(make_config.connector_for(o["name"]), pre["MCP server"], o["name"])
        self.assertEqual(make_config.connector_for("Jira"), "mcp__atlassian__")

    def test_catalog_shape(self):
        cat = json.loads(CATALOG.read_text("utf-8"))
        ids = [c["id"] for c in cat["categories"]]
        self.assertEqual(len(ids), len(set(ids)))
        for c in cat["categories"]:
            for key in ("id", "title", "domain", "question", "why", "options"):
                self.assertTrue(c.get(key), f"{c.get('id')}: {key}")
            names = [o["name"].lower() for o in c["options"]]
            self.assertNotIn("none", names)
            self.assertNotIn("later", names)
            for o in c["options"]:
                where = f"{c['id']}/{o['name']}"
                for key in ("name", "kind", "connect", "test", "reads"):
                    self.assertTrue(o.get(key), f"{where}: {key}")
                self.assertIn(o["kind"], ("claude.ai connector", "MCP server", "export/paste"), where)
                self.assertEqual(o["writes"], "ask", where)
                # A command or server URL only with a source page that states it.
                if o.get("command") or re.search(r"https://mcp\.|/mcp\b", o["connect"]):
                    self.assertTrue(o.get("source", "").startswith("https://"), where)
                if not o.get("source") and not o.get("cell"):   # "cell": this brain, no vendor
                    self.assertEqual(o["connect"], cat["unverified"], where)


class CatalogUsedByTest(unittest.TestCase):
    NEW = ("feedback_roadmap", "research_surveys", "flags_experiments", "errors_monitoring",
           "warehouse_bi", "spreadsheets", "whiteboards", "code_repo")

    def test_every_category_names_real_readers(self):
        cat = json.loads(CATALOG.read_text("utf-8"))
        ids = [c["id"] for c in cat["categories"]]
        self.assertEqual(ids[-len(self.NEW):], list(self.NEW), "new kinds are asked after the old ones")
        for c in cat["categories"]:
            self.assertIsInstance(c.get("used_by"), list, c["id"])
            if c["id"] in self.NEW:
                self.assertTrue(c["used_by"], c["id"])
            for rel in c["used_by"]:
                self.assertTrue((ENGINE / rel).is_file(), f"{c['id']}: {rel}")
                self.assertRegex(rel, r"^(core/skills/[^/]+/SKILL\.md|\.claude/(commands|agents)/[^/]+\.md)$")

    def test_catalog_passes_the_extra_file_check(self):
        """The catalog obeys the same option rules the owner's extra file is held to."""
        text = CATALOG.read_text("utf-8")
        data = json.loads(text)
        problems, _ = connect.validate_extra(json.dumps({"categories": data["categories"]}, indent=2), data)
        self.assertEqual(problems, [])


class ExtraFileTest(unittest.TestCase):
    """company/connectors-extra.json: merge, override, save, flags, hide."""

    setUp, tearDown, answers = ConnectTest.setUp, ConnectTest.tearDown, ConnectTest.answers

    def extra_path(self):
        return self.root / "company" / "connectors-extra.json"

    def write_extra(self, data):
        self.extra_path().write_text(data if isinstance(data, str) else json.dumps(data, indent=2), encoding="utf-8")

    def extra(self):
        return json.loads(self.extra_path().read_text("utf-8"))

    def brain(self):
        return connect.Brain(self.root)

    def opt(self, name, **kw):
        o = {"name": name, "kind": "export/paste", "connect": "Paste exports into source/.",
             "test": "Open one export.", "reads": "exports", "writes": "ask"}
        o.update(kw)
        return o

    def test_merge_order_override_and_new_category(self):
        self.write_extra({"categories": [
            {"id": "crm_two", "domain": "Second CRM", "question": "Which second CRM?", "options": [self.opt("Acme CRM")]},
            {"id": "tickets", "options": [self.opt("Trackly"), self.opt("Jira", connect="Our own Jira bridge.")]},
        ]})
        b = self.brain()
        ids = [c["id"] for c in b.full["categories"]]
        base = [c["id"] for c in json.loads(CATALOG.read_text("utf-8"))["categories"]]
        self.assertEqual(ids, base + ["crm_two"])
        tickets = b.cats["tickets"]
        names = [o["name"] for o in tickets["options"]]
        self.assertEqual(names.count("Jira"), 1)
        self.assertEqual(names[-1], "Trackly")
        self.assertEqual(connect.find_option(tickets, "Jira")["connect"], "Our own Jira bridge.")
        self.assertEqual(b.cats["crm_two"]["title"], "Second CRM")
        code, _, err = self.answers({"crm_two": "Acme CRM", "tickets": "Trackly"})
        self.assertEqual(code, 0, err)
        text = self.company.read_text("utf-8")
        self.assertEqual(tool_cell(text, "Second CRM"), "Acme CRM")
        self.assertEqual(tool_cell(text, "Tickets and projects"), "Trackly")

    def test_save_extra_from_answers(self):
        code, out, err = self.answers({"analytics": {"tool": "Acme Pulse", "save_extra": True},
                                       "tickets": "Trackly"})
        self.assertEqual(code, 0, err)
        self.assertIn("Saved Acme Pulse", out)
        data = self.extra()
        saved = data["categories"][0]
        self.assertEqual(saved["id"], "analytics")
        self.assertEqual([o["name"] for o in saved["options"]], ["Acme Pulse"])   # Trackly had no save_extra
        o = saved["options"][0]
        self.assertEqual((o["kind"], o["writes"]), ("unknown", "ask"))
        self.assertEqual(o["connect"], json.loads(CATALOG.read_text("utf-8"))["unverified"])
        self.assertNotIn("command", o)
        self.assertIn("Acme Pulse", [x["name"] for x in self.brain().cats["analytics"]["options"]])
        # Top-level save_extra covers every answer; a known tool is never saved.
        self.answers({"save_extra": True, "tickets": "Trackly", "chat": "Slack"})
        names = {c["id"]: [o["name"] for o in c["options"]] for c in self.extra()["categories"]}
        self.assertEqual(names["tickets"], ["Trackly"])
        self.assertNotIn("chat", names)

    def test_no_save_without_the_flag(self):
        self.answers({"analytics": "Acme Pulse"})
        self.assertFalse(self.extra_path().exists())

    def test_save_prompt_interactive(self):
        inputs = iter(["Acme Pulse", "n", "y", "n"])   # other tool, not connected, save: yes, prune: no
        asked = []
        with mock.patch.object(connect, "ask", lambda p: asked.append(p) or next(inputs)):
            code, out, _ = run("--root", str(self.root), "--only", "analytics")
        self.assertEqual(code, 0)
        self.assertTrue(any("Save Acme Pulse to company/connectors-extra.json" in p for p in asked), asked)
        self.assertIn("Acme Pulse", [o["name"] for o in self.extra()["categories"][0]["options"]])

    def test_add_category_and_option_flags(self):
        code, out, err = run("--root", str(self.root), "--add-category", "okrs", "--question", "Where do OKRs live?",
                             "--domain", "OKRs")
        self.assertEqual(code, 0, err)
        code, _, err = run("--root", str(self.root), "--add-option", "okrs", "Goal Tracker")
        self.assertEqual(code, 0, err)
        code, _, err = run("--root", str(self.root), "--add-option", "tickets", "Trackly", "--kind", "MCP server",
                           "--command", "claude mcp add trackly", "--prefix", "mcp__trackly__",
                           "--source", "https://example.com/trackly-mcp")
        self.assertEqual(code, 0, err)
        data = self.extra()
        okrs = next(c for c in data["categories"] if c["id"] == "okrs")
        self.assertEqual((okrs["domain"], okrs["options"][0]["kind"]), ("OKRs", "unknown"))
        trackly = next(c for c in data["categories"] if c["id"] == "tickets")["options"][0]
        self.assertEqual(trackly["prefixes"], {"MCP server": "mcp__trackly__"})
        self.answers({"tickets": "Trackly"})
        self.assertEqual(tool_cell(self.company.read_text("utf-8"), "Tickets and projects"), "Trackly (mcp__trackly__)")
        # Refusals: a command with no source, a duplicate category, an unknown category.
        before = self.extra_path().read_bytes()
        self.assertEqual(run("--root", str(self.root), "--add-option", "tickets", "X", "--command", "x")[0], 2)
        self.assertEqual(run("--root", str(self.root), "--add-category", "tickets", "--question", "q",
                             "--domain", "d")[0], 2)
        self.assertEqual(run("--root", str(self.root), "--add-option", "fax", "X")[0], 2)
        self.assertEqual(self.extra_path().read_bytes(), before)
        self.assertEqual(run("--root", str(self.root), "--check-extra")[0], 0)

    def test_broken_extra_fails_missing_passes(self):
        code, out, _ = run("--root", str(self.root), "--check-extra")
        self.assertEqual(code, 0)
        self.assertIn("nothing to check", out)
        self.write_extra('{"categories": [\n  {"id": "tickets",\n}')
        code, out, _ = run("--root", str(self.root), "--check-extra")
        self.assertEqual(code, 1)
        self.assertIn("line 2: not valid JSON", out)
        self.assertEqual(self.answers({"tickets": "Linear"})[0], 2)   # a run refuses a broken file
        self.write_extra({"categories": [
            {"id": "tickets", "options": [self.opt("Trackly", command="claude mcp add trackly x")]},
            {"id": "tickets", "options": []},
            {"id": "okrs", "options": []}]})
        code, out, _ = run("--root", str(self.root), "--check-extra")
        self.assertEqual(code, 1)
        self.assertIn("needs a source", out)
        self.assertIn("listed twice", out)
        self.assertIn("new category okrs: needs domain", out)
        self.assertRegex(out, r"line \d+: tickets/Trackly")
        self.write_extra("")
        self.assertEqual(run("--root", str(self.root), "--check-extra")[0], 0)

    def test_selftest_check_reads_the_extra_file(self):
        import selftest_checks
        with redirect_stdout(io.StringIO()) as o:
            self.assertEqual(selftest_checks.check_connectors_extra(self.root), selftest_checks.PASS)
        self.write_extra("{not json")
        with redirect_stdout(io.StringIO()) as o:
            self.assertEqual(selftest_checks.check_connectors_extra(self.root), selftest_checks.FAIL)
        self.assertIn("line 1", o.getvalue())
        self.write_extra({"categories": [], "hide": {"categories": ["fax"], "options": {}}})
        with redirect_stdout(io.StringIO()) as o:
            self.assertEqual(selftest_checks.check_connectors_extra(self.root), selftest_checks.WARN)
        self.assertIn("fax", o.getvalue())

    def test_prune_yes_hides_rest_and_none(self):
        code, out, err = self.answers({"tickets": "Linear", "email": "none", "meetings": "later",
                                       "chat": {"tool": "Slack", "status": "connected"}, "prune": True})
        self.assertEqual(code, 0, err)
        hide = self.extra()["hide"]
        tickets = [o["name"] for o in json.loads(CATALOG.read_text("utf-8"))["categories"][0]["options"]]
        self.assertEqual(hide["options"]["tickets"], [n for n in tickets if n != "Linear"])
        self.assertEqual(hide["options"]["chat"], ["Microsoft Teams", "Google Chat"])
        self.assertEqual(hide["categories"], ["email"])
        self.assertNotIn("meetings", hide["options"])
        self.assertNotIn("meetings", hide["categories"])
        b = self.brain()
        view = connect.categories(b.view)
        self.assertNotIn("email", view)
        self.assertEqual([o["name"] for o in view["tickets"]["options"]], ["Linear"])
        self.assertEqual(len(view["meetings"]["options"]), len(b.cats["meetings"]["options"]))
        self.assertIn("email", b.cats)   # the full view keeps everything
        # catalog.json is never touched
        self.assertEqual((self.root / "connectors" / "catalog.json").read_bytes(), CATALOG.read_bytes())

    def test_prune_false_writes_nothing(self):
        self.answers({"tickets": "Linear", "email": "none", "prune": False})
        self.assertFalse(self.extra_path().exists())
        self.answers({"tickets": "Linear"})
        self.assertFalse(self.extra_path().exists())

    def test_prune_prompt_interactive(self):
        asked = []
        inputs = iter(["1", "y", "", "y"])   # Linear, connected, route not sure, prune yes
        with mock.patch.object(connect, "ask", lambda p: asked.append(p) or next(inputs)):
            code, _, _ = run("--root", str(self.root), "--only", "tickets")
        self.assertEqual(code, 0)
        self.assertEqual(sum("Hide the tools and categories you did not pick" in p for p in asked), 1)
        self.assertIn("Jira", self.extra()["hide"]["options"]["tickets"])

    def test_show_hidden_and_unhide(self):
        self.answers({"tickets": "Linear", "email": "none", "prune": True})
        lines = []
        with mock.patch.object(connect, "ask", lambda p: "n"), mock.patch.object(connect, "out", lambda m="": lines.append(m)):
            connect.main(["--root", str(self.root), "--only", "tickets"])
        self.assertFalse(any("Jira" in l for l in lines))
        lines.clear()
        with mock.patch.object(connect, "ask", lambda p: "n"), mock.patch.object(connect, "out", lambda m="": lines.append(m)):
            connect.main(["--root", str(self.root), "--only", "tickets", "--show-hidden"])
        self.assertTrue(any("Jira" in l for l in lines))
        code, out, err = run("--root", str(self.root), "--unhide", "Jira")
        self.assertEqual(code, 0, err)
        self.assertNotIn("Jira", self.extra()["hide"]["options"]["tickets"])
        run("--root", str(self.root), "--unhide", "email")
        self.assertEqual(self.extra()["hide"]["categories"], [])
        run("--root", str(self.root), "--unhide", "all")
        self.assertNotIn("hide", self.extra())
        self.assertEqual(run("--root", str(self.root), "--unhide", "Jira")[0], 2)

    def test_a_pick_keeps_an_escaped_pipe_in_the_notes(self):
        row = "| Meeting transcripts | <tool> | use the A \\| B export |"
        company = connect.set_tool("## Work tools\n\n| Domain | Tool | Notes |\n| --- | --- | --- |\n" + row + "\n",
                                   "Meeting transcripts", "none")
        self.assertIn("| Meeting transcripts | none | use the A \\| B export |\n", company)

    def test_a_hide_entry_that_is_not_a_string_is_named(self):
        for hide in ({"options": {"tickets": [["Jira"]]}}, {"options": {"tickets": [5]}}, {"categories": [["x"]]}):
            self.write_extra({"categories": [], "hide": hide})
            code, out, _ = run("--root", str(self.root), "--check-extra")
            self.assertNotEqual(code, 0)
            self.assertIn("hide must be", out)

    def test_make_config_reads_extra_prefixes(self):
        import make_config
        run("--root", str(self.root), "--add-option", "tickets", "Trackly", "--kind", "MCP server",
            "--prefix", "mcp__trackly__", "--source", "https://example.com/trackly-mcp")
        extra = make_config.extra_connectors(self.root / "company")
        self.assertEqual(extra, {"trackly": "mcp__trackly__"})
        self.assertEqual(make_config.connector_for("Trackly", extra), "mcp__trackly__")
        self.assertIsNone(make_config.connector_for("Trackly"))
        self.write_extra("{broken")
        self.assertEqual(make_config.extra_connectors(self.root / "company"), {})

    def test_pending_ignores_hidden(self):
        self.answers({"meetings": "later", "tickets": "Linear"})
        self.write_extra({"categories": [], "hide": {"categories": ["meetings"], "options": {}}})
        _, out, _ = run("--root", str(self.root), "--pending")
        self.assertNotIn("meetings", out)


class ConfigRebuildTest(unittest.TestCase):
    """A run that changes § Work tools reruns make_config, so brain.config.json never goes stale."""

    setUp, tearDown, answers = ConnectTest.setUp, ConnectTest.tearDown, ConnectTest.answers

    def config(self):
        return json.loads((self.root / "brain.config.json").read_text("utf-8"))

    def check(self):
        import make_config
        o, e = io.StringIO(), io.StringIO()
        with redirect_stdout(o), redirect_stderr(e):
            return make_config.main(["--brain", str(self.root), "--check", "--quiet",
                                     "--home", str(self.root / "home")])

    def test_switching_tickets_rebuilds_the_config(self):
        code, out, err = self.answers({"tickets": "Linear", "docs": "Notion"})
        self.assertEqual(code, 0, err)
        self.assertIn("brain.config.json rebuilt", out)
        self.assertEqual(self.config()["ticketTool"]["connectorPrefix"], "mcp__claude_ai_Linear__")
        code, out, err = self.answers({"tickets": "Jira", "calendar": "Google Calendar"})
        self.assertEqual(code, 0, err)
        c = self.config()
        self.assertEqual(c["ticketTool"]["connectorPrefix"], "mcp__atlassian__")
        self.assertNotIn("mcp__claude_ai_Linear__", c["writeGates"]["ask"])
        for prefix in ("mcp__atlassian__", "mcp__claude_ai_Notion__", "mcp__claude_ai_Google_Calendar__"):
            self.assertIn(prefix, c["writeGates"]["ask"])
        self.assertEqual(c["gate"]["docsPrefixes"], ["mcp__claude_ai_Notion__", "mcp__notion__"])
        self.assertEqual(self.check(), 0)

    def test_no_work_tools_change_and_dry_run_do_not_rebuild(self):
        _, out, _ = self.answers({"meetings": "later"})
        self.assertNotIn("rebuilt", out)
        _, out, _ = self.answers({"tickets": "Jira"}, "--dry-run")
        self.assertNotIn("rebuilt", out)
        self.assertFalse((self.root / "brain.config.json").exists())

    def test_an_answers_file_with_a_bom_is_read(self):
        path = self.root / "bom.json"
        path.write_text('{"meetings": "later"}', encoding="utf-8-sig")
        code, _, err = run("--root", str(self.root), "--answers", str(path), "--dry-run")
        self.assertEqual(code, 0, err)

    def test_a_failed_rebuild_is_loud_and_exits_3(self):
        failed = subprocess_result(2, "make_config: boom\n")
        with mock.patch.object(connect.subprocess, "run", lambda *a, **k: failed):
            code, _, err = self.answers({"tickets": "Jira"})
        self.assertEqual(code, 3)
        self.assertIn("brain.config.json NOT rebuilt", err)
        self.assertIn(f"Run: {connect.make_config.PY} ", err)
        self.assertIn(f'--brain "{self.root.resolve()}"', err)
        self.assertIn("make_config: boom", err)
        self.assertEqual(tool_cell(self.company.read_text("utf-8"), "Tickets and projects"), "Jira (mcp__atlassian__)",
                         "the picks are saved before the rebuild")

    def test_the_default_docs_pick_is_known_by_its_cell_text(self):
        code, out, err = self.answers({"docs": "this brain, `knowledge/`"})
        self.assertEqual(code, 0, err)
        self.assertNotIn("not in the catalog", out)
        self.assertNotIn("drafts are written in this brain first", self.company.read_text("utf-8"))

    def test_a_hidden_kind_answered_again_shows_again(self):
        self.answers({"tickets": "Linear", "email": "none", "prune": True})
        extra = self.root / "company" / "connectors-extra.json"
        self.assertIn("email", json.loads(extra.read_text("utf-8"))["hide"]["categories"])
        self.answers({"email": "later"})
        self.assertNotIn("email", json.loads(extra.read_text("utf-8"))["hide"]["categories"])

    def test_bare_slack_needs_no_prefix_note(self):
        code, out, err = self.answers({"chat": "Slack"})
        self.assertEqual(code, 0, err)
        self.assertNotIn("no known connector prefix", out)
        self.assertEqual(self.config()["chat"]["connectorPrefix"], "mcp__claude_ai_Slack__")
        code, out, _ = self.answers({"chat": {"tool": "Slack", "route": "MCP server"}})
        self.assertEqual(tool_cell(self.company.read_text("utf-8"), "Team chat"), "Slack (mcp__plugin_slack_slack__)")
        self.assertEqual(self.config()["chat"]["connectorPrefix"], "mcp__plugin_slack_slack__")


def subprocess_result(code, stderr):
    return mock.Mock(returncode=code, stdout="", stderr=stderr)


if __name__ == "__main__":
    unittest.main()
