#!/bin/sh
# Iteration 1 event-study robustness runs into output/event_study_v2/<run>/: a -7..-2 reference window,
# controls matched on pre-trend level and slope, and both together. About an hour. Run from submission/src.
# Write --ref-window=-7,-2 with the = sign, or argparse reads -7,-2 as an option.
set -e
echo "start: $(date)"
uv run python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/ref_m7_m2 --ref-window=-7,-2
uv run python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/match_level_slope --match-on level,slope
uv run python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/ref_and_match --ref-window=-7,-2 --match-on level,slope
echo "end: $(date)"
