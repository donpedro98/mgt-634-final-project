"""IMPROVEMENTS_RUNBOOK.md I6 (run as NEXT_STEPS_RUNBOOK.md S4 on the 2019-2026 ITAD panels): rule-timed discounts.

Publisher-timed discounts that restart exactly when Valve's cool-down allows are timed by the rule, not by a demand
shock the publisher saw; comparing their lift with freely timed discounts checks whether X6.A's publisher-timed effect
is driven by demand-timed events.

Gaps as in X7 (24_cooldown_change.py gaps()): days between the end of the game's previous custom spell and the start
of this one, minus 1. Cool-down limit L by the start date: 42 days before 28 Mar 2022, 28 days until 28 Feb 2023,
30 days from 1 Mar 2023 (X7 first stage). Rule-timed: |gap - L| <= 1. Freely timed: gap >= 60 days.

Design: X6.A weekly revenue-rank event study (23_itad_event_studies.py weekly_stacks, publisher design; imported,
23 is not edited or re-run): one stack per event week, controls = universe games with no discount day in weeks
-4..+6. One regression with separate event-week dummies for rule-timed and freely timed treated games (other
publisher-timed events stay in the stacks with their own dummies, not reported), game x stack and week x stack FE,
SEs clustered by game. Reported per type: weeks 0-1 and 2-6 averages, pre-trend test, and the difference
rule - free with its SE (same regression, so the shared controls are accounted for).

Output: output/rule_timed/ {rule_timed_summary.csv, coefs_rule_timed.csv, gap_counts.csv}

Example:
  sbatch --job-name=s4_i6 --mem=48G --time=01:00:00 run_py.sbatch 14_rule_timed_events.py
"""
import argparse
import importlib.util
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

_spec = importlib.util.spec_from_file_location("es23", os.path.join(os.path.dirname(os.path.abspath(__file__)), "23_itad_event_studies.py"))
es23 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(es23)

C1, C2 = pd.Timestamp("2022-03-28"), pd.Timestamp("2023-03-01")
TYPES = ["rule", "free", "other"]


