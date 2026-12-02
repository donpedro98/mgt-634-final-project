#!/bin/sh
# Builds the game-day, game-month and spell panels from the raw data. Run from submission/src:
#   sh 02_build_panels.sh                    (writes output/panels)
#   sh 02_build_panels.sh output/panels_v2   (a rerun must use a new folder; nothing is overwritten)
# The daily player aggregates are cached in <data>/derived/, so reruns skip the slow step.
set -e
DATA=${DATA:-$(cd .. && pwd)/data}
OUT=${1:-output/panels}
echo "start: $(date)  out: $OUT"
uv run python -I 02_build_panels.py --raw "$DATA" --out "$OUT"
echo "end: $(date)"
