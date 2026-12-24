#!/usr/bin/env python3
"""Structural half of the de-slopper. Counting and parsing, not substitution.

deslop.py holds the lexical rules: a regex sees a phrase and either swaps it (REWRITE) or
reports it (FLAG). The rules in this file cannot be decided by looking at a phrase. They need
to know where a bullet starts, where a section starts, where a fenced code block starts, what
the same paragraph in another file looks like, or what the file said at the last commit.

Everything here is imported by deslop.py and registered in its FLAGS list. There is no third
concept: a check either rewrites (deslop.py REWRITES) or it reports (FLAGS). Nothing in this
file rewrites anything, because every rule here needs a fact the file does not carry, which is
the exact class AGENTS.md forbids a tool from applying on its own.

MARKDOWN SOURCE ONLY. Bullets, headings, bold lead-ins and fenced code are markdown constructs.
In rendered HTML the bullet marker is gone, the heading is a tag, and the bold is a <strong>.
So every finder in the "markdown" scope below returns nothing on HTML rather than guessing;
deslop.py says so in the report instead of skipping silently. This is the same blind spot
artifact_gate.py records for itself: "strip_html emits no newline at a block close, so the gate
cannot know which sentence opens a section". This file has the source, so it can.

This file is code. Code is exempt from the de-slop rules it implements (AGENTS.md, "Scope =
customer-facing / rendered text only"), so the prose in these comments is written normally.
"""

from __future__ import annotations

import hashlib, pathlib, re, subprocess
from collections import defaultdict

WORD = re.compile(r"\S+")

# A bullet: optional indent, one of * + - or "1." / "1)", then a space and something.
# "---" and "- " with nothing after are not bullets, hence the \S.
BULLET = re.compile(r"^(\s*)([*+-]|\d+[.)])[ \t]+(\S.*)$")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
FENCE = re.compile(r"^\ufeff?\s*(`{3,}|~{3,})(.*)$")
CODE_SPAN = re.compile(r"`[^`\n]*`")
MD_LINK = re.compile(r"\[([^\]\n]*)\]\([^)\s]*\)")


# ---------------------------------------------------------------------------
# Fenced code. Bullet-shaped lines inside ``` blocks are examples, not prose, and an unguarded
# rewrite pass alters the fenced content of most files that carry a fence. Both are the same bug. Code and data are exempt by rule, so a fence is a no-go zone for every
# check in both files, not only for the ones here.
def fence_step(line, opened):
    """(the fence run open after this line or None, whether this line is a fence line).

    A fence closes only on the same character, at least as long as the one that opened it, with nothing
    after it. So a ``` block shown inside a ```` block stays code."""
    m = FENCE.match(line)
    if not m:
        return opened, False
    run, info = m.group(1), m.group(2)
    if opened is None:
        return (None, False) if run[0] == "`" and "`" in info else (run, True)
    if run[0] == opened[0] and len(run) >= len(opened) and not info.strip():
        return None, True
    return opened, False


def fence_mask(text):
    """Set of 1-based line numbers that sit inside a fenced code block, fence lines included."""
    opened = None
    masked = set()
    for n, line in enumerate(text.split("\n"), 1):
        opened, is_fence = fence_step(line, opened)
        if is_fence or opened:
            masked.add(n)
    return masked


def split_fences(text):
    """[(is_code, chunk)] preserving every character, so "".join(chunks) == text.

    deslop.py applies its substitutions to the is_code=False chunks only.
    """
    out = []
    buf = []
    opened = None
    for line in text.split("\n"):
        was = opened
        opened, is_fence = fence_step(line, opened)
        if is_fence:
            out.append((was is not None, "\n".join(buf) + ("\n" if buf else "")))
            buf = []
            out.append((True, line + "\n"))
            continue
        buf.append(line)
    if buf:
        out.append((opened is not None, "\n".join(buf)))
    return [(c, s) for c, s in out if s]


def indented_code(text, in_list=False):
    """1-based line numbers of indented code: four spaces or a tab after a blank line, outside a list, where
    the same indent is a nested item. in_list: the text opens inside a list (it follows a fence)."""
    out, blank, code = set(), True, False
    for n, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            blank = True
            continue
        code = not in_list and (blank or code) and re.match(r" {4}| {0,3}\t", line) is not None
        if code:
            out.add(n)
        elif BULLET.match(line):
            in_list = True
        elif blank and not line[0].isspace():
            in_list = False
        blank = False
    return out


def plain(s):
    """Text as a reader sees it: code spans stand in as one word, link targets drop.

    Without this a bullet ending "...see [the field map](knowledge/x/field-map.md) Then rebuild"
    reads as two sentences because of the ".md)" and a path counts as three words.
    """
    s = CODE_SPAN.sub("X", s)
    s = MD_LINK.sub(r"\1", s)
    return s


