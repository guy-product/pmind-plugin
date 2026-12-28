#!/usr/bin/env python3
"""Added claims: does every clause of a rewrite map to a clause of its source?

  deslop_claims.py <rewrite> <source> [<source>...]
  deslop_facts.py <rewrite> <source>...   runs this too, after the token check

The token check (deslop_facts.py) asks whether each number, name and date of the rewrite is in
some source. A rewrite can pass it and still say something new: "over 500 recipients" passes when
"500 emails per hour" is in the source. This check compares claims, clause by clause:

  1. Split both texts into clauses (sentences, bullets, table cells, and ; or : breaks).
  2. Map each rewrite clause to the source clauses that share the most content words with it.
  3. Inside that mapped source text, every one of these in the rewrite clause must be there too:
       number     the number, the comparator before it (over, under, at least, up to, more than)
                  and the noun after it: "over 500 recipients" needs "over 500 ... recipients",
                  or another comparator of the same direction (more than, at least)
       actor      I, me, my (a first person singular the source clause does not have), and we, us,
                  our when no source says we or team at all
       condition  if, unless, assuming, provided, when, until, once, as long as, in case
       qualifier  all, every, each, always, never, only, none, any, entire, everyone
     A rewrite clause that shares no content word with any source clause is unmapped.

No word floor: it runs on a two-line chat message as on a long doc. Each flag is an added claim to
cut, or to trace to a source line and pass that source too. Exit 0 clean, 1 an added claim, 3 usage.
"""
from __future__ import annotations

import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import deslop_facts as F  # noqa: E402  (it imports this file too, and uses it only inside functions)

STOP = set("""a an the and or but if of to in on at for by with from as is are was were be been being it its
this that these those there here then than so not no yes do does did done has have had will would can
could should may might must shall also just very really about into over under up down out off per via
which who whom whose what when where why how all any each every some most more less few many much such
only own same other both either neither nor too again further once our we us you your they them their
he she his her i me my mine ours yours theirs one two three four hey hi hello thanks everyone folks""".split())

CONDITION = {"if", "unless", "assuming", "provided", "when", "whenever", "until", "once", "as long as", "in case"}
COND_EQUIV = CONDITION  # any condition word in the mapped source covers a rewrite condition
QUALIFIER_GROUPS = [{"all", "every", "each", "entire", "everything"}, {"always"},
                    {"never", "none", "nobody", "nothing"}, {"only", "solely", "just"}, {"any", "anyone", "anything"}]
# By direction: "at most 500" and "up to 500" say the same thing, "at least 500" the opposite.
DIRECTION = {w: d for d, ws in {
    "lower": ("larger than", "greater than", "bigger than", "higher than", "longer than", "over", "above", "more than", "at least", "exceed", "exceeds", "exceeding", "beyond", "min", "minimum", ">", ">="),
    "upper": ("smaller than", "lower than", "shorter than", "under", "below", "less than", "fewer than", "at most", "up to", "upto", "max", "maximum", "<", "<="),
    "about": ("around", "about", "approximately", "roughly", "nearly", "almost")}.items() for w in ws}
# After the number: "12 or more", "20 MB or smaller".
AFTER_NUMBER = {"more": "lower", "greater": "lower", "larger": "lower", "above": "lower", "over": "lower", "longer": "lower",
                "fewer": "upper", "less": "upper", "smaller": "upper", "below": "upper", "under": "upper", "shorter": "upper"}
OPPOSITE = {"lower": "upper", "upper": "lower", "about": "about"}
NEGATE = {"no", "not", "never", "cannot", "can't", "don't", "doesn't", "won't", "mustn't", "shouldn't"}
I_WORDS = {"i", "me", "my", "mine", "i'm", "i've", "i'll", "i'd", "myself"}
WE_WORDS = {"we", "us", "our", "ours", "we're", "we've", "we'll", "we'd", "ourselves", "team"}

# Not claims: ticket ids, ISO dates, links and paths carry digits that are not numbers of a claim.
MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?"
         r"|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?")
NOISE = re.compile(r"https?://\S+|\b[A-Z]{2,5}-\d{1,6}\b|\b\d{4}-\d{2}(?:-\d{2})?\b|(?:[\w.-]+/)+[\w-]+\.\w{1,5}\b"
                   r"|\b" + MONTH + r"\s+\d{1,2}(?:st|nd|rd|th)?\b(?:,?\s+\d{4})?", re.I)
