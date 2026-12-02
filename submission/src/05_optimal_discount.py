"""Phase 5: revenue-maximizing price and discount per game (runbook section 6).

Marginal cost is about zero and Valve's cut is proportional, so the publisher maximizes revenue p * s_j(p) * M.
Demand: plain logit with game FE (Checkpoint B: lambda = 0). Holding the other games fixed, with the observed
s_j, s_0 at price p_j:  exp(delta_j - alpha p) = (s_j / s_0) exp(-alpha (p - p_j)), and
  s_j(p) = v(p) / (1/s_0 - s_j/s_0 + v(p)),  v(p) = (s_j/s_0) exp(-alpha (p - p_j)).
p* is solved numerically per game-month (bounded search on (0, 3 x list price]); with tiny shares p* ~ 1/alpha.
Optimal discount = 1 - p*/list price; "constrained" caps it at 0 (a discount cannot raise the price above list).

alpha options (output/demand/event_alpha/headline.json):
  headline  = D, all event months (Checkpoint B, B2);   headline -1 SE / +1 SE (sensitivity)
  D_salefree = D, sale-free event months (13 events);   A = sale calendar as instrument (upper);  B = month FE (lower)

Usage: uv run python -I 05_optimal_discount.py --panels output/panels_v2 --alpha output/demand/event_alpha/headline.json --out output/optimal
"""
import argparse
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

spec = importlib.util.spec_from_file_location("demand", os.path.join(os.path.dirname(os.path.abspath(__file__)), "04_demand.py"))
dmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dmod)
OLIVE, RUST, SAGE, GRAY = dmod.OLIVE, dmod.RUST, dmod.SAGE, dmod.GRAY


def alphas_from(path):
    H = json.load(open(path))
    a, se = H["robustness_all_months"]["alpha"]["alpha"], H["robustness_all_months"]["alpha"]["se"]
    return {"headline": a, "headline_minus_1se": a - se, "headline_plus_1se": a + se,
            "D_salefree": H["baseline_sale_free_months"]["alpha"]["alpha"],
            "A_sale_calendar": H["range"]["A_logit_sale_calendar"]["alpha"],
            "B_month_fe": H["range"]["B_logit_month_fe"]["alpha"]}, dict(alpha=a, se=se)


def share_at(p, pj, sj, s0, alpha):
    v = (sj / s0) * np.exp(-alpha * (p - pj))
    return v / (1 / s0 - sj / s0 + v)


def solve(d, alpha):
    pstar = np.empty(len(d))
    for i, (pj, sj, s0, lp) in enumerate(zip(d.price_avg.values, d.s.values, d.s0.values, d.list_price.values)):
        r = minimize_scalar(lambda p: -p * share_at(p, pj, sj, s0, alpha), bounds=(0.01, 3 * lp), method="bounded",
                            options={"xatol": 1e-4})
        pstar[i] = r.x
    out = d[["appid", "month", "price_avg", "list_price", "s", "s0", "in_sale_month", "share_days_disc", "max_depth",
             "nest_genre", "nest_tag", "age_bin", "price_tier"]].copy()
    out["alpha"] = alpha
    out["p_star"] = pstar
    out["p_star_at_bound"] = pstar >= 3 * d.list_price.values - 1e-3
    out["opt_discount"] = 1 - pstar / d.list_price.values
    out["opt_discount_constrained"] = out.opt_discount.clip(lower=0)
    p_con = np.minimum(pstar, d.list_price.values)                      # best price not above list
    R = lambda p: p * share_at(p, d.price_avg.values, d.s.values, d.s0.values, alpha)
    out["rev_actual"] = R(d.price_avg.values) * d.M.values
    out["rev_at_list"] = R(d.list_price.values) * d.M.values
    out["rev_at_pstar_constrained"] = R(p_con) * d.M.values
    out["gain_vs_actual_pct"] = 100 * (out.rev_at_pstar_constrained / out.rev_actual - 1)
    out["actual_discount"] = 1 - d.price_avg.values / d.list_price.values
    out["elasticity_actual"] = -alpha * d.price_avg.values * (1 - d.s.values)
    return out


def by_game(o):
    sale = o[o.in_sale_month]
    g = o.groupby("appid").agg(list_price=("list_price", "median"), p_star=("p_star", "median"), opt_discount=("opt_discount", "median"),
                               opt_discount_constrained=("opt_discount_constrained", "median"), nest_genre=("nest_genre", "first"),
                               nest_tag=("nest_tag", "first"), age_bin=("age_bin", "first"), price_tier=("price_tier", "first"),
                               rev_actual=("rev_actual", "sum"), rev_opt=("rev_at_pstar_constrained", "sum"))
    g["actual_discount_sale_months"] = sale.groupby("appid").actual_discount.mean()
    g["max_depth_sale_months"] = sale.groupby("appid").max_depth.mean() / 100
    g["gain_total_pct"] = 100 * (g.rev_opt / g.rev_actual - 1)
    g["gain_sale_months_pct"] = 100 * (sale.groupby("appid").rev_at_pstar_constrained.sum() / sale.groupby("appid").rev_actual.sum() - 1)
    g["over_discounts"] = g.max_depth_sale_months > g.opt_discount_constrained
    return g.reset_index()


