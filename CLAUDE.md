# CLAUDE.md

Rules and reference for any AI coding assistant (Claude Code or similar) working in this repository. Team members: read `README.md` for setup; this file is what your assistant follows. When the team agrees a new rule, add it under "Team rules" with the date.

## The project

"Do Steam Discounts Pay Off?", Team Rocket's final project for MGT 634 Empirical Strategy with AI (Yale SOM, Fall 2026). Team: Megan Ballew, Conor Flanigan, Danny Nguyen, Don-Pedro Ume, Jacob Weisman. Materials are due before class on Thu 10 Dec 2026; presentations are on 10 and 15 Dec, 20 minutes per group including 5 of Q&A.

We match daily Steam prices for 3,673 games (2019 to 2026, from IsThereAnyDeal) to Steam's weekly top-100 revenue chart and monthly review counts, and estimate eight models: a stacked event study, a four-month revenue payoff, an IV price coefficient, a revenue-maximizing discount, a natural experiment from Valve's 2022 cool-down change, a discount-fatigue regression, a nested logit, and a prediction of a discount's lift. The analysis is a baseline: it can change if the team finds a better approach from the course.

| Path | What it is |
|---|---|
| `README.md` | Setup and the GitHub workflow, for people |
| `slides/`, `reports/` | Draft deck and the slide design guide (`slides/SLIDE_DESIGN.md`); study guide, full report v8, proposal |
| `submission/` | What we submit: `pyproject.toml` and `uv.lock`, `src/` (every script), `results/` (shipped reference results), `docs/` (decision logs, runbooks, ITAD permission) |
| `submission/README.md` | Data sources, the pipeline in order, and which file holds each headline number |
| `.github/` | Pull request template, the checklist check, and the branch protection script |
| `submission/style/`, `.claude/skills/mckinsey-plot-style/` | Chart style module, fonts and the skill that describes it |

## Rules

### Python and uv

- Python 3.11, managed only with uv. Never use `pip`, `conda` or `venv`, and never install packages globally.
- The environment lives in `submission/`: run `uv sync` there after every `git pull`.
- Run every script from `submission/src/` as `uv run python -I <script>.py ...`. The `.sh` helpers in `src/` also call uv; on Windows they need Git Bash.
- To add a package, run `uv add <package>` in `submission/` and commit `pyproject.toml` and `uv.lock` together. Do not change the pinned versions of existing packages without a team decision: they are the versions the results were produced with.

### Data

- **Never commit data.** Raw downloads go to `submission/data/`; panels, parquet files, run outputs (`output/`, `logs/`) and the ITAD key are all ignored by git. Check `git status` before every commit and stop if a data file appears.
- **IsThereAnyDeal (ITAD) prices:** used with permission for this academic project only (`submission/docs/itad_approval_2026-11-20.md`). Never share, upload or commit the raw ITAD data. The repository is public for now, so anything committed is visible to everyone; only aggregated results (coefficients, summaries, figures) may be committed. Credit isthereanydeal.com as the price source on any slide or page that uses its prices. Tell Danny before pulling ITAD data, since the approval was sent to Danny.
- **The ITAD key** lives only in `~/.itad_key`. Never print it, log it, copy it, commit it or put it on a command line. Check for it with `test -s ~/.itad_key && echo present`. Every ITAD script stops by itself if the key is missing.
- **Be polite to the APIs.** Steam: the scripts' defaults (about 1 request per second, 1.5 s for `appdetails`). ITAD: `--min-interval 3.2`, never faster. All downloaders are resumable; if one stops, run the same command again.
- Mendeley data are CC BY 4.0; Steam data come from Steam's public web API.

### Results and numbers

