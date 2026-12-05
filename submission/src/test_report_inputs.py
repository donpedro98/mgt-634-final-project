"""Offline smoke tests. Run with uv run python -I test_report_inputs.py."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest


checker = runpy.run_path(str(Path(__file__).with_name("check_report_inputs.py")))


class ReportInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.appendix = self.root / "DECISIONS.md"
        self.appendix.write_text("test")
        for name in checker["REQUIRED"]:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture")
        for name, values in checker["METADATA"].items():
            (self.root / name).write_text(json.dumps(values))
        (self.root / "panels/build_report.json").write_text(
            '{"PlayerCountHistoryPart1_files":1,"PlayerCountHistoryPart2_files":1}'
        )

    def check(self):
        return checker["check"](self.root, self.appendix)

    def test_optional_prediction(self):
        errors, warnings = self.check()
        self.assertEqual(errors, [])
        self.assertTrue(any("prediction" in w for w in warnings))
        folder = self.root / "prediction"
        folder.mkdir()
        (folder / "summary.json").write_text("{}")
        self.assertTrue(any("fig_predicted" in e for e in self.check()[0]))
        (folder / "figures").mkdir()
        (folder / "figures/fig_predicted_vs_actual.png").write_bytes(b"fixture")
        self.assertEqual(self.check(), ([], []))

    def test_old_summary_and_missing_appendix(self):
        (self.root / "nested_logit/summary_v2").rename(self.root / "nested_logit/summary")
        self.appendix.unlink()
        (self.root / "panels_v2/spells.parquet").write_bytes(b"")
        errors, _ = self.check()
        for token in ("summary_v2", "DECISIONS.md", "spells.parquet"):
            self.assertTrue(any(token in e for e in errors))

    def test_dates(self):
        chart = self.root / "itad/topsellers_2019_2026_checks.json"
        daily = self.root / "itad/build_report.json"
        chart.write_text('{"last_week":"2026-11-17"}')
        daily.write_text("invalid")
        errors, _ = self.check()
        self.assertTrue(any("last_week" in e for e in errors))
        self.assertTrue(any("build_report.json" in e for e in errors))
        chart.unlink()
        self.assertTrue(any("Cannot verify" in w for w in self.check()[1]))

    def test_cached_panel_log(self):
        (self.root / "panels/build_report.json").write_text("{}")
        self.assertTrue(any("PlayerCountHistoryPart1_files" in e for e in self.check()[0]))


if __name__ == "__main__":
    unittest.main()
