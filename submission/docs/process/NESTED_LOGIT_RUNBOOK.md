# Steam discounts project: nested logit, revisited (2019–2026)

**MGT 634 Final Project: "Do Steam Discounts Pay Off?"**
Written 20 Nov 2026. Deadline: all materials before class on **Thu 10 Dec 2026**.

**Why this file exists.**
- Iteration 1's nested logit failed: 16 instrumental-variable specifications, none valid with a significant α (`DECISIONS.md` F2, report v6 Table 2).
- This runbook tries again with what we have now:
  - **ITAD prices for 2019–2026**, so 94 months instead of 16;
  - **3,673 games** instead of 1,507;
  - **the March 2022 cool-down change**;
  - **the contrast between publisher-timed and platform discounts.**
- It is part of Iteration 2 and only **adds** files. Whatever the outcome (success, or a second documented failure), the result goes in the slides.

**Three specifications** (the names used in the chat of 20 Nov):

| Spec | What | Question |
|---|---|---|
| **N1** | Iteration 1's exact nested-logit specification on the 2019–2026 data | Does more data alone fix it? |
| **N2** | New instruments: the 2022 cool-down change for price; entry of new games into the genre for the within-genre share | A standard Berry nested logit with defensible instruments |
| **N3** | Nested logit identified from discount events: own price cuts versus price cuts by genre rivals | α and λ from the cleanest variation we have |

> **Update, 20 Nov 2026 evening (read first).** This runbook is now run as step S3 of **`NEXT_STEPS_RUNBOOK.md`**, by a single session. Where the two differ, `NEXT_STEPS_RUNBOOK.md` wins.
>
> **Gates and sessions:**
> - Rules L2 and L3 (keeping two sessions apart) are retired while only one session runs. L1 (own file names), L6 (pre-registration), L7 and L8 still apply.
> - **Gate A is open:** no downloads are running.
> - **Gate C is open:** `output/itad/event_studies/alpha_by_tier.csv`.
> - **Gate B is open:** review histograms for all 2,166 added games are in `steam_data/steam/review_histograms_2026-11-20/` (3,630 games have histograms; 2 have none). X6 parsed them inside `23_itad_event_studies.py`. If no saved merged monthly file exists, parse that folder with a copied parser and check your monthly counts against X6's for 20 games.
> - **Constrained games:** use X7's `output/itad/cooldown/groups.csv` for "constrained" instead of recomputing (P3).
>
> **Two expectations to add to the pre-registration (L6), from X6 and X7:**
> 1. **The N2 price instrument (constrained × post) is probably weak.** X7 found no differential change in constrained games' discount days (−0.07/month, SE 0.22), starts or depth (−0.7 points, SE 0.8): the shorter cool-down changed *when* they discounted, not how much. Expect a first-stage F below 10.
>    - If so, report the weak first stage as a finding. N2 then rests on the entry instruments for the within-genre share, with price instrumented as in the pre-registered sets only.
>    - Do not add new price instruments without labelling them "added after results".
> 2. **Run log price as a co-primary specification in N2 and N3, not only as robustness.**
>    - X6 found the elasticity stable at about −3 to −4 in every price tier, while the dollar α varies fourfold (0.405 / 0.244 / 0.105). CHECKPOINT G (G2) leads with the elasticity.
>    - With log price in utility and |ε| > 1, revenue keeps rising as price falls, so there is no interior optimum. N4 reports only within-support counterfactuals for the log specification, and no p\*.
>
> **Comparison values for N3 and N4:** X6 dollar α = 0.152 (SE 0.008), elasticity −3.65 (0.16); on Iteration 1's games and months, 0.151.

---

## 0. How to use this file

From a Claude Code session opened in the project folder on the cluster:

> Read `NESTED_LOGIT_RUNBOOK.md` and execute it starting at Step P1. Follow its ground rules (L1–L8) and those of `IMPROVEMENTS_RUNBOOK.md` §0. Stop at CHECKPOINT H.

**Another Claude session is (or may be) running `ITAD_EXPANSION_RUNBOOK.md`, and possibly `IMPROVEMENTS_RUNBOOK.md`.** This runbook is built so that it never writes to, edits, re-runs or slows down their work. Rules L1–L4 below are strict.

