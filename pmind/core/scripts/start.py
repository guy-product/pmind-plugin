#!/usr/bin/env python3
"""Start a PM Brain: explain what it does, ask about your org, you and your goals, then fill the config.

  python3 core/scripts/start.py                      interview, review screen, write
  python3 core/scripts/start.py --dry-run            same, but only show what would change
  python3 core/scripts/start.py --answers a.json     no questions: take the answers from a JSON file
  python3 core/scripts/start.py --answers a.json --dry-run

Options:
  --root DIR        the brain to fill (default: the repo that holds this script)
  --questions FILE  the question list (default: <root>/core/installer/questions.json)
  --overwrite       with --answers: replace fields that are already filled
  --no-intro        skip the explanation at the start
  --list [more]     print the core questions (or the more-setup ones) as short text, with what is filled; write nothing
  --today DATE      the date "Quarters: calendar" counts from, YYYY-MM-DD (default: today)

Answers JSON: {"company.name": "<name>", "company.people": ["<name>; <what they own>; <what they read>"]}.
Keys are question ids from core/installer/questions.json; core/installer/answers.example.json answers every one.
A missing or empty answer is a skip. "questions" are the core interview; "installer_questions" are
more setup (install.*), asked after one yes in the interview and always taken from an answers file.
Every answer is written to the file and section its targets name. Tools can also go through /connect.
"_overwrite": true, or a list, allows replacing filled fields: a question id allows every field of that
question, a row's place as printed ("personal/PERSONAL.md § Writing taste > Bold") allows that one. A template default (such
as "Act and tell." or the Docs and specs row's "this brain") counts as unfilled.

No company: a company name of "none" writes "- Name: none" and skips the company, tools and gates
questions (core/rules/no-company.md). "none" never goes to leak-terms.txt.

"Quarters: calendar" also fills the COMPANY.md § Quarter dates table: the current quarter and the
next two. At the end it names each field still open that a skill needs, with the skill, and counts
the other sections still holding <...> in one line. Then it runs core/scripts/make_config.py so
brain.config.json exists.

Writes company/COMPANY.md, personal/PERSONAL.md, knowledge/strategy.md, company/leak-terms.txt and,
for more setup, company/data.md, company/deck.md, company/prototype.md, company/design/design-system.md
and personal/voice-examples.md, under their existing headings. A filled field is never replaced, and a hand-filled table row never
removed, without a yes. A name goes to leak-terms.txt only when its change was written.
Plain Python 3, standard library only. No Claude and no network needed. On Windows use py -3.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys

INTRO = """\
PM Brain: a folder of plain markdown files that Claude Code reads before it works for you
and writes back to after. It remembers your product so you do not re-explain it every chat.

What goes in:  call transcripts, docs and specs, chat threads, tickets, data pulls, your notes.
               Each is copied word for word into source/ first, so every claim can be traced.
What it keeps: strategy, features, customer insights and quotes, hypotheses, decisions,
               competitors, stakeholders, and what waits on you.
What comes out: PRDs, kickoff briefs, release notes, chat post drafts, stress-test reports
               on a PRD or deck, a ranked list of what is open, roadmaps, data pulls.
What it never does: send, post or write to your tools without your yes.

This script asks about your company, you and this quarter, one question at a time.
Press Enter to skip any question. Nothing is written until you confirm on the review screen.
Full explanation: docs/how-it-works.md
"""

# The Python launcher in the commands printed: py exists on Windows only.
PY = "py -3" if os.name == "nt" else "python3"

DRY_NEXT = "Dry run: nothing written. Run the same command without --dry-run to write these changes."

# Month names, full and short: a colleague named for one needs accepted date hits before a share.
MONTH_NAMES = {"january", "february", "march", "april", "may", "june", "july", "august", "september",
               "october", "november", "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep",
               "sept", "oct", "nov", "dec"}
OPEN_FILES = ["company/COMPANY.md", "personal/PERSONAL.md"]

NEXT_STEPS = """\
Next steps
  1. Open Claude Code in this folder; it loads by itself
  2. Run /selftest; every row should pass, warn or skip
