#!/usr/bin/env python3
"""Automatic de-slop, only on text that leaves Claude; chat replies are never touched.

Files to send, artifacts, and anything a tool sends out get the pass; an answer in the chat does not.
Three hook events, one file. Python 3, standard library only. Silent unless PERSONAL.md
§ Writing taste sets De-slop to always or on release (read through brain.config.json `writing.deslop`, else the
PERSONAL.md row; the default is always, as in core/scripts/make_config.py DEFAULT_WRITING).

always: all three events below. on release: pretool only, so an ask or a file that is only written fires nothing.
on ask: none of them.

  deslop_auto.py prompt   UserPromptSubmit. An ask that makes text to send (write, draft or update a
                          post, message, email, PRD, doc, deck, status ...) gets one line of context:
                          write it to a file, run /deslop on it, show the final text only. Every other
                          prompt gets nothing: no reply-style line. Nor does a prompt that names deslop,
                          a slash command, or an ask for a message to an agent (a subagent, a stream).
  deslop_auto.py stop     Stop. Reads this turn from the transcript. When the turn wrote a prose file
                          that leaves the chat, and no de-slop script ran
                          after the last such write, it blocks the stop once with the reason. A
                          second stop in the same turn (stop_hook_active) always passes: no loops. The same
                          content is held once a session, so a background notice does not hold it again.
                          A chat answer is never held, however long and
                          whatever the prompt asked: a send ask got its line at the prompt.
  deslop_auto.py pretool  PreToolUse. A call that sends prose out of Claude is denied once with the
                          reason "run /deslop on this text first, then retry", unless a de-slop pass ran
                          earlier in this turn. Outbound calls: artifact publishes and edits
                          (mcp__claude-artifacts__ publish_version, publish_files, edit_version,
                          create_from_type, comment replies; the built-in Artifact tool's publish); a send, post, reply, comment or publish in
                          any other MCP tool, and a create, draft, write or update in an external one
                          (Slack, Gmail or mail, Google Docs or Drive, Notion, Linear, Jira, Confluence,
                          GitHub ...); Bash or PowerShell `gh pr|issue create|comment|edit` and
                          `gh release create|edit` with a body or notes. Only when the call carries prose:
                          25 or more words of visible text (HTML tags, scripts and styles stripped; for
                          publish_files, the .html, .md and .txt files named); a gh body file always
                          counts, and so does a gh body the shell reads when the call runs ("$(cat f)",
                          "$body", (Get-Content f -Raw)): its words are not in the command. `gh api` counts
                          too when a body= field or --input carries the text. No loops: the same tool
                          already denied this turn passes (state per session in the temp folder), and a
                          Bash or PowerShell command carrying `# deslop: done` passes. Text to agents (SendMessage, Agent, Task) is never held.

Scope of "leaves the chat" for files: .md, .txt and .markdown files outside a brain's own folders (this
brain, or any folder above the file that holds AGENTS.md and core/, such as a worktree) (core/,
.claude/, personal/, knowledge/ except knowledge/product/specs/, decisions/, docs/, templates/,
local/, self/, source/, notes/, archive/, company/) and outside any .claude/ or .git/ folder; drafts/ is in
scope. Code, data and config files are exempt, and so are test files: anything in a folder named tests,
fixtures, evals or testdata. Files under 25 words are skipped.

Not outbound: text sent to another agent (SendMessage, an Agent or Task brief), chat replies, and the lines
the harness injects as user entries (task notifications, system reminders). A turn that wrote no file and
handed its text to agents is never held.

Evidence that the pass ran: a Bash call that runs deslop.py or deslop_facts.py, or the deslop skill
or command, after the last in-scope write of the turn (for a send ask with no file, and for an outbound
tool call: anywhere earlier in the turn).

Lengths in the send line: the voice profile's measured sent texts (48 and 55 words) when the brain has one;
the fallback caps (80 words a message, 90 a doc section) are set near them. This hook no longer reads
PERSONAL.md § Check settings reply-length; the context mod still logs it.

Exit 0 always; a stop block is JSON on stdout ({"decision": "block", "reason": ...}); a tool denial is
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", ...}}.
"""
import hashlib, html, json, os, re, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABEL = "[deslop-auto]"
MIN_WORDS = 25
PROSE_EXT = {".md", ".txt", ".markdown"}
SKIP_DIRS = ("core/", ".claude/", "personal/", "decisions/", "docs/", "templates/", "local/", "self/",
             "source/", "notes/", "archive/", "company/", ".pm-brain/")
