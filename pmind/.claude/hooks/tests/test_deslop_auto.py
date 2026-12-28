#!/usr/bin/env python3
"""Tests for .claude/hooks/deslop_auto.py. Python 3 stdlib only.

Run: py -3 .claude/hooks/tests/test_deslop_auto.py   (python3 on Mac and Linux)
"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))
import deslop_auto as D  # noqa: E402

PROSE = " ".join(["word"] * 40)


def user(text):
    return {"type": "user", "message": {"role": "user", "content": text}}


def tool_result():
    return {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}


def call(name, **inp):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}


class PromptTest(unittest.TestCase):
    def test_send_line_follows_the_report_the_cut_row(self):
        self.assertIn("the word counts only when the `Report the cut:` row asks for them", D.SEND_LINE)
        self.assertNotIn("no cut report", D.SEND_LINE)

    def test_send_asks(self):
        for p in ("Write a Slack post for the #product channel announcing the launch.",
                  "Draft an email to Maya at Brightline asking if they want to be a design partner.",
                  "Write the WHY section of my PRD in task/prd.md from my notes.",
                  "update the status doc", "Write my weekly status for Sam, my manager.",
                  "prepare a deck for the QBR", "Can you write the post?", "ok, now draft the email to Dana",
                  "I need you to update the status doc", "What's open? Then write the recap.", "for the launch post, write 3 lines",
                  "Please answer Dana's email", "1. write the changelog", "hey, turn this into a post", "I\u2019m writing a memo, take it on",
                  "When you are done, send the update to the team", "update the status, then update the lint rules",
                  "send an update to the team", "write an update for Dana", "draft a reply", "Draft for Dana: update on the beta",
                  "reply to Dana about the renewal", "Can you reply all with the new date?"):
            self.assertTrue(D.is_send_ask(p), p)

    def test_not_send_asks(self):
        for p in ("Should Alert digest be on by default for existing tenants?",
                  "fix the bug in foo.py", "write a script that counts rows", "update the config",
                  "deslop task/post.md", "humanize this", "what's open?", "What does this doc say about the update?",
                  "What is the status of the update?", "Give me the answer from the doc", "How do I make the status page load faster?",
                  "Did they reply to my message?", "Did Dana send the deck?", "update me on the doc", "make sure the doc is right",
                  "How do I write and send a post?", "Answer this: what does the doc say?", "update the dependencies",
                  "please update the button color to blue", "Update the lockfile, then update the lint rules",
                  "Update the lockfile and create the folder", "update the page, then send it to staging",
                  "the reply is slow", "reply to me in one line", "reply to this with yes or no", "please update about page",
                  "Did you reply to Dana?"):
            self.assertFalse(D.is_send_ask(p), p)

    def run_hook(self, event, payload, mode="always"):
        out = []
        with mock.patch.object(D, "mode", return_value=mode), \
             mock.patch.object(sys, "stdin", **{"buffer.read.return_value": json.dumps(payload).encode()}), \
             mock.patch("builtins.print", side_effect=lambda s: out.append(s)):
            self.assertEqual(D.main(["x", event]), 0)
        return out

    def test_prompt_lines(self):
        send = self.run_hook("prompt", {"prompt": "Draft an email to Noa"})
        self.assertIn("run /deslop", json.loads(send[0])["hookSpecificOutput"]["additionalContext"])
        # De-slop runs only on what leaves Claude; a plain prompt gets no context at all.
        self.assertEqual(self.run_hook("prompt", {"prompt": "is the launch on track?"}), [])
        self.assertEqual(self.run_hook("prompt", {"prompt": "tell me about the digest in detail"}), [])
        self.assertEqual(self.run_hook("prompt", {"prompt": "fix the bug in foo.py"}), [])
        self.assertEqual(self.run_hook("prompt", {"prompt": "/deslop drafts/a.md"}), [])
        # a send ask in every word but the slash: only the slash-command rule keeps it silent
        self.assertTrue(D.is_send_ask("/notes, write a status message for Sam"))
        self.assertEqual(self.run_hook("prompt", {"prompt": "/notes, write a status message for Sam"}), [])
        self.assertEqual(self.run_hook("prompt", {"prompt": "Draft an email to Noa"}, mode="on ask"), [])
        # On release: an ask for a report and a handoff is internal work, and so is an ask for a draft.
        internal = "update REPORT.md and write the status report, then draft the handoff message for the other window"
        self.assertTrue(self.run_hook("prompt", {"prompt": internal}), "always still fires on it")
        for p in (internal, "Draft an email to Noa"):
            self.assertEqual(self.run_hook("prompt", {"prompt": p}, mode="on release"), [], p)
        self.assertEqual(self.run_hook("prompt", {"prompt": "<task-notification>Background command completed. Update the status message.</task-notification>"}), [])
        self.assertNotIn("run /deslop", "".join(self.run_hook("prompt", {"prompt": "Draft a message to the coordinator agent"})))

    def test_paths_are_absolute_outside_the_brain(self):
        # The home settings run this hook in every project; brain-relative paths name nothing there.
        root = json.dumps(D.ROOT.as_posix())[1:-1]   # as the hook prints it, in JSON
        other = tempfile.mkdtemp()
        slack = {"tool_name": "mcp__slack__slack_post_message", "tool_input": {"text": PROSE},
                 "transcript_path": "nope", "session_id": "t"}
        log = Path(other) / "t.jsonl"
        draft = Path(other) / "email.md"
        draft.write_text(PROSE, "utf-8")
        log.write_text("\n".join(map(json.dumps, (user("Draft an email to Noa"), call("Write", file_path=str(draft))))), "utf-8")
        events = (("prompt", {"prompt": "Draft an email to Noa"}), ("pretool", slack),
                  ("stop", {"transcript_path": str(log)}))
        try:
            state = lambda s: Path(tempfile.mkdtemp(dir=other)) / "s.json"  # noqa: E731  a fresh state per call
            for event, payload in events:
                with mock.patch.object(D, "_state_file", side_effect=state):
                    with mock.patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": other}):
                        out = self.run_hook(event, payload)[0]
                    with mock.patch.dict("os.environ", {"CLAUDE_PROJECT_DIR": str(D.ROOT)}):
                        inside = self.run_hook(event, payload)[0]
                for full in ("/.claude/commands/deslop.md", "/personal/PERSONAL.md") + (("/drafts/",) if event != "stop" else ()):
                    self.assertIn(root + full, out, event)
                self.assertNotIn(root, inside, event)
        finally:
            shutil.rmtree(other, ignore_errors=True)

    def test_stop_hook_active_always_passes(self):
        # a turn the hook does hold, so only the flag lets it through
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        t = d / "t.jsonl"
        (d / "email.md").write_text(PROSE, "utf-8")
        t.write_text("\n".join(map(json.dumps, (user("Draft an email to Noa about the beta"),
                                                 call("Write", file_path=str(d / "email.md"))))), "utf-8")
        held = self.run_hook("stop", {"stop_hook_active": False, "transcript_path": str(t)})
        self.assertEqual(json.loads(held[0])["decision"], "block")
        self.assertEqual(self.run_hook("stop", {"stop_hook_active": True, "transcript_path": str(t)}), [])


class StopTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "drafts").mkdir()
        (self.root / "core").mkdir()
        self.draft = self.root / "drafts" / "post.md"
        self.draft.write_text(PROSE, encoding="utf-8")
        self.engine = self.root / "core" / "rule.md"
        self.engine.write_text(PROSE, encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def reason(self, entries):
        return D.stop_reason(entries, self.root)

    def test_outbound_write_without_pass_blocks(self):
        r = self.reason([user("hello"), call("Write", file_path=str(self.draft), content=PROSE), tool_result()])
        self.assertIn(str(self.draft), r)

    def test_pass_after_write_clears(self):
        e = [user("hello"), call("Write", file_path=str(self.draft)), tool_result(),
             call("Bash", command="py -3 core/scripts/deslop_facts.py verify a b")]
        self.assertIsNone(self.reason(e))

    def test_pass_before_write_does_not_count(self):
        e = [user("hello"), call("Bash", command="py -3 core/scripts/deslop.py --write x"),
             call("Write", file_path=str(self.draft))]
        self.assertIsNotNone(self.reason(e))

    def test_a_file_needs_the_pass_after_its_last_write(self):
        other = self.root / "drafts" / "note.md"
        other.write_text(PROSE, encoding="utf-8")
        ran = call("Bash", command="py -3 core/scripts/deslop_facts.py verify a b")
        a, b = (call("Write", file_path=str(f)) for f in (self.draft, other))
        ask = user("hello")
        self.assertIn(str(self.draft), self.reason([ask, a, ran, a]))
        self.assertIn(str(self.draft), self.reason([ask, a, ran, call("Edit", file_path=str(self.draft))]))
        r = self.reason([ask, a, ran, b])
        self.assertIn(str(other), r)
        self.assertNotIn(str(self.draft), r, "passed already")
        for calls in ([a, ran], [a, ran, b, ran], [a, b, ran], [a, ran, call("Read", file_path=str(self.draft))]):
            self.assertIsNone(self.reason([ask, *calls]), calls)
        post = user("Write a post about the launch")
        self.assertIsNone(self.reason([post, a, ran]))
        self.assertIsNone(self.reason([post, ran]))
        self.assertIsNotNone(self.reason([post, a, ran, a]))

    def test_engine_code_short_and_named_are_skipped(self):
        code = self.root / "drafts" / "x.py"
        code.write_text(PROSE, encoding="utf-8")
        short = self.root / "drafts" / "short.md"
        short.write_text("two words", encoding="utf-8")
        for f in (self.engine, code, short):
            self.assertIsNone(self.reason([user("hi"), call("Write", file_path=str(f))]), f)
        self.assertIsNone(self.reason([user("deslop drafts/post.md"), call("Write", file_path=str(self.draft))]))

    def test_a_chat_reply_is_never_held(self):
        for ask in ("Draft an email to Noa about the beta", "Write my weekly status for Sam", self.TEST_SET_ASK):
            self.assertIsNone(self.reason([user(ask), call("Read", file_path="notes/x.md")]), ask)
        # the file that carries the text is still held
        self.assertIn(str(self.draft), self.reason([user("Draft an email to Noa"), call("Write", file_path=str(self.draft))]))

    # Live bug 2026-12-23: "PRD" in this ask read as a PRD to write, so the prompt got the send line and a chat
    # report on test runs was held.
    TEST_SET_ASK = ("1. Score the final text against the current stress skill on all three tasks. If it passes, merge it, "
                    "run the self-tests and publish.\n2. Fix the two misses in the stress skill, then rescore the PRD and "
                    "changelog tasks.\n3. Write a version 2 of stress-corrections-types with harder PRD and analysis tasks, "
                    "built on my corrections. Freeze it before any run, then score the stress skill.")

    def test_a_test_set_ask_is_no_send_ask(self):
        for p in (self.TEST_SET_ASK, "write harder PRD and analysis tasks", "create email fixtures", "Write the changelog checks",
                  "make a deck, changelog and PRD test set", "write a status hook"):
            self.assertFalse(D.is_send_ask(p), p)
        for p in ("write the PRD and send it to the team", "Draft a post and test it on Sam", "write a post about the test runs",
                  "write harder PRD tasks, then draft the email to Dana"):
            self.assertTrue(D.is_send_ask(p), p)

    def test_test_files_are_not_outbound(self):
        for d in ("fixtures", "tests", "evals/post", "set/Fixtures/v2"):
            f = self.root / d / "prd.md"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(PROSE, encoding="utf-8")
            self.assertIsNone(self.reason([user(self.TEST_SET_ASK), call("Write", file_path=str(f))]), d)
        near = self.root / "latest" / "prd.md"
        near.parent.mkdir()
        near.write_text(PROSE, encoding="utf-8")
        self.assertIsNotNone(self.reason([user("hello"), call("Write", file_path=str(near))]))

    def test_slash_command_wrapper_is_no_send_ask(self):
        wrapped = ("<command-message>notes</command-message>\n<command-name>/notes</command-name>\n"
                   "<command-args>taking notes. dont change the draft yet</command-args>")
        self.assertEqual(D.typed(wrapped), "/notes taking notes. dont change the draft yet")
        self.assertEqual(D.typed("plain words"), "plain words")
        self.assertIsNone(self.reason([user(wrapped), call("Bash", command="cat >> notes/x.md")]))
        # the same with words that are a send ask on their own: only the slash keeps the turn free
        ask = "write a status message for Sam"
        self.assertTrue(D.is_send_ask(ask))
        sent = wrapped.replace("taking notes. dont change the draft yet", ask)
        self.assertIsNone(self.reason([user(sent), call("Bash", command="cat >> notes/x.md")]))
        # a file the command writes still needs the pass
        self.assertIsNotNone(self.reason([user(wrapped), call("Write", file_path=str(self.draft))]))

    def test_a_brief_file_handed_to_agents_is_not_outbound(self):
        # Live bug 2026-12-22: a brief saved as BRIEF.md for seven agents was held at every turn end.
        d = tempfile.mkdtemp()
        brief, other = os.path.join(d, "BRIEF.md"), os.path.join(d, "memo.md")
        for p in (brief, other):
            Path(p).write_text(PROSE, encoding="utf-8")
        ask = user("port the fixes to both repos, test each one and commit locally")
        fwd = brief.replace("\\", "/")
        bash = re.sub(r"^([A-Za-z]):", lambda m: "/" + m.group(1).lower(), fwd)
        with mock.patch.object(D, "in_scope", return_value=True):
            for form in (brief, fwd, bash):
                handed = call("Agent", prompt=f"Read {form}. Follow it.")
                self.assertIsNone(D.stop_reason([ask, call("Write", file_path=brief), handed]), form)
            handed = call("Agent", prompt=f"Read {fwd} first.")
            self.assertIn("memo.md", D.stop_reason([ask, call("Write", file_path=brief), call("Write", file_path=other), handed]) or "")
            self.assertIn("BRIEF.md", D.stop_reason([ask, call("Write", file_path=brief)]) or "")
            near = call("Agent", prompt=f"Read {fwd}.bak first.")
            self.assertIn("BRIEF.md", D.stop_reason([ask, call("Write", file_path=brief), near]) or "")
            send = user("Draft an email to Maya at Brightline")
            self.assertIn("BRIEF.md", D.stop_reason([send, call("Write", file_path=brief), handed]) or "")

    def test_messages_to_agents_are_not_outbound(self):
        # Live bug 2026-12-19: a lead turn whose only drafted text was SendMessage notes to subagents was held.
        notes = [user("Send the update message to the deslop stream"),
                 call("SendMessage", to="stream-d", message=PROSE)]
        self.assertIsNone(self.reason(notes))
        ask = user("Write a status message for Sam")
        for tool in ("SendMessage", "Agent", "Task"):
            self.assertIsNone(self.reason([ask, call(tool, message=PROSE)]), tool)
        self.assertFalse(D.is_send_ask("send a message to the subagent with the new brief"))
        # A file that leaves the chat is still held, agents or not.
        e = [user("hello"), call("SendMessage", message="x"), call("Write", file_path=str(self.draft))]
        self.assertIsNotNone(self.reason(e))

    def test_injected_notices_are_not_prompts(self):
        note = user("<task-notification>Background command completed. Update the status message.</task-notification>")
        e = [user("thanks, what time is it?"), note]
        self.assertIsNone(self.reason(e))
        self.assertIsNone(D._prompt_text(user("<system-reminder>write the post</system-reminder>")))

    def test_only_the_last_turn_counts(self):
        e = [user("Draft an email to Noa"), call("Write", file_path=str(self.draft)), user("thanks, what time is it?")]
        self.assertIsNone(self.reason(e))

    def test_scope(self):
        self.assertTrue(D.in_scope(self.root / "drafts" / "a.md", self.root))
        self.assertTrue(D.in_scope(self.root / "task" / "a.md", self.root))
        self.assertTrue(D.in_scope(self.root / "knowledge" / "product" / "specs" / "a.md", self.root))
        self.assertFalse(D.in_scope(self.root / "knowledge" / "org" / "a.md", self.root))
        self.assertFalse(D.in_scope(self.root / "personal" / "PERSONAL.md", self.root))
        self.assertFalse(D.in_scope(self.root / "company" / "COMPANY.md", self.root))
        self.assertFalse(D.in_scope(Path(tempfile.gettempdir()) / ".claude" / "projects" / "m" / "MEMORY.md", self.root))
        self.assertFalse(D.in_scope(self.root / "drafts" / "a.json", self.root))
        other = Path(tempfile.mkdtemp())
        try:
            (other / "core").mkdir()
            (other / "AGENTS.md").write_text("# x", encoding="utf-8")
            self.assertFalse(D.in_scope(other / "core" / "rules" / "a.md", self.root))
            self.assertTrue(D.in_scope(other / "drafts" / "a.md", self.root))
        finally:
            shutil.rmtree(other, ignore_errors=True)


class ReplyTest(unittest.TestCase):
    """Chat answers never leave Claude: never held, however long."""
    def say(self, text):
        return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}

    def test_long_answer_is_not_blocked(self):
        e = [user("Should the digest go out at 09:00 for everyone?"), self.say(" ".join(["w"] * 400))]
        self.assertIsNone(D.stop_reason(e))
        self.assertFalse(hasattr(D, "reply_line"))
        self.assertFalse(hasattr(D, "reply_reason"))


class PreToolTest(unittest.TestCase):
    """Outbound tool calls: denied once without a prior pass, pass after one, never loop."""
    HTML = "<!DOCTYPE html><html><style>p{color:red}</style><body><p>" + PROSE + "</p></body></html>"

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.state = self.dir / "state.json"

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def deny(self, name, inp, entries=None, state=None):
        return D.pretool_reason(name, inp, entries or [user("make the launch page")], state=state or self.state)

    def test_publish_version_denied_once_then_passes(self):
        inp = {"content": self.HTML, "title": "Launch"}
        r = self.deny("mcp__claude-artifacts__publish_version", inp)
        self.assertIn("run /deslop on this text first", r.replace("Run", "run"))
        self.assertIsNone(self.deny("mcp__claude-artifacts__publish_version", inp))  # retry passes, no loop

    def test_publish_passes_after_a_pass(self):
        e = [user("make the launch page"), call("Skill", skill="deslop", args="drafts/page.md"), tool_result()]
        self.assertIsNone(self.deny("mcp__claude-artifacts__publish_version", {"content": self.HTML}, e))
        e = [user("make the launch page"), call("Bash", command="py -3 core/scripts/deslop_facts.py verify a b")]
        self.assertIsNone(self.deny("mcp__claude-artifacts__edit_version",
                                    {"edits": [{"old_text": "a", "new_text": PROSE}]}, e))

    def test_new_turn_denies_again(self):
        inp = {"content": self.HTML}
        self.assertIsNotNone(self.deny("mcp__claude-artifacts__publish_version", inp))
        self.assertIsNotNone(self.deny("mcp__claude-artifacts__publish_version", inp,
                                       [user("make the launch page"), user("now the pricing page")]))

    def test_artifact_code_and_short_text_pass(self):
        code = "<html><script>" + " ".join(["let x = 1;"] * 50) + "</script><body><p>Hi</p></body></html>"
        self.assertIsNone(self.deny("mcp__claude-artifacts__publish_version", {"content": code}))
        self.assertIsNone(self.deny("mcp__claude-artifacts__edit_version",
                                    {"edits": [{"old_text": "a", "new_text": "<div class='x'>two words</div>"}]}))
        page = self.dir / "index.html"
        page.write_text(self.HTML, "utf-8")
        data = self.dir / "data.json"
        data.write_text(json.dumps({"rows": [PROSE]}), "utf-8")
        self.assertIsNone(self.deny("mcp__claude-artifacts__publish_files",
                                    {"files": [{"as": "data.json", "path": str(data)}]}))
        self.assertIsNotNone(self.deny("mcp__claude-artifacts__publish_files",
                                       {"files": [{"as": "index.html", "path": str(page)}]}))
        self.assertIsNone(self.deny("mcp__claude-artifacts__read_artifact", {"slug": PROSE}))

    def test_builtin_artifact_tool(self):
        # The built-in Artifact tool names the page by file_path; no action is a publish.
        page = self.dir / "page.html"
        page.write_text(self.HTML, "utf-8")
        self.assertIsNotNone(self.deny("Artifact", {"file_path": str(page)}))
        self.assertIsNone(self.deny("Artifact", {"file_path": str(page)}))  # retry passes, no loop
        self.assertIsNotNone(self.deny("Artifact", {"action": "publish", "file_path": str(page)},
                                       state=self.dir / "p.json"))
        for i, inp in enumerate(({"action": "read", "file_path": str(page)}, {"action": "list"},
                                 {"file_path": str(self.dir / "missing.html")})):
            self.assertIsNone(self.deny("Artifact", inp, state=self.dir / f"r{i}.json"), inp)

    def test_settings_send_the_artifact_tool_to_the_hook(self):
        hooks = json.loads((HOOKS.parent / "settings.json").read_text("utf-8"))["hooks"]["PreToolUse"]
        matcher = next(h["matcher"] for h in hooks if "deslop_auto.sh" in h["hooks"][0]["command"])
        for tool in ("Artifact", "Bash", "PowerShell", "mcp__claude-artifacts__publish_version"):
            self.assertRegex(tool, f"^(?:{matcher})$")

    def test_slack_and_gmail_sends(self):
        for name, inp in (("mcp__slack__slack_post_message", {"channel_id": "C1", "text": PROSE}),
                          ("mcp__claude_ai_Gmail__send_email", {"to": "a@b.c", "body": PROSE}),
                          ("mcp__gmail__create_draft", {"body": PROSE}),
                          ("mcp__notion__notion-create-pages", {"content": PROSE}),
                          ("mcp__google_docs__create_document", {"body": PROSE}),
                          ("mcp__claude_ai_Google_Docs__create_document", {"body": PROSE}),
                          ("mcp__claude_ai_Linear__save_issue", {"title": "x", "description": PROSE}),
                          ("mcp__claude_ai_Linear__save_project", {"description": PROSE}),
                          ("mcp__claude_ai_Linear__save_document", {"content": PROSE}),
                          ("mcp__linear__create_issue", {"title": "x", "description": PROSE})):
            state = self.dir / (name + ".json")
            self.assertIsNotNone(self.deny(name, inp, state=state), name)
            self.assertIsNone(self.deny(name, inp, state=state), name)  # second attempt passes
            e = [user("post it"), call("Skill", skill="deslop")]
            self.assertIsNone(self.deny(name, inp, e, state=self.dir / (name + "-2.json")), name)

    def test_reads_and_short_fields_pass(self):
        self.assertIsNone(self.deny("mcp__slack__slack_post_message", {"channel_id": "C1", "text": "done, thanks"}))
        self.assertIsNone(self.deny("mcp__slack__slack_get_channel_history", {"channel_id": "C1"}))
        self.assertIsNone(self.deny("mcp__slack__slack_search_public", {"query": PROSE}))
        self.assertIsNone(self.deny("mcp__linear__update_issue", {"id": "X-1", "state": "Done"}))
        self.assertIsNone(self.deny("mcp__claude-in-chrome__form_input", {"value": PROSE}))
        self.assertIsNone(self.deny("mcp__plugin_claude-platform_docs__post_query", {"q": PROSE}))

    def test_agents_are_never_held(self):
        for name, inp in (("SendMessage", {"to": "a", "message": PROSE}), ("Agent", {"prompt": PROSE}),
                          ("Task", {"prompt": PROSE})):
            self.assertIsNone(self.deny(name, inp), name)

    def test_gh_bodies(self):
        cmd = 'gh pr create --title "Fix" --body "' + PROSE + '"'
        self.assertIsNotNone(self.deny("Bash", {"command": cmd}))
        self.assertIsNone(self.deny("Bash", {"command": cmd}))  # retry passes
        self.assertIsNotNone(self.deny("PowerShell", {"command": "gh issue create -t x --body-file drafts/a.md"},
                                       state=self.dir / "ps.json"))
        self.assertIsNone(self.deny("Bash", {"command": cmd + "  # deslop: done"}, state=self.dir / "f.json"))
        self.assertIsNone(self.deny("Bash", {"command": "gh pr view 12"}, state=self.dir / "v.json"))
        self.assertIsNone(self.deny("Bash", {"command": 'gh pr create --fill'}, state=self.dir / "g.json"))
        self.assertIsNone(self.deny("Bash", {"command": 'gh pr comment 3 --body "LGTM"'}, state=self.dir / "c.json"))

    def test_gh_heredoc_body_counts_whatever_follows_it(self):
        for i, (body, tail) in enumerate(((PROSE, " 2>&1"), (PROSE + " a -> b", ""),
                                          (PROSE + "\nCo-Authored-By: C <c@example.com>", ""))):
            cmd = f"gh pr create --title x --body \"$(cat <<'EOF'\n{body}\nEOF\n)\"{tail}"
            self.assertIsNotNone(self.deny("Bash", {"command": cmd}, state=self.dir / f"h{i}.json"), cmd)
        self.assertEqual(D.visible_words("a < b and <b>c</b> > d <!-- x y -->"), 7)

    def test_gh_body_the_shell_reads_is_held(self):
        # Its words are not in the command, so the word count alone let it out (2026-12-27).
        api = "gh api repos/o/r/issues/3/comments"
        for i, (tool, cmd) in enumerate((
                ("Bash", 'gh pr create --title T --body "$(cat task/pr-draft.md)"'),
                ("Bash", 'gh pr create --title T --body="$(<task/pr-draft.md)"'),
                ("Bash", 'gh pr create --title T \\\n  --body "$(cat "my draft.md")"'),
                ("Bash", 'gh pr create --title "a; b" --body "`cat f.md`"'),
                ("Bash", 'gh pr comment 3 -b "Intro. $(cat f.md)"'),
                ("Bash", 'gh pr comment 3 -b"$(cat f.md)"'),
                ("Bash", 'body=$(cat f.md); gh pr create --title T --body "$body"'),
                ("Bash", 'gh pr edit 3 --body "${body}"'),
                ("Bash", 'gh pr create --fill && gh pr comment 3 --body "$(cat f.md)"'),
                ("Bash", 'bash -c "gh pr create --title T --body \\"$(cat f.md)\\""'),
                ("Bash", 'gh pr create --title T --body "$(printf \'%s\' "$body")"'),
                ("Bash", 'gh release create v1 --notes "$(cat f.md)"'),
                ("Bash", 'gh release create v1 -n "$(cat f.md)"'),
                ("PowerShell", "gh release create v1 --notes (Get-Content f.md -Raw)"),
                ("PowerShell", "gh release create v1 --notes ([IO.File]::ReadAllText('f.md'))"),
                ("PowerShell", '$b = Get-Content f.md -Raw; gh pr create --title T --body $b'),
                ("PowerShell", 'gh pr create --title T `\n  --body "$(Get-Content f.md -Raw)"'),
                ("Bash", "gh pr create --title T --body-file - < f.md"),
                ("Bash", "cat f.md | gh pr create --title T -F -"),
                ("Bash", api + ' -f body="$(cat f.md)"'),
                ("Bash", api + ' -f "body=$body"'),
                ("Bash", api + " -F body=@f.md"),
                ("Bash", "cat f.md | " + api + " --field 'body=@-'"),
                ("Bash", api + " --input body.json"),
                ("Bash", f'{api} -f body="{PROSE}"'))):
            self.assertIsNotNone(self.deny(tool, {"command": cmd}, state=self.dir / f"r{i}.json"), cmd)

    def test_gh_calls_with_no_long_body_pass(self):
        for i, (tool, cmd) in enumerate((
                ("Bash", 'gh pr create --title T --body "Fix typo"'),
                ("Bash", "gh pr create --fill"),
                ("Bash", "gh release create v1 --generate-notes"),
                ("Bash", "gh pr list -L 5"),
                ("Bash", 'gh pr create --title "$(cat title.txt)" --body "Fix typo"'),
                ("Bash", 'gh pr create -B "$base" --title T --body "Fix typo"'),
                ("Bash", 'git checkout -b "$branch" && gh pr create --fill'),
                ("Bash", 'gh pr create --fill | head -n "$n"'),
                ("Bash", 'gh pr comment 3 --body "Done in $(git rev-parse --short HEAD)"'),
                ("Bash", "gh pr comment 3 --body '`foo` is gone'"),
                ("Bash", "gh pr comment 3 --body \"$(cat <<'EOF'\nLGTM\nEOF\n)\""),
                ("Bash", "gh pr comment 3 --body \"$(printf 'Fixed.\\nLGTM')\""),
                ("Bash", 'gh release create v1 --notes-start-tag "$tag" --generate-notes'),
                ("Bash", "gh api repos/o/r/issues/3/comments --jq '.[].body'"),
                ("Bash", "gh api repos/o/r/issues/3/comments -f body=LGTM"),
                ("Bash", "gh api repos/o/r/issues -X GET -F per_page=100"),
                ("Bash", "gh api -X PUT repos/o/r/branches/main/protection --input rules.json"),
                ("Bash", "rg 'gh api' src && cat \"$body\""))):
            self.assertIsNone(self.deny(tool, {"command": cmd}, state=self.dir / f"p{i}.json"), cmd)

    def test_gh_words_that_are_only_text_are_no_send(self):
        gh = 'gh pr create --title x --body "y"'
        for i, cmd in enumerate((f"cat > notes.txt <<'EOF'\n{gh}\n{PROSE}\nEOF\necho done",
                                 f"cat > a.py <<EOF\nprint(1)  # {gh} {PROSE}\nEOF",
                                 f"rg 'gh pr create --body' src && echo {PROSE}")):
            self.assertIsNone(self.deny("Bash", {"command": cmd}, state=self.dir / f"t{i}.json"), cmd)
        for i, cmd in enumerate((f'cd x && GH_TOKEN=1 gh pr create --body "{PROSE}"',
                                 f'url=$(gh pr create --body "{PROSE}")',
                                 f"cat > b.md <<'EOF'\n{PROSE}\nEOF\ngh pr create --title x --body-file b.md",
                                 f"bash <<'EOF'\ngh pr create --body '{PROSE}'\nEOF",
                                 f"bash -c \"gh pr create --body '{PROSE}'\"")):
            self.assertIsNotNone(self.deny("Bash", {"command": cmd}, state=self.dir / f"s{i}.json"), cmd)

    def test_named_deslop_prompt_and_main_output(self):
        self.assertIsNone(self.deny("mcp__claude-artifacts__publish_version", {"content": self.HTML},
                                    [user("deslop and publish the page")]))
        out = []
        payload = {"tool_name": "mcp__slack__slack_post_message", "tool_input": {"text": PROSE},
                   "transcript_path": "nope", "session_id": "t"}
        with mock.patch.object(D, "mode", return_value="always"), \
             mock.patch.object(D, "_state_file", return_value=self.dir / "main.json"), \
             mock.patch.object(sys, "stdin", **{"buffer.read.return_value": json.dumps(payload).encode()}), \
             mock.patch("builtins.print", side_effect=lambda s: out.append(s)):
            self.assertEqual(D.main(["x", "pretool"]), 0)
        hso = json.loads(out[0])["hookSpecificOutput"]
        self.assertEqual((hso["hookEventName"], hso["permissionDecision"]), ("PreToolUse", "deny"))


class WrapperTest(unittest.TestCase):
    def test_wrapper_skips_a_python3_that_runs_nothing(self):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for name, body in (("python3", "exit 49"), ("python", 'case "$*" in *deslop_auto.py*) echo "ran ${@: -1}" ;; esac')):
            (tmp / name).write_bytes(f"#!/usr/bin/env bash\n{body}\n".encode())
            (tmp / name).chmod(0o755)
        env = {**{k: v for k, v in os.environ.items() if k.upper() != "PATH"},
               "PATH": os.pathsep.join([str(tmp), str(Path(bash).parent)])}
        if subprocess.run([bash, "-c", "command -v py"], capture_output=True, env=env).returncode == 0:
            self.skipTest("a py launcher sits next to bash here")
        r = subprocess.run([bash, str(HOOKS / "deslop_auto.sh"), "stop"], input="{}", capture_output=True, text=True, env=env)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ran stop"), r.stderr)

    def test_wrapper_passes_over_an_old_python(self):
        # An old python3 first on PATH, as on macOS: it runs, but fails the version test. A good one stands later.
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        for name, body in (("old", 'case "$*" in *version_info*) exit 1 ;; esac'),
                           ("new", 'case "$*" in *deslop_auto.py*) echo "ran ${@: -1}" ;; esac')):
            (self.dir / name).mkdir()
            (self.dir / name / "python3").write_bytes(f"#!/usr/bin/env bash\n{body}\n".encode())
            (self.dir / name / "python3").chmod(0o755)
        env = {**{k: v for k, v in os.environ.items() if k.upper() != "PATH"},
               "PATH": os.pathsep.join([str(self.dir / "old"), str(self.dir / "new"), str(Path(bash).parent)])}
        if subprocess.run([bash, "-c", "command -v py"], capture_output=True, env=env).returncode == 0:
            self.skipTest("a py launcher sits next to bash here")
        r = subprocess.run([bash, str(HOOKS / "deslop_auto.sh"), "stop"], input="{}", capture_output=True, text=True, env=env)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ran stop"), r.stderr)

    def wrapper(self, event, payload):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("no bash")
        env = dict(os.environ, PM_BRAIN_CONFIG=str(self.cfg))
        return subprocess.run([bash, str(HOOKS / "deslop_auto.sh"), event], input=json.dumps(payload),
                              capture_output=True, text=True, timeout=60, env=env)

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.cfg = self.dir / "brain.config.json"
        self.cfg.write_text(json.dumps({"writing": {"deslop": "always"}}), "utf-8")

    def test_wrapper_passes_through_and_exits_0(self):
        r = self.wrapper("stop", {"stop_hook_active": True})
        self.assertEqual((r.returncode, r.stdout.strip(), r.stderr.strip()), (0, "", ""))

    def test_wrapper_runs_the_hook_on_each_event(self):
        # A payload that must produce output: a wrapper that starts nothing also exits 0 with no output.
        t = self.dir / "t.jsonl"
        (self.dir / "email.md").write_text(PROSE, "utf-8")
        t.write_text("\n".join(map(json.dumps, (user("Draft an email to Noa about the beta"),
                                                 call("Write", file_path=str(self.dir / "email.md"))))), "utf-8")
        for event, payload, want in (
                ("prompt", {"prompt": "Draft an email to Noa"}, "UserPromptSubmit"),
                ("stop", {"transcript_path": str(t)}, '"decision": "block"'),
                ("pretool", {"tool_name": "mcp__slack__slack_post_message", "tool_input": {"text": PROSE},
                             "transcript_path": "nope", "session_id": f"wrapper-{self.dir.name}"}, '"deny"')):
            r = self.wrapper(event, payload)
            self.assertEqual((r.returncode, r.stderr.strip()), (0, ""), event)
            self.assertIn(want, r.stdout, event)

    def test_on_release_only_the_outbound_call_is_held(self):
        self.cfg.write_text(json.dumps({"writing": {"deslop": "on release"}}), "utf-8")
        t = self.dir / "t.jsonl"
        (self.dir / "report.md").write_text(PROSE, "utf-8")
        t.write_text("\n".join(map(json.dumps, (user("Draft an email to Noa about the beta"),
                                                 call("Write", file_path=str(self.dir / "report.md"))))), "utf-8")
        for event, payload, want in (
                ("prompt", {"prompt": "Draft an email to Noa"}, ""),
                ("stop", {"transcript_path": str(t)}, ""),
                ("pretool", {"tool_name": "mcp__slack__slack_post_message", "tool_input": {"text": PROSE},
                             "transcript_path": "nope", "session_id": f"release-{self.dir.name}"}, '"deny"'),
                ("pretool", {"tool_name": "Bash", "tool_input": {"command": f"gh release create v1 --notes '{PROSE}'"},
                             "transcript_path": "nope", "session_id": f"release-gh-{self.dir.name}"}, '"deny"')):
            r = self.wrapper(event, payload)
            self.assertEqual((r.returncode, r.stderr.strip()), (0, ""), event)
            self.assertIn(want, r.stdout, event) if want else self.assertEqual(r.stdout.strip(), "", event)

    def test_the_same_content_is_held_once_a_session(self):
        t, f = self.dir / "t.jsonl", self.dir / "email.md"
        f.write_text(PROSE, "utf-8")
        entries = [user("Draft an email to Noa about the beta"), call("Write", file_path=str(f))]
        note = user("<task-notification>agent done</task-notification>")
        def stop(session):
            t.write_text("\n".join(map(json.dumps, entries)), "utf-8")
            return "block" in self.wrapper("stop", {"transcript_path": str(t), "session_id": session}).stdout
        a, b = f"once-{self.dir.name}-a", f"once-{self.dir.name}-b"
        self.assertTrue(stop(a))
        entries.append(note)
        self.assertFalse(stop(a), "a background notice is no new text")
        self.assertTrue(stop(b), "another session")
        f.write_text(PROSE + " more", "utf-8")
        self.assertTrue(stop(a), "changed text")

    def test_a_transcript_path_with_an_accent_opens(self):
        d = Path(tempfile.mkdtemp())
        post = d / "post.md"
        post.write_text(PROSE, encoding="utf-8")
        entries = [user("hello"), call("Write", file_path=str(post))]
        cfg = d / "c.json"
        cfg.write_text('{"writing": {"deslop": "always"}}', encoding="utf-8")
        for name in ("plain", "jos\u00e9"):
            (d / name).mkdir()
            t = d / name / "t.jsonl"
            t.write_text("\n".join(map(json.dumps, entries)), encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(HOOKS / "deslop_auto.py"), "stop"], capture_output=True, timeout=60,
                               input=json.dumps({"transcript_path": str(t)}, ensure_ascii=False).encode("utf-8"),
                               env={**__import__("os").environ, "PM_BRAIN_CONFIG": str(cfg)})
            self.assertIn(b'"block"', r.stdout, name)


class ModeTest(unittest.TestCase):
    """The PERSONAL.md row beats a stale brain.config.json (2026-12-18: row always, file on ask, hook silent)."""
    def test_row_beats_stale_config(self):
        d = Path(tempfile.mkdtemp())
        (d / "personal").mkdir()
        (d / "personal" / "PERSONAL.md").write_text("- De-slop: always, every text\n", "utf-8")
        (d / "brain.config.json").write_text(json.dumps({"writing": {"deslop": "on ask"}}), "utf-8")
        with mock.patch.object(D, "ROOT", d), mock.patch.dict("os.environ", {}, clear=False):
            for k in ("PM_BRAIN_CONFIG", "BRAIN_CONFIG"):
                __import__("os").environ.pop(k, None)
            self.assertEqual(D.mode(), "always")
            for value in ("on release, only what is sent", "`on release`"):
                (d / "personal" / "PERSONAL.md").write_text(f"- De-slop: {value}\n", "utf-8")
                self.assertEqual(D.mode(), "on release", value)
            for value in ("`on ask`", '"on ask"', "on ask. Run /deslop when told"):
                (d / "personal" / "PERSONAL.md").write_text(f"- De-slop: {value}\n", "utf-8")
                self.assertEqual(D.mode(), "on ask", value)
            (d / "personal" / "PERSONAL.md").unlink()
            self.assertEqual(D.mode(), "on ask")


if __name__ == "__main__":
    unittest.main()
