"""Tests for core/scripts/stress_exempt.py. Run: python3 -m unittest discover -s core/scripts/tests"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import stress_exempt as X  # noqa: E402

PRD = """# Export

## Requirements

- Export format: CSV or JSON, to be decided.

## OPEN QUESTIONS

- Should a failed send retry once or three times?

## Rollout

- Pilot first.
"""

NOTES = """# What's new
- **Real-time sync:** All integrations now sync in real time.
- Report exports now include the account name in the file name.
"""

SHIPPED = """| Change | Detail |
| --- | --- |
| Export file names | Report exports now include the account name in the file name. |
| Salesforce sync | Lowered from 60 minutes to 15 minutes. |
"""


class ExemptTest(unittest.TestCase):
    def test_open_questions_section_is_exempt_and_ends_at_next_heading(self):
        rows = X.exempt(PRD)
        self.assertEqual([(r[0], r[1]) for r in rows], [(9, "open-questions")])

    def test_open_or_outside_open_questions_is_not_exempt(self):
        self.assertNotIn(5, [r[0] for r in X.exempt(PRD)])

    def test_line_matching_a_source_table_cell_is_exempt(self):
        rows = X.exempt(NOTES, [SHIPPED])
        self.assertEqual([(r[0], r[1]) for r in rows], [(3, "matches-source")])

    def test_wider_claim_is_not_exempt(self):
        self.assertNotIn(2, [r[0] for r in X.exempt(NOTES, [SHIPPED])])

    def test_a_flipped_comparison_is_not_exempt(self):
        src = ["Latency must be > 5 seconds for all users.\n"]
        self.assertEqual(X.exempt("Latency must be < 5 seconds for all users.\n", src), [])
        self.assertEqual(len(X.exempt("> - Latency must be >5 seconds for all users.\n", src)), 1)

    def test_underscore_emphasis_folds_and_an_identifier_stays(self):
        src = ["The export of user_id ships in March.\n"]
        self.assertEqual(len(X.exempt("- The _export_ of user_id __ships__ in March.\n", src)), 1)
        self.assertEqual(X.exempt("The export of userid ships in March.\n", src), [])

    def test_a_bold_label_and_a_full_stop_inside_the_line_match(self):
        for line, src in (("- **Owner**: Dana ships the export by March.", "Owner: Dana ships the export by March"),
                          ("The export ships. Then the sync follows.", "The export ships then the sync follows")):
            self.assertEqual(len(X.exempt(line + "\n", [src + "\n"])), 1, line)
        self.assertEqual(X.exempt("The plan costs $40 a month.\n", ["The plan costs $50 a month.\n"]), [])

    def test_a_heading_in_a_code_fence_does_not_end_the_section(self):
        text = "## Open questions\n\n```\n## not a heading\n```\n\n- Which retry count do we use?\n"
        self.assertIn(7, [r[0] for r in X.exempt(text)])

    def test_short_lines_never_match(self):
        self.assertEqual(X.exempt("- Export\n", ["Export\n"]), [])

    def test_heading_case_and_level(self):
        rows = X.exempt("### Open Questions\n\nWho owns retries?\n# Next\nnot exempt here\n")
        self.assertEqual([r[0] for r in rows], [3])

    def test_cli(self):
        self.assertEqual(X.main([]), 3)


if __name__ == "__main__":
    unittest.main()
