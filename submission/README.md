# Do Steam Discounts Pay Off? Code and data

MGT 634 Empirical Strategy with AI, Yale SOM, Fall 2026.
Team: Megan Ballew, Conor Flanigan, Danny Nguyen, Don-Pedro Ume, Jacob Weisman.

We ask whether discounts on Steam raise sales and revenue, and how they should be designed. Methods:

- stacked event studies (difference-in-differences) of publisher-timed discounts and Steam-wide sales;
- a four-month net-payoff calculation with bootstrap intervals;
- an IV (2SLS) price coefficient and elasticity;
- a natural experiment from Valve's March 2022 cool-down change;
- a discount-fatigue regression;
- a nested logit demand model, tried three ways.

## Choose the shortest route

- **Read the findings.** Start with the [headline table](#where-each-headline-number-comes-from) and the small files in `results/`. No download or API key is needed. For Model 8 and the rank calibration, see also `docs/PREDICTION_AND_RANK_CHECKS.md` if that companion guide is in your checkout.
- **Assemble the historical report from saved outputs.** Skip the download commands. Follow [Rebuild the report](#rebuild-the-report). The public snapshot alone is missing five inputs.
- **Rerun the analysis.** Use a separate working folder with an empty `src/output/`. Start at the first step whose inputs you have. For an exact comparison use the original authorized snapshots. Live Steam and IsThereAnyDeal responses can change even with fixed end dates.

Keep all raw inputs, temporary files and private outputs local. Tell Danny before making new IsThereAnyDeal requests. Price data come from the [IsThereAnyDeal API](https://isthereanydeal.com/) under [academic permission](docs/itad_approval_2026-11-20.md).

## What is in this folder

| Folder | Contents |
|---|---|
| `src/` | Every script, in pipeline order (numbered), plus four shell helpers (`*.sh`) that chain several steps. |
| `pyproject.toml`, `uv.lock`, `.python-version` | The Python environment (Python 3.11 and the exact package versions), managed with uv. |
| `results/` | A copy of the project's `output/` folder, limited to the small result files: coefficient tables (CSV), summaries (JSON) and figures (PNG). Every number in the slides and report is read from these files. |
| `docs/` | `DECISIONS.md` is the log of every judgment call (alternatives and reasons) and every run, with the checks on it. It is split by part, with `DECISIONS_ITAD.md` and `DECISIONS_NL.md` covering the ITAD expansion and the nested logit. `ITERATIONS.md` compares Iteration 1 (18 Nov) with Iteration 2 (20 Nov), and `itad_approval_2026-11-20.md` records the data permission. |
| `docs/process/` | The runbooks that Claude Code followed to build Iterations 1 and 2, with the checkpoints where the team decided, and the handoff files between sessions. These and the decision logs record how the results were first produced, so they describe that setup, not the uv workflow below. |

**Not included (too large or not ours to redistribute):**

- the raw downloads, about 7.3 GB;
- the game-level panels (`output/panels*/`, `output/itad/panels/`, `output/nested_logit/panel/`);
- the event-level file built from ITAD prices (`output/itad/cooldown/lift_events.csv`);
- the ITAD id map;
- parquet files in general.

Under our agreement with IsThereAnyDeal, the raw ITAD price data are not redistributed. The scripts below download everything again.

## Data sources and how to obtain them

| Source | What | How it is obtained |
|---|---|---|
| Mendeley Steam Games Dataset (doi:10.17632/ycy3sy3vj2.1, CC BY 4.0) | Daily prices and players for 1,507 games, Apr 2019 to Aug 2020; genres and tags | `01_download.py` (public download) |
| Steam review histograms | Monthly positive and negative reviews per game since launch | `01_download.py`, `22a_download_review_histograms.py` (free endpoint, 1 request/s) |
| Steam store `appdetails` | Genres, publishers, release dates | `01_download.py`, `nl_02_download_appdetails.py` |
| Steam weekly Top Sellers (`IStoreTopSellersService/GetWeeklyTopSellers`) | US top 100 by revenue, weekly, Jan 2019 to Nov 2026 | `10_download_topsellers.py --through YYYY-MM-DD` |
| Steam news (`ISteamNews/GetNewsForApp`) | Game update posts (confound check) | `12_download_news.py` |
| **IsThereAnyDeal API** (isthereanydeal.com) | Daily Steam prices for 3,673 games, Jan 2019 to Nov 2026 | `20_itad_lookup.py`, `21_itad_history.py`. **Requires your own ITAD API key** in `~/.itad_key` (mode 600). The network steps need the key. Offline analysis of saved panels does not. Stay within ITAD's published rate limits; we ran `--min-interval 3.2`. |

## Environment

- Python 3.11, managed with [uv](https://docs.astral.sh/uv/). From this folder, run `uv sync --locked` once. This installs Python 3.11 if needed and the exact versions in `uv.lock` (the ones the results were produced with). The main packages are pandas, numpy, pyarrow, statsmodels, linearmodels, scikit-learn, scipy, matplotlib and reportlab.
- For the reference log-OLS run, leave the optional `ppml` group out. Script 23 silently changes the payoff estimator when it can import `pyfixest`, and 23b stops in that environment. Check with `uv run --locked python -I -c "import importlib.util as u; print(u.find_spec('pyfixest'))"` and expect `None`. For Poisson work use a separate checkout, run `uv sync --locked --group ppml` there and include `--group ppml` on each `uv run`.
- `01_download.py` uses only the standard library.
- Scripts are run from `src/` and write into `src/output/...` (ignored by git).
- Give each rerun a fresh destination. Some scripts check only a completion file and may overwrite partial results after a failure. Check exit codes and logs before using any output.
- Raw downloads go to `data/` in this folder (also ignored by git), about 8 GB. To keep them elsewhere, set `DATA` to another folder.
- Some steps are memory-hungry. When the team first ran them, `23_itad_event_studies.py` was given 64 GB, `22_build_itad_panels.py`, `14_rule_timed_events.py` and `23d_rank_refwindow.py` 48 GB, and several others 32 GB (each script's usage note says how much). These were allocations, not measured peaks, so smaller machines may still work, but expect those steps to be slow or fail on a laptop.

## How to run it (pipeline order)

All commands run from `src/`, with `DATA=../data`. Use Git Bash on Windows for the `.sh` helpers. The exact commands behind the shipped results are logged in `docs/DECISIONS*.md`.

```bash
cd src
export DATA=../data
```

**Iteration 1: 2019–20, Mendeley prices**

```bash
sh 01_download.sh                                 # Mendeley + review histograms + appdetails (~75 min, resumable)
# For a fresh report build, save the first uncached player-file counts.
# If you already have the original panels/build_report.json, retain it and skip this first build.
sh 02_build_panels.sh output/panels
sh 02_build_panels.sh output/panels_v2            # game-day / game-month / spells panels
uv run python -I 03_event_study.py --panels output/panels_v2 --out output/event_study          # daily players event study
uv run python -I 04_demand.py --panels output/panels_v2 --out output/demand                    # IV logit / nested logit (fails validity rules)
uv run python -I 04b_demand_diagnostics.py --panels output/panels_v2 --out output/demand/diagnostics
uv run python -I 04c_alpha_event_study.py --panels output/panels_v2 --out output/demand/event_alpha  # alpha = 0.137
uv run python -I 05_optimal_discount.py --panels output/panels_v2 --alpha output/demand/event_alpha/headline.json --out output/optimal_v2
uv run python -I 06_predict_lift.py --panels output/panels_v2 --out output/prediction
sh event_study_robustness.sh                      # reference window and slope-matched controls (~1 h)
uv run python -I 10_download_topsellers.py --data "$DATA" --out output/topsellers
uv run python -I 12_download_news.py --data "$DATA"                                          # then 03_event_study_v2.py --exclude-news ...
```

**Iteration 2: 2019–2026, ITAD prices and weekly revenue rank**

```bash
uv run python -I 18_itad_preflight.py --data "$DATA"            # key check, API test, rate limits
uv run python -I 10_download_topsellers.py --data "$DATA" --skip-panel --through 2026-11-10
uv run python -I 19_build_topsellers_long.py --data "$DATA" --through 2026-11-10
uv run python -I 20_itad_lookup.py --data "$DATA"               # Steam appid -> ITAD id
uv run python -I 21_itad_history.py --data "$DATA" --min-interval 3.2   # price histories (~3.3 h, resumable)
uv run python -I 22_build_itad_panels.py --data "$DATA" --require-complete --end 2026-11-19   # panels + validation vs Mendeley
uv run python -I 22a_download_review_histograms.py --data "$DATA"            # reviews for the added games
uv run python -I 23_itad_event_studies.py --data "$DATA"        # weekly rank, payoff, alpha by tier (X6)
uv run python -I 23b_payoff_pretrend.py --data "$DATA"          # payoff against the pre-dip baseline
uv run python -I 23d_rank_refwindow.py                        # rank study, weeks -4..-2 reference
uv run python -I 24_cooldown_change.py --data "$DATA"           # 2022 cool-down natural experiment (X7)
uv run python -I 14_rule_timed_events.py                      # rule-timed vs freely timed discounts
uv run python -I nl_02_download_appdetails.py --data "$DATA"   # fetch added store records before the helper builds nests
sh nl_pipeline.sh                                             # nested logit: nl_02 -> nl_03 -> N1 -> N2 -> N3 -> N4 (~2-3 h)
uv run python -I nl_06_implications.py --out output/nested_logit/summary_v2
uv run python -I 15_saturation.py --out output/saturation_v2 --extra-specs   # discount fatigue (needs the nested logit panel)
uv run python -I check_report_inputs.py                     # then follow Rebuild the report below
```

**Checks before interpreting a rerun**

- The original short Top Sellers download ends in 2020. Extend the raw weekly cache and set the same cutoff on the long-panel builder, which otherwise takes the last file on disk. Expect 411 complete chart weeks ending with the week **starting** 10 November 2026. The chart starting 17 November was still incomplete at collection. Script 22 otherwise picks the day before the earliest fetch. The reference uses daily prices through 19 November and complete months through October. Check that the overlap validation selects `pacific_end`. See [the original decisions](docs/DECISIONS_ITAD.md) and the two metadata files in `results/itad/` named `topsellers_2019_2026_checks.json` and `build_report.json`.
- Run all three parts of script 23 together. A partial run such as `--parts B,C` can write tables and then fail because `compare()` reads columns from a skipped part. Treat that output as incomplete. A future fix should test A, B, C, B+C and all three on a small synthetic panel and compare the requested tables with the full run.
- The nested-logit helper builds store metadata from saved responses and sends its final tables to `summary/`. The extra command above runs the current implications code into the report’s expected `summary_v2/`. Keep saved and newly estimated tables separate. Check the rounded X6 constants in `nl_06_implications.py` against the current pooled estimates before interpreting a new run.

**After Class 22 (1 Dec 2026): Model 8 v2 and the sales check**

```bash
uv run python -I 06b_predict_lift_v2.py --audit --panels output/panels_v2 --out output/prediction_v2   # input-availability audit
uv run python -I 06b_predict_lift_v2.py --v2 --panels output/panels_v2 --out output/prediction_v2      # Model 8 v2 (test block scored once)
uv run python -I 26_sales_validation.py --raw "$DATA"            # developer-reported sales vs our review lift (needs output/sales_validation/cases.csv)
uv run python -I 26_sales_validation.py --raw "$DATA" --cases output/sales_validation/cases_secondary.csv --out output/sales_validation/secondary
```

The shipped case lists are in `results/sales_validation/cases.csv` and `cases_secondary.csv`; copy them to `output/sales_validation/` before rerunning. Plans and logs: `docs/process/PREDICTION_RUNBOOK.md`, `SALES_VALIDATION_RUNBOOK.md` and `docs/DECISIONS.md` (sections P and V).

`pilot_analysis.py` and `api_feasibility_check.py` are the pilot scripts from the proposal stage and are not part of the pipeline.

## Rebuild the report

This recreates a historical draft. The builder still prints the draft v7 label and team placeholder and reads the original prediction section. Check the title, appendix, figures and intended model versions before circulation. For the existing PDF see [full report v8](../reports/steam_discounts_full_report_v8.pdf).

### Check the inputs without opening any large panels

From `submission/src/`, run `uv run --locked python -I check_report_inputs.py --output ../results`. On the public snapshot it should exit with an error listing the five missing files below. From an authorized matching snapshot, stage those files alongside a copy of the **contents** of `results/` in a fresh `src/output/`. Keep the relative paths. Alternatively, use outputs from a complete pipeline run.

| Missing input under `output/` | Producer |
|---|---|
| `panels_v2/game_day.parquet`, `panels_v2/spells.parquet` | 02 panel build |
| `optimal_v2/optimal_by_game_month.parquet` | 05 optimization |
| `itad/id_map_coverage.json` | 20 lookup |
| `itad/panels/sale_windows_itad.csv` | 22 panel build |

Run `uv run --locked python -I check_report_inputs.py` against the staged tree. It checks file presence, nonempty files, the two player-file count keys and available cutoff metadata. Review warnings, including reuse of an existing sale calendar image. The earlier `panels/build_report.json` must come from a build that read the raw player files. A cached build can omit their counts. The check cannot establish that every figure and table came from the same run. The `--output` flag only changes what the checker inspects.

### Use a portable copy of the builder

Preserve the original. In a private working copy, duplicate `07_build_report_v2.py` as `07_build_report_v2_fix.py` in the same directory. Make these two substitutions in the duplicate.

| Original | Replacement |
|---|---|
| `return d.strftime("%-d %B %Y")` | `return f"{d.day} {d:%B %Y}"` |
| `os.path.join(ROOT, "DECISIONS.md")` | `os.path.join(ROOT, "..", "docs", "DECISIONS.md")` |

The first change avoids a Windows date-format error. The second finds the decisions appendix under `submission/docs/`. Run `uv run --locked python -I -X utf8 07_build_report_v2_fix.py`. Inspect the new PDF under `src/report/`. The two edits worked on Windows with the saved inputs. No estimate or sample rule changes.

For an offline check of the input checker itself, run `uv run --locked python -I test_report_inputs.py`. Its temporary synthetic inputs exercise missing files, obsolete output paths, cached counts, optional prediction figures and date mismatches. A useful next test would run a small report fixture on Windows and Linux and check that both appendices appear.

## Where each headline number comes from

| Result | File in `results/` |
|---|---|
| Top-100 chance +19.0 pp (publisher), +12.4 pp (platform) | `itad/event_studies/revenue_rank_summary.csv`, `coefs_rank_*.csv` |
| Rule-timed discounts +14.6 pp | `rule_timed/rule_timed_summary.csv` |
| Net payoff +0.76 / −1.12 (pre-dip), +1.45 / −0.70 (month −1) | `itad/event_studies/payoff_pretrend_adjusted.csv` |
| α = 0.152, elasticity −3.65, by tier | `itad/event_studies/alpha_by_tier.csv` |
| Cool-down gaps 42 → 28 → 30 days; DiD | `itad/cooldown/gap_hist_by_halfyear.csv`, `did_summary.csv` |
| Fatigue: −3.0 pp per 10 pts previous depth | `saturation_v2/saturation_results.csv` |
| Nested logit λ = −0.03 [−0.10, 0.04] | `nested_logit/n3/results.csv`; N1/N2 in `nested_logit/n1/`, `n2/`; counterfactuals in `nested_logit/summary_v2/` |
| Iteration 1: players +58.7% / +22.9% | `event_study/summary.json`; robustness in `event_study_v2/` |
| ITAD vs Mendeley agreement 98.9% | `itad/validation/validation.json` |
| Model 8 v2 (Summer 2020 test): average of models MAE 0.181 vs 0.260 for the training mean; R² 0.23; actual lift by predicted quintile 12% → 109% | `prediction_v2/test_scores.csv`, `quintiles.csv`, `summary.json` |
| Sales check: reviews rose in all 7 developer-reported cases; too few cases for inference | `sales_validation/comparison.csv`, `secondary/comparison.csv`, `summary.json` |

`nested_logit/summary/` and `itad/event_studies/depth_counterfactuals.csv` are kept but superseded. A first version priced the whole month at the sale price; use `nested_logit/summary_v2/` (see `docs/DECISIONS.md`, S5.0).

## How we used AI

Claude Code ran the pipeline from written runbooks (`docs/process/`):

- downloading, building panels, estimating and drafting;
- under fixed rules: never overwrite an output, every number from `output/`, one-request-per-second scraping;
- with team checkpoints (A–J) at which we made the judgment calls logged in `docs/DECISIONS.md`.

Iteration 1 (18 Nov 2026) is frozen with checksums, and Iteration 2 adds to it without editing it.

## Credits

- Prices 2019–2026: IsThereAnyDeal (isthereanydeal.com), used with permission for this academic project.
- Prices and players 2019–20: Mendeley Steam Games Dataset (CC BY 4.0).
- Top sellers, reviews, news and store data: Steam Web API.

### Small checks worth automating

The existing GitHub workflow checks the PR description. Its success cannot tell us whether a model runs. A separate Windows and Linux job could exercise the synthetic input tests, date formatting, fold labels and partial runs without private files. Keep the current human review. Test a newly opened PR, a completed checklist and a later push that resets reviewer boxes. The local checklist dry run passed those transitions. The historical chart style export and the documented board workflow also passed the review. The previous redaction is present in the current files. Keep historic personal details out of new exhibits.

For the monthly event studies, assert one row per game and month before filling the arrays. The reviewed input had unique keys, but inserting a conflicting duplicate and reversing the rows changed which value survived. Also verify histogram coverage before treating an absent month as zero. Stop and report affected counts if either check fails.
