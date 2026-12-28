"""Tests for core/scripts/mcp_server.py: runs the real server over stdio. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent / "mcp_server.py"
REPO = HERE.parents[2]


class McpServerTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for d in ("knowledge/users", "knowledge/product/features", "decisions", "source/interviews", "self", "docs"):
            (self.root / d).mkdir(parents=True)
        (self.root / "decisions/2026-01-05-export.md").write_text(
            "# Decision record: export first\n\n## Backing evidence\n- Birch asked for export pricing\n", encoding="utf-8")
        (self.root / "source/interviews/2026-01-02-birch.md").write_text(
            "Birch: honestly the export takes forever and we redo it every week.\n", encoding="utf-8")
        (self.root / "self/review.md").write_text("private export notes\n", encoding="utf-8")
        (self.root / "knowledge/users/insights.md").write_text("# Insights\n\n## Patterns in play\n", encoding="utf-8")
        shutil.copy(REPO / "docs" / "mcp.md", self.root / "docs" / "mcp.md")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def session(self, *msgs):
        lines = "".join(json.dumps(m) + "\n" for m in msgs)
        r = subprocess.run([sys.executable, "-I", str(SERVER), "--brain", str(self.root)], input=lines.encode(),
                           capture_output=True, timeout=60)
        return [json.loads(x) for x in r.stdout.decode("utf-8").splitlines() if x.strip()]

    def call(self, name, **args):
        out = self.session({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                            "params": {"name": name, "arguments": args}})
        res = out[0]["result"]
        return res["content"][0]["text"], res["isError"]

    def test_handshake_and_tool_list(self):
        out = self.session(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(len(out), 2)  # the notification gets no reply
        self.assertEqual(out[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(out[0]["result"]["serverInfo"]["name"], "pm-brain")
        names = {t["name"] for t in out[1]["result"]["tools"]}
        self.assertEqual(names, {"about", "search", "read", "check_answer", "check_quotes", "fix_shipped"})

    def test_about_returns_the_doc(self):
        text, err = self.call("about")
        self.assertFalse(err)
        self.assertIn("# The brain as an MCP server", text)

    def test_search_finds_and_never_reads_self(self):
        text, _ = self.call("search", query="export")
        self.assertIn("decisions/2026-01-05-export.md:1", text)
        self.assertIn("(Backing evidence)", text)
        self.assertNotIn("self/", text)
        text, _ = self.call("search", query="nothing matches this")
        self.assertIn("Not in the sources", text)
        # every word must be on the line, in any order; one word of two is no hit
        text, _ = self.call("search", query="pricing export")
        self.assertIn("decisions/2026-01-05-export.md:4", text)
        self.assertNotIn("source/interviews", text)
        text, _ = self.call("search", query="export pelican")
        self.assertIn("Not in the sources", text)

    def test_read_a_section_and_refuse_private_paths(self):
        text, err = self.call("read", path="decisions/2026-01-05-export.md", section="Backing evidence")
        self.assertFalse(err)
        self.assertTrue(text.startswith("## Backing evidence"))
        # a real file outside the brain, so only the guard can refuse it, never "no file"
        outside = self.root.parent / f"{self.root.name}-outside.md"
        outside.write_text("SECRET outside\n", encoding="utf-8")
        self.addCleanup(outside.unlink)
        for bad, why in (("self/review.md", "readable folders are"), ("docs/mcp.md", "readable folders are"),
                         (f"../{outside.name}", "outside the brain"),
                         (f"decisions/../../{outside.name}", "outside the brain"),
                         (str(outside), "give a path from the brain root")):
            text, err = self.call("read", path=bad)
            self.assertTrue(err, bad)
            self.assertIn(why, text, bad)
            self.assertNotIn("SECRET", text, bad)

    def test_check_answer(self):
        text, _ = self.call("check_answer", answer="- Export first  [d](decisions/2026-01-05-export.md)\n- Everyone wants it\n")
        self.assertIn("Export first", text)
        self.assertIn("Dropped by the answer check", text)
        text, _ = self.call("check_answer", answer="- Everyone wants it\n")
        self.assertTrue(text.startswith("Not in the sources."))
        # a file that exists but that this server may not read is no source
        text, _ = self.call("check_answer", answer="- A  [a](self/review.md)\n- B `docs/mcp.md`\n- C  [c](../)\n")
        self.assertTrue(text.startswith("Not in the sources."), text)

    def test_a_private_folder_is_never_searched_or_read(self):
        (self.root / "knowledge/private").mkdir()
        (self.root / "knowledge/private/pay.md").write_text("my salary note\n", encoding="utf-8")
        config = self.root / "brain.config.json"
        config.write_text(json.dumps({"private": {"brain": ["self/", "knowledge/private/"]}}), encoding="utf-8")
        text, _ = self.call("search", query="salary")
        self.assertIn("Not in the sources", text)
        text, err = self.call("read", path="knowledge/private/pay.md")
        self.assertTrue(err)
        self.assertNotIn("salary", text)
        self.assertFalse(self.call("read", path="decisions/2026-01-05-export.md")[1])
        config.write_text("{", encoding="utf-8")
        self.assertTrue(self.call("search", query="salary")[1])

    def test_check_quotes(self):
        text, _ = self.call("check_quotes", source="source/interviews/2026-01-02-birch.md",
                            text='He said "the export takes forever and we redo it" and "we would pay double for it today".')
        self.assertIn("1 of 2 quote(s) are not in", text)
        self.assertIn("we would pay double", text)
        # a cut quote counts only when every part is in the source
        text, _ = self.call("check_quotes", source="source/interviews/2026-01-02-birch.md",
                            text='"honestly the export ... redo it every week"')
        self.assertIn("All 1 quote(s) are in", text)
        text, _ = self.call("check_quotes", source="source/interviews/2026-01-02-birch.md",
                            text='"honestly the export ... costs us two clients"')
        self.assertIn("1 of 1 quote(s) are not in", text)
        _, err = self.call("check_quotes", source="decisions/2026-01-05-export.md", text='"x"')
        self.assertTrue(err)

    def test_fix_shipped_and_unknown_tool(self):
        self.assertEqual(self.call("fix_shipped")[0], "fix shipped: none")
        out = self.session({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "nope"}})
        self.assertEqual(out[0]["error"]["code"], -32602)


if __name__ == "__main__":
    unittest.main(verbosity=1)
