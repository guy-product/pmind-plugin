#!/usr/bin/env python3
r"""Generate brain.config.json at the brain root.

Every mod reads this one file (docs/mods.md § brain.config.json). It is built
from company/COMPANY.md, personal/PERSONAL.md, .claude/agents/ and
.claude/rules/index-cap.md, with the defaults from docs/mods.md for anything
those leave out. Placeholders (`<...>`) and `none` count as unset.
The layers' check rows go to checks.json next to it (core/scripts/checks/export.py),
since the mods run no row check without that file.

Hand edits go under "overrides" in brain.config.json: that object is kept
and merged over the generated values on every run. Anything else in the file
is regenerated.

Usage:
  python3 core/scripts/make_config.py                 write <brain>/brain.config.json
  python3 core/scripts/make_config.py --check         exit 1 when the file is missing or stale,
                                                 3 when it is current but a check has a problem
  python3 core/scripts/make_config.py --check --quiet for the session start: silent and exit 0 when current;
                                                 else one line naming the exact command, exit 1 or 3
  python3 core/scripts/make_config.py --stdout        print the config, write nothing
  python3 core/scripts/make_config.py --register      also write ~/.claude/pm-brain.json, so
                                                 sessions started outside the brain find it
  python3 core/scripts/make_config.py --tools FILE    read the session's real tool names from FILE
                                                 (one per line), to find the chat send tools; names that
                                                 differ from the built-in ones are kept in overrides.chat

Connector prefixes: a Tools cell may name the prefix itself, as in
`Mattermost (mcp__mattermost__)`; that wins over the built-in list, so a
self-hosted MCP server works as well as a claude.ai connector.

A brain.config.json that does not parse is never overwritten: make_config stops
with exit 2, names the parse error, and saves a copy next to it
(brain.config.json.<time>.bak), so the overrides in it are not lost.

Layers: --person <dir> and --company <dir> name the two config folders, relative to the brain
(defaults person/, else the engine's personal/, and company/). --out writes the file elsewhere;
brainRoot is then relative to its folder. A brain whose layers sit in a subfolder, for example:
  py -3 core/scripts/make_config.py --brain <brain> --person layers/person \
      --company layers/company --out layers/brain.config.json

Keys from the layers (docs/mods.md § brain.config.json has the first set):
  layers            {person, company}: the two folders
  rulesRoots        <layer>/rules for each layer that has one, else core/rules/ and .claude/rules
  rulesIndex        the first core/rules/INDEX.md found, person layer first
  agentLines        PERSONAL § Agents, "Agent lines file"
  deniedAgentTypes  PERSONAL § Agents, "Denied agent types"; "untyped" is a call with no type,
                    a trailing * a prefix
  replyExamples     PERSONAL § Replies, "Approved reply examples"
  replies           PERSONAL § Replies: {callsPerQuestion, freeTextPointer}, from "Calls per
                    question" (all in one ask / one at a time) and "Free-text pointer in questions"
                    (yes/no); for a check row's whenConfig
  deck              company/deck.md § Deck look: {slides}, "Slide count for a meeting deck" as "lo-hi"
                    ("4 to 5" gives "4-5"); unset gives "", no check. ship.py reads it for a kind
                    whose front matter says slides: config
  autonomy          PERSONAL § Autonomy setting: {newIdea}, "New idea mid-session" (save and ask /
                    build); build reads as save and ask under Propose and wait. The context mod's
                    mid-task note reads it
  titles            PERSONAL § Titles: {rulesFile, examplesKept}
  private           PERSONAL § Private paths: camelCase(What) -> [paths]
  machines          PERSONAL § Machines: <machine> -> {platform, deniedAgentTypes, deniedCommands,
                    deniedSkills, instead, quote}
  paths             COMPANY § Paths: camelCase(What) -> path here, or {windows, mac}
  repos             COMPANY § Repos: camelCase(What) -> [paths or path fragments]
  generatedFiles    COMPANY § Generated files: [{id, file, repo, by, action}]
  locks             COMPANY § Locks: [{id, tool?, bash?, flags?, code?, answer, rule, quote}];
                    a pattern cell writes a regex pipe as \|; code: true means a check in code
                    keyed by the id narrows the pattern
  testAccounts      [{name, id}] from the table the "Test accounts to exclude" line points at
  ticketPrefixes    COMPANY § Ticket prefixes: {projects, issues}
  templates         COMPANY § Templates: camelCase(Template) -> path
  checks            <id> -> {rule: "<file> § <section>"} from each rules file's front matter
                    `checks: [<id>, "<id> § <section>"]`; --check fails on a check id in a
                    layer's checks.json with no rule, a missing section, or an id with two rules.
                    A checks.json row with rule null and a noHome reason is left to export.py
                    --no-home, never a problem here.
                    COMPANY and PERSONAL § Check settings (Check | Setting | Value) add more:
                    checks.<id>.<camelCase(Setting)> = the backticked values of Value, a list
                    (person over company). Setting `Off` (`yes`) turns a context mod note off, no rule
                    needed; `Mode` (`on`, `log` or `off`) is one plain value, no rule needed. Setting `Rule` is the one plain value: the home of a
                    check whose rule sits in an always-on file (AGENTS.md, CLAUDE.md, home-CLAUDE.md, the
                    rules index), where front matter would cost bytes in every session
                    or in an engine file; its § section is a heading, a markdown table
                    row's first cell, or text in a code file (section_anchor)
  agentColors       PERSONAL § Agents, the Agent type | Color table: {type: color}
  fanOut            PERSONAL § Agents, "Fan-out threshold", "Fan-out limit" (a sentence) and "Fan-out deny at twice the
                    threshold" (yes/no); defaults 8, no limit and no
  browser           PERSONAL § Browser: {macApp}, "Mac app"
  commits           PERSONAL § Commits: {skip}, the backticked regexes of "Automatic commit
                    subjects", matched on a commit subject (the hash cut)
  fires             {dir}: where ship.py and artifact_gate.py append their monthly fire logs;
                    a relative dir is read from the brain root
  gate              COMPANY § Gate, then PERSONAL § Gate over it: the gate mod's own values
                    (core/mods/gate/hooks/data.ts GateKeys). A `| Key | Value |` table; Key is the
                    dotted path under gate (`engRepos`, `mods.marketplace`, `quotes.open-files`),
                    Value its backticked items. Keys in GATE_LIST_KEYS are lists, the rest take
                    the first item. COMPANY § Gate's `### Ticket wording` table
                    (| Ticket | Pattern | Flags | Unless | Note |) gives gate.prd.wording =
                    [{target, pattern, flags, strip?, skip?, message}]; Unless is `strip: <regex>`
                    (cut from the line before the match) or `skip: <regex>` (the line is skipped)
  writeGates.ask    the tools on COMPANY § Write gates "Needs a yes before any write", then every
                    tool in COMPANY § Work tools (every row, also with no company): each route's
                    prefix from a bracketed cell, connectors-extra.json, CONNECTORS and
                    connectors/catalog.json (connectors/README.md: every connector writes: ask).
                    "- Writes without asking: <tool>, <tool>" under § Write gates opts tools out;
                    a tool with no known prefix is named in one warning, once /connect has
                    written company/connectors.md; a gate item that names no connector (a system
                    with no MCP server) stays plain rule text, with no warning
  writeGates.yesCovers  {session: [...]}, how far one yes to a write reaches, from COMPANY § Write gates
                    "One yes covers" (yes_covers): [] the write it was given for (`that piece of work`,
                    the default); ["*"] later writes to the same tool in the session (`that tool for the
                    session`); ["ticketTool"] or connector prefixes when the row then names the tools
                    ("..., the ticket tool only; every other tool asks each time"). A row it cannot
                    read gives [], and --check and the selftest config check name it
  gate.data.sourceBreaks  company/data.md § Data source breaks (the company layer's data.md): [{date, files, note}], one per
                    `- <YYYY-MM-DD>: `<files word>` <what changed>` line; none, the key is absent
  gate.docsPrefixes the Docs and specs row's prefixes: a page create or update under one is a
                    publish at the gate's send door; a § Gate docsPrefixes row replaces it
  paths.productTerms  COMPANY § Company "Product terms file" (a link is read from the company
                    folder: company/product-terms.md) unless § Paths sets Product terms
A "(from ...)" source note after a value is dropped, never part of the value.

Plain Python 3, standard library only. Same inputs, same bytes out.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install  # noqa: E402  (the one front matter reader)

# The Python launcher in the commands printed: py exists on Windows only.
PY = "py -3" if os.name == "nt" else "python3"
CONFIG_NAME = "brain.config.json"
POINTER_NAME = "pm-brain.json"

DEFAULT_AGENT_TYPES = ["audit", "fix", "research", "code-read", "prod-pull"]
DEFAULT_INDEX = {"maxBytes": 15360, "maxLines": 160}
# PERSONAL.md § Writing taste and § Tightening strength. Neutral defaults: the owner sets their own taste.
DEFAULT_WRITING = {"emDashes": "allowed", "bareLines": False, "bulletPeriods": "keep", "bulletCeiling": 30,
                   "floorPercent": 10, "draftTargetPercent": 40, "emoji": "none", "exclamation": "allowed", "semicolons": "allowed", "prdHeaders": "template",
                   "neverWords": [], "deslop": "always"}
WRITING_CHOICES = {
    "emDashes": ("allowed", "avoid", "zero"),
    "deslop": ("always", "on release", "on ask"),
    "bulletPeriods": ("keep", "drop"),
    "emoji": ("none", "allowed"),
    "exclamation": ("allowed", "none", "greetings and titles"),
    "semicolons": ("allowed", "avoid"),
    "prdHeaders": ("template", "all caps", "title case"),
}


def choice(value: str | None, key: str, warn=None) -> str:
    """A Writing taste value read as one of WRITING_CHOICES[key] (its first words), else the default.
    "as in the template" reads as template. Any non-letter may follow the choice, so "on ask. Run
    /deslop only when ..." reads as on ask. Em dashes "none", "never", "no" or 0, alone, reads as zero. Any other
    value is named to warn with its setting, and the default stands."""
    v = unsourced(value or "").lower().strip('"`').strip()
    if key == "emDashes" and re.fullmatch(r"(?:none|never|no|0|no em dashes)[.!]?", v):
        return "zero"
    for c in WRITING_CHOICES[key]:
        if re.match(rf"{re.escape(c)}(?![a-z])", v) or (c == "template" and "template" in v):
            return c
    if warn and v and not re.fullmatch(r"<[^>]*>", v):
        label = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", key).lower()
        warn(f"PERSONAL.md § Writing taste, {label}: {v!r} is not one of {', '.join(WRITING_CHOICES[key])}; read as {DEFAULT_WRITING[key]}")
    return DEFAULT_WRITING[key]


def never_words(value: str | None) -> list[str]:
    """The owner's own banlist, PERSONAL.md § Writing taste "Words I never use", comma separated, quotes stripped."""
    return [w.strip('"').strip("'").strip() for w in split_list(value, r",") if w.strip('"').strip("'").strip()]