# Test material keeps its flaws on purpose: a pass would remove what the test looks for.
TEST_DIRS = {"test", "tests", "__tests__", "testdata", "fixture", "fixtures", "eval", "evals"}
SKIP_NAMES = {"INDEX.md", "README.md", "CHANGELOG.md", "CLAUDE.md", "AGENTS.md", "SKILL.md", "MEMORY.md"}

_VERBS = (r"(?:write|writing|draft|drafting|compose|prepare|preparing|create|make(?! sure\b)|update(?! (?:me|us)\b)|"
          r"rewrite|redo|reply|respond|announce|send|turn|"
          r"answer(?= (?:\S+ ){0,3}(?:e-?mail|mail|messages?|msg|dm|posts?|ticket|comment)\b))\b")
# The verb where an ask puts it: opening a clause, or after "please", "can you", "I need you to". "How do I make
# the status page faster?" and "the update in the doc" hold the same words and ask for no text.
ASK = re.compile(r"(?:^|[,:;(\n]\s*|\s[-\u2013\u2014]\s+|^\s*(?:[-*+>]|\d+[.)])\s+|\b(?:and|then|please|pls|plz|now|also|just|so|ok|okay|"
                 r"hey|hi|first|next|let's|lets|help me|(?:can|could|would|will) (?:you|u|we)|"
                 r"(?:need|want|like|have|love|you|going|ready|time) to|(?:i'm|i am|im)))\s*(?P<verb>" + _VERBS + ")", re.I)
# "reply to Dana" asks for text with no noun; "reply to me" and "reply to this" are chat answers.
REPLY_TO = re.compile(r"reply\s+(?:to(?! (?:me|us|this|that)\b)|all)\b", re.I)
# A question about something: its answer is a chat reply. "Can you ...?" is an ask and is not here.
QUESTION = re.compile(r"\s*(?:(?:ok|okay|so|and|but|hey|hi|also)[, ]+)*(?:(?:what|why|how|where|who|whose|which)\b(?! about\b)|"
                      r"when (?:do|does|did|is|are|was|were|will|should|can)\b|"
                      r"(?:did|does|is|are|was|were|has|have|had|should|am|do (?:i|we|you|they))\b)", re.I)
NOUN = re.compile(r"\b(post|posts|message|messages|msg|dm|e-?mail|emails|mail|note to|reply|response|"
                  r"announcement|status|prd|spec|section|doc|docs|document|brief|one-pager|memo|deck|slides?|"
                  r"ticket|issue text|changelog|release notes|newsletter|blurb|copy|linkedin|tweet|"
                  r"cover letter|recap|agenda|proposal|faq|description|summary|update)\b", re.I)
STRONG = re.compile(r"\b(post|message|e-?mail|dm|prd|deck|announcement|status|linkedin|newsletter|memo|"
                    r"release notes|changelog|cover letter)\b", re.I)
CODE = re.compile(r"\b(code|script|function|test|tests|regex|sql|query|json|yaml|config|class|bug|hook|"
                  r"commit|refactor|\w+\.(py|ts|js|sh|json|ya?ml|sql|toml|ps1))\b", re.I)
