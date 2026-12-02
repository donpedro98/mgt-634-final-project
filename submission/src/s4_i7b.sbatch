#!/bin/bash -l
#SBATCH --job-name=s4_i7b
#SBATCH --partition=mbacourse
#SBATCH --time=01:30:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --output=logs/%x_%j.log
# NEXT_STEPS S4 / I7 (re-run of the three option runs; the reproduction check passed in job 4377685, which then
# stopped because argparse read "-7,-2" as an option). Runs into output/event_study_v2/<run>/.
set -e
module load python/3.11.11-wepq
source ~/venvs/steam/bin/activate
echo "node: $(hostname)  start: $(date)"
python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/ref_m7_m2 --ref-window=-7,-2
python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/match_level_slope --match-on level,slope
python -I 03_event_study_v2.py --panels output/panels_v2 --out output/event_study_v2/ref_and_match --ref-window=-7,-2 --match-on level,slope
echo "end: $(date)"