---

## 1. Ground rules

All rules of `IMPROVEMENTS_RUNBOOK.md` §0 apply:
- never delete, move or edit an Iteration 1 file;
- copy a script instead of editing it;
- the integrity check must pass (only `DECISIONS.md` may differ);
- every number comes from `output/`;
- counterfactuals stay within the range of the data.

Additional rules:

**L1. Own namespace only.** This runbook creates files **only** at these paths:

| What | Where |
|---|---|
| Scripts | `nl_*.py` in the project folder, and `nl_*.sbatch` if needed |
| Outputs | `output/nested_logit/` |
| Raw downloads | `/gpfs/scratch60/$USER/steam_data/steam/appdetails_nl_2026-11-20/` |
| Log | `DECISIONS_NL.md` |

- Before creating any file, check that it does not already exist. If it does and this runbook did not create it, stop and report.
- Do not edit this runbook.

**L2. Read-only on everything else.** Do **not** edit, overwrite or append to:
- `DECISIONS.md`, `ITERATIONS.md`, `DECISIONS_ITAD.md`, `ITAD_HANDOFF.md` or any runbook;
- any script not named `nl_*`;
- anything in `output/` outside `output/nested_logit/`;
- anything in `iterations/`.

Do **not run** the other sessions' scripts (01–07, 10–24, 22a, `*_v2.py`, `itad_common.py`): running them can rewrite their outputs. To reuse their code, **copy the relevant function** into an `nl_` script and record the source file and line numbers in `DECISIONS_NL.md`.

