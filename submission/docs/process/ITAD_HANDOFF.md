# ITAD expansion: handoff / restart point

Refreshed by the Claude session running `ITAD_EXPANSION_RUNBOOK.md` every ~20 minutes. If that session ends, a new session starts here. Full decisions: `DECISIONS_ITAD.md`.

**Last refreshed:** 2026-11-20 15:30 EST

## Where we are
- X0 preflight ✅, X1 top sellers ✅, X2 id map ✅ (3,673 appids, 100% found).
- X3 ✅ (3,673 files, 0 failures, 0 429s; job 4372169 ended 13:42), resume 4372183 ✅ (nothing missing), X4/X5 ✅ (job 4372184, 13:43; validation passes: price 98.9%, spells 97.3% / 99.7%).
- **CHECKPOINT F DECIDED (14:00): go to X6** with ALL 3,673 games, COVID kept, all 34 windows = platform (see `DECISIONS_ITAD.md`, "CHECKPOINT F decisions"). First task: review histograms for the 2,166 top-seller-only games (new folder `review_histograms_2026-11-20/`), then `23_itad_event_studies.py`. Stop at CHECKPOINT G.
- **15:30: CHECKPOINT G DECIDED (provisional defaults, see `DECISIONS_ITAD.md` "CHECKPOINT G decisions" G1–G6; teammates may revise).** Next: pyfixest install + rerun X6 part B (G3), pre-trend-adjusted NP output (G6); then, once G1–G6 are settled and the other session is idle, merge logs (§11.3), report section, submission.
- **15:00: X6 ✅ (job 4373218) and X7 ✅ (job 4373219). STOPPED AT CHECKPOINT G** — results in `DECISIONS_ITAD.md` ("X6 and X7 results"). Waiting for the team: which ITAD results enter the headline; payoff framing; ITAD α / constant-elasticity spec; `pyfixest` (PPML) approval; whether `id_map.parquet` goes in the submission. Then: merge logs (runbook §11.3), report section, submission.
- (earlier) **14:13 (new session):** histogram download job **4373198** (`22a_download_review_histograms.py`, 2,166 games, ~14:50 end). `23_itad_event_studies.py` (X6) and `24_cooldown_change.py` (X7) written and test-run into `output/itad/_test/`. **Next:** when 4373198 ends (0 failures), run
  `sbatch --job-name=itad_es --mem=64G --time=04:00:00 run_py.sbatch 23_itad_event_studies.py --data /gpfs/scratch60/$USER/steam_data` and
  `sbatch --job-name=itad_cd --mem=32G --time=01:00:00 run_py.sbatch 24_cooldown_change.py --data /gpfs/scratch60/$USER/steam_data`, then report CHECKPOINT G. **Already queued:** 4373218 `itad_es` and 4373219 `itad_cd` (start when 4373198 ends; outputs `output/itad/event_studies/`, `output/itad/cooldown/`). `pyfixest` install was blocked (needs Danny's OK); scripts fall back to log-OLS.
- (old) **STOPPED AT CHECKPOINT F** (results in `DECISIONS_ITAD.md` X3.2–X5.2). Waiting for the team: (1) sample: Mendeley only or + top-seller games; (2) drop 2020-03..2020-12?; (3) which of the 34 windows count as platform sales. Do not start X6 before that.

## Restart recipe (new session)
1. Say: "Read `ITAD_HANDOFF.md`, `DECISIONS_ITAD.md` and `ITAD_EXPANSION_RUNBOOK.md`; continue from the handoff. Same ground rules (E1–E5, IMPROVEMENTS §0); log only in `DECISIONS_ITAD.md`."
2. Check state: `ssh hpc-hn01 'squeue -u $USER'`; `ls /gpfs/scratch60/$USER/steam_data/itad/history/[0-9]*.json | wc -l` (target 3,673); `grep -E 'Traceback|429|failed' logs/itad_hist_*.log logs/itad_panels_*.log`.
3. Integrity check: `sha256sum -c iterations/iter1_live_files.sha256 --quiet` (only `DECISIONS.md` may fail).
4. **If the download is incomplete and nothing is queued:**
   `sbatch --job-name=itad_hist --time=04:00:00 run_py.sbatch 21_itad_history.py --data /gpfs/scratch60/$USER/steam_data --min-interval 3.2`
   (resumable; skips files on disk; **never below 3.2 s**: ITAD enforces 100 requests per 5-minute window).
5. **If the download is complete but panels are not built** (`output/itad/panels/game_day_itad.parquet` missing):
   `sbatch --job-name=itad_panels --mem=48G --time=02:00:00 run_py.sbatch 22_build_itad_panels.py --data /gpfs/scratch60/$USER/steam_data --require-complete`
   If a crashed run left `output/itad/validation/validation.json`, the script refuses to overwrite: inspect, then move the partial outputs aside with the team's OK.
6. **`run_py.sbatch` exits 0 even when Python crashes**: always grep the log for `Traceback`.
7. Key rules: never print/log the key (`~/.itad_key`, read inside the job only, sent as header `ITAD-API-Key`); if the key check fails, stop and report "ITAD key missing or invalid".

## Dry-run results already seen (first 100–300 games, `output/itad/_test/`, not final)
- Day convention `pacific_end` chosen; price agreement 98.3%; Mendeley spells matched ±1 day 92.8%; ITAD spells matched 100%.
- Sale windows on Apr 2019 – Aug 2020 reproduce Iteration 1's 6 windows exactly; 37 windows 2019–2026.

Superseded on 2026-11-20 by `NEXT_STEPS_RUNBOOK.md` / `NEXT_STEPS_HANDOFF.md`.
