# Steam discounts project: ITAD expansion runbook (2019–2026)

**MGT 634 Final Project: "Do Steam Discounts Pay Off?"**
This file carries out **Step I10** of `IMPROVEMENTS_RUNBOOK.md` (Iteration 2). That step was blocked until IsThereAnyDeal (ITAD) approved our use of its API. **ITAD approved on 20 Nov 2026** (record: `docs/itad_approval_2026-11-20.md`).

**Goal:**
- Extend the study from Apr 2019 – Aug 2020 to **Jan 2019 – Nov 2026**, using ITAD's Steam price histories.
- Re-run the sales-based (revenue-rank) and payoff analyses on about 7 years of data instead of 16 months.
- Use Valve's **28 Mar 2022 cool-down change** (6 weeks → 28 days) as a natural experiment.

Written 20 Nov 2026. Deadline: all materials before class on **Thu 10 Dec 2026**.

---

## 0. How to use this file

From a Claude Code session opened in the project folder on the cluster, say:

> Read `ITAD_EXPANSION_RUNBOOK.md` and execute it starting at Step X0. Follow its ground rules and the ground rules of `IMPROVEMENTS_RUNBOOK.md`. Stop at every **CHECKPOINT** and report results before continuing.

**Another Claude session may be running `IMPROVEMENTS_RUNBOOK.md` at the same time.** Rule E5 below keeps the two apart.

---

## 1. Ground rules

The rules in `IMPROVEMENTS_RUNBOOK.md` §0 all apply:
- never delete, move or edit an Iteration 1 file;
- copy a script to `_v2` instead of editing it;
- the integrity check `sha256sum -c iterations/iter1_live_files.sha256 --quiet` must pass, except for `DECISIONS.md`;
- every number comes from `output/`;
- counterfactuals stay within the range of the data;
- stop at each checkpoint.

Additional rules for this expansion:

**E1. API key: check it, keep it secret.**
- The key lives **only** in `~/.itad_key`. That file existed on 20 Nov 2026: mode 600, 40 bytes.
- Every ITAD script must start by running the key check in X0. **If the check fails, stop immediately and report "ITAD key missing or invalid". Do not look for a key elsewhere, do not ask for it in chat, and do not continue with any ITAD step.**
- Never print, log, copy or save the key.
  - Never write it into the project folder, `output/`, `DECISIONS*.md`, job logs or error messages.
  - Read it with `Path("~/.itad_key").expanduser().read_text().strip()`.
  - Before any URL is logged or raised in an exception, replace the key in it with `key=REDACTED`.
  - Never put it on a command line: `ps` and Slurm logs can expose it.

**E2. Stay within ITAD's public limits.**
- ITAD's reply set no specific limits, so we follow what its public documentation states (read in X0).
- Until X0 has found the documented limits, and in any case:
  - one request at a time, no parallel threads, at most **1 request per second**;
  - honour `Retry-After` and any rate-limit headers;
  - on HTTP 429, wait the stated time (or 60 s);
  - stop the run after 5 errors in a row.
- If the documentation states a stricter limit, use it.
- Log the limits used in `DECISIONS_ITAD.md`.

**E3. Keep the commitments in our request email** (`docs/itad_approval_2026-11-20.md`).
- **Non-commercial, academic use only.**
- **A one-time pull:** about 1,500 sample games plus the games in Steam's weekly top sellers, on the US Steam store. Re-runs only fill gaps (resumable); there are no repeated full pulls.
- **No redistribution of raw ITAD data.** Raw responses stay in scratch (`/gpfs/scratch60/$USER/steam_data/itad/`). Panels that contain ITAD prices are kept in `output/itad/panels/` and are **excluded from the submission zip**. The submission includes the code, aggregated results and figures. The README tells readers to use their own ITAD key.
- **Credit ITAD.** Every slide and report section that uses ITAD data names "IsThereAnyDeal (isthereanydeal.com)" as the price source.

**E4. Add only.** New scripts are numbered 18–24, and outputs go in `output/itad/...`.

**E5. Do not collide with the other session.**
- While a session running `IMPROVEMENTS_RUNBOOK.md` may be active (`squeue -u $USER` shows a `claude-*` job other than this one, or the team says so), do **not** edit:
  - `DECISIONS.md` or `ITERATIONS.md`;
  - any script numbered 10–17, or any `*_v2.py` created by that session.
- Log this work in **`DECISIONS_ITAD.md`** instead. It is merged into `DECISIONS.md` and `ITERATIONS.md` at CHECKPOINT G.
- The other session's scripts may be **run**, but must not be edited. To change one, copy it to a new name.

---

## 2. Steps

