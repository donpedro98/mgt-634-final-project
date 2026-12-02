# Steam discounts project: Iteration 2 runbook

**MGT 634 Final Project: "Do Steam Discounts Pay Off?"**
This file continues `STEAM_PROJECT_RUNBOOK.md`. That file took the project from scraping to a first report draft (Phases 1–7, done 18 Nov 2026). That work is **Iteration 1**. This file is **Iteration 2**: it adds new data and stronger analysis on top of Iteration 1, before the slides are built (runbook Phases 8–9).
Written 19 Nov 2026. Deadline: all materials before class on **Thu 10 Dec 2026**.

**Iteration 2 builds on Iteration 1; it does not replace it.**
- Iteration 1 is frozen, read-only, in `iterations/iter1_2026-11-18/`, which holds 154 files and a `MANIFEST.sha256`.
- The same files also stay in place in the live folder, unchanged.
- Iteration 2 only **adds**: new scripts, new output folders, new report versions, and appended log entries.
- Every Iteration 2 result is reported next to the Iteration 1 result it revises, so the story shows how the analysis moved.
- The iteration history is kept in `ITERATIONS.md`.

---

## 0. How to use this file

**To run it with Claude Code** (a session opened in this folder on the cluster), say:

> Read `IMPROVEMENTS_RUNBOOK.md` and execute it starting at Step I*N*. Follow the ground rules. Stop at every **CHECKPOINT** and report the results before continuing.

A team member can also follow the steps by hand; every step names its script, inputs, outputs and checks.

**No ITAD needed:** only Step I10 uses IsThereAnyDeal, and it is blocked until ITAD approves. Every other step uses free Steam endpoints that were tested from the cluster on 19 Nov, or data already in `output/`.