# ---------------------------------------------------------------------------
# Sentence boundaries. Python 3.9 has no variable-width lookbehind, so the abbreviation guard is
# a check on the word before the stop rather than a regex.
ABBREV = {"e.g", "i.e", "etc", "vs", "approx", "no", "fig", "cf", "al", "inc", "ltd", "corp",
          "dr", "mr", "ms", "jr", "sr", "st", "q1", "q2", "q3", "q4", "resp", "est", "min",
          "max", "avg", "incl", "dept", "govt", "u.s", "a.m", "p.m"}
# The closer class allows up to three of " ' ) ] * after the stop, because markdown ends a
# sentence with "**" more often than with a quote, and treating "done.** Next" as one sentence
# let a scene-setting match 200 characters downstream count as the opening sentence.
_BOUND = re.compile(r"[.!?][\"')\]*]{0,3}\s+(?=[A-Z(\"'*])")
_TAILWORD = re.compile(r"([A-Za-z0-9.]+)$")


def split_sentences(s):
    """Sentences in s. A stop after an abbreviation, an initial, or a bare number is not a stop."""
    out, last = [], 0
    for m in _BOUND.finditer(s):
        head = s[:m.start() + 1]
        tw = _TAILWORD.search(head)
        word = tw.group(1).rstrip(".").lower() if tw else ""
        # An ellipsis is elision, not a stop: "sync ran 38 ... A full rebuild" is one
        # sentence. Getting this wrong also made the trailing-period rewrite unstable, because a
        # later whitespace fix changed the split and the second run then stripped a stop the
        # first run had kept.
        bare = word.strip(".")
        if not bare or word in ABBREV or (len(bare) == 1 and bare.isalpha()) or bare.isdigit():
            continue
        piece = s[last:m.end()].strip()
        if piece:
            out.append(piece)
        last = m.end()
    tail = s[last:].strip()
    if tail:
        out.append(tail)
    return out


def bullet_lines(text):
    """(line_no, indent, marker, body) for every markdown bullet outside a code fence."""
    masked = fence_mask(text)
    for n, line in enumerate(text.split("\n"), 1):
        if n in masked:
            continue
        m = BULLET.match(line)
        if m:
            yield n, len(m.group(1)), m.group(2), m.group(3)


def is_quotation(body):
    """True when the bullet is mostly somebody's words.

    the owner's text and team text are frozen (AGENTS.md): a verbatim quote is not a bullet you get to
    split, whatever its shape. Measured: quotations were the largest false-positive class in the
    multi-sentence check, from meeting notes and source anchors.
    """
    b = plain(body).strip()
    if not b:
        return False
    if b[0] in "\"'" or b.startswith(("*\"", "**\"", "> ")):
        return True
    quoted = sum(len(m.group(0)) for m in re.finditer(r"\"[^\"\n]{10,}\"", b))
    return quoted > len(b) * 0.5


# ---------------------------------------------------------------------------
# FINDERS. Each yields (line_no, excerpt, detail), the shape deslop.py's FLAGS loop expects.
# ---------------------------------------------------------------------------

# The word floor below is not a taste call. AGENTS.md's own measurement is that the file which
# reads right averages 10.5 words a bullet, so a sentence of 8 or more words is already most of a
# compliant bullet, and two of them in one line is two bullets' worth of content. Below that floor
# the telegraphic form is the tighter one ("Vision = destination. Mission = direction."), and
# tightness outranks every other rule in the subsection, so splitting it would be the wrong fix.
SUBSTANTIVE_SENTENCE_WORDS = 8


def flag_multi_sentence_bullets(text):
    """One bullet, one idea, one SENTENCE (AGENTS.md, Bullets-first).

    The comma-connective half of this rule is deslop.py's compound-bullet flag. This is the other
    half: a bullet that carries two full stops carries two bullets.

    Many bullets hold more than one sentence. Most are already reported as over the bullet
    ceiling or as comma-joined, and most of the rest are tight fragment pairs or verbatim quotes.
    So it fires only on bullets holding two substantive sentences that no other flag names. What
    is left is mostly a bold lead-in plus an explanation, which is two bullets. The usual false
    positive is a provenance line.
    """
    for n, _ind, _mk, body in bullet_lines(text):
        if is_quotation(body):
            continue
        parts = split_sentences(plain(body).strip())
        big = [p for p in parts if len(WORD.findall(p)) >= SUBSTANTIVE_SENTENCE_WORDS]
        if len(big) >= 2:
            yield n, plain(body).strip()[:90], f"{len(big)} sentences in one bullet, split it"


