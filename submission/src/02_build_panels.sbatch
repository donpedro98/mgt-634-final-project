#!/bin/bash -l
#SBATCH --job-name=steam_panels
#SBATCH --partition=mbacourse
#SBATCH --time=02:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --output=logs/steam_panels_%j.log

# Phase 2: builds output/panels/ from the raw data in scratch. Submit from this folder:
#   sbatch 02_build_panels.sbatch                 (writes output/panels)
#   sbatch 02_build_panels.sbatch output/panels_v2 (a rerun must use a new folder; nothing is overwritten)
# The daily player aggregates are cached in scratch (steam_data/derived/), so reruns skip the slow step.

OUT=${1:-output/panels}
module load python/3.11.11-wepq
source ~/venvs/steam/bin/activate
echo "node: $(hostname)  start: $(date)  out: $OUT"
python -I 02_build_panels.py --raw /gpfs/scratch60/$USER/steam_data --out "$OUT"
echo "end: $(date)"
