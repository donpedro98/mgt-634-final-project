# Steam discounts project: Model 8 (prediction) redone the Class 22 way

**MGT 634 Final Project: "Do Steam Discounts Pay Off?"**
Written 1 Dec 2026 (after Class 22, "Prediction & ML"). Deadline: all materials before class on **Thu 10 Dec 2026**.
Targets: **CHECKPOINT K by Thu 3 Dec**, **CHECKPOINT L by Sat 5 Dec**.

**What this file does.** Model 8 (`06_predict_lift.py`, slide 13: "Can a publisher predict a discount's lift? Mostly no", out-of-sample R² 0.11) was built before Class 22. Against that class's rules it has five gaps:

1. **Settings not chosen on time-ordered validation.** `LassoCV` uses 5-fold CV that ignores time; the boosting settings were fixed in advance and never tuned.
2. **No "dumb" baseline that uses history.** There is no equivalent of the class's four-week average, such as the game's own previous lift.
3. **No input-availability (leakage) table.** It is not documented which inputs are known before a discount starts. The Mendeley tags may be a snapshot taken after the event.
4. **Bias is not reported.** Re-scoring the saved test predictions (1 Dec) gives mean signed error (actual − forecast) of +0.14 for boosting and +0.11 for LASSO, against +0.01 for the training mean. The ML models under-forecast the Summer 2020 sale.
5. **Importance is read causally, and the low R² hides the ranking.** The slide says smaller, younger, better-reviewed games "gain more". In Class 22 terms that is an association, not an effect. Also, boosting cuts the training-mean MAE by 20% (0.260 → 0.207), and actual lift by predicted quintile runs **13% → 23% → 37% → 57% → 101%**. The model ranks discounts well even though it can't predict their size.

This runbook fixes 1–5 on the 2019–20 players data (**Model 8 v2**). It then adds a 2019–2026 version on the **weekly top-100 (revenue-ranked) lift** (**Model 8b**). That is Kevin's preferred sales measure, and it can be tested across Valve's March 2022 cool-down change, which is Class 22's "changed conditions" exercise on our own natural experiment.

Course references (read-only): `../../Class 22 - Prediction & ML/Class22_Prediction_ML_ELI5.pdf` (the method), `sofa_benchmark.py` in the same folder (a worked forward-validation example in sklearn).

---

## 0. How to use this file

From a Claude Code session opened in the project folder on the cluster:

> Read `PREDICTION_RUNBOOK.md` and execute it from the first step not marked done in `PREDICTION_HANDOFF.md` (or from P0 if that file does not exist). Stop at every CHECKPOINT.

**One session only.**
- At the start, run `squeue -u $USER`. If any `claude-*` job other than your own is running, **stop and report**.

**Handoff file.**
- Create `PREDICTION_HANDOFF.md` in P0. Refresh it about every 20 minutes and at every step end with:
  - steps done;
  - jobs queued (IDs);
  - the next action;
  - open questions for Danny.
- Sessions end at the 4-hour Slurm limit. The next session starts from this file.

---

## 1. Ground rules

All rules from `NEXT_STEPS_RUNBOOK.md` §2 still hold:
- never delete, move or edit an Iteration 1 file;
- `DECISIONS.md` is append-only;
- every number comes from `output/`;
- never overwrite an existing output;
- grep every job log for `Traceback`, because `run_py.sbatch` exits 0 even when Python crashes;
- never install packages. The venv has scikit-learn 1.9.1, pandas 3.1.1 and numpy 2.4.6, which is enough.

Added for this runbook:

- **R1. New names only.**
  - Scripts: `06b_predict_lift_v2.py` (a copy of `06_predict_lift.py`) and `25_predict_top100.py`.
  - Outputs: `output/prediction_v2/` and `output/prediction_top100/`.
  - `06_predict_lift.py` and `output/prediction/` stay untouched.
