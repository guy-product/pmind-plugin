"""Tests for core/scripts/make_config.py. Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import ast
import io
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import make_config  # noqa: E402
from _fixture import ENGINE, copy_templates  # noqa: E402

COMPANY = """# Company config

## People and roles

<!-- comment | not | a row -->

| Name | Role | Reader of |
| --- | --- | --- |
| Alex | manager of the owner | planning deck |
| Sam | engineering lead | PRDs |
| <name> | <design lead> | <design handovers> |

## Work tools

| Domain | Tool | Notes |
| --- | --- | --- |
| Tickets and projects | Linear | |
| Team chat | Slack | |

## Write gates

- Needs a yes before any write: ticket tool, team chat, shared sheets, slides, the wiki
- Never write at all: Notion
- Never add to a ticket or project without being asked: dates / assignees
"""

PERSONAL = """# Personal config

## Owner

- Name: Pat
- Role: product lead
- Chat handle: @pat

## Writing taste

- Em dashes: zero
- Bare lines: no
- Bullet periods: drop
- Emoji: allowed
- De-slop: on ask
- PRD headers: ALL CAPS
- Words I never use: synergy, "circle back", deep dive
- Bullet marker in the ticket tool: `-`

## Tightening strength

- Floor: 25%
- Bullet ceiling: 18 words
"""

INDEX_CAP = """---
paths:
  - "INDEX.md"
---

