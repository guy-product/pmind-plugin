#!/usr/bin/env python3
"""The fact checks for a de-slop pass, both directions, in one module.

  deslop_facts.py <rewrite> <source> [<source>...] [--names "A,B"]     facts may not ARRIVE
  deslop_facts.py verify <before> <after> [flags]                        facts may not LEAVE

ADDED FACTS. A rewrite that "tightens" by swapping a vague line for a confident number, name or
date has invented a fact. This lists every fact in the rewrite that no source holds.

  rewrite   the SEND version
  source    the original draft, plus every file the draft cites. A directory reads every .md and
            .txt under it. A source that is not on disk (a Slack post, a Linear ticket) is saved
            to a scratch file first and passed like any other.

  What it pulls out: ticket ids (ABC-866), links, file paths, `code`, "quoted" strings, dates (2026-10-29, Oct 29,
  Q4 2026), percents, numbers with their unit (1,200 customers, $1.2M, 5x), names (capitalised
  runs, a capitalised word mid-sentence, a known name from knowledge/org/team.md or --names).
  "The second quarter of 2027" is Q2 2027, and "the first half" H1.
  How it matches, liberal on the source side so a flag means something: numbers by value
  (1,200 = 1200 = 1.2k, "two million" = 2M, but $1.2M is not $1.2B or 1.2, nor is 40% or $40 a 40); dates by their digits, a rewrite date may drop a field, never add one
  (except the year); quotes by locate(): words in order, case and punctuation ignored, "..." a
  cut; links and paths whole (a closing slash aside); code by its words, with or without backticks; a path
  that is a source file's own is known; the rest case-folded with whitespace and emphasis folded.

CLAIMS. Two checks on what the rewrite asserts:
  quote    a quote tied to a speaker (Dana Reyes said "...", "..." (Dana Reyes), an entry line
           "- Call, 2026-10-02, Dana Reyes, [call](source/x.md)" with > lines under it) must be in
           the transcript the line names, and at least half of it in that speaker's turns. With
           no transcript named, every source is searched. A transcript with no speaker names gets
           a note, not a failure.
  count    "N calls (A, B, C)" or "Label: N (A, B)" must list N items, no repeats; "N calls" with
           bullets right under it must match them (distinct first fields for accounts, customers).

  negation "not all", "not every" or "not always" in a source, said as "all" or without the hedge, or the
           other way round. So too a plain "not", "no", "never" or "unless" cut or added while the clause keeps
           its other words ("does not include" said as "includes").
  limit    "only managers", "some plans" or "limited to owners" in a source, said of everyone, any or all,
           or with its "only" cut ("only owners can", "only on paid plans"), or the other way round. Also an
           exception cut from "all" ("all plans except Free"), and "some" said as "most".
  order    "before" a clock time, weekday, date, month, quarter or year turned into "after" it, or back.
  direction  a percent or sum that "fell" said to have "risen", or back.
           --allow-drop with the words shown lets one of these four through.

  Not read, so map each clause yourself: a claim that is also reworded ("only owners can change it" to "anyone
  can edit it"), who did what ("Dana told Omer"), a word swapped for its opposite ("weekly" to "daily"),
  certainty ("may" to "will"), the order of steps, "until" to "from", "some" to "the majority", and a "not"
  moved from one half of a sentence to the other.

  added    every clause must map to a source clause with no new number range, actor, condition
           or qualifier (deslop_claims.py: claims, not tokens; no word floor).

  Exit 0 clean, 1 a new fact, a wrong claim or an added claim, 3 usage error. Fix each flag, trace it to a source
  and pass that source too, or write [NEED SPECIFIC: what is missing]. Rerun until exit 0.

LOST FACTS (verify). Proves a tightening pass removed words and lost no facts. A model does the
cutting; this decides whether the cut was legitimate.
  1. Facts survived: every number (a single digit aside, unless it counts time or money: "7 days", "$5"; and "two" to
     "nine"), percent, date, ticket id, name (one word too: "Dana", "Acme", "EU"; a word that opens a sentence only when
     knowledge/org/team.md has it in bold, and no weekday or month), URL, file
     path, code identifier and quoted string (4 words or more, and > lines) in BEFORE is still in AFTER
     (AGENTS.md: facts, numbers, names, tickets are never cut). Whole tokens, numbers and written dates by
     value. One-directional on purpose: a split bullet may repeat its subject.
  2. It shrank: the floor is PERSONAL.md § Tightening strength (config writing.floorPercent), 10%
     when unset; --floor overrides it for one run. Measured on prose only: > lines and quoted spans
     are verbatim and left out of the count.
     A "not all", "not every" or "not always" may not lose its "not", gain one or be cut whole. A limit
     may not be lifted or added, nor "before" a time become "after" it, nor a plain "not" or the direction of
     a figure turn (CLAIMS above, with what is not read).
  3. The owner's words (*"italic quotes"*) survive byte for byte.
  --allow-drop TEXT lets one named fact go on purpose (exact text, repeatable, listed in the output).
  --grew "<the owner's ask>" accepts a text that grew on the owner's ask: no floor.
  --draft: a draft someone else wrote. The floor is 100 minus the draft target (PERSONAL.md § Tightening
  strength, Draft target; config writing.draftTargetPercent, 40 when unset), so a 60% cut by default.

WEEKDAYS. Both directions flag a weekday named with a date that is not that date's weekday ("Tuesday the
6th" when the 6th is a Wednesday). A note, not a failure: the run keeps the text and asks the owner which
is right in one line under the final text. The exit code does not change.

SHARED DATES. verify notes a date several items shared that fewer items say now, while another date is said
more often: one item may have taken the other's date. A note; the exit code does not change.

ORDER. Both directions note "before" an event turned into "after" it ("before the migration"), and a time
turned in a sentence whose other words may turn it back ("closed before 9am", "opens after 9am"). A note;
the exit code does not change.

BUDGET. deslop_facts.py budget <file> prints the input's word count and the most the rewrite may hold
(the draft target). Run it before writing: a model cannot count its own words, so the number comes from here.
  It writes no receipt: ship.py writes the receipt the gate mod reads, and uses prune_receipts().
  Exit 0 passed, 1 a fact was lost or the owner's words changed, 2 it did not shrink enough, 3 usage.
"""

from __future__ import annotations

import argparse
import functools
import os
import pathlib
import re
import sys
import time
import unicodedata
from collections import Counter
from decimal import Decimal, InvalidOperation

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import deslop_claims  # noqa: E402  (it imports this file too, and uses it only inside functions)
import deslop_structural as S  # noqa: E402

BRAIN = pathlib.Path(__file__).resolve().parents[2]
TEAM = BRAIN / "knowledge" / "org" / "team.md"

MONTHS = {m: i for i, ms in enumerate([
    ("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",),
    ("jun", "june"), ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"),
    ("oct", "october"), ("nov", "november"), ("dec", "december")], 1) for m in ms}
_MON = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|" \
       r"Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
_ORD = r"(?:st|nd|rd|th)?"

_LATIN = [chr(c) for a, b in ((0xC0, 0x250), (0x1E00, 0x1F00)) for c in range(a, b) if chr(c).isalpha()]
_UP = "A-Z" + "".join(c for c in _LATIN if c.isupper())
_LO = "a-z" + "".join(c for c in _LATIN if not c.isupper())
_LET = _UP + _LO

_NAME = rf"[{_UP}][{_LET}0-9]+"
ALPHA_WORD = re.compile(rf"[{_LET}][{_LET}'\u2019-]*")

URL = re.compile(r"https?://[^\s)\]\"'<>`|\\]+")  # "|" ends a Slack link's address: <https://x.com/a|label>
URL_END = ".,;:!?*_"
# A Windows path has backslashes; with a drive or a leading dot it needs no extension.
PATH = re.compile(r"(?<![\w./-])(?:[A-Za-z]:(?=/))?(?:\.{0,2}/)?(?:[\w.-]{1,255}/){1,32}[\w.-]{1,255}\.[A-Za-z0-9]{1,5}\b|"
                  r"(?<![\w.\\/-])(?:(?:[A-Za-z]:|\.{1,2})\\(?:[\w.$-]{1,255}\\){0,32}[\w.$-]{1,255}|"
                  r"(?:[\w.$-]{1,255}\\){1,32}[\w.$-]{1,255}\.[A-Za-z0-9]{1,5}\b)")
# Code identifiers and column names, the thing a PM doc most often carries verbatim. Must contain a
# non-space: the gap between two code spans of a table row is no identifier.
IDENT = re.compile(r"`[^`\n]*[^\s`][^`\n]*`")
QUOTE = re.compile(r'"([^"\n]{2,}?)"|“([^”\n]{2,}?)”')
TICKET = re.compile(r"\b[A-Z]{2,5}-[0-9]{1,6}\b")
QUARTER = re.compile(r"\b(?:Q[1-4](?:\s?(?:FY)?'?\d{2,4})?|(?:FY|H[12])\s?'?\d{2,4})\b")
D_ISO = re.compile(r"\b(\d{4})[-/.](\d{1,2})(?:[-/.](\d{1,2}))?\b")
D_SLASH = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])")
D_MON_DAY = re.compile(rf"\b({_MON})[ \t]+(\d{{1,2}}){_ORD}(?:,?[ \t]+(\d{{4}}))?\b(?!\s*%)", re.I)
D_DAY_MON = re.compile(rf"\b(\d{{1,2}}){_ORD}[ \t]+({_MON})(?:,?[ \t]+(\d{{4}}))?\b", re.I)
D_MON_YEAR = re.compile(rf"\b({_MON})[ \t]+(\d{{4}})\b", re.I)
NUM_CORE = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+"
_SIGN = "[$\u20ac\u00a3\u00a5\u20b9\u20aa]"
_CUR_WORD = {"dollar": "$", "usd": "$", "euro": "\u20ac", "eur": "\u20ac", "pound": "\u00a3", "gbp": "\u00a3", "yen": "\u00a5",
             "jpy": "\u00a5", "rupee": "\u20b9", "inr": "\u20b9", "shekel": "\u20aa", "ils": "\u20aa", "nis": "\u20aa"}
_CUR_NAME = rf"(?i:(?:US[ \t]+)?(?:{'|'.join(_CUR_WORD)})s?)\b"
_PCT = r"(?P<pct>[ \t]*(?:%|(?i:-?percent|per[ \t]cent|pct)\b))?"
_CUR_AFTER = rf"(?P<after>[ \t]?{_SIGN}(?![ \t]?\d)|[ \t-]*{_CUR_NAME})?"
_NUM_BODY = (rf"(?:(?:(?:US|CA?|AU?|HK|NZ|SG?)?(?P<sign>{_SIGN})|(?P<code>USD|EUR|GBP|JPY|INR|ILS|NIS))[ \t]?)?(?P<core>{NUM_CORE})"
             + _PCT +
             r"(?P<suf>(?:[kKMBT]|[a-z]{1,3})\b)?"
             r"(?:[ \t]+(?P<mag>(?i:thousand|million|billion|trillion|hundred|dozen)|[KMB]|bn)\b)?"
             + _CUR_AFTER +
             r"(?:[ \t]+(?P<unit>[A-Za-z][\w-]*))?")
NUMBER = re.compile(r"(?<![\w.,])" + _NUM_BODY)
_NUM_AT = re.compile(_NUM_BODY)
NUM_LIST = re.compile(r"(?<![\w.,])\d+(?:,\d+)+(?!\w|\.\d)")
NUM_JOIN = re.compile(r"[ \t]*(?:[-\u2013\u2014,]|\b(?:to|and|or)\b)[ \t]*", re.I)
CLOCK = re.compile(r"(?<![\w:.])(\d{1,2}):([0-5]\d)(?!:?\d)")
VERSION = re.compile(r"\bv(?:ersion[ \t]+)?(\d+(?:\.\d+)*)\b", re.I)
# A minus on a percent or money, not the dash of a range ("3%-5%", "3 -5%") and not a bullet ("- 5%").
MINUS = re.compile(rf"(?:^|(?<=[\s(\[|:*_]))(?<![\d%][ \t])[-\u2212](?={_SIGN}?[ \t]?\d)")
FELL = re.compile(r"\b(?:minus|negative|down|fell|falls?|fallen|falling|drop\w*|declin\w*|decreas\w*|los(?:t|s|es|ing|e)|lower\w*|less|fewer|"
                  r"below|under|cut\w*|reduc\w*|shr[aiu]nk\w*|shed|slid\w*|slip\w*|sank|worse|deficit)\b", re.I)
LIST_MARK = re.compile(r"^\s*\d+[.)]\s")
MULTI = re.compile(rf"\b[{_UP}][{_LET}0-9'’]*(?:[ \t]+[{_UP}][{_LET}0-9'’]*)+")
SINGLE = re.compile(rf"\b[{_UP}][{_LO}][{_LET}0-9'’]*\b")
# Where a sentence starts: line start after any markdown marker, a table cell, or after . ! ? :
START = re.compile(r"(?:^|[.!?:|]\s+|^\s*(?:[-*+>]|\d+[.)]|#{1,6}|\*\*|__)\s*)\W*$")

LEAD = {"the", "a", "an", "in", "on", "at", "for", "by", "with", "from", "to", "and", "but", "or",
        "if", "when", "our", "we", "this", "that", "these", "those", "it", "its", "every", "each",
        "no", "not", "yes", "so", "then", "also", "as", "of", "after", "before", "since", "until",
        "while", "per", "via", "see", "my", "your", "their", "his", "her", "all", "both"}
NOT_UNIT = LEAD | {"is", "are", "was", "were", "be", "has", "have", "had", "will", "to", "than",
                   "more", "less", "out", "up", "in", "and", "or", "of", "per"}
NOT_NAME = {"I", "I'm", "I've", "I'd", "I'll", "OK", "Ok"}
SCALE = {"k": 1000, "K": 1000, "M": 10**6, "B": 10**9, "bn": 10**9,
         "thousand": 1000, "million": 10**6, "billion": 10**9, "trillion": 10**12, "hundred": 100, "dozen": 12}
# A scale after a currency ("$5m"); with none it may be a unit ("5m" is 5 metres), so both values count.
MAYBE_SCALE = {"m": 10**6, "mn": 10**6, "mm": 10**6, "b": 10**9, "T": 10**12, "tn": 10**12}

# A capitalised word right after a number is its unit (15 KB, 15KB), and one after a number+unit
# ("15 KB Name", "10x Faster") is a label, not a person or product. Both were read as names, so a
# rewrite that lowercased "Name" lost a "fact", and "15 KB Field" in a rewrite read as invented.
NUM_GLUED = re.compile(r"\d$")
NUM_SPACED = re.compile(r"\d[\d,.]*[ \t]+$")
UNIT_WORD = re.compile(r"[A-Z]{1,3}s?")
NUM_UNIT = re.compile(r"\d[\d,.]*(?:[A-Za-z%]+|[ \t]+(?:[A-Z]{1,3}s?|%))[ \t]+$")


def after_number(prefix: str, word: str) -> bool:
    """True when `word` is a number's unit or follows a number+unit. prefix: line text before it."""
    if NUM_GLUED.search(prefix):
        return True
    if NUM_SPACED.search(prefix) and UNIT_WORD.fullmatch(word):
        return True
    return NUM_UNIT.search(prefix) is not None


def at_start(prefix: str) -> bool:
    """True when the line text before a word puts that word at a sentence or bullet start."""
    return START.search(prefix) is not None


def not_a_name(start_prefix: str, num_prefix: str, word: str, names=frozenset()) -> bool:
    """A capitalised word that is no evidence of a name: it opens a sentence or bullet and is not a
    known name, or it is a number's unit or follows one. Two prefixes because extract() judges the
    sentence start on its blanked working line and the number on the original line."""
    if after_number(num_prefix, word):
        return True
    return at_start(start_prefix) and re.sub(r"['’]s$", "", word).lower() not in names


# --- normalising ----------------------------------------------------------------------------

def nfc(t: str) -> str:
    """An accented letter typed as two characters reads as one, so a name typed either way is one name."""
    return unicodedata.normalize("NFC", t)


