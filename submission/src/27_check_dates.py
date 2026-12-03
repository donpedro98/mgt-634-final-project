"""Synthetic regression checks for the Step Q launcher. No private inputs needed."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("launcher", Path(__file__).with_name("27_poisson_fix.py"))
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class ReleaseDates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a, self.b = [self.root / "steam" / d for d in launcher.FOLDERS]
        self.a.mkdir(parents=True)
        self.b.mkdir()
        # The UTF-8 bytes of this character include 0x81, invalid in CP1252.
        self.write(self.a, 1, {"success": True, "data": {"name": "\u0101",
                   "release_date": {"date": "Jan 1, 2020"}}})
        self.write(self.b, 2, {"success": False})

    def write(self, folder, app, record):
        (folder / f"{app}.json").write_text(json.dumps({str(app): record}, ensure_ascii=False),
                                          encoding="utf-8")

    def test_valid_blank_unavailable_and_first_folder_wins(self):
        self.write(self.b, 1, {"success": False})
        self.write(self.b, 3, {"success": True, "data": {"release_date": {"date": ""}}})
        self.assertEqual(launcher.check_dates(self.root), {"dated": 1, "blank": 1, "unavailable": 1})

    def test_corrupt_or_unreadable(self):
        for raw in (b"{", b"\xff", b"{}", b'{"2":{"success":true,"data":{"release_date":{"date":"bad"}}}}'):
            with self.subTest(raw=raw):
                (self.b / "2.json").write_bytes(raw)
                with self.assertRaisesRegex(ValueError, "2.json"):
                    launcher.check_dates(self.root)

    def test_missing_folder(self):
        self.b.rename(self.root / "other")
        with self.assertRaisesRegex(ValueError, launcher.FOLDERS[1]):
            launcher.check_dates(self.root)


if __name__ == "__main__":
    unittest.main()
