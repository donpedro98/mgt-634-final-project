"""Step U1 (DECISIONS.md): calibrate how weekly revenue falls with Steam's top-seller rank.

Steam's weekly US chart ranks items by revenue. Under a power law, the revenue of the item at rank r is
R = A_t * r^(-b). Valve publishes no unit sales, so b is calibrated with public data only: within a
game, monthly reviews are proportional to units, so ln(reviews x average price) tracks ln(monthly
revenue) up to a game constant (game fixed effects) and a month constant (month fixed effects).

Inputs (read-only):
  <panels>/game_month.parquet               Iteration 1 game-month panel (02_build_panels.py)
  <topsellers>                              weekly chart, one row per week x rank (19_build_topsellers_long.py)
Outputs (refuses to overwrite):
  <out>/results.json   every estimate, sample counts and settings
  <out>/binned.csv     binned means of the residualised outcome by rank (aggregates only, for a chart)

Usage:
  uv run python -I 25_rank_to_units.py
  uv run python -I 25_rank_to_units.py --panels output/panels_v2 \
      --topsellers output/itad/topsellers_2019_2026.parquet --out output/rank_units
"""
import argparse
import json
import os
import sys
from datetime import datetime

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS

MIN_PRICE_DAYS = 20
PROMPT_MONTH = "2019-11"                         # Steam added its review prompt at the end of Oct 2019 (U1.3)
GRID = np.round(np.arange(0.10, 3.0001, 0.01), 2)
GARG_TELANG_B = float(np.log(150) / np.log(200))   # rank 1 sells 150x rank 200 (apps), as a prior only


def daily_ranks(ts, appids):
    """One row per (appid, date) with the rank of the chart week that contains the date."""
    t = ts[ts.appid.isin(appids)][["week_start", "appid", "rank"]].copy()
    t["week_start"] = pd.to_datetime(t.week_start)
    days = pd.DataFrame({"offset": range(7)})
    d = t.merge(days, how="cross")
    d["date"] = d.week_start + pd.to_timedelta(d.offset, unit="D")
    return d[["appid", "date", "rank"]]


def build_sample(gm, ts, R):
    gm = gm.copy()
    gm["month"] = gm.month.astype(str)
    months = sorted(gm.month.unique())
    R["panel_game_months"] = int(len(gm))
    R["panel_months"] = [months[0], months[-1]]

    dr = daily_ranks(ts, set(gm.appid))
    dr["month"] = dr.date.dt.strftime("%Y-%m")
    dr = dr[dr.month.isin(months)]
    dr["ln_rank"] = np.log(dr["rank"])
    agg = dr.groupby(["appid", "month"]).agg(charted_days=("rank", "size"), mean_ln_rank=("ln_rank", "mean"),
                                             min_rank=("rank", "min"), max_rank=("rank", "max")).reset_index()
    days_in_month = {m: pd.Period(m).days_in_month for m in months}
    agg["days_in_month"] = agg.month.map(days_in_month)
    R["game_months_with_any_charted_day"] = int(len(agg))
    full = agg[agg.charted_days == agg.days_in_month]
    R["game_months_fully_charted"] = int(len(full))

    gm = gm.sort_values(["appid", "month"])
    nxt = gm[["appid", "month", "q_reviews"]].copy()
    nxt["month"] = (pd.PeriodIndex(nxt.month, freq="M") - 1).astype(str)   # row for month m carries q of m+1
    gm = gm.merge(nxt.rename(columns={"q_reviews": "q_next"}), on=["appid", "month"], how="left")
    s = gm.merge(full, on=["appid", "month"], how="inner")
    R["fully_charted_with_panel_row"] = int(len(s))
    s = s[(s.q_reviews > 0) & (s.n_price_days >= MIN_PRICE_DAYS) & (s.price_avg > 0)].copy()
    R["sample_game_months"] = int(len(s))
    R["sample_games"] = int(s.appid.nunique())
    R["sample_months"] = int(s.month.nunique())
    R["sample_rank_range"] = [int(s.min_rank.min()), int(s.max_rank.max())]
    gmr = np.exp(s.mean_ln_rank)                     # a game-month's geometric mean daily rank (U1.6)
    R["sample_game_month_rank"] = {"p10": float(gmr.quantile(0.10)), "p50": float(gmr.quantile(0.50)),
                                   "p90": float(gmr.quantile(0.90)), "min": float(gmr.min()), "max": float(gmr.max())}

    # the day-level ranks of the sample, for the aggregated (grid) specification
    keep = s[["appid", "month"]]
    dr_s = dr.merge(keep, on=["appid", "month"], how="inner")

    s["y_rev"] = np.log(s.q_reviews * s.price_avg)
    s["ln_q"] = np.log(s.q_reviews)
    s["ln_p"] = np.log(s.price_avg)
    c = s.mean_ln_rank.mean()
    s["ln_rank_c2"] = (s.mean_ln_rank - c) ** 2
    R["ln_rank_centre"] = float(c)
    return s, dr_s


