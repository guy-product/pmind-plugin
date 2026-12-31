#!/usr/bin/env python3
"""Session reader: find the owner's corrections and stated rules in Claude Code transcripts.

Usage:
  corrections.py scan    --since YYYY-MM-DD [--projects DIR ...] [--brain DIR] [--json] [--all]
  corrections.py propose --since YYYY-MM-DD [--projects DIR ...] [--brain DIR] [--out PATH] [--today YYYY-MM-DD]
  corrections.py classify --text "owner message" [--prev "previous assistant reply"]
  corrections.py export  [--since YYYY-MM-DD] [--projects DIR ...] [--brain DIR] [--out PATH]
  corrections.py edits   --since YYYY-MM-DD [--brain DIR] [--rev REV] [--window DAYS] [--out PATH]
  corrections.py homes   [--projects DIR ...] [--brain DIR] [--out PATH]
  corrections.py apply   <draft> --pick 1,3,5 [--brain DIR] [--today YYYY-MM-DD] [--dry-run]
  corrections.py apply   --counts <draft> [--brain DIR] [--today YYYY-MM-DD] [--dry-run]

export is the input of the corrections job (core/scripts/jobs/prompts/corrections.md), where a model
labels each message: one JSON line per owner message since the date (default 30 days ago) with id,
session, ts (UTC), date (local, the calendar the rule files' dates use), text (first 600 chars), prev (the previous assistant reply, first 1200 chars) and skill
(the skill or command running in that session, or null), excerpt (the sentences of the whole message
that carry a correction or rule cue, with ... where text was left out; the message itself when short)
and recorded (the rule items that already quote this message, each with its Recurred dates), and applied
(the lessons its session recorded with `scores.py applied` and no `counted` line has scored yet: ref, rule,
skill, session), set on one message per session: the first from the record's date on while that skill runs,
else the first from that date; empty on the rest. A line recorded under a date, with no session id, joins that
day's first message of its skill. Sessions
the exclude list matches are left out whole. Default out: <brain>/local/corrections-export.jsonl
(git-ignored); `--out -` prints. export also writes corrections-homes.json next to it (see homes).
After the message lines, export adds the owner's edits since the same date (see edits), one line each
with kind "edit"; message lines carry no kind.

edits reads the brain's git history (the brain folder must be the top of its own repo; else none): a
commit with neither the `Co-Authored-By: Claude` nor the `Assistant: yes` trailer, in its message or its git
note, is the owner's own (with Claude Code's attribution setting off, a prepare-commit-msg hook that sees
CLAUDECODE=1 adds `Assistant: yes`; a note marks a commit already made); when it changes a
file whose last change before it was an assistant commit (with a trailer) at most --window days earlier
(default 14), that file is an edit record: kind "edit", id, file, date (the owner's commit day),
assistant_commit, assistant_date, owner_commit, owner_date, days, subject (the owner commit's first
line), hunks, before and after (the lines the owner removed and added, first 600 chars each). Skipped:
generated files (logs, local/, runs.md, scores.md, INDEX.md, MEMORY.md, done logs, data and image
files), binary diffs, whitespace-only changes and drafts the owner deleted. Default out: stdout as JSON
lines; the counts go to stderr.

homes lists every possible home with what it already holds: each `## ` item of the rule files and each
memory file (<projects dir>/memory/*.md, MEMORY.md left out), with its Recurred dates, every date it
names and the owner quotes in it. The judge checks a pick against it so a correction saved mid-session
is "already recorded", not a new Recurred date. Default out: <brain>/local/corrections-homes.json.

scan reads every session transcript (<projects dir>/*.jsonl) changed since the date, takes the
owner's typed messages (tool results, system reminders, task notifications, hook output, command
wrappers, continued-session summaries and pasted blocks are skipped), and labels each one
`rule` (a stated standing rule: "from now on", "always", "never"), `correction` (pushback on the
previous assistant reply: "no", "why", "I said", "too", "not", "again", "stop" after a long reply)
or `other`. --all prints the `other` lines too.

For each hit it proposes a home, in this order:
  recurred   a `## ` item of a rule file under <brain>/personal/rules/ (and config rulesRoots) whose
             words overlap the message: add today's date to its `Recurred:` line
  lesson     the lessons file of the skill or command that ran in that session (§ Skill rules
             Lessons file cells of COMPANY.md and PERSONAL.md, else core/skills/<skill>/lessons.md,
             else .claude/commands/lessons/<command>.md): a new line in the _learn.md format
             `<date> | <step> | <owner's words> | <rule it implies> | count 1 helpful 0 harmful 0 last <date>`;
             step is `<n>. <name>` of the skill's SKILL.md when exactly one step's name sits in the
             message, else `? (<skill>)`; the rule is a stated rule's own words, else `?`
  new rule?  nothing matched

propose writes drafts/<today>-corrections.md (-corrections-2.md and so on when a draft of today is there, the
corrections job's or its own): one ranked list for the owner to pick from. It
writes nothing else; the owner picks and `apply` writes the picks.

apply reads a corrections draft (propose's or the corrections job's) and applies the numbered picks
the owner named:
  Add `Recurred: <dates>` to <file> § <item>   the dates the item's `Recurred:` line lacks are appended
             to it (made under the item when missing), with a note naming the draft and pick; a
             date already in the list is never added twice. "§ <heading>, check N" puts the line
             under numbered check N of that heading
  New lesson in `<file>`: `<lesson line>`   a lesson in that file with the same rule (same words, or
             a stemmed word overlap of LESSON_DUP) gets count +1 and its last date moved up; else the
             line is appended (the file made with the _learn.md header when missing)
  memory files, any file outside the brain   printed "for the memory folder"; nothing touched
  New rule?  printed; nothing touched (the owner writes rules)
Every pick number must exist, once, before anything is written. It writes only the files the picks name
and prints every line it changed, before and after. --dry-run prints and writes nothing.

apply --counts reads the draft's Counts lines, `bump <ref> helpful|harmful session <id> because <...>` (ref
`<file>#<key>` as the export gives it, or `<file>:<line>`),
and runs each through scores.py bump, all on the owner's one yes for the draft (counts are bookkeeping, not
picks). A line counts only when that session's `applied` line names the lesson and no `counted` line has
scored the pair; each bump appends `<date> | counted | <ref> <verdict> | session <id>` to that run log, so a
rerun counts nothing twice. Each bump sets the lesson's `last` to the session's date (its applied line's
date), not the day of counting. Lines that fail are listed as skipped.

Projects dirs: --projects (repeatable), else config `corrections.projects` (a list), else
<Claude's folder>/projects/<slug of the brain folder> and .../<slug of the home folder>, Claude's folder being
CLAUDE_CONFIG_DIR when set, else ~/.claude.

Exclude list: a session whose owner messages or assistant replies mention any term is skipped
whole, quoted and pasted parts included. Terms come from the brain's leak terms (company/leak-terms.txt,
local/leak-terms.txt; each line's form as that file's header says: a whole word, a domain with its stem) plus
local/corrections-exclude.txt (one term per line, git-ignored, for the owner's private terms), matched as a
case-insensitive substring.

Exit 0 on success, 2 on bad arguments. Python 3.9+, standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import math
import os
import pathlib
import re
import sys
from collections import Counter, defaultdict

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import claude_config  # noqa: E402
DEFAULT_BRAIN = HERE.parents[1]

# ---- thresholds (tuned on the gold set; see the header of the score file) ----
LONG_REPLY = 600          # chars: a previous assistant reply this long makes a short pushback a correction
SHORT_MSG = 220           # chars: a pushback longer than this needs a strong cue
PASTE_LEN = 1500          # chars: a message this long is mostly pasted; only its first and last paragraph count
MIN_SHARED = 2           # distinct words a message must share with a rule item
MATCH_MIN = 0.30          # overlap score for a rule item to be the home
LESSON_WINDOW = 8         # owner messages after a skill or command ran that still belong to it
QUOTE_MAX = 300
EXPORT_TEXT = 600         # chars of the owner message in an export line
EXPORT_PREV = 1200        # chars of the previous assistant reply in an export line
EXCERPT_MAX = 300         # chars of a long message shown as its excerpt
QUOTE_MIN = 20            # chars a saved quote needs before it can mark a message as recorded
QUOTE_WORDS = 4           # words it needs: "what we want" or "stop opening" sit in many messages
QUOTE_FUZZ = 0.85         # share of a saved quote's characters that must line up with the message

SKIP_PREFIXES = (
    "<system-reminder", "<task-notification", "<local-command", "<command-stdout", "<command-stderr",
    "<user-prompt-submit-hook", "<artifact-content", "<bash-input", "<bash-stdout", "<bash-stderr",
    "This session is being continued", "[Image", "Caveat:", "[Request interrupted",
    "Base directory for this skill", "<tool-use", "<subagent", "Your response above was stopped",
)

# Rule cues: the owner states a standing rule.
RULE_PATTERNS = [
    r"\bfrom now on\b", r"\bgoing forward\b", r"\bin the future\b", r"\bfor next time\b", r"\bnext times?\b",
    r"\b(?:always|never)\b(?! (?:on|off|been|had|was)\b)", r"\bevery time\b", r"\beach time\b", r"\bwhenever\b",
    r"\bmake (?:it|this) a rule\b", r"\bas a rule\b", r"\bremember (?:that|to)\b", r"\bdon'?t ever\b",
    r"\bno more\b", r"\bby default\b", r"\bshould (?:always|never)\b",
]
STRONG_RULE = re.compile(r"\bfrom now on\b|\bgoing forward\b|\bmake (?:it|this) a rule\b", re.I)
# Strong correction cues: one is enough once the assistant has replied.
STRONG_CUES = [
    r"^\W*(?:no+|nope|nono|nah|wrong|stop|wait|hmm+|ugh|not|again|too)\b(?! (?:need|problem|worries|rush)\b)",
    r"^\W*why\b", r"\bwhy (?:did|do|does|is|are|would|didn'?t|not|are you|so)\b",
    r"\bi (?:said|asked|told you|meant)\b", r"^\W*(?:no,? )?i mean\b", r"\bnot what i\b", r"\bwhen i say\b",
    r"\bdid you not\b", r"\bdidn'?t you\b", r"\bwhere did\b", r"\bwho said\b", r"\bcome from\b",
    r"\byou (?:forgot|missed|broke|ignored|skipped|didn'?t|did not|keep)\b",
    r"\b(?:that|this|it|which)(?:'?s| is) not\b", r"\b(?:thats|its) not\b", r"\bis not (?:a|the|what|good|right|important|true|how)\b",
    r"\bthere (?:is|are)n'?t\b", r"\b(?:isn'?t|isnt) (?:good|very|right|correct|what|how|the|a)\b", r"\bthere (?:is|are) no\b",
    r"\btoo (?:much|long|many|wordy|verbose|short|big|small|dense|busy|high|low|slow|general|technical|complex|complicated|analytical|detailed|formal)\b",
    r"\boverly\b", r"\bstill (?:not|no|too|huge|dense|has|have|shows?|don'?t|doesn'?t|isn'?t|wrong|broken|see)\b", r"\bi still\b",
    r"(?<!i was )(?<!am i )(?<!if i'm )\bwrong\b", r"\bi(?:'?d| would) rather\b", r"\bwe(?:'?re| are|re) not\b",
    r"\bwe (?:dont|don'?t|do not) (?:need|want|do)\b", r"\bi (?:dont|don'?t|do not) (?:want|need|like)\b",
    r"\b(?:dont|don'?t|do not) (?:ask|add|make|change|say|put|touch|invent|guess|assume)\b",
    r"\b(?:unreadable|hideous|ugly|blocky|messy|cluttered|confusing|unclear|weird|wonky)\b",
    r"\bmuch (?:less|smaller|shorter|tighter|clearer|cleaner|faster)\b", r"\bvery very\b",
    r"\bnot (?:a|the) (?:solution|answer|point)\b", r"\bthat'?s not\b",
    r"\bnot (?:needed|necessary|helpful|right|correct|true|important|good|clear)\b", 
    r"\bshould (?:only|not|just|all)\b", r"\bshould (?:be|stay|say|look|have been)\b(?!.*\?)", r"\bshouldn'?t\b", r"\bactually\b", r"\bno need to say\b", r"\bkeeps\b", r"\b(?:you|we) (?:combined|mixed|merged|confused)\b", r"\bstill (?:in|int|there|on)\b", r"\bchange (?:it |\w+ )?back\b", r"\b(?:you can |please )?stop (?:\w+ing)\b",
]
# Weak cues: count only right after a long reply, in a short message.
WEAK_CUES = [r"\b(?:dont|don'?t)\b", r"\bnever\b", r"\btrim\b", r"\btighten\b", r"\brather\b", r"\bexactly\b", r"\bless\b"]
RULE_RE = re.compile("|".join(RULE_PATTERNS), re.I)
STRONG_RE = re.compile("|".join(STRONG_CUES), re.I)
WEAK_RE = re.compile("|".join(WEAK_CUES), re.I)
# A plain new ask or an approval: needs a strong cue to count.
ASK_START = re.compile(r"^\W*(?:ok(?:ay)?|great|thanks|thank you|perfect|nice|good|yes|yep|sure|go|do it|continue|lgtm|cool|done|"
                       r"can you|could you|can we|please|lets|let'?s|what (?:is|are|do|does|about|next)|how (?:do|does|can|much|many)|"
                       r"is there|are there|do we|open|show me|run|build|make|add|create|send)\b", re.I)
WEAK_MAX = 160

STOP = set("""a an the and or but if then so to of in on at by for with from into onto as is are was were be been being am
it its it's this that these those there here i me my mine you your yours we us our they them their he she his her him
do does did done doing have has had having can could would should will shall may might must not no yes ok okay
what why how when where who which whom whose all any some each every more most much many few lot lots just also only
very too again still than about up down out over under off now then once here there one two first last new old get got
make made let lets use used want need like see look show give go going went say said tell told ask asked know think
please thanks thank yeah yep nope hmm dont don't didnt didn't isnt isn't its im i'm youre you're thats that's whats what's
cant can't wont won't doesnt doesn't arent aren't wasnt wasn't""".split())

