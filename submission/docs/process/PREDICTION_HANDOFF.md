# Prediction (Class 22): handoff / restart point

Refreshed by the Claude session running `PREDICTION_RUNBOOK.md` about every 20 minutes and at every step end. A new session starts here (runbook §0).

**Last refreshed:** 2026-12-01 16:25 EST (session job 4470948 on c020, started 14:51:57, 4-hour limit ~18:51)

## Steps
| Step | Status |
|---|---|
| P0 Preflight; handoff; pre-registration | ✅ done 14:57 (`DECISIONS.md` P0.1–P0.2) |
| P1 `06b_predict_lift_v2.py` reproduces v1 | ✅ done 14:55, byte-identical (job 4470950) |
| P2 Input-availability audit | ✅ done 15:00 (job 4470952; `output/prediction_v2/feature_availability.csv`); tripwire computed in P3 |
| P3 Model 8 v2 run | ✅ done 15:06 (job 4470965, no traceback; **test scored once at 15:05:39**) |
| P4 Read-outs → **CHECKPOINT K** | ✅ done 15:06 (same run); **STOPPED AT CHECKPOINT K** (`DECISIONS.md` P3, P4) |
| P5 Model 8b → **CHECKPOINT L** | not started |
| P6 Hand-off numbers | not started |

## P0 results (1 Dec 14:52–)
- **Single session:** the only `claude-*` job is 4470948, on c020 = this session's host, started 14:51:57 (this session).
- **Integrity:** only `DECISIONS.md` fails (allowed).
- **Project as on 20 Nov:** the only file in `output/` or `logs/` newer than `report/final_report_v8.pdf` (19:49:27.096) is `logs/s5_report_4377699.log` (19:49:27.224), which is the log of the job that wrote v8 itself. Nothing else is newer. Not deleted.

## Jobs queued
- none. Smoke runs 4470953, 4470956 (crashed, bugs fixed) and 4470963 (clean) → `output/_repro_check/06b_v2_smoke{,2,3}/`, kept.

## Next action
- **Waiting for the team at CHECKPOINT K** (slide 13 headline; which forecasts go in its table). Record their decisions as a dated entry in `DECISIONS.md`.
- Then P5: write `25_predict_top100.py` (import `Selector`, `Fitted`, `grid_settings`, `ranking` etc. from `06b_predict_lift_v2.py` via importlib; events from `15_saturation.events()`), smoke-test it without touching 2022–2026, then `sbatch --job-name=p5_top100 --mem=32G --time=02:00:00 run_py.sbatch 25_predict_top100.py --out output/prediction_top100` → CHECKPOINT L.
- Do not re-run `06b_predict_lift_v2.py --v2` into `output/prediction_v2/` (it refuses anyway); anything new on the Summer 2020 test is exploration.

## Parallel track: sales validation (`SALES_VALIDATION_RUNBOOK.md`, approved by Danny 1 Dec ~15:45)
- V0 ✅ pre-registered in `DECISIONS.md` (## Sales validation (V)) ~15:50.
- V1 ✅ 65 candidate rows (`cases_raw.jsonl`). V2 ✅ 5 main + 3 secondary cases (< 10, so descriptive only). V3 ✅ jobs 4472314/4472315, no traceback. V4 ✅ read-out in `DECISIONS.md`. **STOPPED AT CHECKPOINT M** (team decides whether the line goes on the Credibility slide and the table in the README/appendix). No further searching (stopping rule).

## Open questions for Danny
- CHECKPOINT M: use the proposed Credibility-slide line + appendix table? (`DECISIONS.md` V4)
- CHECKPOINT K decisions (see the session report / `DECISIONS.md` P3–P4).
- Tags are a snapshot that may postdate the events, but dropping them costs 0.006–0.012 validation MAE. Keep them with the caveat (current default), or prefer the no-tag set for the slide?
