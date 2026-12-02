"""Step X6 (ITAD_EXPANSION_RUNBOOK.md): extended event studies on the ITAD panels, 2019-2026.

CHECKPOINT F decisions (20 Nov 2026): sample = all games collected (1,507 Mendeley + 2,166 top-seller-only);
COVID months kept; all 34 detected sale windows count as platform sales (robustness: Halloween windows
re-labelled as publisher-timed). Mendeley-only results are reported next to them.

Parts (designs of IMPROVEMENTS_RUNBOOK.md I2, I4, I5; the other session's scripts 11/13/04c_v2 are not
used or edited, rule E5):
  A. Revenue-rank event study (I2), weekly, outcomes top100 and neg_log_rank, weeks -4..+6, ref -1.
     Stacked: one stack per calendar week with events; game x stack and week x stack FE; SEs by game.
     Publisher-timed: clean custom spell starts in week 0, no discount day in weeks -4..-1.
     Platform: discounted in the first week of a sale window, no discount day in weeks -4..-1.
     Controls: universe games with no discount day in weeks -4..+6. Every unit needs 7 observed price
     days in all 11 weeks. Universe: games in the top 100 at least 4 times, 2019-2026.
     Pooled, by period (2019-20, 2021-Mar 2022, Apr 2022+), by list-price tier (<$10, $10-20, >=$20;
     treated and controls of the same tier) and by depth (<50%, >=50%).
  B. Monthly payoff (I4): stacks per event month m; treated = clean custom spell starts in m, no
     discount day in m-3..m-1; controls = no discount day in m-3..m+3; months -3..+3, ref -1.
     Outcomes: reviews, R_upper = price_avg x q, R_lower = list x (1 - max_depth/100) x q, price path.
     Estimator: PPML (pyfixest.fepois) when pyfixest is installed; otherwise log-OLS on the balanced
     set of units with q > 0 in all 7 months (Iteration 1 rule A4), labelled as such.
     Net payoff NP = sum_{k=0..3} (exp(b_k) - 1) in baseline months, 95% CI from a 500-draw
     game-clustered bootstrap (seed 634; frequency weights).
  C. alpha by tier (I5): design of 04c (months -3..+1, 2SLS of y on price with treated x k in {0,+1}
     as instruments), y = ln q (equal to the logit ln s - ln s0 up to month x stack FE). Dollar alpha
     and log-price elasticity, pooled and by tier; all event months (headline, as Iteration 1's 0.137)
     and sale-free event months (robustness).
     Within-support counterfactual: revenue change when each treated event's depth moves by
     -20/-10/+10/+20 points, flagged when the price change leaves the 5-95% band of observed changes.
  D. compare_iterations.csv: each estimate next to Iteration 1 (and I2/I4/I5 when they exist).

Example:
  sbatch --job-name=itad_es --mem=64G --time=04:00:00 run_py.sbatch 23_itad_event_studies.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS, IVGMM

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:
    import pyfixest as pf
except ImportError:
    pf = None

OLIVE, RUST, GRAY, INK = "#636e4f", "#993f2a", "#999999", "#333333"   # project chart style (one series per panel)
COOLDOWN_CHANGE = pd.Timestamp("2022-03-28")
PERIODS = [("2019-20", "2019-01-01", "2020-12-31"), ("2021-Mar2022", "2021-01-01", "2022-03-27"),
           ("Apr2022+", "2022-03-28", "2026-12-31")]
TIERS = [("lt10", 0, 10), ("10to20", 10, 20), ("ge20", 20, 1e9)]
KW = list(range(-4, 7))
KM_PAY = list(range(-3, 4))
KM_ALPHA = [-3, -2, -1, 0, 1]
T0 = time.time()
ITER1 = {"alpha_dollar": (0.137, 0.018, "output/demand/event_alpha/headline.json robustness_all_months (team's headline at "
                          "Checkpoint B; 151 events, Mendeley 2019-08..2020-06; sale-free variant: 0.185, 13 events)"),
         "players_week1_publisher_pct": (58.7, None, "Iteration 1 daily event study, log players (not revenue)"),
         "players_week1_platform_pct": (22.9, None, "Iteration 1 daily event study, log players (not revenue)")}


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


# ---------------------------------------------------------------- estimation helpers
def demean_stack(f, cols, unit, time_, w=None):
    """Two-way within transform for stacks that are balanced in (unit, time). unit/time ids are global
    (already stack-specific). Unit-constant weights keep the transform exact."""
    M = f[cols].to_numpy(float)
    if w is None:
        mu_u = pd.DataFrame(M).groupby(unit).transform("mean").to_numpy()
        mu_t = pd.DataFrame(M).groupby(time_).transform("mean").to_numpy()
        st = f["stack"].to_numpy()
        mu_s = pd.DataFrame(M).groupby(st).transform("mean").to_numpy()
        return M - mu_u - mu_t + mu_s
    W = w[:, None]
    mu_u = pd.DataFrame(M).groupby(unit).transform("mean").to_numpy()          # weights constant within unit
    num_t = pd.DataFrame(M * W).groupby(time_).transform("sum").to_numpy()
    den_t = pd.Series(w).groupby(time_).transform("sum").to_numpy()[:, None]
    st = f["stack"].to_numpy()
    num_s = pd.DataFrame(M * W).groupby(st).transform("sum").to_numpy()
    den_s = pd.Series(w).groupby(st).transform("sum").to_numpy()[:, None]
    with np.errstate(invalid="ignore", divide="ignore"):
        return M - mu_u - num_t / den_t + num_s / den_s


def ols_cluster(y, X, cl, w=None):
    """OLS (weighted if w) with cluster-robust covariance (CR1)."""
    if w is not None:
        keep = w > 0
        y, X, cl, w = y[keep], X[keep], cl[keep], w[keep]
        sw = np.sqrt(w)
        Xw, yw = X * sw[:, None], y * sw
    else:
        Xw, yw = X, y
    XtX = Xw.T @ Xw
    b = np.linalg.solve(XtX, Xw.T @ yw)
    if w is not None:
        return b, None
    u = y - X @ b
    S = pd.DataFrame(X * u[:, None]).groupby(cl).sum().to_numpy()
    G, N, K = S.shape[0], len(y), X.shape[1]
    inv = np.linalg.inv(XtX)
    V = inv @ (S.T @ S) @ inv * (G / (G - 1)) * ((N - 1) / (N - K))
    return b, V


def lincomb(b, V, idx):
    a = np.zeros(len(b))
    a[idx] = 1.0 / len(idx)
    est = float(a @ b)
    se = float(np.sqrt(a @ V @ a))
    return est, se


def event_dummies(f, ks, ref):
    cols = []
    for k in ks:
        if k == ref:
            continue
        c = "D%+d" % k
        f[c] = ((f.k == k) & (f.treated == 1)).astype(float)
        cols.append(c)
    return cols


def run_es(f, ycol, ks, ref, label):
    """Stacked event study, OLS after the two-way within transform; SEs clustered by game."""
    f = f.copy()
    cols = event_dummies(f, ks, ref)
    unit = (f["stack"].astype(np.int64) * 10_000_000 + f.appid.astype(np.int64)).to_numpy()
    tim = (f["stack"].astype(np.int64) * 100 + (f.k + 50)).to_numpy()
    dm = demean_stack(f, [ycol] + cols, unit, tim)
    b, V = ols_cluster(dm[:, 0], dm[:, 1:], f.appid.to_numpy())
    se = np.sqrt(np.diag(V))
    ks_ = [k for k in ks if k != ref]
    path = pd.DataFrame({"k": ks_, "beta": b, "se": se, "outcome": ycol, "spec": label})
    pre = [i for i, k in enumerate(ks_) if k < ref]
    Vp = V[np.ix_(pre, pre)]
    wald = float(b[pre] @ np.linalg.solve(Vp, b[pre])) if pre else np.nan
    from scipy import stats
    res = {"spec": label, "outcome": ycol,
           "n_obs": int(len(f)), "n_stacks": int(f["stack"].nunique()),
           "n_treated": int(f[f.treated == 1].groupby(["stack", "appid"]).ngroups),
           "n_controls": int(f[f.treated == 0].groupby(["stack", "appid"]).ngroups),
           "n_games": int(f.appid.nunique()),
           "pretrend_wald": wald, "pretrend_p": float(1 - stats.chi2.cdf(wald, len(pre))) if pre else np.nan}
    return b, V, ks_, path, res


# ---------------------------------------------------------------- A. weekly revenue-rank event study
def weekly_stacks(gw, sp, wins, design, universe, min_events=1):
    """Return a stacked long frame: stack (week index), appid, k, treated, top100, neg_log_rank, depth, tier."""
    weeks = pd.DatetimeIndex(np.sort(gw.week_start.unique()))
    widx = {pd.Timestamp(w): i for i, w in enumerate(weeks)}
    g = gw[gw.appid.isin(universe)].copy()
    g["wi"] = g.week_start.map(widx)
    apps = np.sort(g.appid.unique())
    aidx = {a: i for i, a in enumerate(apps)}
    A, W = len(apps), len(weeks)
    disc = np.zeros((A, W), bool)
    obs = np.zeros((A, W), bool)
    t100 = np.zeros((A, W))
    nlr = np.zeros((A, W))
    lp = np.full((A, W), np.nan)
    ai = g.appid.map(aidx).to_numpy()
    wi = g.wi.to_numpy()
    disc[ai, wi] = g.on_discount_any.fillna(False).to_numpy(bool)
    obs[ai, wi] = (g.n_price_days.fillna(0) == 7).to_numpy()
    t100[ai, wi] = g.top100.to_numpy()
    nlr[ai, wi] = g.neg_log_rank.to_numpy()
    lp[ai, wi] = g.list_price.to_numpy()

    # events: (appid index, week index, depth)
    s = sp[sp.appid.isin(universe)].copy()
    s["week"] = s.start - pd.to_timedelta((s.start.dt.day_of_week - 1) % 7, unit="D")
    if design == "publisher":
        ev = s[s.custom & s.clean & ~s.left_censored]
    else:
        w1 = wins.start - pd.to_timedelta((wins.start.dt.day_of_week - 1) % 7, unit="D")
        first_weeks = set(w1)
        # platform event: a spell overlapping a window that is running in the window's first week
        ev = s[s.overlaps_sale & s.sale_window_id.isin(wins.sale_window_id)].copy()
        wfirst = dict(zip(wins.sale_window_id, w1))
        ev["week"] = ev.sale_window_id.map(wfirst)
        ev = ev[(ev.start <= ev.week + pd.Timedelta(days=6))]
        ev = ev.drop_duplicates(["appid", "week"])
        ev = ev[ev.week.isin(first_weeks)]
    ev = ev[ev.week.isin(widx)]
    ev_a = ev.appid.map(aidx).to_numpy()
    ev_w = ev.week.map(widx).to_numpy()
    ev_d = ev.depth.to_numpy()

    frames = []
    nk = len(KW)
    for w0 in np.unique(ev_w):
        lo, hi = w0 - 4, w0 + 6
        if lo < 0 or hi >= W:
            continue
        win = slice(lo, hi + 1)
        ok = obs[:, win].all(axis=1)
        pre_clean = ~disc[:, lo:w0].any(axis=1)
        ctrl = ok & ~disc[:, win].any(axis=1)
        sel = ev_w == w0
        tr_a = ev_a[sel]
        tr_d = dict(zip(tr_a, ev_d[sel]))
        tr = np.zeros(A, bool)
        tr[tr_a] = True
        tr &= ok & pre_clean
        ctrl &= ~tr
        if tr.sum() < min_events or ctrl.sum() == 0:
            continue
        units = np.r_[np.where(tr)[0], np.where(ctrl)[0]]
        n = len(units)
        frames.append(pd.DataFrame({
            "stack": np.repeat(w0, n * nk), "appid": np.repeat(apps[units], nk),
            "k": np.tile(KW, n), "treated": np.repeat(np.r_[np.ones(tr.sum()), np.zeros(ctrl.sum())], nk),
            "top100": t100[units][:, win].ravel(), "neg_log_rank": nlr[units][:, win].ravel(),
            "depth": np.repeat([tr_d.get(u, np.nan) if i < tr.sum() else np.nan for i, u in enumerate(units)], nk),
            "list_pre": np.repeat(lp[units, w0 - 1], nk),
            "week_start": np.repeat(weeks[w0], n * nk)}))
    return pd.concat(frames, ignore_index=True) if frames else None


def tier_of(x):
    out = np.full(len(x), None, object)
    for name, lo, hi in TIERS:
        out[(x >= lo) & (x < hi)] = name
    return out


def part_a(gw, sp, wins, universe, outdir, mendeley):
    rows, paths = [], []
    for design in ("publisher", "platform"):
        f = weekly_stacks(gw, sp, wins, design, universe)
        log("A %s: %d rows, %d stacks, %d treated events" % (design, len(f), f["stack"].nunique(),
                                                             f[f.treated == 1].groupby(["stack", "appid"]).ngroups))
        f["tier"] = tier_of(f.list_pre.to_numpy())
        specs = [("pooled", f)]
        for name, lo, hi in PERIODS:
            specs.append(("period_" + name, f[(f.week_start >= lo) & (f.week_start <= hi)]))
        for name, _, _ in TIERS:
            specs.append(("tier_" + name, f[f.tier == name]))
        for name, cond in (("depth_lt50", lambda d: d < 50), ("depth_ge50", lambda d: d >= 50)):
            keep_tr = f[(f.treated == 1) & cond(f.depth)][["stack", "appid"]].drop_duplicates()
            t = f[f.treated == 1].merge(keep_tr, on=["stack", "appid"])
            specs.append((name, pd.concat([t, f[f.treated == 0]], ignore_index=True)))
        specs.append(("mendeley_only", f[f.appid.isin(mendeley)]))
        for label, sub in specs:
            if sub is None or len(sub) == 0 or sub.treated.sum() == 0:
                continue
            ntr = sub[sub.treated == 1].groupby(["stack", "appid"]).ngroups
            if ntr < 30:
                rows.append({"design": design, "spec": label, "n_treated": int(ntr), "note": "fewer than 30 events; not estimated"})
                continue
            for y in ("top100", "neg_log_rank"):
                b, V, ks_, path, res = run_es(sub, y, KW, -1, label)
                i01 = [ks_.index(0), ks_.index(1)]
                i26 = [ks_.index(k) for k in range(2, 7)]
                e01, s01 = lincomb(b, V, i01)
                e26, s26 = lincomb(b, V, i26)
                from scipy import stats
                Vh = V[np.ix_(i26, i26)]
                wh = float(b[i26] @ np.linalg.solve(Vh, b[i26]))
                base = float(sub[(sub.treated == 1) & (sub.k == -1)][y].mean())
                res.update({"design": design, "avg_wk0_1": e01, "se_wk0_1": s01, "avg_wk2_6": e26, "se_wk2_6": s26,
                            "hangover_zero_wald": wh, "hangover_zero_p": float(1 - stats.chi2.cdf(wh, len(i26))),
                            "treated_mean_wk_minus1": base})
                rows.append(res)
                path["design"] = design
                paths.append(path)
    summ = pd.DataFrame(rows)
    pth = pd.concat(paths, ignore_index=True)
    summ.to_csv(os.path.join(outdir, "revenue_rank_summary.csv"), index=False)
    for d in ("publisher", "platform"):
        pth[pth.design == d].to_csv(os.path.join(outdir, "coefs_rank_%s.csv" % d), index=False)
    fig_rank(pth, os.path.join(outdir, "figures", "fig_revenue_rank.png"))
    return summ


def fig_rank(pth, path):
    fig, axes = plt.subplots(2, 2, figsize=(7.4, 5.2), sharex=True)
    for i, (design, col, lab) in enumerate([("publisher", OLIVE, "Publisher-timed discounts"),
                                            ("platform", RUST, "Platform sales (discounted vs not)")]):
        for j, (y, ylab) in enumerate([("top100", "In top 100 (pp vs controls)"), ("neg_log_rank", "-log rank vs controls")]):
            ax = axes[j, i]
            t = pth[(pth.design == design) & (pth.spec == "pooled") & (pth.outcome == y)]
            t = pd.concat([t, pd.DataFrame({"k": [-1], "beta": [0.0], "se": [0.0]})]).sort_values("k")
            sc = 100 if y == "top100" else 1
            ax.axhline(0, color=GRAY, lw=0.8)
            ax.axvline(-0.5, color=GRAY, lw=0.8, ls=":")
            ax.vlines(t.k, sc * (t.beta - 1.96 * t.se), sc * (t.beta + 1.96 * t.se), color=col, lw=2)
            ax.plot(t.k, sc * t.beta, color=col, lw=1.2, alpha=0.6)
            ax.scatter(t.k, sc * t.beta, s=34, color=col, edgecolor="white", linewidth=1.2, zorder=3)
            ax.set_ylabel(ylab, color=INK)
            if j == 0:
                ax.set_title(lab, fontsize=9, color=INK, loc="left")
            if j == 1:
                ax.set_xlabel("Weeks since discount starts")
            ax.set_xticks(KW)
    fig.suptitle("Revenue-rank event study, 2019-2026 (price source: IsThereAnyDeal)", fontsize=9, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- monthly stacks (B and C)
def monthly_arrays(gm, months):
    apps = np.sort(gm.appid.unique())
    aidx = {a: i for i, a in enumerate(apps)}
    midx = {m: i for i, m in enumerate(months)}
    A, M = len(apps), len(months)
    g = gm[gm.month.isin(midx)]
    ai, mi = g.appid.map(aidx).to_numpy(), g.month.map(midx).to_numpy()
    arr = {}
    for c in ("share_days_disc", "price_avg", "list_price", "max_depth", "q_reviews", "full_month"):
        a = np.full((A, M), np.nan)
        a[ai, mi] = g[c].to_numpy(float)
        arr[c] = a
    return apps, aidx, arr


def monthly_stacks(gm, sp, months, K, ctrl_k_hi, need_q_pos, sale_months=None, drop_sale_event_months=False):
    apps, aidx, arr = monthly_arrays(gm, months)
    M = len(months)
    midx = {m: i for i, m in enumerate(months)}
    s = sp[sp.custom & sp.clean & ~sp.left_censored].copy()
    s["m"] = s.start.dt.to_period("M").astype(str)
    s = s[s.m.isin(midx)].drop_duplicates(["appid", "m"])
    frames, info = [], []
    kmin, kmax = min(K), max(K)
    for m in sorted(s.m.unique()):
        t = midx[m]
        lo, hi = t + kmin, t + kmax
        if lo < 0 or hi >= M:
            continue
        if drop_sale_event_months and (months[t] in sale_months or months[t + 1] in sale_months):
            continue
        win = slice(lo, hi + 1)
        dwin = arr["share_days_disc"][:, win]
        full = (arr["full_month"][:, win] == 1).all(axis=1)
        qok = np.isfinite(arr["q_reviews"][:, win]).all(axis=1)
        if need_q_pos:
            qok &= (arr["q_reviews"][:, win] > 0).all(axis=1)
        ok = full & qok & np.isfinite(arr["price_avg"][:, win]).all(axis=1)
        pre_clean = (dwin[:, :(0 - kmin)] == 0).all(axis=1)             # months m-3..m-1
        ctrl_hi = t + ctrl_k_hi
        cwin = arr["share_days_disc"][:, lo:ctrl_hi + 1]
        ctrl = ok & (cwin == 0).all(axis=1)
        tr = np.zeros(len(apps), bool)
        tr[[aidx[a] for a in s.loc[s.m == m, "appid"] if a in aidx]] = True
        tr &= ok & pre_clean
        ctrl &= ~tr
        if tr.sum() == 0 or ctrl.sum() == 0:
            continue
        units = np.r_[np.where(tr)[0], np.where(ctrl)[0]]
        n, nk = len(units), len(K)
        fr = pd.DataFrame({"stack": np.repeat(t, n * nk), "appid": np.repeat(apps[units], nk), "k": np.tile(K, n),
                           "treated": np.repeat(np.r_[np.ones(tr.sum()), np.zeros(ctrl.sum())], nk),
                           "event_month": m})
        for c in ("price_avg", "list_price", "max_depth", "q_reviews"):
            fr[c] = arr[c][units][:, win].ravel()
        fr["list_pre"] = np.repeat(arr["list_price"][units, t - 1], nk)
        frames.append(fr)
        info.append({"event_month": m, "treated": int(tr.sum()), "controls": int(ctrl.sum())})
    f = pd.concat(frames, ignore_index=True)
    return f, pd.DataFrame(info)


# ---------------------------------------------------------------- B. payoff
def part_b(gm, sp, months, outdir, mendeley, n_boot, rng):
    f_all, info = monthly_stacks(gm, sp, months, KM_PAY, ctrl_k_hi=3, need_q_pos=False)
    info.to_csv(os.path.join(outdir, "payoff_events_by_month.csv"), index=False)
    f_all["R_upper"] = f_all.price_avg * f_all.q_reviews
    f_all["R_lower"] = f_all.list_price * (1 - f_all.max_depth / 100) * f_all.q_reviews
    est = "ppml" if pf is not None else "log_ols_balanced_q_pos"
    log("B payoff: %d rows, %d stacks, %d events; estimator %s" % (len(f_all), f_all["stack"].nunique(),
                                                                  int(info.treated.sum()), est))
    subsets = [("pooled", f_all)]
    for name, lo, hi in PERIODS:
        em = pd.PeriodIndex(f_all.event_month, freq="M").start_time
        subsets.append(("period_" + name, f_all[(em >= lo) & (em <= hi)]))
    subsets.append(("drop_covid_2020-03_12", f_all[~f_all.event_month.between("2020-03", "2020-12")]))
    subsets.append(("drop_2019-11_2020-05", f_all[~f_all.event_month.isin(["2019-11", "2020-05"])]))
    subsets.append(("mendeley_only", f_all[f_all.appid.isin(mendeley)]))
    rows, paths = [], []
    for label, f in subsets:
        for y in ("q_reviews", "R_upper", "R_lower", "price_avg"):
            if y == "price_avg":
                b, V, ks_, path, res = run_es(f, "price_avg", KM_PAY, -1, label)
                res.update({"estimator": "ols_levels", "outcome": y})
                rows.append(res)
                paths.append(path)
                continue
            if pf is not None:
                b, V, ks_, path, res = ppml(f, y, label)
                fb = f
            else:
                # balanced log-OLS: units with y > 0 in all 7 months
                pos = f.groupby(["stack", "appid"])[y].transform("min") > 0
                fb = f[pos].copy()
                fb["ly"] = np.log(fb[y])
                b, V, ks_, path, res = run_es(fb, "ly", KM_PAY, -1, label)
                path["outcome"] = y
                res["outcome"] = y
                res["dropped_units_zero"] = int(f[~pos].groupby(["stack", "appid"]).ngroups)
            i_post = [ks_.index(k) for k in range(0, 4)]
            npay = float(np.sum(np.exp(b[i_post]) - 1))
            res.update({"estimator": est, "net_payoff_baseline_months": npay})
            if label == "pooled" and y in ("R_upper", "R_lower") and n_boot:
                res.update(boot_np(fb, y, n_boot, rng))
            rows.append(res)
            paths.append(path)
        log("B %s done" % label)
    summ = pd.DataFrame(rows)
    pth = pd.concat(paths, ignore_index=True)
    summ.to_csv(os.path.join(outdir, "payoff_summary.csv"), index=False)
    pth.to_csv(os.path.join(outdir, "coefs_payoff.csv"), index=False)
    fig_payoff(pth, os.path.join(outdir, "figures", "fig_payoff.png"), est)
    return summ


def ppml(f, y, label):
    d = f.copy()
    d["unit"] = d["stack"].astype(str) + "_" + d.appid.astype(str)
    d["tk"] = d["stack"].astype(str) + "_" + d.k.astype(str)
    cols = event_dummies(d, KM_PAY, -1)
    fit = pf.fepois("%s ~ %s | unit + tk" % (y, " + ".join(c.replace("+", "p").replace("-", "m") for c in cols)),
                    data=d.rename(columns={c: c.replace("+", "p").replace("-", "m") for c in cols}),
                    vcov={"CRV1": "appid"})
    names = [c.replace("+", "p").replace("-", "m") for c in cols]
    b = fit.coef()[names].to_numpy()
    V = fit._vcov
    ks_ = [k for k in KM_PAY if k != -1]
    path = pd.DataFrame({"k": ks_, "beta": b, "se": np.sqrt(np.diag(V)), "outcome": y, "spec": label})
    res = {"spec": label, "outcome": y, "n_obs": int(fit._N), "n_stacks": int(f["stack"].nunique()),
           "n_treated": int(f[f.treated == 1].groupby(["stack", "appid"]).ngroups)}
    return b, V, ks_, path, res


def boot_np(fb, y, n_boot, rng):
    """Game-clustered bootstrap of NP via frequency weights (log-OLS path; PPML path uses the same draws on
    the linearised model is not attempted)."""
    if pf is not None:
        return {"np_boot": "not run for PPML (pyfixest weights path not implemented)"}
    f = fb.copy()
    f["ly"] = np.log(f[y])
    cols = event_dummies(f, KM_PAY, -1)
    unit = (f["stack"].astype(np.int64) * 10_000_000 + f.appid.astype(np.int64)).to_numpy()
    tim = (f["stack"].astype(np.int64) * 100 + (f.k + 50)).to_numpy()
    games = np.unique(f.appid)
    gi = pd.Index(games).get_indexer(f.appid)
    ks_ = [k for k in KM_PAY if k != -1]
    ip = [ks_.index(k) for k in range(0, 4)]
    draws = []
    for _ in range(n_boot):
        cnt = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
        w = cnt[gi]
        dm = demean_stack(f, ["ly"] + cols, unit, tim, w)
        b, _ = ols_cluster(np.nan_to_num(dm[:, 0]), np.nan_to_num(dm[:, 1:]), f.appid.to_numpy(), w)
        draws.append(float(np.sum(np.exp(b[ip]) - 1)))
    d = np.array(draws)
    return {"np_boot_draws": int(len(d)), "np_ci_lo": float(np.percentile(d, 2.5)), "np_ci_hi": float(np.percentile(d, 97.5)),
            "np_boot_se": float(d.std(ddof=1))}


def fig_payoff(pth, path, est):
    fig, axes = plt.subplots(1, 3, figsize=(7.6, 2.7))
    for ax, (y, col, lab, ylab, scale) in zip(axes, [
            ("q_reviews", OLIVE, "Reviews", "% vs controls", "pct"),
            ("R_upper", OLIVE, "Revenue proxy (upper)", "% vs controls", "pct"),
            ("price_avg", RUST, "Average price", "USD vs controls", "lvl")]):
        t = pth[(pth.spec == "pooled") & (pth.outcome == y)]
        t = pd.concat([t, pd.DataFrame({"k": [-1], "beta": [0.0], "se": [0.0]})]).sort_values("k")
        tf = (lambda v: 100 * (np.exp(v) - 1)) if scale == "pct" else (lambda v: v)
        ax.axhline(0, color=GRAY, lw=0.8)
        ax.axvline(-0.5, color=GRAY, lw=0.8, ls=":")
        ax.vlines(t.k, tf(t.beta - 1.96 * t.se), tf(t.beta + 1.96 * t.se), color=col, lw=2)
        ax.plot(t.k, tf(t.beta), color=col, lw=1.2, alpha=0.6)
        ax.scatter(t.k, tf(t.beta), s=30, color=col, edgecolor="white", linewidth=1.2, zorder=3)
        ax.set_title(lab, fontsize=9, color=INK, loc="left")
        ax.set_xlabel("Months since discount starts")
        ax.set_ylabel(ylab)
        ax.set_xticks(KM_PAY)
    estlab = {"ppml": "PPML", "log_ols_balanced_q_pos": "log-OLS, zero-review months dropped"}.get(est, est)
    fig.suptitle("Monthly payoff of publisher-timed discounts, 2019-2026 (%s; prices: IsThereAnyDeal)" % estlab,
                 fontsize=8, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- C. alpha by tier and within-support counterfactuals
def alpha_fit(f, spec):
    f = f.copy()
    f["ly"] = np.log(f.q_reviews)
    f["lp"] = np.log(f.price_avg)
    cols = event_dummies(f, KM_ALPHA, -1)
    unit = (f["stack"].astype(np.int64) * 10_000_000 + f.appid.astype(np.int64)).to_numpy()
    tim = (f["stack"].astype(np.int64) * 100 + (f.k + 50)).to_numpy()
    xcol = "price_avg" if spec == "dollar" else "lp"
    dm = pd.DataFrame(demean_stack(f, ["ly", xcol] + cols, unit, tim), columns=["ly", xcol] + cols)
    cl = pd.Series(pd.factorize(f.appid)[0])
    exog, inst = ["D-3", "D-2"], ["D+0", "D+1"]
    r = IV2SLS(dm.ly, dm[exog], dm[[xcol]], dm[inst]).fit(cov_type="clustered", clusters=cl)
    g = IVGMM(dm.ly, dm[exog], dm[[xcol]], dm[inst], weight_type="clustered", clusters=cl.values).fit(cov_type="clustered", clusters=cl)
    fs = r.first_stage.diagnostics
    coef, se = float(r.params[xcol]), float(r.std_errors[xcol])
    out = {"first_stage_F": float(fs.loc[xcol, "f.stat"]), "hansen_J_p": float(g.j_stat.pval), "n_obs": int(r.nobs),
           "n_events": int(f[f.treated == 1].groupby(["stack", "appid"]).ngroups), "n_games": int(f.appid.nunique()),
           "n_stacks": int(f["stack"].nunique())}
    if spec == "dollar":
        out.update({"alpha": -coef, "se": se})
    else:
        out.update({"elasticity": coef, "se": se})
    return out


def part_c(gm, sp, months, sale_months, outdir, mendeley):
    rows = []
    variants = {}
    for vname, drop in (("sale_free_event_months", True), ("all_event_months", False)):
        f, info = monthly_stacks(gm, sp, months, KM_ALPHA, ctrl_k_hi=1, need_q_pos=True,
                                 sale_months=sale_months, drop_sale_event_months=drop)
        f["tier"] = tier_of(f.list_pre.to_numpy())
        variants[vname] = f
        info.to_csv(os.path.join(outdir, "alpha_events_by_month_%s.csv" % vname), index=False)
        em = pd.PeriodIndex(f.event_month, freq="M").start_time
        subsets = [("pooled", f), ("mendeley_only", f[f.appid.isin(mendeley)]),
                   ("mendeley_iter1_window_2019-08_2020-06", f[f.appid.isin(mendeley) & f.event_month.between("2019-08", "2020-06")])]
        for name, lo, hi in PERIODS:
            subsets.append(("period_" + name, f[(em >= lo) & (em <= hi)]))
        for name, _, _ in TIERS:
            subsets.append(("tier_" + name, f[f.tier == name]))
        for label, sub in subsets:
            if sub[sub.treated == 1].groupby(["stack", "appid"]).ngroups < 30:
                continue
            for spec in ("dollar", "log"):
                try:
                    r = alpha_fit(sub, spec)
                except Exception as e:      # singular subsets are reported, not fatal
                    r = {"error": str(e)[:200]}
                r.update({"variant": vname, "subset": label, "spec": spec})
                rows.append(r)
        log("C %s done" % vname)
    summ = pd.DataFrame(rows)
    summ.to_csv(os.path.join(outdir, "alpha_by_tier.csv"), index=False)
    cf = pd.concat([counterfactuals(variants[v], summ, v) for v in ("all_event_months", "sale_free_event_months")],
                   ignore_index=True)
    cf.to_csv(os.path.join(outdir, "depth_counterfactuals.csv"), index=False)
    return summ, cf


def counterfactuals(f, summ, variant):
    """Revenue change when each treated event's month-0 depth moves by -20/-10/+10/+20 points.
    Dollar logit: R'/R = (p'/p) exp(-alpha (p' - p)); log spec: R'/R = (p'/p)^(1 + eps). Support: the 5-95%
    band of month-0 log price changes (k=0 vs k=-1) of treated events in the same tier."""
    t = f[f.treated == 1]
    p0 = t[t.k == 0].set_index(["stack", "appid"])
    pm = t[t.k == -1].set_index(["stack", "appid"])
    e = p0[["price_avg", "list_price", "max_depth", "tier"]].join(pm[["price_avg"]].rename(columns={"price_avg": "p_pre"}))
    e["dlogp"] = np.log(e.price_avg / e.p_pre)
    base = summ[(summ.variant == variant)]
    rows = []
    for tier, sub in e.groupby("tier"):
        a = base[(base.subset == "tier_" + tier) & (base.spec == "dollar")]
        el = base[(base.subset == "tier_" + tier) & (base.spec == "log")]
        if a.empty or el.empty or "alpha" not in a or pd.isna(a.alpha.iloc[0]) or pd.isna(el.elasticity.iloc[0]):
            continue
        alpha, eps = float(a.alpha.iloc[0]), float(el.elasticity.iloc[0])
        lo, hi = np.percentile(sub.dlogp.dropna(), [5, 95])
        pa = sub.list_price * (1 - sub.max_depth / 100)                     # sale price at the actual depth
        for dpts in (-20, -10, 10, 20):
            dnew = (sub.max_depth + dpts).clip(0, 95)
            pn = sub.list_price * (1 - dnew / 100)
            ratio = pn / pa
            r_d = ratio * np.exp(-alpha * (pn - pa)) - 1
            r_l = ratio ** (1 + eps) - 1
            dlp_new = np.log(pn / sub.p_pre)
            inside = (dlp_new >= lo) & (dlp_new <= hi)
            rows.append({"variant": variant, "tier": tier, "depth_change_pts": dpts, "alpha": alpha, "elasticity": eps, "n_events": int(len(sub)),
                         "share_inside_support": float(inside.mean()),
                         "median_rev_change_dollar_logit": float(r_d.median()),
                         "median_rev_change_dollar_logit_inside": float(r_d[inside].median()) if inside.any() else np.nan,
                         "median_rev_change_log_spec": float(r_l.median()),
                         "median_rev_change_log_spec_inside": float(r_l[inside].median()) if inside.any() else np.nan,
                         "support_dlogp_p5": float(lo), "support_dlogp_p95": float(hi)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- D. comparison table
def compare(outdir, ra, pay, al):
    rows = []

    def add(name, est, se, src, it1=None, it1_src="", note=""):
        rows.append({"estimate": name, "itad_2019_2026": est, "itad_se": se, "itad_source": src,
                     "iteration1": it1, "iteration1_source": it1_src,
                     "iteration2_I2_I4_I5": None, "iteration2_source": "not yet produced by the other session (checked 20 Nov)",
                     "note": note})
    for d in ("publisher", "platform"):
        r = ra[(ra.design == d) & (ra.spec == "pooled") & (ra.outcome == "top100")]
        if len(r):
            add("rank_%s_top100_wk0_1_pp" % d, 100 * r.avg_wk0_1.iloc[0], 100 * r.se_wk0_1.iloc[0], "revenue_rank_summary.csv",
                ITER1["players_week1_%s_pct" % d][0], ITER1["players_week1_%s_pct" % d][2],
                "different outcome: ITAD = top-100 probability (sales); Iteration 1 = log players")
            add("rank_%s_top100_wk2_6_pp" % d, 100 * r.avg_wk2_6.iloc[0], 100 * r.se_wk2_6.iloc[0], "revenue_rank_summary.csv")
    for y in ("R_upper", "R_lower"):
        r = pay[(pay.spec == "pooled") & (pay.outcome == y)]
        if len(r):
            add("net_payoff_%s_months" % y, r.net_payoff_baseline_months.iloc[0], r.get("np_boot_se", pd.Series([None])).iloc[0],
                "payoff_summary.csv", None, "no Iteration 1 counterpart")
    for v in ("all_event_months", "sale_free_event_months"):
        for sub in ("pooled", "mendeley_iter1_window_2019-08_2020-06", "tier_lt10", "tier_10to20", "tier_ge20"):
            r = al[(al.variant == v) & (al.subset == sub) & (al.spec == "dollar")]
            if len(r) and "alpha" in r and pd.notna(r.alpha.iloc[0]):
                same = v == "all_event_months" and sub in ("pooled", "mendeley_iter1_window_2019-08_2020-06")
                add("alpha_dollar_%s_%s" % (v, sub), r.alpha.iloc[0], r.se.iloc[0], "alpha_by_tier.csv",
                    ITER1["alpha_dollar"][0] if same else None, ITER1["alpha_dollar"][2] if same else "",
                    "n_events=%d, F=%.0f, Hansen J p=%.3g" % (r.n_events.iloc[0], r.first_stage_F.iloc[0], r.hansen_J_p.iloc[0]))
    c = pd.DataFrame(rows)
    c.to_csv(os.path.join(outdir, "compare_iterations.csv"), index=False)
    return c


# ---------------------------------------------------------------- data
def load_reviews(dirs, ids):
    rows = []
    for a in ids:
        for d in dirs:
            p = os.path.join(d, "%d.json" % a)
            if os.path.exists(p):
                r = json.load(open(p)).get("results", {})
                for x in r.get("rollups", []):
                    ts = pd.Timestamp(x["date"], unit="s", tz="UTC").tz_localize(None).to_period("M")
                    rows.append((a, str(ts), x["recommendations_up"] + x["recommendations_down"]))
                break
    rv = pd.DataFrame(rows, columns=["appid", "month", "q"])
    return rv.groupby(["appid", "month"], as_index=False).q.sum()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--out", default="output/itad/event_studies")
    ap.add_argument("--parts", default="A,B,C")
    ap.add_argument("--boot", type=int, default=500)
    ap.add_argument("--halloween-as-publisher", action="store_true", help="robustness: drop the Halloween windows from the platform set")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "summary.json")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    rng = np.random.default_rng(634)
    P = os.path.join(a.itad, "panels")
    men = set(pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid"]).appid.astype(int))
    wins = pd.read_csv(os.path.join(P, "sale_windows_itad.csv"), parse_dates=["start", "end"])
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    if a.halloween_as_publisher:
        hw = set(wins.loc[wins.label_guess.str.startswith("Halloween"), "sale_window_id"])
        sp.loc[sp.sale_window_id.isin(hw), "custom"] = True
        sp.loc[sp.sale_window_id.isin(hw), "overlaps_sale"] = False
        wins = wins[~wins.sale_window_id.isin(hw)]
    S = {"decisions": "sample=all games; COVID kept; platform windows=%s" % ("31 (Halloween re-labelled)" if a.halloween_as_publisher else "all 34"),
         "estimator_reviews": "ppml (pyfixest %s)" % pf.__version__ if pf is not None else "log-OLS, units with q>0 in all 7 months (pyfixest not installed)",
         "price_source": "IsThereAnyDeal (isthereanydeal.com)"}

    if "A" in a.parts:
        gw = pd.read_parquet(os.path.join(P, "game_week_itad.parquet"))
        cnt = gw.groupby("appid").top100.sum()
        universe = set(cnt.index[cnt >= 4])
        S["A_universe_games"] = len(universe)
        ra = part_a(gw, sp, wins, universe, a.out, men)
        del gw
    else:
        ra = pd.DataFrame()

    if "B" in a.parts or "C" in a.parts:
        gm = pd.read_parquet(os.path.join(P, "game_month_itad.parquet"),
                             columns=["appid", "month", "price_avg", "list_price", "share_days_disc", "max_depth", "n_price_days"])
        raw = os.path.expanduser(a.data)
        rv = load_reviews([os.path.join(raw, "steam", "review_histograms"),
                           os.path.join(raw, "steam", "review_histograms_2026-11-20")], sorted(gm.appid.unique()))
        have = set(rv.appid)
        gm = gm.merge(rv.rename(columns={"q": "q_reviews"}), on=["appid", "month"], how="left")
        gm.loc[gm.appid.isin(have), "q_reviews"] = gm.loc[gm.appid.isin(have), "q_reviews"].fillna(0)
        gm["full_month"] = (gm.n_price_days == pd.PeriodIndex(gm.month, freq="M").days_in_month).astype(float)
        gm = gm[gm.price_avg > 0]       # free-to-play months carry no price variation to study
        S["monthly_games_with_reviews"] = len(have)
        S["monthly_games_without_reviews"] = int(gm.appid.nunique() - len(have & set(gm.appid)))
        months = [str(p) for p in pd.period_range("2019-01", "2026-10", freq="M")]
        sale_months = set()
        for r in wins.itertuples():
            sale_months.update(str(p) for p in pd.date_range(r.start, r.end).to_period("M"))
        pay = part_b(gm, sp, months, a.out, men, a.boot, rng) if "B" in a.parts else pd.DataFrame()
        al, cf = part_c(gm, sp, months, sale_months, a.out, men) if "C" in a.parts else (pd.DataFrame(), pd.DataFrame())
    else:
        pay = al = cf = pd.DataFrame()

    cmp_ = compare(a.out, ra, pay, al)
    S["compare"] = cmp_.to_dict(orient="records")
    json.dump(S, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=str)
    log("compare:\n%s" % cmp_.to_string())
    log("done")


if __name__ == "__main__":
    main()
