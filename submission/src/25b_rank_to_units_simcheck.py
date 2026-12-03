"""Step U1.2 (DECISIONS.md): check that 25_rank_to_units.py recovers a known slope on simulated data.

Simulates a weekly chart in which revenue is exactly A_t * rank^(-B): 150 items with persistent popularity
(AR(1) around a game mean), the top 100 charted each week, 20% of days at half price, a game-specific
reviews-per-sale ratio and review noise. Writes the simulated inputs, runs 25_rank_to_units.py on them, and
exits non-zero if the headline b is more than TOL from B.

--floor-share F (U1.6, added after review) adds reviews that do not come from this month's buyers: a constant
number per game and month, set so that it is a share F of the game's average monthly reviews (for example reviews
from earlier owners). The check then measures the bias that floor causes in b instead of passing or failing.

Usage:
  uv run python -I 25b_rank_to_units_simcheck.py                       # writes output/rank_units_simcheck/
  uv run python -I 25b_rank_to_units_simcheck.py --b 1.2 --out output/rank_units_simcheck_b12
  uv run python -I 25b_rank_to_units_simcheck.py --floor-share 0.5 --out output/rank_units_simcheck_floor50
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

TOL = 0.05


def simulate(out, B, seed, floor_share=0.0):
    rng = np.random.default_rng(seed)
    n = 150
    weeks = pd.date_range("2019-04-02", "2020-08-04", freq="7D")   # Steam chart weeks start on Tuesday
    mu = rng.normal(0, 1.2, n)
    score = mu.copy()
    A = np.exp(rng.normal(12, 0.2, len(weeks)))
    rows = []
    for w, ws in enumerate(weeks):
        score = mu + 0.6 * (score - mu) + rng.normal(0, 0.5, n)
        rank = (-score).argsort().argsort() + 1
        rows += [(ws, 1000 + i, int(rank[i]), A[w] * rank[i] ** -B) for i in range(n)]
    wk = pd.DataFrame(rows, columns=["week_start", "appid", "rank", "rev"])
    os.makedirs(os.path.join(out, "inputs", "panels"), exist_ok=True)
    wk[wk["rank"] <= 100][["week_start", "appid", "rank"]].to_parquet(os.path.join(out, "inputs", "topsellers.parquet"))

    d = wk.loc[wk.index.repeat(7)].copy()
    d["date"] = d.week_start + pd.to_timedelta(d.groupby(level=0).cumcount(), unit="D")
    d["month"] = d.date.dt.strftime("%Y-%m")
    d = d[(d.month >= "2019-05") & (d.month <= "2020-07")]
    price = np.exp(rng.normal(3, 0.4, n))
    kappa = np.exp(rng.normal(-3.5, 0.5, n))                      # reviews per sale, a game constant
    d["disc"] = rng.random(len(d)) < 0.2
    d["p"] = price[d.appid - 1000] * np.where(d.disc, 0.5, 1.0)
    d["units"] = d.rev / 7 / d.p
    gm = d.groupby(["appid", "month"]).agg(units=("units", "sum"), price_avg=("p", "mean"),
                                           n_price_days=("p", "size"),
                                           share_days_disc=("disc", "mean")).reset_index()
    base = gm.units * kappa[gm.appid - 1000]                     # reviews from this month's buyers
    floor = base.groupby(gm.appid).transform("mean") * floor_share / (1 - floor_share)
    gm["q_reviews"] = np.round((base + floor) * np.exp(rng.normal(0, 0.15, len(gm))))
    gm.drop(columns="units").to_parquet(os.path.join(out, "inputs", "panels", "game_month.parquet"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--b", type=float, default=0.9, help="true slope (default 0.9)")
    ap.add_argument("--seed", type=int, default=634)
    ap.add_argument("--floor-share", type=float, default=0.0,
                    help="share of a game's average monthly reviews not from this month's buyers (default 0)")
    ap.add_argument("--out", default="output/rank_units_simcheck")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "check.json")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    if not 0 <= a.floor_share < 1:
        sys.exit("--floor-share must be in [0, 1)")
    simulate(a.out, a.b, a.seed, a.floor_share)
    here = os.path.dirname(os.path.abspath(__file__))
    subprocess.run([sys.executable, "-I", os.path.join(here, "25_rank_to_units.py"),
                    "--panels", os.path.join(a.out, "inputs", "panels"),
                    "--topsellers", os.path.join(a.out, "inputs", "topsellers.parquet"),
                    "--out", os.path.join(a.out, "estimate")], check=True, stdout=subprocess.DEVNULL)
    r = json.load(open(os.path.join(a.out, "estimate", "results.json")))
    check = {"true_b": a.b, "seed": a.seed, "floor_share": a.floor_share, "tolerance": TOL,
             "headline_b": r["headline"]["b"], "headline_b_se_bootstrap": r["headline"]["b_se_bootstrap"],
             "main_spec_b": r["main"]["b_hat"], "curvature_coef": r["check_curvature"]["coef"]["ln_rank_c2"],
             "price_test_delta": r["check_price"]["coef"]["ln_p"]}
    if a.floor_share == 0:
        check["pass"] = bool(abs(check["headline_b"] - a.b) <= TOL)
    else:                                                          # a bias study, not a test
        check["pass"] = None
        check["headline_b_over_true_b"] = check["headline_b"] / a.b
    with open(os.path.join(a.out, "check.json"), "w") as f:
        json.dump(check, f, indent=1)
    print(json.dumps(check, indent=1))
    sys.exit(0 if check["pass"] in (True, None) else 1)


if __name__ == "__main__":
    main()
