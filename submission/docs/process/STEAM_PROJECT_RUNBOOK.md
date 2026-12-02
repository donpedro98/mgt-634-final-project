# Steam discounts project: end-to-end runbook

**MGT 634 Final Project: "Do Steam Discounts Pay Off?"**
Covers everything from scraping the data to submitting the slides and the code folder.
Last updated 18 Nov 2026. Deadline: **all materials before class on Thu 10 Dec 2026**; 15-minute talk on 10 or 15 Dec.

---

## 0. How to use this file

This file can be followed by a person or by Claude Code. Work through the phases in order. Each phase lists its inputs, the script to run or write, its outputs, and the **checks that must pass** before moving on.

**To run it with Claude Code** (from a session opened in this folder on the cluster), say:

> Read `STEAM_PROJECT_RUNBOOK.md` and execute it starting at Phase N. Follow the ground rules. Stop at every **CHECKPOINT** and report results before continuing.

**Ground rules (for people and for Claude):**
1. **Never delete files.** Use new names or new folders. Rerunning a script must not destroy earlier outputs; write versioned outputs (`_v2`) if a rerun changes results.
2. **Code** lives in this folder. **Data** lives in scratch: `/gpfs/scratch60/$USER/steam_data` (about 7 GB). Scratch is for working data. Keep small derived panels and results in this folder's `output/`.
3. **Scrape politely:** about 1 request per second to Steam (the scripts already do this). **Do not scrape SteamDB**; its terms forbid it.
4. **Record every judgment call** in `DECISIONS.md`: what was chosen, the alternatives, and why. The report's appendix is built from it.
5. **Stop at each CHECKPOINT.** The team decides there; do not decide on the team's behalf.
6. **Every number in the report and slides must come from a file in `output/`.** No hand-typed numbers.

**What already exists in this folder:**

| File | What it is | Status |
|---|---|---|
| `MGT634 Final Project Proposal - Steam Discounts.pdf` | 9-page research proposal (question, model, feasibility) | done |
| `proposal.html` | source of the proposal | done |
| `pilot_analysis.py`, `pilot_output/` | pilot on the Mendeley data (Figures 1–3, `pilot_summary.json`) | done |
| `api_feasibility_check.py` | live test of the Steam endpoints | done |
| `01_download.py`, `01_download.sbatch` | the downloader, tested on the cluster on 18 Nov | done |
| `STEAM_PROJECT_RUNBOOK.md` | this file | done |

**Phases at a glance:**

| Phase | Script / output | Target dates |
|---|---|---|
| 1. Scrape | `01_download.py` → scratch data | 18–19 Nov |
| 2. Build panels | `02_build_panels.py` → `output/panels/` | 19–24 Nov |
| 3. Event study | `03_event_study.py` → `output/event_study/` | 25–28 Nov |
| 4. Demand (logit / nested logit, IV) | `04_demand.py` → `output/demand/` | 25 Nov – 2 Dec |
| 5. Optimal discount | `05_optimal_discount.py` → `output/optimal/` | 2–4 Dec |
| 6. Prediction (optional) | `06_predict_lift.py` → `output/prediction/` | 3–5 Dec |
| 7. Report | `07_build_report.py` → `report/final_report.pdf` | 4–7 Dec |
| 8. Presentation | `08_build_slides.py` → `slides/` | 6–8 Dec |
| 9. Submission package | `submission/` folder + zip | 8–9 Dec |

---

## 1. One-time environment setup (cluster)

The downloader needs nothing beyond the system `python3`. The analysis needs a virtual environment:

```bash
cd "$HOME/MGT634 Canvas Files and Notes/Final Projects/Steam Proposal"
module load python/3.11.11-wepq
python3 -m venv ~/venvs/steam
source ~/venvs/steam/bin/activate
pip install --upgrade pip
pip install pandas numpy pyarrow statsmodels linearmodels matplotlib scikit-learn python-pptx reportlab
pip freeze > requirements.txt          # goes into the submission
```

