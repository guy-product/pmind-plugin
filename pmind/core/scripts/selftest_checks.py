#!/usr/bin/env python3
"""Checks that core/scripts/selftest.sh runs. Python 3, standard library only.

Usage: selftest_checks.py <check> [--root DIR]
  structure   every skill has SKILL.md and a Learn and improve pointer;
              every script directly in core/scripts/ (.py, .sh, .ps1, .mjs, no leading _) has a row in core/scripts/README.md;
              every markdown link in AGENTS.md, .claude/CLAUDE.md, INDEX.md, README.md, core/rules/, core/skills/, core/templates/, docs/ resolves
  config      COMPANY.md and PERSONAL.md have no unfilled required placeholder
              (a fresh install, where none is filled yet, is a warning, not a failure);
              warns while COMPANY.md § Write gates still holds <...> placeholders (a line only the
              more-setup questions fill is optional: named, not warned);
              company/connectors-extra.json, when present, passes core/scripts/connect.py's checks
              (valid JSON, catalog option fields, a source for every command, server URL or
              prefix, no duplicate category id): a broken file fails with the line to fix,
              a hide name no file lists warns
  connectors  that connectors-extra.json check alone
  tests       runs every tests/ folder under core/skills/ and core/mods/, and claude plugin test on each mod
              whose hooks/hooks.json names modules (one with none is skipped and named; with no
              claude CLI on PATH every mod test is skipped and named, never a failure);
              PM_BRAIN_TEST_JOBS runs at once (default 2 or 3 by CPU count), the biggest mod first
  leaks       no term from company/leak-terms.txt, no email, no home-folder path in any repo file.
              Hits in the owner's own files (company/, personal/, knowledge/, decisions/,
              source/, notes/, drafts/, archive/, self/, the root INDEX.md, lessons.md files)
              are a warning in the daily run: that is where the owner's work belongs. So are the
              rest of core/installer/manifest.json owner_owned, such as brain.config.json.
              The owner's own name in an engine file is a warning too: example names in
              shipped files can match a real first name.
              The daily run reads the engine files (hits fail) and the config layers (company/,
              personal/, person/, decisions/: hits warn); it counts the files of the owner's content
              folders (source/, archive/, knowledge/, drafts/, notes/, self/) and text files over
              5 MB without reading them, one line saying so. Every file that decodes as text is read,
              whatever its suffix (.tsv, .jsonl, .vtt, .log, none): UTF-8, UTF-16 with a byte order mark,
              or a legacy code page; a file with a NUL byte is binary. Images, media and fonts are never
              read; an office file, PDF or archive, and a binary file of no known kind, are named in a
              warning so the owner checks them by hand.
              --share: reads every file, and every hit fails; run it before a copy of the brain
              leaves the machine. Progress goes to stderr; a big scan runs in worker processes
              (PM_BRAIN_LEAK_JOBS, default a quarter of the CPUs, at most 4)
              A hit on a line that the `upstream` remote (the public pmind) holds unchanged in the
              same file, at its tip or at the merge base with HEAD (the version the brain is on),
              is pmind's own text, not counted: "Math.max" for a colleague named Max. The line
              names both and the remote's URL. With no upstream remote every line counts, and
              --share says so and how to add it.
              Terms come from company/leak-terms.txt and person/ or personal/leak-terms.txt, all
              checked in one combined pass; each hit still names its term. A term of several
              words matches across any gap between them and joined (GAP: spaces, a line break,
              a no-break space, a hyphen, an underscore, %20, +, &nbsp; or nothing), on the
              whole text, and the hit names the line it starts on. Text is read with JSON
              escapes of a letter undone and accents composed (normal_text).
              Setup writes people's names as name:Name (name_pattern). In every file: the name
              as written, whole word, first letter in its case (Max); the all-caps form (BILL),
              an acronym (SAM, TAM, SOM, MAX) only as a label before ":"; @max and @max.k. A month
              name (May, June) counts in dates too, but in a date-headed table column. In chat and
              transcript files only (is_chat_file: source/chat/, source/meetings/, source/calls/,
              source/interviews/, any transcripts/ folder, .vtt and .srt) also the lower-case
              handle forms: max.r, max.rodriguez, max_r, max_rodriguez, max-r, a speaker label
              ("lee:", "[09:07] lee:"), "<v max>" and a quoted "max"
              --owned: every file is the owner's (selftest --brain: a brain holds only the
              owner's work), so hits warn unless --share
              local/leak-terms.txt (git-ignored) is read too: a shared copy keeps its names there.
              --share fails while a tracked list (company/, person/ or personal/leak-terms.txt)
              holds a term: the copy would carry every name in one file
              Skipped: the leak-terms.txt files and core/installer/answers.example.json (sample names).
              Files git ignores are never read; --share names them (a copy made by git leaves
              them out), local/leak-terms.txt first.
              --share also checks every file and folder name (path_regexes; a name upstream holds
              is pmind's own), and history_scan: every file version, path and commit message
              reachable from HEAD that upstream does not hold, each hit naming its commit; the
              fix is a fresh copy, core/scripts/share_copy.py. --terms FILE adds term files.
              local/leak-ok.txt (git-ignored) accepts hits the owner checked, one exact hit per
              line, FILE :: TERM :: LINE; --share writes every hit to local/leak-hits.txt in that
              form (--hits-file FILE elsewhere), every tree hit printed, history one line per commit
              --engine: the root is the engine, which ships no owner names. Terms come from
              --terms FILE (repeatable), local/leak-terms.txt (untracked) and the brain the
              PM_BRAIN folder names; every term hit outside archive/ fails, archive/ hits warn;
              no term file found is a skip; author credits pass (LICENSE Copyright line,
              author and owner names in .claude-plugin/*.json)
              --engine-owned (with --engine; selftest --brain passes it): only the files the
              root's core/installer/manifest.json makes engine-owned are scanned, so a brain that
              carries the engine next to its own work never counts the owner's terms in the
              owner's files (company/, personal/, knowledge/, archive/ and the rest)
  rules       every rules file has an index line: each .md under a folder named rules/ is the
              target of a link in some rules/INDEX.md (INDEX.md, README.md, lessons.md, *.full.md
              and archive/ are exempt); a rule with no index line never loads.
              --inbox DIR (or PM_BRAIN_INBOX): also every rule file in the session memory folder
              DIR has a line in DIR/MEMORY.md, the only index that loads it
  alwayson    --config FILE --person DIR --company DIR (with --root, the brain): the files every
              session loads, <person>/home-CLAUDE.md, <company>/CLAUDE.md and the config's
              rulesIndex, together at most 15,360 bytes; a missing file counts 0, and a file
              imported with an "@<path>.md" line (CLAUDE.md imports AGENTS.md) counts too

Exit codes: 0 pass, 1 fail, 3 warn (passes, with something to look at), 4 nothing to run.
Each check prints its problems, then one last line: the summary for the table.
"""
import bisect, json, os, pathlib, re, shutil, subprocess, sys, unicodedata

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from deslop_structural import fence_step  # noqa: E402

PASS, FAIL, WARN, SKIP = 0, 1, 3, 4

LINK_DIRS = ["core/rules", "core/skills", "core/templates", "docs", ".claude/commands"]
LINK_FILES = ["AGENTS.md", ".claude/CLAUDE.md", "CLAUDE.md", "INDEX.md", "README.md"]
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
IMPORT_RE = re.compile(r"^@(\S+\.md)\s*$")

# Fields a brain cannot run without. Other <...> fields are optional and may stay open.
REQUIRED = {
    "company/COMPANY.md": ["Name", "Product, one line"],
    "personal/PERSONAL.md": ["Name", "Role"],
}

# Domain starts with a letter or digit; a file extension such as .md is not a top-level domain.
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9-]+)*"
                      r"\.(?!(?:md|txt|py|sh|json|ya?ml|csv|html?|js|ts)\b)[A-Za-z]{2,}\b")
EMAIL_OK = re.compile(r"@(example\.(com|org|net)|users\.noreply\.github\.com|anthropic\.com)$", re.I)
HOME_RE = re.compile(r"(?i)\b[A-Z]:[\\/]+Users[\\/]+(?!<)[^\\/\s`'\"]+|(?<![\w.])/(?:Users|home)/(?!<)[A-Za-z0-9._-]+")
HOME_OK = re.compile(r"(?i)[\\/]+(Users|home)[\\/]+(you|me|user|username|name|runner|<[^>]*>)\b")
# The leak scan reads every file that decodes as text, whatever its name (.tsv, .jsonl, .vtt, .log,
# .eml, no suffix and the rest): see read_text_file. Only these binary formats are left unread
# without a look; a file in a format that holds text (an office file, a PDF, an archive) is named
# in the output, so the owner checks it by hand.
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tif", ".tiff", ".heic",
              ".mp3", ".mp4", ".m4a", ".wav", ".mov", ".webm", ".ogg", ".woff", ".woff2", ".ttf",
              ".otf", ".eot", ".pyc", ".class", ".exe", ".dll", ".so", ".dylib", ".bin"}
OPAQUE_EXT = {".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".odt", ".ods", ".odp",
              ".zip", ".gz", ".tgz", ".tar", ".7z", ".rar", ".sqlite", ".db", ".pages", ".numbers", ".key"}

# The owner's own folders and files, as core/installer/manifest.json owner_owned lists them.
OWNER_DIRS = ("company", "personal", "person", "knowledge", "decisions", "source", "drafts", "notes",
              "archive", "self", ".pm-brain", "local")
OWNER_FILES = ("INDEX.md",)          # at the root only
OWNER_NAMES = ("lessons.md",)        # at any depth
ENGINE_NAMES = ("_SCHEMA.md",)       # manifest engine_owned: engine text inside owner folders


def out(msg):
    sys.stdout.write(msg + "\n")


def strip_code(text):
    """Drop fenced blocks and inline code spans, keep line count."""
    lines, fenced = [], None
    for line in text.splitlines():
        fenced, mark = fence_step(line, fenced)
        if mark:
            lines.append("")
            continue
        lines.append("" if fenced else re.sub(r"`[^`]*`", "", line))
    return lines


def md_files(root):
    files = [root / f for f in LINK_FILES if (root / f).is_file()]
    for d in LINK_DIRS:
        if (root / d).is_dir():
            files += sorted((root / d).rglob("*.md"))
    return files


SCRIPT_EXTS = {".py", ".sh", ".ps1", ".mjs"}


def unlisted_scripts(root):
    """Scripts directly in core/scripts/ that core/scripts/README.md never names as a code span; none when
    there is no README."""
    readme = root / "core" / "scripts" / "README.md"
    if not readme.is_file():
        return []
    text = readme.read_text("utf-8")
    return [p.name for p in sorted((root / "core" / "scripts").iterdir())
            if p.is_file() and p.suffix in SCRIPT_EXTS and not p.name.startswith("_")
            and not re.search(r"`" + re.escape(p.name) + r"[ `]", text)]


def wrong_case(root, dest, listings):
    """The real name of the first part of dest below root that a disk blind to case matches in another
    letter case, else None: such a link opens on Windows and macOS and is broken on Linux and GitHub."""
    top = os.path.abspath(root)
    rel = os.path.relpath(os.path.normpath(dest), top)
    if rel.startswith("..") or os.path.isabs(rel):
        return None
    for part in pathlib.Path(rel).parts:
        if top not in listings:
            try:
                listings[top] = set(os.listdir(top))
            except OSError:
                listings[top] = set()
        if part not in listings[top]:
            return next((x for x in listings[top] if x.lower() == part.lower()), None)
        top = os.path.join(top, part)
    return None


def check_structure(root):
    problems, listings = [], {}
    skills = root / "core" / "skills"
    names = [p for p in sorted(skills.iterdir()) if p.is_dir() and not p.name.startswith(("_", "."))] \
        if skills.is_dir() else []
    for s in names:
        skill_md = s / "SKILL.md"
        if not skill_md.is_file():
            problems.append(f"core/skills/{s.name}: no SKILL.md")
            continue
        text = skill_md.read_text("utf-8")
        if not re.search(r"^#+\s+Learn and improve", text, re.M) or "_learn.md" not in text:
            problems.append(f"core/skills/{s.name}/SKILL.md: no Learn and improve section pointing at _learn.md")
    # The stubs in .claude/skills/ and .agents/skills/ (core/scripts/skill_stubs.py) match core/skills/ and the commands.
    if (root / "core" / "scripts" / "skill_stubs.py").is_file():
        sys.path.insert(0, str(root / "core" / "scripts"))
        import skill_stubs
        for action, rel, _ in skill_stubs.plan(root)[0]:
            problems.append(f"{rel}: stub to {action}; run core/scripts/skill_stubs.py")
    problems += [f"core/scripts/README.md: no row for {name}" for name in unlisted_scripts(root)]
    # The shared hook files (brain-config.ts and the rest) are checked by core/scripts/sync_shared.py --check,
    # its own selftest step.
    links = 0
    for f in md_files(root):
        for n, line in enumerate(strip_code(f.read_text("utf-8")), 1):
            for target in LINK_RE.findall(line):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#") or "<" in target:
                    continue
                links += 1
                path = target.split("#", 1)[0]
                if not path:
                    continue
                dest = (root / path.lstrip("/")) if path.startswith("/") else (f.parent / path)
                if not dest.exists():
                    problems.append(f"{f.relative_to(root).as_posix()}:{n}: broken link {target}")
                    continue
                real = wrong_case(root, dest, listings)
                if real:
                    problems.append(f"{f.relative_to(root).as_posix()}:{n}: broken link {target}: the name on disk is {real}")
    for p in problems:
        out("  " + p)
    out(f"{len(names)} skills, {links} links, {len(problems)} problems")
    return FAIL if problems else PASS


