#!/usr/bin/env python3
"""Deterministic de-slopper. Cuts what can be cut by rule, flags what needs a human.

The ask: a strong de-slopper that makes text as short and tight as possible while keeping its
context, strips the banned phrases, and always runs.

WHAT THIS IS, AND WHAT IT IS NOT

This tool does the mechanical two thirds: the substitutions that are always right, the deletions
that never lose a fact, and the measurements that prove a pass actually ran. It does NOT rewrite
prose for meaning, because a regex that reshapes a sentence loses facts, and the banlist's own
floor is "facts, numbers, names, tickets, meaning-changing caveats" (AGENTS.md, Output style).

So it splits its work in two and is honest about which is which:

  REWRITES  applied automatically. Every one is meaning-preserving by construction: a synonym
            swap, a punctuation swap, or the deletion of a word that carried no information.
  FLAGS     reported, never auto-applied. Splitting a 34-word bullet or replacing "several
            customers" with the real names needs knowledge the file does not contain.

The split is the design, not a shortcut. A tool that silently rewrote the flagged class would
be the thing that quietly deletes a number, which is the one failure the banlist forbids outright.

WHY IT CANNOT SILENTLY NOT RUN

That is the complaint this file exists to answer. Three properties, all enforced here:

  1. --check exits 1 while any rewrite is still unapplied or any flag is outstanding. A caller
     that ignores the exit code is the caller's bug, and the gate's PreToolUse deny already
     refuses to let an unscanned file leave.
  2. A pass that changes nothing is reported as a FAILED PASS, not as success. AGENTS.md:
     "A pass that does not shrink the text did not run". Silence and success look different.
  3. It reports the word count before and after, every time, unasked. "A tighten pass with no
     number is not a tighten pass."

Usage:
  deslop.py <file> [file...]         report only, change nothing, exit 1 if slop remains
  deslop.py --write <file> [file...] rewrite the file in place, print the report (--in-place too)
  deslop.py --check <file> [file...] report only, change nothing, exit 1 if slop remains
  deslop.py --stdin                  read stdin, write de-slopped text to stdout, report to stderr
  deslop.py --dest ticket|answer|internal|artifact   where the text is going, default internal
                                     (linear is an alias for ticket)
  deslop.py --kind prd|deck <file>   the artifact kind; prd and deck skip ## headings in bold-leadins
  deslop.py --config FILE <file>     the brain.config.json whose `writing` settings apply (default:
                                     PM_BRAIN_CONFIG, BRAIN_CONFIG, then one in the file's folder or above)
  deslop.py --since-head <file>...   also count the cut against the last commit
  deslop.py --dupes <dir>            passages said twice inside one folder
  deslop.py --copies <file> [--in <dir>]   other files holding the same passages
  deslop.py --banlist-copies [<dir>]       prose files carrying a second copy of the banlist
  deslop.py --selftest               run core/scripts/deslop-fixtures.txt
  deslop.py --help                   this text

Exit: 0 clean or fully fixed, 1 slop remains (flags outstanding), 2 usage or read error.

WRITING SETTINGS. Taste is the owner's, not this file's: PERSONAL.md § Writing taste and § Tightening
strength, read through brain.config.json `writing` (core/scripts/make_config.py). Em dashes: zero rewrites
them to a comma (a semicolon, or a full stop when Semicolons is avoid, between two sentences, a colon after a label before "we ship"), avoid flags them, allowed (the default) leaves them. Bare lines: yes strips the "-"
marker on answers and artifacts. Bullet periods: drop takes the stop off a one-sentence bullet.
Bullet ceiling: the long-bullet flag, 0 for off. No config found: the defaults in STYLE_DEFAULT.

DESTINATION. One rule in the banlist is not decidable from the text: the bullet marker. Ticket
text uses `*`; answers and cells use bare lines when the owner sets them. A dash bullet in a brain file breaks nothing, and
most brain files, AGENTS.md included, use dash bullets. So the marker rule fires only when you say where the text is going,
and the report names the destination it used every run. Default is internal: marker rule off.
--dest artifact and --dest answer strip a leading "-" or "+" to a bare line (rule dash-bullet) when
the Bare lines setting is yes.
A scan of a rendered artifact runs with --dest artifact.

Scope: customer-facing rendered text only. Code, JSON, SQL and config are exempt by rule, so
this refuses to run on them rather than mangling them.
"""

from __future__ import annotations

import json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import deslop_structural as S  # noqa: E402  - the counting and parsing half, same rule set

WORD = re.compile(r"\S+")

# Extensions this will touch. Code and data are exempt from de-slop by rule, and a substitution
# pass over source would corrupt it, so they are refused rather than skipped quietly.
TEXT_EXT = {".md", ".markdown", ".txt", ".html", ".htm"}
# Rewriting is only ever safe on plain prose. An .html file carries <script> and <style>, and a
# substitution pass over those corrupts code: a generated dashboard page with an embedded data
# payload reports dozens of candidate rewrites, nearly all of them inside its JS and JSON. HTML is
# therefore report-only. That is not a limitation: a rendered page is output, and the fix belongs
# in its source. De-slop the markdown or the generator's strings, then rebuild.
FIX_EXT = {".md", ".markdown", ".txt"}
CODE_EXT = {".py", ".js", ".ts", ".json", ".sql", ".yaml", ".yml", ".toml", ".sh", ".css"}


def _verb(base, third):
    """The plain verb in the form the original had: group 1 of the pattern is the -s of the third person."""
    return lambda m: _preserve_case(m.group(0), third if m.group(1) else base)


# "aware of the fact that" cannot become "aware of that": after a preposition the phrase stays.
_AFTER_PREP = "".join(rf"(?<!\b{w}\s)" for w in (
    "of", "to", "by", "in", "on", "at", "for", "from", "with", "about", "over", "upon", "into", "beyond",
    "against", "through", "without", "despite", "notwithstanding"))
# "our endeavour to" is the noun: "our try to" is no sentence.
_NOT_NOUN = "".join(rf"(?<!\b{w}\s)" for w in ("a", "an", "the", "our", "my", "his", "her", "its", "their", "this", "that"))


# What follows a dash when it is a sentence of its own: "we're on it", "there's a fix", "we know why".
_CLAUSE = (r"(?P<clause>[ \t]*(?i:(?:I|you|we|they|he|she|it|this|that|these|those|there|here|let)['\u2019](?:re|s|ll|ve|d|m)\b"
           r"|(?:I|we|they|he|she)\b(?=[ \t]+(?!(?:and|or|who|said|says)\b)[a-z])))?"
           r"(?P<first>[ \t]*[*_]{0,3}[a-z]+(?!\w|[./]\w))?")
_DASH = re.compile("\u2014|&mdash;|&#8212;")
_SENTENCE_END = re.compile(r"[.!?][\"')\]*]*\s|\n")
_SUBORDINATE = re.compile(r"\W*(?:if|when|whenever|once|since|because|as|while|although|though|unless|until|after|before)\b[^,]*$", re.I)
_SENTENCE_WINDOW = 400


# The same for a clause that opens on a noun: "the old one is out". Only a verb that is hardly ever a noun
# counts ("the sync breaks" may be two nouns), and any doubt about the words before it keeps the comma.
_VERB = set("""is are was were isn't aren't wasn't weren't has have had hasn't haven't hadn't will won't would
    wouldn't can can't cannot could couldn't should shouldn't must may might does doesn't do don't did didn't went
    came became took gave knew began broke fell goes comes becomes gets gives takes makes keeps knows seems
    exists happens needs""".split())
_SUBJECT = set("i we you they he she it there here this that these those".split())
_PREPOSITION = set("of in on at for from with about to by".split())
# None of these stands inside a plain subject: a joining or relative word, or one that opens a phrase.
_NOT_IN_SUBJECT = set("""and or but nor yet so if when whenever once since because as while although though unless
    until till after before than like which who whom whose where what why how whether whatever whoever that i we he
    she they you it there not only just even maybe perhaps mostly mainly especially including without per via plus
    to by about being then""".split())
_DETERMINER = set("the a an this that these those our your their its his her my no each every another any".split())
_ONE_OF_IT = set("a an this that each every another one".split())
# "the one thing customers can see": the verb belongs to the noun nearest to it, the whole is a phrase.
_HEAD_NOUN = set("thing things one ones way ways place places part parts reason reasons time day moment kind".split())
# The same without one: "the export customers have asked for", "the tool everyone can see".
_WHO = set("""customers users people teams admins buyers clients readers developers engineers everyone everybody
    anyone anybody nobody someone somebody""".split())
_IMPERATIVE = re.compile(r"(?:please )?(?:(?:do not|don't|never|always) (?!\w+ed\b)[a-z]|(?:use|keep|ask|read|run|add|write|make|put"
                         r"|send|pick|see|check|open|leave|skip|drop|cut|fix|move|take|give|start|stop) (?:the|a|an|this|that"
                         r"|these|those|it|them|your|our|its|their|no|one|only|every|each|all|any|in|on|at|to|with|from|for)\b)", re.I)
_TOKEN = re.compile("\\s*[*_]{0,3}(\ue000\\d+\ue001|[$\\w](?:[\\w'\u2019/.%-]*[\\w%])?)[*_]{0,3}(?=[\\s.!?,;:)|]|$)")
_SUBJECT_WORDS = 7


def _tokens(s, limit):
    """The words s opens with, up to the first mark between two of them."""
    out, at = [], 0
    while len(out) < limit:
        t = _TOKEN.match(s, at)
        if not t:
            break
        out.append(t.group(1).replace("\u2019", "'"))
        at = t.end()
    return out


def _plural(word):
    return len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is", "'s"))


def _is_clause(s):
    """True when s surely opens with a subject and its verb."""
    cased = _tokens(s, _SUBJECT_WORDS + 2)
    w = [x.lower() for x in cased]
    if len(w) < 3:
        return False
    if w[0] in _SUBJECT and w[1] in _VERB:
        return True
    for k in range(1, len(w) - 1):
        if w[k - 1] in _NOT_IN_SUBJECT or w[k - 1] in _PREPOSITION and k == 1:
            return False
        if w[k] not in _VERB or w[k] == "needs" and w[k + 1] not in _DETERMINER | {"to", "more"}:
            continue
        subject = w[:k]
        if subject[-1] in _DETERMINER | _PREPOSITION:
            return False
        for i, (a, b) in enumerate(zip(subject, subject[1:])):
            if b in _DETERMINER and a not in _PREPOSITION and a not in ("all", "both", "half"):
                return False
            if b in _PREPOSITION or a in _PREPOSITION | _DETERMINER:
                continue
            if a in _HEAD_NOUN and i or _plural(a) and _plural(b) or b in _WHO \
                    or cased[i].islower() and cased[i + 1][0].isupper() and not cased[i + 1].isupper():
                return False
        return not (subject[0] in _ONE_OF_IT and _plural(subject[-1]) and not _PREPOSITION & set(subject))
    return False