- Ceiling 12KB or 120 lines, one line per thread.
"""


def brain(root: Path, company=COMPANY, personal=PERSONAL, agents=("audit", "fix"), cap=INDEX_CAP) -> Path:
    (root / "company").mkdir(parents=True)
    (root / "personal").mkdir()
    (root / "company" / "COMPANY.md").write_text(company, encoding="utf-8")
    (root / "personal" / "PERSONAL.md").write_text(personal, encoding="utf-8")
    if agents:
        (root / ".claude" / "agents").mkdir(parents=True)
        for a in agents:
            (root / ".claude" / "agents" / f"{a}.md").write_text("x", encoding="utf-8")
    if cap:
        (root / ".claude" / "rules").mkdir(parents=True, exist_ok=True)
        (root / ".claude" / "rules" / "index-cap.md").write_text(cap, encoding="utf-8")
    return root


def template_brain(root: Path) -> Path:
    """A brain from the blank config templates plus the engine's agents and INDEX cap rule.
    Never the brain's own config, which setup fills."""
    copy_templates(root, ["company/COMPANY.md", "personal/PERSONAL.md"])
    shutil.copytree(ENGINE / ".claude" / "agents", root / ".claude" / "agents")
    (root / ".claude" / "rules").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ENGINE / ".claude" / "rules" / "index-cap.md", root / ".claude" / "rules" / "index-cap.md")
    return root


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = make_config.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class MakeConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_filled_config_maps_every_field(self):
        root = brain(self.tmp / "b")
        warnings: list[str] = []
        c = make_config.build(root, warnings.append)
        self.assertEqual(c["brainRoot"], ".")
        self.assertEqual(c["owner"], {"name": "Pat", "chatHandle": "@pat"})
        self.assertEqual(c["people"], ["Alex", "Sam"])
        self.assertEqual(c["agentTypes"], ["audit", "fix"])
        self.assertEqual(c["ticketTool"], {"connectorPrefix": "mcp__claude_ai_Linear__", "bulletMarker": "-", "noDates": True, "noAssignees": True})
        self.assertEqual(c["chat"]["connectorPrefix"], "mcp__claude_ai_Slack__")
        self.assertIn("mcp__claude_ai_Slack__slack_send_message", c["chat"]["sendTools"])
        # The named gates first, then every other route of each Work tools row (Linear's MCP server,
        # Slack's Claude Code plugin).
        self.assertEqual(c["writeGates"]["ask"], ["mcp__claude_ai_Linear__", "mcp__claude_ai_Slack__", "mcp__claude_ai_Google_Sheets__",
                                                  "mcp__claude_ai_Google_Slides__", "mcp__linear-server__", "mcp__plugin_slack_slack__"])
        self.assertEqual(c["writeGates"]["deny"], ["mcp__claude_ai_Notion__", "mcp__notion__"], "both Notion routes")
        self.assertEqual(c["writing"], {"emDashes": "zero", "bareLines": False, "bulletPeriods": "drop", "bulletCeiling": 18,
                                        "floorPercent": 25, "draftTargetPercent": 40, "emoji": "allowed", "exclamation": "allowed", "semicolons": "allowed", "prdHeaders": "all caps",
                                        "neverWords": ["synergy", "circle back", "deep dive"], "deslop": "on ask"})
        self.assertEqual(c["index"], {"maxBytes": 12 * 1024, "maxLines": 120})
        self.assertEqual(c["draftsDir"], "drafts")
        self.assertEqual(c["receiptsDir"], "~/.claude/deslop-receipts")
        self.assertFalse(any("the wiki" in w for w in warnings), "a gate naming no connector is plain rule text")

    def yes_row(self, row: str, company: str = COMPANY) -> tuple[list[str], list[str]]:
        root = brain(Path(tempfile.mkdtemp(dir=self.tmp)) / "b", company=company + (f"- One yes covers: {row}\n" if row else ""))
        problems: list[str] = []
        c = make_config.generate(root, problem=problems.append)
        problems = [p for p in problems if "One yes covers" in p]
        self.assertEqual(make_config.yes_row(root), (c["writeGates"]["yesCovers"]["session"], problems[0].split(": ", 1)[1] if problems else None))
        return c["writeGates"]["yesCovers"]["session"], problems

    def test_one_yes_covers_row(self):
        note = ' (Pat, 2026-10-11: "Linear only, chat asks every time"; Pat, 2026-09-26: "once in a session")'
        for row, want in {
            "": [], "none": [], "<how far>": [],
            "that piece of work": [], "That piece of work (default).": [],
            "that tool for the session": ["*"], "`that tool for the session`" + note: ["*"],
            "that tool for the session, the ticket tool (Linear) only; every other tool, team chat included, asks each time" + note: ["ticketTool"],
            "that tool for the session, Linear only": ["ticketTool"],
            "that tool for the session, for the ticket tool and Google Sheets only; all other tools ask every time":
                ["ticketTool", "mcp__claude_ai_Google_Sheets__"],
            "that tool for the session, team chat only": ["mcp__claude_ai_Slack__"],
        }.items():
            with self.subTest(row=row):
                self.assertEqual(self.yes_row(row), (want, []))

    def test_one_yes_covers_row_it_cannot_read_is_strict_and_named(self):
        for row in ("the whole day", "that tool for the session, except Slack", "that tool for the session, the wiki only",
                    "that tool for the session, the ticket tool (Jira) only", "that piece of work, or the session for Linear",
                    "that tool for the session, the ticket tool only; Slack too"):
            with self.subTest(row=row):
                got, problems = self.yes_row(row)
                self.assertEqual(got, [])
                self.assertEqual(len(problems), 1)
                self.assertIn("each yes covers one write", problems[0])

    def test_engine_templates_give_defaults(self):
        c = make_config.build(template_brain(self.tmp / "t"))
        self.assertEqual(c["people"], [])
        self.assertEqual(c["owner"], {"name": "", "chatHandle": ""})
        self.assertEqual(c["writeGates"], {"ask": [], "deny": [], "yesCovers": {"session": []}})
        self.assertEqual(c["ticketTool"]["connectorPrefix"], "")
        self.assertEqual(c["ticketTool"]["bulletMarker"], "*")
        self.assertTrue(c["ticketTool"]["noDates"], "an unset 'Never add to a ticket' line means no dates")
        self.assertTrue(c["ticketTool"]["noAssignees"])
        self.assertEqual(c["chat"], {"connectorPrefix": "", "sendTools": []})
        bare = make_config.field((self.tmp / "t" / "personal/PERSONAL.md").read_text(encoding="utf-8"), "Bare lines")
        want = dict(make_config.DEFAULT_WRITING, bareLines=(bare or "").strip().lower().startswith("yes"))
        self.assertEqual(c["writing"], want)
        self.assertEqual(c["index"], {"maxBytes": 15360, "maxLines": 160})
        self.assertEqual(set(c["agentTypes"]), set(make_config.DEFAULT_AGENT_TYPES))

    def test_missing_agents_and_cap_fall_back_to_defaults(self):
        root = brain(self.tmp / "b", agents=(), cap=None)
        c = make_config.build(root)
        self.assertEqual(c["agentTypes"], make_config.DEFAULT_AGENT_TYPES)
        self.assertEqual(c["index"], make_config.DEFAULT_INDEX)

    def test_write_is_idempotent_and_check_reports_state(self):
        root = brain(self.tmp / "b")
        self.assertEqual(run("--brain", str(root), "--check")[0], 1)
        code, out, _ = run("--brain", str(root))
        self.assertEqual(code, 0)
        self.assertIn("wrote", out)
        first = (root / "brain.config.json").read_bytes()
        code, out, _ = run("--brain", str(root))
        self.assertIn("unchanged", out)
        self.assertEqual((root / "brain.config.json").read_bytes(), first)
        self.assertEqual(run("--brain", str(root), "--check")[0], 0)
        self.assertNotIn(b"\r\n", first)
        json.loads(first)

    def test_overrides_are_kept_and_win(self):
        root = brain(self.tmp / "b")
        run("--brain", str(root))
        path = root / "brain.config.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["owner"]["name"] = "hand edit, dropped"
        data["overrides"] = {"ticketTool": {"connectorPrefix": "mcp__jira__"}, "index": {"maxLines": 99}}
        path.write_text(json.dumps(data), encoding="utf-8")
        run("--brain", str(root))
        c = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(c["owner"]["name"], "Pat")
        self.assertEqual(c["ticketTool"]["connectorPrefix"], "mcp__jira__")
        self.assertEqual(c["ticketTool"]["bulletMarker"], "-")
        self.assertEqual(c["index"], {"maxBytes": 12 * 1024, "maxLines": 99})
        self.assertEqual(c["overrides"]["index"], {"maxLines": 99})

    def test_stdout_writes_nothing(self):
        root = brain(self.tmp / "b")
        code, out, _ = run("--brain", str(root), "--stdout")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["owner"]["name"], "Pat")
        self.assertFalse((root / "brain.config.json").exists())

    def test_register_writes_a_pointer_under_home(self):
        root = brain(self.tmp / "b")
        home = self.tmp / "home"
        run("--brain", str(root), "--register", "--home", str(home))
        pointer = json.loads((home / ".claude" / "pm-brain.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(pointer["brainConfig"]), (root / "brain.config.json").resolve())
        _, out, _ = run("--brain", str(root), "--register", "--home", str(home))
        self.assertIn("unchanged", out.splitlines()[-1])

    def test_not_a_brain_exits_2(self):
        self.assertEqual(run("--brain", str(self.tmp))[0], 2)

    def test_unknown_tool_warns_and_leaves_prefix_empty(self):
        company = COMPANY.replace("| Tickets and projects | Linear |", "| Tickets and projects | Homegrown tracker |")
        root = brain(self.tmp / "b", company=company)
        warnings: list[str] = []
        c = make_config.build(root, warnings.append)
        self.assertEqual(c["ticketTool"]["connectorPrefix"], "")
        self.assertTrue(any("Homegrown tracker" in w for w in warnings))

    def test_fan_out_defaults(self):
        c = make_config.build(brain(self.tmp / "b"))
        self.assertEqual(c["fanOut"], {"threshold": 8, "block": False})
        self.assertEqual(make_config.build(template_brain(self.tmp / "t"))["fanOut"], {"threshold": 8, "block": False})

    def test_ticket_defaults_marker_wins_over_personal(self):
        company = COMPANY + "\n## Ticket defaults\n\n- Bullet marker: *\n- Priority on new tickets: none\n"
        c = make_config.build(brain(self.tmp / "b", company=company))
        self.assertEqual(c["ticketTool"]["bulletMarker"], "*")
        unset = COMPANY + "\n## Ticket defaults\n\n- Bullet marker: <* / ->\n"
        c = make_config.build(brain(self.tmp / "c", company=unset))
        self.assertEqual(c["ticketTool"]["bulletMarker"], "-")

    def test_slack_send_tools_are_confirmed(self):
        warnings: list[str] = []
        c = make_config.build(brain(self.tmp / "b"), warnings.append)
        self.assertEqual(c["chat"]["sendTools"], ["mcp__claude_ai_Slack__slack_send_message", "mcp__claude_ai_Slack__slack_schedule_message"])
        self.assertFalse(any("not confirmed" in w for w in warnings))

    def test_other_chat_tools_get_send_tools_marked_unconfirmed(self):
        cases = {
            "Teams": "mcp__claude_ai_Microsoft_Teams__",
            "Google Chat": "mcp__claude_ai_Google_Chat__",
            "Discord": "mcp__discord__",
            "Mattermost": "mcp__mattermost__",
        }
        for i, (name, prefix) in enumerate(cases.items()):
            company = COMPANY.replace("| Team chat | Slack |", f"| Team chat | {name} |")
            warnings: list[str] = []
            c = make_config.build(brain(self.tmp / f"b{i}", company=company), warnings.append)
            self.assertEqual(c["chat"]["connectorPrefix"], prefix, name)
            self.assertTrue(c["chat"]["sendTools"], name)
            self.assertTrue(all(t.startswith(prefix) for t in c["chat"]["sendTools"]), name)
            self.assertTrue(any("not confirmed" in w and name in w for w in warnings), name)

    def test_self_hosted_prefix_in_the_cell(self):
        company = COMPANY.replace("| Team chat | Slack |", "| Team chat | Mattermost (mcp__mm-chat__) |")
        company = company.replace("| Tickets and projects | Linear |", "| Tickets and projects | Jira (mcp__jira_dc__) |")
        c = make_config.build(brain(self.tmp / "b", company=company))
        self.assertEqual(c["chat"]["connectorPrefix"], "mcp__mm-chat__")
        self.assertEqual(c["ticketTool"]["connectorPrefix"], "mcp__jira_dc__")
        self.assertEqual(c["writeGates"]["ask"][:2], ["mcp__jira_dc__", "mcp__mm-chat__"])

    def test_jira_matches_the_catalog_route(self):
        # connectors/catalog.json adds Jira as the Atlassian Rovo MCP server named "atlassian".
        for cell in ("Jira", "Jira (mcp__atlassian__)"):
            company = COMPANY.replace("| Tickets and projects | Linear |", f"| Tickets and projects | {cell} |")
            c = make_config.build(brain(self.tmp / cell.replace(" ", "_").strip("()"), company=company))
            self.assertEqual(c["ticketTool"]["connectorPrefix"], "mcp__atlassian__", cell)
        self.assertEqual(make_config.connector_for("Confluence"), "mcp__atlassian__")

    def test_tools_list_finds_send_post_reply_under_the_chat_prefix(self):
        company = COMPANY.replace("| Team chat | Slack |", "| Team chat | Teams |")
        root = brain(self.tmp / "b", company=company)
        names = self.tmp / "tools.txt"
        names.write_text("\n".join([
            "mcp__claude_ai_Microsoft_Teams__list_chats",
            "mcp__claude_ai_Microsoft_Teams__postMessage",
            "mcp__claude_ai_Microsoft_Teams__reply_to_thread",
            "mcp__claude_ai_Microsoft_Teams__send_draft",
            "mcp__claude_ai_Slack__slack_send_message",
        ]), encoding="utf-8")
        code, out, err = run("--brain", str(root), "--stdout", "--tools", str(names))
        self.assertEqual(code, 0)
        chat = json.loads(out)["chat"]
        self.assertEqual(chat["sendTools"], ["mcp__claude_ai_Microsoft_Teams__postMessage", "mcp__claude_ai_Microsoft_Teams__reply_to_thread"])
        self.assertNotIn("not confirmed", err)

    def test_tools_list_names_a_self_hosted_chat_server(self):
        company = COMPANY.replace("| Team chat | Slack |", "| Team chat | Discord |")
        tools = ["mcp__my_discord_bot__send_message", "mcp__my_discord_bot__read_channel", "mcp__claude_ai_Linear__save_issue"]
        c = make_config.build(brain(self.tmp / "b", company=company), tools=tools)
        self.assertEqual(c["chat"]["connectorPrefix"], "mcp__my_discord_bot__")
        self.assertEqual(c["chat"]["sendTools"], ["mcp__my_discord_bot__send_message"])

    def test_send_verbs(self):
        self.assertTrue(make_config.is_send_tool("slack_schedule_message"))
        self.assertTrue(make_config.is_send_tool("createPost"))
        self.assertTrue(make_config.is_send_tool("post_message"))
        self.assertFalse(make_config.is_send_tool("slack_send_message_draft"))
        self.assertFalse(make_config.is_send_tool("read_posts"))

    def test_bad_json_exits_2_and_keeps_the_file_and_a_backup(self):
        root = brain(self.tmp / "b")
        path = root / "brain.config.json"
        bad = b'{"overrides": {"index": {"maxLines": 99},}}'
        path.write_bytes(bad)
        code, _, err = run("--brain", str(root))
        self.assertEqual(code, 2)
        self.assertIn("does not parse", err)
        self.assertEqual(path.read_bytes(), bad, "a config that does not parse is never overwritten")
        baks = sorted(root.glob("brain.config.json.*.bak"))
        self.assertEqual(len(baks), 1)
        self.assertEqual(baks[0].read_bytes(), bad)
        self.assertIn(str(baks[0]), err)
        self.assertEqual(run("--brain", str(root))[0], 2)
        self.assertEqual(len(list(root.glob("brain.config.json.*.bak"))), 1, "same bytes reuse the backup")
        self.assertEqual(run("--brain", str(root), "--check")[0], 2)

    def test_ticket_guard_line_never_none_and_unset(self):
        line = "- Never add to a ticket or project without being asked: dates / assignees"
        cases = {
            "never": (True, True),
            "none": (False, False),
            "<dates / assignees / priority / none>": (True, True),
            "dates": (True, False),
            "priority": (False, False),
        }
        for i, (value, want) in enumerate(cases.items()):
            company = COMPANY.replace(line, f"- Never add to a ticket or project without being asked: {value}")
            t = make_config.build(brain(self.tmp / f"b{i}", company=company))["ticketTool"]
            self.assertEqual((t["noDates"], t["noAssignees"]), want, value)
        gone = COMPANY.replace(line + chr(10), "")
        t = make_config.build(brain(self.tmp / "gone", company=gone))["ticketTool"]
        self.assertEqual((t["noDates"], t["noAssignees"]), (True, True), "a missing line means both on")
        warnings: list[str] = []
        odd = COMPANY.replace(line, "- Never add to a ticket or project without being asked: labels")
        make_config.build(brain(self.tmp / "odd", company=odd), warnings.append)
        self.assertTrue(any("names no dates" in w for w in warnings))

    def test_google_chat_gate_maps_to_google_chat_not_team_chat(self):
        company = COMPANY.replace(
            "- Needs a yes before any write: ticket tool, team chat, shared sheets, slides, the wiki",
            "- Needs a yes before any write: Google Chat, team chat")
        c = make_config.build(brain(self.tmp / "b", company=company))
        self.assertEqual(c["writeGates"]["ask"][:2], ["mcp__claude_ai_Google_Chat__", "mcp__claude_ai_Slack__"])
        company = COMPANY.replace("| Team chat | Slack |", "| Team chat | Google Chat |")
        c = make_config.build(brain(self.tmp / "g", company=company))
        self.assertEqual(c["writeGates"]["ask"][1], "mcp__claude_ai_Google_Chat__", "team chat follows the Tools table")

    def test_bare_lines_default_matches_the_personal_template(self):
        # The pristine template, never the brain's own filled PERSONAL.md.
        tmpl = (HERE / "fixtures" / "templates" / "personal" / "PERSONAL.md").read_text(encoding="utf-8")
        bare = (make_config.field(tmpl, "Bare lines") or "").strip().lower()
        self.assertEqual(make_config.DEFAULT_WRITING["bareLines"], bare.startswith("yes"))
        self.assertFalse(make_config.DEFAULT_WRITING["bareLines"])

    def test_writing_defaults_are_neutral(self):
        # The engine imposes no one's taste: em dashes allowed, markers and periods kept, PRD headers as the template.
        d = make_config.DEFAULT_WRITING
        self.assertEqual((d["emDashes"], d["bareLines"], d["bulletPeriods"], d["prdHeaders"], d["neverWords"]),
                         ("allowed", False, "keep", "template", []))
        for raw, want in (("zero", "zero"), ("avoid", "avoid"), ("Allowed", "allowed"), ("<x>", "allowed"), ("nonsense", "allowed")):
            self.assertEqual(make_config.choice(raw, "emDashes"), want, raw)
        said: list[str] = []
        for raw, want in (("none", "zero"), ("Never", "zero"), ("no (Pat, 2026-01-02: \"x\")", "zero"), ("0", "zero"), ("", "allowed"), ("<x>", "allowed")):
            self.assertEqual(make_config.choice(raw, "emDashes", said.append), want, raw)
        self.assertEqual(said, [])
        for raw, key in (("avoided mostly", "semicolons"), ("no preference", "emDashes"), ("0 for posts", "emDashes"), ("none", "deslop")):
            said.clear()
            self.assertEqual(make_config.choice(raw, key, said.append), make_config.DEFAULT_WRITING[key], raw)
            self.assertEqual(len(said), 1, f"{raw}: a value that is not a choice is named")
        self.assertIn("deslop: 'none'", said[0])
        self.assertEqual(make_config.number('forty words (Pat, 2026-11-22: "double it")', 30), 30, "not the note's year")
        self.assertEqual(make_config.number("40 words (Pat, 2026-11-22: x)", 30), 40)
        self.assertEqual(make_config.choice("as in the template", "prdHeaders"), "template")
        self.assertEqual(make_config.choice("Title Case", "prdHeaders"), "title case")
        self.assertEqual(d["deslop"], "always")
        self.assertEqual(make_config.choice("on ask", "deslop"), "on ask")
        self.assertEqual(make_config.choice("on release, only what is sent", "deslop"), "on release")
        self.assertEqual(make_config.choice("on ask. Run /deslop only when I ask", "deslop"), "on ask",
                         "a full stop after the choice still reads as the choice")
        self.assertEqual(make_config.choice("zero (Pat, 2026-01-02: \"none\"); never", "emDashes"), "zero")
        self.assertEqual(make_config.choice("always-ish", "deslop"), "always")
        self.assertEqual(make_config.choice("dropped", "bulletPeriods"), "keep", "a longer word is not the choice")
        self.assertEqual(make_config.choice("drop.", "bulletPeriods"), "drop")
        self.assertEqual(make_config.choice("<always / on ask>", "deslop"), "always")

    def test_parsers(self):
        self.assertTrue(make_config.is_unset("<x>"))
        self.assertTrue(make_config.is_unset(" none "))
        self.assertFalse(make_config.is_unset("Linear"))
        self.assertEqual(make_config.split_list("<a>, b / c; none"), ["b", "c"])
        self.assertEqual(make_config.table("| A | B |\n| --- | --- |\n| 1 | 2 |\n\ntext"), [["1", "2"]])
        self.assertEqual(make_config.field("- Floor: 15%\n", "floor"), "15%")
        self.assertEqual(make_config.connector_for("Google Sheets"), "mcp__claude_ai_Google_Sheets__")
        self.assertEqual(make_config.table(r"| A | B |" "\n| --- | --- |\n" r"| `a\|b` | 2 |"), [["`a|b`", "2"]])
        self.assertEqual(make_config.clean("Pat (from knowledge/org/team.md)"), "Pat")
        self.assertEqual(make_config.clean("`C:/eng` (Pat 2026-11-29: core stays here)"), "C:/eng")
        self.assertEqual(make_config.clean("Acme (Series B)"), "Acme (Series B)", "a plain bracket is part of the value")
        self.assertEqual(make_config.split_list("Linear (from core/mods/x/SKILL.md)"), ["Linear"])
        self.assertEqual(make_config.camel("Waiting list"), "waitingList")
        self.assertEqual(make_config.camel("PRD"), "prd")


LAYERED_COMPANY = COMPANY + r"""
## Ticket prefixes

- Projects: P-AB-, P-CD- (from team.md)
- Issues by team: ENG-, OPS- (from team.md); WEB- (from changelog.md)

## Test or internal accounts

- Test accounts to exclude from metrics: `layers/company/rules/data/pull.md` § Test accounts: exclude all (from plan)

## Paths

| What | Engine default | Path here |
| --- | --- | --- |
| Waiting list | `knowledge/org/waiting-on-owner.md` | `knowledge/org/waiting-on-pat.md` (from whats-open) |
| Recommendation log | none | `knowledge/org/rec-log.md` (from stress) |
| Engine | none | `C:/eng` on Windows; `<fill: Mac path>` on the Mac (Pat 2026-11-29) |

## Repos

| What | Paths | Notes |
| --- | --- | --- |
| Shared | `D:/code/brain`, `~/Projects/brain` (from data.ts) | no stash |
| Read only | `~/Projects/code` | |
| Push locked | none | |
| Prototype folders | <`/fragment/` / none> | |

## Generated files

| Id | File | Repo | Written by | Hand edit |
| --- | --- | --- | --- | --- |
| done-log | `knowledge/org/done-log.md` | `brain` | `core/scripts/write-log.py` | deny |
| <id> | <file> | <repo> | <script> | <deny / warn> |

## Locks

| Id | Tool or command | Answer | Rule | Quote |
| --- | --- | --- | --- | --- |
| chat-send | tool `^mcp__.+__slack_(send_message\|schedule_message)$` | deny | core/rules/operating.md § Off-limits | "the brain never sends; \| it drafts" |
| pr-comment | bash `(^\|[\s;&\|(])gh\s+pr\s+comment\b` | deny | core/rules/pr.md | "Never post comments on pull requests." |
| artifact | tool `^Artifact$`; checked in code | ask | CLAUDE.md § Never store or send | "Ask first" |
| mail | tool `^mcp__.*gmail.*__send$` case-blind | deny | core/rules/mail.md | "read only" |
| <id> | <tool `^regex$`> | <deny / ask / warn> | <core/rules/file.md § Section> | <"words"> |

## Templates

| Template | Path |
| --- | --- |
| PRD | `knowledge/prd-template.md` (from stress) |
| Product update | <path / core/templates/product-update.md> |
"""

LAYERED_PERSONAL = PERSONAL.replace("- Name: Pat", "- Name: Pat (from team.md)") + """
## Replies

- Approved reply examples: `layers/person/rules/replies/examples.md` (from register.ts)

## Agents

- Agent lines file: `layers/person/rules/general/agent-lines.md` (from plan)
- Denied agent types: untyped, `general-purpose`, `claude`, `worker-*` (from agent-types.ts)

## Private paths

| What | Paths |
| --- | --- |
| Brain | `self/` (from data.ts) |
| Personal data | `~/Private/Receipts`, `E:/Filed/taxes-2025.pdf` |
| Personal data words | `signal` |

## Machines

| Machine | Platform | Denied agent types | Denied commands | Denied skills | Instead | Why |
| --- | --- | --- | --- | --- | --- | --- |
| Windows | `win32` | `prod-pull` | `docker`, `ffmpeg` | `video:render` | queue it in CI | Pat: "video renders only run in CI" (from a setup note) |
| Mac | `darwin` | none | none | none | none | none |

## Titles

- Title rules file: `layers/person/rules/replies/titles.md` (from plan)
- Examples kept: 12
"""

PULL = """---
loads_on:
  - "**/*.sql"
checks: [test-accounts § Test accounts: exclude all]
---

## Pulls

### Test accounts: exclude all

| Account | customer_id |
|---|---|
| Sandbox | `id-1` |
| QA org | `id-2` |
"""

VOICE = """---
loads_on:
  - "drafts/**"
checks:
  - "bullet-words § Tightening"
  - joined-bullet
---

## Tightening

text
"""


def layered_brain(root: Path, company=LAYERED_COMPANY, personal=LAYERED_PERSONAL) -> Path:
    for rel, text in {
        "layers/company/COMPANY.md": company,
        "layers/person/PERSONAL.md": personal,
        "layers/company/rules/data/pull.md": PULL,
        "layers/person/rules/writing/voice.md": VOICE,
        "layers/person/rules/INDEX.md": "# Rules\n",
        "layers/person/rules/archive/old.md": "---\nchecks: [dead]\n---\n",
        "layers/company/CLAUDE.md": "---\nchecks: [em-dash § Writing]\n---\n\n## Writing\n\nNo em dash.\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


LAYERED_ARGS = ("--person", "layers/person", "--company", "layers/company", "--out", "layers/brain.config.json")


class LayersTest(unittest.TestCase):
    """A layered layout: each new heading, a missing heading, checks."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, root):
        warnings, problems = [], []
        layers = make_config.Layers(root, "layers/person", "layers/company")
        c = make_config.build(root, warnings.append, None, layers, root / "layers" / "brain.config.json", problems.append)
        return c, warnings, problems

    def test_layered_layout_writes_every_new_key(self):
        root = layered_brain(self.tmp / "b")
        code, out, _ = run("--brain", str(root), *LAYERED_ARGS)
        self.assertEqual(code, 0, out)
        c = json.loads((root / "layers" / "brain.config.json").read_text(encoding="utf-8"))
        self.assertFalse((root / "brain.config.json").exists(), "--out writes only the named file")
        self.assertEqual(c["brainRoot"], "..", "relative to the config file's folder")
        self.assertEqual(c["owner"]["name"], "Pat", "a (from ...) note is never part of the value")
        for key in ("layers", "rulesRoots", "rulesIndex", "agentLines", "replyExamples", "titles", "paths",
                    "repos", "private", "generatedFiles", "locks", "testAccounts", "machines",
                    "deniedAgentTypes", "ticketPrefixes", "templates", "checks", "fires"):
            self.assertIn(key, c, key)
        self.assertEqual(c["layers"], {"person": "layers/person", "company": "layers/company"})
        self.assertEqual(c["rulesRoots"], ["layers/person/rules", "layers/company/rules"])
        self.assertEqual(c["rulesIndex"], "layers/person/rules/INDEX.md")
        self.assertEqual(c["agentLines"], "layers/person/rules/general/agent-lines.md")
        self.assertEqual(c["replyExamples"], "layers/person/rules/replies/examples.md")
        self.assertEqual(c["titles"], {"rulesFile": "layers/person/rules/replies/titles.md", "examplesKept": 12})
        self.assertEqual(c["fires"], {"dir": ".pm-brain/mod-fires"})
        self.assertEqual(run("--brain", str(root), *LAYERED_ARGS, "--check")[0], 0)

    def test_paths_templates_and_prefixes(self):
        c, _, _ = self.build(layered_brain(self.tmp / "b"))
        self.assertEqual(c["paths"], {"waitingList": "knowledge/org/waiting-on-pat.md",
                                      "recommendationLog": "knowledge/org/rec-log.md",
                                      "engine": {"windows": "C:/eng"}})
        self.assertEqual(c["templates"], {"prd": "knowledge/prd-template.md", "productUpdate": "core/templates/product-update.md"})
        self.assertEqual(c["ticketPrefixes"], {"projects": ["P-AB-", "P-CD-"], "issues": ["ENG-", "OPS-", "WEB-"]})

    def test_repos_generated_and_private(self):
        c, _, _ = self.build(layered_brain(self.tmp / "b"))
        self.assertEqual(c["repos"], {"shared": ["D:/code/brain", "~/Projects/brain"], "readOnly": ["~/Projects/code"]})
        self.assertEqual(c["generatedFiles"], [{"id": "done-log", "file": "knowledge/org/done-log.md", "repo": "brain",
                                                "by": "core/scripts/write-log.py", "action": "deny"}])
        self.assertEqual(c["private"], {"brain": ["self/"],
                                        "personalData": ["~/Private/Receipts", "E:/Filed/taxes-2025.pdf"],
                                        "personalDataWords": ["signal"]})

    def test_locks_keep_pipes_and_semicolons_in_the_regex(self):
        c, _, _ = self.build(layered_brain(self.tmp / "b"))
        locks = {lk["id"]: lk for lk in c["locks"]}
        self.assertEqual(list(locks), ["chat-send", "pr-comment", "artifact", "mail"])
        self.assertEqual(locks["chat-send"]["tool"], "^mcp__.+__slack_(send_message|schedule_message)$")
        self.assertEqual(locks["chat-send"]["quote"], "the brain never sends; | it drafts")
        self.assertEqual(locks["chat-send"]["rule"], "core/rules/operating.md § Off-limits")
        self.assertEqual(locks["pr-comment"]["bash"], r"(^|[\s;&|(])gh\s+pr\s+comment\b")
        self.assertTrue(re.search(locks["pr-comment"]["bash"], "cd x && gh pr comment 4"))
        self.assertEqual(locks["artifact"], {"id": "artifact", "tool": "^Artifact$", "code": True, "answer": "ask",
                                             "rule": "CLAUDE.md § Never store or send", "quote": "Ask first"})
        self.assertEqual(locks["mail"]["flags"], "i")

    def test_machines_and_denied_agent_types(self):
        c, _, _ = self.build(layered_brain(self.tmp / "b"))
        win = c["machines"]["windows"]
        self.assertEqual(win["platform"], "win32")
        self.assertEqual(win["deniedAgentTypes"], ["prod-pull"])
        self.assertEqual(win["deniedCommands"], ["docker", "ffmpeg"])
        self.assertEqual(win["deniedSkills"], ["video:render"])
        self.assertEqual(win["instead"], "queue it in CI")
        self.assertEqual(win["quote"], 'Pat: "video renders only run in CI"')
        self.assertEqual(c["machines"]["mac"], {"platform": "darwin", "deniedAgentTypes": [], "deniedCommands": [],
                                                "deniedSkills": [], "instead": "", "quote": ""})
        self.assertEqual(c["deniedAgentTypes"], ["untyped", "general-purpose", "claude", "worker-*"])

    def test_test_accounts_from_their_one_home(self):
        c, warnings, _ = self.build(layered_brain(self.tmp / "b"))
        self.assertEqual(c["testAccounts"], [{"name": "Sandbox", "id": "id-1"}, {"name": "QA org", "id": "id-2"}])
        self.assertFalse(any("test accounts" in w for w in warnings), warnings)
        # The engine template's form: [company/data.md § Test accounts to exclude](./data.md)
        link = LAYERED_COMPANY.replace("`layers/company/rules/data/pull.md` § Test accounts: exclude all (from plan)",
                                  "[core/rules/data/pull.md § Test accounts](./rules/data/pull.md)")
        c, _, _ = self.build(layered_brain(self.tmp / "l", company=link))
        self.assertEqual(len(c["testAccounts"]), 2)
        gone = LAYERED_COMPANY.replace("§ Test accounts: exclude all", "§ No such heading")
        c, warnings, _ = self.build(layered_brain(self.tmp / "g", company=gone))
        self.assertEqual(c["testAccounts"], [])
        self.assertTrue(any("No such heading" in w for w in warnings))

    def test_a_missing_heading_warns_and_leaves_its_keys_empty(self):
        company = LAYERED_COMPANY.split("\n## Locks")[0]
        c, warnings, _ = self.build(layered_brain(self.tmp / "b", company=company))
        self.assertEqual(c["locks"], [])
        self.assertTrue(any("'## Locks'" in w for w in warnings), warnings)
        personal = LAYERED_PERSONAL.split("\n## Machines")[0]
        c, warnings, _ = self.build(layered_brain(self.tmp / "p", personal=personal))
        self.assertEqual(c["machines"], {})
        self.assertTrue(any("'## Machines'" in w for w in warnings))

    def test_checks_from_front_matter(self):
        c, _, problems = self.build(layered_brain(self.tmp / "b"))
        self.assertEqual(c["checks"], {
            "bullet-words": {"rule": "layers/person/rules/writing/voice.md § Tightening"},
            "em-dash": {"rule": "layers/company/CLAUDE.md § Writing"},
            "joined-bullet": {"rule": "layers/person/rules/writing/voice.md"},
            "test-accounts": {"rule": "layers/company/rules/data/pull.md § Test accounts: exclude all"},
        })
        self.assertNotIn("dead", c["checks"], "archive/ folders are skipped")
        self.assertEqual(problems, [])

    def test_a_comma_in_a_check_section_stays_in_it(self):
        root = layered_brain(self.tmp / "b")
        (root / "layers/company/rules/ingest.md").write_text(
            "---\nchecks: [ingest-index § Ingest = index, then stop, ingest-ask]\n---\n\n"
            "## Ingest = index, then stop\n\ntext\n", encoding="utf-8")
        c, _, problems = self.build(root)
        self.assertEqual(c["checks"]["ingest-index"], {"rule": "layers/company/rules/ingest.md § Ingest = index, then stop"})
        self.assertEqual(c["checks"]["ingest-ask"], {"rule": "layers/company/rules/ingest.md"})
        self.assertNotIn("then stop", c["checks"])
        self.assertEqual(problems, [])

    def test_check_fails_on_a_check_with_no_rule_or_a_missing_section(self):
        root = layered_brain(self.tmp / "b")
        run("--brain", str(root), *LAYERED_ARGS)
        checks = root / "layers" / "person" / "checks.json"
        checks.write_text(json.dumps([{"id": "bullet-words"}, {"id": "no-home"}]), encoding="utf-8")
        code, _, err = run("--brain", str(root), *LAYERED_ARGS, "--check")
        self.assertEqual(code, 3, "1 is a stale file, which a rebuild fixes")
        self.assertIn("check no-home in layers/person/checks.json has no rule", err)
        checks.write_text("[]", encoding="utf-8")
        self.assertEqual(run("--brain", str(root), *LAYERED_ARGS, "--check")[0], 0)
        voice = root / "layers" / "person" / "rules" / "writing" / "voice.md"
        voice.write_text(VOICE.replace("joined-bullet", "joined-bullet § Gone"), encoding="utf-8")
        run("--brain", str(root), *LAYERED_ARGS)
        code, _, err = run("--brain", str(root), *LAYERED_ARGS, "--check")
        self.assertEqual(code, 3)
        self.assertIn("has no heading 'Gone'", err)

    def test_check_is_stale_after_front_matter_changes(self):
        root = layered_brain(self.tmp / "b")
        run("--brain", str(root), *LAYERED_ARGS)
        self.assertEqual(run("--brain", str(root), *LAYERED_ARGS, "--check")[0], 0)
        voice = root / "layers" / "person" / "rules" / "writing" / "voice.md"
        voice.write_text(VOICE.replace("  - joined-bullet\n", "  - joined-bullet\n  - word-count\n"), encoding="utf-8")
        code, out, _ = run("--brain", str(root), *LAYERED_ARGS, "--check")
        self.assertEqual(code, 1)
        self.assertIn("stale", out)

    def test_layer_defaults(self):
        root = brain(self.tmp / "b")
        self.assertEqual(make_config.Layers(root).person, "personal", "the engine's own name")
        (root / "person").mkdir()
        self.assertEqual(make_config.Layers(root).person, "person", "person/ wins when it exists")
        self.assertEqual(make_config.Layers(root).company, "company")

    def test_register_points_at_the_out_file(self):
        root = layered_brain(self.tmp / "b")
        home = self.tmp / "home"
        run("--brain", str(root), *LAYERED_ARGS, "--register", "--home", str(home))
        pointer = json.loads((home / ".claude" / "pm-brain.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(pointer["brainConfig"]), (root / "layers" / "brain.config.json").resolve())

    def test_no_company_file_in_the_layer_exits_2(self):
        root = layered_brain(self.tmp / "b")
        self.assertEqual(run("--brain", str(root), "--company", "v3/company")[0], 2)

    def test_engine_templates_give_empty_new_keys(self):
        c = make_config.build(template_brain(self.tmp / "t"))
        self.assertEqual(c["locks"], [])
        self.assertEqual(c["repos"], {})
        self.assertEqual(c["machines"], {})
        self.assertEqual(c["generatedFiles"], [])
        self.assertEqual(c["testAccounts"], [])
        self.assertEqual(c["deniedAgentTypes"], [])
        self.assertEqual(c["ticketPrefixes"], {"projects": [], "issues": []}, "placeholders are not prefixes")
        self.assertEqual(c["private"], {"brain": ["self/"]})
        self.assertEqual(c["agentColors"], {})
        self.assertEqual(c["browser"], {"macApp": ""})
        self.assertEqual(c["commits"], {"skip": []})
        self.assertEqual(c["replies"], {"callsPerQuestion": "all in one ask", "freeTextPointer": False})
        self.assertEqual(make_config.reply_keys("- Calls per question: one at a time\n- Free-text pointer in questions: yes\n- Run costs in replies: hide\n"),
                         {"callsPerQuestion": "one at a time", "freeTextPointer": True})
        self.assertEqual(c["autonomy"], {"newIdea": "save and ask"})
        self.assertEqual(c["deck"], {"slides": ""}, "the deck.md placeholder sets no slide count")
        deck = self.tmp / "deck.md"
        for value, want in (("4 to 5 (Pat, 2026-01-02)", "4-5"), ("4-5", "4-5"), ("6", "6"), ("none", ""),
                           ("4 to 5.", "4-5"), ("5.", "5"), ("4\u20135", "4-5"), ("none.", ""), ("<e.g. 4 to 5 / none>", "")):
            deck.write_text(f"## Deck look\n\n- Slide count for a meeting deck: {value}\n", encoding="utf-8")
            self.assertEqual(make_config.deck_keys(deck), {"slides": want}, value)
        self.assertEqual(make_config.autonomy_keys("Act and tell.\n\n- New idea mid-session: build\n"), {"newIdea": "build"})
        self.assertEqual(make_config.autonomy_keys("Propose and wait.\n\n- New idea mid-session: build\n"), {"newIdea": "save and ask"},
                         "build applies only under Act and tell")
        self.assertEqual(c["fanOut"], {"threshold": 8, "block": False}, "placeholders take the defaults")


LAYERED_COMPANY_SETTINGS = LAYERED_COMPANY + """
## Check settings

| Check | Setting | Value |
| --- | --- | --- |
| em-dash-home | Rule | `layers/company/CLAUDE.md § Writing` |
"""

LAYERED_PERSONAL_SETTINGS = LAYERED_PERSONAL.replace(
    "- Denied agent types: untyped, `general-purpose`, `claude`, `worker-*` (from agent-types.ts)\n",
    "- Denied agent types: untyped, `general-purpose`, `claude`, `worker-*` (from agent-types.ts)\n"
    "- Fan-out threshold: 6 (from solo.ts)\n"
    "- Fan-out deny at twice the threshold: no (from solo.ts)\n"
    "- Fan-out limit: Keep total machine CPU under 90% (from machine.md)\n\n"
    "| Agent type | Color |\n| --- | --- |\n| audit | purple |\n| plugin:watch | brown |\n| <type> | <color / none> |\n",
) + r"""
## Browser

- Mac app: `Google Chrome` (from opening-files.md)

## Commits

- Automatic commit subjects: `^autosave: snapshot`, `^Weekly digest:` (from register.ts AUTO_COMMITS)

## Check settings

| Check | Setting | Value |
| --- | --- | --- |
| bullet-words | Patterns | `\bgrid (?:cell\|row)s?\b`, `\bledger\b` |
| correction | Off | `yes` |
| mid-task | Mode | `log` |
"""


class NewKeysTest(unittest.TestCase):
    """More keys: agentColors, fanOut, browser, commits, § Check settings, noHome rows."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, root):
        problems = []
        layers = make_config.Layers(root, "layers/person", "layers/company")
        c = make_config.build(root, lambda m: None, None, layers, root / "layers" / "brain.config.json", problems.append)
        return c, problems

    def brain(self, company=LAYERED_COMPANY_SETTINGS, personal=LAYERED_PERSONAL_SETTINGS):
        return layered_brain(self.tmp / "b", company=company, personal=personal)

    def test_agent_colors_fan_out_browser_commits(self):
        c, problems = self.build(self.brain())
        self.assertEqual(c["agentColors"], {"audit": "purple", "plugin:watch": "brown"}, "type names kept as written")
        self.assertEqual(c["fanOut"], {"threshold": 6, "block": False, "limit": "Keep total machine CPU under 90%"})
        self.assertEqual(c["browser"], {"macApp": "Google Chrome"})
        self.assertEqual(c["commits"], {"skip": ["^autosave: snapshot", "^Weekly digest:"]})
        self.assertEqual(problems, [])

    def test_check_settings_patterns_and_a_rule_in_an_always_on_file(self):
        c, problems = self.build(self.brain())
        self.assertEqual(c["checks"]["bullet-words"], {
            "rule": "layers/person/rules/writing/voice.md § Tightening",
            "patterns": [r"\bgrid (?:cell|row)s?\b", r"\bledger\b"]})
        self.assertTrue(re.search(c["checks"]["bullet-words"]["patterns"][0], "a grid cell"))
        self.assertEqual(c["checks"]["em-dash-home"], {"rule": "layers/company/CLAUDE.md § Writing"})
        self.assertEqual(c["checks"]["correction"], {"off": True}, "Off needs no rule")
        self.assertEqual(c["checks"]["mid-task"], {"mode": "log"}, "Mode is one plain value and needs no rule")
        self.assertEqual(problems, [])

    def test_check_settings_problems(self):
        company = LAYERED_COMPANY_SETTINGS.replace("CLAUDE.md § Writing", "CLAUDE.md § Gone")
        company += "| em-dash | Rule | `layers/company/CLAUDE.md § Writing` |\n"
        personal = LAYERED_PERSONAL_SETTINGS + "| orphan | Patterns | `x` |\n| fan-out | Mode | `loud` |\n"
        _, problems = self.build(self.brain(company, personal))
        self.assertTrue(any("has no heading 'Gone'" in p for p in problems), problems)
        self.assertTrue(any("check em-dash has two rules" in p for p in problems), problems)
        self.assertTrue(any("check orphan has settings" in p for p in problems), problems)
        self.assertTrue(any("check fan-out: layers/person/PERSONAL.md § Check settings Mode is 'loud'" in p for p in problems), problems)

    def test_check_settings_rule_in_code_or_a_table_row(self):
        company = LAYERED_COMPANY_SETTINGS + ("| zsh-glob | Rule | `core/mods/fix/hooks/rules.ts § zsh-glob` |\n"
                                         "| standing | Rule | `core/mods/README.md § standing` |\n"
                                         "| gone-code | Rule | `core/mods/fix/hooks/rules.ts § bsd-sed` |\n"
                                         "| gone-row | Rule | `core/mods/README.md § What` |\n")
        root = self.brain(company)
        (root / "core" / "mods" / "fix" / "hooks").mkdir(parents=True)
        (root / "core" / "mods" / "fix" / "hooks" / "rules.ts").write_text("  { name: 'zsh-glob', fix: 1 },\n", encoding="utf-8")
        (root / "core" / "mods" / "README.md").write_text("# Mods\n\n| Mod | What |\n| --- | --- |\n| `standing` | x |\n",
                                                 encoding="utf-8")
        c, problems = self.build(root)
        self.assertEqual(c["checks"]["zsh-glob"], {"rule": "core/mods/fix/hooks/rules.ts § zsh-glob"})
        self.assertEqual(c["checks"]["standing"], {"rule": "core/mods/README.md § standing"})
        self.assertEqual(sorted(p for p in problems if "has no heading" in p), [
            "check gone-code: core/mods/fix/hooks/rules.ts has no heading 'bsd-sed'",
            "check gone-row: core/mods/README.md has no heading 'What'"],
            "code needs the text, markdown a heading or a row's first cell; a later cell is not one")

    def test_a_rule_from_check_settings_satisfies_checks_json(self):
        root = self.brain()
        (root / "layers" / "company" / "checks.json").write_text(json.dumps({"checks": [
            {"id": "em-dash-home"}, {"id": "gone", "rule": None, "noHome": "archived"},
            {"id": "twice", "group": "a"}, {"id": "twice", "group": "b"}]}), encoding="utf-8")
        _, problems = self.build(root)
        self.assertEqual(problems, ["check twice in layers/company/checks.json has no rule: list it in a rules "
                                    "file's checks: front matter"],
                         "a noHome row is export.py's list, and one id with two rows is one problem")

    def test_a_rule_resolves_through_an_import(self):
        # a brain from before AGENTS.md cites CLAUDE.md § Writing; CLAUDE.md now imports the manual
        root = self.brain()
        (root / "AGENTS.md").write_text("# Manual\n\n## Writing\n\nNo em dash.\n", encoding="utf-8")
        (root / "CLAUDE.md").write_text("# Claude Code entry\n\n@AGENTS.md\n", encoding="utf-8")
        (root / "layers" / "company" / "checks.json").write_text(json.dumps({"checks": [
            {"id": "via", "rule": "CLAUDE.md § Writing"},
            {"id": "lost", "rule": "CLAUDE.md § Gone"}]}), encoding="utf-8")
        _, problems = self.build(root)
        self.assertEqual([p for p in problems if "checks.json" in p], [
            "check lost in layers/company/checks.json: its rule 'CLAUDE.md § Gone' names a missing file or heading"])

    def test_a_row_rule_that_resolves_is_its_home(self):
        root = self.brain()
        (root / "layers" / "company" / "checks.json").write_text(json.dumps({"checks": [
            {"id": "own", "rule": "layers/company/CLAUDE.md § Writing"},
            {"id": "lost", "rule": "layers/company/CLAUDE.md § Gone"},
            {"id": "nofile", "rule": "nowhere.md § Writing"}]}), encoding="utf-8")
        _, problems = self.build(root)
        self.assertEqual(problems, [
            "check lost in layers/company/checks.json: its rule 'layers/company/CLAUDE.md § Gone' names a missing file or heading",
            "check nofile in layers/company/checks.json: its rule 'nowhere.md § Writing' names a missing file or heading"])



LAYERED_COMPANY_GATE = LAYERED_COMPANY + r"""
## Gate

| Key | Value |
| --- | --- |
| engRepos | `acme/app` (from locks.ts) |
| teams | `Atlas`, `Field Ops` (from schema.ts) |
| cpuCap | `the company cap` (from locks.ts) |
| mods.marketplace | `acme-mods` |
| prd.rightAfter.SUCCESS METRIC | `SUCCESS CRITERIA` |
| prd.milestoneName | `^M\d+:[ ]` |
| <key> | <`value`> |

### Ticket wording

| Ticket | Pattern | Flags | Unless | Note |
| --- | --- | --- | --- | --- |
| P-14 | `\bwebhooks?\b` | i | none | say event feed |
| P-14 | `appointment` | i | strip: `appointment type\|appointment reminder` | say booking |
| P-19 | `\bslot\b` |  | skip: `\bopening` | say opening |
"""

LAYERED_PERSONAL_GATE = LAYERED_PERSONAL + """
## Gate

| Key | Value |
| --- | --- |
| cpuCap | `the owner's cap` (from locks.ts) |
| mods.dir | `plugins` |
| quotes.open-files | `Pat, 2026-11-05: "ask first".` (from guards.ts) |
"""


class GateKeysTest(unittest.TestCase):
    """COMPANY and PERSONAL § Gate: the gate mod's own keys (core/mods/gate/hooks/data.ts GateKeys)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, company, personal):
        root = layered_brain(self.tmp / "b", company=company, personal=personal)
        layers = make_config.Layers(root, "layers/person", "layers/company")
        return make_config.build(root, lambda m: None, None, layers, root / "layers" / "brain.config.json")

    def test_both_layers_person_over_company_and_list_keys(self):
        g = self.build(LAYERED_COMPANY_GATE, LAYERED_PERSONAL_GATE)["gate"]
        self.assertEqual(g["engRepos"], ["acme/app"], "a list key stays a list with one item")
        self.assertEqual(g["teams"], ["Atlas", "Field Ops"])
        self.assertEqual(g["cpuCap"], "the owner's cap", "person wins over company")
        self.assertEqual(g["mods"], {"marketplace": "acme-mods", "dir": "plugins"}, "nested keys merge across layers")
        self.assertEqual(g["prd"]["rightAfter"], {"SUCCESS METRIC": "SUCCESS CRITERIA"}, "text after the last dot is kept")
        self.assertEqual(g["prd"]["milestoneName"], r"^M\d+:[ ]")
        self.assertEqual(g["quotes"], {"open-files": 'Pat, 2026-11-05: "ask first".'})
        self.assertNotIn("<key>", g, "a placeholder row is unset")

    def test_ticket_wording_table(self):
        w = self.build(LAYERED_COMPANY_GATE, LAYERED_PERSONAL)["gate"]["prd"]["wording"]
        self.assertEqual(w, [
            {"target": "P-14", "pattern": r"\bwebhooks?\b", "flags": "i", "message": "say event feed"},
            {"target": "P-14", "pattern": "appointment", "flags": "i", "strip": "appointment type|appointment reminder", "message": "say booking"},
            {"target": "P-19", "pattern": r"\bslot\b", "flags": "", "skip": r"\bopening", "message": "say opening"},
        ])

    def test_no_gate_heading_gives_an_empty_gate(self):
        self.assertEqual(self.build(LAYERED_COMPANY, LAYERED_PERSONAL)["gate"], {})

    def test_data_source_breaks_from_data_md(self):
        root = layered_brain(self.tmp / "d", company=LAYERED_COMPANY_GATE, personal=LAYERED_PERSONAL)
        data = HERE / "fixtures" / "templates" / "company" / "data.md"
        text = data.read_text(encoding="utf-8").replace(
            "- none\n\n## Other data sources",
            "- 2026-03-01: `invoice` billing moved to a new system (from knowledge/org/billing.md).\n"
            "- <YYYY-MM-DD>: `<files word>` <what changed>\n\n## Other data sources")
        (root / "layers/company/data.md").write_text(text, encoding="utf-8")
        layers = make_config.Layers(root, "layers/person", "layers/company")
        g = make_config.build(root, lambda m: None, None, layers, root / "layers" / "brain.config.json")["gate"]
        self.assertEqual(g["data"], {"sourceBreaks": [{"date": "2026-03-01", "files": "invoice",
                                                       "note": "billing moved to a new system"}]})
        self.assertEqual(g["engRepos"], ["acme/app"], "the § Gate keys still merge in")

    def test_data_source_breaks_unset_leaves_the_key_out(self):
        root = layered_brain(self.tmp / "t", company=LAYERED_COMPANY, personal=LAYERED_PERSONAL)
        (root / "layers/company/data.md").write_text((HERE / "fixtures" / "templates" / "company" / "data.md").read_text(encoding="utf-8"), encoding="utf-8")
        layers = make_config.Layers(root, "layers/person", "layers/company")
        self.assertEqual(make_config.build(root, lambda m: None, None, layers, root / "layers" / "brain.config.json")["gate"], {})


TOOLS_COMPANY = """# Company config

## Company

- Name: Acme
- Product terms file: [`product-terms.md`](./product-terms.md)

## Work tools

| Domain | Tool | Notes |
| --- | --- | --- |
| Tickets and projects | Jira (mcp__atlassian__) | |
| Team chat | Slack | |
| Meeting transcripts | Granola | |
| Product analytics | Amplitude (mcp__Amplitude__) | |
| Docs and specs | Notion | |
| Calendar | Google Calendar | |
| Email | Gmail | |
| Spreadsheets | Google Sheets | |
| Code repo | `~/code/app`, read-only, main | |
| Production database | read-only replica, notes in company/data.md | |

## Write gates

- Needs a yes before any write: ticket tool
- Never write at all: the production database
"""


class WorkToolsGateTest(unittest.TestCase):
    """Every connected tool's writes ask by default (connectors/README.md: writes: ask); the owner
    opts a tool out on the "Writes without asking" line."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, company=TOOLS_COMPANY, name="b"):
        warnings: list[str] = []
        c = make_config.build(brain(self.tmp / name, company=company), warnings.append)
        return c, warnings

    def test_every_work_tools_row_is_write_gated(self):
        c, warnings = self.build()
        ask = c["writeGates"]["ask"]
        for prefix in ("mcp__atlassian__", "mcp__claude_ai_Slack__", "mcp__plugin_slack_slack__",
                       "mcp__claude_ai_Granola__", "mcp__granola__", "mcp__Amplitude__",
                       "mcp__claude_ai_Notion__", "mcp__notion__", "mcp__claude_ai_Google_Calendar__",
                       "mcp__claude_ai_Gmail__", "mcp__claude_ai_Google_Sheets__"):
            self.assertIn(prefix, ask)
        self.assertEqual(ask[0], "mcp__atlassian__", "the named gates come first")
        self.assertEqual(len(ask), len(set(ask)))
        self.assertFalse([w for w in warnings if w.startswith("write gate:")], "paths and notes rows name no connector")

    def test_no_company_mode_gates_personal_rows(self):
        company = TOOLS_COMPANY.replace("- Name: Acme", "- Name: none")
        company = re.sub(r"## Write gates.*", "", company, flags=re.S)
        c, _ = self.build(company)
        self.assertIn("mcp__claude_ai_Google_Calendar__", c["writeGates"]["ask"])
        self.assertIn("mcp__claude_ai_Gmail__", c["writeGates"]["ask"])

    def test_writes_without_asking_opts_a_tool_out(self):
        company = TOOLS_COMPANY.replace("- Never write at all:",
                                        "- Writes without asking: Amplitude, Google Calendar\n- Never write at all:")
        c, _ = self.build(company)
        ask = c["writeGates"]["ask"]
        self.assertNotIn("mcp__Amplitude__", ask)
        self.assertNotIn("mcp__claude_ai_Google_Calendar__", ask)
        self.assertIn("mcp__claude_ai_Gmail__", ask)
        # A tool named on the "Needs a yes" line stays gated, opt-out or not.
        both = company.replace("- Needs a yes before any write: ticket tool",
                               "- Needs a yes before any write: ticket tool, Amplitude")
        self.assertIn("mcp__Amplitude__", self.build(both, "both")[0]["writeGates"]["ask"])

    def test_unknown_tools_warn_once_with_the_mcp_list_hint(self):
        company = TOOLS_COMPANY.replace("| Granola |", "| Zoom |").replace("| Gmail |", "| Trackly |")
        _, held = self.build(company, "before")
        self.assertFalse([w for w in held if w.startswith("write gate:")], "held until /connect has run")
        root = brain(self.tmp / "b", company=company)
        (root / "company" / "connectors.md").write_text("# Connectors\n", encoding="utf-8")
        warnings: list[str] = []
        make_config.build(root, warnings.append)
        gate = [w for w in warnings if w.startswith("write gate: no known connector prefix")]
        self.assertEqual(len(gate), 1, warnings)
        self.assertIn("Zoom", gate[0])
        self.assertIn("Trackly", gate[0])
        self.assertIn("claude mcp list", gate[0])

    def test_gate_naming_no_connector_is_plain_text(self):
        company = TOOLS_COMPANY.replace("at all: the production database", "at all: the production database, Notion")
        c, warnings = self.build(company)
        self.assertFalse([w for w in warnings if "production database" in w], warnings)
        self.assertIn("mcp__claude_ai_Notion__", c["writeGates"]["deny"])

    def test_engine_templates_gate_nothing_and_warn_nothing(self):
        warnings: list[str] = []
        c = make_config.build(template_brain(self.tmp / "t"), warnings.append)
        self.assertEqual(c["writeGates"]["ask"], [])
        self.assertFalse([w for w in warnings if w.startswith("write gate:")], warnings)

    def test_docs_tool_prefixes_go_to_gate_docs_prefixes(self):
        c, _ = self.build()
        self.assertEqual(c["gate"]["docsPrefixes"], ["mcp__claude_ai_Notion__", "mcp__notion__"])
        for tool, want in (("Confluence", ["mcp__atlassian__"]), ("Google Docs", ["mcp__claude_ai_Google_Drive__"])):
            c, _ = self.build(TOOLS_COMPANY.replace("| Docs and specs | Notion |", f"| Docs and specs | {tool} |"), tool)
            self.assertEqual(c["gate"]["docsPrefixes"], want, tool)
        brain_only = TOOLS_COMPANY.replace("| Docs and specs | Notion |", "| Docs and specs | this brain, `knowledge/` |")
        self.assertNotIn("docsPrefixes", self.build(brain_only, "brain")[0]["gate"])
        own = TOOLS_COMPANY + "\n## Gate\n\n| Key | Value |\n| --- | --- |\n| docsPrefixes | `mcp__wiki__` |\n"
        self.assertEqual(self.build(own, "own")[0]["gate"]["docsPrefixes"], ["mcp__wiki__"], "§ Gate wins")

    def test_slack_plugin_prefix_in_brackets(self):
        company = TOOLS_COMPANY.replace("| Team chat | Slack |", "| Team chat | Slack (mcp__plugin_slack_slack__) |")
        c, warnings = self.build(company)
        self.assertEqual(c["chat"]["connectorPrefix"], "mcp__plugin_slack_slack__")
        self.assertIn("mcp__plugin_slack_slack__slack_send_message", c["chat"]["sendTools"])
        self.assertIn("mcp__plugin_slack_slack__", c["writeGates"]["ask"])
        self.assertTrue(any("not confirmed" in w for w in warnings))


class ProductTermsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_default_from_the_company_line(self):
        c = make_config.build(template_brain(self.tmp / "t"))
        self.assertEqual(c["paths"]["productTerms"], "company/product-terms.md")
        c = make_config.build(brain(self.tmp / "b", company=TOOLS_COMPANY))
        self.assertEqual(c["paths"]["productTerms"], "company/product-terms.md")

    def test_bare_path_paths_row_and_unset(self):
        root = brain(self.tmp / "b", company=TOOLS_COMPANY.replace(
            "[`product-terms.md`](./product-terms.md)", "`knowledge/terms.md`"))
        (root / "knowledge").mkdir()
        (root / "knowledge" / "terms.md").write_text("x", encoding="utf-8")
        self.assertEqual(make_config.build(root)["paths"]["productTerms"], "knowledge/terms.md")
        row = TOOLS_COMPANY + "\n## Paths\n\n| What | Default | Path here |\n| --- | --- | --- |\n| Product terms | x | `docs/glossary.md` |\n"
        self.assertEqual(make_config.build(brain(self.tmp / "r", company=row))["paths"]["productTerms"], "docs/glossary.md")
        unset = TOOLS_COMPANY.replace("[`product-terms.md`](./product-terms.md)", "<file>")
        self.assertNotIn("productTerms", make_config.build(brain(self.tmp / "u", company=unset))["paths"])


class ConfigFixTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_writes_with_the_python_39_write_text(self):
        old = lambda p, data, encoding=None, errors=None: p.write_bytes(data.encode(encoding))
        root = brain(self.tmp / "b")
        with mock.patch.object(Path, "write_text", old):
            self.assertEqual(run("--brain", str(root))[0], 0)
        self.assertNotIn(b"\r", (root / "brain.config.json").read_bytes())

    def test_no_script_passes_newline_to_write_text(self):
        bad = []
        for folder in ("core", ".claude"):
            for f in (ENGINE / folder).rglob("*.py"):
                for node in ast.walk(ast.parse(f.read_text(encoding="utf-8-sig"))):
                    if (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "write_text"
                            and any(k.arg == "newline" for k in node.keywords)):
                        bad.append(f"{f.relative_to(ENGINE).as_posix()}:{node.lineno}")
        self.assertEqual(bad, [], "write_text(newline=) needs Python 3.10; the docs support 3.9")

    def test_register_writes_where_the_readers_look(self):
        import claude_config
        root = brain(self.tmp / "b")
        env = {"PM_BRAIN_HOME": str(self.tmp / "pbh"), "CLAUDE_CONFIG_DIR": str(self.tmp / "cfg"),
               "HOME": str(self.tmp / "home"), "USERPROFILE": str(self.tmp / "home")}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(run("--brain", str(root), "--register")[0], 0)
            self.assertEqual(claude_config.read_pointer(), (root / "brain.config.json").resolve())

    def test_register_leaves_a_pointer_that_does_not_parse(self):
        root = brain(self.tmp / "b")
        pointer = self.tmp / "home" / ".claude" / "pm-brain.json"
        pointer.parent.mkdir(parents=True)
        bad = b'{"brainConfig": "x", "gatesOff": {"locks": {"checks.json": [{"id": "my-row"}]}},}'
        pointer.write_bytes(bad)
        code, _, err = run("--brain", str(root), "--register", "--home", str(self.tmp / "home"))
        self.assertEqual(pointer.read_bytes(), bad)
        self.assertEqual(code, 2)
        self.assertIn(str(pointer), err)

    def test_stdout_with_a_broken_config_writes_no_backup(self):
        root = brain(self.tmp / "b")
        (root / "brain.config.json").write_text('{"overrides": {"a": 1},}', encoding="utf-8")
        self.assertEqual(run("--brain", str(root), "--stdout")[0], 2)
        self.assertEqual(list(root.glob("*.bak")), [])

    def test_out_on_another_drive_names_the_full_brain_path(self):
        root = brain(self.tmp / "b").resolve()
        with mock.patch.object(make_config.os.path, "relpath", side_effect=ValueError("path is on mount 'D:'")):
            c = make_config.build(root, out=self.tmp / "other" / "brain.config.json")
        self.assertEqual(c["brainRoot"], root.as_posix())

    def test_the_rebuild_command_names_this_machines_python(self):
        root = brain(self.tmp / "b")
        with mock.patch.object(make_config, "PY", "python3", create=True):
            _, out, _ = run("--brain", str(root), "--check")
        self.assertIn("run python3 ", out)

    def test_no_script_prints_a_fixed_windows_launcher(self):
        # A string that runs a command with py -3 and says nothing of python3 fails on a Mac.
        bad = []
        for f in sorted((ENGINE / "core" / "scripts").glob("*.py")):
            tree = ast.parse(f.read_text(encoding="utf-8-sig"))
            docs = {id(n.body[0].value) for n in ast.walk(tree)
                    if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(n)}
            for n in ast.walk(tree):
                if (isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
                        and re.search(r"py -3 \S|py -3 $", n.value) and "python3" not in n.value):
                    bad.append(f"{f.name}:{n.lineno}")
        self.assertEqual(bad, [])

    def test_the_rebuild_command_works_on_a_layered_brain(self):
        root = layered_brain(self.tmp / "b")
        _, out, _ = run("--brain", str(root), *LAYERED_ARGS, "--check", "--quiet")
        args = shlex.split(out.split("; run ", 1)[1].split("make_config.py\" ", 1)[1].replace("\\", "/"))
        self.assertEqual(run(*args)[0], 0)
        self.assertEqual(run("--brain", str(root), *LAYERED_ARGS, "--check")[0], 0)

    def test_a_check_settings_rule_follows_the_claude_md_import(self):
        row = "\n## Check settings\n\n| Check | Setting | Value |\n| --- | --- | --- |\n| my-check | Rule | `CLAUDE.md \u00a7 %s` |\n"
        for name, section, want in (("b", "Make nothing up", 0), ("c", "Gone", 1)):
            root = brain(self.tmp / name, personal=PERSONAL + row % section)
            (root / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
            (root / "AGENTS.md").write_text("# Agents\n\n## Make nothing up\n\ntext\n", encoding="utf-8")
            problems: list[str] = []
            make_config.build(root, problem=problems.append)
            self.assertEqual(len(problems), want, problems)

    def test_a_never_word_with_a_slash_stays_whole(self):
        self.assertEqual(make_config.never_words('leverage, and/or, "circle back"'), ["leverage", "and/or", "circle back"])
        self.assertEqual(make_config.never_words("<list>"), [])

    def test_a_catalog_tool_with_a_semicolon_is_one_tool(self):
        known = {"tl;dv": [], "linear": []}
        self.assertEqual(make_config.work_tool_items(
            make_config.sections("## Work tools\n\n| Domain | Tool | Notes |\n| --- | --- | --- |\n"
                                 "| Meeting transcripts | TL;DV; Granola | |\n"), known),
            [("meeting transcripts", "tl;dv"), ("meeting transcripts", "Granola")])

    def test_opting_one_tool_out_keeps_the_gate_of_its_prefix_neighbor(self):
        def ask(name, tickets, line):
            company = (TOOLS_COMPANY.replace("Jira (mcp__atlassian__)", tickets).replace("| Notion |", "| Confluence |")
                       .replace("- Needs a yes before any write: ticket tool\n", f"- Writes without asking: {line}\n"))
            return make_config.build(brain(self.tmp / name, company=company))["writeGates"]["ask"]
        self.assertIn("mcp__atlassian__", ask("a", "Linear, Jira", "Confluence"))
        self.assertNotIn("mcp__atlassian__", ask("b", "Linear, Jira", "Confluence, Jira"))
        self.assertNotIn("mcp__atlassian__", ask("c", "Linear", "Confluence"))
        self.assertNotIn("mcp__atlassian__", ask("d", "Jira", "Confluence, ticket tool"))

    def test_tools_names_survive_the_next_run(self):
        root = brain(self.tmp / "b", company=COMPANY.replace("| Team chat | Slack |", "| Team chat | Mattermost |"))
        names = self.tmp / "tools.txt"
        read = lambda: json.loads((root / "brain.config.json").read_text(encoding="utf-8"))
        for tool in ("reply_thread", "send_dm"):
            names.write_text(f"mcp__mattermost__{tool}\nmcp__mattermost__list_posts\n", encoding="utf-8")
            self.assertEqual(run("--brain", str(root), "--tools", str(names))[0], 0)
            self.assertEqual(run("--brain", str(root), "--check")[0], 0)
            run("--brain", str(root))
            self.assertEqual(read()["chat"], {"connectorPrefix": "mcp__mattermost__", "sendTools": [f"mcp__mattermost__{tool}"]})
        slack = brain(self.tmp / "s")
        names.write_text("mcp__claude_ai_Slack__slack_send_message mcp__claude_ai_Slack__slack_schedule_message", encoding="utf-8")
        run("--brain", str(slack), "--tools", str(names))
        run("--brain", str(slack))
        self.assertIn("mcp__claude_ai_Slack__slack_send_message",
                      json.loads((slack / "brain.config.json").read_text(encoding="utf-8"))["chat"]["sendTools"])

    def test_a_blank_value_never_takes_the_next_line(self):
        self.assertEqual(make_config.field("- Name:\n- Role: PM\n", "Name"), "")
        self.assertEqual(make_config.field("- Name: Sam \n- Role: PM\n", "Name"), "Sam")


# end ConfigFixTest
class QuietCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_quiet_check_is_silent_when_current_and_one_line_when_stale(self):
        root = brain(self.tmp / "b", company=TOOLS_COMPANY)
        home = str(self.tmp / "home")
        self.assertEqual(run("--brain", str(root), "--home", home)[0], 0)
        self.assertEqual(run("--brain", str(root), "--home", home, "--check", "--quiet"), (0, "", ""))
        company = root / "company" / "COMPANY.md"
        company.write_text(TOOLS_COMPANY.replace("Jira (mcp__atlassian__)", "Linear"), encoding="utf-8")
        code, out, err = run("--brain", str(root), "--home", home, "--check", "--quiet")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertIn(f'--brain "{root.resolve()}"', out)


class ChecksFileTest(unittest.TestCase):
    """The mods run no row check without the merged checks.json, so make_config builds it too."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = brain(self.tmp / "b", company=TOOLS_COMPANY)
        self.home = str(self.tmp / "home")
        self.row = {"id": "word-count", "tiers": {"reply": "warn"}, "match": "code", "in": "core/mods/reply-check",
                    "message": "m", "rule": "company/COMPANY.md § Company", "source": "t"}
        self.write(self.row)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, *rows):
        (self.root / "company" / "checks.json").write_text(json.dumps({"checks": list(rows)}), encoding="utf-8")

    def merged(self):
        return [r["id"] for r in json.loads((self.root / "checks.json").read_text(encoding="utf-8"))["checks"]]

    def test_a_run_writes_the_merged_rows_and_check_finds_them_missing_or_stale(self):
        args = ("--brain", str(self.root), "--home", self.home)
        self.assertEqual(run(*args)[0], 0)
        self.assertEqual(self.merged(), ["word-count"])
        self.assertEqual(run(*args, "--check", "--quiet"), (0, "", ""))
        (self.root / "checks.json").unlink()
        code, out, _ = run(*args, "--check", "--quiet")
        self.assertEqual((code, "checks.json is missing" in out), (1, True))
        run(*args)
        self.write(self.row, {**self.row, "id": "line-cite"})
        code, out, _ = run(*args, "--check", "--quiet")
        self.assertEqual((code, "checks.json is stale" in out), (1, True))
        run(*args)
        self.assertEqual(self.merged(), ["word-count", "line-cite"])

    def test_a_bad_row_warns_and_keeps_the_last_file(self):
        args = ("--brain", str(self.root), "--home", self.home)
        run(*args)
        self.write({**self.row, "id": "Bad Id"})
        code, _, err = run(*args)
        self.assertEqual(code, 0)
        self.assertIn("checks.json not written", err)
        self.assertEqual(self.merged(), ["word-count"])


if __name__ == "__main__":
    unittest.main()