def fold(t: str) -> str:
    """Lowercase, curly quotes and dashes folded, emphasis stripped, whitespace collapsed."""
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = re.sub("[\u2013\u2014]", "-", t)
    t = re.sub(r"[*_`]", "", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def num_value(s: str) -> str | None:
    try:
        d = Decimal(s.replace(",", ""))
    except InvalidOperation:
        return None
    return format(d.normalize(), "f")


def scaled(val: str, by: int) -> str:
    return format((Decimal(val) * by).normalize(), "f")


# Spelled numbers. "Two million", "three hundred and fifty", "half a million" and "twenty-one" are one number
# each; a bare "hundred" or "million" ("a few hundred", "millions") is none.
_ONES = {w: i for i, w in enumerate("one two three four five six seven eight nine".split(), 1)}
_TEENS = {w: i for i, w in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 10)}
_TENS = {w: i * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_WORD_VALUE = {**_ONES, **_TEENS, **_TENS}
_BIG = ("thousand", "million", "billion", "trillion")


def _word_num_rx():
    ones, big = "|".join(_ONES), "|".join(_BIG)
    small = rf"(?:(?:{'|'.join(_TENS)})[- ](?:{ones})|{'|'.join([*_TEENS, *_TENS])}|{ones})\b"
    group = rf"(?:(?:{small}|(?<!of[ ])\ba)[- ](?:hundred|dozen)\b(?:(?:[ ]and)?[ -]{small}(?!-\w))?|{small})"
    first = rf"(?:{group}|(?<!of[ ])\ba)[- ](?:{big})\b"
    return (rf"\b(?:half[ -]a[ -](?:dozen|{big})\b|{small}[ ]and[ ]a[ ]half[ ](?:{big})\b|"
            rf"{first}(?:,?[ ](?:and[ ])?{group}[- ](?:{big})\b)*(?:,?[ ](?:and[ ])?{group}(?!-\w))?|"
            rf"{group}(?!-(?:first|third|[a-z]+th)\b))")


WORD_NUM = re.compile(rf"(?P<core>{_word_num_rx()}){_PCT}{_CUR_AFTER}(?:[ \t]+(?P<unit>[A-Za-z][\w-]*))?", re.I)


def word_value(words: str):
    """(value, what multiplies it): "three million" is (3, 10**6), "three hundred and fifty" (350, 1)."""
    parts = re.findall(r"[a-z]+", words.lower())
    last = SCALE.get(parts[-1])
    if last and not any(p in SCALE for p in parts[:-1]):
        few = sum(_WORD_VALUE.get(p, 0) for p in parts)
        return Decimal(few) + (Decimal("0.5") if "half" in parts else 0) or Decimal(1), last
    total = group = 0
    for p in parts:
        if p in _BIG:
            total, group = total + (group or 1) * SCALE[p], 0
        elif p in SCALE:
            group = (group or 1) * SCALE[p]
        else:
            group += _WORD_VALUE.get(p, 0)
    return Decimal(total + group), 1


class Num:
    """One number of a line: where its value stands (start, end), the end with a glued unit (tail), the
    text shown, the noun after it (unit), what multiplies it (by) and every value it may stand for (keys).
    A number with a scale is its scaled value only: "$1.2M" is no 1.2, so it does not back "$1.2B".
    A key says what it counts: "40" a count, "40%" a percent, "40$" money, so "40 teams" backs no "40%".
    few: a spelled number under ten ("two users"), which backs a number and is never demanded, as a digit."""
    __slots__ = ("start", "end", "tail", "core", "raw", "shown", "unit", "cur", "pct", "suf", "by", "few", "tags", "bys")

    def __init__(self, m):
        if m.re is WORD_NUM:
            self._spelled(m)
        else:
            self._digits(m)
        self.shown, self.unit = m.string[self.start:self.tail], m.group("unit")
        self.tags, self.bys = {"%" if self.pct else self.cur or ""}, set(self.by)
        if re.match(r"-[A-Za-z]", m.string[self.tail:]) and re.search(r"[A-Za-z]-$", m.string[:self.start]):
            self.tags.add("%")  # a slug cannot say it: "cpu-above-90-crash" is 90%
        if self.suf == "pp" or (self.unit or "").lower() == "percentage":
            self.tags.add("%")

    @property
    def keys(self):
        return frozenset(scaled(self.core, by) + tag for by in self.bys for tag in self.tags)

    def _money(self, m, *before):
        """The currency sign, from the sign or code in front or the sign or word after."""
        said = next((x for x in before if x), None) or m.group("after")
        if said:
            word = re.sub(r"^us\s+", "", said.strip(" \t-").lower())
            return _CUR_WORD.get(word) or _CUR_WORD.get(word.rstrip("s")) or word
        return None

    def _spelled(self, m):
        self.start, self.raw, self.cur, self.pct, self.suf = m.start(), m.group("core"), self._money(m), m.group("pct"), None
        self.end = self.tail = m.end("after") if self.cur else m.end("pct") if self.pct else m.end("core")
        value, by = word_value(self.raw)
        self.core, self.by = format(value.normalize(), "f"), (by,)
        self.few = by == 1 and value < 10 and not (self.pct or self.cur)

    def _digits(self, m):
        self.few = False
        self.start, self.end = m.start(), m.end("core")
        self.raw, self.cur, self.pct, self.suf = m.group("core"), self._money(m, m.group("sign"), m.group("code")), m.group("pct"), m.group("suf")
        self.core = num_value(self.raw)
        suf, mag = self.suf, m.group("mag")
        if suf in SCALE:
            self.by = (SCALE[suf],)
        elif suf in MAYBE_SCALE:
            self.by = (MAYBE_SCALE[suf],) if self.cur else (1, MAYBE_SCALE[suf])
        elif mag and mag.lower() in SCALE and len(mag) > 2:
            self.by = (SCALE[mag.lower()],)
        elif mag:  # "1.2 M users", but also "Annex 5 B"
            self.by = (SCALE[mag],) if self.cur else (1, SCALE[mag])
        else:
            self.by = (1,)
        self.tail = m.end("after") if m.group("after") else m.end("mag") if mag else m.end("suf") if suf else m.end("pct") if self.pct else self.end
        if self.pct or 1 not in self.by or m.group("after"):
            self.end = self.tail


TABLE_RULE = re.compile(r"^[ \t]*\|?[ \t]*:?-{3,}:?[ \t]*(?:\|[ \t]*:?-{3,}:?[ \t]*)*\|?[ \t]*$")
LABEL = re.compile(r"([^|;:.\n]{1,60}):[ \t*_]*$")
HINT_PCT = re.compile(r"(?<!\d)(?<!\d )%|\b(?:percent|pct)", re.I)
HINT_CUR = re.compile(rf"({_SIGN})(?![ \t]?\d)|\b({'|'.join(_CUR_WORD)})s?\b", re.I)
HINT_BY = re.compile(rf"(?:{_SIGN}[ ]?|\()([kKMB]|bn)\b|\b(thousand|million|billion)s\b", re.I)


def table_heads(lines):
    """{line index: the cells of its table's header row}, for each body row of a markdown table."""
    out = {}
    for i, line in enumerate(lines):
        if i and "|" in lines[i - 1] and "|" in line and TABLE_RULE.match(line):
            for j in range(i + 1, len(lines)):
                if "|" not in lines[j]:
                    break
                out[j] = lines[i - 1].split("|")
    return out


def _hinted(n, hint: str):
    """A column head or label ("Churn, %", "Revenue ($M):") gives the number under it a second reading."""
    if not (n.pct or n.cur):
        cur = HINT_CUR.search(hint)
        n.tags |= ({"%"} if HINT_PCT.search(hint) else set()) | \
            ({cur.group(1) or _CUR_WORD[cur.group(2).lower()]} if cur else set())
    by = HINT_BY.search(hint) if n.by == (1,) else None
    if by:
        said = by.group(1) or by.group(2).lower()
        n.bys.add(SCALE.get(said) or SCALE[said.upper()])


def number_hits(line: str, heads=()):
    """The numbers of a line, in order; heads: its table's header cells. The low end of a range takes the
    scale, percent or currency of the high end as a second reading ("1.2-1.5M" is 1.2 or 1.2M, "8 to 11%" is
    8 or 8%), and the high end the currency of the low ("$5-10"). "1,5,10" is three numbers, "1,200" one."""
    out, listed = [], set()
    for m in NUM_LIST.finditer(line):
        parts = m.group(0).split(",")
        if any(len(p) != 3 for p in parts[1:]):
            listed.add(m.start())
            at = m.start()
            for i, p in enumerate(parts):
                stop = len(line) if i == len(parts) - 1 else at + len(p)
                out.append(Num(_NUM_AT.match(line, at, stop)))
                at += len(p) + 1
    out += [Num(m) for m in NUMBER.finditer(line) if m.start("core") not in listed]
    out += [Num(m) for m in WORD_NUM.finditer(line)]
    out.sort(key=lambda n: n.start)
    for low, high in reversed(list(zip(out, out[1:]))):
        if NUM_JOIN.fullmatch(line, low.tail, high.start):
            if low.by == (1,) and low.tail == low.end:
                low.bys |= high.bys
            if not (low.pct or low.cur):
                low.tags |= high.tags
    for low, high in zip(out, out[1:]):
        if low.cur and not (high.pct or high.cur) and NUM_JOIN.fullmatch(line, low.tail, high.start):
            high.tags.add(low.cur)
    for n in out:
        label = LABEL.search(line, max(0, n.start - 70), n.start)
        cells = line[:n.start].count("|")
        hint = " ".join([label.group(1) if label else "", line.split("|")[1 if line.lstrip()[:1] == "|" else 0] if cells else "",
                         heads[cells] if cells < len(heads) else ""])
        if hint.strip():
            _hinted(n, hint)
    return out


def clock_keys(m):
    """9:30 is one value, not a 9 and a 30; 9:00 is also plain 9 ("9 am")."""
    return {f"{int(m.group(1))}:{m.group(2)}"} | ({str(int(m.group(1)))} if m.group(2) == "00" else set())


def strip_poss(name: str) -> str:
    return re.sub(r"['’]s$", "", name)


# --- dates ----------------------------------------------------------------------------------

def _year(y):
    if not y:
        return None
    y = int(y)
    return y + 2000 if y < 100 else y


def date_hits(line: str):
    """(start, end, raw, [candidate (y, m, d) tuples]). Slash dates are ambiguous, so they carry
    both orders; any candidate matching a source date counts."""
    out = []
    for m in D_ISO.finditer(line):
        y, mo, d = int(m.group(1)), int(m.group(2)), m.group(3)
        if 1 <= mo <= 12 and 1900 < y < 2100:
            out.append((m.start(), m.end(), m.group(0), [(y, mo, int(d) if d else None)]))
    for m in D_SLASH.finditer(line):
        a, b, y = int(m.group(1)), int(m.group(2)), _year(m.group(3))
        cands = [(y, a, b), (y, b, a)]
        cands = [c for c in cands if 1 <= c[1] <= 12 and 1 <= c[2] <= 31]
        if cands:
            out.append((m.start(), m.end(), m.group(0), cands))
    for m in D_MON_DAY.finditer(line):
        mo = MONTHS[m.group(1).rstrip(".").lower()]
        out.append((m.start(), m.end(), m.group(0), [(_year(m.group(3)), mo, int(m.group(2)))]))
    for m in D_DAY_MON.finditer(line):
        mo = MONTHS[m.group(2).rstrip(".").lower()]
        out.append((m.start(), m.end(), m.group(0), [(_year(m.group(3)), mo, int(m.group(1)))]))
    for m in D_MON_YEAR.finditer(line):
        mo = MONTHS[m.group(1).rstrip(".").lower()]
        out.append((m.start(), m.end(), m.group(0), [(int(m.group(2)), mo, None)]))
    # Overlaps: keep the longest span starting first.
    out.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    kept, end = [], -1
    for h in out:
        if h[0] >= end:
            kept.append(h)
            end = h[1]
    return kept


QTR = re.compile(r"\b(Q[1-4]|H[12])(?:[ \t]?(?:FY[ \t]?'?(\d{4}|\d{2})|'(\d{2})|(20\d{2})))?\b")
_NTH = {"first": 1, "second": 2, "third": 3, "fourth": 4, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4}
# "The second quarter of 2027", "second-quarter 2027 revenue", "the last half of FY27".
QTR_SAID = re.compile(rf"(?i)(?<![\w-])({'|'.join(_NTH)}|last|final)[\s-]+(quarter|half)(?![\w-])"
                      r"(?:(?:,?\s+(?:of|in)\s+(?:the\s+)?(?:(?:fiscal|calendar)\s+)?(?:year\s+)?|\s+(?=FY|'|20[1-9]\d))"
                      r"(?:FY\s?'?(\d{4}|\d{2})|'(\d{2})|((?:19|20)\d\d))(?![\w%]|[.,]\d))?")


def quarter_hits(text: str):
    """[(start, end, raw, (quarter or half, year or None), said in words)]: Q2 2027 is "the second quarter of
    2027". In words with no year it may be no date at all ("the first quarter of the page")."""
    out = [(m.start(), m.end(), m.group(0), (m.group(1), _year(m.group(2) or m.group(3) or m.group(4))), False)
           for m in QTR.finditer(text)]
    for m in QTR_SAID.finditer(text):
        nth, half, year = m.group(1).lower(), m.group(2).lower() == "half", _year(m.group(3) or m.group(4) or m.group(5))
        n = _NTH.get(nth) or (2 if half else 4)
        if (year or nth in _NTH) and not (half and n > 2):
            out.append((m.start(), m.end(), m.group(0), (f"{'H' if half else 'Q'}{n}", year), True))
    return sorted(out)


def date_ok(cands, src_dates) -> bool:
    for (y, m, d) in cands:
        for (Y, M, D) in src_dates:
            if m != M:
                continue
            if d is not None and d != D:
                continue
            if y is not None and Y is not None and y != Y:
                continue
            return True
    return False


# --- weekdays: a weekday named with a date must be that date's weekday -----------------------

_WD = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
_WDAY = r"(Mon(?:day)?|Tue(?:s(?:day)?)?|Wed(?:nesday)?|Thu(?:r(?:s(?:day)?)?)?|Fri(?:day)?|Sat(?:urday)?|Sun(?:day)?)\.?"
# Monday the 29th / Monday 29 Dec / Monday, December 29, 2026 / Monday 2026-12-29. A bare number after a
# weekday is a time or a count ("Tuesday 9 am", "Monday 3 customers"): it needs a month, "th" or "the".
_DAY = rf"(?:\d{{1,2}}(?=(?:st|nd|rd|th)?(?:[ \t]+of)?[ \t]+{_MON}(?![a-z]))|\d{{1,2}}(?=(?:st|nd|rd|th)\b)" \
       r"|(?<=the )\d{1,2}(?![ \t]+[a-z]))"
WD_DAY = re.compile(rf"\b{_WDAY},?[ \t]+(?:the[ \t]+)?({_DAY}){_ORD}\b(?:(?:[ \t]+of)?[ \t]+({_MON}))?"
                    rf"(?:,?[ \t]+(\d{{4}}))?(?![\d:/.-]\d)", re.I)
WD_MON = re.compile(rf"\b{_WDAY},?[ \t]+({_MON})[ \t]+(\d{{1,2}}){_ORD}\b(?:,?[ \t]+(\d{{4}}))?", re.I)
WD_ISO = re.compile(rf"\b{_WDAY},?[ \t]+(\d{{4}})-(\d{{1,2}})-(\d{{1,2}})\b", re.I)
MON_WORD = re.compile(rf"\b({_MON})(?![a-z])", re.I)
_WD_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _upcoming(month, day, today, year=None):
    """The date this month and day means: the given year, else the first one from 14 days ago on."""
    import datetime as _dt
    if year:
        try:
            return _dt.date(year, month, day)
        except ValueError:
            return None
    for y in (today.year - 1, today.year, today.year + 1, today.year + 2):
        try:
            d = _dt.date(y, month, day)
        except ValueError:
            continue
        if d >= today - _dt.timedelta(days=14):
            return d
    return None


def weekday_problems(text: str, today=None):
    """[(line_no, raw, said weekday, real weekday, date)] for every weekday named with a date that is not
    that date's weekday. A month missing from the phrase: every month named on the same line ("Tuesday the
    6th (January)") and the next two months that have that day are tried, and a flag needs all to miss.
    The year, when missing, is the first one from 14 days before today on. Copying a wrong weekday from
    the source is still a flag: the fact check passes it, the reader still gets a wrong date."""
    import datetime as _dt
    today = today or _dt.date.today()
    out = []
    for no, line in enumerate(text.splitlines(), 1):
        seen = []
        hits = []
        for m in WD_ISO.finditer(line):
            hits.append((m.start(), m.end(), m.group(0), m.group(1), int(m.group(3)), int(m.group(4)), int(m.group(2))))
        for m in WD_MON.finditer(line):
            hits.append((m.start(), m.end(), m.group(0), m.group(1), MONTHS[m.group(2).rstrip(".").lower()],
                         int(m.group(3)), _year(m.group(4))))
        for m in WD_DAY.finditer(line):
            mo = MONTHS[m.group(3).rstrip(".").lower()] if m.group(3) else None
            hits.append((m.start(), m.end(), m.group(0), m.group(1), mo, int(m.group(2)), _year(m.group(4))))
        for (a, b, raw, wd, mo, day, year) in sorted(hits, key=lambda h: (h[0], -(h[1] - h[0]))):
            if any(a < e and b > s for s, e in seen) or not 1 <= day <= 31:
                continue
            seen.append((a, b))
            said = _WD[wd[:3].lower()]
            if mo:
                cands = [_upcoming(mo, day, today, year)]
            else:
                ms = [MONTHS[x.group(1).rstrip(".").lower()] for x in MON_WORD.finditer(line)
                      if x.group(1).lower() not in ("may", "mar", "sun", "sat", "wed")]
                # Any month on the line, or the next two months with that day: a flag needs every one to
                # miss, so "Wednesday the 6th ... muted since March" is not read as March 6.
                cands, d = [_upcoming(x, day, today, year) for x in ms], today - _dt.timedelta(days=14)
                n = 0
                while n < 2 and d < today + _dt.timedelta(days=400):
                    if d.day == day:
                        cands.append(d)
                        n += 1
                    d += _dt.timedelta(days=1)
            cands = [c for c in cands if c]
            if cands and all(c.weekday() != said for c in cands):
                c = cands[0]
                out.append((no, raw.strip(), _WD_NAMES[said], _WD_NAMES[c.weekday()], c))
    return out


def weekday_report(probs):
    if not probs:
        return []
    out = [f"WEEKDAY DOES NOT MATCH THE DATE ({len(probs)}):"]
    for (no, raw, said, real, d) in probs:
        out.append(f"  line {no}  \"{raw}\": {d.strftime('%B')} {d.day}, {d.year} is a {real}, not a {said}")
    out.append("Keep the text as the source has it; do not pick a side. Ask the owner in one line under the "
               "final text which is right, the weekday or the date.")
    return out


# --- sources --------------------------------------------------------------------------------

def url_key(u: str) -> str:
    """A link without the stop or emphasis after it, or its closing slash."""
    return u.rstrip(URL_END).rstrip("/")


def path_key(p: str) -> str:
    """A path without a leading ./ or ../ or the stop after it, on forward slashes."""
    return re.sub(r"^(?:\.{1,2}/)+", "", p.replace("\\", "/")).rstrip(".")


class SourceText(str):
    """A source's text that knows its file, so a rewrite may link to the source it was given."""
    path = ""


class Sources:
    def __init__(self, texts):
        self.files = " ".join(path_key(str(getattr(t, "path", ""))).lower() for t in texts)
        self.raw = raw = nfc("\n".join(texts))
        self.hay = fold(raw)
        self.urls = {url_key(u).lower() for u in URL.findall(raw)}
        # A number counts when it stands as one: not the digits of a ticket id, a link, a version or a time.
        self.numbers = {f"v{m.group(1)}" for m in VERSION.finditer(raw)}
        plain = CLOCK.sub(" ", TICKET.sub(" ", URL.sub(" ", raw)))
        for m in CLOCK.finditer(raw):
            self.numbers |= clock_keys(m)
        rows = plain.splitlines()
        heads = table_heads(rows)
        for i, ln in enumerate(rows):
            for n in number_hits(ln, heads.get(i, ())):
                self.numbers |= n.keys
        self.dates = set()
        for ln in raw.splitlines():
            for h in date_hits(ln):
                self.dates.update(h[3])

        self.quarters = {(quarter, said) for _a, _b, _r, quarter, said in quarter_hits(raw)}
        self.qhay = norm(raw)

    def has_text(self, s: str) -> bool:
        s = fold(s).strip(" .,;:")
        if not s:
            return True
        return re.search(rf"(?<![{_LO}0-9])" + re.escape(s) + rf"(?![{_LO}0-9])", self.hay) is not None

    def has_quarter(self, shown: str) -> bool:
        """A quarter, with its year or both without, where this text or the source says it in words ("the second quarter of 2027")."""
        return any(((quarter, True) in self.quarters or said and (quarter, False) in self.quarters)
                   for _a, _b, _r, quarter, said in quarter_hits(shown))

    def has_path(self, p: str) -> bool:
        """The path p is said in a source, or is the end of a source file's own path."""
        end = r"(?![\w-]|[/.]\w)"
        return self.has_text(p) or re.search(re.escape(fold(p)) + end, self.hay.replace("\\", "/")) is not None \
            or re.search(r"(?<![\w.-])" + re.escape(p.lower()) + end, self.files) is not None

    def has_quote(self, q: str) -> bool:
        return locate(self.qhay, q)[0] is not None


def source_files(paths):
    """Each path, with a directory read as every .md and .txt file under it."""
    for p in paths:
        p = pathlib.Path(p)
        if p.is_dir():
            yield from (f for f in sorted(p.rglob("*")) if f.suffix.lower() in (".md", ".txt") and f.is_file())
        else:
            yield p


def read_sources(paths):
    out = []
    for f in source_files(paths):
        out.append(SourceText(f.read_text(encoding="utf-8", errors="replace")))
        out[-1].path = str(f)
    return out


# --- quotes: the one locate both quote checks use -------------------------------------------

CUT = re.compile(r"\s*(?:\.\.\.|…|\[\.\.\.\])\s*")


def norm(s: str) -> str:
    """Lower case, apostrophes dropped, every other run of non-letters and non-digits one space."""
    s = unicodedata.normalize("NFKC", s).lower()
    s = re.sub(r"['’‘`]", "", s)
    return re.sub(r"[\W_]+", " ", s).strip()


def locate(hay: str, quote: str):
    """Find a quote in norm() text, whole words only. A "..." in the quote is a cut: each piece must
    appear, in order. (spans, None, 0) with each piece's (start, end) in hay, or (None, the first
    piece that is missing, how many of its leading words were found)."""
    padded = f" {hay} "
    spans, pos = [], 0
    for piece in CUT.split(quote):
        n = norm(piece)
        if not n:
            continue
        i = padded.find(f" {n} ", pos)
        if i < 0:
            words = n.split()
            lo, hi = 0, len(words)
            while lo < hi:  # the longest leading run of words found after pos
                mid = (lo + hi + 1) // 2
                if padded.find(" " + " ".join(words[:mid]) + " ", pos) >= 0:
                    lo = mid
                else:
                    hi = mid - 1
            return None, piece, lo
        spans.append((i, i + len(n)))
        pos = i + 1 + len(n)
    return spans, None, 0


# --- transcripts: who said what -------------------------------------------------------------

TRANSCRIPT_HEAD = re.compile(r"^#{1,6}[ \t]+.*transcript", re.I | re.M)
TS_LABEL = re.compile(r"^\[(?P<ts>[0-9:.]+)(?:\s+(?P<lab>[^\]]+))?\]\s*(?P<rest>.*)$")
TURN_LABEL = re.compile(rf"^(?:\*\*)?(?P<lab>[{_UP}][\w .'-]{{0,40}}?)(?:\s*\((?P<who>[^)]{{1,60}})\))?"
                        r"(?:\*\*)?:(?:\*\*)?\s+(?P<text>.*)$")
# Labels that name an audio channel, not a person: a quote in such a turn cannot show who spoke.
AUDIO_LABELS = {"microphone", "speaker", "system audio", "system", "mic", "unknown", "me", "them", ""}


def parse_turns(body: str):
    """[(speaker, text)]. A turn opens with "Dana Reyes: ", "[00:04:12] Dana Reyes: " or
    "[00:04 Dana Reyes] "; a line with no label continues the turn above it."""
    turns = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ">")):
            continue
        lab = None
        m = TS_LABEL.match(line)
        if m:
            lab, line = m.group("lab"), m.group("rest")
        m2 = TURN_LABEL.match(line) if lab is None else None
        if m2 and (m2.group("who") or len(m2.group("lab").split()) <= 3):
            # "Speaker 1 (Dana Reyes):" names the person in brackets; "Omer (Eng):" names a role there.
            head = m2.group("lab").strip()
            channel = head.lower() in AUDIO_LABELS or re.fullmatch(r"speaker [a-z0-9]{1,2}", head.lower())
            lab, line = ((m2.group("who") if channel and m2.group("who") else head) or head).strip(), m2.group("text")
        if lab is None and turns:
            turns[-1] = (turns[-1][0], turns[-1][1] + " " + line)
        else:
            turns.append(((lab or "").strip(), line))
    return turns