# "harder PRD and analysis tasks": the noun only says what the test or code is about, no such text is asked for.
ABOUT_WORK = re.compile(r"(?:(?:\s*,\s*|\s+(?:and|or)\s+)[\w-]+)*\s+(?:test (?:sets?|cases?|files?)|tests?|tasks?|fixtures?|"
                        r"evals?|rubrics?|checks?|scores?|runs?|hooks?|scripts?|parsers?)\b", re.I)
NAMED = re.compile(r"de-?slop|humani[sz]e", re.I)
SCRIPT = re.compile(r"deslop(_facts)?\.py")
# Text an agent writes to another agent (a brief, a SendMessage note) stays inside the session: never outbound.
AGENT_TOOLS = {"SendMessage", "Agent", "Task"}
AGENT_ASK = re.compile(r"\b(sub-?agents?|agents?|streams?|coordinator|forks?|workers?)\b", re.I)
# Lines the harness injects as user entries (a background task's notice, a reminder): not the owner's prompt.
INJECTED = re.compile(r"^\s*<(task-notification|system-reminder)\b")

SEND_LINE = (f"{LABEL} De-slop is always (PERSONAL.md § Writing taste): this ask makes text that leaves the chat. "
             "Write it to a file (the one named, else drafts/<date>-<slug>.md), then run /deslop on it "
             "(.claude/commands/deslop.md) in the owner's voice (personal/voice-profile.md when it exists) "
             "before you show it. Much shorter than your first draft, at the length of the owner's sent texts in the "
             "voice profile (else a message, post or status under 80 words, a doc section under 90), passed to the "
             "budget as --cap; keep every "
             "fact the reader needs, cut what they already know. "
             "Reply with the final text and at most one line after it (where it is saved, or a question only the "
             "owner can answer), plus the pass's warning line if it has one; the word counts only when the `Report the cut:` row asks for them, no check results, no list of what was left out. "
             "Pass the fact list to the budget too (--facts), so the cap never pushes a fact out.")


def located(text):
    """The message with the brain's files as absolute paths when the session's project is another folder:
    the home settings run this hook in every project, where a brain-relative path names nothing."""
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    try:
        if not project or Path(project).resolve() == ROOT:
            return text
    except OSError:
        return text
    root = ROOT.as_posix()
    for rel, full in (("PERSONAL.md \u00a7", "personal/PERSONAL.md \u00a7"), ("drafts/<date>-<slug>.md",) * 2,
                      ("under drafts/",) * 2, (".claude/commands/deslop.md",) * 2,
                      ("personal/voice-profile.md",) * 2):
        text = text.replace(rel, f"under {root}/drafts/" if rel == "under drafts/" else f"{root}/{full}")
    return (f"{text} The brain is {root}: paths inside its files are relative to it. A personal ask's file stays "
            "outside it (AGENTS.md § Never store or send).")


def _read_mode(value):
    """The row's value, read as make_config.py reads it: backticks and quotes around it do not count."""
    v = str(value).replace("`", "").strip().strip("\"'").strip().lower()
    return next((m for m in ("on ask", "on release") if v.startswith(m)), "always")


def mode():
    """always, on release or on ask. An explicit PM_BRAIN_CONFIG or BRAIN_CONFIG file wins; then the PERSONAL.md row (the source
    of truth, which brain.config.json is generated from); then brain.config.json writing.deslop; else always.
    The row comes before the generated file because the file can be stale until make_config.py reruns
    (seen 2026-12-18: the row said always, the file still said on ask, and the hook stayed silent)."""
    def from_cfg(cfg):
        if cfg and Path(cfg).is_file():
            try:
                v = (json.loads(Path(cfg).read_text("utf-8-sig")).get("writing") or {}).get("deslop")
            except (OSError, ValueError):
                v = None
            if v:
                return _read_mode(v)
        return None
    for cfg in (os.environ.get("PM_BRAIN_CONFIG"), os.environ.get("BRAIN_CONFIG")):
        v = from_cfg(cfg)
        if v:
            return v
    try:
        for line in (ROOT / "personal" / "PERSONAL.md").read_text("utf-8").splitlines():
            if line.startswith("- De-slop:"):
                return _read_mode(line[len("- De-slop:"):])
    except OSError:
        pass
    return from_cfg(ROOT / "brain.config.json") or "always"