In every later session (and inside every `sbatch` script), activate it with `module load python/3.11.11-wepq && source ~/venvs/steam/bin/activate`.

**Cluster facts (checked 18 Nov 2026):**
- Both the login node and the compute nodes can reach Steam and Mendeley.
- Slurm partition `mbacourse` has a 4-hour job limit.
- `tmux` is available.
- There is no LaTeX, pandoc, LibreOffice or browser on the cluster, so PDFs are built with `reportlab` and slides with `python-pptx`; see Phases 7–8.

**Chart style (match the proposal):**
- White background; light-gray grid (`#eeeeee`); no chart titles inside figures.
- Label lines directly instead of using legends.
- Colors: dark olive `#636e4f` (main series), rust `#993f2a` (comparison), sage `#a3ae8d`, salmon `#d1725c`, gray `#999999` for reference lines. Pale yellow `#fbebb7` for shading only.
- Font: Franklin Gothic if available. On the cluster use `DejaVu Sans`.
- Save PNGs at 200 dpi into `output/.../figures/`.

---

## 2. Phase 1: Scrape the data

**Goal:** download every input into `/gpfs/scratch60/$USER/steam_data`.

| Step (`--steps`) | Source | Size / time | Output folder |
|---|---|---|---|
| `mendeley` | Mendeley "Steam Games Dataset" (CC BY 4.0): daily prices Apr 2019–Aug 2020 (1,512 paid games); player counts Dec 2017–Aug 2020 (5-minute for the top 1,000 apps, hourly for the next 1,000); genres, tags, publishers | 890 MB download, about 7 GB unzipped; 10–20 min | `mendeley/` |
| `histograms` | Steam review-history endpoint: monthly positive and negative review counts since launch | 1,512 calls at about 1/s, about 30 min | `steam/review_histograms/{appid}.json` |
| `appdetails` | Steam store API: genres, categories, Metacritic score, current price | 1,512 calls at about 1 per 1.6 s, about 45 min | `steam/appdetails/{appid}.json` |
| `recent_reviews` (optional) | Steam reviews API: individual reviews, **last 365 days only** | slow for big games; capped by `--max-pages` | `steam/recent_reviews/{appid}.jsonl` |

**Recommended: run as a batch job**, which keeps running after you log out.
```bash
cd "$HOME/MGT634 Canvas Files and Notes/Final Projects/Steam Proposal"
sbatch 01_download.sbatch            # mendeley + histograms + appdetails
squeue -u $USER                      # is it running?
tail -f steam_download_<JOBID>.log   # progress (Ctrl-C stops watching, not the job)
```

**Alternative: tmux on the login node.**
```bash
tmux new -s steam
python3 -I 01_download.py --out /gpfs/scratch60/$USER/steam_data
# detach: Ctrl-b then d  |  reattach later: tmux attach -t steam
```

**Quick test first** (takes seconds):
```bash
python3 -I 01_download.py --out /gpfs/scratch60/$USER/steam_data --steps histograms,appdetails --limit 5
```

**Resuming:**
- Every step skips work already done, and Mendeley files are checksum-verified.
- If the job hits the 4-hour limit or a request fails, run the same command again.
- Failed apps are listed in `steam/*/_failed_last_run.json` and retried on the next run.
- If Steam returns many errors (HTTP 429), add `--sleep 2`.

**Note:** the 18 Nov test already put the small Mendeley files, `PriceHistory`, and 3 games of each Steam step in the data folder. They are complete and will be skipped.

