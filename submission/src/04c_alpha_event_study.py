"""Phase 4, Checkpoint B option D: the price coefficient alpha from a monthly event study of publisher-timed discounts.

Team decision at Checkpoint B (18 Nov 2026): lead with the event study; estimate alpha quasi-experimentally from
publisher-timed discounts and plug it into the plain logit (lambda = 0, no nested logit was valid); report the
sale-calendar logit (option A, upper end) and the month-FE logit (option B, lower end) as the range.

Design (one stack per event month m):
  treated  = games whose clean publisher-timed spell (custom, no discount in the 14 days before) starts in month m,
             with no discount day in months m-3..m-1;
  controls = games with no discount day in months m-3..m+1;
  window   = months m-3..m+1 (k = -3..+1, k = -1 omitted); all five months need reviews > 0 (balanced; zeros dropped, A4).
  Baseline: only event months m where neither m nor m+1 contains platform-sale days. Robustness: all event months.
Outcomes: y = ln s_jt - ln s_0t (the logit left-hand side) and price_avg. With game x stack and month x stack FE,
  alpha = -(response of y) / (response of price): 2SLS of y on price, instruments treated x 1[k = 0] and
  treated x 1[k = +1], controls treated x 1[k = -3], treated x 1[k = -2]. SEs clustered by game.

Usage: uv run python -I 04c_alpha_event_study.py --panels output/panels_v2 --out output/demand/event_alpha
"""
import argparse
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS, IVGMM

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

spec = importlib.util.spec_from_file_location("demand", os.path.join(os.path.dirname(os.path.abspath(__file__)), "04_demand.py"))
dmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dmod)

K = [-3, -2, -1, 0, 1]
KREG = [k for k in K if k != -1]
OLIVE, RUST, GRAY = dmod.OLIVE, dmod.RUST, dmod.GRAY


def build_stacks(gm, sp, all_months):
    d = dmod.shares(gm, "nest_genre", 1.0, False)            # logit y; nest not used
    d["mp"] = pd.PeriodIndex(d.month, freq="M")
    sale_months = set(gm.loc[gm.sale_days_in_month > 0, "month"])
    disc = gm.set_index(["appid", "month"]).share_days_disc
    have_y = set(zip(d.appid, d.month))
    yv = d.set_index(["appid", "month"])[["y", "price_avg", "s"]]
    sp = sp[sp.custom & sp.clean].copy()
    sp["m"] = sp.start.dt.to_period("M")
    months = pd.period_range("2019-08", "2020-06", freq="M")
    games = gm.appid.unique()
    frames, info = [], []
    for m in months:
        win = [str(m + k) for k in K]
        if not all_months and (str(m) in sale_months or str(m + 1) in sale_months):
            continue
        ok_y = np.array([all((a, w) in have_y for w in win) for a in games])
        dwin = np.array([[disc.get((a, w), np.nan) for w in win] for a in games])
        pre_clean = (dwin[:, :3] == 0).all(axis=1)
        all_clean = (dwin == 0).all(axis=1)
        starters = set(sp.loc[sp.m == m, "appid"])
        tr = np.array([a in starters for a in games]) & pre_clean & ok_y
        co = all_clean & ok_y & ~tr
        units = np.r_[games[tr], games[co]]
        if tr.sum() == 0 or co.sum() == 0:
            continue
        rows = [(int(str(m).replace("-", "")), a, k, int(t), *yv.loc[(a, str(m + k))].values)
                for a, t in zip(units, np.r_[np.ones(tr.sum()), np.zeros(co.sum())]) for k in K]
        frames.append(pd.DataFrame(rows, columns=["stack", "appid", "k", "treated", "y", "price_avg", "s"]))
        info.append(dict(event_month=str(m), treated=int(tr.sum()), controls=int(co.sum())))
    return pd.concat(frames, ignore_index=True), info


def demean2(f, cols):
    M = f[cols].astype(float)
    su = f["stack"].astype(str) + "_" + f.appid.astype(str)
    sk = f["stack"].astype(str) + "_" + f.k.astype(str)
    return M - M.groupby(su.values).transform("mean") - M.groupby(sk.values).transform("mean") + M.groupby(f["stack"].values).transform("mean")