LETTER = "a-z\u00df-\u00f6\u00f8-\u024f\u1e00-\u1eff"  # Latin letters in lower case, accented ones too
# 9:30 and v2 are one token each: their digits are no count.
TOKEN = re.compile(r"[<>]=?|\d{1,2}:\d{2}(?::\d{2})?|\d[\d,]*(?:\.\d+)?|[a-z]{1,4}\d+(?:\.\d+)*|[LETTER][LETTER'’]*".replace("LETTER", LETTER))
VERSION = re.compile(r"\bversion\s+(?=\d)")
NOT_COUNT = re.compile(r"\bversion\s+\d+(?:\.\d+)*|\b\d{1,2}:\d{2}(?::\d{2})?", re.I)
CLOCK = re.compile(r"\b0?(\d{1,2})(?::00\b|(?=:\d\d\b))")  # 09:30 is 9:30, 9:00 is 9
SPLIT = re.compile(r"(?<=[.!?;])\s+|\s+[\u2014\u2013]\s+|\s+-\s+|:\s+|\|")
MARKER = re.compile(r"^\s*(?:#{1,6}\s+|[-*+>]\s+|\d+[.)]\s+)*")


class Value(str):
    """A number token: its value ("$1.2M" and "1,200,000" are one), with every value it may stand for.
    A spelled number under ten stays a word: it backs a digit, and is no count to check itself."""

    def __new__(cls, n):
        self = super().__new__(cls, n.raw.lower() if n.few else F.scaled(n.core, n.by[-1]) + ("%" if n.pct else n.cur or ""))
        self.keys, self.shown, self.scaled = n.keys, n.shown[:n.end - n.start], n.by != (1,) or bool(n.cur or n.pct)
        return self


def _space(m):
    return " " * len(m.group(0))


def _words(text: str):
    text = CLOCK.sub(r"\1", VERSION.sub("v", text.lower().replace("’", "'")))
    return [t.replace(",", "") if t[0].isdigit() else t for t in TOKEN.findall(text)]


def tokens(text: str, spans=None, heads=()):
    """The words and numbers of text, or of each (start, end) in spans, the numbers read on the whole."""
    text = NOISE.sub(_space, text)
    nums = F.number_hits(NOT_COUNT.sub(_space, text), heads)
    parts = []
    for a, b in spans or [(0, len(text))]:
        out, at = [], a
        for n in nums:
            if a <= n.start and n.end <= b:
                out += _words(text[at:n.start]) + [Value(n)]
                at = n.end
        parts.append(out + _words(text[at:b]))
    return parts if spans else parts[0]


UNITS = {w: ws[0] for ws in (("minut", "min", "mins"), ("hour", "hours", "hr", "hrs"), ("secon", "sec", "secs"), ("day", "days"),
                              ("week", "weeks", "wk", "wks"), ("month", "mo", "mos"), ("year", "years", "yr", "yrs")) for w in ws}


def stem(w: str) -> str:
    return UNITS.get(w) or (w if w[0].isdigit() else w[:5])


def content(toks):
    return {stem(t) for t in toks if t[0].isdigit() or t[-1].isdigit() or (len(t) >= 3 and t not in STOP)}


def readings(toks):
    """content(), with every value each number may stand for: a 40 under a "%" head is also 40%."""
    return content(toks) | {k for t in toks for k in getattr(t, "keys", ()) if t[0].isdigit()}


def clauses(text: str):
    """[(line_no, clause text, tokens)] with markdown markers and emphasis gone."""
    out, heads = [], F.table_heads(text.splitlines())
    for no, line in enumerate(text.splitlines(), 1):
        line = re.sub(r"[*_`]", "", MARKER.sub("", line))
        if set(line.strip()) <= set("-|: "):
            continue
        cuts = [m.span() for m in SPLIT.finditer(line)]
        spans = list(zip([0] + [b for _a, b in cuts], [a for a, _b in cuts] + [len(line)]))
        for (a, b), toks in zip(spans, tokens(line, spans, heads.get(no - 1, ()))):
            part = line[a:b]
            if toks:
                out.append((no, part.strip(), toks))
    return out


def comparator(toks, i):
    """(the comparator ending right before position i or in an "or more" after it, its direction), or (None,
    None). "no more than" turns it round, and so does "not to exceed"."""
    for k in (2, 1):
        p = " ".join(toks[i - k:i]) if i >= k else ""
        if p in DIRECTION:
            before = toks[max(0, i - k - 2):i - k]
            no = bool(before) and (before[-1] in NEGATE or (before[-1] in ("to", "be") and before[0] in NEGATE))
            if before[-1:] == ["much"] and before[0] in NEGATE:  # "not much larger than"
                return p, "about"
            return p, OPPOSITE[DIRECTION[p]] if no else DIRECTION[p]
    for j in (i + 1, i + 2):  # the unit may stand between: "20 MB or larger"
        if toks[j:j + 1] == ["or"] and toks[j + 1:j + 2] and toks[j + 1] in AFTER_NUMBER:
            return f"or {toks[j + 1]}", AFTER_NUMBER[toks[j + 1]]
    return None, None


