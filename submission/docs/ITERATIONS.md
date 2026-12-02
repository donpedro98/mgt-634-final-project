# Iteration log

One entry per iteration of the research, newest last.
- Each entry says what changed, where the outputs are, and how the results compare with the previous iteration.
- Detailed judgment calls go in `DECISIONS.md`; this file is the summary.
- Entries are appended, never rewritten.

---

## Iteration 1: first full pipeline (18 Nov 2026), FROZEN

**Frozen copy:** `iterations/iter1_2026-11-18/` (read-only, 154 files, `MANIFEST.sha256`). The same files stay in place in the live folder; `iterations/iter1_live_files.sha256` checks that they are unchanged.

**Plan:** `STEAM_PROJECT_RUNBOOK.md`, Phases 1–7. **Report:** `report/final_report_v6.pdf`.

| Analysis | Output | Headline result |
|---|---|---|
| Daily stacked event study, log players | `output/event_study/` | First week: platform sale +22.9%, publisher-timed +58.7%. The response rises with depth. Pre-trends rejected (p = 0.0002 / 0.005) but small. |
| Nested logit with IV, specs (a)–(h), two nest definitions | `output/demand/` | Failed: 2 of 16 IV specs pass the sign rules, both with α n.s.; J rejects everywhere. |
| α from a monthly event study (2SLS ratio) | `output/demand/event_alpha/` | α = 0.137 per $ (SE 0.018), F = 171, pre-trend p = 0.88, J p = 0.0002. Sale-free version: 0.185 (SE 0.098), 13 events. |
| Plain logit, revenue-maximizing discount | `output/optimal_v2/` | Median elasticity −2.05. p\* ≈ 1/α = $7.30 for all games. Optimal discount 51% vs actual 61%; median gain +38% (upper bound). |
| Prediction of the lift | `output/prediction/` | Gradient boosting out-of-sample R² = 0.11. |

**Known weaknesses (assessment of 19 Nov 2026), which Iteration 2 addresses:**
1. There is no sales-based quantity measure. Players are a stock of active owners; reviews are a proxy.
2. The project measures the lift, not the payoff: no test for sales lost to buyers waiting or buying early.
3. A single dollar α forces the same optimal price on every game, so the price-tier finding comes from the model.
4. The headline α rests on Nov 2019 and May 2020 (116 of 151 events).
5. Publisher-timed discounts may coincide with game updates (untested).
6. The event-study reference day (−1) sits on an anticipation dip.

---

## Iteration 2: new data and a payoff test (started 19 Nov 2026), IN PROGRESS

**Plan:** `IMPROVEMENTS_RUNBOOK.md` (steps I1–I12, checkpoints D and E).
**Rules:** adds only. No Iteration 1 file is edited, moved or deleted; extended scripts are `_v2` copies; the report continues at v7.