def _is_sentence(left):
    """True when the words before the dash surely hold a clause that is complete where the dash comes."""
    words = re.findall(r"[\w'\u2019]+", left.lower())
    if not words or not re.search("[\\w)\\]*_%\ue001]$", left.rstrip()) \
            or words[-1] in _VERB | _DETERMINER | _PREPOSITION | _NOT_IN_SUBJECT - {"it", "you", "there"} \
            or left.count("(") > left.count(")"):
        return False
    # Only what follows the last semicolon, colon or cell edge: "fix it; if the queue is empty" still waits.
    left = re.split(r"[;:][*_]*\s|\|", left)[-1]
    if _SUBORDINATE.match(re.split(r",|\b(?:that|and|but|so|or|then)\s", left)[-1]):
        return False
    for part in re.split(r",\W*|\b(?:and|but|so)\s+", left):
        part = re.sub(r"^\s*(?:(?:[-*+>]|\d+[.)]|#{1,6})\s+)*[*_]*", "", part)
        w = [x.lower() for x in _tokens(part, 3)]
        if _is_clause(part) or _IMPERATIVE.match(part) or len(w) > 1 and w[0] in ("i", "we", "they", "he", "she", "you", "it") \
                and w[1] not in _NOT_IN_SUBJECT | _PREPOSITION:
            return True
    return False


# Before a pronoun with its verb the right side is a sentence for sure, so the question is only whether the left
# side is one. _is_sentence proves too few of them ("Nobody answered"), and a comma after those is a splice: here
# any sign of a verb is enough, and only words with none are a fragment.
_RELATIVE = set("who whom whose which that what where why how whatever whoever".split())
_PAST = set("""left lost ran won sold said got made sent found built met paid held kept cost felt led saw told wrote
    chose grew rose shut spent stood thought meant caught bought brought taught heard hit put set""".split())
# Words that open an introductory phrase or are a reply of their own: a comma follows, never a colon.
_INTRO = _PREPOSITION | set("""during under over between through across behind against despite given within without
    beyond per via until till since before after once like unlike instead besides apart thanks thank first second
    third next then finally last later now today tomorrow yesterday tonight soon still again also meanwhile overall
    otherwise however sometimes usually so not too yes yeah yep no nope ok okay sure right well oh ah hi hey hello
    great good perfect nice cool awesome fine agreed understood sorry happy glad please wait maybe perhaps""".split())
_DATE = re.compile(r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|january|february|march|april|june|july|august|september"
                   r"|october|november|december")
_INTRO_LABEL = re.compile(r"no (?!problem\b|worries\b|need\b).+|(?:next|first|second|third|last|good|great|right) \S+")
_BEFORE_NOUN = _DETERMINER | set("""one two three four five six seven eight nine ten few several many some more most
    other next first second third last main key open new old good bad big top known both all""".split())
# Plurals that are hardly ever verbs: "release notes" is a label, "the sync breaks" may be a sentence.
_NOUN_S = re.compile(r"\w+(?:tion|sion|ment|itie|nesse)s|items|risks|numbers|customers|users|teams|metrics|goals|results"
                     r"|notes|steps|points|reasons|options|things|ones|days|weeks|months|years|details|news|sales")
_PRONOUN = set("i we they he she you it".split())
_ORDER = set("keep say imagine make take give send read write add leave put get go tell remember see use".split())
_LABEL_WORDS = 8


def _has_verb(words, intro):
    """True when the words show a verb of their own, beyond the one each relative clause takes."""
    signs = int(len(words) > 1 and words[0] in _ORDER)
    for i, b in enumerate(words):
        a = words[i - 1] if i else ""
        after = words[i + 1] if i + 1 < len(words) else ""
        noun_before = a and a not in _BEFORE_NOUN | _PREPOSITION | _INTRO | _NOT_IN_SUBJECT and not a.isdigit()
        if b in _RELATIVE and not (b == "that" and (not i or a in _PREPOSITION)):
            signs -= 1
        elif b in _PRONOUN and after and after not in _NOT_IN_SUBJECT | _PREPOSITION:
            # "the export we have" is a phrase, "in May we shipped" is not.
            signs += not noun_before or intro
        elif b in _VERB and (i or len(words) > 2) and a not in _PRONOUN or b in ("never", "always", "please") \
                or re.fullmatch(r"\w+'(?:re|ll|ve|d|m)|(?:it|that|there|here|he|she|what|let)'s", b):
            signs += 1
        elif a in ("who", "that", "which") and (b in _PAST or b.endswith("ed")):
            signs += 1
        elif noun_before and (b in _DETERMINER | {"it", "them", "us", "me"} and words[i - 2:i - 1] != ["to"] and a != "half"
                              or b in _PAST or re.fullmatch(r"(?!need|feed|seed|speed)\w+ed", b)
                              or _plural(b) and not _plural(a) and not _NOUN_S.fullmatch(b)
                              or _plural(a) and a not in ("sales", "news") and b.isalpha() and not _plural(b)
                              and b not in _PREPOSITION | _INTRO | _NOT_IN_SUBJECT):
            signs += 1
    return signs > 0


def _mark_before_clause(left, stop):
    """The mark between left and a clause that opens on a pronoun: stop after a sentence, a colon after a label
    ("One risk"), a comma after an introductory phrase or a clause that waits for this one."""
    if _SUBORDINATE.match(left):
        return ","
    # A quotation after a colon has no words to read: "he asked: <quotation>" is read whole.
    part = [x for x in re.split(r"[;:][*_]*\s|\|", left) if re.search(r"\w", re.sub("\ue000\\d+\ue001", "", x))] or [left]
    part = part[-1]
    if part.count("(") > part.count(")"):
        part = part[part.rindex("(") + 1:]
    part = re.sub(r"(?<=\w) \([^()]*\)", "", part)
    if _SUBORDINATE.match(re.split(r"\b(?:that|and|but|so|or|then)\s", part)[-1]):
        return ","
    part = re.sub(r"^\s*(?:(?:[-*+>]|\d+[.)]|#{1,6})\s+)*[*_]*", "", part)
    # The month and "no one" would read as a verb and as a number.
    part = re.sub(r"(?i)\bno one\b", "nobody", re.sub(r"\bMay\b", "March", part))
    w = [x.lower().replace("\u2019", "'").rstrip(".:") for x in re.findall("\ue000\\d+\ue001|\\w[\\w'\u2019/.:-]*", part)]
    if not w or _is_sentence(left):
        return stop
    if w[-1] in ("is", "are", "was", "were") and len(w) > 1 and w[-2] not in _SUBJECT \
            or w[-1] in ("and", "or", "but", "because") or w[-2:] in (["is", "that"], ["was", "that"]):
        return ","
    intro = w[0] in _INTRO or w[0].endswith("ly") or w[0] == "where" or bool(_DATE.fullmatch(w[0]))
    # Many words with no verb in sight hide one more often than not, so they keep the stop too.
    if _has_verb(w, intro) or not intro and (
            len(w) > _LABEL_WORDS or len(w) == 1 and re.fullmatch(r"done|(?!need|feed|seed|speed)\w+ed", w[0])):
        return stop
    label = not intro and "to" not in w or _INTRO_LABEL.fullmatch(" ".join(w))
    return ":" if label and not re.search(r":[*_]*\s", left) else ","


def _dash_mark(m, stop):
    """The mark for this dash: a comma, unless it would join two sentences or follow a label. A dash that is one
    of a pair around an aside gets the comma. A line end inside a paragraph does not end the sentence, so an aside
    that wraps is still one."""
    s, end = m.string, re.compile(rf"[.!?][\"')\]*]*\s|(?!{_IN_PARA})\n")
    left = end.split(s[max(0, m.start() - _SENTENCE_WINDOW):m.start()])[-1]
    dash = _DASH.search(s, m.start(), m.end())
    right = end.split(s[dash.end():dash.end() + _SENTENCE_WINDOW], maxsplit=1)[0]
    if _DASH.search(left) or _DASH.search(right):
        return ","
    if m.group("clause"):
        return _mark_before_clause(left, stop)
    # A clause that opens on a noun, or on "it is": both sides must surely be sentences.
    return stop if not _SUBORDINATE.match(left) and not re.search(r",\s+or\b", right) \
        and _is_sentence(left) and _is_clause(right) else ","


_DAY = r"(?:Mon|Tue(?:s)?|Wed(?:nes)?|Thu(?:rs)?|Fri|Sat(?:ur)?|Sun)(?:day)?"
_MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|"
          r"Nov(?:ember)?|Dec(?:ember)?)(?:[ \t]+\d{1,4})?")
_RANGE_NUM = r"[$\u20ac\u00a3]?(\d+(?:[.:]\d+)?)%?"


def _is_range(m, left):
    """The dash of "Monday - Friday", "May - June" or "9-5", where a comma would read as two things. Spaced
    numbers stay out: "we sold 40 - 12 to Acme" is no range."""
    right, dash = m.string[m.end():].split("\n", 1)[0], m.group(0)
    if m.group("clause"):
        return False
    for kind in (_DAY, _MONTH):
        if re.search(rf"(?<![\w-]){kind}$", left) \
                and re.match(rf"{kind}(?![\w-])(?!(?<!\d)[ \t]+(?:is|was|will|has|we|I)\b)", right):
            return True
    return not dash[:1].isspace() and bool(re.search(rf"(?<![\w.,:]){_RANGE_NUM}$", left) and re.match(rf"{_RANGE_NUM}(?!\w)", right))


def _em_dash(m, stop=";"):
    """A comma for a dash between words on a line, or stop where a comma would splice two sentences: ";", or
    "." when the Semicolons setting is avoid. A label before "we ship Friday" gets a colon. A dash in an empty
    table cell, or one that opens a line (an attribution, after a list marker too), stands for something else
    and stays."""
    s = m.string
    before = s[s.rfind("\n", 0, m.start()) + 1:m.start()].rstrip()
    if before.endswith("|") or s[m.end():m.end() + 1] == "|" \
            or re.fullmatch(r"\s*(?:(?:[-*+>]|\d+[.)]|#{1,6})\s*)*", before):
        return m.group(0)
    tail = (m.group("clause") or "") + (m.group("first") or "")
    mark = _dash_mark(m, stop)
    if mark == "," and _is_range(m, before):
        return " to " + tail
    if mark == ".":
        tail = re.sub(r"^([\s*_]*)([a-z])", lambda c: c.group(1) + c.group(2).upper(), tail)
    return mark + ("\n" if "\n" in m.group(0) else " ") + tail


def _em_dash_no_semicolon(m):
    return _em_dash(m, ".")


# Chatbot residue. A sentence goes only when it is the stock phrase and nothing else: "Sales is happy to
# help Acme migrate 40 seats" holds a fact, so it is a flag (chatbot-line), never a deletion.
_STOCK = r"\b(?:I hope this helps|let me know if you|feel free to reach out|happy to help|hope that makes sense)\b"
STOCK = re.compile(_STOCK, re.I)
STOCK_FILLER = set("""a additional always am and any anything anytime are as assistance at but concerns else for
further have help i i'm if im is just me more need needed or other out please question questions so there time to
want we we're well with you""".split())
# One character of a sentence: a stop ends it only before whitespace, so "v2.1" and "dana@example.com" do not.
_IN_SENTENCE = r"(?:[^.!?|\n]|[.!?](?=[^\s.!?]))"


def _only_stock(sentence):
    """True when nothing but the stock phrase and its filler words is in the sentence."""
    rest = re.findall(r"[\w']+", STOCK.sub(" ", sentence).lower().replace("\u2019", "'"))
    return all(w in STOCK_FILLER for w in rest)


