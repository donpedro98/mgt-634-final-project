# Check the presentation numbers

Use this guide with the ten-slide talk, references and three appendix slides. The slide numbers follow the [presentation PDF](../../slides/steam_discounts_presentation.pdf). The [PowerPoint](../../slides/steam_discounts_presentation.pptx) includes source notes. Match by topic if slides move. These checks use saved estimates. Refitting requires the underlying panels and the [pipeline instructions](../README.md). Steam price histories come from [IsThereAnyDeal](https://isthereanydeal.com/) under [academic permission](itad_approval_2026-11-20.md).

## Read the saved tables

Start in [results](../results/). Paths below are relative to that folder. Round only after calculating. A probability change of 0.01 is one percentage point (pp). For a log change `x`, the percentage change is `100 × (exp(x) − 1)`.

| Slide | What to check |
|---|---|
| 1. Coverage | In `itad/history_coverage.json`, subtract 25 empty histories from 3,673 mapped games to get 3,648 nonempty histories. Each model uses its own sample. For the cover estimates see 3, 5 and 6. |
| 2. Rank calibration | In `rank_units/results.json`, use `check_aggregation_grid.b_hat` (0.39) for the conversion. The separate linear fit has slope −0.43. Both use the review-count × price proxy, with 401 game-months across 47 games. See `rank_units/binned.csv` for the plot. |
| 3. Sales | In `itad/event_studies/revenue_rank_summary.csv`, select pooled, top100, publisher. Multiply `avg_wk0_1` by 100 for +19.0 pp across 7,267 events. In `rank_units_u2/units_event_study_summary.csv`, use publisher, `pooled_rank101_floor`, outcomes `lu_0.39` and `lu_0.95`. Convert the log changes to +75.6% and +93.6% across 7,244 events. See `rank_units_u2/coefs_units.csv` for weekly paths. Assigning rank 101 off chart is an assumption. |
| 4. Payoff | Compare `poisson/payoff_ppml.csv` (pre-registered all games) with `poisson_age6/payoff_ppml.csv` (six-month restriction added after seeing results, retaining unknown release dates). Select `c_ppml_all`, rows `R_lower` and `R_upper`. Relative to month −1 the bounds are −2.62 to −2.08 and −0.83 to +0.97 months respectively. Each price assumption has its own interval. To recover the month −1 value from each folder’s `coefs_payoff_ppml.csv`, sum exp(beta) − 1 over months 0–3. Compare `np_vs_predip` and the log-OLS rows in `itad/event_studies/payoff_pretrend_adjusted.csv`. |
| 5. Elasticity | In `itad/event_studies/alpha_by_tier.csv`, choose all_event_months, pooled, log (−3.65). In both Poisson folders, compare `elasticity_poisson_iv.csv`, log, D+0, `piv_all_months_coef`. In `rank_units_u2/units_iv_elasticity.csv`, compare publisher rows for both samples and both endpoint values of b. Dividing implied revenue by price contributes −1 mechanically to units elasticity. The span across b values measures sensitivity. |
| 6. Discount policy | See the two calculations below. |
| 7. Fatigue | In `saturation_v2/saturation_results.csv`, compare all_events and publisher_timed for `top100_lift_wk0_1`, plus the pre3_clean review row. For all events, `100 × 10 × b_prev_depth` gives −3.01 pp per ten points of prior depth. Script 15 uses ln(1 + days). Doubling 1 + days gives +5.28 pp. The chart columns compare weeks 0–1 with the prior four weeks. The review column subtracts mean log reviews over the preceding three months from log reviews in the sale month (step 15). Going from 30 to 60 days gives `100 × ln(61/31) × b_log_days_since_prev` = +5.16 pp. |
| 8. Rule change | In `itad/cooldown/did_summary.csv`, use sample all. Read counts by outcome. The top-100 row compares 46 with 687 games, versus 154 with 1,308 for the other displayed outcomes. Check `pretrend_wald_p` before interpreting effects. The chart uses `itad/cooldown/gap_shares_by_month.csv`. |
| 9. Robustness | Compare the original top-100 effect with `itad/event_studies_refwindow/rank_refwindow_summary.csv` (+18.1 pp) and `rule_timed/rule_timed_summary.csv` (+14.6 pp when timing was constrained). Check pre-trends. For the multiple roots, inspect the age-restricted all-month Poisson fit with the next-month instrument. For the sales check, keep nonblank `review_lift` in `sales_validation/comparison.csv` and `sales_validation/secondary/comparison.csv` separately. Count cases, distinct primary games and positive lifts. |
| 10. Recommendations | In `dynamic_discount/fatigue_depth_scale.csv`, compare pooled rows `as_shipped` and `review_clean_spec`. Read depth, sale length (L) and gap (G) together. In `dynamic_discount/bootstrap_draws.csv`, filter to pooled draws and count G = 30. The minimum binds in 167 of 1,000 draws. |
| 11. References | Check outside benchmarks on slide 2 against the cited publications. The saved estimates cover this project only. The full repository includes `reports/LITERATURE.md`. |
| 12. Prediction | In `prediction_v2/test_scores.csv`, select the validation winner, average. From `prediction_v2/test_predictions.csv`, subtract `pred_average` from `lift`. Mean absolute error is 0.181. Compute R² = 1 − Σ(error²) / Σ((lift − mean test lift)²) = 0.224761. In `prediction_v2/quintiles.csv`, compare quintiles 1 and 5 for `average`. For each group, apply `100 × (exp(mean) − 1)` to `mean_actual` and `mean_pred` after averaging log lift. This gives 12% and 109% actual lift and a 65% top-group forecast. Averaging individual percentage gains changes the result. |
| 13. Players | Check the game count in `panels_v2/build_report.json` and the `week1` effects in `event_study/summary.json` and `event_study_v2/match_level_slope/summary.json`. The outcome uses log(1 + players). |
| 14. Nested logit | In `nested_logit/n3/results.csv`, row `1_main`, compute α = b1 + b2 and λ = −b2 / b1 ≈ −0.027. Read the bootstrap interval from `lambda_lo` and `lambda_hi`. It includes zero and the nesting check fails. Treat this as a diagnostic. |

### Two different policy calculations on slide 6

- **Joint choice (A).** In `dynamic_discount/results.json`, pooled list elasticity is `−alpha × list_price` = −3.04. The optimum is 43% off for 14 days followed by 34 days off. Compute `100 × (optimum.R / observed_policy.R − 1)` for a 21.7% relative gain. The observed medians come from `dynamic_discount/moments.json`.
- **Depth only (B).** In `discount_opt/scenarios.csv`, select logit, fatigue off, seven sale days and 31 days off. For the plotted curves, use the same filters in `discount_opt/depth_paths.csv`. To reconstruct them, use each calibration’s elasticity and `rbar` in `discount_opt/results.json` with the equations in [step 30](../src/30_discount_depth_robustness.py). The optima are 44% with the shipped 2SLS elasticity and 33% with the Poisson elasticity. The 2SLS row gains 12.085 − 7.802 = 4.28 points on the no-sale revenue baseline.
- **Sensitivity.** In pooled `dynamic_discount/fatigue_depth_scale.csv`, the four cases from as_shipped through review_clean_spec give 43–58%. Zero prior-depth fatigue gives 67%. In `dynamic_discount/scenarios.csv`, removing all fatigue gives 66%, and using all-event fatigue gives 40%. For sampling uncertainty take the pooled depth percentiles 2.5 and 97.5 in `dynamic_discount/bootstrap_draws.csv` (39–50%).

## Rerun the rank and policy calculations

To run these estimates alongside the Poisson and depth-only models from prepared inputs, use the [one-command runner](REBUILD_ANALYSES.md). The individual commands below also cover simulations, panel preparation and charts.

Run `uv sync --locked` in `submission/`, then work in `submission/src/`. Use fresh output names on repeat runs. The two simulations need no private inputs.

```bash
uv run --locked python -I -X utf8 25b_rank_to_units_simcheck.py --out output/verify25sim
uv run --locked python -I -X utf8 29b_dynamic_discount_simcheck.py
```

For rank calibration, supply the game-month panel from step 02 and the long weekly chart from step 19 (through the week starting 10 November 2026). If you have the raw Mendeley application and price files plus Steam review histograms, `uv run --locked python -I -X utf8 25a_game_month_lean.py --raw ../data --out output/panels_lean` can build a smaller panel. Use that folder for both `--panels` arguments below.

Skip the next two commands if you already have the long chart. Step 10 contacts Steam to fill missing weeks. Skip it with a complete cache.

```bash
uv run --locked python -I -X utf8 10_download_topsellers.py --data ../data --skip-panel --through 2026-11-10
uv run --locked python -I -X utf8 19_build_topsellers_long.py --data ../data --panels output/panels_v2 --through 2026-11-10 --out output/itad
```

Fit the calibration and compare `headline.b` with 0.39.

```bash
uv run --locked python -I -X utf8 25_rank_to_units.py --panels output/panels_v2 --topsellers output/itad/topsellers_2019_2026.parquet --out output/verify25
uv run --locked python -I -X utf8 25c_rank_units_chart.py --in output/verify25
```

For policy A, step 29a needs the authorized `spells_itad.parquet` and `game_week_itad.parquet` under `output/itad/panels/`. Without these, skip 29a and use `--moments ../results/dynamic_discount/moments.json` in step 29. Both routes reuse saved coefficients from `../results`. To refit those too, rerun the upstream event studies and saturation regression and point both `--results` arguments at their common output tree.

```bash
uv run --locked python -I -X utf8 29a_discount_policy_moments.py --itad output/itad --results ../results --out output/verify29mom
uv run --locked python -I -X utf8 29_dynamic_discount.py --results ../results --moments output/verify29mom/moments.json --out output/verify29
uv run --locked python -I -X utf8 29c_dynamic_discount_chart.py --in output/verify29
```

## Rebuild a comparison deck

Use the deck, build scripts and results from the same revision of the full repository. From `submission/`, use Bash or Git Bash and a fresh destination under ignored `work/`.

```bash
uv sync --locked --group deck
MCK_SANS="Liberation Sans" uv run --locked --group deck python -I -X utf8 ../slides/build/deck_charts.py --results results --out work/check/charts
uv run --locked --group deck python -I -X utf8 ../slides/build/build_deck.py --results results --charts work/check/charts --out work/check/presentation.pptx
```

Compare the text, charts and speaker notes with the shared deck. Chart rendering can vary by platform. To isolate changes to slide content, rebuild with `--charts ../slides/build/charts` and a new output filename. Manual edits and PDF export are separate. Keep the comparison copy local. Run `uv sync --locked` to restore baseline dependencies.