def fe_fit(s, y, xs):
    d = s.set_index(["appid", pd.to_datetime(s.month)])
    r = PanelOLS(d[y], d[xs], entity_effects=True, time_effects=True).fit(cov_type="clustered", cluster_entity=True)
    return {"coef": {x: float(r.params[x]) for x in xs}, "se": {x: float(r.std_errors[x]) for x in xs},
            "nobs": int(r.nobs), "r2_two_way": float(r.rsquared)}   # R2 net of game and month effects (U1.6)


def grid_ln_x(s, dr_s):
    """Matrix (game-months x grid) of ln(mean over the month's days of rank^-b), rows in the order of s."""
    key = ["appid", "month"]
    lr = np.log(dr_s["rank"].to_numpy(float))
    cols = []
    for b in GRID:
        x = dr_s.assign(w=np.exp(-b * lr)).groupby(key).w.mean().rename("x").reset_index()
        cols.append(np.log(s[key].merge(x, on=key, how="left").x.to_numpy(float)))
    return np.column_stack(cols)


def grid_fit(y, game, month, lnx, extra=None):
    """b minimising the SSR of y - ln X_b after removing game and month fixed effects (and any extra controls)."""
    g = pd.get_dummies(pd.Series(game)).to_numpy(float)
    m = pd.get_dummies(pd.Series(month), drop_first=True).to_numpy(float)
    Q, _ = np.linalg.qr(np.hstack([g, m] + ([] if extra is None else [np.asarray(extra, float).reshape(len(y), -1)])))
    V = y[:, None] - lnx
    ssr = ((V - Q @ (Q.T @ V)) ** 2).sum(axis=0)
    i = int(ssr.argmin())
    return float(GRID[i]), bool(i in (0, len(GRID) - 1)), float(ssr[i])


def grid_b(s, dr_s, n_boot=200, seed=634):
    """Headline b (U1.2), with a game-clustered bootstrap: resample games, each draw of a game its own effect."""
    s = s.reset_index(drop=True)
    lnx = grid_ln_x(s, dr_s)
    y, game, month = s.y_rev.to_numpy(float), s.appid.astype(str).to_numpy(), s.month.to_numpy()
    b, edge, ssr = grid_fit(y, game, month, lnx)
    rng = np.random.default_rng(seed)
    games = np.unique(game)
    idx = {a: np.flatnonzero(game == a) for a in games}
    draws = []
    for _ in range(n_boot):
        pick = rng.choice(games, size=len(games), replace=True)
        rows = np.concatenate([idx[a] for a in pick])
        label = np.concatenate([np.full(len(idx[a]), k) for k, a in enumerate(pick)])
        draws.append(grid_fit(y[rows], label, month[rows], lnx[rows])[0])
    draws = np.array(draws)
    return {"b_hat": b, "at_grid_edge": edge, "ssr_min": ssr, "grid": [float(GRID[0]), float(GRID[-1]), 0.01],
            "bootstrap": {"draws": n_boot, "seed": seed, "cluster": "game", "se": float(draws.std(ddof=1)),
                          "p2_5": float(np.percentile(draws, 2.5)), "p97_5": float(np.percentile(draws, 97.5)),
                          "share_at_grid_edge": float(np.mean((draws <= GRID[0]) | (draws >= GRID[-1])))}}


def two_way_resid(s, cols):
    """Residuals of each column after least squares on game and month dummies (Frisch-Waugh)."""
    g = pd.get_dummies(s.appid.astype(str)).to_numpy(float)
    m = pd.get_dummies(s.month, drop_first=True).to_numpy(float)
    Q, _ = np.linalg.qr(np.hstack([g, m]))
    V = s[cols].to_numpy(float)
    return V - Q @ (Q.T @ V)