def is_send_ask(prompt):
    """An ask that makes text for someone else to read. Never one that names deslop or asks for code."""
    p = (prompt or "").replace("\u2019", "'")
    if NAMED.search(p) or AGENT_ASK.search(p) or not any(map(_asks_for_text, re.split(r"(?<=[.!?])\s+|\n\s*\n", p))):
        return False
    return not CODE.search(p) or bool(STRONG.search(p))


def _asks_for_text(sentence):
    """An asking verb and a kind of text in one sentence that is not a question about something. "update" and
    "reply" are both: where the ask puts its verb they name no text, unless another verb asks
    and what they are about follows ("Draft for Dana: update on the beta")."""
    if QUESTION.match(sentence):
        return False
    verbs = [m.start("verb") for m in ASK.finditer(sentence)]
    if any(REPLY_TO.match(sentence, v) for v in verbs):
        return True
    return bool(verbs) and any(
        n.start() not in verbs or (len(verbs) > 1 and re.match(r"\s+(?:on|about)\b", sentence[n.end():]))
        for n in NOUN.finditer(sentence) if not ABOUT_WORK.match(sentence, n.end()))


def _brain_of(p):
    """The nearest folder above p that holds AGENTS.md and core/: the brain the file belongs to."""
    try:
        for d in Path(p).resolve().parents:
            if (d / "AGENTS.md").is_file() and (d / "core").is_dir():
                return d
    except OSError:
        pass
    return None


def in_scope(path, root=ROOT):
    """A prose file that leaves the chat: not code or data, not a brain engine or record file."""
    p = Path(path)
    if p.suffix.lower() not in PROSE_EXT or p.name in SKIP_NAMES or p.name.lower().startswith("lessons"):
        return False
    posix = p.as_posix()
    if "/.claude/" in posix or "/.git/" in posix or TEST_DIRS & {d.lower() for d in p.parts[:-1]}:
        return False
    root = _brain_of(p) or root  # a brain copy or worktree elsewhere gets the same skips
    try:
        rel = p.resolve().relative_to(Path(root).resolve()).as_posix()
    except (ValueError, OSError):
        return True
    if rel.startswith("knowledge/"):
        return rel.startswith("knowledge/product/specs/")
    return not rel.startswith(SKIP_DIRS)


def _content(entry):
    m = entry.get("message") or {}
    c = m.get("content")
    return c if isinstance(c, list) else ([{"type": "text", "text": c}] if isinstance(c, str) else [])


def _prompt_text(entry):
    """The text of a real user prompt, or None for a tool result or meta line."""
    if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isSidechain"):
        return None
    parts = _content(entry)
    if any(b.get("type") == "tool_result" for b in parts if isinstance(b, dict)):
        return None
    text = " ".join(b.get("text", "") for b in parts if isinstance(b, dict) and b.get("type") == "text")
    return None if INJECTED.match(text) else text


COMMAND = re.compile(r"<command-name>\s*(/?[^<\s]+)\s*</command-name>")
ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)


def typed(text):
    """What the owner typed. A slash command reaches the transcript wrapped in <command-message>,
    <command-name> and <command-args> tags, and the wrapper's own words ("message") read as a send ask
    (a /notes dictation was held for de-slop, r7-night open/item2); unwrapped it is "/name args", the
    prompt the UserPromptSubmit event saw."""
    m = COMMAND.search(text or "")
    if not m:
        return text
    a = ARGS.search(text)
    name = m.group(1) if m.group(1).startswith("/") else "/" + m.group(1)
    return f"{name} {a.group(1).strip() if a else ''}".strip()


