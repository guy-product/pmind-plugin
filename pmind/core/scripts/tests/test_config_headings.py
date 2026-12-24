"""Every "<config file> § <heading>" an engine skill or command names exists in that file's template.

Skills find their settings by heading name, so a heading renamed or missing in a template leaves
a skill reading nothing. A cite passes when its text starts with one of the template's H2
headings, the same rule check_cites.py uses ("COMPANY.md § Work tools, row Team chat" passes on
"## Work tools").

In the engine the templates are company/ and personal/; in an installed brain, where setup has
filled them, the pristine copies under core/scripts/tests/fixtures/templates/ (_fixture.template).
"""
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _fixture import ENGINE, template  # noqa: E402

# File name as a skill writes it -> template path. Bare data.md means company/data.md; core/rules/data.md
# is a rules file, not config, and the look-behind keeps it out.
CONFIG = {
    "COMPANY.md": "company/COMPANY.md",
    "PERSONAL.md": "personal/PERSONAL.md",
    "prototype.md": "company/prototype.md",
    "deck.md": "company/deck.md",
    "data.md": "company/data.md",
}
CITE_RE = re.compile(
    r"(?<![\w./-])(?:company/|personal/)?(COMPANY\.md|PERSONAL\.md|prototype\.md|deck\.md|data\.md)"
    r"`?\]?(?:\([^)]*\))?\s*§\s*([^\n]+)")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


def h2_headings(text):
    heads, fenced = set(), False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            fenced = not fenced
            continue
        if not fenced and line.startswith("## "):
            heads.add(line[3:].strip())
    return heads


def cites(text):
    """(file, cite text) for every config § cite in text."""
    return [(m.group(1), m.group(2).strip().strip("`*")) for m in CITE_RE.finditer(text)]


def missing(text, headings_by_file):
    """Cites in text whose file is known but whose text starts with none of its headings."""
    out = []
    for name, cite in cites(text):
        heads = headings_by_file.get(name)
        if heads is None:
            continue
        if not any(cite.startswith(h) for h in heads):
            out.append(f"{name} § {cite[:60]}")
    return out


def skill_files():
    files = sorted((ENGINE / "core" / "skills").glob("*/SKILL.md"))
    files.append(ENGINE / "core" / "skills" / "_learn.md")
    files += sorted((ENGINE / ".claude" / "commands").glob("*.md"))
    return [f for f in files if f.is_file()]


def template_headings():
    out = {}
    for name, rel in CONFIG.items():
        path = template(rel)
        if path.is_file():
            out[name] = h2_headings(path.read_text(encoding="utf-8"))
    return out


class ConfigHeadingsTest(unittest.TestCase):
    def test_every_template_is_there(self):
        for name, rel in CONFIG.items():
            self.assertTrue(template(rel).is_file(), f"no template for {name}: {rel}")

    def test_every_cited_heading_exists(self):
        heads = template_headings()
        bad = []
        for f in skill_files():
            for line_no, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                for miss in missing(line, heads):
                    bad.append(f"{f.relative_to(ENGINE).as_posix()}:{line_no}: {miss}")
        self.assertEqual(bad, [], "cited headings missing from their template:\n" + "\n".join(bad))

    def test_every_heading_make_config_reads_exists(self):
        # make_config warns and leaves keys empty when one is missing; the templates must hold them all.
        sys.path.insert(0, str(ENGINE / "core" / "scripts"))
        import make_config
        heads = template_headings()
        for name, wanted in (("COMPANY.md", make_config.COMPANY_HEADINGS),
                             ("PERSONAL.md", make_config.PERSONAL_HEADINGS)):
            for h in wanted:
                self.assertIn(h, heads[name], f"{CONFIG[name]} has no '## {h}', which make_config.py reads")

    def test_new_heading_tables_have_the_columns_make_config_reads(self):
        sys.path.insert(0, str(ENGINE / "core" / "scripts"))
        import make_config
        company = make_config.sections(template("company/COMPANY.md").read_text(encoding="utf-8"))
        personal = make_config.sections(template("personal/PERSONAL.md").read_text(encoding="utf-8"))
        header = lambda body: [c.strip() for c in next(l for l in body.splitlines() if l.startswith("|")).strip("|").split("|")]
        self.assertEqual(header(company["Locks"]), ["Id", "Tool or command", "Answer", "Rule", "Quote"])
        self.assertEqual(header(company["Generated files"]), ["Id", "File", "Repo", "Written by", "Hand edit"])
        self.assertEqual(header(company["Repos"])[:2], ["What", "Paths"])
        self.assertEqual(header(personal["Private paths"]), ["What", "Paths"])
        self.assertEqual(header(personal["Machines"]), ["Machine", "Platform", "Denied agent types", "Denied commands",
                                                        "Denied skills", "Instead", "Why"])
        for label in ("Agent lines file", "Denied agent types"):
            self.assertIsNotNone(make_config.field(personal["Agents"], label), label)
        self.assertIsNotNone(make_config.field(personal["Replies"], "Approved reply examples"))

    def test_the_parser(self):
        heads = {"COMPANY.md": {"Work tools", "Write gates"}, "data.md": {"Test accounts to exclude"}}
        self.assertEqual(missing("per COMPANY.md § Work tools, row Team chat", heads), [])
        self.assertEqual(missing("(COMPANY.md § Write gates) without a yes", heads), [])
        self.assertEqual(missing("`company/data.md` § Test accounts to exclude", heads), [])
        self.assertEqual(missing("COMPANY.md § Channel list", heads), ["COMPANY.md § Channel list"])
        self.assertEqual(missing("`core/rules/data.md` § How strong the evidence is", heads), [])
        self.assertEqual(missing("PERSONAL.md § Owner", heads), [])  # file not in heads: skipped


if __name__ == "__main__":
    unittest.main()
