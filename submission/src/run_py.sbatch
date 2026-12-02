#!/bin/bash -l
#SBATCH --job-name=steam_py
#SBATCH --partition=mbacourse
#SBATCH --time=03:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --output=logs/%x_%j.log

# Runs one analysis script in the project venv. Submit from this folder:
#   sbatch --job-name=es run_py.sbatch 03_event_study.py --panels output/panels_v2 --out output/event_study
module load python/3.11.11-wepq
source ~/venvs/steam/bin/activate
echo "node: $(hostname)  start: $(date)  cmd: $*"
python -I "$@"
echo "end: $(date)"