def group_summary(g, opt):
    rows = []
    for dim in ["nest_genre", "nest_tag", "age_bin", "price_tier"]:
        for k, sub in g.groupby(dim, observed=True):
            rows.append(dict(alpha_option=opt, dimension=dim, group=str(k), n_games=len(sub),
                             median_list_price=sub.list_price.median(), median_p_star=sub.p_star.median(),
                             median_opt_discount=sub.opt_discount_constrained.median(),
                             median_actual_depth_sale_months=sub.max_depth_sale_months.median(),
                             median_actual_avg_discount_sale_months=sub.actual_discount_sale_months.median(),
                             share_over_discount=sub.over_discounts.mean(),
                             median_game_gain_pct=sub.gain_total_pct.median(),
                             median_game_gain_sale_months_pct=sub.gain_sale_months_pct.median(),
                             aggregate_gain_pct_extrapolation_dominated=100 * (sub.rev_opt.sum() / sub.rev_actual.sum() - 1)))
    return rows


def fig_opt_vs_actual(g, pstar, path):
    fig, ax = plt.subplots(figsize=(6.6, 3.4))
    lp = np.linspace(1, 60, 300)
    ax.plot(lp, 100 * np.clip(1 - pstar / lp, 0, None), color=RUST, lw=2, zorder=3)
    gg = g.dropna(subset=["max_depth_sale_months"])
    gg = gg[gg.list_price <= 60]
    ax.scatter(gg.list_price, 100 * gg.max_depth_sale_months, s=9, color=OLIVE, alpha=0.35, lw=0, zorder=2)
    b = gg.groupby(pd.cut(gg.list_price, [0, 5, 10, 15, 20, 30, 40, 60]), observed=True).agg(x=("list_price", "median"), y=("max_depth_sale_months", "median"))
    ax.plot(b.x, 100 * b.y, color=OLIVE, lw=2, marker="o", ms=5, mec="white", zorder=4)
    ax.annotate("Revenue-maximizing\ndiscount (model)", (60, 100 * (1 - pstar / 60)), xytext=(6, 0), textcoords="offset points",
                color=RUST, fontsize=8.5, fontweight="bold", va="center")
    ax.annotate("Actual depth in\nsale months (median;\ndots = games)", (b.x.iloc[-1], 100 * b.y.iloc[-1]), xytext=(6, -6),
                textcoords="offset points", color=OLIVE, fontsize=8.5, fontweight="bold", va="top")
    ax.set_xlabel("List price (USD)")
    ax.set_ylabel("Discount (%)")
    ax.set_ylim(-3, 103)
    ax.set_xlim(0, 80)
    ax.set_xticks([0, 10, 20, 30, 40, 50, 60])
    fig.savefig(path)
    plt.close(fig)


