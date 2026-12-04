"""Step O (DECISIONS.md O1, issue #15): robustness check for analysis 3 (D3, 29_dynamic_discount.py) on the best
custom-discount depth for one game under Steam's rules.

A policy is a depth d (10-95%), a length L (1-14 days) and a gap g from the end of one discount to the start of the
next (30 days or more; Valve's discounts page, checked 3 Dec 2026). Steam's seasonal sales are held fixed. Revenue
over a year is compared with never discounting and with the typical custom discount in the data (67% for 7 days,
every 31 days).

How a discount moves demand (O1.2). The elasticities were estimated on the month's AVERAGE price, so a discount of
depth d for L days is read as cutting the month's average price by d x L / 30. Full-price days keep their demand;
all extra demand falls on the sale days, at the sale price. The month's demand relative to a month without a
discount, M, comes from a logit in the average price whose elasticity at the estimation sample's mean average price
equals the estimate (headline), or from a constant elasticity (sensitivity):
    logit:     M = exp(|e| * d * L / (30 * rbar))         rbar = mean(price_avg / list_price) in that sample
    constant:  M = (1 - d * L / 30) ** e
Fatigue (Model 6, pre3_clean, review lift) shifts ln M by b_dep * (d - dbar_prev) [pts] + b_gap * (ln(1 + g) - lbar),
centred on the means of its estimation sample; in a steady state the previous discount has the same depth and gap.
Revenue in the 30 days that start with a sale, in full-price days' revenue: (30 - L) + (1 - d) * (30 M - 30 + L).
The cycle lasts L + g days, so the gain over never discounting is 100 * (that - 30) / (L + g) percent of revenue.

Inputs (read-only): results/itad/event_studies/alpha_by_tier.csv (shipped 2SLS, -3.65), results/poisson_age6/
elasticity_poisson_iv.csv (6-month Poisson IV, -2.25), results/saturation_v2/saturation_results.csv (fatigue), and the
local panels they came from, used to rebuild each estimation sample. Each rebuild stops the script unless it
reproduces the shipped number (row counts, or coefficients to 1e-8).
What is chosen (O1.4, decided 4 Dec): only the depth. Length is not identified, because the elasticities see only the
month's average price (a 67%-off week and a 33%-off fortnight look the same), so the model would always pick 14 days;
results are reported for 7 days (the typical length, headline) and 14. The gap is held at the typical 31 days: within
the data's support nothing prices frequency, so the model would always pick the 30-day minimum. Fatigue is a
sensitivity only, because it was measured on discounts at least about 115 days apart (5th percentile).

Outputs (refuses to overwrite): <out>/results.json, scenarios.csv, iteration.csv, bootstrap.csv, depth_paths.csv

Usage (from submission/src/):
  uv run python -I 30_discount_depth_robustness.py --data ../data --out output/discount_opt
"""
import argparse
import importlib.util
import json
import os
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
T0 = time.time()

# Steam's rules for custom discounts (partner.steamgames.com/doc/marketing/discounts, checked 3 Dec 2026)
RULES = {"depth_min": 10, "depth_max": 95, "length_min": 1, "length_max": 14, "gap_min": 30}
DEPTHS = np.arange(RULES["depth_min"], RULES["depth_max"] + 1)          # percent
LENGTHS_REPORTED = (7, 14)          # O1.4: our elasticities cannot tell depth from length, so length is not chosen


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def stop(msg):
    sys.exit("check failed: " + msg)