Then connect your tools: run /connect in Claude Code, or py -3 core/scripts/connect.py (python3 on Mac and Linux).
"""

# Open fields a skill cannot work without: (file, section, kind, key, who needs it).
# kind "field" is a "- key: value" line, "tool" the Tool cell of the Work tools row named key,
# "table" any <...> cell in the section's table. Every other <...> section is optional.
NEEDED = [
    ("company/COMPANY.md", "Company", "field", "Name", "/selftest config check, every company skill"),
    ("company/COMPANY.md", "Company", "field", "Product, one line", "/selftest config check"),
    ("personal/PERSONAL.md", "Owner", "field", "Name", "/selftest config check"),
    ("personal/PERSONAL.md", "Owner", "field", "Role", "/selftest config check"),
    ("personal/PERSONAL.md", "Owner", "field", "Chat handle", "/brief chat sweep, whats-open, slack-post"),
    ("company/COMPANY.md", "Work tools", "tool", "Tickets and projects", "whats-open, slack-post weekly update, deck"),
    ("company/COMPANY.md", "Work tools", "tool", "Team chat", "slack-post, /brief chat sweep"),
    ("company/COMPANY.md", "Work tools", "tool", "Calendar", "/brief, 1:1 prep"),
    ("company/COMPANY.md", "Write gates", "field", "Needs a yes before any write", "the gate mod; nothing is gated until it is set"),
    ("company/COMPANY.md", "Quarter dates", "table", "", "deck"),
]
OPTIONAL_DOCS = "docs/install.md"

NO_COMPANY_SKIPS = ("company", "tools", "gates")
# More-setup groups about the company: skipped with no company too.
NO_COMPANY_SKIPS_MORE = ("install.product", "install.tools", "install.gates", "install.deck", "install.build")

PLACEHOLDER = re.compile(r"<[^<>]+>")
HEADING = re.compile(r"^#{1,2}\s")


def is_open(value):
    return not value.strip() or bool(PLACEHOLDER.search(value))


# ---------- markdown document ----------

class Doc:
    def __init__(self, path):
        self.path = path
        raw = path.read_bytes().decode("utf-8-sig") if path.is_file() else ""
        self.exists = path.is_file()
        self.eol = "\r\n" if "\r\n" in raw else "\n"
        self.trailing = raw.endswith(("\n", "\r\n")) or not raw
        self.lines = raw.replace("\r\n", "\n").split("\n")
        if self.lines and self.lines[-1] == "" and self.trailing:
            self.lines.pop()
        self.original = list(self.lines)

    def changed(self):
        return self.lines != self.original

    def text(self):
        return self.eol.join(self.lines) + (self.eol if self.trailing else "")

    def comment_mask(self):
        mask, inside = [], False
        for line in self.lines:
            s = line.strip()
            if inside:
                mask.append(True)
                inside = "-->" not in s
                continue
            if s.startswith("<!--"):
                mask.append(True)
                inside = "-->" not in s[4:]
                continue
            mask.append(False)
        return mask

    def section(self, name):
        """(heading index, end index) of '## name', or None."""
        want = name.strip().lower()
        for i, line in enumerate(self.lines):
            if line.startswith("## ") and line[3:].strip().lower() == want:
                end = len(self.lines)
                for j in range(i + 1, len(self.lines)):
                    if HEADING.match(self.lines[j]):
                        end = j
                        break
                return i, end
        return None

    def table(self, start, end):
        """(header index, column names, body row indexes) of the first table in a range."""
        mask = self.comment_mask()
        for i in range(start, end):
            if not mask[i] and self.lines[i].lstrip().startswith("|"):
                cols = split_row(self.lines[i])
                body = []
                j = i + 2
                while j < end and self.lines[j].lstrip().startswith("|"):
                    body.append(j)
                    j += 1
                return i, cols, body
        return None


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def join_row(cells):
    return "| " + " | ".join(cells) + " |"


def cell(value):
    return re.sub(r"(?<!\\)\|", r"\\|", value.replace("\n", " ").strip())


def one_line(value):
    return " ".join(value.split())


# ---------- changes ----------

class Change:
    def __init__(self, qid, file, where, action, old="", new=""):
        self.qid, self.file, self.where = qid, file, where
        self.action, self.old, self.new = action, old, new

    def show(self):
        loc = f"{self.file} {self.where}"
        if self.action == "replace":
            return f"  replace  {loc}: '{self.old}' -> '{self.new}'"
        if self.action == "kept":
            return f"  kept     {loc}: already '{self.old}' (yours wins; new answer '{self.new}' not written)"
        if self.action == "same":
            return f"  same     {loc}: already '{self.new}'"
        if self.action == "missing":
            return f"  skipped  {loc}: {self.new}"
        if not self.where:
            return f"  {self.action:<8} {self.file}: {self.new}"
        return f"  {self.action:<8} {loc}: {self.new}"


def parts_of(line, n):
    sep = ";" if ";" in line else ","
    parts = [p.strip() for p in line.split(sep, n - 1)] if n > 1 else [line.strip()]
    return parts + [""] * (n - len(parts))


def is_default(t, old):
    """True when the old value is the template's own default for this target, so an answer fills it."""
    d = t.get("default")
    defaults = d if isinstance(d, list) else ([d] if d else [])
    return old.strip() in defaults


def target_value(t, value):
    """The text a target writes for an answer, or None when the target skips it.

    part/parts: one ';'-separated piece of the answer (',' when there is no ';').
    list_part: the parts are comma lists, so an answer with no ';' goes whole to this part; first: unless
    its first comma piece matches this regex, which keeps the ',' split.
    strip: a regex cut from the start of that piece. map: a lower-case answer -> the text to write.
    unless: lower-case answers that skip the target. value: fixed text written for any other answer."""
    value = one_line(value)
    if "part" in t:
        head = value.split(",")[0].strip()
        if "list_part" in t and ";" not in value and not (t.get("first") and re.fullmatch(t["first"], head, re.I)):
            value = value if t["part"] == t["list_part"] else ""
        else:
            value = parts_of(value, t.get("parts", 2))[t["part"]]
    if t.get("strip"):
        value = re.sub(t["strip"], "", value, flags=re.I).strip()
    key = value.lower().rstrip(".").strip()
    if key in [u.lower() for u in t.get("unless", [])]:
        return None
    if key in t.get("map", {}):
        value = t["map"][key]
    if "value" in t:
        value = t["value"]
    return value or None


