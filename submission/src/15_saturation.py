"""IMPROVEMENTS_RUNBOOK.md I8 (run as NEXT_STEPS_RUNBOOK.md S4 on the 2019-2026 ITAD panels): discount fatigue.

Question: does a discount lift demand less when the game has discounted often, recently, or deeply before?

Events: clean ITAD discount spells (no discount in the 14 observed days before; not left-censored), publisher-timed and
platform, starting 2019-07-01 or later (180 days of price history; ITAD data start 2019-01-01); the first spell
starting in a game-month (monthly outcome) / game-week (weekly outcome).
Outcomes:
  1. month-0 review lift = ln q_m - mean(ln q_{m-3..m-1}), q > 0 in all four months (reviews from the
     nested-logit panel, output/nested_logit/panel/demand_month.parquet: ITAD prices, both histogram folders);
  2. weekly top-100 lift (top-seller universe: games in the top 100 >= 4 times): mean top-100 indicator in event
     weeks 0-1 minus weeks -4..-1 (output/itad/panels/game_week_itad.parquet).
Regressors: number of the game's spells starting in the previous 180 days; log(1 + days since the previous spell end)
(spells_itad.days_since_prev_spell); the previous spell's depth (pts); current depth bins (1-24, 25-49, 50-74, 75+);
platform indicator (spell overlaps a platform window). Game FE + calendar-month FE (alternating projections,
nl_common.demean_fe); SEs clustered by game.
Specs: all events; publisher-timed only; before / from the Mar 2022 cool-down change; Mendeley games only.
--extra-specs (ADDED AFTER RESULTS, 20 Nov 19:45; off by default, so the default run reproduces output/saturation/):
  "pre3_clean": monthly outcome for events with no discount day in months m-3..m-1, so earlier discounts cannot
  inflate the baseline of the lift; the frequency regressor is then the number of spells starting 91-180 days
  before (n_prev91_180) instead of n_prev180.

Output: output/saturation/ {saturation_results.csv, events_summary.json}

Example:
  sbatch --job-name=s4_i8 --mem=32G --time=01:00:00 run_py.sbatch 15_saturation.py
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nl_common import demean_fe, drop_singletons  # noqa: E402

START = pd.Timestamp("2019-07-01")
CHANGE = pd.Timestamp("2022-03-28")
X = ["n_prev180", "log_days_since_prev", "prev_depth", "depth_25_49", "depth_50_74", "depth_75p", "platform"]


def events(sp):
    s = sp.sort_values(["appid", "start"]).copy()
    s["prev_depth"] = s.groupby("appid").depth.shift()
    starts = s.groupby("appid").start.apply(lambda x: x.values.astype("datetime64[D]"))
    n = []
    for r in s[["appid", "start"]].itertuples():
        x = starts[r.appid]
        d = np.datetime64(r.start, "D")
        n.append(int(np.searchsorted(x, d) - np.searchsorted(x, d - np.timedelta64(180, "D"))))
    s["n_prev180"] = n
    n2 = []
    for r in s[["appid", "start"]].itertuples():
        x = starts[r.appid]
        d = np.datetime64(r.start, "D")
        n2.append(int(np.searchsorted(x, d - np.timedelta64(90, "D")) - np.searchsorted(x, d - np.timedelta64(180, "D"))))
    s["n_prev91_180"] = n2
    s["log_days_since_prev"] = np.log1p(s.days_since_prev_spell)
    e = s[s.clean & ~s.left_censored & (s.start >= START)].copy()
    e = e.dropna(subset=["prev_depth", "log_days_since_prev"])        # a previous spell exists
    e["platform"] = e.overlaps_sale.astype(float)
    e["depth_25_49"] = ((e.depth >= 25) & (e.depth < 50)).astype(float)
    e["depth_50_74"] = ((e.depth >= 50) & (e.depth < 75)).astype(float)
    e["depth_75p"] = (e.depth >= 75).astype(float)
    e["month"] = e.start.dt.to_period("M").astype(str)
    return e


def fit(d, y, label, outcome, X=X):
    d = d.dropna(subset=[y] + X)
    d, n_single = drop_singletons(d, ["appid", "month"])
    if len(d) < 200:
        return None
    fes = [pd.factorize(d.appid)[0], pd.factorize(d.month)[0]]
    M, _ = demean_fe(d[[y] + X].to_numpy(float), fes)
    dm = pd.DataFrame(M, columns=[y] + X, index=d.index)
    xs = [c for c in X if dm[c].std() > 1e-12]
    cl = pd.Series(pd.factorize(d.appid)[0], index=d.index)
    r = IV2SLS(dm[y], dm[xs], None, None).fit(cov_type="clustered", clusters=cl, debiased=True)
    row = dict(spec=label, outcome=outcome, n_events=int(len(d)), n_games=int(d.appid.nunique()),
               singletons_dropped=int(n_single), mean_outcome=float(d[y].mean()),
               mean_n_prev180=float(d.n_prev180.mean()), sd_n_prev180=float(d.n_prev180.std()))
    for c in xs:
        row["b_" + c], row["se_" + c], row["p_" + c] = float(r.params[c]), float(r.std_errors[c]), float(r.pvalues[c])
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--nl-panel", default="output/nested_logit/panel/demand_month.parquet")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--out", default="output/saturation")
    ap.add_argument("--extra-specs", action="store_true", help="add the pre3_clean spec (added after results)")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "saturation_results.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(a.out, exist_ok=True)
    P = os.path.join(a.itad, "panels")
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    men = set(pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid"]).appid.astype(int))
    e = events(sp)
    S = {"clean_events_with_history": int(len(e)), "publisher_timed": int(e.custom.sum())}

    # outcome 1: month-0 review lift
    D = pd.read_parquet(a.nl_panel, columns=["appid", "month", "q_reviews", "share_days_disc"])
    q = D.pivot(index="appid", columns="month", values="q_reviews")
    months = list(q.columns)
    pos = {m: i for i, m in enumerate(months)}
    Q = np.log(q.where(q > 0).to_numpy(float))
    ai = pd.Index(q.index)
    em = e.drop_duplicates(["appid", "month"]).copy()
    r_ = ai.get_indexer(em.appid)
    c_ = np.array([pos.get(m, -1) for m in em.month])
    ok = (r_ >= 0) & (c_ >= 3)
    lift = np.full(len(em), np.nan)
    rr, cc = r_[ok], c_[ok]
    lift[ok] = Q[rr, cc] - np.mean(np.stack([Q[rr, cc - 1], Q[rr, cc - 2], Q[rr, cc - 3]]), axis=0)
    em["review_lift"] = lift
    sd = D.pivot(index="appid", columns="month", values="share_days_disc").reindex(index=q.index, columns=months).to_numpy(float)
    pre3 = np.zeros(len(em), bool)
    pre3[ok] = (sd[rr, cc - 1] == 0) & (sd[rr, cc - 2] == 0) & (sd[rr, cc - 3] == 0)
    em["pre3_clean"] = pre3
    S["monthly_events_with_lift"] = int(np.isfinite(lift).sum())

    # outcome 2: weekly top-100 lift, top-seller universe
    gw = pd.read_parquet(os.path.join(P, "game_week_itad.parquet"), columns=["appid", "week_start", "top100"])
    cnt = gw.groupby("appid").top100.sum()
    uni = set(cnt.index[cnt >= 4])
    t = gw[gw.appid.isin(uni)].pivot(index="appid", columns="week_start", values="top100")
    wk = pd.DatetimeIndex(t.columns)
    T = t.to_numpy(float)
    ew = e[e.appid.isin(uni)].copy()
    ew["week"] = ew.start - pd.to_timedelta((ew.start.dt.day_of_week - 1) % 7, unit="D")
    ew = ew.drop_duplicates(["appid", "week"])
    ri = pd.Index(t.index).get_indexer(ew.appid)
    wi = wk.get_indexer(ew.week)
    okw = (ri >= 0) & (wi >= 4) & (wi + 1 < len(wk))
    tl = np.full(len(ew), np.nan)
    r2, w2 = ri[okw], wi[okw]
    tl[okw] = (T[r2, w2] + T[r2, w2 + 1]) / 2 - (T[r2, w2 - 1] + T[r2, w2 - 2] + T[r2, w2 - 3] + T[r2, w2 - 4]) / 4
    ew["top100_lift"] = tl
    S["weekly_events_with_lift"] = int(np.isfinite(tl).sum())
    S["top_seller_universe_games"] = len(uni)

    rows = []
    for outcome, d0, y in (("review_lift_month0", em, "review_lift"), ("top100_lift_wk0_1", ew, "top100_lift")):
        specs = [("all_events", d0), ("publisher_timed", d0[d0.custom]), ("before_2022-03-28", d0[d0.start < CHANGE]),
                 ("from_2022-03-28", d0[d0.start >= CHANGE]), ("mendeley_only", d0[d0.appid.isin(men)])]
        for label, d in specs:
            r = fit(d.copy(), y, label, outcome)
            if r:
                rows.append(r)
                print("%-20s %-18s N %6d  n_prev180 %+.4f (%.4f)  log_days_since %+.4f (%.4f)  prev_depth %+.5f (%.5f)" % (
                    outcome, label, r["n_events"], r["b_n_prev180"], r["se_n_prev180"], r["b_log_days_since_prev"],
                    r["se_log_days_since_prev"], r["b_prev_depth"], r["se_prev_depth"]), flush=True)
    if a.extra_specs:
        X2 = ["n_prev91_180"] + [c for c in X if c != "n_prev180"]
        d = em[em.pre3_clean].copy()
        S["pre3_clean_events"] = int(np.isfinite(d.review_lift).sum())
        r = fit(d, "review_lift", "pre3_clean (added after results)", "review_lift_month0", X=X2)
        if r:
            rows.append(r)
            print("pre3_clean N %d  n_prev91_180 %+.4f (%.4f)  log_days_since %+.4f (%.4f)  prev_depth %+.5f (%.5f)" % (
                r["n_events"], r["b_n_prev91_180"], r["se_n_prev91_180"], r["b_log_days_since_prev"], r["se_log_days_since_prev"],
                r["b_prev_depth"], r["se_prev_depth"]), flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "saturation_results.csv"), index=False)
    json.dump(S, open(os.path.join(a.out, "events_summary.json"), "w"), indent=1)
    print(json.dumps(S, indent=1))


if __name__ == "__main__":
    main()
