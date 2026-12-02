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

## What is in this folder

| Folder | Contents |
|---|---|
| `src/` | Every script, in pipeline order (numbered), plus the Slurm wrappers (`*.sbatch`) and the Python environment (`requirements.txt`, `requirements_itad.txt`, `pyproject.toml`, `uv.lock`). |
| `results/` | A copy of the project's `output/` folder, limited to the small result files: coefficient tables (CSV), summaries (JSON) and figures (PNG). Every number in the slides and report is read from these files. |
| `docs/` | `DECISIONS.md` is the log of every judgment call (alternatives and reasons) and every run (Slurm job ids, checks). It is split by part, with `DECISIONS_ITAD.md` and `DECISIONS_NL.md` covering the ITAD expansion and the nested logit. `ITERATIONS.md` compares Iteration 1 (18 Nov) with Iteration 2 (20 Nov), and `itad_approval_2026-11-20.md` records the data permission. |
| `docs/process/` | The runbooks that Claude Code followed on the Yale cluster, with the checkpoints where the team decided, and the handoff files between sessions. |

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
| **IsThereAnyDeal API** (isthereanydeal.com) | Daily Steam prices for 3,673 games, Jan 2019 to Nov 2026 | `20_itad_lookup.py`, `21_itad_history.py`. **Requires your own ITAD API key** in `~/.itad_key` (mode 600). Every ITAD script stops if the key is missing and never prints it. Stay within ITAD's published rate limits; we ran `--min-interval 3.2`. |

## Environment

- Python 3.11 with the packages in `src/requirements.txt` (Iteration 1) and `src/requirements_itad.txt` (Iteration 2). The main ones are pandas, numpy, pyarrow, statsmodels, linearmodels, scikit-learn, matplotlib and reportlab.
- On the Yale SOM cluster we used `module load python/3.11.11-wepq` and a venv at `~/venvs/steam`.
- `01_download.py` uses only the standard library.
- Scripts are run from the folder that holds them and write into `./output/...`. To reuse the results shipped here, copy `results/` to `output/` next to the scripts.
- Every script refuses to overwrite an existing output folder, so give re-runs a new `--out`.
- `run_py.sbatch` exits 0 even if Python fails, so check the log for `Traceback`.

## How to run it (pipeline order)

Raw data go to a scratch folder; below `DATA=/gpfs/scratch60/$USER/steam_data`. On a laptop, any folder works and the `sbatch ... run_py.sbatch` wrapper can be replaced by `python -I`. Exact commands and job ids for every run are logged in `docs/DECISIONS*.md`.

**Iteration 1: 2019–20, Mendeley prices**

```bash
sbatch 01_download.sbatch                         # Mendeley + review histograms + appdetails (~75 min, resumable)
sbatch 02_build_panels.sbatch output/panels_v2    # game-day / game-month / spells panels
sbatch run_py.sbatch 03_event_study.py --panels output/panels_v2 --out output/event_study          # daily players event study
sbatch run_py.sbatch 04_demand.py --panels output/panels_v2 --out output/demand                    # IV logit / nested logit (fails validity rules)
sbatch run_py.sbatch 04b_demand_diagnostics.py --panels output/panels_v2 --out output/demand/diagnostics
sbatch run_py.sbatch 04c_alpha_event_study.py --panels output/panels_v2 --out output/demand/event_alpha  # alpha = 0.137
sbatch run_py.sbatch 05_optimal_discount.py --panels output/panels_v2 --alpha <alpha from headline.json> --out output/optimal_v2
sbatch run_py.sbatch 06_predict_lift.py --panels output/panels_v2 --out output/prediction
sbatch run_py.sbatch 10_download_topsellers.py --data $DATA --out output/topsellers
sbatch run_py.sbatch 12_download_news.py --data $DATA                                           # then 03_event_study_v2.py --exclude-news ...
```

**Iteration 2: 2019–2026, ITAD prices and weekly revenue rank**

```bash
sbatch run_py.sbatch 18_itad_preflight.py --data $DATA            # key check, API test, rate limits
sbatch run_py.sbatch 19_build_topsellers_long.py --data $DATA     # weekly top 100, 2019-2026 (after 10_ with a later --through)
sbatch run_py.sbatch 20_itad_lookup.py --data $DATA               # Steam appid -> ITAD id
sbatch --time=04:00:00 run_py.sbatch 21_itad_history.py --data $DATA --min-interval 3.2   # price histories (resumable)
sbatch --mem=48G run_py.sbatch 22_build_itad_panels.py --data $DATA --require-complete    # panels + validation vs Mendeley
sbatch run_py.sbatch 22a_download_review_histograms.py --data $DATA                       # reviews for the added games
sbatch --mem=64G run_py.sbatch 23_itad_event_studies.py --data $DATA   # weekly rank, payoff, alpha by tier (X6)
sbatch run_py.sbatch 23b_payoff_pretrend.py --data $DATA               # payoff against the pre-dip baseline
sbatch run_py.sbatch 23d_rank_refwindow.py                             # rank study, weeks -4..-2 reference
sbatch --mem=32G run_py.sbatch 24_cooldown_change.py --data $DATA      # 2022 cool-down natural experiment (X7)
sbatch run_py.sbatch 14_rule_timed_events.py                           # rule-timed vs freely timed discounts
sbatch run_py.sbatch 15_saturation.py --out output/saturation_v2 --extra-specs   # discount fatigue
sbatch s4_i7b.sbatch                                                   # event-study fixes (reference window, slope matching)
sbatch nl_pipeline.sbatch                                              # nested logit: nl_02 -> nl_03 -> N1 -> N2 -> N3 -> N4
sbatch --mem=16G run_py.sbatch 07_build_report_v2.py                   # full report PDF (next free report/final_report_vN.pdf)
```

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

`nested_logit/summary/` and `itad/event_studies/depth_counterfactuals.csv` are kept but superseded. A first version priced the whole month at the sale price; use `nested_logit/summary_v2/` (see `docs/DECISIONS.md`, S5.0).

## How we used AI

Claude Code ran the pipeline on the Yale SOM cluster from written runbooks (`docs/process/`):

- downloading, building panels, estimating and drafting;
- under fixed rules: never overwrite an output, every number from `output/`, one-request-per-second scraping;
- with team checkpoints (A–J) at which we made the judgment calls logged in `docs/DECISIONS.md`.

Iteration 1 (18 Nov 2026) is frozen with checksums, and Iteration 2 adds to it without editing it.

## Credits

- Prices 2019–2026: IsThereAnyDeal (isthereanydeal.com), used with permission for this academic project.
- Prices and players 2019–20: Mendeley Steam Games Dataset (CC BY 4.0).
- Top sellers, reviews, news and store data: Steam Web API.