RULES_SKIP = {"archive", ".pm-brain", "editions", "examples", "node_modules", ".git", ".claude", "fixtures",
              "drafts", "templates", "__pycache__"}
RULES_EXEMPT = {"INDEX.md", "README.md", "lessons.md", "_SCHEMA.md"}
INBOX_INDEX = "MEMORY.md"


def rules_dirs(root):
    """Top-level folders named rules; a rules/ inside one is part of it."""
    found = []
    for top, dirs, _files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in RULES_SKIP)
        if pathlib.Path(top).name == "rules":
            found.append(pathlib.Path(top))
            dirs[:] = []
    return found


def rules_files(rdir):
    out_files = []
    for f in sorted(rdir.rglob("*.md")):
        rel = f.relative_to(rdir)
        if any(part in RULES_SKIP for part in rel.parts[:-1]):
            continue
        if f.name in RULES_EXEMPT or f.name.endswith(".full.md"):
            continue
        out_files.append(f)
    return out_files


def index_targets(index):
    targets = set()
    for line in strip_code(index.read_text("utf-8")):
        for target in LINK_RE.findall(line):
            path = target.split("#", 1)[0]
            if path and not re.match(r"^[a-z][a-z0-9+.-]*:", path, re.I):
                targets.add(os.path.normcase(os.path.abspath(index.parent / path)))
    return targets


def inbox_problems(inbox):
    if not inbox.is_dir():
        return [f"inbox: {inbox} is not a folder"], 0
    index = inbox / INBOX_INDEX
    rules = sorted(f for f in inbox.glob("*.md") if f.name != INBOX_INDEX)
    if not index.is_file():
        return [f"inbox: no {INBOX_INDEX} in {inbox}; none of its {len(rules)} rules load"], len(rules)
    text = index.read_text("utf-8")
    # The owner's own CLAUDE.md loads in every session too: a link there to <memory folder>/<file> counts.
    home = pathlib.Path.home()
    own = "\n".join(p.read_text("utf-8", errors="replace").replace("\\", "/")
                    for p in (home / "CLAUDE.md", home / ".claude" / "CLAUDE.md") if p.is_file())
    return [f"inbox: {f.name} has no line in {INBOX_INDEX}" for f in rules      # reply.md is not in-reply.md
            if not re.search(rf"(?<![\w.-]){re.escape(f.name)}(?![\w-])", text)
            and f"/{inbox.name}/{f.name})" not in own], len(rules)


def check_rules(root, inbox=None):
    problems, total = [], 0
    dirs = rules_dirs(root)
    indexed = set()
    for d in dirs:
        if (d / "INDEX.md").is_file():
            indexed |= index_targets(d / "INDEX.md")
    for d in dirs:
        for f in rules_files(d):
            total += 1
            if os.path.normcase(os.path.abspath(f)) not in indexed:
                problems.append(f"{f.relative_to(root).as_posix()}: no index line in any rules/INDEX.md")
    inbox_total = 0
    if inbox:
        more, inbox_total = inbox_problems(pathlib.Path(inbox))
        problems += more
    for p in problems:
        out("  " + p)
    if not dirs and not inbox:
        out("no rules/ folder and no --inbox: nothing to check")
        return SKIP
    tail = f"; inbox {inbox_total} rules" if inbox else "; inbox not checked (no --inbox)"
    out(f"{total} rules files{tail}; {len(problems)} not loading")
    return FAIL if problems else PASS


def check_config(root):
    extra = check_connectors_extra(root)
    if extra == FAIL:
        out("company/connectors-extra.json is broken: fix the lines above")
        return FAIL
    wrong = yes_row_problem(root)
    if wrong:
        out(f"  company/COMPANY.md § Write gates: {wrong}")
    result = check_required(root)
    if wrong and result == PASS:
        out("Write gates row 'One yes covers' cannot be read, so each yes covers one write")
        return WARN
    return WARN if extra == WARN and result == PASS else result