def op_field(doc, t, qid, value, decide, out):
    value = one_line(value)
    rel, label = t["file"], t["label"]
    where = f"§ {t['section']} > {label}"
    rng = doc.section(t["section"])
    if rng is None:
        out.append(Change(qid, rel, where, "missing", new=f"no '## {t['section']}' heading"))
        return
    i, end = rng
    mask = doc.comment_mask()
    rx = re.compile(r"^(\s*-\s*)" + re.escape(label) + r":[ \t]?(.*)$")
    last_bullet = None
    for j in range(i + 1, end):
        if mask[j]:
            continue
        line = doc.lines[j]
        if re.match(r"^\s*-\s", line):
            last_bullet = j
        m = rx.match(line)
        if not m:
            continue
        old = m.group(2).strip()
        if old == value:
            out.append(Change(qid, rel, where, "same", old, value))
            return
        # A company name of none is no-company mode, not a filled name: a real name ends it.
        open_old = is_open(old) or is_default(t, old) or (qid == "company.name" and old.lower() == "none")
        action = "fill" if open_old else "replace"
        if action == "replace" and not decide(rel, where, old, value, qid):
            out.append(Change(qid, rel, where, "kept", old, value))
            return
        doc.lines[j] = f"{m.group(1)}{label}: {value}"
        out.append(Change(qid, rel, where, action, old, value))
        return
    new_line = f"- {label}: {value}"
    if last_bullet is not None:
        doc.lines.insert(last_bullet + 1, new_line)
    else:
        doc.lines[i + 1:i + 1] = ["", new_line]
    out.append(Change(qid, rel, where, "add", new=value))


def op_table_cell(doc, t, qid, value, decide, out):
    value = t.get("prefix", "") + one_line(value)
    rel = t["file"]
    where = f"§ {t['section']} > {t['row']} > {t['column']}"
    rng = doc.section(t["section"])
    tab = doc.table(*rng) if rng else None
    if tab is None or t["column"] not in tab[1]:
        out.append(Change(qid, rel, where, "missing", new="no such table or column"))
        return
    _, cols, body = tab
    col = cols.index(t["column"])
    for j in body:
        cells = split_row(doc.lines[j])
        if cells[0].lower() != t["row"].lower():
            continue
        cells += [""] * (len(cols) - len(cells))
        old = cells[col]
        new = cell(value)
        if old == new:
            out.append(Change(qid, rel, where, "same", old, new))
            return
        action = "fill" if is_open(old) or is_default(t, old) else "replace"
        if action == "replace" and not decide(rel, where, old, new, qid):
            out.append(Change(qid, rel, where, "kept", old, new))
            return
        cells[col] = new
        doc.lines[j] = join_row(cells)
        out.append(Change(qid, rel, where, action, old, new))
        return
    out.append(Change(qid, rel, where, "missing", new=f"no '{t['row']}' row"))


def op_table_column(doc, t, qid, value, decide, out):
    """One answer split on ',' (or ';') fills one column of the listed rows, in order."""
    sep = ";" if ";" in value else ","
    items = [x.strip() for x in value.split(sep)]
    for row, item in zip(t["rows"], items):
        if item:
            op_table_cell(doc, dict(t, row=row), qid, item, decide, out)


def op_line(doc, t, qid, value, decide, out):
    """The first plain text line under the heading (not a bullet, table or comment)."""
    rel = t["file"]
    where = f"§ {t['section']}"
    rng = doc.section(t["section"])
    if rng is None:
        out.append(Change(qid, rel, where, "missing", new=f"no '## {t['section']}' heading"))
        return
    i, end = rng
    mask = doc.comment_mask()
    for j in range(i + 1, end):
        s = doc.lines[j].strip()
        if mask[j] or not s or s.startswith(("-", "|", "#")):
            continue
        old = s
        if old == value:
            out.append(Change(qid, rel, where, "same", old, value))
            return
        action = "fill" if is_open(old) or is_default(t, old) else "replace"
        if action == "replace" and not decide(rel, where, old, value, qid):
            out.append(Change(qid, rel, where, "kept", old, value))
            return
        doc.lines[j] = value
        out.append(Change(qid, rel, where, action, old, value))
        return
    doc.lines[i + 1:i + 1] = ["", value]
    out.append(Change(qid, rel, where, "add", new=value))


EXAMPLE_OPEN = re.compile(r"^<example\b.*>\s*$")


def op_blocks(doc, t, qid, lines, out):
    """Each answer line becomes one verbatim <example> block; template blocks (placeholder bodies) go."""
    rel = t["file"]
    mask = doc.comment_mask()
    blocks = []  # (start, end inclusive, body)
    j = 0
    while j < len(doc.lines):
        if not mask[j] and EXAMPLE_OPEN.match(doc.lines[j].strip()):
            k = j + 1
            while k < len(doc.lines) and doc.lines[k].strip() != "</example>":
                k += 1
            blocks.append((j, k, "\n".join(doc.lines[j + 1:k]).strip()))
            j = k + 1
            continue
        j += 1
    have = {b[2] for b in blocks}
    new = []
    for line in lines:
        text = line.strip()
        if not text:
            continue
        if text in have:
            out.append(Change(qid, rel, "", "same", new=text[:60]))
            continue
        have.add(text)
        new += [f'<example kind="{t.get("example_kind", "post")}">', text, "</example>", ""]
        out.append(Change(qid, rel, "", "add", new=text[:60]))
    if not new:
        return
    templates = [b for b in blocks if is_open(b[2])]
    for b in reversed(templates):
        stop = b[1] + 1
        if stop < len(doc.lines) and not doc.lines[stop].strip():
            stop += 1
        del doc.lines[b[0]:stop]
    while doc.lines and not doc.lines[-1].strip():
        doc.lines.pop()
    doc.lines += [""] + new[:-1]
    if templates:
        out.append(Change(qid, rel, "", "drop", new=f"{len(templates)} template blocks"))