### Checks (must pass)
```bash
D=/gpfs/scratch60/$USER/steam_data
ls $D/mendeley/PriceHistory/*/*.csv | wc -l                     # expect 1512
ls $D/mendeley/PlayerCountHistoryPart1/*/*.csv | wc -l          # expect 1000
ls $D/mendeley/PlayerCountHistoryPart2/*/*.csv | wc -l          # expect 1000
ls $D/steam/review_histograms/*.json | wc -l                    # expect close to 1512
ls $D/steam/appdetails/*.json | wc -l                           # expect close to 1512
cat $D/steam/review_histograms/_failed_last_run.json            # expect [] or a few ids
du -sh $D                                                       # about 7 GB
```
The unzipped folders may nest one level deeper; adjust the globs if the counts come back 0. Record any apps that fail repeatedly in `DECISIONS.md` (usually delisted games).

---

## 3. Phase 2: Build the analysis panels (`02_build_panels.py`)

**Goal:** turn the raw files into three tidy panels plus a data dictionary.
**Write the script with:** `python 02_build_panels.py --raw $D --out output/panels`

### 3.1 Inputs and cleaning
- **Prices:** `mendeley/PriceHistory/**/{appid}.csv` with columns `Date, Initialprice, Finalprice, Discount`.
  - Set `on_discount = Discount > 0`.
  - Flag rows where `Finalprice > Initialprice` or `Discount > 100` as data errors and count them.
  - Check for missing days per game, and record the count.
- **Players:** `PlayerCountHistoryPart1` (5-minute) and `Part2` (hourly), with columns `Time, Playercount`.
  - Aggregate to the **daily mean and daily max** per game, starting 2019-03-01, which leaves room for event-study pre-periods.
  - Count missing hours or days per game.
  - **Memory:** Part1 is large, so process it file by file and append to parquet, or run this step as an `sbatch` job with `--mem=16G`.
- **Metadata:** `application*.csv` files.
  - They are **Windows-1252 encoded**: use `encoding="cp1252"`.
  - The genres, tags and publishers files have no header and a variable number of columns: read them with `header=None` and the Python engine.
- **Review histograms:** `steam/review_histograms/{appid}.json`.
  - Use `results.rollups`: one entry per month with `date` (unix time, month start UTC), `recommendations_up` and `recommendations_down`.
  - `rollup_type` must equal `"month"`; check that it does.
- **App details:** `steam/appdetails/{appid}.json` gives genres, categories, Metacritic score and release date. Use it to fill gaps in the Mendeley metadata.

