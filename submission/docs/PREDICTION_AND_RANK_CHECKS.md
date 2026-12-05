# Checking the prediction and rank results

Run these commands from `submission/src/` after the usual `uv sync` in `submission/`. Keep the reference files in `../results/` unchanged. For each rerun, choose fresh output names and use the same names in the commands that read them.

## Model 8 and the sales comparison (#7)

These checks work with the files in the repository alone.

```bash
uv run python -I test_prediction_and_rank.py
uv run python -I check_prediction_and_rank.py
```

The first command tests the checker on small invented examples. The second compares the saved ensemble forecast with the mean of its three components. It recomputes MAE, RMSE, bias (actual minus predicted lift) and R² from `results/prediction_v2/test_predictions.csv` and checks them against `test_scores.csv`. It should report agreement for nine models and 1,142 events. The tolerance allows floating-point rounding. This verifies the arithmetic without fitting a model, selecting settings or opening the unused Model 8b test sample.

**What to say in the presentation.** Validation selected the average of lasso, forest and boosting. Its Summer 2020 MAE was 0.181 log points against 0.260 for the training mean. Keep the validation choice even though boosting alone scored slightly better in Summer. Call this a retrospective forecast. The team had already seen v1 on this period, and the feature audit documents inputs known only imperfectly at the start of a sale. For example, maximum spell depth differs from opening depth in 25 of 10,668 events. See `results/prediction_v2/{summary,audit_checks}.json` and `feature_availability.csv`.

**Watch the smoke labels.** In `06b_predict_lift_v2.py --v2 --smoke`, the final validation fold is F2 and the mock test is F3 (April 1 through June 18, 2020). The input summary and importance output label F2 as F3, and the figure calls the mock test Summer. Keep those files separate. A future revision can derive labels from the active dates and mark every smoke figure. The full run uses the intended windows.

**Sales evidence.** In `results/sales_validation/comparison.csv`, four primary events have usable review lifts across three games. Two rows have an unspecified sales metric. All four review lifts are positive. The three secondary examples in `secondary/comparison.csv` also have positive lifts. Present these separately. The games were self-selected, the sales and review windows differ, and one game contributes twice to the primary comparison. These examples give limited evidence on direction and cannot establish a conversion from reviews to units.

## U1 rank calibration (#9)

First check the estimator on a known answer. No project data are needed.

```bash
uv run python -I 25b_rank_to_units_simcheck.py --out output/u1_sim
```

At seed 634 the estimate should be 0.89 for a true exponent of 0.90. See the generated `check.json`. An optional sensitivity exercise adds background reviews. With `--floor-share 0.5` and a fresh output folder, the same simulation gives 0.45. This illustrates one way the inferred slope could flatten. It does not identify the actual background share.

For the real run, use the team's local game-month panel and weekly Steam chart. The defaults read `output/panels_v2/game_month.parquet` and `output/itad/topsellers_2019_2026.parquet`. No price API request is needed. Keep the panels local.

```bash
uv run python -I check_prediction_and_rank.py --rank-inputs
uv run python -I 25_rank_to_units.py --out output/u1_review
uv run python -I 25c_rank_units_chart.py --in output/u1_review
```

The checker verifies unique game-month, game-week and week-rank keys, Tuesday week starts and ranks from 1 to 100. The team snapshot has 22,006 game-month rows and 41,100 weekly chart rows. A duplicate week can hide a missing week when the estimator counts expanded rows. The synthetic test uses a September with 30 rows but only 23 distinct dates. If a check fails, inspect the source and count affected rows before proposing any sample change. The checker never drops or repairs rows. It cannot establish that all chart weeks are present or that inputs came from the same download.

**Smaller rebuild.** If the full panel is unavailable but the Mendeley prices, application metadata and Steam review histograms are staged under `../data`, run the following command. It skips the player histories.

```bash
uv run python -I 25a_game_month_lean.py --raw ../data --out output/u1_lean
```

Read `output/u1_lean/build_report.json` and check that `vs_reference_all_match` is true. The script can exit successfully even when counts differ. Investigate discrepancies before interpreting the result. Append `--panels output/u1_lean` to both the input check and the calibration command above. The weekly chart is still required. The chart command reads the calibration output directly.

**What should match.** Compare the new `results.json` and `binned.csv` with `results/rank_units/`, allowing for timestamps, paths and numerical rounding. Open the generated PDF. Expect 401 fully charted game-months across 47 games. Read `headline.b` (0.39) and the game bootstrap in `check_aggregation_grid.bootstrap` (SE 0.043, percentile interval about 0.31–0.48). The separate linear fit under `main` estimates 0.43.

**Suggested chart wording.** “Within this sample, the model implies about twice the revenue proxy at rank 11 as at rank 69.” The proxy multiplies monthly reviews by the mean posted price across observed days (`02_build_panels.py`, `price_avg`). Transaction weights are unavailable. Label the plotted line a guide with slope −0.39 because it uses the grid estimate on a plot of adjusted bins. The bootstrap interval captures sampling uncertainty under this specification. Carry the separate choice of a sensitivity range into U2, as discussed in `docs/DECISIONS.md` U1.6.

## Optional speed improvement

The calibration repeatedly groups the same rank observations while trying slopes. Compute the group indices once and reuse them for indexed sums. A local timing check on the aggregation step took roughly 3 seconds with repeated grouping and 0.035 seconds with indexed sums. That is a timing for one operation on one machine. Before changing the script, compare every grid value, selected slope, bootstrap draw and coverage count, then time the whole run. Keep the simpler version if total runtime barely changes.