WORD = re.compile(r"[a-z][a-z0-9'-]{1,}")


def words(text: str) -> list:
    out = []
    for w in WORD.findall(text.lower()):
        w = w.strip("'-")
        if len(w) < 3 or w in STOP:
            continue
        # light stemming so "replies" meets "reply", "segments" meets "segment"
        for suf in ("ies", "ing", "ed", "es", "er", "en", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)] + ("y" if suf == "ies" else "")
                break
        out.append(w)
    return out


# ---------------------------------------------------------------- transcripts

def slug(path) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", str(pathlib.Path(path).resolve()))


def default_projects(brain: pathlib.Path) -> list:
    root = claude_config.claude_dir() / "projects"
    out = []
    for p in (brain, pathlib.Path.home()):
        d = root / slug(p)
        if d.is_dir() and d not in out:
            out.append(d)
    return out


def msg_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for c in content:
            if isinstance(c, dict) and c.get("type") == "text":
                parts.append(c.get("text") or "")
            elif isinstance(c, dict) and c.get("type") == "tool_result":
                return ""
        return "\n".join(parts)
    return ""


COMMAND_RE = re.compile(r"<command-name>/?([\w:.-]+)</command-name>")
ARGS_RE = re.compile(r"<command-args>(.*?)</command-args>", re.S)
SKILL_DIR_RE = re.compile(r"Base directory for this skill:\s*\S*?[\\/]skills[\\/]([\w.-]+)")


def clean_owner(text: str) -> str:
    """The owner's own words: drop fenced blocks, quoted lines and the middle of long pastes."""
    text = re.sub(r"(`{3,}).*?(\1|$)", " ", text, flags=re.S)
    text = re.sub(r"<pasted_content\b.*?(</pasted_content>|$)", " ", text, flags=re.S)
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith(">")]
    text = "\n".join(lines).strip()
    if len(text) > PASTE_LEN:
        paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
        if len(paras) >= 2:
            text = paras[0].strip()[:600] + "\n" + paras[-1].strip()[:600]
        else:
            text = text[:600]
    return text.strip()


def is_owner(d: dict, text: str) -> bool:
    if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
        return False
    origin = d.get("origin")
    if isinstance(origin, dict) and origin.get("kind") not in (None, "human"):
        return False
    if d.get("promptSource") not in (None, "typed", "queued"):
        return False
    if d.get("toolUseResult") is not None:
        return False
    t = text.lstrip()
    if not t:
        return False
    if t.startswith("<command-message>") or t.startswith("<command-name>"):
        return True
    return not t.startswith(SKIP_PREFIXES)


def read_session(path: pathlib.Path, since: str):
    """Yield the session as (owner messages with context, text for the exclude check)."""
    owner = []
    prev_reply = []          # assistant text since the last owner message
    last_reply = ""
    skill, skill_age = None, 99
    blob = []
    try:
        fh = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return [], ""
    with fh:
        for line in fh:
            if '"user"' not in line and '"assistant"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            typ = d.get("type")
            m = d.get("message") if isinstance(d.get("message"), dict) else {}
            content = m.get("content")
            if typ == "assistant" and not d.get("isSidechain"):
                for c in content if isinstance(content, list) else []:
                    if not isinstance(c, dict):
                        continue
                    if c.get("type") == "text":
                        prev_reply.append(c.get("text") or "")
                        blob.append(c.get("text") or "")
                    elif c.get("type") == "tool_use" and c.get("name") == "Skill":
                        s = (c.get("input") or {}).get("skill")
                        if s:
                            skill, skill_age = str(s).split(":")[-1], 0
                continue
            if typ != "user":
                continue
            text = msg_text(content)
            sm = SKILL_DIR_RE.search(text or "")
            if sm:
                skill, skill_age = sm.group(1), 0
            if not is_owner(d, text):
                continue
            ts = d.get("timestamp") or ""
            try:
                when = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
                date = when.date().isoformat()
            except ValueError:
                date = ""
            cm = COMMAND_RE.search(text)
            if cm:
                skill, skill_age = cm.group(1).split(":")[-1], 0
                am = ARGS_RE.search(text)
                text = am.group(1) if am else ""
            else:
                skill_age += 1
            reply = "\n".join(prev_reply).strip() or last_reply
            if prev_reply:
                last_reply = "\n".join(prev_reply).strip()
            prev_reply = []
            words_ = clean_owner(text)
            blob.append(text)        # as sent: a term in a quoted or pasted part counts too
            if not words_ or (date and date < since):
                continue
            owner.append({
                "session": path.stem, "uuid": d.get("uuid", ""), "date": date, "ts": ts, "text": words_,
                "prev": reply, "skill": skill if skill_age <= LESSON_WINDOW else None,
            })
    return owner, "\n".join(blob)