def yes_row_problem(root):
    """What make_config.py cannot read in the COMPANY.md § Write gates "One yes covers" row, or None."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import make_config
    return make_config.yes_row(root)[1]


def check_required(root):
    open_fields, filled, missing = [], 0, []
    no_company = company_is_none(root)
    for rel, fields in REQUIRED.items():
        if no_company and rel.startswith("company/"):
            continue
        f = root / rel
        if not f.is_file():
            missing.append(rel)
            continue
        text = f.read_text("utf-8")
        for field in fields:
            m = re.search(rf"^\s*-\s*{re.escape(field)}:[ \t]*(.*)$", text, re.M)
            if not m:
                missing.append(f"{rel} § {field}")
            elif re.search(r"<[^>]+>", m.group(1)) or not m.group(1).strip():
                open_fields.append(f"{rel} § {field}")
            else:
                filled += 1
    gates_open = [] if no_company else write_gate_placeholders(root)
    # A line only the more-setup questions fill (core/installer/questions.json installer_questions) is
    # optional: open after the Quickstart by design, so it is named, never a warning.
    optional = optional_gate_labels(root)
    later = [ln for ln in gates_open if ln.lstrip("- ").split(":", 1)[0] in optional]
    gates_open = [ln for ln in gates_open if ln not in later]
    for p in missing:
        out(f"  missing: {p}")
    for p in open_fields:
        out(f"  unfilled: {p}")
    for line in gates_open:
        out(f"  write gate still a placeholder: {line}")
    if missing:
        out(f"{len(missing)} required fields or files missing")
        return FAIL
    if open_fields and filled == 0:
        out(f"fresh install: no required field filled yet; fill both files or run {PY} core/scripts/start.py")
        return WARN
    if open_fields:
        out(f"{len(open_fields)} required fields still unfilled")
        return FAIL
    for line in later:
        out(f"  optional, still open: {line.lstrip('- ').split(':', 1)[0]}; the more setup questions"
            f" ({PY} core/scripts/start.py, y to more setup) or company/COMPANY.md § Write gates fill it")
    if gates_open:
        if any(ln.lstrip("- ").startswith("Needs a yes before any write") for ln in gates_open):
            out(f"{filled} required fields filled; Write gates still has placeholders, nothing is gated")
        else:
            names = "; ".join(ln.lstrip("- ").split(":", 1)[0] for ln in gates_open)
            out(f"{filled} required fields filled; Write gates line still open: {names}")
        return WARN
    out(f"{filled} required fields filled" + ("; no company (COMPANY.md Name: none)" if no_company else ""))
    return PASS


def check_connectors_extra(root):
    """company/connectors-extra.json, the owner's own tools: valid JSON, the catalog's option fields,
    no command, server URL or prefix without a source, no duplicate category ids, hide names known.
    Missing or empty passes; a broken file fails with the line to fix; an unknown hide name warns."""
    rel = "company/connectors-extra.json"
    f = root / rel
    if not f.is_file():
        out(f"{rel}: none")
        return PASS
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import connect
    try:
        base = connect.load_catalog(root)
    except connect.InputError:
        base = None
    problems, warnings = connect.validate_extra(f.read_text(encoding="utf-8-sig"), base)
    for p in problems:
        out(f"  {rel} {p}")
    for w in warnings:
        out(f"  {rel} {w} (warning)")
    out(f"{rel}: {len(problems)} problems, {len(warnings)} warnings")
    return FAIL if problems else WARN if warnings else PASS


def company_is_none(root):
    """True when company/COMPANY.md § Company says Name: none, the no-company mode (core/rules/no-company.md)."""
    f = root / "company" / "COMPANY.md"
    if not f.is_file():
        return False
    m = re.search(r"^\s*-\s*Name:[ \t]*(.*)$", f.read_text(encoding="utf-8-sig"), re.M)
    return bool(m) and m.group(1).strip().lower() == "none"


def optional_gate_labels(root):
    """The COMPANY.md § Write gates labels that only more-setup questions fill: their lines may stay
    open after the core interview."""
    try:
        data = json.loads((root / "core" / "installer" / "questions.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return set()

    def labels(qs):
        return {t.get("label") for q in qs for t in q.get("targets", [])
                if t.get("file") == "company/COMPANY.md" and t.get("section") == "Write gates"}
    return labels(data.get("installer_questions", [])) - labels(data.get("questions", []))


def write_gate_placeholders(root):
    """The lines of COMPANY.md § Write gates that still hold a <...> placeholder."""
    f = root / "company" / "COMPANY.md"
    if not f.is_file():
        return []
    text = re.sub(r"<!--.*?-->", "", f.read_text(encoding="utf-8-sig"), flags=re.S)
    m = re.search(r"^##\s+Write gates[ \t]*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if not m:
        return []
    return [ln.strip() for ln in m.group(1).splitlines() if re.search(r"<[^>\n]+>", ln)]


def python_cmd():
    return [sys.executable]


def hook_modules(plugin):
    """The modules a plugin's hooks/hooks.json names; [] with no hooks.json, no "modules" or unreadable JSON.

    claude plugin test loads those modules and exits 1 when there are none, so a plugin with
    only command hooks or no hooks at all has nothing for it to test."""
    f = plugin / "hooks" / "hooks.json"
    try:
        mods = json.loads(f.read_text("utf-8")).get("modules")
    except (OSError, ValueError, AttributeError):
        return []
    return [m for m in mods if isinstance(m, str) and m.strip()] if isinstance(mods, list) else []


def test_jobs():
    """Test runs at once: PM_BRAIN_TEST_JOBS, else a fifth of the CPUs, 2 to 3. The gate mod's own
    test run starts several processes, so this keeps the machine well under full load."""
    try:
        return max(1, int(os.environ["PM_BRAIN_TEST_JOBS"]))
    except (KeyError, ValueError):
        return max(2, min(3, (os.cpu_count() or 4) // 5))


def check_tests(root):
    ran, fails = 0, []
    folders = []
    for top in ("core/skills", "core/mods"):
        if (root / top).is_dir():
            folders += sorted(p for p in (root / top).glob("*/tests") if p.is_dir())
    for extra in (root / ".claude" / "hooks" / "tests", root / "core" / "scripts" / "tests"):
        if extra.is_dir():
            folders.append(extra)
    claude = shutil.which("claude")
    plugins = []
    if (root / "core" / "mods").is_dir():
        # Every plugin, plus core/mods/shared, which is no plugin but has tests and a hooks module for them.
        plugins = sorted(p for p in (root / "core" / "mods").iterdir()
                         if (p / ".claude-plugin" / "plugin.json").is_file()
                         or ((p / "hooks" / "hooks.json").is_file() and any((p / "tests").glob("*.test.ts"))))
    # (label on failure, command). The mod tests go first: claude plugin test on the gate mod is the
    # longest run, so it starts at once and the short Python tests fill the other workers.
    runs, notes, no_cli = [], [], []
    for p in sorted(plugins, key=lambda p: -sum(1 for _ in p.rglob("*.test.ts"))):
        if not hook_modules(p):
            notes.append(f"  core/mods/{p.name}: claude plugin test skipped, hooks/hooks.json names no modules")
            continue
        if not claude:
            # Mods are Claude Code plugins: with no claude CLI there is nothing to test them in.
            no_cli.append(p.name)
            continue
        runs.append((f"claude plugin test core/mods/{p.name}", [claude, "plugin", "test", str(p)]))
    # One shared skill test (core/skills/_tests/test_skill.py), run once per skill.
    shared = root / "core" / "skills" / "_tests" / "test_skill.py"
    if shared.is_file():
        for s in sorted((root / "core" / "skills").iterdir()):
            if s.is_dir() and not s.name.startswith(("_", ".")) and (s / "SKILL.md").is_file():
                runs.append((f"core/skills/{s.name} (_tests/test_skill.py)",
                             python_cmd() + ["-I", str(shared), s.name]))
    for t in folders:
        for f in sorted(t.iterdir()):
            if f.suffix == ".py" and (f.name.startswith("test") or f.name.endswith("_test.py")):
                cmd = python_cmd() + ["-I", str(f)]
            elif f.suffix == ".sh":
                cmd = ["bash", str(f)]
            else:
                continue
            runs.append((f.relative_to(root).as_posix(), cmd))

    def one(item):
        label, cmd = item
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
        return f"{label} exit {r.returncode}" if r.returncode else None

    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(test_jobs()) as pool:
        results = list(pool.map(one, runs))
    ran = len(runs)
    for n in notes:
        out(n)
    if no_cli:
        out(f"  claude CLI not on PATH: claude plugin test skipped for {len(no_cli)} mods "
            f"({', '.join('core/mods/' + n for n in no_cli)}); install Claude Code to test them")
    fails += [r for r in results if r]
    for p in fails:
        out("  " + p)
    if ran == 0 and not fails:
        out("no tests/ folders under core/skills/ or core/mods/ yet" if not no_cli
            else f"{len(no_cli)} mod tests skipped (no claude CLI), nothing else to run")
        return SKIP
    out(f"{ran} test runs, {len(fails)} failed"
        + (f", {len(no_cli)} mod tests skipped (no claude CLI)" if no_cli else ""))
    return FAIL if fails else PASS


def repo_files(root):
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"],
                           capture_output=True, check=True)
        return [root / p for p in r.stdout.decode("utf-8").split("\0") if p]
    except (OSError, subprocess.CalledProcessError):
        return [p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts]


def ignored_files(root):
    """The files git ignores (.gitignore: local/, logs, .env and the like), minus Python caches and
    the local term list: --share never reads them, so it names them. [] outside a git repo."""
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "-oi", "--exclude-standard", "-z"],
                           capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    return [p for p in r.stdout.decode("utf-8").split("\0")
            if p and "__pycache__/" not in p and not p.endswith(".pyc") and p not in (LOCAL_TERMS, LOCAL_OK, LOCAL_HITS)]


def read_terms(src, terms):
    """Adds each term line of src to terms. '#' starts a comment line; ' #' ends a term line,
    except on a re: line."""
    for line in src.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not line.startswith("re:"):
            line = line.split(" #", 1)[0].strip()
        if line and line not in terms:
            terms.append(line)


TRACKED_TERMS = ("company/leak-terms.txt", "person/leak-terms.txt", "personal/leak-terms.txt")
LOCAL_TERMS = "local/leak-terms.txt"   # untracked (local/ is git-ignored): the owner's terms, never shared
LOCAL_OK = "local/leak-ok.txt"         # untracked: hits the owner checked and accepts
LOCAL_HITS = "local/leak-hits.txt"     # untracked: --share writes every hit there, in the accept form
HITS_HEAD = ("# Every hit the last selftest_checks.py leaks --share found, one per line: FILE :: TERM :: LINE.\n"
             "# Check each. A line that names nobody (a date, a word): move it to local/leak-ok.txt as it is,\n"
             "# and it accepts that hit on that exact line text only. A name: fix it in the brain.\n")
HITS_GIT_HEAD = ("\n# ---- History, refs, commit identities and .git of this folder ----\n"
                 "# Do not accept these: share_copy.py leaves them out, since the copy is one new commit with a\n"
                 "# clean .git. They are listed so you can see what a push or zip of this folder would carry.\n")
# The Python launcher in the commands printed: py exists on Windows only.
PY = "py -3" if os.name == "nt" else "python3"
SHARE_COPY = "py -3 core/scripts/share_copy.py <new folder> (python3 on Mac and Linux)"
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic"}
BLANK_LINE = (f"blank it before the copy leaves; keep your list in {LOCAL_TERMS} (git ignores local/,"
              " and the scan reads it)")


def load_terms(root, extra=()):
    """company/leak-terms.txt, plus person/ or personal/leak-terms.txt when that layer keeps its own,
    plus local/leak-terms.txt (the untracked list a shared copy keeps its names in), plus each file
    in extra. None when no file exists at all."""
    srcs = [root / t for t in TRACKED_TERMS] + [root / LOCAL_TERMS]
    srcs += [pathlib.Path(x) for x in extra]
    srcs = [s for s in srcs if s.is_file()]
    if not srcs:
        return None
    terms = []
    for src in srcs:
        read_terms(src, terms)
    return terms


ACCEPT_SEP = " :: "
FILE_NAME = "(file name)"


def norm_line(text):
    """A line as an accept holds it: whitespace runs as one space, no space at either end."""
    return " ".join(text.split())


def accept_line(rel, kind, term, text):
    """The accept for one hit, the format local/leak-hits.txt is written in: FILE :: TERM :: LINE."""
    return ACCEPT_SEP.join((rel, term if kind == "term" else kind, norm_line(text)))


class Allow:
    """Hits the owner checked and accepts: local/leak-ok.txt, plus --allow files (share_copy.py
    passes the brain's). Each line accepts one exact hit, FILE :: TERM :: LINE, the way --share
    writes every hit it fails on to local/leak-hits.txt: the file ("*" for any file), the term
    ("email" or "home-folder path" for those), and the whole line's text, whitespace runs as one
    space; a file name hit has the line "(file name)". A new or changed line is never covered by an
    old accept. A line in the old forms (a phrase, "path:12") accepts nothing and is named in a
    warning. '#' starts a comment."""

    def __init__(self, files=()):
        self.keys, self.old = set(), []
        for f in files:
            f = pathlib.Path(f)
            if not f.is_file():
                continue
            for line in f.read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(ACCEPT_SEP, 2)
                if len(parts) == 3 and parts[0].strip() and parts[1].strip():
                    self.keys.add((parts[0].strip().replace("\\", "/"), parts[1].strip(), norm_line(parts[2])))
                else:
                    self.old.append(line)

    def __bool__(self):
        return bool(self.keys)

    def ok(self, rel, kind, term, text):
        """True when this exact hit is accepted: same file (or "*"), same term, same line text."""
        if not self.keys:
            return False
        label, t = (term if kind == "term" else kind), norm_line(text)
        return (rel, label, t) in self.keys or ("*", label, t) in self.keys


def path_regexes(terms):
    """[(term, regex)] for file and folder names: every term in any case, its words joined by any
    gap ("harbor-lights-grocers", "grace_hollins"), a domain's stem as a word ("acme-offsite.md");
    a re: term as written. A name: term counts as a whole slug part in any folder
    ("prep-will-hart.md", "1on1-grace.md", "2026-05-may-planning.md")."""
    found = []
    for t in terms:
        if t.startswith("re:"):
            try:
                found.append((t, re.compile(t[3:])))
            except re.error:
                pass
            continue
        bare = t.split(":", 1)[1] if t.startswith(("case:", "name:")) else t
        if bare.strip():
            alt = words_pattern(bare)
            stem = domain_stem(t)
            if stem:
                alt = f"{alt}|{re.escape(stem)}"
            found.append((t, re.compile(rf"(?i)(?<![^\W_])(?:{alt})(?![^\W_])")))
    return found


def path_terms(path, part, rxs):
    """The terms a path names in part (the piece the owner named), every term in any folder."""
    found = []
    for t, rx in rxs:
        if not part:
            break
        if rx.search(part):
            found.append(t)
    return found


# The public repo keeps the brain in this folder; deploy.sh moves it to the root of a brain, so the
# brain's core/x is upstream's brain/core/x. A version from before the folder existed has core/x.
UPSTREAM_DIR = "brain/"


def upstream_paths(root, revs):
    """(files, folders) the upstream commits hold: pmind's own names, never a hit. A path under
    UPSTREAM_DIR counts by its name in a deployed brain too."""
    files, dirs = set(), set()
    for _, rev in revs:
        for p in _git_out(root, "ls-tree", "-r", "--name-only", "-z", rev).split("\0"):
            for p in {p, p.removeprefix(UPSTREAM_DIR)} - {""}:
                files.add(p)
                parts = p.split("/")
                for i in range(1, len(parts)):
                    dirs.add("/".join(parts[:i]))
    return files, dirs


def own_part(rel, up_files, up_dirs):
    """The part of a path the owner named: after the deepest folder upstream holds; "" when the
    upstream pmind holds the whole path."""
    if rel in up_files or rel in up_dirs:
        return ""
    parts = rel.split("/")
    for i in range(len(parts) - 1, 0, -1):
        if "/".join(parts[:i]) in up_dirs:
            return "/".join(parts[i:])
    return rel


def brain_term_files(brain):
    """The leak-terms.txt files of a brain folder: its untracked local/leak-terms.txt (where --share tells the
    owner to keep the names), its layers from brain.config.json (in the brain or one folder down, layers
    relative to brainRoot), else company/ and person/ at the root."""
    brain = pathlib.Path(brain).resolve()
    found = [brain / LOCAL_TERMS]
    for cfg in [brain / "brain.config.json"] + sorted(brain.glob("*/brain.config.json")):
        try:
            data = json.loads(cfg.read_text(encoding="utf-8-sig"))
            base = (cfg.parent / data.get("brainRoot", ".")).resolve()
            for layer in (data.get("layers") or {}).values():
                found.append(base / layer / "leak-terms.txt")
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    for layer in ("company", "person"):
        found.append(brain / layer / "leak-terms.txt")
    out_files = []
    for f in found:
        f = f.resolve()
        if f.is_file() and f not in out_files:
            out_files.append(f)
    return out_files


# Between the words of a multi-word term: nothing at all ("AcmeCo", an "acmeco"
# workspace in a permalink), or any run of whitespace, no-break space, soft or no-break hyphen,
# zero-width space, hyphen, underscore, "+", "%20", "=20" (quoted-printable), "&nbsp;", a JSON
# "\n" escape, or the "> " of a quoted reply wrapped over two lines.
GAP = (r"(?:[\s\u00a0\u00ad\u2010\u2011\u200b_+>./-]|&nbsp;|&#160;|&#[xX]0*[aA]0;|%20|%[cC]2%[aA]0|=20"
       r"|\\[nt])*")
WORD_SPLIT = r"[\s\u00a0-]+"

# Month names: a colleague named May, June, April or Jan, full and short forms. Such a name counts
# wherever it stands, dates too ("in May", "June 2026"): every rule that guessed a date leaked a
# person. The one exception is a table cell that holds only the month or a date, in a column whose
# header is a date word (DATE_HEADERS). The owner accepts each checked hit by its exact line in
# local/leak-ok.txt (Allow); "loop in May" and "approved by June" are people.
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep",
          "sept", "oct", "nov", "dec")
DATE_HEADERS = {"month", "date", "when", "due", "quarter", "period"}
_MONTH_WORD = r"(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
_DATE_CELL = re.compile(rf"(?i)[\d\s/.,'\u2019-]*{_MONTH_WORD}(?:[\d\s/.,'\u2019-]*(?:to|\u2013|-)?[\d\s/.,'\u2019-]*{_MONTH_WORD})?[\d\s/.,'\u2019-]*")


def date_context(text, start, end):
    """True only when the month at text[start:end] is a table cell holding nothing but the month or
    a date ("May", "May 2026", "2026-05"), in a column whose header is a date word (DATE_HEADERS)."""
    ls = text.rfind("\n", 0, start) + 1
    le = text.find("\n", end)
    line = text[ls:le if le != -1 else len(text)]
    if not line.lstrip().startswith("|"):
        return False
    cells = line.strip().strip("|").split("|")
    col = line[:start - ls].count("|") - 1
    if not (0 <= col < len(cells)) or not _DATE_CELL.fullmatch(cells[col].strip()):
        return False
    # the header: the row above the first separator row of this table
    rows = text[:ls].split("\n")[:-1]
    for i in range(len(rows) - 1, 0, -1):
        if not rows[i].lstrip().startswith("|"):
            return False
        if re.fullmatch(r"\s*\|[\s:|-]+\|?\s*", rows[i]) and "-" in rows[i]:
            head = [c.strip().lower() for c in rows[i - 1].strip().strip("|").split("|")]
            return 0 <= col < len(head) and head[col] in DATE_HEADERS
    return False

# Acronyms that are also first names: their all-caps form is the acronym, never the person
# ("SAM $400M", "SELECT MAX(x)", "const MAX = 10"). The name as written still matches.
NAME_ACRONYMS = {"MAX", "MIN", "SUM", "AVG", "SAM", "TAM", "SOM", "ED", "AL"}

# Chat and transcript files: where a colleague's lower-case handle sits. The folders the skills
# write chat threads, meeting notes, call and interview transcripts to; any folder named
# transcripts; and caption files.
CHAT_DIRS = ("source/chat/", "source/meetings/", "source/calls/", "source/interviews/")
CHAT_EXT = (".vtt", ".srt")


def is_chat_file(rel):
    """rel is a POSIX path under the root."""
    rel = rel.lower()
    return (rel.startswith(CHAT_DIRS) or rel.endswith(CHAT_EXT)
            or "transcripts" in rel.split("/")[:-1] or "transcript" in rel.split("/")[:-1])


def words_pattern(text):
    """text as a regex whose word gaps match GAP."""
    return GAP.join(re.escape(w) for w in re.split(WORD_SPLIT, text.strip()) if w)


# Thai, Lao, Burmese, Khmer, kana, Chinese; Hangul, whose particles join the name
NO_SPACE_SCRIPT = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def name_pattern(name, chat=False):
    """A person term, name:<Name>. In every file:
    - the name as written, whole word: its first letter in that case, the rest in any case except
      all caps ("Max", "Mckenzie" also finds "McKenzie"); never after a dot or $
    - the all-caps form ("GRACE HOLLINS", "WILL NOT SHIP" counts too); a name that is also an
      acronym in NAME_ACRONYMS only as a label with ":" after it ("SAM:"), so "MAX(" and "SAM $4M"
      never count
    - "@max" or "@Max", and "@max.k" with one letter after the dot, never "@mark.skip" (a decorator)
    - a month name (May, June) everywhere, dates too, but a cell of a date column (date_context)
    - a name in a script with no letter case, as written, whole word (Hebrew, Arabic; Chinese anywhere)
    - a name that holds a dot or underscore (a handle such as "alex.k"), whole, in any case
    In a chat or transcript file (is_chat_file) also the lower-case handle forms: "@max.r";
    "max.r" and "max.rodriguez" (not before "("); "max_r" and "max_rodriguez"; "max-r" (one
    letter); a speaker label at a line start, after a timestamp or date if any, quoted or in
    bold ("lee:", "[09:07] lee:", "03/12/2026, 09:07 - lee:", "> lee:", "**sam**:", "_pat_:");
    a caption voice "<v sam>"; a quoted value "max".
    Never after a dot, dash, slash or $ ("Math.max", "--max-depth", "$max")."""
    low = name.lower()
    el = words_pattern(low)
    before = r"(?<![\w.@/\\$-])"
    parts = []
    first, rest = name[:1], name[1:]
    if first.isalpha() and first != first.lower():
        up = words_pattern(rest.upper())
        rest_any = words_pattern(rest)
        not_caps = rf"(?!{up}(?![\w]))" if rest else ""
        any_rest = f"(?i:{rest_any})" if rest else ""
        parts.append(rf"(?<![\w.$]){re.escape(first)}{not_caps}{any_rest}(?![\w])")
        if rest and name.upper().replace("\u00a0", " ") not in NAME_ACRONYMS:
            parts.append(rf"(?<![\w.$]){words_pattern(name.upper())}(?![\w])")
        elif rest:
            parts.append(rf"(?<![\w.$]){words_pattern(name.upper())}(?=[ \t]*:)")
    elif name != low:
        parts.append(rf"(?<![\w]){words_pattern(name)}(?![\w])")
    elif first.isalpha() and first == first.upper():
        # a script with no letter case (Hebrew, Arabic, Chinese): as written; one that puts no space
        # between words has no word edge to ask for
        edge = len(name) == 1 or not NO_SPACE_SCRIPT.search(name)
        parts.append(rf"(?<![\w.$]){words_pattern(name)}(?![\w])" if edge else words_pattern(name))
    if chat:
        parts.append(rf"(?<![\w@])@(?i:{el})(?![A-Za-z0-9])")
        parts.append(rf"{before}{el}(?=\.[a-z]+(?![\w(]))")
        parts.append(rf"{before}{el}(?=_[a-z]+(?![\w(]))")
        parts.append(rf"{before}{el}(?=-[a-z](?![\w-]))")
        parts.append(rf"^[\[\]\d/.,:\- \t>*_]*(?i:{el})(?=[*_]*[ \t]*:)")
        parts.append(rf"<v[ \t]+(?i:{el})(?=[\s>])")
        parts.append(rf"(?<=[\"'])(?i:{el})(?=[\"'])")
    else:
        parts.append(rf"(?<![\w@])@(?i:{el})(?![A-Za-z0-9])(?!\.[A-Za-z]{{2}})")
    if re.search(r"[._]", low):
        parts.append(rf"{before}(?i:{el})(?![\w])")
    return "|".join(parts)


def is_multi(term):
    """A plain or case: term of more than one word: matched on the whole text, across lines."""
    if term.startswith(("re:", "name:")):
        return False
    body = term[5:] if term.startswith("case:") else term
    return len([w for w in re.split(WORD_SPLIT, body.strip()) if w]) > 1


DOMAIN = re.compile(r"(?i)^(?:www\.)?([a-z0-9](?:[a-z0-9-]*[a-z0-9])?)(?:\.[a-z0-9-]+)*\.[a-z]{2,}$")


def domain_stem(term):
    """For a plain term that is a domain ("acme.io", "acme.co.uk"): its stem, "acme", which is the
    company's tenant in its tools' addresses (acme.slack.com, notion.so/acme/). None otherwise, and
    for a stem shorter than 3 letters."""
    if term.startswith(("re:", "case:", "name:")):
        return None
    m = DOMAIN.match(term.strip())
    if not m or "." not in term.strip():
        return None
    stem = m.group(1).lower()
    return stem if len(stem) >= 3 else None


def first_word(term):
    """The first word of a term, lower case: the quick text a whole-text term needs."""
    stem = domain_stem(term)
    if stem:
        return stem
    body = term.split(":", 1)[1] if term.startswith(("case:", "name:")) else term
    return re.split(WORD_SPLIT, body.strip())[0].lower()


def term_regex(term, chat=False):
    if term.startswith("re:"):
        return re.compile(term[3:])
    if term.startswith("name:"):
        return re.compile(name_pattern(term[5:], chat), re.M)
    stem = domain_stem(term)
    if stem:
        # the domain; its stem as a word in any case ("acme", acme.slack.com, notion.so/acme/,
        # #acme-eng, s3://acme-prod); and the stem at the start of a host or channel name with
        # more letters ("acmehq.slack.com", "#acmeteam"). A domain whose stem is a common word
        # (monday.com) flags that word too: write it as re:monday\.com to match the domain only.
        st = re.escape(stem)
        return re.compile(rf"(?<![\w]){re.escape(term.strip())}(?![\w])|(?<![^\W_]){st}(?![^\W_])"
                          rf"|(?<![\w.-]){st}[\w-]*(?=\.[a-z])|(?<=[/#@]){st}[\w-]*", re.I)
    # a term of several words: an underscore next to it is a gap too ("acme_co_2026"), and so is a
    # capital that starts the next word when it is written joined ("AcmeCoClient")
    b, a = ((r"(?<![^\W_])", r"(?:(?![^\W_])|(?-i:(?<=[a-z])(?=[A-Z][a-z])))") if is_multi(term)
            else (r"(?<![\w])", r"(?![\w])"))
    if term.startswith("case:"):
        return re.compile(rf"{b}{words_pattern(term[5:])}{a}")
    return re.compile(rf"{b}{words_pattern(term)}{a}", re.I)


def trie_pattern(words):
    """One regex alternation for many literal words, shared prefixes merged (a trie), so the engine
    branches once per character instead of trying every word at every position."""
    trie = {}
    for w in words:
        node = trie
        for ch in w:
            node = node.setdefault(ch, {})
        node[""] = {}

    def build(node):
        end = "" in node
        alts = [re.escape(ch) + build(sub) for ch, sub in sorted(node.items()) if ch != ""]
        if not alts:
            return ""
        body = alts[0] if len(alts) == 1 else "(?:" + "|".join(alts) + ")"
        if end:
            body = "(?:" + body + ")?"
        return body

    return build(trie)


try:
    import re._parser as _sre_parse     # Python 3.11 and newer
except ImportError:                     # older Python
    import sre_parse as _sre_parse


def required_literals(src):
    """For a re: term: (alternatives, fold), where any match contains at least one of the
    alternatives as plain text (lower case and folded when fold, the pattern being IGNORECASE),
    or None when no such text of 2 or more characters can be read off the pattern. Only the
    top level is read: a run of literal characters, or one literal run per branch of a top-level |."""
    try:
        parsed = _sre_parse.parse(src)
    except Exception:
        return None
    LITERAL, BRANCH = _sre_parse.LITERAL, _sre_parse.BRANCH
    fold = bool(parsed.state.flags & re.IGNORECASE)

    def longest_run(items):
        best, run = "", ""
        for op, av in items:
            if op is LITERAL:
                run += chr(av)
                best = max(best, run, key=len)
            else:
                run = ""
        return best

    items = list(parsed)
    if len(items) == 1 and items[0][0] is BRANCH:
        alts = [longest_run(list(seq)) for seq in items[0][1][1]]
    else:
        alts = [longest_run(items)]
    if any(len(x) < 2 for x in alts):
        return None
    if fold:
        if not all(x.isascii() for x in alts):
            return None
        alts = [x.lower() for x in alts]
    return tuple(dict.fromkeys(alts)), fold


# Non-ASCII letters that re.IGNORECASE matches to an ASCII letter (Kelvin sign, long s, dotted and
# dotless i): folded before a quick substring test, so the test never drops a line the regex matches.
ASCII_FOLD = str.maketrans({"\u212a": "k", "\u017f": "s", "\u0130": "i", "\u0131": "i"})


ASCII_FOLD_RX = re.compile("[" + "".join(map(chr, ASCII_FOLD)) + "]")


def fold_lower(text):
    """text.lower() after ASCII_FOLD; the translate (slow on long text) only when it changes something."""
    return (text.translate(ASCII_FOLD) if not text.isascii() and ASCII_FOLD_RX.search(text) else text).lower()


def _has(need, text, folded):
    """need is None (always run the regex) or (alternatives, fold): is any alternative in the text?"""
    if need is None:
        return True
    subs, fold = need
    hay = folded() if fold else text
    return any(x in hay for x in subs)


# A path in text: a markdown link target, or a token with a "/" that ends in a file extension.
PATH_TOKEN = re.compile(r"\]\(([^)\s]+)\)|(?<![\w/])((?:[\w.~@-]+/)+[\w.~@-]+\.[A-Za-z0-9]{1,6})(?![\w/])")


ANGLE_TOKEN = re.compile(r"<([^<>\n]+\.[A-Za-z0-9]{1,6})>")
SLUG_TOKEN = re.compile(r"[\w./~-]*[-_][\w./~-]*")
SLUG_HINT = re.compile(r"(?i)\d{4}-\d\d-\d\d|(?<![a-z0-9])(?:1on1|1-1|prep|sync|with)(?![a-z0-9])")


def lookalike_forms(term):
    """The spellings a term with Cyrillic or Greek letters has in a text normal_text read: its look-alike
    letters are Latin there. Which letters fold depends on their case, so the term as written, lower, upper
    and title case are each folded. [] for any other term."""
    if not LOOKALIKE_RX.search(term):
        if term.isascii() or term.startswith("re:") or not LOOKALIKE_RX.search(term.upper() + term.lower()):
            return []
    if term.startswith("re:"):       # a range (а-я) keeps its ends
        return [re.sub(r"(?<!-)" + LOOKALIKE_RX.pattern + r"(?!-)", lambda m: m.group(0).translate(LOOKALIKE), term)]
    m = re.match(r"(?:name|case):", term)
    pre = m.group(0) if m else ""
    body = term[len(pre):]
    forms = [body] if pre == "case:" else [body, body.lower(), body.upper(), body.title()]
    return [f for f in dict.fromkeys(pre + b.translate(LOOKALIKE) for b in forms) if f != term]


class TermMatcher:
    """Every term checked fast, with the single-term regexes' result. Literal terms run as two
    combined regexes (shared prefixes merged); a re: term runs only where its required text is
    present. maybe(text): a quick test of a whole file (never misses a line hit). file_hits(lines):
    for each line number, the terms whose own regex matches that line, as a line-by-line loop finds them."""

    def __init__(self, terms, chat=False):
        # a Cyrillic or Greek term is looked for in its folded spellings too; a hit names the term itself
        self.alias = {}
        for t in terms:
            for form in lookalike_forms(t):
                if form not in terms:
                    self.alias.setdefault(form, t)
        terms = [*terms, *self.alias]
        self.pats = [(t, term_regex(t, chat)) for t in terms]
        # Matched on the whole text, each hit mapped to the line it starts on: a name: term, and a
        # plain or case: term of several words, which can wrap over a line break.
        self.whole = [(k, ((first_word(t),), True), rx)
                      for k, (t, rx) in enumerate(self.pats)
                      if t.startswith("name:") or is_multi(t) or domain_stem(t)]
        self.whole_k = {k for k, _, _ in self.whole}
        self.month_k = {k for k, (t, _) in enumerate(self.pats)
                        if t.startswith("name:") and t[5:].strip().lower() in MONTHS}
        # name: terms in a path written in the text (a link target, "- Source: source/x.md"): the
        # path rule, so "prep-will-hart.md" in a link counts as it does as a file name
        names = [t for t, _ in self.pats if t.startswith("name:")]
        self.path_rxs = path_regexes(names)
        self.path_k = {t: k for k, (t, _) in enumerate(self.pats)}
        # all of them as one regex: a path token, and a whole text, with no match holds no path hit
        # (a token's edges are non-word characters in the text too, so a token match is a text match)
        # (every name's path regex is "(?i)..."; the flag goes on the whole)
        self.path_any = re.compile("|".join(f"(?:{rx.pattern.removeprefix('(?i)')})" for _, rx in self.path_rxs),
                                   re.I) if self.path_rxs else None
        # and before it, each name's first word as plain text (lower case, folded): far faster than
        # the regex on a long text, and a text without any of them holds no name at all
        self.path_words = tuple(dict.fromkeys(first_word(t) for t in names if first_word(t)))
        plain = [t for t in terms if not t.startswith(("re:", "case:", "name:")) and not is_multi(t)
                 and not domain_stem(t)]
        case = [t[5:] for t in terms if t.startswith("case:") and not is_multi(t)]
        self.literal = []    # combined literal terms: their matches never cross a line
        if plain:
            self.literal.append(re.compile(rf"(?<![\w])(?:{trie_pattern(plain)})(?![\w])", re.I))
        if case:
            self.literal.append(re.compile(rf"(?<![\w])(?:{trie_pattern(case)})(?![\w])"))
        # re: terms: (required text, whole-text regex, line regex). MULTILINE on the whole text, so
        # ^ and $ hold at each line; a hit there is checked line by line with the term's own regex.
        self.raw = []
        for t in terms:
            if t.startswith("re:"):
                one = term_regex(t)
                try:
                    whole = re.compile(t[3:], re.M)
                except re.error:
                    whole = one
                self.raw.append((required_literals(t[3:]), whole, one))
        # The quick text each term needs in a line before its own regex runs (None: always run it).
        self.need = []
        for t, _ in self.pats:
            if t.startswith("re:"):
                self.need.append(required_literals(t[3:]))
            elif t.startswith("case:"):
                self.need.append(((t[5:],), False))
            elif t.startswith("name:"):
                self.need.append(((t[5:].lower(),), True) if t[5:].isascii() else None)
            elif t.isascii():
                self.need.append(((t.lower(),), True))
            else:
                self.need.append(None)
        # The same, flat, for the line loop: (term index, text) per needed text, folded or as is,
        # and the indexes that always run.
        self.fold_need, self.case_need, self.always = [], [], []
        for k, need in enumerate(self.need):
            if need is None:
                self.always.append(k)
                continue
            subs, fold = need
            for x in subs:
                (self.fold_need if fold else self.case_need).append((k, x))

    @staticmethod
    def _fold(line):
        return fold_lower(line)

    def line_terms(self, line):
        """The terms whose own regex matches this line, in term order."""
        low = self._fold(line)
        cands = set(self.always)
        cands.update(k for k, x in self.fold_need if x in low)
        cands.update(k for k, x in self.case_need if x in line)
        cands -= self.whole_k     # found on the whole text (file_hits), never twice
        pats = self.pats
        return [pats[k][0] for k in sorted(cands) if pats[k][1].search(line)]

    @staticmethod
    def _folder(text):
        cache = []

        def folded():
            if not cache:
                cache.append(fold_lower(text))
            return cache[0]
        return folded

    def maybe(self, text):
        """False only when file_hits finds nothing: every rule file_hits runs is tried here, the
        path tokens too (a test checks this on every probe line)."""
        if any(rx.search(text) for rx in self.literal):
            return True
        if any(True for _ in self.path_hits(text)):
            return True
        folded = self._folder(text)
        return (any(_has(need, text, folded) and rx.search(text) for _, need, rx in self.whole)
                or any(_has(need, text, folded) and w.search(text) for need, w, _ in self.raw))

    def path_hits(self, whole):
        """(position, term index) for each name: term in a path written in the text: a link target
        with or without a "/" ("[notes](2026-11-03-1on1-may.md)"), a token with a "/" that ends in a
        file extension, a <...> target, and any slug (a word joined by "-" or "_") that holds a date or
        a 1on1, 1-1, prep, sync or with part, wherever it stands: a reference link, an href, a bare
        file name, a table cell, backticks, a [[wiki]] link, a folder path ("2026-09-08-1on1-jun")."""
        if not self.path_rxs:
            return
        low = fold_lower(whole)
        if not any(w in low for w in self.path_words) or not self.path_any.search(whole):
            return
        toks = []
        if "/" in whole or "](" in whole:
            toks += [(m.start(), m.group(1) or m.group(2)) for m in PATH_TOKEN.finditer(whole)]
        if "<" in whole:
            toks += [(m.start(), m.group(1)) for m in ANGLE_TOKEN.finditer(whole)]
        if SLUG_HINT.search(whole):
            toks += [(m.start(), m.group(0)) for m in SLUG_TOKEN.finditer(whole) if SLUG_HINT.search(m.group(0))]
        for at, tok in toks:
            if not self.path_any.search(tok):
                continue
            for t in path_terms(tok, tok, self.path_rxs):
                yield at, self.path_k[t]

    def file_hits(self, lines, whole=None):
        """{line number: [terms]} for the lines of one file; whole is "\n".join(lines) when at hand."""
        if whole is None:
            whole = "\n".join(lines)
        starts, pos = [], 0
        for line in lines:
            starts.append(pos)
            pos += len(line) + 1
        hit_lines = set()
        for rx in self.literal:
            for m in rx.finditer(whole):
                hit_lines.add(bisect.bisect_right(starts, m.start()) - 1)
        wfold = self._folder(whole)   # same length as whole: ASCII_FOLD takes out the one letter
        for need, w, rx in self.raw:  # whose lower case is longer (dotted capital I)
            if not (_has(need, whole, wfold) and w.search(whole)):
                continue
            if need is None:
                cand = range(len(lines))
            else:
                subs, fold = need
                hay = wfold() if fold else whole
                cand = set()
                for x in subs:
                    at = hay.find(x)
                    while at != -1:
                        cand.add(bisect.bisect_right(starts, at) - 1)
                        at = hay.find(x, at + 1)
            hit_lines.update(i for i in cand if rx.search(lines[i]))
        whole_hits = {}
        for k, need, rx in self.whole:
            if not _has(need, whole, wfold):
                continue
            for m in rx.finditer(whole):
                if k in self.month_k and date_context(whole, m.start(), m.end()):
                    continue
                i = bisect.bisect_right(starts, m.start()) - 1
                whole_hits.setdefault(i, set()).add(k)
        for at, k in self.path_hits(whole):
            whole_hits.setdefault(bisect.bisect_right(starts, at) - 1, set()).add(k)
        found = {}
        for i in sorted(hit_lines | set(whole_hits)):
            terms = self.line_terms(lines[i]) if i in hit_lines else []
            extra = whole_hits.get(i, set())
            if extra:
                order = {t: k for k, (t, _) in enumerate(self.pats)}
                terms = sorted(set(terms) | {self.pats[k][0] for k in extra}, key=lambda t: order[t])
            if terms:
                found[i + 1] = list(dict.fromkeys(self.alias.get(t, t) for t in terms)) if self.alias else terms
        return found


# The owner's content folders: verbatim sources, archive, knowledge, drafts, notes, self. The daily run
# only warns on hits there, so it counts them and moves on; --share scans every file in them.
CONTENT_DIRS = ("source", "archive", "knowledge", "drafts", "notes", "self")
LARGE_BYTES = 5 * 1024 * 1024   # daily run: a text file this big is counted, not read (--share reads it)
HOME_PRE = re.compile(r"(?i)users|home")


def decode_text(data):
    """The text of a file's bytes, or None for a binary file. UTF-16 with its byte order mark (a
    Windows "Unicode text" export); else a NUL byte means binary; else UTF-8, and any other file is
    text in a legacy code page (an Excel CSV), read as cp1252 so every name in it still matches."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            return None
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


