"""Analysis 3 (issue #15; DECISIONS.md D3.1-D3.3): dynamic discount optimization under Steam's rules.

A publisher repeats one custom discount: depth d (share off list), lasting L days, then a gap of G days with no
discount before the next one (Steam counts its cool-down from the end of one discount to the start of the next).
Seasonal sales are exempt from the cool-down and are left out of the model. Each cycle lasts L + G days.

Average daily revenue over a cycle, relative to never discounting (baseline units 1 a day at list price P):

  R(d, L, G) = [ sum_{t=1..L} (1-d) * (1 + (m(d) - 1) * F * w_t)  +  (G - D) + D * exp(-delta) ] / (L + G)

  m(d)   gain now: logit demand, m = s(p)/s0 with s(p) = s0 e^{aPd} / (1 - s0 + s0 e^{aPd}). The own-price
         elasticity -a p (1 - s) moves with the price; with Steam-sized shares (s0 ~ 1e-4) m ~ e^{aPd}.
         a = Model 3's dollar alpha (alpha_by_tier.csv, all_event_months) for the price tier, P its median list price.
  F      discount fatigue (Model 6, saturation_v2 top100_lift_wk0_1): the share of the average lift a discount keeps,
         1 + [b_dep (100d - mean prev depth) + b_gap (ln(1+G) - mean) + b_n (n180 - mean)] / mean lift, floored at 0.
         In a steady cycle the previous depth is d, days since the previous discount is G and n180 = floor(180/(L+G)).
         Means come from 29a_discount_policy_moments.py, so the average policy in the data has F = 1.
  w_t    decay within a discount (Model 1, coefs_rank_publisher.csv top100 publisher): week 0 coefficient for days 1-7,
         week 1 for days 8-14, week 2 for days 15-21 (only used for the shadow value of the 14-day cap), scaled so
         the average day of a spell of the sample's mean length has weight 1 (alpha is a discount-month average).
  delta  pre-discount dip (Model 2, coefs_payoff.csv q_reviews pooled): mean of beta_-3 and beta_-2, months before
         the discount relative to month -1. Applied to the D = min(30, G) days before each discount.

Constraints (Steamworks discount rules): 10 <= depth <= 90 pts, 1 <= L <= 14 days, G >= 30 days. Grid search
(depth step 1 pt, L step 1 day, G 30-365 days step 1). Bootstrap: 1,000 draws (seed 634) of every coefficient from
independent normals with its shipped standard error (covariances are not shipped); each draw is re-optimized.

Outputs (aggregates only) in --out: results.json, scenarios.csv, path_depth.csv, path_gap.csv, bootstrap_draws.csv,
fatigue_depth_scale.csv (optimum with the depth-fatigue coefficient scaled; added after review, D3.4).

Example:
  uv run python -I 29_dynamic_discount.py --moments output/discount_moments/moments.json --out output/dynamic_discount
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

SEED = 634
DEPTHS = np.arange(10, 91)            # pts
LS = np.arange(1, 15)                 # days
GS = np.arange(30, 366)               # days
TIER_ORDER = ["pooled", "tier_lt10", "tier_10to20", "tier_ge20"]


# ----------------------------------------------------------------------------------------------- model primitives
def multiplier(d, aP, s0):
    """Logit units at depth d (share) relative to list price, for a product with inside share s0 at list."""
    e = np.exp(aP * d)
    return e / (1.0 - s0 + s0 * e)


def week_weights(beta_w, mean_days, max_days=21):
    """Daily weights w_1..w_max from weekly lift coefficients, scaled to average 1 over a mean-length spell."""
    w = np.repeat(np.asarray(beta_w, float), 7)[:max_days]
    full = int(np.floor(mean_days))
    avg = (w[:full].sum() + (mean_days - full) * w[full]) / mean_days
    return w / avg


def fatigue(depth_pts, G, C, p):
    """Share of the average lift kept, given previous depth, days since the previous discount and n starts in 180d."""
    n180 = np.floor(180.0 / C)
    x = (p["b_dep"] * (depth_pts - p["m_dep"]) + p["b_gap"] * (np.log1p(G) - p["m_gap"]) + p["b_n"] * (n180 - p["m_n"]))
    return np.maximum(0.0, 1.0 + x / p["lift"])


def cycle_revenue(depth_pts, L, G, p):
    """R(d, L, G), broadcasting over array inputs. depth_pts in points, L and G in days."""
    depth_pts, L, G = np.broadcast_arrays(np.asarray(depth_pts, float), np.asarray(L), np.asarray(G, float))
    d = depth_pts / 100.0
    C = L + G
    m = multiplier(d, p["aP"], p["s0"])
    W = np.concatenate([[0.0], np.cumsum(p["w"])])[L.astype(int)]          # sum of w_1..w_L
    F = fatigue(depth_pts, G, C, p) if p["use_fatigue"] else 1.0
    disc = (1 - d) * (L + (m - 1) * F * W)
    D = np.minimum(p["dip_days"], G)
    rest = (G - D) + D * np.exp(-p["delta"])
    return (disc + rest) / C


def optimize(p, depths=DEPTHS, Ls=LS, Gs=GS):
    R = cycle_revenue(depths[:, None, None], Ls[None, :, None], Gs[None, None, :], p)
    i = np.unravel_index(np.argmax(R), R.shape)
    return dict(depth=int(depths[i[0]]), L=int(Ls[i[1]]), G=int(Gs[i[2]]), R=float(R[i])), R


def static_optimum(p, depths=DEPTHS):
    """Short-run optimum: revenue per discount day (1-d) m(d), no fatigue, decay or dip."""
    r = (1 - depths / 100.0) * multiplier(depths / 100.0, p["aP"], p["s0"])
    return int(depths[np.argmax(r)]), r


def foc_iteration(a, P, s0, tol=1e-10, max_steps=10000):
    """Session 21: price -> share -> elasticity -> price. Logit FOC p = 1 / (a (1 - s(p))), s at list = s0."""
    v = np.log(s0 / (1 - s0)) + a * P                       # mean utility net of price, outside good normalized
    p_, steps, converged = P, 0, False
    for steps in range(1, max_steps + 1):
        s = np.exp(v - a * p_) / (1 + np.exp(v - a * p_))
        new = 1.0 / (a * (1 - s))
        if abs(new - p_) < tol:
            p_, converged = new, True
            break
        p_ = new
    s = np.exp(v - a * p_) / (1 + np.exp(v - a * p_))
    return dict(p_star=float(p_), steps=steps, converged=converged, share_at_p_star=float(s), elasticity_at_p_star=float(-a * p_ * (1 - s)),
                elasticity_at_list=float(-a * P * (1 - s0)))


# ----------------------------------------------------------------------------------------------- inputs
def load_inputs(res, moments, fat_spec):
    a = pd.read_csv(os.path.join(res, "itad", "event_studies", "alpha_by_tier.csv"))
    a = a[(a.variant == "all_event_months") & (a.spec == "dollar")].set_index("subset")
    sat = pd.read_csv(os.path.join(res, "saturation_v2", "saturation_results.csv"))
    sat = sat[sat.outcome == "top100_lift_wk0_1"].set_index("spec")
    rk = pd.read_csv(os.path.join(res, "itad", "event_studies", "coefs_rank_publisher.csv"))
    rk = rk[(rk.outcome == "top100") & (rk.spec == "pooled") & (rk.design == "publisher")].set_index("k")
    pay = pd.read_csv(os.path.join(res, "itad", "event_studies", "coefs_payoff.csv"))
    pay = pay[(pay.outcome == "q_reviews") & (pay.spec == "pooled")].set_index("k")
    M = json.load(open(moments))
    for t in TIER_ORDER:
        assert t in a.index, "alpha for %s" % t
    assert {0, 1, 2} <= set(rk.index) and {-3, -2} <= set(pay.index)
    return a, sat, rk, pay, M


def params(a, sat, rk, pay, M, tier, fat_spec, draw=None, rng=None, **over):
    """Point parameters (draw=None) or one bootstrap draw."""
    def g(mu, se):
        return float(mu) if rng is None else float(rng.normal(mu, se))
    s = sat.loc[fat_spec]
    fm = M["fatigue_sample_means"][fat_spec]
    alpha = g(a.loc[tier, "alpha"], a.loc[tier, "se"])
    P = M["by_tier"][tier]["list_price"]["median"]
    bw = [g(rk.loc[k, "beta"], rk.loc[k, "se"]) for k in (0, 1, 2)]
    delta = np.mean([g(pay.loc[k, "beta"], pay.loc[k, "se"]) for k in (-3, -2)])
    p = dict(tier=tier, alpha=alpha, P=P, aP=alpha * P, s0=1e-4,
             b_dep=g(s["b_prev_depth"], s["se_prev_depth"]), b_gap=g(s["b_log_days_since_prev"], s["se_log_days_since_prev"]),
             b_n=g(s["b_n_prev180"], s["se_n_prev180"]), lift=fm["mean_top100_lift"], m_dep=fm["mean_prev_depth"],
             m_gap=fm["mean_log_days_since_prev"], m_n=fm["mean_n_prev180"], beta_w=bw, mean_days=fm["mean_days"],
             delta=float(delta), dip_days=30, use_fatigue=True, decay=True)
    p.update(over)
    p["w"] = week_weights(p["beta_w"], p["mean_days"]) if p["decay"] else np.ones(21)
    return p


# ----------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="../results")
    ap.add_argument("--moments", default="output/discount_moments/moments.json")
    ap.add_argument("--out", default="output/dynamic_discount")
    ap.add_argument("--draws", type=int, default=1000)
    ap.add_argument("--fatigue-spec", default="publisher_timed")
    A = ap.parse_args()
    if os.path.exists(A.out):
        sys.exit("refusing to overwrite %s" % A.out)
    a, sat, rk, pay, M = load_inputs(A.results, A.moments, A.fatigue_spec)
    sat_all = pd.read_csv(os.path.join(A.results, "saturation_v2", "saturation_results.csv"))
    obs = M["observed_custom_policy_from_2022-03-28"]
    obs_L, obs_G = obs["duration_days"]["median"], obs["days_since_prev_spell_end"]["median"]

    out, rows, path_d, path_g, fat_rows = {}, [], [], [], []
    # Model 6's clean-baseline review spec as a share of its lift: d ln-lift per pt times e^m / (e^m - 1), m = mean
    # ln-lift (a log lift of m is a level lift of e^m - 1), relative to the weekly spec's share of the lift per pt.
    rc = sat_all.loc[sat_all.spec.str.startswith("pre3_clean")].iloc[0]
    pub = sat.loc[A.fatigue_spec]
    review_share = -rc.b_prev_depth * np.exp(rc.mean_outcome) / (np.exp(rc.mean_outcome) - 1)
    review_scale = float(review_share / (-pub.b_prev_depth / M["fatigue_sample_means"][A.fatigue_spec]["mean_top100_lift"]))
    for tier in TIER_ORDER:
        p = params(a, sat, rk, pay, M, tier, A.fatigue_spec)
        best, R = optimize(p)
        d_static, r_static = static_optimum(p)
        obs_d = M["by_tier"][tier]["depth_pts"]["median"]
        R_obs = float(cycle_revenue(obs_d, int(obs_L), max(obs_G, 30), p))
        iL, iG = best["L"] - 1, best["G"] - GS[0]
        Rd = R[:, iL, iG]
        k = best["depth"] - DEPTHS[0]
        curv = float(Rd[k + 1] - 2 * Rd[k] + Rd[k - 1]) if 0 < k < len(DEPTHS) - 1 else float("nan")
        # revenue given up stepping from the short-run optimum to the dynamic one (at the optimal L, G)
        for dd in DEPTHS:
            path_d.append(dict(tier=tier, depth=int(dd), R_dynamic=float(Rd[dd - DEPTHS[0]]),
                               short_run_rev_per_discount_day=float(r_static[dd - DEPTHS[0]]),
                               fatigue_share=float(fatigue(dd, best["G"], best["L"] + best["G"], p))))
        for gg in GS:
            path_g.append(dict(tier=tier, gap=int(gg), R_dynamic=float(R[k, iL, gg - GS[0]]),
                               discounts_per_year=365.0 / (best["L"] + gg)))
        # shadow values of the rules (one rule relaxed by one step; mild extrapolation)
        sh_L = float(cycle_revenue(best["depth"], 15, best["G"], p)) - best["R"] if best["L"] == 14 else 0.0
        sh_G = float(cycle_revenue(best["depth"], best["L"], 29, p)) - best["R"] if best["G"] == 30 else 0.0
        foc = foc_iteration(p["alpha"], p["P"], p["s0"])
        foc_hi = foc_iteration(p["alpha"], p["P"], 0.01)
        res = dict(alpha=p["alpha"], list_price=p["P"], elasticity_at_list=-p["aP"], delta_dip=p["delta"],
                   week_weights=[float(x) for x in p["w"][[0, 7, 14]]],
                   optimum=best, discounts_per_year=365.0 / (best["L"] + best["G"]),
                   share_days_discounted=best["L"] / (best["L"] + best["G"]),
                   fatigue_share_at_optimum=float(fatigue(best["depth"], best["G"], best["L"] + best["G"], p)),
                   curvature_R_per_pt2=curv, static_optimum_depth=d_static,
                   R_static_depth_at_opt_L_G=float(Rd[d_static - DEPTHS[0]]),
                   observed_policy=dict(depth=obs_d, L=obs_L, G=obs_G, G_used=max(obs_G, 30), R=R_obs),
                   gain_opt_vs_observed_pct=100 * (best["R"] / R_obs - 1),
                   decomposition=dict(R_observed_depth_L14=float(cycle_revenue(obs_d, 14, max(obs_G, 30), p)),
                                      R_optimal_depth_observed_L_G=float(cycle_revenue(best["depth"], int(obs_L), max(obs_G, 30), p))),
                   shadow_L15=sh_L, shadow_G29=sh_G, foc_iteration_s0_small=foc, foc_iteration_s0_1pct=foc_hi)
        # one change at a time
        sens = {}
        for name, kw in [("no_fatigue", dict(use_fatigue=False)), ("no_dip", dict(delta=0.0)),
                         ("no_decay", dict(decay=False)), ("share_s0_0.01", dict(s0=0.01))]:
            sens[name] = optimize(params(a, sat, rk, pay, M, tier, A.fatigue_spec, **kw))[0]
        sens["fatigue_all_events"] = optimize(params(a, sat, rk, pay, M, tier, "all_events"))[0]
        sens["min_gap_28"] = optimize(p, Gs=np.arange(28, 366))[0]
        sens["max_depth_95"] = optimize(p, depths=np.arange(10, 96))[0]
        res["sensitivity"] = sens
        # depth-fatigue term scaled, everything else as shipped (added after review of PR #24, D3.4)
        fs = []
        for lab, sc in [("as_shipped", 1.0), ("x0.75", 0.75), ("x0.5", 0.5),
                        ("review_clean_spec", review_scale), ("zero", 0.0)]:
            b = optimize(params(a, sat, rk, pay, M, tier, A.fatigue_spec, b_dep=sc * p["b_dep"]))[0]
            fs.append(dict(tier=tier, label=lab, scale=float(sc), b_prev_depth=float(sc * p["b_dep"]),
                           lift_share_per_pt=float(-sc * p["b_dep"] / p["lift"]), **b))
        res["fatigue_depth_scale"] = fs
        fat_rows += fs
        out[tier] = res
        rows.append(dict(tier=tier, scenario="main", **best))
        rows += [dict(tier=tier, scenario=n, **v) for n, v in sens.items()]
        print("%-12s a %.3f P %.2f | static d %d | dynamic d %d L %d G %d R %.3f | observed R %.3f | F %.2f" % (
            tier, p["alpha"], p["P"], d_static, best["depth"], best["L"], best["G"], best["R"], R_obs,
            res["fatigue_share_at_optimum"]), flush=True)

    # bootstrap
    rng = np.random.default_rng(SEED)
    draws = []
    for tier in TIER_ORDER:
        for b in range(A.draws):
            p = params(a, sat, rk, pay, M, tier, A.fatigue_spec, rng=rng)
            best = optimize(p)[0]
            draws.append(dict(tier=tier, draw=b, **best, static_depth=static_optimum(p)[0]))
    bd = pd.DataFrame(draws)
    for tier in TIER_ORDER:
        x = bd[bd.tier == tier]
        out[tier]["bootstrap"] = {c: dict(p2_5=float(x[c].quantile(.025)), median=float(x[c].median()),
                                          p97_5=float(x[c].quantile(.975))) for c in ("depth", "L", "G", "R", "static_depth")}
        out[tier]["bootstrap"]["share_L_at_14"] = float((x.L == 14).mean())
        out[tier]["bootstrap"]["share_G_at_30"] = float((x.G == 30).mean())
        out[tier]["bootstrap"]["share_depth_below_static"] = float((x.depth < x.static_depth).mean())
    out["_meta"] = dict(seed=SEED, draws=A.draws, fatigue_spec=A.fatigue_spec, grid=dict(
        depth=[int(DEPTHS[0]), int(DEPTHS[-1])], L=[int(LS[0]), int(LS[-1])], G=[int(GS[0]), int(GS[-1])]),
        moments=A.moments)
    os.makedirs(A.out)
    json.dump(out, open(os.path.join(A.out, "results.json"), "w"), indent=1)
    pd.DataFrame(rows).to_csv(os.path.join(A.out, "scenarios.csv"), index=False)
    pd.DataFrame(path_d).to_csv(os.path.join(A.out, "path_depth.csv"), index=False)
    pd.DataFrame(path_g).to_csv(os.path.join(A.out, "path_gap.csv"), index=False)
    bd.to_csv(os.path.join(A.out, "bootstrap_draws.csv"), index=False)
    pd.DataFrame(fat_rows).to_csv(os.path.join(A.out, "fatigue_depth_scale.csv"), index=False)
    out_fs = pd.DataFrame(fat_rows)
    print(out_fs.to_string(index=False))
    for tier in TIER_ORDER:
        print(tier, json.dumps(out[tier]["bootstrap"]))


if __name__ == "__main__":
    main()