def _cut_out(m):
    """What a deleted sentence leaves behind: a space between the two around it, nothing at a line's edge."""
    s = m.string
    if m.start() == 0 or s[m.start() - 1] == "\n":
        return ""
    if m.group(0).endswith("\n"):
        return "\n"
    return " " if s[m.end():m.end() + 1] not in ("", "\n") else ""


# Tool names their owners write in lower case, also at the start of a sentence.
_LOWER_NAMES = set("""npm npx pnpm nvm pip pipx curl wget grep awk sed ssh scp rsync kubectl psql mysql sqlite nginx
systemd cron jq tmux ffmpeg pytest eslint webpack esbuild""".split())
_NEXT_WORD = re.compile(r"[\w./+-]*\w")


def _new_opener(m):
    """The first letter (group 1) of the word a cut lead-in leaves at the start: upper case, unless the word is a
    name or an identifier written lower case first ("iOS", "eBay", "npm", "config.json")."""
    if not m.group(1):
        return ""
    word = _NEXT_WORD.match(m.string, m.start(1)).group(0)
    if word in _LOWER_NAMES or re.search(r"[A-Z0-9_/]|\.\w", word[1:]):
        return m.group(1)
    return m.group(1).upper()


def _noted(m):
    """What follows "it should be noted that": it opens the sentence only when the "It" did."""
    return _new_opener(m) if m.group(0)[0].isupper() else m.group(1) or ""


def _chatbot_sentence(m):
    return _cut_out(m) if _only_stock(m.group("s")) else m.group(0)


# ---------------------------------------------------------------------------
# REWRITES. Applied automatically. Each entry is (name, pattern, replacement, why).
#
# The bar for being in this list: applying it can never change what the sentence asserts.
# A swap that could alter meaning in some context belongs in FLAGS, however tempting.
#
# Order matters in two places, marked below.
REWRITES = [
    # Em dashes, only when the owner's Em dashes setting is zero (STYLE_RULES). A comma is the default; before a
    # clause that stands on its own it would splice two sentences, so there _em_dash writes a semicolon or a full stop
    # (after a label, a colon).
    ("em-dash-spaced", re.compile(
        r"(?<=\S)[ \t]+(?:\u2014|&mdash;|&#8212;)(?:[ \t]+(?=\S)|[ \t]*\n(?=[ \t]*[A-Za-z\"'(]))" + _CLAUSE), _em_dash,
     "em dash between words, the Em dashes setting is zero"),
    ("em-dash-tight", re.compile(r"(?<=[0-9A-Za-z])(?:\u2014|&mdash;|&#8212;)(?=[0-9A-Za-z])" + _CLAUSE), _em_dash,
     "em dash with no spaces"),
    ("curly-double", re.compile(r"[“”]"), '"', "curly quotes"),
    ("curly-single", re.compile(r"[‘’]"), "'", "curly quotes"),

    # Filler that carries nothing. "in order to" is the banlist's own named example.
    ("in-order-to", re.compile(r"\bin order to\b", re.I), "to", "filler, the banlist names it"),
    ("in-order-for", re.compile(r"\bin order for\b", re.I), "for", "filler"),
    ("due-to-the-fact", re.compile(r"\bdue to the fact that\b", re.I), "because", "filler"),
    ("in-terms-of", re.compile(r"\bin terms of\b", re.I), "for", "lead-in that carries nothing"),
    ("the-fact-that", re.compile(_AFTER_PREP + r"\bthe fact that\b", re.I), "that", "filler"),
    ("is-able-to", re.compile(r"\bis able to\b", re.I), "can", "filler"),
    ("are-able-to", re.compile(r"\bare able to\b", re.I), "can", "filler"),
    ("has-the-ability", re.compile(r"\bhas the ability to\b", re.I), "can", "filler"),
    ("at-this-point", re.compile(r"\bat this point in time\b", re.I), "now", "filler"),
    ("for-the-purpose", re.compile(r"\bfor the purpose of\b", re.I), "for", "filler"),
    ("with-regard-to", re.compile(r"\bwith regard to\b", re.I), "for", "filler"),
    ("it-should-be-noted", re.compile(r"\bit should be noted that\b[ \t]*(\w)?", re.I), _noted, "filler"),

    # AI vocabulary with an exact plain equivalent. Only verbs whose swap is total: "utilize"
    # is never anything but "use". Nouns are NOT here. "leverage" the noun is a plain word in
    # prioritisation ("order by leverage"), so only the verb forms are swapped, below.
    ("utilize", re.compile(r"\butili[sz]e\b", re.I), "use", "AI vocab with an exact plain equivalent"),
    ("utilizes", re.compile(r"\butili[sz]es\b", re.I), "uses", "AI vocab"),
    ("utilizing", re.compile(r"\butili[sz]ing\b", re.I), "using", "AI vocab"),
    ("utilization", re.compile(r"\butili[sz]ation\b", re.I), "use", "AI vocab"),
    ("leveraging-v", re.compile(r"\bleveraging\b", re.I), "using", "AI vocab, verb form only"),
    ("leverages-v", re.compile(r"\bleverages\b", re.I), "uses", "AI vocab, verb form only"),
    ("in-the-event", re.compile(r"\bin the event that\b", re.I), "if", "filler"),
    ("prior-to", re.compile(r"\bprior to\b", re.I), "before", "AI vocab"),
    ("subsequent-to", re.compile(r"\bsubsequent to\b", re.I), "after", "AI vocab"),
    ("commence", re.compile(r"\bcommence(s)?\b", re.I), _verb("start", "starts"), "AI vocab"),
    ("endeavour", re.compile(_NOT_NOUN + r"\bendeavou?r(s)? to\b", re.I), _verb("try to", "tries to"), "AI vocab"),
    ("facilitate", re.compile(r"\bfacilitate(s)?\b", re.I), _verb("help", "helps"), "AI vocab"),
    ("additionally", re.compile(r"(?m)^[ \t]*Additionally,[ \t]*(\w)"), _new_opener,
     "transition signposting"),
    ("furthermore", re.compile(r"(?m)^[ \t]*Furthermore,[ \t]*(\w)"), _new_opener,
     "transition signposting"),
    ("moreover", re.compile(r"(?m)^[ \t]*Moreover,[ \t]*(\w)"), _new_opener,
     "transition signposting"),

    # Chatbot residue. Whole-line deletions, because the line carries nothing else.
    # Sentence-scoped, NOT line-scoped. The line-scoped version deleted "the team can ship this
    # before the cycle close" along with the "I hope this helps" that followed it, which is
    # exactly the fact-losing rewrite the floor rule forbids. Caught on the first real test.
    ("chatbot-sentence", re.compile(rf"(?:(?<=[.!?])[ \t]+|^[ \t]*)(?P<s>{_IN_SENTENCE}*?{_STOCK}{_IN_SENTENCE}*[.!?]+)"
                                    r"(?=\s|\Z)[ \t]*\n?", re.I | re.M), _chatbot_sentence,
     "chatbot artifact, sentence only"),
    # A chatbot opener ("Certainly!", "Sure!", "Great question!") at the start of a line or a sentence.
    # Only the interjection with its "!" goes: the sentence after it stays. "certainly" inside a
    # sentence is an ordinary adverb and is left alone. Missed on a test reply (R5 research, 2026-12-17).
    ("chatbot-opener", re.compile(r"(?:(?<=[.!?])[ \t]+|^[ \t]*)(?:Certainly|Sure|Absolutely|Of course|"
                                  r"Great question|Good question)![ \t]*", re.M), _cut_out,
     "chatbot opener"),

    # Trailing period on a bullet, only when the Bullet periods setting is drop (STYLE_RULES).
    # MUST run after the substitutions above, or a deleted tail leaves a stranded period.
    #
    # Only bullets holding one sentence. Stripping the final stop from ANY bullet leaves the
    # internal stop of a two-sentence bullet standing and deletes the last one:
    # "One repo. Markdown files." becomes "One repo. Markdown files". A multi-sentence bullet is a
    # compound-bullet flag, not a punctuation fix, so it is left alone for the person to split.
    ("bullet-trailing-period",
     re.compile(r"(?m)^([ \t]*(?:[*+-]|\d+[.)])[ \t]+)(.*[^.\s])\.[ \t]*$"), None,
     "bullets carry no trailing period"),

    # Whitespace left behind by the deletions above. MUST run last. The two spaces before a
    # [src: ...] tag are the format (decisions/_SCHEMA.md § Source tags), so they stay.
    ("double-space", re.compile(r"(?<=\S)(?!  \[src:)  +(?=\S)"), " ", "collapsed whitespace"),
    # Same-line spaces only, never before an image's "![": a line that opens with "!" is a
    # markdown image, and joining it onto the line above broke the image. The mark has to end a word:
    # ".env", ".5" and ":tada:" open one, and the space before them belongs there.
    ("space-before-punct", re.compile(r"(?<=[^\s|])[ \t]+([,.?!]+(?=[\s\"')\]”’]|$)|[,.;:?!]+(?=\s|$))"), r"\1",
     "space before punctuation"),
    ("blank-runs", re.compile(r"\n{3,}"), "\n\n", "more than one blank line"),
]


def _bullet_period(m):
    """Drop the trailing stop, unless the bullet carries more than one sentence."""
    marker, body = m.group(1), m.group(2)
    if len(S.split_sentences(S.plain(_PH.sub("Held", body) + ".").strip())) > 1:
        return m.group(0)
    return marker + body


# A replacement of None means "the function named after the rule decides". Only one rule needs
# it, and giving it a name here keeps REWRITES a flat table rather than a second mechanism.
CALLABLE_REPL = {"bullet-trailing-period": _bullet_period}


# ---------------------------------------------------------------------------
# WRITING SETTINGS. The owner's taste, from brain.config.json `writing` (PERSONAL.md § Writing taste
# and § Tightening strength). STYLE_DEFAULT is what a brain with no setting gets: nothing here
# imposes one person's punctuation.
STYLE_DEFAULT = {"emDashes": "allowed", "bareLines": False, "bulletCeiling": 30, "bulletPeriods": "keep",
                 "semicolons": "allowed", "exclamation": "allowed"}
EM_DASH_VALUES = ("allowed", "avoid", "zero")
CONFIG_NAME = "brain.config.json"


def _yes(v):
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("yes", "true", "1", "on")


def style_of(writing=None):
    """The writing settings with every key filled: STYLE_DEFAULT overlaid with config `writing`
    (or a dict of the same keys). A value it does not know falls back to the default."""
    st = dict(STYLE_DEFAULT)
    w = writing if isinstance(writing, dict) else {}
    em = str(w.get("emDashes", "")).strip().lower()
    if em in EM_DASH_VALUES:
        st["emDashes"] = em
    if "bareLines" in w:
        st["bareLines"] = _yes(w["bareLines"])
    try:
        if "bulletCeiling" in w and int(w["bulletCeiling"]) >= 0:
            st["bulletCeiling"] = int(w["bulletCeiling"])
    except (TypeError, ValueError):
        pass
    bp = str(w.get("bulletPeriods", "")).strip().lower()
    if bp in ("keep", "drop"):
        st["bulletPeriods"] = bp
    sc = str(w.get("semicolons", "")).strip().lower()
    if sc in ("allowed", "avoid"):
        st["semicolons"] = sc
    ex = str(w.get("exclamation", "")).strip().lower().replace("-", " ")  # fixtures write greetings-and-titles
    if ex in ("allowed", "none", "greetings and titles"):
        st["exclamation"] = ex
    return st