def turn(entries):
    """(prompt, tool calls) of the last turn: the last real user prompt (as typed) and the calls after it."""
    start, prompt = 0, ""
    for i, e in enumerate(entries):
        t = _prompt_text(e)
        if t is not None:
            start, prompt = i, typed(t)
    calls = []
    for e in entries[start + 1:]:
        if e.get("type") != "assistant" or e.get("isSidechain"):
            continue
        for b in _content(e):
            if isinstance(b, dict) and b.get("type") == "tool_use":
                calls.append((b.get("name") or "", b.get("input") or {}))
    return prompt, calls


def _words(path):
    try:
        return len(Path(path).read_text("utf-8", errors="replace").split())
    except OSError:
        return 0


def _ran(name, inp):
    if name == "Bash" or name == "PowerShell":
        return bool(SCRIPT.search(str(inp.get("command", ""))))
    if name in ("Skill", "SlashCommand"):
        return "deslop" in json.dumps(inp).lower()
    return False


def _same_form(text):
    """Lower case, forward slashes, no drive: D:\\x, D:/x and Git Bash's /d/x read the same."""
    return re.sub(r"(?<![\w/])(?:[a-z]:|/[a-z](?=/))", "", re.sub(r"\\+", "/", text.lower()))


def _handed_to_agent(path, calls):
    """A file an agent call names is that agent's brief."""
    want = re.compile(re.escape(_same_form(str(path))) + r"(?![\w/-]|\.\w)")
    return any(want.search(_same_form(json.dumps(i, ensure_ascii=False))) for n, i in calls if n in AGENT_TOOLS)


def stop_reason(entries, root=ROOT, session=None):
    """Why this turn may not end yet, or None."""
    prompt, calls = turn(entries)
    if NAMED.search(prompt or ""):
        return None  # the owner asked for the pass by name: /deslop runs it, this hook stays out
    files = []  # those written since the last pass
    for name, inp in calls:
        if _ran(name, inp):
            files = []
            continue
        path = inp.get("file_path") if name in ("Write", "Edit", "MultiEdit") else None
        if path and in_scope(path, root) and _words(path) >= MIN_WORDS:
            if path not in files:
                files.append(path)
    # A slash command runs its own steps, as on the prompt event: its words are no send ask; a file it
    # writes still needs the pass.
    send = is_send_ask(prompt) and not prompt.lstrip().startswith("/")
    if not send:  # a send ask's file leaves the chat even when an agent reviews it
        files = [f for f in files if not _handed_to_agent(f, calls)]
    if not files:
        return None  # a chat answer never leaves Claude: never held, whatever the prompt asked
    if _held_before(files, session):
        return None
    what = ", ".join(files)
    return (f"{LABEL} De-slop is always (PERSONAL.md § Writing taste): {what} leaves the chat and has not had "
            "the pass. Run /deslop on it now (.claude/commands/deslop.md), then show the final text only, with its warning line if it has one.")


# Outbound tool calls: things that leave Claude through a tool, not a file.
ARTIFACT_OUT = re.compile(r"^mcp__claude-artifacts__(publish_version|publish_files|edit_version|create_from_type|"
                          r"reply_comment|reply_shared_comment)$")
MCP_NAME = re.compile(r"^mcp__(?P<server>.+?)__(?P<action>.+)$")
# claude-platform_docs is the API documentation server; a bare "_docs$" also let Google Docs through.
INTERNAL_SERVERS = re.compile(r"claude-in-chrome|chrome-devtools|claude-code-remote|claude-artifacts|claude_browser|"
                              r"computer-use|remote-devices|claude[-_]platform_docs$", re.I)
EXTERNAL_SERVERS = re.compile(r"slack|gmail|e?mail|outlook|google|gdrive|drive|gdocs|notion|linear|jira|atlassian|"
                              r"confluence|github|gitlab|asana|monday|clickup|hubspot|intercom|zendesk|teams|"
                              r"discord|telegram|whatsapp|twitter|linkedin|substack|medium|wordpress|figma|miro|"
                              r"coda|airtable|salesforce|calendar", re.I)