### 3.2 Definitions (log each in `DECISIONS.md`)
| Item | Default rule | Notes |
|---|---|---|
| Platform-sale windows | Days when the share of games discounted ≥ max(0.30, 2.5 × median daily share), in runs of at least 2 days | The pilot found exactly 6: 2019-06-25→07-08, 10-28→10-31, 11-26→12-02, 12-19→2020-01-01, 2020-01-23→01-26, 06-25→07-08. **Assert these 6 are found.** Save as `sale_windows.csv`. |
| Discount spell | A run of consecutive days with `on_discount` true | Store start, end, length, max depth, list price, and whether it overlaps a sale window |
| "Clean" event | A spell with no discount in the previous 14 days | Used by the event study |
| Cool-down eligibility | Eligible on day *d* if the game's last custom (non-platform) discount ended ≥ `COOLDOWN_DAYS` before *d* | **CHECKPOINT A:** confirm the rule in force in 2019–20 from Valve's Steamworks discounting documentation and set `COOLDOWN_DAYS`. If it can't be confirmed, keep the variable but drop it as an instrument. |
| Genre nest | First listed genre among {Action, Adventure, Indie, Casual, RPG, Strategy, Simulation}; anything else → `Other` | Ignore labels such as "Free to Play" and "Early Access" |
| Game age | Months since release date | Parse dates like `21-Dec-17` |
| Cumulative review score | Running sum of positive reviews / running sum of all reviews, up to the previous month | Use the previous month to avoid using the outcome to explain itself |
| Quantity *q<sub>jt</sub>* | New reviews in month *t* (positive + negative) | Proxy for purchases. Game fixed effects absorb the review-to-sales ratio. |
| Months used | Full months only: **2019-05 to 2020-07** (15 months) | April 2019 and August 2020 are partial |
| Transaction price *p<sub>jt</sub>* | Average of `Finalprice` over the days in the month | Also keep the share of days discounted and the max depth |
| Market size *M<sub>t</sub>* | Steam monthly active users (Valve's published figure for the period; cite it) | Sensitivity check at 0.5× and 2× |

### 3.3 Outputs (`output/panels/`)
- **`game_day.parquet`**, one row per game and day (2019-04-07…2020-08-12): `appid, date, list_price, final_price, discount, on_discount, spell_id, in_sale_window, sale_window_id, cooldown_eligible, players_mean, players_max`.
- **`game_month.parquet`**, one row per game and month (2019-05…2020-07):
  - quantity and price: `appid, month, q_reviews, q_up, q_down, price_avg, list_price, share_days_disc, max_depth`;
  - characteristics: `age_months, cum_score_prev, nest, publisher, in_sale_month (any sale window in the month)`;
  - instruments (built in Phase 4, or here): rival counts, discounted rival counts, and rival review-score sums and averages within nest-month.
- **`spells.parquet`** and **`sale_windows.csv`**.
- **`data_dictionary.md`**, documenting every column.
- **`build_report.json`**: row counts, number of games, missing-data counts, and the number of zero-review game-months.

### Checks (must pass)
- 1,512 games in prices; 494 days; share of game-days discounted ≈ 0.159; 13,297 spells; median depth 70%. These are the pilot's numbers; differences need an explanation.
- The 6 sale windows are found.
- Each panel has a unique key, so no duplicate (appid, date) or (appid, month) rows.
- Report the share of game-months with zero reviews; this decides the zero handling in Phase 4.

**CHECKPOINT A:** report the checks, the cool-down rule finding, and the zero-review share. The team confirms the sample (paid games only? drop games released after May 2019?) before Phase 3.

---

## 4. Phase 3: Event study (`03_event_study.py`)

**Goal:** the causal timing and size of the player response to discounts.

**Design: a stacked event study, one stack per platform sale.**
- **Treated:** games discounted on the sale's first day.
- **Controls:** games *not* discounted at any time from 14 days before to 21 days after the sale start.
- **Window:** event days −14 to +21. Drop games missing more than 10% of player days in the window.
- **Outcome:** `log(players_mean + 1)`.
- **Model**, run on the stacked data with game×stack fixed effects and calendar-day×stack fixed effects:
  `y = Σ_k β_k · 1[event day = k] · treated + FE`.
  Omit k = −1. Cluster standard errors by game.
- **Second design:** publisher-timed clean events (spells starting outside sale windows), matched to not-yet-treated games on the same calendar days.
- **Heterogeneity:** depth bins (1–24, 25–49, 50–74, 75+), nest, game age (under 1 year, 1–3 years, over 3), and pre-period player level.

**Outputs (`output/event_study/`):**
- `coefs_platform.csv`, `coefs_publisher.csv` and `heterogeneity.csv`;
- event-study figures with 95% confidence bands;
- `summary.json` with the first-week average effect, the pre-trend joint F-test p-value, and N.

**Checks:**
- The pre-period coefficients are jointly insignificant, or if not, the result is reported honestly.
- Results are directionally consistent with the pilot: platform sales about +36% in the first week, publisher-timed about +61%.
- Effects decay toward zero by day +21.

---

## 5. Phase 4: Demand estimation (`04_demand.py`)

**Goal:** the price coefficient α and nesting parameter λ, plus elasticities.

**Model** (Berry 1994, following the Class 20 nested logit specification):
`ln s_jt − ln s_0t = x_jt β − α p_jt + λ ln s_{j|g,t} + μ_j + ξ_jt`
- `s_jt = q_jt / M_t`, `s_0t = 1 − Σ_j s_jt`, and `s_{j|g,t} = s_jt / Σ_{k∈g} s_kt`.
- `x`: age (or age bins), `cum_score_prev`, a holiday indicator (December), and nest dummies if game fixed effects are not used.
- **Game fixed effects μ_j:** demean every variable within game (left-hand side, price, ln s_{j|g}, x and the instruments), then run IV on the demeaned data with `linearmodels` (`IV2SLS`, then `IVGMM`). That's the approach from the Class 20 lab.
- **Zeros:** baseline drops zero-review game-months. As robustness, use a pseudo-count of 0.5 reviews. **Report both.**
- **Price endogeneity:** price and ln s_{j|g,t} are endogenous.

**Instruments (build each, report its first stage):**
1. `in_sale_month` × pre-determined characteristics: the game's age at the start of the sample, and its typical discount depth from spells *before* the month. Valve sets the timing.
2. Cool-down eligibility (share of eligible days in the month), if Checkpoint A confirmed the rule.
3. Rival characteristics within nest-month (BLP-style):
   - number of rival games;
   - number of rivals on discount;
   - sum and mean of rival `cum_score_prev`;
   - mean rival age.
   "Rival" means another publisher's games in the same nest and month.

**Specifications to run (save each):**
- (a) OLS logit;
- (b) 2SLS logit;
- (c) 2SLS nested logit;
- (d) GMM nested logit;
- (e) (c) plus month fixed effects. This uses only cross-game variation and is the main check for the holiday-demand exclusion threat.
- (f) (c) with market size at 0.5× and 2×;
- (g) (c) on the pre-COVID sample (to Feb 2020);
- (h) (c) with the pseudo-count zeros.

**Diagnostics to report:** first-stage F-statistic and partial R² for each endogenous variable, Hansen J test, N, number of games.

**Validity rules:** **α > 0** (price lowers demand) and **0 ≤ λ < 1**. Anything else means the design is broken. Diagnose it the way the Class 20 lab did: change one thing at a time. Do not report a broken model as a headline result.

**Elasticities:** `e_jt = −α p_jt [1/(1−λ) − λ/(1−λ) s_{j|g,t} − s_jt]`. Report the mean, median and distribution, by nest, age bin and price tier.

**Outputs (`output/demand/`):**
- `results_<spec>.json`, plus a combined `results_table.csv` (coefficients, standard errors, diagnostics);
- `elasticities.parquet`;
- figures: first-stage scatter, elasticity distribution, and elasticities by nest.

**CHECKPOINT B:** present specifications (a)–(h) side by side. **The team chooses the headline model**, with reasons, and logs it in `DECISIONS.md`. Cross-check the implied response with the event study: a 50% discount on the headline model's elasticity should imply a quantity response comparable to the review response around discounts.

---

## 6. Phase 5: Revenue-maximizing discount (`05_optimal_discount.py`)

**Logic:**
- Marginal cost is about zero, and Valve's share is proportional, so maximizing revenue is the same as maximizing profit.
- The optimum sets the own-price elasticity to −1:
  `p*_j = 1 / (α [1/(1−λ) − λ/(1−λ) s_{j|g} − s_j])`, which is approximately `(1−λ)/α` when shares are tiny.
- Solve it numerically per game with the full share expressions; recompute shares at the new price for that game, holding others fixed.

**Compute:**
- the optimal price and implied optimal discount `1 − p*/list_price` per game;
- compared with the actual average discount depth in sale months;
- the revenue at the actual price versus at p\*, as a percentage gain;
- aggregates by nest and age bin.

**Extensions** (do if time allows, otherwise discuss):
- Multi-product publishers: maximize joint revenue across a publisher's games in a nest, which accounts for cannibalization.
- Sensitivity to α and λ at ±1 standard error.

**Outputs:** `output/optimal/optimal_by_game.parquet`, `summary_by_nest.csv`, and figures (optimal vs actual discount, revenue left on the table).

**Interpretation guardrail:** this is a **static** model. Buyers who wait for sales make discounts look more effective than they are, so state the direction of that bias in the report.

---

## 7. Phase 6 (optional): Predicting the lift (`06_predict_lift.py`)

- **Outcome:** first-week player lift per clean discount event, from Phase 3.
- **Features:** depth, sale context, nest, age, cumulative score, tags (top 30 as dummies), list price, pre-period player level.
- **Models:** LASSO and gradient boosting.
- **Test set:** train on events before Summer 2020; test on Summer 2020.
- **Report:** out-of-sample R² and MAE, and the top features.

Skip this phase if Phases 3–5 run late; the project meets the brief without it.

---

## 8. Phase 7: The report (`07_build_report.py` → `report/final_report.pdf`)

**Build:**
- **Main path:** `reportlab` (pure Python, works on the cluster). Produce a PDF of 10–14 pages, with figures inserted from `output/`. All numbers are read from `output/*.json` and `*.csv`; none are typed by hand.
- **Alternative (nicer typography):** write `report/final_report.html` in the proposal's style and print it to PDF on a laptop with Edge:
  `msedge --headless=new --no-pdf-header-footer --print-to-pdf=final_report.pdf final_report.html`.

**Outline:**
1. **Abstract** (5–6 sentences): question, data, design, headline elasticity, optimal versus actual discount, revenue at stake.
2. **Question and decision:** who decides, and what is at stake.
3. **Data:** sources, panels, the quantity proxies, and sample construction (with counts).
4. **Descriptive facts:** discount frequency and depth; the sale calendar (Figure 1); event-study pictures.
5. **Event study:** design, results, pre-trends, heterogeneity.
6. **Demand model:** specification, instruments, first stages, results table for (a)–(h), headline choice and why.
7. **Elasticities and the optimal discount:** by nest and age; revenue left on the table.
8. **Prediction** (if done).
9. **Threats to validity:** endogeneity, holiday demand, proxies, COVID, sample, dynamics. For each, what was done and what remains.
10. **Recommendations:** concrete advice to a publisher, and to Valve.
11. **Appendix:** `DECISIONS.md` log, the data dictionary, robustness tables.

**Checks:**
- Every figure has a caption explaining what it shows and how to read it.
- Every number matches an output file. Spot-check 10 numbers.
- Limitations are stated plainly.

**CHECKPOINT C:** the team reads the draft and agrees the story before the slides are built.

---

## 9. Phase 8: The presentation (`08_build_slides.py` → `slides/`)

**Format:** 15 minutes plus Q&A. **Every team member presents a part.** Present from the submitted file.

**Build:**
- `python-pptx` → `slides/steam_discounts.pptx`, which is editable.
- Export to PDF on a laptop (PowerPoint: File → Export → PDF) → `slides/steam_discounts.pdf`.
- Submit both.
- Slides use the same colors as the charts; one message per slide, written as the slide title.

**Slide plan (about 13 slides):**

| # | Slide (title = the takeaway) | Content | Time |
|---|---|---|---|
| 1 | Do Steam discounts pay off? | Title, team, one-line answer | 0:30 |
| 2 | Publishers discount constantly and deeply | Median of 9 discounts per game at 70% off; the decision at stake | 1:00 |
| 3 | Why the obvious regression is wrong | Endogenous timing; publisher-timed vs platform discounts | 1:00 |
| 4 | Data: 1,512 games, 16 months, three proxies | Sources, panel sizes, the quantity problem | 1:00 |
| 5 | Valve's calendar gives us variation | Figure 1: the sale windows | 1:00 |
| 6 | Players jump after discounts start | Event study, both designs | 1:30 |
| 7 | Deeper discounts, bigger response | Depth gradient | 1:00 |
| 8 | Demand model and instruments | Nested logit equation, instruments, first-stage strength | 1:30 |
| 9 | How price-sensitive are Steam buyers? | Headline α, λ, elasticity distribution by genre | 1:30 |
| 10 | Typical discounts vs the revenue-maximizing discount | Optimal vs actual, by genre and age | 1:30 |
| 11 | What it's worth | Revenue left on the table; who over- or under-discounts | 1:00 |
| 12 | What could be wrong | Threats and what we did about them | 1:00 |
| 13 | Recommendations | 3 bullets for publishers, 1 for Valve | 1:00 |
| — | Appendix slides | Robustness table, first stages, data details (for Q&A) | — |

**Rehearse:** one timed run with all members; cut to 14:30. Prepare answers for the likely questions: instrument validity, players versus purchases, why monthly data, COVID, dynamic demand.

---

## 10. Phase 9: Submission package

**Folder `submission/`** (zip it as `MGT634_FinalProject_Steam_<team>.zip`):
```
submission/
  README.md                 # what this is, how to run it in order, runtime, where data goes
  requirements.txt          # from pip freeze
  01_download.py  01_download.sbatch
  02_build_panels.py  03_event_study.py  04_demand.py  05_optimal_discount.py  [06_predict_lift.py]
  07_build_report.py  08_build_slides.py
  output/panels/*.parquet   # small derived panels; the raw data is too large, so 01_download.py re-fetches it
  output/**/  (results, figures)
  report/final_report.pdf
  slides/steam_discounts.pptx  slides/steam_discounts.pdf
  DECISIONS.md  data_dictionary.md
```

**README must include:**
1. One-paragraph summary.
2. Setup (Section 1 of this runbook).
3. How to run each script in order, with expected runtimes.
4. Data sources and licenses, citing the Mendeley dataset (CC BY 4.0) and noting Steam terms.
5. Where each figure and table in the report and slides comes from.

**Final checks before 10 Dec:**
- [ ] A clean run on a fresh copy (`02` → `08`) reproduces the report numbers.
- [ ] The zip opens and contains everything listed above, and its size is reasonable (no raw data).
- [ ] The slides PDF opens; the presenter order is agreed.
- [ ] Submit on Canvas in the Final Project assignment (a human does this step). If no assignment exists, follow the professor's instructions.
- [ ] Every member can explain every part (the brief requires it).

**Brief requirements map:**

| Brief asks for | Where it's met |
|---|---|
| Clear question | Report §2, slides 1–3 |
| Data work | Phases 1–2, report §3 |
| Credible analysis, two or more methods | Event study (quasi-experimental), IV and nested logit (demand estimation), optimization, [prediction] |
| Interpretation | Report §7–10, slides 9–13 |
| Slides and a code/data folder with README | Phases 8–9 |

---

## 11. Timeline and checkpoints

| Date | Milestone |
|---|---|
| 18–19 Nov | Phase 1 done (the scrape runs about 2 hours as a batch job) |
| 24 Nov | Phase 2 done → **CHECKPOINT A** |
| 28 Nov | Phase 3 done |
| 2 Dec | Phase 4 done → **CHECKPOINT B** (headline model) |
| 4 Dec | Phase 5 done (Phase 6 if time allows) |
| 7 Dec | Report draft → **CHECKPOINT C** |
| 8 Dec | Slides built; rehearsal |
| 9 Dec | Submission package checked |
| **10 Dec** | **Submit before class; present on 10 or 15 Dec** |

## 12. If something goes wrong

| Problem | Fallback |
|---|---|
| Steam rate-limits (HTTP 429) | `--sleep 2`, rerun later; resumable |
| Too many zero-review months | Aggregate to two-month or quarterly markets for the demand model; keep the daily event study |
| Instruments weak (first-stage F < 10) | Report it; lead with the event study; use LIML; present demand results as suggestive |
| λ outside [0, 1) or α ≤ 0 | Diagnose one change at a time (as in the Class 20 lab); fall back to plain logit with the most credible instruments |
| Part1 player file too slow to process | Use Part2 (hourly, 766 paid games) for the event study and note the scope |
| Running late | Drop Phase 6; keep Phases 3–5; simplify the multi-product extension to a discussion |