| Step | Addresses weakness | Output | Status | Result vs Iteration 1 |
|---|---|---|---|---|
| I1 Top-sellers download | 1 | `output/topsellers/` | done 19 Nov | New data: 248 sample games appear in the weekly top 100 (88 weeks); 96 qualify for the I2 universe |
| I2 Revenue-rank event study | 1, 2 | `output/itad/event_studies/` (X6.A) | covered by I10/X6 (2019–2026), 20 Nov | Publisher-timed discount: +19.0 pp chance of a top-100 week in weeks 0–1 (baseline 7.6%), weeks 2–6 +3.6 pp (no pull-forward); platform +12.4 pp |
| I3 News/updates confound | 5 | `output/event_study_news/`, `output/event_study_news_dev/` | done 19 Nov | 6.1% of publisher events have an update within ±7 days (controls 4.0%); dropping them: week 1 +58.7% → +57.3%, day 3 +77.2% → +75.6% |
| I4 Net payoff to month +3 | 2 | `output/itad/event_studies/` (X6.B, G6) | covered by I10/X6 (2019–2026), 20 Nov | Net payoff (months of baseline revenue) +1.45 upper / −0.70 lower vs month −1; +0.76 / −1.12 vs the pre-dip level: the bounds straddle zero |
| I5 α by tier, leave-month-out; optimum within support | 3, 4 | `output/itad/event_studies/` (X6.C) | covered by I10/X6 (2019–2026), 20 Nov | α 0.137 → 0.152 (0.151 on Iteration 1's games and months); by tier 0.405 / 0.244 / 0.105, but elasticity ≈ −3 to −4 in every tier (−3.65 pooled) |
| I6 Rule-timed (42-day) events | 5 | `output/rule_timed/` | done 20 Nov (2019–2026, weekly rank) | Rule-timed publisher discounts: +14.6 pp top-100 weeks 0–1 (no pre-trend) vs +20.0 pp freely timed: the publisher-timed lift is not a demand-timing artefact |
| I7 Reference window, trend matching | 6 | `output/event_study_v2/`, `output/itad/event_studies_refwindow/` | done 20 Nov | Publisher week 1 +58.7% → +58.2% with slope matching, pre-trend p 0.005 → 0.19; ref days −7..−2 changes little; X6.A rank +19.0 → +18.1 pp |
| I8 Discount fatigue | — (new) | `output/saturation/`, `output/saturation_v2/` | done 20 Nov (101,562 events, 2019–2026) | A deeper previous discount lowers the next lift (top-100 −3 pp per 10 pts); a longer gap raises it; frequency in the past 180 days does not matter once the baseline is clean |
| I9 Rival spillovers | — (new) | `output/nested_logit/n3/` | covered by nested-logit N3, 20 Nov | Rivals' price cuts do not move a game's reviews (b2 ≈ 0; λ ≈ 0) |
| I10 IsThereAnyDeal history | 1 (extension) | `output/itad/` | done 20 Nov | 3,673 games, 2019-01..2026-11, prices agree with Mendeley on 98.9% of game-days; X6 (above) and X7 cool-down: 42 → 28 → 30 days, no differential change in discount frequency |
| I11 Live daily panel | 1 (replication) | `steam_data/live/` | skipped (default, 20 Nov; DECISIONS.md NS2) | |
| I12 Literature search | Kevin's request | `LITERATURE.md` | not started | |

**Entries** (append one per completed step: date, what was run, output folder, result, comparison with Iteration 1):

### 19 Nov 2026: I1, weekly top-sellers chart
- **What changed:** new data. Steam's weekly Top Sellers chart (top 100, US) for the 88 weeks 2019-01-01..2020-09-01, downloaded by the new script `10_download_topsellers.py`. Iteration 1 had no sales-based measure, only players and reviews.
- **Output:** `output/topsellers/` (`weekly_ranks.parquet`, `coverage.json`); raw JSON in `steam_data/steam/topsellers/`.
- **Compared with Iteration 1:** no result to revise yet; this is the input to I2. 248 of the 1,507 sample games ever reach the top 100; 96 reach it at least 4 times in 2019-05..2020-07 (the I2 universe). 8.8% of the clean publisher-timed spells start while the game is in the top 100, so the revenue-rank analysis covers the larger games only.

### 19 Nov 2026: I3, game updates as a confound
- **What changed:** new data and a robustness check. Steam news posts for all 1,507 games (`12_download_news.py`, 14,695 posts in the window). `03_event_study_v2.py` (a copy of `03_event_study.py`; defaults reproduce Iteration 1 byte for byte) drops publisher-timed events with an update post within ±7 days of the start.
- **Output:** `output/news/`, `output/event_study_news/` (flag `is_update`), `output/event_study_news_dev/` (developer posts only).
- **Compared with Iteration 1:** the publisher-timed first-week effect goes from +58.7% to +57.3% (CI 53.9–60.8) after dropping the 209 events (6.1%) with a nearby update; the day-3 peak from +77.2% to +75.6%. Weakness 5 (updates as a confound) is addressed: updates do not explain the lift. Details in DECISIONS.md, I3.2–I3.4.


### 20 Nov 2026: I10, IsThereAnyDeal price histories 2019–2026 (X0–X7)
- **What changed:** new data and new designs. Steam price histories from IsThereAnyDeal (isthereanydeal.com) for 3,673 games (1,507 Mendeley + 2,166 that reach the weekly top 100), 2019-01..2026-11 (`18_`–`22_` scripts; 100 requests per 5 minutes; raw data and panels stay out of the submission). Review histograms downloaded for the 2,166 added games (`22a_`). X6 (`23_itad_event_studies.py`) runs the I2, I4 and I5 designs on 2019–2026; X7 (`24_cooldown_change.py`) studies the March 2022 cool-down change. Sample, COVID and platform-window choices: CHECKPOINT F; headline choices: CHECKPOINT G (provisional, `DECISIONS.md`).
- **Output:** `output/itad/` (`id_map_coverage.json`, `validation/`, `event_studies/`, `cooldown/`); panels in `output/itad/panels/` (excluded from submission).
- **Validation:** daily prices agree with the Mendeley panel on 98.9% of game-days; 97.3% of Mendeley spells matched; Iteration 1's 6 sale windows reproduced exactly (34 windows 2019–2026).
- **Compared with Iteration 1:**
  - *Sales:* Iteration 1 measured players (publisher-timed first week +58.7%, platform +22.9%). X6.A uses the weekly top-100 revenue chart: a publisher-timed discount raises the chance of a top-100 week by +19.0 pp in weeks 0–1 (baseline 7.6%), +3.6 pp in weeks 2–6 (no pull-forward); platform +12.4 pp. Weakness 1 addressed.
  - *Payoff:* new (weakness 2). Net payoff to month +3 is +1.45 (upper) / −0.70 (lower) months of baseline revenue; reviews dip before discounts, so measured against the pre-dip level the bounds are +0.76 / −1.12 (G6). The bounds straddle zero. Log-OLS (zero-review units dropped); PPML pending (`pyfixest` not installed).
  - *α:* 0.137 → 0.152 (SE 0.008, 1,105 events, F 713); 0.151 on Iteration 1's games and months (replicated). By tier 0.405 / 0.244 / 0.105, but the elasticity is about −3 to −4 in every tier (−3.65 pooled), so the single-α "$7.30 for every game" optimum (weakness 3) is a by-product of the dollar specification. Weakness 4 addressed: 1,105 events over 94 months instead of 151 events concentrated in two months.
  - *Cool-down (X7):* the minimum gap between publisher discounts fell from 42 to 28 days (Apr 2022), then rose to 30 (≈ Feb–Mar 2023). Constrained games moved to the new limit, but discount frequency rose as much for all games (+17% vs +19%); their per-discount review lift fell about 7%. No clean evidence that the shorter cool-down helped them.

### 20 Nov 2026: CHECKPOINT G follow-ups (NEXT_STEPS S1)
- **What changed:** robustness. `23b_payoff_pretrend.py` re-measures X6.B's net payoff against the pre-dip months (−3, −2) and all pre-months; with month −1 as the baseline it reproduces `payoff_summary.csv` exactly. PPML (G3) pending: `pyfixest` is not installed and the session does not install packages.
- **Output:** `output/itad/event_studies/payoff_pretrend_adjusted.csv`, `figures/fig_payoff_pretrend.png`; `requirements_itad.txt`.
- **Compared with Iteration 1:** Iteration 1 had no payoff measure. Upper bound +1.45 → +0.76 [0.54, 1.01] against the pre-dip level; lower −0.70 → −1.12 [−1.28, −0.97]. Upper stays positive and lower negative in every period and for Mendeley games.

### 20 Nov 2026: nested logit revisited (N1–N4, `NESTED_LOGIT_RUNBOOK.md`)
- **What changed:** new specifications on a 2019–2026 demand panel (3,457 paid games, ITAD prices; genres for the added games from Steam appdetails). N1 = Iteration 1's specification; N2 = new instruments (cool-down × post, genre entry); N3 = nested logit identified from own vs genre rivals' price cuts around 1,077 discount events. Pre-registered in `DECISIONS_NL.md`.
- **Output:** `output/nested_logit/` (`n1/`, `n2/`, `n3/`, `summary_v2/`; `panel/` excluded from submission).
- **Compared with Iteration 1:** Iteration 1's 16 IV specs had no valid nested logit. Now: N1 with month FE passes the formal criteria (α 0.013–0.021 per $, λ 0.24–0.67) but implies inelastic demand and J rejects; N2 0 of 36 valid; **N3: λ ≈ 0 (main −0.03 [−0.10, 0.04])**, so no detectable within-genre business stealing and the plain logit stands. CHECKPOINT H: no nested logit in the headline; N3 as a robustness check and on the Valve slide.

### 20 Nov 2026: I6, I7, I8 on 2019–2026 (NEXT_STEPS S4); I9 covered by N3
- **What changed:** I7 adds a reference window and slope matching to the daily event study (`03_event_study_v2.py`; defaults reproduce Iteration 1 byte for byte) and a reference window to X6.A (`23d_rank_refwindow.py`). I8 (`15_saturation.py`) and I6 (`14_rule_timed_events.py`) run on the ITAD 2019–2026 panels.
- **Output:** `output/event_study_v2/`, `output/itad/event_studies_refwindow/`, `output/saturation/`, `output/saturation_v2/`, `output/rule_timed/`.
- **Compared with Iteration 1:** publisher-timed week 1 +58.7% → +58.2% with controls matched on the pre-period slope, and the pre-trend no longer rejects (p 0.005 → 0.19; weakness 6 addressed for the publisher design; the platform pre-trend still rejects). Rule-timed publisher discounts lift the top-100 chance by +14.6 pp (free: +20.0 pp), so the publisher-timed lift is not a demand-timing artefact (weakness 5's other half). Fatigue: a deeper previous discount lowers the next lift; frequency does not matter once the baseline is clean.

### 20 Nov 2026: report v7/v8 draft (NEXT_STEPS S5)
- **What changed:** `07_build_report_v2.py` (copy of `07_build_report.py`) builds the Iteration 2 report: weekly rank, payoff bounds, price response (elasticity first), cool-down change and fatigue, nested logit, and an Iteration 1 → 2 table, with Iteration 1's analyses kept and labelled. X6.C's depth counterfactuals were found to be overstated and replaced by the corrected N4 numbers (`DECISIONS.md` S5.0).
- **Output:** `report/final_report_v8.pdf` (draft for CHECKPOINT J; v7 = first build with wording errors, kept).
- **Compared with Iteration 1:** report v6 led with players and a static optimum (+38% for the median game, cheap games over-discount); v8 leads with sales rank (+19.0 pp), payoff bounds that straddle zero, and a constant elasticity (−3.65) that removes the over-discounting result.
