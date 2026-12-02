"""NEXT_STEPS_RUNBOOK.md S1 / CHECKPOINT G item G6: pre-trend-adjusted net payoff of publisher-timed discounts.

X6.B measures NP = sum_{k=0..3} (exp(b_k) - 1) against month -1. Treated games' reviews are about +21% at
month -3 and +8% at month -2 relative to month -1 (publishers discount after a dip), so month -1 overstates
the payoff. This script re-measures NP against two other baselines:

    NP_adj(B) = sum_{k=0..3} ( exp(b_k - mean_{j in B} b_j) - 1 ),   b_{-1} = 0
    B = {-1}          (X6.B as published; check: must reproduce payoff_summary.csv exactly)
    B = {-3, -2}      (pre-dip level)
    B = {-3, -2, -1}  (all pre-months)

Design, stacks and estimator are X6.B's, rebuilt with the functions of 23_itad_event_studies.py (imported,
its main() is not run; 23 is not edited): log-OLS on units with y > 0 in all 7 months (pyfixest is not
installed). Outcomes R_upper and R_lower; pooled, by period and Mendeley-only. 95% CIs from a 500-draw
game-clustered bootstrap with seed 634; the pooled draws consume the generator in the same order as 23
(R_upper, then R_lower), so the B = {-1} pooled CIs are 23's own draws. Each draw gives all three baselines.
Delta-method SEs are reported next to the bootstrap.

Outputs (new files only; refuses to overwrite):
  output/itad/event_studies/payoff_pretrend_adjusted.csv
  output/itad/event_studies/payoff_pretrend_reproduction_check.json
  output/itad/event_studies/figures/fig_payoff_pretrend.png

Example:
  sbatch --job-name=itad_g6 --mem=32G --time=01:00:00 run_py.sbatch 23b_payoff_pretrend.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import importlib.util
import json
import os
import sys
import time

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

_spec = importlib.util.spec_from_file_location("es23", os.path.join(os.path.dirname(os.path.abspath(__file__)), "23_itad_event_studies.py"))
es23 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(es23)

OLIVE, RUST, GRAY, INK = es23.OLIVE, es23.RUST, es23.GRAY, es23.INK
BASELINES = [("ref_m1", (-1,), "month -1 (X6.B)"), ("pre_dip_m3_m2", (-3, -2), "months -3, -2 (pre-dip)"),
             ("all_pre_m3_m1", (-3, -2, -1), "months -3 to -1")]
KS = [k for k in es23.KM_PAY if k != -1]          # coefficient order of run_es / boot_np
T0 = time.time()


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


def np_adj(b, B):
    """NP against baseline B; b in KS order, b_{-1} = 0. Returns (NP, gradient wrt b)."""
    full = dict(zip(KS, b))
    full[-1] = 0.0
    bbar = np.mean([full[j] for j in B])
    e = np.array([np.exp(full[k] - bbar) for k in range(0, 4)])
    g = np.zeros(len(KS))
    for k, ek in zip(range(0, 4), e):
        g[KS.index(k)] += ek
    for j in B:
        if j != -1:
            g[KS.index(j)] -= e.sum() / len(B)
    return float(np.sum(e - 1)), g


def boot_b(fb, n_boot, rng):
    """Same draws as es23.boot_np (same generator calls, same weighted fit), but keeps every coefficient."""
    f = fb.copy()
    f["ly"] = np.log(f[fb.attrs["y"]])
    cols = es23.event_dummies(f, es23.KM_PAY, -1)
    unit = (f["stack"].astype(np.int64) * 10_000_000 + f.appid.astype(np.int64)).to_numpy()
    tim = (f["stack"].astype(np.int64) * 100 + (f.k + 50)).to_numpy()
    games = np.unique(f.appid)
    gi = pd.Index(games).get_indexer(f.appid)
    draws = []
    for _ in range(n_boot):
        cnt = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
        w = cnt[gi]
        dm = es23.demean_stack(f, ["ly"] + cols, unit, tim, w)
        b, _ = es23.ols_cluster(np.nan_to_num(dm[:, 0]), np.nan_to_num(dm[:, 1:]), f.appid.to_numpy(), w)
        draws.append(b)
    return np.array(draws)


def build_frame(a):
    """X6.B input exactly as 23's main() builds it."""
    P = os.path.join(a.itad, "panels")
    gm = pd.read_parquet(os.path.join(P, "game_month_itad.parquet"),
                         columns=["appid", "month", "price_avg", "list_price", "share_days_disc", "max_depth", "n_price_days"])
    raw = os.path.expanduser(a.data)
    rv = es23.load_reviews([os.path.join(raw, "steam", "review_histograms"),
                            os.path.join(raw, "steam", "review_histograms_2026-11-20")], sorted(gm.appid.unique()))
    have = set(rv.appid)
    gm = gm.merge(rv.rename(columns={"q": "q_reviews"}), on=["appid", "month"], how="left")
    gm.loc[gm.appid.isin(have), "q_reviews"] = gm.loc[gm.appid.isin(have), "q_reviews"].fillna(0)
    gm["full_month"] = (gm.n_price_days == pd.PeriodIndex(gm.month, freq="M").days_in_month).astype(float)
    gm = gm[gm.price_avg > 0]
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    months = [str(p) for p in pd.period_range("2019-01", "2026-10", freq="M")]
    f_all, info = es23.monthly_stacks(gm, sp, months, es23.KM_PAY, ctrl_k_hi=3, need_q_pos=False)
    f_all["R_upper"] = f_all.price_avg * f_all.q_reviews
    f_all["R_lower"] = f_all.list_price * (1 - f_all.max_depth / 100) * f_all.q_reviews
    return f_all, info