- **R2. Pre-register, then run.** In P0, before any model is fitted, append the full specification (§3) to `DECISIONS.md` under `## Prediction (Class 22), from 1 Dec 2026`. Any change made after seeing results is a new dated entry marked **"added after results"**, like the I8 clean-baseline spec.
- **R3. Choose on validation, score the test once.**
  - Pick model family, penalty, depth, leaf size, tree count and feature set by **mean validation MAE over the forward folds**. Never use training error or test error to choose.
  - Then refit on all development events and score the test block once. Log the time of that first test scoring.
  - Anything fitted after that is exploration and is labelled so.
- **R4. Honest test status.**
  - The Summer 2020 test window was scored for v1 on 18 Nov, and v1's test bias was seen on 1 Dec, before this design was written. Say so in `DECISIONS.md` and in the v2 summary.
  - **Model 8b's test years (2022–2026) have never been used for prediction**, so they are a clean holdout. Keep them that way until P5's single scoring.
- **R5. Time order everywhere.**
  - **Embargo:** an event's outcome uses days 0–6 (Model 8 v2) or weeks 0–1 (Model 8b). A training event must have its whole outcome window before the validation or test block starts: start ≤ block start − 7 days (v2) or − 14 days (8b).
  - **Scaling and imputation:** scalers and median fills are fit on the training rows of each fold only, inside a `Pipeline`.
  - **History features:** a "previous lift" may be used only if that earlier event's outcome window had ended before the current event started.