def binned(s, n_bins=10):
    """Binned scatter (aggregates only): outcome and ln rank both net of game and month effects, binned by the
    residual ln rank; the mean ln rank is added back so the x axis still reads in ranks."""
    t = s.reset_index(drop=True).copy()
    e = two_way_resid(t, ["y_rev", "mean_ln_rank"])
    t["y_res"], t["x_res"] = e[:, 0], e[:, 1] + t.mean_ln_rank.mean()
    t["bin"] = pd.qcut(t.x_res, n_bins, labels=False, duplicates="drop")
    return t.groupby("bin").agg(n=("y_res", "size"), mean_ln_rank=("x_res", "mean"),
                                rank_geo_mean=("x_res", lambda z: float(np.exp(z.mean()))),
                                y_rev_resid=("y_res", "mean")).reset_index()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--topsellers", default="output/itad/topsellers_2019_2026.parquet")
    ap.add_argument("--out", default="output/rank_units")
    a = ap.parse_args()
    targets = [os.path.join(a.out, f) for f in ("results.json", "binned.csv")]
    if any(os.path.exists(p) for p in targets):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)

    R = {"run_started": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "settings": {
        "panels": a.panels, "topsellers": a.topsellers, "min_price_days": MIN_PRICE_DAYS,
        "outcome": "ln(q_reviews * price_avg)", "rank_measure": "day-weighted mean ln(rank) over the month",
        "fixed_effects": "game and month", "se": "clustered by game"}}
    gm = pd.read_parquet(os.path.join(a.panels, "game_month.parquet"))
    ts = pd.read_parquet(a.topsellers)
    s, dr_s = build_sample(gm, ts, R)
    if len(s) < 50:
        sys.exit("only %d game-months in the sample; stopping" % len(s))

    main_fit = fe_fit(s, "y_rev", ["mean_ln_rank"])
    R["main"] = dict(main_fit, b_hat=-main_fit["coef"]["mean_ln_rank"], b_se=main_fit["se"]["mean_ln_rank"])
    R["check_curvature"] = fe_fit(s, "y_rev", ["mean_ln_rank", "ln_rank_c2"])
    R["check_discount_share"] = fe_fit(s, "y_rev", ["mean_ln_rank", "share_days_disc"])
    R["check_aggregation_grid"] = grid_b(s, dr_s)
    R["check_price"] = fe_fit(s, "ln_q", ["mean_ln_rank", "ln_p"])
    R["check_review_prompt"] = {}                                  # U1.3: Steam's review prompt, late Oct 2019
    for name, keep in (("before_2019_11", s.month < PROMPT_MONTH), ("from_2019_11", s.month >= PROMPT_MONTH)):
        sub = s[keep]
        if sub.appid.nunique() >= 10 and sub.month.nunique() >= 2:
            sub = sub.reset_index(drop=True)
            lnx = grid_ln_x(sub, dr_s.merge(sub[["appid", "month"]], on=["appid", "month"], how="inner"))
            b_sub, edge, _ = grid_fit(sub.y_rev.to_numpy(float), sub.appid.astype(str).to_numpy(), sub.month.to_numpy(), lnx)
            R["check_review_prompt"][name] = {"b_hat": b_sub, "at_grid_edge": edge, "game_months": int(len(sub)),
                                              "games": int(sub.appid.nunique())}
        else:
            R["check_review_prompt"][name] = {"skipped": "fewer than 10 games or 2 months"}
    # U1.5, ADDED AFTER SEEING RESULTS: do reviews lag purchases? Same grid estimator with next month's reviews,
    # and with this and next month's reviews summed, on game-months where both exist and are positive.
    R["check_review_lag_posthoc"] = {"note": "added after seeing the results (DECISIONS.md U1.5)"}
    lag = s[(s.q_next > 0)].copy()
    for name, q in (("same_sample_this_month", lag.q_reviews), ("next_month", lag.q_next),
                    ("this_plus_next_month", lag.q_reviews + lag.q_next)):
        sub = lag.assign(y_rev=np.log(q * lag.price_avg)).reset_index(drop=True)
        lnx = grid_ln_x(sub, dr_s.merge(sub[["appid", "month"]], on=["appid", "month"], how="inner"))
        b_sub, edge, _ = grid_fit(sub.y_rev.to_numpy(float), sub.appid.astype(str).to_numpy(), sub.month.to_numpy(), lnx)
        R["check_review_lag_posthoc"][name] = {"b_hat": b_sub, "at_grid_edge": edge, "game_months": int(len(sub)),
                                               "games": int(sub.appid.nunique())}
    # U1.6, ADDED AFTER REVIEW: the discount-share control in the headline (grid) estimator, so it can be compared
    # with the headline directly (check_discount_share above uses the main specification).
    t = s.reset_index(drop=True)
    b_ds, edge_ds, _ = grid_fit(t.y_rev.to_numpy(float), t.appid.astype(str).to_numpy(), t.month.to_numpy(),
                                grid_ln_x(t, dr_s), extra=t.share_days_disc.to_numpy(float))
    R["check_discount_share_grid_posthoc"] = {"note": "added after review (DECISIONS.md U1.6)", "b_hat": b_ds,
                                              "at_grid_edge": edge_ds, "game_months": int(len(t))}
    R["prior_garg_telang_b"] = GARG_TELANG_B

    R["headline"] = {"spec": "check_aggregation_grid (DECISIONS.md U1.2)", "b": R["check_aggregation_grid"]["b_hat"],
                     "b_se_bootstrap": R["check_aggregation_grid"]["bootstrap"]["se"]}
    R["check_price"]["note"] = "descriptive only (U1.2): delta differs from -1 under within-month price variation"
    b = R["headline"]["b"]
    q = R["sample_game_month_rank"]                  # in-sample only (U1.6): the curvature check rejects a straight
    R["implied"] = {"rank_p10": q["p10"], "rank_p90": q["p90"],   # line, so ratios beyond these ranks extrapolate
                    "revenue_rank_p10_over_rank_p90": float((q["p90"] / q["p10"]) ** b),
                    "pct_revenue_change_per_1pct_better_rank": float(b),
                    "note": "between the 10th and 90th percentiles of game-month geometric mean rank in the sample"}

    os.makedirs(a.out, exist_ok=True)
    binned(s).to_csv(targets[1], index=False)
    with open(targets[0], "w") as f:
        json.dump(R, f, indent=1)
    print(json.dumps({k: R[k] for k in ("sample_game_months", "sample_games", "headline", "main", "check_aggregation_grid")},
                     indent=1))


if __name__ == "__main__":
    main()