def classify(sp):
    c = sp[sp.custom].sort_values(["appid", "start"]).copy()
    c["prev_end"] = c.groupby("appid").end.shift()
    c["gap"] = (c.start - c.prev_end).dt.days - 1
    c["limit"] = np.where(c.start < C1, 42, np.where(c.start < C2, 28, 30))
    c["etype"] = np.where((c.gap - c.limit).abs() <= 1, "rule", np.where(c.gap >= 60, "free", "other"))
    c.loc[c.gap.isna(), "etype"] = "other"
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--out", default="output/rule_timed")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "rule_timed_summary.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(a.out, exist_ok=True)
    P = os.path.join(a.itad, "panels")
    wins = pd.read_csv(os.path.join(P, "sale_windows_itad.csv"), parse_dates=["start", "end"])
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    gw = pd.read_parquet(os.path.join(P, "game_week_itad.parquet"))
    cnt = gw.groupby("appid").top100.sum()
    universe = set(cnt.index[cnt >= 4])
    c = classify(sp)
    ev = c[c.clean & ~c.left_censored & c.appid.isin(universe)].copy()
    ev["week"] = ev.start - pd.to_timedelta((ev.start.dt.day_of_week - 1) % 7, unit="D")
    ev["period"] = np.where(ev.start < C1, "42d", np.where(ev.start < C2, "28d", "30d"))
    ev.groupby(["period", "etype"]).size().rename("events").to_csv(os.path.join(a.out, "gap_counts.csv"))
    ev["week"] = ev.week.astype("datetime64[ns]")
    et = ev.drop_duplicates(["appid", "week"]).set_index(["appid", "week"]).etype

    f = es23.weekly_stacks(gw, sp, wins, "publisher", universe)
    key = pd.MultiIndex.from_arrays([f.appid, f.week_start.astype("datetime64[ns]")])
    f["etype"] = np.where(f.treated == 1, et.reindex(key).fillna("other").to_numpy(), "control")
    tr_units = f[f.treated == 1].drop_duplicates(["stack", "appid"])
    es23.log("treated events by type: %s" % tr_units.etype.value_counts().to_dict())
    f["period"] = np.where(f.week_start < C1, "42d", np.where(f.week_start < C2, "28d", "30d"))
    rows, paths = [], []
    ks = [k for k in es23.KW if k != -1]
    for label, sub in [("pooled", f)] + [("period_" + p, f[f.period == p]) for p in ("42d", "28d", "30d")]:
        sub = sub.copy()
        cols = []
        for t in TYPES:
            for k in ks:
                cn = "D_%s_%+d" % (t, k)
                sub[cn] = ((sub.k == k) & (sub.etype == t)).astype(float)
                cols.append(cn)
        n_ev = {t: int(sub[sub.etype == t].groupby(["stack", "appid"]).ngroups) for t in TYPES}
        keep = [cn for cn in cols if sub[cn].sum() > 0]
        for y in ("top100", "neg_log_rank"):
            unit = (sub["stack"].astype(np.int64) * 10_000_000 + sub.appid.astype(np.int64)).to_numpy()
            tim = (sub["stack"].astype(np.int64) * 100 + (sub.k + 50)).to_numpy()
            dm = es23.demean_stack(sub, [y] + keep, unit, tim)
            b, V = es23.ols_cluster(dm[:, 0], dm[:, 1:], sub.appid.to_numpy())
            ix = {cn: i for i, cn in enumerate(keep)}
            out = dict(spec=label, outcome=y, **{"n_events_" + t: n_ev[t] for t in TYPES})
            for t in ("rule", "free"):
                i01 = [ix.get("D_%s_%+d" % (t, k)) for k in (0, 1)]
                i26 = [ix.get("D_%s_%+d" % (t, k)) for k in range(2, 7)]
                ipre = [ix.get("D_%s_%+d" % (t, k)) for k in (-4, -3, -2)]
                if n_ev[t] < 30 or None in i01 + i26 + ipre:
                    out["note_" + t] = "fewer than 30 events"
                    continue
                e01, s01 = es23.lincomb(b, V, i01)
                e26, s26 = es23.lincomb(b, V, i26)
                wald = float(b[ipre] @ np.linalg.solve(V[np.ix_(ipre, ipre)], b[ipre]))
                out.update({"%s_wk0_1" % t: e01, "%s_se_wk0_1" % t: s01, "%s_wk2_6" % t: e26, "%s_se_wk2_6" % t: s26,
                            "%s_pretrend_p" % t: float(1 - stats.chi2.cdf(wald, 3)),
                            "%s_treated_mean_wk_minus1" % t: float(sub[(sub.etype == t) & (sub.k == -1)][y].mean())})
                for k in ks:
                    j = ix["D_%s_%+d" % (t, k)]
                    paths.append(dict(spec=label, outcome=y, etype=t, k=k, beta=float(b[j]), se=float(np.sqrt(V[j, j]))))
            if "rule_wk0_1" in out and "free_wk0_1" in out:
                w = np.zeros(len(b))
                for k in (0, 1):
                    w[ix["D_rule_%+d" % k]] += 0.5
                    w[ix["D_free_%+d" % k]] -= 0.5
                out["diff_rule_minus_free_wk0_1"] = float(w @ b)
                out["diff_se"] = float(np.sqrt(w @ V @ w))
                out["diff_p"] = float(2 * stats.norm.sf(abs(out["diff_rule_minus_free_wk0_1"] / out["diff_se"])))
            rows.append(out)
            es23.log("%s %s: %s" % (label, y, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items() if k.endswith(("wk0_1", "_p")) or k.startswith("n_")}))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "rule_timed_summary.csv"), index=False)
    pd.DataFrame(paths).to_csv(os.path.join(a.out, "coefs_rule_timed.csv"), index=False)


if __name__ == "__main__":
    main()