def estimate(f):
    f = f.copy()
    for k in KREG:
        f["D%+d" % k] = ((f.k == k) & (f.treated == 1)).astype(float)
    dcols = ["D%+d" % k for k in KREG]
    dm = demean2(f, ["y", "price_avg"] + dcols)
    cl = pd.Series(pd.factorize(f.appid)[0], index=f.index)
    out = {}
    for dep in ["y", "price_avg"]:                            # event-study paths: reduced form and first stage
        r = IV2SLS(dm[dep], dm[dcols], None, None).fit(cov_type="clustered", clusters=cl)
        out["path_" + dep] = pd.DataFrame({"k": KREG, "beta": r.params.values, "se": r.std_errors.values})
        R = np.zeros((2, len(dcols)))
        R[0, dcols.index("D-3")] = R[1, dcols.index("D-2")] = 1            # pre-trend: D-3 = D-2 = 0
        w = r.wald_test(restriction=R, value=np.zeros(2))
        out["pretrend_" + dep] = dict(stat=float(w.stat), p=float(w.pval), df=2)
    exog, inst = ["D-3", "D-2"], ["D+0", "D+1"]
    r = IV2SLS(dm.y, dm[exog], dm[["price_avg"]], dm[inst]).fit(cov_type="clustered", clusters=cl)
    g = IVGMM(dm.y, dm[exog], dm[["price_avg"]], dm[inst], weight_type="clustered", clusters=cl.values).fit(cov_type="clustered", clusters=cl)
    fs = r.first_stage.diagnostics
    out["alpha"] = dict(alpha=-float(r.params["price_avg"]), se=float(r.std_errors["price_avg"]),
                        ci_lo=-float(r.params["price_avg"]) - 1.96 * float(r.std_errors["price_avg"]),
                        ci_hi=-float(r.params["price_avg"]) + 1.96 * float(r.std_errors["price_avg"]),
                        first_stage_F=float(fs.loc["price_avg", "f.stat"]), partial_R2=float(fs.loc["price_avg", "partial.rsquared"]),
                        hansen_J=float(g.j_stat.stat), hansen_J_p=float(g.j_stat.pval),
                        n=int(r.nobs), n_stacks=int(f["stack"].nunique()), n_treated=int(f[f.treated == 1].groupby(["stack", "appid"]).ngroups),
                        n_controls=int(f[f.treated == 0].groupby(["stack", "appid"]).ngroups), n_games=int(f.appid.nunique()))
    return out


def range_fits(gm):
    """Option A (sale calendar as instrument: no sale_share control) and option B (month FE), logit, all 8 instruments, nest = genre."""
    out = {}
    for name, mfe, sale_ctrl in [("A_logit_sale_calendar", False, False), ("B_logit_month_fe", True, True)]:
        d = dmod.shares(gm, "nest_genre", 1.0, False)
        x = [v for v in dmod.X_VARS if sale_ctrl or v != "sale_share"]
        if mfe:
            x = [v for v in x if v not in ("december", "sale_share")]
            md = pd.get_dummies(d.month, prefix="m", drop_first=True).astype(float)
            d = pd.concat([d, md], axis=1)
            x += list(md.columns)
        Z = dmod.Z_SALE + [z + "_genre" for z in dmod.Z_RIVAL]
        d, dm = dmod.demean(d, ["y", "price_avg"] + x + Z)
        cl = pd.Series(pd.factorize(d.appid)[0], index=d.index)
        r = IV2SLS(dm.y, dm[x], dm[["price_avg"]], dm[Z]).fit(cov_type="clustered", clusters=cl)
        g = IVGMM(dm.y, dm[x], dm[["price_avg"]], dm[Z], weight_type="clustered", clusters=cl.values).fit(cov_type="clustered", clusters=cl)
        out[name] = dict(alpha=-float(r.params["price_avg"]), se=float(r.std_errors["price_avg"]),
                         first_stage_F=float(r.first_stage.diagnostics.loc["price_avg", "f.stat"]),
                         hansen_J=float(g.j_stat.stat), hansen_J_p=float(g.j_stat.pval), n=int(r.nobs),
                         month_fe=mfe, sale_share_control=sale_ctrl)
    return out


def elasticities(gm, alphas):
    d = dmod.shares(gm, "nest_genre", 1.0, False)
    rows = []
    for name, a in alphas.items():
        e = -a * d.price_avg * (1 - d.s)
        rows.append(pd.DataFrame({"appid": d.appid, "month": d.month, "option": name, "alpha": a, "price_avg": d.price_avg,
                                  "list_price": d.list_price, "s": d.s, "elasticity": e, "nest_genre": d.nest_genre,
                                  "nest_tag": d.nest_tag, "age_bin": d.age_bin.astype(str), "price_tier": d.price_tier.astype(str)}))
    return pd.concat(rows, ignore_index=True)