# ---------------------------------------------------------------- inputs
def elasticity_inputs(data, itad):
    """The two elasticity scenarios, and rbar = mean(price_avg / list_price) over each estimation sample's rows."""
    p27 = load("p27", "27_poisson.py")
    es = p27.es
    a = pd.read_csv(os.path.join(RES, "itad", "event_studies", "alpha_by_tier.csv"))
    ship = a[(a.variant == "all_event_months") & (a.subset == "pooled") & (a.spec == "log")].iloc[0]
    el6 = pd.read_csv(os.path.join(RES, "poisson_age6", "elasticity_poisson_iv.csv"))
    pois = el6[(el6.spec == "log") & (el6.instrument == "D+0")].iloc[0]

    gm, sp, months, _ = p27.load_data(data, itad)
    f_pos, info = es.monthly_stacks(gm, sp, months, es.KM_ALPHA, ctrl_k_hi=1, need_q_pos=True)
    if not p27.same_as_shipped(info, "alpha_events_by_month_all_event_months.csv"):
        stop("the 2SLS sample's events differ from results/itad/event_studies/alpha_events_by_month_all_event_months.csv")
    if len(f_pos) != int(ship.n_obs):
        stop("2SLS sample has %d rows, shipped %d" % (len(f_pos), ship.n_obs))
    f_all, _ = es.monthly_stacks(gm, sp, months, es.KM_ALPHA, ctrl_k_hi=1, need_q_pos=False)
    rel, _ = p27.release_dates(data)
    f6 = p27.age_filter(f_all, rel, 6, {}, "elasticity_all_months")
    f6, _ = p27.drop_allzero(f6)
    if len(f6) != int(pois.piv_all_months_n_obs):
        stop("6-month Poisson IV sample has %d rows, shipped %d" % (len(f6), pois.piv_all_months_n_obs))

    def ratio(f):
        r = (f.price_avg / f.list_price).to_numpy(float)
        if not np.all(np.isfinite(r)) or (r <= 0).any() or (r > 1 + 1e-9).any():
            stop("price_avg / list_price outside (0, 1]")
        cut = 1 - r[(f.treated == 1).to_numpy() & (f.k == 0).to_numpy()]
        return float(r.mean()), float(np.percentile(cut, 95))

    rb_s, cut95_s = ratio(f_pos)
    rb_p, cut95_p = ratio(f6)
    return {"shipped_2sls": {"label": "Shipped 2SLS, all games", "elasticity": float(ship.elasticity),
                             "se": float(ship.se), "rbar": rb_s, "avg_price_cut_p95_treated_month0": cut95_s,
                             "sample_rows": int(len(f_pos)), "source": "results/itad/event_studies/alpha_by_tier.csv"},
            "poisson_age6": {"label": "Poisson IV, games 6+ months old", "elasticity": float(pois.piv_all_months_coef),
                             "se": float(pois.piv_all_months_boot_se), "rbar": rb_p,
                             "avg_price_cut_p95_treated_month0": cut95_p, "sample_rows": int(len(f6)),
                             "source": "results/poisson_age6/elasticity_poisson_iv.csv"}}


