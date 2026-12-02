"""NESTED_LOGIT_RUNBOOK.md N4: what the N1-N3 estimates imply.

For every VALID specification (DECISIONS_NL.md criteria: alpha > 0 with CI excluding 0; 0 <= lambda < 1; first-stage
F >= 10 per endogenous variable: SW F for N2, linearmodels partial F for N1 (Iteration 1 code has no SW F), the
2SLS first stage for N3 variant 4) plus two plain logits (lambda = 0) with X6's alpha (dollar 0.152; log 3.65):
  1. own-price elasticity per game-month (wide sample, genre nest, 2019-2026):
       dollar: e = -alpha p [1 - lambda s(j|g) - (1-lambda) s_j] / (1-lambda);  log price: -alpha [...] / (1-lambda)
  2. revenue-maximising price (dollar specs only; with log price and |e| > 1 there is no interior optimum):
       p* = (1-lambda) / (alpha [1 - lambda s(j|g) - (1-lambda) s_j]); share of games with p* more than 5% from
       (1-lambda)/alpha; p* outside the game's observed 2019-2026 price range flagged as extrapolation.
  3. diversion to genre rivals: share of the buyers j gains from a small price cut ($0.01, or 0.1% for log price)
     who come from same-genre games, computed with the nested-logit share function holding delta fixed.
  4. within-support counterfactuals for game-months with a clean custom discount start (N3 treated months):
     depth -20/-10/+10/+20 points, (a) the game alone, (b) every game of its nest-month moves by the same points
     (a platform-sale-like move). The move changes the price on the game's discount days only, so the month's
     average price changes by (p1 - p0) x share of days on discount; in (b) games without discount days that
     month get the move over the nest-month's mean discount-day share. Revenue = average price x share.
     Flagged outside the 5-95% band of observed month-0 changes in log average price of those events.
  5. summary/compare.csv with Iteration 1 Table 2, alpha 0.137 and X6's alpha.
  6. figures: forest plot of alpha and lambda (all specs, valid marked), N3 binned scatter for controls, diversion by nest.

Example:
  sbatch --job-name=nl_n4 --mem=32G --time=01:00:00 run_py.sbatch nl_06_implications.py
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OLIVE, RUST, GRAY, INK, SAGE = "#636e4f", "#993f2a", "#999999", "#333333", "#a3ae8d"
X6_ALPHA, X6_ALPHA_SE, X6_ELAST = 0.152, 0.008, -3.65
ITER1_ALPHA = 0.137
MOVES = [-20, -10, 10, 20]


def collect(nl):
    """All N1-N3 estimates in one table with the pre-registered validity flags."""
    rows = []
    n1 = os.path.join(nl, "n1", "results_table.csv")       # N1.0-N1.2 combined, with a `run` column
    for f in ([n1] if os.path.exists(n1) else []):
        for r in pd.read_csv(f).to_dict("records"):
            if r["estimator"] == "ols":
                continue
            Fs = [r.get("fs_price_avg_F", np.nan)] + ([r.get("fs_ln_sjg_F", np.nan)] if r["nested"] else [])
            rows.append(dict(step="N1", spec="%s|%s" % (r["run"], r["spec"]), price="dollar", nest=r["nest_def"],
                             alpha=r["alpha"], alpha_se=r["alpha_se"], lam=r["lambda"], lam_se=r["lambda_se"],
                             F_min=float(np.nanmin(Fs)), F_type="partial F (linearmodels)",
                             hansen_J_p=r.get("hansen_J_p", np.nan), n=r["n"], nested=bool(r["nested"])))
    p = os.path.join(nl, "n2", "results.csv")
    if os.path.exists(p):
        for r in pd.read_csv(p).to_dict("records"):
            rows.append(dict(step="N2", spec="%s|%s|%s" % (r["run"], r["ivset"], r["price"]), price=r["price"], nest=r["nest"],
                             alpha=r["alpha"], alpha_se=r["alpha_se"], lam=r["lambda"], lam_se=r["lambda_se"],
                             F_min=min(r["sw_F_price"], r["sw_F_ln_sjg"]), F_type="Sanderson-Windmeijer",
                             hansen_J_p=r["hansen_J_p"], n=r["n"], nested=True))
    p = os.path.join(nl, "n3", "results.csv")
    if os.path.exists(p):
        for r in pd.read_csv(p).to_dict("records"):
            se_l = r.get("lambda_boot_se") if pd.notna(r.get("lambda_boot_se", np.nan)) else r["lambda_se_delta"]
            se_a = r.get("alpha_boot_se") if pd.notna(r.get("alpha_boot_se", np.nan)) else r["alpha_se"]
            rows.append(dict(step="N3", spec=r["variant"], price=r["price"], nest=r["nest"].replace("nest_", ""),
                             alpha=r["alpha"], alpha_se=se_a, lam=r["lambda"], lam_se=se_l, alpha_lo_ci=r["alpha_lo"],
                             F_min=r["first_stage_F_mR"] if pd.notna(r["first_stage_F_mR"]) else np.inf,
                             F_type="2SLS first stage (variant 4)" if pd.notna(r["first_stage_F_mR"]) else "none (OLS)",
                             hansen_J_p=np.nan, n=r["n"], nested=True))
    t = pd.DataFrame(rows)
    lo = t.alpha_lo_ci if "alpha_lo_ci" in t else t.alpha - 1.96 * t.alpha_se
    lo = lo.fillna(t.alpha - 1.96 * t.alpha_se)
    t["pass_sign"] = (t.alpha > 0) & (lo > 0)
    t["pass_nesting"] = ~t.nested | ((t.lam >= 0) & (t.lam < 1))
    t["pass_strength"] = t.F_min >= 10
    t["valid"] = t.pass_sign & t.pass_nesting & t.pass_strength
    return t


def market(D):
    d = D[D.in_wide & (D.q_reviews > 0)].copy()
    d["s"] = d.q_reviews / d.market_size
    d["s0"] = 1 - d.groupby("month").s.transform("sum")
    d["sjg"] = d.s_jg_genre_wide
    d["sg"] = d.groupby(["nest_genre", "month"]).s.transform("sum")
    ng = d.drop_duplicates(["month", "nest_genre"])
    d["Tsum"] = d.month.map((ng.sg / ng.s0).groupby(ng.month).sum())   # sum over nests of D_h^(1-lam) = s_h / s_0
    return d.dropna(subset=["sjg"])


def elasticity(d, a, lam, price):
    core = 1 - lam * d.sjg - (1 - lam) * d.s
    return -a * (d.price_avg if price == "dollar" else 1.0) * core / (1 - lam)


def shares_after(d, a, lam, price, dp_own=None, nest_move=None):
    """Recompute shares holding delta fixed. Exactly one of: dp_own (price change of each row's game alone,
    vectorised over rows, returns the new own share and the new same-nest rival total), or nest_move (price
    change for every row; all rows of a nest-month move together; returns new shares)."""
    # inclusive values from observed shares: D_g^(1-lam) = s_g / s_0;  e_j = exp(delta_j/(1-lam)) = s(j|g) D_g
    lnD = np.log(d.sg / d.s0) / (1 - lam)
    e = d.sjg * np.exp(lnD)
    Dg = np.exp(lnD)
    T = d.Tsum                                              # over all nests of the month (market())
    def ddelta(dp):
        return -a * dp if price == "dollar" else -a * np.log1p(dp / d.price_avg)
    if dp_own is not None:
        e1 = e * np.exp(ddelta(dp_own) / (1 - lam))
        Dg1 = Dg - e + e1
        T1 = T - Dg ** (1 - lam) + Dg1 ** (1 - lam)
        sg1 = Dg1 ** (1 - lam) / (1 + T1)
        s_own = e1 / Dg1 * sg1
        s_riv = (Dg - e) / Dg1 * sg1                        # same-nest rivals' total share after the change
        s_riv0 = (Dg - e) / Dg * (Dg ** (1 - lam) / (1 + T))
        return s_own, s_riv, s_riv0
    e1 = e * np.exp(ddelta(nest_move) / (1 - lam))
    Dg1 = e1.groupby([d.nest_genre, d.month]).transform("sum")
    # nests without rows in d keep their D; here every nest-month in d moves (D_g recomputed from e1)
    k = d.groupby(["month", "nest_genre"]).ngroup()
    first = ~k.duplicated()
    dT = (Dg1 ** (1 - lam) - Dg ** (1 - lam)).where(first, 0).groupby(d.month).transform("sum")
    T1 = T + dT
    return e1 / Dg1 * Dg1 ** (1 - lam) / (1 + T1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    np.seterr(divide="ignore", invalid="ignore")               # log(0) for depth moves to 100% are masked below
    ap.add_argument("--nl", default="output/nested_logit")
    ap.add_argument("--panel", default="output/nested_logit/panel/demand_month.parquet")
    ap.add_argument("--out", default="output/nested_logit/summary")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "compare.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    T = collect(a.nl)
    T.to_csv(os.path.join(a.out, "all_specs_validity.csv"), index=False)
    D = pd.read_parquet(a.panel)
    d = market(D)
    rng_p = D[D.in_wide].groupby("appid").price_avg.agg(["min", "max"])
    # model list: valid specs + plain logits
    models = [dict(step=r.step, spec=r.spec, price=r.price, alpha=r.alpha, lam=r.lam) for r in T[T.valid].itertuples()]
    models += [dict(step="plain logit", spec="X6 alpha (dollar), lambda = 0", price="dollar", alpha=X6_ALPHA, lam=0.0),
               dict(step="plain logit", spec="X6 elasticity (log price), lambda = 0", price="log", alpha=-X6_ELAST, lam=0.0)]
    # events for counterfactuals: custom starts with 3 pre-months (log price change band)
    lp = D[D.in_wide].pivot(index="appid", columns="month", values="price_avg")
    lp = np.log(lp)
    ev = d[d.custom_start].copy()
    cols = list(lp.columns)
    pos = {m: i for i, m in enumerate(cols)}
    chg = []
    for r in ev[["appid", "month"]].itertuples():
        i = pos[r.month]
        pre = lp.loc[r.appid].iloc[max(0, i - 3):i]
        chg.append(lp.loc[r.appid].iloc[i] - pre.mean() if len(pre) == 3 and pre.notna().all() else np.nan)
    ev["dlnp_event"] = chg
    band = np.nanpercentile(ev.dlnp_event, [5, 95])
    rows, el_rows, cf_rows, div_rows = [], [], [], []
    for m in models:
        al, la, pr = m["alpha"], m["lam"], m["price"]
        e = elasticity(d, al, la, pr)
        r = dict(m, n_game_months=len(d), elasticity_median=float(e.median()), elasticity_p10=float(e.quantile(.1)),
                 elasticity_p90=float(e.quantile(.9)), share_elastic=float((e < -1).mean()))
        for g, x in e.groupby(d.nest_genre):
            el_rows.append(dict(m, group_type="nest", group=g, median=float(x.median())))
        tier = pd.cut(d.list_price, [0, 10, 20, 1e9], labels=["<$10", "$10-20", ">=$20"], right=False)
        for g, x in e.groupby(tier, observed=True):
            el_rows.append(dict(m, group_type="tier", group=str(g), median=float(x.median())))
        if pr == "dollar":
            core = 1 - la * d.sjg - (1 - la) * d.s
            ps = (1 - la) / (al * core)
            base = (1 - la) / al
            g = d.assign(ps=ps).groupby("appid").ps.median()
            r.update(p_star_median=float(ps.median()), p_star_simple=base,
                     share_games_p_star_gt5pct_from_simple=float((np.abs(g / base - 1) > 0.05).mean()),
                     share_games_p_star_outside_support=float(((g < rng_p.loc[g.index, "min"]) | (g > rng_p.loc[g.index, "max"])).mean()))
        # diversion to same-genre rivals for a small own price cut
        dp = -0.01 if pr == "dollar" else -0.001 * d.price_avg
        s1, riv1, riv0 = shares_after(d, al, la, pr, dp_own=dp)
        div = (riv0 - riv1) / (s1 - d.s)
        r["diversion_median"] = float(div.median())
        for g, x in div.groupby(d.nest_genre):
            div_rows.append(dict(m, nest=g, diversion_median=float(x.median())))
        # counterfactuals on event months
        evd = d.loc[ev.index]
        dep = evd.max_depth.fillna(0)
        p0 = evd.list_price * (1 - dep / 100)
        for mv in MOVES:
            nd = dep + mv
            okd = (nd >= 0) & (nd < 100)
            p1 = evd.list_price * (1 - nd / 100)
            # the move changes the price on the game's discount days only: change in the month's average price
            dpo = ((p1 - p0) * evd.share_days_disc).where(okd, 0.0)
            lr = np.log((evd.price_avg + dpo) / evd.price_avg)
            inside = (lr >= band[0]) & (lr <= band[1])
            s1, _, _ = shares_after(evd, al, la, pr, dp_own=dpo)
            ra = ((evd.price_avg + dpo) * s1) / (evd.price_avg * evd.s)
            # (b) whole nest-month moves by the same points (all games of the nest-month in d)
            dd = d[d.month.isin(set(evd.month))].copy()
            depn = dd.max_depth.fillna(0)
            ndn = depn + mv
            okn = (ndn >= 0) & (ndn < 100)
            pn0 = dd.list_price * (1 - depn / 100)
            pn1 = dd.list_price * (1 - ndn / 100)
            # discount days only; games without discount days in the month get the move over the mean discount-day
            # share of the nest-month's discounting games (a platform-sale-like move for every game)
            sh = dd.share_days_disc.where(dd.share_days_disc > 0)
            shm = sh.groupby([dd.nest_genre, dd.month]).transform("mean")
            share = dd.share_days_disc.where(dd.share_days_disc > 0, shm).fillna(0.0)
            dpn = ((pn1 - pn0) * share).where(okn, 0.0)
            sn1 = shares_after(dd, al, la, pr, nest_move=dpn)
            Rn0 = dd.price_avg * dd.s
            Rn1 = (dd.price_avg + dpn) * sn1
            gb = pd.DataFrame({"R0": Rn0, "R1": Rn1, "nest": dd.nest_genre, "month": dd.month}).groupby(["nest", "month"]).sum()
            own_b = (Rn1 / Rn0).loc[evd.index[okd.to_numpy()]]        # events whose own depth can move (as in (a))
            cf_rows.append(dict(m, move=mv, n_events=int(okd.sum()), share_inside_support=float((inside & okd).mean()),
                                rev_alone_median=float((ra[okd & inside] - 1).median()) if (okd & inside).any() else np.nan,
                                rev_alone_median_all=float((ra[okd] - 1).median()),
                                rev_nest_move_own_median=float((own_b - 1).median()),
                                rev_nest_total_median=float((gb.R1 / gb.R0 - 1).median())))
        rows.append(r)
    S = pd.DataFrame(rows)
    S.to_csv(os.path.join(a.out, "implications.csv"), index=False)
    pd.DataFrame(el_rows).to_csv(os.path.join(a.out, "elasticity_by_group.csv"), index=False)
    pd.DataFrame(div_rows).to_csv(os.path.join(a.out, "diversion_by_nest.csv"), index=False)
    pd.DataFrame(cf_rows).to_csv(os.path.join(a.out, "counterfactuals.csv"), index=False)
    # compare.csv
    it1 = pd.read_csv("output/demand/results_table.csv")
    cmp_ = [dict(source="Iteration 1 Table 2", spec=r["spec"], alpha=r["alpha"], alpha_se=r["alpha_se"], lam=r["lambda"],
                 valid=r["valid"], note="Iteration 1 rule: sign and nesting only") for r in it1.to_dict("records")]
    cmp_.append(dict(source="Iteration 1 headline", spec="event-study alpha", alpha=ITER1_ALPHA, alpha_se=0.018, lam=0.0, valid=True))
    cmp_.append(dict(source="X6 (Gate C)", spec="event-study alpha, 2019-2026", alpha=X6_ALPHA, alpha_se=X6_ALPHA_SE, lam=0.0, valid=True,
                     note="log-price elasticity -3.65"))
    for r in S.to_dict("records"):
        cmp_.append(dict(source=r["step"], spec=r["spec"], price=r["price"], alpha=r["alpha"], lam=r["lam"], valid=True,
                         elasticity_median=r["elasticity_median"], p_star_median=r.get("p_star_median", np.nan),
                         diversion_median=r["diversion_median"]))
    pd.DataFrame(cmp_).to_csv(os.path.join(a.out, "compare.csv"), index=False)
    # figures
    fig_forest(T, os.path.join(a.out, "figures", "fig_alpha_lambda_forest.png"))
    b = os.path.join(a.nl, "n3", "binned_controls.csv")
    if os.path.exists(b):
        fig_binned(pd.read_csv(b), os.path.join(a.out, "figures", "fig_n3_binned_controls.png"))
    fig_div(pd.DataFrame(div_rows), os.path.join(a.out, "figures", "fig_diversion_by_nest.png"))
    json.dump({"n_specs": int(len(T)), "n_valid": int(T.valid.sum()), "valid_by_step": T.groupby("step").valid.sum().astype(int).to_dict(),
               "support_band_dlnp": [float(x) for x in band]}, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    print(S.to_string())


def fig_forest(T, path):
    T = T[T.price == "dollar"].reset_index(drop=True)
    fig, axes = plt.subplots(1, 2, figsize=(7.6, max(3.0, 0.16 * len(T) + 1)), sharey=True)
    y = np.arange(len(T))[::-1]
    for ax, (c, se, lab) in zip(axes, [("alpha", "alpha_se", "alpha (per $)"), ("lam", "lam_se", "lambda")]):
        col = np.where(T.valid, OLIVE, GRAY)
        ax.hlines(y, T[c] - 1.96 * T[se], T[c] + 1.96 * T[se], color=col, lw=1.5)
        ax.scatter(T[c], y, s=14, color=col, zorder=3)
        ax.axvline(0, color=INK, lw=0.6)
        if c == "alpha":
            ax.axvline(X6_ALPHA, color=RUST, lw=0.8, ls="--")
            ax.annotate("X6 event-study alpha", (X6_ALPHA, y.max()), fontsize=6, color=RUST, xytext=(3, 0), textcoords="offset points")
        else:
            ax.axvline(1, color=INK, lw=0.6, ls=":")
        ax.set_title(lab, fontsize=9, color=INK, loc="left")
        lim = np.nanpercentile(np.r_[T[c] - 1.96 * T[se], T[c] + 1.96 * T[se]], [2, 98])
        ax.set_xlim(lim[0] - 0.1 * abs(lim[0]), lim[1] + 0.1 * abs(lim[1]))
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([("%s %s" % (s, p))[:42] for s, p in zip(T.step, T.spec)], fontsize=5)
    fig.suptitle("Nested-logit estimates, dollar-price specifications (olive = valid); prices: IsThereAnyDeal",
                 fontsize=7, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_binned(b, path):
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    ax.axhline(0, color=GRAY, lw=0.8)
    ax.axvline(0, color=GRAY, lw=0.8)
    ax.scatter(b.mR, b.dlnq, s=26, color=OLIVE, edgecolor="white", linewidth=1, zorder=3)
    ax.set_xlabel("Rivals' share-weighted price cut, -R ($, within month and nest)")
    ax.set_ylabel("Change in log reviews (within)")
    ax.set_title("Control games: reviews vs genre rivals' price cuts", fontsize=8, color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_div(dv, path):
    if dv.empty:
        return
    t = dv[dv.step != "plain logit"]
    if t.empty:
        return
    k = t.groupby("nest").diversion_median.median().sort_values()
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    ax.barh(k.index, k.values, color=OLIVE, height=0.6)
    ax.set_xlabel("Median share of gained buyers taken from same-genre games")
    ax.set_title("Diversion to genre rivals (median over valid specs)", fontsize=8, color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