DEFAULT_FAN_OUT = {"threshold": 8, "block": False}

# A connector tool name prefix: mcp__claude_ai_<Name>__ or a self-hosted mcp__<server>__.
PREFIX_RE = re.compile(r"mcp__(?:[A-Za-z0-9-]|_(?!_))+__")

# Vendor names a COMPANY.md tools table may hold, mapped to the tool name
# prefix a bare name (no bracketed prefix) gets: the claude.ai connector's,
# or, for a tool whose only route in connectors/catalog.json is an MCP server,
# that server's (Jira: the Atlassian Rovo server the catalog adds as
# "atlassian"). test_connect.py keeps the two in step. A different install
# can set its own prefix under "overrides", or in brackets in the Tool cell.
CONNECTORS = {
    "linear": "mcp__claude_ai_Linear__",
    "jira": "mcp__atlassian__",
    "confluence": "mcp__atlassian__",
    "slack": "mcp__claude_ai_Slack__",
    "teams": "mcp__claude_ai_Microsoft_Teams__",
    "google chat": "mcp__claude_ai_Google_Chat__",
    "discord": "mcp__discord__",
    "mattermost": "mcp__mattermost__",
    "google sheets": "mcp__claude_ai_Google_Sheets__",
    "sheets": "mcp__claude_ai_Google_Sheets__",
    "google slides": "mcp__claude_ai_Google_Slides__",
    "slides": "mcp__claude_ai_Google_Slides__",
    "google drive": "mcp__claude_ai_Google_Drive__",
    "google docs": "mcp__claude_ai_Google_Drive__",
    "notion": "mcp__claude_ai_Notion__",
    "gmail": "mcp__claude_ai_Gmail__",
    "google calendar": "mcp__claude_ai_Google_Calendar__",
    "clickup": "mcp__clickup__",
    "azure devops": "mcp__ado__",
    "gitlab": "mcp__GitLab__",
    "gitlab issues": "mcp__GitLab__",
}

# Chat tools that send a message, by connector prefix: (confirmed, names). Only the Slack
# names are confirmed against a live connector. The others are best guesses, so make_config
# warns when it writes them: check the connector's tool list, then pass --tools or set
# overrides.chat.sendTools. Discord and Mattermost have no claude.ai connector; their
# prefixes assume a self-hosted server named "discord" or "mattermost".
SEND_TOOLS = {
    "mcp__claude_ai_Slack__": (True, ["slack_send_message", "slack_schedule_message"]),
    # Slack's Claude Code plugin ("claude plugin install slack", server "slack": connectors/catalog.json):
    # the same server, so the same names, but not confirmed on a live plugin session.
    "mcp__plugin_slack_slack__": (False, ["slack_send_message", "slack_schedule_message"]),
    "mcp__claude_ai_Microsoft_Teams__": (False, ["send_message", "reply_to_message"]),
    "mcp__claude_ai_Google_Chat__": (False, ["send_message"]),
    "mcp__discord__": (False, ["send_message"]),
    "mcp__mattermost__": (False, ["create_post"]),
}

# Server name words that mark a chat connector in a --tools list.
CHAT_SERVERS = ("slack", "teams", "google_chat", "googlechat", "gchat", "discord", "mattermost")

# Verbs that make a chat tool a send. A draft is not a send.
SEND_VERBS = {"send", "post", "reply", "schedule"}


# ---------------------------------------------------------------- parsing


def is_unset(value: str | None) -> bool:
    if value is None:
        return True
    v = value.strip().strip("`").strip()
    return v == "" or v.lower() == "none" or bool(re.fullmatch(r"<[^>]*>", v))


# A value's source note, "(from knowledge/org/team.md)" or "(<Name> 2026-11-29: ...)", a name and a date: a config value
# may carry one, and it is never part of the value.
SOURCE_RE = re.compile(r"\s*\((?:from\b|[A-Z]\w*,? \d{4}-\d{2}-\d{2}\b)[^()]*(?:\([^()]*\)[^()]*)*\)")


def unsourced(value: str) -> str:
    return SOURCE_RE.sub("", value).strip()


def clean(value: str | None) -> str | None:
    if value is not None:
        value = unsourced(value)
    if is_unset(value):
        return None
    return value.strip().strip("`").strip()  # type: ignore[union-attr]


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def sections(text: str) -> dict[str, str]:
    """`## Heading` -> body, comments removed."""
    out: dict[str, str] = {}
    current = None
    buf: list[str] = []
    for line in strip_comments(text).replace("\r\n", "\n").split("\n"):
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if current is not None:
                out[current] = "\n".join(buf)
            current, buf = m.group(1), []
        elif current is not None:
            buf.append(line)
    if current is not None:
        out[current] = "\n".join(buf)
    return out


def field(body: str, label: str) -> str | None:
    """The value of a `- Label: value` line, first match, case-blind."""
    m = re.search(rf"^\s*[-*]\s*{re.escape(label)}\s*:[ \t]*(.*?)\s*$", body, flags=re.M | re.I)
    return m.group(1) if m else None


def table(body: str) -> list[list[str]]:
    """Rows of the first markdown table in body, header and rule dropped."""
    rows = []
    for line in body.split("\n"):
        s = line.strip()
        if not s.startswith("|"):
            if rows:
                break
            continue
        # A pipe written as \| (a regex alternation in a Locks row) is not a cell border.
        inner = s[1:]
        if inner.endswith("|") and not inner.endswith("\\|"):
            inner = inner[:-1]
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", inner)]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows[1:]


def split_list(value: str | None, seps: str = r"[,/;]") -> list[str]:
    if value is not None:
        value = unsourced(value)
    if is_unset(value):
        return []
    parts = re.split(rf"\s*{seps}\s*", value)  # type: ignore[arg-type]
    return [p for p in (clean(x) for x in parts) if p]


def split_tools(value: str | None, known: dict[str, list[str]]) -> list[str]:
    """split_list for tool names: a known name that holds a separator ("tl;dv") stays whole."""
    whole = [n for n in known if re.search(r"[,/;]", n)]
    for i, n in enumerate(whole):
        value = re.sub(re.escape(n), f"\0{i}\0", value or "", flags=re.I)
    return [re.sub("\0(\\d+)\0", lambda m: whole[int(m.group(1))], p) for p in split_list(value)]


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return ""


IMPORT_RE = re.compile(r"^@(\S+\.md)\s*$")


def read_with_imports(path: Path, depth: int = 0) -> str:
    """A rule file's text, then the text of each file it imports with an "@<path>.md" line (Claude
    Code's import syntax: CLAUDE.md is "@AGENTS.md"), up to 5 levels. A rule an older brain still
    cites in CLAUDE.md resolves after its section moved to AGENTS.md."""
    text = read(path)
    parts = [text]
    if depth < 5:
        for line in text.splitlines():
            m = IMPORT_RE.match(line.strip())
            f = (path.parent / m.group(1)) if m else None
            if f is not None and f.is_file() and f.resolve() != path.resolve():
                parts.append(read_with_imports(f, depth + 1))
    return "\n".join(parts)


# ------------------------------------------------------------- derivation


def explicit_prefix(cell: str | None) -> str | None:
    """A connector prefix written in the cell itself, e.g. `Jira (mcp__jira__)`."""
    m = PREFIX_RE.search(cell or "")
    return m.group(0) if m else None