U_ESC = re.compile(r"\\u([0-9a-fA-F]{4})")
NO_UNESCAPE = {0x85, 0x2028, 0x2029}   # line breaks to splitlines: an escape must never add a line


def _unescape(m):
    c = int(m.group(1), 16)
    if c < 0x20 or 0xD800 <= c <= 0xDFFF or c in NO_UNESCAPE:
        return m.group(0)
    return chr(c)


# Cyrillic and Greek letters that look like Latin ones: read as the Latin letter, so "M\u0430x"
# (a Cyrillic a) is Max.
LOOKALIKE = str.maketrans(
    "\u0430\u0435\u043e\u0440\u0441\u0443\u0445\u0456\u0458\u0455\u0410\u0412\u0415\u041a\u041c\u041d"
    "\u041e\u0420\u0421\u0422\u0425\u03bf\u03b1\u039f\u0391\u0392\u0395\u0396\u0397\u0399\u039a"
    "\u039c\u039d\u03a1\u03a4\u03a5\u03a7",
    "aeopcyxijsABEKMHOPCTXoaOABEZHIKMNPTYX")
LOOKALIKE_RX = re.compile("[" + "".join(map(chr, LOOKALIKE)) + "]")   # any of them: only then translate


def normal_text(text):
    """Text as the scan reads it: a JSON "\u00e9" escape as its letter; compatibility forms folded
    (NFKC: full-width letters, ligatures) and accents composed, so "Rene\u0301e" is "Renée"; and
    Cyrillic or Greek look-alike letters as Latin (LOOKALIKE). The line count never changes."""
    if "\\u" in text:
        text = U_ESC.sub(_unescape, text)
    if not text.isascii():
        text = unicodedata.normalize("NFKC", text)
        if LOOKALIKE_RX.search(text):
            text = text.translate(LOOKALIKE)
    return text