def fig(res, path):
    subs = list(dict.fromkeys(res.spec))
    lab = {"pooled": "Pooled", "period_2019-20": "2019-20", "period_2021-Mar2022": "2021-\nMar 2022",
           "period_Apr2022+": "Apr 2022+", "mendeley_only": "Mendeley\ngames"}
    sty = {"ref_m1": (GRAY, "o"), "pre_dip_m3_m2": (RUST, "s"), "all_pre_m3_m1": (OLIVE, "D")}
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.0), sharey=True)
    for ax, (y, ttl) in zip(axes, [("R_upper", "Revenue proxy, upper (price paid)"),
                                   ("R_lower", "Revenue proxy, lower (deepest price)")]):
        ax.axhline(0, color=GRAY, lw=0.8)
        for j, (bk, _, blab) in enumerate(BASELINES):
            t = res[(res.outcome == y) & (res.baseline == bk)].set_index("spec").loc[subs]
            x = np.arange(len(subs)) + (j - 1) * 0.24
            col, mk = sty[bk]
            ax.vlines(x, t.np_ci_lo, t.np_ci_hi, color=col, lw=2)
            ax.scatter(x, t.net_payoff, s=34, marker=mk, color=col, edgecolor="white", linewidth=1.2, zorder=3,
                       label="vs " + blab)
        ax.set_xticks(np.arange(len(subs)))
        ax.set_xticklabels([lab.get(s, s) for s in subs], fontsize=7)
        ax.set_title(ttl, fontsize=9, color=INK, loc="left")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel("Net payoff, months of baseline revenue")
    axes[0].legend(fontsize=7, frameon=False, loc="upper right")
    fig.suptitle("Net payoff of publisher-timed discounts (months 0 to +3) under three baselines, 95% bootstrap CIs; "
                 "2019-2026, log-OLS; prices: IsThereAnyDeal", fontsize=7, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--out", default="output/itad/event_studies")
    ap.add_argument("--boot", type=int, default=500)
    a = ap.parse_args()
    if es23.pf is not None:
        sys.exit("pyfixest is installed: 23 would have used PPML; this script reproduces the log-OLS X6.B only")
    paths = {"csv": os.path.join(a.out, "payoff_pretrend_adjusted.csv"),
             "check": os.path.join(a.out, "payoff_pretrend_reproduction_check.json"),
             "fig": os.path.join(a.out, "figures", "fig_payoff_pretrend.png")}
    for p in paths.values():
        if os.path.exists(p):
            sys.exit("refusing to overwrite %s" % p)
    ref = pd.read_csv(os.path.join(a.out, "payoff_summary.csv"))
    ref_coefs = pd.read_csv(os.path.join(a.out, "coefs_payoff.csv"))
    men = set(pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid"]).appid.astype(int))
    rng = np.random.default_rng(634)

    f_all, info = build_frame(a)
    log("frame: %d rows, %d stacks, %d events" % (len(f_all), f_all["stack"].nunique(), int(info.treated.sum())))
    subsets = [("pooled", f_all)]
    em = pd.PeriodIndex(f_all.event_month, freq="M").start_time
    for name, lo, hi in es23.PERIODS:
        subsets.append(("period_" + name, f_all[(em >= lo) & (em <= hi)]))
    subsets.append(("mendeley_only", f_all[f_all.appid.isin(men)]))

    rows, check = [], {"coef_max_abs_diff": 0.0, "np_point": [], "np_boot": []}
    for label, f in subsets:
        for y in ("R_upper", "R_lower"):
            pos = f.groupby(["stack", "appid"])[y].transform("min") > 0
            fb = f[pos].copy()
            fb["ly"] = np.log(fb[y])
            b, V, ks_, path, res = es23.run_es(fb, "ly", es23.KM_PAY, -1, label)
            assert ks_ == KS
            rc = ref_coefs[(ref_coefs.spec == label) & (ref_coefs.outcome == y)].set_index("k").loc[KS]
            check["coef_max_abs_diff"] = max(check["coef_max_abs_diff"], float(np.max(np.abs(rc.beta.to_numpy() - b))),
                                             float(np.max(np.abs(rc.se.to_numpy() - np.sqrt(np.diag(V))))))
            fb.attrs["y"] = y
            D = boot_b(fb, a.boot, rng) if a.boot else None
            r0 = ref[(ref.spec == label) & (ref.outcome == y)].iloc[0]
            for bk, B, blab in BASELINES:
                npv, g = np_adj(b, B)
                row = {"spec": label, "outcome": y, "baseline": bk, "baseline_months": ",".join(str(j) for j in B),
                       "baseline_label": blab, "estimator": "log_ols_balanced_y_pos",
                       "n_obs": res["n_obs"], "n_stacks": res["n_stacks"], "n_treated": res["n_treated"],
                       "n_games": res["n_games"], "beta_m3": float(b[KS.index(-3)]), "beta_m2": float(b[KS.index(-2)]),
                       "baseline_mean_beta": float(np.mean([dict(zip(KS, b)).get(j, 0.0) for j in B])),
                       "net_payoff": npv, "np_delta_se": float(np.sqrt(g @ V @ g))}
                if D is not None:
                    d = np.array([np_adj(x, B)[0] for x in D])
                    row.update({"np_boot_draws": len(d), "np_ci_lo": float(np.percentile(d, 2.5)),
                                "np_ci_hi": float(np.percentile(d, 97.5)), "np_boot_se": float(d.std(ddof=1)),
                                "share_draws_np_gt0": float((d > 0).mean())})
                rows.append(row)
                if bk == "ref_m1":
                    check["np_point"].append({"spec": label, "outcome": y, "new": npv,
                                              "published": float(r0.net_payoff_baseline_months),
                                              "identical": bool(npv == float(r0.net_payoff_baseline_months))})
                    if label == "pooled" and D is not None:
                        same = all(row[c] == float(r0[c]) for c in ("np_ci_lo", "np_ci_hi", "np_boot_se"))
                        check["np_boot"].append({"spec": label, "outcome": y, "identical": bool(same),
                                                 **{c: (row[c], float(r0[c])) for c in ("np_ci_lo", "np_ci_hi", "np_boot_se")}})
        log("%s done" % label)
    check["all_identical"] = bool(check["coef_max_abs_diff"] == 0.0 and all(x["identical"] for x in check["np_point"])
                                  and all(x["identical"] for x in check["np_boot"]))
    out = pd.DataFrame(rows)
    out.to_csv(paths["csv"], index=False)
    json.dump(check, open(paths["check"], "w"), indent=1)
    fig(out, paths["fig"])
    log("reproduction check: %s (coef max |diff| %.3g)" % (check["all_identical"], check["coef_max_abs_diff"]))
    log("\n%s" % out[["spec", "outcome", "baseline", "net_payoff", "np_delta_se", "np_ci_lo", "np_ci_hi"]].to_string())
    log("done")


if __name__ == "__main__":
    main()
