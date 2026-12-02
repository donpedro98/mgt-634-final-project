# Recreate "Do Steam Discounts Pay Off?" on the SOM cluster

## Part A. For the human (read this first, 2 minutes)

This file lets your own AI coding assistant (Claude Code or similar) rebuild the whole study on the Yale SOM cluster, from the raw downloads to the final regression tables, and check every number against the team's results.

**What you need**

1. A SOM cluster account with access to the `mbacourse` Slurm partition. Jobs there have a 4-hour limit.
2. About 8 GB of free space in a scratch folder. The scripts expect `/gpfs/scratch60/$USER/steam_data`.
3. **For the 2019–2026 part only:** your own IsThereAnyDeal (ITAD) API key.
   - Create it from your account on isthereanydeal.com.
   - Save it on the cluster in `~/.itad_key`, with nothing else in the file, and run `chmod 600 ~/.itad_key`.
   - ITAD approved academic use for this project (`submission/docs/itad_approval_2026-11-20.md`). Tell Danny before you pull, and never share the raw ITAD data outside the team.
4. A coding agent you can run on the cluster. Danny used Claude Code.

**How to start**

1. Clone the team repository into your home folder on the cluster (it is private, so you need write or read access first):
   - `git clone https://github.com/donpedro98/mgt-634-final-project.git ~/steam_recreate`
   - If the cluster cannot reach GitHub, clone it on your laptop and copy the folder over with `scp -r`.
2. Start your agent inside `~/steam_recreate/`.
3. Give it this prompt:

   > Read `RECREATE_WITH_LLM.md` and follow Part B. Start with Mode 1 (verify), then ask me before starting Mode 2 (full rerun). Stop at every STOP point and report what you found.

**Two modes**

- **Mode 1: Verify (about 30 minutes, no downloads, no Slurm jobs).** The agent recomputes the headline numbers from the shipped result files and explains each model. Do this first to learn the study.
- **Mode 2: Full rerun (about 8–10 hours of Slurm jobs, mostly rate-limited downloads, so plan on 1–2 days and several agent sessions).** The agent downloads the data, rebuilds the panels, re-estimates all eight models and compares them with the team's numbers. The ITAD part can be skipped if you don't have a key; you then reproduce Iteration 1 (2019–20) only.

---

## Part B. Instructions for the AI assistant

You are recreating an empirical economics study (MGT 634, Yale SOM, Fall 2026) on a Slurm cluster. The team's code, logs and results are in this folder. Your job:

- **Mode 1:** verify the shipped results.
- **Mode 2** (only after the user says go): rerun the pipeline from raw data and show that the estimates match the reference numbers in Part C.

### B0. Ground rules (follow all of them)

