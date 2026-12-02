"""NEXT_STEPS_RUNBOOK.md S4 / I7 applied to X6.A: the weekly revenue-rank event study with weeks -4..-2 as the
reference instead of week -1.

Same stacks, outcomes and estimator as 23_itad_event_studies.py part A (its functions are imported; 23 is not edited
or re-run). The regression still omits week -1; coefficients and their covariance are re-normalised to the mean of
weeks -4..-2 (b~_k = b_k - mean(b_-4, b_-3, b_-2), b_-1 = 0). Reported: weeks 0-1 and 2-6 averages, week -1 relative
to the reference (anticipation), and the pre-trend test b_-4 = b_-3 = b_-2 (2 restrictions; week -1 not tested),
next to the original (ref -1) numbers. Check: with ref -1 the pooled numbers equal revenue_rank_summary.csv.

Output (new folder): output/itad/event_studies_refwindow/ {rank_refwindow_summary.csv, coefs_rank_refwindow.csv,
reproduction_check.json}

Example:
  sbatch --job-name=s4_rankref --mem=48G --time=01:00:00 run_py.sbatch 23d_rank_refwindow.py
"""
import argparse
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

_spec = importlib.util.spec_from_file_location("es23", os.path.join(os.path.dirname(os.path.abspath(__file__)), "23_itad_event_studies.py"))
es23 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(es23)

REF = (-4, -2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--out", default="output/itad/event_studies_refwindow")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "rank_refwindow_summary.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(a.out, exist_ok=True)
    P = os.path.join(a.itad, "panels")
    men = set(pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid"]).appid.astype(int))
    wins = pd.read_csv(os.path.join(P, "sale_windows_itad.csv"), parse_dates=["start", "end"])
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    gw = pd.read_parquet(os.path.join(P, "game_week_itad.parquet"))
    cnt = gw.groupby("appid").top100.sum()
    universe = set(cnt.index[cnt >= 4])
    ref = pd.read_csv(os.path.join(a.itad, "event_studies", "revenue_rank_summary.csv"))
    rows, paths, check = [], [], []
    for design in ("publisher", "platform"):
        f = es23.weekly_stacks(gw, sp, wins, design, universe)
        specs = [("pooled", f)]
        for name, lo, hi in es23.PERIODS:
            specs.append(("period_" + name, f[(f.week_start >= lo) & (f.week_start <= hi)]))
        specs.append(("mendeley_only", f[f.appid.isin(men)]))
        for label, sub in specs:
            for y in ("top100", "neg_log_rank"):
                b, V, ks_, path, res = es23.run_es(sub, y, es23.KW, -1, label)
                i01 = [ks_.index(0), ks_.index(1)]
                i26 = [ks_.index(k) for k in range(2, 7)]
                e01, _ = es23.lincomb(b, V, i01)
                r0 = ref[(ref.design == design) & (ref.spec == label) & (ref.outcome == y)]
                if len(r0):
                    check.append(dict(design=design, spec=label, outcome=y, new=e01, published=float(r0.avg_wk0_1.iloc[0]),
                                      identical=bool(e01 == float(r0.avg_wk0_1.iloc[0]))))
                # re-normalise to the mean of weeks -4..-2
                w = np.array([1 / 3 if REF[0] <= k <= REF[1] else 0.0 for k in ks_])
                A = np.eye(len(b)) - np.outer(np.ones(len(b)), w)
                bt, Vt = A @ b, A @ V @ A.T
                m1, m1_se = -float(w @ b), float(np.sqrt(w @ V @ w))           # week -1 relative to the reference
                a01 = np.zeros(len(b)); a01[i01] = 0.5
                a26 = np.zeros(len(b)); a26[i26] = 0.2
                R = np.zeros((2, len(b)))
                R[0, ks_.index(-4)], R[0, ks_.index(-2)] = 1, -1
                R[1, ks_.index(-3)], R[1, ks_.index(-2)] = 1, -1
                rb = R @ b
                wald = float(rb @ np.linalg.solve(R @ V @ R.T, rb))
                rows.append(dict(design=design, spec=label, outcome=y, n_treated=res["n_treated"], n_stacks=res["n_stacks"],
                                 ref1_avg_wk0_1=e01, ref1_pretrend_p=res["pretrend_p"],
                                 refwin_avg_wk0_1=float(a01 @ bt), refwin_se_wk0_1=float(np.sqrt(a01 @ Vt @ a01)),
                                 refwin_avg_wk2_6=float(a26 @ bt), refwin_se_wk2_6=float(np.sqrt(a26 @ Vt @ a26)),
                                 week_minus1_vs_ref=m1, week_minus1_vs_ref_se=m1_se,
                                 refwin_pretrend_wald=wald, refwin_pretrend_p=float(1 - stats.chi2.cdf(wald, 2)),
                                 treated_mean_wk_minus1=float(sub[(sub.treated == 1) & (sub.k == -1)][y].mean())))
                full = pd.DataFrame({"k": ks_, "beta": bt, "se": np.sqrt(np.diag(Vt))})
                full = pd.concat([full, pd.DataFrame({"k": [-1], "beta": [m1], "se": [m1_se]})]).sort_values("k")
                full["design"], full["spec"], full["outcome"] = design, label, y
                paths.append(full)
            es23.log("%s %s done" % (design, label))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "rank_refwindow_summary.csv"), index=False)
    pd.concat(paths).to_csv(os.path.join(a.out, "coefs_rank_refwindow.csv"), index=False)
    json.dump({"all_identical": all(c["identical"] for c in check), "rows": check}, open(os.path.join(a.out, "reproduction_check.json"), "w"), indent=1)
    print(pd.DataFrame(rows)[["design", "spec", "outcome", "ref1_avg_wk0_1", "refwin_avg_wk0_1", "refwin_avg_wk2_6",
                              "week_minus1_vs_ref", "ref1_pretrend_p", "refwin_pretrend_p"]].to_string())


if __name__ == "__main__":
    main()