| Step | What | Script → output | Target |
|---|---|---|---|
| X0 | Preflight: key check, read ITAD docs and limits, test calls | `18_itad_preflight.py` → `output/itad/preflight.json` | 20–21 Nov |
| X1 | Extend weekly top sellers to Nov 2026 | `10_download_topsellers.py --through ... --skip-panel` (run as is) → `19_build_topsellers_long.py` → `output/itad/topsellers_2019_2026.parquet` | 21 Nov |
| X2 | Map Steam appids to ITAD game ids | `20_itad_lookup.py` → `output/itad/id_map.parquet` | 21 Nov |
| X3 | Download price histories (2019-01-01 to today) | `21_itad_history.py` → scratch `itad/history/` | 21–22 Nov |
| X4 | Build daily price, spell, sale-window and monthly panels | `22_build_itad_panels.py` → `output/itad/panels/` | 23 Nov |
| X5 | Validate ITAD against Mendeley (Apr 2019 – Aug 2020) | inside `22_...` → `output/itad/validation/` | 23 Nov |
| **CHECKPOINT F** | Coverage, validation, limits; team picks the sample | | 24 Nov |
| X6 | Extended revenue-rank and payoff event studies (2019–2026); α by tier | `23_itad_event_studies.py` → `output/itad/event_studies/` | 24–28 Nov |
| X7 | Cool-down change natural experiment (Mar 2022) | `24_cooldown_change.py` → `output/itad/cooldown/` | 26 Nov – 1 Dec |
| **CHECKPOINT G** | Results vs Iteration 1 and I2/I4/I5; merge logs | | 1–2 Dec |

---

## 3. Step X0: preflight (stop here if anything fails)

**Key check (`18_itad_preflight.py`, runs first in every ITAD script; put it in a shared helper `itad_common.py`):**
1. `~/.itad_key` exists, is a regular file, is not empty after `strip()`, and has mode `600`. If the mode is wider, stop and report; do not chmod it yourself.
2. Make one test request (the Steam-appid lookup for appid 620, Portal 2; see below).
   - **HTTP 200** with a game found: the key works.
   - **401/403:** stop with "ITAD key missing or invalid".
   - **Any other failure:** stop and report the status code (with the key redacted).
3. Write `output/itad/preflight.json` with: timestamp, key-file mode, key length, test status, endpoints confirmed, limits found. **Never the key itself.**

**Read the API documentation, then confirm the endpoints.**
- Try `https://docs.isthereanydeal.com/` and its OpenAPI specification.
- Automated fetches of the docs site returned HTTP 403 on 19 Nov. If that happens again, **do not work around it** (no browser user-agent spoofing). Instead, stop and ask Danny to paste the relevant documentation sections: authentication, rate limits, terms, the lookup and history endpoints.
- What we expect, **to be confirmed against the docs and a test call before use:**

  | Purpose | Expected endpoint |
  |---|---|
  | Base URL | `https://api.isthereanydeal.com`; the key goes in the `key` query parameter |
  | Steam appid → ITAD id (bulk) | `POST /lookup/id/shop/61/v1`, body `["app/620", ...]` → `{"app/620": "<itad id>", ...}`. Steam's shop id is expected to be **61**. |
  | Steam appid → ITAD id (one at a time) | `GET /games/lookup/v1?key=...&appid=620` |
  | Price history | `GET /games/history/v2?key=...&id=<itad id>&country=US&shops=61&since=2019-01-01T00:00:00Z` → a log of price changes, each with a timestamp, shop, price, regular price and cut (%). |

- Record in `DECISIONS_ITAD.md`:
  - the endpoints confirmed (or the alternatives found);
  - the documented rate limits;
  - any attribution or terms text;
  - how far back the history goes for the test game (does `since=2019-01-01` return 2019 entries?).

**Also run the Iteration 1 integrity check.**

**Stop and report to Danny if:**
- the key check fails;
- the history does not reach back to 2019;
- the documentation cannot be read and Danny has not yet pasted it.

---

## 4. Step X1: extend the weekly top sellers to Nov 2026

- The other session's downloader already supports this (checked 20 Nov). Run it **as is**:
  ```bash
  sbatch --job-name=ts_ext run_py.sbatch 10_download_topsellers.py --data /gpfs/scratch60/$USER/steam_data --skip-panel --through 2026-11-17
  ```
- **`--skip-panel` is required**, so that the other session's `output/topsellers/` panel is not rebuilt. If the script's options differ from this, read its `--help` and adapt without editing it.
- About 330 extra weeks at 1 request per second, roughly 6 minutes.
- **`19_build_topsellers_long.py`** reads all weekly JSONs (2019-01 → 2026-11) and writes `output/itad/topsellers_2019_2026.parquet`. Columns: `week_start, appid, rank, last_week_rank, consecutive_weeks, in_mendeley_sample`.
- **Checks:** 100 ranks per week; no duplicate weeks; report the number of distinct appids that were ever in the top 100.