# The vocabulary half of this already blocks in artifact_gate.py as P_SCENE. What that gate
# cannot do is the position half, which its own comment calls out as not built: it scans rendered
# HTML, where nothing marks the first sentence of a section. Here the heading is right there.
SCENE_VOCAB = re.compile(
    r"\b(in today.s|in an era|in the era of|in a world (where|of)|in the age of|"
    r"as (organi[sz]ations|companies|enterprises|businesses|([a-z]+ )?teams|the industry|"
    r"the market) (increasingly|rapidly|continue|move|shift|adopt|embrace|scale|race|grow)|"
    r"with the (rise|growth|explosion|proliferation|advent|emergence|acceleration) of|"
    r"more and more (organi[sz]ations|companies|enterprises|teams)|it.{0,2}s no secret that|"
    r"the (rapid|explosive|accelerating|relentless) (rise|growth|adoption|pace)|the world of|"
    r"every (company|organi[sz]ation|team|business) (today |now )?(is|has|needs|faces|struggles)|"
    r"[a-z]+( [a-z]+)? is (now |increasingly )?(a |the )?(top|critical|growing|key) "
    r"(priority|concern|challenge))\b", re.I)


def flag_scene_opener(text):
    """Delete any opening that states the state of the world; start from the second sentence.

    Position plus vocabulary. Position alone cannot decide it: most sections open with a real
    fact, and firing on those would train the reader to ignore the report.

    Expect zero hits on working notes. It is a guard for copy not written yet, mostly marketing.
    """
    lines = text.split("\n")
    masked = fence_mask(text)
    for i, line in enumerate(lines):
        if i + 1 in masked or not HEADING.match(line):
            continue
        for j in range(i + 1, min(i + 4, len(lines))):
            s = lines[j].strip()
            if not s:
                continue
            if (HEADING.match(s) or BULLET.match(lines[j])
                    or s.startswith(("|", ">", "```", "<!--", "~~~"))):
                break
            first = (split_sentences(plain(s)) or [plain(s)])[0]
            # The phrase has to OPEN the section, not merely appear in it. Without the position
            # bound, "All 3 in today's 3 are notification-type" 200 characters into a paragraph
            # read as a scene-setting opener. A real one starts at the first word.
            m = SCENE_VOCAB.search(first[:120])
            if m and m.start() <= 40:
                yield j + 1, first[:90], "scene-setting opener, start from the second sentence"
            break


# ---------------------------------------------------------------------------
# CROSS-FILE CHECKS. One file cannot decide these, so they are separate modes in deslop.py
# rather than FLAGS entries, but they report and never touch anything, so they are the same
# FLAG concept: a person decides which copy dies.
# ---------------------------------------------------------------------------

DUP_MIN_WORDS = 15
# Verbatim duplication is REQUIRED in these trees, so counting it as slop is wrong.
# source/ is the immutable audit anchor and its whole job is to hold a verbatim copy of what
# ingestion/ then synthesises (AGENTS.md, Source preservation). Archives hold superseded text
# by design. Including them only adds rows that are copies the rules demand.
DUP_EXCLUDE = re.compile(r"(^|/)(source|ingestion|drafts-archive|maintenance|\.git|\.claude)/"
                         r"|archive|-fixtures\.txt$")


def _paragraphs(text):
    """Blank-line separated blocks, fences dropped."""
    masked = fence_mask(text)
    blocks, cur = [], []
    start = 0
    for n, line in enumerate(text.split("\n"), 1):
        if n in masked:
            continue
        if not line.strip():
            if cur:
                blocks.append((start, " ".join(cur)))
                cur = []
        else:
            if not cur:
                start = n
            cur.append(line.strip())
    if cur:
        blocks.append((start, " ".join(cur)))
    return blocks