def drop_fill(doc, t, qid, name, out):
    """Take the text t["fill"] put in name's row back out, and keep the rest of the row: a replaced
    manager stays in the table, no longer as the manager."""
    rng = doc.section(t["section"])
    tab = doc.table(*rng) if rng else None
    if tab is None:
        return
    _, cols, body = tab
    for j in body:
        cells = split_row(doc.lines[j])
        if cells[0].lower() != cell(name).lower():
            continue
        for column, text in t["fill"].items():
            k = cols.index(column) if column in cols else len(cells)
            if k < len(cells) and re.match(re.escape(text) + r"(,|$)", cells[k]):
                cells[k] = cells[k][len(text):].lstrip(", ")
        new = join_row(cells)
        if new != doc.lines[j]:
            out.append(Change(qid, t["file"], f"§ {t['section']} > row '{cells[0]}'", "replace", doc.lines[j], new))
            doc.lines[j] = new


def op_table_rows(doc, t, qid, lines, decide, out):
    rel = t["file"]
    rng = doc.section(t["section"])
    tab = doc.table(*rng) if rng else None
    if tab is None:
        out.append(Change(qid, rel, f"§ {t['section']}", "missing", new="no table"))
        return
    header, cols, body = tab
    want = t["columns"]
    fill = t.get("fill", {})
    added = 0
    for line in lines:
        parts = parts_of(line, len(want))
        values = dict(zip(want, parts))
        for k, v in fill.items():
            values[k] = f"{v}, {values[k]}" if values.get(k) else v
        cells = [cell(values.get(c, "")) for c in cols]
        name = cells[0]
        if not name:
            continue
        where = f"§ {t['section']} > row '{name}'"
        new_row = join_row(cells)
        hit = None
        for j in body:
            if split_row(doc.lines[j])[0].lower() == name.lower():
                hit = j
                break
        if hit is not None:
            old = doc.lines[hit]
            if split_row(old) == cells:
                out.append(Change(qid, rel, where, "same", new=new_row))
                continue
            if not decide(rel, where, old, new_row, qid):
                out.append(Change(qid, rel, where, "kept", old, new_row))
                continue
            doc.lines[hit] = new_row
            out.append(Change(qid, rel, where, "replace", old, new_row))
            continue
        insert_at = (body[-1] + 1) if body else header + 2
        doc.lines.insert(insert_at, new_row)
        body.append(insert_at)
        added += 1
        out.append(Change(qid, rel, where, "add", new=new_row))
    if added:
        # A template row is all placeholders and goes without asking. A row with any real cell
        # was filled by hand: it goes only on a yes, and stays in --answers mode unless allowed.
        drop = []
        for j in body:
            cells = split_row(doc.lines[j])
            if not any(PLACEHOLDER.search(c) for c in cells):
                continue
            if all(is_open(c) for c in cells):
                drop.append(j)
                continue
            where = f"§ {t['section']} > row '{cells[0]}'"
            if decide(rel, where, doc.lines[j], "(row removed)", qid):
                drop.append(j)
                out.append(Change(qid, rel, where, "drop", new=f"partly filled row: {doc.lines[j]}"))
            else:
                out.append(Change(qid, rel, where, "kept", doc.lines[j], "(row removed)"))
        templates = sum(1 for j in drop if all(is_open(c) for c in split_row(doc.lines[j])))
        for j in reversed(drop):
            del doc.lines[j]
        if templates:
            out.append(Change(qid, rel, f"§ {t['section']}", "drop", new=f"{templates} template rows"))


def op_numbered_list(doc, t, qid, lines, decide, out):
    rel = t["file"]
    where = f"§ {t['section']}"
    items = [one_line(x) for x in lines if x.strip()]
    rng = doc.section(t["section"])
    if rng is None:
        out.append(Change(qid, rel, where, "missing", new=f"no '## {t['section']}' heading"))
        return
    i, end = rng
    mask = doc.comment_mask()
    idx = [j for j in range(i + 1, end) if not mask[j] and re.match(r"^\d+\.\s", doc.lines[j])]
    old = [re.sub(r"^\d+\.\s+", "", doc.lines[j]).strip() for j in idx]
    new_lines = [f"{n}. {x}" for n, x in enumerate(items, 1)]
    if old == items:
        out.append(Change(qid, rel, where, "same", new="; ".join(items)))
        return
    real = [x for x in old if not is_open(x)]
    action = "replace" if real else "fill"
    if real and not decide(rel, where, "; ".join(old), "; ".join(items), qid):
        out.append(Change(qid, rel, where, "kept", "; ".join(old), "; ".join(items)))
        return
    if idx:
        # Replace the numbered lines only; sub-bullets and notes between them move below the new list.
        others = [doc.lines[j] for j in range(idx[0], idx[-1] + 1) if j not in idx and doc.lines[j].strip()]
        doc.lines[idx[0]:idx[-1] + 1] = new_lines + others
    else:
        doc.lines[i + 1:i + 1] = [""] + new_lines
    out.append(Change(qid, rel, where, action, "; ".join(old), "; ".join(items)))