def _home():
    import claude_config  # one home-folder rule for every script
    return claude_config.home_folder()


def find_config(start=None, arg=None):
    """The brain.config.json to read: --config, PM_BRAIN_CONFIG, BRAIN_CONFIG, one in the file's
    folder or above, then the cwd's, then the --register pointer (ship.py's order). None if none."""
    if arg:
        p = pathlib.Path(arg).expanduser()
        return p.resolve() if p.is_file() else None
    checks = str(pathlib.Path(__file__).resolve().parent / "checks")
    if checks not in sys.path:
        sys.path.insert(1, checks)
    import lib  # the one lookup, shared with ship.py and the fire log
    return lib.find_config(*([pathlib.Path(start).resolve()] if start else []))


_UNREAD = set()


def config_block(path, key):
    """One block of a brain.config.json, {} when there is none or it does not read. A file that is there and
    does not read is named on stderr, once a run: its settings do not apply."""
    data, why = {}, None
    try:
        data = json.loads(pathlib.Path(path).read_text("utf-8-sig")) if path else {}
        if not isinstance(data, dict):
            why = "not a JSON object"
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as err:
        why = err
    if why and str(path) not in _UNREAD:
        _UNREAD.add(str(path))
        print(f"deslop: {path} does not read, so its settings do not apply: {why}", file=sys.stderr)
    w = data.get(key) if isinstance(data, dict) else None
    return w if isinstance(w, dict) else {}


def config_writing(path):
    """The `writing` block of a brain.config.json."""
    return config_block(path, "writing")


def config_marker(path):
    """The ticket bullet marker, config ticketTool.bulletMarker: "*" unless it says "-" (ship.py's rule)."""
    return "-" if config_block(path, "ticketTool").get("bulletMarker") == "-" else "*"


def style_from_config(path):
    """style_of() on the `writing` block of a brain.config.json; the defaults when it is unreadable."""
    return style_of(config_writing(path))


# Rewrites that run only under a setting: rule name -> (setting, value that turns it on).
STYLE_RULES = {
    "em-dash-spaced": ("emDashes", "zero"),
    "em-dash-tight": ("emDashes", "zero"),
    "bullet-trailing-period": ("bulletPeriods", "drop"),
}


def _style_on(name, style):
    need = STYLE_RULES.get(name)
    return need is None or style.get(need[0]) == need[1]


# Destination-scoped rewrites. Same REWRITE contract, same meaning-preserving bar: swapping a
# list marker changes the character, never the list. It is held separately only because the text
# cannot tell you where it is going, so the caller has to (--dest ticket).
TICKET_REWRITES = [
    ("ticket-dash-bullet", re.compile(r"(?m)^([ \t]*)-([ \t]+\S)"), r"\1*\2",
     "ticket bullets use *, never -"),
]
# The other marker, for a ticket tool whose config ticketTool.bulletMarker is "-".
TICKET_REWRITES_DASH = [
    ("ticket-dash-bullet", re.compile(r"(?m)^([ \t]*)\*([ \t]+\S)"), r"\1-\2",
     "ticket bullets use -, never *"),
]


def ticket_rewrites(marker="*"):
    """The ticket marker rule for config ticketTool.bulletMarker: "*" (default) or "-"."""
    return TICKET_REWRITES_DASH if marker == "-" else TICKET_REWRITES

# Bare lines. Rule: answers and artifacts carry no leading list marker. The gate scanned a guide whose
# every list line opened with "- " and called it clean, because this rule was a flag for
# --dest answer only and the artifact scan ran with the default destination.
#
# A rewrite, not a flag: dropping the marker changes the character, never the item. Only "-" and
# "+" are stripped. "*" is the ticket marker and is left alone, numbered lists keep their numbers,
# a "- - -" horizontal rule and a "- [ ]" task box are not touched. Fences and YAML front matter
# are protected by rewrite(), same as every other rule.
BARE_LINE_REWRITES = [
    ("dash-bullet",
     re.compile(r"(?m)^([ \t]*)[-+][ \t]+(?=\S)(?![-*_][ \t]*[-*_][ \t]*$)(?!\[[ xX]\][ \t])"),
     r"\1",
     "answers and artifacts use bare lines, no leading - or +"),
]
BARE_LINE_DESTS = ("artifact", "answer")


# ---------------------------------------------------------------------------
# FLAGS. Reported, never applied. Each is (name, finder, why). finder(text) yields
# (line_no, excerpt, detail).
#
# These need a fact the file does not contain, or a decision about meaning. Auto-applying any
# of them is how a tightening pass deletes a number.
# Fenced code is not prose. Bullets inside a ``` block are a YAML or markdown EXAMPLE, and
# reporting them is the same mistake as rewriting them. _bullet_lines skips them, so every
# bullet check below inherits the skip.
def _bullet_lines(text):
    for n, _indent, marker, body in S.bullet_lines(text):
        yield n, marker, body


def flag_long_bullets(text, style=None):
    """The bullet ceiling (PERSONAL.md § Tightening strength, config writing.bulletCeiling; 0 is
    off). Files that read right sit well under it on average; walls of text sit over it."""
    ceiling = style_of(style)["bulletCeiling"]
    if ceiling <= 0:
        return
    for n, _marker, body in _bullet_lines(text):
        w = len(WORD.findall(S.plain(body)))
        if w > ceiling:
            yield n, body[:90], f"{w} words, ceiling is {ceiling}"


def flag_compound_bullets(text):
    """One bullet, one idea, one sentence. The banlist names the exact four connectives. Only the
    first comma counts: "A, B, and C" is a list, not two ideas."""
    for n, _marker, body in _bullet_lines(text):
        m = re.match(r"[^,]*,\s+(and|so|which|because)\b", body)
        if m:
            yield n, body.strip()[:90], f"joined with '{m.group(1)}', split into two bullets"


def flag_vague_quantifiers(text):
    """Replace with the real count. The tool cannot know the count, so it asks."""
    rx = re.compile(r"\b(a (handful|number|couple|lot|bunch) of|around a dozen|"
                    r"(numerous|countless|plenty of|a great deal of|a wide range of|a variety of))\b",
                    re.I)
    masked = S.fence_mask(text)
    for n, line in enumerate(text.split("\n"), 1):
        if n in masked:
            continue
        for m in rx.finditer(line):
            yield n, line.strip()[:90], f"'{m.group(0)}', give the actual count"


def flag_vague_subjects(text):
    # "how many customers asked" is a question, not a vague subject, and was the usual false
    # positive on built pages.
    rx = re.compile(r"(?<!how )\b(various|several|some|a few|multiple|certain|many) "
                    r"(customers?|clients?|accounts?|integrations?|teams?|vendors?|partners?|"
                    r"features?|requests?|connectors?|projects?|users?|workspaces?)\b", re.I)
    masked = S.fence_mask(text)
    for n, line in enumerate(text.split("\n"), 1):
        if n in masked:
            continue
        for m in rx.finditer(line):
            yield n, line.strip()[:90], f"'{m.group(0)}', name them"


def flag_bold_leadins(text, kind=None):
    """More than five section markers means a template is doing the thinking.

    Counts markdown headings as well as bold lead-ins. They do the same job, and a writer
    picks one or the other, so counting only ** let a heading-shaped template straight
    through: a ticket drafted with eight ## headings reported clean, while the identical
    text with ** lead-ins flagged at once. The defect is structural, and nothing lexical
    sees it.

    Kinds prd and deck skip their ## headings: a PRD's sections come from core/templates/prd.md and a
    deck has one ## per slide, so there the headings are the kind's shape, not a template the
    writer reached for. Bold lead-ins and other heading levels still count.
    """
    masked = S.fence_mask(text)
    skip_h2 = kind in SHAPED_KINDS
    h2 = re.compile(r"^\s*##\s+\S")
    bold = re.compile(r"^\s*(?:[*+-]\s+|\d+[.)]\s+)?\*\*[^*\n]+\*\*")
    head = re.compile(r"^\s*#{1,6}\s+\S")
    hits = [n for n, line in enumerate(text.split("\n"), 1)
            if n not in masked and (bold.match(line) or (head.match(line) and not (skip_h2 and h2.match(line))))]
    if len(hits) <= 5:
        return
    # Density, not raw count. A reference table grouped by concept earns one heading per
    # group and is not a template, even with dozens of markers, because each carries a long
    # body. A short ticket carrying eight markers is a template. The line between them is how
    # much sits under each marker.
    per = words(text) / float(len(hits))
    if per < 120:
        yield hits[5], f"{len(hits)} section markers, {per:.0f} words each", \
            "over five means cut the template, not the words"


def flag_em_dash(text, style=None):
    """Em dashes set to avoid: each line holding one is reported, never rewritten. zero rewrites
    them instead (em-dash-spaced, em-dash-tight) and reports the one that opens a line, which no comma
    can stand in for; allowed leaves them."""
    mode = style_of(style)["emDashes"]
    if mode == "zero":
        for n, line in _prose_lines(text):
            if re.match(r"\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\u2014|&mdash;|&#8212;)", line):
                yield n, line.strip()[:90], "em dash opening a line, the Em dashes setting is zero: write the line without it"
        return
    if mode != "avoid":
        return
    masked = S.fence_mask(text)
    for n, line in enumerate(text.split("\n"), 1):
        if n in masked:
            continue
        if re.search(r"\u2014|&mdash;|&#8212;", S.CODE_SPAN.sub("X", line)):
            yield n, line.strip()[:90], "em dash, the Em dashes setting is avoid: rewrite it unless it earns its place"


def flag_spaced_hyphen(text, style=None):
    """Em dashes set to zero: never swap ' - ' in for an em dash, that trades one tell for another.
    Reported, not rewritten: most spaced hyphens in this corpus are legitimate titles and labels.

    The precise form of this rule fires only where an em dash WAS, which needs the previous
    revision of the line, not the line. --since-head has the previous revision but only counts
    words with it; per-line provenance is not built, so this stays the broad version and stays a
    flag."""
    if style_of(style)["emDashes"] != "zero":
        return
    masked = S.fence_mask(text)
    for n, line in enumerate(text.split("\n"), 1):
        if n in masked:
            continue
        # Headings, table rows and code spans carry a spaced hyphen as ordinary punctuation, and
        # a title is not a sentence somebody smuggled a dash into. Every hit they add is a label
        # or a cell.
        if S.HEADING.match(line) or line.lstrip().startswith("|"):
            continue
        m = re.search(r"[a-z]{3,} +- +[a-z]{3,}", S.CODE_SPAN.sub("X", line))
        if m:
            yield n, line.strip()[:90], "spaced hyphen, check it is not a swapped em dash"


# Semicolons and exclamation marks, as PERSONAL.md § Writing taste sets them (config writing.semicolons,
# writing.exclamation). "TL;DR" is a label, not a semicolon: the judge once read it as one. An HTML entity
# (&amp;) and code are not prose.
TLDR = re.compile(r"\bTL;DR\b", re.I)
ENTITY = re.compile(r"&#?\w+;")
GREETING = re.compile(r"^\W*(?:hey|hi|hello|dear|good (?:morning|afternoon|evening))\b", re.I)


