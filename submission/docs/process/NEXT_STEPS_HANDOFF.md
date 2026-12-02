# Next steps: handoff / restart point

Refreshed by the Claude session running `NEXT_STEPS_RUNBOOK.md` about every 20 minutes and at every step end. A new session starts here (runbook §0).

**Last refreshed:** 2026-11-20 19:51 EST (session job 4374817, started 18:02:51, 4-hour limit ~22:02)

## Steps
| Step | Status |
|---|---|
| S0 Preflight | ✅ done 18:10 |
| S1 G6 pre-trend payoff; G3 PPML | ✅ G6 done (job 4374821; reproduction exact); G3 pending (no pyfixest) |
| S2 Merge logs, ITERATIONS.md | ✅ done 18:10 (`DECISIONS.md` now 630 lines; NS1/NS2 defaults) |
| S3 Nested logit → CHECKPOINT H | ✅ P1–N4 done 19:18; CHECKPOINT H decided 19:25 (results `DECISIONS_NL.md` "Results"; summary in `DECISIONS.md`) |
| S4 I8, I7, I6 → CHECKPOINT I | ✅ done 19:41; CHECKPOINT I decided 19:45 (CHECKPOINT H decided 19:25, H1–H3 in `DECISIONS.md`; S4 results in `DECISIONS.md` S4.1–S4.4) |
| S5 Report v7 → CHECKPOINT J | ✅ draft `report/final_report_v8.pdf` 19:49 (v7 = first build, kept); **STOPPED AT CHECKPOINT J** (`DECISIONS.md` S5.0–S5.1) |

## S0 results (20 Nov 18:05–18:10)
- **Single session:** only `claude-*` job is 4374817, on node c020 = this session's host, started 18:02:51 (this session). Container has no `$SLURM_JOB_ID`, so the match is by node and start time.
- **Old ITAD session** 4373197: TIMEOUT at 18:01:48 (4 h limit), as expected. `ITAD_HANDOFF.md` / `DECISIONS_ITAD.md` last edited 17:47 (CHECKPOINT G decisions); consistent with disk. **No files in `output/itad/` or `logs/` newer than that: nothing half-done.**
- **Integrity:** only `DECISIONS.md` fails (allowed). `DECISIONS.md`/`ITERATIONS.md` last edited 19 Nov 20:48.
- **pyfixest:** not installed (`ModuleNotFoundError`). Per §2 rule 5, no install; G3 PPML is skipped and logged as pending. (Danny approved the install at 18:00 "if admins allow", but the runbook's newer "never install packages" rule wins.)
- `LITERATURE.md`, `DECISIONS_NL.md`, `requirements_itad.txt` do not exist yet.

## Jobs queued
- none (pipeline 4377671 and N4 re-run 4377672 finished, no traceback).

## Next action
- **Waiting for the team at CHECKPOINT J:** review `report/final_report_v8.pdf` (team names still "[team names]"). Then slides (Phase 8 of `STEAM_PROJECT_RUNBOOK.md`) with the team, and the submission (exclude `output/itad/panels/`, raw ITAD data, `output/nested_logit/panel/`, `id_map.parquet`; include scripts 18–24, 22a, 23b, 23d, 14, 15, nl_*, aggregates, `docs/itad_approval_2026-11-20.md`, README key steps).
- Report rebuilds: `sbatch --job-name=s5_report --mem=16G run_py.sbatch 07_build_report_v2.py` (writes the next free vN).
- Superseded outputs: `output/nested_logit/summary/` (use `summary_v2/`), `output/itad/event_studies/depth_counterfactuals.csv` (use `nested_logit/summary_v2/counterfactuals.csv`), `output/saturation/` (use `saturation_v2/`, same rows plus one).

## Open questions for Danny
- PPML needs `pyfixest` installed by someone outside the session (or an admin). Until then, reviews/revenue results are log-OLS (drops zero-review months).