# ---------------------------------------------------------------- classify

def classify(text: str, prev: str = "") -> tuple:
    """Return (label, reason). Label: rule, correction or other."""
    t = text.strip()
    low = t.lower().replace("\u2019", "'")
    n = len(t)
    rm = RULE_RE.search(low)
    # "always" or "never" inside a question is usually a question about behaviour, not a rule
    if rm and (not low.rstrip().endswith("?") or STRONG_RULE.search(low)):
        return "rule", "rule cue: " + rm.group(0)
    if not prev.strip():
        return "other", "no reply before it"
    sm = STRONG_RE.search(low)
    if sm and n <= SHORT_MSG * 2:
        return "correction", "cue: " + sm.group(0).strip()
    long_prev = len(prev) >= LONG_REPLY
    wm = WEAK_RE.search(low)
    if wm and long_prev and n <= WEAK_MAX and "?" not in low and not ASK_START.search(low):
        return "correction", "after a long reply: " + wm.group(0).strip()
    return "other", ""



# ---------------------------------------------------------------- homes

def rule_roots(brain: pathlib.Path) -> list:
    """personal/rules plus config rulesRoots, each folder once (a root listed twice made every item twice)."""
    roots = [brain / "personal" / "rules"]
    try:
        for r in json.loads((brain / "brain.config.json").read_text(encoding="utf-8-sig")).get("rulesRoots", []):
            roots.append(brain / r)
    except (OSError, ValueError, AttributeError):
        pass
    out = []
    for r in roots:
        if r.resolve() not in [x.resolve() for x in out]:
            out.append(r)
    return out


def rule_items(brain: pathlib.Path) -> list:
    """Every `## M/` item, or `## ` item with a `Recurred:` line, of the rule files. Its words: the
    heading, the opening quote, every quoted owner line in it and its Recurred notes, since a new
    correction reads most like the owner's earlier words for the same rule."""
    items = []
    for root in rule_roots(brain):
        if not root.is_dir():
            continue
        for f in sorted(root.rglob("*.md")):
            if f.name.upper() == "INDEX.MD":
                continue
            try:
                text = f.read_text(encoding="utf-8-sig")
            except OSError:
                continue
            for sec in re.split(r"(?m)^(?=## )", text):
                if not sec.startswith("## "):
                    continue
                head = sec.splitlines()[0][3:].strip()
                rec = " ".join(re.findall(r"(?m)^Recurred:.*$", sec))
                if not head.startswith("M/") and not rec:
                    continue
                quotes = re.findall(r'"([^"\n]{8,400})"|\*"?([^*\n]{8,400})"?\*', sec)
                said = " ".join(x or y for x, y in quotes)
                key = " ".join([head.replace("M/", "").replace("-", " ")] * 2 + [said, rec])
                items.append({"file": f.relative_to(brain).as_posix(), "item": head,
                              "words": Counter(words(key)), "head": set(words(head.replace("M/", "").replace("-", " ")))})
    return items


def idf(items: list) -> dict:
    df = Counter()
    for it in items:
        df.update(set(it["words"]))
    n = max(len(items), 1)
    return {w: max(0.0, math.log((n - c + 0.5) / (c + 0.5) + 1)) for w, c in df.items()}


def best_item(text: str, items: list, weights: dict, k1: float = 1.2, b: float = 0.75):
    """BM25 of the message against each item, as a share of the best score the message could get.
    Needs MIN_SHARED distinct words in common."""
    q = set(words(text))
    if not q or not items:
        return None, 0.0
    avg = sum(sum(it["words"].values()) for it in items) / len(items)
    unseen = math.log(len(items) + 1.5)          # a word no item has weighs as much as the rarest
    top = sum(weights.get(w, unseen) for w in q) * (k1 + 1) or 1.0
    best, score = None, 0.0
    for it in items:
        dl = sum(it["words"].values()) or 1
        shared = [w for w in q if w in it["words"]]
        # a word of the item's own name counts twice toward the minimum
        if len(shared) + len(q & it.get("head", set())) < MIN_SHARED:
            continue
        s = 0.0
        for w in shared:
            tf = it["words"][w]
            s += weights.get(w, 0) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl / avg))
        s /= top
        if s > score:
            best, score = it, s
    return best, score


def lessons_file(brain: pathlib.Path, skill: str):
    """The lessons file of a skill or command of this brain, or None when the brain has no such skill
    (a plugin or built-in skill keeps no lessons here)."""
    import scores
    for cfg in (brain / "personal" / "PERSONAL.md", brain / "company" / "COMPANY.md"):
        try:
            text = cfg.read_text(encoding="utf-8-sig")
        except OSError:
            continue
        for ln in text.splitlines():
            cells = [c.strip() for c in scores.cells_of(ln)]
            if len(cells) >= 6 and scores.cell_path(cells[0]) == skill and scores.cell_path(cells[5]):
                return scores.cell_path(cells[5])      # with or without backticks, as scores.py reads it
    for layer in ("core", "personal", "company"):
        if (brain / layer / "skills" / skill / "SKILL.md").is_file():
            return f"{layer}/skills/{skill}/lessons.md"
    if (brain / ".claude" / "skills" / skill).is_dir():
        return f"core/skills/{skill}/lessons.md"
    if (brain / ".claude" / "commands" / f"{skill}.md").is_file():
        return f".claude/commands/lessons/{skill}.md"
    return None


def implied_rule(hit: dict) -> str:
    """The rule a lesson implies. A stated rule is its own rule; a correction gets an explicit ?, since the
    script cannot word a rule from a pushback without guessing."""
    if hit.get("label") == "rule":
        return re.sub(r"\s+", " ", hit["text"]).strip()[:200].replace("|", "/")
    return "?"


STEP_RE = re.compile(r"^(\d+)\.\s+\*\*(.+?)\.?\*\*")


def skill_steps(brain: pathlib.Path, skill: str) -> list:
    """[(number, name)] of the bold-named numbered steps of the skill's SKILL.md (or command file)."""
    for p in [brain / layer / "skills" / skill / "SKILL.md" for layer in ("core", "personal", "company")] + \
             [brain / ".claude" / "commands" / f"{skill}.md"]:
        if p.is_file():
            try:
                text = p.read_text(encoding="utf-8-sig")
            except OSError:
                return []
            return [(m.group(1), m.group(2).strip()) for m in map(STEP_RE.match, text.splitlines()) if m]
    return []


def step_for(hit: dict, brain: pathlib.Path) -> str:
    """The skill step a lesson belongs to, as `<n>. <name>`: the one step whose name words all sit in the
    message; else `?` with the skill, since picking a step from a pushback is a guess."""
    skill = hit.get("skill") or ""
    msg = set(words(hit["text"]))
    fits = [(n, name) for n, name in skill_steps(brain, skill) if (w := set(words(name))) and w <= msg]
    if len(fits) == 1:
        return f"{fits[0][0]}. {fits[0][1]}"
    return f"? ({skill})" if skill else "?"


def home_for(hit: dict, brain: pathlib.Path, items: list, weights: dict) -> dict:
    best, score = best_item(hit["text"], items, weights)
    if best and score >= MATCH_MIN:
        return {"kind": "recurred", "target": f"{best['file']} § {best['item']}", "score": round(score, 2)}
    target = lessons_file(brain, hit["skill"]) if hit.get("skill") else None
    if target:
        return {"kind": "lesson", "target": target, "score": round(score, 2), "skill": hit["skill"]}
    return {"kind": "new rule?", "target": "", "score": round(score, 2)}


# ---------------------------------------------------------------- what each home already holds

DATE_RE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
# any length, so a short quote ("Shorter") still pairs its own marks; short ones are dropped after
SAID_RE = re.compile(r'"([^"\n]{1,600})"|\u201c([^\u201d\n]{1,600})\u201d')