def _norm(s):
    s = CODE_SPAN.sub(" ", s)
    s = MD_LINK.sub(r"\1", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def _index(files):
    """{normalised paragraph: {path: line_no}} for paragraphs long enough to be a real passage."""
    idx = defaultdict(dict)
    for p in files:
        try:
            text = p.read_text("utf-8", "replace")
        except Exception:
            continue
        for line_no, block in _paragraphs(text):
            key = _norm(block)
            if len(WORD.findall(key)) >= DUP_MIN_WORDS:
                idx[key].setdefault(str(p), line_no)
    return idx


def _rel(p, root):
    """p relative to root, or p whole when it is not under root. Path.is_relative_to is 3.9+."""
    try:
        return str(p.relative_to(root))
    except ValueError:
        return str(p)


def md_files(root):
    root = pathlib.Path(root)
    out = []
    for p in sorted(root.rglob("*.md")):
        rel = _rel(p, root)
        if DUP_EXCLUDE.search(rel.replace("\\", "/")):
            continue
        out.append(p)
    return out


def folder_dupes(folder):
    """Nothing is said twice in a folder; link to the file that owns it.

    Only files sitting in the SAME directory, which is what the rule says. Passages repeated
    anywhere far outnumber those repeated inside one folder, so the folder scope is what keeps
    this readable. What it finds is real duplication: standing caveat banners pasted across a
    drafts folder, or a spec preamble repeated per file.
    Whether a given banner should die is a judgment, which is why nothing here rewrites.
    """
    files = md_files(folder)
    idx = _index(files)
    out = []
    for key, where in idx.items():
        by_dir = defaultdict(list)
        for path, line_no in where.items():
            by_dir[str(pathlib.Path(path).parent)].append((path, line_no))
        for _d, rows in by_dir.items():
            if len(rows) > 1:
                out.append((key, sorted(rows)))
    return sorted(out, key=lambda r: -len(r[1]))


def copies_of(target, root):
    """Rule: de-slop follows the copy to every place it landed.

    Given the file you just edited, the other files holding the same passages. This is the shape
    the rule actually needs: not a repo-wide duplicate census, but "you fixed this one, here is
    where else it lives".
    """
    target = pathlib.Path(target)
    files = [p for p in md_files(root) if p.resolve() != target.resolve()]
    mine = _index([target])
    theirs = _index(files)
    out = []
    for key, where in mine.items():
        if key in theirs:
            out.append((where[str(target)], key, sorted(theirs[key].items())))
    return sorted(out)


# Distinctive phrases from the banlist. Each one is a term the list coined or named; ordinary
# writing does not carry them, and a prose file carrying many of them is holding a second copy of
# the list rather than referring to it.
BANLIST_MARKERS = [
    "scene-setting opener", "negative parallelism", "synonym cycling", "copula avoidance",
    "rule of three", "rule-of-three", "mechanical boldface", "title-case heading",
    "curly quote", "knowledge-cutoff", "tapestry", "testament", "delve", "superficial -ing",
    "weasel", "promotional adjective", "false range", "chatbot artifact",
    "question-restatement", "transition signposting", "empty praise-label",
]
BANLIST_COPY_THRESHOLD = 8
# The canonical home, and the machine enforcement the rule asks for. An implementation is not a
# second copy of the list: the problem with a copy is a frozen list with NO enforcement. Code is also exempt from de-slop outright.
BANLIST_HOME = "core/rules/writing.md"
BANLIST_EXEMPT = re.compile(r"(^|/)((?:AGENTS|CLAUDE)\.md|core/rules/writing\.md|core/scripts/.*|\.claude/.*)$")


def banlist_copies(root):
    """Do not create another copy of the banlist (BANLIST_HOME § De-slop holds the one copy).

    A prose file with BANLIST_COPY_THRESHOLD or more markers is reported. BANLIST_HOME, AGENTS.md, CLAUDE.md,
    core/scripts/ and .claude/ are exempt (BANLIST_EXEMPT); DUP_EXCLUDE paths are skipped too. To allow another
    deliberate restatement, add its path to BANLIST_EXEMPT.
    """
    root = pathlib.Path(root)
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".md", ".txt"):
            continue
        rel = _rel(p, root).replace("\\", "/")
        if DUP_EXCLUDE.search(rel) or BANLIST_EXEMPT.search(rel):
            continue
        try:
            body = p.read_text("utf-8", "replace").lower()
        except Exception:
            continue
        hits = [m for m in BANLIST_MARKERS if m in body]
        if len(hits) >= BANLIST_COPY_THRESHOLD:
            out.append((rel, len(hits), hits))
    return sorted(out, key=lambda r: -r[1])


# ---------------------------------------------------------------------------
# COUNT THE CUT, across revisions. "A pass that does not shrink the text did not run."
#
# This needs a before and an after, and one finished file carries only the after. git carries the
# before, so this reads the last committed blob. It degrades rather than guesses: untracked,
# unchanged, or no git at all each report themselves and none of them fails the run, because a
# new file has nothing to have been cut from.
# ---------------------------------------------------------------------------

def head_text(path):
    """(text, status). status is 'ok', 'untracked', 'no-git' or an error string."""
    p = pathlib.Path(path).resolve()
    try:
        # git writes UTF-8; without the encoding Windows reads it in the locale code page.
        utf8 = {"capture_output": True, "encoding": "utf-8", "errors": "replace", "timeout": 15}
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=str(p.parent), **utf8)
        if top.returncode != 0:
            return None, "no-git"
        root = pathlib.Path(top.stdout.strip())
        rel = p.relative_to(root).as_posix()
        show = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=str(root), **utf8)
        if show.returncode != 0:
            return None, "untracked"
        if show.stdout is None:
            return None, "error: git show gave no text"
        return show.stdout, "ok"
    except Exception as e:  # noqa: BLE001 - a broken git must not fail a de-slop run
        return None, f"error: {e}"


def fingerprint(text):
    """Stable id for a body of text, so "different words, same length" is visible as a change."""
    return hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()[:12]
