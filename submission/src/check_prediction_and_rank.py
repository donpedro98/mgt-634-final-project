"""Check saved Model 8 scores and, optionally, U1 input keys. Read-only. Run from src/."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def unique_rows(frame, keys, label):
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise ValueError(f"{label}: missing or duplicate key ({', '.join(keys)}). Inspect the source before rerunning.")
    if frame.empty:
        raise ValueError(f"{label}: empty input")


def check_rank(months, weeks):
    unique_rows(months, ["appid", "month"], "Game months")
    weeks = weeks.assign(week_start=pd.to_datetime(weeks.week_start, errors="raise"))
    unique_rows(weeks, ["appid", "week_start"], "Game weeks")
    unique_rows(weeks, ["week_start", "rank"], "Chart ranks")
    starts = weeks.week_start
    if starts.isna().any() or not starts.dt.day_of_week.eq(1).all() or not starts.eq(starts.dt.normalize()).all():
        raise ValueError("Expected Tuesday chart dates at midnight")
    if not weeks["rank"].isin(range(1, 101)).all():
        raise ValueError("Expected integer ranks from 1 to 100")
    print(f"U1 input keys passed for {len(months):,} game-months and {len(weeks):,} chart rows.")


def check_scores(predictions, scores):
    unique_rows(predictions, ["spell_id"], "Saved predictions")
    unique_rows(scores, ["model"], "Score table")
    models = {c[5:] for c in predictions if c.startswith("pred_")}
    if models != set(scores.model) or not {"average", "lasso", "forest", "boosting"} <= models:
        raise ValueError("Prediction columns and score rows must cover the same models, including the ensemble")
    y = predictions.lift.to_numpy(float)
    parts = predictions[["pred_lasso", "pred_forest", "pred_boosting"]].to_numpy(float)
    np.testing.assert_allclose(predictions.pred_average, parts.mean(axis=1), rtol=1e-8, atol=1e-10,
                               equal_nan=False, err_msg="Saved ensemble differs from its three components")
    total = np.square(y - y.mean()).sum()
    if not np.isfinite(total) or total <= 0:
        raise ValueError("Expected finite, varying observed lift")
    for row in scores.itertuples():
        error = y - predictions["pred_" + row.model].to_numpy(float)
        if not np.isfinite(error).all():
            raise ValueError(f"{row.model}: missing or nonfinite forecast errors")
        actual = [np.abs(error).mean(), np.sqrt(np.square(error).mean()), error.mean(),
                  1 - np.square(error).sum() / total]
        expected = [row.mae, row.rmse, row.bias, row.r2]
        np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-10, equal_nan=False,
                                   err_msg=f"{row.model}: check MAE, RMSE, actual minus predicted bias, and R squared")
    print(f"Saved Model 8 scores agree for {len(models)} models and {len(y):,} events. No model was fitted.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rank-inputs", action="store_true", help="also check the local U1 panel and chart keys")
    parser.add_argument("--panels", type=Path, default=Path("output/panels_v2"))
    parser.add_argument("--topsellers", type=Path, default=Path("output/itad/topsellers_2019_2026.parquet"))
    args = parser.parse_args()
    results = Path("../results/prediction_v2")
    check_scores(pd.read_csv(results / "test_predictions.csv"), pd.read_csv(results / "test_scores.csv"))
    if args.rank_inputs:
        check_rank(pd.read_parquet(args.panels / "game_month.parquet", columns=["appid", "month"]),
                   pd.read_parquet(args.topsellers, columns=["appid", "week_start", "rank"]))


if __name__ == "__main__":
    main()