- **R6. Predictive, not causal.** Every table and figure that shows coefficients or importances carries the line: "association used for forecasting; not the effect of changing this input (Models 1–4 answer that)." Permutation importance is computed on validation folds. If it is computed on the test block, label it so.
- **R7. Grid-edge rule.** If a chosen setting sits at the edge of its grid (for example the largest tree count), widen the grid **once** in that direction on validation, and log it.
- **R8. Figures.** Cluster figures are for checking only. The slide figure is rebuilt locally (Danny's session, `docs/eli5_and_slides_source/make_figs.py`, Upshot style). So write every number a figure needs to a small CSV.

---

## 2. Steps

| Step | What | Output | Stop? |
|---|---|---|---|
| P0 | Preflight; handoff file; pre-registration | `PREDICTION_HANDOFF.md`, `DECISIONS.md` | no |
| P1 | `06b_predict_lift_v2.py`: defaults reproduce v1 exactly | `output/_repro_check/06b/` | no |
| P2 | Input-availability (leakage) audit | `output/prediction_v2/feature_availability.csv` | no |
| P3 | Model 8 v2: forward validation, baselines, forest, average; test once | `output/prediction_v2/` | no |
| P4 | Bias, ranking and importance read-outs for v2 | `output/prediction_v2/` | **CHECKPOINT K** |
| P5 | Model 8b: top-100 lift 2019–2026; frozen vs retrained across the 2022 change | `output/prediction_top100/` | **CHECKPOINT L** |
| P6 | Slide/README numbers; `ITERATIONS.md` entry | `output/prediction_v2/slide_numbers.json`, `output/prediction_top100/slide_numbers.json` | no |

Out of scope: report rebuilds (the report is optional; rebuild only if the team asks at L), and slide/README edits (done locally after L).

---

## 3. The pre-registered specification (copy into `DECISIONS.md` in P0)

### 3.1 Model 8 v2: first-week player lift, 2019–20

**Events, outcome and test window**
- Events and outcome: exactly as `06_predict_lift.py`'s `build()`. Outcome = log first-week player lift vs undiscounted games on the same days.
- Test: events starting 2020-06-25 to 2020-07-08 (the Summer 2020 sale), as in v1.
- Development: events starting ≤ 2020-06-18, as in v1.

**Forward folds** inside development (embargo 7 days):

| Fold | Train: event start ≤ | Validate: event start in |
|---|---|---|
| F1 | 2019-11-24 | 2019-12-01 .. 2020-01-31 (holds the Winter 2019 sale) |
| F2 | 2020-01-25 | 2020-02-01 .. 2020-03-31 |
| F3 | 2020-03-25 | 2020-04-01 .. 2020-06-18 |

- Log the events per fold. If F1's training set has fewer than 2,000 events, log it and keep going.
- Selection criterion: mean of the three folds' validation MAE.

**Feature sets** (each model is tried with both; the set is chosen on validation like any other setting):
- **A, the v1 inputs:** depth, list price, pre-period players, age, previous-month review score, sale overlap, sale start, both nest dummies, top-30 tags.
- **B = A + game history**, using earlier events only (R5):
  - number of the game's earlier clean events;
  - the previous event's lift;
  - the mean lift over earlier events;
  - days since the previous event;
  - the previous event's depth.
  - Missing history: training-fold median plus a "no history" dummy.

**Forecasts to compare**

| Name | What | Settings searched (validation) |
|---|---|---|
| `train_mean` | mean training lift | none |
| `last_lift` | game's previous event lift; training mean if none | none (the dumb baseline) |
| `cell_mean` | mean training lift by depth bin (1–24, 25–49, 50–74, 75+) × starts-in-sale | none |
| `ols` | OLS on the feature set | none |
| `ridge` | `Ridge(alpha)` | alpha in logspace(−2, 4, 25) |
| `lasso` | `Lasso(alpha)` | alpha in logspace(−4, 0, 25) |
| `forest` | `RandomForestRegressor(n_estimators=300, random_state=634, n_jobs=4)` | min_samples_leaf {5, 20, 50}; max_features {0.33, 1.0} |
| `boosting` | `HistGradientBoostingRegressor(random_state=634, early_stopping=False)` | learning_rate {0.03, 0.1}; max_depth {2, 3, 4}; min_samples_leaf {20, 50}; max_iter {50, 100, 200, 400, 800}. Also v1's exact setting (max_iter 400, lr 0.05, max_leaf_nodes 15, min_samples_leaf 40, l2 1.0) as one extra grid point |
| `average` | equal-weight mean of the chosen `lasso`, `forest` and `boosting` | none (weights are not tuned) |

The linear models use `Pipeline(SimpleImputer(median) → StandardScaler → model)`; the tree models use `SimpleImputer(median)` only.

**Choosing the winner:** the model with the lowest mean validation MAE. Ties within 0.002 go to the simpler model, in the order `cell_mean` < `ols` < `lasso`/`ridge` < `average` < `forest`/`boosting`.

**Test read-out (all forecasts, not only the winner)**
- Error metrics: MAE, RMSE, R², and bias = mean(actual − forecast).
- Ranking metrics: actual mean lift by predicted quintile, Spearman ρ, and actual mean lift in the top vs bottom half of predicted lift.
- Show the outcome in log points; also convert the quintile means to % with 100·(e^x − 1).

### 3.2 Model 8b: weekly top-100 lift, 2019–2026

**Events and outcome**
- From `15_saturation.py`'s weekly outcome: clean ITAD spells starting ≥ 2019-07-01 in the top-seller universe (games in the top 100 at least 4 times).
- Outcome = mean top-100 indicator in event weeks 0–1 minus weeks −4..−1.
- Import its event-building functions; do not run its `main` or write into `output/saturation*`.
- Drop events whose week 1 ends after the last top-sellers week (≤ 2026-11-10).

**Features** (each must pass the P2-style audit):
- depth;
- platform-sale overlap;
- list price;
- pre-period top-100 share (weeks −4..−1);
- previous spell's depth;
- log days since the previous spell;
- spells in the past 180 days;
- game age at the event (release date);
- genre nest;
- reviews in the previous month (from `output/nested_logit/panel/demand_month.parquet`, month m−1 only);
- calendar month (sin/cos);
- feature set B's history variables, built from earlier events' top-100 lifts.

If a column is unavailable, log it and drop it.

**Tuning folds** (embargo 14 days):
- F1: train ≤ 2020-12-17 → validate 2021-01-01..06-30.
- F2: train ≤ 2021-06-16 → validate 2021-07-01..12-31.
- Same model list, grids and selection rule as §3.1.

**Frozen test (the changed-conditions exercise)**
- Refit the chosen settings on events ≤ 2021-12-17. Freeze the model.
- Score 2022-01-01..2023-12-31 by calendar quarter: MAE and bias per quarter, for every forecast.
- Mark 28 Mar 2022 (cool-down 42 → 28 days) and about 1 Mar 2023 (→ 30 days).
- Question: do error and bias change after the rule change, and does `last_lift` overtake the ML models (as the four-week average did in class)?

**Rolling retrain (monitoring)**
- For each year Y = 2022..2026: refit the same chosen settings on events ≤ (Y−1)-12-17 and score calendar year Y (2026 up to the data end).
- Report MAE, bias and the ranking metrics per year, next to the frozen model's numbers for 2022–23.

**Universe check (robustness)**
- The universe uses top-100 appearances over the whole period, which is a mild look-ahead.
- Re-run the frozen test with the universe defined from appearances **before 2022-01-01 only**, and report it beside the main numbers.

---

## 4. Step P0: preflight

1. **Single-session check** (§0).
2. **Integrity check:** `sha256sum -c iterations/iter1_live_files.sha256 --quiet`. Only `DECISIONS.md` may fail.
3. **Read:**
   - `NEXT_STEPS_HANDOFF.md`;
   - the last 60 lines of `DECISIONS.md`;
   - `ITERATIONS.md`;
   - `06_predict_lift.py`;
   - `15_saturation.py` (event and weekly-outcome functions);
   - `output/prediction/summary.json`;
   - this file.
4. **Confirm the project is as on 20 Nov:** no files in `output/` or `logs/` newer than `report/final_report_v8.pdf`. Report anything newer; do not delete it.
5. Create `PREDICTION_HANDOFF.md`.
6. **Pre-register:** append §3 (and R4's honest-test note) to `DECISIONS.md`.

---

## 5. Step P1: the copy reproduces v1

- Copy `06_predict_lift.py` → `06b_predict_lift_v2.py`. Add new behaviour only behind flags (`--v2`, `--out`).
- With defaults, write to `output/_repro_check/06b/`. `summary.json` and `test_predictions.csv` must equal `output/prediction/`'s byte for byte (`cmp`).
- If they differ only in the last float digits (library drift), log the largest difference and continue. If anything else differs, stop and report.

---

## 6. Step P2: input-availability audit

Write `output/prediction_v2/feature_availability.csv`, with one row per input of v1 and of feature set B, and these columns:
- `feature`, `meaning`, `source_file`;
- `known_when`: `before_event`, `after_event`, `static_snapshot` or `identifier`;
- `evidence`;
- `verdict`: `use`, `drop` or `use_with_caveat`.

Check at least:
- **Tags and `nest_tag`** (Mendeley `applicationTags.csv`).
  - Find when the snapshot was taken (dataset documentation in `steam_data/`, the Mendeley record, file dates).
  - If it is after the events, it is `static_snapshot`. Keep tags, but the v2 grid adds feature set **A without tags**, so validation shows whether they matter.
- **`cum_score_prev`**: confirm it uses months before the event month only.
- **`pre_level`**: days −7..−1 only.
- **`starts_in_sale` / `overlaps_sale`**: Valve announces sale dates in advance, so `before_event`. The spell's own end date, length and post-period are `after_event` and must not be inputs.
- **The top-30 tag list**: it is chosen on all games, but without outcomes, so it is not leakage. Log it.

**Leakage tripwire** (as in class: a suspiciously good score is a reason to audit):
- Fit OLS once with one deliberately leaked input, the event's own post-period mean players. Record its validation MAE next to the honest OLS.
- That number is only a warning sign for the write-up; it is never a candidate model.

---

## 7. Steps P3–P4: Model 8 v2

**P3 (run)**
- `sbatch --job-name=p3_pred --mem=16G run_py.sbatch 06b_predict_lift_v2.py --v2 --panels output/panels_v2 --out output/prediction_v2`
- Then grep the log for `Traceback`.

**Outputs**
- `validation_scores.csv`: every model × setting × feature set × fold, with MAE, RMSE and bias.
- `chosen_settings.json`.
- `test_scores.csv`: all forecasts from §3.1.
- `test_predictions.csv`.
- `quintiles.csv`: predicted quintile, n, mean predicted, mean actual, % versions.
- `summary.json`, holding the test-scoring timestamp and R4's note.

**P4 (read-outs, same script or `06c_...`)**
1. **Bias:**
   - bias per validation fold and on the test block, for every forecast;
   - test vs development means of the main inputs (depth, starts-in-sale share, pre-period players, age), to explain the Summer 2020 under-forecast;
   - the mean lift of sale-start events in each earlier platform sale vs Summer 2020.
2. **Ranking:** quintile table and Spearman ρ for the winner, `average` and `last_lift`, plus a "top half vs bottom half of predicted lift" line.
3. **Importance:**
   - permutation importance (MAE scoring) for the winner on F3's validation block;
   - LASSO non-zero count with R6's caveat. A zero coefficient is not proof of no effect.
4. **One check-only figure:** scoreboard (validation vs test MAE per forecast) and quintile bars. Write the CSV behind it (R8).

**CHECKPOINT K.** Report to Danny:
- validation vs test MAE for every forecast, and whether validation picked the test-best;
- the winner's improvement over `train_mean` and over `last_lift`;
- bias and its likely source;
- the quintile spread;
- the leakage tripwire number;
- the tag-snapshot verdict.

The team decides:
- the slide 13 headline (proposed: "We can't predict a discount's size, but we can rank which discounts will work");
- which forecasts appear in its table (proposed: `train_mean`, `last_lift`, `lasso`, winner, `average`).

---

## 8. Step P5: Model 8b (top-100 lift, 2019–2026)

- `sbatch --job-name=p5_top100 --mem=32G --time=02:00:00 run_py.sbatch 25_predict_top100.py --out output/prediction_top100`
- Then grep for `Traceback`.

**Outputs**
- `events_summary.json` (events per year and per fold);
- `feature_availability.csv`;
- `validation_scores.csv`, `chosen_settings.json`;
- `frozen_by_quarter.csv` (2022–23, every forecast; MAE, bias, n);
- `rolling_by_year.csv`;
- `universe_check.csv`;
- `quintiles_frozen.csv`;
- `summary.json`;
- one check-only figure: MAE and bias by quarter, with the 2022 and 2023 rule-change dates marked. Write its CSV.

**Scoring discipline:** frozen-test and rolling scores are computed once. Log the timestamp.

**CHECKPOINT L.** Report:
- the frozen model's MAE and bias before vs after 28 Mar 2022;
- whether `last_lift` or `train_mean` overtakes the ML models after the change;
- how much yearly retraining recovers;
- the ranking metrics on the 2022–26 holdout;
- the universe-check difference.

The team decides whether Model 8b:
- (a) shares slide 13 with v2, as a second panel: "and it holds on 2022–26 / breaks after Valve's rule change";
- (b) is a line on the Credibility slide;
- (c) goes to the README only.

The deck stays at 15 slides.

---

## 9. Step P6: hand-off numbers

1. **`slide_numbers.json`** in each output folder: every number the slide, README and ELI5 PDF will quote, each with its source file. Danny's local session builds the slide figure and text from these (R8).
2. **`ITERATIONS.md`:**
   - tracker rows `P-v2 Model 8 v2` and `P-8b Model 8b`;
   - a dated entry in the usual format (what changed / output / compared with Iteration 1), with v1 → v2 numbers side by side (R² 0.11 / MAE 0.207 → the v2 values; bias; quintile spread).
3. **`DECISIONS.md`:** CHECKPOINT K and L decisions as dated entries (provisional; teammates may change them).
4. **Final `PREDICTION_HANDOFF.md`**, with the files to add to `Submission/Steam Discounts - Code and Data/`:
   - code: `06b_predict_lift_v2.py`, `25_predict_top100.py`;
   - results: `output/prediction_v2/`, `output/prediction_top100/` (no panels or raw data, per the ITAD terms).