def read_text_file(f):
    """The file's text, or None when it is binary (see decode_text) or cannot be read."""
    try:
        data = f.read_bytes()
    except OSError:
        return None
    text = decode_text(data)
    return None if text is None else normal_text(text)


def unread_kind(f):
    """None for a file the leak scan reads; "binary" for a media or compiled file, never a place a
    name is typed; "opaque" for a format that holds text the scan cannot read (office, PDF, archive)."""
    ext = f.suffix.lower()
    if ext in BINARY_EXT:
        return "binary"
    if ext in OPAQUE_EXT:
        return "opaque"
    return None


def progress(i, total, every=2000):
    if total >= every and (i % every == 0 or i == total):
        sys.stderr.write(f"  leaks: {i:,}/{total:,} files\n")
        sys.stderr.flush()


def scan_text(text, matcher):
    """[(line number, kind, term)] for one file's text: kind is "term", "email" or "home-folder path"
    (term is None for those two). An email or home path that EMAIL_OK or HOME_OK allows is no hit."""
    lines = text.splitlines()
    whole = "\n".join(lines)
    any_term = matcher.maybe(whole)
    any_email = "@" in whole and EMAIL_RE.search(whole) is not None
    any_home = HOME_PRE.search(whole) is not None and HOME_RE.search(whole) is not None
    if not (any_term or any_email or any_home):
        return []
    term_hits = matcher.file_hits(lines, whole) if any_term else {}
    found = []
    for n, line in enumerate(lines, 1):
        for t in term_hits.get(n, ()):
            found.append((n, "term", t))
        if any_email and "@" in line:
            for m in EMAIL_RE.finditer(line):
                if not EMAIL_OK.search(m.group(0)):
                    found.append((n, "email", None))
        if any_home:
            for m in HOME_RE.finditer(line):
                if not HOME_OK.search(m.group(0)):
                    found.append((n, "home-folder path", None))
    return found


_WORKER = {}


def _scan_init(terms):
    _WORKER["m"] = TermMatcher(terms)
    _WORKER["chat"] = TermMatcher(terms, chat=True)


def _scan_one(item):
    """scan_text of one file, or None when the file is binary and was not read. item is a path,
    or (path, chat) where chat says the file is a chat or transcript file (is_chat_file)."""
    path, chat = item if isinstance(item, tuple) else (item, False)
    text = read_text_file(pathlib.Path(path))
    return None if text is None else scan_text(text, _WORKER["chat" if chat else "m"])


POOL_MIN = 2000   # files: a scan this big runs in worker processes