def _prose_lines(text):
    masked = S.fence_mask(text)
    for n, line in enumerate(text.split("\n"), 1):
        if n not in masked:
            yield n, S.CODE_SPAN.sub("X", line)


def flag_semicolons(text, style=None):
    """A semicolon in prose when the Semicolons setting is avoid: two sentences, or a comma."""
    if style_of(style)["semicolons"] != "avoid":
        return
    for n, line in _prose_lines(text):
        if ";" in ENTITY.sub("X", TLDR.sub("X", line)):
            yield n, line.strip()[:90], "semicolon; split it into two sentences or use a comma"


def _title_line(line):
    s = line.strip()
    return bool(S.HEADING.match(line)) or (s.startswith("**") and s.rstrip("!").rstrip().endswith("**")) \
        or (s.startswith("**") and s.endswith("**"))


def flag_exclamations(text, style=None):
    """"!" when the Exclamation marks setting is none (every one) or greetings and titles (any other line).
    A markdown image's "![" is not one."""
    mode = style_of(style)["exclamation"]
    if mode == "allowed":
        return
    for n, line in _prose_lines(text):
        if "!" not in line.replace("![", "["):
            continue
        if mode == "greetings and titles" and (_title_line(line) or (GREETING.match(line) and len(line.split()) <= 6)):
            continue
        yield n, line.strip()[:90], f"exclamation mark, the setting is {mode}"


# The words core/rules/writing.md § De-slop, the banlist names outright: promotional adjectives, AI vocabulary
# (leverage only as a verb; its noun is plain prioritisation talk), announced importance,
# signposts and summary closers. Flagged, not rewritten: "crucial" or "enhance" has no swap that
# is right in every sentence. Before this flag, deslop.py knew only the words with an exact
# plain equivalent (REWRITES), so a line holding six banlist words reported one rewrite and passed.
BANLIST_WORDS = re.compile(
    r"\b(?:vibrant|seamless(?:ly)?|cutting[- ]edge|game[- ]chang(?:er|ers|ing)|transformative"
    r"|delv(?:e|es|ed|ing)|underscor(?:e|es|ed|ing)|testament|tapestr(?:y|ies)|pivotal|crucial(?:ly)?"
    r"|enhanc(?:e|es|ed|ing|ement|ements)|foster(?:s|ed|ing)?|showcas(?:e|es|ed|ing)"
    r"|multi-?faceted|vital(?:ly)?|paramount|synerg(?:y|ies|istic)|champion(?:ed|ing)"
    r"|important to (?:note|remember|mention)|worth noting|in conclusion|let['’]s dive in"
    r"|experts (?:argue|say|agree)|serves as|utm_source=chatgpt\.com|contentReference)\b"
    # Counted announcements and "here's" (the banlist names both): "Here are the three key points".
    r"|(?:^[^\w\n]*|(?<=[.!?] ))here(?:['’]s| are| is)\b(?: (?:the|my|our|your))?(?: (?:\d+|two|three|four|five|six|seven|eight|nine|ten))?"
    r"|\b(?:to|can|could|will|would|should|must|may|might|we|you|they|I|and|or|helps?|lets?) leverage\b"
    r"|\bleverage (?=(?:the|our|your|their|its|this|these|that|those|existing|it|them|every|each|all)\b)"
    r"|\bleveraged\b",
    re.I)


def flag_banlist_words(text):
    """A word or phrase the banlist names. Code spans and fenced code are not prose."""
    masked = S.fence_mask(text)
    for n, line in enumerate(text.split("\n"), 1):
        if n in masked:
            continue
        hits = [m.group(0) for m in BANLIST_WORDS.finditer(S.CODE_SPAN.sub("X", line))]
        if hits:
            yield n, line.strip()[:90], f"banlist: {', '.join(repr(h.strip()) for h in hits)}; the plain word, or cut it"


def flag_chatbot_lines(text):
    """A chatbot phrase in a sentence that says more: the phrase goes, the fact stays, so a person cuts it."""
    masked = S.fence_mask(text)
    for n, line in enumerate(_hold(text)[0].split("\n"), 1):
        m = None if n in masked else STOCK.search(line)
        if m:
            yield n, text.split("\n")[n - 1].strip()[:90], f"'{m.group(0)}': cut the stock phrase, keep any fact beside it"


# (name, finder, why, scope, dests)
#   scope  "md"  needs markdown source: bullets, headings, fences, ** lead-ins. On HTML these
#                constructs are gone, so the check is SKIPPED and the report says how many were
#                skipped. It never guesses from tags, which would report garbage.
#          "any" works on any prose, HTML included, after script and style are dropped.
#   dests  None means every destination. A tuple names the destinations the rule belongs to.
FLAGS = [
    ("long-bullet", flag_long_bullets, "over the bullet ceiling", "md", None),
    ("compound-bullet", flag_compound_bullets, "two ideas in one bullet", "md", None),
    ("multi-sentence-bullet", S.flag_multi_sentence_bullets,
     "two sentences in one bullet", "md", None),
    ("scene-opener", S.flag_scene_opener, "section opens on the state of the world", "md", None),
    ("vague-quantifier", flag_vague_quantifiers, "soft quantifier instead of a count", "any", None),
    ("vague-subject", flag_vague_subjects, "unnamed subject", "any", None),
    ("banlist-word", flag_banlist_words, "a word the banlist names", "any", None),
    ("chatbot-line", flag_chatbot_lines, "a chatbot phrase beside a fact", "any", None),
    # DESTINATION-SCOPED, same reasoning as dash-bullet below. Unscoped, with the heading arm,
    # it fires on most brain files, which is how a check gets tuned out. Brain notes earn many short sections; a ticket does not. The rule is
    # about what leaves this chat.
    ("bold-leadins", flag_bold_leadins, "template doing the thinking", "md",
     ("ticket", "answer", "artifact")),
    ("spaced-hyphen", flag_spaced_hyphen, "possible em dash substitute", "any", None),
    ("em-dash", flag_em_dash, "em dash, the setting says avoid or zero", "any", None),
    ("semicolon", flag_semicolons, "semicolon, the setting says avoid", "any", None),
    ("exclamation", flag_exclamations, "exclamation mark the setting does not allow", "any", None),
]

DESTS = ("internal", "artifact", "ticket", "answer")
# Kinds whose ## headings are their shape (PRD sections, deck slides); bold-leadins skips them.
SHAPED_KINDS = ("prd", "deck")
KIND_AWARE = {"bold-leadins"}
STYLE_AWARE = {"long-bullet", "spaced-hyphen", "em-dash", "semicolon", "exclamation"}
# Older names still accepted. "linear" was the first ticket tool this was written for.
DEST_ALIASES = {"linear": "ticket"}

# One bullet, one finding. A 34-word bullet joined with ", and" and holding two full stops is one
# defect, and printing it three times under three names is how a report teaches its reader to
# skim. The narrower reason wins: over the ceiling and comma-joined both say split this, and the
# sentence count adds nothing on a line already named. Without this, most multi-sentence-bullet
# reports repeat a line already reported as long or compound.
SUPERSEDED_BY = {"multi-sentence-bullet": ("long-bullet", "compound-bullet")}

# <script> and <style> hold code, and code is exempt from de-slop by rule. Leaving them in is why
# a flag pass over the built pages reported "a lot of" out of a JSON payload and read a JS
# expression as a swapped em dash. artifact_gate.py deliberately keeps script content, because it
# hunts meta text that hid there; this tool is tightening prose, so it drops it.
_SCRIPT = re.compile(r"(?is)<(script|style)\b.*?</\1>")
_TAG = re.compile(r"(?s)<[^>]+>")
_COMMENT = re.compile(r"(?s)<!--.*?-->")
# Code and quoted blocks hold somebody's example or words. One with no closing tag stays visible, and a block
# never runs over another opening tag of its kind, so nested ones go from the inside out.
_HTML_CODE = re.compile(r"(?is)<(code|pre)(?=[\s>])[^<>]*>(?:(?!<\1[\s>]).)*?</\1\s*>")
_HTML_QUOTE = re.compile(r"(?is)<(blockquote)(?=[\s>])[^<>]*>(?:(?!<\1[\s>]).)*?</\1\s*>")
_HTML_NESTING = 30


def html_text(text, own_words=False):
    """The text a reader sees on the page. Never written back: HTML stays report-only. own_words: without
    code and quoted blocks, an X in the place of each, as S.plain does; ship.py's checks read those too."""
    def gap(m, lead=" "):  # the line breaks stay, so a line number is the page's own
        return lead + "\n " * m.group(0).count("\n")

    for rx in (_SCRIPT, _COMMENT):
        text = rx.sub(gap, text)
    if own_words:
        for _depth in range(_HTML_NESTING):
            text, code = _HTML_CODE.subn(lambda m: gap(m, " X "), text)
            text, quoted = _HTML_QUOTE.subn(lambda m: gap(m, " X "), text)
            if not code and not quoted:
                break
    text = _TAG.sub(gap, text)
    for ent, ch in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"),
                    ("&quot;", '"'), ("&#39;", "'")):
        text = text.replace(ent, ch)
    return re.sub(r"[ \t]{2,}", " ", text)


