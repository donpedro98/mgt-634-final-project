# Steam discounts project: next steps after CHECKPOINT G (from 20 Nov 2026, evening)

**MGT 634 Final Project: "Do Steam Discounts Pay Off?"**
Written 20 Nov 2026 ~18:00. Deadline: all materials before class on **Thu 10 Dec 2026**.

**What this file does.** Three runbooks are open:
- `IMPROVEMENTS_RUNBOOK.md` (I-steps);
- `ITAD_EXPANSION_RUNBOOK.md` (X-steps);
- `NESTED_LOGIT_RUNBOOK.md` (N-steps).

This file puts what is left of all three into **one order, for one Claude session at a time**. The other runbooks stay in force for the details of each step; this file says **what to do next and in what order**. Where they conflict, this file wins.

---

## 0. How to use this file

From a Claude Code session opened in the project folder on the cluster:

> Read `NEXT_STEPS_RUNBOOK.md` and execute it from the first step not marked done in `NEXT_STEPS_HANDOFF.md` (or from S0 if that file does not exist). Stop at every CHECKPOINT.

**One session only.**
- At the start, run `squeue -u $USER`. If any `claude-*` job other than your own (`$SLURM_JOB_ID`) is running, **stop and report**: two sessions must not write the same logs.
- The ITAD session (job 4373197) was about to reach the 4-hour limit at ~18:00 on 20 Nov. Confirm it has ended.

**Handoff file.**
- Create `NEXT_STEPS_HANDOFF.md` in S0. Refresh it about every 20 minutes and at every step end with:
  - steps done;
  - jobs queued (IDs);
  - the next action;
  - open questions for Danny.
- Sessions end at the 4-hour Slurm limit. The next session starts from this file.

---

## 1. Where the project stands (20 Nov 2026, ~18:00)

| Area | Status | Key result (source) |
|---|---|---|
| Iteration 1 (18 Nov) | frozen | `iterations/iter1_2026-11-18/` |
| I1 top sellers 2019–20 | done | 248 sample games reach the top 100 |
| I3 update confound | done | Publisher first week +58.7% → +57.3% without update-coincident events |
| X0–X5 ITAD data | done | 3,673 games, 2019-01..2026-11; ITAD and Mendeley prices agree on 98.9% of game-days |
| X6 event studies 2019–2026 | done (log-OLS) | Publisher: +19.0 pp top-100 in weeks 0–1, no pull-forward. Payoff NP: R_upper +1.45, R_lower −0.70. Dollar α = 0.152; elasticity ε = −3.65. (`DECISIONS_ITAD.md` "X6 and X7 results") |
| X7 cool-down change | done | 42 → 28 days (Mar 2022) → 30 days (≈ Feb–Mar 2023). No differential change in discount frequency; per-discount lift −7% for constrained games. |
| CHECKPOINT G | decided, provisional (G1–G6) | `DECISIONS_ITAD.md` "CHECKPOINT G decisions" |
| I2, I4, I5 (2019–20 versions) | **covered by X6** (see S2) | X6 reports 2019–20 by period, Mendeley-only and "same games and months as Iteration 1" |
| Nested logit (N-steps) | not started | `NESTED_LOGIT_RUNBOOK.md` |
| I6–I9, I12 | not started | |
| I11 live panel | **skip** (default; see S2) | |
| Report v7, slides | not started | |

---

## 2. Ground rules

These all still apply:
- `IMPROVEMENTS_RUNBOOK.md` §0 rules 1–10: never delete, move or edit an Iteration 1 file; `DECISIONS.md` append-only; copy-then-extend; integrity check; every number from `output/`; counterfactuals stay within the range of the data;
- the ITAD rules E1–E3: key secrecy, public rate limits, no redistribution of raw data;
- the nested-logit rules L1, L6–L8.

Changes from earlier rules, now that only one session runs:
1. **E5 and L2–L3 (keeping two sessions apart) are retired** while this file's single-session rule holds.
2. **Logs:**
   - Up to and including S2, log ITAD work in `DECISIONS_ITAD.md`.
   - S2 merges it into `DECISIONS.md`.
   - **After S2, all logging goes to `DECISIONS.md`** under new dated headings (append only).
   - Exception: the nested-logit steps still keep their detailed log in `DECISIONS_NL.md` (L6 pre-registration), with a one-paragraph summary appended to `DECISIONS.md` at CHECKPOINT H.
3. **Never overwrite an existing output.**
   - A re-run with a different estimator goes to a new folder; for example, PPML goes to `output/itad/event_studies_ppml/`, never into `output/itad/event_studies/`.
   - To add an option to a script that has already produced outputs, use a defaults-reproduce-the-original flag and check that the defaults reproduce the existing outputs, or write a new script (`23b_...`).
4. **`run_py.sbatch` exits 0 even when Python crashes.** Grep every job log for `Traceback`.
5. **Packages:** never install packages from the session. If `pyfixest` is missing, use the log-OLS fallback and say so (S1).

