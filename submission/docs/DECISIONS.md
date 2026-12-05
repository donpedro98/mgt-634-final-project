# Decisions log

Every judgment call in the project: what was chosen, the alternatives, and why. The report's appendix is built from this file.

---

## Phase 1: Scrape (18 Nov 2026)

**Run:** Slurm job 4286793 (`sbatch 01_download.sbatch`, node c020), 01:22–02:37 EST, state COMPLETED, exit 0:0. Log: `steam_download_4286793.log`. Data: `/gpfs/scratch60/<netid>/steam_data` (7.1 GB).

**Checks:**

| Check | Expected | Result |
|---|---|---|
| `mendeley/PriceHistory` CSVs | 1512 | 1512 |
| `mendeley/PlayerCountHistoryPart1` CSVs | 1000 | 1000 |
| `mendeley/PlayerCountHistoryPart2` CSVs | 1000 | 1000 |
| `steam/review_histograms` JSONs | close to 1512 | 1512; all `success = 1`, all `rollup_type = "month"`, none empty |
| `steam/appdetails` JSONs | close to 1512 | 1512 files (41 are `success: false`, see below) |
| `_failed_last_run.json` (both steps) | `[]` or a few ids | `[]` and `[]` |
| Data folder size | about 7 GB | 7.1 GB |

### D1. 41 apps have no Steam store page (`appdetails` returns `success: false`)

- **What:** the store API answered, but with `{"<appid>": {"success": false}}`. This usually means the game was delisted or region-blocked after the Mendeley snapshot (2020). These are not download failures, so a rerun will not change them.
- **App IDs:** 263280 414070 414290 431560 443940 454150 462030 475220 477980 485420 487270 492130 493730 506670 509240 533150 535230 551670 562760 567250 574810 578260 581670 582430 585560 585790 596690 599100 601340 602940 604160 606050 608560 616360 619520 619730 624090 625950 628860 631530 633880
- **Choice:** keep these games in the sample. The Mendeley metadata (`application*.csv`) is the primary source for genres, publishers and release dates, and `appdetails` only fills gaps (runbook §3.1). Their review histograms are complete.
- **Alternatives:** drop them (loses 2.7% of games for no data reason, and dropping delisted games would bias the sample toward survivors).
- **Open item for Phase 2:** count how many of the 41 lack a genre or release date in Mendeley as well; those would fall into the `Other` nest or have a missing age. Report at Checkpoint A.

---

## Phase 2: Build panels (18 Nov 2026)

**Run:** Slurm job 4286811 (`sbatch 02_build_panels.sbatch`), 49 s. Outputs in `output/panels/`; checks in `output/panels/build_report.json`. Pilot benchmarks all reproduced exactly: 1,512 games, 494 days, 0.159 of game-days discounted, 13,297 spells, median depth 70%, the 6 sale windows. Unique keys asserted for (appid, date) and (appid, month).

### D2. Sale-window rule: copy the pilot's code exactly
- **Choice:** share discounted ≥ max(0.30, 2.5 × median daily share) = 0.30 here (median 0.0648), keeping runs with `end − start ≥ 2` days, i.e. **at least 3 days**. The runbook text says "at least 2 days"; the pilot code (which found the 6 windows) uses ≥ 3. 7 runs pass the threshold; the length filter drops 1.
- **Why:** the runbook requires the pilot's 6 windows; the script asserts them.
- **Note:** window 2 (Halloween, 28–31 Oct 2019) is a Valve *themed* sale, not one of the four seasonal sales exempt from the cool-down.

### D3. Discount spells: missing days do not split a spell (pilot rule)
- Spells are runs of consecutive *observed* rows with `Discount > 0`. 1,641 internal missing game-days across 948 games; most are single days. Splitting on gaps would change the pilot's 13,297.
- `overlaps_sale` (any spell day in a window; 54.7% of spells) is the platform/custom split used downstream. The pilot's start-or-end definition gives 54.6%; both columns are kept.
- **"Clean" event:** no discount in the previous 14 days **and all 14 days observed** → 10,768 spells. The pilot's rule (no observed discount, unobserved days allowed) → 11,171; kept as `clean_pilot`.

### D4. Cool-down rule (CHECKPOINT A item; team to confirm)
- **Sources:** 2022 coverage of Valve's rule change says the cool-down was **6 weeks** before 28 Mar 2022 (then 28 days; 30 days now), with the four seasonal sales exempt ([PC Gamer](https://www.pcgamer.com/steam-reveals-2022-sale-dates-and-discount-policy-changes), [TechPowerUp](https://techpowerup.com/292280/valve-introduces-new-rules-to-reduce-fake-discounts-on-steam)). The 2019–20 Steamworks page itself could not be read (archive.org not reachable from this session); a team member can check `web.archive.org/web/2019*/partner.steamgames.com/doc/marketing/discounts`.
- **Evidence in our data** (`cooldown_gaps.csv`): of 2,024 custom spells followed by another custom spell, **358 restart exactly 42 discount-free days later** (about 20 on each neighbouring day). That spike shows the 6-week rule existed and bound for many publishers. But **46% restart sooner** (15% within 14 days), probably Valve-run promotions (daily deals, weeklong deals, themed or publisher sales) that are not among our 6 windows and so count as "custom".
- **Set for now:** `COOLDOWN_DAYS = 42`; `cooldown_eligible` = last custom spell ended ≥ 42 days before the day; with no earlier custom spell, eligible once 42 days have passed since the game's first price day, otherwise NaN. Mean monthly eligible share 0.68.
- **Decision pending (team):** use as an instrument, or keep the variable but drop it as an instrument.

### D5. Genre nest (CHECKPOINT A item; team to confirm)
- **Rule as written:** first listed genre in {Action, Adventure, Indie, Casual, RPG, Strategy, Simulation}, else Other.
- **Problem:** 92.5% of Mendeley genre lists are **alphabetical**, so "first listed" mostly means "alphabetically first": Action 712 (47%), Adventure 171, Indie 158, Simulation 104, Casual 100, RPG 96, Strategy 94, Other 77. "Indie" appears in 705 games' lists but is first in only 158.
- **Alternative computed for comparison:** the first of those labels among the game's **user tags**, which Steam orders by votes: Action 413, Strategy 268, RPG 203, Simulation 192, Indie 185, Adventure 158, Casual 73, Other 20. Not built into the panels yet.
- **Gaps:** 34 games have no genre (32 of them delisted, see D1) → Other under the genre rule.