---

## 5. Step X2: map Steam appids to ITAD ids

- **The appids to map:**
  - the 1,507 Mendeley sample games (`output/panels_v2/games.parquet`);
  - every appid ever in the weekly top 100, 2019–2026 (from X1);
  - excluding hardware and other non-game items. Use the `item_type`/`type` fields where available, and log the rule.
- **Bulk lookup** in batches, at the batch size the docs allow (default 100 per request).
- **Output:** `output/itad/id_map.parquet` with columns `appid, itad_id, source_list (mendeley/topsellers/both), found`.
- **Report:** the share found, separately for Mendeley games and for top-seller games. Unmatched appids are usually delisted games, DLC or bundles; list them in `output/itad/id_map_unmatched.csv`.

---

## 6. Step X3: download the price histories

- **`21_itad_history.py`:** one history request per ITAD id; `country=US`, Steam shop only, `since=2019-01-01`.
- **Raw output:** one JSON per game in `/gpfs/scratch60/$USER/steam_data/itad/history/<appid>.json`.
- **Behaviour:**
  - resumable: skip files already downloaded;
  - failed ids go to `_failed_last_run.json`;
  - obey E2.
- If the endpoint paginates or caps how much history it returns, follow the documented pagination. If history is capped by date, record the cap.
- **Run as a batch job:** `sbatch --job-name=itad_hist run_py.sbatch 21_itad_history.py ...`. With a few thousand ids at ≤ 1 request per second, expect about 1–2 hours. Re-run to resume if the job hits the 4-hour limit.
- **Checks:**
  - the number of files equals the number of ids found;
  - fewer than 2% failures after one retry run;
  - report the distribution of each game's earliest entry date.

---

## 7. Steps X4 and X5: build the panels and validate them

**`22_build_itad_panels.py`** writes to `output/itad/panels/`. These files contain ITAD prices and are excluded from the submission under E3.

- **`game_day_itad.parquet`:** one row per game and day, 2019-01-01 → the last full day downloaded.
  - **Step function:** the ITAD history is a log of price changes. The price on day *d* is the last entry at or before the end of day *d*.
  - **Day convention:** Steam sales usually start at 10:00 Pacific. Pick the day convention (UTC vs US/Pacific day end) in X5, by agreement with Mendeley, and log it.
  - **Unobserved days:** days before a game's first entry are unobserved (`price_observed = False`).
  - **Columns:** `appid, date, list_price, final_price, discount, on_discount, price_observed`.
- **`spells_itad.parquet`:** discount spells built with the same rules as Iteration 1 (D3: consecutive discounted days; clean = 14 discount-free observed days before).
- **`sale_windows_itad.csv`:** platform-wide sale windows found from the data with the Iteration 1 rule (D2): share discounted ≥ max(0.30, 2.5 × median daily share), runs of at least 3 days.
  - Compute the share **on the Mendeley sample games only**, for consistency with Iteration 1.
  - Label each window by month and compare it with Valve's announced seasonal sales (Summer, Autumn, Winter, Spring, and Lunar New Year where present).
  - Flag windows that are probably themed fests rather than seasonal sales.
- **`game_month_itad.parquet`:** one row per game and month, 2019-01 → 2026-10.
  - From prices: `price_avg, list_price, share_days_disc, max_depth`.
  - From the review histograms already downloaded on 18 Nov 2026 (`steam_data/steam/review_histograms/`, monthly since launch): `q_reviews`. **Confirm** that their rollups run to Oct/Nov 2026. If the 18 Nov files stop earlier, re-download histograms into a **new** folder (`steam_data/steam/review_histograms_2026-11-20/`) and log it.
  - Characteristics: `age_months, cum_score_prev`.
- **`game_week_itad.parquet`:** one row per game and week, for the top-seller universe. Columns: `rank, top100, neg_log_rank`, plus that week's discount status and depth from `game_day_itad`.

**X5 validation (`output/itad/validation/`).** For Mendeley games on overlapping days (Apr 2019 – Aug 2020), report:
- the share of game-days where ITAD and Mendeley final prices agree within $0.01, under each day convention;
- the share of Mendeley discount spells matched by an ITAD spell starting within ±1 day, and the reverse;
- the median absolute difference in depth for matched spells;
- whether the ITAD sale windows for 2019–2020 reproduce Iteration 1's 6 windows.

**Target:** at least 90% price agreement and 90% spell matching. Below that, stop at CHECKPOINT F with examples of disagreements.

---

## 8. CHECKPOINT F

