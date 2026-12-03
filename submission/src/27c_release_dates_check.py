"""Step Q5.1: synthetic checks for release_dates() in 27_poisson.py. No project data needed.

Adapted from Conor Flanigan's 27_check_dates.py (PR #19), which found that Windows' default decoder dropped the
release dates of 1,153 games. Checks that a file is read as UTF-8 whatever the platform default, that the first
folder wins, that only Steam's own "no date" cases (success false, blank date) become missing, and that anything
else stops with the file name instead of silently becoming "no release date".

Usage (from submission/src/; -X utf8=0 keeps the platform's default encoding, as on Windows):
  uv run --group ppml python -I -X utf8=0 27c_release_dates_check.py
"""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("p27", os.path.join(HERE, "27_poisson.py"))
p27 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p27)


class ReleaseDates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a, self.b = [self.root / "steam" / d for d in p27.APPDETAILS]
        self.a.mkdir(parents=True)
        self.b.mkdir()
        # The UTF-8 bytes of "ā" are C4 81, and 0x81 is undefined in CP1252, so a CP1252 read fails.
        self.write(self.a, 1, {"success": True, "data": {"name": "ā", "release_date": {"date": "Jan 1, 2020"}}})
        self.write(self.b, 2, {"success": False})
        (self.a / "_failed_last_run.json").write_text("[]", encoding="utf-8")

    def write(self, folder, app, record):
        (folder / ("%d.json" % app)).write_text(json.dumps({str(app): record}, ensure_ascii=False), encoding="utf-8")

    def test_dates_and_counts(self):
        self.write(self.b, 1, {"success": False})                     # ignored: the first folder has game 1
        self.write(self.b, 3, {"success": True, "data": {"release_date": {"date": ""}}})
        rel, counts = p27.release_dates(self.root)
        self.assertEqual(counts, {"dated": 1, "blank": 1, "unavailable": 1})
        self.assertEqual(rel[1], pd.Timestamp("2020-01-01"))
        self.assertTrue(pd.isna(rel[2]) and pd.isna(rel[3]))

    def test_unreadable_files_stop(self):
        bad = (b"{", b"\xff", b"{}", b'{"2": {"success": true}}',
               b'{"2": {"success": true, "data": {"release_date": {"date": "Coming soon"}}}}')
        for raw in bad:
            with self.subTest(raw=raw):
                (self.b / "2.json").write_bytes(raw)
                with self.assertRaisesRegex(ValueError, "2.json"):
                    p27.release_dates(self.root)

    def test_missing_folder_stops(self):
        self.b.rename(self.root / "other")
        with self.assertRaisesRegex(ValueError, p27.APPDETAILS[1]):
            p27.release_dates(self.root)


if __name__ == "__main__":
    unittest.main()