def fatigue_inputs(nl_panel, itad):
    """Rebuild Model 6's pre3_clean review-lift regression (15_saturation.py, --extra-specs) and stop unless it
    reproduces the shipped coefficients; return them with the means and gap range of its estimation sample."""
    s15 = load("s15", "15_saturation.py")
    sp = pd.read_parquet(os.path.join(itad, "panels", "spells_itad.parquet"))
    e = s15.events(sp)
    D = pd.read_parquet(nl_panel, columns=["appid", "month", "q_reviews", "share_days_disc"])
    q = D.pivot(index="appid", columns="month", values="q_reviews")
    months = list(q.columns)
    pos = {m: i for i, m in enumerate(months)}
    Q = np.log(q.where(q > 0).to_numpy(float))
    em = e.drop_duplicates(["appid", "month"]).copy()
    r_ = pd.Index(q.index).get_indexer(em.appid)
    c_ = np.array([pos.get(m, -1) for m in em.month])
    ok = (r_ >= 0) & (c_ >= 3)
    lift = np.full(len(em), np.nan)
    rr, cc = r_[ok], c_[ok]
    lift[ok] = Q[rr, cc] - np.mean(np.stack([Q[rr, cc - 1], Q[rr, cc - 2], Q[rr, cc - 3]]), axis=0)
    em["review_lift"] = lift
    sd = D.pivot(index="appid", columns="month", values="share_days_disc").reindex(index=q.index, columns=months).to_numpy(float)
    pre3 = np.zeros(len(em), bool)
    pre3[ok] = (sd[rr, cc - 1] == 0) & (sd[rr, cc - 2] == 0) & (sd[rr, cc - 3] == 0)
    X2 = ["n_prev91_180"] + [c for c in s15.X if c != "n_prev180"]
    d = em[pre3].copy()
    row = s15.fit(d.copy(), "review_lift", "pre3_clean (added after results)", "review_lift_month0", X=X2)
    ref = pd.read_csv(os.path.join(RES, "saturation_v2", "saturation_results.csv"))
    ref = ref[ref.spec.str.startswith("pre3_clean")].iloc[0]
    for c in ("n_events", "b_prev_depth", "se_prev_depth", "b_log_days_since_prev", "se_log_days_since_prev"):
        if not np.isclose(row[c], ref[c], rtol=0, atol=1e-8):
            stop("fatigue regression does not reproduce %s: %r vs shipped %r" % (c, row[c], ref[c]))
    used = d.dropna(subset=["review_lift"] + X2)
    used, _ = s15.drop_singletons(used, ["appid", "month"])
    if len(used) != int(ref.n_events):
        stop("fatigue sample has %d events, shipped %d" % (len(used), ref.n_events))
    gaps = np.expm1(used.log_days_since_prev)
    return {"b_dep": float(row["b_prev_depth"]), "se_dep": float(row["se_prev_depth"]),
            "b_gap": float(row["b_log_days_since_prev"]), "se_gap": float(row["se_log_days_since_prev"]),
            "mean_prev_depth": float(used.prev_depth.mean()), "mean_log1p_gap": float(used.log_days_since_prev.mean()),
            "gap_p5": float(np.percentile(gaps, 5)), "gap_median": float(np.median(gaps)), "n_events": int(len(used)),
            "source": "results/saturation_v2/saturation_results.csv (pre3_clean)"}


def typical_policy(itad):
    """Median custom discount in the data: depth and length over all custom spells, gap over spells since Apr 2022."""
    sp = pd.read_parquet(os.path.join(itad, "panels", "spells_itad.parquet"))
    c = sp[sp.custom & ~sp.left_censored]
    late = c[c.period == "Apr2022+"]
    return {"depth": float(c.depth.median()), "length": float(c.days.median()),
            "gap": float(late.days_since_prev_spell.median()), "n_custom_spells": int(len(c)),
            "depth_p5": float(c.depth.quantile(0.05)), "depth_p95": float(c.depth.quantile(0.95))}


# ---------------------------------------------------------------- model
def month_lift(d, L, e, rbar, form):
    """Demand in the 30 days starting with a sale, relative to 30 full-price days (before fatigue)."""
    cut = d * L / 30.0
    if form == "logit":
        return np.exp(abs(e) * cut / rbar)
    return (1 - cut) ** e


def gain(d_pct, L, g, e, rbar, form, fat, b_dep, b_gap):
    """Percent change in a year's revenue against never discounting, for policies (broadcast arrays)."""
    d = d_pct / 100.0
    shift = b_dep * (d_pct - fat["mean_prev_depth"]) + b_gap * (np.log1p(g) - fat["mean_log1p_gap"])
    M = month_lift(d, L, e, rbar, form) * np.exp(shift)
    event = (30 - L) + (1 - d) * (30 * M - 30 + L)
    return 100 * (event - 30) / (L + g)


def best_depth(L, g, e, rbar, form, fat, b_dep, b_gap):
    G = gain(DEPTHS, L, g, e, rbar, form, fat, b_dep, b_gap)
    i = int(np.argmax(G))
    return int(DEPTHS[i]), float(G[i]), G