def fig_paths(res, path):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9))
    for ax, dep, col, lab, ylab in [(axes[0], "price_avg", RUST, "Monthly average price", "Price vs. controls (USD)"),
                                    (axes[1], "y", OLIVE, "Monthly reviews (log share)", "Log reviews vs. controls")]:
        t = pd.concat([res["path_" + dep], pd.DataFrame({"k": [-1], "beta": [0.0], "se": [0.0]})]).sort_values("k")
        ax.axhline(0, color=GRAY, lw=0.8)
        ax.axvline(-0.5, color=GRAY, lw=0.8, ls=":")
        ax.vlines(t.k, t.beta - 1.96 * t.se, t.beta + 1.96 * t.se, color=col, lw=2)
        ax.plot(t.k, t.beta, color=col, lw=1.2, alpha=0.6)
        ax.scatter(t.k, t.beta, s=34, color=col, edgecolor="white", linewidth=1.2, zorder=3)
        ax.set_xticks(K, ["%+d" % k if k else "0" for k in K])
        ax.set_xlabel("Months since discount starts")
        ax.set_ylabel(ylab)
        ax.annotate(lab, (0.02, 0.97), xycoords="axes fraction", va="top", ha="left", color=col, fontsize=9, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panels", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "headline.json")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    gm, _ = dmod.load(a.panels)
    sp = pd.read_parquet(os.path.join(a.panels, "spells.parquet"))
    S = {}
    for label, allm in [("baseline_sale_free_months", False), ("robustness_all_months", True)]:
        f, info = build_stacks(gm, sp, allm)
        res = estimate(f)
        S[label] = dict(stacks=info, alpha=res["alpha"], pretrend_reviews=res["pretrend_y"], pretrend_price=res["pretrend_price_avg"],
                        path_reviews=res["path_y"].to_dict("records"), path_price=res["path_price_avg"].to_dict("records"))
        res["path_y"].to_csv(os.path.join(a.out, "coefs_reviews_%s.csv" % label), index=False)
        res["path_price_avg"].to_csv(os.path.join(a.out, "coefs_price_%s.csv" % label), index=False)
        if not allm:
            fig_paths(res, os.path.join(a.out, "figures", "fig_alpha_event_study.png"))
        print(label, json.dumps(res["alpha"]), "pre-trend p (reviews, price):", res["pretrend_y"]["p"], res["pretrend_price_avg"]["p"], flush=True)
    rng = range_fits(gm)
    S["range"] = rng
    alphas = {"D_event_study": S["baseline_sale_free_months"]["alpha"]["alpha"],
              "A_logit_sale_calendar": rng["A_logit_sale_calendar"]["alpha"],
              "B_logit_month_fe": rng["B_logit_month_fe"]["alpha"]}
    el = elasticities(gm, alphas)
    el.to_parquet(os.path.join(a.out, "elasticities_headline.parquet"), index=False)
    S["elasticity_summary"] = {k: dict(alpha=v, median=float(el[el.option == k].elasticity.median()),
                                       mean=float(el[el.option == k].elasticity.mean()),
                                       p10=float(el[el.option == k].elasticity.quantile(.1)),
                                       p90=float(el[el.option == k].elasticity.quantile(.9)),
                                       share_elastic=float((el[el.option == k].elasticity < -1).mean()))
                               for k, v in alphas.items()}
    rows = []
    for k in alphas:
        e = el[el.option == k]
        for dim in ["nest_genre", "nest_tag", "age_bin", "price_tier"]:
            for g, sub in e.groupby(dim):
                rows.append(dict(option=k, dimension=dim, group=g, n=len(sub), median=sub.elasticity.median(),
                                 p25=sub.elasticity.quantile(.25), p75=sub.elasticity.quantile(.75)))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "elasticities_headline_by_group.csv"), index=False)
    S["headline"] = dict(model="plain logit (lambda = 0) with game FE", alpha_source="D_event_study (baseline_sale_free_months)",
                         alpha=alphas["D_event_study"], alpha_se=S["baseline_sale_free_months"]["alpha"]["se"], lam=0.0,
                         range=dict(upper=dict(option="A_logit_sale_calendar", alpha=alphas["A_logit_sale_calendar"]),
                                    lower=dict(option="B_logit_month_fe", alpha=alphas["B_logit_month_fe"])))
    json.dump(S, open(os.path.join(a.out, "headline.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in S.items() if k in ("range", "elasticity_summary", "headline")}, indent=1))


if __name__ == "__main__":
    main()