1. **Work only inside this unzipped folder and your own scratch folder** (`/gpfs/scratch60/$USER/steam_data`). Do not read or write other users' folders.
2. **Never overwrite or delete outputs.** Every script refuses to overwrite an existing output folder; if you must rerun, give it a new `--out` (e.g. `..._rerun2`). Move, don't delete.
3. **The shipped results are the reference, not your output.**
   - Copy `submission/results/` to `reference/` once and never modify it.
   - Your runs write to `work/output/` (the scripts' default `output/` folder, relative to `work/`).
4. **Every number you report must be read from a file**, citing the path. Never type a number from memory.
5. **Be polite to the APIs.**
   - Steam: the scripts' defaults, about 1 request per second (1.5 s for `appdetails`).
   - ITAD: `--min-interval 3.2`, never faster.
   - All downloaders are resumable; if a job times out, resubmit the same command.
6. **The ITAD key.**
   - It lives only in `~/.itad_key` (mode 600). Never print it, log it, copy it or put it in a command line.
   - If it is missing, skip the ITAD steps and tell the user. Every ITAD script stops by itself if the key is missing.
7. **Raw data stay on the cluster.** Do not upload ITAD prices or panels anywhere.
8. **Slurm jobs.**
   - Partition `mbacourse`, 4-hour limit. The `.sbatch` files already set the partition.
   - Run `mkdir -p logs` in `work/` before the first job; the logs go to `logs/%x_%j.log`.
   - Wait for jobs with `squeue -u $USER` and the logs. Do not poll faster than every few minutes.
9. **`run_py.sbatch` exits 0 even when Python crashes.** After every job, check its log: `grep -n Traceback logs/<job>.log`.
10. **Installing packages.** Install only into your own venv (`~/venvs/steam_recreate`). Never install system-wide.
11. **Keep a log and a handoff file.**
    - Append to `work/RECREATE_LOG.md` after every step: date and time, command, job id, the checks you ran, and how the result compares with Part C.
    - Keep `work/RECREATE_HANDOFF.md` current (done steps, running jobs, next step) so a new session can resume after the 4-hour limit.
12. **STOP points.** At each **STOP**, summarise for the user what ran, what matched, what didn't, and wait for their go-ahead.
13. **When something doesn't match:**
    - First check the inputs: the download dates (Part C.3), the sample sizes, and the folder names.
    - Report the gap and its likely cause. Do not edit the estimation code to force a match.
    - If you must change code, copy the script to a new name (`<name>_fix.py`), log the reason, and keep the original.

### B1. Orientation (both modes)

Read these first, in this order:

- `README.md` (top level): what the study finds.
- `reports/steam_discounts_models_explained.pdf`: the eight models, equations and tables. If you cannot read PDFs, use `submission/docs/DECISIONS.md`.
- `submission/README.md`: code layout and data sources.
- `submission/docs/DECISIONS.md` (with `DECISIONS_ITAD.md`, `DECISIONS_NL.md`): every judgment call and run. Skim the headings and read a section when a step refers to it.
- `submission/docs/process/*.md`: the runbooks the original sessions followed. These are background only; follow this file, not them.

The eight models (the scripts are in `submission/src/`):

| # | Question | Method | Script(s) | Reference output |
|---|---|---|---|---|
| 1 | Do discounts sell? | Stacked event study (DiD), weekly top-100 | `23_itad_event_studies.py` (part A); Iteration 1: `03_event_study.py` | `itad/event_studies/revenue_rank_summary.csv` |
| 2 | Do they pay off? | Monthly event study, NP = Σ(e^β−1), bootstrap | `23_itad_event_studies.py` (part B), `23b_payoff_pretrend.py` | `itad/event_studies/payoff_pretrend_adjusted.csv` |
| 3 | Price response | 2SLS: discount start instruments price | `23_itad_event_studies.py` (part C); Iteration 1: `04c_alpha_event_study.py` | `itad/event_studies/alpha_by_tier.csv` |
| 4 | Optimal discount | Logit revenue maximization, counterfactuals | `05_optimal_discount.py`, `nl_06_implications.py` | `optimal_v2/`, `nested_logit/summary_v2/counterfactuals.csv` |
| 5 | Valve's 2022 rule change | DiD, constrained × post | `24_cooldown_change.py` | `itad/cooldown/did_summary.csv` |
| 6 | Discount fatigue | FE regression | `15_saturation.py --extra-specs` | `saturation_v2/saturation_results.csv` |
| 7 | Business stealing | Berry nested logit (N1–N3) | `nl_pipeline.sbatch` (`nl_01`…`nl_06`) | `nested_logit/n1/`, `n2/`, `n3/results.csv` |
| 8 | Predict the lift | LASSO vs gradient boosting | `06_predict_lift.py` | `prediction/summary.json` |

Robustness: `14_rule_timed_events.py` (rule-timed discounts), `23d_rank_refwindow.py` (reference window), `03_event_study_v2.py` via `s4_i7b.sbatch` (slope-matched controls), `12_download_news.py` with `03_event_study_v2.py --exclude-news` (game updates).

### B2. Mode 1: verify the shipped results (no jobs)

1. Set up a small environment:
   ```bash
   module load python/3.11.11-wepq
   python -m venv ~/venvs/steam_recreate
   source ~/venvs/steam_recreate/bin/activate
   pip install pandas numpy pyarrow
   ```
2. Copy the reference once: `cp -r submission/results reference`.
3. Write `verify/verify_reference.py`, which reads only `reference/`. Use it to recompute and print, with file paths:
   - **Model 1.** Publisher and platform `avg_wk0_1`, `se_wk0_1`, `pretrend_p` (`spec == pooled`, `outcome == top100`).
   - **Model 2.** NP = Σ_{k=0..3}(exp(β_k) − 1) from `itad/event_studies/coefs_payoff.csv` (`spec == pooled`, outcomes `R_upper` and `R_lower`). It must equal `net_payoff` in `payoff_summary.csv` (+1.450, −0.701). Then compute the pre-dip version by subtracting the mean of β_{−3} and β_{−2} from each β_k; it must equal `payoff_pretrend_adjusted.csv` (+0.758, −1.120).
   - **Model 3.** α, ε and the first-stage F from `alpha_by_tier.csv` (`variant == all_event_months`). Also show that 1/α ≈ $6.59 is the logit optimum price.
   - **Model 5.** The `did_summary.csv` rows for `sample == all`.
   - **Model 6.** The `saturation_v2` rows `all_events` / `top100_lift_wk0_1` and the `pre3_clean` row.
   - **Model 7.** From `nested_logit/n3/results.csv`, row `1_main`: λ = −b2/b1 and α = b1 + b2. They must match the `lambda` and `alpha` columns (−0.0267, 0.0492). Also count valid specs in `nested_logit/summary_v2/all_specs_validity.csv` by step.
   - **Model 8.** `models.*.r2_oos` from `prediction/summary.json`.
4. Compare everything with Part C and write `verify/VERIFY_REPORT.md`: a table of reference value, recomputed value and match (yes/no), plus a plain-language paragraph per model.
5. **STOP.** Show the user `VERIFY_REPORT.md` and ask whether to start Mode 2, and whether they have an ITAD key (`test -s ~/.itad_key && echo present`; never `cat` it).

### B3. Mode 2: full rerun

#### Step 0: setup

```bash
cd "<this folder>"
mkdir -p work && cp submission/src/* work/ && cd work && mkdir -p logs output
module load python/3.11.11-wepq
python -m venv ~/venvs/steam_recreate        # if not created in Mode 1
source ~/venvs/steam_recreate/bin/activate
pip install -r requirements_itad.txt         # pinned versions used by the team (Python 3.11)
python -c "import pandas, linearmodels, statsmodels, sklearn, pyarrow, matplotlib, reportlab; print('ok')"
```

**Edit the venv path in the job scripts.** The `.sbatch` files activate `~/venvs/steam`. Either create the venv at that path instead, or copy each sbatch you use to a `*_mine.sbatch` with the path changed. Log which you chose.

**Check the data folder.** The `.sbatch` files and the commands below use `DATA=/gpfs/scratch60/$USER/steam_data`. If `/gpfs/scratch60/$USER` doesn't exist, pick another scratch folder and substitute it everywhere (including inside `01_download.sbatch`, `02_build_panels.sbatch` and `nl_pipeline.sbatch`, via `*_mine.sbatch` copies). Log the choice.

Optional: `pip install pyfixest` allows a Poisson (PPML) version of the payoff regressions. The team could not run it; it is not needed to reproduce the reference.

All commands below run from `work/`, with `DATA=/gpfs/scratch60/$USER/steam_data`.

#### Step 1: Iteration 1 data and models (2019–20; no ITAD needed)

| # | Command | Runtime | Check against |
|---|---|---|---|
| 1.1 | `sbatch 01_download.sbatch` | ~75 min, resumable | 1,512 Mendeley price CSVs, 1,000 + 1,000 player CSVs, 1,512 review histograms, 1,512 appdetails JSONs (41 are `success: false`: delisted games, expected). DECISIONS.md "Phase 1". |
| 1.2 | `sbatch 02_build_panels.sbatch output/panels_v2` | ~5 min | `output/panels_v2/build_report.json`: 1,507 games, 0.159 of game-days discounted, the 6 sale windows. Reference `panels_v2/build_report.json` is in `reference/`. |
| 1.3 | `sbatch --job-name=es run_py.sbatch 03_event_study.py --panels output/panels_v2 --out output/event_study` | ~20 min | `summary.json`: platform first week +22.9%, publisher +58.7%. |
| 1.4 | `sbatch --job-name=dem run_py.sbatch 04_demand.py --panels output/panels_v2 --out output/demand` then `04b_demand_diagnostics.py --panels output/panels_v2 --out output/demand/diagnostics` | ~15 min | `results_table.csv` equals the reference (only 2 of 16 IV specs valid). |
| 1.5 | `sbatch --job-name=alpha run_py.sbatch 04c_alpha_event_study.py --panels output/panels_v2 --out output/demand/event_alpha` | ~5 min | `headline.json`: α = 0.137 (SE 0.018), 151 events, F = 171. |
| 1.6 | `sbatch --job-name=opt run_py.sbatch 05_optimal_discount.py --panels output/panels_v2 --alpha output/demand/event_alpha/headline.json --out output/optimal_v2` | ~5 min | `summary.json`: median p* = $7.30; `summary_by_nest.csv` tiers 0% / 63% / 76% / 82%. |
| 1.7 | `sbatch --job-name=pred run_py.sbatch 06_predict_lift.py --panels output/panels_v2 --out output/prediction` | ~10 min | `summary.json`: gradient boosting R² 0.110, LASSO 0.038. |
| 1.8 | `sbatch --job-name=i7b s4_i7b.sbatch` | ~60 min | `event_study_v2/match_level_slope/summary.json`: publisher +58.2%, pre-trend p 0.19. |
| 1.9 | `sbatch --job-name=topsellers run_py.sbatch 10_download_topsellers.py --data $DATA --out output/topsellers` | ~5 min | `output/topsellers/coverage.json` vs reference. |
| 1.10 (optional) | `sbatch --job-name=news run_py.sbatch 12_download_news.py --data $DATA`, then `03_event_study_v2.py --panels output/panels_v2 --out output/event_study_news --exclude-news output/news/news_items.parquet --news-days 7` | ~1 h + 20 min | Publisher week 1 +57.3%. |

`--ref-window=-7,-2` needs the `=` sign; `s4_i7b.sbatch` already has it.

**STOP:** report the Step 1 checks to the user. If there's no ITAD key, also write the final summary (Step 4) for Iteration 1 only and stop here.

#### Step 2: 2019–2026 data (needs the ITAD key)

To reproduce the team's numbers exactly, use the **same end dates**: top-seller weeks through the week starting **2026-11-10**, and ITAD panels ending on **2026-11-19**. Later end dates add data and will move the numbers slightly.

| # | Command | Runtime | Check against |
|---|---|---|---|
| 2.1 | `sbatch --job-name=itad_pre run_py.sbatch 18_itad_preflight.py --data $DATA` | 1 min | `output/itad/preflight.json`: key OK (never printed), API reachable. |
| 2.2 | `sbatch --job-name=ts_ext run_py.sbatch 10_download_topsellers.py --data $DATA --skip-panel --through 2026-11-10` | ~10 min | 411 weekly files 2019-01-01 → 2026-11-10, none missing. |
| 2.3 | `sbatch --job-name=ts_long run_py.sbatch 19_build_topsellers_long.py --data $DATA` | 2 min | `output/itad/topsellers_2019_2026_checks.json` vs reference. |
| 2.4 | `sbatch --job-name=itad_ids run_py.sbatch 20_itad_lookup.py --data $DATA` | ~1 min (≈40 bulk requests) | `output/itad/id_map_coverage.json`: all 3,673 appids matched, `id_map_unmatched.csv` empty. This file and the id map are not shipped (team decision); compare with DECISIONS_ITAD.md, step X2. |
| 2.5 | `sbatch --job-name=itad_hist --time=04:00:00 run_py.sbatch 21_itad_history.py --data $DATA --min-interval 3.2` | ~3.3 h (3,673 requests), resumable; resubmit if it times out | `history_coverage.json`: 3,673 files, 0 missing, `last_full_day` 2026-11-19 if pulled on 20 Nov (later pulls end later). On HTTP 429 the script waits as told by `Retry-After`; never lower `--min-interval`. |
| 2.6 | `sbatch --job-name=itad_panels --mem=48G --time=02:00:00 run_py.sbatch 22_build_itad_panels.py --data $DATA --require-complete --end 2026-11-19` | a few minutes | `validation/validation.json`: ITAD = Mendeley on 98.9% of 721,313 shared game-days; 34 sale windows 2019–2026; the six 2019–20 windows exact. |
| 2.7 | `sbatch --job-name=rev22a run_py.sbatch 22a_download_review_histograms.py --data $DATA` | ~40 min | 2,166 of 2,166 histograms, 0 failures. |

**STOP:** report the Step 2 checks.

#### Step 3: the 2019–2026 models

| # | Command | Runtime | Check against (Part C) |
|---|---|---|---|
| 3.1 | `sbatch --job-name=itad_es --mem=64G --time=04:00:00 run_py.sbatch 23_itad_event_studies.py --data $DATA` | minutes (the team's run took under a minute) | Models 1, 2, 3: `revenue_rank_summary.csv`, `payoff_summary.csv`, `alpha_by_tier.csv`. |
| 3.2 | `sbatch --job-name=g6 run_py.sbatch 23b_payoff_pretrend.py --data $DATA` | minutes | Model 2 pre-dip bounds; `payoff_pretrend_reproduction_check.json` should say the month −1 version reproduces 3.1 exactly. |
| 3.3 | `sbatch --job-name=refw run_py.sbatch 23d_rank_refwindow.py` | minutes | +18.1 pp. |
| 3.4 | `sbatch --job-name=itad_cd --mem=32G --time=01:00:00 run_py.sbatch 24_cooldown_change.py --data $DATA` | minutes | Model 5. |
| 3.5 | `sbatch --job-name=rule run_py.sbatch 14_rule_timed_events.py` | minutes | Rule-timed +14.6 pp (812 events). |
| 3.6 | `sbatch --job-name=nl02 run_py.sbatch nl_02_download_appdetails.py --data $DATA` (download only, 1.5 s per request) | ~55 min | 2,166 games, 0 failures. |
| 3.7 | `sbatch nl_pipeline.sbatch` | ~2–3 h | Model 7: builds the demand panel (3,457 games), then N1, N2, N3, N4. |
| 3.8 | `sbatch --job-name=nl06b run_py.sbatch nl_06_implications.py --out output/nested_logit/summary_v2` | ~10 min | The report reads `summary_v2/`. The shipped code is the corrected version, so `summary/` and `summary_v2/` should agree; in the reference, `summary/` is an older, flawed run. |
| 3.9 | `sbatch --job-name=sat run_py.sbatch 15_saturation.py --out output/saturation_v2 --extra-specs` | ~30 min | Model 6 (needs 3.7's demand panel). |
| 3.10 | `sbatch --job-name=report --mem=16G run_py.sbatch 07_build_report_v2.py` | ~5 min | Writes `report/final_report_vN.pdf`; compare its text with `reports/steam_discounts_full_report_v8.pdf`. |

**STOP:** report Step 3 against Part C.

#### Step 4: final comparison

Write `work/RECREATE_REPORT.md` with:

- the Part C table, extended with your value, the difference, and the difference in standard errors;
- any step that failed or was skipped, and why;
- an explanation for every gap larger than one standard error. The usual causes are later download dates, games delisted since November 2026 (fewer review histograms or store pages), and ITAD revising old prices.

With the same end dates and the same seeds (bootstrap seed 634, set in the scripts), the team expects most estimates to match to the reported precision.

---

## Part C. Reference numbers (from the shipped `results/`)

### C.1 Iteration 1 (2019–20, Mendeley prices, 1,507 games)

| Quantity | Reference | File |
|---|---|---|
| Panels | 1,507 games; 744,458 game-days; 22,006 game-months (2019-05 to 2020-07); 13,257 discount spells; 6 sale windows | `panels_v2/build_report.json`; full report v8, section 2 |
| Daily players, first week, Steam-wide sale | +22.9% [20.2, 25.7] | `event_study/summary.json` |
| Daily players, first week, publisher-timed | +58.7% [55.4, 62.2]; pre-trend p 0.005 | same |
| Same, slope-matched controls | +58.2%; pre-trend p 0.19 | `event_study_v2/match_level_slope/summary.json` |
| IV nested logit validity | 2 of 16 specs valid | `demand/results_table.csv` |
| α from monthly event study | 0.137 (SE 0.018), 151 events, F 171 | `demand/event_alpha/headline.json` |
| Logit optimum | median p* $7.30; median optimal discount 51% vs actual 61% | `optimal_v2/summary.json` |
| Prediction, out-of-sample R² | gradient boosting 0.110; LASSO 0.038; depth-only OLS 0.012 | `prediction/summary.json` |

### C.2 Iteration 2 (2019–2026, ITAD prices)

| Model | Quantity | Reference | File |
|---|---|---|---|
| Data | Games with ITAD price histories | 3,673 (25 empty); last full day 2026-11-19 | `itad/history_coverage.json` |
| Data | ITAD = Mendeley | 98.9% of 721,313 shared game-days | `itad/validation/validation.json` |
| 1 | Top-100 chance, publisher, weeks 0–1 | 0.190 (SE 0.0072); 548,878 obs; 7,267 events; 890 games | `itad/event_studies/revenue_rank_summary.csv` |
| 1 | Same, Steam-wide sale | 0.124 (SE 0.0103); 95,051 obs; 4,804 events | same |
| 1 | Weeks 2–6, publisher | 0.036 (SE 0.0039) | same |
| 1 | Reference weeks −4..−2 | +18.1 pp | `itad/event_studies_refwindow/rank_refwindow_summary.csv` |
| 1 | Rule-timed vs freely timed | +14.6 (1.6) vs +20.0 (0.8) pp; 812 / 3,858 events | `rule_timed/rule_timed_summary.csv` |
| 2 | Reviews β, months −3, −2, 0, +1, +2, +3 | 0.190, 0.077, 0.578, 0.470, 0.323, 0.294 | `itad/event_studies/coefs_payoff.csv` |
| 2 | NP vs month −1 (upper / lower) | +1.45 [1.24, 1.65] / −0.70 [−0.85, −0.55] | `payoff_summary.csv` |
| 2 | NP vs pre-dip (upper / lower) | +0.76 [0.54, 1.01] / −1.12 [−1.28, −0.97] | `payoff_pretrend_adjusted.csv` |
| 3 | α per $ (all) | 0.152 (SE 0.0075); F 713; Hansen J p 0.006; 1,105 events | `alpha_by_tier.csv` |
| 3 | Elasticity (all) | −3.65 (SE 0.16) | same |
| 3 | α by tier <$10 / $10–20 / $20+ | 0.405 / 0.244 / 0.104 | same |
| 3 | Elasticity by tier | −2.94 / −3.85 / −3.78 | same |
| 3 | α on Iteration 1's games and months | 0.151 | same (`mendeley_iter1_window_2019-08_2020-06`) |
| 4 | Revenue, discount 10 pts deeper | +5.3% (dollar logit), +7.9% (constant elasticity) | `nested_logit/summary_v2/counterfactuals.csv` |
| 5 | Groups | 154 constrained vs 1,308 others | `itad/cooldown/summary.json` |
| 5 | DiD, discount days / month | −0.071 (SE 0.217) | `itad/cooldown/did_summary.csv` |
| 5 | DiD, log revenue proxy | +0.116 (SE 0.040) | same |
| 6 | Top-100 lift on previous depth (per pt) | −0.0030 (SE 0.0003); 22,207 events | `saturation_v2/saturation_results.csv` |
| 6 | Top-100 lift on ln days since previous | +0.076 (SE 0.005) | same |
| 6 | Clean-baseline review lift on previous depth | −0.0028 (SE 0.0011); 2,917 events | same (`pre3_clean`) |
| 7 | N1 valid / run | 6 / 40 | `nested_logit/summary_v2/all_specs_validity.csv` |
| 7 | N2 valid / run | 0 / 36 | `nested_logit/n2/summary.json` |
| 7 | N3 main: b1, b2 | 0.0479 (0.0047), 0.0013 (0.0018) | `nested_logit/n3/results.csv` |
| 7 | N3 main: λ, α | −0.027 [−0.096, 0.042]; 0.049 | same |

### C.3 Download dates behind the reference

| Data | Pulled | End point |
|---|---|---|
| Mendeley, Steam review histograms, appdetails (1,512 games) | 18 Nov 2026 | Mendeley: 7 Apr 2019 – 12 Aug 2020 |
| Weekly top sellers | 19–20 Nov 2026 | Last week used: starting 2026-11-10 |
| ITAD price histories (3,673 games) | 20 Nov 2026 | Last full day: 2026-11-19 |
| Review histograms for added games; appdetails for added games | 20 Nov 2026 | — |

---

## Part D. Known pitfalls (learned the hard way)

- **`run_py.sbatch` hides crashes** (exit code 0). Always grep the log for `Traceback`.
- **Negative argparse values:** write `--ref-window=-7,-2`, not `--ref-window -7,-2`.
- **ITAD rate limit:** the observed limit was lower than expected. At 1 request per second the team got HTTP 429s, so use `--min-interval 3.2`. The history job is resumable.
- **Top sellers:** don't download the current, incomplete week. The downloader caches weeks forever, so a partial week is never refreshed.
- **Superseded outputs in the reference:**
  - `nested_logit/summary/` is replaced by `summary_v2/`.
  - `itad/event_studies/depth_counterfactuals.csv` is replaced by `nested_logit/summary_v2/counterfactuals.csv`.
  - `saturation/` is replaced by `saturation_v2/`.
  - `optimal/` is replaced by `optimal_v2/`.
  - The first versions of the counterfactuals priced the whole month at the sale price (DECISIONS.md S5.0).
- **Delisted games:** 41 of the original games have no store page. That's expected; they stay in the sample.
- **PPML:** not run by the team (pyfixest not installed). It's optional.
- **Memory:** `23_itad_event_studies.py` needs `--mem=64G`, `22_build_itad_panels.py` 48G, `24_cooldown_change.py` 32G.
- **One estimation job at a time** is kinder to the shared `mbacourse` partition. Downloads and estimations can overlap only when they don't read the same files.