def iterate_depth(L, g, e, rbar, form, fat, b_dep, b_gap, d0=0.5, tol=1e-10):
    """Session 21's iteration for the depth at fixed L and g: at each candidate, evaluate the month's demand
    elasticity with respect to its average price, then move the depth with a Newton step on the first-order
    condition. Returns the path (depth, gain, month elasticity at that depth)."""
    f = lambda x: gain(100 * x, L, g, e, rbar, form, fat, b_dep, b_gap)
    h, x, path = 1e-5, d0, []
    for _ in range(50):
        p_avg = 1 - x * L / 30.0
        el = -abs(e) * p_avg / rbar if form == "logit" else e         # month elasticity at this average price
        path.append({"step": len(path), "depth_pct": 100 * x, "gain_pct": float(f(x)), "month_elasticity": float(el)})
        d1 = (f(x + h) - f(x - h)) / (2 * h)
        d2 = (f(x + h) - 2 * f(x) + f(x - h)) / h ** 2
        x_new = min(max(x - d1 / d2, 0.10), 0.95) if d2 < 0 else min(max(x + 0.05 * np.sign(d1), 0.10), 0.95)
        if abs(x_new - x) < tol:
            break
        x = x_new
    curv = (f(x + 0.01) - 2 * f(x) + f(x - 0.01)) / 0.01 ** 2 / 1e4      # gain change per (pt)^2
    return path, float(curv)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--nl-panel", default="output/nested_logit/panel/demand_month.parquet")
    ap.add_argument("--out", default="output/discount_opt")
    ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "results.json")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    os.makedirs(a.out, exist_ok=True)
    if min(DEPTHS) < 10 or max(DEPTHS) > 95 or not all(1 <= L <= 14 for L in LENGTHS_REPORTED):
        stop("the policy grid breaks Steam's rules")

    els = elasticity_inputs(a.data, a.itad)
    log("elasticity inputs: %s" % {k: (round(v["elasticity"], 3), round(v["rbar"], 4)) for k, v in els.items()})
    fat = fatigue_inputs(a.nl_panel, a.itad)
    log("fatigue reproduces Model 6: b_dep %.5f (%.5f), b_gap %.4f (%.4f); sample means prev depth %.1f, gap median %.0f days"
        % (fat["b_dep"], fat["se_dep"], fat["b_gap"], fat["se_gap"], fat["mean_prev_depth"], fat["gap_median"]))
    typ = typical_policy(a.itad)
    log("typical custom policy: %s" % typ)
    if typ["gap"] < RULES["gap_min"] - 2:
        stop("the typical gap (%.0f days) is below Steam's cooldown" % typ["gap"])

    R = {"run_started": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "rules": RULES, "elasticities": els,
         "fatigue": fat, "typical_policy": typ, "boot": a.boot, "seed": 634, "lengths": LENGTHS_REPORTED,
         "gap": typ["gap"], "price_source": "IsThereAnyDeal (isthereanydeal.com)", "scenarios": []}
    g = typ["gap"]
    best_rows, iter_rows, path_rows = [], [], []
    scen = [(k, form, fz, L) for k in els for form in ("logit", "constant") for fz in ("off", "on")
            for L in LENGTHS_REPORTED]
    for k, form, fz, L in scen:
        e, rbar = els[k]["elasticity"], els[k]["rbar"]
        b_dep = fat["b_dep"] if fz == "on" else 0.0
        d, G, curve = best_depth(L, g, e, rbar, form, fat, b_dep, 0.0)
        at = lambda x: float(gain(x, L, g, e, rbar, form, fat, b_dep, 0.0))
        row = {"elasticity": k, "form": form, "fatigue": fz, "length": L, "gap": g, "best_depth": d,
               "best_gain_pct": G, "gain_at_typical_depth_pct": at(typ["depth"]),
               "typical_depth_loss_vs_best_pts": G - at(typ["depth"]),
               "gain_best_minus10_pct": at(max(d - 10, 10)), "gain_best_plus10_pct": at(min(d + 10, 95)),
               "best_depth_outside_observed_5_95": not (typ["depth_p5"] <= d <= typ["depth_p95"]),
               "avg_price_cut_above_observed_p95": d * L / 3000 > els[k]["avg_price_cut_p95_treated_month0"],
               "fatigue_extrapolated": fz == "on" and g < fat["gap_p5"]}
        for dd, gg in zip(DEPTHS, curve):
            path_rows.append({"elasticity": k, "form": form, "fatigue": fz, "length": L, "gap": g,
                              "depth": int(dd), "gain_pct": float(gg)})
        path, curv = iterate_depth(L, g, e, rbar, form, fat, b_dep, 0.0)
        for p in path:
            iter_rows.append({"elasticity": k, "form": form, "fatigue": fz, "length": L, "gap": g, **p})
        row.update({"iteration_steps": len(path) - 1, "iteration_depth_pct": path[-1]["depth_pct"],
                    "curvature_gain_per_pt2": curv})
        if abs(path[-1]["depth_pct"] - d) > 0.51 and 10 < d < 95:
            stop("iteration (%.2f) and grid (%d) disagree for %s %s %s %d" % (path[-1]["depth_pct"], d, k, form, fz, L))
        best_rows.append(row)
        log("%-13s %-8s fatigue %-3s L %2d: best depth %d%%, gain %+.1f%% a year; typical %d%% gives %+.1f%%; "
            "iteration %d steps -> %.1f%%" % (k, form, fz, L, d, G, typ["depth"], row["gain_at_typical_depth_pct"],
                                               row["iteration_steps"], row["iteration_depth_pct"]))

    # parametric bootstrap of the headline (logit): elasticity and depth fatigue drawn from their SEs
    rng = np.random.default_rng(634)
    boot = []
    for k in els:
        e_draw = np.minimum(rng.normal(els[k]["elasticity"], els[k]["se"], a.boot), -1e-6)
        bd = rng.normal(fat["b_dep"], fat["se_dep"], a.boot)
        for i in range(a.boot):
            for fz in ("off", "on"):
                for L in LENGTHS_REPORTED:
                    b_dep = bd[i] if fz == "on" else 0.0
                    d, G, _ = best_depth(L, g, e_draw[i], els[k]["rbar"], "logit", fat, b_dep, 0.0)
                    t = float(gain(typ["depth"], L, g, e_draw[i], els[k]["rbar"], "logit", fat, b_dep, 0.0))
                    boot.append({"elasticity": k, "fatigue": fz, "length": L, "draw": i, "e": e_draw[i],
                                 "b_dep": b_dep, "best_depth": d, "best_gain_pct": G, "typical_gain_pct": t})
        log("bootstrap %s done" % k)
    B = pd.DataFrame(boot)
    R["bootstrap_logit"] = []
    for (k, fz, L), g_ in B.groupby(["elasticity", "fatigue", "length"]):
        R["bootstrap_logit"].append({
            "elasticity": k, "fatigue": fz, "length": int(L), "best_depth_median": float(g_.best_depth.median()),
            "best_depth_p5": float(g_.best_depth.quantile(0.05)), "best_depth_p95": float(g_.best_depth.quantile(0.95)),
            "share_best_below_typical": float((g_.best_depth < typ["depth"]).mean()),
            "share_typical_gain_negative": float((g_.typical_gain_pct < 0).mean())})
    R["scenarios"] = best_rows
    pd.DataFrame(best_rows).to_csv(os.path.join(a.out, "scenarios.csv"), index=False)
    pd.DataFrame(iter_rows).to_csv(os.path.join(a.out, "iteration.csv"), index=False)
    pd.DataFrame(path_rows).to_csv(os.path.join(a.out, "depth_paths.csv"), index=False)
    B.to_csv(os.path.join(a.out, "bootstrap.csv"), index=False)
    with open(os.path.join(a.out, "results.json"), "w") as fh:
        json.dump(R, fh, indent=1, default=float)
    log("done")


if __name__ == "__main__":
    main()
