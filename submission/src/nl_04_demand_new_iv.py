"""NESTED_LOGIT_RUNBOOK.md N2: nested logit with new instruments (pre-registered in DECISIONS_NL.md).

  ln q_jt = x_jt b - alpha p_jt + lambda ln s(j|g,t) + mu_j + tau_t (+ nest x year) + xi_jt
  (with month FE, ln s_j - ln s_0 = ln q_j - ln M_t - ln s_0t, so ln q is equivalent)
x = log(1 + age), cum_score_prev (Iteration 1 controls; December and sale_share are absorbed by month FE).
Endogenous: price (dollar price or log price: co-primary) and ln s(j|g).
Instrument sets: B1 z_constrained_post | z_entry_t, z_entry_6m; B2 = B1 + z_rivals_constrained_post;
B3 = B2 + Iteration 1 rival characteristics (5).
Fixed effects removed by alternating projections (tol 1e-10, nl_common.demean_fe) after dropping singletons;
2SLS without a constant, SEs clustered by game with linearmodels' small-sample correction (debiased=True:
(N-1)/(N-K) x G/(G-1), K = included regressors; the absorbed game FE are nested in the clusters and not
counted, month FE not counted either: ~94 of ~150k observations). Hansen J from 2-step GMM with clustered weights.
SW conditional F per endogenous variable (nl_common.sw_fstats) plus linearmodels' partial F.

Outputs: output/nested_logit/n2/results.csv, reduced_forms.csv, first_stages.csv.

Example:
  sbatch --job-name=nl_n2 --mem=32G --time=02:00:00 run_py.sbatch nl_04_demand_new_iv.py
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nl_common import demean_fe, drop_singletons, sw_fstats, fit_iv, validity  # noqa: E402

RIVAL5 = ["n_rivals", "n_rivals_disc", "rival_score_sum", "rival_score_mean", "rival_age_mean"]
T0 = time.time()


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


def runs():
    R = []
    base = dict(sample="wide", nest="genre", period=("2019-01", "2026-10"), drop=None, fe="game+month")
    variants = [("main", {}),
                ("cooldown_window", dict(period=("2021-03", "2023-03"), drop=("2022-03", "2022-03"))),
                ("mendeley_genre", dict(sample="mendeley")),
                ("mendeley_tag", dict(sample="mendeley", nest="tag")),
                ("nest_x_year_fe", dict(fe="game+month+nestyear")),
                ("drop_covid", dict(drop=("2020-03", "2020-12")))]
    for vname, v in variants:
        for iv in ("B1", "B2", "B3"):
            for price in ("dollar", "log"):
                R.append(dict(base, **v, run=vname, ivset=iv, price=price))
    return R


def prep(D, r):
    smp, nst = r["sample"], r["nest"]
    sfx = "_%s_%s" % (nst, smp)
    d = D[D["in_" + smp] & (D.q_reviews > 0) & D.age_months.notna() & D.cum_score_prev.notna()].copy()
    d = d[(d.month >= r["period"][0]) & (d.month <= r["period"][1])]
    if r["drop"]:
        d = d[~d.month.between(*r["drop"])]
    d["y"] = np.log(d.q_reviews)
    d["price"] = d.price_avg if r["price"] == "dollar" else np.log(d.price_avg)
    d["ln_sjg"] = np.log(d["s_jg" + sfx])
    d["log_age"] = np.log1p(d.age_months.astype(float))
    d["z_entry_t"] = d["z_entry_t" + sfx]
    d["z_entry_6m"] = d["z_entry_6m" + sfx]
    d["z_rivals_constrained_post"] = d["z_rivals_constrained_post" + sfx]
    for c in RIVAL5:
        d[c] = d["%s_%s_%s" % (c, nst, smp)]
    nest_col = "nest_genre" if nst == "genre" else "nest_tag"
    d["nestyear"] = d[nest_col].astype(str) + "_" + d.month.str.slice(0, 4)
    Z = ["z_constrained_post", "z_entry_t", "z_entry_6m"]
    if r["ivset"] in ("B2", "B3"):
        Z.append("z_rivals_constrained_post")
    if r["ivset"] == "B3":
        Z += RIVAL5
    x = ["log_age", "cum_score_prev"]
    endog = ["price", "ln_sjg"]
    cols = ["y"] + x + endog + Z
    d = d.dropna(subset=cols)
    fe_cols = ["appid", "month"] + (["nestyear"] if "nestyear" in r["fe"] else [])
    d, n_single = drop_singletons(d, fe_cols)
    fes = [pd.factorize(d[c])[0] for c in fe_cols]
    M, iters = demean_fe(d[cols].to_numpy(float), fes)
    dm = pd.DataFrame(M, columns=cols, index=d.index)
    # drop instruments with no variation left after the FE (e.g. constant within the window)
    Z = [z for z in Z if dm[z].std() > 1e-12]
    return d, dm, x, endog, Z, n_single, iters


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panel", default="output/nested_logit/panel/demand_month.parquet")
    ap.add_argument("--out", default="output/nested_logit/n2")
    ap.add_argument("--only", help="comma list of run names (test)")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "results.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(a.out, exist_ok=True)
    D = pd.read_parquet(a.panel)
    rows, rfs, fss = [], [], []
    for r in runs():
        if a.only and r["run"] not in a.only.split(","):
            continue
        tag = "%s|%s|%s" % (r["run"], r["ivset"], r["price"])
        d, dm, x, endog, Z, n_single, iters = prep(D, r)
        cl = pd.Series(pd.factorize(d.appid)[0], index=d.index)
        res, fs, j = fit_iv(dm, "y", x, endog, Z, cl)
        sw = sw_fstats(dm, x, endog, Z, cl)
        alpha, alpha_se = -float(res.params["price"]), float(res.std_errors["price"])
        lam, lam_se = float(res.params["ln_sjg"]), float(res.std_errors["ln_sjg"])
        v = validity(alpha, alpha_se, lam, lam_se, sw)
        row = dict(run=r["run"], ivset=r["ivset"], price=r["price"], sample=r["sample"], nest=r["nest"],
                   period="%s..%s" % r["period"], dropped_months=("%s..%s" % r["drop"]) if r["drop"] else "", fe=r["fe"],
                   n=int(res.nobs), n_games=int(d.appid.nunique()), n_months=int(d.month.nunique()),
                   singletons_dropped=int(n_single), ap_iterations=int(iters), instruments="|".join(Z),
                   alpha=alpha, alpha_se=alpha_se, alpha_lo=alpha - 1.96 * alpha_se, alpha_hi=alpha + 1.96 * alpha_se,
                   **{"lambda": lam}, lambda_se=lam_se, lambda_lo=lam - 1.96 * lam_se, lambda_hi=lam + 1.96 * lam_se,
                   sw_F_price=sw["price"]["sw_F"], sw_F_ln_sjg=sw["ln_sjg"]["sw_F"],
                   partial_F_price=float(fs.loc["price", "f.stat"]), partial_F_ln_sjg=float(fs.loc["ln_sjg", "f.stat"]),
                   shea_R2_price=float(fs.loc["price", "shea.rsquared"]), shea_R2_ln_sjg=float(fs.loc["ln_sjg", "shea.rsquared"]),
                   hansen_J=float(j.stat) if j is not None else np.nan, hansen_J_p=float(j.pval) if j is not None else np.nan,
                   hansen_J_df=len(Z) - len(endog), **v,
                   b_log_age=float(res.params["log_age"]), b_cum_score_prev=float(res.params["cum_score_prev"]))
        rows.append(row)
        # reduced forms and first stages (each on x + Z, clustered)
        for dep in ["y"] + endog:
            o = IV2SLS(dm[dep], dm[x + Z], None, None).fit(cov_type="clustered", clusters=cl, debiased=True)
            for z in Z:
                (rfs if dep == "y" else fss).append(dict(run=r["run"], ivset=r["ivset"], price=r["price"], dep=dep, instrument=z,
                                                         coef=float(o.params[z]), se=float(o.std_errors[z]), t=float(o.tstats[z])))
        log("%-34s N %7d  alpha %8.4f (%.4f)  lambda %6.3f (%.3f)  SW F %.1f / %.1f  J p %s  valid %s" % (
            tag, row["n"], alpha, alpha_se, lam, lam_se, row["sw_F_price"], row["sw_F_ln_sjg"],
            "%.3f" % row["hansen_J_p"] if j is not None else "-", v["valid"]))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "results.csv"), index=False)
    pd.DataFrame(rfs).to_csv(os.path.join(a.out, "reduced_forms.csv"), index=False)
    pd.DataFrame(fss).to_csv(os.path.join(a.out, "first_stages.csv"), index=False)
    json.dump({"note": "pre-registered in DECISIONS_NL.md; every run reported", "n_runs": len(rows),
               "n_valid": int(sum(r["valid"] for r in rows))}, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    log("done: %d runs, %d valid" % (len(rows), sum(r["valid"] for r in rows)))


if __name__ == "__main__":
    main()