def op_leak_terms(doc, t, qid, names, out):
    rel = "company/leak-terms.txt"
    if not doc.exists:
        out.append(Change(qid, rel, "", "missing", new="file not found"))
        return
    have = set()
    for line in doc.lines:
        s = line.strip()
        if s and not s.startswith("#"):
            have.add(re.sub(r"^(case:|re:|name:)", "", s).lower())
    for name in names:
        name = one_line(name)
        if t.get("handle"):
            name = name.lstrip("@").strip()
        if not name or name.lower() in have or name.lower() == "none":
            continue
        if t.get("if_capitalized") and not name[:1].isupper():
            continue     # "head of product" is a role; "Orla" is a person
        have.add(name.lower())
        while len(doc.lines) > 1 and doc.lines[-1] == "":
            doc.lines.pop()
        # A person is a name: term (core/scripts/selftest_checks.py name_pattern): "Max" in its own
        # case and "@max" in every file, its handle forms ("max.r", "max_r") in chat and transcript
        # files only, never "max" or "will" in code and prose. A name typed all lower case is a name, so it is written capitalized; a chat
        # handle is kept as typed, without the @.
        if t.get("person") and not t.get("handle") and name == name.lower():
            name = " ".join(w[:1].upper() + w[1:] for w in name.split(" "))
        line = f"name:{name}" if t.get("person") or t.get("handle") else name
        doc.lines.append(line)
        out.append(Change(qid, rel, "", "add", new=line))
        # a person is called by the first name alone too ("Thanks, Dana"): add it as its own term
        first = name.split(" ")[0]
        if t.get("person") and not t.get("handle") and " " in name and len(first) > 1 \
                and first.lower() not in have:
            have.add(first.lower())
            doc.lines.append(f"name:{first}")
            out.append(Change(qid, rel, "", "add", new=f"name:{first}"))


# ---------- questions and answers ----------