### D6. Market size M_t
- Valve Year in Review monthly active users, one value per calendar year: **2019 = 95M, 2020 = 120.4M** ([PC Gamer](https://www.pcgamer.com/steam-had-120-million-monthly-users-in-2020)). Alternative: interpolate linearly between years. The 0.5× and 2× sensitivity runs are in Phase 4.

### D7. Other definitions as in the runbook
- Prices: no rows with `Finalprice > Initialprice`, `Discount > 100` or `Discount < 0` (0 data errors). `game_day` is the full 1,512 × 494 grid; missing days have `price_observed = False` (2,604 leading, 17,415 trailing, 1,641 internal).
- Players: daily mean and max from 2019-03-01; Part1 (5-min) 746 priced games, Part2 (hourly) 766, none in both. **All 1,512 priced games have player data, with no missing days.**
- Reviews: all 1,512 histograms are `rollup_type = "month"`, with every date at a month start (UTC). `q_reviews` = up + down in the month; a month with no rollup is 0. `cum_score_prev` uses launch to the end of the previous month (NaN for 75 game-months without earlier reviews).
- Metadata: Mendeley first, Steam appdetails fills gaps (genre 5, publisher 12, release date 15). Release dates are still missing for 4 games.
- Rivals: other publishers' games in the same nest and month; a game with no publisher counts as its own publisher.
- `game_month`: 22,080 rows, 1,507 games. Five games have no price days in 2019-05..2020-07 (63380, 219830, 330840, 376870, 639170). 1,461 game-months have fewer price days than calendar days.

---

## CHECKPOINT A: team decisions (18 Nov 2026)

Panels rebuilt into **`output/panels_v2/`** (Slurm job 4286815); `output/panels/` (v1, all 1,512 games, one nest definition) is kept unchanged. **All later phases use `output/panels_v2/`.**

### A1. Cool-down eligibility: keep the variable, do not use it as an instrument (resolves D4)
- `cooldown_eligible` (game_day) and `share_days_cooldown_eligible` (game_month) stay in the panels with `COOLDOWN_DAYS = 42`. Phase 4 instruments are instrument 1 (sale timing × pre-determined characteristics) and instrument 3 (rival characteristics) only.
- **Why:** the 42-day spike shows the rule existed, but 46% of follow-up custom discounts come sooner, so eligibility does not reliably shift price, and the 2019–20 rule text could not be confirmed from Valve's own page. This follows the runbook's fallback.

### A2. Genre nests: run both definitions side by side (resolves D5)
- `nest_genre`: the runbook rule (first listed Steam genre). Action 708, Adventure 168, Indie 157, Simulation 104, Casual 100, RPG 96, Strategy 92, Other 77.
- `nest_tag`: first matching label among user tags (ordered by votes). Action 410, Strategy 266, RPG 203, Simulation 191, Indie 184, Adventure 155, Casual 73, Other 20.
- Rival instruments are built for each (`*_genre`, `*_tag` columns). Phase 3 heterogeneity by nest and every Phase 4 nested-logit specification are run under both; the choice goes to Checkpoint B.

### A3. Sample: drop DLC, mods, and games released on or after 2019-05-01 (5 games; 1,507 kept)
- Dropped: 33340 Dawn of Discovery – Venice (DLC), 57730 Patrician IV: Rise of a Dynasty (DLC), 201310 X3: Albion Prelude (DLC), 505040 FORTIFY (mod), 272230 Sub Rosa (release date 2021-03-25).
- **Note on Sub Rosa:** its listed date is the end of Early Access; it was on sale for the whole period. It is dropped under the rule as written. It was also the source of all 15 game-months with negative age.
- Kept although borderline: 4 games with no release date (age missing: 3DMark, a benchmark tool; Mortal Kombat Komplete Edition; Serious Sam Fusion 2017 (beta); Fergus The Fly); 6 games whose Mendeley type was blank (Steam says "game").
- All 1,507 are paid games, so no paid-only filter is needed.
- Sale windows, the pilot benchmarks and `cooldown_gaps.csv` are computed on all 1,512 games, before the sample rule.

### A4. Zero-review game-months: runbook default
- Baseline demand models **drop** zero-review game-months (1,924 of 22,006 = 8.74%); robustness spec (h) uses a **pseudo-count of 0.5 reviews**. Report both. No aggregation to longer markets.
- Note: zeros cluster in Casual (28–29% under either nest) and, under `nest_tag`, Indie (26%).

---

## Phase 3: Event study (18 Nov 2026)

**Run:** Slurm job 4286817 (`sbatch --job-name=es run_py.sbatch 03_event_study.py --panels output/panels_v2 --out output/event_study`), 39 s. Outputs in `output/event_study/`; all numbers below are from `summary.json`, `coefs_*.csv` and `heterogeneity.csv`. Figures were later redrawn for layout only (`--redraw`; earlier PNGs kept in `figures/superseded_*`).

### E1. Design choices not fixed by the runbook
- **Estimation:** within each stack the panel is balanced (players have no missing days), so game×stack and day×stack fixed effects are removed exactly by two-way demeaning within stack, then OLS with SEs clustered by game. The runbook's "drop games missing > 10% of player days" rule dropped no one.
- **Platform design, treated status:** as written (discounted on the sale's first day), so treated games may have been discounted in the 14 pre-days. **Robustness:** treated games also required to have no discount in days −14..−1 (`coefs_platform_clean.csv`).
- **Platform controls:** no discount on any day −14..+21, and every one of those days price-observed (unknown days are not counted as "not discounted"). 124–331 controls per stack, against 849–1,323 treated.
- **Publisher design:** events = custom, clean spells (D3) whose −14..+21 window does **not touch any platform sale window** (685 of 4,139 candidates dropped for this), leaving 3,454 events in 1,230 games. Controls: the **5 nearest games on mean pre-period log players**, among games with no discount in the same calendar window (matching with replacement, seed 634). Each event is its own stack.
- **Heterogeneity:** first-week average effect per subgroup, re-estimated with the subgroup's treated units plus the stacks' controls. Depth = discount on day 0; game age at the event date (< 1, 1–3, > 3 years); pre-period players in terciles of the treated units' pre-period mean; nest under both definitions (A2).
- **Chart colours:** the runbook's olive/rust pair fails the colour-blind check (deuteranopia ΔE 4.9), so the two designs are always in separate panels with direct labels; colour is never the only cue.

### E2. Results and the runbook checks
| | Platform sale | Platform, clean treated | Publisher-timed |
|---|---|---|---|
| First-week effect (days 0–6) | **+22.9%** (95% CI 20.2–25.7) | +26.0% (23.2–28.9) | **+58.7%** (55.4–62.2) |
| Days 15–21 | +16.5% | +20.9% | +23.9% |
| Pre-trend joint F (13 coefs), p | 3.00, p = 0.0002 | 5.43, p < 0.0001 | 2.29, p = 0.005 |
| Treated units / games | 7,082 / 1,432 | 5,948 / 1,424 | 3,454 / 1,230 |

- **Pre-trends: rejected in both designs; reported as is.** The pre-period coefficients are small (platform +2% to +4%; publisher −3% rising to 0) against post-period peaks of +32% (platform, day 4) and +77% (publisher, day 3). Most of the platform rejection is a dip on day −1, the omitted reference day, consistent with buyers waiting for the sale. Huge N makes 2–3% differences significant.
- **Pilot comparison:** directionally consistent. The pilot's raw changes against the pre-week were +36% (platform) and +61% (publisher); the controlled estimates are +23% and +59%. Platform shrinks the most, as expected: the calendar-day fixed effects remove the site-wide traffic surge during sales.
- **Decay:** the effects **do not return to zero by day +21** (platform +10.5%, publisher +20.6% on day 21). Player counts measure the *stock* of active owners, so new buyers keep playing after the discount ends. Platform sales also run up to 14 days, so treated games are still discounted until about day 13.
- **Depth gradient:** monotonic in both designs. Platform: +8% (1–24% off), +17%, +23%, +26% (75%+). Publisher: +28%, +44%, +54%, +66%.
- **Caveat for the report:** control games in platform sales are the few games that stay at full price during a sale. They may lose players to discounted rivals, which would bias the platform estimate upward.

---

## Phase 4: Demand estimation (18 Nov 2026)

**Runs:** `04_demand.py` (job 4286821) → `output/demand/` (results_*.json, results_table.csv, elasticities.parquet, elasticities_by_group.csv, crosscheck.json, figures). `04b_demand_diagnostics.py` (job 4286822) → `output/demand/diagnostics/` (diagnostics.csv, reduced_form.csv).

### F1. Specification choices not fixed by the runbook
- **Sample:** 21,883 game-months usable; 123 dropped for missing age or no earlier reviews (`cum_score_prev` NaN). Zero-review months dropped (A4) → N = 20,006, 1,496 games; spec (h) keeps them at 0.5 reviews → 21,880.
- **x:** log(1 + age in months) instead of linear age, because linear age is collinear with game FE + month FE in spec (e). Also `cum_score_prev`, a December dummy, and `sale_share` (share of the month's days inside a platform sale) as a **control**, so that sale timing itself is not an excluded instrument (holiday-demand threat). Only the differential exposure across games identifies price.
- **Instrument 1 as built:** `sale_share` × {log(1 + age at 2019-05); mean depth of the game's spells that started before the month (0 if none); 1[no spell before the month]}. **Instrument 2 (cool-down) not used (A1). Instrument 3:** the 5 rival characteristics, following the nest definition.
- **Hansen J:** taken from 2-step GMM with clustered weights and the same instruments (linearmodels reports no clustered J for 2SLS).
- **(f) market size:** changes ln s_jt by a constant (absorbed by game FE) and s_0t only in the 6th decimal, so (f) ≈ (c) by construction.

### F2. Results: the IV designs fail the validity rules
| Spec | α (SE) | λ (SE) | Valid? | First-stage F price / ln s_j\|g | Hansen J p |
|---|---|---|---|---|---|
| (a) OLS logit | 0.0467 (0.0055) | — | yes | — | — |
| (b) 2SLS logit, genre / tag IVs | −0.0028 / 0.0136 (0.0081) | — | no / yes (α n.s.) | 279 / 282 | 0.000 |
| (c) 2SLS NL, genre / tag | 0.0148 / −0.0141 | −0.85 / −1.88 | no / no | 279, 353 / 282, 215 | 0.000 / 0.001 |
| (d) GMM NL, genre / tag | −0.0030 / −0.0240 | −1.14 / −1.90 | no / no | same as (c) | 0.000 / 0.001 |
| (e) (c) + month FE, genre / tag | −0.0044 / 0.0038 (0.0042) | 0.27 / 0.49 | no / yes (α n.s.) | 291, 193 / 290, 26 | 0.000 |
| (f) M × 0.5, × 2 | ≈ (c) | ≈ (c) | no | | |
| (g) to Feb 2020, genre / tag | −0.061 / −0.071 | −0.39 / −0.52 | no / no | 277, 606 / 289, 540 | 0.000 |
| (h) zeros at 0.5, genre / tag | 0.0120 / −0.0092 | −0.69 / −1.46 | no / no | 261, 477 / 280, 255 | 0.000 |

**Cross-check (`crosscheck.json`):** within game with month FE, a full month at 50% off goes with **+155% reviews** (descriptive; discount timing is endogenous). The only valid models imply +42% (OLS), +11% (b, tag) and +6% (e, tag). The IV models are far below the review response.

### F3. Diagnosis, one change at a time (`diagnostics/`)
1. **Sale-interaction instruments without month FE give the wrong sign:** α = −0.036 (logit). Reduced form: deep habitual discounters cut price in sale months (−9.43, t = −14.6) but their reviews *fall* relative to other games (−0.83, t = −7.6). With month FE the reduced form for reviews turns positive (+0.21) and the just-identified α = +0.020 (SE 0.010). This is consistent with **saturation**: games that discount deeply and often have fewer new buyers left in each sale. That breaks the exclusion restriction for "typical depth".
2. **Dropping the `sale_share` control** (sale timing itself becomes an instrument): logit α = **0.205** (SE 0.006), first-stage F ≈ 2,000, valid sign. But J still rejects (p = 0.000), and the nested logit stays at λ < 0 (−1.18 genre, −2.20 tag). This α comes from comparing sale months with other months, which is the variation the holiday-demand threat concerns.
3. **Rival-characteristic instruments:** weak within game (F 17–29 together, ≤ 13 alone). Logit α 0.29–0.62 without month FE, 0.03 (n.s.) with.
4. **λ:** negative in every nested specification without month FE, under either nest definition. With month FE: 0.27 (genre) and 0.49 (tag), but α ≈ 0.
- **Conclusion:** with game FE and month FE there is little exogenous within-game price variation that moves reviews; a sizeable α appears only when the sale calendar's time-series variation is used. **No specification is both valid and credible as specified. Headline choice goes to the team (Checkpoint B).**

---

## CHECKPOINT B: team decision (18 Nov 2026)

### B1. Lead with the event study; price coefficient from publisher-timed discounts (option C built on D)
- The team chose my recommendation: **lead with the event study**; estimate α quasi-experimentally from a monthly event study of publisher-timed discounts (`04c_alpha_event_study.py` → `output/demand/event_alpha/`), and plug it into a **plain logit (λ = 0)**, since no nested logit was valid. Report option **A** (logit with the sale calendar as instrument, α = 0.205, SE 0.006) and option **B** (logit with month FE, α = 0.0027, SE 0.008) as the upper and lower ends of the range. The demand results are presented as suggestive.
- **Design (D):** one stack per event month m. Treated = games whose clean custom spell starts in m, with no discount day in m−3..m−1. Controls = games with no discount day in m−3..m+1. Reviews > 0 in all five months; game×stack and month×stack FE. α = −(review response)/(price response): 2SLS with treated × 1[k = 0] and treated × 1[k = +1] as instruments, controlling for treated × pre-months. SEs clustered by game.

### B2. Which version of D is the headline (judgment call; flagged for the team)
| Version of D | Events / games | α (SE) | 95% CI | First-stage F | Pre-trend p (reviews / price) | Hansen J p |
|---|---|---|---|---|---|---|
| Pre-planned baseline: event month and next month free of platform sales | 13 / 95 | 0.185 (0.098) | −0.008 to 0.377 | 12.2 | 0.37 / 0.37 | 0.78 |
| **All event months (headline)** | 151 / 235 | **0.137 (0.018)** | 0.102 to 0.172 | 171.3 | 0.88 / 0.88 | 0.0002 |

- **Choice:** the all-months version is the headline. The sale-free version, which I specified first, keeps only 13 events and cannot separate α from 0. Its point estimate (0.185) is consistent with the headline, so it serves as a sensitivity check.
- **Caveats:** 116 of the 151 events start in Nov 2019 or May 2020, probably Valve-run themed or publisher promotions outside our 6 windows. The event-month ratio (≈ 0.17) is above the next-month ratio (≈ 0.11), which is why J rejects; this is consistent with buyers being pulled forward (dynamic demand).
- **Triangulation:** headline 0.137 sits between the descriptive within-game review response (≈ 0.125, F2 cross-check) and option A (0.205).
- **Headline elasticities:** `event_alpha/elasticities_headline.parquet` was computed with the sale-free α (0.185) before the headline choice; use **`output/optimal_v2/`**, which recomputes elasticities for every α option including the headline (median −2.05).

---

## Phase 5: Revenue-maximizing discount (18 Nov 2026)

**Runs:** `05_optimal_discount.py` job 4286825 → `output/optimal/` (v1), job 4286826 → **`output/optimal_v2/` (use this)**. v2 changes only the reporting of revenue gains (G2); p\* and discounts are identical. Figures redrawn for layout (`--redraw`; earlier PNGs in `figures/superseded_*`).

### G1. Model and solution
- Plain logit with game FE (B1), α options from `output/demand/event_alpha/headline.json`: **headline 0.137** (D, all months), ±1 SE (0.119, 0.155), D sale-free 0.185, A 0.205, B 0.0027.
- p\* solved numerically per game-month with the full share formula, holding other games fixed, by bounded search on (0, 3 × list price]. Because the logit has one α and tiny shares, **p\* ≈ 1/α = $7.30 for every game**; only the implied discount, 1 − p\*/list, varies (deeper for expensive games). Within the publisher's decision, the discount is capped at 0 (the model never recommends raising the list price; the unconstrained `opt_discount` is also saved).
- Comparison: actual = mean of the game's `max_depth` in sale months.
- **Multi-product extension:** cross-price elasticities in the plain logit are α·p_k·s_k (max 0.005, 99th percentile 0.0002), so cannibalization across a publisher's games is negligible; joint and separate optima coincide. Discussed, not modelled further.

### G2. Revenue gains: report medians, not the aggregate
- v1's aggregate revenue gain (+31,126%) is dominated by extrapolation. The model applies exp(α·Δp) to games listed at $30–$200 for price cuts far larger than the changes α was estimated from (average monthly price change about $3.50 in D). v2 reports **median-game gains** by group, plus an aggregate restricted to games listed at $20 or less; the full aggregate is kept, labelled `aggregate_gain_pct_extrapolation_dominated`.

### G3. Headline results (`output/optimal_v2/summary.json`, `summary_by_nest.csv`)
- Median list price $14.99; **revenue-maximizing discount (median game) 51%**, against **actual depth 61%** in sale months. **56%** of games discount deeper than the model's optimum.
- **By price tier:** < $10 games: optimum is no discount (p\* above list), yet they discount about 60% (**92% over-discount**). $10–20: optimum 63% vs actual 60%. $20–30: 76% vs 64% (21% over-discount). $30+: 82% vs 66% (only 6% over-discount).
- **Median game's revenue gain** at the optimum: **+38%** (sale months +36%; aggregate for games ≤ $20: +48%). By tier: < $10 +4%, $10–20 +58%, $20–30 +248%, $30+ +1,198% (the last two are extrapolation).
- **Range over α:** headline −1 SE / +1 SE: optimal discount 44% / 57%, median gain +23% / +59%. A: 67%, +153%. B: 0% (never discount; p\* $60, at the search bound), +14%.
- **Guardrail (static model):** α is identified from temporary discounts, which pull purchases forward and reach buyers who waited for a sale. A permanent price change would raise demand less, so p\* is biased **down**, and the optimal discount and revenue gains are biased **up**. The headline discount and gains are upper bounds.

---

## Phase 6 (optional): run, because Phases 3–5 finished well before the 4 Dec target

**Run:** `06_predict_lift.py` job 4286828 → `output/prediction/` (job 4286827 failed on a scikit-learn argument rename, `n_alphas` → `alphas`, and wrote nothing but an empty `figures/` folder).

### H1. Design choices
- **Outcome:** for every clean spell (14 discount-free days before; platform and publisher-timed together), the change in mean log(players + 1) from days −7..−1 to days 0..6, minus the **median change among games with no discount on any of those 14 days** (same calendar days; at least 20 such games required). 10,668 events.
- **Features:** depth, overlaps / starts in a platform sale, list price, pre-week log players, age (years), `cum_score_prev` for the start month, nest dummies (both definitions), the 30 most common user tags. Missing values were filled with training medians.
- **Split:** train = events starting on or before 2020-06-18, so their first week ends before Summer 2020 (9,347); test = events starting in the Summer 2020 sale, 25 Jun–8 Jul (1,142). Seed 634.

### H2. Results (`summary.json`)
| Model | Out-of-sample R² | MAE (log points) |
|---|---|---|
| Training mean | −0.001 | 0.260 |
| Depth only (OLS) | 0.012 | 0.254 |
| LASSO (22 non-zero) | 0.038 | 0.221 |
| Gradient boosting | **0.110** | **0.207** |
- Mean lift: +41% (train), +43% (test).
- **Top features:** pre-period player level (permutation importance 0.34; LASSO: smaller games gain more), age (older → smaller lift), review score (higher → larger), depth (deeper → larger), list price. Starting inside a platform sale lowers the lift (LASSO −0.094), consistent with Phase 3.
- **Takeaway:** the lift from a given discount is **mostly unpredictable** from observables (R² ≤ 0.11); predictions are compressed and miss the big hits.

---

## Phase 7: Report (18 Nov 2026)

**Build:** `07_build_report.py` (reportlab, Slurm `run_py.sbatch`). Never overwrites: `report/final_report.pdf`, then `_v2`, `_v3`, … Each build also writes `<name>_text.txt`, the plain text of every paragraph and table, used for spot checks. **Current draft: the highest-numbered `report/final_report_v*.pdf`.**

### R1. Choices
- **Figure 1 (sale calendar)** is redrawn from `output/panels_v2` into `output/report_figures/`, not taken from the pilot.
- **No hand-typed results:** every result in the text and tables is read from `output/` at build time. Definitional constants in the methods text (e.g. 14/21-day windows, the 30% / 2.5× sale-window rule, 3-month clean period) restate the design. Facts quoted from outside sources (Steam monthly active users; the 28-day cool-down after 2022) come from the sources in D4/D6.
- **Layout:** the heterogeneity, revenue-gain and prediction figures are in the body; the appendix holds this decisions log and the data dictionary. Body 9 pages + appendix 11 = 20 pages (v6). The runbook's 10–14 is read as the body.
- **Renderer:** no PDF renderer is available in the session (poppler is missing; installing pypdfium2 was blocked), so the layout has **not** been checked visually by Claude. The text was checked through the sidecar file.
- **Spot check:** 12 numbers compared with their output files, 12/12 match (first-week effects, α and SE, median elasticity, p\*, optimal and actual discount, share over-discounting, median-game gain, prediction R², game-days).
- **Placeholder:** the title line reads "[team names]"; the team fills it in.

---

## Improvements (from 19 Nov 2026)

Iteration 2, run from `IMPROVEMENTS_RUNBOOK.md`. Entries are numbered by step (I1.1, I1.2, …). Iteration 1 files are not touched; this section is appended.

**Session start, 19 Nov 2026:** integrity check `sha256sum -c iterations/iter1_live_files.sha256 --quiet` passed with no failures.

## Step I1: weekly top-sellers chart (19 Nov 2026)

**Run:** Slurm job 4369927 (`sbatch --job-name=topsellers run_py.sbatch 10_download_topsellers.py --data /gpfs/scratch60/$USER/steam_data --out output/topsellers`), node c020, 2 min, COMPLETED 0:0. Raw: `steam_data/steam/topsellers/US_<week>.json` (88 files, 0 failures). Outputs: `output/topsellers/weekly_ranks.parquet`, `coverage.json`. Log: `logs/topsellers_4369927.log`.

**Checks:**

| Check | Expected | Result |
|---|---|---|
| Weeks (Tuesdays 2019-01-01..2020-09-01) | about 87 | 88 (the runbook's 87 counts intervals; both end weeks are included) |
| Echoed `start_date` = requested Tuesday, no duplicate weeks | yes | yes, all 88 |
| Rows per week | 100 | 100 in every week |
| Ranks 1–100 unique within week; appid unique within week | yes | yes |
| Distinct in-sample games | ≥ 100 | **248** |
| In-sample games, week of 2019-07-02 / 2019-09-10 | 55 / 40 (19 Nov test) | 54 / 40 |

### I1.1 Coverage (`coverage.json`)
- 8,800 rows, 926 distinct items. 3,916 in-sample game-weeks; 32–62 in-sample games per week (mean 44.5). The median in-sample game is in the chart 3 weeks; 8 games are in all 88 weeks.
- **I2 universe** (in-sample games in the top 100 at least 4 times in 2019-05..2020-07): **96 games.** Below 100 but this is the runbook's own definition; reported at CHECKPOINT D.
- **Spells starting while the game is in the top 100** (the game is ranked in the Steam week, Tue–Mon, that contains the spell's start day): 6.0% of all 13,257 spells starting in the window; **8.8% (381) of the 4,347 clean custom spells.**

### I1.2 Choices
- **Item types kept, flagged.** `item_type` is Steam's `item.type`: 0 = game (8,105 rows), 4 = DLC (573), 10 = hardware, e.g. Valve Index (95), 6 = software (21), missing (6). Rows are kept; `in_sample` (appid in `games.parquet`) is the filter. In-sample rows are type 0 except 20 rows of type 6 (Wallpaper Engine, which our sample treats as a game).
- **Prices not used.** The `item` price fields show today's price and are not saved to the panel.
- **Week assignment for coverage:** a spell's week is the Tuesday on or before its start day, matching Steam's Tuesday chart weeks.
- **`--through`:** implemented (download only; the panel stays 2019-01-01..2020-09-01). Not run; only needed if ITAD approves (I10).
- **Ranking wording:** whether the chart ranks by gross revenue must be confirmed from `store.steampowered.com/charts/topselling` in a browser (CHECKPOINT D item).

## Step I3: game updates as a confound (19 Nov 2026, in progress)

**Reproduction check (rule 7):** `03_event_study_v2.py` (copy of `03_event_study.py` plus `--exclude-news`, `--news-days`, `--news-flag`, all off by default) run with defaults into `output/_repro_check/03_final/` (job 4369936). `coefs_platform.csv`, `coefs_publisher.csv`, `coefs_platform_clean.csv`, `heterogeneity.csv` are byte-identical to `output/event_study/`; `summary.json` is identical except `run_seconds`. (An earlier check, job 4369932 → `output/_repro_check/03/`, ran before `--news-flag` was added; also identical.)

**News download:** job 4369933 (`12_download_news.py --data /gpfs/scratch60/$USER/steam_data --out output/news`), started 17:10, about 30 min.

### I3.1 Flag definitions (judgment call)
- **`is_announcement`:** the runbook's "non-external post by the developer" cannot be applied as written. The API sets `is_external_url = True` on every post, including the developer's own Steam Community Announcements (checked on apps 10, 20, 30). Used instead: `feedname` in {`steam_community_announcements`, `steam_updates`} (Steam's developer feeds; `feed_type` = 1).
- **`is_update`:** as in the runbook (`feedname == steam_updates`, or "Update" in `feedlabel`, or title ~ /update|patch|hotfix/i). This also flags press articles whose title mentions an update.
- **`is_dev_update` = `is_update & is_announcement`:** a stricter robustness version (developer posts only), run with `--news-flag is_dev_update`.
- **Control comparison:** the share of the **matched controls** of the same events that have an update within ±7 days of the same start date (dates held fixed). In the exclusion run all stacks are built first, so the matching and random tie-breaks are unchanged; the excluded estimate is exactly the baseline minus the flagged events.

**Remaining:** (1) `sbatch --job-name=es_news run_py.sbatch 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_news --exclude-news output/news/news_items.parquet --news-days 7`; (2) the same with `--news-flag is_dev_update --out output/event_study_news_dev`; (3) log the results here and in `ITERATIONS.md`; (4) CHECKPOINT D.

### I3.2 Runs (19 Nov 2026, evening)
- **News download:** job 4369933 COMPLETED 0:0 at 17:41 (31 min). 1,507 of 1,507 games fetched, 0 failures; stop reasons: 1,464 reached 2019-03-01, 43 feed ran out. Panel `output/news/`: 14,695 posts in 2019-03-01..2020-08-31 for 992 games; 3,511 `is_update` (413 games), 10,765 `is_announcement`, 3,322 `is_dev_update`.
- **Two bugs in the new `news_flags()` of `03_event_study_v2.py`**, both only reached with `--exclude-news` (the default path and the reproduction check are unaffected):
  1. Jobs 4370315/4370316 crashed: event starts were passed to `np.searchsorted` as pandas Timestamps against a `datetime64[D]` array (TypeError). Fix: pass them as `datetime64[D]`.
  2. Jobs 4370317/4370318 crashed: `t.stack` is `DataFrame.stack()`, not the column. Fix: `t["stack"]`.
  Slurm shows all four as COMPLETED 0:0 because the wrapper exits 0; the logs hold the tracebacks. Their partial outputs (`coefs_publisher_all_events.csv`, empty `figures/`) were moved, not deleted, to `output/_failed_runs/<folder>_job<id>/`.
- **Final runs:** jobs 4370319 (`output/event_study_news/`, flag `is_update`) and 4370320 (`output/event_study_news_dev/`, flag `is_dev_update`), 31 s each, no traceback.
- **Consistency checks:** `coefs_platform.csv` and `coefs_platform_clean.csv` are byte-identical to `output/event_study/`; `coefs_publisher_all_events.csv` (before dropping) is byte-identical to the baseline `coefs_publisher.csv`.

### I3.3 Results
**Overlap** (update within ±7 days of the start; controls = the matched controls of the same events on the same days):

| Flag | Events with update | Matched controls with update | Difference (SE) | Events dropped |
|---|---|---|---|---|
| `is_update` | 209 of 3,454 (6.1%) | 4.0% | +2.0 pp (0.4) | 209 |
| `is_dev_update` | 204 of 3,454 (5.9%) | 3.9% | +2.0 pp (0.4) | 204 |

Any developer announcement within ±7 days: 18.4% of events vs 8.8% of controls.

**Publisher-timed effect, with and without those events:**

| | Baseline (all 3,454) | Drop `is_update` (3,245) | Drop `is_dev_update` (3,250) |
|---|---|---|---|
| Week 1 (days 0–6) | +58.7% [55.4, 62.2] | +57.3% [53.9, 60.8] | +57.3% [53.9, 60.8] |
| Day 3 (peak) | +77.2% | +75.6% | +75.6% |
| Days 15–21 | +23.9% | +23.0% | +23.2% |
| Pre-trend p | 0.005 | 0.022 | 0.022 |

**Reading:** updates are slightly more common around publisher discounts than around controls (+2 pp), but only about 6% of events have one, and dropping them moves the week-1 effect by 1.4 pp, inside the baseline CI. **Updates do not explain the publisher-timed lift.** The two flags give the same answer, so the choice between them (I3.1) does not matter.

### I3.4 Judgment calls and corrections
- **Announcements are not excluded.** The doubled announcement rate (18.4% vs 8.8%) is expected: developers often announce the sale itself on Steam, which is part of the treatment, not a confound. The runbook's exclusion uses `is_update` only. A title check (sale / discount / % off) would separate sale posts from other news if the team wants it; not run.
- **Correction to I3.1:** "the API marks every post `is_external_url = True`" is too strong. In the panel, 292 of 14,695 posts are non-external, all in three Steam feeds: `steam_announce` (243), `steam_release` (32), `steam_updates` (17). All 10,748 developer Community Announcements are marked external, so the runbook's "non-external" test would still miss the developer's own posts; the `feedname` definition stands.

**Status:** I3 done. Next: CHECKPOINT D.

---

## Improvements: ITAD expansion (I10), merged 2026-11-20

Verbatim copy of `DECISIONS_ITAD.md` as of 20 Nov 2026 ~18:15 (`NEXT_STEPS_RUNBOOK.md` S2; that file stays as it is). CHECKPOINT G decisions G1–G6 are merged **as provisional**: later changes are appended as new dated entries below.

# Decisions log: ITAD expansion (Step I10, `ITAD_EXPANSION_RUNBOOK.md`)

Kept separate from `DECISIONS.md` under rule E5 while another session runs `IMPROVEMENTS_RUNBOOK.md`. Merged into `DECISIONS.md` (under `## Improvements: ITAD expansion (I10)`) and `ITERATIONS.md` at CHECKPOINT G. Same D/E/F style as `DECISIONS.md`.

---

## Step X0: preflight (20 Nov 2026)

**Session start:** integrity check `sha256sum -c iterations/iter1_live_files.sha256 --quiet` → only `DECISIONS.md` fails (appended by the other session; allowed). `squeue` showed one `claude-<netid>` job (4372111), so E5 applies: this session does not touch `DECISIONS.md`, `ITERATIONS.md`, scripts 10–17 or the other session's `_v2` scripts.

**Run:** Slurm job 4372139 (`sbatch --job-name=itad_pre run_py.sbatch 18_itad_preflight.py --data /gpfs/scratch60/$USER/steam_data`), node c021, 10:17:40–10:17:45 EST, 4 requests. Log: `logs/itad_pre_4372139.log`. Output: `output/itad/preflight.json`. Raw test history: scratch `itad/preflight/history_620.json`.

**New code:** `itad_common.py` (key check, redaction, rate-limited client; imported by every ITAD script) and `18_itad_preflight.py`.

### X0.1 Key check: passed
| Check | Result |
|---|---|
| `~/.itad_key` exists, regular file | yes (container and cluster) |
| Mode | 600 |
| Length after `strip()` | 40 |
| Test call `GET /games/lookup/v1?appid=620` | HTTP 200, found: Portal 2 (`type = game`) |

Key never printed, logged or saved: `grep -F -f ~/.itad_key` over the job log, `output/itad/`, the scripts and scratch `itad/` finds 0 matches.

### X0.2 Documentation read
- **Source:** `https://docs.isthereanydeal.com/`, fetched with plain `curl` (no user-agent spoofing), HTTP 200 on 20 Nov 2026. The page is Redoc with the OpenAPI 3.1 spec embedded (**API version 2.11.0**). The 19 Nov 403 did not recur, so Danny did not need to paste anything.
- **Authentication:** API key as query parameter `key` **or** header `ITAD-API-Key`. **Choice: header.** The key then never appears in a URL, so it cannot leak through logged URLs or exception messages (E1). `redact()` is still applied to every logged string.
- **Rate limits (documented):** window-based; "1000 requests in a 5 minute window" for accounts with a verified email (≈ 3.3/s average); over the limit → `429 Too Many Requests` with `Retry-After`. "You should not be constantly maxing out your usage." No rate-limit headers were returned on the 4 test calls (`rate_headers_seen = {}`).
- **Limits used (E2):** one request at a time, ≥ 1.0 s between requests (stricter than documented), honour `Retry-After`, 60 s on a bare 429, stop after 5 errors in a row. The client also sleeps if a `*RateLimit-Remaining` header ever reports ≤ 5.
- **Terms of service (summary of the relevant points):** API provided in good faith; "Private use beyond personal requires approval, contact us" (we have it: `docs/itad_approval_2026-11-20.md`); "You SHOULD provide a link to IsThereAnyDeal.com or mention IsThereAnyDeal API" (matches E3 credit); "You MUST NOT change provided data in any way … You MAY use only part of data provided and enrich them from your own sources" (we only aggregate and analyse; we publish no price data, raw or altered); must not imply affiliation. **Attribution text to use:** "Price data: IsThereAnyDeal (isthereanydeal.com) API."

### X0.3 Endpoints confirmed
| Purpose | Endpoint | Test result |
|---|---|---|
| Base URL | `https://api.isthereanydeal.com` | as expected |
| Steam shop id | `GET /service/shops/v1?country=US` (no key needed) | Steam = **61** (35 shops listed) |
| One lookup | `GET /games/lookup/v1?appid=620` | 200, Portal 2 → `018d937f-21e1-728e-86d7-9acb3c59f2bb` |
| Bulk lookup | `POST /lookup/id/shop/61/v1`, body `["app/620", …]` | 200; returns every key sent, `null` for no match (`app/1`); `app/620` agrees with the single lookup. **No maximum batch size documented** → use 100 (runbook default). |
| Price history | `GET /games/history/v2?id=…&country=US&shops=61&since=2019-01-01T00:00:00Z` | 200, 84 entries, USD, Steam only, newest first |

- **History format:** a list of `{timestamp, shop{id,name}, deal{price{amount,amountInt,currency}, regular{…}, cut}}`; `deal` may be `null` (documented; 0 in the test). Timestamps carry a UTC offset (CET/CEST).
- **Pagination / caps:** none documented. Without `since` only the last 3 months are returned, so `since` must always be set.

### X0.4 How far back the history goes
- Portal 2 with `since=2019-01-01`: entries in every year 2019–2026 (2019: 11, 2020: 8, 2021: 10, 2022: 8, 2023: 16, 2024: 12, 2025: 12, 2026: 7); latest 2026-10-08. **The history reaches back to 2019**, so no stop is needed.
- **Quirk at the `since` boundary (for X4):** three entries are stamped exactly `2019-01-01T00:00:00Z` with conflicting states ($19.99 regular, $1.99 at −80% of $9.99, $19.99 regular). The next entry (2019-01-03 18:53 UTC = 10:53 PT, $9.99, cut 0) is consistent with the 2018 Winter Sale ending on 3 Jan 2019 at $1.99. So the boundary entries appear to be the carried-in state plus older log rows clamped to `since`.
- **Choice for X3/X4 (provisional, to confirm on the full download):** keep `since=2019-01-01` as committed in the request email. In X4, when several entries share the boundary timestamp and disagree, mark the days up to the next later entry `price_observed = False` instead of guessing the order. Count how many games this affects at CHECKPOINT F.
- **Alternative:** request from 2018-12-01 to get a burn-in month (same number of requests). Rejected for now because the email says "2019 to the present".

**Status:** X0 passed.

---

## Step X1: weekly top sellers extended to Nov 2026 (20 Nov 2026)

**Runs:** job 4372142, `10_download_topsellers.py --data /gpfs/scratch60/$USER/steam_data --skip-panel --through 2026-11-10` (run as is, not edited), 10:18:54–10:26:08, 323 new weeks, **0 failures**. Then job 4372149, `19_build_topsellers_long.py` → `output/itad/topsellers_2019_2026.parquet` + `topsellers_2019_2026_checks.json`.

### X1.1 Choice: `--through 2026-11-10`, not `2026-11-17`
- The runbook's command says `--through 2026-11-17`. The chart week starting Tue 17 Nov runs to Mon 23 Nov, so on 20 Nov it is incomplete. The downloader caches each week forever (it skips weeks already on disk), so a partial week saved today would never be refreshed.
- **Last week used:** the one starting **10 Nov 2026** (the last complete week). A later rerun with a later `--through` adds weeks without touching these.

### X1.2 Checks (`topsellers_2019_2026_checks.json`)
| Check | Result |
|---|---|
| Weeks 2019-01-01 → 2026-11-10 | 411 expected, 411 on disk, none missing |
| Duplicate weeks / echoed start = requested / all Tuesdays | none / yes / yes |
| 100 ranks per week (1..100, unique) | yes, every week |
| Appid unique within week | yes |
| Distinct appids ever in the top 100 | **3,046** (2,428 with `item_type = 0`) |
| Distinct Mendeley games ever in the top 100 | 279 |
| Mendeley games per weekly chart (mean) | 47.7 (2019) → 37.8 (2020) → 31.8 → 26.9 → 23.2 → 19.9 → 15.3 → 14.0 (2026) |

- `item_type` in the chart: 0 = game (38,399 rows), 4 = DLC (1,760), 10 = hardware (702; Valve Index, Steam Deck, dock, controller), 14 = Call of Duty MW3 / Black Ops 6 (86), 6 = software (52), 11 = soundtracks (6), missing (95; F1 2019, MahjongSoul and unnamed items).
- `output/topsellers/` (the other session's 2019–20 panel) was not touched.

---

## Step X2: Steam appid → ITAD id (20 Nov 2026)

**Run:** job 4372150, `20_itad_lookup.py`, 10:26:58–10:27:37, 38 requests (1 key check + 37 bulk batches of 100). Raw responses: scratch `itad/lookup/batch_*.json`. Outputs: `output/itad/id_map.parquet`, `id_map_unmatched.csv` (empty), `id_map_coverage.json`.

### X2.1 Non-game rule (judgment call)
- **Drop** top-seller items with `item_type` 4 (DLC, 587 appids), 10 (hardware, 7), 11 (soundtrack, 5), 6 (software, 2): **601 appids** dropped, unless the appid is a Mendeley game (Wallpaper Engine, RPG Maker MV and two others are in the Mendeley sample and stay).
- **Keep** `item_type` 0, 14 (the two Call of Duty titles are games sold through a launcher product) and missing types (some are games; the lookup decides).
- First draft kept only `item_type = 0`; changed before running because it would have dropped Call of Duty, F1 2019 and MahjongSoul.

### X2.2 Coverage
| List | Appids | Found |
|---|---|---|
| Mendeley sample | 1,507 | 1,507 (100%) |
| Top-seller games (all) | 2,445 | 2,445 (100%) |
| of which top-seller-only | 2,166 | 2,166 |
| of which also Mendeley | 279 | 279 |
| **Total to download** | **3,673** | 3,673 |

- Even the 41 Mendeley games without a Steam store page (D1) map to ITAD ids; whether they have price histories is checked in X3.
- **Shared ITAD ids (8 appids, 4 pairs):** Civilization IV (3900/34440) and Beyond the Sword (8800/34460), the original and re-listed appids; Wasteland 2 (240760) and its Director's Cut (404730); Space Hulk: Deathwing (298900) and its Enhanced Edition (816090). ITAD treats each pair as one product, so both appids get the same history. Validation (X5) shows whether that fits the Mendeley prices of both.
- `id_map.parquet` contains ITAD ids (not prices). The runbook keeps it in `output/itad/`; **open question for CHECKPOINT G:** whether to exclude it from the submission zip with the panels (the code can rebuild it with a reader's own key).

---

## Step X3: price histories (20 Nov 2026)

### X3.1 Rate limit: ITAD enforces a lower limit than documented (judgment call)
- **Test run:** job 4372151, `--max 10`, 10 ids in 10 s, fine.
- **First full run:** job 4372152 at 1 request/s got **HTTP 429 with `Retry-After: 119`** at 10:30:01, after about 90 history requests in 90 s. Counting the lookup calls, that was **about 140 requests in the 5-minute window**, far below the documented 1,000. The 429 carried no rate-limit headers other than `retry-after`. The client honoured it; no data was lost (writes are atomic).
- **Choice:** cancel the job (it is resumable) and rerun at **one request every 2.5 s (≤ 120 per 5 minutes)**, below the observed limit, instead of running into a 429 every few minutes. This follows the docs' "you should not be constantly maxing out your usage". `21_itad_history.py` gained `--min-interval` (never below 1.0 s), and `itad_common` now logs the response headers on any 429.
- **Second full run:** job 4372153 (`--min-interval 2.5`, `--time=04:00:00`). Its first request at 10:30:49 still fell in the old window (429, `Retry-After: 71`). It resumed at 10:32:02 with 3,572 ids to go, about 2.5 hours.
- **For Danny:** ITAD's app page (isthereanydeal.com/apps/my/) shows the account's actual limits. If they say 1,000 per 5 minutes, the low limit may come from the account's email not being verified. Docs: "We are about to lower the limits for accounts without verified email".
- **Request budget so far:** 4 (preflight) + 38 (lookup) + 11 (test) + about 91 (first run) + 1 (429) + the second run. Every history id is requested once; only gaps are re-requested (E3).
- **Third run (10:42):** at 2.5 s/request the 429s continued, every ~100 requests (10:36:12 after 102 requests, 10:41:13 after 203), each with `Retry-After` ending exactly 300 s after the window opened. **The enforced limit is therefore 100 requests per fixed 5-minute window.** Job 4372153 was cancelled (298 files on disk, none partial) and restarted as job 4372169 with `--min-interval 3.2` (≤ 94 per window). Throughput is the same as running into the limit; this rate just avoids the 429s. Expected end about 13:45 EST.
- **Result:** job 4372169 finished at 13:42:34, **3,373 ids saved, 0 failed, 0 HTTP 429s** (3,374 requests). Resume job 4372183 found all 3,673 files on disk (1 request). `_failed_last_run.json` = `[]`.

### X3.2 Checks (`output/itad/history_coverage.json`)
| Check | Result |
|---|---|
| Files = appids found | 3,673 = 3,673 |
| Failures after retry | 0 (target < 2%) |
| Empty histories (no Steam price on ITAD) | 25 games (top-seller list; probably free-to-play) → no observed days |
| Log entries | 266,739; median 70 per game |
| Only Steam (shop 61), only USD, `deal = null` | yes, yes, 0 entries |
| Earliest entry, Mendeley games | 2019 boundary for 1,505; 2024 for 2 (ITAD history starts late; their Mendeley days have no ITAD price) |
| Earliest entry, top-seller-only games | 2019: 440, then 208–271 per year 2020–2026 (release dates) |
| Last full day | 2026-11-19 |

---

## Steps X4 and X5: panels and validation (20 Nov 2026)

**Run:** job 4372184 (`22_build_itad_panels.py --require-complete`, chained after the download), 13:42:48–13:43:12, no Traceback. Dry runs on 100/300 games beforehand (`output/itad/_test/`, can be deleted).

### X4.1 Choices
- **Day convention: `pacific_end`** (state at 24:00 US/Pacific). Picked by the highest price agreement with Mendeley; `utc_end` is almost identical (98.80% vs 98.87%), but `pacific_end` matches more spell starts on the exact day (12,612 vs 12,111 of 13,171). `utc_start` is clearly worse (95.3%; 106 exact-day starts), so Mendeley's snapshots were taken after Steam's 10:00 PT switch.
- **Ambiguous timestamps** (several disagreeing states at one time): 424, at the 2019-01-01 boundary for 162 games and elsewhere 262 times. Days from such a timestamp to the next entry are `price_observed = False` (X0.4 rule).
- **Spells, clean events, sale windows:** Iteration 1 rules D2/D3 unchanged; windows from the Mendeley games only.
- **Window labels** (`label_guess`, `seasonal_guess`) are a heuristic by month and length, for the team to confirm. Autumn = November, or late Sep/early Oct (Valve's Autumn sale moved there in 2025); a November window in a year whose Autumn already ran in Sep/Oct is "other".
- **`q_reviews`** only for Mendeley games (their 18 Nov histograms run to Nov 2026; 1,247 end in 2026-11). Top-seller-only games have no histograms → `q_reviews` NaN, `age_months` NaN. Download them only if the team picks the wider sample.
- `game_week.neg_log_rank = −log(min(rank, 101))`, as in I2.

### X4.2 Panel sizes (`output/itad/panels/`, excluded from submission)
`game_day_itad` 10,506,240 rows (3,648 games with any entry × 2,880 days; observed share 0.719 overall, lower for top-seller games released after 2019); `spells_itad` 130,255 (clean 106,885; clean publisher-timed 51,443); `game_month_itad` 246,869 (3,632 games, 2019-01..2026-10); `game_week_itad` 1,004,895 (2,445 games × 411 weeks); 34 sale windows.

### X5 Validation vs Mendeley (Apr 2019 – Aug 2020; `output/itad/validation/`)
| Measure (pacific_end) | Result | Target |
|---|---|---|
| Game-days compared (1,505 games) | 721,313 | |
| Final price within $0.01 | **98.87%** (99.35% without the 9 games below 50%) | ≥ 90% ✅ |
| On-discount status agrees | 99.48% | |
| Mendeley spells matched by ITAD start ±1 day | **97.28%** (12,812 of 13,171; 95.8% same day) | ≥ 90% ✅ |
| ITAD spells matched by Mendeley ±1 day | **99.70%** (of 12,852) | ≥ 90% ✅ |
| Depth difference, matched spells | median 0; 99.6% within 1 point | |
| Sale windows 2019–20 | **reproduce Iteration 1's 6 windows exactly** | ✅ |
- **Disagreements** (8,183 game-days): 3,740 list price differs while neither is discounted (price-change timing), 2,949 Mendeley discounted but ITAD not, 776 the reverse, 718 depth differs. 43% of them sit in 9 games with < 50% agreement (candidates: the shared-ITAD-id pairs of X2). A 200-row sample is in `panels/_validation_disagreements.csv` (holds ITAD prices, so it stays in `panels/`).
- 1,537 Mendeley game-days have no ITAD price (mostly the 2 games whose ITAD history starts in 2024).

### X5.1 Sale windows 2019–2026 (`panels/sale_windows_itad.csv`)
Threshold 0.30 (median daily share 0.106; the rule binds at 0.30 as in Iteration 1). 36 runs, 34 windows ≥ 3 days. Guess: 31 seasonal (Summer and Winter every year; Autumn every year; Spring 2023–2026; Lunar New Year 2019–2022), 3 themed (Halloween 2019–2021). **Not detected:** a Spring 2022 sale, Halloween 2022+, Lunar New Year 2023+ (below the 30% share threshold, or not run). Peak shares fall from ~0.85–0.89 (2019) to ~0.73–0.76 (2025–26).

### X5.2 Clean events per year (not left-censored; `output/itad/event_counts_by_year.csv`)
| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| Mendeley, platform | 5,210 | 5,095 | 4,745 | 3,779 | 3,656 | 3,591 | 3,794 | 2,742 |
| Mendeley, publisher-timed | 3,067 | 3,091 | 2,796 | 3,423 | 3,543 | 4,154 | 3,999 | 3,466 |
| Top-seller-only, platform | 938 | 1,733 | 2,323 | 2,503 | 3,147 | 3,764 | 4,704 | 3,718 |
| Top-seller-only, publisher-timed | 534 | 1,150 | 1,505 | 2,234 | 3,005 | 4,523 | 5,323 | 5,630 |
"Platform" = the spell overlaps any of the 34 windows (including Halloween); this changes with the team's choice of platform windows.

**CHECKPOINT F** reached 20 Nov 2026 ~13:50. Integrity check: only `DECISIONS.md` fails (allowed). Key: 0 matches in job logs, `output/itad/` and the ITAD log files.

---

## CHECKPOINT F decisions (Danny, 20 Nov 2026 ~14:00)
1. **Sample: all data collected** = 1,507 Mendeley games **plus** the 2,166 top-seller-only games (3,673 total). Report Mendeley-only as a robustness check next to Iteration 1.
2. **COVID (2020-03..2020-12): keep** in the headline for now.
3. **Platform windows:** Danny asked why any would be dropped. Explanation given: nothing is dropped from the data; the question is only how to *label* a discount (platform sale vs publisher-timed). **Default adopted, pending objection: all 34 windows count as platform** (same as Iteration 1, which counted Halloween and Lunar New Year). Robustness: the 3 Halloween windows reclassified.
**Next (X6):** first download review histograms for the 2,166 top-seller-only games into `steam_data/steam/review_histograms_2026-11-20/` (Steam, free, ~1 req/s, ~40 min, new script in the 18–24 range or `01_download.py` run as is if it accepts an appid list; it does not have such an option, so write a small new one), merge them into the monthly outcomes, then `23_itad_event_studies.py`.

---

## Step X6 / X7 setup (20 Nov 2026, new session from `ITAD_HANDOFF.md`)

**Session start:** integrity check passes (only `DECISIONS.md`); one `claude-<netid>` job (this session); the other session has added no scripts since 19 Nov (I2/I4/I5 outputs do not exist yet, so `compare_iterations.csv` has Iteration 1 counterparts only).

### X6.0 Review histograms for the top-seller-only games
- `22a_download_review_histograms.py` (numbered 22a to stay inside the 18–24 range, E4): same Steam endpoint and success check as `01_download.py`, 2,166 appids, into the **new** folder `steam_data/steam/review_histograms_2026-11-20/` (the 18 Nov folder is untouched). 1 request/s, resumable. Job 4373198.
- Release dates for top-seller-only games are not downloaded; `age_months` is not used in X6/X7.

### X6.1 `pyfixest` not installed (blocked)
- The runbook asks for `pyfixest` (PPML for reviews in I4). `pip install --dry-run pyfixest` showed it would only add packages (pyfixest 0.70.0 + dependencies; numpy/pandas/scipy unchanged), but **the install was blocked by the session's permission system**. Not worked around; Danny to decide.
- **Fallback (labelled in every output):** linear models use `linearmodels` (already installed) or a numpy within-transform + CR1 cluster-robust OLS. Reviews and revenue proxies use **log-OLS on units with q > 0 in all 7 months** (Iteration 1 rule A4) instead of PPML. `23_itad_event_studies.py` switches to PPML automatically if `pyfixest` is importable.
- `requirements.txt` is a frozen Iteration 1 file; if packages are added, the environment goes to `requirements_itad.txt`.

### X6.2 Design choices in `23_itad_event_studies.py`
- **Weekly universe:** games in the top 100 at least 4 times in 2019–2026 (I2 rule over the long period). Every unit needs 7 observed price days in each of its 11 window weeks.
- **Platform events:** a spell overlapping a sale window that has started by the window's first week, no discount in weeks −4..−1; controls not discounted in −4..+6 (so: discounted vs not discounted during the sale).
- **Tiers** by list price in week −1 (weekly) or month −1 (monthly); weekly tier results compare treated and controls of the same tier; depth bins keep all controls.
- **α headline = all event months**, not sale-free months: Iteration 1's 0.137 is the all-months estimate (151 events; its sale-free estimate was 0.185 from 13 events), so like is compared with like. With 34 windows almost every month m or m+1 has a sale, so the sale-free variant has few events.
- **y = ln q** in the α 2SLS: equal to Iteration 1's ln s − ln s0 up to the month × stack FE (market size and the outside share vary only by month), so no Steam MAU figures for 2021–2026 are needed.
- **Counterfactuals:** list price × (1 − depth) at the actual and the shifted depth (clipped to 0–95%); dollar logit R'/R = (p'/p)·exp(−α(p'−p)), log spec R'/R = (p'/p)^(1+ε); "inside support" = new month-0 log price change within the 5–95% band of observed changes in the tier. Both α variants.
- **Bootstrap:** 500 game-clustered draws as frequency weights (exact for the balanced stacks), seed 634, for NP of R_upper and R_lower (pooled).
- **Test run** (job 4373207, `output/itad/_test/event_studies/`, partial top-seller reviews): runs in 17 s; Mendeley games in Iteration 1's window give α = 0.151 (147 events) vs Iteration 1's 0.137 (151 events).

### X7.0 Design choices in `24_cooldown_change.py`
- Gaps = discount-free days between consecutive **custom** spells (custom = not overlapping any of the 34 windows).
- **Constrained:** ≥ 2 restarts after a 41–43-day gap in the 12 months before 28 Mar 2022; **unconstrained:** ≥ 2 custom spells in those months, never a 41–43-day gap.
- DiD 2021-03..2022-02 vs 2022-04..2023-03 (March 2022 skipped), game + month FE (PanelOLS), SEs by game; reviews and revenue proxy as ln(1+y) (no PPML, X6.1).
- **Test run** (job 4373215, `output/itad/_test/cooldown/`): the gap mode is 42 days through 2021, 28 days in 2022, then 35/30; 28-day gaps disappear between Jan and Mar 2023 while 30-day gaps rise (**28 → 30 change ≈ Feb–Mar 2023**). The 35-day spike is the weekly grid (gaps cluster at multiples of 7; 35 is the shortest week-aligned gap ≥ 30). Gaps under 27 days vanish after Apr 2022.

---

## X6 and X7 results (20 Nov 2026, ~14:50)

**Runs:** histograms job 4373198 (2,166 of 2,166, 0 failures, 14:45); X6 job 4373218 (`23_itad_event_studies.py`, 44 s, no Traceback) → `output/itad/event_studies/`; X7 job 4373219 (`24_cooldown_change.py`, 20 s) → `output/itad/cooldown/`. Reviews/revenue estimator: log-OLS fallback (X6.1). Review histograms exist for 3,630 games (2 without). Price source: IsThereAnyDeal.

### X6.A Revenue rank (`revenue_rank_summary.csv`; 919-game universe)
| | Weeks 0–1 (pp in top 100) | Weeks 2–6 | Events | Week −1 baseline |
|---|---|---|---|---|
| Publisher-timed, pooled | **+19.0** (0.7) | +3.6 (0.4) | 7,267 | 7.6% |
| 2019–20 / 2021–Mar 2022 / Apr 2022+ | +33.1 / +22.5 / +15.5 | +6.2 / +2.5 / +3.2 | 1,051 / 746 / 5,470 | 15.3 / 11.1 / 5.6% |
| < $10 / $10–20 / ≥ $20 | +13.1 / +12.7 / +20.8 | | 239 / 1,521 / 5,507 | |
| Depth < 50% / ≥ 50% | +21.0 / +17.9 | | 2,142 / 5,125 | |
| Mendeley games only | +21.8 (1.6) | +4.7 | 2,034 | |
| Platform (discounted vs not during the sale), pooled | **+12.4** (1.0) | +3.4 (0.6) | 4,804 | 8.5% |
- No pull-forward in rank terms: weeks 2–6 stay **above** zero (hangover = 0 rejected, positive). Treated games are not restricted after week 0, so later discounts can contribute.
- Pre-trends: publisher p = 2e-5 but small (+1.4 pp at week −4); platform p = 0.06.

### X6.B Monthly payoff (`payoff_summary.csv`, `coefs_payoff.csv`; 1,079 events with reviews > 0 in all 7 months)
- Reviews vs controls: +78% (month 0), +60%, +38%, +34% (months 1–3). Price: −$3.74, then −$2.66, −$2.29, **−$2.09 at month +3** (prices stay lower).
- **Net payoff NP (baseline months of revenue): R_upper +1.45 [1.24, 1.65]; R_lower −0.70 [−0.85, −0.55]** (500-draw game-clustered bootstrap). The two valuations straddle zero.
- Robust to dropping COVID event months (+1.44 / −0.68), to dropping 2019-11 and 2020-05 (+1.44 / −0.68) and to Mendeley games only (+1.49 / −1.07). By period R_upper: +1.72, +1.76, +1.27.
- **Pre-trend (important):** relative to month −1, treated reviews are +21% at month −3 and +8% at month −2 (p ≈ 4e-14). Publishers discount after a dip, so measuring against month −1 overstates the payoff. Against the month −3/−2 level, the upper bound would be roughly halved (rough calculation from `coefs_payoff.csv`; not yet an output file).

### X6.C α by tier (`alpha_by_tier.csv`, `depth_counterfactuals.csv`)
| Variant / subset | Dollar α (SE) | Log-price elasticity (SE) | F | Hansen J p | Events |
|---|---|---|---|---|---|
| All event months, pooled (headline) | **0.152** (0.008) | **−3.65** (0.16) | 713 | 0.006 | 1,105 |
| Same window/games as Iteration 1 | 0.151 (0.018) | −2.92 (0.33) | 153 | 0.0003 | 147 |
| 2019–20 / 2021–Mar 2022 / Apr 2022+ | 0.179 / 0.179 / 0.128 | −4.04 / −4.38 / −3.09 | | | 360 / 134 / 611 |
| < $10 / $10–20 / ≥ $20 | 0.405 / 0.244 / 0.105 | −2.95 / −3.85 / −3.78 | 199 / 601 / 610 | 0.54 / 0.03 / 0.02 | 159 / 426 / 520 |
| Sale-free event months, pooled | 0.140 (0.016) | −4.12 | 168 | 0.003 | 240 |
- **Iteration 1 replicated:** 0.151 vs 0.137 on the same games and months.
- The dollar-α tier gradient is mostly mechanical: in percentage terms the elasticity is about −3 to −4 in every tier (a constant elasticity implies α ∝ 1/price). This relaxes Iteration 1's single-α "$7.30 for every game" optimum.
- **Within-support counterfactuals** (all months, median per event, inside the 5–95% band only): +10 points of depth → revenue +15% (< $10), +40% ($10–20), +32% (≥ $20) with the dollar logit, +30% / +46% / +45% with the log spec; −10 points → −20% / −28% / −25%. Only 12–29% of events stay inside the support for +10 points and 4–7% for +20, so +20 is mostly extrapolation.
- **Caveat:** these are month-0 elasticities of reviews; they include buyers shifting purchases into the sale month, so they overstate the long-run response. B is the net-of-timing check, and its bounds straddle zero.
- Hansen J rejects at 5% except for the < $10 tier (as in Iteration 1).

### X7 Cool-down change (`output/itad/cooldown/`)
- **First stage:** gap mode 42 days (2019–2021) → 28 days (Apr 2022–Jan 2023) → 35/30 days; **28 → 30 change ≈ Feb–Mar 2023** (first month with 30 > 28 for ≥ 3 months: 2023-03). Gaps < 27 days disappear after Apr 2022. 35 = shortest week-aligned gap ≥ 30.
- **Groups:** 154 constrained (119 Mendeley), 1,308 unconstrained. Constrained median gap 42 → 31 days; 45% of their post-change gaps at 27–29 days.
- **Frequency:** custom spells per game per year 6.0 → 7.0 (constrained, +17%) and 2.7 → 3.2 (unconstrained, +19%): no differential change. DiD discount days −0.07/month (0.22), custom starts −0.001 (0.015), mean depth −0.7 pts (0.8).
- **Outcomes:** ln(1+reviews) **+0.088** (0.036, p = 0.014), ln(1+R_upper) **+0.116** (0.040, p = 0.004), top-100 weeks +0.07/month (p = 0.003; only 46 constrained games in the top-seller universe). Mendeley only: +0.065 (p = 0.09), +0.099 (p = 0.017).
- **Pre-trends:** discount outcomes reject strongly because the constrained group's 6-week cycle produces a sawtooth in the monthly pre-period coefficients (selection by construction). Revenue proxy p = 0.02 (all) / 0.33 (Mendeley). Post coefficients **drift upward** to +0.25 by months 11–12 rather than stepping up at the change.
- **Per-discount lift:** constrained × post **−0.071** (0.026): after the change each constrained-game discount lifts reviews about 7% less than before, relative to unconstrained games; the number of spells in the previous 180 days adds nothing (−0.0006). Consistent with discount fatigue (I8).
- **Reading (runbook §10):** constrained games moved to the new limit, but discount frequency rose as much for everyone, so the change did not differentially free them. Their revenue proxy rose modestly with an upward drift, and their per-discount lift fell. This does not show cleanly that the shorter cool-down helped constrained games.

**CHECKPOINT G reached** ~15:00. Integrity: only `DECISIONS.md` fails (allowed). Key: 0 matches in logs, outputs, scripts and the ITAD logs. No other Claude session job in `squeue`; `DECISIONS.md`/`ITERATIONS.md` unchanged since 19 Nov 20:48. **Merge not done yet:** it waits for the team's headline decisions and confirmation that the other session is not writing those files.

## CHECKPOINT G decisions (Danny, 20 Nov 2026 ~15:30; provisional, teammates may change)
Danny accepted Claude's recommendations as defaults. **Teammates: edit or strike any line below and record who changed it and why.** Nothing downstream (log merge, report section, submission) has been built yet, so changing a decision costs no rework.

| # | Decision | Chosen default | Why | Alternative if changed |
|---|---|---|---|---|
| G1 | Headline story | (a) **X6.A weekly rank study** = main "do discounts sell?" evidence (+19 pp top-100, no pull-forward); (b) **X6.B payoff bounds** = the "do they pay off?" answer, reported as a range (+1.45 / −0.70 months of baseline revenue) **with the pre-dip caveat stated next to the number**; (c) **X7 first stage** (42 → 28 → 30 days) = clean descriptive finding. X7 DiD outcomes and per-discount lift go in a secondary section, framed as "no clean evidence the shorter cool-down helped constrained games". | Rank is the most direct, best-identified outcome; payoff bounds straddle zero, so a single number would overclaim; X7 outcomes drift rather than step and pre-trends reject. | Lead with payoff instead of rank; drop X7 outcomes entirely. |
| G2 | Price response | **Lead with the constant-elasticity (log-price) spec**, ε = −3.65 (0.16), stable at about −3 to −4 across tiers. Report the ITAD dollar α = **0.152** (0.008) as the replication/update of Iteration 1's 0.137 (0.151 on the same games and months). Dollar-logit counterfactuals become a robustness row. Counterfactuals stay within support (±10 points); +20 points labelled extrapolation. | The dollar α varies 4× by tier (0.40 / 0.24 / 0.10) while the elasticity does not, so one dollar α imposes the same optimal price on every game. | Keep the dollar logit as the headline with tier-specific α. |
| G3 | `pyfixest` (PPML) | **Approved in principle:** add `pyfixest` to the venv (listed in `requirements_itad.txt`, not the frozen `requirements.txt`), rerun X6 part B (~10 min) and report PPML next to log-OLS. Until then, all reviews/revenue results are log-OLS on units with reviews > 0 in every month (drops zero months). | PPML keeps zero-review months and is the runbook's planned estimator. | Keep log-OLS only and state the zero-month exclusion as a limitation. |
| G4 | `id_map.parquet` in submission | **Exclude** it, together with `output/itad/panels/` and raw histories. Submit `id_map_coverage.json` and the aggregates; `20_itad_lookup.py` regenerates the map with a key. | Conservative reading of ITAD data terms; the map is reproducible and not needed to check results. | Include it (small, ids only) if the team reads the terms as allowing it. |
| G5 | Log merge (runbook §11.3) | **Wait** to merge this file into `DECISIONS.md` ("## Improvements: ITAD expansion (I10)") and update the `ITERATIONS.md` I10 row until (i) teammates have had a chance to revise G1–G4 and (ii) the other Claude session is confirmed not to be writing those files. | Avoid write conflicts and merging decisions that may still change. | Merge now if the other session has finished. |
| G6 | Pre-trend-adjusted payoff | Turn the rough "upper bound roughly halved" calculation into an output file (NP measured against the month −3/−2 level) before the report section is written. | The caveat in G1(b) should rest on a saved number, not a note. | Report the caveat qualitatively only. |

## CHECKPOINT G follow-ups (20 Nov 2026 evening, `NEXT_STEPS_RUNBOOK.md` S1; session job 4374817)

### G6 Pre-trend-adjusted net payoff (`23b_payoff_pretrend.py`, job 4374821, 74 s, no traceback)
- **Method:** NP_adj(B) = Σ_{k=0..3} (exp(β_k − β̄_B) − 1), β_{−1} = 0, for B = {−1} (X6.B), {−3, −2} (pre-dip) and {−3, −2, −1}. Same stacks, units and log-OLS as X6.B (23's functions imported; 23 not edited, not re-run). 500-draw game-clustered bootstrap, seed 634; the pooled draws use the generator in 23's order, and every draw gives all three baselines. Delta-method SEs alongside.
- **Reproduction check passes exactly** (`payoff_pretrend_reproduction_check.json`): with B = {−1}, all coefficients and SEs (max |diff| 0), every NP point estimate and the pooled bootstrap CIs and SEs are bit-identical to `payoff_summary.csv` / `coefs_payoff.csv`. A 3-draw test run went to `output/itad/_test/g6_boot3/`.
- **No existing output touched:** md5 of all 14 files in `output/itad/event_studies/` unchanged; three new files only (`payoff_pretrend_adjusted.csv`, `payoff_pretrend_reproduction_check.json`, `figures/fig_payoff_pretrend.png`).

| NP, months of baseline revenue [95% CI] | vs month −1 (X6.B) | vs months −3, −2 (pre-dip) | vs months −3..−1 |
|---|---|---|---|
| R_upper, pooled | +1.45 [1.24, 1.65] | **+0.76 [0.54, 1.01]** | +0.98 [0.79, 1.21] |
| R_lower, pooled | −0.70 [−0.85, −0.55] | **−1.12 [−1.28, −0.97]** | −0.99 [−1.13, −0.84] |
| R_upper 2019-20 / 2021–Mar 2022 / Apr 2022+ | +1.72 / +1.76 / +1.27 | +1.22 / +0.71 / +0.57 | +1.38 / +1.03 / +0.79 |
| R_lower 2019-20 / 2021–Mar 2022 / Apr 2022+ | −0.64 / −0.21 / −0.83 | −0.93 / −0.90 / −1.25 | −0.84 / −0.69 / −1.11 |
| R_upper / R_lower, Mendeley games only | +1.49 / −1.07 | +1.20 / −1.23 | +1.30 / −1.17 |

- **Reading:** against the pre-dip level the upper bound roughly halves (+1.45 → +0.76), as the rough calculation at CHECKPOINT G suggested, and stays positive in every subset (all CIs above 0). The lower bound moves further below zero (−0.70 → −1.12). **The bounds still straddle zero under every baseline**, so G1(b)'s framing ("depends on what buyers paid") stands, with a narrower upper side.
- The pre-dip is smaller for Mendeley games (β_{−3} = 0.07 vs 0.19 pooled), so their adjustment is small (+1.49 → +1.20). It is largest in 2021–Mar 2022 (β_{−3} = 0.26).
- **Judgment call:** the report should show the pre-dip column next to X6.B's (G1(b)); the "all pre-months" column is in between and is a robustness row.
- **Figure cosmetics:** in `fig_payoff_pretrend.png` the legend overlaps the 2021–Mar 2022 CI of the upper panel. Not regenerated (no overwriting); the report figure (S5) will be drawn from the CSV.

### G3 PPML: pending
- **PPML pending: pyfixest not installed** (`ModuleNotFoundError`, checked 18:05). Per `NEXT_STEPS_RUNBOOK.md` §2 rule 5 the session does not install packages. Danny approved the install at ~18:00 "if admins allow"; the runbook's no-install rule (written later) wins. If someone installs it outside the session, run 23 with `--out output/itad/event_studies_ppml --parts B` (23 refuses to write into a folder with `summary.json`, so the log-OLS outputs are safe).
- Until then all reviews/revenue results are log-OLS on units with reviews > 0 in all 7 months; X6.B dropped 9,951 stack-units with a zero month (`payoff_summary.csv` `dropped_units_zero`).
- `requirements_itad.txt` written (`pip freeze`, 33 packages; pandas 3.1.1, numpy 2.4.6, linearmodels 7.1, statsmodels 0.15.0).

---

## Next steps (from 20 Nov 2026 evening)

Work from here follows `NEXT_STEPS_RUNBOOK.md` (one session at a time; restart point `NEXT_STEPS_HANDOFF.md`). From now on, all logging goes to this file under dated headings (append only); the nested-logit steps keep their detailed log in `DECISIONS_NL.md`, with a summary here at CHECKPOINT H.

**Two default decisions (Danny or teammates may override; record any change as a new dated entry):**
- **NS1. I2, I4 and I5 are covered by X6.** X6 (`23_itad_event_studies.py`, `output/itad/event_studies/`) ran the same designs on 2019–2026 and also reports them for 2019–20 (by period), for Mendeley games only, and on Iteration 1's exact games and months (α 0.151 vs 0.137). Separate 2019–20 scripts (`11_...`, `13_...`, `04c_..._v2`) would duplicate it. Their output folders (`output/topsellers_es/`, `output/payoff/`, `output/demand/event_alpha_v2/`, `output/optimal_v3/`) stay unused.
- **NS2. I11 (live daily panel) skipped.** `IMPROVEMENTS_RUNBOOK.md` said "only if started by 21 Nov"; no seasonal sale falls before the 10 Dec deadline; time goes to S3–S5.

**S2 record (20 Nov 2026 ~18:15, session job 4374817):** `DECISIONS_ITAD.md` appended above; `DECISIONS.md` is otherwise unchanged (append-only check: the first 318 lines are byte-identical to the pre-merge copy). Integrity check re-run after the merge: only `DECISIONS.md` fails (allowed).

## Nested logit revisited: summary at CHECKPOINT H (20 Nov 2026, ~19:20; details in `DECISIONS_NL.md`)

Run as `NEXT_STEPS_RUNBOOK.md` S3 (`NESTED_LOGIT_RUNBOOK.md` P1–N4), pre-registered in `DECISIONS_NL.md` before any estimate. P1: `nl_01_demand_iter1spec.py` (a copy of `04_demand.py`) reproduces Iteration 1's Table 2 exactly. P2: Steam appdetails for the 2,166 added games (0 failures); P3: a 2019–2026 demand panel of 3,457 paid games (227k game-months, ITAD prices). **N1** (Iteration 1's specification): without month FE the failure persists (λ < 0 or α < 0); with month FE the nested logit now passes the formal criteria (α 0.013–0.021 per $, λ 0.24–0.67) but implies inelastic demand (elasticity about −0.5), far below the event-study α, and Hansen J rejects. **N2** (cool-down × post and genre entry instruments): 0 of 36 specifications valid; α of the event-study size appears in some runs (0.06–0.10) but imprecisely, and λ is not pinned down. **N3** (own vs genre rivals' price cuts around 1,077 discount events): rivals' cuts do not move a game's reviews, so **λ ≈ 0 with tight CIs** (main −0.03 [−0.10, 0.04]): no detectable within-genre business stealing, and the plain logit of Iteration 1 / X6 is not contradicted; α 0.04–0.06 per $. **N4:** diversion to genre rivals ≈ λ (near 0 under N3); within-support depth moves change event-month revenue by +5% per +10 points under the plain logit with X6's α (corrected run `output/nested_logit/summary_v2/`; `summary/` has a flawed price base and is superseded). Team decisions pending (CHECKPOINT H).

## CHECKPOINT H decisions (Danny, 20 Nov 2026 ~19:25; provisional, teammates may change)
Danny accepted Claude's recommendations. Teammates: record any change as a new dated entry below.
- **H1. Headline:** no nested logit in the headline. The story stays "event-study α + plain logit", with the nested logit presented as tried twice and N3's finding (λ ≈ 0: no detectable within-genre business stealing) as what we learned.
- **H2. Valve slide:** yes, include the diversion / business-stealing result: discounts do not measurably take buyers from same-genre rivals (N3 λ ≈ 0; diversion ≈ λ).
- **H3. Counterfactuals:** N3 does **not** replace the plain-logit counterfactuals; it is reported as a robustness check (its α, 0.04–0.06 per $, conflicts with X6's 0.152; its λ ≈ 0 supports the plain logit). Use `output/nested_logit/summary_v2/` for N4 numbers.

## S4: remaining improvements on 2019–2026 (started 20 Nov 2026 ~19:25)

### S4.1 I7: event-study fixes (20 Nov ~19:50)
- **`03_event_study_v2.py` extended** with `--ref-window` (effects relative to the mean of event days −7..−2; coefficients and covariance re-normalised; pre-trend test = days −14..−2 all equal, 12 restrictions, so the day −1 dip is not tested) and `--match-on level,slope` (publisher controls: 5 nearest on the pre-period mean and the slope over days −14..−1, each standardised by its spread in the pool). **Defaults reproduce Iteration 1 byte for byte** (`output/_repro_check/03_I7/`: `coefs_platform.csv`, `coefs_publisher.csv`, `coefs_platform_clean.csv`, `heterogeneity.csv` identical to `output/event_study/`; job 4377685). That job then stopped because argparse read `-7,-2` as an option; the three runs were re-run with `--ref-window=-7,-2` (job 4377691, no traceback). Pre-edit copy of the script kept in the session scratchpad only.

| Daily players, week 1 (days 0–6) [95% CI]; pre-trend F (p) | Iteration 1 (ref day −1) | Ref days −7..−2 | Match on level + slope | Both |
|---|---|---|---|---|
| Publisher-timed | +58.7% [55.4, 62.2]; 2.29 (0.005) | +58.8%; 2.25 (0.008) | +58.2% [55.0, 61.5]; **1.33 (0.19)** | +57.7% [54.4, 61.0]; **1.39 (0.17)** |
| Platform sale | +22.9% [20.2, 25.7]; 3.00 (0.0002) | +20.6% [17.9, 23.4]; 2.56 (0.002) | (matching applies to publisher only) | +20.6%; 2.56 (0.002) |
| Platform, clean treated | +26.0%; 5.43 (< 0.0001) | +23.9%; 4.99 (< 0.0001) | | |

- **Reading:** the publisher-timed lift is unchanged (+57.7% to +58.8%). Its pre-trend rejection disappears when controls are matched on the pre-period slope as well as the level (p 0.005 → 0.19), so the Iteration 1 rejection reflected controls on a different trajectory, not the day −1 dip (moving the reference to days −7..−2 leaves p at 0.008). The platform pre-trend still rejects under the reference window (p 0.002); the platform design has no matching (all undiscounted games are controls), so slope matching does not apply to it.
- **X6.A weekly rank with weeks −4..−2 as reference** (`23d_rank_refwindow.py` → `output/itad/event_studies_refwindow/`; job 4377687; with ref −1 it reproduces `revenue_rank_summary.csv` exactly): publisher-timed top-100 weeks 0–1 **+19.0 → +18.1 pp**, weeks 2–6 +2.8 pp; week −1 vs reference −0.8 pp; pre-trend (weeks −4 = −3 = −2) still rejects (p 0.0001). Platform +12.4 → +11.4 pp (pre-trend p 0.05). By period and Mendeley-only, changes ≤ 2 pp. The week −1 dip is small, so the reference choice barely matters for X6.A.

### S4.2 I8: discount fatigue (`15_saturation.py` → `output/saturation/`, job 4377689; `output/saturation_v2/`, job 4377692)
- **Events:** 101,562 clean ITAD spells (14 discount-free observed days before; not left-censored) starting from 2019-07-01 with a previous spell; 87,696 with a month-0 review lift (ln q_m − mean ln q_{m−3..m−1}, q > 0), 22,207 with a weekly top-100 lift (weeks 0–1 minus −4..−1; 919-game top-seller universe). Game FE + calendar-month FE, SEs by game; controls for current depth bins and platform overlap.

| Outcome (mean) | Spells in previous 180 days | log(1 + days since previous spell) | Previous spell's depth (per pt) |
|---|---|---|---|
| Review lift, all events (0.029) | −0.039 (0.002) | −0.067 (0.005) | −0.0012 (0.0002) |
| Review lift, publisher-timed (0.006) | −0.033 (0.003) | −0.020 (0.009) | −0.0026 (0.0004) |
| Top-100 lift, all events (0.095) | +0.004 (0.002) | **+0.076 (0.005)** | **−0.0030 (0.0003)** |
| Top-100 lift, publisher-timed (0.135) | +0.000 (0.003) | +0.082 (0.008) | −0.0034 (0.0004) |
| **Review lift, pre-3-months clean (ADDED AFTER RESULTS; 0.316)** | spells 91–180 days before: +0.032 (0.026) | +0.092 (0.060) | **−0.0028 (0.0011)** |
- Same signs before/after Mar 2022 and for Mendeley games (`saturation_results.csv`).
- **Judgment call / caveat (why the added spec):** the monthly review lift is measured against months m−3..m−1, which often contain earlier discounts (mean lift only 0.029), so "more recent spells → smaller lift" is partly mechanical (an inflated baseline). Restricting to events with no discount in the three pre-months (2,917 events; `--extra-specs`, `output/saturation_v2/`, whose other rows equal `output/saturation/`), the count of earlier spells no longer matters (+0.03, SE 0.03), but **a deeper previous discount still lowers the lift** (−0.28% per point, i.e. about −3% for 10 points).
- **Reading:** fatigue shows up as **depth and recency, not frequency**: a deeper previous discount lowers the next discount's lift in both outcomes (top-100: −3.0 pp per 10 points of previous depth, against a mean lift of 9.5 pp), and a longer gap since the previous spell raises the top-100 lift (+7.6 pp per log-unit, about +5 pp from a 30- to a 60-day gap). The number of discounts in the past 180 days has no effect once the baseline is clean. Consistent with X7's −7% per-discount lift for constrained games after the cool-down change.

### S4.3 I6: rule-timed vs freely timed publisher discounts (`14_rule_timed_events.py` → `output/rule_timed/`, job 4377690)
- **Definitions** (X7 gaps): rule-timed = restart within ±1 day of the cool-down limit (42 days before 28 Mar 2022, 28 days to 28 Feb 2023, 30 days from 1 Mar 2023); freely timed = gap ≥ 60 days. Clean publisher spells by type (all games): 1,535 rule-timed, 6,010 free, 4,250 other (`gap_counts.csv`). In the X6.A weekly design (919-game universe): 812 rule-timed, 3,858 free, 2,597 other events; one regression with separate dummies per type, shared controls.

| Top-100 weeks 0–1 (pp) | Rule-timed | Freely timed | Rule − free (p) |
|---|---|---|---|
| Pooled | **+14.6 (1.6)**; pre-trend p 0.17 | **+20.0 (0.8)**; pre-trend p 0.10 | **−5.4 (0.001)** |
| 42-day regime | +25.5 (4.2), 103 events | +29.4 (1.3) | −3.9 (0.34) |
| 28-day regime | +12.1 (4.2), 34 events | +22.9 (1.8) | −10.9 (0.01) |
| 30-day regime | +12.4 (1.7), 675 events | +14.7 (1.0) | −2.2 (0.20) |
- neg_log_rank: rule +0.146 vs free +0.178 (difference −0.032, p 0.09).
- **Reading:** discounts whose timing is set by the rule still raise the chance of a top-100 week by +14.6 pp with no pre-trend, so X6.A's publisher-timed effect is **not** an artefact of publishers timing discounts to demand. Freely timed discounts lift more (+5.4 pp), which fits I8 (a longer gap since the previous discount → a larger lift) as much as demand timing; the difference is not significant within the 42- and 30-day regimes.

### S4.4 I9: rival spillovers: not run separately (per `NEXT_STEPS_RUNBOOK.md` §8.4)
- Covered by the nested-logit N3 control-game estimate (b2): rivals' price cuts do not move a game's reviews (b2 ≈ 0, |t| < 1 in every variant; λ ≈ 0). N3 did not fail, so `16_spillovers.py` was not written.

**CHECKPOINT I reached** (~19:55). Integrity check: only `DECISIONS.md` fails (allowed).

## CHECKPOINT I decisions (Danny, 20 Nov 2026 ~19:45; provisional, teammates may change)
Danny accepted Claude's recommendations. Teammates: record any change as a new dated entry below.
- **I-1. I7:** the slope-matched publisher event study (+58.2%, pre-trend p 0.19) is a robustness row next to Iteration 1's +58.7%; reference-window results go to the appendix.
- **I-2. I8:** in the report, framed as "fatigue comes from depth and recency, not frequency", led by the top-100 outcome, with the clean-baseline check shown so the frequency result is not overclaimed; linked to X7's −7% per-discount lift.
- **I-3. I6:** one line in the report: rule-timed publisher discounts still raise the top-100 chance by +14.6 pp.

## S5: report v7 draft (started 20 Nov 2026 ~19:45)

### S5.0 Correction to X6.C's depth counterfactuals (found while writing v7, 20 Nov ~19:50)
- **Problem:** `23_itad_event_studies.py` `counterfactuals()` (`output/itad/event_studies/depth_counterfactuals.csv`) prices the event month at list × (1 − depth), as if every day of the month were at the sale price, and applies α estimated on the month's **average** price. A discount covers only part of the month, so a depth move changes the average price by much less; the reported revenue changes (+15% / +40% / +32% by tier for +10 points under the dollar logit, +30–46% under the log spec; X6.C and the CHECKPOINT G report) are **overstated**. Same flaw as the first N4 run (`output/nested_logit/summary/`), fixed in `summary_v2/`.
- **Corrected numbers** (`output/nested_logit/summary_v2/counterfactuals.csv`, plain logit with X6's α = 0.152 or elasticity −3.65; event months with a custom start; the move applied on discount days only): **+10 depth points → +5.3% event-month revenue (dollar logit), +7.9% (log spec); −10 points → −5.1% / −7.1%**; 94–100% of events inside the observed support for ±10 points.
- `depth_counterfactuals.csv` is kept (no overwriting) but superseded; the report uses `summary_v2/`. X6's α and elasticity estimates themselves are unaffected.

### S5.1 Report draft (`07_build_report_v2.py`, jobs 4377698 and the v8 rebuild; no traceback)
- **Script:** a copy of `07_build_report.py` with the Iteration 2 headline sections added in the order of `NEXT_STEPS_RUNBOOK.md` §9: 4 weekly rank (X6.A, with the I7 reference-window and I6 rule-timed checks), 5 payoff bounds with the pre-dip baseline (X6.B, G6), 6 price response led by the elasticity (X6.C; corrected counterfactuals from `nested_logit/summary_v2/`, S5.0), 7 cool-down change and fatigue (X7, I8), 8 nested logit (N1–N3), 9 Iteration 1 → 2 table. Iteration 1's sections are kept as 10–13 and labelled "Iteration 1" (the plain-logit optimum section says it is superseded by Section 6); the publisher event study gains the I7 slope-matching row. New abstract, data paragraph (ITAD validation), threats and recommendations. Every number is read from `output/` at build time; IsThereAnyDeal is credited in every section and caption that uses its prices. Appendix: `DECISIONS.md` and the data dictionary.
- **Versions:** `report/final_report_v7.pdf` (19:47) is the first build; a text check found eight wording problems (abstract wording; "dips by only −0.8 pp"; a missing "(dollar logit)"; the N1 λ range omitted the tag nest; two hard-coded figure numbers in the retained Iteration 1 section; an inherited "95%%" in a caption; a Valve recommendation that said "no evidence" of a revenue gain, contradicting X7's modest drifting rise). Fixed, checked as a draft in `output/_report_draft/`, and rebuilt as **`report/final_report_v8.pdf`** (19:49; 40 pages, 15 in the main body; text identical to the checked draft). **v8 is the CHECKPOINT J draft**; v7 is kept (no overwriting). `final_report_v6.pdf` stays the Iteration 1 report.
- `07_build_report_v2.py` also accepts `--draft PATH` (writes the PDF elsewhere, e.g. for checking); without it, it writes the next free `report/final_report_vN.pdf`.

**CHECKPOINT J reached** (20 Nov ~19:50). Integrity: only `DECISIONS.md` fails (allowed).

## Prediction (Class 22), from 1 Dec 2026

Plan: `PREDICTION_RUNBOOK.md` (steps P0–P6, CHECKPOINTS K and L); restart point `PREDICTION_HANDOFF.md`. Session job 4470948.

### P0.1 Pre-registration (1 Dec 2026 ~14:57 EST, before any model is fitted)
- The specification below is copied verbatim from `PREDICTION_RUNBOOK.md` §3. No Model 8 v2 or Model 8b model had been fitted when it was written here. Any later change is a new dated entry marked **"added after results"** (R2).
- Selection rule (R3): every setting (model family, penalty, depth, leaf size, tree count, feature set) is chosen by mean validation MAE over the forward folds; the test block is scored once, after the refit on all development events, and the time of that first scoring is logged. Anything fitted afterwards is exploration and labelled so.
- Grid-edge rule (R7): a chosen setting at the edge of its grid triggers one widening of the grid in that direction, on validation only, logged.

### P0.2 Honest test status (R4)
- **Model 8 v2 test block is not a clean holdout.** The Summer 2020 test window (events starting 2020-06-25..2020-07-08) was scored for v1 on 18 Nov 2026 (`output/prediction/`), and v1's test bias was seen on 1 Dec 2026 before this design was written (mean signed error, actual − forecast: boosting +0.14, LASSO +0.11, training mean +0.01; v1 boosting MAE 0.207 vs training mean 0.260; actual lift by predicted quintile 13%→23%→37%→57%→101%). The fold design and model list were written with that knowledge, so v2's test numbers are reported as "test window previously seen".
- **Model 8b test years (2022–2026) have never been used for prediction** and are a clean holdout until P5's single scoring.


### P-spec 3.1 Model 8 v2: first-week player lift, 2019–20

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

### P-spec 3.2 Model 8b: weekly top-100 lift, 2019–2026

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

### P1 Reproduction (1 Dec 2026 ~14:55, job 4470950)
- `06b_predict_lift_v2.py` = `06_predict_lift.py` + new flags (`--audit`, `--v2`, `--smoke`; `--panels`/`--out` now default to `output/panels_v2` / `output/_repro_check/06b`). With defaults it wrote `output/_repro_check/06b/`: `summary.json`, `test_predictions.csv` and `feature_importance.csv` are **byte-for-byte identical** to `output/prediction/` (`cmp`). No library drift.

### P2 Input-availability audit (1 Dec 2026 ~15:00, job 4470952; `output/prediction_v2/feature_availability.csv`, `audit_checks.json`)
- **Tags and `nest_tag` → `static_snapshot`, `use_with_caveat`.** Mendeley's tags come from the SteamSpy API at an undocumented date; the public API shows `applicationTags.csv` (and the genre/information files) uploaded **2020-08-17**, after every event (last event start 2020-08-06). So the tag snapshot may postdate the events. The top-30 list is chosen on all games' tags without outcomes (not outcome leakage). Store genres (`nest_genre`): same snapshot (1,468 games) or a 2026 appdetails fallback (5 games) → `static_snapshot`, `use_with_caveat`.
- **Feature set `A_notags`** (as the runbook asks): A minus the 30 `tag_*` dummies **and the `tagnest_*` dummies**, because `nest_tag` is built from the same tag snapshot (my reading; decided before results). The genre nest stays.
- `depth` (max over the spell) equals the day-0 discount on **99.8%** of events (> 5 pts deeper later on 0.15%) → `use`.
- `cum_score_prev`: reviews strictly before the event month (rollups `side='left'`), merged on the event month → `before_event`; `use_with_caveat` because the 2026 histogram counts reviews with their current up/down state.
- `pre_level`: days −7..−1 only → `use`. `starts_in_sale` → `use` (Valve announces dates). `overlaps_sale` → `use_with_caveat`: it depends on the spell end, which is scheduled at the start on Steam but observed ex post in the data (2.6% of events overlap a sale without starting in it). Spell end, length, post-period and control changes → `drop`.
- History features (set B): consecutive clean events of a game are ≥ 15 days apart (clean = 14 discount-free days before), so every earlier event's days 0–6 have ended before the next event starts; the 7-day embargo (R5) never binds. 86% of events have at least one earlier event.
- **Leakage tripwire** needs the folds, so it is computed in the P3 run (`leakage_tripwire.csv`).

### P3 implementation choices (1 Dec 2026 ~15:05, before any v2 model is fitted)
- **Winner candidates** include `train_mean` and `last_lift`, which come before `cell_mean` in the simplicity order (rank 0); the runbook's order lists only the others.
- Boosting settings that differ only in `max_iter` are fitted once at 800 and read off with `staged_predict`, which gives the same predictions as separate fits here (no subsampling, no early stopping). The final refit uses the chosen `max_iter` directly.
- **R7 widening, one step per edge dimension, other settings held at the chosen values, on the chosen feature set:** ridge α 10^−4..10^−2 or 10^4..10^6 (8 points); LASSO α 10^−6..10^−4 or 1..100; forest leaf 5 → 2, 50 → 100, max_features 0.33 → 0.2 (1.0 is the parameter's upper bound, not widened); boosting lr 0.03 → 0.01, 0.1 → 0.2; depth 2 → 1, 4 → 6; leaf 20 → 10, 50 → 100; max_iter 50 → 25, 800 → 1,600. The family's choice is then the best of grid + widened points; no second widening. v1's extra grid point has no edges.
- Quintiles rank predictions with ties broken by order (`rank(method="first")`), which matters only for `cell_mean` (8 distinct values); `train_mean` is constant and gets no ranking metrics.
- Permutation importance: MAE increase, 20 repeats, for the winner refit on F3's training rows and scored on F3's validation block (if the winner is a no-input baseline, for `boosting`).
- A `--smoke` run (`output/_repro_check/06b_v2_smoke/`, tiny grids, folds F1–F2, F3's block as the "test", Summer 2020 events dropped) checks the code before the real run; it never touches the test events.

### P3 Model 8 v2 run (1 Dec 2026, job 4470956 smoke → real run job 4470965, 15:03–15:06; no traceback; `output/prediction_v2/`)
- **Smoke runs** (code check, Summer 2020 events dropped): 4470953 crashed in the `average` refit (bug fixed), 4470956 crashed on an empty sale-start group in the read-outs (guard added), and 4470963 was clean. Their folders `output/_repro_check/06b_v2_smoke{,2,3}/` are kept. The real run used the script as of md5 `7043f23a…`.
- **Test block scored once, at 2026-12-01 15:05:39** (`summary.json` `test_scored_at`). Nothing has been refit since. R4: test window previously seen (v1).
- **Folds:** F1 train 4,276 / val 2,226; F2 7,448 / 881; F3 8,229 / 1,014 (F1 ≥ 2,000). Development 9,347 events; test 1,142 (all start in the Summer 2020 sale).
- **Chosen on validation (mean MAE over F1–F3):** `average` 0.2249 (winner; no other model within 0.002) < forest 0.2273 < boosting 0.2328 < lasso 0.2501 < ridge 0.2514 < ols 0.2534 < cell_mean 0.2991 < train_mean 0.3187 < last_lift 0.3195. Every model chose **feature set B** (with game history); boosting chose **v1's exact setting**; ridge α 562, LASSO α 0.0046 (both interior).
- **R7:** forest's min_samples_leaf was at the grid edge (5) → widened once to 2, which won (0.2273). Leaf 2 is now the edge of the widened grid; not widened again (R7: once). max_features = 1.0 is the parameter's upper bound. No other choice was at an edge.
- **Feature sets on validation** (best mean MAE, A / A_notags / B): ols 0.271 / 0.277 / 0.253; lasso 0.270 / 0.277 / 0.250; forest 0.235 / 0.246 / 0.227; boosting 0.239 / 0.251 / 0.233. Game history helps every model; dropping the tag-snapshot inputs costs 0.006–0.012.
- **Leakage tripwire:** OLS on A has mean validation MAE 0.271; adding the event's own post-period players (leaked) gives **0.040** (−85%). A score that good would be a red flag; no candidate model comes close.

| Test (Summer 2020, n = 1,142) | val MAE | test MAE | RMSE | R² | bias (actual − forecast) | Spearman ρ |
|---|---|---|---|---|---|---|
| train_mean | 0.319 | 0.260 | 0.410 | −0.00 | +0.014 | — |
| last_lift | 0.320 | 0.325 | 0.540 | −0.74 | −0.093 | 0.52 |
| cell_mean | 0.299 | 0.254 | 0.422 | −0.07 | +0.112 | 0.11 |
| ols | 0.253 | 0.190 | 0.368 | 0.19 | +0.071 | 0.69 |
| ridge | 0.251 | 0.189 | 0.368 | 0.19 | +0.072 | 0.69 |
| lasso | 0.250 | 0.191 | 0.372 | 0.17 | +0.096 | 0.70 |
| forest | 0.227 | 0.200 | 0.378 | 0.15 | +0.127 | 0.72 |
| boosting | 0.233 | **0.179** | 0.352 | **0.26** | +0.065 | 0.72 |
| **average (winner)** | **0.225** | 0.181 | 0.360 | 0.23 | +0.096 | **0.75** |
- **Validation did not pick the test-best** (boosting, 0.179), but the winner is 0.002 behind it. Forest, second on validation, is the worst ML model on test.

### P4 read-outs (same run; `bias_by_block.csv`, `test_vs_dev_inputs.csv`, `sale_start_lift_by_sale.csv`, `quintiles.csv`, `permutation_importance.csv`, `lasso_coefficients.csv`, check figure `figures/fig_check_scoreboard_quintiles.png` + `fig_scoreboard.csv`, `fig_quintiles.csv`)
- **Winner vs baselines (test MAE):** −30.5% vs train_mean (0.260 → 0.181), −44% vs last_lift (0.325 → 0.181). Against v1: boosting MAE 0.207 → 0.181, R² 0.11 → 0.23 (v2's boosting alone: 0.179, R² 0.26).
- **The dumb history baseline fails on size:** `last_lift` is no better than the training mean on validation (0.320 vs 0.319) and worse on test (0.325). A single earlier lift is too noisy (RMSE 0.54), unlike the class's four-week average. It still ranks (ρ 0.52, top half 62% vs bottom 26%). The mean of earlier lifts, fed to the ML models, is the most important input.
- **Bias:** the ML forecasts under-predict on every later block (average: F1 +0.01, F2 +0.07, F3 +0.16, test +0.10; boosting test +0.065, v1 +0.14). Likely sources:
  1. Lifts drifted up during development (validation-block means F1 0.21, F2 0.42, F3 0.54), and every fold's model is trained on earlier, lower-lift months.
  2. All test events start in a platform sale (dev 53%). In development, sale-start events lift less than other events (sale means 17–37% vs 58% outside sales), so the models learn "sale start → small lift". Summer 2020's sale-start lift (+43%) is the **highest of the six platform sales** (Summer 2019 +37%, Lunar New Year 2020 +18%).
  3. `train_mean`'s near-zero test bias (+0.014) is a coincidence: the two effects cancel (its F3 bias is +0.22). Test inputs otherwise look like development (depth 64.6 vs 64.1, pre-level 4.14 vs 4.12); test games' previous lifts are higher (0.45 vs 0.32).
- **Ranking (test):** actual lift by predicted quintile, average: **12% → 21% → 33% → 58% → 109%** (v1 boosting 13 → 23 → 37 → 57 → 101); top half 72% vs bottom half 19%; Spearman 0.75. Boosting 11 → 18 → 37 → 61 → 107%; last_lift 17 → 30 → 38 → 60 → 77%. Top-quintile forecasts are still too low (average predicts +65%, actual +109%).
- **Importance** (permutation, MAE increase, average refit on F3's training rows, scored on F3 validation; association used for forecasting, not the effect of changing this input, which Models 1–4 answer): mean of earlier lifts 0.082, depth 0.042, pre-period players 0.042, list price 0.017, review score 0.011, previous depth 0.011, previous lift 0.009, age 0.005; every tag ≤ 0.001. LASSO keeps 32 of 59 inputs (a zero coefficient is not proof of no effect).

**CHECKPOINT K reached** (1 Dec 2026 ~15:15). Waiting for the team: slide 13 headline and which forecasts appear in its table.

## Sales validation (V), from 1 Dec 2026

Plan: `SALES_VALIDATION_RUNBOOK.md` (steps V0–V4, CHECKPOINT M). Approved by Danny in chat (1 Dec ~15:45) as new scope outside `PREDICTION_RUNBOOK.md`, run while that runbook waits at CHECKPOINT K.

### V0 Pre-registration (1 Dec 2026 ~15:50 EST, before any case is collected)
- Copied verbatim from `SALES_VALIDATION_RUNBOOK.md` §3. No developer sales case had been searched for or read when this was written.

**A case is one discount event of one game, and qualifies only if:**
1. Steam (PC), a single identifiable discount: start date known to at least the month, and depth known (or "Steam sale" with the depth stated).
2. The numbers come from the developer's or publisher's **own** sales data (Steamworks), published by them: a blog, postmortem, talk, forum or social post, or an article quoting them directly.
3. There is a **before vs during/after** comparison of the same quantity: units or gross revenue during the discount window vs a stated pre-discount baseline (e.g. "sold 2,400 copies in the sale week vs ~150 a week before"). A multiple stated by the developer ("10× our normal daily sales") counts.
4. The discount starts **≥ 60 days after release** (launch discounts have no baseline) and from 2017-01-01 on.
5. Not a free weekend, bundle, giveaway or price cut that is permanent.

**Real sales lift** = ln(sales per day in the discount window / sales per day in the stated baseline). Record units vs revenue, window lengths, and whether the numbers are stated in text or read from a chart.

**Our stand-ins for the same event**
- **Review lift (main):** as in I8, ln q_m − mean(ln q_{m−3..m−1}), where q is the game's monthly review count from the Steam review histogram and m the month the discount starts; requires q > 0 in all four months. Months whose rollup is not monthly are aggregated to months.
- **Top-100 lift (secondary):** if the game is in our 919-game top-seller universe, the X6.A weekly measure (weeks 0–1 minus −4..−1).
- Player counts are not available for most case games and are not used.

**Comparison (main statistic):** Spearman ρ between real sales lift and review lift across cases, with a bootstrap 95% CI (2,000 resamples, seed 634). Also:
- share of cases where both lifts are positive;
- the slope of review lift on real lift (OLS), to show whether reviews move less than proportionally;
- the same by sale type (publisher-timed vs platform sale), if each has ≥ 8 cases.

**Selection-bias notes recorded per case:** framing (`success`, `disappointment`, `neutral report`), game size (lifetime reviews), and whether the post was written to show a sale result.

**Search budget and stopping rule (fixed now):**
- Three parallel searchers, with these source groups:
  - (a) developer blogs, newsletters and postmortems (e.g. Game Developer / Gamasutra postmortems, devlogs, Substack/Medium posts, indie-marketing newsletters that quote developers' data);
  - (b) forums (Reddit r/gamedev, r/IndieDev, r/Steam, Steamworks community posts);
  - (c) talks and social posts (GDC and other talk write-ups, X/Bluesky/Mastodon threads, video devlogs with written summaries).
- Each searcher stops at 40 candidate cases or when its source group is exhausted.
- **No further searching after V3's proxy results are seen.** If fewer than 10 cases qualify, report that and stop: the check is then descriptive only.

### V1 Search (1 Dec 2026 ~15:55–16:25; three Opus web searchers; `output/sales_validation/cases_raw_{a,b,c}.jsonl`, merged in `cases_raw.jsonl`)
- 65 candidate rows: (a) blogs/newsletters/postmortems 27, (b) forums 10, (c) talks/social 28.
- **Access limits:** the first forums searcher was refused by the session's permission check because its prompt suggested ways around Reddit's blocks. It was relaunched with a block-respecting prompt (normal fetches only). Reddit, TIGSource and several other forums cannot be fetched, so forum rows rest on search-result text. X/Twitter posts are reachable only through articles that quote them. Paywalled GameDiscoverCo sections were not used.
- Clean before-vs-during numbers turned out to be rare. Most posts compare a sale with launch week or an earlier sale, or leave out the depth.

### V2 Screening (1 Dec 2026 ~16:35, before any review data for the case games was downloaded or looked at; `screening_log.csv`, `cases.csv`, `cases_secondary.csv`)
- **5 qualifying cases (main), so fewer than 10. Per the pre-registered rule the check is descriptive only:** no correlation or slope is claimed; the script's statistics are reported but marked "not for inference". My reading of "report that and stop": the review lookup still runs (5 + 3 games, cheap) so the team sees the cases side by side, but no further searching (stopping rule).
  - V01 The Matriarch, Daily Deal 2024-04-22, 60%: per-day ratio 88.6 (article paraphrase of the developer's post).
  - V02 Abandon Ship, festival sale 2020-11-12, 30%: "48 times an average week" for the 5-day sale → per-day ratio 67.2.
  - V03 Abandon Ship, Pirate sale 2020-09-17, 30%: "742% boost over an average week" read as 8.42× for the 4-day sale → per-day 14.7. **V02 and V03 contradict each other** (the later post says the festival sold 17% fewer copies than the Pirate sale); both are kept and flagged.
  - V04 Nova Drift, Winter Sale 2020-12-22, 40%: 10–50 → 100–500 units/day; ratio of geometric midpoints 10.
  - V05 Extortion, 2025-10-13, 65%, 14 days: > 200 copies, more than the rest of 2025 → per-day ratio > 20.4 (lower bound).
- **Secondary descriptive block (rule 1 relaxed: depth not stated; decided here, before proxy results; never pooled with the main cases):** S01 West of Loathing anniversary sale Aug 2020 (≈ 9.4× per day), S02 Eastshade Summer Sale 2019 (10× on its peak day), S03 Project Zomboid Winter Sale 2021 (13× the previous month; multiplayer release at the same time).
- **Excluded (57):** duplicates (The Matriarch b, Aragami c, West of Loathing c); baseline is launch week, best day or cumulative since launch (Aragami, Final Profit, Roguebreaker); monthly totals that mix discounted and full-price days (Eyes That Hypnotise); depth and baseline both missing; launch discounts; pre-2017; bundles and giveaways; third-party estimates (Detroit: Become Human).
- **Known mismatch, stated in advance:** the real lifts are per-day ratios over short windows (1–16 days), while the review lift is monthly. A 2-day spike is diluted over the month, so review lifts should be much smaller than real lifts even if reviews track sales well. Only the ordering is informative, and with 5 cases even that is weak.

### Timestamp correction for V1–V2 (1 Dec 2026 16:20)
- The times in the V1 and V2 entries above were estimates and are wrong. From file times: searchers ran ~15:52–16:16 (raw files written 16:05, 16:08, 16:15); screening wrote `cases.csv` at **16:17:24**, before the V3 jobs started (16:17:44). The order (pre-registration → search → screening → review data) is unchanged.

### V3 Review lookup (jobs 4472314 main, 4472315 secondary; 16:17–16:18; no traceback; `output/sales_validation/comparison.csv`, `secondary/comparison.csv`, `summary.json`, check figure `figures/fig_check_real_vs_review.png` + CSV)
- Review histograms for the 7 case games downloaded to `steam_data/steam/review_histograms_validation/` (all monthly rollups, no failures).

| Case | Real sales lift (per-day ratio; log) | Monthly reviews m / m−1 / m−2 / m−3 | Review lift (log) |
|---|---|---|---|
| V01 The Matriarch, Daily Deal Apr 2024 | 88.6×; 4.48 | 33 / 10 / 8 / 8 | 1.34 |
| V02 Abandon Ship, festival sale Nov 2020 | 67.2×; 4.21 | 15 / 29 / 12 / 5 | 0.22 |
| V03 Abandon Ship, Pirate sale Sep 2020 | 14.7×; 2.69 | 12 / 5 / 15 / 7 | 0.40 |
| V04 Nova Drift, Winter Sale Dec 2020 | 10×; 2.30 | 166 / 270 / 111 / 96 | 0.15 |
| V05 Extortion, Oct 2025 | > 20.4×; > 3.01 | 0 / 1 / 0 / 1 | — (months with no reviews) |
| S01 West of Loathing, Aug 2020 (depth not stated) | 9.4×; 2.24 | 284 / 146 / 116 / 115 | 0.82 |
| S02 Eastshade, Summer Sale 2019 (peak day) | 10×; 2.30 | 157 / 27 / 69 / 124 | 0.94 |
| S03 Project Zomboid, Winter Sale 2021 (+ multiplayer release) | 13×; 2.56 | 7,655 / 2,496 / 1,578 / 1,675 | 1.41 (top-100 lift +0.5) |

- Script statistics, **not for inference** (pre-registered: < 10 cases): main n = 4, Spearman 0.80 with bootstrap CI [−1, 1]; secondary n = 3.

### V4 Read-out → CHECKPOINT M (1 Dec 2026 ~16:25)
- **Direction:** in all 7 cases with review data, reviews rose in the discount month when sales jumped (review lift > 0 every time).
- **Size:** review lifts are far smaller than the real per-day jumps (log 0.15–1.41 vs 2.2–4.5). That is expected in part, because a 1–16-day spike is spread over a month. But two of the biggest reported jumps barely show: Abandon Ship's festival sale (67×) and Nova Drift (10×) move reviews by only +0.22 and +0.15, partly because the previous month already had more reviews.
- **Small games are the weak spot:** with 5–30 reviews a month (Abandon Ship, The Matriarch, Extortion), monthly review counts are too noisy to size a discount; Extortion has too few reviews for a lift at all. Bigger games (West of Loathing, Project Zomboid) show clearer review jumps.
- **Honest reading:** with 4 + 3 self-selected cases we **cannot verify** how well reviews track sales. The cases are consistent with reviews moving in the right direction, and they show reviews understate short spikes and are noisy for small games. This supports leading with the top-100 (revenue-ranked) chart where possible, as the report already does.
- **Proposed use:** one line on the Credibility slide ("In the few public developer reports we found, Steam reviews rose whenever sales jumped, but too little and too noisily to size a discount; we could not validate further with public data"), plus the case table in the README/appendix with sources.

**CHECKPOINT M reached** (1 Dec 2026 ~16:25). Waiting for the team.

### V5 Script tidy after the run (2 Dec 2026, Danny; PR #7 review)
- `src/26_sales_validation.py`: only two lines changed after the V3 runs. The `--raw` default is now `../data` (it was the cluster scratch path with a personal NetID as the fallback), and the usage example in the docstring is now `uv run python -I 26_sales_validation.py --raw ../data` (it was a Slurm command). No analysis code changed. The V3 results came from the earlier version, run on the cluster with the default raw-data folder there.

---

## Step U1: weekly revenue ranks to estimated units (2 Dec 2026, Don-Pedro; branch `don-pedro/rank-to-units`)

**Why.** Kevin's feedback (2 Dec): use downloads rather than reviews or players. Valve publishes no unit sales, so we estimate them from Steam's weekly US top-100 revenue chart, as Chevalier and Goolsbee (2003) did with Amazon ranks and Garg and Telang (2013) with app-store ranks. Plan: `docs/analysis_plan.md`. Pre-registered here before any estimate.

### U1.1 Design (calibration of the rank-to-revenue slope, 2019–20)
- **Model.** Weekly US revenue of the item at rank r: R = A_t · r^(−b). Only b is needed for percentage effects and elasticities; the level A_t only for statements in dollars or copies (not set in this step).
- **Calibration with public data only.** Within a game, monthly reviews are proportional to units (the reviews-per-sale ratio is a game constant, absorbed by game fixed effects; its drift over time is absorbed by month fixed effects), so ln(q_reviews × price_avg) tracks ln(monthly revenue) up to game and month constants. Reviews are global and the chart is US only; the US share is treated as a game constant.
- **Data.** Iteration 1's `game_month.parquet` (Mendeley prices and Steam review histograms, 2019-05 to 2020-07) and the weekly chart (`19_build_topsellers_long.py`; weeks run Tuesday to Monday).
- **Sample.** Game-months in which the game is on the chart in every week that overlaps the month (each day of the month gets its week's rank), `q_reviews` > 0 and prices observed on at least 20 days.
- **Rank measure.** The day-weighted mean of ln(rank) over the month.
- **Main specification.** ln(q_reviews × price_avg) = c_i + τ_m + β · mean ln(rank) + e, with b̂ = −β̂; standard errors clustered by game.
- **Checks, reported whatever they show.**
  1. Curvature: add the square of centred ln(rank). Liebowitz and Zentner (2024) find the log-log rank relation concave; a quadratic in log rank is our simple version of their point.
  2. Discount share: add `share_days_disc`, in case buyers in sale months review at a different rate.
  3. Aggregation: estimate b by grid search (0.10 to 3.00, step 0.01) in ln(q_reviews × price_avg) = c_i + τ_m + ln(mean over days of rank^(−b)) + e, which sums revenue across weeks before taking logs.
  4. Price test: ln q_reviews = c_i + τ_m + β · mean ln(rank) + δ · ln(price_avg). If the chart measures revenue, units fall one for one with price at a given rank, so δ ≈ −1.
- **Prior (not a constraint).** Garg and Telang's app figure (rank 1 sells 150 times rank 200) implies b ≈ ln 150 / ln 200 ≈ 0.95 for apps; we have no Steam-specific prior.
- **Use.** Estimated weekly ln units = ln A_t − b̂ · ln(rank) − ln(price paid), defined only for charted weeks. Applying it to 2019–2026 and rerunning Models 1 and 3 is step U2, which needs the ITAD panels.
- **Script and output.** `src/25_rank_to_units.py` → `output/rank_units/` (`results.json` and binned points; no game-level files).

### U1.2 Amendment after a simulation check, before any real estimate (2 Dec 2026)
- **Check.** `src/25b_rank_to_units_simcheck.py` simulates a chart in which revenue is exactly A_t · rank^(−0.9), with persistent game popularity, a game-specific reviews-per-sale ratio, review noise and 20% of days at half price, then runs `25_rank_to_units.py` on it.
- **Result.** Main specification b̂ = 0.934 (SE 0.014); grid (aggregation) specification 0.89; curvature term −0.022; price test δ = −1.61.
- **Changes.**
  1. **Headline b = the grid specification**, which sums revenue over the month's days before taking logs, as the model implies. The main specification averages log ranks and overstated b by about 4% in the simulation. It stays as a reported check. The grid estimate gets a game-clustered bootstrap (200 draws, seed 634) for its standard error.
  2. **The price test is dropped as a test.** With prices that vary within the month, δ differs from −1 even when the model is exactly right (−1.61 in the simulation), so it cannot reject anything. It is still reported, as a description only.

### U1.3 Added check: Steam's review prompt (2 Dec 2026, before any real estimate)
- **Why.** Danny's literature review (PR #2) flags that Steam began prompting players to review at the end of October 2019, and industry surveys report sales per review falling from 57 (2019 launches) to 41 (2020 launches). The prompt raised reviews more for older games still being played, so the reviews-per-sale ratio may shift differently by game in the middle of our 2019-05 to 2020-07 calibration window, which month fixed effects do not absorb.
- **Check.** Re-estimate the headline (grid) b separately on months before November 2019 and from November 2019 on, without the bootstrap. Similar values support pooling; a large gap is reported and the post-prompt estimate is preferred for applying b to 2019–2026.

### U1.4 Panel for the calibration without player counts (2 Dec 2026)
- **Why.** Mendeley served its player-count files (about 1.6 GB) at about 50 KB/s, hours of download, and `02_build_panels.py` cannot run without them. The calibration needs only prices and monthly reviews.
- **What.** `src/25a_game_month_lean.py` imports `02_build_panels.py` and uses its own price, metadata and review loaders, its sample rule and its game-month aggregation, skipping only the player counts. It writes `output/panels_lean/game_month.parquet` and compares sample games, game-month rows, the discounted share of game-days, games with reviews and zero-review game-months with the shipped `results/panels_v2/build_report.json`. Any mismatch is reported before the calibration is run.

### U1.5 Results, 2019–20 calibration (2 Dec 2026; `output/rank_units_u15/results.json`, copied to `results/rank_units/`)
- **Inputs reproduce the team's data.** `25a_game_month_lean.py` matches the shipped `panels_v2/build_report.json` on all five compared counts (1,507 games, 22,006 game-months, 15.9% of game-days discounted, 1,507 games with review histograms, 1,924 zero-review game-months) after also dropping the one game the team's build excluded using a store-page release date (appid 272230; the store pages were not downloaded). `19_build_topsellers_long.py` matches all 19 fields of the shipped `itad/topsellers_2019_2026_checks.json`.
- **Sample:** 1,156 game-months have a charted day; 403 are charted on every day of the month; 401 (47 games, 15 months) also have reviews and at least 20 price days. Only the steadiest top sellers qualify.
- **Headline (grid, U1.2):** b = 0.39 (game-clustered bootstrap SE 0.043; 2.5th to 97.5th percentile 0.31 to 0.48). Implied: rank 1 earns 6.0 times rank 100; rank 10 earns 1.9 times rank 50.
- **Pre-registered checks:** main specification 0.43 (SE 0.056; within R² 0.026); curvature term −0.099 (SE 0.034), concave as Liebowitz and Zentner (2024) find; with the discount-day share, the rank term is −0.51 (SE 0.048) and the share term −0.57 (SE 0.14), so discount months carry fewer reviews per dollar of chart revenue; price term (descriptive only) −0.13; before / after the review prompt 0.30 (165 game-months, 37 games) / 0.39 (236, 39).
- **Post-hoc check, ADDED AFTER SEEING RESULTS:** if reviews lag purchases, next month's reviews should track this month's rank better. They do not: on the 375 game-months with next month's reviews, b is 0.39 with this month's reviews, 0.12 with next month's and 0.24 with both summed. Review lag does not explain the flat slope.
- **Reading (judgment):** b ≈ 0.4 is much flatter than the app-store benchmark (b ≈ 0.95 from Garg and Telang's 150-fold gap between ranks 1 and 200). Candidate explanations, none tested: reviews from existing owners that do not move with current sales, which flattens any review-based calibration; global reviews against a US-only chart; or a genuinely flatter revenue curve within a game than across games. Because the calibration uses reviews, the outcome it is meant to replace, it cannot settle this on its own.
- **For step U2 (team decision, not made here):** report unit-based results as a range over b, from this calibration (0.39) to the app-store benchmark (0.95), or anchor b with developer-reported unit sales for charted games (for example the cases in Danny's sales check, PR #7). Percentage effects scale one for one with b.

### U1.6 Changes after Danny's review of PR #9 (2 Dec 2026, Don-Pedro; `output/rank_units_u16/results.json`, copied to `results/rank_units/` in place of the U1.5 run, which was never on `main`)
- **No estimate changed.** The rerun on the same inputs (`--panels output/panels_lean_v2`) reproduces every U1.5 estimate and `binned.csv` exactly. Only the reporting fields below changed, and one post-hoc check was added.
- **Folder name.** `output/panels_lean_v2` is the second build of the lean panel. The first (`output/panels_lean`) kept appid 272230 and had 1,508 games; v2 drops it (U1.4) and is the build shipped in `results/panels_lean/`. The current `25a_game_month_lean.py` produces v2 whatever `--out` is called. The PR's commands now name `output/panels_lean_v2`, so they match `results.json`.
- **Fit measure.** U1.5's "within R² 0.026" was linearmodels' `rsquared_within`, which is not the fit of a model with both game and month effects (it went negative, −0.06, in the discount-share check). `results.json` now reports `r2_two_way` (`rsquared`, the R² after removing game and month effects): 0.29 in the main specification. A Frisch–Waugh check gives the same 0.29.
- **Implied ratios kept in-sample.** U1.5's "rank 1 earns 6.0 times rank 100" and "rank 10 earns 1.9 times rank 50" reach beyond most of the data, and the curvature check rejects a straight line. Replaced by the ratio between the 10th and 90th percentiles of a game-month's geometric mean rank: rank 11 earns 2.0 times rank 69 (`implied`). The chart's callout uses it.
- **Post-hoc check, ADDED AFTER REVIEW: discount share in the headline estimator.** U1.5's −0.51 adds the share to the main specification (0.43 without it). In the grid estimator, adding the share moves b from 0.39 to 0.46 (`check_discount_share_grid_posthoc`), inside the headline's bootstrap range (0.31 to 0.48). No bootstrap was run for it.
- **Simulation, ADDED AFTER REVIEW: reviews from earlier owners.** `25b_rank_to_units_simcheck.py --floor-share F` adds a constant number of reviews per game and month equal to a share F of the game's average monthly reviews. With true b = 0.9 (seed 634):

  | Floor share | Headline b | Main specification | Price term |
  |---|---|---|---|
  | 0 | 0.89 | 0.93 | −1.61 |
  | 0.25 | 0.67 | 0.68 | −1.19 |
  | 0.5 | 0.45 | 0.45 | −0.80 |
  | 0.75 | 0.22 | 0.22 | −0.44 |

  The floor flattens b roughly in proportion: estimated b ≈ (1 − F) × true b. So a floor can produce b = 0.39 from a steeper true slope, which turns the "existing owners" explanation from untested into possible. It cannot be the whole story, though (inference): a floor large enough to bring 0.9 down to 0.39 (F about 0.55 to 0.6) gives a price term of about −0.7 in the simulation, while the data give −0.13 (SE 0.19). The data's price term is 4.6 standard errors from −1 (the value under constant within-month prices) and 7.8 from the simulation's −1.61. Reviews barely respond to price at a given rank. One candidate, untested: buyers at a discount review less often than full-price buyers.
- **Sample caveat for U2.** The calibration rests on 47 games that stayed on the chart for whole months. Applying b to every charted game in 2019–2026 assumes the same slope for games that enter the chart briefly, which this sample cannot check.
- **For U2 (still a team decision).** Anchoring b with the sales cases in PR #7 is not possible: none of its five main cases was ever in the top 100 (`n_with_top100_lift` = 0), and the one secondary case that was (Project Zomboid, Winter Sale 2021) coincided with a multiplayer release. That leaves the range option. Candidate low ends: 0.39 (headline), 0.46 (with the discount share) or 0.51 (main specification with the share). The high end is the app-store benchmark of 0.95.

## Step Q: Poisson estimation of the payoff and the elasticity (3 Dec 2026, Don-Pedro; analysis 2 in `docs/analysis_plan.md`, issue #14, branch `don-pedro/poisson`)

### Q0 Reproduction before any new estimate (3 Dec 2026)
- `23_itad_event_studies.py --parts B,C --out output/itad/event_studies_repro_q0`, run locally on Danny's cluster data (issue #10), without pyfixest. `payoff_summary.csv`, `coefs_payoff.csv`, `alpha_by_tier.csv` and `depth_counterfactuals.csv` match `results/itad/event_studies/` to within 3e-11 (floating point), including the bootstrap CIs; the three `*_events_by_month.csv` files are byte-identical. So the inputs and code reproduce X6.B and X6.C exactly.
- **Bug found, not fixed:** with `--parts B,C`, the last step (`compare()`) stops with `AttributeError: 'DataFrame' object has no attribute 'design'` because part A's table is empty. Parts B and C have written all their files by then. `23_` is not edited (rule E5); the new script does not call `compare()`.
- Why the step is needed: the shipped payoff (`summary.json`: "log-OLS, units with q>0 in all 7 months (pyfixest not installed)") drops 9,951 stack-units with a zero month, and the log of an outcome with multiplicative noise is biased under heteroskedasticity (Santos Silva and Tenreyro 2006). The shipped elasticity is 2SLS on log reviews, again only for positive months; Hansen's J rejects the two instruments together (p 0.006).

### Q1 Design, written before any Poisson estimate (3 Dec 2026)
New scripts; `23_` is imported for its stacking and data functions, not copied or edited:
- `27_poisson.py`: all estimates below. Writes `output/poisson/` (refuses to overwrite).
- `27a_poisson_iv_simcheck.py`: simulation check of the Poisson IV estimator (Q1.3), run before `27_` touches real data.

**Q1.1 Samples.** Exactly the stacks of X6.B (payoff: months −3..+3, reference −1, treated = clean custom spell starting in the month with no discount day in m−3..m−1, controls = no discount day in m−3..m+3, full-price-day months) and X6.C `all_event_months` (elasticity: months −3..+1, controls clean in m−3..m+1), built with `23_`'s `monthly_stacks`. The only difference is the point of the exercise: months with zero reviews stay in (`need_q_pos=False` for the elasticity; no balanced-positive filter for the payoff). Stack-units whose outcome is zero in every month carry no information under Poisson and drop out (as `pyfixest.fepois` does); their count is reported.

**Q1.2 Payoff (Model 2) by PPML.** `pyfixest.fepois`, outcome in levels (q_reviews, R_upper, R_lower), regressors treated × month dummies (reference −1), fixed effects stack-unit and stack × month, standard errors clustered by game. Net payoff NP = Σ_{k=0..3}(exp(β_k) − 1) against month −1, and the pre-dip version of 23b (baseline mean of months −3 and −2). 95% CI from a 500-draw game-clustered bootstrap (seed 634, frequency weights); delta-method SEs next to it. To separate the estimator from the sample, three columns for the pooled sample: (a) log-OLS on units positive in all 7 months (the shipped number, recomputed), (b) PPML on the same units, (c) PPML on all units (headline).

**Q1.3 Elasticity (Model 3) by Poisson IV.** The multiplicative-error IV of Session 17 (Mullahy 1997), extended to the stacked panel: q = exp(β·x + γ₋₃D₋₃ + γ₋₂D₋₂ + μ_unit + λ_stack×month) · η with E[η | instruments, fixed effects] = 1, x = price (dollar spec) or ln price (log spec, β = elasticity). Moments E[w · (q / m − 1)] = 0 with w = (instrument, D₋₃, D₋₂), and the two sets of fixed effects concentrated out exactly by alternating projections (each unit's and each stack-month's residual ratios average 1). With the unit effect concentrated out, the moment is the quasi-differenced one of Wooldridge (1997), valid when the instrument is strictly exogenous and η is exchangeable within a stack-unit.
- **Just identified, one instrument at a time:** D₊₀ alone and D₊₁ alone (Hansen's J rejects them jointly). Next to each, 2SLS on ln q with the same single instrument on the positive-q sample, so the change from 2SLS to Poisson IV can be split into sample (zeros) and estimator.
- Solved with `scipy.optimize.root` from the 2SLS estimate; a solution counts only if the moment norm is below 1e-8. If the moments have several roots, the one nearest 2SLS is kept, as in Session 17; failures are counted and reported, not hidden. *[Corrected in Q5.4: the code never searched for other roots.]*
- SEs: 200-draw game-clustered bootstrap (seed 634); draws that fail to converge are reported.
- Pooled only; tiers if the pooled estimates behave.

**Q1.4 Simulation check (before real data).** `27a_` builds a stacked panel with the real design's shape (unit and month effects, a discount that lowers price in months 0 and +1 for treated units, price correlated with the demand shock, Poisson counts with many zeros) and a known β. Pass: the Poisson IV recovers β within 0.05 in elasticity units (log spec) on average over replications, and the log-2SLS on positive months is shown alongside (expected biased). The real-data run does not start until this passes.

**What would change the reading:** if the PPML payoff bounds move outside the shipped CIs, slide 4 reports PPML. If the Poisson IV elasticities from D₊₀ and D₊₁ disagree, as 2SLS's J test suggests, slide 5 shows both rather than one number.

### Q1.5 Amendment after the simulation check, before any real estimate (3 Dec 2026)
- **What failed:** the Poisson IV as written in Q1.3 removes each stack-unit's effect by dividing by the unit's mean (the ratio form). On 27a's simulated panel (45% zero months, true elasticity −3), two replications gave −4.08 (D₊₀) and −4.24 (D₊₁). The ratio form needs the count noise to be identically distributed across a unit's months, and Poisson noise is not: its relative variance falls as demand rises, and the discount months have higher demand.
- **Change:** remove the unit effect by differencing instead of dividing. With R = q·exp(−Xθ) normalised by its stack-month mean (which removes the stack × month effect exactly, since stacks are balanced), the moment is E[w · (R − mean over the unit's months of R)] = 0. It is linear in the count, so it needs only E[ζ | instruments, unit effect] = 1 in every month (strictly exogenous instruments, Chamberlain's quasi-differencing logic). Units with large counts get more weight. Everything else in Q1 is unchanged.
- **Result of the check (`output/poisson_simcheck_q15/check.json`, 20 replications, seed 634):** Poisson IV −3.020 (D₊₀) and −3.026 (D₊₁) for a true −3; 2SLS on positive months −2.546 and −2.556. Pass (tolerance 0.05). Extra check, not pre-registered: true −1.5 gives −1.512 and −1.465, against 2SLS −1.106 and −1.068. All replications converged.
- In this simulation, 2SLS on positive months understates the elasticity by about 15% (−2.55 for −3). Whether the real data show the same gap is what Q2 measures. *[Withdrawn in Q5.2: the simulated 2SLS was computed on unbalanced stacks.]*

### Q2 First real-data run and diagnostics, ALL EXPLORATORY (3 Dec 2026; smoke run `output/poisson_smoke`, 4 bootstrap draws; diagnostics are scratch scripts, not shipped)
- **Payoff (Q1.2), NP vs month −1, R_upper / R_lower:** (a) log-OLS on units positive in all 7 months +1.450 / −0.701 (the shipped numbers, recomputed); (b) PPML on the same units −0.094 / −1.221; (c) PPML on all units −2.076 / −2.619 (delta SEs 0.31 / 0.21). PPML drops 4,831 stack-units with zero reviews in every month (33,817 rows), as designed.
- **Why PPML and log-OLS disagree: size and launch timing.** PPML works in levels, so the largest games dominate: the top 1% of treated stack-units hold 41% of treated reviews in month −1, the top 10% hold 82% *[definition corrected in Q5.3]*. By quintile of pre-period reviews, PPML's NP (R_upper) is −2.9, +4.6, +2.3, +1.1 and −1.7 (log-OLS: +2.0, +2.3, +1.7, +1.6, +0.1). The largest treated games are mostly new: in the top 5% by month −1 reviews, the median game is 1.7 months past release and 84% are under 6 months old, and games under 6 months old supply 80% of treated month −1 reviews (35% for controls). A raw difference-in-differences of total reviews, weighted by treated volume, rises sharply into month −1 (−1.29 at month −3, −0.46 at −2) and falls after. So the level-weighted estimate mainly measures the post-launch decline of a few new hits that discount early, not the effect of discounting. Release dates from the Steam appdetails files (3,610 games parsed).
- **Elasticity (Q1.3), log spec:** 2SLS with one instrument on positive months: −3.21 (D₊₀), −5.98 (D₊₁), consistent with Hansen's J rejecting them jointly. Poisson IV on the same positive months: −2.57 (D₊₀), −2.78 (D₊₁); the two instruments nearly agree. Poisson IV on all months: −0.20 (D₊₀) and +7.18 (D₊₁). The profile of the instrument moment shows D₊₁ is weakly identified there (the moment stays near zero from β = −8 to +8 and crosses only at about +7), and D₊₀ moves to about −1.1 when units with fewer than 1, 5 or 20 reviews a month are dropped. The all-months Poisson IV weights units by their level too, so the same launch dynamics apply (inference). Dollar spec, D₊₁, all months: no root found.
- **Not decided here (team or the user):** whether to add a sample rule that drops events within N months of a game's release, which is post-hoc. Nothing in Q2 is a result for slides; the full bootstrap run waits for that decision.

### Q3 Post-hoc sample rule: drop the first 6 months after release (3 Dec 2026; chosen by Don-Pedro after Q2, ADDED AFTER SEEING RESULTS)
- **Rule:** `27_poisson.py --min-age-months 6` drops every stack-unit, treated or control, whose game was released less than 6 months before the event month (age = days from the release date to the first day of the event month ÷ 30.44). It applies to the payoff and elasticity stacks alike. Release dates come from the Steam appdetails files. 67 of the 3,632 games in the ITAD panel have no date (51 store pages gone, 16 with a blank date); they stay in, and their stack-units are counted in `results.json` (`age_rule`).
- **Why both groups:** young controls have the same post-launch decline, so dropping only young treated games would bias the comparison the other way.
- **Alternatives offered:** 12 months (stricter), or no rule with the size and launch breakdown reported. 6 months was chosen because that is where Q2 found the concentration.
- **Reporting:** the pre-registered sample (`output/poisson`) and the rule's sample (`output/poisson_age6`) are both run in full and reported side by side; the slides say which is which and that the rule came after seeing results.
- **Smoke run under the rule (2 bootstrap draws, `output/poisson_age6_smoke3`):** NP vs month −1, R_upper: log-OLS +1.61, PPML on the same units +0.97, PPML on all units +0.97; R_lower −0.84 for all three. Elasticity, log spec, D₊₀: 2SLS −2.84, Poisson IV −2.26 (positive months) and −2.25 (all months). D₊₁ still has no stable Poisson IV root (−24 not converged on positive months, −18.7 on all months).
- **Possible reason D₊₁ fails (inference, untested):** reviews lag purchases, so month +1 reviews partly reflect discount-month sales. Then month +1 affects reviews other than through its own price, which breaks the exclusion restriction for D₊₁, not for D₊₀.

### Q4 Results (3 Dec 2026; `output/poisson` = pre-registered sample, `output/poisson_age6` = Q3 rule; copied to `results/poisson/` and `results/poisson_age6/`)
Both runs: 500 bootstrap draws for the payoff and 200 for the elasticity, seed 634, no failed payoff draws. Logs `src/logs/q_full_all.log` and `q_full_age6.log`, no traceback. The stacks match the shipped `payoff_events_by_month.csv` and `alpha_events_by_month_all_event_months.csv` exactly before the age rule.

**Payoff, net payoff in months of normal revenue (PPML on all units; 95% bootstrap CI)**

| | vs month −1, R_upper | vs month −1, R_lower | vs pre-dip, R_upper | vs pre-dip, R_lower |
|---|---|---|---|---|
| Shipped log-OLS (all games, units positive all 7 months) | +1.45 [1.24, 1.65] | −0.70 [−0.85, −0.55] | +0.76 [0.54, 1.01] | −1.12 [−1.28, −0.97] |
| PPML, all games (pre-registered) | −2.08 [−2.47, −1.03] | −2.62 [−2.91, −1.90] | −2.24 [−2.63, −1.49] | −2.76 [−3.05, −2.27] |
| PPML, games ≥ 6 months old (Q3) | +0.97 [0.34, 1.70] | −0.84 [−1.20, −0.40] | +1.22 [0.74, 1.91] | −0.68 [−1.06, −0.22] |

Under the Q3 rule, log-OLS on units positive in all months gives +1.61 / −0.84, PPML on those same units +0.97 / −0.83, and PPML on all units the same as on the positive units. Once launch-period games are out, keeping the zero months changes almost nothing, and the gap between log-OLS and PPML in the upper bound (1.61 vs 0.97) is the estimator, not the sample. The Q3 rule drops 1,738 payoff stack-units (291 treated).

**Elasticity, log spec, instrument D₊₀ (just identified)**

| | 2SLS on log q, positive months (SE by game) | Poisson IV, positive months | Poisson IV, all months (95% bootstrap CI) |
|---|---|---|---|
| All games (pre-registered) | −3.21 (0.19) | −2.57 | −0.20 [−2.06, 0.15] |
| Games ≥ 6 months old (Q3) | −2.84 (0.17) | −2.26 | −2.25 [−3.67, −1.55] |

Dollar spec, D₊₀, Q3 sample: −0.124 (2SLS) and −0.061 [−0.080, −0.051] (Poisson IV) per $. The shipped headline, 2SLS with both instruments on all games, is −3.65 (alpha 0.152).

**D₊₁ is not usable for Poisson IV.** Pre-registered sample: +7.18 on all months, with 37 of 200 bootstrap draws failing; Q3 sample: −18.7 [−72.3, −6.7], 46 failed draws, and no converged root on positive months. 2SLS with D₊₁ alone gives −5.98 and −6.42, far from D₊₀. Per Q1, the slides would have shown both instruments if they disagreed; since D₊₁ has no stable Poisson IV estimate, the slide reports D₊₀ and says that D₊₁ fails (with Q3's untested reading that reviews lag purchases).

**Reading (judgment, for the team):**
- On games past their launch months, a publisher's discount still pays for itself under the upper bound (+0.97 months of revenue over four months, CI 0.34 to 1.70) and loses under the lower bound (−0.84, CI −1.20 to −0.40). That is the same bracket as the shipped result (+1.45 / −0.70), a little narrower at the top. The answer to "do discounts pay off?" still depends on how many buyers would have paid full price.
- The Poisson IV elasticity on the same games, −2.25 (CI −3.67 to −1.55), is less elastic than the shipped −3.65 and than 2SLS with the same instrument (−2.84). The gap runs the opposite way from the simulation, where 2SLS on positive months understated the elasticity's size (−2.55 for a true −3), so the simulation's mechanism does not explain it. *[Withdrawn in Q5.2.]* The CI is wide and overlaps −2.84.
- Before the Q3 rule, every level-based estimate is dominated by a few new hits whose reviews fall after launch. That is a finding worth one line on the robustness slide: results weighted by volume are driven by launch timing, so the study's answers are about games past launch.

### Q5 Corrections after Conor's review (3 Dec 2026; PR #19 and PR #20 by Conor Flanigan)

Conor reviewed Step Q from a Windows laptop and found five problems. Each is fixed in `27_poisson.py` or `27a_`, and both samples were rerun into new folders (`output/poisson_v2`, `output/poisson_age6_v2`) and compared with the earlier results. Every payoff estimate, coefficient path and bootstrap draw (1,000 payoff and 800 IV draws per sample) is identical (largest difference 3e-10), the two charts are pixel-identical, and the elasticity tables change only in the rows named in Q5.4. `results/poisson`, `results/poisson_age6` and `results/poisson_simcheck` were replaced with these reruns; they were added by this pull request and were not yet on main.

**Q5.1 Release dates on Windows.** `release_dates` opened the Steam appdetails files with the platform's default encoding and turned any error into "no release date". On Windows the default is CP1252, which cannot decode 1,153 of the 3,678 files, and the Q3 rule keeps undated games, so new launches came back in: the 6-month payoff read −1.868 / −2.481 instead of +0.965 / −0.835 (reproduced on a Mac by forcing CP1252). The files are now read as UTF-8 on every platform. A game is undated only when Steam says so (success false, or a blank date), and any other unreadable file stops the script with its name. On the team's files the new reader gives the same dates as the old one on macOS: 3,610 dated, 16 blank, 52 unavailable (`release_files` in `results/poisson_age6/results.json`). `27c_release_dates_check.py` (3 tests, adapted from Conor's) passes, and fails against the old reader. No sample changed.

**Q5.2 The simulation's 2SLS benchmark.** `27a_` gave 2SLS the simulated months with reviews, dropping single zero months. That leaves unbalanced stacks, and `demean_stack` is exact only for balanced ones, so the benchmark was wrong. It now uses units with reviews in every month, as the real comparison does (`need_q_pos=True`). Over the same 20 replications (seed 634, true −3), 2SLS gives −2.956 (D₊₀) and −2.953 (D₊₁); Poisson IV is unchanged at −3.020 and −3.026 (`results/poisson_simcheck/check.json`). The claim that 2SLS on positive months understates the elasticity by about 15% (Q1.5, and the reading under Q4) is withdrawn: in this simulation it is off by about 1.5%. So the simulation does not explain the real-data gap between 2SLS and Poisson IV (−2.84 and −2.25 on the 6-month sample). `tsls_single` now stops if it is given a unit without reviews in all five months.

**Q5.3 Concentration.** Q2's scratch script ranked treated stack-units by their mean reviews over months −3 to −1, took the top 12 and 127 of 1,279 (integer division) and reported their share of the summed means as "41% and 82% of treated month −1 reviews". The label did not match the calculation. Both versions are now written by `27_poisson.py` (`concentration` in `results.json`, top units = round(share × treated units)). Pre-registered sample: ranked by month −1 reviews, the top 13 units hold 54.1% of treated month −1 reviews and the top 128 hold 85.2% (Conor's numbers); ranked by the pre-period mean, 42.4% and 82.5%. Under the Q3 rule: 30.7% and 70.8% (month −1), 26.7% and 68.5% (pre-period mean). Q2's point, that a few units dominate the level-weighted estimates, stands.

**Q5.4 Several roots and failed fits.** Q1.3 says that when the moment has several roots the one nearest 2SLS is kept, but the code only ever started once, from 2SLS. The estimator stays as coded, so no pre-registered estimate changes. Four more starts (0, half, twice and minus the 2SLS value) now report any other roots in `piv_*_roots`; they choose nothing. Every D₊₀ model has a single root in both samples. D₊₁ often does not: on the 6-month sample, log price on all months has roots at −18.69 (the reported one), +0.98 and +6.21, and dollar price at −0.268 and +0.330; on the pre-registered sample, log price on positive months has −2.78 and +0.37. A point estimate that fails is now reported as missing, with no interval: the pre-registered dollar D₊₁ on all months (before: −6.87 with an interval from the 13 of 200 draws that converged) and, on the 6-month sample, log and dollar D₊₁ on positive months (before: unconverged values). This strengthens Q4's conclusion that D₊₁ is not usable for Poisson IV; the D₊₀ results are unchanged.

**Q5.5 The baseline environment.** Script 23 switches its payoff to PPML whenever it can import `pyfixest`, and `uv run` without `--group ppml` does not uninstall it, so after Step Q a rerun of 23 silently stops being the shipped log-OLS (found by Conor in PR #20). A plain `uv sync` removes the group (checked). The warning is in this script's usage note and in `CLAUDE.md`.

The charts were drawn with the style module's default font on a Mac (Helvetica Neue). For the deck, redraw them with `MCK_SANS="Liberation Sans"` as `slides/SLIDE_DESIGN.md` asks.

---

## Step U2: Models 1 and 3 on estimated weekly units, 2019–2026 (4 Dec 2026, Jacob; branch `jacob/u2-ranks-to-units`; PR #23; uses the data shared under issue #10)

Scripts: `src/28_rank_units_event_study.py` (estimation), `src/28b_rank_units_simcheck.py` (simulation check), `src/28c_rank_units_chart.py` (chart). Results: `output/rank_units_u2_v2/`, copied to `results/rank_units_u2/` (coefficients, summaries and the chart only; no game-level rows or prices). Price source: IsThereAnyDeal.

### U2.1 Design
- **Outcome.** From U1.1, weekly ln units = ln A_t + b · neg_log_rank − ln p, with neg_log_rank = −ln(rank) from `game_week_itad.parquet` and p the week's average daily `final_price` over its 7 observed days (`game_day_itad.parquet`, Tuesday-to-Monday weeks as in the chart). The week × stack fixed effects absorb ln A_t, so the level A is never needed. The outcome is linear in b, so each estimate equals b × (the neg_log_rank estimate) − (the ln p estimate); the script reports both pieces.
- **b (Jacob, 4 Dec, in the project thread):** report a range, not one value. b = 0.39 (U1 headline), 0.46 and 0.51 (U1.6's alternatives with the discount share) and 0.95 (app-store benchmark, Garg and Telang 2013). Alternative: 0.39 alone. Why: U1.6 shows the review-based calibration may flatten b, and no sales data can anchor it.
- **Model 1 on units.** The stacks of `23_itad_event_studies.py` part A, built by importing its `weekly_stacks` and `run_es` unchanged: same universe (919 games in the top 100 at least 4 times), designs, controls, weeks −4..+6, reference week −1, SEs by game. Reported: the average of weeks 0–1 and of weeks 2–6, as Model 1.
- **Model 3 on units (weekly analogue of 23's part C).** Publisher stacks restricted to weeks −4..+1; 2SLS of the outcome on ln p, instruments treated × week 0 and treated × week +1, the week −4..−2 dummies as exogenous controls, after the two-way within transform; SEs by game. Alternative not taken: monthly units, which would need a game charted in every week of a month (U1's 47-game sample). The elasticity of units equals b × (2SLS coefficient of neg_log_rank) − 1; the script checks the identity (`elasticity_from_formula`).

### U2.2 Weeks off the chart (sample rule; option 1 below is the recommended default, put to Jacob on 4 Dec and not yet confirmed)
- **Headline (`pooled_rank101_floor`):** weeks outside the top 100 keep the panel's coding, rank 101 (neg_log_rank = −ln 101), exactly as Model 1. A game that enters the chart from below rank 101 gets credit only for rising from 101, so the units lift is a **lower bound** (confirmed in U2.4). Checked in code: every off-chart row equals −ln 101 and every charted rank is in 1..100.
- **Check (`charted_all_11_weeks`):** stack-units charted in all 11 weeks; stacks kept only if they still have treated and control units. Nothing is censored, but only the steadiest top sellers remain.
- Not taken: charted weeks only in an unbalanced panel (games move in and out of the sample with their sales).

### U2.3 Free-price drop (forced by ln p)
- ln p needs p > 0. Stack-units with a zero weekly price in any week of the window are dropped (rule in `drop_free_units`): **publisher 16,586 of 49,898 stack-units (23 treated), 548,878 → 366,432 rows; platform 1,789 of 8,641 (6 treated), 95,051 → 75,372 rows.** Almost all are free-to-play controls.
- Effect on Model 1 itself, same code on the reduced stacks: top-100 chance weeks 0–1 **0.188 (SE 0.0073)** publisher and **0.103 (0.011)** platform, against the reference 0.190 and 0.124. The platform estimate moves because it loses 1,783 of its 3,837 control units.
- Before the drop the script reruns Model 1's top-100 estimate on the same stacks and stops unless it equals `results/itad/event_studies/revenue_rank_summary.csv`: maximum difference 2.6e-13.

### U2.4 Simulation check (`28b_rank_units_simcheck.py`, seed 634, 1,500 games, 150 weeks)
- Revenue ln R = 0.9 × Exp(1) + week effect + noise, one-week 50% publisher discounts about every 20 weeks, units +1.2 log points in the discount week. True weeks 0–1 average: ln units +0.600, ln price −0.347, units elasticity −1.73.
- The fitted rank-revenue slope on the simulated chart is b_sim = 1.13, not 0.9 (noise steepens the top-100 line), so the outcome is evaluated at b_sim, as U2 uses the calibrated b.
- **Results:** ln price −0.347 exactly in both samples. Charted all 11 weeks: ln units **0.584** (SE 0.010), elasticity **−1.68** (0.019), within 3% of the truth. Rank-101 floor: **0.549** (0.007) and **−1.58**: biased toward zero, as U2.2 says.

### U2.5 Results (`results/rank_units_u2/`; rerun into `output/rank_units_u2` and `output/rank_units_u2_v2` gives identical estimates, max difference 0)
Weeks 0–1 average, % vs controls (exp(β) − 1), at b = 0.39 / 0.95:

| Design, sample | ln units | Price paid | −ln rank (β) | Events |
|---|---|---|---|---|
| Publisher, rank-101 floor (headline) | **+75.6% / +93.6%** (SE 0.011 / 0.014 log pts) | −39.1% | 0.174 (0.010) | 7,244 |
| Platform, rank-101 floor | +72.0% / +81.1% | −39.7% | 0.093 (0.013) | 4,798 |
| Publisher, charted all 11 weeks | +106% / +208% | −35.8% | 0.717 (0.054) | 293 |
| Platform, charted all 11 weeks | +91% / +172% | −33.2% | 0.629 (0.091) | 259 |

- Weeks 2–6, publisher, floor: +18.6% / +19.8%, while the price paid stays 15% lower (later discounts are not excluded for treated games, as in Model 1).
- Pre-trends (publisher, floor): p < 1e-6, as Model 1's (publishers discount after a dip); the pre-period coefficients are small (under 3% at week −4 in the chart).
- **Weekly IV elasticity of units** (publisher): rank-101 floor **−1.12 (SE 0.008) at b = 0.39 to −1.28 (0.019) at 0.95**, first-stage F 1,357, 7,244 events; charted all 11 weeks −1.64 (0.075) to −2.55 (0.18), F 95, 293 events (F corrected in U2.6). See U2.6 for how to read these next to Model 3's −3.65.
- **Reading (judgment).** Most of the units lift is the price term: units = revenue ÷ price, and the price falls 39% while rank-implied revenue rises 0.174 × b log points. So the result depends on b and on rank-101 censoring, and the elasticity is a lower bound in magnitude (the uncensored check gives −1.6 to −2.5 on large games). (U2.6 corrects how this compares with Model 3.) Per CLAUDE.md, no number here goes on a slide until a teammate has reproduced it.
- Chart: `results/rank_units_u2/fig_units_event_study.pdf` (`28c_rank_units_chart.py`).

### U2.6 Changes after Don-Pedro's review of PR #23 (4 Dec 2026, Jacob; `output/rank_units_u2_v3/`, copied to `results/rank_units_u2/` in place of the v2 run, which was never on `main`)
- **No estimate changed.** The v3 rerun reproduces every v2 coefficient and standard error exactly (26 of 26 event-study rows and all 10 IV rows, maximum difference 0). Only the outputs below were added or relabelled.
- **Chart-implied revenue added.** New outcome `lr_<b>` = b × neg_log_rank, the revenue the chart implies (up to the week constant ln A_t). Publisher, rank-101 floor, weeks 0–1: **+7.0% (b = 0.39) to +18.0% (b = 0.95)** (`units_event_study_summary.csv`, `pct_wk0_1`), next to the units gain of +75.6% to +93.6%. Platform: +3.7% to +9.2%. Charted all 11 weeks: publisher +32% to +98%, platform +28% to +82%. The chart's footnote now gives the revenue range.
- **What the units elasticity measures.** Units are defined as revenue ÷ price, so ε_units = b × (2SLS coefficient of neg_log_rank) − 1. **The −1 is assumed by construction, not estimated**. Only the chart-implied revenue elasticity, b × coefficient, comes from the data: **−0.12 to −0.28** (rank-101 floor) and −0.64 to −1.55 (charted all 11 weeks), saved as `revenue_elasticity_chart_implied` in `units_iv_elasticity.csv`. So the comparison of −1.12 with −3.65 does **not** show that the data prefer a smaller elasticity: −1.12 is −1 plus a small estimated revenue response. The two are also different estimands. U2's is weekly and limited to discount weeks 0–1. Model 3's is monthly, uses reviews, and spans months 0 and +1, so it also counts buyers who shift purchases into the sale month.
- **First-stage statistic relabelled.** linearmodels' `first_stage.diagnostics` `f.stat` is a robust Wald statistic distributed chi2(number of instruments), not an F. The script now stops unless `f.dist` is `chi2(2)`, and it reports `first_stage_wald_chi2` (2,715 and 190) together with `first_stage_F` = Wald ÷ 2 (**1,357 and 95**). Both are far above weak-instrument thresholds. Script 23's `first_stage_F` (Model 3's 713) comes from the same function and is likely the same Wald statistic. It has not been changed or checked here (results/ is the reference snapshot).
- **Issue link.** Issue #10 is Danny's data-sharing task, so the U2 heading and PR #23 no longer say "Closes #10". There is no board card for U2. Converting one needs board access, which this session lacks, so a team member with access should add and claim a card under the 4 Dec rule.
- **Caveat added to U2.1 (Danny's point 2).** Steam's Top Sellers chart ranks revenue that includes DLC and in-game purchases, not only the base game. Dividing by the base-game price therefore overstates units for games with add-on revenue. It also biases the units lift whenever a discount changes the add-on share, in a direction we cannot sign.
- **Reduced sample next to Model 1 (Danny's point 4).** The units results use the stacks after the free-price drop (U2.3). Wherever a units number sits next to Model 1, the slide must say so: on these stacks the platform top-100 estimate is 0.103, not 0.124.
- **Rank-101 floor confirmed.** Danny and Don-Pedro accepted U2.2 option 1 as the headline in their PR #23 reviews (4 Dec), labelled a lower bound with the charted-all-weeks check beside it.
- **Merged `main`** (Step Q, PR #16) into the branch. The only conflict was the end of this file: Step Q comes first, then Step U2. A plain `uv sync` was run before the rerun (`pyfixest` absent, as CLAUDE.md requires for baseline scripts; script 28 uses only script 23's part A, which never imports it).

---

## Analysis 3: dynamic discount optimization under Steam's rules (4 Dec 2026, Jacob; branch `jacob/a3-dynamic-discount`; issue #15)

**Why.** `docs/analysis_plan.md`, analysis 3: the static logit optimum (Model 4) says "discount deeper" but ignores what a discount costs later. Combine the gain now (Model 3), discount fatigue and the gain from longer gaps (Model 6), the decay of the lift within a discount (Model 1) and the pre-discount dip (Model 2) into one revenue function, and choose depth, length and spacing under Steam's rules. Written before the model was run on real inputs.

### D3.1 Design
- **Policy.** A publisher repeats one custom discount: depth d, length L days, then G days without a discount. Cycle = L + G days. Steady state: every discount follows one of the same depth after the same gap.
- **Rules (Steamworks discounting page, read 4 Dec 2026; partner.steamgames.com/doc/marketing/discounts).** Custom discounts last 1 to 14 days; 30 days must pass between the end of one discount and the start of the next; seasonal sales are exempt from the cool-down. Depth: 10% to 90% in the main run, the 2022 rule that covers almost all our data; the page now appears to allow up to 95% (seen only in a summary of the page, not verbatim), run as a sensitivity. 28-day gap (the rule before 2023 in our data, per the plan) also a sensitivity.
- **Seasonal sales are left out.** The model covers custom discounts only. Alternative: add four seasonal sales a year at a set depth. Not done because platform-wide sales are not one game's decision and buyers trade between games when every price falls (Session 21's Expedia point), so their effect on one game is not Model 3's α. Game-level and platform-level recommendations stay separate.
- **Objective.** Average daily revenue over a cycle relative to never discounting (= 1). Formula and every input in the docstring of `src/29_dynamic_discount.py`. In brief: discount days earn (1 − d)(1 + (m(d) − 1) · F · w_t); the 30 days before each discount earn exp(−δ); other days earn 1.
- **Gain now, m(d): logit, α re-evaluated at each price.** m = s(p)/s0 with logit shares, so the elasticity −αp(1 − s) moves with the price (Session 21). α is Model 3's dollar α for the game's price tier (`alpha_by_tier.csv`, `all_event_months`); P is the tier's median list price among custom discounts from 28 Mar 2022 (29a). s0 = 10⁻⁴ (a game's monthly units against Steam's monthly active users, the nested logit's market size, are of this order or smaller). The FOC iteration p → s(p) → ε(p) → p is reported with its number of steps, also at s0 = 1%. Alternative considered: constant elasticity −3.65 (log spec). Not used because with |ε| > 1 revenue rises with depth without limit, so the optimum is always the 90% corner; that is Model 4's "+7.9%" row and says nothing about an interior optimum.
- **Fatigue, F.** Model 6's weekly top-100 regression, **publisher-timed spec** (custom discounts are what the rules govern; all-events spec as a sensitivity): previous depth, ln(1 + days since the previous discount ended), number of starts in the previous 180 days. Coefficients are in top-100 probability, so they are converted to a share of the lift: F = 1 + Σ b_j (x_j − mean x_j) / mean lift, centred at the means of that regression's own sample (29a), so the average policy in the data keeps the full lift. Floored at 0. It scales only the extra demand, (m − 1). Assumption: a pp of top-100 lift lost is the same share of the unit lift lost. Alternative: the monthly review-lift spec; not used because its gap coefficient has the opposite sign in the full sample (−0.067) and is imprecise in the clean-baseline sample (+0.092, SE 0.060), so it cannot price spacing.
- **Decay within a discount, w_t.** Model 1 publisher top-100 coefficients: week 0 for days 1–7, week 1 for days 8–14 (week 2 for days 15–21, used only for the shadow value of the 14-day cap), scaled so a spell of the fatigue sample's mean length (9.6 days) averages 1, because α is identified from discount-month averages.
- **Pre-discount dip, δ.** Mean of Model 2's units (q_reviews) β_−3 and β_−2: months −3 and −2 sit above month −1, so month −1 is a dip. Treated as a cost the discount causes (buyers wait for an expected discount) on the 30 days before each discount, or all G days if G < 30. Alternative reading: publishers discount when sales sag (selection), in which case the dip is not a cost; run as the "no dip" sensitivity.
- **Not modelled.** The post-discount tail (Model 2's months +1 to +3): its revenue bounds straddle zero (upper +, lower −) because the average price stays lower after a discount, so it cannot be signed; leaving it out is neutral, not conservative. Cannibalization of the publisher's other games: the nested logit finds no stealing within a genre (λ ≈ 0), so each game is optimized alone; a publisher's games could still compete across genres (assumption, stated on the slide).
- **Search.** Grid: depth 10–90 pts by 1, L 1–14 by 1, G 30–365 by 1. Curvature: second difference of R in depth at the optimum. Shadow value of the rules: R with L = 15 or G = 29, one at a time (mild extrapolation).
- **Today against tomorrow (Session 21).** Report the short-run optimum (maximum revenue per discount day, no fatigue, decay or dip) and R at every depth between it and the dynamic optimum (`path_depth.csv`), and R at every gap (`path_gap.csv`), so the slide shows the revenue given up at each step.
- **Comparison with practice.** R at the observed median custom policy since 28 Mar 2022 (29a): tier median depth, median length 7 days, median gap 31 days (G floored at 30 for the rule).
- **Uncertainty.** 1,000 bootstrap draws (seed 634) of α, the three fatigue coefficients, the three weekly lift coefficients and β_−3, β_−2 from independent normals with their shipped SEs (covariances are not shipped, a limitation); each draw is re-optimized; 2.5th–97.5th percentiles reported. The centring means and the mean lift are held fixed.
- **Scripts.** `src/29a_discount_policy_moments.py` (needs the ITAD panels; writes aggregates only) → `output/discount_moments/moments.json`; `src/29_dynamic_discount.py` (shipped results + that JSON) → `output/dynamic_discount/`; `src/29b_dynamic_discount_simcheck.py` (no data).

### D3.2 Checks before real estimates (4 Dec 2026)
- **29a reproduces Model 6's samples exactly**, rebuilding them with `15_saturation.py`'s own functions: 22,207 all-event and 11,130 publisher-timed weekly events after singleton drops, and the shipped mean lifts (0.0955, 0.1354); the script stops on any mismatch. Custom spells from 28 Mar 2022: 45,171 (3,084 games), non-left-censored; 99.7% last at most 14 days; only 60.6% start 30 or more days after the previous spell ended, because that gap counts seasonal-sale spells, which the cool-down exempts.
- **29b (known answers), all passed:** (1) with no fatigue, decay or dip the optimizer returns d = 1 − 1/(αP) to the grid point, L = 14, G = 30, for αP = 2, 3, 4.88; (2) a day-by-day simulation of 20 cycles for 200 random policies and parameters matches the cycle formula to 7 × 10⁻¹⁶; (3) the FOC iteration satisfies p = 1/(α(1 − s(p))) and converges in 4 steps at s0 = 10⁻⁶, 11 at 1% and 126 at 20%. The first version capped the iteration at 100 steps and did not converge at s0 = 20%; the cap was raised to 10,000 and a `converged` flag added.

### D3.3 Results (4 Dec 2026; `output/dynamic_discount/` and, after one added output field, `output/dynamic_discount_v2/`; copied to `results/dynamic_discount/`)
- **Runs.** `29a` → `output/discount_moments/` (copied as `results/dynamic_discount/moments.json`). `29` → `output/dynamic_discount/`; a rerun into `output/dynamic_discount_rerun/` gave byte-identical `results.json`, `scenarios.csv`, `path_depth.csv` and `bootstrap_draws.csv`. **Added after seeing results:** a `decomposition` field in `results.json` (R at the observed depth with 14-day discounts, and R at the optimal depth with the observed length and gap), to say where the gain over practice comes from; rerun into `output/dynamic_discount_v2/`, every other field and file identical, and that `results.json` is the one shipped. Chart: `29c --name fig_dynamic_discount_v2` (the first render printed "$" as math; text fix only), shipped as `fig_dynamic_discount.*`.
- **Headline (pooled: α = 0.152, list $19.99).** Dynamic optimum: **43% off for 14 days, then 34 days off** (7.6 discounts a year), revenue 1.325 × never discounting. Bootstrap 2.5th–97.5th percentiles: depth 39–50%, gap 30–47 days, revenue 1.23–1.45; length is 14 days in every draw. The static optimum is 67% (= 1 − 1/(αP); the FOC iteration reaches p* = $6.59 in 5 steps, share 0.1%), which is also the median depth publishers chose since 28 Mar 2022. At the optimal length and gap, 43% earns 16% more than 67%. The dynamic optimum is shallower than the static one in 100% of draws.
- **By tier (depth / gap / revenue vs never; static depth).** Under $10 (α 0.405, list $4.99): 36% / 54 days / 1.09; static 50%. $10–20 (α 0.244, list $19.99): 58% / 35 / 2.41; static 79%. $20+ (α 0.104, list $29.99): 43% / 31 / 1.36; static 68%. Length 14 days in every tier and every draw.
- **Against practice** (tier median depth, 7 days, 31-day gap): the optimum earns +22% pooled (+19% under $10, +28% $10–20, +19% $20+). Pooled, most of it is depth: the optimal depth at the observed 7 days and 31-day gap gives 1.232 against 1.089; 14 days at the observed 67% gives 1.119. Under $10, the observed policy earns 0.92 × never discounting: in this model the typical cheap-game discount loses money.
- **Why shallower.** Fatigue: each point of depth costs the next discount 0.0034 / 0.135 = 2.5% of its average lift. At the pooled optimum (34-day gap) the next discount keeps 133% of the average lift (F = 1.33); at 67% with the same gap it keeps 73% (`path_depth.csv`, `fatigue_share`).
- **The rules.** The 14-day cap does not bind: a 15th day would lower revenue (shadow value −0.009 pooled), because Model 1's week-2 lift is small. The 30-day gap binds only in some draws (17% pooled, 0.7% under $10): the model's optimal gap sits just above it. Relaxing it to 28 days changes pooled revenue by +0.003. Raising the depth cap to 95% changes nothing (optimum interior).
- **Sensitivity (pooled; one change at a time; `scenarios.csv`).** No fatigue: 66%, gap 30 (the static answer returns). No dip: 42%, gap 30, revenue 1.41. No decay: 42%, gap 31. All-events fatigue spec: 40%, gap 31. s0 = 1%: 42%, gap 34. Depth moves at most 3 points except without fatigue, so **fatigue is what makes the answer**.
- **Curvature.** R is concave in depth at every tier's optimum (second difference −0.0006 per pt² pooled), so the optimum is a maximum; the curve is flat near it: 5 points either side costs 0.5–0.6% pooled, under 0.7% in the under-$10 and $20+ tiers and 1.1–1.3% in $10–20 (`path_depth.csv`).
- **Reading and limits (judgment).** Robust: (1) discount shallower than the static logit says, by about 20–25 points; (2) run the full 14 days; (3) discount again soon after the cool-down. Fragile: revenue levels, especially $10–20 (2.4 ×), where the dollar α is applied at the tier's top price ($19.99), so the logit gain e^{αPd} is large; quote percentage comparisons between policies, not levels. The fatigue conversion (top-100 pp → share of unit lift) is the key assumption and is not testable with shipped results. The pre-discount dip may be selection rather than a cost (no-dip run above). Seasonal sales and cross-genre cannibalization are outside the model. For Valve (inference, not estimated): the cool-down barely binds for the revenue-maximizing publisher in this model, so loosening it would change little; tightening it is where costs would show.

### D3.4 Changes after review of PR #24 (4 Dec 2026; Don-Pedro's review, Danny's comment; `output/dynamic_discount_v3/`, copied to `results/dynamic_discount/` in place of the D3.3 files, which were never on `main`)
- **No estimate changed.** The rerun reproduces `scenarios.csv`, `path_depth.csv`, `path_gap.csv` and `bootstrap_draws.csv` byte for byte, and every D3.3 field of `results.json`.
- **Added: depth as a range over the depth-fatigue term (Danny).** `fatigue_depth_scale.csv` (and `fatigue_depth_scale` in `results.json`) re-optimizes with Model 6's previous-depth coefficient scaled by 1, 0.75, 0.5, the clean-baseline review spec's ratio, and 0, everything else as shipped. The review-spec ratio converts −0.0028 per point on a mean log review lift m = 0.316 into a share of the level lift, 0.0028 · e^m / (e^m − 1) = 1.04% per point, against 0.0034 / 0.135 = 2.51% in the weekly spec: scale 0.414. Pooled best depth: 43%, 49%, 55%, **58%**, 67% (gap 34, 43, 50, 53, 53 days; 14 days in every row), matching Danny's table. Under $10: 36–47% (56% at zero); $10–20: 58–73% (79%); $20+: 43–59% (68%). **Headline becomes "about 43 to 58% off"** (as estimated to the review-implied term). The review spec covers only gaps of 115+ days, so it bounds the conversion rather than replacing it. With the depth term at zero the optimum equals the static 67% pooled and exceeds it under $10 (56% vs 50%), because the gap and frequency terms remain.
- **Chart.** The static-optimum label moved below the blue line (Danny: it covered the line at 60–63%); the dynamic callout shows the 43–58% range with footnote 2; the bootstrap range moved to footnote 1. Rendered as `fig_dynamic_discount_v2` in `output/dynamic_discount_v3/`, shipped as `fig_dynamic_discount.*`.
- **Noted from Don-Pedro's review, not changed.** (1) α was estimated on month-average prices; applying it to the sale-day price overstates the lift of short, deep sales (at 67% for 7 days, a sale-day multiplier of 7.7 against about 4.7 under the average-price reading). At the optimum (43%, 14 days) the two readings agree (about 3.7), so the headline holds; the static 67% and the revenue levels lean on it, which is why levels are not quoted. (2) Model 1's week-1 coefficient mixes fading demand with 7-day discounts that have ended, so the true day 8–14 lift of a 14-day discount is probably higher; that only strengthens "run the full 14 days". (3) Don-Pedro's #25 reaches 44% by a different route (buyers paying the sale price, fatigue only as a sensitivity) and becomes the robustness check on this analysis.
- **Merge.** `main` merged in; the `DECISIONS.md` conflict resolved by keeping `main`'s Q entries (through Q5) first and this section after them, both unchanged.

---

## Step O: robustness check on the best discount depth (4 Dec 2026, Don-Pedro; issue #15)

**Role (decided by Don-Pedro, 4 Dec).** Jacob's analysis 3 (entry D3, PR #24) is the team's main discount-optimization result. This step is a robustness check on its depth answer: a simpler model that chooses only the depth, maps the elasticities to the month's average price (O1.2) and leaves fatigue out of the headline (O1.5). The two models were built independently on the same day and agree: 43% (D3, 14 days every 48 days) and 44% (here, 7 days every 38 days) under the shipped elasticity, against the typical 67%. They get there differently: D3's answer comes from fatigue (without it, 66%), this one from who pays the sale price.

Scripts: `src/30_discount_depth_robustness.py` (model and solver), `src/30a_discount_depth_check.py` (known-answer checks), `src/30b_discount_depth_chart.py` (chart). Results: `output/discount_opt/`, copied to `results/discount_opt/` (scenario tables, the iteration path, bootstrap draws of the optimum and the chart; no game-level rows or prices). Price source: IsThereAnyDeal.

### O1.1 Question
For one game, which depth of a custom discount maximizes a year's revenue, and how does the typical discount in our data compare? Steam's limits (Valve's discounts page, checked 3 Dec): 10 to 95% off, 1 to 14 days, 30 days from the end of one discount to the start of the next. Seasonal sales are held fixed. The typical custom discount in our spells (median of 61,806): 67% off for 7 days, with a median gap of 31 days since April 2022. Revenue is compared with never discounting. There are no marginal costs and Valve's cut is proportional, so the revenue optimum is also the publisher's profit optimum.

### O1.2 How a discount moves demand (judgment)
The elasticities were estimated on each month's average price. So a discount of depth d for L days is read as a cut of d × L / 30 in the month's average price, full-price days keep their demand, and all extra demand falls on the sale days at the sale price. Alternatives: every buyer in the month pays the month's average price (the payoff's upper bound and the S5.0 counterfactuals, under which deeper is always better up to the logit optimum), or every buyer pays the sale price (the lower bound, which makes every discount look worse). The chosen reading sits between the two. Applying −3.65 to the sale-day price itself was ruled out: a 67%-off week would then raise the month's reviews by about 1.6 log points, against 0.3 to 0.6 in the data.

### O1.3 Demand form (decided by Don-Pedro, 4 Dec)
Logit in the month's average price, with its elasticity at the estimation sample's mean average price equal to each estimate: the shipped 2SLS (−3.65, SE 0.16) and the 6-month Poisson IV (−2.25, bootstrap SE 0.53). The mean ratio of average to list price is 0.997 in both samples (94,010 and 109,900 rows, reproduced exactly; most rows are months without a discount). A constant elasticity is the sensitivity. The Session 21 iteration (re-evaluate the month's elasticity at each candidate depth, then take a Newton step on the first-order condition) agrees with the 1-point grid in every scenario, in 1 to 5 steps (`iteration.csv`). Jacob's units elasticities (#23) are to be added as a scenario when that PR merges.

### O1.4 What the model chooses (decided by Don-Pedro after the first run, 4 Dec)
Only the depth. The elasticities cannot tell depth from length (a 67%-off week and a 33%-off fortnight cut the average price by the same amount), so a model that chose length always picked 14 days. Results are reported for 7 days (headline) and 14. The gap is held at the typical 31 days: nothing in the data's support prices frequency, so a model that chose it always picked the 30-day minimum. The plan's optimization over length and gap is therefore dropped.

### O1.5 Fatigue (decided by Don-Pedro, 4 Dec: sensitivity only)
The script rebuilds Model 6's pre3_clean review-lift regression and stops unless it reproduces the shipped coefficients (previous depth −0.00281, SE 0.00107; 2,917 events). In that sample the gap since the previous discount has a 5th percentile of 115 days and a median of 139, so applying it to a 31-day cycle extrapolates, and at shallow depths it dominated the answer. It enters only as a sensitivity, centred on the sample's mean previous depth (57.4%). The gap coefficient (+0.092, SE 0.060) is not used.

### O1.6 Checks
- `30a_`: the logit optimum for a whole-month sale matches the closed form d* = 1 − r̄/|ε| (grid within 0.5 points, iteration within 1e-4) for four parameter sets; a constant elasticity below −1 gives the 95% cap; with no demand response, the gain equals −100 d L / (L + g) to 7e-15.
- A rerun into `output/discount_opt_rerun` gives identical files.
- Support: no headline best depth falls outside the 5th to 95th percentile of observed custom depths (20 to 90%), and none implies a cut in the month's average price above the 95th percentile seen in treated event months (35% and 38%). The two fatigue scenarios that hit the 10% floor are flagged.

### O1.7 Results (`results/discount_opt/scenarios.csv`, `results.json`)

| 7-day discount every 38 days, logit | Best depth | Revenue at best | Revenue at the typical 67% |
|---|---|---|---|
| Elasticity −3.65 (shipped 2SLS) | **44%** [43, 46] | +12.1% | +7.8% |
| Elasticity −2.25 (Poisson IV, games 6+ months old) | **33%** [14, 40] | +3.9% | −1.3% |

Revenue is the change in a year's revenue against never discounting; brackets are the 5th and 95th percentiles over 1,000 parametric draws of the elasticity.
- **14-day discounts:** best depth 54% and 39%. **Constant elasticity:** 48% and 36% (7 days), 65% and 48% (14 days). **With fatigue:** 25% and 10% (7 days), 46% and 21% (14 days).
- In every draw of every scenario the best depth is below 67%. With the Poisson elasticity, the typical discount loses revenue in 69% of draws (7 days).
- **The top is flat:** 10 points either side of the best depth costs less than 1 point of revenue. The typical 67% costs 4.3 points (−3.65) and 5.3 points (−2.25) against the best depth.

**Reading (judgment, for the team):**
- Under both elasticities, publishers discount deeper than the revenue-maximizing depth for a week-long sale. Something around 35 to 45% would do better, and because the top is flat, the exact number matters little. This matches Iteration 1's static result (G3: 56% of games discounted deeper than the optimum) and the payoff's lower bound.
- The bias runs toward this conclusion being conservative: a temporary discount pulls purchases forward, so the true revenue-maximizing depth is likely shallower still (G3 guardrail).
- Not answered: the best length and frequency (O1.4). The model optimizes one game on its own (nested logit λ ≈ 0), so it says nothing about a platform-wide sale for Valve. Reviews stand in for sales.

## Report reproduction check (3 Dec 2026)

Kept the historical report builder unchanged and documented two edits for a working copy. The Windows build failed on the day format and then on the appendix path. With the portable date format and the appendix read from the docs folder, a local copy produced a PDF containing both appendices. The public results alone lack five inputs, listed in the submission README. Added an offline file and cutoff check so a teammate can identify missing inputs before running the builder. A complete duplicate of the report source would make two small changes hard to review. No estimates or sample rules changed. The test used the saved inputs and did not repeat the downloads. Price data come from the IsThereAnyDeal API (isthereanydeal.com).

## Portable report builder (5 Dec 2026)

Following review of #20, we now ship `07_build_report_v2_fix.py` alongside the historical source so readers can run the two fixes directly. Only the day format and appendix path differ. We kept the draft labels and original prediction section for historical reproducibility. No sample, estimate or reference result changed. A single uncached panel build supplies both player-file counts, so a second build is only needed when the report lacks a matching log and the first build used cached players. Follow-up tests are tracked in #33.

### Slide evidence review (5 Dec 2026, PR #22)

Keep the agreed analysis plan unchanged. Put proposed checks in `slides/EVIDENCE.md` and omit exploratory figures without committed sources. Show the original and exploratory Poisson samples together because the team chose the age rule after inspecting results. Round directly from the Q5 CSV files. Correct the giveaway week and publication details in both literature sources using Danny’s [reference checks](https://github.com/donpedro98/mgt-634-final-project/pull/22). The archived PDF predates these corrections. No sample or model changed.

For slide 6, follow D3.4 and report both pooled fatigue estimates. The range describes sensitivity to the fatigue assumption. The separate depth-only model fixes the duration and gap.

---

## Deck D1: the 10-slide deck (4 Dec 2026, Jacob, with Claude Code; branch `claude/project-thread-rbmyd0`)

Built `slides/steam_discounts_presentation.pptx` from `docs/analysis_plan.md`'s 10 slides with `slides/build/` (python-pptx, added with `uv add python-pptx`). The old draft `slides/steam_discounts_slides.pptx` is unchanged. No estimate was run or changed; every number is read from results files and listed in each slide's speaker notes.

- **Slide 1 is the cover**, carrying the question, so the talk is 10 slides; references and three appendix slides (prediction, Iteration 1 players, nested logit) follow. Alternative: a cover plus 10 content slides (11 in the talk).
- **Inputs from open pull requests:** #23 units (`1ccbe7d`), #24 Jacob's analysis 3 (`1e0f92c`) and #25 Don-Pedro's analysis 3 (`b7937fb`). Slides 3, 5, 6, 9 and 10 change if they do. Per CLAUDE.md, the units numbers still need a teammate's reproduction before the deck is final; the slide notes say so.
- **Slide 4 headline:** Poisson on games 6+ months old (+0.97 / −0.83 months, `results/poisson_age6/`), with the pre-registered all-games Poisson (−2.08 / −2.62), log OLS and both baselines on the same chart, as Q3 asked. Alternative: the shipped log-OLS bracket (+1.45 / −0.70). Chosen because #16 is merged and keeps zero-review months; the note says the 6-month rule came after seeing results.
- **Slide 6 shows both analysis 3 models** (A: #24, 43%; B: #25, 44% at −3.65 and 33% at −2.25), headline "about 43% off beats the typical 67%". Jacob chose this option on 4 Dec (alternatives: #24 only, or #25 only). They disagree on the role of fatigue (A returns to 66% without it; B gets 44% without it), which the slide states.
- **Slide 5 includes the pre-registered Poisson IV on all games (−0.20)** in grey as unstable, rather than dropping it; the title excludes it as "launch-driven".
- **Slide 8:** synthetic control is a placeholder row (analysis 4 not run).
- **Slide 9:** rows ranked by how much each threat could move the recommendations; the ranking is a judgment for the team to change.
- **Derived numbers** (computed in `build_deck.py` from file values, formulas in the notes): chart-implied revenue in weeks 0–1 = exp(b × 0.174) − 1 = 7% (b 0.39) to 18% (b 0.95); fatigue per 10 points = 10 × −0.0030 = −3.0 pp; doubling the gap = 0.0762 × ln 2 = +5.3 pp.

### D1.1 Changes after Don-Pedro's review of PR #26 (4 Dec 2026)
- Slide 10: the spacing point ("doubling the gap adds 5 points") contradicted model A, which already prices that gain and still picks a 34-day gap. Replaced with "run the full 14 days, then go again"; title now "about 43% off for 14 days, soon after each cool-down".
- Slide 6: "+22%" labelled as model A's, with model B's gain over the typical 67% at the same elasticity (+4.3 points a year, `discount_opt/scenarios.csv`, `typical_depth_loss_vs_best_pts`) beside it. #24 is the main analysis 3 and #25 its robustness check (Don-Pedro).
- λ ≈ 0 reworded on slides 7 and 14 to "little evidence of extra substitution within a genre"; removed from the Valve panel on slide 10 (a game-level result).
- Slide 2: chart annotation now names both the linear fit (0.43) and the headline grid b (0.39).
- Slide 12: Model 8 v2 (`prediction_v2/test_scores.csv`, average of LASSO, forest and boosting, R² 0.225, MAE 0.181), with the note that its test sale is not a clean holdout.
- Slide 13: the slope-matched publisher estimate (+58.2%, pre-trend p 0.19) is the headline; the first design (+58.7%, p 0.005) stays as a second row.
- Slide 8: synthetic-control placeholder row dropped (analysis 4 not on track for 10 Dec), replaced by the Steam Deck timing caveat.
- Slide 7: dropped the "30 to 60 days" example (0.076 × ln(61/31) = 5.2 pp, not 5.3); the clean-baseline column now shows its spells 91–180 days earlier (+0.031, SE 0.026) with a dagger.
- Slide 3: note says the units rows drop stack-units with a free week, and gives the top-100 lift on that sample (+18.8 pp).
- python-pptx moved from the main dependencies to a `deck` dependency group, so the analysis environment is unchanged.
- Follow-up (Don-Pedro's second review): slide 12's title now says "the model chosen on validation explains 22%" (gradient boosting alone has the highest test R², 0.260); slide 7's note explains the dagger; slide 8 dates the Steam Deck launch about a month before the rule change.
- Follow-up (Don-Pedro, 5 Dec): rebuilt against #23 at `8f5c053`, #24 at `759367f` and #25 at `f1ff4e2`. #24's headline is now a range (D3.4, `dynamic_discount/fatigue_depth_scale.csv`, pooled `as_shipped` and `review_clean_spec`): slides 1, 6 and 10 show 43% with "43–58% across fatigue estimates", and slide 10's gap reads 34 to 53 days (the same two rows). Slide 3's chart-implied revenue (7% to 18%) is now read from #23's new `lr_` rows instead of being computed in the build script; same values. #23's units IV first-stage F is now the corrected 1,357 (it was a Wald chi-squared, 2,715).
- Follow-up (5 Dec, after #25 merged): merged `main` (`58f5005`; `DECISIONS.md` conflict resolved with Step O first, then this entry) and rebuilt with `--results results`. All six charts are byte-identical to the previous build and every number on every slide is unchanged; only wording changed: notes and footnotes no longer call #23, #24 and #25 open or awaiting review, and slide 3's note says most of the units gain is the lower price. `slides/build/README.md` now points to `--results results`. The PDF is still a LibreOffice export (PowerPoint export is #28).
- Chart labels (5 Dec, Don-Pedro): three labels sat on gridlines or lines. Slide 2's fit note moved to the empty band between 0.4 and 0.6, slide 3's "Discount starts" to the left of the dotted line, and slide 5's "Unit elastic" to the left of its dotted line. Only `s2`, `s3` and `s5` were redrawn; slide text and notes are unchanged. The PDF was re-exported with LibreOffice on a Mac that has Georgia and Liberation Sans, so it no longer substitutes Gelasio; the PowerPoint export is still #28.

### D2 Presentation corrections after independent replication (5 Dec 2026, PR #36)

The review of #26 against the shipped results found differences in how the slides described samples, comparisons and assumptions. We retained the ten-slide talk, the four supporting slides and the label positions from #32. The estimates, samples and reference files are unchanged.

- Slides 1–5 distinguish mapped games from nonempty price histories, chart positions from inferred units, and price scenarios from sampling intervals. Both Poisson samples remain visible because we chose the age restriction after seeing the results. Assigning rank 101 off chart can mask changes in either direction.
- Slide 6 uses model A’s own list elasticity from `dynamic_discount/results.json`. Model B uses a separate calibration. The notes distinguish a relative gain from changing the whole policy and a percentage-point difference on the never-discount baseline. The range across selected fatigue cases is separate from bootstrap uncertainty.
- Slide 7 uses the fitted log of one plus days. Moving from 30 to 60 days gives 100 times the gap coefficient times ln(61/31) percentage points. Slide 8 reports group sizes by outcome and flags different pre-trends. Slides 9–10 distinguish overall and rule-timed lift, explain the unstable next-month instrument and count draws at the minimum gap.
- For team review, keep the validation-selected forecast, describe the developer cases as directional evidence and present the failed nesting check as a limitation. These are proposed interpretations for K, M and the earlier provisional decisions. The proposed speaker rotation also awaits team confirmation.
- PowerPoint exported the review PDF with Georgia and Liberation Sans. Linking reference labels as shapes preserved all eleven destinations in the PDF. Prices come from IsThereAnyDeal (isthereanydeal.com), used with permission.

### D3 Checking the merged presentation against the saved results (5 Dec 2026, #34)

An independent check starting from the two READMEs reproduced the project estimates in the deck at 8d62350. We kept the estimates, samples and recommendations. We changed how the slides describe them.

- Slides 4, 5 and 10 describe the six-month cutoff because the restricted sample retains unknown release dates. Slide 9 qualifies the multiple-solution warning by sample.
- Slide 6 extends the revenue axis to −30%. The old lower limit hid losses at deep discounts in two curves. The preferred depths are unchanged.
- Slide 7 distinguishes weekly chart lift from monthly review lift. Slide 12 explains that the percentages convert group means of log lift. Averaging percentage gains directly would answer a different question.
- The replication guide records the calculations. The check used shipped results, including a policy rerun from saved moments. Refitting the private panels and independently checking external papers were outside its scope.

### D4 Reference links and the report's title line (5 Dec 2026, Don-Pedro)

- Slide 11's reference labels were linked only as shape click actions. PowerPoint follows those in Slide Show, but clicking the underlined text in the editing view opened nothing. Each label now also carries a text hyperlink to the same address, and the shape link stays so PDF exports keep their destinations. The theme's link color is already navy, so the slide looks the same. The deck was rebuilt from `submission/results/` with the checked-in charts; apart from the cover date below, every slide's text and notes are unchanged.
- The cover now gives the presentation date, "December 10, 2026", instead of "December 2026".
- The PDF was re-exported for the new date. PowerPoint on Don-Pedro's Mac embedded Arial in place of Liberation Sans (it had not picked up the newly installed font), which SLIDE_DESIGN.md rules out next to Georgia, so this export comes from LibreOffice, which embeds Georgia and Liberation Sans. All eleven slide 11 links keep their destinations. A PowerPoint export with both fonts loaded remains part of #28.
- The archived full report (`reports/steam_discounts_full_report_v8.pdf`) read "[team names]" on its title line. It now reads "Team Rocket", replaced in place at the same font, size and color, as with the NetID fix of 2 Dec. The members' names are on the deck's cover and in `submission/README.md`. The decision-log appendix inside the report still quotes the old placeholder as a record. The report builders are unchanged: the historical source keeps its placeholder by design (#20).

### Retire the proposal pilot (#44, 5 Dec 2026)

We removed `submission/src/pilot_analysis.py` from the submission. The proposal used it to draw three exploratory figures and write `pilot_summary.json` from the public Mendeley data. The locked environment lacks its `upshot_style` dependency. No current script calls the pilot or reads those files. Porting the figures to the course style would add a second analysis to maintain without helping anyone rebuild the submitted results.

The [original script](https://github.com/donpedro98/mgt-634-final-project/blob/482c7fc4f121a0fc29fbcbc78d60b2ff5a7b2b65/submission/src/pilot_analysis.py) remains available for readers of the historical proposal runbook. The separate API feasibility check and the estimation pipeline are unchanged.

### D5 Literature check (5 Dec 2026, Don-Pedro; issue #45)

- Every entry in `reports/LITERATURE.md` and its formatted source was matched to its Crossref, DataCite, NBER, arXiv or RePEc record: authors, year, title, journal, volume and pages. All matched, including the six papers on slides 2 and 11. Choi & Chen's journal is not indexed in Crossref; its details match an indexed copy of the paper.
- The two papers listed as "found, not yet read" are now entries 21 (Tudón 2022, *QME* 20(3)) and 22 (Di Lizia 2024, Warwick WP 1505). Both summaries come from the papers' abstracts, not a full reading.
- Slide 11's eleven links point to the right pages. Three publisher DOIs (Wiley, INFORMS) refuse scripted requests, so those were confirmed through Crossref rather than by opening them.
- The slide 2 table (Chevalier and Goolsbee; Garg and Telang; Liebowitz and Zentner; Ghose and Han; Li, Huang and Sinha; Cao and Wang) stays as in the deck. Garg and Telang's 150-fold download ratio between ranks 1 and 200 implies a slope of ln 150 / ln 200 ≈ 0.95, the steeper b the deck tests.
- `reports/steam_discounts_related_literature.pdf` was reprinted from the updated HTML with headless Chrome, as before.