def fig_gain(summ, path):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9))
    for ax, dim, order in [(axes[0], "price_tier", ["$30+", "$20-30", "$10-20", "<$10"]), (axes[1], "nest_tag", None)]:
        s = summ[(summ.alpha_option == "headline") & (summ.dimension == dim)].set_index("group")
        s = s.reindex(order) if order else s.sort_values("median_game_gain_pct")
        y = np.arange(len(s))
        ax.axvline(0, color=GRAY, lw=0.8)
        ax.hlines(y, 0, s.median_game_gain_pct, color=OLIVE, lw=2)
        ax.scatter(s.median_game_gain_pct, y, s=34, color=OLIVE, edgecolor="white", linewidth=1.2, zorder=3)
        for yi, v in zip(y, s.median_game_gain_pct):
            ax.annotate("%+.0f%%" % v, (v, yi), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8.5, color="#333333")
        ax.set_yticks(y, ["%s (%d)" % (g.replace("-", "–"), n) for g, n in zip(s.index, s.n_games)])
        ax.set_xlabel("Median game's revenue gain (%)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def redraw(out):
    import time
    fd = os.path.join(out, "figures")
    old = os.path.join(fd, "superseded_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(old)
    for f in os.listdir(fd):
        if f.endswith(".png"):
            os.rename(os.path.join(fd, f), os.path.join(old, f))
    G = pd.read_parquet(os.path.join(out, "optimal_by_game.parquet"))
    S = json.load(open(os.path.join(out, "summary.json")))
    summ = pd.read_csv(os.path.join(out, "summary_by_nest.csv"))
    fig_opt_vs_actual(G[G.alpha_option == "headline"], S["headline"]["p_star_median"], os.path.join(fd, "fig_optimal_vs_actual_discount.png"))
    fig_gain(summ, os.path.join(fd, "fig_revenue_gain_by_tier_and_nest.png"))
    print("figures redrawn; previous versions in", old)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panels", required=True)
    ap.add_argument("--alpha", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--redraw", action="store_true", help="only redraw the figures from saved outputs (old PNGs are moved, not deleted)")
    a = ap.parse_args()
    if a.redraw:
        return redraw(a.out)
    if os.path.exists(os.path.join(a.out, "summary.json")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    gm, _ = dmod.load(a.panels)
    d = dmod.shares(gm, "nest_genre", 1.0, False)
    A, head = alphas_from(a.alpha)
    S = dict(alpha_options=A, headline_alpha=head, n_game_months=len(d), n_games=int(d.appid.nunique()))
    allg, summ, gmo = [], [], []
    for name, al in A.items():
        o = solve(d, al)
        g = by_game(o)
        g.insert(0, "alpha_option", name)
        o.insert(0, "alpha_option", name)
        allg.append(g)
        gmo.append(o)
        summ += group_summary(g, name)
        S[name] = dict(alpha=al, p_star_median=float(o.p_star.median()), p_star_min=float(o.p_star.min()), p_star_max=float(o.p_star.max()),
                       one_over_alpha=1 / al, share_p_star_at_bound=float(o.p_star_at_bound.mean()),
                       median_list_price=float(g.list_price.median()),
                       median_opt_discount_constrained=float(g.opt_discount_constrained.median()),
                       share_games_opt_no_discount=float((g.opt_discount_constrained == 0).mean()),
                       median_actual_depth_sale_months=float(g.max_depth_sale_months.median()),
                       median_actual_avg_discount_sale_months=float(g.actual_discount_sale_months.median()),
                       share_games_over_discount=float(g.over_discounts.mean()),
                       aggregate_gain_pct_extrapolation_dominated=float(100 * (g.rev_opt.sum() / g.rev_actual.sum() - 1)),
                       aggregate_gain_pct_list_le_20=float(100 * (g[g.list_price <= 20].rev_opt.sum() / g[g.list_price <= 20].rev_actual.sum() - 1)),
                       revenue_gain_pct_median_game=float(g.gain_total_pct.median()),
                       revenue_gain_pct_median_game_sale_months=float(g.gain_sale_months_pct.median()),
                       median_elasticity_actual=float(o.elasticity_actual.median()))
        print("%-20s alpha %.4f  p* median %.2f  opt disc %.2f  actual depth %.2f  over %.2f  median-game gain %.1f%% (sale months %.1f%%)  agg<=$20 %.1f%%" % (
            name, al, S[name]["p_star_median"], S[name]["median_opt_discount_constrained"], S[name]["median_actual_depth_sale_months"],
            S[name]["share_games_over_discount"], S[name]["revenue_gain_pct_median_game"], S[name]["revenue_gain_pct_median_game_sale_months"],
            S[name]["aggregate_gain_pct_list_le_20"]), flush=True)
    G = pd.concat(allg, ignore_index=True)
    G.to_parquet(os.path.join(a.out, "optimal_by_game.parquet"), index=False)
    pd.concat(gmo, ignore_index=True).to_parquet(os.path.join(a.out, "optimal_by_game_month.parquet"), index=False)
    summ = pd.DataFrame(summ)
    summ.to_csv(os.path.join(a.out, "summary_by_nest.csv"), index=False)
    # multi-product extension (discussion): in plain logit the cross-price elasticity is alpha * p_k * s_k
    cross = A["headline"] * d.price_avg * d.s
    S["multiproduct"] = dict(max_cross_elasticity=float(cross.max()), p99_cross_elasticity=float(cross.quantile(.99)),
                             note="cross-price elasticities in the plain logit are alpha*p_k*s_k; with review shares of order 1e-6 "
                                  "cannibalization within a publisher's games is negligible, so joint and separate optima coincide")
    S["guardrail"] = ("static model: alpha is identified from temporary discounts, which pull purchases forward and attract buyers who "
                      "waited for a sale; a permanent price cut would raise demand less, so p* is biased down and the optimal "
                      "discount and the revenue gains are biased up")
    json.dump(S, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=float)
    hg = G[G.alpha_option == "headline"]
    fig_opt_vs_actual(hg, S["headline"]["p_star_median"], os.path.join(a.out, "figures", "fig_optimal_vs_actual_discount.png"))
    fig_gain(summ, os.path.join(a.out, "figures", "fig_revenue_gain_by_tier_and_nest.png"))
    print(json.dumps({k: S[k] for k in ["headline", "multiproduct"]}, indent=1, default=float))


if __name__ == "__main__":
    main()