def extra_connectors(company_dir: Path) -> dict[str, str]:
    """Name (and alias) -> prefix for tools the owner added in company/connectors-extra.json
    (connectors/README.md § Add your own tools). A bare name takes the claude.ai connector's
    prefix when the option lists that route, else its MCP server's. A broken file gives none;
    the selftest config step names its lines."""
    try:
        data = json.loads((company_dir / "connectors-extra.json").read_text(encoding="utf-8-sig") or "{}")
    except (OSError, ValueError):
        return {}
    found = {}
    for cat in data.get("categories", []) if isinstance(data, dict) else []:
        for opt in cat.get("options", []) if isinstance(cat, dict) else []:
            pre = opt.get("prefixes") if isinstance(opt, dict) else None
            if not isinstance(pre, dict) or not isinstance(opt.get("name"), str):
                continue
            prefix = pre.get("claude.ai connector") if "claude.ai connector" in pre else pre.get("MCP server")
            if prefix and PREFIX_RE.fullmatch(str(prefix)):
                for n in [opt["name"]] + [a for a in opt.get("aliases", []) if isinstance(a, str)]:
                    found[n.lower()] = prefix
    return found


def catalog_prefixes(brain: Path, company_dir: Path) -> dict[str, list[str]]:
    """Name (and alias, lower case) -> every tool name prefix connectors/catalog.json and
    company/connectors-extra.json state for that option, over all its routes. An option that lists
    a claude.ai connector route with no stated prefix also gets the claude.ai name guess
    (mcp__claude_ai_<Name>__, the same guess CONNECTORS holds), so a write gate covers either route.
    The catalog is read from the brain, else from the engine next to this script."""
    options: list[dict] = []
    for path in (brain / "connectors" / "catalog.json",
                 Path(__file__).resolve().parents[2] / "connectors" / "catalog.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        options += [o for c in data.get("categories", []) for o in c.get("options", []) if isinstance(o, dict)]
        break
    try:
        extra = json.loads((company_dir / "connectors-extra.json").read_text(encoding="utf-8-sig") or "{}")
        options += [o for c in extra.get("categories", []) if isinstance(c, dict)
                    for o in c.get("options", []) if isinstance(o, dict)]
    except (OSError, ValueError, AttributeError):
        pass
    found: dict[str, list[str]] = {}
    for opt in options:
        name = opt.get("name")
        pre = opt.get("prefixes") if isinstance(opt.get("prefixes"), dict) else {}
        if not isinstance(name, str):
            continue
        got = [str(v) for v in pre.values() if v and PREFIX_RE.fullmatch(str(v))]
        if "claude.ai connector" in pre and not pre.get("claude.ai connector"):
            got.append("mcp__claude_ai_" + re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_") + "__")
        for n in [name] + [a for a in opt.get("aliases", []) if isinstance(a, str)]:
            have = found.setdefault(n.lower(), [])
            have += [g for g in got if g not in have]
    return found


def connector_for(name: str, extra: dict[str, str] | None = None) -> str | None:
    own = explicit_prefix(name)
    if own:
        return own
    n = re.sub(r"\s*\(.*?\)\s*", " ", name).strip().lower()
    if extra and n in extra:
        return extra[n]
    if n in CONNECTORS:
        return CONNECTORS[n]
    for key, prefix in CONNECTORS.items():
        if re.search(rf"\b{re.escape(key)}\b", n):
            return prefix
    return None


def tools_table(company: dict[str, str]) -> dict[str, str]:
    out = {}
    for row in table(company.get("Work tools", "")):
        if len(row) >= 2:
            out[row[0].lower()] = row[1]
    return out


def first_tool(value: str | None) -> str | None:
    """`<Linear / Jira / none>` stays unset; `Linear` or `Linear, Jira` gives Linear."""
    items = split_list(value)
    return items[0] if items else None


def tool_words(name: str) -> list[str]:
    """`slack_send_message` and `sendMessage` both give ["send", "message"]."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return [w.lower() for w in re.split(r"[\s_\-]+", spaced) if w]


def is_send_tool(suffix: str) -> bool:
    words = tool_words(suffix)
    return bool(SEND_VERBS.intersection(words)) and "draft" not in words


def chat_prefix_in(tools: list[str]) -> str | None:
    """The first connector prefix in a tool list whose server name marks a chat tool."""
    for t in tools:
        m = PREFIX_RE.match(t)
        if m and any(k in m.group(0).lower() for k in CHAT_SERVERS):
            return m.group(0)
    return None


def send_tools(prefix: str | None, chat_name: str | None, tools: list[str] | None, warn) -> list[str]:
    """Every send, post or reply tool under the chat prefix.

    With a --tools list, those names are the truth. Without one, the built-in names for a
    known prefix, with a warning when they are not confirmed."""
    if not prefix:
        return []
    if tools is not None:
        found = sorted({t for t in tools if t.startswith(prefix) and is_send_tool(t[len(prefix):])})
        if not found:
            warn(f"no send, post or reply tool under {prefix} in the --tools list; set overrides.chat.sendTools")
        return found
    confirmed, names = SEND_TOOLS.get(prefix, (False, []))
    if not names:
        warn(f"no send tools known for {prefix}; pass --tools or set overrides.chat.sendTools")
    elif not confirmed:
        warn(f"send tool names for {chat_name or prefix} are not confirmed ({', '.join(names)}); "
             "check the connector's tool list, then pass --tools or set overrides.chat.sendTools")
    return [prefix + t for t in names]


def gate_prefixes(items: list[str], ticket: str | None, chat: str | None,
                  extra: dict[str, str] | None = None,
                  known: dict[str, list[str]] | None = None) -> tuple[list[str], list[str]]:
    """Prefixes for the tools a gate line names: "ticket ..." is the ticket tool, a named connector
    its prefix (and, with known, every route's prefix the catalog states), "... chat" the team chat."""
    mapped, unmapped = [], []
    for item in items:
        low = item.lower()
        found: list[str] = []
        if "ticket" in low:
            found = [ticket] if ticket else []
        else:
            # A named connector first, so "Google Chat" maps to Google Chat, not to the team chat.
            first = connector_for(item, extra)
            found = tool_prefixes(item, extra, known) if known is not None else ([first] if first else [])
            if not found and "chat" in re.findall(r"[a-z]+", low) and chat:
                found = [chat]
        if found:
            mapped += [p for p in found if p not in mapped]
        else:
            unmapped.append(item)
    return mapped, unmapped


def tool_prefixes(item: str, extra: dict[str, str] | None, known: dict[str, list[str]]) -> list[str]:
    """Every prefix one tool name can write under: its bracketed prefix alone, else the built-in or
    extra-file prefix plus each route's prefix the catalog states."""
    own = explicit_prefix(item)
    if own:
        return [own]
    out = []
    first = connector_for(item, extra)
    if first:
        out.append(first)
    key = re.sub(r"\s*\(.*?\)\s*", " ", item).strip().lower()
    out += [p for p in known.get(key, []) if p not in out]
    return out


# Work tools rows that hold a path or connection notes, not a connector: no warning when they name
# no prefix (a bracketed prefix in them still counts).
NOT_CONNECTOR_ROWS = {"code repo", "production database"}
PATHLIKE = re.compile(r"`|://|^[~/\\.]|^[A-Za-z]:[\\/]")
GATE_HINT = ("run `claude mcp list` (or /mcp), find each one's server name, and add it in brackets to its "
             "Tool cell in company/COMPANY.md § Work tools, as in `Tool (mcp__<server>__)`; or name it on the "
             "'Writes without asking' line under § Write gates")


def work_tool_items(company: dict[str, str], known: dict[str, list[str]]) -> list[tuple[str, str]]:
    """(domain, tool name) for every tool named in § Work tools, every row, placeholders and none
    left out. A cell may name several tools ("Linear, Jira"); a path or notes cell names none
    unless it carries a bracketed prefix."""
    out = []
    for row in table(company.get("Work tools", "")):
        if len(row) < 2:
            continue
        domain, cell = row[0].strip().lower(), unsourced(row[1])
        if is_unset(cell):
            continue
        own = PREFIX_RE.findall(cell)
        if own:
            for m in re.finditer(r"([^,;/()]*?)\s*\((mcp__[^)]*__)\)", cell):
                out.append((domain, f"{m.group(1).strip() or m.group(2)} ({m.group(2)})"))
            continue
        if PATHLIKE.search(cell.strip()) or domain in NOT_CONNECTOR_ROWS:
            continue
        for item in split_tools(re.sub(r"\s*\([^)]*\)", "", cell), known):
            if item.lower() not in ("this brain", "this brain only") and not PATHLIKE.search(item):
                out.append((domain, item))
    return out


def default_write_gates(company: dict[str, str], gates: str, extra: dict[str, str] | None,
                        known: dict[str, list[str]], ticket: str | None, chat: str | None,
                        warn, connected: bool = True) -> list[str]:
    """Every prefix of every tool in § Work tools (connectors/README.md: every connector writes:
    ask), minus the tools on the "Writes without asking" line. Tools with no known prefix are named
    in one warning, held until /connect has run (connected): before it the owner has no server
    name to look up."""
    out_items = split_tools(field(gates, "Writes without asking"), known)
    bare = lambda item: re.sub(r"\s*\(.*?\)\s*", " ", item).strip().lower()  # noqa: E731
    items = [item for _domain, item in work_tool_items(company, known)]
    opted_names = {bare(i) for i in out_items}
    # A tool named as its row names it opts out alone: another row on the same prefix (Jira next to
    # Confluence) keeps its gate. Any other wording ("the ticket tool", a prefix) opts the prefix out.
    rows = {bare(i) for i in items}
    opted, _ = gate_prefixes([i for i in out_items if bare(i) not in rows], ticket, chat, extra, known)
    prefixes, unknown = [], []
    for item in items:
        name = bare(item)
        found = tool_prefixes(item, extra, known)
        if name in opted_names or (found and all(p in opted for p in found)):
            continue
        if not found:
            if item not in unknown:
                unknown.append(item)
            continue
        prefixes += [p for p in found if p not in prefixes and p not in opted]
    if unknown and connected:
        warn(f"write gate: no known connector prefix for {', '.join(unknown)}, so their writes are not "
             f"gated; {GATE_HINT}")
    return prefixes


YES_WRITE = "that piece of work"
YES_SESSION = "that tool for the session"
YES_LABEL = "One yes covers"
# What may follow the tools a session row names: the rest ask each time, which is what the gate does.
YES_REST = re.compile(r"(?:and )?(?:every|any|all) other tools?(?:, [^,;]+ included,?)? asks? (?:each|every) time", re.I)


def yes_covers(value: str | None, ticket_name: str | None, ticket: str | None, chat: str | None,
               extra: dict[str, str] | None, known: dict[str, list[str]]) -> tuple[list[str], str | None]:
    """(writeGates.yesCovers.session, what is wrong) from the "One yes covers" row: [] a yes covers the
    write it was given for, ["*"] later writes to the same tool this session, else the tools whose yes
    covers the session. A row that cannot be read whole gives [], the strict default, and says why."""
    raw = clean(value)
    if raw is None:
        return [], None
    text = re.sub(r"\s*\(default\)", "", raw, flags=re.I).strip().rstrip(".").strip()
    if text.lower() == YES_WRITE:
        return [], None
    bad = f"'{YES_LABEL}' row {raw!r} cannot be read"
    use = f"so each yes covers one write; write `{YES_WRITE}`, `{YES_SESSION}` or `{YES_SESSION}, <tools> only`"
    if not text.lower().startswith(YES_SESSION):
        return [], f"{bad}, {use}"
    rest = text[len(YES_SESSION):].strip()
    if not rest:
        return ["*"], None
    m = re.fullmatch(r",?\s*(?:for )?(?P<names>[^;]+?) only(?:\s*[;,.]\s*(?P<tail>.+))?", rest, flags=re.I)
    if not m or (m.group("tail") and not YES_REST.fullmatch(m.group("tail").strip())):
        return [], f"{bad}, {use}"
    out: list[str] = []
    for name in (n.strip() for n in re.split(r",\s*(?:and\s+)?|\s+and\s+", m.group("names")) if n.strip()):
        bare = re.sub(r"\s*\([^)]*\)", "", name).strip()
        role = re.fullmatch(r"(?:the |our )?ticket(?:ing)? tool", bare, flags=re.I)
        if role:
            # "the ticket tool (Linear)": the name in brackets must be the ticket tool of § Work tools.
            named = re.search(r"\(([^)]*)\)", name)
            if named and ticket and ticket not in tool_prefixes(named.group(1), extra, known):
                return [], f"{bad}: {named.group(1)} is not the ticket tool in § Work tools, {use}"
            found = ["ticketTool"]
        elif ticket and ticket_name and bare.lower() == ticket_name.lower():
            found = ["ticketTool"]
        else:
            found, _ = gate_prefixes([name], ticket, chat, extra, known)
        if not found:
            return [], f"{bad}: no known connector for {name!r}, {use}"
        out += [p for p in found if p not in out]
    return out, None


def yes_row(brain: Path, layers: "Layers | None" = None) -> tuple[list[str], str | None]:
    """yes_covers on a brain's own COMPANY.md (core/scripts/selftest_checks.py config reads it too)."""
    layers = layers or Layers(brain)
    company = sections(read(layers.company_file))
    tools = tools_table(company)
    ticket_cell, chat_cell = tools.get("tickets and projects"), tools.get("team chat")
    ticket_name, chat_name = first_tool(ticket_cell), first_tool(chat_cell)
    extra = extra_connectors(layers.company_file.parent)
    return yes_covers(field(company.get("Write gates", ""), YES_LABEL), ticket_name,
                      explicit_prefix(ticket_cell) or (connector_for(ticket_name, extra) if ticket_name else None),
                      explicit_prefix(chat_cell) or (connector_for(chat_name, extra) if chat_name else None),
                      extra, catalog_prefixes(brain, layers.company_file.parent))


def product_terms(company: dict[str, str], layers: "Layers") -> str:
    """paths.productTerms from § Company "Product terms file": a link's target or a backticked path,
    read from the company folder (the template's ./product-terms.md), brain-relative, forward slashes."""
    raw = unsourced(field(company.get("Company", ""), "Product terms file") or "")
    if is_unset(raw):
        return ""
    link = re.search(r"\]\(([^)\s]+)\)", raw)
    target = link.group(1) if link else (ticks(raw) or [clean(raw) or ""])[0]
    if not target or "://" in target:
        return ""
    target = target.split("#", 1)[0]
    # A link is relative to COMPANY.md; a bare path is brain-relative when that file exists.
    if not link and (layers.brain / target).is_file():
        return Path(os.path.normpath(target)).as_posix()
    return Path(os.path.normpath(os.path.join(layers.company, target))).as_posix()


NEVER_ADD_ALL = {"never", "all", "everything", "any", "anything"}


def never_add(value: str | None, warn) -> tuple[bool, bool]:
    """(noDates, noAssignees) from the "Never add to a ticket" line.

    Unset (missing line or a `<...>` placeholder) means both on: the rule is no dates or
    people unless asked, and the mod defaults agree. Only an explicit `none` turns both off.
    `never` or `all` turns both on."""
    raw = (value or "").strip().strip("`").strip()
    if raw.lower() == "none":
        return False, False
    if is_unset(raw):
        return True, True
    items = [x.lower() for x in split_list(raw)]
    if any(x in NEVER_ADD_ALL or x.startswith("never") for x in items):
        return True, True
    dates = any("date" in x for x in items)
    people = any("assignee" in x or "owner" in x or "people" in x for x in items)
    if not dates and not people and not any("priorit" in x for x in items):
        warn(f"'Never add to a ticket' line {raw!r} names no dates, assignees or priority; "
             "dates and assignees stay allowed")
    return dates, people


def index_cap(brain: Path) -> dict[str, int]:
    text = read(brain / ".claude" / "rules" / "index-cap.md")
    out = dict(DEFAULT_INDEX)
    kb = re.search(r"(\d+)\s*KB", text, flags=re.I)
    ln = re.search(r"(\d+)\s*lines", text, flags=re.I)
    if kb:
        out["maxBytes"] = int(kb.group(1)) * 1024
    if ln:
        out["maxLines"] = int(ln.group(1))
    return out


def agent_types(brain: Path) -> list[str]:
    folder = brain / ".claude" / "agents"
    names = sorted(p.stem for p in folder.glob("*.md")) if folder.is_dir() else []
    return names or list(DEFAULT_AGENT_TYPES)


def number(value: str | None, default: int) -> int:
    m = re.search(r"\d+", unsourced(value or ""))  # never the year in the value's source note
    return int(m.group(0)) if m else default


def yes(value: str | None, default: bool) -> bool:
    v = (clean(value) or "").lower()
    if v.startswith("yes") or v == "true":
        return True
    if v.startswith("no") or v == "false":
        return False
    return default


# ------------------------------------------------------- layers and new keys

# Headings make_config reads beyond the first set. A brain made before they existed gets a
# warning per missing heading and empty values; test_config_headings.py checks the templates.
COMPANY_HEADINGS = ["Repos", "Generated files", "Locks", "Paths", "Templates", "Ticket prefixes",
                    "Test or internal accounts", "Check settings"]
PERSONAL_HEADINGS = ["Private paths", "Machines", "Agents", "Replies", "Titles", "Browser", "Commits",
                     "Check settings"]

DEFAULT_FIRES = {"dir": ".pm-brain/mod-fires"}  # relative to the brain root; .pm-brain/ is gitignored
DEFAULT_TEMPLATES = {"prd": "core/templates/prd.md", "productUpdate": "core/templates/product-update.md"}
DEFAULT_EXAMPLES_KEPT = 20

TICK_RE = re.compile(r"`([^`]+)`")
PREFIX_ID_RE = re.compile(r"(?<![\w-])([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-)(?![\w-])")
SECTION_CITE_RE = re.compile(r"`?([^`\s\[\]()]+\.md)`?\]?(?:\(([^)]*)\))?\s*§\s*(.+?)\s*$")
# A markdown link whose label holds the "§ Section" cite: the link target is the file.
LINK_CITE_RE = re.compile(r"\[[^\]]*?§\s*([^\]]+?)\s*\]\(([^)\s]+)\)")


class Layers:
    """The two config folders, as paths relative to the brain root, forward slashes.

    Defaults: person/ (else personal/, the engine's own name) and company/."""

    def __init__(self, brain: Path, person: str | None = None, company: str | None = None):
        if person is None:
            person = "person" if (brain / "person").is_dir() else "personal"
        self.person = Path(person).as_posix().strip("/")
        self.company = Path(company or "company").as_posix().strip("/")
        self.brain = brain

    @property
    def company_file(self) -> Path:
        return self.brain / self.company / "COMPANY.md"

    @property
    def personal_file(self) -> Path:
        return self.brain / self.person / "PERSONAL.md"


def camel(label: str) -> str:
    """`Waiting list` -> waitingList, `PRD` -> prd, `Read only` -> readOnly."""
    words = re.findall(r"[A-Za-z0-9]+", unsourced(label))
    if not words:
        return ""
    return words[0].lower() + "".join(w[:1].upper() + w[1:].lower() for w in words[1:])


def ticks(cell: str | None) -> list[str]:
    """Every backticked value in a cell, sources dropped, placeholders and `none` left out."""
    text = unsourced(cell or "")
    if is_unset(text):
        return []
    return [t.strip() for t in TICK_RE.findall(text) if not is_unset(t)]


def per_machine(cell: str | None) -> str | dict | None:
    """`a` on Windows; `b` on the Mac -> {"windows": a, "mac": b}; one plain value -> that value."""
    text = unsourced(cell or "")
    found = {}
    for m in re.finditer(r"`([^`]+)`\s+on\s+(?:the\s+)?(Windows|Mac)\b", text, flags=re.I):
        if not is_unset(m.group(1)):
            found[m.group(2).lower()] = m.group(1).strip()
    if found:
        return found
    vals = ticks(text)
    return vals[0] if vals else clean(text)


def table_map(body: str, value_col: int, value=per_machine) -> dict:
    """camelCase of the first cell -> value(cell value_col), rows with an unset label or value dropped."""
    out = {}
    for row in table(body):
        if len(row) <= value_col:
            continue
        key = camel(row[0]) if not is_unset(row[0]) else ""
        v = value(row[value_col])
        if key and v not in (None, [], ""):
            out[key] = v
    return out


def need(sec: dict[str, str], name: str, file: str, warn) -> str:
    if name not in sec:
        warn(f"{file} has no '## {name}' heading; its keys stay empty")
        return ""
    return sec[name]


def heading_body(text: str, title: str) -> str | None:
    """Body of the first heading at any level whose text starts with title, to the next heading."""
    lines = strip_comments(text).replace("\r\n", "\n").split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if m and m.group(2).strip().startswith(title.strip()):
            level, buf = len(m.group(1)), []
            for nxt in lines[i + 1:]:
                h = re.match(r"^(#{1,6})\s", nxt)
                if h and len(h.group(1)) <= level:
                    break
                buf.append(nxt)
            return "\n".join(buf)
    return None


def section_anchor(path: Path, text: str, section: str) -> bool:
    """A rule's § section that is not a heading still resolves where the file has no heading for
    it: in a markdown file, a table row whose first cell is the section (a mod or check table keyed
    by id); in any other file (code, a shell script), the section text itself, such as a rule's
    name or a comment line, since code has no headings."""
    s = section.strip()
    if not s:
        return True
    if path.suffix.lower() in (".md", ".markdown"):
        for line in strip_comments(text).splitlines():
            line = line.strip()
            if line.startswith("|"):
                first = line.strip("|").split("|", 1)[0]
                if first.strip().strip("`*").strip() == s:
                    return True
        return False
    return s in text


def section_found(path: Path, text: str, section: str) -> bool:
    """A heading that starts with the section (heading_body), else section_anchor."""
    return heading_body(text, section) is not None or section_anchor(path, text, section)


def test_accounts(cell: str | None, base: Path, brain: Path, warn) -> list[dict]:
    """The accounts table the "Test accounts to exclude" line points at: [{name, id}].

    The line names their one home, as `file` § Section or [label](file) § Section; the file is read
    from the brain root, else next to the config file."""
    raw = unsourced(cell or "")
    link = LINK_CITE_RE.search(raw)
    m = SECTION_CITE_RE.search(raw)
    if link:
        target, title = link.group(2), link.group(1).strip().strip("`*")
    elif m:
        target, title = m.group(2) or m.group(1), m.group(3).strip().strip("`*")
    else:
        if not is_unset(raw):
            warn(f"test accounts line names no 'file § section': {raw!r}")
        return []
    path = next((p for p in (brain / target, base / target) if p.is_file()), None)
    if path is None:
        warn(f"test accounts file {target} not found")
        return []
    body = heading_body(read(path), title)
    if body is None:
        warn(f"test accounts: {target} has no heading '{title}'")
        return []
    out = []
    for row in table(body):
        name = clean(row[0]) if row else None
        ident = clean(row[1]) if len(row) > 1 else None
        if name:
            out.append({"name": name, "id": ident or ""})
    return out


BREAK_RE = re.compile(r"^\s*[-*]\s+(\d{4}-\d{2}-\d{2})\s*:\s*`([^`]+)`\s*(.*)$")


def source_breaks(path: Path) -> list[dict]:
    """company/data.md § Data source breaks (the company layer's data.md): [{date, files, note}] for gate.data.sourceBreaks.

    One line per break, `- <YYYY-MM-DD>: `<files word>` <what changed>`; the files word is a word a
    CSV's path holds (case-blind). A missing file, heading or line leaves the check off."""
    body = heading_body(read(path), "Data source breaks") if path.is_file() else None
    out = []
    for line in (body or "").split("\n"):
        m = BREAK_RE.match(line)
        if m and not is_unset(m.group(2)):
            out.append({"date": m.group(1), "files": m.group(2).strip(), "note": unsourced(m.group(3)).rstrip(".").strip()})
    return out


def lock_rows(body: str) -> list[dict]:
    """COMPANY.md § Locks: | Id | Tool or command | Answer | Rule | Quote |."""
    out = []
    for row in table(body):
        if len(row) < 5 or is_unset(row[0]):
            continue
        match: dict = {}
        cell = row[1].strip()
        if cell.endswith("checked in code"):
            match["code"] = True
            cell = cell[: -len("checked in code")].rstrip().rstrip(";").rstrip()
        # One pattern per cell; a regex may hold ";" itself, so the cell is never split on it.
        m = re.match(r"(tool|bash)\s+`(.+)`(\s+case-blind)?$", cell)
        if m:
            match[m.group(1)] = m.group(2)
            if m.group(3):
                match["flags"] = "i"
        quote = row[4].strip()
        if len(quote) >= 2 and quote[0] == quote[-1] == '"':
            quote = quote[1:-1]
        out.append({"id": row[0].strip("`"), **match, "answer": row[2].strip().lower(),
                    "rule": row[3].strip(), "quote": quote})
    return out


def generated_rows(body: str) -> list[dict]:
    """COMPANY.md § Generated files: | Id | File | Repo | Written by | Hand edit |."""
    out = []
    for row in table(body):
        if len(row) < 5 or is_unset(row[0]) or is_unset(row[1]):
            continue
        out.append({"id": clean(row[0]), "file": clean(row[1]), "repo": clean(row[2]) or "",
                    "by": clean(row[3]) or "", "action": (clean(row[4]) or "warn").lower()})
    return out


def machine_rows(body: str) -> dict:
    """PERSONAL.md § Machines: | Machine | Platform | Denied agent types | Denied commands |
    Denied skills | Instead | Why |, keyed by the machine name in lower case."""
    out = {}
    for row in table(body):
        if len(row) < 7 or is_unset(row[0]):
            continue
        out[camel(row[0])] = {
            "platform": clean(row[1]) or "",
            "deniedAgentTypes": ticks(row[2]),
            "deniedCommands": ticks(row[3]),
            "deniedSkills": ticks(row[4]),
            "instead": clean(row[5]) or "",
            "quote": clean(row[6]) or "",
        }
    return out


def ticket_prefixes(body: str) -> dict:
    def ids(label):
        # Placeholders such as <PROJ-> are left out.
        return PREFIX_ID_RE.findall(re.sub(r"<[^>]*>", "", unsourced(field(body, label) or "")))
    return {"projects": ids("Projects"), "issues": ids("Issues by team")}


def rules_roots(brain: Path, layers: Layers) -> list[str]:
    roots = [f"{l}/rules" for l in (layers.person, layers.company) if (brain / l / "rules").is_dir()]
    if not roots:
        roots = [r for r in ("core/rules", ".claude/rules") if (brain / r).is_dir()]
    return roots


def rules_index(brain: Path, layers: Layers) -> str:
    for rel in (f"{layers.person}/rules/INDEX.md", f"{layers.company}/rules/INDEX.md", "core/rules/INDEX.md"):
        if (brain / rel).is_file():
            return rel
    return ""


def check_files(brain: Path, layers: Layers, roots: list[str]) -> list[Path]:
    """Files whose front matter may list checks: each layer's own .md files and every rules file."""
    files: set[Path] = set()
    for l in (layers.person, layers.company):
        if (brain / l).is_dir():
            files.update(p for p in (brain / l).glob("*.md") if p.is_file())
    for r in roots:
        files.update(p for p in (brain / r).rglob("*.md")
                     if p.is_file() and "archive" not in p.relative_to(brain / r).parts)
    return sorted(files)


def checks_map(brain: Path, layers: Layers, roots: list[str], problem) -> dict:
    """checks.<id>.rule = "<file> § <section>" from each file's `checks:` front matter.

    An item is `<id>` (the rule is the file) or `<id> § <section>`; the section must be a heading
    in that file. layer_check_ids checks the layers' checks.json ids against the result."""
    out: dict[str, dict] = {}
    for path in check_files(brain, layers, roots):
        text = read(path)
        rel = path.relative_to(brain).as_posix()
        listed = install.front_matter(text)[0].get("checks") or []
        for item in [listed] if isinstance(listed, str) else listed:
            cid, _, section = (s.strip() for s in item.partition("§"))
            if not cid:
                continue
            if section and heading_body(text, section) is None:
                problem(f"check {cid}: {rel} has no heading '{section}'")
            if cid in out:
                problem(f"check {cid} has two rules: {out[cid]['rule']} and {rel}; the first is kept")
                continue
            out[cid] = {"rule": f"{rel} § {section}" if section else rel}
    return dict(sorted(out.items()))


def layer_check_ids(brain: Path, layers: Layers, checks: dict, problem) -> None:
    """A check id in a layer's checks.json with no rule in checks is a problem, once per id.

    A row with rule null and a noHome reason is on export.py --no-home, the owner's list; it is
    never given a home here, so it is no problem. A row whose own rule names a file and section
    that exist has its home (SCHEMA.md § Rule: export.py uses it), so it is no problem either; a
    row rule that does not resolve is named."""
    for l in (layers.person, layers.company):
        f = brain / l / "checks.json"
        if not f.is_file():
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8-sig"))
        except ValueError as err:
            problem(f"{l}/checks.json does not parse ({err})")
            continue
        rows = data.get("checks", data) if isinstance(data, dict) else data
        if isinstance(rows, dict):
            rows = [{"id": k} for k in rows]
        seen: set[str] = set()
        for r in rows:
            if not isinstance(r, dict):
                continue
            cid = r.get("id")
            if not cid or cid in checks or cid in seen:
                continue
            if r.get("rule") is None and r.get("noHome"):
                continue
            seen.add(cid)
            own = r.get("rule")
            if isinstance(own, str) and own.strip():
                rel, _, section = (x.strip() for x in own.partition("§"))
                target = brain / rel
                if target.is_file() and (not section or section_found(target, read_with_imports(target), section)):
                    continue
                problem(f"check {cid} in {l}/checks.json: its rule {own!r} names a missing file or heading")
                continue
            problem(f"check {cid} in {l}/checks.json has no rule: list it in a rules file's checks: front matter")


def generate(brain: Path, warn=lambda msg: None, live_tools: list[str] | None = None,
             layers: Layers | None = None, problem=None) -> dict:
    layers = layers or Layers(brain)
    problem = problem or warn
    company_text, personal_text = read(layers.company_file), read(layers.personal_file)
    company = sections(company_text)
    personal = sections(personal_text)
    cfile, pfile = f"{layers.company}/COMPANY.md", f"{layers.person}/PERSONAL.md"
    if personal_text:
        for name in PERSONAL_HEADINGS:
            need(personal, name, pfile, warn)
    for name in COMPANY_HEADINGS:
        need(company, name, cfile, warn)

    owner_body = personal.get("Owner", "")
    owner = {
        "name": clean(field(owner_body, "Name")) or "",
        "chatHandle": clean(field(owner_body, "Chat handle")) or "",
    }

    people = []
    for row in table(company.get("People and roles", "")):
        name = clean(row[0]) if row else None
        if name and name not in people:
            people.append(name)

    tools = tools_table(company)
    ticket_cell, chat_cell = tools.get("tickets and projects"), tools.get("team chat")
    ticket_name, chat_name = first_tool(ticket_cell), first_tool(chat_cell)
    extra = extra_connectors(layers.company_file.parent)
    ticket_prefix = explicit_prefix(ticket_cell) or (connector_for(ticket_name, extra) if ticket_name else None)
    chat_prefix = explicit_prefix(chat_cell) or (connector_for(chat_name, extra) if chat_name else None)
    # A --tools list that has no tool under the guessed chat prefix names the real one.
    if chat_name and live_tools is not None and not (chat_prefix and any(t.startswith(chat_prefix) for t in live_tools)):
        chat_prefix = chat_prefix_in(live_tools) or chat_prefix
    if ticket_name and not ticket_prefix:
        warn(f"no connector prefix known for ticket tool {ticket_name!r}; set overrides.ticketTool.connectorPrefix")
    if chat_name and not chat_prefix:
        warn(f"no connector prefix known for team chat {chat_name!r}; set overrides.chat.connectorPrefix")

    gates = company.get("Write gates", "")
    known = catalog_prefixes(brain, layers.company_file.parent)
    # A gate item that names no connector (a system with no MCP server) stays plain rule text: Claude
    # reads § Write gates; only connector writes need a prefix. No warning.
    ask, _ = gate_prefixes(split_tools(field(gates, "Needs a yes before any write"), known), ticket_prefix, chat_prefix, extra, known)
    deny, _ = gate_prefixes(split_tools(field(gates, "Never write at all"), known), ticket_prefix, chat_prefix, extra, known)
    yes_session, yes_wrong = yes_covers(field(gates, YES_LABEL), ticket_name, ticket_prefix, chat_prefix, extra, known)
    if yes_wrong:
        problem(f"{cfile} § Write gates: {yes_wrong}")
    connected = (layers.company_file.parent / "connectors.md").is_file()
    ask += [p for p in default_write_gates(company, gates, extra, known, ticket_prefix, chat_prefix, warn, connected)
            if p not in ask]
    docs_prefixes = []
    for domain, item in work_tool_items(company, known):
        if domain == "docs and specs":
            docs_prefixes += [p for p in tool_prefixes(item, extra, known) if p not in docs_prefixes]
    no_dates, no_assignees = never_add(field(gates, "Never add to a ticket or project without being asked"), warn)

    taste = personal.get("Writing taste", "")
    tight = personal.get("Tightening strength", "")
    marker = (clean(field(company.get("Ticket defaults", ""), "Bullet marker"))
              or clean(field(taste, "Bullet marker in the ticket tool")) or "*")

    layer = layer_keys(brain, layers, company, personal, warn, problem)
    # A docs tool's page create or update is a publish at the send door (core/mods/gate send/door.ts kindOf).
    if docs_prefixes:
        layer["gate"] = merge({"docsPrefixes": docs_prefixes}, layer["gate"])
    terms = product_terms(company, layers)
    if terms and "productTerms" not in layer["paths"]:
        layer["paths"] = {"productTerms": terms, **layer["paths"]}

    return {
        "brainRoot": ".",
        "owner": owner,
        "people": people,
        "agentTypes": agent_types(brain),
        "writeGates": {"ask": ask, "deny": deny, "yesCovers": {"session": yes_session}},
        "ticketTool": {
            "connectorPrefix": ticket_prefix or "",
            "bulletMarker": marker,
            "noDates": no_dates,
            "noAssignees": no_assignees,
        },
        "chat": {
            "connectorPrefix": chat_prefix or "",
            "sendTools": send_tools(chat_prefix, chat_name, live_tools, warn),
        },
        "writing": {
            "emDashes": choice(field(taste, "Em dashes"), "emDashes", warn),
            "bareLines": yes(field(taste, "Bare lines"), DEFAULT_WRITING["bareLines"]),
            "bulletPeriods": choice(field(taste, "Bullet periods"), "bulletPeriods", warn),
            "bulletCeiling": number(field(tight, "Bullet ceiling"), DEFAULT_WRITING["bulletCeiling"]),
            "floorPercent": number(field(tight, "Floor"), DEFAULT_WRITING["floorPercent"]),
            "draftTargetPercent": number(field(tight, "Draft target"), DEFAULT_WRITING["draftTargetPercent"]),
            "emoji": choice(field(taste, "Emoji"), "emoji", warn),
            "exclamation": choice(field(taste, "Exclamation marks"), "exclamation", warn),
            "semicolons": choice(field(taste, "Semicolons"), "semicolons", warn),
            "prdHeaders": choice(field(taste, "PRD headers"), "prdHeaders", warn),
            "neverWords": never_words(field(taste, "Words I never use")),
            "deslop": choice(field(taste, "De-slop"), "deslop", warn),
        },
        "index": index_cap(brain),
        "fanOut": fan_out(personal.get("Agents", "")),
        "draftsDir": "drafts",
        "receiptsDir": "~/.claude/deslop-receipts",
        **layer,
    }


REPLY_CHOICES = {"callsPerQuestion": ("all in one ask", "one at a time")}


def reply_keys(replies: str) -> dict:
    """PERSONAL § Replies rows a check row can gate on; the first choice is the default."""
    def pick(row: str, key: str) -> str:
        v = (clean(field(replies, row)) or "").lower()
        return next((c for c in REPLY_CHOICES[key] if v.startswith(c)), REPLY_CHOICES[key][0])
    return {"callsPerQuestion": pick("Calls per question", "callsPerQuestion"),
            "freeTextPointer": yes(field(replies, "Free-text pointer in questions"), False)}


def deck_keys(path: Path) -> dict:
    """company/deck.md § Deck look, "Slide count for a meeting deck": {slides: "lo-hi"}, "" when unset."""
    v = clean(field(sections(read(path)).get("Deck look", ""), "Slide count for a meeting deck")) or ""
    m = re.match(r"(\d+)(?:\s*(?:-|\u2013|\u2014|to)\s*(\d+))?\b", v.lower())
    if not m:
        return {"slides": ""}
    lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
    return {"slides": f"{lo}-{hi}" if hi != lo else str(lo)}


def autonomy_keys(body: str) -> dict:
    """PERSONAL § Autonomy setting: {newIdea}. "build" holds only under Act and tell (AGENTS.md
    § Design before build); anything else, and Propose and wait, read as "save and ask"."""
    v = (clean(field(body, "New idea mid-session")) or "").lower()
    mode = next((l.strip().lower() for l in body.split("\n") if l.strip() and not l.strip().startswith(("-", "*"))), "")
    build = re.match(r"build(?![a-z])", v) is not None and not mode.startswith("propose and wait")
    return {"newIdea": "build" if build else "save and ask"}


def fan_out(agents: str) -> dict:
    out = {
        "threshold": number(field(agents, "Fan-out threshold"), DEFAULT_FAN_OUT["threshold"]),
        "block": yes(field(agents, "Fan-out deny at twice the threshold"), DEFAULT_FAN_OUT["block"]),
    }
    limit = clean(field(agents, "Fan-out limit"))
    if limit:
        out["limit"] = limit
    return out


def agent_colors(agents: str) -> dict:
    """PERSONAL § Agents, the `| Agent type | Color |` table: {type: color}, unset rows dropped."""
    out = {}
    for row in table(agents):
        if len(row) >= 2:
            kind, color = clean(row[0]), clean(row[1])
            if kind and color:
                out[kind] = color
    return out


# § Check settings Mode values: how a context mod prompt note runs (core/mods/context/hooks/register.ts
# checkMode). One plain value, like Off; neither needs a rule.
CHECK_MODES = ("on", "log", "off")
NO_RULE_SETTINGS = {"off", "mode"}


def check_settings(brain: Path, bodies: list[tuple[str, str]], checks: dict, problem) -> dict:
    """§ Check settings rows merged into checks: {id: {setting: [values]}}, later bodies win.

    Setting `Rule` takes one `<file> § <section>` value; the file and heading must exist and the
    id must not have a front matter rule too. `Off` (`yes`) and `Mode` (`on`, `log` or `off`) are one
    plain value each and need no rule. Any other setting needs the id to have a rule."""
    out = {cid: dict(v) for cid, v in checks.items()}
    for file, body in bodies:
        for row in table(body):
            if len(row) < 3 or is_unset(row[0]) or is_unset(row[1]):
                continue
            cid, key = clean(row[0]) or "", camel(row[1])
            vals = ticks(row[2])
            if not cid or not key or not vals:
                continue
            if key == "rule":
                rule = vals[0]
                rel, _, section = (x.strip() for x in rule.partition("§"))
                target = brain / rel
                if cid in checks:
                    problem(f"check {cid} has two rules: {checks[cid]['rule']} and {file} § Check settings")
                    continue
                if not target.is_file():
                    problem(f"check {cid}: {file} § Check settings names {rel}, which does not exist")
                elif section and not section_found(target, read_with_imports(target), section):
                    problem(f"check {cid}: {rel} has no heading '{section}'")
                out.setdefault(cid, {})["rule"] = rule
            elif key == "mode":
                mode = vals[0].strip().lower()
                if mode not in CHECK_MODES:
                    problem(f"check {cid}: {file} § Check settings Mode is {vals[0]!r}; use one of {', '.join(CHECK_MODES)}")
                    continue
                out.setdefault(cid, {})["mode"] = mode
            else:
                out.setdefault(cid, {})[key] = yes(vals[0], False) if key == "off" else vals
    for cid, v in out.items():
        if "rule" not in v and not set(v) <= NO_RULE_SETTINGS:
            problem(f"check {cid} has settings in § Check settings but no rule: list it in a rules file's checks: front matter")
    return dict(sorted(out.items()))


# Gate keys whose value is always a list (core/mods/gate/hooks/data.ts GateKeys).
GATE_LIST_KEYS = {"docsPrefixes", "strategyFiles", "engRepos", "prodWords", "closedChannels", "pullBatch", "skillDirs",
                  "manualServers", "teams", "sendTools", "prd.optional", "prd.banned", "prd.ordered",
                  "prd.platforms", "prd.milestoneBanned"}


def gate_keys(body: str, text: str) -> dict:
    """§ Gate: | Key | Value | -> a nested dict under `gate`, plus `### Ticket wording` rows."""
    out: dict = {}
    for row in table(body):
        if len(row) < 2 or is_unset(row[0]):
            continue
        key = unsourced(row[0]).strip().strip("`").strip()
        vals = ticks(row[1])
        if not key or not vals:
            continue
        parts = key.split(".")
        node = out
        for part in parts[:-1]:
            node = node.setdefault(part, {})
            if not isinstance(node, dict):
                break
        else:
            node[parts[-1]] = vals if key in GATE_LIST_KEYS else vals[0]
    wording_body = heading_body(text, "Ticket wording") if "Ticket wording" in body else None
    rows = []
    for row in table(wording_body or ""):
        if len(row) < 5 or is_unset(row[0]) or is_unset(row[1]):
            continue
        item = {"target": clean(row[0]) or "", "pattern": ticks(row[1])[0] if ticks(row[1]) else clean(row[1]) or "",
                "flags": clean(row[2]) or ""}
        unless = unsourced(row[3]).strip()
        m = re.match(r"(strip|skip):\s*`?(.+?)`?$", unless)
        if m:
            item[m.group(1)] = m.group(2)
        item["message"] = clean(row[4]) or ""
        rows.append(item)
    if rows:
        out.setdefault("prd", {})["wording"] = rows
    return out


def layer_keys(brain: Path, layers: Layers, company: dict, personal: dict, warn, problem) -> dict:
    roots = rules_roots(brain, layers)
    checks = check_settings(brain, [(f"{layers.company}/COMPANY.md", company.get("Check settings", "")),
                                    (f"{layers.person}/PERSONAL.md", personal.get("Check settings", ""))],
                            checks_map(brain, layers, roots, problem), problem)
    layer_check_ids(brain, layers, checks, problem)
    agents = personal.get("Agents", "")
    replies = personal.get("Replies", "")
    titles = personal.get("Titles", "")
    paths = table_map(company.get("Paths", ""), 2)
    templates = dict(DEFAULT_TEMPLATES)
    templates.update(table_map(company.get("Templates", ""), 1))
    accounts_line = field(company.get("Test or internal accounts", ""), "Test accounts to exclude from metrics")
    return {
        "layers": {"person": layers.person, "company": layers.company},
        "rulesRoots": roots,
        "rulesIndex": rules_index(brain, layers),
        "agentLines": clean(field(agents, "Agent lines file")) or "",
        "replyExamples": clean(field(replies, "Approved reply examples")) or "",
        "replies": reply_keys(replies),
        "autonomy": autonomy_keys(personal.get("Autonomy setting", "")),
        "deck": deck_keys(layers.company_file.parent / "deck.md"),
        "titles": {
            "rulesFile": clean(field(titles, "Title rules file")) or "",
            "examplesKept": number(field(titles, "Examples kept"), DEFAULT_EXAMPLES_KEPT),
        },
        "paths": paths,
        "repos": table_map(company.get("Repos", ""), 1, ticks),
        "private": table_map(personal.get("Private paths", ""), 1, ticks),
        "generatedFiles": generated_rows(company.get("Generated files", "")),
        "locks": lock_rows(company.get("Locks", "")),
        "testAccounts": test_accounts(accounts_line, layers.company_file.parent, brain, warn),
        "machines": machine_rows(personal.get("Machines", "")),
        "deniedAgentTypes": split_list(re.sub(r"`", "", field(agents, "Denied agent types") or "")),
        "ticketPrefixes": ticket_prefixes(company.get("Ticket prefixes", "")),
        "templates": templates,
        "checks": checks,
        "fires": dict(DEFAULT_FIRES),
        "agentColors": agent_colors(agents),
        "browser": {"macApp": clean(field(personal.get("Browser", ""), "Mac app")) or ""},
        "commits": {"skip": ticks(field(personal.get("Commits", ""), "Automatic commit subjects"))},
        "gate": merge(merge(breaks_gate(layers.company_file.parent / "data.md"),
                            gate_keys(company.get("Gate", ""), read(layers.company_file))),
                      gate_keys(personal.get("Gate", ""), read(layers.personal_file))),
    }


def breaks_gate(path: Path) -> dict:
    """{"data": {"sourceBreaks": [...]}} when data.md lists a break, else {} (the check stays off)."""
    breaks = source_breaks(path)
    return {"data": {"sourceBreaks": breaks}} if breaks else {}


def merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class BadConfig(Exception):
    """brain.config.json exists but does not parse. Regenerating would drop its overrides."""


def existing_overrides(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (ValueError, OSError) as err:
        raise BadConfig(f"{path} does not parse ({err})") from err
    o = data.get("overrides") if isinstance(data, dict) else None
    return o if isinstance(o, dict) else {}


def backup(path: Path) -> Path:
    """A copy of path next to it, never over an older copy. A copy with the same bytes is reused."""
    data = path.read_bytes()
    for old in sorted(path.parent.glob(f"{path.name}.*.bak")):
        if old.read_bytes() == data:
            return old
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = path.with_name(f"{path.name}.{stamp}.bak")
    n = 1
    while dest.exists():
        n += 1
        dest = path.with_name(f"{path.name}.{stamp}-{n}.bak")
    shutil.copy2(path, dest)
    return dest


def build(brain: Path, warn=lambda msg: None, tools: list[str] | None = None,
          layers: Layers | None = None, out: Path | None = None, problem=None) -> dict:
    out = out or brain / CONFIG_NAME
    overrides = existing_overrides(out)
    generated = generate(brain, warn, tools, layers, problem)
    if tools is not None and generated["chat"]["sendTools"]:
        # Kept as overrides, or the next run without --tools puts the built-in guess back.
        guess, had = generate(brain, lambda msg: None, None, layers)["chat"], overrides.get("chat")
        had = had if isinstance(had, dict) else {}
        live = {k: v for k, v in generated["chat"].items() if v != guess[k] or k in had}
        if live:
            overrides = {**overrides, "chat": {**had, **live}}
    # brainRoot is relative to the config file's folder (brain-config.ts reads it that way).
    # A config on another Windows drive has no relative path to the brain: the full path then.
    try:
        generated["brainRoot"] = Path(os.path.relpath(brain, out.parent)).as_posix()
    except ValueError:
        generated["brainRoot"] = brain.as_posix()
    config = merge(generated, overrides)
    if overrides:
        config["overrides"] = overrides
    return config


def render(config: dict) -> str:
    return json.dumps(config, indent=2, ensure_ascii=False) + "\n"


def write_if_changed(path: Path, text: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_bytes(text.encode("utf-8"))  # write_text(newline=) needs Python 3.10
    return True


def gates_off(path: Path, config: dict, home: Path | None) -> dict:
    """Drop the keys and lock rows of each gate turned off for this config (core/scripts/gates.py)."""
    try:
        import gates
    except ImportError:
        return config
    return gates.strip_off(path, config, "config", home)


def merged_checks(config_file: Path, home: Path | None) -> tuple[Path, str | None, list[str]]:
    """(checks.json next to the config, its text, problems): the layers' check rows merged, which the
    mods read. No text when a row or a rule home is bad: export.py writes nothing then either."""
    here = Path(__file__).resolve().parent
    out = config_file.parent / "checks.json"
    if not (here / "checks" / "export.py").is_file():
        return out, None, []
    for d in (here / "checks", here):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
    try:
        import export
        _config, rows, problems, _brain = export.merged(config_file, home)
        return out, None if problems else export.render(rows), problems
    except Exception as err:  # noqa: BLE001  the config itself is written; say what failed
        return out, None, [f"{type(err).__name__}: {err}"]


def refresh_checks(config_file: Path, home: Path | None) -> str | None:
    """gates.py: rebuild checks.json after a gate switched, when a layer holds check rows. Why it was
    not written, or None."""
    config = json.loads(config_file.read_text(encoding="utf-8-sig"))
    root = Path(str(config.get("brainRoot") or ".")).expanduser()
    root = root if root.is_absolute() else config_file.parent / root
    if not any((root / d / "checks.json").is_file() for d in (config.get("layers") or {}).values()):
        return None
    checks, text, bad = merged_checks(config_file, home)
    if text is not None:
        write_if_changed(checks, text)
    return bad[0] if bad else None


def register(config_file: Path, home: Path | None) -> tuple[Path, bool]:
    import claude_config  # <home>/.claude when given or PM_BRAIN_HOME, else CLAUDE_CONFIG_DIR, else ~/.claude
    pointer = claude_config.claude_dir(home or os.environ.get("PM_BRAIN_HOME") or None) / POINTER_NAME
    pointer.parent.mkdir(parents=True, exist_ok=True)
    # Keep every other key (the gate picker's answers and parked keys live here too).
    try:
        kept = json.loads(pointer.read_text(encoding="utf-8-sig")) if pointer.is_file() else {}
    except (ValueError, OSError) as err:
        raise BadConfig(f"{pointer} does not parse ({err})") from err
    if not isinstance(kept, dict):
        raise BadConfig(f"{pointer} does not hold a JSON object")
    text = render({**kept, "brainConfig": config_file.resolve().as_posix()})
    return pointer, write_if_changed(pointer, text)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate brain.config.json at the brain root.")
    ap.add_argument("--brain", type=Path, default=Path(__file__).resolve().parents[2],
                    help="brain root (default: the folder above core/scripts/)")
    ap.add_argument("--person", help="personal config folder, relative to the brain (default person/, else personal/)")
    ap.add_argument("--company", help="company config folder, relative to the brain (default company/)")
    ap.add_argument("--out", type=Path,
                    help="config file to write (default <brain>/brain.config.json); relative to the brain")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 when brain.config.json is missing or stale, 3 when a check has a problem, such as no rule")
    ap.add_argument("--quiet", action="store_true",
                    help="with --check: print nothing when current, one line with the fix command when not")
    ap.add_argument("--stdout", action="store_true", help="print the config, write nothing")
    ap.add_argument("--register", action="store_true",
                    help="also write ~/.claude/pm-brain.json pointing at this brain's config")
    ap.add_argument("--tools", type=Path,
                    help="file of the session's tool names, one per line, to find the chat send tools")
    ap.add_argument("--home", type=Path, help=argparse.SUPPRESS)  # tests; default CLAUDE_CONFIG_DIR, else ~/.claude
    args = ap.parse_args(argv)

    brain = args.brain.resolve()
    layers = Layers(brain, args.person, args.company)
    if not layers.company_file.exists():
        print(f"make_config: {brain} has no {layers.company}/COMPANY.md; pass --brain <brain root>"
              " (and --company <folder>)", file=sys.stderr)
        return 2
    path = (brain / args.out) if args.out else brain / CONFIG_NAME
    path = path.resolve()

    tools = None
    if args.tools:
        try:
            raw = args.tools.read_text(encoding="utf-8-sig")
        except OSError as err:
            print(f"make_config: cannot read --tools {args.tools}: {err}", file=sys.stderr)
            return 2
        tools = [t for t in re.split(r"[\s,]+", raw) if t.startswith("mcp__")]
    warnings: list[str] = []
    problems: list[str] = []
    try:
        config = build(brain, warnings.append, tools, layers, path, problems.append)
        text = render(gates_off(path, config, args.home))
    except BadConfig as err:
        copy = "" if args.stdout else f" A copy is at {backup(path)}."  # --stdout writes nothing at all
        print(f"make_config: {err}.", file=sys.stderr)
        print(f"make_config: nothing written, so the overrides in it are kept.{copy}", file=sys.stderr)
        print("make_config: fix the JSON (a trailing comma is the usual cause), then run this again.",
              file=sys.stderr)
        return 2
    quiet = args.check and args.quiet
    for w in [] if quiet else warnings:
        print(f"make_config: warning: {w}", file=sys.stderr)
    for p in [] if quiet else problems:
        print(f"make_config: {'FAILED' if args.check else 'warning'}: {p}", file=sys.stderr)
    fix = f'{PY} "{Path(__file__).resolve()}" --brain "{brain}"' + "".join(
        f' {flag} "{value}"' for flag, value in (("--person", args.person), ("--company", args.company),
                                               ("--out", args.out)) if value)

    if args.stdout:
        sys.stdout.write(text)
        return 0
    if args.check:
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current != text:
            print(f"make_config: {path} is {'missing' if current is None else 'stale'}; run {fix}")
            return 1
        checks, rows_text, bad = merged_checks(path, args.home)
        for b in [] if quiet else bad:
            print(f"make_config: FAILED: {checks.name}: {b}", file=sys.stderr)
        problems += bad
        have = checks.read_text(encoding="utf-8") if checks.exists() else None
        if rows_text is not None and have != rows_text:
            print(f"make_config: {checks} is {'missing' if have is None else 'stale'}; run {fix}")
            return 1
        if problems:
            print(f"make_config: {len(problems)} check problem(s)" + (f"; run {fix.replace(' --brain', ' --check --brain')} to list them"
                                                                       if quiet else ", listed above"))
            return 3
        if not quiet:
            print(f"make_config: {path} is current")
        return 0

    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"make_config: {'wrote' if write_if_changed(path, text) else 'unchanged'} {path}")
    checks, rows_text, bad = merged_checks(path, args.home)
    for p in bad:
        print(f"make_config: warning: {checks.name} not written: {p}", file=sys.stderr)
    if rows_text is not None:
        print(f"make_config: {'wrote' if write_if_changed(checks, rows_text) else 'unchanged'} {checks}")
    if args.register:
        try:
            pointer, changed = register(path, args.home)
        except BadConfig as err:
            print(f"make_config: not registered: {err}. It also keeps your gate answers, so it was left as it is;"
                  " fix the JSON, then run this again.", file=sys.stderr)
            return 2
        print(f"make_config: {'wrote' if changed else 'unchanged'} {pointer}")
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):  # a cp1252 console or pipe on Windows cannot print every line
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