SEND_ACTION = re.compile(r"(^|[_-])(send|post|publish|reply|respond|comment|forward|share|announce)", re.I)
WRITE_ACTION = re.compile(r"(^|[_-])(create|draft|write|update|edit|save|append|insert|add|compose|new|set)", re.I)
GH_OUT = re.compile(r"\bgh\s+(pr\s+(create|comment|edit|review)|issue\s+(create|comment|edit)|"
                    r"release\s+(create|edit))\b")
# Words a command only carries: a here-doc or here-string body (unless a shell runs it) and a quoted string
# (unless it follows -c). "gh pr create" in a file being written sends nothing.
HEREDOC = re.compile(r"^(?P<head>[^\n]*?<<-?\s*(?P<q>['\"]?)(?P<tag>\w+)(?P=q)[^\n]*)\n.*?^[ \t]*(?P=tag)[ \t]*$", re.S | re.M)
HERESTRING = re.compile(r"@(['\"])\r?\n.*?\r?\n\1@", re.S)
QUOTED = re.compile(r"(?<!-c )(?<!-c)(?P<q>['\"])(?:(?!(?P=q))[^\n$`])*(?P=q)")
SHELL_HEAD = re.compile(r"\b(?:ba|z|da)?sh\b[^|;&]*<<")
GH_BODY = re.compile(r"(^|\s)(--body|-b|--body-file|-F|--notes|-n|--notes-file)(\s|=|$)")
GH_BODY_FILE = re.compile(r"(^|\s)(--body-file|-F|--notes-file)(\s|=)")
# A gh call's own arguments, to the next unquoted ; & | or line end: "git checkout -b $x && gh pr create --fill" reads no body.
GH_ARGS = re.compile(r"""(?:\\\r?\n|`\r?\n|>&|\\.|"(?:\\.|[^"\\])*"|'[^']*'|[^;&|\n"'\\])*""", re.S)
# A body the shell reads when the call runs ("$(cat f)", "$(<f)", "$body", (Get-Content f -Raw), "Intro. $(cat f)"): its
# words are not in the command. A here-doc, echo or printf inside $( ) has them there, so the word count judges it.
GH_BODY_READ = re.compile(
    r"""(?:^|\s)(?:(?:--body|--notes)(?:\s+|=)|-[bn]\s*=?\s*|(?:-[fF]|--field|--raw-field)(?:\s+|=)\\?["']?body=)"""
    r"""(?:\\?["']?(?:\$\((?!\s*(?:cat\s*<<-?\s*['"\w]|(?:echo|printf)\b[^$`)]*\)))|\$\{?\w)|\\?"?`|\("""
    r"""|(?:"|(?<=body=))(?:\\.|[^"\\])*?(?:\$\(|`)\s*(?:<(?!<)|(?i:cat|type|gc|get-content|head|tail|sed)\b(?!\s*<<-?\s*['"\w])))""", re.S)
# gh api: the text is a body= field, that field's @file, or a JSON file (--input) for an endpoint that holds text.
GH_API = re.compile(r"\bgh\s+api\b")
GH_API_BODY = re.compile(r"""(?:^|\s)(?:-[fF]|--field|--raw-field)(?:\s+|=)\\?["']?body=""")
GH_API_FILE = re.compile(r"""(?:^|\s)(?:-F|--field)(?:\s+|=)\\?["']?body=\\?["']?@"""
                         r"""|^(?=.*/(?:issues|pulls|releases|comments|reviews|discussions)\b).*\s--input(?:\s|=)""", re.S)
DONE_FLAG = re.compile(r"#\s*deslop:\s*done", re.I)
PROSE_FILE_EXT = {".html", ".htm", ".md", ".markdown", ".txt"}
_TAGGED = re.compile(r"<(script|style)\b.*?</\1\s*>", re.I | re.S)
_TAG = re.compile(r"</?[a-z!][^>]*>", re.I)