---

## 3. Steps

| Step | What | Output | Stop? |
|---|---|---|---|
| S0 | Preflight and handoff file | `NEXT_STEPS_HANDOFF.md` | no |
| S1 | Close CHECKPOINT G items G6 (pre-trend-adjusted payoff) and G3 (PPML, if `pyfixest` is installed) | `output/itad/event_studies/payoff_pretrend_adjusted.csv`, `output/itad/event_studies_ppml/` | no |
| S2 | Merge logs; update `ITERATIONS.md` | `DECISIONS.md`, `ITERATIONS.md` | no |
| S3 | Nested logit: `NESTED_LOGIT_RUNBOOK.md` P1 → N4 | `output/nested_logit/` | **CHECKPOINT H** |
| S4 | Remaining improvements on the 2019–2026 data: I8 fatigue, I7 fixes, I6 rule-timed, I9 folded into N3 | `output/saturation/`, `output/event_study_v2/`, `output/rule_timed/` | **CHECKPOINT I** |
| S5 | Report v7 (draft) | `07_build_report_v2.py` → `report/final_report_v7.pdf` | **CHECKPOINT J** |

Slides (Phase 8 of `STEAM_PROJECT_RUNBOOK.md`) start after CHECKPOINT J, with the team.

I12 (the literature search) may be done outside the cluster (Danny's local Claude session). Before starting it, check whether `LITERATURE.md` exists.

---

## 4. Step S0: preflight

1. **Single-session check** (§0).
2. **Integrity check:** `sha256sum -c iterations/iter1_live_files.sha256 --quiet` (only `DECISIONS.md` may fail).
3. **Read:**
   - `ITAD_HANDOFF.md`;
   - `DECISIONS_ITAD.md` from "Step X6 / X7 setup" to the end;
   - the last 60 lines of `DECISIONS.md`;
   - `ITERATIONS.md`;
   - this file.
4. **Check the old ITAD job ended cleanly:**
   - `sacct -j 4373197 -o JobID,State,Elapsed`;
   - is `ITAD_HANDOFF.md`'s last entry consistent with the outputs on disk?
   - Did anything start after 15:30 and stop half-way? Look for files newer than `DECISIONS_ITAD.md`'s last edit in `output/itad/` and in `logs/`.
   - Report anything half-done; do not delete it.
5. **Package check:** `python -c "import pyfixest; print(pyfixest.__version__)"`. Record the result.
6. Create `NEXT_STEPS_HANDOFF.md`.
7. Append one line to the end of `ITAD_HANDOFF.md`: "Superseded on <date> by `NEXT_STEPS_RUNBOOK.md` / `NEXT_STEPS_HANDOFF.md`." Change nothing else in it.

---

## 5. Step S1: close CHECKPOINT G items

**G6: pre-trend-adjusted net payoff** (new script `23b_payoff_pretrend.py`; do not edit `23_itad_event_studies.py`).
- **Why:** treated games' reviews are +21% at month −3 and +8% at month −2 relative to month −1. Publishers discount after a dip, so measuring against month −1 overstates the payoff.
- **Compute NP against two alternative baselines,** using the X6.B design and stacks (rebuild them exactly as `23_...` does; reuse its functions by copying or importing without running its `main`):
  ```
  NP_adj(B) = Σ_{k=0..3} ( exp(β_k − β̄_B) − 1 )
    B = {−3, −2}      (pre-dip level)
    B = {−3, −2, −1}  (all pre-months)
  ```
  The β are relative to the reference k = −1, so β̄_B = mean of β_k over B, with β_{−1} = 0.
- For `R_upper` and `R_lower`, with the same 500-draw game-clustered bootstrap (seed 634); pooled, by period, and Mendeley-only.
- **Check first:** with B = {−1}, the script must reproduce `payoff_summary.csv` exactly.
- **Output:** `output/itad/event_studies/payoff_pretrend_adjusted.csv` (a new file), plus one figure: NP under the three baselines, with CIs.

**G3: PPML** (only if `pyfixest` imports; otherwise skip and log "PPML pending: pyfixest not installed").
- **Run:** `23_itad_event_studies.py` switches to PPML automatically when `pyfixest` is importable. **Its default output folder already holds the log-OLS results**, so run it with an output-folder option pointing at `output/itad/event_studies_ppml/`.
  - If the script has no such option, copy it to `23c_itad_event_studies_ppml.py` and change only the output folder.
  - Confirm before running that nothing in `output/itad/event_studies/` will be touched: compare a listing with sizes and modification times before and after.
- **Write `requirements_itad.txt`** (`pip freeze`), if it does not exist.
- **Report:** PPML next to log-OLS for reviews and `R_upper`/`R_lower`, monthly coefficients and NP, plus the number of game-months kept that log-OLS dropped.

Log both items in `DECISIONS_ITAD.md` under "CHECKPOINT G follow-ups".

---

## 6. Step S2: merge the logs and update the iteration tracker

The G5 conditions are met once S0 confirms a single session. Danny's G1–G4 decisions are provisional: **merge them as provisional**. Later changes are appended as new dated entries (`DECISIONS.md` is append-only), so nothing is lost if teammates revise them.

1. **Append `DECISIONS_ITAD.md` to `DECISIONS.md`** under `## Improvements: ITAD expansion (I10), merged <date>`.
   - Copy the text verbatim.
   - `DECISIONS_ITAD.md` stays as it is.
   - Re-run the integrity check: only `DECISIONS.md` may fail.
2. **Record two default decisions** (Danny may override) in `DECISIONS.md` under `## Next steps (from 20 Nov 2026 evening)`:
   - **I2, I4, I5 are covered by X6.** X6 ran the same designs on 2019–2026 and also reports them for 2019–20, for Mendeley games only, and on Iteration 1's exact games and months. Separate 2019–20 scripts (`11_...`, `13_...`, `04c_..._v2`) would duplicate it. Their output folders stay unused.
   - **I11 (live panel) skipped.** The runbook said "only if started by 21 Nov"; no seasonal sale falls before the deadline; time is better spent on S3–S5.
3. **`ITERATIONS.md`:**
   - **Tracker rows:**
     - I2, I4, I5: "covered by I10/X6 (2019–2026)", with the X6 output folder and a one-line result;
     - I10: "done 20 Nov", with `output/itad/`;
     - I11: "skipped (default, 20 Nov)".
   - **Entries:** append dated entries for I10 (X0–X7) and for the S1 follow-ups. Use the format: what changed / output / compared with Iteration 1.
   - Each entry gives the Iteration 1 number next to the new one: α 0.137 → 0.152 (0.151 on the same games and months), and the event-study lifts → weekly rank results.

---

## 7. Step S3: the nested logit

Run `NESTED_LOGIT_RUNBOOK.md` from P1 to CHECKPOINT H. Read its **"Update, 20 Nov evening"** box first: the gates are open, and X6/X7 change two expectations.

At CHECKPOINT H, also append a one-paragraph summary to `DECISIONS.md` (rule 2 of §2).

---

## 8. Step S4: remaining improvements, on the 2019–2026 data

Run these in this order, each as described in `IMPROVEMENTS_RUNBOOK.md`, but on the **ITAD panels** (`output/itad/panels/`) instead of the 2019–20 panels, unless the step needs daily players (2019–20 only).

1. **I8: discount fatigue** (`15_saturation.py` → `output/saturation/`).
   - X7 found that constrained games' per-discount lift fell 7% after the change, which points to fatigue. Test it directly.
   - **Outcome:** each clean event's month-0 review lift. Add the weekly top-100 lift for the top-seller universe.
   - **Regressors:** spells in the previous 180 days; days since the previous spell; the previous spell's depth; with game FE and month FE.
   - 2019–2026 gives ~100k events instead of ~10k.
2. **I7: event-study fixes** (`03_event_study_v2.py` flags `--ref-window -7,-2` and `--match-on level,slope`; daily players, 2019–20).
   - Also apply the reference-window idea to X6.A weekly rank (weeks −4..−2 as the reference), as a new output in `output/itad/event_studies_refwindow/`.
   - Report pre-trend tests under each option.
3. **I6: rule-timed events** (`14_rule_timed_events.py` → `output/rule_timed/`).
   - With ITAD prices, rule-timed restarts exist in three regimes: 42 days to Mar 2022, 28 days, then 30 days. Use the X7 gap definitions (`output/itad/cooldown/`).
   - Run the weekly rank design on rule-timed versus freely timed (≥ 60-day gap) publisher events.
4. **I9: rival spillovers.** Covered by the nested-logit N3 control-game estimate (b2). Do not run separately unless N3 fails. Log this.

**CHECKPOINT I:** report I8, I7 and I6 against the X6 headline numbers. The team decides which go in the report.

---

## 9. Step S5: report v7 (draft)

- Write `07_build_report_v2.py`, a copy of `07_build_report.py`, building `report/final_report_v7.pdf` (rule 7; v6 stays as the Iteration 1 report). Follow `IMPROVEMENTS_RUNBOOK.md` §15 and `ITAD_EXPANSION_RUNBOOK.md` §11.4.
- **Headline structure** follows CHECKPOINT G (G1, G2) and CHECKPOINT H:
  1. Weekly rank: do discounts sell?
  2. Payoff bounds, with the pre-trend adjustment: do they pay off?
  3. Price response, with the elasticity as the lead.
  4. The cool-down change, first stage.
  5. The nested logit: what we learned.
  6. Iteration 1 → 2: how the answer changed.
- **Every number is read from `output/`.** Credit IsThereAnyDeal as the price source.
- `Steam Project - Models, Variables and Assumptions.pdf` (20 Nov) summarises the models and assumptions. Use it for the methods section's structure, but take every number from `output/`.

**CHECKPOINT J:** the draft report goes to the team. Slides follow, with the team (Phase 8 of the main runbook).