class Transcript:
    """A source file as speaker turns, plus one norm() string of all turns that locate() searches."""

    def __init__(self, name: str, text: str):
        self.name = name
        if text.startswith("---"):
            end = re.search(r"^(?:---|\.\.\.)[ \t]*$", text[3:], re.M)
            text = text[3 + end.end():] if end else text
        head = TRANSCRIPT_HEAD.search(text)
        if head:
            rest = text[head.end():]
            nxt = re.search(r"^#{1,2}\s", rest, re.M)  # a following top-level section ends it
            text = rest[:nxt.start()] if nxt else rest
        self.turns = [(sp, tx) for sp, tx in parse_turns(text) if tx.strip()]
        parts, pos, self.spans = [], 0, []
        for i, (_sp, tx) in enumerate(self.turns):
            n = norm(tx)
            if not n:
                continue
            if parts:
                parts.append(" ")
                pos += 1
            self.spans.append((pos, pos + len(n), i))
            parts.append(n)
            pos += len(n)
        self.text = "".join(parts)
        self.named = any(sp.lower() not in AUDIO_LABELS and not re.fullmatch(r"speaker [a-z0-9]{1,2}", sp.lower())
                         for sp, _ in self.turns)

    def owners(self, a: int, b: int):
        """{speaker: characters of [a, b) that sit in their turns}."""
        share = {}
        for s, e, i in self.spans:
            lo, hi = max(a, s), min(b, e)
            if lo < hi:
                sp = self.turns[i][0]
                share[sp] = share.get(sp, 0) + (hi - lo)
        return share


def name_tokens(s: str):
    return {t for t in norm(s).split() if len(t) >= 2}


def speaker_share(tr: Transcript, spans, speakers):
    """(at least half the quote is in the named speakers' turns, whose turns hold the most, that share)."""
    share = {}
    for a, b in spans:
        for sp, v in tr.owners(a, b).items():
            share[sp] = share.get(sp, 0) + v
    # The transcript's speaker with the whole credited name, else one that shares a part of it: two
    # speakers called Dana are told apart as soon as the credit says which.
    everyone, credited = {sp for sp, _ in tr.turns if sp}, set()
    for want in map(name_tokens, speakers or ()):
        whole = {sp for sp in everyone if want and want <= name_tokens(sp)}
        credited |= whole or {sp for sp in everyone if want & name_tokens(sp)}
    mine = sum(v for sp, v in share.items() if sp in credited)
    frac = mine / (sum(share.values()) or 1)
    top = max(share.items(), key=lambda kv: kv[1])[0] if share else ""
    return frac >= 0.5, top, frac


# --- claims: attributed quotes and counts ---------------------------------------------------

DATE_FIELD = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEADING = re.compile(r"^#{1,6}\s")
BULLET = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")
LINK = re.compile(r"\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"\n]*\")?\s*\)")
SOURCE_KEY = re.compile(r"\bsource:\s*`?([^\s`,;]+)`?", re.I)
SPEAKER_NAME = rf"[{_UP}][\w'.-]*(?: [{_UP}][\w'.-]*){{0,2}}"
SPEAKER_KEY = re.compile(r"\bspeaker:\s*(" + SPEAKER_NAME + ")")
SAID_BEFORE = re.compile(r"(" + SPEAKER_NAME + r")(?:\s+(?:said|says|told us|wrote|asked))?:?\s*[\"“]$")
SAID_AFTER = re.compile(r"^\s*\((" + SPEAKER_NAME + r")(?:,[^)\n]*)?\)")
NOT_SPEAKER = {"the", "a", "an", "we", "they", "it", "this", "that", "source", "speaker", "quote",
               "transcript", "call", "calls", "note", "notes", "label", "microphone", "system", "unknown"}
MIN_QUOTE_WORDS = 2
# Count units: "items" counts the list, "distinct" counts distinct first comma fields.
COUNT_UNITS = {"call": "items", "interview": "items", "meeting": "items",
               "account": "distinct", "customer": "distinct"}
_ALT = "|".join(sorted(COUNT_UNITS, key=len, reverse=True))
COUNT_CLAIM = re.compile(r"(?<![\d\-/.:])\b(\d+)\s+(" + _ALT + r")s?\b", re.I)
_PARENS = r"\(([^()\n]*(?:\([^()\n]*\)[^()\n]*)*)\)"  # one level of nesting, unrolled: linear
COUNT_COLON = re.compile(r":\s*(\d+)(?:\s+(?:" + _ALT + r")s?)?\s*" + _PARENS + r"\s*\.?\s*$", re.I)
COUNT_COLON_ANY = re.compile(COUNT_COLON.pattern, re.I | re.M)
COUNT_INLINE = re.compile(r"(?<![\d\-/.:])\b(\d+)\s+(?:" + _ALT + r")s?\s*" + _PARENS, re.I)
QUOTE_SPAN = re.compile(r'"([^"\n]*)"|“([^”\n]*)”')


def has_claims(text: str, min_words: int = 4) -> bool:
    """A cheap test: a quoted span of min_words+ words, an "N calls" style count or a "Label: N (A, B)"
    list. Each quoted span is read once and no pattern backtracks, so no input makes it slow."""
    for m in QUOTE_SPAN.finditer(text):
        if len(re.findall(r"\w+", m.group(1) or m.group(2) or "")) >= min_words:
            return True
    return COUNT_CLAIM.search(text) is not None or COUNT_COLON_ANY.search(text) is not None


def split_outside_parens(s: str, sep: str = ","):
    out, depth, cur = [], 0, []
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return [x for x in out if x]


def looks_like_name(s: str) -> bool:
    words = s.split()
    return (1 <= len(words) <= 3 and not any(w.lower().strip(".,;:") in NOT_SPEAKER for w in words)
            and all(re.fullmatch(rf"[{_UP}][{_LET}'.-]*", w) for w in words))


def entry_speakers(line: str):
    """The speakers an entry line names: `speaker: Name`, "- Label, 2026-10-02, Name, [call](path)"
    or "- Name, [call](path)". None when it names none."""
    m = SPEAKER_KEY.search(line)
    if m:
        return [m.group(1).strip()]
    b = BULLET.match(line)
    body = LINK.sub("", b.group(2) if b else line)
    body = QUOTE_SPAN.sub("", re.sub(r"https?://\S+", "", body))
    body = re.sub(r"\bsource:\s*\S+", "", body, flags=re.I)
    fields = split_outside_parens(re.sub(r"[:;]\s*$", "", body.strip()).strip(" ,:;"))
    cand = fields[2] if len(fields) >= 3 and DATE_FIELD.match(fields[1]) else fields[0] if len(fields) == 1 else None
    if cand:
        names = [n.strip() for n in re.split(r"\s+and\s+|\s*&\s*", cand.split(";")[0].strip()) if n.strip()]
        if names and all(looks_like_name(n) for n in names):
            return names
    return None


def inline_speaker(line: str, start: int, end: int):
    """Dana Reyes said "...", Dana Reyes: "..." or "..." (Dana Reyes)."""
    m = SAID_BEFORE.search(line[max(0, start - 80):start + 1])
    if m and looks_like_name(m.group(1)):
        return [m.group(1)]
    m = SAID_AFTER.match(line[end:])
    if m and looks_like_name(m.group(1)):
        return [m.group(1)]
    return None


