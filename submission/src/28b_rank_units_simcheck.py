"""Step U2: simulation check of 28_rank_units_event_study.py with a known answer (CLAUDE.md: test a new
estimator on simulated data before real data).

Simulated world: N games, weekly revenue ln R = b_true * E_i + week effect + noise, with E_i ~ Exp(1), so the
top of the cross-section follows R ~ rank^(-b_true) exactly in expectation (the k-th largest of N
exponentials is about ln(N/k)). Each game runs one-week publisher discounts of 50% roughly every 20 weeks.
In the discount week units rise by TAU_U log points (revenue by TAU_U + ln 0.5). The chart keeps the top 100
each week; everything below is coded as rank 101, as in the real panel.

Known answers (publisher design, weeks 0-1 average): ln units +TAU_U/2, ln price ln(0.5)/2, and in the
weekly IV the units elasticity TAU_U / ln(0.5).
The slope that holds on the simulated chart is not exactly b_true: noise in revenue steepens the fitted
rank-revenue line among the top 100. The check therefore measures the realised slope b_sim (within-week OLS
of ln revenue on ln rank over charted game-weeks, the relation U1 calibrates) and evaluates the units
outcome at b_sim, as U2 does with the calibrated b.
Expected: the charted-all-weeks sample recovers the truth at b_sim; the rank-101-floor sample is biased
toward zero (a lower bound), which is what U2.2 claims.

Usage:  uv run python -I 28b_rank_units_simcheck.py --out output/rank_units_u2_simcheck
"""
import argparse
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("u2", os.path.join(HERE, "28_rank_units_event_study.py"))
u2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(u2)

TAU_U = 1.2
DEPTH = 50.0


def simulate(n_games, n_weeks, b_true, seed):
    rng = np.random.default_rng(seed)
    weeks = pd.date_range("2021-01-05", periods=n_weeks, freq="7D")          # Tuesdays
    E = rng.exponential(1.0, n_games)
    lst = rng.choice([9.99, 19.99, 29.99], n_games)
    delta = rng.normal(0, 0.1, n_weeks)
    disc = np.zeros((n_games, n_weeks), bool)
    spells = []
    for i in range(n_games):
        w = int(rng.integers(5, 25))
        while w < n_weeks - 7:
            disc[i, w] = True
            spells.append((i + 1, weeks[w], weeks[w] + pd.Timedelta(days=6)))
            w += int(rng.integers(15, 26))
    price = np.where(disc, lst[:, None] * (1 - DEPTH / 100), lst[:, None])
    lnR = b_true * E[:, None] + delta[None, :] + rng.normal(0, 0.15, (n_games, n_weeks)) + disc * (TAU_U + np.log(1 - DEPTH / 100))
    rank = (-lnR).argsort(axis=0).argsort(axis=0) + 1
    top = rank <= 100
    appid = np.repeat(np.arange(1, n_games + 1), n_weeks)
    gw = pd.DataFrame({"appid": appid, "week_start": np.tile(weeks, n_games),
                       "rank": np.where(top, rank, np.nan).ravel(), "top100": top.ravel().astype(int),
                       "neg_log_rank": np.where(top, -np.log(rank), -np.log(101.0)).ravel(),
                       "n_price_days": 7.0, "on_discount_any": disc.ravel(), "list_price": np.repeat(lst, n_weeks)})
    days = pd.date_range(weeks[0], weeks[-1] + pd.Timedelta(days=6), freq="D")
    dprice = np.repeat(price, 7, axis=1)
    gd = pd.DataFrame({"appid": np.repeat(np.arange(1, n_games + 1), len(days)), "date": np.tile(days, n_games),
                       "final_price": dprice.ravel(), "price_observed": True})
    sp = pd.DataFrame(spells, columns=["appid", "start", "end"])
    sp["depth"] = DEPTH
    sp["custom"], sp["clean"], sp["left_censored"], sp["overlaps_sale"] = True, True, False, False
    sp["sale_window_id"] = np.nan
    t = top.ravel()
    x, y, wk = np.log(rank.ravel()[t]), lnR.ravel()[t], np.tile(np.arange(n_weeks), n_games)[t]
    d = pd.DataFrame({"x": x, "y": y, "w": wk})
    d[["x", "y"]] -= d.groupby("w")[["x", "y"]].transform("mean")
    b_sim = float(-(d.x * d.y).sum() / (d.x ** 2).sum())
    wins = pd.DataFrame({"sale_window_id": [], "start": pd.to_datetime([]), "end": pd.to_datetime([])})
    return gw, gd, sp, wins, b_sim


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="output/rank_units_u2_simcheck")
    ap.add_argument("--games", type=int, default=1500)
    ap.add_argument("--weeks", type=int, default=150)
    ap.add_argument("--b-true", type=float, default=0.9)
    ap.add_argument("--seed", type=int, default=634)
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "check.json")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    gw, gd, sp, wins, b_sim = simulate(a.games, a.weeks, a.b_true, a.seed)
    b_sim = round(b_sim, 2)
    print("realised rank-revenue slope on the simulated chart: b_sim = %.2f" % b_sim)
    bs = sorted({b_sim, round(a.b_true, 2), 0.39, 0.95})
    S, A, B = u2.run(gw, gd, sp, wins, bs, a.out, designs=("publisher",))
    truth = {"ln_units_wk0_1": TAU_U / 2, "lnp_wk0_1": np.log(1 - DEPTH / 100) / 2,
             "units_elasticity": TAU_U / np.log(1 - DEPTH / 100)}
    rows = []
    for spec in A.spec.unique():
        r = A[(A.spec == spec)].set_index("outcome")
        bb = B[(B["sample"] == spec) & (B.outcome == "ln_units")].set_index("b")
        rows.append({"sample": spec, "b_true": a.b_true, "b_sim": b_sim,
                     "ln_units_wk0_1_true": truth["ln_units_wk0_1"],
                     "ln_units_wk0_1_est_at_b_sim": float(r.loc["lu_%.2f" % b_sim, "avg_wk0_1"]),
                     "ln_units_wk0_1_se_at_b_sim": float(r.loc["lu_%.2f" % b_sim, "se_wk0_1"]),
                     "lnp_wk0_1_true": truth["lnp_wk0_1"], "lnp_wk0_1_est": float(r.loc["lnp", "avg_wk0_1"]),
                     "elasticity_true": truth["units_elasticity"],
                     "elasticity_est_at_b_sim": float(bb.loc[b_sim, "coef"]),
                     "elasticity_se_at_b_sim": float(bb.loc[b_sim, "se"]),
                     "n_treated": int(r.loc["lnp", "n_treated"])})
    chk = pd.DataFrame(rows)
    chk.to_csv(os.path.join(a.out, "check.csv"), index=False)
    json.dump({"settings": vars(a), "tau_units": TAU_U, "depth": DEPTH, "truth": truth,
               "results": chk.to_dict(orient="records")}, open(os.path.join(a.out, "check.json"), "w"), indent=1, default=float)
    print(chk.T.to_string())


if __name__ == "__main__":
    main()
