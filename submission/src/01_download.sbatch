#!/bin/bash
#SBATCH --job-name=steam_download
#SBATCH --partition=mbacourse
#SBATCH --time=03:59:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --output=steam_download_%j.log

# Downloads the Steam project data into scratch. Resumable: if the job hits the
# 4-hour limit or fails, just submit it again and it picks up where it stopped.
# Submit from this folder with:   sbatch 01_download.sbatch

DATA=/gpfs/scratch60/$USER/steam_data
mkdir -p "$DATA"
echo "node: $(hostname)  start: $(date)  data: $DATA"
/usr/bin/python3 -I 01_download.py --out "$DATA" --steps mendeley,histograms,appdetails
echo "end: $(date)"