def scan_jobs():
    """Worker processes for a big scan: PM_BRAIN_LEAK_JOBS, else a quarter of the CPUs, at most 4,
    so the scan keeps the machine well under full load."""
    try:
        return max(1, int(os.environ["PM_BRAIN_LEAK_JOBS"]))
    except (KeyError, ValueError):
        return max(1, min(4, (os.cpu_count() or 4) // 4))


def scan_files(files, terms, show=False):
    """scan_text for each file, in order; each file is read once. A big scan runs in a process
    pool; show prints progress to stderr."""
    jobs = scan_jobs()
    if len(files) < POOL_MIN or jobs == 1:
        _scan_init(terms)
        res = []
        for i, f in enumerate(files, 1):
            if show:
                progress(i, len(files))
            res.append(_scan_one(f))
        return res
    import concurrent.futures as cf
    res = []
    with cf.ProcessPoolExecutor(jobs, initializer=_scan_init, initargs=(terms,)) as pool:
        items = [(str(f[0]), f[1]) if isinstance(f, tuple) else str(f) for f in files]
        for i, r in enumerate(pool.map(_scan_one, items, chunksize=64), 1):
            if show:
                progress(i, len(files))
            res.append(r)
    return res


SHARE = False  # --share: every hit fails, before a copy leaves the machine
OWNED = False  # --owned: every file is the owner's own (a brain, not the engine)
ENGINE = False  # --engine: the root is the engine, and every file outside archive/ is engine text
TERMS = []      # --terms FILE (repeatable): more term files, read after the root's own
ALLOW = []      # --allow FILE (repeatable, with --share): more accept lists, as local/leak-ok.txt
ALSO = []       # --also TERM (repeatable, with --share): more terms, as a term file line
HITS_FILE = None  # --hits-file FILE (with --share): where the accept lines go (default local/leak-hits.txt)
ENGINE_OWNED = False  # --engine-owned: with --engine, scan only the manifest's engine-owned files


def is_owner_file(rel):
    """rel is a POSIX path under the root. True for the owner's own folders and files."""
    parts = rel.split("/")
    if parts[-1] in ENGINE_NAMES:
        return False
    return (parts[0] in OWNER_DIRS or (len(parts) == 1 and parts[0] in OWNER_FILES)
            or parts[-1] in OWNER_NAMES)


def owner_name_words(root):
    """The owner's name and each word of it, lower case, from PERSONAL.md § Owner."""
    f = root / "personal" / "PERSONAL.md"
    if not f.is_file():
        f = root / "person" / "PERSONAL.md"
    if not f.is_file():
        return set()
    m = re.search(r"^\s*-\s*Name:[ \t]*(.*)$", f.read_text(encoding="utf-8-sig"), re.M)
    name = (m.group(1) if m else "").strip().strip("`").strip()
    if not name or "<" in name or name.lower() == "none":
        return set()
    return {name.lower()} | {w.lower() for w in name.split() if len(w) > 1}


def engine_term_files(root):
    """--engine: the term files that hold the owner's names without shipping them in the engine:
    --terms files, local/leak-terms.txt, and the brain PM_BRAIN names (skipped when it is the root)."""
    files = [pathlib.Path(t).resolve() for t in TERMS]
    local = root / LOCAL_TERMS
    # In a set-up brain local/leak-terms.txt is the owner's own list (moved out of company/ before
    # a share): the leaks step reads it, and the engine files that ship with pmind hold made-up names
    if local.is_file() and not set_up_brain(root):
        files.append(local.resolve())
    brain = os.environ.get("PM_BRAIN", "").strip()
    if brain and pathlib.Path(brain).is_dir() and pathlib.Path(brain).resolve() != root.resolve():
        files += brain_term_files(brain)
    return [f for f in dict.fromkeys(files) if f.is_file()]


CREDIT_JSON = re.compile(r'"(author|owner)"\s*:\s*\{\s*"name"\s*:')
CREDIT_NAME = re.compile(r'^\s*"name"\s*:\s*"[^"]*"\s*,?\s*$')


def credit_lines(rel, lines):
    """--engine: line numbers that only credit the author: the Copyright line of LICENSE,
    and the author or owner name in a .claude-plugin/ manifest. The owner's name may sit there."""
    name = rel.rsplit("/", 1)[-1]
    if name.upper().startswith("LICENSE"):
        return {n for n, l in enumerate(lines, 1) if l.strip().lower().startswith("copyright")}
    if "/.claude-plugin/" not in "/" + rel or not name.endswith(".json"):
        return set()
    out_, prev = set(), ""
    for n, l in enumerate(lines, 1):
        if CREDIT_JSON.search(l) or (CREDIT_NAME.match(l) and re.search(r'"(author|owner)"\s*:\s*\{\s*$', prev)):
            out_.add(n)
        if l.strip():
            prev = l
    return out_


def is_engine_copy(root):
    """False for a brain with no engine copy: it has company/COMPANY.md but neither core/mods/ nor the
    plugin marketplace, which only the engine ships. Any other folder (a part of the engine, such
    as core/scripts/) is scanned."""
    if not (root / "company" / "COMPANY.md").is_file():
        return True
    return (root / "core" / "mods").is_dir() or (root / ".claude-plugin" / "marketplace.json").is_file()


def owner_owned_test(root):
    """--engine-owned: a function rel -> True for a file the brain's owner owns, from the root's
    core/installer/manifest.json (core/scripts/install.py's is_owner_owned), else from OWNER_DIRS."""
    manifest = root / "core" / "installer" / "manifest.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return is_owner_file
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import install  # noqa: E402  (core/scripts/install.py: the manifest's own matcher)
    return lambda rel: install.is_owner_owned(rel, data)


def check_engine_leaks(root):
    """--engine: no owner term in any engine file. Every hit outside archive/ fails, --share or not.
    Terms only: the daily leaks step already checks emails and home paths."""
    root = root.resolve()
    if not is_engine_copy(root):
        out("not an engine copy")
        return SKIP
    files = engine_term_files(root)
    if not files:
        if set_up_brain(root):
            out("only for work on pmind itself; nothing to do in your brain")
        else:
            out(f"no owner term list: pass --brain, set PM_BRAIN to your brain, or fill {LOCAL_TERMS}; skipped")
        return SKIP
    terms = []
    for f in files:
        read_terms(f, terms)
    # the engine's own blank template too, in case it holds a line
    for f in (root / "company" / "leak-terms.txt", root / "person" / "leak-terms.txt",
              root / "personal" / "leak-terms.txt"):
        if f.is_file():
            read_terms(f, terms)
    if not terms:
        out(f"no owner term in {', '.join(str(f) for f in files)}: nothing to look for; skipped")
        return SKIP
    matchers = {False: TermMatcher(terms), True: TermMatcher(terms, chat=True)}
    skip = {root / "company" / "leak-terms.txt", root / "person" / "leak-terms.txt",
            root / "personal" / "leak-terms.txt", root / "core" / "installer" / "answers.example.json"} | set(files)
    hits, soft = [], []
    all_files = repo_files(root)
    owned = 0
    # A clone that setup filled is a brain, not the engine: its owner-owned files hold the owner's
    # own name by design, so scan only the engine-owned files, as selftest --brain does.
    engine_owned = ENGINE_OWNED or set_up_brain(root)
    if engine_owned:
        is_owner = owner_owned_test(root)
        kept = [f for f in all_files if not is_owner(f.resolve().relative_to(root).as_posix())]
        owned = len(all_files) - len(kept)
        all_files = kept
    for i, f in enumerate(all_files, 1):
        progress(i, len(all_files))
        f = f.resolve()
        if f in skip or unread_kind(f):
            continue
        text = read_text_file(f)
        if text is None:
            continue
        lines = text.splitlines()
        rel = f.relative_to(root).as_posix()
        matcher = matchers[is_chat_file(rel)]
        if not matcher.maybe("\n".join(lines)):
            continue
        archived = rel.split("/")[0] == "archive"
        credits = credit_lines(rel, lines)
        for n, found in matcher.file_hits(lines).items():
            if n in credits:
                continue
            for t in found:
                (soft if archived else hits).append(f"{rel}:{n}: term '{t}'")
    for h in hits[:1000]:
        out("  " + h)
    if len(hits) > 1000:
        out(f"  ... {len(hits) - 1000} more")
    if soft:
        out(f"  warn: {len(soft)} hits under archive/ (not shipped)")
    names = ", ".join(str(f) for f in files)
    if engine_owned:
        out(f"  not scanned: {owned:,} owner-owned files (core/installer/manifest.json)")
    out(f"engine: {len(terms)} owner terms from {len(files)} files, {len(hits)} hits in engine files"
        + (f" ({names})" if not hits else ""))
    if hits:
        return FAIL
    return WARN if soft else PASS


UPSTREAM_REFS = ("upstream/main", "upstream/HEAD", "upstream/master")   # as core/scripts/startup.py reads them


def upstream_ref(root):
    """The commit of the `upstream` remote (the public pmind the Quickstart clones from), or None.
    Only `upstream`: origin may be the owner's own remote, which holds their names."""
    for ref in UPSTREAM_REFS:
        try:
            r = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", ref + "^{commit}"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
        except OSError:
            return None
        if r.returncode == 0 and r.stdout.strip():
            return ref
    return None


def _git_out(root, *args):
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def upstream_revs(root, ref):
    """The upstream commits whose lines are pmind's own text: the tip of ref, and the merge base of
    HEAD with it, the version this brain is on. Startup fetches upstream each session, so between
    that fetch and the owner's merge the tip can edit a line the brain still holds as shipped.
    [(label, commit)], the merge base left out when it is the tip itself."""
    tip = _git_out(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    if not tip:
        return []
    revs = [(ref, tip)]
    base = _git_out(root, "merge-base", "HEAD", tip)
    if base and base != tip:
        revs.append((f"merge-base {base[:7]}", base))
    return revs


def upstream_url(root):
    return _git_out(root, "remote", "get-url", "upstream") or "?"


UPSTREAM_ADD = "git remote add upstream https://github.com/guy-product/pmind"


def upstream_lines(root, ref, rels):
    """{rel: set of lines} of each file as the upstream commit ref holds it, at rel or under
    UPSTREAM_DIR (no entry when it has neither). A line pmind ships verbatim is not the owner's writing, so a hit on it is no leak:
    "Math.max" in core/mods/, or "Sam" in a sample, matches a colleague named Max or Sam."""
    rels = list(rels)
    if not rels:
        return {}
    asked = [(r, at) for r in rels for at in (r, UPSTREAM_DIR + r)]
    try:
        p = subprocess.run(["git", "-C", str(root), "cat-file", "--batch"],
                           input="".join(f"{ref}:{at}\n" for _, at in asked).encode("utf-8"),
                           capture_output=True)
    except OSError:
        return {}
    data, pos, found = p.stdout, 0, {}
    for r, _ in asked:
        end = data.find(b"\n", pos)
        if end == -1:
            break
        head = data[pos:end]
        pos = end + 1
        if head.endswith(b" missing"):   # "<ref>:<path> missing"; the path may hold spaces
            continue
        size = int(head.split()[2])
        blob = data[pos:pos + size]
        pos += size + 1               # the blob, then a newline
        try:
            found.setdefault(r, set()).update(normal_text(blob.decode("utf-8")).splitlines())
        except UnicodeDecodeError:
            continue
    return found


def _commit_of(root, *what):
    """The oldest commit that git log finds for what, short, or "?"; a version only a stash holds
    is named by its stash entry ("stash@{0}")."""
    got = _git_out(root, "log", "--reverse", "--format=%h", *what)
    if got:
        return got.split("\n", 1)[0]
    sha = next((w.split("=", 1)[1] for w in what if w.startswith("--find-object=")), "")
    stash = _git_out(root, "log", "-g", "--format=%gd %H", "refs/stash") or (
        "refs/stash " + _git_out(root, "rev-parse", "--verify", "--quiet", "refs/stash"))
    for line in stash.splitlines():
        name, _, top = line.partition(" ")
        for rev in (top, top + "^2", top + "^3"):
            if sha and sha in _git_out(root, "ls-tree", "-r", rev):
                return name
    return "?"


def history_scan(root, revs, terms, current, rxs, up, allow, records=None):
    """--share: what a git copy carries beyond the working tree. Every file version and path in the
    commits reachable from any ref (branches, tags, stash, other remotes) that the upstream pmind
    does not hold (rev-list --objects --all --not upstream), their messages and their author and
    committer names and emails, through the same matcher; a line upstream ships in the same file is
    not counted, nor a version the working-tree scan already read.
    Returns ([hit lines naming the commit and file], {commits with a hit}, accepted count,
    [paths of versions not read: office, PDF, archive, over 50 MB])."""
    if not _git_out(root, "rev-parse", "--verify", "--quiet", "HEAD"):
        return [], set(), 0, []
    nots = ["--not", *[rev for _, rev in revs]] if revs else []
    git = ["git", "-C", str(root)]
    try:
        listed = subprocess.run(git + ["rev-list", "--objects", "--all", *nots], capture_output=True,
                                check=True).stdout
        typed = subprocess.run(git + ["cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize) %(rest)"],
                               input=listed, capture_output=True, check=True).stdout.decode("utf-8", "replace")
        index = subprocess.run(git + ["ls-files", "-s", "-z"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        changed = set(_git_out(root, "diff", "--name-only", "-z").split("\0"))
    except (OSError, subprocess.CalledProcessError):
        return [], set(), 0, []
    in_index = {}
    for entry in index.split("\0"):
        if "\t" in entry:
            meta, path = entry.split("\t", 1)
            in_index[path] = meta.split()[1]
    blobs, not_read = [], []
    for line in typed.splitlines():
        parts = line.split(" ", 3)
        if len(parts) < 4 or not parts[3]:
            continue
        sha, kind, size, path = parts[0], parts[1], int(parts[2]), parts[3]
        if kind != "blob" or (in_index.get(path) == sha and path not in changed):
            continue
        what = unread_kind(pathlib.PurePosixPath(path))
        if what == "binary":
            continue
        if what or size > 50 * 1024 * 1024:
            not_read.append(path)
            continue
        blobs.append((sha, path))
    matchers = {False: TermMatcher(terms), True: TermMatcher(terms, chat=True)}
    found = []   # (sha, path, [(n, kind, term)], lines)
    for i in range(0, len(blobs), 500):
        part = blobs[i:i + 500]
        try:
            data = subprocess.run(git + ["cat-file", "--batch"], input="".join(f"{sha}\n" for sha, _ in part).encode(),
                                  capture_output=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            break
        pos = 0
        for sha, path in part:
            end = data.find(b"\n", pos)
            head = data[pos:end].split()
            pos = end + 1
            if len(head) != 3:
                continue
            size = int(head[2])
            blob = data[pos:pos + size]
            pos += size + 1
            text = decode_text(blob)
            if text is None:
                continue
            text = normal_text(text)
            got = scan_text(text, matchers[is_chat_file(path)])
            if got:
                found.append((sha, path, got, text.splitlines()))
    shipped = {}
    for _, rev in revs:
        for rel, lines in upstream_lines(root, rev, {p for _, p, _, _ in found}).items():
            shipped.setdefault(rel, set()).update(lines)
    hits, commits, ok = [], set(), 0
    # the oldest commit that brings each blob, from one git log for all of them (git log
    # --find-object once per blob took 40 ms each); a blob it misses (a stash) is found one by one
    introduced = {}
    if len(found) > 1:
        want = {sha for sha, _, _, _ in found}
        log = _git_out(root, "log", "--all", "--reverse", "--no-renames", "--raw", "--no-abbrev", "--format=%x01%h", *nots)
        c = "?"
        for line in log.splitlines():
            if line.startswith("\x01"):
                c = line[1:].strip()
            elif line.startswith(":"):
                fields = line.split("\t", 1)[0].split()
                if len(fields) >= 4 and fields[3] in want:
                    introduced.setdefault(fields[3], c)
        full = sorted(set(introduced.values()) - {"?"})   # --no-abbrev wrote them whole: as %h would
        short = {}
        for i in range(0, len(full), 400):
            for line in _git_out(root, "log", "--no-walk=unsorted", "--format=%H %h", *full[i:i + 400]).splitlines():
                h, _, abbrev = line.partition(" ")
                short[h] = abbrev
        introduced = {k: short.get(v) for k, v in introduced.items()}
    records = [] if records is None else records   # the accept line of each hit, for local/leak-hits.txt
    for sha, path, got, lines in found:
        kept = []
        for n, kind, t in got:
            line = lines[n - 1] if n <= len(lines) else ""
            if line in shipped.get(path, ()):
                continue
            if allow.ok(path, kind, t, line):
                ok += 1
                continue
            kept.append((n, kind, t, line))
        if not kept:
            continue
        c = introduced.get(sha) or _commit_of(root, f"--find-object={sha}", "--all")
        commits.add(c)
        for n, kind, t, line in kept:
            hits.append(f"history {c} {path}:{n}: " + (f"term '{t}'" if kind == "term" else kind))
            records.append(accept_line(path, kind, t, line))
    # every path any of those commits added, changed or removed, oldest commit first
    up_files, up_dirs = up
    try:
        named = subprocess.run(git + ["log", "--reverse", "--no-renames", "--name-only", "-z", "--format=%x01%h",
                                      "--all", *nots], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.CalledProcessError):
        named = ""
    seen = set()
    for entry in named.split("\x01")[1:]:
        c, _, paths = entry.partition("\0")   # -z ends the commit line with a NUL too
        c = c.strip()
        for path in paths.split("\0"):
            path = path.strip("\n")
            if not path or path in current or path in seen:
                continue
            seen.add(path)
            own = own_part(path, up_files, up_dirs)
            for t in path_terms(path, own, rxs):
                if allow.ok(path, "term", t, FILE_NAME):
                    ok += 1
                    continue
                commits.add(c)
                hits.append(f"history {c} {path}: file name: term '{t}'")
                records.append(accept_line(path, "term", t, FILE_NAME))
    # messages, and who made each commit: a push carries the author and committer of every commit
    try:
        log = subprocess.run(git + ["log", "--format=%h%x00%an <%ae>%n%cn <%ce>%x00%B%x01", "--all", *nots],
                             capture_output=True, check=True).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.CalledProcessError):
        log = ""
    for entry in log.split("\x01"):
        if entry.count("\x00") < 2:
            continue
        c, who, msg = entry.strip("\n").split("\x00", 2)
        if set(who.split("\n")) == {COPY_IDENTITY}:
            who = ""                       # share_copy.py's own commit
            if msg.strip() == COPY_MESSAGE:
                msg = ""
        for label, text in (("author and committer", who), ("commit message", msg)):
            text = normal_text(text)
            lines = text.splitlines()
            for n, kind, t in scan_text(text, matchers[False]):
                line = lines[n - 1] if n <= len(lines) else ""
                if allow.ok(label, kind, t, line):
                    ok += 1
                    continue
                commits.add(c)
                hits.append(f"history {c} {label}:{n}: " + (f"term '{t}'" if kind == "term" else kind))
                records.append(accept_line(label, kind, t, line))
    # ref names (branches, tags, notes, stash: a push or clone carries them) and each tag's message
    # and tagger; refs pmind ships (upstream's, or a tag on a pmind commit) are pmind's own
    try:
        refs = subprocess.run(git + ["for-each-ref", "--format=%(refname)%00%(objecttype)%00%(*objectname)%00"
                                     "%(taggername) %(taggeremail)%00%(contents)%01"],
                              capture_output=True, check=True).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.CalledProcessError):
        refs = ""
    for entry in refs.split("\x01"):
        fields = entry.strip("\n").split("\x00", 4)
        if len(fields) < 5 or fields[0].startswith("refs/remotes/upstream/"):
            continue
        name, kind, peeled, who, msg = fields
        if kind == "tag" and peeled and any(
                subprocess.run(git + ["merge-base", "--is-ancestor", peeled, rev], capture_output=True).returncode == 0
                for _, rev in revs):
            continue
        short = name.split("/", 2)[-1] if name.count("/") >= 2 else name
        for t, rx in rxs:      # a branch named for a person ("robin/pilot") counts, any case
            if rx.search(short) and not allow.ok(name, "term", t, "(ref name)"):
                hits.append(f"ref {name}: name: term '{t}'")
                records.append(accept_line(name, "term", t, "(ref name)"))
        if kind != "tag":
            continue
        for label, text in (("tagger", who), ("tag message", msg)):
            text = normal_text(text)
            lines = text.splitlines()
            for n, hk, t in scan_text(text, matchers[False]):
                line = lines[n - 1] if n <= len(lines) else ""
                if allow.ok(f"{name} {label}", hk, t, line):
                    ok += 1
                    continue
                hits.append(f"ref {name} {label}:{n}: " + (f"term '{t}'" if hk == "term" else hk))
                records.append(accept_line(f"{name} {label}", hk, t, line))
    return hits, commits, ok, sorted(set(not_read))


# Lines core/scripts/share_copy.py writes in a copy's .git: pmind's own, never the owner's.
COPY_GIT_LINES = {"[core]", '[remote "upstream"]', "url = https://github.com/guy-product/pmind",
                  "fetch = +refs/heads/*:refs/remotes/upstream/*", "ref: refs/heads/main"}
COPY_CORE_KEY = re.compile(r"^(?:repositoryformatversion|filemode|bare|logallrefupdates|symlinks|ignorecase"
                           r"|precomposeunicode)[ \t]*=[ \t]*(?:true|false|\d+)$", re.I)
COPY_IDENTITY = "pmind brain <brain@example.com>"
COPY_MESSAGE = "Shared copy of a pmind brain: one commit, no history"


def git_dir_hits(root, terms, allow=None):
    """--share: every file in .git but the object store (config, HEAD, refs, packed-refs, reflogs,
    FETCH_HEAD, hooks, description, info/), read as text: a zipped copy carries all of them. The
    objects are what history_scan reads."""
    gd = root / ".git"
    if not gd.is_dir():
        return []
    m = TermMatcher(terms)
    hits = []
    for f in sorted(gd.rglob("*")):
        rel = f.relative_to(root).as_posix()
        if not f.is_file() or rel.startswith(".git/objects/"):
            continue
        text = read_text_file(f)
        if text is None:
            continue
        lines = text.splitlines()
        for n, kind, t in scan_text(text, m):
            line = lines[n - 1].strip() if n <= len(lines) else ""
            if line in COPY_GIT_LINES or COPY_CORE_KEY.match(line):
                continue
            if allow and allow.ok(rel, kind, t, line):
                continue
            hits.append((f"{rel}:{n}: " + (f"term '{t}'" if kind == "term" else kind), accept_line(rel, kind, t, line)))
    return hits


ENCODED_MAIL = re.compile(r"(?im)^content-transfer-encoding:[ \t]*(?:base64|quoted-printable)")


def set_up_brain(root):
    """True when personal/PERSONAL.md has its owner Name filled: setup ran, so this root is a brain."""
    f = root / "personal" / "PERSONAL.md"
    if not f.is_file():
        return False
    m = re.search(r"^\s*-\s*Name:[ \t]*(.*)$", f.read_text("utf-8"), re.M)
    return bool(m and m.group(1).strip() and not re.search(r"<[^>]+>", m.group(1)))


def check_leaks(root):
    if ENGINE:
        return check_engine_leaks(root)
    terms = load_terms(root, TERMS if SHARE else ())   # --share --terms: core/scripts/share_copy.py
    if SHARE and ALSO:
        terms = (terms or []) + [t for t in ALSO if t not in (terms or [])]
    owner = owner_name_words(root)
    allow = Allow([root / LOCAL_OK] + (ALLOW if SHARE else []))
    records = []             # --share: the accept line of every hit in the files and file names
    git_records = []         # --share: the same for history, refs, identities and .git
    accepted = 0
    # leak-terms.txt lists the terms themselves; answers.example.json holds made-up sample names by design.
    skip = {root / "company" / "leak-terms.txt", root / "person" / "leak-terms.txt",
            root / "personal" / "leak-terms.txt", root / LOCAL_TERMS, root / LOCAL_OK,
            root / "core" / "installer" / "answers.example.json"}
    all_rels = []            # --share: every path, for the file and folder name check
    images = []              # --share: screenshots and other images, never read
    hits, soft = [], []      # soft: a warning in the daily run, a failure under --share
    # --share: the tracked term lists ship with the copy, so they must be blank
    full_lists = []
    if SHARE:
        for rel in TRACKED_TERMS:
            listed = []
            if (root / rel).is_file():
                read_terms(root / rel, listed)
            if listed:
                full_lists.append((rel, len(listed)))
    skipped, large = {}, 0   # daily run: files left unread in the owner's content folders, big files
    todo = []                # (file, rel) to scan
    encoded = []             # emails whose body is base64 or quoted-printable: read as text, the words hidden
    opaque, unread = [], []  # files in a format that holds text the scan cannot read; binary files of no known kind
    # A clone that setup filled is a brain: the files that ship with pmind are not the owner's
    # writing, and their made-up names ("Sam", "Lee") match common names the owner lists. The
    # daily run leaves them to the engleaks step; --share still scans every file.
    manifest_owned = owner_owned_test(root)
    engine_files = 0
    brain_daily = not SHARE and not OWNED and set_up_brain(root)
    for f in repo_files(root):
        if f in skip:
            continue
        rel = f.relative_to(root).as_posix()
        all_rels.append(rel)
        kind = unread_kind(f)
        if kind == "binary" and f.suffix.lower() in IMAGE_EXT:
            images.append(rel)
        if kind:
            if kind == "opaque":
                opaque.append(rel)
            continue
        if brain_daily and not (is_owner_file(rel) or manifest_owned(rel)):
            engine_files += 1
            continue
        top = rel.split("/", 1)[0]
        if not SHARE and "/" in rel and top in CONTENT_DIRS:
            skipped[top] = skipped.get(top, 0) + 1
            continue
        if not SHARE:
            try:
                if f.stat().st_size > LARGE_BYTES:
                    large += 1
                    continue
            except OSError:
                continue
        todo.append((f, rel))
        if rel.lower().endswith((".eml", ".mbox")) and ENCODED_MAIL.search(read_text_file(f) or ""):
            encoded.append(rel)
    results = scan_files([(f, is_chat_file(rel)) for f, rel in todo], terms or [], show=SHARE)
    unread = [rel for (f, rel), found in zip(todo, results) if found is None]
    results = [found or [] for found in results]
    # A hit on a line the upstream pmind ships verbatim in the same file is pmind's text, not the
    # owner's: an engine file or template line the owner never touched holds no leak.
    # Lines from the upstream tip and from the version the brain is on (their merge base) both count
    # as shipped, so a fetched release that edits a line never makes the old line a hit.
    ref = upstream_ref(root)
    revs = upstream_revs(root, ref) if ref else []
    with_hits = [rel for (f, rel), found in zip(todo, results) if found]
    shipped = {}
    for _, rev in revs:
        for rel, lines in upstream_lines(root, rev, with_hits).items():
            shipped.setdefault(rel, set()).update(lines)
    from_upstream = 0
    # The owner's files: the hand list above plus every path core/installer/manifest.json makes
    # owner-owned (brain.config.json, core/skills/stress/runs.md and the rest), so the two never drift.
    for (f, rel), found in zip(todo, results):
        own = OWNED or is_owner_file(rel) or manifest_owned(rel)
        if rel in shipped:
            lines = (read_text_file(f) or "").splitlines()
            kept = [h for h in found if not (h[0] <= len(lines) and lines[h[0] - 1] in shipped[rel])]
            from_upstream += len(found) - len(kept)
            found = kept
        if found and allow:
            lines = (read_text_file(f) or "").splitlines()
            kept = [h for h in found if not (h[0] <= len(lines) and allow.ok(rel, h[1], h[2], lines[h[0] - 1]))]
            accepted += len(found) - len(kept)
            found = kept
        if found and SHARE:
            lines = (read_text_file(f) or "").splitlines()
            records.extend(accept_line(rel, kind, t, lines[n - 1] if n <= len(lines) else "") for n, kind, t in found)
        for n, kind, t in found:
            if kind == "term":
                bare = t[5:] if t.startswith(("case:", "name:")) else t
                what, is_soft = f"term '{t}'", own or bare.lower() in owner
            else:
                what, is_soft = kind, own
            (soft if is_soft and not SHARE else hits).append(f"{rel}:{n}: {what}")
    for rel, n in full_lists:
        out(f"  {rel} holds {n} terms, every name a shared copy must never hold: {BLANK_LINE}")
    history_commits, h_unread = set(), []
    if SHARE:        # with no term too: an email or a home path in the history or .git is a hit all the same
        terms = terms or []
        up_files, up_dirs = upstream_paths(root, revs)
        rxs = path_regexes(terms)
        for rel in all_rels:
            for t in path_terms(rel, own_part(rel, up_files, up_dirs), rxs):
                if allow.ok(rel, "term", t, FILE_NAME):
                    accepted += 1
                    continue
                hits.append(f"{rel}: file name: term '{t}'")
                records.append(accept_line(rel, "term", t, FILE_NAME))
        h_hits, history_commits, h_ok, h_unread = history_scan(root, revs, terms, set(all_rels), rxs,
                                                               (up_files, up_dirs), allow, git_records)
        hits.extend(h_hits)
        accepted += h_ok
        g_hits = git_dir_hits(root, terms, allow)
        hits.extend(h for h, _ in g_hits)
        git_records.extend(r for _, r in g_hits)
        images = [r for r in images if r not in up_files]
    if SHARE:
        # every hit in the files, file names, refs and .git; the history, one line per commit
        per_commit = {}
        for h in hits:
            m = re.match(r"history (\S+) (.*?)(?::\d+)?: (?:file name: )?(?:term '(.*)'|(.*))$", h)
            if m:
                places = per_commit.setdefault(m.group(1), {})
                what = f"'{m.group(3)}'" if m.group(3) is not None else m.group(4)
                places.setdefault(m.group(2), []).append(what)
            else:
                out("  " + h)
        for c, places in per_commit.items():
            n = sum(len(v) for v in places.values())
            out(f"  history {c}: {n} hits; " + "; ".join(
                f"{where}: {', '.join(dict.fromkeys(v))}" for where, v in places.items()))
        # local/ is git-ignored, so making it never adds a file to the brain
        hits_file = pathlib.Path(HITS_FILE) if HITS_FILE else root / LOCAL_HITS
        hits_file.parent.mkdir(parents=True, exist_ok=True)
        if HITS_FILE:
            # a copy share_copy.py made: its history and .git are what ships, so every hit is checked alike
            mine, theirs = records + git_records, []
        else:
            mine, theirs = records, [r for r in dict.fromkeys(git_records) if r not in set(records)]
        body = HITS_HEAD + "".join(r + "\n" for r in dict.fromkeys(mine))
        if theirs:
            body += HITS_GIT_HEAD + "".join(r + "\n" for r in theirs)
        hits_file.write_text(body, encoding="utf-8")
        if mine or theirs:
            out(f"  every hit above, one accept line each: {hits_file}; check the lines in its first part,"
                f" and move the ones that are not a name into {LOCAL_OK}"
                + (f"; its last part, {len(theirs)} lines in this folder's history, refs and .git, needs no"
                   f" accept: {SHARE_COPY} leaves them out" if theirs else ""))
    else:
        for h in hits[:50]:
            out("  " + h)
        if len(hits) > 50:
            out(f"  ... {len(hits) - 50} more")
    if allow.old:
        out(f"  warn: {len(allow.old)} lines in {LOCAL_OK} are in the old form (a phrase or path:12) and"
            f" accept nothing now: an accept is one line of {LOCAL_HITS}, FILE :: TERM :: LINE. Run"
            f" --share, check each line it writes there, move the ones that are not a name into"
            f" {LOCAL_OK}, and delete the old lines: {', '.join(allow.old[:5])}"
            + (f" and {len(allow.old) - 5} more" if len(allow.old) > 5 else ""))
    for h in soft[:20]:
        out("  warn: " + h)
    if len(soft) > 20:
        out(f"  warn: ... {len(soft) - 20} more")
    if skipped:
        where = ", ".join(f"{d}/ {n:,}" for d, n in sorted(skipped.items()))
        out(f"  not scanned in the daily run (owner content, hits there only warn): {where} files;"
            " --share scans them")
    if engine_files:
        out(f"  not scanned in the daily run: {engine_files:,} files that ship with pmind"
            " (core/installer/manifest.json); engleaks and --share scan them")
    if large:
        out(f"  not scanned in the daily run: {large} text files over {LARGE_BYTES // (1024 * 1024)} MB;"
            " --share scans them")
    for what, names in (("in a format that holds text the scan cannot read (office, PDF, archive); "
                         "open each and check it by hand", opaque),
                        ("binary (NUL bytes) of no known kind; check each by hand if a "
                         "person could have typed in it", unread),
                        ("an email body in base64 or quoted-printable, read as text but its words"
                         " encoded; open each and check it by hand", encoded)):
        if names:
            shown = ", ".join(names[:10]) + (f" and {len(names) - 10} more" if len(names) > 10 else "")
            out(f"  warn: not scanned, {len(names)} files {what}: {shown}")
    if history_commits:
        out(f"  history: {len(history_commits)} commits the upstream pmind does not hold carry these"
            " names; a git copy of this folder (push, clone, zip) carries them all. Share a fresh copy"
            f" instead: {SHARE_COPY} writes one commit with no history and no local/, then runs --share on it")
    if accepted:
        out(f"  accepted: {accepted} hits on lines or names listed in {LOCAL_OK}")
    if SHARE and images:
        shown = ", ".join(images[:10]) + (f" and {len(images) - 10} more" if len(images) > 10 else "")
        out(f"  warn: not read, {len(images)} images; a screenshot can show a name, so look at each: {shown}")
    if h_unread:
        shown = ", ".join(h_unread[:10]) + (f" and {len(h_unread) - 10} more" if len(h_unread) > 10 else "")
        out(f"  warn: not read in history, {len(h_unread)} office, PDF, archive or very large file versions: {shown}")
    if SHARE and (root / LOCAL_TERMS).is_file():
        out(f"  {LOCAL_TERMS} holds every name, and a zipped or copied folder carries it: share the"
            f" fresh copy from {SHARE_COPY}, never this folder")
    ignored = ignored_files(root) if SHARE else []
    if ignored:
        shown = ", ".join(ignored[:5]) + (f" and {len(ignored) - 5} more" if len(ignored) > 5 else "")
        out(f"  not read: {len(ignored)} files git ignores ({shown}); a copy made by git leaves them"
            " out, a zipped or copied folder does not")
    if from_upstream:
        where = " or ".join(label for label, _ in revs)
        out(f"  not counted: {from_upstream:,} hits on lines that ship unchanged in {where}"
            f" of upstream {upstream_url(root)} (pmind's own text)")
    elif SHARE and not ref:
        out(f"  no upstream remote: every line counts, pmind's own text too; add it with {UPSTREAM_ADD}"
            " and git fetch upstream (docs/install.md § Upgrade)")
    tail = f", {len(soft)} warnings in your own files or on your name (--share fails them)" if soft else ""
    if terms is None:
        out(f"company/leak-terms.txt missing; emails and home paths only: {len(hits)} hits{tail}")
        return FAIL if hits else WARN
    lists = f", {len(full_lists)} term lists not blank" if full_lists else ""
    if not terms:
        out(f"no terms in company/leak-terms.txt or {LOCAL_TERMS} yet; emails and home paths only:"
            f" {len(hits)} hits{tail}")
        return FAIL if hits else WARN
    out(f"{len(terms)} terms, {len(hits)} hits{lists}{tail}")
    if hits or full_lists:
        return FAIL
    return WARN if soft or opaque or unread or encoded or (SHARE and (images or h_unread)) else PASS


ALWAYS_ON_CAP = 22 * 1024  # the always-on cap: home-CLAUDE.md, every CLAUDE.md with its imports (AGENTS.md) and the rules index together


def check_alwayson(root, config=None, person="person", company="company"):
    rules_index = None
    if config:
        try:
            rules_index = json.loads(pathlib.Path(config).read_text(encoding="utf-8-sig")).get("rulesIndex")
        except (OSError, ValueError, AttributeError):
            out(f"  {config}: not readable JSON")
            return FAIL
    files = [f"{person}/home-CLAUDE.md", f"{company}/CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.md",
             rules_index or f"{person}/rules/INDEX.md"]
    total = 0
    seen = set()

    def count(f, label, depth=0):
        nonlocal total
        n = f.stat().st_size if f.is_file() else 0
        total += n
        out(f"  {label}: {n:,} bytes" + ("" if f.is_file() else " (missing)"))
        if not f.is_file() or depth >= 5:
            return
        seen.add(f.resolve())
        # Claude Code loads each "@<path>.md" import with the file, so it is always-on too.
        for line in f.read_text("utf-8", "replace").splitlines():
            m = IMPORT_RE.match(line.strip())
            g = (f.parent / m.group(1)) if m else None
            if g is not None and g.is_file() and g.resolve() not in seen:
                count(g, f"{label} imports {m.group(1)}", depth + 1)

    for rel in files:
        if (root / rel).resolve() not in seen:   # one CLAUDE.md may import another: each file counts once
            count(root / rel, rel)
    out(f"always-on {total:,} of {ALWAYS_ON_CAP:,} bytes")
    return FAIL if total > ALWAYS_ON_CAP else PASS


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = list(argv)
    root = pathlib.Path(__file__).resolve().parents[2]
    if "--root" in args:
        i = args.index("--root")
        root = pathlib.Path(args[i + 1]).resolve()
        del args[i:i + 2]
    inbox = os.environ.get("PM_BRAIN_INBOX") or None
    if "--inbox" in args:
        i = args.index("--inbox")
        inbox = args[i + 1]
        del args[i:i + 2]
    if "--owned" in args:
        global OWNED
        OWNED = True
        args.remove("--owned")
    if "--engine-owned" in args:
        global ENGINE_OWNED
        ENGINE_OWNED = True
        args.remove("--engine-owned")
    if "--engine" in args:
        global ENGINE
        ENGINE = True
        args.remove("--engine")
    while "--terms" in args:
        i = args.index("--terms")
        TERMS.append(args[i + 1])
        del args[i:i + 2]
    if "--hits-file" in args:
        i = args.index("--hits-file")
        global HITS_FILE
        HITS_FILE = args[i + 1]
        del args[i:i + 2]
    for flag, into in (("--allow", ALLOW), ("--also", ALSO)):
        while flag in args:
            i = args.index(flag)
            into.append(args[i + 1])
            del args[i:i + 2]
    if "--share" in args:
        global SHARE
        SHARE = True
        args.remove("--share")
    opts = {}
    for flag in ("--config", "--person", "--company"):
        if flag in args:
            i = args.index(flag)
            opts[flag[2:]] = args[i + 1]
            del args[i:i + 2]
    checks = {"structure": check_structure, "config": check_config, "connectors": check_connectors_extra,
              "alwayson": lambda r: check_alwayson(r, **opts),
              "tests": check_tests, "leaks": check_leaks,
              "rules": lambda r: check_rules(r, inbox)}
    if len(args) != 1 or args[0] not in checks:
        out(__doc__)
        return 2
    return checks[args[0]](root)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
