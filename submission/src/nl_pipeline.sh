#!/bin/sh
# Nested logit, one step after another: store data -> demand panel -> N1 (N1.0, N1.1, N1.2) -> N2 -> N3 -> N4.
# Stops at the first failing step; every step refuses to overwrite its output. About 2-3 hours.
# Run from submission/src:   sh nl_pipeline.sh
set -e
DATA=${DATA:-$(cd .. && pwd)/data}
P=output/nested_logit/panel
echo "start: $(date)"
step() { echo "=== $(date +%H:%M:%S) $*"; uv run python -I "$@"; }
step nl_02_download_appdetails.py --data "$DATA" --build
step nl_03_build_demand_panel.py --data "$DATA"
N1="--panels $P --gm-file $P/demand_month.parquet --spells-file $P/spells.parquet"
step nl_01_demand_iter1spec.py $N1 --sample in_mendeley --use-suffix _mendeley --period 2019-05..2020-07 --nests genre,tag --age0-month 2019-05 --run N1.0 --out output/nested_logit/n1/n1_0
step nl_01_demand_iter1spec.py $N1 --sample in_mendeley --use-suffix _mendeley --period 2019-01..2026-10 --nests genre,tag --age0-month 2019-01 --run N1.1 --out output/nested_logit/n1/n1_1
step nl_01_demand_iter1spec.py $N1 --sample in_wide --use-suffix _wide --period 2019-01..2026-10 --nests genre --age0-month 2019-01 --run N1.2 --out output/nested_logit/n1/n1_2
uv run python -I -c "
import pandas as pd, os
o = 'output/nested_logit/n1/results_table.csv'
assert not os.path.exists(o), 'refusing to overwrite ' + o
pd.concat([pd.read_csv('output/nested_logit/n1/%s/results_table.csv' % r) for r in ('n1_0', 'n1_1', 'n1_2')], ignore_index=True).to_csv(o, index=False)
print('combined N1 table written')"
step nl_04_demand_new_iv.py
step nl_05_event_nested_logit.py
step nl_06_implications.py
echo "end: $(date)"