def load_questions(path):
    """(groups, core questions, more-setup questions). Both lists are written; the second is
    asked only after a yes in the interview, and always taken from an answers file."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    groups = {g["id"]: g for g in data.get("groups", []) + data.get("installer_groups", [])}
    return groups, data["questions"], data.get("installer_questions", [])


def open_lines(docs, files=OPEN_FILES):
    """(file, section, line index) of each line that still holds a <...> placeholder outside comments."""
    out = []
    for rel in files:
        doc = docs.get(rel)
        if doc is None or not doc.exists:
            continue
        mask = doc.comment_mask()
        current = None
        for j, line in enumerate(doc.lines):
            if line.startswith("## "):
                current = line[3:].strip()
            elif current and not mask[j] and PLACEHOLDER.search(line):
                out.append((rel, current, j))
    return out


def tool_cell(docs, key):
    """The Tool cell of the COMPANY.md § Work tools row named key, or "" when there is none."""
    doc = docs.get("company/COMPANY.md")
    rng = doc.section("Work tools") if doc is not None and doc.exists else None
    tab = doc.table(*rng) if rng else None
    if tab is None:
        return ""
    _, cols, body = tab
    col = cols.index("Tool") if "Tool" in cols else 1
    for j in body:
        cells = split_row(doc.lines[j]) + [""] * len(cols)
        if cells[0].lower() == key.lower():
            return cells[col].strip()
    return ""


def no_chat(docs, files):
    """No team chat: no company, or the Team chat tool answered none. The chat handle is then needed by nothing."""
    if "company/COMPANY.md" not in files:
        return True
    return bool(re.match(r"none\b", tool_cell(docs, "Team chat"), re.I))


def needed_open(docs, files=OPEN_FILES):
    """[(file, where, who needs it, line indexes)] for each NEEDED field still open."""
    out = []
    for rel, sec, kind, key, who in NEEDED:
        if key == "Chat handle" and no_chat(docs, files):
            continue
        doc = docs.get(rel)
        if rel not in files or doc is None or not doc.exists:
            continue
        rng = doc.section(sec)
        if rng is None:
            continue
        mask = doc.comment_mask()
        hit = []
        if kind == "field":
            rx = re.compile(r"^\s*-\s*" + re.escape(key) + r":[ \t]?(.*)$")
            hit = [j for j in range(rng[0] + 1, rng[1])
                   if not mask[j] and rx.match(doc.lines[j]) and is_open(rx.match(doc.lines[j]).group(1))]
            where = f"§ {sec} > {key}"
        else:
            tab = doc.table(*rng)
            if tab is None:
                continue
            _, cols, body = tab
            if kind == "tool":
                col = cols.index("Tool") if "Tool" in cols else 1
                for j in body:
                    cells = split_row(doc.lines[j]) + [""] * len(cols)
                    if cells[0].lower() == key.lower() and is_open(cells[col]):
                        hit.append(j)
                where = f"§ {sec} > {key}"
            else:
                hit = [j for j in body if PLACEHOLDER.search(doc.lines[j])]
                where = f"§ {sec}"
        if hit:
            out.append((rel, where, who, hit))
    return out


def end_report(docs, no_co, dry_run):
    """Lines naming the open fields a skill needs, then one line counting the optional sections left."""
    files = [f for f in OPEN_FILES if not (no_co and f.startswith("company/"))]
    needed = sorted(needed_open(docs, files), key=lambda n: OPEN_FILES.index(n[0]))
    taken = {(rel, j) for rel, _, _, lines in needed for j in lines}
    optional = []
    for rel, sec, j in open_lines(docs, files):
        if (rel, j) not in taken and (rel, sec) not in optional:
            optional.append((rel, sec))
    out = []
    if needed:
        out.append("\nNeeded before a skill can run" + (" (after these changes)" if dry_run else "") + ":")
        out += [f"  {rel} {where}: {who}" for rel, where, who, _ in needed]
    if optional:
        out.append(f"{'' if needed else chr(10)}{len(optional)} optional sections left; see {OPTIONAL_DOCS} "
                   "and the notes in each file.")
    return out


def as_lines(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [x.strip() for x in str(value).splitlines() if x.strip()]


def normalize(q, value):
    """None for a skip; a list for multi questions; a string otherwise."""
    lines = as_lines(value)
    if not lines:
        return None
    return lines if q.get("multi") else " ".join(lines)


def current_value(docs, q):
    t = q["targets"][0]
    doc = docs.get(t.get("file", ""))
    if doc is None or t["kind"] not in ("field", "table_cell", "numbered_list"):
        return None
    rng = doc.section(t["section"])
    if rng is None:
        return None
    mask = doc.comment_mask()
    if t["kind"] == "field":
        rx = re.compile(r"^\s*-\s*" + re.escape(t["label"]) + r":[ \t]?(.*)$")
        for j in range(rng[0] + 1, rng[1]):
            m = rx.match(doc.lines[j])
            if m and not mask[j]:
                v = m.group(1).strip()
                return None if is_open(v) else v
    elif t["kind"] == "table_cell":
        tab = doc.table(*rng)
        if tab and t["column"] in tab[1]:
            col = tab[1].index(t["column"])
            for j in tab[2]:
                cells = split_row(doc.lines[j]) + [""] * len(tab[1])
                if cells[0].lower() == t["row"].lower():
                    v = cells[col]
                    return None if is_open(v) else v
    else:
        items = [re.sub(r"^\d+\.\s+", "", doc.lines[j]).strip() for j in range(rng[0] + 1, rng[1])
                 if not mask[j] and re.match(r"^\d+\.\s", doc.lines[j])]
        real = [x for x in items if not is_open(x)]
        return "; ".join(real) if real else None
    return None


def calendar_quarters(answer, today):
    """Rows 'Qn YYYY; start; end' for the current calendar quarter and the next two, when the
    answer says calendar quarters; else []."""
    if "calendar" not in answer.lower():
        return []
    rows = []
    year, q = today.year, (today.month - 1) // 3 + 1
    for _ in range(3):
        start = datetime.date(year, 3 * q - 2, 1)
        nxt = datetime.date(year + 1, 1, 1) if q == 4 else datetime.date(year, 3 * q + 1, 1)
        end = nxt - datetime.timedelta(days=1)
        rows.append(f"Q{q} {year}; {start.isoformat()}; {end.isoformat()}")
        year, q = (year + 1, 1) if q == 4 else (year, q + 1)
    return rows


def plan(root, questions, answers, decide, today=None):
    """Apply every answer to in-memory copies. Returns (docs, changes)."""
    today = today or datetime.date.today()
    files = {"company/leak-terms.txt"}
    for q in questions:
        for t in q["targets"]:
            if "file" in t:
                files.add(t["file"])
    docs = {f: Doc(root / f) for f in sorted(files)}
    changes = []
    for q in questions:
        value = answers.get(q["id"])
        if value is None:
            continue
        lines = value if isinstance(value, list) else [value]
        first = len(changes)
        # Leak terms go last, so a declined change never puts its name in the file. A declined field
        # writes no table row either: the row would name a second manager.
        for t in sorted(q["targets"], key=lambda t: t["kind"] == "leak_terms"):
            kind = t["kind"]
            if kind == "leak_terms":
                if not q.get("multi") and any(c.action == "kept" and c.new != "(row removed)"
                                              for c in changes[first:]):
                    continue
                part = t.get("part")
                names = [parts_of(x, 3)[part] for x in lines] if part is not None else lines
                if t.get("split"):
                    names = [n for x in names for n in re.split(r"[;,]", x)]
                op_leak_terms(docs["company/leak-terms.txt"], t, q["id"], names, changes)
                continue
            # A field the owner kept: its row in another table would name the declined answer.
            if kind in ("table_rows", "quarter_table") and not q.get("multi") \
                    and any(c.action == "kept" for c in changes[first:]):
                continue
            doc = docs[t["file"]]
            if not doc.exists:
                changes.append(Change(q["id"], t["file"], "", "missing", new="file not found"))
                continue
            if kind in ("field", "table_cell", "table_column", "line"):
                one = target_value(t, " ".join(lines))
                if one is None:
                    continue
                op = {"field": op_field, "table_cell": op_table_cell,
                      "table_column": op_table_column, "line": op_line}[kind]
                op(doc, t, q["id"], one, decide, changes)
            elif kind == "table_rows":
                if not q.get("multi"):
                    if any(c.action == "kept" for c in changes[first:]):
                        continue
                    for was in [parts_of(c.old, 2)[0] for c in changes[first:] if c.action == "replace"]:
                        if t.get("fill") and was.lower() != parts_of(lines[0], 2)[0].lower():
                            drop_fill(doc, t, q["id"], was, changes)
                op_table_rows(doc, t, q["id"], lines, decide, changes)
            elif kind == "quarter_table":
                one = target_value(t, " ".join(lines))
                rows = calendar_quarters(one or "", today)
                if rows:
                    op_table_rows(doc, t, q["id"], rows, decide, changes)
            elif kind == "numbered_list":
                op_numbered_list(doc, t, q["id"], lines, decide, changes)
            elif kind == "blocks":
                op_blocks(doc, t, q["id"], lines, changes)
            else:
                raise SystemExit(f"start.py: unknown target kind '{kind}' in question {q['id']}")
    return docs, changes


# ---------- interactive ----------

def ask(prompt):
    try:
        return input(prompt)
    except EOFError:
        return None


def no_company(answers):
    value = answers.get("company.name")
    return isinstance(value, str) and value.strip().lower() == "none"


def skipped_for_no_company(q):
    return q["id"] != "company.name" and q.get("group") in NO_COMPANY_SKIPS + NO_COMPANY_SKIPS_MORE


def ask_more(extra, answers):
    """One yes/no before the more-setup questions."""
    left = [q for q in extra if not (no_company(answers) and skipped_for_no_company(q))]
    if not left:
        return []
    print(f"\n== More setup ({len(left)} questions): quarters, channels, ticket rules, competitors,")
    print("   autonomy, writing taste, voice examples, decks, prototypes. Enter skips them all;")
    print("   run this script again any time to answer them.")
    got = ask("Answer them now? [y/N] ")
    return extra if got and got.strip().lower() in ("y", "yes") else []


def interview(questions, groups, docs, answers=None, start=0, total=None):
    answers = {} if answers is None else answers
    n = total or len(questions)
    group = None
    for k, q in enumerate(questions, start + 1):
        if no_company(answers) and skipped_for_no_company(q):
            answers[q["id"]] = None
            continue
        if q.get("group") != group:
            group = q.get("group")
            g = groups.get(group, {})
            print(f"\n== {g.get('title', group)}")
            if g.get("intro"):
                print(g["intro"])
        answers[q["id"]] = ask_one(q, k, n, current_value(docs, q))
    return answers


def list_questions(questions, groups, docs):
    """The questions as /start reads them: group, id, ask, example, and the value already filled."""
    out, group = [], None
    for q in questions:
        if q.get("group") != group:
            group = q.get("group")
            g = groups.get(group, {})
            out.append(f"\n== {g.get('title', group)}" + (f": {g['intro']}" if g.get("intro") else ""))
        now = current_value(docs, q)
        out.append(f"{q['id']}{' (multi)' if q.get('multi') else ''}: {q['ask']}"
                   + (f" e.g. {q['example']}" if q.get("example") else "") + (f" [now: {now}]" if now else ""))
    return "\n".join(out).strip()


def ask_one(q, k, n, now):
    print(f"\n[{k}/{n}] {q['ask']}")
    if q.get("example"):
        print(f"  e.g. {q['example']}")
    if now:
        print(f"  now: {now}  (Enter keeps it)")
    if not q.get("multi"):
        got = ask("> ")
        return normalize(q, got) if got is not None else None
    print("  One per line. An empty line ends the list; an empty first line skips.")
    lines = []
    while True:
        got = ask("> ")
        if got is None or not got.strip():
            break
        lines.append(got)
    return normalize(q, lines)


def show_answer(value):
    if value is None:
        return "(skipped)"
    if isinstance(value, list):
        return " | ".join(value)
    return value


def review(questions, answers):
    while True:
        print("\n== Review")
        for k, q in enumerate(questions, 1):
            print(f"  {k:>2}. {q['id']:<18} {show_answer(answers.get(q['id']))}")
        got = ask("\nType a number to change that answer, w to write, q to quit without writing: ")
        if got is None:
            return False
        got = got.strip().lower()
        if got == "w":
            return True
        if got == "q":
            return False
        if got.isdigit() and 1 <= int(got) <= len(questions):
            q = questions[int(got) - 1]
            answers[q["id"]] = ask_one(q, int(got), len(questions), None)


def interactive_decide(rel, where, old, new, qid):
    got = ask(f"\n  {rel} {where} already says '{old}'.\n  Replace it with '{new}'? [y/N] ")
    return bool(got) and got.strip().lower() in ("y", "yes")


# ---------- entry point ----------

def main(argv):
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root")
    p.add_argument("--questions")
    p.add_argument("--answers")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--no-intro", action="store_true")
    p.add_argument("--today")
    p.add_argument("--list", nargs="?", const="core", choices=["core", "more"])
    args = p.parse_args(argv)
    try:
        today = datetime.date.fromisoformat(args.today) if args.today else datetime.date.today()
    except ValueError:
        print(f"start.py: --today wants YYYY-MM-DD, got {args.today!r}", file=sys.stderr)
        return 2

    here = pathlib.Path(__file__).resolve().parents[2]
    root = pathlib.Path(args.root).resolve() if args.root else here
    if not (root / "company" / "COMPANY.md").is_file():
        print(f"start.py: {root} has no company/COMPANY.md; point --root at a brain", file=sys.stderr)
        return 2
    qpath = pathlib.Path(args.questions) if args.questions else root / "core" / "installer" / "questions.json"
    if not qpath.is_file():
        qpath = here / "core" / "installer" / "questions.json"
    if not qpath.is_file():
        print("start.py: core/installer/questions.json not found", file=sys.stderr)
        return 2
    groups, core, extra = load_questions(qpath)
    questions = core + extra
    by_id = {q["id"]: q for q in questions}

    if args.list:
        docs, _ = plan(root, questions, {}, lambda *a: False)
        print(list_questions(core if args.list == "core" else extra, groups, docs))
        return 0

    if not args.no_intro:
        print(INTRO)

    if args.answers:
        if not pathlib.Path(args.answers).is_file():
            print(f"start.py: answers file not found: {args.answers}", file=sys.stderr)
            return 2
        try:
            raw = json.loads(pathlib.Path(args.answers).read_text(encoding="utf-8-sig"))
            if not isinstance(raw, dict):
                raise ValueError("it holds no {...} object")
        except ValueError as err:
            print(f"start.py: {args.answers} is not valid JSON ({err})", file=sys.stderr)
            return 2
        if isinstance(raw.get("answers"), dict):
            raw = dict(raw["answers"], _overwrite=raw.get("_overwrite", raw.get("overwrite")))
        unknown = [k for k in raw if not k.startswith("_") and k not in by_id]
        if unknown:
            print(f"start.py: unknown question ids in answers: {', '.join(unknown)}", file=sys.stderr)
            return 2
        answers = {k: normalize(by_id[k], v) for k, v in raw.items() if k in by_id}
        allow = raw.get("_overwrite")

        def decide(rel, where, old, new, qid):
            return args.overwrite or allow is True or (
                isinstance(allow, list) and (qid in allow or f"{rel} {where}" in allow))
    else:
        if not sys.stdin.isatty():
            print("(stdin is not a terminal; reading answers line by line)")
        probe_docs, _ = plan(root, questions, {}, lambda *a: False)
        answers = interview(core, groups, probe_docs)
        more = ask_more(extra, answers)
        if more:
            interview(more, groups, probe_docs, answers, start=len(core), total=len(core) + len(more))
        questions = core + more
        if not review(questions, answers):
            print("\nQuit. Nothing written.")
            return 0
        decide = interactive_decide

    if no_company(answers):
        answers = {k: v for k, v in answers.items() if not skipped_for_no_company(by_id[k])}
        answers["company.name"] = "none"
        print("\nNo company: skipped the " + ", ".join(NO_COMPANY_SKIPS) + " questions and the company part"
              " of more setup (core/rules/no-company.md).")

    docs, changes = plan(root, questions, answers, decide, today)

    skipped = [q["id"] for q in questions if answers.get(q["id"]) is None]
    print("\n== Changes" + (" (dry run, nothing written)" if args.dry_run else ""))
    if changes:
        for c in changes:
            print(c.show())
    else:
        print("  none")
    if skipped:
        print(f"\nSkipped ({len(skipped)}): {', '.join(skipped)}")
    kept = [c for c in changes if c.action == "kept"]
    if kept and args.answers:
        print("Kept filled fields. To replace them, pass --overwrite, or list their places as printed "
              "(or their question ids, for every field of a question) in \"_overwrite\".")

    written = []
    if not args.dry_run:
        for rel, doc in docs.items():
            if doc.exists and doc.changed():
                with open(doc.path, "w", encoding="utf-8", newline="") as fh:
                    fh.write(doc.text())
                written.append(rel)
        print(f"\nWrote {len(written)} files" + (": " + ", ".join(written) if written else ""))
    else:
        would = [rel for rel, d in docs.items() if d.exists and d.changed()]
        print(f"\nWould write {len(would)} files" + (": " + ", ".join(would) if would else ""))
    if any(c.qid in ("company.name", "company.people", "me.name", "me.reports_to") and
           c.file.endswith("leak-terms.txt") and c.action == "add" for c in changes):
        print(("Names would go" if args.dry_run else "Names went") +
              " to company/leak-terms.txt: a shared copy of this brain must never hold them. Before"
              " you share one, move the list to local/leak-terms.txt (git ignores local/, and the leak"
              f" scan reads it), blank that file, commit, and share the copy {PY} core/scripts/share_copy.py"
              " makes: this folder's history keeps the names.")
    months = sorted({c.new[5:] for c in changes if c.file.endswith("leak-terms.txt") and c.action == "add"
                     and c.new.startswith("name:") and c.new[5:].strip().lower() in MONTH_NAMES})
    if months:
        said = months[0] if len(months) == 1 else ", ".join(months[:-1]) + " and " + months[-1]
        print(f"Named for a month: {said}. The leak scan counts every {said} as "
              + ("this person" if len(months) == 1 else "these people") + ", dates too (\"in May\", \"June 2026\");"
              " only a cell in a table column headed Month, Date, When, Due, Quarter or Period is skipped."
              f" Before you share, run {PY} core/scripts/selftest_checks.py leaks --share: it writes every hit to"
              " local/leak-hits.txt, one line each. Move each line you checked names nobody into"
              " local/leak-ok.txt; it accepts that exact line only, so a new or changed line shows again."
              " \"Loop in May\" and \"approved by June\" are people.")
    for line in end_report(docs, no_company(answers), args.dry_run):
        print(line)
    if not args.dry_run:
        make_config(root, here)
    print()
    print(DRY_NEXT if args.dry_run else NEXT_STEPS)
    return 0


def make_config(root, here):
    """Build brain.config.json, which the mods and core/scripts/gates.py read. Never fails the run."""
    script = root / "core" / "scripts" / "make_config.py"
    if not script.is_file():
        script = here / "core" / "scripts" / "make_config.py"
    cmd = [sys.executable, str(script), "--brain", str(root)]
    shown = f"{PY} {script} --brain {root}"
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as err:
        print(f"\nbrain.config.json not built ({err}). Run: {shown}")
        return False
    if r.returncode != 0:
        print(f"\nbrain.config.json not built (make_config exit {r.returncode}). Run: {shown}")
        for line in r.stderr.strip().splitlines():
            print("  " + line)
        return False
    print("\n" + (r.stdout.strip() or "make_config: done"))
    for line in r.stderr.strip().splitlines():
        if "is not one of" in line:   # an answer outside a setting's choices
            print("  " + line)
    return True


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