def norm(text: str) -> str:
    """Lower case, letters and digits only, single spaces: a saved quote and the message it came from
    differ in punctuation, quotes and case."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", text.lower().replace("\u2019", "'").replace("'", ""))).strip()


APPLY_NOTE = re.compile(r"\(applied \d{4}-\d\d-\d\d, [^()]*\)")    # apply's own note: the days it ran, no correction


def home_record(file: str, item: str, body: str) -> dict:
    rec = re.findall(r"(?m)^\W*Recurred:.*$", body)
    return {"file": file, "item": item,
            "recurred": sorted({d for ln in rec for d in list_dates(ln)}),
            "dates": sorted(set(DATE_RE.findall(APPLY_NOTE.sub("", body)))),
            "quotes": [q for q in (x or y for x, y in SAID_RE.findall(body)) if len(q) >= 8]}


def memory_dirs(projects: list) -> list:
    return [pathlib.Path(p) / "memory" for p in projects if (pathlib.Path(p) / "memory").is_dir()]


def known_homes(brain: pathlib.Path, mem_dirs: list) -> list:
    """Every home a pick can name, with its Recurred dates, the dates it names and its owner quotes:
    each `## ` item of the rule files, of the lessons files and stress checks files (a correction saved
    mid-session often lands there), and each memory file."""
    out = []
    files = []
    for root in rule_roots(brain):
        if root.is_dir():
            files += [(f, True) for f in sorted(root.rglob("*.md")) if f.name.upper() != "INDEX.MD"]
    for pat in ("*/lessons/*.md", "*/stress/checks/*.md", "*/skills/*/lessons.md", ".claude/commands/lessons/*.md"):
        files += [(f, False) for f in sorted(brain.glob(pat))]
    seen = set()
    for f, is_rule in files:
        if f.resolve() in seen:
            continue
        seen.add(f.resolve())
        try:
            text = f.read_text(encoding="utf-8-sig")
        except OSError:
            continue
        rel = f.relative_to(brain).as_posix()
        for sec in re.split(r"(?m)^(?=## )", text):
            if sec.startswith("## "):
                out.append(home_record(rel, sec.splitlines()[0][3:].strip(), sec))
            elif not is_rule and SAID_RE.search(sec):     # a lessons file of plain lines: one item
                out.append(home_record(rel, f.stem, sec))
    for d in mem_dirs:
        for f in sorted(pathlib.Path(d).glob("*.md")):
            if f.name.upper() == "MEMORY.MD":
                continue
            try:
                text = f.read_text(encoding="utf-8-sig")
            except OSError:
                continue
            m = re.search(r"(?m)^name:[ \t]*(.+)$", text)
            body = re.sub(r"(?s)^---.*?\n---\n", "", text)
            out.append(home_record(f"memory/{f.name}", (m.group(1).strip() if m else f.stem), body))
    for h in out:
        # a quote cut with ... is several pieces, each matched on its own
        pieces = [norm(x) for q in h["quotes"] for x in re.split(r"\.\.\.|\u2026", q)]
        h["_norm"] = [n for n in pieces if len(n) >= QUOTE_MIN and len(n.split()) >= QUOTE_WORDS]
        h["_words"] = set(" ".join(h["_norm"]).split())
    return out


def quote_matches(q: str, msg: str) -> bool:
    """A saved quote (normalized) came from this message (normalized): it sits in it, the message sits
    in it, or with typos fixed most of its characters still line up in order."""
    if q in msg or (len(msg) >= QUOTE_MIN and msg in q):
        return True
    if len(q) < 20:
        return False
    # only runs of 4 or more characters count, and they must sit close together in the message:
    # scattered single letters of a long message line up with any short quote
    sm = difflib.SequenceMatcher(None, q, msg, autojunk=False)
    blocks = [b for b in sm.get_matching_blocks() if b.size >= 4]
    if not blocks:
        return False
    span = blocks[-1].b + blocks[-1].size - blocks[0].b
    return sum(b.size for b in blocks) >= QUOTE_FUZZ * len(q) and span <= 1.6 * len(q)


def recorded_in(text: str, homes: list) -> list:
    """The homes that already quote this message, each with its Recurred dates."""
    msg = norm(text)
    if len(msg) < QUOTE_MIN:
        return []
    mw = set(msg.split())
    out = []
    for h in homes:
        if len(mw & h["_words"]) < 2:
            continue
        for q in h["_norm"]:
            if len(set(q.split()) & mw) >= 2 and quote_matches(q, msg):
                out.append({"home": f"{h['file']} \u00a7 {h['item']}", "recurred": h["recurred"]})
                break
    return out


def public_homes(homes: list) -> list:
    return [{k: v for k, v in h.items() if not k.startswith("_")} for h in homes]


# ---------------------------------------------------------------- excerpt

SENT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
# quality verdicts that mark the corrected sentence of a long message, on top of the classify cues
VERDICT_RE = re.compile(r"\b(?:slop\w*|garbage|worse|hideous|terrible|not good|isn'?t good|isnt good|doesn'?t give value|doesnt give value)\b", re.I)


def excerpt(text: str, limit: int = EXCERPT_MAX) -> str:
    """The part of a long message that carries the correction: its sentences with a correction or rule
    cue, ... where text was left out. A short message is itself; one with no cue is its opening."""
    t = re.sub(r"[ \t]+", " ", text).strip()
    if len(re.sub(r"\s+", " ", t)) <= limit:
        return re.sub(r"\s+", " ", t)
    spans, pos = [], 0
    for part in SENT_RE.split(t):
        start = t.find(part, pos)
        spans.append((start, start + len(part)))
        pos = start + len(part)
    def cue(s):
        low = s.lower().replace("\u2019", "'")
        return RULE_RE.search(low) or STRONG_RE.search(low) or VERDICT_RE.search(low) or WEAK_RE.search(low)
    picked = []
    for a, b in spans:
        m = cue(t[a:b])
        if not m:
            continue
        if b - a > limit:            # one long run-on sentence: a window around the cue
            mid = a + m.start()
            a = max(a, mid - limit // 3)
            b = min(b, a + limit)
            while a > 0 and t[a - 1].isalnum():
                a += 1
            while b < len(t) and t[b - 1].isalnum() and t[b].isalnum():
                b -= 1
        if sum(y - x for x, y in picked) + (b - a) > limit and picked:
            break
        picked.append((a, b))
    if not picked:
        cut = t[:limit].rsplit(" ", 1)[0]
        return re.sub(r"\s+", " ", cut) + " ..."
    out, last = [], 0
    for a, b in picked:
        out.append(("... " if a > last else "") + re.sub(r"\s+", " ", t[a:b]).strip())
        last = b
    return " ".join(out) + (" ..." if last < len(t.rstrip()) else "")


# ---------------------------------------------------------------- run

def term_regex(line: str, whole: bool = True):
    """One leak-terms line as a regex: whole word, any case; `case:` exact case; `name:` a person;
    several words match across any gap; a domain (acme.io) also by its stem, as the leak scan reads it;
    `re:` lines are used as written. whole=False (corrections-exclude.txt): anywhere, inside a word too."""
    flags = re.I
    if "." in line and " " not in line:
        import selftest_checks
        if selftest_checks.domain_stem(line):
            return selftest_checks.term_regex(line)
    if line.startswith("re:"):
        try:
            return re.compile(line[3:], re.I)
        except re.error:
            return None
    if line.startswith("case:"):
        line, flags = line[5:], 0
    elif re.match(r"^[a-z]+:", line):
        line = line.split(":", 1)[1]
    parts = [re.escape(w) for w in re.split(r"\s+", line.strip()) if w]
    if not parts:
        return None
    body = r"[\s_./-]*".join(parts)
    return re.compile(r"(?<![A-Za-z0-9])" + body + r"(?![A-Za-z0-9])" if whole else body, flags)


def exclude_terms(brain: pathlib.Path) -> list:
    terms = []
    for p in (brain / "company" / "leak-terms.txt", brain / "local" / "leak-terms.txt",
              brain / "local" / "corrections-exclude.txt"):
        try:
            lines = p.read_text(encoding="utf-8-sig").splitlines()
        except OSError:
            continue
        for ln in lines:
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            rx = term_regex(ln, whole=p.name != "corrections-exclude.txt")
            if rx:
                terms.append(rx)
    return terms


def config_projects(brain: pathlib.Path):
    try:
        cfg = json.loads((brain / "brain.config.json").read_text(encoding="utf-8-sig"))
        p = (cfg.get("corrections") or {}).get("projects")
        return [pathlib.Path(os.path.expanduser(x)) for x in p] if p else None
    except (OSError, ValueError, AttributeError):
        return None


def scan(since: str, projects: list, brain: pathlib.Path, keep_all=False) -> tuple:
    terms = exclude_terms(brain)
    items = rule_items(brain)
    weights = idf(items)
    homes = known_homes(brain, memory_dirs(projects))
    cutoff = dt.datetime.fromisoformat(since).timestamp()
    hits, skipped, sessions = [], 0, 0
    for proj in projects:
        for f in sorted(pathlib.Path(proj).glob("*.jsonl")):
            try:
                if f.stat().st_mtime < cutoff:
                    continue
            except OSError:
                continue
            owner, blob = read_session(f, since)
            if not owner:
                continue
            if any(t.search(blob) for t in terms):
                skipped += 1
                continue
            sessions += 1
            for h in owner:
                label, why = classify(h["text"], h["prev"])
                h["label"], h["why"] = label, why
                if label == "other" and not keep_all:
                    continue
                if label != "other":
                    h["home"] = home_for(h, brain, items, weights)
                    if h["home"]["kind"] == "lesson":
                        h["step"] = step_for(h, brain)
                    h["recorded"] = recorded_in(h["text"], homes)
                hits.append(h)
    return hits, {"sessions": sessions, "excluded": skipped, "terms": len(terms)}


def export_rows(since: str, projects: list, brain: pathlib.Path, homes: list = None) -> tuple:
    """Every owner message since the date, oldest session file first, for the model judge. Same reader
    and exclude list as scan; no regex labels. Each row carries its excerpt and the homes that already
    quote it."""
    terms = exclude_terms(brain)
    if homes is None:
        homes = known_homes(brain, memory_dirs(projects))
    uses = lesson_uses(brain)
    cutoff = dt.datetime.fromisoformat(since).timestamp()
    rows, skipped, sessions = [], 0, 0
    for proj in projects:
        for f in sorted(pathlib.Path(proj).glob("*.jsonl")):
            try:
                if f.stat().st_mtime < cutoff:
                    continue
            except OSError:
                continue
            owner, blob = read_session(f, since)
            if not owner:
                continue
            if any(t.search(blob) for t in terms):
                skipped += 1
                continue
            sessions += 1
            for h in owner:
                rows.append({"id": f"{h['session'][:8]}-{h['uuid'][:8]}", "session": h["session"], "ts": h["ts"], "date": h["date"],
                             "text": h["text"][:EXPORT_TEXT], "prev": h["prev"][:EXPORT_PREV], "skill": h["skill"],
                             "excerpt": excerpt(h["text"]), "recorded": recorded_in(h["text"], homes), "applied": []})
    rows.sort(key=lambda r: r["ts"])
    join_applied(rows, uses)
    return rows, {"sessions": sessions, "excluded": skipped, "messages": len(rows)}


EDIT_WINDOW = 14          # days: an owner commit this soon after the assistant's commit of a file is an edit of its draft
EDIT_EXCERPT = 600        # chars of the before and after lines in an edit record
ASSISTANT_RE = re.compile(r"^\s*Co-Authored-By:\s*Claude\b|^Assistant:[ \t]*yes[ \t]*$|Generated with \[?Claude Code", re.I | re.M)
# generated, scored or logged files, never an owner's edit of a draft: run logs, scores, data, images, indexes
EDIT_SKIP = re.compile(r"(?:^|/)(?:logs?|local|\.git|evals/results)/|(?:^|/)(?:runs|scores|INDEX|MEMORY|done-log[^/]*)\.md$"
                       r"|\.(?:jsonl?|log|lock|csv|tsv|png|jpe?g|gif|webp|svg|pdf|zip|pptx|docx|xlsx)$", re.I)


def git(brain: pathlib.Path, *args) -> str:
    import subprocess
    # quotepath off: a name with a letter past ASCII comes back as it is, not quoted with \303\251
    r = subprocess.run(["git", "-C", str(brain), "-c", "core.quotepath=off", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""


def git_root(brain: pathlib.Path) -> bool:
    """True when the brain folder is the top of its own git repo (a folder inside another repo is not)."""
    top = git(brain, "rev-parse", "--show-toplevel").strip()
    if not top:
        return False
    try:
        return pathlib.Path(top).resolve() == brain.resolve()
    except OSError:
        return False


def git_commits(brain: pathlib.Path, since: str, rev: str = "HEAD", window: int = EDIT_WINDOW) -> list:
    """Non-merge commits from `window` days before the date on, oldest first: hash, date (the commit's own
    day), subject, assistant (an assistant trailer is in the message or its note), files [(status, path, old path)]."""
    start = (dt.date.fromisoformat(since) - dt.timedelta(days=window)).isoformat()
    out = git(brain, "log", rev, "--no-merges", "--reverse", f"--since={start}T00:00:00", "-M", "--name-status",
              "--date=format:%Y-%m-%d", "--format=%x1e%H%x1f%ad%x1f%B%n%N%x1d")
    commits = []
    for rec in out.split("\x1e")[1:]:
        head, _, files = rec.partition("\x1d")
        h, d, body = (head.split("\x1f", 2) + ["", ""])[:3]
        fl = []
        for line in files.strip().splitlines():
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0]:
                st = parts[0][0]
                fl.append((st, parts[-1], parts[1] if st in "RC" and len(parts) == 3 else parts[-1]))
        commits.append({"hash": h, "date": d, "subject": body.strip().splitlines()[0] if body.strip() else "",
                        "assistant": bool(ASSISTANT_RE.search(body)), "files": fl})
    return commits


def diff_sides(brain: pathlib.Path, commit: str, path: str, old: str) -> tuple:
    """(removed lines, added lines, hunks) of one file in one commit, None when the diff is binary."""
    num = git(brain, "diff", "--numstat", "-M", f"{commit}^", commit, "--", old, path)
    if num.startswith("-\t-"):
        return None
    text = git(brain, "diff", "-U0", "-M", f"{commit}^", commit, "--", old, path)
    before, after, hunks, head = [], [], 0, True      # head: the file header, ---/+++ lines, up to the first @@
    for line in text.splitlines():
        if line.startswith("diff --git "):
            head = True
        elif line.startswith("@@"):
            head = False
            hunks += 1
        elif head:
            continue
        elif line.startswith("-"):
            before.append(line[1:])
        elif line.startswith("+"):
            after.append(line[1:])
    return before, after, hunks


def cut(lines: list, limit: int = EDIT_EXCERPT) -> str:
    text = "\n".join(lines).strip()
    return text if len(text) <= limit else text[:limit - 3].rstrip() + "..."


def edit_rows(since: str, brain: pathlib.Path, rev: str = "HEAD", window: int = EDIT_WINDOW) -> tuple:
    """The owner's edits of the assistant's drafts, from git history: a commit without an assistant trailer
    (the owner's own) that changes a file whose last change before it was an assistant commit (with
    one) at most `window` days earlier. One record per file: kind "edit", the before and after lines
    of the owner's diff, both commits and dates. Skipped and counted: generated files (EDIT_SKIP), binary
    diffs, whitespace-only changes, and drafts the owner deleted."""
    stats = {"owner_commits": 0, "edits": 0, "skipped_generated": 0, "skipped_binary": 0, "skipped_deleted": 0,
             "skipped_whitespace": 0}
    if not git_root(brain):
        return [], stats
    last = {}                  # path -> the last commit that touched it
    rows = []
    for c in git_commits(brain, since, rev, window):
        owner = not c["assistant"] and c["date"] >= since
        if owner:
            stats["owner_commits"] += 1
        for st, path, old in c["files"]:
            prev = last.get(old)
            if owner and prev and prev["assistant"] and st in "MRD":
                days = (dt.date.fromisoformat(c["date"]) - dt.date.fromisoformat(prev["date"])).days
                if 0 <= days <= window:
                    if st == "D":
                        stats["skipped_deleted"] += 1
                    elif EDIT_SKIP.search(path):
                        stats["skipped_generated"] += 1
                    else:
                        sides = diff_sides(brain, c["hash"], path, old)
                        if sides is None:
                            stats["skipped_binary"] += 1
                        elif "\n".join(sides[0]).split() == "\n".join(sides[1]).split() or not (sides[0] or sides[1]):
                            stats["skipped_whitespace"] += 1
                        else:
                            before, after, hunks = sides
                            rows.append({"kind": "edit", "id": f"edit-{c['hash'][:8]}-{len(rows) + 1}", "file": path,
                                         "date": c["date"], "assistant_commit": prev["hash"][:10],
                                         "assistant_date": prev["date"], "owner_commit": c["hash"][:10],
                                         "owner_date": c["date"], "days": days, "subject": c["subject"],
                                         "hunks": hunks, "before": cut(before), "after": cut(after)})
            if st == "D":
                last.pop(path, None)
            else:
                if old != path:
                    last.pop(old, None)
                last[path] = c
    stats["edits"] = len(rows)
    return rows, stats


def scores_brain(brain: pathlib.Path):
    import scores
    return scores, scores.Brain(brain, dt.date.today(), scores.DEFAULT_MONTHS, pathlib.Path("."))


def lesson_uses(brain: pathlib.Path) -> list:
    """The lessons runs recorded as applied (scores.py applied) and not yet counted: one dict per (session,
    lesson) with its skill and the lesson's rule cell as the file holds it now."""
    scores, b = scores_brain(brain)
    recs, counted = scores.applied_records(b)
    out, seen = [], set()
    for rec in recs:
        if not rec["session"]:
            continue
        for ref in rec["refs"]:
            key = (rec["session"], ref)
            if key in counted or key in seen:
                continue
            seen.add(key)
            try:
                _lines, line = scores.lesson_at(*scores.parse_ref(b, ref))
                rule = [c.strip() for c in line.split("|")][3]
            except scores.Usage:
                continue
            out.append({"session": rec["session"], "skill": rec["skill"], "date": rec["date"], "ref": ref,
                        "rule": rule[:200]})
    return out