def _preserve_case(original, replacement):
    """Keep the capitalisation the original carried. "In order to" at the start of a sentence is
    the common case, and a case-sensitive pass misses every one of them, which is exactly what
    the first run of this tool did."""
    if not original or not replacement:
        return replacement
    if original[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def _sub_preserving(rx, repl, text, keep_lines=False):
    """rx.sub, but a literal replacement inherits the case of what it replaced, and the count is
    the number of matches that actually CHANGED.

    The count matters: one rule declines to fire on some of its matches (a multi-sentence bullet
    keeps its stop), and re.subn would still count those as changes. An inflated count would
    report a pass as having run when it did nothing, which is the failure mode this tool exists
    to make visible.

    keep_lines puts back the line breaks a rule takes out, so a line keeps its number."""
    changed = 0

    def one(m):
        nonlocal changed
        if callable(repl):
            out = repl(m)
        elif "\\1" in repl or "\\g<" in repl:
            out = m.expand(repl)
        else:
            out = _preserve_case(m.group(0), repl)
        if keep_lines:
            out += "\n" * (m.group(0).count("\n") - out.count("\n"))
        if out != m.group(0):
            changed += 1
        return out

    return rx.sub(one, text), changed


def words(text):
    return len(WORD.findall(text))


# Verbatim text is not ours to tighten. A buyer quote or a quoted line of the owner's carries its own
# words, and the pass turned "is able to" into "can" inside one. A line opening with ">" is held
# whole; inside a straight or curly double-quoted span only the words are held, so the curly-quote
# rule still straightens the marks around them. A quotation or a code span that wraps is held for the rewrite
# only (_HOLD_WRAP): one stray mark (a 5" screen) would hide the rest of a paragraph from the flags.
_HOLD_LINE = re.compile(r"(?m)^[ \t]*>.*$")
_HOLD_QUOTE = re.compile(r'(")([^"\n]+)(")|(“)([^“”\n]+)(”)')
# Code and addresses are not prose either: an inline code span, a URL, a file path, a link's target. A
# "utilization" inside one is a name, and swapping it breaks the link or the field.
# A target may hold spaces, in <...> or not, and one level of brackets; its quoted title is not part of it. A
# "[name]: text" line is a link definition only when one target, and at most a title, is all that follows.
_TITLE = r"""(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*"""
_HOLD_LINK = re.compile(rf"(?m)(\]\([ \t]*(?![ \t]))((?:<[^<>\n]*>|(?:[^()\n]|\([^()\n]*\))+?)(?={_TITLE}\))|[^)\s>]+)"
                        rf"|(^[ \t]*\[(?!\^)[^\]\n]+\]:[ \t]*)(<[^<>\n]*>|\S+)(?={_TITLE}$)")
_HOLD_SPAN = re.compile(r"(?<!`)(`+)(?!`)[^\n]*?(?<!`)\1(?!`)"
                        r"|https?://[^\s)\]\"'<>`\u201c\u201d\u2014]*[^\s)\]\"'<>`\u201c\u201d\u2014.,;:!?]"
                        r"|(?:[\w.-]+/)+[\w.-]+\.\w{1,5}\b")
# A line end inside one paragraph or list item: no blank line, list item, heading, quote line, table row,
# fence or held line comes next.
_IN_PARA = r"\n(?![ \t]*(?:\n|\Z)|[ \t]*(?:[*+-][ \t]|\d+[.)][ \t]|#{1,6}[ \t]|>|\||```|~~~|\ue002))"
_HOLD_WRAP = (re.compile(rf"()((?<!`)(`+)(?!`)(?:[^\n]|{_IN_PARA})*?(?<!`)\3(?!`))"),
              re.compile(rf'(")((?:[^"\n]|{_IN_PARA})+)"'), re.compile(rf"(\u201c)((?:[^\u201c\u201d\n]|{_IN_PARA})+)\u201d"))
_PH = re.compile(r"[\ue000\ue002](\d+)\ue001")
# A held > line must stay at a line start, or the next sweep reads it as prose.
_PH_LINE_START = re.compile(r"(?m)^[ \t]*\ue002")


def _hold(chunk, in_list=False, wrap=False):
    """(chunk with verbatim text and code swapped for placeholders, [held strings]). wrap: also hold a
    quotation or code span that runs over a line end, line by line, so every line keeps its number."""
    held = []

    def ph(s, lead="\ue000"):
        held.append(s)
        return f"{lead}{len(held) - 1}\ue001"

    code = S.indented_code(chunk, in_list)
    if code:
        chunk = "\n".join(ph(ln, "\ue002") if n in code else ln for n, ln in enumerate(chunk.split("\n"), 1))
    chunk = _HOLD_LINE.sub(lambda m: ph(m.group(0), "\ue002"), chunk)
    chunk = _HOLD_LINK.sub(lambda m: (m.group(1) or m.group(3)) + ph(m.group(2) or m.group(4)), chunk)
    chunk = _HOLD_SPAN.sub(lambda m: ph(m.group(0)), chunk)

    def q(m):
        o, body, c = (m.group(1), m.group(2), m.group(3)) if m.group(1) else m.group(4, 5, 6)
        return o + ph(body) + c

    def lines(m):
        if "\n" not in m.group(2):
            return m.group(0)
        end = m.end(2) - m.start()
        return m.group(1) + "\n".join(ph(ln) for ln in m.group(2).split("\n")) + m.group(0)[end:]

    if wrap:
        chunk = _HOLD_WRAP[0].sub(lines, chunk)
    chunk = _HOLD_QUOTE.sub(q, chunk)
    for rx in _HOLD_WRAP[1:] if wrap else ():
        chunk = rx.sub(lines, chunk)
    return chunk, held


def _release(chunk, held):
    for _depth in range(4):  # a quote may hold a link that holds a path
        if not _PH.search(chunk):
            break
        chunk = _PH.sub(lambda m: held[int(m.group(1))], chunk)
    return chunk


# Tag stripping leaves these on every page: no slop, and nothing the source can fix.
HTML_NOISE = {"double-space", "space-before-punct", "blank-runs"}


def _split_bom(text):
    """(the byte order mark or "", the text after it)."""
    return ("\ufeff", text[1:]) if text.startswith("\ufeff") else ("", text)


def rewrite(text, fmt="md", dest="internal", marker="*", bare=True, style=None, keep_lines=False):
    """Apply every REWRITE that this destination and these writing settings get. Returns
    (new_text, applied). style: style_of() keys; None is STYLE_DEFAULT.

    bare=False leaves the list markers of a bare-line destination on: deslop() reads its flags
    from that text, so the bullet flags still see the bullets the fix takes the markers off.
    keep_lines=True removes no line: deslop() reads its flags from that text when nothing is written.

    Fenced code blocks are left byte for byte. Code and data are exempt from de-slop by rule, and
    a ``` block in a markdown file is code: an unguarded pass alters the fenced content of most
    files that carry a fence, swapping quotes and dashes inside shell and JSON samples.

    Verbatim text is held the same way: lines opening with ">" and the words inside double quotes
    (straight or curly) pass through unchanged, and so do inline code, indented code, URLs, file paths
    and link targets. In markdown a quotation or inline code may wrap inside its paragraph. See _hold().
    """
    dest = DEST_ALIASES.get(dest, dest)
    style = style_of(style)
    rules = [r for r in REWRITES if _style_on(r[0], style) and not (fmt == "html" and r[0] in HTML_NOISE)] + (list(ticket_rewrites(marker)) if dest == "ticket" else [])
    # The marker rule reads markdown source. On HTML the list markup is already gone, and a
    # rendered line that happens to open with "- " is prose, not a bullet.
    if fmt == "md" and dest in BARE_LINE_DESTS and bare and style["bareLines"]:
        rules += list(BARE_LINE_REWRITES)
    # YAML front matter is data, exempt like a fence. Peeled off whole and put back unchanged, and so is a
    # byte order mark, which would hide the front matter or a fence on the first line.
    bom, text = _split_bom(text)
    front = ""
    if fmt == "md":
        fm = re.match(r"---[ \t]*\r?\n.*?\r?\n---[ \t]*(?:\r?\n|$)", text, re.S)
        if fm:
            front, text = fm.group(0), text[fm.end():]
    counts, original = {}, text
    # To a fixed point, not one sweep. The rules are ordered, but a late rule can still change
    # what an earlier one would have seen: a whitespace fix turned "38 ... A" into "38... A",
    # which moved a sentence boundary, which changed whether a bullet kept its final stop. The
    # file was then different on the second run. Running to a fixed point makes idempotency a
    # property of the tool rather than a property of the rule order, which no future rule can
    # quietly break. Three sweeps is the cap; the corpus settles in one.
    for _sweep in range(3):
        chunks = S.split_fences(text) if fmt == "md" else [(False, text)]
        out, moved = [], 0
        for i, (is_code, chunk) in enumerate(chunks):
            if is_code:
                out.append(chunk)
                continue
            chunk, held = _hold(chunk, in_list=i > 0 or fmt != "md", wrap=fmt == "md")
            marks = sorted(_PH.findall(chunk))
            starts = len(_PH_LINE_START.findall(chunk))
            for name, rx, repl, _why in rules:
                if repl is _em_dash and style["semicolons"] == "avoid":
                    repl = _em_dash_no_semicolon
                new, n = _sub_preserving(rx, CALLABLE_REPL.get(name, repl), chunk, keep_lines)
                # A rule that would delete or duplicate held text (the chatbot-sentence rule
                # dropping a sentence that carries a quote), or pull a held > line off its line
                # start (the same rule eats the newline after it), does not apply to this chunk.
                if n and (sorted(_PH.findall(new)) != marks
                          or len(_PH_LINE_START.findall(new)) != starts):
                    continue
                chunk = new
                if n:
                    counts[name] = counts.get(name, 0) + n
                    moved += n
            out.append(_release(chunk, held))
        text = "".join(out)
        if not moved:
            break
    if counts.get("chatbot-sentence") and not keep_lines and not original.endswith("\n\n"):
        text = re.sub(r"\n{2,}\Z", "\n", text)  # the last line went, its blank line goes too
    text = bom + front + text
    whys = {name: why for name, _rx, _r, why in rules}
    applied = [(name, counts[name], whys[name]) for name, _rx, _r, _w in rules if name in counts]
    return text, applied


def deslop(text, fmt="md", dest="internal", marker="*", kind=None, style=None, keep_lines=False):
    """Returns (new_text, applied, flags, skipped). style: the writing settings (style_of keys);
    None is STYLE_DEFAULT. keep_lines: the caller writes nothing, so the flags carry the line numbers of
    the text as given, not of the rewritten one.

    fmt "md" or "html". On html nothing is rewritten in place by the caller, the markdown-scope
    checks are skipped by name rather than guessed at, and the prose is read through html_text so
    that <script>, <style>, code and quoted blocks are not scanned as if they were sentences.
    """
    dest = DEST_ALIASES.get(dest, dest)
    if dest not in DESTS:
        raise ValueError(f"unknown destination {dest!r}, expected one of {', '.join(DESTS)}")
    # On HTML the markup goes first, before anything is counted or matched. Otherwise the word
    # count counts tags as words and the rewrite report describes changes inside <script>, which
    # is code and exempt. What comes back for an HTML file is therefore the de-slopped PROSE, not
    # a page: nothing writes it back, because the fix belongs in the source or the generator.
    if fmt == "html":
        text = html_text(text, own_words=True)
    style = style_of(style)
    bom, text = _split_bom(text)
    original = text
    text, applied = rewrite(text, fmt=fmt, dest=dest, marker=marker, style=style)
    scanned = text
    # A bare-line destination loses its list markers in the fix, and a bullet flag read after
    # that sees no bullets: a post's 40-word bullet passed clean. The flags read the same fixed
    # text with the markers kept; dropping a marker never moves a line, so line numbers hold.
    bare = not (fmt == "md" and dest in BARE_LINE_DESTS and style["bareLines"])
    if keep_lines or not bare:
        scanned, _ = rewrite(original, fmt=fmt, dest=dest, marker=marker, bare=bare, style=style, keep_lines=keep_lines)
    found, skipped = [], []
    for name, finder, _why, scope, dests in FLAGS:
        if dests is not None and dest not in dests:
            continue
        if fmt == "html" and scope == "md":
            skipped.append(name)
            continue
        if name in KIND_AWARE:
            hits = finder(scanned, kind=kind)
        elif name in STYLE_AWARE:
            hits = finder(scanned, style=style)
        else:
            hits = finder(scanned)
        for line_no, excerpt, detail in hits:
            found.append((name, line_no, excerpt, detail))
    return bom + text, applied, _dedupe(found), skipped


def _dedupe(found):
    """Drop a finding whose line is already reported under a narrower rule."""
    lines = {}
    for name, line_no, _e, _d in found:
        lines.setdefault(name, set()).add(line_no)
    out = []
    for row in found:
        name, line_no = row[0], row[1]
        covered = SUPERSEDED_BY.get(name, ())
        if any(line_no in lines.get(other, ()) for other in covered):
            continue
        out.append(row)
    return out


def worklist(path, text, flags):
    """The flags as machine-readable work, one record per item.

    The flag report is for a person reading a terminal. This is for a model doing the cutting: it
    carries the file, the line, the rule and the exact text, so a tightening pass has a finite
    list and a definition of done. Without it the instruction is "make this tighter", which is how
    every earlier pass ended up rewording instead of cutting.

    Pair it with `deslop_facts.py verify`. Worklist says what to cut, verify says whether the cut was
    legitimate. Neither is useful alone: the first has no discipline, the second has no judgement.
    """
    import json
    return json.dumps({
        "file": str(path),
        "words": words(text),
        "items": [{"line": ln, "rule": nm, "detail": dt, "text": ex}
                  for nm, ln, ex, dt in flags],
    }, indent=1)


def report(label, before, after, applied, flags, out=sys.stderr, skipped=(), dest="internal",
           fmt="md", head=None, check_only=False):
    wb, wa = words(before), words(after)
    cut = (wb - wa) / wb * 100 if wb else 0.0
    print(f"\n=== deslop: {label}", file=out)
    print(f"words {wb} -> {wa}, cut {cut:.1f}%   [dest={dest}, format={fmt}]", file=out)

    # Count the cut across revisions. One finished file carries only the after, so the before
    # comes from the last commit. "A pass that does not shrink the text did not run."
    if head is not None:
        prev, status = head
        if status != "ok":
            print(f"since HEAD: not measurable ({status}). A file git has never seen has nothing "
                  f"to have been cut from.", file=out)
        else:
            wp = words(prev)
            d = (wp - wa) / wp * 100 if wp else 0.0
            same = S.fingerprint(prev) == S.fingerprint(after)
            if same:
                print(f"since HEAD: unchanged, {wp} words. Nothing ran.", file=out)
            elif wa >= wp:
                print(f"since HEAD: {wp} -> {wa} words, {-d:.1f}% LONGER. FAILED PASS: same "
                      f"length or longer with different words is a failed pass, do it again.",
                      file=out)
            else:
                print(f"since HEAD: {wp} -> {wa} words, cut {d:.1f}%", file=out)

    if applied:
        verb = ("to rewrite (not applied; HTML is report-only, fix the source)" if fmt == "html"
                else "to rewrite (not applied; --write applies)" if check_only else "rewritten")
        print(f"\n{verb}, {sum(n for _, n, _ in applied)} change(s):", file=out)
        for name, n, why in applied:
            print(f"  {name:24} {n:3}x   {why}", file=out)
    else:
        print("\nrewritten: nothing", file=out)

    if flags:
        print(f"\nneeds you, {len(flags)} item(s). These change meaning, so the tool will not "
              f"touch them:", file=out)
        by = {}
        for name, line_no, excerpt, detail in flags:
            by.setdefault(name, []).append((line_no, excerpt, detail))
        for name in sorted(by):
            rows = by[name]
            print(f"\n  {name} ({len(rows)})", file=out)
            for line_no, excerpt, detail in rows[:8]:
                where = f"line {line_no}" if line_no else "file"
                print(f"    {where}: {detail}", file=out)
                if excerpt:
                    print(f"      {excerpt}", file=out)
            if len(rows) > 8:
                print(f"    ... {len(rows) - 8} more", file=out)

    # A markdown-only check on an HTML file is announced, never quietly dropped. Bullets,
    # headings and ** lead-ins do not survive rendering, so guessing at them from tags would
    # report garbage, and garbage is what teaches a reader to ignore the report.
    if skipped:
        print(f"\nskipped {len(skipped)} markdown-only check(s) on this format: "
              f"{', '.join(skipped)}. De-slop the source, then rebuild.", file=out)

    # The honesty clause. A pass that changed nothing did not run, and saying so is the whole
    # point of this tool existing.
    if not applied and not flags:
        print("\nclean. Nothing mechanical left to cut.", file=out)
    elif not applied and flags:
        print("\nFAILED PASS: nothing was mechanically cuttable, and the items above still "
              "stand. This text is not de-slopped.", file=out)
    elif cut < 1.0 and flags:
        print(f"\nFAILED PASS: only {cut:.1f}% came out and the items above still stand. "
              f"AGENTS.md: a pass that does not shrink the text did not run.", file=out)
    return len(flags)


# ---------------------------------------------------------------------------
# CROSS-FILE MODES. Still FLAGS, not REWRITES: each one reports and nothing else, because
# deciding WHICH copy of a passage dies needs to know which file owns the subject.
# ---------------------------------------------------------------------------

def _missing(mode, *paths):
    """True, with a message, when a path a cross-file mode reads is not there: a mistyped name is not clean."""
    gone = [str(p) for p in paths if not pathlib.Path(p).exists()]
    if gone:
        print(f"deslop: {mode} {', '.join(gone)}: not found", file=sys.stderr)
    return bool(gone)


def mode_dupes(folder, out=sys.stderr):
    """Nothing is said twice in a folder."""
    rows = S.folder_dupes(folder)
    print(f"\n=== deslop: passages repeated inside one folder, under {folder}", file=out)
    if not rows:
        print("none.", file=out)
        return 0
    for key, where in rows[:40]:
        print(f"\n  {len(where)} copies, {len(key.split())} words", file=out)
        for path, line_no in where:
            print(f"    {path}:{line_no}", file=out)
        print(f"      {key[:100]}", file=out)
    if len(rows) > 40:
        print(f"\n... {len(rows) - 40} more", file=out)
    print(f"\n{len(rows)} repeated passage(s). Link to the file that owns it.", file=out)
    return 1


def mode_copies(target, root, out=sys.stderr):
    """De-slop follows the copy to every place it landed."""
    rows = S.copies_of(target, root)
    print(f"\n=== deslop: other files carrying passages from {target}", file=out)
    if not rows:
        print("none. This text lives in one place.", file=out)
        return 0
    for line_no, key, others in rows[:40]:
        print(f"\n  {target}:{line_no}", file=out)
        for path, other_line in others:
            print(f"    also {path}:{other_line}", file=out)
        print(f"      {key[:100]}", file=out)
    if len(rows) > 40:
        print(f"\n... {len(rows) - 40} more", file=out)
    print(f"\n{len(rows)} passage(s) live elsewhere too. De-slop every copy, not only this one.",
          file=out)
    return 1


def mode_banlist_copies(root, out=sys.stderr):
    """Do not create another copy of the banlist."""
    rows = S.banlist_copies(root)
    print(f"\n=== deslop: second copies of the banlist under {root}", file=out)
    print(f"a prose file naming {S.BANLIST_COPY_THRESHOLD} or more of the list's own terms is "
          f"holding a copy, not a reference. {S.BANLIST_HOME} and core/scripts/ are exempt: one is the "
          f"canonical home, the others are the machine enforcement the rule asks for.", file=out)
    if not rows:
        print("\nnone.", file=out)
        return 0
    for rel, n, hits in rows:
        print(f"\n  {rel}: {n} banlist terms", file=out)
        print(f"    {', '.join(hits[:10])}", file=out)
    print(f"\n{len(rows)} file(s). Cut the copy and link to {S.BANLIST_HOME} § De-slop.", file=out)
    return 1


# ---------------------------------------------------------------------------
# SELFTEST. Same contract as the gate's: one fixture corpus, and a selftest that cannot
# silently skip. Every check added here owes the file one BAD that must fire and one GOOD
# near-miss that must not.
# ---------------------------------------------------------------------------

FIXTURES = pathlib.Path(__file__).resolve().parent / "deslop-fixtures.txt"

# Rules that must carry a GOOD near-miss as well as a BAD fixture. Every FLAG is here by
# definition, plus the rewrites that have already been caught firing on innocent text: the
# chatbot deletion once ate the sentence before it, the trailing period once ate the last stop
# of a two-sentence bullet, and the em dash patterns sit next to hyphens and null-cell markers.
NEAR_MISS_REQUIRED = ({name for name, _f, _w, _s, _d in FLAGS}
                      | {"ticket-dash-bullet", "bullet-trailing-period", "chatbot-sentence",
                         "em-dash-spaced", "em-dash-tight", "curly-double", "in-order-to",
                         "additionally", "space-before-punct", "double-space",
                         "dash-bullet"})


def load_fixtures(path=None):
    """[(verdict, check_name, opts, block_text)] from the corpus. Raises if it is missing."""
    path = pathlib.Path(path or FIXTURES)
    if not path.exists():
        raise SystemExit(f"SELFTEST CANNOT RUN: fixture corpus missing at {path}\n"
                         "A tool whose selftest silently skips is a tool that does not run.")
    blocks, cur, body = [], None, []
    for raw in path.read_text("utf-8").replace("{EMDASH}", "\u2014").split("\n"):
        if raw.startswith(";;"):
            continue
        if raw.startswith("[") and raw.rstrip().endswith("]"):
            if cur:
                blocks.append(cur + ("\n".join(body).strip("\n"),))
            parts = raw.strip()[1:-1].split()
            if len(parts) < 2 or parts[0].upper() not in ("BAD", "GOOD"):
                raise SystemExit(f"bad fixture header: {raw}")
            opts = dict(kv.split("=", 1) for kv in parts[2:] if "=" in kv)
            cur, body = (parts[0].upper(), parts[1], opts), []
            continue
        if cur is None:
            if raw.strip():
                raise SystemExit(f"fixture line before any header: {raw}")
            continue
        body.append(raw)
    if cur:
        blocks.append(cur + ("\n".join(body).strip("\n"),))
    if not blocks:
        raise SystemExit("SELFTEST CANNOT RUN: fixture corpus is empty")
    return blocks


def fixture_style(opts):
    """A fixture header's writing settings: emDashes=, bareLines=, bulletCeiling=, bulletPeriods=."""
    return style_of({k: v for k, v in (opts or {}).items() if k in STYLE_DEFAULT})


def fired(text, fmt="md", dest="internal", style=None):
    """Every rule name this text trips, rewrites and flags alike."""
    _new, applied, flags, _skipped = deslop(text, fmt=fmt, dest=dest, style=style)
    return {name for name, _n, _w in applied} | {name for name, _l, _e, _d in flags}


def selftest():
    fails = n = 0
    blocks = load_fixtures()
    print(f"fixtures: {len(blocks)} blocks from {FIXTURES.name}")

    def check(cond, msg):
        nonlocal fails
        if not cond:
            print(msg, file=sys.stderr)
            fails += 1

    known = ({name for name, _rx, _r, _w in REWRITES}
             | {name for name, _rx, _r, _w in TICKET_REWRITES}
             | {name for name, _rx, _r, _w in BARE_LINE_REWRITES}
             | {name for name, _f, _w, _s, _d in FLAGS})
    for verdict, name, opts, body in blocks:
        n += 1
        check(name in known, f"SELFTEST FAIL: fixture names an unknown check: {name}")
        got = fired(body, fmt=opts.get("fmt", "md"), dest=opts.get("dest", "internal"), style=fixture_style(opts))
        first = body.split("\n")[0][:70]
        if verdict == "BAD":
            check(name in got, f"SELFTEST FAIL ({name} missed): {first}")
        else:
            check(name not in got, f"SELFTEST FAIL ({name} false positive): {first}")

    # Every rule owes the corpus a BAD fixture: a pattern nobody has seen fire is a pattern
    # nobody has tested. A GOOD near-miss is owed by every rule that could plausibly fire on
    # innocent text, which is every FLAG and the rewrites with a known false-positive shape.
    # Padding the rest with "text that does not contain the phrase" would prove nothing.
    bad_have = {name for v, name, _o, _b in blocks if v == "BAD"}
    good_have = {name for v, name, _o, _b in blocks if v == "GOOD"}
    for name in sorted(known):
        n += 1
        check(name in bad_have, f"SELFTEST FAIL: {name} has no [BAD] fixture")
    for name in sorted(NEAR_MISS_REQUIRED):
        n += 1
        check(name in good_have, f"SELFTEST FAIL: {name} has no [GOOD] near-miss fixture")

    # Idempotent. A second run must find nothing left to change, or the tool fights itself and a
    # caller can never tell a clean file from an unstable one.
    for _v, _name, opts, body in blocks:
        if opts.get("fmt") == "html":
            continue
        st = fixture_style(opts)
        once, _a, _f, _s = deslop(body, dest=opts.get("dest", "internal"), style=st)
        twice, applied2, _f2, _s2 = deslop(once, dest=opts.get("dest", "internal"), style=st)
        n += 1
        check(once == twice and not applied2,
              f"SELFTEST FAIL: not idempotent, second pass changed it: {body.split(chr(10))[0][:60]}")

    # Fenced code is untouched, by the rewrites and by the flags alike.
    fence = '```\nrun --flag \u2014 utilize "x"  in order to go\n```\ntext \u2014 here\n'
    out, _a, _f, _s = deslop(fence, style={"emDashes": "zero"})
    n += 1
    check('run --flag \u2014 utilize "x"  in order to go' in out,
          "SELFTEST FAIL: a rewrite reached inside a fenced code block")
    n += 1
    ends = {"Open Monday \u2014 Friday.": "Open Monday to Friday.", "Open Mon\u2014Fri, 9\u20145.": "Open Mon to Fri, 9 to 5.",
            "Oct 3 \u2014 Oct 9 is the freeze.": "Oct 3 to Oct 9 is the freeze.", "Sunday \u2014 the busiest day.": "Sunday, the busiest day.",
            "We sold 40 \u2014 12 to Acme.": "We sold 40, 12 to Acme.", "Not Monday \u2014 Friday is off.": "Not Monday, Friday is off."}
    got = {k: deslop(k, style={"emDashes": "zero"})[0].strip() for k in ends}
    check(got == ends, f"SELFTEST FAIL: a range lost its \"to\", or a pause got one: {got}")
    n += 1
    check("text, here" in out, "SELFTEST FAIL: the em dash outside the fence survived")

    # Em dashes follow the setting: allowed (the default) keeps them, avoid flags, zero rewrites.
    dash = "The export is partial \u2014 two calendars sync late.\n"
    n += 1
    check(deslop(dash)[0] == dash and not fired(dash),
          "SELFTEST FAIL: an em dash was touched with no Em dashes setting (default allowed)")
    n += 1
    out_a, app_a, fl_a, _s = deslop(dash, style={"emDashes": "avoid"})
    check(out_a == dash and not app_a and [f[0] for f in fl_a] == ["em-dash"],
          "SELFTEST FAIL: Em dashes avoid did not flag, or rewrote the dash")
    n += 1
    check(deslop(dash, style={"emDashes": "zero"})[0] == "The export is partial, two calendars sync late.\n",
          "SELFTEST FAIL: Em dashes zero did not rewrite the dash")
    n += 1
    check("spaced-hyphen" not in fired("The reminder goes out at noon - then waits for a reply.\n"),
          "SELFTEST FAIL: the spaced-hyphen flag fired with em dashes allowed")
    n += 1
    check(not fired("```\n- one bullet that is very long " + "word " * 30 + "\n```"),
          "SELFTEST FAIL: a flag fired on a bullet inside a fenced code block")

    # HTML is report-only and markdown-scope checks are skipped by name, not guessed at.
    html = "<h2>x</h2><ul><li>a</li></ul><script>var s='a lot of stuff \u2014 here';</script>"
    _o, _a, hflags, hskipped = deslop(html, fmt="html")
    n += 1
    check(hskipped, "SELFTEST FAIL: markdown-only checks were not reported as skipped on HTML")
    n += 1
    check(not any(f[0] == "vague-quantifier" for f in hflags),
          "SELFTEST FAIL: a flag read <script> content as prose")

    # The destination gate. The same text is clean for a brain file and dirty for a ticket.
    n += 1
    check("ticket-dash-bullet" not in fired("- one\n- two\n"),
          "SELFTEST FAIL: the bullet marker rule fired without a destination")
    n += 1
    check("ticket-dash-bullet" in fired("- one\n- two\n", dest="ticket"),
          "SELFTEST FAIL: --dest ticket did not rewrite the dash bullets")
    n += 1
    check("ticket-dash-bullet" in fired("- one\n- two\n", dest="linear"),
          "SELFTEST FAIL: --dest linear no longer works as an alias for ticket")
    n += 1
    check("dash-bullet" in fired("- one\n- two\n", dest="answer", style={"bareLines": True}),
          "SELFTEST FAIL: --dest answer did not flag the dash bullets")
    n += 1
    check("dash-bullet" not in fired("- one\n- two\n", dest="answer"),
          "SELFTEST FAIL: --dest answer stripped the markers with Bare lines off (the default)")
    n += 1
    try:
        deslop("x", dest="nowhere")
        check(False, "SELFTEST FAIL: an unknown destination was accepted")
    except ValueError:
        pass

    # The floor. A number, a name and a ticket survive every rewrite.
    keep = "ACME-123 shipped 4,512 shared notebooks for Initech in order to close the gap."
    out, _a, _f, _s = deslop(keep)
    n += 1
    check("ACME-123" in out and "4,512" in out and "Initech" in out,
          "SELFTEST FAIL: a rewrite ate a ticket, a number or a name")

    if fails == 0:
        print(f"selftest: {n}/{n} passed")
        return 0
    print(f"selftest: {fails} of {n} FAILED", file=sys.stderr)
    return 1


def main(argv):
    args = list(argv)
    check_only = False
    want_worklist = False
    dest = "internal"
    since_head = False
    kind = None
    root = "."
    config_arg = None

    if args and args[0] == "--selftest":
        return selftest()
    if any(a in ("-h", "--help") for a in args):
        print("Usage:\n  " + __doc__.split("Usage:")[1].split("WRITING SETTINGS.")[0].strip())
        return 0
    write = False

    rest = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--check":
            check_only = True
        elif a in ("--write", "--in-place"):
            write = True
        elif a == "--since-head":
            since_head = True
        elif a == "--worklist":
            want_worklist = True
            check_only = True      # a worklist never rewrites, it describes what a model must do
        elif a == "--dest":
            i += 1
            dest = args[i] if i < len(args) else ""
            dest = DEST_ALIASES.get(dest, dest)
            if dest not in DESTS:
                print(f"deslop: --dest must be one of {', '.join(DESTS)}", file=sys.stderr)
                return 2
        elif a == "--kind":
            i += 1
            kind = args[i] if i < len(args) else ""
            if not kind:
                print("deslop: --kind needs a value, such as prd or deck", file=sys.stderr)
                return 2
        elif a == "--in":
            i += 1
            root = args[i] if i < len(args) else "."
        elif a == "--config":
            i += 1
            config_arg = args[i] if i < len(args) else ""
            if not config_arg or not pathlib.Path(config_arg).expanduser().is_file():
                print(f"deslop: --config {config_arg}: not found", file=sys.stderr)
                return 2
        elif a == "--dupes":
            i += 1
            folder = args[i] if i < len(args) else "."
            return 2 if _missing(a, folder) else mode_dupes(folder)
        elif a == "--banlist-copies":
            nxt = args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith("-") else "."
            return 2 if _missing(a, nxt) else mode_banlist_copies(nxt)
        elif a == "--copies":
            i += 1
            target = args[i] if i < len(args) else ""
            rest_args = args[i + 1:]
            if "--in" in rest_args:
                at = rest_args.index("--in") + 1
                root = rest_args[at] if at < len(rest_args) else "."
            if not target:
                print("deslop: --copies needs a file", file=sys.stderr)
                return 2
            return 2 if _missing(a, target, root) else mode_copies(target, root)
        else:
            rest.append(a)
        i += 1
    args = rest

    if args and args[0] == "--stdin":
        src = sys.stdin.read()
        cfg = find_config(None, config_arg)
        new, applied, flags, skipped = deslop(src, dest=dest, marker=config_marker(cfg), kind=kind,
                                              style=style_from_config(cfg))
        sys.stdout.write(new)
        report("stdin", src, new, applied, flags, skipped=skipped, dest=dest)
        return 1 if flags else 0

    if not args:
        print(__doc__.split("Usage:")[1].split("Exit:")[0].strip(), file=sys.stderr)
        return 2

    if check_only and write:
        print("deslop: --check and --write do not go together", file=sys.stderr)
        return 2
    # A file is rewritten only on --write: running it to look never changes the file.
    check_only = check_only or not write
    rc = 0
    for a in args:
        p = pathlib.Path(a)
        if p.suffix.lower() in CODE_EXT:
            print(f"deslop: refusing {p}, code and data are exempt from de-slop by rule",
                  file=sys.stderr)
            rc = max(rc, 2)
            continue
        if p.suffix.lower() not in TEXT_EXT:
            print(f"deslop: refusing {p}, not a text artifact ({p.suffix or 'no extension'})",
                  file=sys.stderr)
            rc = max(rc, 2)
            continue
        try:
            with open(p, encoding="utf-8", newline="") as fh:
                src = fh.read()
            crlf = src.count("\r\n") * 2 > src.count("\n")  # worked on as LF text, written back with the line end most lines use
            src = src.replace("\r\n", "\n")
        except Exception as err:
            print(f"deslop: could not read {p}: {err}", file=sys.stderr)
            rc = max(rc, 2)
            continue
        fmt = "html" if p.suffix.lower() in (".html", ".htm") else "md"
        cfg = find_config(p, config_arg)
        new, applied, flags, skipped = deslop(src, fmt=fmt, dest=dest, marker=config_marker(cfg), kind=kind,
                                              style=style_from_config(cfg),
                                              keep_lines=check_only or fmt == "html")
        if want_worklist:
            print(worklist(p, src, flags))
            if flags:
                rc = max(rc, 1)
            continue
        before = html_text(src, own_words=True) if fmt == "html" else src
        if p.suffix.lower() not in FIX_EXT:
            if not check_only and applied:
                print(f"deslop: {p} is report-only. Rewriting it would edit the code inside it. "
                      f"Fix the source or the generator, then rebuild.", file=sys.stderr)
        elif not check_only and new != src:
            with open(p, "w", encoding="utf-8", newline="") as fh:
                fh.write(new.replace("\n", "\r\n") if crlf else new)
        head = S.head_text(p) if since_head else None
        n = report(str(p), before, new, applied, flags, skipped=skipped, dest=dest, fmt=fmt,
                   head=head, check_only=check_only)
        if not write and applied and p.suffix.lower() in FIX_EXT:
            print(f"not written: run deslop.py --write \"{p}\" to apply the rewrites", file=sys.stderr)
        # A rewrite still waiting to be applied is slop that remains, same as a flag: --check, or HTML.
        if n or (applied and (check_only or fmt == "html")):
            rc = max(rc, 1)
    return rc


if __name__ == "__main__":
    for _s, _kw in ((sys.stdout, {"newline": "\n"}), (sys.stderr, {}), (sys.stdin, {})):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace", **_kw)
        except Exception:
            pass
    sys.exit(main(sys.argv[1:]))