**L3. No overlapping downloads.**
- Step P2 is the only step that touches the internet (Steam's free `appdetails` endpoint). Run it **only while no other session's download job is in the queue**.
- Check with `squeue -u $USER -o "%.10i %.20j %.8T"`. Downloads so far have been named `ts_ext`, `itad_hist` and `hist_ts`.
- For a job name you don't recognise, `sacct -j <id> -o SubmitLine%300` shows its script. Treat any script with "download", "history" or "topsellers" in its name as a downloader.
- **No ITAD API calls at all** in this runbook: it only reads ITAD-derived panels that already exist.

**L4. Light on the queue.**
- At most **one** batch job from this session at a time, named `nl_*`, on partition `mbacourse`.
- No bootstrap or loop that runs longer than 30 minutes without first being timed on a 10% sample.
- If several `PENDING` jobs from the other session are waiting, prefer short interactive runs or wait; do not flood the queue.

**L5. Gates, not polling.**
- Some steps need outputs the other session has not produced yet (Gates A–C below).
- If a gate is closed:
  - do every step that does not need it;
  - log which gate is closed in `DECISIONS_NL.md`;
  - **stop and report**.
- Do not sleep-poll for more than 15 minutes.

**L6. Pre-register before estimating.**
- Before the first estimate in N1, N2 or N3, write the full list of specifications and the validity criteria (§2) into `DECISIONS_NL.md`.
- Any specification added after seeing results is labelled **"added after results"** in every table.
- Report every specification run, not only the ones that pass.

**L7. ITAD commitments** (`docs/itad_approval_2026-11-20.md`, rule E3 of the ITAD runbook):
- `output/nested_logit/panel/` contains ITAD-derived prices. It is **excluded from the submission zip**.
- Aggregated results and figures may be submitted.
- Credit "IsThereAnyDeal (isthereanydeal.com)" as the price source wherever ITAD data are used.

**L8. Packages.**
- Use what is installed: `linearmodels` 7.1 (IV2SLS, IVGMM; used by Iteration 1's `04_demand.py`), `statsmodels`, `numpy`, `pandas`.
- `pyfixest` is **not** installed. Its installation was blocked by the session's permission system on 20 Nov (`DECISIONS_ITAD.md` X6.1). Do not try to install packages.
- Two-way fixed effects: demean all variables (outcome, exogenous and endogenous regressors, instruments) by alternating projections on game and month to a tolerance of 1e-10, then run IV2SLS/IVGMM without a constant.
  - Correct the degrees of freedom and log how.
  - Reuse the approach of `04_demand.py` spec (e) where it applies.

**Environment:**
```bash
module load python/3.11.11-wepq && source ~/venvs/steam/bin/activate
```
Batch jobs use `sbatch --job-name=nl_<x> run_py.sbatch nl_<script>.py <args>`. Running the shared `run_py.sbatch` wrapper is allowed; do not edit it.

---

## 2. Model, notation and validity criteria

**Demand** (Berry 1994; the Class 20 nested-logit specification, as in Iteration 1):
```
ln s(j,t) − ln s(0,t) = x(j,t)·β − α·p(j,t) + λ·ln s(j|g,t) + μ_j + τ_t + ξ(j,t)
```

| Symbol | Meaning |
|---|---|
| s(j,t) | game j's monthly reviews ÷ market size M_t |
| s(j\|g,t) | game j's share of its genre nest g's reviews in month t (sample games with an observed price) |
| p | average transaction price in the month |
| μ_j | game fixed effect |
| τ_t | month fixed effect |
| λ ∈ [0, 1) | nesting parameter. λ = 0 is the plain logit; λ near 1 means buyers substitute almost only within the genre. |

**Market size barely matters.** With month fixed effects, ln s(0,t) and ln M_t are absorbed, so the estimates do not depend on M_t (Iteration 1 spec (f) showed this). M_t only enters elasticities through s(j), which is tiny.
- For specifications without month FE (N1 replication only), use Valve's published monthly active users: Iteration 1's values for 2019–20; for later years, look in Valve's "Steam Year in Review" posts and cite them.
- If a year cannot be found, carry the last value forward and flag it.

**Validity criteria** (write these into `DECISIONS_NL.md` before estimating, per L6):

| Criterion | Rule |
|---|---|
| Sign | α > 0, with the 95% CI excluding 0 |
| Nesting | 0 ≤ λ < 1 (95% CI reported) |
| Instrument strength | conditional first-stage F (Sanderson–Windmeijer) ≥ 10 for **each** endogenous variable, or the linearmodels partial F if SW is unavailable (say which) |
| Over-identification | Hansen J reported. A rejection is discussed, not disqualifying: Iteration 1 attributed it to dynamic demand. |
| "Valid" | sign + nesting + strength all pass |

**Clustered SEs by game throughout.** Seed 634 for every bootstrap.

---

## 3. Steps

| Step | What | Script → output | Needs |
|---|---|---|---|
| P1 | Preflight; reproduce Iteration 1's demand results | `nl_00_preflight.py`, `nl_01_demand_iter1spec.py` → `output/nested_logit/_repro_check/` | nothing |
| P2 | Genres and release dates for the 2,166 games added from the top-seller chart | `nl_02_download_appdetails.py` → scratch + `output/nested_logit/games_nests.parquet` | **Gate A** |
| P3 | Build the 2019–2026 demand panel | `nl_03_build_demand_panel.py` → `output/nested_logit/panel/` | P2; **Gate B** for the wider sample |
| N1 | Iteration 1 specification on the new panel | `nl_01_demand_iter1spec.py --panel ...` → `output/nested_logit/n1/` | P3 |
| N2 | New instruments | `nl_04_demand_new_iv.py` → `output/nested_logit/n2/` | P3 |
| N3 | Nested logit from discount events | `nl_05_event_nested_logit.py` → `output/nested_logit/n3/` | P3 |
| N4 | Implications: elasticities, optimum, diversion, comparison | `nl_06_implications.py` → `output/nested_logit/summary/` | N1–N3; **Gate C** for one column |
| **CHECKPOINT H** | Report; the team decides | | |
| N5 | Merge logs (later) | — | the other sessions finished |

**Gates** (check them in P1; re-check before the step that needs them):
- **Gate A (downloads):** no other session's download job is in `squeue` (L3).
- **Gate B (reviews for the added games):** the review histograms in `steam_data/steam/review_histograms_2026-11-20/` are complete, and the ITAD session has merged them into monthly reviews. `DECISIONS_ITAD.md` (X6.0 and later) says where; that session is about to run X6 (job `itad_es`).
  - Use **its** merged monthly file if one exists; otherwise parse the histograms yourself with a copied parser (L2).
  - If the download is still running, build the panel for the **1,507 Mendeley games only**, run N1–N3 on them, and stop with Gate B pending.
- **Gate C (comparison only):** X6's α by tier exists in `output/itad/event_studies/`. If it does not, leave the "X6 α" column of the comparison table empty.

---

## 4. Step P1: preflight and reproduction

1. **Integrity check:** `sha256sum -c iterations/iter1_live_files.sha256 --quiet` (only `DECISIONS.md` may fail).
2. **Collision check:**
   - `ls nl_* output/nested_logit DECISIONS_NL.md` should show nothing on the first run. If those files exist from an earlier session of *this* runbook, resume from `DECISIONS_NL.md`.
   - Record `squeue -u $USER` and the status of Gates A–C.
3. **Read before writing code:**
   - `DECISIONS.md`: D5, D6, A1–A4, E- and F-sections on demand, and B2;
   - `04_demand.py` and `02_build_panels.py`: how nests, rival variables and instruments were built;
   - `DECISIONS_ITAD.md`: panel conventions, sample choice at CHECKPOINT F, X6/X7 design choices.
4. **Reproduction (rule 7 of the Improvements runbook):**
   - Copy `04_demand.py` to `nl_01_demand_iter1spec.py` without changes. Then add options (`--panel`, `--sample`, `--period`, `--nest`) whose defaults reproduce Iteration 1.
   - Run it with defaults on `output/panels_v2` into `output/nested_logit/_repro_check/`.
   - Confirm that α, λ, F and J match `output/demand/results_table.csv` for all 16 specifications to 1e-6.
   - Log the check. **Do not proceed if it fails.**
5. Create `DECISIONS_NL.md` with:
   - a header saying it is this runbook's log, to be merged at N5;
   - the preflight record;
   - the pre-registration of §2 and of the specifications listed in N1–N3.

---

## 5. Step P2: genres and release dates for the added games (Gate A)

**Why:**
- The nest (genre) and release date are known for the 1,507 Mendeley games (`output/panels_v2/games.parquet`), but not for the 2,166 top-seller-only games.
- The ITAD session chose not to download release dates (`DECISIONS_ITAD.md` X6.0), so this does not duplicate its work. Re-check that before starting: if it has since downloaded appdetails, reuse those files instead.

**Script `nl_02_download_appdetails.py`:**
- **Endpoint:** `https://store.steampowered.com/api/appdetails?appids=<id>&cc=us&l=english`.
  - Test one appid first.
  - `filters=basic,genres,release_date` may be used if the test shows it returns those fields.
- **Rate:**
  - at most **1 request every 1.5 seconds** (the store API tolerates about 200 requests per 5 minutes);
  - single-threaded;
  - on HTTP 429, wait 5 minutes;
  - stop after 5 errors in a row.
  - About 55 minutes for 2,166 games.
- **Raw output:** one JSON per game in `steam_data/steam/appdetails_nl_2026-11-20/<appid>.json`. Resumable: skip files already there.
- **Panel output:** `output/nested_logit/games_nests.parquet`. Columns: `appid, name, type, is_free, genres, nest_genre, release_date, source` (`mendeley` = from `games.parquet`, `appdetails_nl` = new).
- **Nest rule:** copy Iteration 1's `nest_genre` function from `02_build_panels.py`: the first listed Steam genre, mapped to its 8 nests (Action, Adventure, Indie, Simulation, Casual, RPG, Strategy, Other).
  - **Check:** applied to the Mendeley games' stored `genres`, it must reproduce their `nest_genre` exactly. Log the agreement.
- **Tag nests:** Iteration 1's `nest_tag` came from user tags, which `appdetails` does not return. So **tag nests exist for Mendeley games only**. The wider sample uses genre nests.
- **Exclusions** (log counts):
  - `type` ≠ `game` (hardware, soundtracks, DLC);
  - free-to-play games (no price to estimate α from);
  - appids whose `success` is false.

---

## 6. Step P3: the 2019–2026 demand panel

**Script `nl_03_build_demand_panel.py`** writes `output/nested_logit/panel/demand_month.parquet`. This folder holds ITAD-derived prices and is excluded from submission (L7).

**Inputs** (all read-only):
- `output/itad/panels/game_month_itad.parquet` (price, depth, reviews and characteristics; 2019-01..2026-10);
- `spells_itad.parquet` and `sale_windows_itad.csv`;
- `games_nests.parquet` from P2;
- `output/panels_v2/games.parquet`;
- for the added games' reviews, Gate B.

**Samples** (flag columns, not separate files):
- `in_mendeley`;
- `in_wide` = all paid games with a nest (the team's CHECKPOINT F choice: all collected data);
- months with at least 15 observed price days and price > 0.

**Columns:**

| Group | Columns |
|---|---|
| Outcome | `q_reviews`; `ln_s_s0 = ln(q/M_t) − ln(s0_t)` (for N1 only; with month FE, `ln q` is equivalent) |
| Within share | `s_jg` = q_j ÷ the sum of q over games in the same nest and month, in the **same sample** (computed separately for `mendeley` and `wide`); `ln_s_jg` |
| Price | `price_avg`, `list_price`, `max_depth`, `share_days_disc` |
| Controls | `log_age`, `cum_score_prev`, `december`, `sale_share` (as in Iteration 1) |
| Iteration 1 instruments | `z_sale_x_logage0`, `z_sale_x_typdepth`, `z_sale_x_noprev`; the five rival characteristics by nest (copy the definitions from `02_build_panels.py`) |
| New instruments, for price | `z_constrained_post` = constrained_j × 1[month ≥ 2022-04]. "Constrained" uses the X7 definition: ≥ 2 restarts after a 41–43-day gap in the 12 months before 28 Mar 2022 (`DECISIONS_ITAD.md` X7.0). Reuse X7's group file if it exists, otherwise recompute with the identical rule and log it. |
| New instruments, for the within share | `z_entry_t` and `z_entry_6m`: number of sample games in the nest whose release date falls in month t, and in the 6 months before t. `z_rivals_constrained_post`: the share of the nest's rival games that are constrained, × post. |
| Event flags for N3 | `custom_start` (a clean custom spell starts in the month), `platform_overlap`, `genre_fest_flag` (see N3) |

**Zeros:**
- `ln q` is undefined at zero reviews. As in Iteration 1, drop zero months and report the share dropped by sample and year.
- PPML is not available (L8), so there is no zero-keeping alternative. State that as a limitation.

**Entry caveat:** entry counts only include games in our sample, which are the larger releases. Steam-wide release counts by genre would need the full catalogue (about 100k requests), which is outside scope. Log this.

**Checks:**
- row counts by sample and year;
- no duplicate (appid, month) rows;
- s(j|g) sums to 1 within each nest-month-sample;
- the Mendeley 2019-05..2020-07 slice is close to `panels_v2/game_month.parquet`. ITAD prices agree with Mendeley 98.9% of the time, so small differences are expected. Report the correlations.

---

## 7. Spec N1: Iteration 1's specification on 2019–2026

Run `nl_01_demand_iter1spec.py` **unchanged in substance**, with the same 8 specifications (a)–(h) × 2 nest definitions, on these samples:

| Run | Sample | Period | Purpose |
|---|---|---|---|
| N1.0 | Mendeley | 2019-05..2020-07 | Should be close to Iteration 1: a check of the new panel, not a new result |
| N1.1 | Mendeley | 2019-01..2026-10 | More months, same games |
| N1.2 | Wide (genre nest only) | 2019-01..2026-10 | More months and games |

Output: `output/nested_logit/n1/results_table.csv`, in the same format as `output/demand/results_table.csv`, plus a `run` column.

**Expectation (written before running):** the Iteration 1 instruments failed for structural reasons (saturation breaks the "typical depth" instrument; the sale calendar picks up holiday demand), so more data is not expected to fix them. N1 shows that honestly.

---

## 8. Spec N2: new instruments

**Script `nl_04_demand_new_iv.py`.** Two endogenous variables (`price_avg`, `ln_s_jg`). Game and month FE always. Estimated with IV2SLS and 2-step IVGMM (for J). SEs clustered by game.

**Instrument sets** (pre-register all of them):

| Set | For price | For ln s(j\|g) |
|---|---|---|
| B1 | `z_constrained_post` | `z_entry_t`, `z_entry_6m` |
| B2 | `z_constrained_post` | `z_entry_t`, `z_entry_6m`, `z_rivals_constrained_post` |
| B3 | B2 plus the Iteration 1 rival characteristics | (as B2) |

**Samples and periods:**
- **Main:** wide sample, genre nest, 2019-01..2026-10.
- **Cool-down window:** 2021-03..2023-03, skipping March 2022 (as in X7). This is where `z_constrained_post` has its bite.
- **Mendeley only**, under both nest definitions.
- **Robustness:**
  - nest × year FE, against genre booms that attract entry;
  - dropping 2020-03..2020-12 (COVID);
  - dollar price versus log price.

**Report for every run:** α, λ, their SEs and 95% CIs; the conditional F for each endogenous variable; Hansen J; N; the validity flag. Also the reduced forms, so a failure can be diagnosed as Iteration 1's was.

**Threats to state:**
- Constrained games are selected on behaviour (show their pre-trends, as X7 does).
- Genre entry may respond to genre demand booms (hence the nest × year FE robustness).
- Other 2022 changes: the Steam Deck (Feb 2022) and the new discount reference-price rules.

---

## 9. Spec N3: nested logit identified from discount events

**Idea.** In the nested logit, a game's demand responds to its own price cut and to price cuts by rivals **in the same genre**. With small shares, the change in log demand is:
```
Δ ln q_j ≈ b1 · (−Δp_j) + b2 · (−R_j) + (month-level terms)

  b1 = α / (1 − λ)
  b2 = −λ · α / (1 − λ)
  R_j = Σ_{k in g, k ≠ j} s(k|g, pre) · Δp_k
```
- R_j is the within-genre-share-weighted price change of j's genre rivals.
- Therefore **λ = −b2 / b1** and **α = b1 + b2**.
- When the whole genre cuts by the same amount (a platform sale), Δ ln q_j ≈ −α·Δp_j. When only j cuts, Δ ln q_j ≈ −α·Δp_j / (1 − λ). The ratio is 1 − λ.
- Verify this algebra numerically in the script: simulate a nested logit, apply price changes, and recover λ and α from the regression.

**Design** (stacked by month, following X6's monthly α design; copy its stacking code if useful, per L2):
- **Stacks:** one per month m, 2019-04..2026-10.
  - **Treated:** a clean custom spell starts in m (no discount day in m−3..m−1).
  - **Controls:** no discount day in m−3..m. Controls have Δp ≈ 0 but R_j varies, so they identify b2 directly. This is the rival-spillover question of I9.
- **Changes:** Δ = month m minus the mean of m−3..m−1, for ln q and p. The rival weights s(k|g, pre) come from m−3..m−1 and cover **all** sample games in the nest with observed prices, not only stack members.
- **Units:** q > 0 in all four months (Iteration 1 rule A4; no PPML, L8).
- **Regression:** Δ ln q_j on (−Δp_j) and (−R_j) with stack (month) FE, nest FE and a `platform_overlap` indicator. SEs clustered by game.
- **Uncertainty:** α and λ with a 500-draw bootstrap clustered by game. Time it on 10% first (L4).

**Pre-registered variants:**
1. **Main:** all months; wide sample; genre nest.
2. **Custom-only months:** drop stacks whose month overlaps a platform window. The remaining variation in R_j comes from rivals' own custom discounts, not Steam-wide traffic.
3. **Genre fests:** Steam runs genre-themed fests in which a whole genre discounts and gets front-page traffic at once. That correlates rival price cuts with a genre demand shock, which biases b2 upward and λ toward 0 or below.
   - Flag nest-months where the nest's share of games discounted is ≥ max(0.30, 2.5 × the nest's median) outside platform windows (`genre_fest_flag`).
   - Re-run without them.
   - Re-run with nest × year FE.
4. **Rule-timed rival cuts (IV):** instrument R_j with the within-share-weighted share of j's genre rivals that reach their cool-down limit in m. The limit is 42 days before 28 Mar 2022, 28 days after it, and 30 days from about Feb–Mar 2023 (X7 test run). Their timing is set by the rule, not by demand.
5. **By period:** before and after 28 Mar 2022.
6. **Mendeley only**, both nest definitions.
7. **Log-price version:** Δ ln p in place of Δp. This gives elasticity-type parameters; the λ formula is the same.

**Sanity checks:**
- The N3 α should be comparable to the event-study α: Iteration 1's 0.137, and X6's if Gate C is open.
- A negative b2 (rival cuts hurt j) is what a valid nested logit requires.

---

## 10. Step N4: what the estimates imply

**Script `nl_06_implications.py`,** for every **valid** specification from N1–N3 (and the plain logit, λ = 0, for comparison):

1. **Own-price elasticity** for each game-month:
   ```
   ε_j = −α · p_j · [1 − λ·s(j|g) − (1 − λ)·s(j)] / (1 − λ)
   ```
   Show the distribution by nest and price tier.
2. **Revenue-maximising price** (zero marginal cost):
   ```
   p*_j = (1 − λ) / (α · [1 − λ·s(j|g) − (1 − λ)·s(j)])
   ```
   - Report its distribution, and the share of games whose p\* differs from (1 − λ)/α by more than 5%.
   - **Expected:** few, because shares are tiny. The nested logit does not by itself remove the "same optimal price for every game" problem; tier-specific α (I5/X6) does.
   - Label p\* outside the observed support as extrapolation (rule 8).
3. **Diversion to genre rivals:** of the buyers a game gains from a small price cut, the share taken from same-genre games (rather than from other genres or from not buying).
   - Compute it **numerically**: change p_j by $0.01 and recompute all shares with the nested-logit share function, holding δ fixed (recovered from observed shares).
   - **Expected:** close to λ for most games.
   - This is the main new insight for the slides: how much of a discount's lift is **business stealing** within the genre.
4. **Within-support counterfactuals,** using the same depth moves as I5/X6: −20, −10, +10 and +20 points:
   - **(a) one game moves alone:** its revenue change;
   - **(b) the whole nest moves together** (as in a platform sale): each game's revenue change and the **nest's total**.

   The gap between (a) and (b), and between game and nest totals, is Valve's perspective: own-game gains that come from rivals do not raise Steam's revenue.
5. **Comparison table** `output/nested_logit/summary/compare.csv`. For each valid specification: α, λ, median ε, median p\*, median diversion. Next to them:
   - Iteration 1's Table 2 (`output/demand/results_table.csv`);
   - the Iteration 1 headline α = 0.137;
   - X6's α (Gate C).
6. **Figures** in the project's chart style (see `STEAM_PROJECT_RUNBOOK.md`):
   - α and λ with CIs across specifications (one forest plot);
   - the N3 relationship: binned scatter of Δ ln q against R_j for control games;
   - diversion by nest.

---

## 11. CHECKPOINT H

Run the integrity check. Then report to Danny:
- P1 reproduction;
- P2 and P3 coverage, including zeros dropped;
- the N1 table (the honest "more data doesn't fix it", or a surprise);
- N2 and N3 results against the validity criteria;
- N4 implications;
- the gates still pending.

**The team decides:**
1. Whether any nested logit enters the **headline**, or the story stays "event-study α + plain logit (Iteration 1) + nested logit tried twice (what we learned)".
2. Whether the diversion and business-stealing result goes on the Valve slide.
3. Whether N3 replaces the plain-logit counterfactuals.

---

## 12. Step N5: merge the logs (only after the other sessions finish)

Only when all of these hold:
- `squeue` shows no other `claude-*` job;
- the ITAD session's CHECKPOINT G merge is done (`DECISIONS.md` contains its `## Improvements: ITAD expansion (I10)` heading);
- the team agrees.

Then:
1. Append `DECISIONS_NL.md` to `DECISIONS.md` under `## Improvements: nested logit revisited`. `DECISIONS_NL.md` stays as it is.
2. In `ITERATIONS.md`, add a tracker row "Nested logit revisited (N1–N3) | weakness: IV demand failed | `output/nested_logit/` | status | one-line result", plus a dated entry.
3. For the report (`07_build_report_v2.py`, next version), hand over:
   - Iteration 1's failed Table 2 next to the N1–N3 results;
   - one paragraph on what changed and why;
   - the ITAD credit.
4. **Submission:**
   - exclude `output/nested_logit/panel/`, because it holds ITAD-derived prices (L7);
   - include the `nl_*` scripts, `output/nested_logit/games_nests.parquet`, `output/nested_logit/n1|n2|n3|summary/` and the figures;
   - the README explains how to rebuild the raw `appdetails` files with `nl_02_download_appdetails.py`.