def join_applied(rows: list, uses: list) -> None:
    """Put each applied lesson on one owner message of its session, so the export stays small: the first
    message from the record's date on while that skill runs, else the first from that date on. A lesson recorded
    under a date (no session id) joins that day's first message of its skill in any session."""
    for u in uses:
        by_id = [r for r in rows if r["session"] == u["session"] and r["date"] >= u["date"]]
        by_day = [r for r in rows if u["session"] == r["date"] and u["skill"] and r["skill"] == u["skill"]]
        cands = by_id or by_day
        anchor = next((r for r in cands if r["skill"] == u["skill"]), cands[0] if by_id else None)
        if anchor is not None:
            anchor["applied"].append({k: u[k] for k in ("ref", "rule", "skill", "session")})


def quote(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    return t if len(t) <= QUOTE_MAX else excerpt(t, QUOTE_MAX)


# ---------------------------------------------------------------- apply the owner's picks

PICK_RE = re.compile(r"^(\d+)\.\s+(.*)$")
RECUR_PICK = re.compile(r"Add `Recurred:\s*([^`]*)`\s+to\s+(.*?)(?:\s+\|\s|\s*$)")
LESSON_PICK = re.compile(r"New lesson in `([^`]+)`:\s*`(\d{4}-\d{2}-\d{2}\s*\|.*?\|\s*count\s+\d+[^`]*)`")
TARGET_RE = re.compile(r"^`?([^`\u00a7]+?\.md)`?\s*\u00a7\s*(.+)$")
HEAD_RE = re.compile(r"^(#{2,4})\s+(.+?)\s*$")
NUMBERED_RE = re.compile(r"^\s*(?:-\s*)?([A-Za-z]{0,3}\d+)\.\s+\S")
SUB_ITEM = re.compile(r"^,?\s*check\s+([A-Za-z]{0,3}\d+)\b", re.I)
LESSON_DUP = 0.5          # stemmed word overlap of two rule cells that makes them one rule (scores.py LESSON_DUP)
LESSON_HEAD = ("# Lessons: {skill}\n\n<!-- <date> | <step> | <what happened, the owner's words verbatim> | "
               "<rule it implies> | count N helpful H harmful M last YYYY-MM-DD [in skill] -->\n\n")


def list_dates(line: str) -> list:
    """The dates of a `Recurred:` line's own list, not dates inside a parenthesized note (scores.py reads it
    the same way)."""
    prev = None
    while prev != line:
        prev, line = line, re.sub(r"\([^()]*\)", "", line)
    return DATE_RE.findall(line)


CLOSING_RE = re.compile(r"^\W*(?:Already recorded|Task only)\b", re.I)    # with or without a heading mark or bold


def read_pick_lines(draft: str) -> tuple:
    """({number: pick text}, numbers used twice) for the numbered picks of a corrections draft, before its
    "Already recorded" list."""
    picks, twice = {}, set()
    for ln in draft.splitlines():
        if CLOSING_RE.match(ln):
            break
        m = PICK_RE.match(ln)
        if m:
            n = int(m.group(1))
            if n in picks:
                twice.add(n)
            picks.setdefault(n, m.group(2))
    return picks, twice


def classify_pick(text: str) -> dict:
    """What one pick asks: recurred (file, item, dates), memory, lesson (file, line), new rule, or unknown."""
    m = LESSON_PICK.search(text)
    if m:
        return {"kind": "lesson", "file": m.group(1).strip(), "line": m.group(2).strip()}
    m = RECUR_PICK.search(text)
    if m:
        dates = sorted(set(DATE_RE.findall(m.group(1))))
        target = m.group(2).strip()
        if target.lower().startswith("memory") or ".claude/projects" in target or not TARGET_RE.match(target):
            return {"kind": "memory", "target": target, "dates": dates}
        t = TARGET_RE.match(target)
        return {"kind": "recurred", "file": t.group(1).strip(), "rest": t.group(2).strip(), "dates": dates}
    if re.match(r"^new rule\??", text.strip(), re.I):
        return {"kind": "new rule"}
    return {"kind": "unknown"}


def inside(brain: pathlib.Path, rel: str):
    """The file a pick names, when it sits inside the brain; else None."""
    p = (brain / rel).resolve()
    try:
        p.relative_to(brain.resolve())
    except ValueError:
        return None
    return p


def find_item(lines: list, rest: str):
    """(heading index, section end, sub-item id or None) of the `## ` item a pick names: the longest heading
    the pick's text starts with; the rest may name a numbered check under it ("Reader checks, check 13")."""
    best = None
    for i, ln in enumerate(lines):
        h = HEAD_RE.match(ln.rstrip("\r\n"))
        if not h:
            continue
        name = h.group(2)
        if rest == name or (rest.startswith(name) and rest[len(name)] in " ,(;:"):
            if best is None or len(name) > len(best[1]):
                best = (i, name, len(h.group(1)))
    if best is None:
        return None
    i, name, level = best
    end = len(lines)
    for j in range(i + 1, len(lines)):
        h = HEAD_RE.match(lines[j].rstrip("\r\n")) or re.match(r"^(#)\s", lines[j])
        if h and len(h.group(1)) <= level:
            end = j
            break
    sub = SUB_ITEM.match(rest[len(name):].strip())
    return i, end, (sub.group(1) if sub else None)


def eol_of(lines: list) -> str:
    return "\r\n" if lines and lines[0].endswith("\r\n") else "\n"


def add_recurred(lines: list, rest: str, dates: list, note: str):
    """Add the dates the item lacks to its `Recurred:` line (made when missing). Returns (changes, reason):
    changes is a list of (line number, before or None, after); reason says why nothing changed."""
    found = find_item(lines, rest)
    if not found:
        return [], "no such item in the file"
    start, end, sub = found
    nl = eol_of(lines)
    if sub:
        at = next((k for k in range(start + 1, end) if (m := NUMBERED_RE.match(lines[k])) and m.group(1) == sub), None)
        if at is None:
            return [], f"no check {sub} under that heading"
        stop = at + 1
        while stop < end and lines[stop].strip() and not NUMBERED_RE.match(lines[stop]) and not HEAD_RE.match(lines[stop]):
            stop += 1
        rec = [k for k in range(at + 1, stop) if lines[k].lstrip().startswith("Recurred:")]
        # the item's own continuation indent ("   Source: ..."), else the width of its number
        cont = [lines[k] for k in range(at + 1, stop) if lines[k].strip()]
        indent = (cont[0][: len(cont[0]) - len(cont[0].lstrip())] if cont else
                  " " * (len(lines[at]) - len(lines[at].lstrip()) + len(NUMBERED_RE.match(lines[at]).group(1)) + 2))
        insert_at, block = stop, []
    else:
        # the item's own text, before its first subheading: scores.py counts a line under ### for that heading
        end = next((k for k in range(start + 1, end) if HEAD_RE.match(lines[k].rstrip("\r\n"))), end)
        rec = [k for k in range(start + 1, end) if lines[k].startswith("Recurred:")]
        indent = ""
        last = end - 1
        while last > start and not lines[last].strip():
            last -= 1
        insert_at, block = last + 1, [nl]
    have = set()
    for k in rec:
        have.update(list_dates(lines[k]))
    new = [d for d in dates if d not in have]
    if not new:
        return [], "every date is already on its Recurred line"
    if rec:
        k = rec[-1]
        body = lines[k].rstrip("\r\n")
        after = f"{body}, {', '.join(new)} ({note})"
        before = body
        lines[k] = after + (lines[k][len(body):] or nl)
        return [(k + 1, before, after)], ""
    after = f"{indent}Recurred: {', '.join(new)} ({note})"
    add = block + [after + nl]
    if insert_at < len(lines) and HEAD_RE.match(lines[insert_at]) and not sub:
        add.append(nl)
    if insert_at > 0 and not lines[insert_at - 1].endswith(("\n", "\r")):
        lines[insert_at - 1] += nl
    lines[insert_at:insert_at] = add
    return [(insert_at + len(block) + 1, None, after)], ""


def lesson_cells(line: str):
    cells = [c.strip() for c in line.split("|")]
    if len(cells) < 5 or not DATE_RE.fullmatch(cells[0]) or not re.search(r"\bcount\s+\d+", cells[-1]):
        return None
    return cells


def same_rule(a: str, b: str) -> bool:
    """Two lessons' rule cells are one rule: the same words, or a stemmed word overlap of LESSON_DUP or more.
    A rule left as ? or a placeholder matches nothing."""
    if not a or not b or a.strip("? ") == "" or b.strip("? ") == "" or a.startswith("<") or b.startswith("<"):
        return False
    if norm(a) == norm(b):
        return True
    wa, wb = set(words(a)), set(words(b))
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= LESSON_DUP


def raised(line: str, when: str) -> str:
    """The lesson line with count raised by 1 and last set to `when` when that is later; nothing else changes."""
    head, tail = line.rsplit("|", 1)
    tail = re.sub(r"\bcount\s+(\d+)", lambda m: f"count {int(m.group(1)) + 1}", tail, count=1)
    lm = re.search(r"\blast\s+(\d{4}-\d{2}-\d{2})", tail)
    if lm:
        if when > lm.group(1):
            tail = tail[: lm.start(1)] + when + tail[lm.end(1):]
    else:
        tail = tail.rstrip() + f" last {when}"
    return head + "|" + tail


def add_lesson(lines: list, line: str):
    """Raise the count of the lesson with the same rule, else append the line. Returns (changes, reason)."""
    new = lesson_cells(line)
    if not new:
        return [], "not a lesson line (<date> | <step> | <words> | <rule> | count N ...)"
    nl = eol_of(lines)
    for k, ln in enumerate(lines):
        old = lesson_cells(ln.rstrip("\r\n"))
        if old and same_rule(old[3], new[3]):
            body = ln.rstrip("\r\n")
            after = raised(body, new[0])
            lines[k] = after + (ln[len(body):] or nl)
            return [(k + 1, body, after)], ""
    if lines and not lines[-1].endswith(("\n", "\r")):
        lines[-1] += nl
    lines.append(line + nl)
    return [(len(lines), None, line)], ""


def skill_of(rel: str) -> str:
    parts = pathlib.PurePosixPath(rel).parts
    if "skills" in parts and parts[-1] == "lessons.md":
        return parts[parts.index("skills") + 1]
    return pathlib.PurePosixPath(rel).stem


APPLIED_NOTE = re.compile(r"^<!-- applied (\d{4}-\d{2}-\d{2}), lesson picks: ([\d, ]+) -->\s*$", re.M)


def applied_lessons(draft: str) -> dict:
    """{pick number: date} of the lesson picks the draft's own notes say were applied: a second run would raise
    the lesson's count again."""
    return {int(n): m.group(1) for m in APPLIED_NOTE.finditer(draft) for n in re.findall(r"\d+", m.group(2))}


def apply_picks(brain: pathlib.Path, draft_path: pathlib.Path, picks: list, today: str, dry: bool = False) -> tuple:
    """Apply the owner's picks of a corrections draft. Returns (exit code, report lines). Writes only the files
    the picks name, and only when every pick number exists. A lesson pick is noted in the draft, and a pick the
    draft notes as applied is skipped."""
    try:
        draft = draft_path.read_text(encoding="utf-8-sig")
    except OSError:
        return 2, [f"apply: {draft_path}: no readable draft"]
    found, twice = read_pick_lines(draft)
    picks = list(dict.fromkeys(picks))     # --pick 1,1 is one pick
    twice = [n for n in picks if n in twice]
    if twice:
        return 2, [f"apply: {draft_path.name} has more than one pick {', '.join(map(str, twice))}: renumber the draft"]
    missing = [n for n in picks if n not in found]
    if missing:
        return 2, [f"apply: no pick {', '.join(map(str, missing))} in {draft_path.name} (it has {len(found)})"]
    note = f"applied {today}, {draft_path.stem} pick"
    files, changed, memory, rules, skipped = {}, [], [], [], []
    before_now, lessons, unnoted = applied_lessons(draft), [], ""

    def load(p: pathlib.Path, rel: str):
        if p not in files:
            if p.is_file():
                files[p] = p.read_bytes().decode("utf-8").splitlines(keepends=True)
            else:
                files[p] = [] if rel.endswith(".md") else None
        return files[p]

    for n in picks:
        text = found[n]
        pk = classify_pick(text)
        if pk["kind"] == "memory":
            memory.append(f"{n}. Recurred {', '.join(pk['dates'])} on {pk['target']}")
            continue
        if pk["kind"] == "new rule":
            rules.append(f"{n}. {text.split(' | ')[0]}")
            continue
        if pk["kind"] == "unknown":
            skipped.append(f"{n}. not a Recurred, lesson or new rule pick: {text[:120]}")
            continue
        if pk["kind"] == "lesson" and n in before_now:
            skipped.append(f"{n}. {pk['file']}: already applied on {before_now[n]} (the draft's own note)")
            continue
        p = inside(brain, pk["file"])
        if p is None:
            memory.append(f"{n}. {pk['file']} is outside the brain: {text.split(' | ')[0]}")
            continue
        pk["file"] = p.relative_to(brain.resolve()).as_posix()     # the draft may write ./x.md, x\y.md or a full path
        if pk["kind"] == "recurred":
            if not p.is_file():
                skipped.append(f"{n}. {pk['file']}: no such file")
                continue
            lines = load(p, pk["file"])
            old = list(lines)
            ch, why = add_recurred(lines, pk["rest"], pk["dates"], f"{note} {n}")
        else:
            lines = load(p, pk["file"])
            if not lines:
                lines.extend(LESSON_HEAD.format(skill=skill_of(pk["file"])).splitlines(keepends=True))
            old = list(lines)
            ch, why = add_lesson(lines, pk["line"])
        if not ch:
            skipped.append(f"{n}. {pk['file']}: {why}")
            files.setdefault(p, None)
            continue
        grew = len(lines) - len(old)
        if grew:         # lines put in above an earlier pick's line move it down
            at = next((i for i, x in enumerate(old) if x != lines[i]), len(old))
            changed = [(m, f, ln + grew if f == pk["file"] and ln > at else ln, x, y) for m, f, ln, x, y in changed]
        for ln, before, after in ch:
            changed.append((n, pk["file"], ln, before, after))
        if pk["kind"] == "lesson":
            lessons.append(n)
    written = []
    for p, lines in files.items():
        if lines is None or not any(c[1] == p.relative_to(brain.resolve()).as_posix() for c in changed):
            continue
        if not dry:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes("".join(lines).encode("utf-8"))
        written.append(p.relative_to(brain.resolve()).as_posix())
    if lessons and not dry:
        raw = draft_path.read_bytes()
        nl = b"\r\n" if b"\r\n" in raw else b"\n"
        line = f"<!-- applied {today}, lesson picks: {', '.join(map(str, lessons))} -->".encode()
        try:
            draft_path.write_bytes(raw + (b"" if raw.endswith(b"\n") else nl) + nl + line + nl)
        except OSError as e:
            unnoted = f"NOT noted in {draft_path.name} ({e.strerror}): do not apply pick {', '.join(map(str, lessons))} again, it would count twice"
    out = [f"apply: {draft_path.name}, picks {', '.join(map(str, picks))}" + (" (dry run, nothing written)" if dry else "")]
    out.append(f"Lines changed ({len(changed)}):")
    for n, rel, ln, before, after in changed:
        if before is None:
            out.append(f"- pick {n}: {rel}:{ln} added: {after}")
        else:
            out += [f"- pick {n}: {rel}:{ln}", f"    before: {before}", f"    after:  {after}"]
    if memory:
        out.append("For the memory folder (outside the brain; nothing touched):")
        out += [f"- {x}" for x in memory]
    if rules:
        out.append("New rule? (the owner writes rules; nothing touched):")
        out += [f"- {x}" for x in rules]
    if skipped:
        out.append("Skipped, nothing changed:")
        out += [f"- {x}" for x in skipped]
    if lessons and not dry:
        out.append(unnoted or f"Noted in {draft_path.name} as applied: {', '.join(map(str, lessons))}")
    out.append(f"Files {'it would write' if dry else 'written'}: {', '.join(written) if written else 'none'}")
    return 0, out


COUNT_LINE = re.compile(r"^\s*(?:[-*]\s+)?bump\s+`?(\S+?(?::\d+|#[0-9a-f]{8}))`?\s+(helpful|harmful)\s+session\s+(\S+)(?:\s+because\s+(.*))?$", re.I)


def apply_counts(brain: pathlib.Path, draft_path: pathlib.Path, today: str, dry: bool = False) -> tuple:
    """Run the draft's Counts lines (`bump <ref> helpful|harmful session <id> because ...`) through
    scores.py bump, all of them on the owner's one yes. A line counts only when that session recorded the lesson
    as applied and no `counted` line has scored it yet; each bump appends a `counted` line to the run log that
    holds the applied line, so a rerun counts nothing twice. Returns (exit code, report lines)."""
    try:
        draft = draft_path.read_text(encoding="utf-8-sig")
    except OSError:
        return 2, [f"apply --counts: {draft_path}: no readable draft"]
    scores, b = scores_brain(brain)
    b.today = dt.date.fromisoformat(today)
    recs, counted = scores.applied_records(b)
    todo, skipped = [], []
    for ln in draft.splitlines():
        m = COUNT_LINE.match(ln)
        if not m:
            if re.match(r"\s*[-*]\s+bump\s", ln, re.I):
                skipped.append(f"{ln.strip()[2:].strip()[:90]}: not in the Counts form")
            continue
        ref, verdict, sid = m.group(1), m.group(2).lower(), m.group(3)
        try:
            ref = scores.canon_ref(b, ref)
        except scores.Usage as err:
            skipped.append(f"{ref}: {err}")
            continue
        rec = next((r for r in recs if r["session"] == sid and ref in r["refs"]), None)
        if rec is None:
            skipped.append(f"{ref} session {sid}: no applied line records it, so not counted")
            continue
        if (sid, ref) in counted:
            skipped.append(f"{ref} session {sid}: already counted")
            continue
        counted.add((sid, ref))
        todo.append((ref, verdict, sid, rec["log"], (m.group(4) or "").strip(), dt.date.fromisoformat(rec["date"])))
    out = [f"apply --counts: {draft_path.name}" + (" (dry run, nothing written)" if dry else "")]
    out.append(f"Counted ({len(todo)}):")
    for ref, verdict, sid, log, why, when in todo:
        if dry:
            out.append(f"- {ref}: {verdict} +1, last {when.isoformat()}, session {sid}, because {why or '?'}")
            continue
        out += [f"- {x}, session {sid}, because {why or '?'}" for x in scores.bump(b, [ref], verdict, when)]
        scores.counted_line(b, b.root / log, ref, verdict, sid)
    if skipped:
        out.append("Skipped, nothing changed:")
        out += [f"- {x}" for x in skipped]
    if not todo and not skipped:
        out.append("- no Counts lines in the draft")
    return 0, out


def render(hits: list, stats: dict, since: str, today: str) -> str:
    groups = defaultdict(list)
    done = []
    for h in hits:
        if h["label"] == "other":
            continue
        if h.get("recorded"):         # a rule item already quotes it: saved mid-session, not a pick
            done.append(h)
            continue
        home = h["home"]
        # a rule item collects every date it recurred; a lesson or a new rule is one line per message
        key = (home["kind"], home["target"]) if home["kind"] == "recurred" else (home["kind"], home["target"], h["uuid"])
        groups[key].append(h)

    def rank(kv):
        """Most evidence first: a stated rule counts 2, each further correction of the same item 1;
        then an existing rule item before a lesson before a new rule; then the newest."""
        key, hs = kv
        weight = sum(2 if h["label"] == "rule" else 1 for h in hs)
        order = {"recurred": 0, "lesson": 1, "new rule?": 2}[key[0]]
        newest = max(h["date"] for h in hs)
        return (-weight, order, -int(newest.replace("-", "") or 0))

    out = [f"# Corrections since {since}", "",
           f"Generated {today} by core/scripts/corrections.py propose. {stats['sessions']} sessions read, "
           f"{stats['excluded']} skipped by the exclude list. Nothing was written to a rule or lessons file: "
           "pick the lines to apply (core/skills/_learn.md).", "",
           "Each line: rank. what to do | the owner's words (date) | why it was flagged", ""]
    for i, (key, hs) in enumerate(sorted(groups.items(), key=rank), 1):
        kind, target = key[0], key[1]
        dates = sorted({h["date"] for h in hs})
        first = hs[0]
        words_ = " / ".join(f'"{quote(h["text"])}" ({h["date"]})' for h in hs[:3])
        more = f" (+{len(hs) - 3} more)" if len(hs) > 3 else ""
        why = first["label"] + ("; " + first["why"] if first["why"] else "")
        if kind == "recurred":
            what = f"Add `Recurred: {', '.join(dates)}` to {target}"
        elif kind == "lesson":
            d = first["date"]
            said = quote(first["text"]).replace("|", "/").replace("`", "'")
            what = (f"New lesson in `{target}`: `{d} | {first.get('step') or '?'} | {said} | "
                    f"{implied_rule(first)} | count 1 helpful 0 harmful 0 last {d}`")
        else:
            what = "New rule? No rule item or skill matched"
        out.append(f"{i}. {what} | {words_}{more} | {why}")
    if not groups:
        out.append("No corrections or stated rules found.")
    if done:
        out += ["", f"Already recorded, not picks ({len(done)}): a rule item already quotes these messages."]
        out += [f"- \"{quote(h['text'])}\" ({h['date']}) in {h['recorded'][0]['home']}" for h in done]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    for name in ("scan", "propose"):
        p = sub.add_parser(name)
        p.add_argument("--since", required=True)
        p.add_argument("--projects", action="append")
        p.add_argument("--brain", default=str(DEFAULT_BRAIN))
        p.add_argument("--json", action="store_true")
        p.add_argument("--all", action="store_true")
        p.add_argument("--out")
        p.add_argument("--today")
    hm = sub.add_parser("homes")
    hm.add_argument("--projects", action="append")
    hm.add_argument("--brain", default=str(DEFAULT_BRAIN))
    hm.add_argument("--out")
    e = sub.add_parser("export")
    e.add_argument("--since")
    e.add_argument("--projects", action="append")
    e.add_argument("--brain", default=str(DEFAULT_BRAIN))
    e.add_argument("--out")
    ed = sub.add_parser("edits")
    ed.add_argument("--since", required=True)
    ed.add_argument("--brain", default=str(DEFAULT_BRAIN))
    ed.add_argument("--rev", default="HEAD")
    ed.add_argument("--window", type=int, default=EDIT_WINDOW)
    ed.add_argument("--out")
    c = sub.add_parser("classify")
    c.add_argument("--text", required=True)
    c.add_argument("--prev", default="")
    ap_ = sub.add_parser("apply")
    ap_.add_argument("draft", nargs="?")
    ap_.add_argument("--pick")
    ap_.add_argument("--counts", metavar="DRAFT", help="bump the lessons of the draft's Counts lines")
    ap_.add_argument("--brain", default=str(DEFAULT_BRAIN))
    ap_.add_argument("--today")
    ap_.add_argument("--dry-run", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if a.cmd == "classify":
        print("\t".join(classify(a.text, a.prev)))
        return 0
    if a.cmd == "apply":
        if not ((a.draft and a.pick) or a.counts):
            print("apply: give <draft> --pick 1,3,5, or --counts <draft>", file=sys.stderr)
            return 2
        try:
            picks = [int(x) for x in a.pick.replace(" ", "").split(",") if x] if a.pick else []
            today = dt.date.fromisoformat(a.today).isoformat() if a.today else dt.date.today().isoformat()
        except ValueError:
            print("apply: --pick takes numbers like 1,3,5; --today YYYY-MM-DD", file=sys.stderr)
            return 2
        brain = pathlib.Path(a.brain).resolve()

        def where(d):
            d = pathlib.Path(d)
            return brain / d if not d.is_absolute() and not d.is_file() else d
        code = 0
        if a.pick:
            code, lines = apply_picks(brain, where(a.draft), picks, today, a.dry_run)
            print("\n".join(lines), file=sys.stderr if code else sys.stdout)
            if code:
                return code
        if a.counts:
            code, lines = apply_counts(brain, where(a.counts), today, a.dry_run)
            print("\n".join(lines), file=sys.stderr if code else sys.stdout)
        return code
    if not a.cmd:
        ap.print_help()
        return 2
    if a.cmd == "homes":
        brain = pathlib.Path(a.brain).resolve()
        projects = [pathlib.Path(p) for p in a.projects] if a.projects else (config_projects(brain) or default_projects(brain))
        body = json.dumps(public_homes(known_homes(brain, memory_dirs(projects))), ensure_ascii=False, indent=1) + "\n"
        if a.out == "-":
            sys.stdout.write(body)
        else:
            out = pathlib.Path(a.out) if a.out else brain / "local" / "corrections-homes.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(body, encoding="utf-8")
            print(out)
        return 0
    if a.cmd == "export" and not a.since:
        a.since = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    try:
        dt.date.fromisoformat(a.since)
    except ValueError:
        print("--since must be YYYY-MM-DD", file=sys.stderr)
        return 2
    brain = pathlib.Path(a.brain).resolve()
    if a.cmd == "edits":
        rows, stats = edit_rows(a.since, brain, a.rev, a.window)
        body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        if a.out and a.out != "-":
            pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            pathlib.Path(a.out).write_text(body, encoding="utf-8")
            print(a.out)
        else:
            sys.stdout.write(body)
        print(f"# {stats}", file=sys.stderr)
        return 0
    projects = [pathlib.Path(p) for p in a.projects] if a.projects else (config_projects(brain) or default_projects(brain))
    if a.cmd == "export":
        homes = known_homes(brain, memory_dirs(projects))
        rows, stats = export_rows(a.since, projects, brain, homes)
        edits, estats = edit_rows(a.since, brain)
        rows += edits
        stats["edits"] = estats["edits"]
        body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        if a.out == "-":
            sys.stdout.write(body)
        else:
            out = pathlib.Path(a.out) if a.out else brain / "local" / "corrections-export.jsonl"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(body, encoding="utf-8")
            (out.parent / "corrections-homes.json").write_text(
                json.dumps(public_homes(homes), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(out)
        print(f"# {stats}", file=sys.stderr)
        return 0
    hits, stats = scan(a.since, projects, brain, keep_all=a.all)
    if a.cmd == "scan":
        if a.json:
            print(json.dumps({"stats": stats, "hits": [{k: v for k, v in h.items() if k != "prev"} for h in hits]},
                             ensure_ascii=False, indent=1))
        else:
            for h in hits:
                home = h.get("home") or {}
                print(f"{h['date']}\t{h['label']}\t{home.get('kind', '')}\t{home.get('target', '')}\t{quote(h['text'])}")
            print(f"# {stats}", file=sys.stderr)
        return 0
    today = a.today or dt.date.today().isoformat()
    out = pathlib.Path(a.out) if a.out else brain / "drafts" / f"{today}-corrections.md"
    n = 2
    while not a.out and out.exists():        # today's draft may be the job's, not applied yet
        out = brain / "drafts" / f"{today}-corrections-{n}.md"
        n += 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(hits, stats, a.since, today), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