class Library:
    """The transcripts a rewrite may name: the sources given, plus a linked .md or .txt on disk."""

    def __init__(self, paths, base=None):
        self.base = pathlib.Path(base) if base else pathlib.Path.cwd()
        self.by_key, self.all = {}, []
        for f in source_files(paths):
            try:
                self._add(f, f.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass

    def _add(self, f: pathlib.Path, text: str):
        tr = Transcript(f.name, text)
        self.all.append(tr)
        self.by_key[os.path.normcase(str(f.resolve()))] = tr
        self.by_key.setdefault(f.stem.lower(), tr)
        return tr

    def refs(self, line: str):
        """The source refs a line names: markdown links to files and `source: <name>`, web links left out."""
        out = [m.group(1) for m in LINK.finditer(line)] + [m.group(1) for m in SOURCE_KEY.finditer(line)]
        return [r for r in out if not r.lower().startswith(("http://", "https://", "mailto:", "#"))]

    def get(self, ref: str):
        """(transcript or None, readable): a ref that names a file that cannot be read is (None, False);
        one that names nothing file-like is (None, True) and the line is not an entry."""
        p = pathlib.Path(ref.split("#")[0])
        p = p if p.is_absolute() else self.base / p
        try:
            key = os.path.normcase(str(p.resolve()))
        except OSError:
            key = ""
        if key in self.by_key:
            return self.by_key[key], True
        if pathlib.Path(ref).stem.lower() in self.by_key:
            return self.by_key[pathlib.Path(ref).stem.lower()], True
        if p.suffix.lower() in (".md", ".txt"):
            try:
                return self._add(p, p.read_text(encoding="utf-8", errors="replace")), True
            except OSError:
                return None, False
        return None, True


def attributed_quotes(lines, lib: Library):
    """[(line_no, quote, ref or None, speakers or None)]: each quote tied to a speaker or to a source.
    An entry line that names a source covers the quotes on it and the `>` lines under it."""
    out, ref, speakers, code = [], None, None, S.fence_mask("\n".join(lines))
    for no, line in enumerate(lines, 1):
        s = line.strip()
        if no in code:
            continue
        if HEADING.match(s):
            ref, speakers = None, None
            continue
        if s.startswith(">"):
            body = s.lstrip(">").strip()
            for q in QUOTE_SPAN.finditer(body):
                text = q.group(1) or q.group(2) or ""
                sp = inline_speaker(body, q.start(), q.end()) or speakers
                if (ref is not None or sp) and len(norm(text).split()) >= MIN_QUOTE_WORDS:
                    out.append((no, text, ref, sp))
            continue
        refs = lib.refs(s)
        if refs:
            ref, speakers = refs[0], entry_speakers(s)
        elif BULLET.match(s):  # a new list item with no source ends the entry
            ref, speakers = None, None
        for q in QUOTE_SPAN.finditer(s):
            text = q.group(1) or q.group(2) or ""
            if len(norm(text).split()) < MIN_QUOTE_WORDS:
                continue
            sp = inline_speaker(s, q.start(), q.end())
            if refs or sp:
                out.append((no, text, refs[0] if refs else None, sp or (speakers if refs else None)))
    return out


def check_quote(lib: Library, quote: str, ref, speakers):
    """(kind, message) when the quote is not in the named transcript or not in that speaker's turns;
    ("note", message) when the transcript has no speaker labels to check against; None when it holds."""
    q = f'"{quote[:60]}"'
    who = " and ".join(speakers or [])
    if ref is not None:
        tr, readable = lib.get(ref)
        if tr is None:
            return ("quote", f"{q}: source {ref} cannot be read") if not readable else None
        cands = [tr]
    else:
        cands = lib.all
    found, miss = [], None
    for tr in cands:
        spans, piece, got = locate(tr.text, quote)
        if spans is None:
            if miss is None or got > miss[2]:
                miss = (tr, piece, got)
        else:
            found.append((tr, spans))
    if not found:
        if ref is None or miss is None:
            return None  # no named source: the added-facts check already says whether any source holds it
        hint = f" (first {miss[2]} words match)" if miss[2] else ""
        return "quote", f'{q} is not in {miss[0].name}: "{miss[1][:60]}"{hint}'
    if not speakers:
        return None
    problem = None
    for tr, spans in found:
        if not tr.named:
            problem = problem or ("note", f"{q}: {tr.name} has no speaker names, so it cannot show {who} said it")
            continue
        ok, top, frac = speaker_share(tr, spans, speakers)
        if ok:
            return None
        problem = ("speaker", f"{q} is in {top or 'an unlabelled'}'s turns in {tr.name}, not {who}'s ({frac:.0%} theirs)")
    return problem


def unit_mode(word: str) -> str:
    return COUNT_UNITS.get(word.lower().rstrip("s"), "items")


def list_items(inner: str):
    """The names in "N calls (A, B)". A lower-case item is a note, and so is one that is only a date or a
    quarter: "12 calls (October 2026)" and "5 customers (Q3 pilot)" list nobody."""
    out = []
    for item in split_outside_parens(inner):
        rest = re.sub(rf"\b(?:{_MON}|{_WDAY})(?!\w)", " ", QUARTER.sub(" ", item))
        if not re.match(r"[a-z]", item) and any(c.isalpha() and not c.islower() for c in rest):
            out.append(item)
    return out


def count_problems(lines):
    """[(line_no, item, message)]: "N calls (A, B)" or "Label: N (A, B)" must list N items with no
    repeats; "N calls" with bullets right under it must match the bullets (distinct first fields for
    accounts and customers). Sub-bullets are detail, not items."""
    out, code = [], S.fence_mask("\n".join(lines))
    for idx, line in enumerate(lines):
        no, s = idx + 1, line.strip()
        if no in code or not s or s.startswith(">") or HEADING.match(s):
            continue
        b = BULLET.match(line)
        text = b.group(2) if b else s
        m = COUNT_COLON.search(text) or COUNT_INLINE.search(text)
        items = list_items(m.group(2)) if m else []
        if len(items) >= 2:  # one name in brackets is a note on the count, not its list
            n = int(m.group(1))
            if len(items) != n:
                out.append((no, m.group(0).strip(), f"says {n}, the list in parentheses has {len(items)}"))
            low = [norm(i) for i in items]
            dups = sorted({i for i in items if low.count(norm(i)) > 1})
            if dups:
                out.append((no, m.group(0).strip(), f"the list repeats {', '.join(dups)}"))
            continue
        claims = COUNT_CLAIM.findall(text.split(";")[0])
        if not claims:
            continue
        under, depth0, indent = [], None, len(b.group(1)) if b else -1
        for nxt in lines[idx + 1:]:
            if not nxt.strip():
                continue
            bj = BULLET.match(nxt)
            if not bj or len(bj.group(1)) <= indent or (depth0 is not None and len(bj.group(1)) < depth0):
                break
            depth0 = len(bj.group(1)) if depth0 is None else depth0
            if len(bj.group(1)) == depth0:
                under.append(bj.group(2))
        if not under:
            continue
        for num, word in claims:
            n = int(num)
            if unit_mode(word) == "distinct":
                got = len({norm(LINK.sub("", (split_outside_parens(u) or [u])[0])) for u in under})
            else:
                got = len(under)
            if got != n:
                out.append((no, f"{num} {word}", f"says {n}, the list under it has {got}"))
    return out


def claim_problems(text: str, lib: Library):
    """[(line_no, kind, item, message, line)]: kind is quote, speaker, count or note (note: could not
    be checked, never a failure)."""
    if not has_claims(text, MIN_QUOTE_WORDS):
        return []
    lines = text.splitlines()
    out = []
    for no, quote, ref, speakers in attributed_quotes(lines, lib):
        p = check_quote(lib, quote, ref, speakers)
        if p:
            out.append((no, p[0], quote, p[1], lines[no - 1]))
    out += [(no, "count", item, msg, lines[no - 1]) for no, item, msg in count_problems(lines)]
    return sorted(out, key=lambda r: r[0])


def known_names(extra=()):
    names = {n.strip() for n in extra if n.strip()}
    try:
        t = TEAM.read_text(encoding="utf-8", errors="replace")
    except OSError:
        t = ""
    for m in re.finditer(rf"\*\*([{_UP}][{_LET}]+)(?: ([{_UP}][{_LET}]+))?\*\*", nfc(t)):
        names.update(g for g in m.groups() if g)
    return {n.lower() for n in names}


# --- "not all" claims: a hedge that becomes a universal claim, or the other way ---------------

def _once(fn):
    """fn read once per text (and arguments): a check reads the same before, after and source
    texts several times. The one cache of this module; each function keeps its last six texts.
    Only for functions whose callers never change what they get back."""
    cache = {}

    def wrapped(*args):
        got = cache.get(args)
        if got is None:
            got = fn(*args)
            if len(cache) >= 6:
                cache.clear()
            cache[args] = got
        return got
    wrapped.__doc__ = fn.__doc__
    wrapped.__name__ = fn.__name__
    return wrapped


NEGATORS = {"not", "no", "never", "unable", "nor", "neither", "cannot", "dont", "doesnt",
            "didnt", "isnt", "arent", "wasnt", "werent", "wont", "cant", "couldnt", "shouldnt",
            "wouldnt", "hasnt", "havent", "hadnt", "aint"}
# Words between a negator and the word it negates: "does not yet support", "is no longer".
NEG_SKIP = {"be", "been", "being", "is", "are", "was", "were", "am", "do", "does", "did", "have", "has",
            "had", "will", "would", "can", "could", "should", "may", "might", "must", "yet", "ever",
            "really", "always", "currently", "still", "also", "even", "the", "a", "an", "any", "to",
            "longer", "more", "fully", "officially", "actually", "get", "got"}


# Past forms that no ending rule reads back to their verb: "did not send" and "sent" are one
# claim. Only verbs a negation flip is likely to turn on.
_IRREGULAR = {
    "ran": "run", "sent": "send", "built": "build", "made": "make", "took": "take", "taken": "take",
    "kept": "keep", "left": "leave", "went": "go", "gone": "go", "goes": "go", "using": "use", "aging": "age", "owing": "owe", "came": "come", "got": "get",
    "gotten": "get", "gave": "give", "given": "give", "held": "hold", "met": "meet", "paid": "pay",
    "said": "say", "sold": "sell", "told": "tell", "found": "find", "brought": "bring",
    "bought": "buy", "thought": "think", "wrote": "write", "written": "write", "broke": "break",
    "broken": "break", "chose": "choose", "chosen": "choose", "began": "begin", "begun": "begin",
    "shown": "show", "known": "know", "knew": "know", "saw": "see", "seen": "see", "spent": "spend",
    "lost": "lose", "won": "win", "hid": "hide", "hidden": "hide", "fell": "fall", "fallen": "fall",
    "grew": "grow", "grown": "grow", "drove": "drive", "driven": "drive", "led": "lead",
    "meant": "mean", "felt": "feel", "stood": "stand", "understood": "understand", "rose": "rise",
    "risen": "rise", "froze": "freeze", "frozen": "freeze", "forgot": "forget",
    "forgotten": "forget", "drew": "draw", "drawn": "draw", "flew": "fly", "flown": "fly",
    "threw": "throw", "thrown": "throw", "caught": "catch", "taught": "teach",
    "sought": "seek", "fought": "fight", "dealt": "deal", "rebuilt": "rebuild", "undid": "undo",
    "redid": "redo", "overrode": "override", "overridden": "override", "withdrew": "withdraw",
    "withdrawn": "withdraw", "upheld": "uphold", "spoke": "speak", "spoken": "speak",
    "wore": "wear", "worn": "wear", "ate": "eat", "eaten": "eat", "did": "do", "done": "do",
}
# A last consonant doubled before -ed or -ing ("shipped", "planning") is one letter in the verb.
# Every form drops it, the bare verb too ("add", "added" -> "ad"), so all forms agree; l, s and f
# stay doubled ("fill", "pass", "staff").
_DOUBLED = re.compile(r"([bdgkmnprtvz])\1$")


@functools.lru_cache(maxsize=65536)
def _stem(w):
    """One key for a word's inflections: "apply", "applies", "applied" and "applying" are one;
    "ship", "ships", "shipped" and "shipping"; "include", "includes", "included"; "send" and
    "sent". A word's stem is its own stem, so a stem printed as an --allow-drop token waives it."""
    w = re.sub(r"['’]s$", "", w.lower())
    w = _IRREGULAR.get(w, w)
    if len(w) > 4 and w.endswith(("ies", "ied")):
        # "applies", "applied" -> "apply": the y the ending turned into i.
        return w[:-3] + "y"
    if len(w) == 4 and w.endswith("ed") and not w.endswith("eed"):
        # "used", "owed", "aged": the d after a verb's own final e.
        w = w[:-1]
    for suf in ("ing", "ed", "s"):
        # "focus", "status", "basis": an s that ends the word, not a plural.
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not w.endswith(("ss", "us", "is")):
            w = w[:-len(suf)]
            break
    if w.endswith("e") and len(w) > 3:
        w = w[:-1]
    return _DOUBLED.sub(r"\1", w)


@functools.lru_cache(maxsize=65536)
def _is_negator(w):
    w = w.lower().replace("\u2019", "'")
    return w in NEGATORS or w.endswith("n't")


# "Not all plans include SSO" turned into "All plans include SSO": a hedge made a universal claim.
_UNIVERSAL = {"all", "every", "always"}
_UNIVERSAL_SAID = _UNIVERSAL | {"each"}
_HEDGED = re.compile(r"(?i)(?:\bnot|\bcannot|n['\u2019]t)\b[^.!?\n]{0,80}?\s(?:all|every|always)\b")
# A sentence runs over a line end, not into the next block.
_CLAIM_SENT_END = re.compile(r"([.!?;:](?=[\s\"')\]\u201d*_]|$)|\n(?=[ \t]*(?:\n|[-*+|#>]|\d+[.)][ \t]))|\|)")
_PART_WORDS = {"some", "most", "many", "few", "several", "certain", "sometimes", "usually", "often", "mostly",
               "rarely", "partly", "only"}
# Words that narrow a universal: "all plans except Free", "always finishes when retries are on".
_NARROW = {"if", "when", "whenever", "once", "unless", "except", "excluding", "besides", "barring", "almost",
           "nearly", "practically", "virtually"}
_NARROW_PHRASE = re.compile(r"(?i)\b(?:other than|apart from|aside from|(?:all|every|each)(?:[ \t]+[\w'\u2019-]+){0,2}[ \t]+but)\b")
_CLAIM_SPLIT = re.compile(r"[,()\[\]\u2014]|\s(?:but|and|or|while|whereas|although|because|so)\s", re.I)
# Words that take part of a claim back: "All plans include SSO. Free is the exception."
_TAKES_BACK = _PART_WORDS | _NARROW | {"exception", "exceptions", "excluded", "excludes", "without", "lack", "lacks",
                                       "missing"}
# Openers of a phrase that limits the clause next to it: "On Enterprise, plans include SSO",
# "Plans include SSO, starting with Pro".
_LIMITS = {"on", "for", "in", "with", "at", "from", "under", "by", "within", "since", "after", "before", "as", "to",
           "starting", "depending", "provided", "subject", "where", "given", "assuming", "through", "via", "during"}
_BARE_INERT = {"is", "are", "was", "were", "has", "have", "do", "does"}     # "every job has" is "jobs have"
_TIME_FILLER = {"today", "now", "currently", "still", "yet"}     # as _stem leaves them
_FLIP_SCANNED = 50      # claims compared with each hedge, so a long text of one claim stays linear


class _Said:
    """One clause: the stems of its words, the words as typed, what narrows its sentence, the number
    of that sentence in _sentences, and its words in lower case."""

    def __init__(self, stems, shown, narrow, sent, low, order=()):
        self.stems, self.shown, self.narrow, self.sent, self.low, self.order = stems, shown, narrow, sent, low, order


@_once
def _sentences(text):
    """[(sentence, its end mark, its words in lower case)], the ones with no word left out."""
    parts = _CLAIM_SENT_END.split(text)
    cut = ((s, e, [w.lower() for w in ALPHA_WORD.findall(s)]) for s, e in zip(parts[::2], parts[1::2] + [""]))
    return [c for c in cut if c[2]]


_HEDGE_STOP = LEAD | NOT_UNIT | NEG_SKIP | _UNIVERSAL_SAID | {"one", "single", "them"}


def _content(low):
    """[(place, stem)] of the words of a clause that say what it claims."""
    return [(i, _stem(w)) for i, w in enumerate(low) if len(w) >= 3 and w not in _HEDGE_STOP and not _is_negator(w)]


@_once
def _universals(text):
    """(hedged, stated, partial): the clauses that say "not all", "not every" or "not always"; the
    ones that say "all", "every", "each" or "always" with nothing against it; and the ones that say a
    part ("some", "only") or negate, the ways an honest rewrite keeps a hedge."""
    hedged, stated, partial = [], [], []
    for no, (sent, end, low) in enumerate(_sentences(text)):
        narrow = _NARROW.intersection(low) | {m.group(0).lower() for m in _NARROW_PHRASE.finditer(sent)}
        for clause in _CLAIM_SPLIT.split(sent):
            toks = ALPHA_WORD.findall(clause)
            low = [w.lower() for w in toks]
            content = _content(low)
            stems = frozenset(st for _i, st in content)
            if not stems:
                continue
            at = next((i for i, w in enumerate(low) if w in _UNIVERSAL_SAID
                       and not (w == "all" and i and low[i - 1] == "at" and i > 1 and _is_negator(low[i - 2]))), None)
            shown = " ".join(toks if at is None else toks[max(0, at - 4):at + 7])
            said = _Said(stems, shown, narrow, no, low)
            negated = any(_is_negator(w) for w in (low if at is None else low[:at]))
            if at is not None and not negated:
                said.order = tuple(st for i, st in content if i > at)
                if end != "?":
                    stated.append(said)
                continue
            if negated or _PART_WORDS.intersection(low):
                partial.append(said)
            if at is None or low[at] not in _UNIVERSAL:
                continue
            # The negator reaches the universal over helper words alone ("does not yet always",
            # "is not in all"); in "does not cover all plans" it negates "cover".
            j = at - 1
            while j > 0 and not _is_negator(low[j]) and low[j] in _HEDGE_STOP:
                j -= 1
            if low[j] == "not" or low[j] == "cannot" or low[j].replace("\u2019", "'").endswith("n't"):
                hedged.append(said)
    return hedged, stated, partial


def _fresh(claims, old):
    """claims with each one old holds word for word taken out, one to one."""
    have, out = Counter(c.stems for c in old), []
    for c in claims:
        if have[c.stems]:
            have[c.stems] -= 1
        else:
            out.append(c)
    return out


def _likeness(x, y):
    return len(x.stems & y.stems) / len(x.stems | y.stems)


def _taken_back(text, claim):
    """True where text takes part of a claim back in its own sentence or the next one: "All plans
    include SSO, but Free does not.", "Plans include SSO. The Free plan is the exception."."""
    sents = _sentences(text)
    for no in (claim.sent, claim.sent + 1):
        low = sents[no][2] if no < len(sents) else ()
        if any(w in _TAKES_BACK or _is_negator(w) for w in low):
            stems = {st for _i, st in _content(low)}
            if no == claim.sent or len(stems) < 3 or stems & claim.stems:
                return True
    return False


def _bare_claims(text):
    """The clauses that state something with no "all", "some", "not" or condition near them ("Plans
    include SSO"), each a sentence's own claim: not a label, a cell, a question, or a clause a
    phrase next to it limits ("On Enterprise, plans include SSO")."""
    out, last = [], ""
    for no, (sent, end, words) in enumerate(_sentences(text)):
        led, last = last == ":", end
        if led or end in ("?", ":", "|") or words[0] in _LIMITS \
                or any(w in _UNIVERSAL_SAID or w in _TAKES_BACK or _is_negator(w) for w in words):
            continue
        cuts = list(_CLAIM_SPLIT.finditer(sent))
        starts = [0] + [m.end() for m in cuts]
        for i, start in enumerate(starts):
            toks = ALPHA_WORD.findall(sent[start:cuts[i].start()] if i < len(cuts) else sent[start:])
            low = [w.lower() for w in toks]
            stems = frozenset(st for _i, st in _content(low))
            if len(stems) < 2:
                continue
            if i < len(cuts):
                after = ALPHA_WORD.search(sent, starts[i + 1])
                if cuts[i].group(0) in ("(", "[") or after and after.group(0).lower() in _LIMITS:
                    continue
            out.append(_Said(stems, " ".join(toks[:7]), (), no, low))
    return out


def _says_bare(h, c):
    """True when the bare claim c is the hedged claim h with its "not all", "not every" or "not
    always" cut: the same words, the same subject first, and no word h does not have."""
    if not c.stems <= h.stems or h.stems - c.stems - _TIME_FILLER:
        return False
    hc, cc = _content(h.low), _content(c.low)
    (hi, hst), (ci, cst) = hc[0], cc[0]
    if hst != cst or any(w not in h.low and w not in _BARE_INERT for i, w in enumerate(c.low)
                         if i not in {j for j, _s in cc}):
        return False
    # "Not every team" cut is "Teams"; "Team needs SSO" may be a plan of that name.
    return "every" not in h.low[:hi] or (c.low[ci] != h.low[hi] and c.low[ci].endswith("s"))


def _by_stem(claims):
    by = {}
    for c in claims:
        for st in c.stems:
            by.setdefault(st, []).append(c)
    return by


def _near(claim, by):
    """The claims that share its rarest words first."""
    out = {}
    for st in sorted(claim.stems, key=lambda s: (len(by.get(s, ())), s)):
        for c in by.get(st, ())[:_FLIP_SCANNED]:
            out.setdefault(id(c), c)
        if len(out) >= _FLIP_SCANNED:
            break
    return list(out.values())


def _turned(hedged, stated, kept, old, same_claim):
    """[(hedge, claim)]: each hedge with the universal claim that says it without its "not". kept:
    the other text's own hedges; old: the universal claims the hedge's text states too."""
    by_stated, by_kept, by_old = _by_stem(stated), _by_stem(kept), _by_stem(old)
    out, used = [], set()
    for h in hedged:
        cands = [(_likeness(h, s), -i, s) for i, s in enumerate(_near(h, by_stated))
                 if id(s) not in used and same_claim(h, s)]
        if not cands:
            continue
        like, _i, s = max(cands, key=lambda c: c[:2])
        if any(_likeness(h, k) >= like for k in _near(h, by_kept)) or \
                any(_likeness(s, o) > like for o in _near(s, by_old)):
            continue
        used.add(id(s))
        out.append((h, s))
    return out


def _which(s, both):
    """The words of a universal claim that say which things it is about, up to the second word the
    two claims share: "Enterprise" in "All Enterprise plans include SSO"."""
    seen, which = 0, set()
    for st in s.order:
        seen += st in both
        if seen > 1:
            break
        which.add(st)
    return which


def _words_of(text):
    return {_stem(w) for w in ALPHA_WORD.findall(text)}


def _universal_flips(before, after):
    """[(stem, msg, words of AFTER, kind)] for each "not all", "not every" or "not always" of BEFORE
    that AFTER says without its "not" or with the hedge cut whole ("dropped"), and each one AFTER
    makes of a claim BEFORE states of all ("added"). One said as a part ("only some plans"),
    narrowed ("all plans except Free", "all Enterprise plans" where BEFORE names Enterprise) or left
    out is none."""
    if before == after:
        return []
    return _hedges_lost(before, after) + _hedges_added(before, after)


def _hedges_lost(before, after):
    if not _HEDGED.search(before.replace("\n", " ")):
        return []
    hedged, stated_b, partial_b = _universals(before)
    if not hedged:
        return []
    _h, stated_a, partial_a = _universals(after)
    hedged = _fresh(hedged, partial_a)
    if not hedged:
        return []
    stated, kept = _fresh(stated_a, stated_b), _fresh(partial_a, partial_b)
    words_b = _words_of(before)

    def same_claim(h, s):
        both = h.stems & s.stems
        if len(both) < min(2, len(h.stems)) or s.narrow - h.narrow:
            return False
        extra = s.stems - h.stems
        if extra and not s.stems >= h.stems and (2 * len(both) < min(len(h.stems), len(s.stems)) or extra <= words_b):
            return False        # another thing BEFORE speaks of
        return not (_which(s, both) - h.stems) & words_b

    turned = _turned(hedged, stated, kept, stated_b, same_claim)
    out = [(s.shown.lower(), f"{h.shown} -> {s.shown} (the negation was dropped)", s.shown, "dropped")
           for h, s in turned]
    # "Not all plans include SSO" said as "Plans include SSO".
    done = {id(h) for h, _s in turned}
    hedged = [h for h in hedged if id(h) not in done]
    bare = _by_stem(_fresh(_bare_claims(after), _bare_claims(before))) if hedged else {}
    by_kept, used = _by_stem(kept) if bare else {}, set()
    for h in hedged if bare else ():
        c = next((c for c in _near(h, bare) if id(c) not in used and _says_bare(h, c)), None)
        if c is None or _taken_back(after, c) or any(len(h.stems & k.stems) > 1 for k in _near(h, by_kept)):
            continue
        used.add(id(c))
        out.append((c.shown.lower(), f"{h.shown} -> {c.shown} (the hedge was cut)", c.shown, "dropped"))
    return out


def _hedges_added(before, after):
    if not _HEDGED.search(after.replace("\n", " ")):
        return []
    hedged, stated_a, partial_a = _universals(after)
    if not hedged:
        return []
    _h, stated_b, partial_b = _universals(before)
    hedged, stated = _fresh(hedged, partial_b), _fresh(stated_b, stated_a)
    if not hedged or not stated:
        return []
    words_b = _words_of(before)

    def same_claim(h, s):
        both = h.stems & s.stems
        # Half the words shared, no word of the hedge that BEFORE says of something else, and no
        # part the claim was limited to: "All Enterprise plans" may be said as "not all plans".
        return (len(both) >= min(2, len(h.stems)) and 2 * len(both) >= len(h.stems | s.stems)
                and not s.narrow and not (h.stems - s.stems) & words_b and not _which(s, both) - h.stems
                and not _taken_back(before, s))

    return [(re.sub(r"^not ", "", h.shown.lower()), f"{s.shown} -> {h.shown} (a negation was added)", h.shown, "added")
            for h, s in _turned(hedged, stated, _fresh(partial_b, partial_a), stated_a, same_claim)]


# --- limits and order: "only managers" said of everyone, "before 9am" turned into "after 9am" -----------

_ANYBODY = {"anyone", "anybody", "everyone", "everybody"}
_ALL_OF = {"all", "any", "every", "each"}
_SOME_OF = {"some", "most", "many", "few", "several"}
_LIMITED_TO = {"limited", "restricted", "reserved", "exclusive"}
_ONLY = {"only", "solely", "exclusively"}
# No limit on who: "not only", "the only risk", "only a minute", and when, not who: "only then", "only after".
_ONLY_AFTER = {"not", "if", "the", "an", "my", "our", "your", "their", "his", "her", "its"}
_ONLY_BEFORE = {"a", "an", "then", "now", "fair", "natural", "right", "after", "before", "when", "if", "once", "while",
                "until", "since", "during", *_WORD_VALUE}
_PREPS = {"for", "on", "in", "to", "at", "with", "by", "from", "of"}
_MODAL = {"can", "may", "could", "must", "should", "will", "would", "is", "are", "was", "were", "has", "have", "had",
          "do", "does", "did", "get", "gets"}
_WHEN_NOUN = {"time", "day", "week", "month", "quarter", "year", "hour", "minute", "night", "morning", "evening",
              "afternoon", "sprint", "weekday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
_LIMIT_NOISE = _ANYBODY | _ALL_OF | _SOME_OF | _ONLY | _LIMITED_TO | _MODAL | {"just", "alone", "open", "available", "sees", "saw", "seen"}
_LIMIT_SAID = _TAKES_BACK | _ONLY | _LIMITED_TO | {"alone", "just", "nobody", "none"}
_LIMIT_HINT = re.compile(rf"(?i)\b(?:{'|'.join(sorted(_ONLY | _SOME_OF | _LIMITED_TO))}|just|alone)\b")


def _limit_word(clause, low):
    """(kind, place) of the word that says who or what a clause holds for: "only", "some", "all", or ("", -1)."""
    after = low[1:] + [""]
    for i, w in enumerate(low):
        before, nxt = low[i - 1] if i else "", after[i]
        if w in _ONLY and before not in _ONLY_AFTER and nxt not in _ONLY_BEFORE and \
                not re.search(rf"(?i)\b{w}[ \t]+\W?\d", clause):
            return "only", i
        if w == "just" and nxt not in _ONLY_BEFORE and (not i and _MODAL.intersection(low[2:]) or i and nxt in _PREPS):
            return "only", i
        if w == "alone" and i and (not nxt or nxt in _MODAL) or w in _LIMITED_TO and nxt in ("to", "for"):
            return "only", i
    for i, w in enumerate(low):
        if w in _ANYBODY:
            return "all", i
        if w in _ALL_OF | _SOME_OF and after[i] and after[i].rstrip("s") not in _WHEN_NOUN and \
                not (i and low[i - 1] in ("at", "after", "above", "of")):
            return ("all" if w in _ALL_OF else "some"), i
    return "", -1


@_once
def _limits(text):
    """The clauses that state something, each a _Said with its kind (_limit_word), at (the place of that
    word) and nouns (the stems it counts: "workspace members"). No question or negation, and no "all" that
    its sentence narrows ("anyone who owns one", "everyone on the team")."""
    out = []
    for no, (sent, end, words) in enumerate(_sentences(text)):
        if end == "?":
            continue
        narrow = _NARROW.intersection(words) or _NARROW_PHRASE.search(sent)
        for clause in _CLAIM_SPLIT.split(sent):
            toks = ALPHA_WORD.findall(clause)
            low = [w.lower() for w in toks]
            if any(_is_negator(w) or w in ("nobody", "none") for w in low):
                continue
            kind, at = _limit_word(clause, low)
            if kind in ("all", "some") and (narrow or {"who", "whose", "else", "other"}.intersection(low)
                                            or low[at] in _ANYBODY and low[at + 1:at + 2] and low[at + 1] in _PREPS):
                continue
            content = [(i, st) for i, st in _content(low) if low[i] not in _LIMIT_NOISE]
            c = _Said(frozenset(st for _i, st in content), " ".join(toks[max(0, at - 4):max(0, at - 4) + 11]), (), no, low)
            c.kind, c.at, c.nouns = kind, at, set()
            if kind and low[at] not in _ANYBODY | {"alone"} and not {"these", "those", "them"}.intersection(low[at + 1:at + 3]):
                nouns = [(i, st) for i, st in content if i > at][:2]
                c.nouns = {st for _i, st in nouns[:1]}
                if len(nouns) == 2 and nouns[1][0] == nouns[0][0] + 1 and \
                        (nouns[1][0] == len(low) - 1 or low[nouns[1][0] + 1] in _MODAL):
                    c.nouns.add(nouns[1][1])  # "all workspace members can"
            if c.stems:
                out.append(c)
    return out


def _lifted(x, u):
    """The clause u says the claim of x with its limit gone: said of all, or an "only" that opens it, or
    stands by "for" or "on", cut with every other word kept."""
    if x.kind == "some":
        return u.kind == "all" and len(x.stems) > 1 and x.stems == u.stems
    if u.stems == x.stems:
        return (x.at == 0 or x.low[x.at + 1:x.at + 2] and x.low[x.at + 1] in _PREPS) and len(x.stems) > 1
    shared = len((x.stems & u.stems) - u.nouns)
    return (u.kind == "all" and (shared > 1 or 0 < 2 * shared >= len(x.stems - x.nouns)) and not u.stems - x.stems - u.nouns
            and bool(x.stems - u.stems) and not (x.nouns and x.nouns <= u.stems and not x.nouns & u.nouns))


def _limit_flips(before, after):
    """[(claim, msg, words of AFTER, kind)] for each claim BEFORE limits ("only", "some", "limited to") that
    AFTER says of all ("everyone", "all"), and the other way round. A limit AFTER says another way is none."""
    if before == after or not (_LIMIT_HINT.search(before) or _LIMIT_HINT.search(after)):
        return []
    out, lb, la = [], _limits(before), _limits(after)
    for mine, theirs, text, src, turned in ((lb, la, after, before, False), (la, lb, before, after, True)):
        free = [c for c in mine if c.kind in ("all", "")]
        by_free = _by_stem(free)
        # A claim src states of all too is no news ("Later everyone could see the log").
        new = _by_stem([u for u in theirs if u.kind in ("all", "")
                        and not any(u.stems <= o.stems and o.kind == u.kind for o in _near(u, by_free))])
        same = {(c.kind, c.stems) for c in theirs}
        held = None
        for x in mine if new else ():
            if x.kind not in ("only", "some") or (x.kind, x.stems) in same:
                continue
            u = next((u for u in _near(x, new) if _lifted(x, u)), None)
            if u is None or x.stems == u.stems and _taken_back(text, u):
                continue
            if held is None:  # the sentences of text, not in src, that limit something in any words
                old = {tuple(low) for _s, _e, low in _sentences(src)}
                held = _by_stem([_Said({_stem(w) for w in low}, "", (), 0, low) for _s, _e, low in _sentences(text)
                                 if tuple(low) not in old and any(w in _LIMIT_SAID or _is_negator(w) for w in low)])
            if any(len(o.stems & x.stems) >= min(2, len(x.stems)) for o in _near(x, held)):
                continue
            b, a = (u, x) if turned else (x, u)
            out.append((a.shown.lower(), f"{b.shown} -> {a.shown} (a limit was {'added' if turned else 'lifted'})",
                        a.shown, "limit"))
    return list(dict.fromkeys(out))


_ORDER = re.compile(r"(?i)(?<![\w-])(?<!\bthe )(?<!\bbefore or )(?<!\bbefore and )(no later than|no earlier than|earlier than|"
                    r"later than|prior to|ahead of|before|after|following|by) ")
_ORDER_LOW = {"after", "following", "later than", "no earlier than"}
_THE = r"(?:(?:the|a|an|our|your|their|his|her|my|this|next) )?"
_EDGE = re.compile(rf"(?i){_THE}(?:(end|start|beginning) of {_THE})?")
_CLOCK_SAID = re.compile(r"(?i)(?:(\d{1,2})(?::([0-5]\d))? ?([ap])\.?m\b|(\d{1,2}):([0-5]\d)(?!\d)|(\d{1,2}) o'clock|(noon|midday|midnight)\b)")
_DAY_SAID = re.compile(rf"(?=[A-Z])(?i:{_WDAY})s?(?!\w)(?:,? (?:the )?)?")
_MONTH_SAID = re.compile(rf"(?=[A-Z])(?i:({_MON}))(?!\w)")
_YEAR_SAID = re.compile(r"(?:19|20)\d\d(?![\w%:.,-]*\d)(?! [a-z]+s\b)")
_NTH_SAID = re.compile(r"(\d{1,2})(?:st|nd|rd|th)\b(?! [a-z])")
_EVENT_STOP = LEAD | NOT_UNIT | _MODAL | {"i", "you", "they", "he", "she", "long", "now", "which", "being", "having"}
# "Closed before 9am" is "open after 9am": one of these on one side alone may turn the order back.
_ORDER_TURNS = {_stem(w) for w in ("late", "close", "open", "reject", "refuse", "miss", "block", "expire", "wait", "hold",
                                   "overdue", "ignore", "stop", "end", "start", "begin", "lock", "unavailable", "available",
                                   "return", "freeze", "resume", "reopen", "fail")}


def _clock_minutes(m):
    """The minutes of the day a clock time may stand for: 3pm is 15:00, and 3:00 is either."""
    if m.group(7):
        return {0 if m.group(7).lower() == "midnight" else 720}
    h, mins = int(m.group(1) or m.group(4) or m.group(6)), int(m.group(2) or m.group(5) or 0)
    if m.group(3):
        return {(h % 12 + 12 * (m.group(3).lower() == "p")) * 60 + mins}
    return {h % 24 * 60 + mins} if h > 12 or not h else {h % 12 * 60 + mins, h % 12 * 60 + mins + 720}


def _moment(sent, at):
    """(keys, end, is a time) of what follows "before" at sent[at:]: a clock time, weekday, date, month,
    quarter or year, or an event's own words ("the data migration")."""
    m = _EDGE.match(sent, at)
    edge, at = (m.group(1) or "").lower(), m.end()
    clock, day = _CLOCK_SAID.match(sent, at), _DAY_SAID.match(sent, at)
    keys, end = set(), at
    if clock:
        keys, end = {("clock", x) for x in _clock_minutes(clock)}, clock.end()
    elif day:
        keys, end = {("day", day.group(1)[:3].lower())}, day.end()
    if not clock:
        rest = sent[end:end + 40]
        date = next((h for h in date_hits(rest) if h[0] == 0), None)
        month, year, nth = _MONTH_SAID.match(sent, end), _YEAR_SAID.match(sent, end), _NTH_SAID.match(sent, end)
        qtr = next((h for h in quarter_hits(rest) if h[0] == 0), None)
        if date:
            keys, end = keys | {("date", mo, d) for _y, mo, d in date[3]}, end + date[1]
        elif month:
            keys, end = keys | {("date", MONTHS[month.group(1).rstrip(".").lower()], None)}, month.end()
        elif qtr:
            keys, end = keys | {("quarter", qtr[3][0])}, end + qtr[1]
        elif year or nth:
            keys, end = keys | {("nth", (year or nth).group(0))}, (year or nth).end()
    if keys:
        return {(edge, *k) for k in keys}, end, True
    words = []
    for w in re.finditer(r"[\w'\u2019-]+(?: |\W|$)", sent[at:at + 80]):
        word = re.match(r"[\w'\u2019-]+", w.group(0)).group(0)
        if word.lower() in _EVENT_STOP or not words and not word[0].isalpha():
            break
        words.append(_stem(word))
        end = at + w.start() + len(word)
        if len(words) == 3 or not w.group(0).endswith(" "):
            break
    return ({(edge, "event", *words)} if words else set()), end, False


@_once
def _orders(text):
    """{key: {after its time or not: (shown, stems of its sentence, the words that may turn it, is a time)}}."""
    out = {}
    for sent, _end, _low in _sentences(text):
        sent = " ".join(sent.split())
        for m in _ORDER.finditer(sent):
            said = m.group(1).lower()
            keys, end, timed = _moment(sent, m.end())
            if not timed and said not in ("before", "after", "prior to", "ahead of", "following"):
                continue
            low = [w.lower() for w in ALPHA_WORD.findall(sent[:m.start()] + " " + sent[end:])]
            stems = {st for _i, st in _content(low)}
            turns = stems & _ORDER_TURNS | ({"not"} if any(_is_negator(w) for w in low) else set())
            for key in keys:
                out.setdefault(key, {}).setdefault(said in _ORDER_LOW, (sent[m.start():end], stems, turns, timed))
    return out


def _order_flips(before, after):
    """([(claim, msg, words of AFTER, kind)], [note]) for each "before" of BEFORE that AFTER turns into "after",
    or back. Refused: a clock time, weekday, date, month, quarter or year, on a claim that shares a word. A
    note: an event ("before the migration"), and a time in a sentence whose other words may turn it back."""
    if before == after:
        return [], []
    flips, notes, oa = [], [], _orders(after)
    for key, b in _orders(before).items() if oa else ():
        a = oa.get(key, {})
        if len(b) != 1 or len(a) != 1 or set(a) == set(b):
            continue
        (shown, stems, turns, timed), (now, stems_a, turns_a, _t) = *b.values(), *a.values()
        same = turns == turns_a and (bool(stems & stems_a) or not (stems and stems_a))
        if timed and same:
            flips.append((now.lower(), f"{shown} -> {now} (the order was turned)", now, "order"))
        elif timed or same:
            notes.append(f"{shown} -> {now}")
    return list(dict.fromkeys(flips)), list(dict.fromkeys(notes))


# --- a plain "not", an exception and a direction ----------------------------------------------------------

_IF = {"if", "when", "whenever", "once", "provided", "assuming", "unless"}
# "Not only", "not just" and "no more than" negate no claim; "not all" is _universal_flips'.
_NOT_ONLY = {"only", "just", "merely", "simply", "least", "necessarily", "more", "less", "fewer", "later", "earlier",
             "larger", "smaller", "greater", "bigger", "higher", "lower", "doubt", "wonder", "matter", "problem", "sooner"}
# One of these on one side alone may turn the claim back: "can't export without a role", "won't ship until Friday".
_TURNERS = (_TAKES_BACK - _IF) | {"before", "after", "until", "till", "instead", "rather", "than", "with", "stop", "zero"}
_NOT_NOISE = {_stem(w) for w in _TIME_FILLER | _ANYBODY | _IF | {"longer", "able", "nobody", "none", "nothing"}}
_ENDS_REACH = re.compile(r"(?i)^\W*(?:but|while|whereas|although)\W*$")


def _negations(low):
    """How many times a clause negates ("unless" is "if not"), or None where the count says nothing."""
    n = 0
    for i, w in enumerate(low):
        nxt = low[i + 1] if i + 1 < len(low) else ""
        if w == "nor" and n:
            continue
        if w in ("yet", "still") and nxt == "to":  # "has yet to ship" is "has not shipped yet"
            n += 1
            continue
        if w == "neither" and "nor" not in low[i:]:  # "neither is the date": it reaches back to another clause
            return None
        if _is_negator(w) or w in ("nobody", "none", "nothing", "unless"):
            if w != "unless" and (nxt in _NOT_ONLY or _UNIVERSAL_SAID.intersection(low[i + 1:])):
                return None
            n += 1
    return n


@_once
def _polar(text):
    """{what a clause says without its "not": {True or False: (shown, its sentence said the same way)}}: True where
    it is negated. A clause a "not" before it may reach ("we do not store passwords or log emails") is both."""
    out = {}
    sents = _sentences(text)
    for at, (sent, end, words) in enumerate(sents):
        if end == "?":
            continue
        # "Security issues found: none." and "Blocked by legal: no." negate the label before the colon.
        answer = int(end in (":", "|") and at + 1 < len(sents) and set(sents[at + 1][2]) <= {"no", "none", "not", "never", "nothing"})
        whole = (frozenset(st for _i, st in _content(words)) - _NOT_NOISE, ((_negations(words) or 0) + answer) % 2)
        cuts = list(_CLAIM_SPLIT.finditer(sent))
        reach, prev = False, 0
        for m in cuts + [None]:
            clause = sent[prev:m.start() if m else len(sent)]
            if prev and _ENDS_REACH.match(joint):
                reach = False
            if m:
                prev, joint = m.end(), m.group(0)
            low = [w.lower() for w in ALPHA_WORD.findall(clause)]
            n = _negations(low)
            n = n if n is None else n + answer
            stems = frozenset(st for _i, st in _content(low) if st not in _NOT_NOISE)
            # "no bold lead-ins" and "never the date" are fragments: a claim of two words needs a verb's "not".
            weak = n and len(stems) < 3 and not any(w in ("not", "cannot", "unable", "unless", "nobody") or w.endswith(("n't", "n\u2019t")) for w in low)
            if n is not None and len(stems) > 1 and not weak:
                key = (stems, _TURNERS.intersection(low), bool(_IF.intersection(low)), frozenset(re.findall(r"\d[\d.,:]*", clause)))
                key = (key[0], frozenset(key[1]), key[2], key[3])
                shown = " ".join(clause.split()[:11]).strip(" *_`\"'>-")
                for side in {n % 2 == 1, True} if reach else {n % 2 == 1}:
                    out.setdefault(key, {}).setdefault(side, (shown, whole))
            reach = reach or bool(n)
    return out


def _not_flips(before, after):
    """[(claim, msg, words of AFTER, kind)] for each claim that loses or gains a plain "not" ("does not include" said
    as "includes", "unless" as "if") with its other words kept. A claim that is also reworded is not seen."""
    if before == after:
        return []
    out, pa = [], _polar(after)
    for key, b in _polar(before).items() if pa else ():
        a = pa.get(key, {})
        if len(b) != 1 or len(a) != 1 or set(a) == set(b):
            continue
        (was, whole_b), (now, whole_a) = *b.values(), *a.values()
        if whole_a == whole_b:  # "unless it is empty, the job runs" is "if it is empty, the job does not run"
            continue
        out.append((now.lower(), f"{was} -> {now} (a negation was {'dropped' if True in b else 'added'})", now,
                    "dropped" if True in b else "added"))
    return list(dict.fromkeys(out))


_EXCEPT = re.compile(r"(?i)\b(?:except(?: for)?|excluding|besides|other than|apart from|aside from)\b")
_FEW = {"some", "few", "several"}


def _exception_flips(before, after):
    """[(claim, msg, words of AFTER, kind)] for "all plans except Free" said as "all plans" with Free named nowhere,
    and "some" said as "most"."""
    if before == after:
        return []
    out, stated = [], _limits(after)
    full = [u for u in stated if u.kind == "all"]
    words_a = _words_of(after) if full else set()
    old = {u.stems for u in _limits(before) if u.kind == "all"}
    for sent, end, low in _sentences(before) if full else ():
        m = _EXCEPT.search(sent)
        if not m or end == "?" or not (_UNIVERSAL_SAID | _ANYBODY).intersection(low) or any(map(_is_negator, low)):
            continue
        stems = {st for i, st in _content(low) if low[i] not in _LIMIT_NOISE | {"except", "excluding", "besides", "other", "apart", "aside"}}
        named = next((w.lower() for w in ALPHA_WORD.findall(sent[m.end():]) if w.lower() not in LEAD), "")  # "EU" too
        stems |= {_stem(named)} if named else set()
        for u in full:
            gone = stems - u.stems
            if named and _stem(named) in gone and u.stems < stems and len(u.stems) > 1 and u.stems not in old \
                    and not gone & words_a and not _taken_back(after, u):
                out.append((u.shown.lower(), f"{' '.join(sent.split())} -> {u.shown} (an exception was cut)", u.shown, "limit"))
                break
    most = {c.stems for c in _limits(before) if c.kind == "some" and c.low[c.at] == "most"}
    few = {c.stems: c for c in _limits(before) if c.kind == "some" and c.low[c.at] in _FEW and len(c.stems) > 1}
    for u in stated:
        if u.kind == "some" and u.low[u.at] == "most" and u.stems in few and u.stems not in most:
            out.append((u.shown.lower(), f"{few[u.stems].shown} -> {u.shown} (some became most)", u.shown, "limit"))
    return list(dict.fromkeys(out))


_NEXT_FIGURE = r"(?=[ \t]+(?:by[ \t]+)?[$\u20ac\u00a3]?\d)"
_DOWN = re.compile(r"(?i)\b(?:fell|falls?|fallen|falling|drop(?:s|ped|ping)?|declin\w*|decreas\w*|shr[aiu]nk\w*|slid|slip(?:s|ped)?|"
                   rf"sank|reduc\w*|lower(?:s|ed|ing)?|cuts?|down{_NEXT_FIGURE})\b|(?<=%)[ \t]+down\b")
_UP_WORD = re.compile(r"(?i)\b(?:rose|rises?|risen|rising|grew|grows?|grown|growing|increas\w*|gain(?:s|ed)?|climb\w*|jump(?:s|ed)?|"
                      rf"surg\w*|rais(?:es?|ed|ing)|higher|up{_NEXT_FIGURE})\b|(?<=%)[ \t]+up\b")


@_once
def _directions(text):
    """[(down or not, the figure's values, what moved, shown)] for each percent or sum a clause says went up or down."""
    out = []
    for sent, end, low in _sentences(text):
        if end == "?" or any(map(_is_negator, low)):
            continue
        for clause in _CLAIM_SPLIT.split(sent):
            down, up = _DOWN.search(clause), _UP_WORD.search(clause)
            if bool(down) == bool(up):
                continue
            keys = [n.keys for n in number_hits(clause) if n.pct or n.cur]
            if keys:
                at = down or up
                rest = _DOWN.sub(" ", _UP_WORD.sub(" ", clause))
                moved = _words_in(clause[:at.start()]) or _words_in(rest)
                out.append((bool(down), keys[0], moved, " ".join(clause.split()[:11]), _words_in(rest)))
    return out


def _words_in(text):
    return {st for _i, st in _content([w.lower() for w in ALPHA_WORD.findall(text)])}


def _direction_flips(before, after):
    """[(claim, msg, words of AFTER, kind)] for "churn fell 12%" said as "churn rose 12%". Percents and sums only, and
    only where both name what moved: "churn fell 12%" as "retention rose 12%" is none."""
    if before == after:
        return []
    out, da = [], _directions(after)
    db = _directions(before) if da else []

    def said(rows, down, keys, moved):
        return next((r for r in rows if r[0] == down and r[1] & keys and (r[2] & moved or not (r[2] or moved))), None)
    by_key = {}
    for r in db:
        for k in r[1]:
            by_key.setdefault(k, []).append(r)
    for down, keys, moved, shown, every in da:
        near = [r for k in keys for r in by_key.get(k, ())]
        was = said(near, not down, keys, moved)
        # "cut prices 10% and raised wages 10%" in the other order: the second clause names no subject.
        kept = any(r[0] == down and r[1] & keys and (r[4] & every or not r[4]) for r in near)
        if was and not kept and not said(near, down, keys, moved):
            out.append((shown.lower(), f"{was[3]} -> {shown} (the direction was turned)", shown, "direction"))
    return list(dict.fromkeys(out))


def _flips(before, after):
    """Every claim turned round, as (claim, msg, words of AFTER, kind): "not all", a plain "not", limits, order and
    the direction of a figure."""
    rows = (_universal_flips(before, after) + _limit_flips(before, after) + _order_flips(before, after)[0]
            + _not_flips(before, after) + _exception_flips(before, after) + _direction_flips(before, after))
    return list({r[0]: r for r in reversed(rows)}.values())[::-1]


FLIP_KINDS = {"dropped": "negation", "added": "negation", "limit": "limit", "order": "order", "direction": "direction"}


def order_report(before, after):
    notes = _order_flips(before, after)[1]
    if not notes:
        return []
    return [f"BEFORE AND AFTER MAY BE TURNED ROUND ({len(notes)}), a note, not a failure:"] + \
        [f"    {n}" for n in notes] + ["Read each against the before text and put a turned order back."]


# --- extraction -----------------------------------------------------------------------------

def _blank(line: str, a: int, b: int) -> str:
    return line[:a] + " " * (b - a) + line[b:]


def extract(text: str, names=frozenset()):
    """[(line_no, kind, item, match_key, line_text)] for every fact in the rewrite."""
    items = []
    heads = table_heads(text.splitlines())
    for no, line in enumerate(text.splitlines(), 1):
        orig, work = line, line
        if LIST_MARK.match(work):
            work = LIST_MARK.sub(lambda m: " " * len(m.group(0)), work, 1)

        def take(rx, kind, key=lambda m: m.group(0)):
            nonlocal work
            for m in list(rx.finditer(work)):
                items.append((no, kind, m.group(0), key(m), orig))
                work = _blank(work, m.start(), m.end())

        take(URL, "url", lambda m: url_key(m.group(0)).lower())
        # A quote mark inside a code span opens no quote.
        for m in list(QUOTE.finditer(IDENT.sub(lambda c: c.group(0).replace('"', "\u2033"), work))):
            q = m.group(1) or m.group(2)
            items.append((no, "quote", m.group(0), q, orig))
            work = _blank(work, m.start(), m.end())
        for m in list(IDENT.finditer(work)):
            code = orig[m.start():m.end()].strip("`").strip()  # with any link in it, blanked in work
            # A number, date or ticket in backticks is read as one below.
            if re.search(rf"[{_LET}]", code) and not (TICKET.fullmatch(code) or NUMBER.fullmatch(code) or date_hits(code)):
                items.append((no, "code", m.group(0), code, orig))
                work = _blank(work, m.start(), m.end())
        take(PATH, "path", lambda m: path_key(m.group(0)))
        take(TICKET, "ticket")
        for a, b, raw, quarter, said in quarter_hits(work):
            if said and quarter[1]:
                items.append((no, "date", raw, raw, orig))
                work = _blank(work, a, b)
        take(QUARTER, "date")
        for (a, b, raw, cands) in date_hits(work):
            items.append((no, "date", raw, cands, orig))
        for (a, b, _r, _c) in date_hits(work):
            work = _blank(work, a, b)

        take(CLOCK, "number", clock_keys)
        for m in list(VERSION.finditer(work)):
            # "version 2" is the source's v2 or version 2, never any other 2; a dotted one may stand bare there
            items.append((no, "number", m.group(0), {f"v{m.group(1)}"} | ({m.group(1)} if "." in m.group(1) else set()), orig))
            work = _blank(work, m.start(), m.end())

        for n in number_hits(work, heads.get(no - 1, ())):
            if n.few:
                continue
            shown = f"{n.shown} {n.unit}" if n.unit and n.unit.lower() not in NOT_UNIT else n.shown
            items.append((no, "percent" if n.pct else "number", shown, n.keys, orig))
            work = _blank(work, n.start, n.tail)

        for m in list(MULTI.finditer(work)):
            parts = m.group(0).split()
            lead = False
            while parts and parts[0].lower() in LEAD:
                parts.pop(0)
                lead = True
            # First word capitalised for its position (sentence or bullet start, a number's unit,
            # after a number+unit), not because it is a name: judge the run without it.
            positional = (not lead and parts
                          and not_a_name(work[:m.start()], orig[:m.start()], parts[0], names))
            if positional:
                parts.pop(0)
            if len(parts) >= 2:
                nm = strip_poss(" ".join(parts))
                items.append((no, "name", nm, nm, orig))
                work = _blank(work, m.start(), m.end())
            elif positional:
                # "Support Leads", "KB Field": one title-cased word left riding on a non-name.
                # A name only when known; never re-read below as a lone mid-sentence name.
                if parts and strip_poss(parts[0]).lower() in names:
                    items.append((no, "name", strip_poss(parts[0]), strip_poss(parts[0]), orig))
                work = _blank(work, m.start(), m.end())
        for m in SINGLE.finditer(work):
            w = strip_poss(m.group(0))
            if w in NOT_NAME or w.lower() in LEAD:
                continue
            if not_a_name(work[:m.start()], orig[:m.start()], w, names):
                continue
            items.append((no, "name", w, w, orig))
    return items


def check(rewrite: str, srcs: Sources, names=frozenset(), allow=()):
    """[(line_no, kind, item, line_text)] for every item in no source, and every claim of the sources turned
    round (_flips). allow: such claims changed on purpose, as the item prints them."""
    new, rewrite = [], nfc(rewrite)
    for (no, kind, item, key, line) in extract(rewrite, names):
        if kind == "date" and isinstance(key, list):
            ok = date_ok(key, srcs.dates) or srcs.has_text(item)
        elif kind == "date":
            ok = srcs.has_text(key) or srcs.has_quarter(key)
        elif kind in ("number", "percent"):
            ok = bool(key & srcs.numbers)
        elif kind == "quote":
            ok = srcs.has_quote(key)
        elif kind == "url":
            ok = key in srcs.urls
        elif kind == "path":
            ok = srcs.has_path(key)
        elif kind == "code":  # the words, not the backticks
            ok = srcs.has_text(key) or srcs.has_quote(key) or srcs.has_path(path_key(key))
        else:
            ok = srcs.has_text(key)
        if not ok:
            new.append((no, kind, item, line))
    lines = rewrite.split("\n")
    for shown in unsigned(rewrite, srcs.raw):
        no = next((i for i, ln in enumerate(lines, 1) if shown in ln), 1)
        new.append((no, "number", shown, lines[no - 1]))
    return new + [(no, kind, claim, lines[no - 1]) for no, kind, claim, _msg in turned_claims(rewrite, srcs, allow)]


def turned_claims(rewrite, srcs, allow=()):
    """[(line_no, kind, claim, message)] for each claim that check reports as turned round: a "not all", a
    limit, or a "before"."""
    out = []
    for claim, msg, shown, how in _flips(srcs.raw, rewrite):
        if not _allowed(claim, allow):
            m = re.search(r"\W+".join(map(re.escape, re.findall(r"\w+", shown))), rewrite)
            out.append((rewrite.count("\n", 0, m.start()) + 1 if m else 1, FLIP_KINDS[how], claim, msg))
    return out


def report(new, rewrite_name: str, n_sources: int):
    if not new:
        return [f"CLEAN: every number, date, name, quote and ticket in {rewrite_name} is in one of "
                f"the {n_sources} source(s)."]
    seen, rows = {}, []
    for (no, kind, item, line) in new:
        k = (kind, fold(item))
        if k in seen:
            seen[k].append(no)
            continue
        seen[k] = []
        rows.append((no, kind, item, line, seen[k]))
    out = [f"NEW in {rewrite_name}, found in none of the {n_sources} source(s) ({len(rows)}):"]
    for (no, kind, item, line, more) in rows:
        also = f" (also line {', '.join(map(str, more))})" if more else ""
        out.append(f"  line {no}{also}  {kind}  \"{item}\"")
        out.append(f"      | {line.strip()[:160]}")
    for flip, why in (("negation", 'a source says "not all" (every, always) where this text says it of all'),
                      ("limit", 'a source says "only" or "some" where this text says it of everyone or all'),
                      ("order", 'a source says "before" where this text says "after"')):
        if any(kind == flip for _no, kind, *_rest in rows):
            out.append(f'{flip}: {why}, or the other way. Changed on purpose: --allow-drop "<the words shown>".')
    out.append("Fix each: cut or correct it, or trace it to a source and pass that source too, or "
               "write [NEED SPECIFIC: what is missing]. Then rerun.")
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["verify"]:
        return verify_main(argv[1:])
    if argv[:1] == ["budget"]:
        return budget_main(argv[1:])
    ap = argparse.ArgumentParser(description="Flag facts in a rewrite that no source holds, quotes not in "
                                 "the named speaker's turns and counts that do not match their list. "
                                 "`deslop_facts.py verify <before> <after>` checks the other direction.",
                                 epilog="Not read, so map each clause yourself: a claim that is also reworded, who did what, "
                                 "a word swapped for its opposite, certainty, the order of steps.")
    ap.add_argument("rewrite")
    ap.add_argument("sources", nargs="+")
    ap.add_argument("--names", default="", help="extra known names, comma-separated")
    ap.add_argument("--allow-drop", action="append", default=[], metavar="TEXT",
                    help="a negation, a limit, an order or a direction changed on purpose, as its row shows it; repeatable")
    a = ap.parse_args(argv)
    try:
        text = pathlib.Path(a.rewrite).read_text(encoding="utf-8", errors="replace")
        texts = read_sources(a.sources)
    except OSError as e:
        print(f"deslop-facts: {e}", file=sys.stderr)
        return 3
    names = known_names(a.names.split(","))
    srcs = Sources(texts)
    new = check(text, srcs, names, a.allow_drop)
    claims = claim_problems(text, Library(a.sources, pathlib.Path(a.rewrite).resolve().parent))
    # Claims, not tokens: each clause must map to a source clause with no new range, actor,
    # condition or qualifier (deslop_claims.py). No word floor: short text gets it too.
    # A limit lifted on purpose is waived here too: its "anyone" is the same change.
    waived = [norm(c) for c, *_rest in _flips(srcs.raw, nfc(text)) if _allowed(c, a.allow_drop)] if a.allow_drop else ()
    added = [r for r in deslop_claims.check(text, texts)
             if r[1] != "qualifier" or not any(c in norm(r[3]) for c in waived)]
    print("\n".join(report(new, a.rewrite, len(texts)) + claim_report(claims) + deslop_claims.report(added, a.rewrite)
                    + order_report(srcs.raw, nfc(text)) + weekday_report(weekday_problems(text))))
    return 1 if new or added or any(c[1] != "note" for c in claims) else 0


def claim_report(claims):
    out = []
    bad = [c for c in claims if c[1] != "note"]
    if bad:
        out.append(f"WRONG ({len(bad)}):")
        for no, kind, _item, msg, line in bad:
            out.append(f"  line {no}  {kind}  {msg}")
            out.append(f"      | {line.strip()[:160]}")
    out += [f"  note: line {no}  {msg}" for no, kind, _i, msg, _l in claims if kind == "note"]
    return out


# --- lost facts: the tightening guard (`deslop_facts.py verify`) ---------------------------------

DEFAULT_FLOOR = 10.0

WORD = re.compile(r"\S+")

# Each pattern names a class of thing that must never disappear in a tightening pass. Ordered
# most-specific first, because a ticket id would otherwise be shredded into bare numbers.
FACTS = [
    # Ticket ids: ACME-123, SYNC-412, OPS-45.
    ("ticket", re.compile(r"\b[A-Z]{2,5}-[0-9]{1,6}\b")),
    # ISO dates and partial dates. Every dated claim in the brain uses this form.
    ("date", re.compile(r"\b[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?\b")),
    # URLs and file paths. A pointer is a fact.
    ("url", URL),
    ("path", PATH),
    ("ident", IDENT),
    # Numbers, percents, money, clock times and written dates: value_facts below, which reads them by value.
    # Capitalised multi-word names: products, vendors, teams, people. Words join on spaces or
    # tabs only, never a newline (same as MULTI). With \s+, "Globex Sync" ending
    # one line and "Acme Bank" opening a later one made the fake name
    # "Globex Sync\n\nAcme Bank", reported LOST whenever either line was edited.
    ("name", re.compile(rf"\b{_NAME}(?:[ \t]+{_NAME})+\b")),
]

# The brain's convention for quoting the owner. These are frozen by rule, not merely preserved.
# It never crosses bold or a blank line: '**"Restore" is no licence.** ... "x"*' is no quote of theirs.
OWNER_QUOTE = re.compile(r'\*"((?:(?!\*\*|\n[ \t]*\n).)+?)"\*', re.S)


def words(t: str) -> int:
    return len(WORD.findall(t))


_TIME = re.compile(r"(?:[ \t-]?(?:business|working|calendar|full)[ \t-]|[ \t-])?(second|sec|minute|min|hour|hr|day|week|month|quarter|year|ms|mo|yr|[smhdw])s?\b", re.I)
# "7 days" said as "a week", "1 hour" as "an hour" or "hourly": the same length of time.
_SAME_TIME = {("7", "day"): "week", ("3", "month"): "quarter"}


def _time_unit(line: str, n):
    """The unit of time a number counts ("7 days", "2-hour"), in the singular, or None."""
    m = _TIME.match(line, n.end)
    return m.group(1).lower() if m else None


def _time_said(shown_full: str, after: str, before: str = "") -> bool:
    """after gives this one-digit length of time in a word: "1 day" as "a day" or "daily", "7 days" as "a week"."""
    m = re.match(r"(\d)" + _TIME.pattern, shown_full, re.I)
    if not m:
        return False
    unit = {"sec": "second", "min": "minute", "hr": "hour", "yr": "year"}.get(m.group(2).lower(), m.group(2).lower())
    unit = unit if m.group(1) == "1" else _SAME_TIME.get((m.group(1), unit))
    if not unit:
        return False
    said = rf"\b(?:{unit}|{'dai' if unit == 'day' else unit}ly)\b"  # more of them than before had, its own "1 day" aside
    return len(re.findall("(?i)" + said, after)) > len(re.findall(r"(?i)(?<!\d[ \t-])" + said, before))


def value_facts(text: str, before=True):
    """Numbers and dates by value: ({shown: (kind, values, with its unit)}, every value, [(y, m, d)], {(quarter, year)}).

    before: the text facts may not leave. Its code spans are left to the ident pattern, and a bare
    single digit is left out: it is usually "one bullet, one idea" prose, and demanding its survival
    would block every legitimate rewrite. $5, 5x, 3k and "7 days" stay in. The after text gives every value."""
    facts, values, dates, quarters = {}, set(), [], set()
    heads = table_heads(text.splitlines())
    for i, line in enumerate(text.splitlines()):
        work = LIST_MARK.sub("", line, count=1)
        for rx in (URL, TICKET, FACT_PATH) + ((FACT_IDENT,) if before else ()):
            work = rx.sub(" ", work)
        for a, b, raw, quarter, said in quarter_hits(work):
            quarters.add(quarter)
            values.update([str(quarter[1])] if quarter[1] else [])
            if quarter[1] or not said:
                facts[raw] = ("date", quarter, raw)
            work = _blank(work, a, b)
        for a, b, raw, cands in date_hits(work):
            if raw[:1].islower():  # "may 12 customers ask": a verb, not a month
                continue
            if raw == "24/7":
                work = _blank(work, a, b)
                continue
            dates += cands
            values.update(str(c[0]) for c in cands if c[0])
            if not FACT_ISO.fullmatch(raw):  # the date pattern above holds the ISO ones
                facts[raw] = ("date", cands, raw)
            work = _blank(work, a, b)
        for m in list(CLOCK.finditer(work)):
            values |= clock_keys(m)
            facts[m.group(0)] = ("number", {f"{int(m.group(1))}:{m.group(2)}"}, m.group(0))
            work = _blank(work, m.start(), m.end())
        for m in list(VERSION.finditer(work)):  # lost_versions() holds a version; "v2.1" keeps a source's 2.1
            values |= {m.group(1)} if "." in m.group(1) else set()
            work = _blank(work, m.start(), m.end())
        for n in number_hits(work, heads.get(i, ())):
            values |= n.keys
            if n.suf in ("st", "nd", "rd", "th"):
                dates.append((None, None, int(n.core)) if n.core.isdigit() else (None, None, None))
                facts[n.shown] = ("date", [(None, None, int(n.core))] if n.core.isdigit() else [], n.shown)
            elif not n.few and (len(n.raw) > 1 or n.cur or n.pct or n.suf == "x" or 1 not in n.by or _time_unit(work, n)):
                facts[n.shown] = ("pct" if n.pct else "number", n.keys, f"{n.shown} {n.unit}" if n.unit else n.shown)
    return facts, values, dates, quarters


def signed_facts(text: str):
    """({shown: keys} of each percent or money with a minus, the keys the text also says are down in words)."""
    minus, fell = {}, set()
    for line in text.splitlines():
        for rx in (URL, FACT_PATH, FACT_IDENT):
            line = rx.sub(" ", line)
        starts, down = {m.end(): m.start() for m in MINUS.finditer(line)}, FELL.search(line)
        for n in number_hits(line):
            if not (n.pct or n.cur):
                continue
            if n.start in starts:
                minus[line[starts[n.start]:n.tail].strip()] = n.keys
            if down:
                fell |= n.keys
    return minus, fell


def unsigned(text: str, other: str):
    """The minus figures of text that other holds neither with a minus nor in a line that says down or fell."""
    minus, fell = signed_facts(other)
    known = fell.union(*minus.values())
    return [shown for shown, keys in signed_facts(text)[0].items() if not keys & known]


def lost_versions(before: str, after: str):
    """Each v2.1 or "version 2.1" of before that after does not hold, with or without the v."""
    def found(text):
        for rx in (URL, FACT_PATH, FACT_IDENT):
            text = rx.sub(" ", text)
        return {m.group(1): m.group(0) for m in VERSION.finditer(text)}
    have = {m.group(1) for m in VERSION.finditer(after)}
    return [shown for num, shown in found(before).items()
            if num not in have and not ("." in num and stands_in(num, after))]


def lost_values(before: str, after: str):
    """{kind: {shown: the same with its unit}} for each number and date of BEFORE that AFTER does not hold."""
    out = {}
    have, values, dates, quarters = value_facts(after, before=False)
    for shown, (kind, key, full) in value_facts(before)[0].items():
        if shown in have:
            continue
        if kind in ("number", "pct"):
            ok = bool(key & values) or _time_said(full, after, before)
        elif isinstance(key, tuple):
            ok = any(q == key[0] and (key[1] is None or y == key[1] or (y is None and str(key[1]) in values))
                     for q, y in quarters)
        else:
            ok = any((m is None or m == M) and (d is None or d == D) and (y is None or y == Y or (Y is None and str(y) in values))
                     for y, m, d in key for Y, M, D in dates)
            # "9/10 customers" is a ratio: both of its numbers will do.
            ok = ok or ("/" in shown and all(num_value(p) in values for p in shown.split("/")))
        if not ok:
            out.setdefault(kind, {})[shown] = full
    for shown in unsigned(before, after) + lost_versions(before, after):
        out.setdefault("number", {})[shown] = shown
    return out


def _dates_said(text: str):
    """[(date without its year, year or None, shown)] for each date, quarter and half of text."""
    out = []
    for line in text.splitlines():
        for _a, _b, raw, cands in date_hits(line):
            y, m, d = cands[0]
            out.append((("slash", m, d) if len(cands) == 2 and cands[0] != cands[1] else (m, d), y, raw))
        out += [(*quarter, raw) for _a, _b, raw, quarter, said in quarter_hits(line) if quarter[1] or not said]
    return out


def shared_dates(before: str, after: str):
    """A line for each date BEFORE says of several items and AFTER of fewer, while AFTER says another date more
    often: "Pay Globex" may have moved from March 3 to April 7, both dates still in the text. "Both due March 3"
    merges two and adds none, so it is no line."""
    b, a = _dates_said(before), _dates_said(after)
    said, years, counts = {key for key, _y, _s in b + a}, {}, {}

    def day(key):  # 3/4/2026 is the day the texts also say in words, whichever way it reads
        return next((k for k in (key[1:], key[:0:-1]) if k in said), key) if key[0] == "slash" else key
    for key, y, _s in b + a:
        years.setdefault(day(key), set()).update({y} - {None})
    for side, dates in enumerate((b, a)):
        for key, y, shown in dates:
            key = day(key)
            if y is None and len(years[key]) == 1:
                y = next(iter(years[key]))
            counts.setdefault((key, y), [0, 0, shown])[side] += 1
    more = [c for c in counts.values() if c[1] > c[0]]
    less = [c for c in counts.values() if c[0] > c[1] > 0]
    return [f"{x[2]}: said {x[0]} times before, {x[1]} now; {y[2]}: {y[0]} before, {y[1]} now" for x, y in zip(less, more)]


MIN_KEPT_QUOTE = 4  # words: "beta" in quotes is a label, a sentence in quotes is somebody's


def quote_facts(text: str):
    """The quoted spans and > lines of BEFORE, MIN_KEPT_QUOTE words or more. The owner's have their own check."""
    out, code = set(), S.fence_mask(text)
    text = OWNER_QUOTE.sub(lambda m: " " + "\n" * m.group(0).count("\n"), text)
    for no, line in enumerate(text.split("\n"), 1):
        if no in code:
            continue
        spans = [line.strip().lstrip(">").strip()] if line.lstrip().startswith(">") else \
            [m.group(1) or m.group(2) for m in  # a quote mark inside a code span opens no quote
             QUOTE.finditer(FACT_IDENT.sub(lambda c: c.group(0).replace('"', "\u2033"), line))]
        out.update(q.strip() for q in spans if q == q.strip() and len(norm(q).split()) >= MIN_KEPT_QUOTE)
    return out


# Verbatim text a tightening pass may not cut: blockquote lines and double-quoted spans (straight
# or curly, one line). They are frozen, so counting them in the floor made a quote-heavy file
# unable to reach 15% without --floor, however hard its own prose was cut.
BLOCKQUOTE = re.compile(r"(?m)^[ \t]*>.*$")
QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”')


def prose_words(t: str) -> int:
    """Words outside > lines and double-quoted spans: the part a pass is allowed to cut."""
    return words(QUOTED.sub(" ", BLOCKQUOTE.sub(" ", t)))


NAME_RX = dict(FACTS)["name"]
FACT_PATH, FACT_IDENT, FACT_ISO = (dict(FACTS)[k] for k in ("path", "ident", "date"))


def name_set(text: str, known=None):
    """Multi-word capitalised names, minus a first word capitalised for position.

    "Platform Teams want..." opening a bullet, or "15 KB Name" after a number, is not a name: the
    first word is capitalised because it starts the sentence, or it is the number's unit. Same
    rule as not_a_name above. A known name (knowledge/org/team.md) at a sentence start still counts.

    A run that sits only in a Title Case title line (a hype title, "Group By Is Here!"; not a heading) is the
    line's case, not a name, unless the same run also appears outside such lines. Without this, cutting
    a hype title failed the fact check on "By Is Here" and the run wrote a lesson about it. The run is skipped
    only when each of its words is an ordinary one (written in lower case elsewhere in the text, or a common
    title word such as "is", "here", "today"): a real name in a
    cut title ("Welcome Maren Holt Today!") still counts (the pm-deslop port, E1, 2026-12-18).
    """
    if known is None:
        known = known_names()
    out = set()
    lines = text.split("\n")
    body = "\n".join(l for l in lines if not _title_case_line(l))
    lowers = set(re.findall(rf"\b[{_LO}][{_LO}'’]*\b", text)) | LEAD | NOT_UNIT | TITLE_WORDS
    for m in NAME_RX.finditer(text):
        start = text.rfind("\n", 0, m.start()) + 1
        prefix = text[start:m.start()]
        end = text.find("\n", m.end())
        line = text[start:end if end >= 0 else len(text)]
        run = m.group(0).strip()
        first = run.split()[0]
        if not_a_name(prefix, prefix, first, known):
            run = re.sub(r"^\S+\s+", "", run, count=1)
        if len(run.split()) >= 2:
            if _title_case_line(line) and run not in body and all(w.lower() in lowers for w in run.split()):
                continue
            out.add(run)
    return out


# Regions written in capitals. Other capitals (API, SSO) are as often a describing word a cut may take.
REGION = re.compile(r"\b(?:EU|EEA|UK|US|USA|UAE|EMEA|APAC|LATAM|DACH|ANZ)\b(?!\$)")
_SAME_REGION = {"EU": "europe", "US": "america", "USA": "america", "UK": "britain"}
_CALENDAR = set(MONTHS) | {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
                          "mon", "tue", "tues", "wed", "thu", "thurs", "fri", "sat", "sun"}
_NO_ONE_WORD = _CALENDAR | LEAD | {"what", "which", "where", "who", "why", "how", "now", "next", "later", "out", "de", "ask", "note",
                                          "he", "she", "they", "you", "there", "here", "any", "some", "most", "many", "one", "only"}


def one_word_names(text: str, known=None) -> set:
    """One-word names, read as the added-facts direction reads them: a capitalised word mid-sentence, or a known name.
    A word the text also writes in lower case ("the Export button", "export") is no name, nor is a weekday, a month or a section's name after "§"."""
    names = known_names() if known is None else known
    lowers = set(re.findall(rf"\b[{_LO}][{_LO}'’]*\b", text))
    out = {item for _no, kind, item, _key, _line in extract(re.sub(r"§ ?\S+", "§", text), names) if kind == "name" and len(item.split()) == 1}
    for line in re.sub(r"§ ?\S+", "§", text).splitlines():  # "Yesterday Dana approved", "Only Enterprise plans": the name after a capital opener
        work = LIST_MARK.sub(lambda m: " " * len(m.group(0)), line, 1) if LIST_MARK.match(line) else line
        for m in MULTI.finditer(work):
            parts = m.group(0).split()
            if len(parts) == 2 and at_start(work[:m.start()]) and SINGLE.fullmatch(strip_poss(parts[1])):
                out.add(strip_poss(parts[1]))
    out = {w for w in out if w.lower() not in _NO_ONE_WORD and (w.lower() not in lowers or w.lower() in names)}
    bare = FACT_IDENT.sub(" ", FACT_PATH.sub(" ", URL.sub(" ", text)))
    return out | set(REGION.findall(bare))


def name_held(name: str, after: str, before: str = "") -> bool:
    """The one-word name is in after, in any case; a region also spelled out ("EU" as "Europe")."""
    if name in _SAME_REGION or REGION.fullmatch(name):  # "us" is no US
        same = _SAME_REGION.get(name)
        dotted = ".".join(name)
        return (stands_in(name, after) or dotted in after or (name == "USA" and stands_in("US", after))
                or bool(same and same in after.lower() and same not in before.lower()))
    if name == "Free" and re.search(r"(?i)\bpaid\b", after) and not re.search(r"(?i)\bpaid\b", before):  # "all plans except Free": "every paid plan"
        return True
    return stands_in(name.lower(), after.lower(), "name")


# Ordinary words a hype title capitalises ("Group By Is Here!", "Welcome ... Today!"): never a name there.
TITLE_WORDS = {"is", "are", "here", "now", "new", "live", "today", "big", "news", "welcome", "meet", "say",
               "hello", "launch", "launches", "launched", "launching", "coming", "soon", "back", "update",
               "updates", "exciting", "introducing", "announcing", "ready", "available", "finally", "first"}


def _title_case_line(line: str) -> bool:
    """A title line whose every word starts with a capital, 3 words or more. Not a markdown heading: a
    heading is structure and may carry the only mention of a name, so its runs still count."""
    if re.match(r"\s*#", line):
        return False
    words = re.findall(rf"[{_LET}][{_LET}'’]*", line)
    return len(words) >= 3 and all(w[0].isupper() for w in words)


# Punctuation the mechanical pass is SUPPOSED to rewrite. Folding it on both sides before
# comparing stops the verifier reading deslop.py's own sanctioned edit as a deletion. Example:
# `## Archived \u2014 notes\u2192trash` is a backticked span with an em
# dash in it, the em dash rule correctly replaced it, and the identifier then looked lost. Two of
# two rules colliding, and the em dash rule wins because the character is banned outright.
_FOLD = [
    (re.compile(r"\s*(?:\u2014|&mdash;|&#8212;)\s*"), ", "),
    (re.compile(r"[\u201c\u201d]"), '"'),
    (re.compile(r"[\u2018\u2019]"), "'"),
]


def _norm(t: str) -> str:
    """Whitespace-collapsed and punctuation-folded, for comparison only.

    A pass reflows lines, collapses runs of spaces and rewrites banned punctuation, all of which
    are legitimate, so comparing raw strings reports losses that did not happen. The fact is the
    tokens, not the spacing or the dash style between them.

    This only ever makes the check more permissive about FORM. It never makes it permissive about
    CONTENT: a number, name or ticket that actually disappeared still fails, because folding a
    dash does not conjure back a deleted digit.
    """
    t = re.sub(r"\s+", " ", t)
    for rx, repl in _FOLD:
        t = rx.sub(repl, t)
    return re.sub(r"\s+", " ", t)


def fact_set(text: str):
    """{kind: {value, ...}}, each pattern read against the ORIGINAL text.

    An earlier version blanked each match as it was consumed, to stop a ticket id also being
    counted as a bare number. That was wrong and it produced a false rejection on the first real
    file: `2025-03-14-notes-trash-archived.md` is one filename, the date pattern ran first and ate
    the date out of the middle of it, and the identifier pattern then matched the mangled remnant
    `\u0060    -notes-trash-archived.md\u0060`, which of course appears in no rewrite.

    Overlap is harmless. A ticket id counted as both a ticket and a name just means both have to
    survive, and both do, because they are the same characters. Destroying a composite fact to
    avoid double-counting trades a harmless duplicate for a false alarm, and a guard that cries
    wolf gets switched off.
    """
    out = {}
    for kind, rx in FACTS:
        if kind == "name":
            found = name_set(text)
        else:
            found = {m.group(0).strip() for m in rx.finditer(text)}
        if kind in ("url", "path"):  # the stop or comma after a link is the sentence's
            found = {u.rstrip(URL_END if kind == "url" else ".") for u in found}
        if found:
            out[kind] = found
    return out


def holds_code(value: str, hay: str) -> bool:
    """The code span or path value stands whole in hay, with or without its backticks: `guide` is not in guide-old."""
    bare = value.strip("`").strip()
    left = r"(?<![^\W_])(?<![^\W_][-/\\.])" if value[:1] == "`" and bare[:1].isalnum() else r"(?<![^\W_])" if bare[:1].isalnum() else ""
    right = r"(?!_*[^\W_]|[-/\\.][^\W_])" if bare[-1:].isalnum() else ""
    return value[:1] == "`" and value in hay or re.search(left + re.escape(bare) + right, hay) is not None


def stands_in(value: str, hay: str, kind: str = "") -> bool:
    """value is in hay as a whole token: ACME-12 is not in ACME-123, nor 12% in 112%. A name may gain a plural s."""
    left = r"(?<![^\W_])" if value[:1].isalnum() else ""
    right = r"(?![^\W_])" if value[-1:].isalnum() else ""
    if value[:1].isdigit():
        left += r"(?<!\d[.,])"
    if value[-1:].isdigit():
        right += r"(?![.,]\d)"
    if kind == "name":
        right = r"(?:s\b|(?![^\W_]))"
    return re.search(left + re.escape(value) + right, hay) is not None


def _allowed(value: str, allow):
    """The --allow-drop text that covers this lost fact, if any. Exact match only."""
    v = _norm(value).strip("`").strip()
    for tok in allow:
        if v == _norm(tok).strip("`").strip():
            return tok
    return None


def verify(before: str, after: str, floor: float = DEFAULT_FLOOR, allow_drop=(), grew: str = "", today=None):
    """(ok, rc, report lines). allow_drop: facts cut on purpose; listed, never silent.
    grew: the owner's ask to add content; the floor does not apply, the facts check does."""
    owner_b, owner_a = before, after  # the owner's words are compared as typed
    before, after = nfc(before), nfc(after)
    lines, rc = [], 0
    dropped, used = [], set()
    wb, wa = words(before), words(after)
    tcut = (wb - wa) / wb * 100 if wb else 0.0
    pb, pa = prose_words(before), prose_words(after)
    lines.append(f"words {wb} -> {wa}, cut {tcut:.1f}% (all text)")
    if pb:
        # The floor is measured on the prose: quotes and > lines are frozen, so they can't count.
        cut = (pb - pa) / pb * 100
        lines.append(f"prose words {pb} -> {pa}, cut {cut:.1f}% (excluding > lines and "
                     f"\"quoted\" spans; floor {floor:.0f}% applies here)")
    else:
        cut = tcut
        lines.append(f"prose words 0, nothing outside quotes; floor {floor:.0f}% applies to all text")

    fb = fact_set(before)
    after_n, after_words = _norm(after), norm(after)
    after_urls = {url_key(u) for u in URL.findall(after)}
    after_paths = after_n.replace("\\", "/")

    def held(kind, v):
        if kind == "url":
            return url_key(v) in after_urls
        if kind == "path":
            return holds_code(path_key(_norm(v)), after_paths)
        return holds_code(_norm(v), after_n) if kind == "ident" else stands_in(_norm(v), after_n, kind)
    gone = {kind: {v: v for v in vs if not held(kind, v)} for kind, vs in fb.items()}
    gone.setdefault("name", {}).update({v: v for v in one_word_names(before) if not name_held(v, after_n, before)})
    for kind, vs in lost_values(before, after).items():
        gone.setdefault(kind, {}).update(vs)
    for claim, msg, _shown, how in _flips(before, after):
        gone.setdefault(FLIP_KINDS[how], {})[f'{msg}; on purpose: --allow-drop "{claim}"'] = claim
    gone["quote"] = {q: q for q in quote_facts(before) if locate(after_words, q)[0] is None}
    lost_total = 0
    for kind in sorted(gone):
        lost = sorted(gone[kind])
        kept = []
        for v in lost:
            tok = _allowed(v, allow_drop) or _allowed(gone[kind][v], allow_drop)
            if tok is None:
                kept.append(v)
            else:
                used.add(tok)
                dropped.append((kind, v))
        lost = kept
        if lost:
            lost_total += len(lost)
            lines.append(f"LOST {kind} ({len(lost)}):")
            for v in lost[:12]:
                lines.append(f"    {v}")
            if len(lost) > 12:
                lines.append(f"    ... {len(lost) - 12} more")

    # Byte for byte: the marks, dashes and spacing are the owner's too.
    qlost = sorted({m.group(0) for m in OWNER_QUOTE.finditer(owner_b) if m.group(0) not in owner_a})
    if qlost:
        lines.append(f"THE OWNER'S WORDS CHANGED ({len(qlost)}). These are frozen by rule:")
        for q in qlost[:6]:
            lines.append(f"    {q[:100]}")

    if dropped:
        lines.append(f"DROPPED ON PURPOSE (--allow-drop, {len(dropped)}):")
        for kind, v in dropped:
            lines.append(f"    {kind}: {v}")
    for tok in allow_drop:
        if tok not in used:
            lines.append(f"note: --allow-drop {tok!r} matched no lost fact, so it did nothing")

    moved = shared_dates(before, after)
    if moved:
        lines.append(f"A DATE MAY HAVE MOVED TO ANOTHER ITEM ({len(moved)}), a note, not a failure:")
        lines += [f"    {m}" for m in moved]
        lines.append("Read each item with one of these dates against the before text and put a moved date back.")
    lines.extend(order_report(before, after))
    lines.extend(weekday_report(weekday_problems(after, today)))

    if lost_total or qlost:
        rc = 1
        lines.append("REJECTED: the cut deleted something it may not delete. Restore it and cut "
                     "elsewhere. The floor is facts, numbers, names, tickets and the owner's own words.")
    elif grew:
        kept = (f"every other fact still present, {len(dropped)} dropped on purpose (listed above)"
                if dropped else "every fact still present")
        lines.append(f"PASSED: grew on the owner's ask ({grew}), so no floor; {kept}, the owner's words untouched.")
    elif cut < floor:
        rc = 2
        lines.append(f"REJECTED: only {cut:.1f}% came out, floor is {floor:.0f}%. AGENTS.md: if "
                     f"another pass can still cut {floor:.0f}% without losing a fact, it was not tightened.")
    else:
        kept = (f"every other fact still present, {len(dropped)} dropped on purpose (listed above)"
                if dropped else "every fact still present")
        lines.append(f"PASSED: {cut:.1f}% out, {kept}, the owner's words untouched.")
    return rc == 0, rc, lines


def configured_floor(after_path=None, config_arg=None) -> float:
    """PERSONAL.md § Tightening strength's floor, via config writing.floorPercent; DEFAULT_FLOOR when unset."""
    import deslop as D  # finds brain.config.json the same way for the writing settings
    w = D.config_writing(D.find_config(after_path, config_arg))
    try:
        v = float(w.get("floorPercent"))
        return v if v >= 0 else DEFAULT_FLOOR
    except (TypeError, ValueError):
        return DEFAULT_FLOOR


DEFAULT_DRAFT_TARGET = 40.0


def configured_target(path=None, config_arg=None) -> float:
    """PERSONAL.md § Tightening strength's draft target, via config writing.draftTargetPercent: the most a
    draft someone else wrote may keep, as a percent of its words. DEFAULT_DRAFT_TARGET when unset."""
    import deslop as D
    w = D.config_writing(D.find_config(path, config_arg))
    try:
        v = float(w.get("draftTargetPercent"))
        return v if 0 < v <= 100 else DEFAULT_DRAFT_TARGET
    except (TypeError, ValueError):
        return DEFAULT_DRAFT_TARGET


def budget(text: str, target: float):
    """(input words, the most the rewrite may hold). Counted on the whole text, quotes and frozen lines
    included, as a reader or a word counter sees it: frozen text is part of the length the reader gets,
    so the prose around it has to give the room."""
    n = words(text)
    return n, int(n * target / 100)


WORDS_PER_FACT = 8  # the working brain owner's lines have a median of 11 words, and a line often holds two facts


def fact_count(arg):
    """--facts: a number, or a file with one fact per non-empty line (the stage 0c fact list)."""
    if arg is None:
        return None
    if str(arg).strip().isdigit():
        return int(arg)
    try:
        lines = pathlib.Path(arg).read_text("utf-8").splitlines()
    except OSError as e:
        raise SystemExit(f"deslop-budget: --facts {arg}: {e}")
    return sum(1 for ln in lines if ln.strip() and not ln.lstrip().startswith("#"))


def budget_k(n, k, cap=None, facts=None):
    """The budget K and why. The draft target k and the kind's cap set the length; a fact list sets a
    floor of WORDS_PER_FACT words a fact, since a cap made for a short message cannot hold a long one's
    facts (r7: a 55-word cap on a 12-fact email dropped facts in every run). Never above the input."""
    base, why = k, "the draft target"
    if cap and cap < k:
        base, why = cap, "the cap for this kind"
    if facts:
        need = min(facts * WORDS_PER_FACT, n)
        if need > base:
            return need, f"{facts} facts at {WORDS_PER_FACT} words each; {why} was {base}"
    return base, why


def budget_main(argv=None):
    ap = argparse.ArgumentParser(prog="deslop_facts.py budget",
                                 description="The word budget for a rewrite of a draft: count it before you write. "
                                             "Models cannot count their own words, so the number comes from here.")
    ap.add_argument("file")
    ap.add_argument("--target", type=float, default=None,
                    help="percent of the input's words the rewrite may keep (default: config "
                         "writing.draftTargetPercent, else 40)")
    ap.add_argument("--config")
    ap.add_argument("--cap", type=int, default=None,
                    help="the most words this kind of text holds (a message or email: the owner's sent-message length "
                         "in the voice profile); the budget is the lower of the two")
    ap.add_argument("--facts", default=None, metavar="N|FILE",
                    help="the fact list (stage 0c), a count or a file with one fact per line: the budget is never "
                         f"under {WORDS_PER_FACT} words a fact, so a cap cannot force a fact out")
    a = ap.parse_args(argv)
    try:
        text = pathlib.Path(a.file).read_text("utf-8")
    except OSError as e:
        print(f"deslop-budget: {e}", file=sys.stderr)
        return 3
    target = configured_target(a.file, a.config) if a.target is None else a.target
    n, k = budget(text, target)
    kk, why = budget_k(n, k, a.cap, fact_count(a.facts))
    if kk != k:
        print(f"Input: {n} words. Write at most {kk} words ({why}; {target:g}% of {n} is {k}); cut at least {n - kk}.")
    else:
        print(f"Input: {n} words. Write at most {kk} words ({target:g}% of {n}); cut at least {n - kk}.")
    floor, lowered = 100 - target, ""
    if target != configured_target(a.file, a.config):  # verify --draft knows only the configured target
        lowered = f' --floor {floor:g} --reason "budget target {target:g}%"'
    if kk > k:  # the facts need more than the draft target: the floor follows, or text inside the budget fails
        floor = int(100 * (n - kk) / n) if n else 0
        lowered = f' --floor {floor} --reason "facts left"'
    print(f"Then: deslop_facts.py verify <before> <after> --draft{lowered} --cap {kk} (fails over {kk} words, "
          f"and a cut under {floor:g}% of the prose).")
    return 0


def verify_main(argv=None):
    ap = argparse.ArgumentParser(prog="deslop_facts.py verify", description="Verify a tightening pass kept every fact.")
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--floor", type=float, default=None,
                    help="minimum percent of words that must come out (default: config writing.floorPercent, "
                         "else 10)")
    ap.add_argument("--config", help="the brain.config.json to read the floor from (default: found as deslop.py finds it)")
    ap.add_argument("--quiet", action="store_true", help="print only the verdict line")
    ap.add_argument("--allow-drop", action="append", default=[], metavar="TEXT",
                    help="a fact cut on purpose, exact text; repeatable. Listed in the output. "
                         "Never covers the owner's quoted words")
    ap.add_argument("--reason", help="why --floor is under the configured floor (clarity over the floor)")
    ap.add_argument("--grew", default="", metavar="ASK",
                    help="the owner asked to add content: the owner's ask, in the owner's words. Skips the floor")
    ap.add_argument("--cap", type=int, default=None,
                    help="the budget's K: fails (exit 2) when AFTER holds over K words (the whole text), whatever "
                         "the floor, so a 'facts left' floor cannot carry a text past its length")
    ap.add_argument("--draft", action="store_true",
                    help="a draft someone else wrote (an AI draft, a template): the floor is 100 minus the draft "
                         "target (config writing.draftTargetPercent, else 40), so 60%% by default, chat text too")
    a = ap.parse_args(argv)
    try:
        b = pathlib.Path(a.before).read_text("utf-8")
        f = pathlib.Path(a.after).read_text("utf-8")
    except OSError as e:
        print(f"deslop-verify: {e}", file=sys.stderr)
        return 3
    set_floor = (100 - configured_target(a.after, a.config)) if a.draft else configured_floor(a.after, a.config)
    floor = set_floor if a.floor is None else a.floor
    ok, rc, lines = verify(b, f, floor, tuple(a.allow_drop), a.grew.strip())
    if rc == 0 and a.cap and words(f) > a.cap:
        rc = 2
        lines.append(f"REJECTED: {words(f)} words, the cap is {a.cap}, counted on the whole text as a reader sees it. "
                     "Cut a frame or a repeated word, never a fact: write it again from the fact list, one plain "
                     "sentence per fact.")
    print(lines[-1] if a.quiet else "\n".join(lines))
    if rc != 0:
        return rc
    if a.grew.strip():
        print(f"grew on the owner's ask: {a.grew.strip()}. Say this in your reply.")
    elif floor < set_floor:
        reason = (a.reason or "").strip().rstrip(".")
        print(f"floor lowered to {floor:g}: {reason or 'no reason given'}.")
        pb, pa = prose_words(b), prose_words(f)
        if not pb:
            pb, pa = words(b), words(f)
        cut = (pb - pa) / pb * 100 if pb else 100.0
        # Floor 0 with no --draft is the owner's own chat text or a check against notes: no limit to miss.
        if cut < set_floor and (a.draft or floor > 0):
            why = ", because the rest is facts" if reason in ("", "facts left") else f" ({reason})"
            print(f"WARNING LINE for the reply: Longer than your limit: {cut:.0f}% came out, not {set_floor:.0f}%{why}.")
    return 0


RECEIPT_NAME = re.compile(r"^[0-9a-f]{64}\.json$")


def prune_receipts(store, days: int, keep=None, now: float | None = None) -> int:
    """Delete receipts (<sha256>.json) and worklist marks in store older than days, by mtime.
    Never the keep file, never anything else in the folder. Returns how many went."""
    if days <= 0:
        return 0
    cutoff = (time.time() if now is None else now) - days * 86400
    store = pathlib.Path(store)
    keep = pathlib.Path(keep).resolve() if keep else None
    gone = 0
    for folder, pat in ((store, RECEIPT_NAME), (store / "worklist", re.compile(r"\.json$"))):
        if not folder.is_dir():
            continue
        for f in folder.iterdir():
            if not (f.is_file() and pat.search(f.name)) or (keep and f.resolve() == keep):
                continue
            try:
                if f.stat().st_mtime < cutoff:
                    f.unlink()
                    gone += 1
            except OSError:
                pass
    return gone


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