def visible_words(text):
    """Words a reader sees: scripts, styles and tags stripped, entities decoded."""
    t = _TAGGED.sub(" ", str(text or ""))
    return len(html.unescape(_TAG.sub(" ", t)).split())


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)


def _prose_words(inp):
    """The largest piece of visible prose in a tool input."""
    return max((visible_words(s) for s in _strings(inp)), default=0)


def _command_words(cmd):
    """The command without the text it only carries, to find a gh call in."""
    cmd = HEREDOC.sub(lambda m: m.group(0) if SHELL_HEAD.search(m.group("head")) else m.group("head"), cmd)
    return QUOTED.sub("''", HERESTRING.sub("''", cmd))


def _gh_args(call, cmd):
    """The arguments of each such gh call in the command."""
    return [GH_ARGS.match(cmd, m.end()).group(0) for m in call.finditer(cmd)]


def outbound(name, inp):
    """What this tool call sends out of Claude, or None. Prose only: code, data and short fields pass."""
    inp = inp if isinstance(inp, dict) else {}
    if name in AGENT_TOOLS:
        return None
    if name in ("Bash", "PowerShell"):
        cmd = str(inp.get("command", ""))
        words = _command_words(cmd)
        m = GH_OUT.search(cmd) and GH_OUT.search(words)
        # A command is no HTML: tag stripping took everything from <<'EOF' to the next ">" as one tag.
        if m and (any(map(GH_BODY_READ.search, _gh_args(GH_OUT, cmd))) or GH_BODY.search(cmd) and (
                GH_BODY_FILE.search(cmd) or len(cmd.split()) - len(m.group(0).split()) >= MIN_WORDS)):
            return "the `" + " ".join(m.group(0).split()) + "` body"
        if GH_API.search(words) and any(
                GH_BODY_READ.search(a) or GH_API_FILE.search(a) or (GH_API_BODY.search(a) and len(cmd.split()) - 2 >= MIN_WORDS)
                for a in _gh_args(GH_API, cmd)):
            return "the `gh api` body"
        return None
    if name == "Artifact":  # Claude Code's built-in tool: the page is the file it names; no action means publish
        if inp.get("action") not in (None, "", "publish"):
            return None
        path = str(inp.get("file_path") or "")
        n = _prose_words({k: v for k, v in inp.items() if k != "file_path"})
        if Path(path).suffix.lower() in PROSE_FILE_EXT:
            try:
                n = max(n, visible_words(Path(path).read_text("utf-8", errors="replace")))
            except OSError:
                pass
        return "the artifact's text" if n >= MIN_WORDS else None
    if ARTIFACT_OUT.match(name or ""):
        if name.endswith("publish_files"):
            n = 0
            for f in inp.get("files") or []:
                f = f if isinstance(f, dict) else {}
                path = str(f.get("path") or "")
                if path and Path(str(f.get("as") or path)).suffix.lower() in PROSE_FILE_EXT:
                    try:
                        n += visible_words(Path(path).read_text("utf-8", errors="replace"))
                    except OSError:
                        pass
        elif name.endswith("edit_version"):
            n = sum(visible_words((e or {}).get("new_text", "")) for e in inp.get("edits") or [])
        else:
            n = _prose_words(inp)
        return "the artifact's text" if n >= MIN_WORDS else None
    m = MCP_NAME.match(name or "")
    if not m or INTERNAL_SERVERS.search(m.group("server")):
        return None
    action = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", m.group("action"))  # camelCase: sendMessage
    if SEND_ACTION.search(action) or (EXTERNAL_SERVERS.search(m.group("server")) and WRITE_ACTION.search(action)):
        if _prose_words(inp) >= MIN_WORDS:
            return f"the text sent by {name}"
    return None