- **`submission/results/` is the reference snapshot.** Read it; never edit, overwrite or delete anything in it.
- Scripts write to `submission/src/output/`. Some scripts guard only selected files (see the environment notes in `submission/README.md`), so give a rerun a new `--out` (for example `..._rerun2`). Move outputs, never delete them.
- **Every number in a slide, report or write-up must be read from a file**, and you must be able to say which one. Never type a number from memory, and never change a number by editing a document or chart: change the analysis and rerun it.
- **Log every judgment call** (what was chosen, the alternatives, and why) as a new dated entry in `submission/docs/DECISIONS.md`. The logs and runbooks in `submission/docs/` record how the existing results were first produced; add to them, never rewrite past entries.
- When an estimate does not match the reference, check the inputs first (download dates, sample sizes, folder names). Report the gap and its likely cause; never edit estimation code to force a match. If code must change, copy the script to `<name>_fix.py`, log why, and keep the original.
- Run long steps in the background with output to a log file (for example `src/logs/<step>.log`), then grep it for `Traceback` before moving on. If a step runs out of memory, stop and tell the user rather than changing the code.

The course's standard for reproducible work (Session 9's guide to working with a coding agent) adds the following:

- **Ask before a choice that changes the sample.** Before any rule that drops, caps or recodes rows, show the user the options and how many rows each touches, and let them choose. If something could be done two ways that give different numbers, ask which.
- **Every sample rule gets a check in the code** that stops the script when it fails. Use whichever apply: one row per unit (game-day, game-week, game-month), row counts before and after every merge, categories limited to a known list, values in a plausible range, and no missing values where none are expected. Print the row count after every load, drop and merge.
- **Log rules precisely.** Each `DECISIONS.md` entry for a sample rule says how many rows it changed and is exact enough that another group would get the same count ("drop exact duplicate rows, keeping one", not "drop duplicates").
- **Test a new estimator on simulated data with a known answer** before running it on real data, as `25b_rank_to_units_simcheck.py` does.
- **Make one change at a time:** change, run, look at the numbers, then make the next change, so you know which change moved a number.
- **Before a number goes on a slide**, check that:
  1. a rerun into a new `--out` folder gives the same number;
  2. the number appears in a results file;
  3. every sample rule behind it has a check and a `DECISIONS.md` entry;
  4. a teammate could explain each step from the log;
  5. someone else, or a separate agent given only the README, has reproduced it;
  6. its sign, size and number of observations make sense.

### Charts

- Every chart and table exhibit uses the McKinsey style from the course (session 8): read `.claude/skills/mckinsey-plot-style/SKILL.md` before writing plotting code, and use the module in `submission/style/` (`import mck_style as mck`, `mck.apply()`, `mck.save(fig, name)`).
- Scripts in `submission/src/` reach it with `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "style"))`.
- `mck.save` writes a vector PDF (the deliverable), an SVG and a 600 dpi PNG. Check the PDF, not only the PNG.
- The fonts it bundles (Liberation Sans, Literata Callout) are under open licences, with their licence files in `submission/style/fonts/`. McKinsey's own reference images are not in this repository and must not be added.

### Slides

- Read `slides/SLIDE_DESIGN.md` before you make or change any slide. It sets the page, type, colors, layouts, chart placement, how the team shares the deck, and the checks to run before a deck is shared.
- Only one person edits the `.pptx` at a time (it is binary and cannot be merged); commit it with its exported PDF so reviewers can see the change.
- Slides use Georgia and Liberation Sans. Install Liberation Sans from `submission/style/fonts/` before editing the deck, and draw slide charts with `MCK_SANS="Liberation Sans"` so they match (guide, sections 3 and 8).

### Git, branches and pull requests

