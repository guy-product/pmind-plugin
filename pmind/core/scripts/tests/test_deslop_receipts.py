"""Tests for the receipt pruning in core/scripts/deslop_facts.py (verify). Run: python3 -m unittest discover -s core/scripts/tests"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import deslop_facts as V  # noqa: E402  (the tightening guard)

DAY = 86400


class PruneReceiptsTest(unittest.TestCase):
    def setUp(self):
        self.store = Path(tempfile.mkdtemp())
        (self.store / "worklist").mkdir()
        self.now = time.time()

    def tearDown(self):
        shutil.rmtree(self.store, ignore_errors=True)

    def make(self, rel: str, age_days: float) -> Path:
        p = self.store / rel
        p.write_text("{}\n", encoding="utf-8")
        t = self.now - age_days * DAY
        os.utime(p, (t, t))
        return p

    def test_old_receipts_and_marks_go_new_ones_stay(self):
        old = self.make("a" * 64 + ".json", 40)
        new = self.make("b" * 64 + ".json", 5)
        mark = self.make("worklist/" + "c" * 16 + ".json", 31)
        other = self.make("notes.json", 400)
        self.assertEqual(V.prune_receipts(self.store, 30, now=self.now), 2)
        self.assertFalse(old.exists())
        self.assertFalse(mark.exists())
        self.assertTrue(new.exists())
        self.assertTrue(other.exists(), "only receipt-named files are pruned")

    def test_keep_file_and_zero_days(self):
        keep = self.make("d" * 64 + ".json", 90)
        self.assertEqual(V.prune_receipts(self.store, 30, keep=keep, now=self.now), 0)
        self.assertTrue(keep.exists())
        self.make("e" * 64 + ".json", 90)
        self.assertEqual(V.prune_receipts(self.store, 0, now=self.now), 0)

    def test_missing_store_is_fine(self):
        self.assertEqual(V.prune_receipts(self.store / "nope", 30), 0)


if __name__ == "__main__":
    unittest.main()