Report:
- X0 limits and endpoints;
- X2/X3 coverage;
- the X5 validation numbers;
- the 2019–2026 sale windows;
- event counts per year for publisher-timed and platform discounts.

**The team decides:**
1. **Sample:** the 1,507 Mendeley games only, or also the top-seller games that are not in Mendeley (more top-100 coverage, but a different sample from Iteration 1).
2. Whether to drop 2020-03..2020-12 (COVID) from the headline.
3. Which sale windows count as "platform" sales.

---

## 9. Step X6: extended event studies (2019–2026)

**`23_itad_event_studies.py`.** Re-implement the designs below for the long panel. Write new code or copy the other session's scripts to new names (E5); do not edit them.

1. **Revenue-rank event study** (design of I2): weekly, outcomes `top100` and `neg_log_rank`, windows −4..+6 weeks.
   - Run it for the publisher-timed and platform designs.
   - Report it pooled and **by period**: 2019–20, 2021–Mar 2022, Apr 2022 onwards.
   - Report it by list-price tier (< $10, $10–20, ≥ $20).
2. **Monthly payoff** (design of I4): reviews by PPML, and the revenue proxies `R_upper` / `R_lower`, months −3..+3, with the net payoff and a bootstrap CI clustered by game.
3. **α by tier** (design of I5): α and the log-price elasticity by tier, now with many more events.
   - Optimum within support: the revenue change from moving each game's depth by −20, −10, +10 and +20 points.
4. **Comparison table** (`output/itad/event_studies/compare_iterations.csv`): each estimate next to its Iteration 1 counterpart and its Iteration 2 (I2/I4/I5) counterpart, where those exist.

---

## 10. Step X7: the cool-down change as a natural experiment

**Background (DECISIONS.md D4):**
- Before 28 Mar 2022, a publisher had to wait **6 weeks (42 days)** after a discount before starting another; the four seasonal sales were exempt.
- From 28 Mar 2022 the wait became **28 days**. The rule is **30 days** now; find from the data when that change happened.

**`24_cooldown_change.py`:**
1. **First stage: did behaviour change?**
   - The histogram of discount-free gaps between consecutive custom spells, by half-year. Expected: the spike moves from 42 days to 28 days (and later to 30).
   - The share of gaps exactly at the binding limit, by month.
   - This also dates the 28 → 30 change.
2. **Who was constrained:**
   - "Constrained" games restarted a custom discount at exactly 42 (±1) days at least twice in the 12 months before 28 Mar 2022.
   - "Unconstrained" games discounted but never at the limit.
3. **Difference-in-differences.** Compare constrained with unconstrained games, the 12 months before against the 12 months after the change (skip 1 month around it). Outcomes per game-month:
   - discount days;
   - number of discount starts;
   - mean depth;
   - `top100` weeks (top-seller universe);
   - `q_reviews`;
   - the revenue proxy.

   Use game FE and month FE, with SEs clustered by game, and an event-study version by month.
4. **Per-discount lift before vs after:** does a more frequent discount give a smaller lift? Link this to I8, discount fatigue.

**How to read it:**
- If constrained games discount more often after the change, and their monthly revenue proxy rises, Valve's shorter cool-down helped them.
- If frequency rises but lift per discount and monthly revenue do not, the extra discounts mostly shifted sales in time.
- Either way, this answers the Valve recommendation in Iteration 1's report directly.

**Threats to report:**
- other changes in 2022: the Steam Deck launch (Feb 2022), and new rules on the reference price for discounts;
- the post-COVID decline in demand;
- the constrained group is selected on behaviour (show their pre-trends).

---

## 11. CHECKPOINT G: merge and hand over

1. Present: X6 compared with Iteration 1 and I2/I4/I5; X7 results; threats.
2. **The team decides** which ITAD results enter the headline story.
3. **Merge the logs** once no other Claude session is writing them:
   - append `DECISIONS_ITAD.md` to `DECISIONS.md` under `## Improvements: ITAD expansion (I10)`;
   - in `ITERATIONS.md`, set the I10 row to done, with output folders and a one-line result;
   - append an entry.
   - `DECISIONS_ITAD.md` stays as it is.
4. Pass to the report (`07_build_report_v2.py`, next version):
   - a section on "Extending to 2019–2026 with ITAD prices";
   - the cool-down experiment;
   - ITAD credited as the price source.
5. **Submission (E3):**
   - exclude `output/itad/panels/` and the raw ITAD responses;
   - include the scripts 18–24, the aggregated results and the figures;
   - include `docs/itad_approval_2026-11-20.md`;
   - include README steps for using your own ITAD key (`~/.itad_key`, mode 600).
6. Run the Iteration 1 integrity check one last time.