- **Never commit to `main` directly.** Start every piece of work from an up-to-date `main` on a new branch: `git switch main && git pull && git switch -c <name>/<topic>` (for example `megan/literature-slide`).
- Make small commits with clear messages. Commit and push only when the user asks.
- Open a pull request into `main` with `gh pr create`. The description must use the template in `.github/pull_request_template.md`: fill in the summary, how to check the change, and the author checklist.
- Tasks live on the project board (https://github.com/users/donpedro98/projects/1). Before starting a task, check that nobody has claimed it (see "Claim before starting" under Team rules), then convert its draft to an issue in this repository, assign the user and set it to In progress; if the pull request finishes it, put `Closes #<issue number>` in the description so the board moves it to In review and then Done.
- **At least one other team member must review and approve** the pull request before it is merged, and **every box in the description must be ticked**. The `PR checklist` status stays pending until they are (a workflow sets it; the workflow run itself succeeds, so nobody gets failure emails). When new commits are pushed, the reviewer checklist is unticked automatically and the approval is dismissed, so the reviewer looks again.
- Never approve your own pull request, never merge someone else's without their go-ahead, and never force-push to `main`.
- Commits list only the person who made them as author. Do not add Claude co-author lines or "Generated with Claude Code" footers.

### Course policies

- Code, analysis or results taken from an outside source must be credited to that source. Methods taught in class need no citation.
- Every member is responsible for the integrity of what the group submits, so every change must be something a teammate can explain and verify.

### Team rules

Add new rules here, each with the date it was agreed.

- **Claim before starting (4 Dec 2026).** Before any work on a task (analysis, check, slides or write-up), look it up on the project board: `gh project item-list 1 --owner donpedro98 --limit 100 --format json` lists every card with its status and assignees (or open the board in a browser). A task with an assignee, or with status In progress, In review or Blocked, belongs to that person. If the task the user asked for is claimed by someone else, stop and tell the user who has it, and suggest an unclaimed task instead; never start parallel work on it. If it is unclaimed, ask the user to confirm, then claim it (convert the draft to an issue, assign the user, set In progress) before writing anything. Work that isn't on the board gets a card, claimed the same way, first. Reviewing an open pull request needs no card. Why: on 4 Dec two members built analysis 3 in parallel (#24 and #25).

## Verifying the shipped results

Do this before relying on any number, and whenever a teammate wants to learn the study. It takes about 30 minutes, needs no downloads and runs on any laptop.

1. In `submission/`, run `uv sync`.
2. Write `submission/src/output/verify/verify_reference.py`, which only reads `submission/results/`, and run it with `uv run python -I`. Recompute and print, with file paths:
   - **Model 1.** Publisher and platform `avg_wk0_1`, `se_wk0_1`, `pretrend_p` (`spec == pooled`, `outcome == top100`) from `itad/event_studies/revenue_rank_summary.csv`.
   - **Model 2.** NP = Σ_{k=0..3}(exp(β_k) − 1) from `itad/event_studies/coefs_payoff.csv` (`spec == pooled`, outcomes `R_upper` and `R_lower`). It must equal `net_payoff` in `payoff_summary.csv` (+1.450, −0.701). Then subtract the mean of β_{−3} and β_{−2} from each β_k; the result must equal `payoff_pretrend_adjusted.csv` (+0.758, −1.120).
   - **Model 3.** α, ε and the first-stage F from `alpha_by_tier.csv` (`variant == all_event_months`). Also show that 1/α ≈ $6.59 is the logit optimum price.
   - **Model 5.** The `itad/cooldown/did_summary.csv` rows for `sample == all`.
   - **Model 6.** The `saturation_v2` rows `all_events` / `top100_lift_wk0_1` and the `pre3_clean` row.
   - **Model 7.** From `nested_logit/n3/results.csv`, row `1_main`: λ = −b2/b1 and α = b1 + b2. They must match the `lambda` and `alpha` columns (−0.0267, 0.0492). Also count valid specs in `nested_logit/summary_v2/all_specs_validity.csv` by step.
   - **Model 8.** `models.*.r2_oos` from `prediction/summary.json`.
3. Write `submission/src/output/verify/VERIFY_REPORT.md`: reference value, recomputed value and match (yes/no) for each number in the reference table below, plus a plain-language paragraph per model. Show it to the user.

## Rerunning from raw data

Only when the user asks. It takes about 8 to 10 hours, mostly rate-limited downloads, and about 8 GB of disk. When the team first ran the 2019 to 2026 estimation steps they were given 32 to 64 GB of memory (allocations, not measured peaks), so the heaviest steps may be slow or fail on a laptop; run them one at a time. The 2019 to 2026 part needs an ITAD key; without one, reproduce Iteration 1 only.

The commands, in order, are in `submission/README.md`. Run them from `submission/src/` with `DATA=../data`. Stop after each stage below, report what ran and how it compares, and wait for the user's go-ahead. Keep `output/RECREATE_LOG.md` (each step: time, command, checks, comparison) and `output/RECREATE_HANDOFF.md` (done, running, next) current so a new session can resume.

To reproduce the team's numbers exactly, use the same end dates: top-seller weeks through the week starting 2026-11-10 (`--through 2026-11-10`) and ITAD panels ending on 2026-11-19 (`--end 2026-11-19`). Later end dates add data and move the numbers slightly. Bootstrap seed 634 is set in the scripts.

**Stage 1: Iteration 1 (2019–20, Mendeley prices, no ITAD)**

| Step | Check against |
|---|---|
| `sh 01_download.sh` (~75 min) | 1,512 Mendeley price CSVs, 1,000 + 1,000 player CSVs, 1,512 review histograms, 1,512 appdetails JSONs (41 are `success: false`: delisted games, expected) |
| `sh 02_build_panels.sh output/panels_v2` | `build_report.json`: 1,507 games, 0.159 of game-days discounted, 6 sale windows |
| `03_event_study.py` | Platform first week +22.9%, publisher +58.7% |
| `04_demand.py`, `04b_demand_diagnostics.py` | `results_table.csv` equals the reference (2 of 16 IV specs valid) |
| `04c_alpha_event_study.py` | α = 0.137 (SE 0.018), 151 events, F = 171 |
| `05_optimal_discount.py` | Median p* = $7.30; tiers 0% / 63% / 76% / 82% |
| `06_predict_lift.py` | Gradient boosting R² 0.110, LASSO 0.038 |
| `sh event_study_robustness.sh` (~1 h) | `match_level_slope`: publisher +58.2%, pre-trend p 0.19 |
| `10_download_topsellers.py` | `coverage.json` vs reference |
| `12_download_news.py`, then `03_event_study_v2.py --exclude-news ... --news-days 7` (optional) | Publisher week 1 +57.3% |

**Stage 2: 2019–2026 data (ITAD key needed)**

| Step | Check against |
|---|---|
| `18_itad_preflight.py` | `preflight.json`: key OK (never printed), API reachable |
| `10_download_topsellers.py --skip-panel --through 2026-11-10` | 411 weekly files, 2019-01-01 to 2026-11-10, none missing |
| `19_build_topsellers_long.py` | `topsellers_2019_2026_checks.json` vs reference |
| `20_itad_lookup.py` | All 3,673 appids matched (the id map is not shipped; compare with `DECISIONS_ITAD.md`, step X2) |
| `21_itad_history.py --min-interval 3.2` (~3.3 h, resumable) | 3,673 files, 0 missing; on HTTP 429 it waits as told by `Retry-After` |
| `22_build_itad_panels.py --require-complete --end 2026-11-19` | ITAD = Mendeley on 98.9% of 721,313 shared game-days; 34 sale windows |
| `22a_download_review_histograms.py` (~40 min) | 2,166 of 2,166 histograms |

**Stage 3: 2019–2026 models**

| Step | Check against |
|---|---|
| `23_itad_event_studies.py` (most memory-hungry) | Models 1 to 3 below |
| `23b_payoff_pretrend.py` | Pre-dip bounds; `payoff_pretrend_reproduction_check.json` says the month −1 version reproduces exactly |
| `23d_rank_refwindow.py` | +18.1 pp |
| `24_cooldown_change.py` | Model 5 |
| `14_rule_timed_events.py` | Rule-timed +14.6 pp (812 events) |
| `nl_02_download_appdetails.py` (~55 min) | 2,166 games, 0 failures |
| `sh nl_pipeline.sh` (~2–3 h) | Demand panel of 3,457 games, then Model 7 |
| `nl_06_implications.py --out output/nested_logit/summary_v2` | Model 4 counterfactuals |
| `15_saturation.py --out output/saturation_v2 --extra-specs` (needs the nested logit panel) | Model 6 |
| `07_build_report_v2.py` | Compare with `reports/steam_discounts_full_report_v8.pdf` |

At the end, write `output/RECREATE_REPORT.md`: the reference table extended with the new value, the difference and the difference in standard errors; every failed or skipped step; and an explanation for every gap larger than one standard error (usual causes: later download dates, games delisted since November 2026, ITAD revising old prices).

## Reference numbers

All files are under `submission/results/`.

**Iteration 1 (2019–20, Mendeley prices, 1,507 games)**

| Quantity | Reference | File |
|---|---|---|
| Panels | 1,507 games; 744,458 game-days; 22,006 game-months (2019-05 to 2020-07); 13,257 discount spells; 6 sale windows | `panels_v2/build_report.json` |
| Daily players, first week, Steam-wide sale | +22.9% [20.2, 25.7] | `event_study/summary.json` |
| Daily players, first week, publisher-timed | +58.7% [55.4, 62.2]; pre-trend p 0.005 | same |
| Same, slope-matched controls | +58.2%; pre-trend p 0.19 | `event_study_v2/match_level_slope/summary.json` |
| IV nested logit validity | 2 of 16 specs valid | `demand/results_table.csv` |
| α from monthly event study | 0.137 (SE 0.018), 151 events, F 171 | `demand/event_alpha/headline.json` |
| Logit optimum | Median p* $7.30; median optimal discount 51% vs actual 61% | `optimal_v2/summary.json` |
| Prediction, out-of-sample R² | Gradient boosting 0.110; LASSO 0.038; depth-only OLS 0.012 | `prediction/summary.json` |

**Iteration 2 (2019–2026, ITAD prices)**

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
| 2 | NP vs month −1 (upper / lower) | +1.45 [1.24, 1.65] / −0.70 [−0.85, −0.55] | `itad/event_studies/payoff_summary.csv` |
| 2 | NP vs pre-dip (upper / lower) | +0.76 [0.54, 1.01] / −1.12 [−1.28, −0.97] | `itad/event_studies/payoff_pretrend_adjusted.csv` |
| 3 | α per $ (all) | 0.152 (SE 0.0075); F 713; Hansen J p 0.006; 1,105 events | `itad/event_studies/alpha_by_tier.csv` |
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

**Download dates behind the reference**

| Data | Pulled | End point |
|---|---|---|
| Mendeley, Steam review histograms, appdetails (1,512 games) | 18 Nov 2026 | Mendeley: 7 Apr 2019 to 12 Aug 2020 |
| Weekly top sellers | 19–20 Nov 2026 | Last week used: starting 2026-11-10 |
| ITAD price histories (3,673 games) | 20 Nov 2026 | Last full day: 2026-11-19 |
| Review histograms and appdetails for added games | 20 Nov 2026 | |

## Known pitfalls

- **Negative argparse values:** write `--ref-window=-7,-2`, not `--ref-window -7,-2`.
- **ITAD rate limit** is lower than documented: at 1 request per second the team got HTTP 429s. Use `--min-interval 3.2`.
- **Top sellers:** never download the current, incomplete week. The downloader caches weeks forever, so a partial week is never refreshed.
- **Superseded outputs in `results/`:** `nested_logit/summary/` is replaced by `summary_v2/`; `itad/event_studies/depth_counterfactuals.csv` by `nested_logit/summary_v2/counterfactuals.csv`; `saturation/` by `saturation_v2/`; `optimal/` by `optimal_v2/`. The first counterfactuals priced the whole month at the sale price (`DECISIONS.md`, S5.0).
- **Delisted games:** 41 of the original games have no store page. That is expected; they stay in the sample.
- **PPML and the baseline environment.** The Poisson step (`27_poisson.py`, `DECISIONS.md` Q0–Q5) needs `pyfixest`, which `uv sync --group ppml` installs. Script 23 silently switches its payoff to PPML whenever it can import `pyfixest`, and `uv run` without `--group ppml` does not uninstall it. Run a plain `uv sync` before any baseline script (it removes the group), and check with `uv run python -I -c "import importlib.util as u; print(u.find_spec('pyfixest'))"` (expect `None`). Found by Conor in PR #20.
- **Proposal pilot.** Historical runbooks mention `pilot_analysis.py`. We retired that script from `submission/src/`. The [submission README](submission/README.md) links to the original source. Skip it when reproducing results.
- **The slides and PDFs** still cite some old paths (for example "Code and Data/README.md" on slide 4); the folder is now `submission/`.
