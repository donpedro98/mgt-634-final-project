#!/bin/bash -l
#SBATCH --job-name=nl_pipeline
#SBATCH --partition=mbacourse
#SBATCH --time=03:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --output=logs/%x_%j.log

# NESTED_LOGIT_RUNBOOK.md P2 build -> P3 -> N1 (N1.0, N1.1, N1.2) -> N2 -> N3 -> N4, one step after another
# (rule L4: one nl_* job at a time). Stops at the first failing step; every step refuses to overwrite.
# Submit from the project folder:  sbatch nl_pipeline.sbatch
set -e
module load python/3.11.11-wepq
source ~/venvs/steam/bin/activate
DATA=/gpfs/scratch60/$USER/steam_data
P=output/nested_logit/panel
echo "node: $(hostname)  start: $(date)"
step() { echo "=== $(date +%H:%M:%S) $*"; python -I "$@"; }
step nl_02_download_appdetails.py --data $DATA --build
step nl_03_build_demand_panel.py --data $DATA
N1="--panels $P --gm-file $P/demand_month.parquet --spells-file $P/spells.parquet"
step nl_01_demand_iter1spec.py $N1 --sample in_mendeley --use-suffix _mendeley --period 2019-05..2020-07 --nests genre,tag --age0-month 2019-05 --run N1.0 --out output/nested_logit/n1/n1_0
step nl_01_demand_iter1spec.py $N1 --sample in_mendeley --use-suffix _mendeley --period 2019-01..2026-10 --nests genre,tag --age0-month 2019-01 --run N1.1 --out output/nested_logit/n1/n1_1
step nl_01_demand_iter1spec.py $N1 --sample in_wide --use-suffix _wide --period 2019-01..2026-10 --nests genre --age0-month 2019-01 --run N1.2 --out output/nested_logit/n1/n1_2
python -I -c "
import pandas as pd, os
o = 'output/nested_logit/n1/results_table.csv'
assert not os.path.exists(o), 'refusing to overwrite ' + o
pd.concat([pd.read_csv('output/nested_logit/n1/%s/results_table.csv' % r) for r in ('n1_0', 'n1_1', 'n1_2')], ignore_index=True).to_csv(o, index=False)
print('combined N1 table written')"
step nl_04_demand_new_iv.py
step nl_05_event_nested_logit.py
step nl_06_implications.py
echo "end: $(date)"