def _state_file(session):
    key = hashlib.sha1(str(session or "none").encode()).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / "deslop-auto" / f"{key}.json"


def _turn_key(entries):
    """Which turn this is: the count of real prompts so far and the last one's text."""
    n, last = 0, ""
    for e in entries:
        t = _prompt_text(e)
        if t is not None:
            n, last = n + 1, t
    return f"{n}:{hashlib.sha1(last.encode('utf-8', 'replace')).hexdigest()[:12]}"


def _held_before(files, session):
    """True when this session already held every one of these files with the same content. A background notice
    starts a new turn, and stop_hook_active is off again. No session id or no state: False, so it holds."""
    if not session:
        return False
    state = _state_file(f"stop:{session}")
    try:
        seen = json.loads(state.read_text("utf-8"))
    except (OSError, ValueError):
        seen = {}
    seen = seen if isinstance(seen, dict) else {}
    now = {}
    for f in files:
        try:
            now[str(f)] = hashlib.sha1(Path(f).read_bytes()).hexdigest()
        except OSError:
            now[str(f)] = ""
    if all(seen.get(f) == h for f, h in now.items()):
        return True
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({**seen, **now}), "utf-8")
    except OSError:
        pass
    return False


def pretool_reason(name, inp, entries, session=None, state=None):
    """Why this outbound call is denied, or None. Denies once per tool per turn; never loops."""
    what = outbound(name, inp)
    if not what:
        return None
    if name in ("Bash", "PowerShell") and DONE_FLAG.search(str((inp or {}).get("command", ""))):
        return None
    prompt, calls = turn(entries)
    if NAMED.search(prompt or "") or any(_ran(n, i) for n, i in calls):
        return None
    state = Path(state) if state else _state_file(session)
    key = _turn_key(entries)
    try:
        seen = json.loads(state.read_text("utf-8"))
    except (OSError, ValueError):
        seen = {}
    if not isinstance(seen, dict) or seen.get("turn") != key:
        seen = {"turn": key, "denied": []}
    if name in seen.get("denied", []):
        return None  # second attempt in the same turn: pass, no loops
    seen["denied"] = list(seen.get("denied", [])) + [name]
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps(seen), "utf-8")
    except OSError:
        return None  # no state, no denial: a denial that cannot be released would loop
    return (f"{LABEL} De-slop runs on what is sent or published (PERSONAL.md § Writing taste): {what} leaves Claude and has not had the "
            "pass this turn. Run /deslop on this text first (.claude/commands/deslop.md; save it to a file under "
            "drafts/ if it has none), put the final text in the call, then retry. Code, data and HTML structure "
            "stay as they are; only the prose changes.")



def read_jsonl(path):
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def main(argv):
    event = argv[1] if len(argv) > 1 else ""
    try:
        # UTF-8 whatever the locale: read in the Windows code page, a transcript path with an accent does not open.
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace") or "{}")
    except ValueError:
        payload = {}
    m = mode()
    if m == "on ask" or (m == "on release" and event != "pretool"):
        return 0
    if event == "prompt":
        prompt = payload.get("prompt") or ""
        if NAMED.search(prompt) or prompt.lstrip().startswith("/") or INJECTED.match(prompt):
            return 0
        if not is_send_ask(prompt):
            return 0  # chat replies are never touched: no reply-style line
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                 "additionalContext": located(SEND_LINE)}}))
        return 0
    if event == "pretool":
        reason = pretool_reason(payload.get("tool_name") or "", payload.get("tool_input") or {},
                                read_jsonl(payload.get("transcript_path") or ""), payload.get("session_id"))
        if reason:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                     "permissionDecisionReason": located(reason)}}))
        return 0
    if event == "stop":
        if payload.get("stop_hook_active"):
            return 0
        reason = stop_reason(read_jsonl(payload.get("transcript_path") or ""), session=payload.get("session_id"))
        if reason:
            print(json.dumps({"decision": "block", "reason": located(reason)}))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
