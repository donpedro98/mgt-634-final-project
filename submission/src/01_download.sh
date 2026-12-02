#!/bin/sh
# Downloads the Mendeley data, Steam review histograms and store appdetails into the raw data folder
# (default: submission/data, which git ignores). About 75 minutes. Resumable: if it stops, run it again.
# Run from submission/src:   sh 01_download.sh
DATA=${DATA:-$(cd .. && pwd)/data}
mkdir -p "$DATA"
echo "start: $(date)  data: $DATA"
uv run python -I 01_download.py --out "$DATA" --steps mendeley,histograms,appdetails
echo "end: $(date)"
