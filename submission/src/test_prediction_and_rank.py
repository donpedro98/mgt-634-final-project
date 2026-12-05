"""Small synthetic checks. No downloads, model fits or output files."""
import runpy
import unittest
from pathlib import Path

import pandas as pd

checks = runpy.run_path(str(Path(__file__).with_name("check_prediction_and_rank.py")))


class ReviewChecks(unittest.TestCase):
    def test_duplicate_week_cannot_replace_missing_week(self):
        months = pd.DataFrame({"appid": [1], "month": ["2020-09"]})
        weeks = pd.DataFrame({"appid": 1, "rank": 1, "week_start": pd.date_range("2020-09-01", periods=5, freq="7D")})
        checks["check_rank"](months, weeks)
        # Still 30 September rows after expanding weeks, but only 23 distinct dates.
        weeks.loc[1, "week_start"] = weeks.loc[0, "week_start"]
        with self.assertRaisesRegex(ValueError, "Game weeks"):
            checks["check_rank"](months, weeks)

    def test_changed_forecast_and_score_both_fail(self):
        names = ["average", "lasso", "forest", "boosting"]
        predictions = pd.DataFrame({"spell_id": [1, 2], "lift": [0., 2.]})
        for name in names:
            predictions["pred_" + name] = [1., 1.]
        scores = pd.DataFrame(dict(model=names, mae=1., rmse=1., bias=0., r2=0.))
        checks["check_scores"](predictions, scores)
        with self.assertRaises(AssertionError):
            checks["check_scores"](predictions.assign(pred_average=0.), scores)
        with self.assertRaises(AssertionError):
            checks["check_scores"](predictions, scores.assign(mae=0.))


if __name__ == "__main__":
    unittest.main()