**Ground rules** (the same as the main runbook, plus two):
1. **Never delete, move or overwrite an Iteration 1 file.** This covers everything listed in `iterations/iter1_live_files.sha256`. Never write inside `iterations/iter1_2026-11-18/`. The only Iteration 1 file that may change is `DECISIONS.md`, and only by **appending**. Every new result goes to a new folder or a new `_v2`/`_v3` name.
2. **Code** goes in this folder. **Raw data** goes in `/gpfs/scratch60/$USER/steam_data`. **Derived results** go in `output/`.
3. **Scrape politely:** about 1 request per second. **No SteamDB scraping.** **No IsThereAnyDeal data** until ITAD approves our use in writing (see I10).
4. **Record every judgment call** in `DECISIONS.md` under a new heading, `## Improvements (from 19 Nov 2026)`, using the same D/E/F style.
5. **Stop at each CHECKPOINT**; the team decides.
6. **Every number in the slides comes from a file in `output/`.**
7. **New (copy, then extend):** never edit scripts 01–07. To extend one, copy it to a `_v2` name (for example `03_event_study.py` → `03_event_study_v2.py`) and add the new options there, with defaults that reproduce Iteration 1. Before using a `_v2` script, run it with defaults into a scratch folder (for example `output/_repro_check/03/`). Confirm that its numbers match the Iteration 1 outputs, and log the check in `DECISIONS.md`.
8. **New (check support):** every counterfactual must stay inside the range of price changes observed in the data. Anything outside it is labelled as extrapolation, or left out.
9. **New (integrity check):** at the start of every session and at every CHECKPOINT, run this from the project folder:
   ```bash
   sha256sum -c iterations/iter1_live_files.sha256 --quiet
   ```
   The only failure allowed is `DECISIONS.md` (appended). Any other failure means an Iteration 1 file changed. Stop, and restore that file by copying it from `iterations/iter1_2026-11-18/` (with the team's OK).
10. **New (iteration log):** after each step, add a dated entry to `ITERATIONS.md` with three parts: what changed, the new output folder, and how the result compares with Iteration 1.
**Environment:** `module load python/3.11.11-wepq && source ~/venvs/steam/bin/activate`. Batch jobs use `sbatch --job-name=<x> run_py.sbatch <script.py> <args>` (partition `mbacourse`, 4-hour limit). New packages: `pip install pyfixest`, then `pip freeze > requirements.txt`.

**Inputs that already exist** (do not rebuild):
- `output/panels_v2/`: `game_day`, `game_month`, `spells`, `games`, `players_daily`, `sale_windows.csv`, `cooldown_gaps.csv`.
- `output/event_study/`, `output/demand/`, `output/demand/event_alpha/`, `output/optimal_v2/`, `output/prediction/` (`events.parquet` holds the first-week lift for each of the 10,668 clean events).

---

## 1. Where the project stands: Iteration 1 (frozen; the baseline to beat)

| Model | Result (from `output/`) | Main weakness |
|---|---|---|
| Stacked daily event study, log players | First week: platform sale **+22.9%**, publisher-timed **+58.7%**; depth gradient rises steadily | Pre-trends rejected (p = 0.0002 / 0.005); players count active owners, not sales; publisher discounts may coincide with game updates |
| Nested logit with IV (16 specifications) | Only 2 pass α > 0 and 0 ≤ λ < 1, both with α n.s.; Hansen J rejects everywhere | Failed; keep as "what we tried" |
| Monthly event study for α (2SLS ratio) | **α = 0.137** (SE 0.018), F = 171, pre-trend p = 0.88, J p = 0.0002 | 116 of 151 events fall in Nov 2019 or May 2020; window stops at month +1 while price is still down $3.54 |
| Plain logit, optimal price | p\* ≈ 1/α = **$7.30 for every game**; median optimal discount 51% vs actual 61% | The price-tier pattern is forced by the model; revenue gains for $20+ games are extrapolation |
| Prediction of the lift | Gradient boosting out-of-sample R² = 0.11 | Fine as it is |

**What the improvements fix:**
- No sales-based quantity measure (Kevin's main comment).
- No net-of-pull-forward test of "pays off".
- A single dollar α that forces the same optimal price on every game.
- Untested confounds in the publisher design.

---

## 2. Steps, in priority order

| Step | What | New script → output | Priority | Target |
|---|---|---|---|---|
| I1 | Download Steam's weekly top-sellers chart (2019–2020) | `10_download_topsellers.py` → scratch + `output/topsellers/` | **must** | 20 Nov |
| I2 | Revenue-rank event study | `11_topsellers_event_study.py` → `output/topsellers_es/` | **must** | 24 Nov |
| I3 | Steam news/updates confound check | `12_download_news.py`, then `03_event_study_v2.py` → `output/event_study_news/` | **must** | 24 Nov |
| I4 | Net payoff: monthly event study to month +3, revenue proxy | `13_payoff_event_study.py` → `output/payoff/` | **must** | 26 Nov |
| I5 | Heterogeneous price response; optimum within support | `04c_alpha_event_study_v2.py` + `05_optimal_discount_v2.py` → `output/demand/event_alpha_v2/`, `output/optimal_v3/` | **must** | 30 Nov |
| I6 | Cool-down bunching (rule-timed events) | `14_rule_timed_events.py` (+ `03_event_study_v2.py`) → `output/rule_timed/` | should | 30 Nov |
| I7 | Event-study fixes (reference period, matching on trends) | `03_event_study_v2.py` → `output/event_study_v2/` | should | 1 Dec |
| I8 | Discount fatigue | `15_saturation.py` → `output/saturation/` | should | 1 Dec |
| I9 | Rival spillovers | `16_spillovers.py` → `output/spillovers/` | could | 2 Dec |
| I10 | IsThereAnyDeal price histories | blocked until ITAD approves | blocked | — |
| I11 | Live daily panel to 10 Dec | `17_live_panel.py` | could; only if started by 21 Nov | — |
| I12 | Literature search | `LITERATURE.md` | **must** (Kevin asked) | 26 Nov |

**CHECKPOINT D** follows I1 and I3. **CHECKPOINT E** follows I2, I4 and I5. After E, update the report (`07_build_report.py`, new version) and continue with Phase 8 (slides) in the main runbook.

---

## 3. Step I1: weekly top-sellers chart

**Why:** Steam does not publish sales. Its weekly Top Sellers chart is the closest public measure: our understanding is that Valve ranks it by gross revenue (**CHECKPOINT D: confirm** from the wording on `store.steampowered.com/charts/topselling`). It is the sales-based measure Kevin asked for.

**Endpoint (tested 19 Nov 2026, no key needed):**
```
GET https://api.steampowered.com/IStoreTopSellersService/GetWeeklyTopSellers/v1/
    ?input_json={"country_code":"US","context":{"language":"english","country_code":"US"},
                 "page_start":0,"page_count":100,"start_date":<unix seconds>}
```

**Findings from the 19 Nov test:**
- Each week returns exactly **100 ranks**; asking for more returns 101 at most, so the chart is the top 100 only.
- The history goes back to at least the week of **2019-01-08**.
- Each rank has `rank, appid, last_week_rank, consecutive_weeks` and an `item` block.
- The `item` price fields (`best_purchase_option`) show **today's** price, not the price that week: **do not use them.**
- The list includes hardware (Steam Deck) and bundles. Keep the rows; flag them with `in_sample = appid in games.parquet`.
- **Coverage:** 55 of our 1,507 games in the 2019-07-02 week (Summer Sale) and 40 in the 2019-09-10 week.

**Script `10_download_topsellers.py`:**
- **Weeks:** every Tuesday from 2019-01-01 to 2020-09-01, as UTC midnight timestamps. Steam's weeks start on Tuesday; the response echoes `start_date`. Record it and assert there are no duplicate weeks.
- **Optional:** `--through 2026-11-17` extends the download to today, for use with ITAD prices if they are approved.
- **Raw output:** one JSON per week in `/gpfs/scratch60/$USER/steam_data/steam/topsellers/US_<YYYY-MM-DD>.json`.
- **Behaviour:** resumable (skip weeks already downloaded); 1-second sleep; stdlib only, like `01_download.py`.
- **Panel output:** `output/topsellers/weekly_ranks.parquet` with columns `week_start, appid, rank, last_week_rank, consecutive_weeks, in_sample, item_type, name`. Also `output/topsellers/coverage.json`: weeks, rows, distinct in-sample games, in-sample game-weeks, and the share of in-sample discount spells that start while the game is in the top 100.

**Checks:** about 87 weeks; 100 rows per week; ranks 1–100 unique within each week; at least 100 distinct in-sample games across the period (if fewer, report the count at CHECKPOINT D).

---

## 4. Step I2: revenue-rank event study

**Question:** when a game starts a discount, does its **revenue** rise relative to other games, net of the lower price? Does it fall below its usual level in the weeks afterwards (pull-forward)?

**Sample:**
- The **universe** is the in-sample games that appear in the top 100 at least 4 times in 2019-05..2020-07.
- Build a balanced game × week panel over that universe.
- `rank = NaN` when the game is outside the top 100; treat that as rank 101 (censored).

**Outcomes:**
1. `top100 = 1[rank ≤ 100]`. This is the main outcome; it does not depend on how ranks are converted to revenue.
2. `neg_log_rank = −log(min(rank, 101))`. If revenue follows a Pareto curve in rank (Chevalier & Goolsbee 2003), log revenue = c − b·log(rank), so this outcome is proportional to log revenue. Report it with b = 1 and note the assumption.

**Events:**
- **Publisher-timed:** clean custom spells in `spells.parquet` (`custom & clean`), assigned to the week containing `start`.
- **Platform:** the first week of each of the 6 sale windows.
- **Treated:** has the event in week 0; no discount in weeks −4..−1.
- **Controls:** universe games with no discount day in weeks −4..+6.
- **Window:** weeks −4 to +6; reference week −1.
- **Model:** stacked regression, `y = Σ_k β_k · treated · 1[week = k] + game×stack FE + week×stack FE`, SEs clustered by game. Use `pyfixest.feols`.

**Report:**
- The paths of β_k for both designs.
- The average over weeks 0–1 (the discount is running).
- The average over weeks +2..+6 (the hangover).
- A test that the hangover is zero.
- Depth bins (< 50%, ≥ 50%) if there are at least 30 events per bin.

**How to read it:**
- If `top100` and `neg_log_rank` rise in weeks 0–1, revenue rose relative to peers despite the price cut.
- If they fall below 0 in weeks +2..+6, the discount pulled sales forward.
- In platform sales almost everyone discounts, so the platform comparison is between discounted and undiscounted games during the sale. Label it that way.

**Outputs:** `coefs_publisher.csv`, `coefs_platform.csv`, `summary.json`, and figures (one panel per design, in the main runbook's chart style).

---

## 5. Step I3: game updates as a confound

**Why:** the publisher-timed peak (+77% on day 3) could come from a patch or announcement launched together with the discount.

**Endpoint (tested 19 Nov 2026, no key):** `GET https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=<id>&count=100&enddate=<unix>&maxlength=1`. The test returned 2019 posts for Portal 2 with `feedlabel: "Product Update"` and `feedname: "steam_updates"`.

**Script `12_download_news.py`:**
- **Paging:** for each of the 1,507 games, page backwards with `enddate` from 2020-09-01 until the oldest post is before 2019-03-01.
- **Raw output:** `steam_data/steam/news/<appid>.json`.
- **Panel output:** `output/news/news_items.parquet` with columns `appid, date, feedlabel, feedname, is_external_url, title`.
- **Flags:**
  - `is_update`: `feedname == "steam_updates"` or `feedlabel` contains "Update", or the title matches `/update|patch|hotfix/i`.
  - `is_announcement`: any non-external post by the developer.

**Analysis:**
- Create `03_event_study_v2.py` as a copy of `03_event_study.py` (rule 7) and add `--exclude-news <parquet> --news-days 7`. The flag drops publisher events with an `is_update` post within ±7 days of the start; the default is off. Run the reproduction check first.
- Run with `--out output/event_study_news/`.
- Also report the share of publisher events that have an update within ±7 days, against the same share for control games on the same days.

**CHECKPOINT D** (after I1 and I3). Report:
- The revenue-ranking wording on Steam's chart page (from a team member's browser).
- Top-seller coverage.
- The share of publisher events that coincide with updates.
- The first-week effect with and without them.

---

## 6. Step I4: net payoff (pull-forward)

**Why:** the title question is whether discounts *pay off*. That means the extra sales during the discount minus the sales lost before (buyers waiting) and after (buyers who would have paid full price later).

**Script `13_payoff_event_study.py`.** Start from the design of `04c_alpha_event_study.py`, but write a new file so that 04c stays unchanged:
- **Stacks:** one per event month m. Treated: a clean custom spell starts in m, with no discount day in m−3..m−1. Controls: no discount day in **m−3..m+3**.
- **Window:** months −3..+3, reference −1. Event months are therefore limited to 2019-08..2020-04. Log the number of events per month.
- **Outcomes:**
  1. Reviews in levels with **Poisson pseudo-maximum likelihood** (`pyfixest.fepois`), which keeps zero-review months.
  2. A revenue proxy `R_upper = price_avg × q_reviews`.
  3. A lower bound `R_lower = list_price × (1 − max_depth/100) × q_reviews`, which values all of the month's units at the lowest price.
  4. The price path, so readers can see whether the price stays low after month 0.
- **FE and SEs:** game×stack and month×stack FE; SEs clustered by game.
- **Net payoff:** NP = Σ_{k=0..3} (exp(β_k) − 1), expressed in baseline months of revenue, with a 95% CI from a 500-draw bootstrap clustered by game (seed 634). Report it for `R_upper` and `R_lower`.

**Robustness:**
- Drop event months 2019-11 and 2020-05.
- Drop the COVID months (events from 2020-03 onwards).
- Require no new discount in m+1..m+3 for treated games (state that this conditions on post-treatment behaviour).

**Outputs:** `output/payoff/coefs_*.csv`, `summary.json`, a figure (reviews and the revenue proxy by month, with the price path).

---

## 7. Step I5: heterogeneous price response, and an optimum within the data's support

**Why:** with one α in dollars, the optimal price is 1/α for every game, so the finding "cheap games over-discount" follows from the model.

**(a) Robustness of the headline α.** Copy `04c_alpha_event_study.py` to `04c_alpha_event_study_v2.py` (rule 7) and add flags there:
- `--drop-months 2019-11,2020-05` (run each month alone, then both);
- `--clean-months 2` (default 3) to get more events.

Write to `output/demand/event_alpha_v2/<variant>/`.

**(b) α by list-price tier.** Add `--by-tier` with tiers < $10, $10–20, ≥ $20 (3 tiers, so each has enough events). Report α, SE, F and events per tier. If any tier has F < 10, report it and merge tiers.

**(c) A percentage specification.** Add `--price-spec log`. The second stage becomes `log reviews` on `log price_avg`, so the coefficient is an elasticity ε that is the same in percentage terms at any price level. Run it pooled and by tier.

**(d) Optimum (`05_optimal_discount_v2.py --alpha-by-tier <json> --support-only`, a copy of `05_optimal_discount.py` per rule 7) → `output/optimal_v3/`.**
- Use the tier-specific α.
- Constrain the recommended price change to the observed support: the 5th–95th percentile of monthly price changes among the event-study treated games, by tier.
- **Headline counterfactuals:** the revenue change if each game's sale depth moves by −20, −10, +10 and +20 points from its actual depth.
- Keep the unconstrained optimum only as a labelled appendix column.

**CHECKPOINT E** (after I2, I4 and I5). Lay out, side by side:
- the revenue-rank event study;
- the net payoff;
- α by tier and the leave-one-month-out results.

The team chooses the headline answer to "do discounts pay off?" and which optimum to show.

---

## 8. Step I6: rule-timed discounts (cool-down bunching)

**Why:** 358 custom spells restart exactly 42 discount-free days after the previous one, the first day Valve's 6-week rule allowed. Their timing is set by the rule rather than by a demand shock, so they are the closest thing to random timing in the publisher design.

**Script `14_rule_timed_events.py`:**
- From `cooldown_gaps.csv`, define `rule_timed = next_custom & gap_days ∈ {42}`. Also produce a version with {41, 42, 43}, because the exact definition of `gap_days` matters; check the spike in the gap histogram and log the definition.
- Join to `spells.parquet` on (appid, next_start).
- Run the daily publisher design on rule-timed events only, using `03_event_study_v2.py` with a new `--event-filter <parquet>` flag (default off) → `output/rule_timed/`.
- Compare the first-week effect with all publisher events, and with events in which the gap is ≥ 60 days (timing chosen freely).
- Placebo: compare pre-period players of rule-timed events with those of other events.

---

## 9. Step I7: event-study fixes

Add these flags to `03_event_study_v2.py` (defaults off; never to `03_event_study.py`), and write to `output/event_study_v2/`:
- `--ref-window -7,-2`: normalise to the average of days −7..−2 instead of day −1. The current pre-trend rejection is mostly a dip on day −1, consistent with buyers waiting for the sale.
- `--match-on level,slope`: in the publisher design, choose the 5 nearest controls on the pre-period mean **and** the slope of log players over days −14..−1.
- Report the pre-trend F-test under each option. Keep the 18 Nov run as the reference.

---

## 10. Step I8: discount fatigue

**Why:** the IV diagnostics found that games that discount often and deeply gained fewer reviews in sale months, which suggests saturation. If so, it matters for publishers and for Valve's cool-down rule.

**Script `15_saturation.py`:**
- **Data:** `output/prediction/events.parquet` (first-week lift per clean event) joined to `spells.parquet`.
- **Regressors:**
  - number of the game's discount spells in the previous 180 days;
  - days since the previous spell;
  - the previous spell's depth.
- **Sample:** events on or after 2019-10-05, so that 180 days of history exist (the price data start 2019-04-07).
- **Specification:** lift ~ regressors + depth bins + platform-sale indicator + **game FE** + month FE; SEs clustered by game. With game FE the comparison is within a game: its later, more frequent discounts against its own earlier ones.

---

## 11. Step I9: rival spillovers (could)

**Question:** when a game discounts, do undiscounted rivals in the same genre (user-tag nest) lose players? If not, discounts grow the market; if so, part of the lift comes from rivals' players.

**Script `16_spillovers.py`:**
- **Panel:** game × day, restricted to games **not** on discount that day.
- **Regression:** `log(players + 1)` on the share of same-nest rival games starting a publisher-timed discount in the past 7 days, with game FE and day FE (the regressor varies by nest and day, so day FE do not absorb it), SEs clustered by game.
- **Placebo:** the same share computed for other nests.

---

## 12. Step I10: IsThereAnyDeal (UNBLOCKED 20 Nov 2026; carried out separately)

> **Update, 20 Nov 2026:**
> - ITAD approved our use (`docs/itad_approval_2026-11-20.md`).
> - I10 is carried out by **`ITAD_EXPANSION_RUNBOOK.md`** (steps X0–X7), possibly in a separate Claude session. **A session running this runbook should skip I10.**
> - That runbook logs to `DECISIONS_ITAD.md` and merges into `DECISIONS.md` and `ITERATIONS.md` at its CHECKPOINT G.
> - The text below is the original 19 Nov plan, kept for the record.

**Status (19 Nov 2026):**
- ITAD's API documentation says some endpoints need explicit approval and asks users to contact them.
- Our use (an academic project) is not personal use, so **no ITAD data may be downloaded until approval arrives in writing.**
- Danny is emailing them (draft in the chat of 19 Nov).
- Automated fetches of `docs.isthereanydeal.com` returned HTTP 403, so the terms must be read in a browser.

**If approved** (it unblocks these):
- **Prices for 2019–2026.** These pair with the top-seller chart (I1 with `--through`) to extend the revenue-rank event study well past 2020.
- **A natural experiment.** On 28 Mar 2022 Valve cut the cool-down from 6 weeks to 28 days (sources in `DECISIONS.md` D4). This would give a before/after comparison of discount frequency and per-discount lift: does a shorter cool-down produce more but smaller lifts?

Write `18_itad_history.py` only after approval. Store the approval email (as a PDF) in `docs/` and log it in `DECISIONS.md`.

**If no answer by 1 Dec:** drop I10 and say so in the "what we tried" slide.

**Alternatives checked on 19 Nov 2026** (none gives free, licensed daily prices after Aug 2020):
- **Mendeley `jxy85cr3th`**, "Steam Games Metadata and Player Reviews (2020–2024)", CC BY 4.0. It has 23,107 games released 2020+ and 4.5 GB of reviews, but only a price **snapshot**, no history. It is useful as review data if price histories arrive.
- **Mendeley `gyvf8m8pgk`**, "Steam Launch Lever Panel 2026", CC BY 4.0. It has week-1 revenue estimates for launches, derived from reviews and SteamSpy. There are no prices over time, it concerns launches rather than discounts, and its revenue is itself estimated from reviews (circular for us).
- **GG.deals API:** current prices and historical lows only, with no dated series; free use is for personal and hobby projects, the same roadblock as ITAD.
- **Hugging Face, GitHub and paid scrapers:** current snapshots only. **SteamDB:** price history pages exist, but its terms forbid scraping (ground rule 3).
- **Not covered:** Kaggle is poorly indexed by web search. A team member can search kaggle.com directly for "Steam price history"; check the licence of any hit before use.

---

## 13. Step I11: live daily panel (could; decide by 21 Nov)

**Endpoints (all tested 19 Nov 2026):**
- `appdetails?appids=<id>&cc=us&filters=price_overview` gives today's price and discount.
- `GetNumberOfCurrentPlayers?appid=<id>` gives current players; it can be polled hourly.
- `appreviewhistogram/<id>` includes a `recent` array: **daily** up/down review counts for the last 30 days.

**Limitation:**
- No seasonal sale falls before the deadline. The Autumn Sale moved to 1–8 Oct this year; the Winter Sale starts 17 Dec.
- So the panel only supports a publisher-timed replication with **daily** reviews.
- Run it only if it starts by 21 Nov; otherwise skip it.

**If run:**
- **Where:** a daily `sbatch` job (manual or scheduled), not a long-running process on the login node.
- **Sample:** the 1,507 games.
- **Output:** `steam_data/live/<date>/`.
- **Histograms:** pull them on 20 Nov and 9 Dec to cover 21 Oct – 9 Dec daily.

---

## 14. Step I12: literature search (Kevin's request)

Write `LITERATURE.md`, 8–15 entries, each with: citation, data, method, the finding that matters to us, and how our project differs. Verify every citation (title, authors, year, venue) on Google Scholar; do not include any paper that cannot be found. Starting points:
- **Temporary sales and consumer dynamics:** Hendel & Nevo (2006, *Econometrica*), on sales and consumers stocking up.
- **Video-game pricing to forward-looking buyers:** Nair (2007, *QME*).
- **Logit demand inversion:** Berry (1994, *RAND*).
- **Sales rank to quantity:** Chevalier & Goolsbee (2003, *QME*).
- **Search terms:** "Steam" with discount, sale, price, video game demand, digital distribution, reviews, "Boxleiter"; "intertemporal price discrimination durable goods"; "platform sales events".

---

## 15. After the improvements

1. **Logs:** append every new step and checkpoint to `DECISIONS.md`, and close the Iteration 2 entry in `ITERATIONS.md` with a one-paragraph summary of what changed relative to Iteration 1.
2. **Report:** write `07_build_report_v2.py`, a copy of `07_build_report.py`, to build `report/final_report_v7.pdf` (and later versions).
   - `final_report_v6.pdf` stays as the Iteration 1 report.
   - v7 keeps the Iteration 1 analyses. It adds sections for I2 and I4.
   - Where Iteration 2 revises a result (α, the optimum), v7 shows the Iteration 1 number next to the new one, with one sentence on why it changed.
   - The Iteration 1 plain-logit optimum stays in v7, labelled as the Iteration 1 model, next to the I5(d) result.
3. **No archiving:** leave every Iteration 1 file where it is. Superseded results are identified in `ITERATIONS.md`, not by moving files.
4. **Slides and submission:** continue with Phase 8 (slides) and Phase 9 (submission) in `STEAM_PROJECT_RUNBOOK.md`. The slide plan needs updating to the new story at CHECKPOINT E. Consider one slide on how the answer changed from Iteration 1 to Iteration 2; Kevin's brief rewards explaining what you tried and learned.
5. **Final check:** the integrity check (rule 9) passes before the submission zip is built.
5. **Data retention:** confirm the purge policy of `/gpfs/scratch60` (the raw data dates from 18 Nov). The README must explain how to rebuild the raw data with `01_download.py`, `10_download_topsellers.py` and `12_download_news.py`.
