"""Analysis 3, step A (DECISIONS.md D3.1): aggregate moments the dynamic discount model needs and that the shipped
results do not hold. Writes aggregates only (means, medians, counts); no game-level rows leave this script.

1. Regressor means of Model 6's weekly top-100 fatigue regressions (15_saturation.py, outcome top100_lift_wk0_1),
   for the "all_events" and "publisher_timed" samples, rebuilt with 15_saturation.py's own functions. The fatigue
   coefficients are centred at these means, so a policy equal to the average one leaves the lift unchanged. The rebuilt
   sample must reproduce the shipped event counts (saturation_v2/saturation_results.csv) or the script stops.
2. The observed publisher-timed (custom) discount policy from 28 Mar 2022 on (Valve's 30-day cool-down): median and
   quartiles of depth, duration and days between discounts, and median list price per price tier, so the model can be
   evaluated at what publishers actually do.

Needs the ITAD panels (output/itad/panels/spells_itad.parquet, game_week_itad.parquet). Everything else in
Analysis 3 (29_dynamic_discount.py) runs from submission/results/ and this script's JSON.

Example:
  uv run python -I 29a_discount_policy_moments.py --itad ../../../team_rocket_itad_data/output/itad \\
      --out output/discount_moments
"""
import argparse
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from nl_common import drop_singletons  # noqa: E402

spec = importlib.util.spec_from_file_location("sat", os.path.join(HERE, "15_saturation.py"))
sat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sat)

CHANGE = pd.Timestamp("2022-03-28")
TIERS = [("tier_lt10", 0, 10), ("tier_10to20", 10, 20), ("tier_ge20", 20, np.inf)]  # 23_itad_event_studies tiers


def q(x):
    x = pd.Series(x).dropna()
    return dict(n=int(len(x)), p25=float(x.quantile(.25)), median=float(x.median()), p75=float(x.quantile(.75)),
                mean=float(x.mean()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--results", default="../results")
    ap.add_argument("--out", default="output/discount_moments")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("refusing to overwrite %s" % a.out)
    P = os.path.join(a.itad, "panels")
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    print("spells", len(sp), flush=True)
    assert sp.spell_id.is_unique, "one row per spell"

    # ---- 1. weekly fatigue sample, as in 15_saturation.py main()
    e = sat.events(sp)
    print("clean events with history", len(e), flush=True)
    gw = pd.read_parquet(os.path.join(P, "game_week_itad.parquet"), columns=["appid", "week_start", "top100"])
    assert not gw.duplicated(["appid", "week_start"]).any(), "one row per game-week"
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
    print("weekly events with lift", int(np.isfinite(tl).sum()), flush=True)

    ref = pd.read_csv(os.path.join(a.results, "saturation_v2", "saturation_results.csv"))
    ref = ref[ref.outcome == "top100_lift_wk0_1"].set_index("spec")
    out = {"fatigue_sample_means": {}}
    for label, d in (("all_events", ew), ("publisher_timed", ew[ew.custom])):
        d = d.dropna(subset=["top100_lift"] + sat.X)
        d, n_single = drop_singletons(d, ["appid", "month"])
        n_ref = int(ref.loc[label, "n_events"])
        print("%-16s rebuilt %d events (singletons dropped %d), shipped %d" % (label, len(d), n_single, n_ref), flush=True)
        if len(d) != n_ref or abs(d.top100_lift.mean() - ref.loc[label, "mean_outcome"]) > 1e-9:
            sys.exit("rebuilt %s sample does not match saturation_v2: stop" % label)
        out["fatigue_sample_means"][label] = dict(
            n_events=int(len(d)), mean_top100_lift=float(d.top100_lift.mean()),
            mean_prev_depth=float(d.prev_depth.mean()), mean_log_days_since_prev=float(d.log_days_since_prev.mean()),
            mean_n_prev180=float(d.n_prev180.mean()), mean_depth=float(d.depth.mean()),
            mean_days=float(d.days.mean()), median_days=float(d.days.median()),
            median_days_since_prev=float(d.days_since_prev_spell.median()))

    # ---- 2. observed custom-discount policy under the 30-day rule
    c = sp[sp.custom & ~sp.left_censored & (sp.start >= CHANGE)].copy()
    print("custom spells from 2022-03-28", len(c), flush=True)
    assert c.depth.between(0, 100).all() and (c.days >= 1).all(), "depth in 0-100, duration >= 1 day"
    gap = c.days_since_prev_spell.where(c.days_since_prev_spell >= 0)
    out["observed_custom_policy_from_2022-03-28"] = dict(
        n_spells=int(len(c)), n_games=int(c.appid.nunique()), depth_pts=q(c.depth), duration_days=q(c.days),
        days_since_prev_spell_end=q(gap), share_duration_le_14=float((c.days <= 14).mean()),
        share_gap_ge_30=float((gap >= 30).mean()))
    tiers = {}
    for name, lo, hi in TIERS:
        g = c[(c.list_price >= lo) & (c.list_price < hi)]
        tiers[name] = dict(n_spells=int(len(g)), n_games=int(g.appid.nunique()), list_price=q(g.list_price),
                           depth_pts=q(g.depth), duration_days=q(g.days))
    tiers["pooled"] = dict(n_spells=int(len(c)), n_games=int(c.appid.nunique()), list_price=q(c.list_price),
                           depth_pts=q(c.depth), duration_days=q(c.days))
    out["by_tier"] = tiers
    os.makedirs(a.out)
    with open(os.path.join(a.out, "moments.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
