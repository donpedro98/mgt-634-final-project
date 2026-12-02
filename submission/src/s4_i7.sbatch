#!/bin/bash -l
#SBATCH --job-name=s4_i7
#SBATCH --partition=mbacourse
#SBATCH --time=01:30:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --output=logs/%x_%j.log
# NEXT_STEPS S4 / I7: reproduction check of 03_event_study_v2.py defaults (must equal output/event_study/ byte for
# byte), then the reference-window and slope-matching runs into output/event_study_v2/<run>/.
set -e
module load python/3.11.11-wepq
source ~/venvs/steam/bin/activate
echo "node: $(hostname)  start: $(date)"
python -I 03_event_study_v2.py --panels output/panels_v2 --out output/_repro_check/03_I7
for f in coefs_platform.csv coefs_publisher.csv coefs_platform_clean.csv heterogeneity.csv; do
  cmp output/event_study/$f output/_repro_check/03_I7/$f && echo "REPRO identical: $f"
done
python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/ref_m7_m2 --ref-window -7,-2
python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/match_level_slope --match-on level,slope
python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/ref_and_match --ref-window -7,-2 --match-on level,slope
echo "end: $(date)"
