"""NESTED_LOGIT_RUNBOOK.md P1/N1: copy of 04_demand.py (Iteration 1, unchanged in substance) with options whose
defaults reproduce Iteration 1 exactly:
  --gm-file / --spells-file  panel files (default <panels>/game_month.parquet, <panels>/spells.parquet)
  --sample COL               keep rows with COL == True (default: all rows)
  --period FROM..TO          keep months in [FROM, TO] (default: all months in the panel)
  --nests genre,tag          nest definitions to run (default both; the wide sample has genre nests only)
  --age0-month YYYY-MM       month at which the pre-determined age instrument is measured (default 2019-05)
  --run LABEL                adds a `run` column to results_table.csv (default: no column, as Iteration 1)
  --use-suffix SFX           copy columns ending in SFX (e.g. _wide) to the unsuffixed names (default: none)
Usage: uv run python -I nl_01_demand_iter1spec.py --panels output/panels_v2 --out output/nested_logit/_repro_check

Original docstring of 04_demand.py follows.

Phase 4: logit / nested logit demand with game fixed effects and IV (runbook section 5).

Model (Berry 1994):  ln s_jt - ln s_0t = x_jt b - alpha p_jt + lambda ln s_{j|g,t} + mu_j + xi_jt
  s_jt = q_jt / M_t (q = monthly reviews), s_0t = 1 - sum_j s_jt, s_{j|g,t} = s_jt / sum_{k in g} s_kt.
  Game FE: every variable is demeaned within game, then IV on the demeaned data (Class 20 lab approach).
  x = log(1 + age_months), cum_score_prev, December dummy, sale_share (share of the month's days in a platform sale).
Endogenous: p_jt (and ln s_{j|g,t} in nested logit).
Instruments (Checkpoint A: cool-down eligibility NOT used):
  1. sale_share x pre-determined characteristics: log(1 + age at 2019-05), typical depth of the game's spells
     that started before the month (0 if none), and an indicator for "no spell before the month".
  3. rival characteristics within nest x month (other publishers): count, count on discount, sum and mean of
     cum_score_prev, mean age.
Specs: (a) OLS logit, (b) 2SLS logit, (c) 2SLS nested logit, (d) GMM nested logit, (e) (c) + month FE,
  (f) (c) with M x 0.5 and x 2, (g) (c) to Feb 2020, (h) (c) with zero months kept at 0.5 reviews.
Every spec except (a) is run under both nest definitions (A2); the rival instruments follow the nest definition.

Usage: uv run python -I 04_demand.py --panels output/panels_v2 --out output/demand
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS, IVGMM

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OLIVE, RUST, SAGE, SALMON, GRAY = "#636e4f", "#993f2a", "#a3ae8d", "#d1725c", "#999999"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#cccccc", "axes.grid": True,
                     "grid.color": "#eeeeee", "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.spines.top": False,
                     "axes.spines.right": False, "xtick.color": "#666666", "ytick.color": "#666666",
                     "axes.labelcolor": "#666666", "figure.facecolor": "white", "axes.facecolor": "white",
                     "savefig.dpi": 200, "savefig.bbox": "tight"})

X_VARS = ["log_age", "cum_score_prev", "december", "sale_share"]
Z_SALE = ["z_sale_x_logage0", "z_sale_x_typdepth", "z_sale_x_noprev"]
Z_RIVAL = ["n_rivals", "n_rivals_disc", "rival_score_sum", "rival_score_mean", "rival_age_mean"]
PSEUDO = 0.5
PRE_COVID_END = "2020-02"
AGE_BINS, AGE_LABELS = [-1, 12, 36, 1e9], ["<1 year", "1-3 years", ">3 years"]
PRICE_BINS, PRICE_LABELS = [0, 10, 20, 30, 1e9], ["<$10", "$10-20", "$20-30", "$30+"]

T0 = time.time()


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


# ---------------------------------------------------------------- data
def load(panels, gm_file=None, spells_file=None, age0="2019-05", sample=None, period=None, use_suffix=None):
    gm = pd.read_parquet(gm_file or os.path.join(panels, "game_month.parquet"))
    sp = pd.read_parquet(spells_file or os.path.join(panels, "spells.parquet"), columns=["appid", "start", "depth"])
    if sample:
        gm = gm[gm[sample].astype(bool)].copy()
    if use_suffix:                     # sample-specific columns of the nl_03 panel, e.g. n_rivals_genre_wide
        for c in [c for c in gm.columns if c.endswith(use_suffix)]:
            gm[c[:-len(use_suffix)]] = gm[c]
    if period:
        lo, hi = period.split("..")
        gm = gm[(gm.month.astype(str) >= lo) & (gm.month.astype(str) <= hi)].copy()
    gm["mstart"] = pd.PeriodIndex(gm.month, freq="M").start_time
    # typical depth of spells that started before the month
    sp = sp.sort_values(["appid", "start"])
    sp["cum_depth"] = sp.groupby("appid").depth.cumsum()
    sp["cum_n"] = sp.groupby("appid").cumcount() + 1
    g = gm[["appid", "mstart"]].reset_index().sort_values("mstart")
    s2 = sp.rename(columns={"start": "key"}).sort_values("key")
    s2["key"] = s2.key + pd.Timedelta(days=1)            # spell started strictly before the month start
    g = pd.merge_asof(g, s2[["appid", "key", "cum_depth", "cum_n"]], left_on="mstart", right_on="key", by="appid", direction="backward")
    g = g.set_index("index").reindex(gm.index)
    gm["typdepth_prev"] = (g.cum_depth / g.cum_n).fillna(0) / 100
    gm["noprev"] = g.cum_n.isna().astype(float)
    # age at the start of the sample (2019-05): the same for every month of a game
    since = (pd.PeriodIndex(gm.month, freq="M") - pd.Period(age0, "M")).map(lambda o: o.n)
    gm["log_age0"] = np.log1p((gm.age_months.astype(float) - np.asarray(since)).clip(lower=0))
    gm["log_age"] = np.log1p(gm.age_months.astype(float).clip(lower=0))
    gm["december"] = (gm.month.str.slice(5, 7) == "12").astype(float)
    gm["days_in_month"] = pd.PeriodIndex(gm.month, freq="M").days_in_month
    gm["sale_share"] = gm.sale_days_in_month / gm.days_in_month
    gm["z_sale_x_logage0"] = gm.sale_share * gm.log_age0
    gm["z_sale_x_typdepth"] = gm.sale_share * gm.typdepth_prev
    gm["z_sale_x_noprev"] = gm.sale_share * gm.noprev
    gm["age_bin"] = pd.cut(gm.age_months.astype(float), AGE_BINS, labels=AGE_LABELS)
    gm["price_tier"] = pd.cut(gm.list_price, PRICE_BINS, labels=PRICE_LABELS, right=False)
    n0 = len(gm)
    gm = gm[gm.age_months.notna() & gm.cum_score_prev.notna() & (gm.price_avg > 0)].copy()
    return gm, n0 - len(gm)


def shares(d, nest_col, m_factor, pseudo):
    d = d.copy()
    d["q"] = d.q_reviews + (PSEUDO if pseudo else 0.0)
    d = d[d.q > 0].copy()
    d["M"] = d.market_size * m_factor
    d["s"] = d.q / d.M
    d["s0"] = 1 - d.groupby("month").s.transform("sum")
    d["s_g"] = d.s / d.groupby([nest_col, "month"]).s.transform("sum")
    d["y"] = np.log(d.s) - np.log(d.s0)
    d["ln_sjg"] = np.log(d.s_g)
    return d


def demean(d, cols):
    """Within-game demeaning; drops games with a single observation (no within variation)."""
    n = d.groupby("appid").appid.transform("size")
    d = d[n > 1].copy()
    out = d[cols] - d.groupby("appid")[cols].transform("mean")
    return d, out


# ---------------------------------------------------------------- specs
def specs(nests=("genre", "tag")):
    S = [dict(name="a_ols_logit", label="(a) OLS logit", est="ols", nested=False, nest="genre")]
    for nd in nests:
        S += [dict(name="b_2sls_logit_%s" % nd, label="(b) 2SLS logit", est="2sls", nested=False, nest=nd),
              dict(name="c_2sls_nl_%s" % nd, label="(c) 2SLS nested logit", est="2sls", nested=True, nest=nd),
              dict(name="d_gmm_nl_%s" % nd, label="(d) GMM nested logit", est="gmm", nested=True, nest=nd),
              dict(name="e_2sls_nl_monthfe_%s" % nd, label="(e) (c) + month FE", est="2sls", nested=True, nest=nd, month_fe=True),
              dict(name="f_2sls_nl_M0.5_%s" % nd, label="(f) (c), M x 0.5", est="2sls", nested=True, nest=nd, m=0.5),
              dict(name="f_2sls_nl_M2_%s" % nd, label="(f) (c), M x 2", est="2sls", nested=True, nest=nd, m=2.0),
              dict(name="g_2sls_nl_precovid_%s" % nd, label="(g) (c), to Feb 2020", est="2sls", nested=True, nest=nd, precovid=True),
              dict(name="h_2sls_nl_pseudo_%s" % nd, label="(h) (c), zeros as 0.5", est="2sls", nested=True, nest=nd, pseudo=True)]
    return S


def run_spec(gm, sp, sample_label="2019-05..2020-07"):
    nest_col = "nest_" + sp["nest"]
    zr = [z + "_" + sp["nest"] for z in Z_RIVAL]
    d = gm if not sp.get("precovid") else gm[gm.month <= PRE_COVID_END]
    d = shares(d, nest_col, sp.get("m", 1.0), sp.get("pseudo", False))
    x = list(X_VARS)
    if sp.get("month_fe"):
        x = [v for v in x if v not in ("december", "sale_share")]          # absorbed by month FE
        md = pd.get_dummies(d.month, prefix="m", drop_first=True).astype(float)
        d = pd.concat([d, md], axis=1)
        x += list(md.columns)
    endog = ["price_avg"] + (["ln_sjg"] if sp["nested"] else [])
    Z = Z_SALE + zr
    d, dm = demean(d, ["y"] + x + endog + Z)
    clusters = pd.Series(pd.factorize(d.appid)[0], index=d.index)
    if sp["est"] == "ols":
        res = IV2SLS(dm.y, dm[x + endog], None, None).fit(cov_type="clustered", clusters=clusters)
        fs, j = None, None
    elif sp["est"] == "2sls":
        res = IV2SLS(dm.y, dm[x], dm[endog], dm[Z]).fit(cov_type="clustered", clusters=clusters)
        fs = res.first_stage.diagnostics
        g = IVGMM(dm.y, dm[x], dm[endog], dm[Z], weight_type="clustered", clusters=clusters.values).fit(cov_type="clustered", clusters=clusters)
        j = g.j_stat
    else:
        res = IVGMM(dm.y, dm[x], dm[endog], dm[Z], weight_type="clustered", clusters=clusters.values).fit(cov_type="clustered", clusters=clusters)
        fs = IV2SLS(dm.y, dm[x], dm[endog], dm[Z]).fit(cov_type="clustered", clusters=clusters).first_stage.diagnostics
        j = res.j_stat
    alpha = -float(res.params["price_avg"])
    alpha_se = float(res.std_errors["price_avg"])
    lam = float(res.params["ln_sjg"]) if sp["nested"] else 0.0
    lam_se = float(res.std_errors["ln_sjg"]) if sp["nested"] else 0.0
    valid = (alpha > 0) and (0 <= lam < 1)
    # elasticities on the estimation sample (original, not demeaned, values)
    e = -alpha * d.price_avg * (1 / (1 - lam) - lam / (1 - lam) * d.s_g - d.s) if lam < 1 else pd.Series(np.nan, index=d.index)
    el = pd.DataFrame({"appid": d.appid, "month": d.month, "spec": sp["name"], "price_avg": d.price_avg, "s": d.s, "s_g": d.s_g,
                       "elasticity": e, "nest_genre": d.nest_genre, "nest_tag": d.nest_tag if "nest_tag" in d else None, "age_bin": d.age_bin.astype(str),
                       "price_tier": d.price_tier.astype(str)})
    r = dict(spec=sp["name"], label=sp["label"], estimator=sp["est"], nested=sp["nested"], nest_def=sp["nest"],
             month_fe=bool(sp.get("month_fe")), m_factor=sp.get("m", 1.0), sample=("pre-COVID" if sp.get("precovid") else sample_label),
             zeros=("0.5 pseudo-count" if sp.get("pseudo") else "dropped"),
             n=int(res.nobs), n_games=int(d.appid.nunique()), alpha=alpha, alpha_se=alpha_se, **{"lambda": lam}, lambda_se=lam_se,
             valid=bool(valid), instruments=(Z if sp["est"] != "ols" else []),
             coefs={k: float(v) for k, v in res.params.items() if not k.startswith("m_")},
             ses={k: float(v) for k, v in res.std_errors.items() if not k.startswith("m_")},
             elasticity_mean=float(e.mean()), elasticity_median=float(e.median()),
             elasticity_p10=float(e.quantile(.1)), elasticity_p90=float(e.quantile(.9)),
             share_elastic=float((e < -1).mean()))
    if fs is not None:
        for v in endog:
            r["fs_%s_F" % v] = float(fs.loc[v, "f.stat"])
            r["fs_%s_partialR2" % v] = float(fs.loc[v, "partial.rsquared"])
            r["fs_%s_sheaR2" % v] = float(fs.loc[v, "shea.rsquared"])
    if j is not None:
        r["hansen_J"], r["hansen_J_p"], r["hansen_J_df"] = float(j.stat), float(j.pval), int(len(Z) - len(endog))
    return r, el, (d, dm, x, endog, Z, clusters)


# ---------------------------------------------------------------- cross-check with the review response to discounts
def crosscheck(gm, results):
    d = gm.copy()
    d["lq"] = np.log(d.q_reviews + PSEUDO)
    d["disc_int"] = d.share_days_disc * d.max_depth / 100           # 1 = a full month at 100% off
    md = pd.get_dummies(d.month, prefix="m", drop_first=True).astype(float)
    d = pd.concat([d, md], axis=1)
    cols = ["lq", "disc_int"] + list(md.columns)
    d, dm = demean(d, cols)
    cl = pd.Series(pd.factorize(d.appid)[0], index=d.index)
    r = IV2SLS(dm.lq, dm[["disc_int"] + list(md.columns)], None, None).fit(cov_type="clustered", clusters=cl)
    theta = float(r.params["disc_int"])
    out = dict(review_response=dict(theta=theta, se=float(r.std_errors["disc_int"]),
                                    note="within-game, month FE: log(reviews + 0.5) on share_days_disc x depth; descriptive (discount timing is endogenous)",
                                    implied_pct_50off_full_month=100 * (np.exp(0.5 * theta) - 1)))
    p_med = float(gm.list_price.median())
    out["median_list_price"] = p_med
    out["model_implied_pct_50off_full_month"] = {}
    for k, v in results.items():
        if v["valid"]:
            # own-share response to a 50% price cut, small-share approximation: d ln s = alpha/(1-lambda) * 0.5 p
            out["model_implied_pct_50off_full_month"][k] = 100 * (np.exp(v["alpha"] / (1 - v["lambda"]) * 0.5 * p_med) - 1)
    return out


# ---------------------------------------------------------------- figures
def fig_first_stage(cache, path):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0))
    for ax, (name, col, lab) in zip(axes, [("c_2sls_nl_genre", OLIVE, "Nest = genre"), ("c_2sls_nl_tag", RUST, "Nest = user tag")]):
        d, dm, x, endog, Z, cl = cache[name]
        Xf = dm[x + Z].values
        b, *_ = np.linalg.lstsq(Xf, dm.price_avg.values, rcond=None)
        xb = dm[Z].values @ b[len(x):]                    # instrument part of the first-stage fit
        # partial out x from price for the y-axis
        bx, *_ = np.linalg.lstsq(dm[x].values, dm.price_avg.values, rcond=None)
        py = dm.price_avg.values - dm[x].values @ bx
        q = pd.qcut(xb, 20, labels=False, duplicates="drop")
        bs = pd.DataFrame({"x": xb, "y": py, "q": q}).groupby("q").mean()
        ax.axhline(0, color=GRAY, lw=0.8)
        ax.scatter(bs.x, bs.y, s=24, color=col, edgecolor="white", linewidth=1, zorder=3)
        ax.annotate(lab, (0.02, 0.97), xycoords="axes fraction", va="top", ha="left", color=col, fontsize=9, fontweight="bold")
        ax.set_xlabel("Instrument-predicted price change (USD, within game)")
    axes[0].set_ylabel("Price change (USD, within game, x partialled out)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_elasticity_dist(el, names, path):
    fig, axes = plt.subplots(1, len(names), figsize=(7.2, 2.8), sharey=True)
    for ax, (name, col, lab) in zip(np.atleast_1d(axes), names):
        e = el[el.spec == name].elasticity.dropna()
        lo, hi = np.quantile(e, [0.005, 0.995])
        ax.hist(e.clip(lo, hi), bins=50, color=col, edgecolor="white", linewidth=0.6)
        ax.axvline(-1, color=GRAY, lw=0.8, ls="--")
        ax.axvline(e.median(), color="#333333", lw=1)
        ax.annotate("median %.2f" % e.median(), (e.median(), ax.get_ylim()[1]), xytext=(4, -4), textcoords="offset points",
                    va="top", fontsize=8, color="#333333")
        ax.annotate("unit elastic", (-1, 0), xytext=(4, 4), textcoords="offset points", fontsize=7.5, color="#737373", style="italic")
        ax.annotate(lab, (0.02, 0.97), xycoords="axes fraction", va="top", ha="left", color=col, fontsize=9, fontweight="bold")
        ax.set_xlabel("Own-price elasticity")
    np.atleast_1d(axes)[0].set_ylabel("Game-months")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_elasticity_nest(el, path):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), sharex=True)
    for ax, (name, nc, col, lab) in zip(axes, [("c_2sls_nl_genre", "nest_genre", OLIVE, "Nest = genre"),
                                               ("c_2sls_nl_tag", "nest_tag", RUST, "Nest = user tag")]):
        e = el[el.spec == name]
        g = e.groupby(nc).elasticity.quantile([.25, .5, .75]).unstack().sort_values(0.5)
        y = np.arange(len(g))
        ax.axvline(-1, color=GRAY, lw=0.8, ls="--")
        ax.hlines(y, g[0.25], g[0.75], color=col, lw=2)
        ax.scatter(g[0.5], y, s=30, color=col, edgecolor="white", linewidth=1.2, zorder=3)
        ax.set_yticks(y, g.index)
        ax.annotate(lab, (0.02, 1.01), xycoords="axes fraction", va="bottom", ha="left", color=col, fontsize=9, fontweight="bold")
        ax.set_xlabel("Own-price elasticity (median, 25th-75th pct.)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--gm-file")
    ap.add_argument("--spells-file")
    ap.add_argument("--sample")
    ap.add_argument("--period")
    ap.add_argument("--nests", default="genre,tag")
    ap.add_argument("--age0-month", default="2019-05")
    ap.add_argument("--run")
    ap.add_argument("--use-suffix", help="copy columns ending in this suffix to the name without it (nl_03 panel)")
    a = ap.parse_args()
    nests = tuple(a.nests.split(","))
    sample_label = a.period if a.period else "2019-05..2020-07"
    if os.path.exists(os.path.join(a.out, "results_table.csv")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    gm, n_drop = load(a.panels, a.gm_file, a.spells_file, a.age0_month, a.sample, a.period, a.use_suffix)
    log("game_month: %d rows usable (%d dropped: missing age or earlier reviews)" % (len(gm), n_drop))
    results, els, cache = {}, [], {}
    for sp in specs(nests):
        r, el, c = run_spec(gm, sp, sample_label)
        results[sp["name"]] = r
        els.append(el)
        if sp["name"].startswith("c_"):
            cache[sp["name"]] = c
        json.dump(r, open(os.path.join(a.out, "results_%s.json" % sp["name"]), "w"), indent=1)
        log("%-26s alpha %.4f (%.4f)  lambda %.3f (%.3f)  valid %s  N %d  med e %.2f  F_p %s  J_p %s" % (
            sp["name"], r["alpha"], r["alpha_se"], r["lambda"], r["lambda_se"], r["valid"], r["n"], r["elasticity_median"],
            "%.1f" % r["fs_price_avg_F"] if "fs_price_avg_F" in r else "-", "%.3f" % r["hansen_J_p"] if "hansen_J_p" in r else "-"))
    el = pd.concat(els, ignore_index=True)
    el.to_parquet(os.path.join(a.out, "elasticities.parquet"), index=False)
    tab = pd.DataFrame([{k: v for k, v in r.items() if k not in ("coefs", "ses", "instruments")} |
                        {"b_" + k: v for k, v in r["coefs"].items()} | {"se_" + k: v for k, v in r["ses"].items()}
                        for r in results.values()])
    if a.run:
        tab.insert(0, "run", a.run)
    tab.to_csv(os.path.join(a.out, "results_table.csv"), index=False)
    # elasticity summaries by nest, age bin and price tier
    rows = []
    for name in results:
        e = el[el.spec == name]
        for dim in [c for c in ["nest_genre", "nest_tag", "age_bin", "price_tier"] if e[c].notna().any()]:
            for g, sub in e.groupby(dim):
                rows.append(dict(spec=name, dimension=dim, group=g, n=len(sub), mean=sub.elasticity.mean(),
                                 median=sub.elasticity.median(), p25=sub.elasticity.quantile(.25), p75=sub.elasticity.quantile(.75)))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "elasticities_by_group.csv"), index=False)
    cc = crosscheck(gm, results)
    json.dump(cc, open(os.path.join(a.out, "crosscheck.json"), "w"), indent=1)
    if set(nests) == {"genre", "tag"}:
        fig_first_stage(cache, os.path.join(a.out, "figures", "fig_first_stage.png"))
        fig_elasticity_dist(el, [("c_2sls_nl_genre", OLIVE, "Nest = genre"), ("c_2sls_nl_tag", RUST, "Nest = user tag")],
                            os.path.join(a.out, "figures", "fig_elasticity_distribution.png"))
        fig_elasticity_nest(el, os.path.join(a.out, "figures", "fig_elasticity_by_nest.png"))
    else:
        log("figures skipped: they compare both nest definitions")
    log("done")
    print(json.dumps(cc, indent=1))


if __name__ == "__main__":
    main()