def numbers(toks):
    """[(value, (comparator, direction) or None, unit or None)] for each number in a clause, a spelled one under
    ten only when it has a comparator ("at least two")."""
    out = []
    for i, t in enumerate(toks):
        if not (isinstance(t, Value) or t[0].isdigit()):  # a clock time is a digit token and no Value
            continue
        comp = comparator(toks, i)
        comp = comp if comp[0] else None
        if not t[0].isdigit():
            if comp and " " in comp[0]:  # "over two years", "about two risks": a preposition, no limit
                out.append((t, comp, None))
            continue
        unit = toks[i + 1] if i + 1 < len(toks) and toks[i + 1][0].isalpha() and toks[i + 1] not in STOP else None
        if len(getattr(t, "keys", ())) > 1 and (unit in F.MAYBE_SCALE or unit in ("pp", "percentage")):  # "5m users": a scale or a unit
            unit = None
        out.append((t, comp, unit))
    return out


def has_number(src_toks, value, comp, unit):
    """(value found, a comparator of the same direction found, unit found) in the mapped source tokens."""
    found = comp_ok = unit_ok = False
    keys = getattr(value, "keys", {value})
    for i, t in enumerate(src_toks):
        if not keys & getattr(t, "keys", {t}):
            continue
        found = True
        theirs = comparator(src_toks, i)[1]
        if comp is None or theirs == comp[1] or (theirs is None and comp[0].startswith("or ")):
            comp_ok = True
        # "a $1.2M budget" is "the budget is $1.2M": a sum may stand on either side of its noun.
        near = src_toks[max(0, i - 5) if getattr(value, "scaled", False) else i + 1:i + 6]
        if unit is None or stem(unit) in {stem(w) for w in near}:
            unit_ok = True
    return found, comp_ok, unit_ok


def multiword(toks, vocab):
    joined = " " + " ".join(toks) + " "
    return {w for w in vocab if f" {w} " in joined}


def check(rewrite: str, sources):
    """[(line_no, kind, item, clause)] for every added claim."""
    rewrite = F.nfc(rewrite)
    src = [c for s in sources for c in clauses(F.nfc(s))]
    src_content = [readings(c[2]) for c in src]
    all_src = {t for c in src for t in c[2]}
    we_anywhere = bool(all_src & WE_WORDS)
    out = []
    for no, text, toks in clauses(rewrite):
        mine = content(toks)
        if not mine:
            continue
        said = readings(toks)
        overlaps = [len(said & sc) for sc in src_content]
        best = max(overlaps, default=0)
        if best == 0 and len(mine) >= 2:
            out.append((no, "unmapped", text, text))
            continue
        if best == 0:
            continue
        mapped = [t for c, n in zip(src, overlaps) if n >= max(1, best / 2) for t in c[2]]
        mset = set(mapped)
        for value, comp, unit in numbers(toks):
            found, comp_ok, unit_ok = has_number(mapped, value, comp, unit)
            counted = value[0].isdigit()  # read before the shown text replaces it: "$9,000" and "twenty" are numbers
            value = getattr(value, "shown", value)
            if not found:
                if counted:  # "more than one team" for "several teams" is no new number
                    out.append((no, "number", value, text))
            elif not comp_ok:
                out.append((no, "range", f"{comp[0]} {value}", text))
            elif not unit_ok:
                out.append((no, "number", f"{value} {unit}", text))
        mine_set = set(toks)
        for w in sorted(mine_set & I_WORDS):
            if not mset & I_WORDS:
                out.append((no, "actor", w, text))
                break
        if mine_set & (WE_WORDS - {"team"}) and not we_anywhere:
            out.append((no, "actor", sorted(mine_set & WE_WORDS)[0], text))
        conds = multiword(toks, CONDITION)
        if conds and not multiword(mapped, COND_EQUIV):
            out.append((no, "condition", sorted(conds)[0], text))
        for group in QUALIFIER_GROUPS:
            hit = mine_set & group
            if "only" in hit and any(F._is_negator(w) for w in mset) and mset & {"all", "every", "always"}:
                continue  # "only some plans" is "not all plans"
            if hit and not mset & group:
                out.append((no, "qualifier", sorted(hit)[0], text))
    return out


def report(rows, name: str):
    if not rows:
        return [f"CLAIMS CLEAN: every clause of {name} maps to a source clause, with no new number, range, "
                f"actor, condition or qualifier."]
    out = [f"ADDED CLAIMS in {name} ({len(rows)}):"]
    for no, kind, item, clause in rows:
        out.append(f"  line {no}  {kind}  \"{item}\"")
        out.append(f"      | {clause[:160]}")
    out.append("Fix each: cut the added part, or trace it to a source line and pass that source too. Then rerun.")
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(argv) < 2:
        print(__doc__)
        return 3
    try:
        rewrite = pathlib.Path(argv[0]).read_text("utf-8", "replace")
        srcs = [pathlib.Path(p).read_text("utf-8", "replace") for p in argv[1:]]
    except OSError as e:
        print(f"deslop_claims: {e}", file=sys.stderr)
        return 3
    rows = check(rewrite, srcs)
    print("\n".join(report(rows, argv[0])))
    return 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main())
