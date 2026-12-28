#!/usr/bin/env python3
"""The brain as an MCP server, over stdio, read only: for Claude Desktop, Claude Code or any MCP client.

  py -3 core/scripts/mcp_server.py --brain <root>      (python3 on Mac and Linux)

What it does and how to connect it: docs/mcp.md (the `about` tool returns that file).
Tools: about, search, read, check_answer, check_quotes, fix_shipped. It reads knowledge/,
decisions/, source/, notes/ and drafts/ only: never self/, personal/, a folder PERSONAL.md
§ Private paths names (config private.brain) or anything outside the brain, and it writes nothing. Newline-delimited JSON-RPC 2.0 on stdin and stdout; logs on stderr.
Python 3, standard library only.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / ".claude" / "hooks"))

import answer_check  # noqa: E402
import fix_shipped  # noqa: E402

NAME, VERSION = "pm-brain", "0.1.0"
PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
READABLE = ("knowledge", "decisions", "source", "notes", "drafts")
MAX_HITS, MAX_CHARS = 40, 60000

TOOLS = [
    {"name": "about",
     "description": "What this brain server does, every tool, and how to use it. Call it first.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "search",
     "description": "Find lines in the brain (knowledge, decisions, source copies, notes, drafts) that hold every "
                    "word of the query. Returns file, line number, the heading above it and the line. Use it before "
                    "answering any 'what did we decide' or 'what did the customer say' question.",
     "inputSchema": {"type": "object", "required": ["query"], "properties": {
         "query": {"type": "string", "description": "Words to find, any order, case ignored"},
         "folder": {"type": "string", "enum": list(READABLE), "description": "Search one folder only"},
         "limit": {"type": "integer", "description": f"Most hits to return, default 20, at most {MAX_HITS}"}}}},
    {"name": "read",
     "description": "Read one brain file by its path from the brain root, such as decisions/2026-01-05-export.md. "
                    "Give section to get one heading and what is under it.",
     "inputSchema": {"type": "object", "required": ["path"], "properties": {
         "path": {"type": "string"},
         "section": {"type": "string", "description": "A heading's text, without the # marks"}}}},
    {"name": "check_answer",
     "description": "Run a drafted answer through the answer check before showing it: keeps each line or sentence "
                    "that cites a brain file that exists or a said, relayed, measured, code or local source tag; "
                    "drops the rest; returns 'Not in the sources.' when nothing is left. Links are read from the "
                    "brain root, e.g. decisions/2026-01-05-export.md.",
     "inputSchema": {"type": "object", "required": ["answer"], "properties": {
         "answer": {"type": "string", "description": "The answer, in markdown"}}}},
    {"name": "check_quotes",
     "description": "Check that every quote of 20+ characters in a text appears word for word in a source/ file "
                    "(case, spacing, curly quotes, dashes and Hebrew niqqud folded; '...' cuts a quote into parts).",
     "inputSchema": {"type": "object", "required": ["text", "source"], "properties": {
         "text": {"type": "string"},
         "source": {"type": "string", "description": "Path from the brain root, under source/"}}}},
    {"name": "fix_shipped",
     "description": "List open customer pain themes in knowledge/users/insights.md whose fix already shipped, "
                    "for a person to close, keep open or call wrong. Never closes anything.",
     "inputSchema": {"type": "object", "properties": {}}},
]


class ToolError(Exception):
    pass


def log(msg):
    print(f"[{NAME}] {msg}", file=sys.stderr, flush=True)


def private_dirs(root):
    """The folders brain.config.json private.brain names (PERSONAL.md § Private paths), lower case, no end slash."""
    try:
        config = json.loads((root / "brain.config.json").read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        raise ToolError("brain.config.json does not parse, so the private folders are not known; fix it first")
    section = config.get("private") if isinstance(config, dict) else None
    names = section.get("brain") if isinstance(section, dict) else None
    names = [str(n).replace("\\", "/").strip().strip("/").casefold() for n in names] if isinstance(names, list) else []
    return [n for n in names if n]


def private(root, f, dirs):
    rel = f.relative_to(root).as_posix().casefold()
    return any(rel == d or rel.startswith(d + "/") for d in dirs)


def inside(root, rel):
    """The file at rel, only when it sits in a readable folder of the brain."""
    if not rel or rel.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", rel):
        raise ToolError("give a path from the brain root, such as decisions/<file>.md")
    f = (root / rel).resolve()
    try:
        parts = f.relative_to(root).parts
    except ValueError:
        raise ToolError("that path is outside the brain")
    if not parts or parts[0] not in READABLE:
        raise ToolError(f"readable folders are {', '.join(READABLE)}")
    if private(root, f, private_dirs(root)):
        raise ToolError("that path is private (PERSONAL.md § Private paths)")
    if not f.is_file():
        raise ToolError(f"no file {rel}")
    return f


def files(root, folder=None):
    hidden = private_dirs(root)
    for top in ([folder] if folder else READABLE):
        base = root / top
        if base.is_dir():
            yield from sorted(p for p in base.rglob("*") if p.suffix in (".md", ".txt") and p.is_file()
                              and not private(root, p, hidden))


def tool_about(root, _args):
    doc = root / "docs" / "mcp.md"
    return doc.read_text(encoding="utf-8-sig") if doc.is_file() else "docs/mcp.md is missing from this brain."


def tool_search(root, args):
    words = [w for w in re.findall(r"\w+", str(args.get("query", "")).casefold())]
    if not words:
        raise ToolError("query is empty")
    folder = args.get("folder")
    if folder and folder not in READABLE:
        raise ToolError(f"folder must be one of {', '.join(READABLE)}")
    limit = max(1, min(int(args.get("limit") or 20), MAX_HITS))
    hits = []
    for f in files(root, folder):
        heading = ""
        for n, line in enumerate(f.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            if line.startswith("#"):
                heading = line.lstrip("#").strip()
            low = line.casefold()
            if all(w in low for w in words):
                where = f"{f.relative_to(root).as_posix()}:{n}" + (f" ({heading})" if heading else "")
                hits.append(f"{where}\n  {line.strip()[:300]}")
                if len(hits) >= limit:
                    return "\n".join(hits) + f"\n\n{limit} hits shown; narrow the query or pass folder for more."
    return "\n".join(hits) if hits else "Not in the sources: no line holds every word of the query."


def tool_read(root, args):
    f = inside(root, str(args.get("path", "")).strip())
    text = f.read_text(encoding="utf-8-sig", errors="replace")
    section = str(args.get("section") or "").strip().lstrip("#").strip().lower()
    if section:
        lines, out, level = text.splitlines(), None, 0
        for line in lines:
            m = re.match(r"^(#{1,6})\s+(.*)$", line)
            if out is None:
                if m and m.group(2).strip().lower() == section:
                    out, level = [line], len(m.group(1))
                continue
            if m and len(m.group(1)) <= level:
                break
            out.append(line)
        if out is None:
            raise ToolError(f"no heading '{args.get('section')}' in {args.get('path')}")
        text = "\n".join(out)
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + f"\n\n[cut at {MAX_CHARS} characters; read a section instead]"
    return text


def tool_check_answer(root, args):
    hidden = private_dirs(root)

    def allowed(p):   # a source is a file this server may read
        try:
            parts = p.resolve().relative_to(root).parts
        except ValueError:
            return False
        return bool(parts) and parts[0] in READABLE and not private(root, p.resolve(), hidden)

    kept, drops = answer_check.check(str(args.get("answer", "")), root, root, allowed)
    out = "\n".join(kept)
    if drops:
        out += "\n\n---\nDropped by the answer check (do not repeat these):\n" + "\n".join("- " + d for d in drops)
    return out


def tool_check_quotes(root, args):
    import validate_brain_file as hook
    src = inside(root, str(args.get("source", "")).strip())
    if src.relative_to(root).parts[0] != "source":
        raise ToolError("source must be a file under source/")
    body = hook.fold(src.read_text(encoding="utf-8-sig", errors="replace"))
    found, missing = 0, []
    for m in hook.QUOTE_RE.finditer(str(args.get("text", "")).replace("\\|", "|")):
        quote = m.group(1) or m.group(2)
        parts = [p for p in (hook.fold(x) for x in hook.QUOTE_CUT_RE.split(quote)) if p]
        if len(hook.fold(quote)) < hook.QUOTE_MIN or not parts:
            continue
        found += 1
        if not all(p in body for p in parts):
            missing.append(quote)
    if not found:
        return "No quote of 20 or more characters in the text."
    if not missing:
        return f"All {found} quote(s) are in {args.get('source')} word for word."
    return (f"{len(missing)} of {found} quote(s) are not in {args.get('source')} word for word; copy the exact "
            "words, or drop the quote marks and paraphrase:\n" + "\n".join(f'- "{q}"' for q in missing))


def tool_fix_shipped(root, _args):
    found = fix_shipped.flags(root)
    if not found:
        return "fix shipped: none"
    rows = [f"- {t} | fix: {feat} ({stage}, updated {upd}) [{path}]" for t, feat, stage, upd, path in found]
    return (f"{len(found)} open pain(s) whose fix shipped:\n" + "\n".join(rows) +
            "\nThe owner answers each in insights.md: Closed sets '- Status: retired'; Still open or Wrong adds "
            "'- Checked YYYY-MM-DD: still open after <feature>' or '... wrong link to <feature>'.")


HANDLERS = {"about": tool_about, "search": tool_search, "read": tool_read, "check_answer": tool_check_answer,
            "check_quotes": tool_check_quotes, "fix_shipped": tool_fix_shipped}


def handle(root, msg):
    """One JSON-RPC message in; the response, or None for a notification."""
    method, mid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if mid is None:
        return None
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": NAME, "version": VERSION},
                  "instructions": "A product manager's brain, read only. Call `about` first. Answer lookups only "
                                  "from what search and read return, and run check_answer on the answer before "
                                  "showing it."}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name = params.get("name")
        if name not in HANDLERS:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name}"}}
        try:
            text, err = HANDLERS[name](root, params.get("arguments") or {}), False
        except ToolError as e:
            text, err = str(e), True
        except Exception as e:  # a tool bug is the tool's answer, never a dead server
            log(f"{name} failed: {e!r}")
            text, err = f"{name} failed: {e}", True
        result = {"content": [{"type": "text", "text": text}], "isError": err}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main(argv):
    root = Path.cwd()
    if "--brain" in argv:
        i = argv.index("--brain")
        if i + 1 >= len(argv):
            print(__doc__, file=sys.stderr)
            return 2
        root = Path(argv[i + 1])
    root = root.resolve()
    if not (root / "knowledge").is_dir():
        print(f"[{NAME}] no knowledge/ folder in {root}; pass --brain <root>", file=sys.stderr)
        return 2
    log(f"serving {root}")
    stdin = sys.stdin.buffer
    out = sys.stdout.buffer
    for raw in stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw.decode("utf-8-sig"))
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(root, msg) if isinstance(msg, dict) else None
        if reply is not None:
            out.write((json.dumps(reply, ensure_ascii=False) + "\n").encode("utf-8"))
            out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
