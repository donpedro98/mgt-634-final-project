"""Step Q (DECISIONS.md Q1): Poisson estimation of the payoff (Model 2) and the elasticity (Model 3), 2019-2026.

The shipped payoff is log-OLS on stack-units with reviews in all seven months, and the shipped elasticity is 2SLS
on log reviews in positive months. Both drop zero-review months and take logs of a noisy count. This script keeps
the zeros and estimates in levels:

  Q1.2  Payoff: PPML (pyfixest.fepois), treated x month dummies, stack-unit and stack x month fixed effects,
        SEs clustered by game. Net payoff NP = sum_{k=0..3}(exp(b_k) - 1) against month -1 and against the
        pre-dip baseline (mean of months -3 and -2, as 23b). 500-draw game-clustered bootstrap. Three columns:
        (a) log-OLS on units positive in all 7 months (the shipped number), (b) PPML on the same units,
        (c) PPML on all units (headline).
  Q1.3  Elasticity: multiplicative-error Poisson IV (Mullahy 1997, as in Session 17) with the stack-unit and
        stack x month effects removed (poisson_iv below; the differenced form of Q1.5). Just identified, one instrument at a time
        (D+0, D+1), dollar and log price; 2SLS on log q with the same instrument alongside. 200-draw
        game-clustered bootstrap. The point estimate is the root reached from the 2SLS start; four other starts
        report any further roots (diagnostic only). A failed point estimate is reported as missing, with no
        interval (Q5.4).

--min-age-months N (Q3, post-hoc, chosen after Q2's diagnostics): drop every stack-unit, treated or control,
whose game was released less than N months before the event month (release dates from the Steam appdetails files,
read as UTF-8 on every platform; games that Steam lists without a date, blank or delisted, stay in and are counted,
and any file that cannot be read stops the script, Q5.1). 0 = the pre-registered sample.

Samples are X6.B's and X6.C's (all_event_months) stacks, built with 23_itad_event_studies.py's functions
(imported; 23 is not edited). Before estimating, the script checks that its stacks have the same events by month
as the shipped files in results/itad/event_studies/.

Inputs (read-only): <itad>/panels/{game_month_itad.parquet, spells_itad.parquet, sale_windows_itad.csv},
  <data>/steam/review_histograms*/ (as 23).
Outputs (refuses to overwrite): <out>/results.json, payoff_ppml.csv, coefs_payoff_ppml.csv, elasticity_poisson_iv.csv,
  bootstrap_draws_payoff.csv, bootstrap_draws_iv.csv

Usage (needs `uv sync --group ppml` in submission/). Afterwards, run a plain `uv sync` before any baseline script:
23_itad_event_studies.py switches its payoff to PPML whenever pyfixest can be imported, and `uv run` without the
group does not remove it (Q5.5).
  uv run --group ppml python -I 27_poisson.py --data ../data
  uv run --group ppml python -I 27_poisson.py --data ../data --min-age-months 6 --out output/poisson_age6
  uv run --group ppml python -I 27_poisson.py --data ../data --boot-payoff 20 --boot-iv 10 --out output/poisson_smoke
"""
import argparse
import glob
import importlib.util
import json
import os
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS
from scipy.optimize import root

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("es23", os.path.join(HERE, "23_itad_event_studies.py"))
es = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(es)
pf = es.pf
T0 = time.time()
SHIPPED = os.path.join(HERE, "..", "results", "itad", "event_studies")


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


# ---------------------------------------------------------------- Poisson IV with two-way fixed effects
def poisson_iv(q, X, W, u, t, w=None, start=None, tol=1e-8):
    """Multiplicative-error IV with stack-unit and stack x month effects (DECISIONS.md Q1.5).

    Model: q = exp(X theta + mu_u + lambda_t) * zeta, E[zeta | instruments, mu] = 1, X endogenous.
    R = q exp(-X theta) / (stack-month mean of q exp(-X theta)) removes lambda (stacks are balanced, so the
    stack-month effect is exactly this normalisation). The unit effect is removed by differencing, not by
    division: d = R - mean_u(R) = exp(mu_u) * (zeta_t - mean_u(zeta)) up to a stack constant, so E[W d] = 0 needs
    only E[zeta | W, mu] = 1 in every month (strictly exogenous instruments), whatever the count noise. (The ratio
    form R / mean_u(R), Q1.3, is biased when counts are small: 27a showed -4.1 for a true -3.)
    X and W have the same number of columns (just identified). u, t: integer codes. w: frequency weights,
    constant within a unit. Returns theta, a converged flag and the largest absolute moment."""
    w = np.ones(len(q)) if w is None else w
    n_t = np.bincount(t, w)
    cnt_u = np.bincount(u)

    def g(theta):
        e = q * np.exp(-X @ theta)
        E = np.bincount(t, w * e, minlength=len(n_t))
        R = e * (n_t / E)[t]
        d = R - (np.bincount(u, R) / cnt_u)[u]
        return W.T @ (w * d) / w.sum()

    theta0 = np.zeros(X.shape[1]) if start is None else np.asarray(start, float)
    sol = root(g, theta0, method="hybr", options={"xtol": 1e-12})
    norm = float(np.max(np.abs(g(sol.x))))
    return sol.x, bool(norm < tol and np.all(np.isfinite(sol.x))), norm


def codes(*cols):
    return pd.MultiIndex.from_arrays(cols).factorize()[0] if len(cols) > 1 else pd.factorize(cols[0])[0]


# ---------------------------------------------------------------- data (as 23_itad_event_studies.main, parts B and C)
def load_data(data, itad):
    P = os.path.join(itad, "panels")
    wins = pd.read_csv(os.path.join(P, "sale_windows_itad.csv"), parse_dates=["start", "end"])
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    gm = pd.read_parquet(os.path.join(P, "game_month_itad.parquet"),
                         columns=["appid", "month", "price_avg", "list_price", "share_days_disc", "max_depth", "n_price_days"])
    raw = os.path.expanduser(data)
    rv = es.load_reviews([os.path.join(raw, "steam", "review_histograms"),
                          os.path.join(raw, "steam", "review_histograms_2026-11-20")], sorted(gm.appid.unique()))
    have = set(rv.appid)
    gm = gm.merge(rv.rename(columns={"q": "q_reviews"}), on=["appid", "month"], how="left")
    gm.loc[gm.appid.isin(have), "q_reviews"] = gm.loc[gm.appid.isin(have), "q_reviews"].fillna(0)
    gm["full_month"] = (gm.n_price_days == pd.PeriodIndex(gm.month, freq="M").days_in_month).astype(float)
    gm = gm[gm.price_avg > 0]
    months = [str(p) for p in pd.period_range("2019-01", "2026-10", freq="M")]
    sale_months = set()
    for r in wins.itertuples():
        sale_months.update(str(p) for p in pd.date_range(r.start, r.end).to_period("M"))
    return gm, sp, months, sale_months


APPDETAILS = ("appdetails", "appdetails_nl_2026-11-20")


def release_dates(data):
    """appid -> release date from the Steam appdetails files (first folder that has the game).

    Files are read as UTF-8 on every platform (Q5.1: Windows' default CP1252 cannot decode 1,153 of them, and
    the old catch-all turned those games into "no release date", which the age rule keeps). A game is undated only
    when Steam says so: success false (store page gone) or a blank date. Anything else that cannot be read stops
    the script with the file name. Returns the dates and the counts (dated, blank, unavailable)."""
    rel, counts = {}, {"dated": 0, "blank": 0, "unavailable": 0}
    for d in APPDETAILS:
        folder = os.path.join(os.path.expanduser(data), "steam", d)
        files = [p for p in glob.glob(os.path.join(folder, "*.json"))
                 if os.path.basename(p).split(".")[0].isdigit()]        # skips e.g. _failed_last_run.json
        if not files:
            raise ValueError("no Steam appdetails files in %s" % folder)
        for p in sorted(files):
            a = int(os.path.basename(p).split(".")[0])
            if a in rel:
                continue
            try:
                with open(p, encoding="utf-8") as fh:
                    j = json.load(fh)
                v = j.get(str(a), j) if isinstance(j, dict) else None
                if not isinstance(v, dict) or "success" not in v:
                    raise ValueError("not a Steam appdetails record")
                if v["success"] is False:
                    rel[a] = pd.NaT
                    counts["unavailable"] += 1
                    continue
                if v["success"] is not True or not isinstance(v.get("data"), dict):
                    raise ValueError("success is true but there is no data object")
                dt = (v["data"].get("release_date") or {}).get("date")
                if not dt:
                    rel[a] = pd.NaT
                    counts["blank"] += 1
                    continue
                rel[a] = pd.to_datetime(dt, errors="coerce")
                if pd.isna(rel[a]):
                    raise ValueError("release date %r is not a date" % dt)
                counts["dated"] += 1
            except (OSError, ValueError, AttributeError, TypeError) as e:   # JSON and Unicode errors are ValueErrors
                raise ValueError("cannot read the release date in %s: %s" % (p, e)) from e
    return rel, counts


def age_filter(f, rel, min_age, R, name):
    """Drop stack-units whose game is younger than min_age months at the event month (Q3)."""
    if not min_age:
        return f
    age = (pd.PeriodIndex(f.event_month, freq="M").start_time - f.appid.map(rel)).dt.days / 30.4375
    young = age < min_age
    unit = ["stack", "appid"]
    R.setdefault("age_rule", {})[name] = {
        "min_age_months": min_age,
        "units_dropped": int(f[young].groupby(unit).ngroups),
        "treated_units_dropped": int(f[young & (f.treated == 1)].groupby(unit).ngroups),
        "units_kept_without_release_date": int(f[age.isna()].groupby(unit).ngroups),
        "units_kept": int(f[~young].groupby(unit).ngroups)}
    return f[~young].reset_index(drop=True)


def same_as_shipped(info, name):
    ref = pd.read_csv(os.path.join(SHIPPED, name))
    return bool(info.reset_index(drop=True).equals(ref[info.columns].reset_index(drop=True)))


# ---------------------------------------------------------------- payoff
def np_from(b, ks_):
    """NP against month -1 and against the pre-dip baseline (mean of months -3, -2), as in 23b."""
    post = [ks_.index(k) for k in range(0, 4)]
    pre = [ks_.index(k) for k in (-3, -2)]
    base = np.mean(b[pre])
    return float(np.sum(np.exp(b[post]) - 1)), float(np.sum(np.exp(b[post] - base) - 1))


def np_delta_se(b, V, ks_):
    post = [ks_.index(k) for k in range(0, 4)]
    pre = [ks_.index(k) for k in (-3, -2)]
    g1 = np.zeros(len(b)); g1[post] = np.exp(b[post])
    base = np.mean(b[pre])
    g2 = np.zeros(len(b)); g2[post] = np.exp(b[post] - base); g2[pre] = -np.exp(b[post] - base).sum() / 2
    return float(np.sqrt(g1 @ V @ g1)), float(np.sqrt(g2 @ V @ g2))


def ppml_fit(f, y, weights=None, vcov=True):
    d = f.copy()
    d["unit"] = codes(d["stack"].to_numpy(), d.appid.to_numpy())
    d["tk"] = codes(d["stack"].to_numpy(), d.k.to_numpy())
    cols = es.event_dummies(d, es.KM_PAY, -1)
    ren = {c: c.replace("+", "p").replace("-", "m") for c in cols}
    d = d.rename(columns=ren)
    names = [ren[c] for c in cols]
    kw = {"vcov": {"CRV1": "appid"}} if vcov else {"vcov": "iid"}
    if weights is not None:
        d["w_"] = weights
        kw["weights"] = "w_"
    fit = es.pf.fepois("%s ~ %s | unit + tk" % (y, " + ".join(names)), data=d, **kw)
    b = fit.coef()[names].to_numpy()
    return b, (fit._vcov if vcov else None), int(fit._N)


def logols_fit(fb, y):
    fb = fb.copy()
    fb["ly"] = np.log(fb[y])
    b, V, ks_, _, _ = es.run_es(fb, "ly", es.KM_PAY, -1, "x")
    return b, V


def concentration(f):
    """Share of treated reviews held by the largest treated stack-units (Q2's diagnostic, both definitions; Q5.3).

    month_m1: units ranked by month -1 reviews, share of treated month -1 reviews.
    pre_mean: units ranked by mean reviews over months -3..-1, share of the sum of those means (what Q2 computed).
    The top 1% / 10% is round(share x number of treated units)."""
    unit = ["stack", "appid"]
    tr = f[f.treated == 1]
    by = {"month_m1": tr[tr.k == -1].set_index(unit).q_reviews,
          "pre_mean": tr[tr.k.isin([-3, -2, -1])].groupby(unit).q_reviews.mean()}
    out = {"treated_units": int(len(by["month_m1"]))}
    for name, v in by.items():
        v = v.sort_values(ascending=False)
        for share in (0.01, 0.10):
            n = int(round(share * len(v)))
            out["%s_top%d_units" % (name, round(share * 100))] = n
            out["%s_top%d_share" % (name, round(share * 100))] = float(v.head(n).sum() / v.sum())
    return out


def payoff(f_all, n_boot, rng, R):
    f_all = f_all.copy()
    f_all["R_upper"] = f_all.price_avg * f_all.q_reviews
    f_all["R_lower"] = f_all.list_price * (1 - f_all.max_depth / 100) * f_all.q_reviews
    ks_ = [k for k in es.KM_PAY if k != -1]
    rows, paths, draws = [], [], []
    for y in ("q_reviews", "R_upper", "R_lower"):
        pos = f_all.groupby(["stack", "appid"])[y].transform("min") > 0
        allzero = f_all.groupby(["stack", "appid"])[y].transform("max") == 0
        fb = f_all[pos]
        fits = {"a_logols_balanced": logols_fit(fb, y),
                "b_ppml_balanced": ppml_fit(fb, y)[:2],
                "c_ppml_all": ppml_fit(f_all, y)[:2]}
        for col, (b, V) in fits.items():
            np1, np2 = np_from(b, ks_)
            se1, se2 = np_delta_se(b, V, ks_)
            sub = fb if col != "c_ppml_all" else f_all[~allzero]
            rows.append({"outcome": y, "column": col, "np_vs_month_m1": np1, "np_vs_month_m1_se_delta": se1,
                         "np_vs_predip": np2, "np_vs_predip_se_delta": se2,
                         "n_obs": int(len(sub)), "n_units": int(sub.groupby(["stack", "appid"]).ngroups),
                         "n_treated_units": int(sub[sub.treated == 1].groupby(["stack", "appid"]).ngroups),
                         "n_games": int(sub.appid.nunique())})
            paths.append(pd.DataFrame({"outcome": y, "column": col, "k": ks_, "beta": b, "se": np.sqrt(np.diag(V))}))
        log("payoff %s: %s" % (y, ", ".join("%s NP %.3f" % (r["column"], r["np_vs_month_m1"]) for r in rows[-3:])))
    R["payoff_units"] = {"stack_units": int(f_all.groupby(["stack", "appid"]).ngroups),
                         "units_zero_in_some_month_q": int((~(f_all.groupby(["stack", "appid"]).q_reviews.min() > 0)).sum())}
    R["concentration"] = concentration(f_all)

    # bootstrap the headline (PPML on all units) for the two revenue bounds, as 23 does for log-OLS
    games = np.unique(f_all.appid)
    gi = pd.Index(games).get_indexer(f_all.appid)
    for i in range(n_boot):
        cnt = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
        w = cnt[gi]
        keep = w > 0
        rec = {"draw": i}
        for y in ("R_upper", "R_lower"):
            try:
                b, _, _ = ppml_fit(f_all[keep], y, weights=w[keep], vcov=False)
                rec[y + "_np_vs_month_m1"], rec[y + "_np_vs_predip"] = np_from(b, ks_)
            except Exception as e:
                rec[y + "_error"] = str(e)[:120]
        draws.append(rec)
        if (i + 1) % 50 == 0:
            log("payoff bootstrap %d/%d" % (i + 1, n_boot))
    dr = pd.DataFrame(draws)
    summ = pd.DataFrame(rows)
    for y in ("R_upper", "R_lower"):
        for m in ("np_vs_month_m1", "np_vs_predip"):
            col = "%s_%s" % (y, m)
            if col in dr:
                v = dr[col].dropna()
                sel = (summ.outcome == y) & (summ.column == "c_ppml_all")
                summ.loc[sel, m + "_ci_lo"] = float(np.percentile(v, 2.5)) if len(v) else np.nan
                summ.loc[sel, m + "_ci_hi"] = float(np.percentile(v, 97.5)) if len(v) else np.nan
                summ.loc[sel, m + "_boot_se"] = float(v.std(ddof=1)) if len(v) > 1 else np.nan
                summ.loc[sel, "boot_draws_ok"] = int(len(v))
    return summ, pd.concat(paths, ignore_index=True), dr


# ---------------------------------------------------------------- elasticity
def iv_arrays(f, spec, inst):
    f = f.copy()
    cols = es.event_dummies(f, es.KM_ALPHA, -1)
    x = f.price_avg.to_numpy(float) if spec == "dollar" else np.log(f.price_avg.to_numpy(float))
    X = np.column_stack([x, f["D-3"], f["D-2"]])
    W = np.column_stack([f[inst], f["D-3"], f["D-2"]])
    u = codes(f["stack"].to_numpy(), f.appid.to_numpy())
    t = codes(f["stack"].to_numpy(), f.k.to_numpy())
    return f.q_reviews.to_numpy(float), X, W, u, t


def tsls_single(f, spec, inst):
    """2SLS of ln q on price with one instrument, as 23's alpha_fit but one instrument. f must hold only units with
    reviews in every month (need_q_pos=True): demean_stack is exact only for balanced stacks (Q5.2)."""
    per_unit = f.groupby(["stack", "appid"]).q_reviews.agg(["size", "min"])
    if (per_unit["min"] <= 0).any() or (per_unit["size"] != len(es.KM_ALPHA)).any():
        raise ValueError("tsls_single needs units with reviews in all %d months" % len(es.KM_ALPHA))
    f = f.copy()
    f["ly"] = np.log(f.q_reviews)
    f["lp"] = np.log(f.price_avg)
    cols = es.event_dummies(f, es.KM_ALPHA, -1)
    unit = (f["stack"].astype(np.int64) * 10_000_000 + f.appid.astype(np.int64)).to_numpy()
    tim = (f["stack"].astype(np.int64) * 100 + (f.k + 50)).to_numpy()
    xcol = "price_avg" if spec == "dollar" else "lp"
    dm = pd.DataFrame(es.demean_stack(f, ["ly", xcol] + cols, unit, tim), columns=["ly", xcol] + cols)
    cl = pd.Series(pd.factorize(f.appid)[0])
    r = IV2SLS(dm.ly, dm[["D-3", "D-2"]], dm[[xcol]], dm[inst]).fit(cov_type="clustered", clusters=cl)
    return float(r.params[xcol]), float(r.std_errors[xcol]), float(r.first_stage.diagnostics.loc[xcol, "f.stat"]), int(r.nobs)


def other_roots(q, X, W, u, t, b2sls):
    """Distinct converged roots of the Poisson IV moment from five starts: 2SLS, 0, half, twice and minus 2SLS.
    A diagnostic for Q5.4 (Conor's review found three roots for the 6-month log D+1 model)."""
    found = []
    for s in (b2sls, 0.0, 0.5 * b2sls, 2 * b2sls, -b2sls):
        th, ok, _ = poisson_iv(q, X, W, u, t, start=[s, 0, 0])
        if ok and not any(abs(th[0] - r) <= 1e-4 * max(1.0, abs(r)) for r in found):
            found.append(float(th[0]))
    return sorted(found)


def drop_allzero(f):
    nz = f.groupby(["stack", "appid"]).q_reviews.transform("max") > 0
    return f[nz].reset_index(drop=True), int((~nz).groupby([f["stack"], f.appid]).first().sum())


def elasticity(f_all, f_pos, n_boot, rng, R):
    rows, draws = [], []
    f_all, n_zero_units = drop_allzero(f_all)
    R["elasticity_units"] = {"all_months_units_dropped_all_zero": n_zero_units,
                             "all_months_units": int(f_all.groupby(["stack", "appid"]).ngroups),
                             "positive_months_units": int(f_pos.groupby(["stack", "appid"]).ngroups)}
    games = np.unique(f_all.appid)
    gi = pd.Index(games).get_indexer(f_all.appid)
    for spec in ("log", "dollar"):
        for inst in ("D+0", "D+1"):
            coef_2sls, se_2sls, F, n_2sls = tsls_single(f_pos, spec, inst)
            res = {"spec": spec, "instrument": inst, "tsls_logq_coef": coef_2sls, "tsls_logq_se": se_2sls,
                   "tsls_first_stage_F": F, "tsls_n_obs": n_2sls}
            for sample, f in (("positive_months", f_pos), ("all_months", f_all)):
                q, X, W, u, t = iv_arrays(f, spec, inst)
                th, ok, nrm = poisson_iv(q, X, W, u, t, start=[coef_2sls, 0, 0])
                # Q5.4: the point estimate is the root reached from the 2SLS start (one start, as the code always
                # did). Other starts only check whether the moment has more than one root; they choose nothing.
                roots = other_roots(q, X, W, u, t, coef_2sls)
                res.update({"piv_%s_coef" % sample: float(th[0]) if ok else np.nan,
                            "piv_%s_converged" % sample: ok, "piv_%s_last_iterate" % sample: float(th[0]),
                            "piv_%s_moment_norm" % sample: nrm, "piv_%s_n_obs" % sample: int(len(q)),
                            "piv_%s_roots" % sample: " ".join("%.4g" % r for r in roots),
                            "piv_%s_several_roots" % sample: len(roots) > 1})
            # bootstrap: the headline Poisson IV (all months), frequency weights by game. It runs even when the
            # point estimate failed, so the random draws of the other rows do not change, but then no interval is
            # reported (Q5.4).
            q, X, W, u, t = iv_arrays(f_all, spec, inst)
            start = [res["piv_all_months_last_iterate"], 0, 0]
            bs = []
            for i in range(n_boot):
                cnt = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
                w = cnt[gi]
                keep = w > 0
                uu, tt = pd.factorize(u[keep])[0], pd.factorize(t[keep])[0]
                th, ok, nrm = poisson_iv(q[keep], X[keep], W[keep], uu, tt, w=w[keep], start=start)
                bs.append(th[0] if ok else np.nan)
                draws.append({"spec": spec, "instrument": inst, "draw": i, "coef": th[0], "converged": ok})
            bs = np.array(bs)
            okb = bs[np.isfinite(bs)] if res["piv_all_months_converged"] else np.array([])
            res.update({"piv_all_months_boot_se": float(okb.std(ddof=1)) if len(okb) > 1 else np.nan,
                        "piv_all_months_ci_lo": float(np.percentile(okb, 2.5)) if len(okb) else np.nan,
                        "piv_all_months_ci_hi": float(np.percentile(okb, 97.5)) if len(okb) else np.nan,
                        "boot_draws": n_boot, "boot_draws_failed": int(n_boot - np.isfinite(bs).sum())})
            rows.append(res)               # dollar spec: the coefficient is -alpha (alpha per $ in the shipped table)
            log("elasticity %s %s: 2SLS %.3f | Poisson IV positive %.3f, all %.3f (ok %s/%s), boot SE %.3f; "
                "roots positive [%s], all [%s]" % (
                    spec, inst, coef_2sls, res["piv_positive_months_coef"], res["piv_all_months_coef"],
                    res["piv_positive_months_converged"], res["piv_all_months_converged"],
                    res["piv_all_months_boot_se"], res["piv_positive_months_roots"], res["piv_all_months_roots"]))
    return pd.DataFrame(rows), pd.DataFrame(draws)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--out", default="output/poisson")
    ap.add_argument("--boot-payoff", type=int, default=500)
    ap.add_argument("--boot-iv", type=int, default=200)
    ap.add_argument("--parts", default="payoff,elasticity")
    ap.add_argument("--min-age-months", type=float, default=0, help="Q3 post-hoc rule; 0 = pre-registered sample")
    a = ap.parse_args()
    if pf is None:
        sys.exit("pyfixest is not installed: run `uv sync --group ppml` in submission/")
    if os.path.exists(os.path.join(a.out, "results.json")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    os.makedirs(a.out, exist_ok=True)
    R = {"run_started": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "pyfixest": pf.__version__,
         "settings": {"data": a.data, "itad": a.itad, "boot_payoff": a.boot_payoff, "boot_iv": a.boot_iv, "seed": 634,
                      "min_age_months": a.min_age_months},
         "price_source": "IsThereAnyDeal (isthereanydeal.com)"}
    rng = np.random.default_rng(634)
    gm, sp, months, sale_months = load_data(a.data, a.itad)
    log("data: %d game-months" % len(gm))
    rel = {}
    if a.min_age_months:
        try:
            rel, R["release_files"] = release_dates(a.data)
        except ValueError as e:
            sys.exit(str(e))
        log("release dates: %s" % R["release_files"])

    if "payoff" in a.parts:
        f_pay, info = es.monthly_stacks(gm, sp, months, es.KM_PAY, ctrl_k_hi=3, need_q_pos=False)
        R["payoff_stacks_match_shipped"] = same_as_shipped(info, "payoff_events_by_month.csv")
        if not R["payoff_stacks_match_shipped"]:
            sys.exit("payoff stacks differ from results/itad/event_studies/payoff_events_by_month.csv; stopping")
        f_pay = age_filter(f_pay, rel, a.min_age_months, R, "payoff")
        summ, paths, dr = payoff(f_pay, a.boot_payoff, rng, R)
        summ.to_csv(os.path.join(a.out, "payoff_ppml.csv"), index=False)
        paths.to_csv(os.path.join(a.out, "coefs_payoff_ppml.csv"), index=False)
        dr.to_csv(os.path.join(a.out, "bootstrap_draws_payoff.csv"), index=False)
        R["payoff"] = summ.to_dict(orient="records")

    if "elasticity" in a.parts:
        f_pos, info = es.monthly_stacks(gm, sp, months, es.KM_ALPHA, ctrl_k_hi=1, need_q_pos=True)
        R["elasticity_stacks_match_shipped"] = same_as_shipped(info, "alpha_events_by_month_all_event_months.csv")
        if not R["elasticity_stacks_match_shipped"]:
            sys.exit("elasticity stacks differ from the shipped alpha_events_by_month_all_event_months.csv; stopping")
        f_all, info_all = es.monthly_stacks(gm, sp, months, es.KM_ALPHA, ctrl_k_hi=1, need_q_pos=False)
        f_pos = age_filter(f_pos, rel, a.min_age_months, R, "elasticity_positive_months")
        f_all = age_filter(f_all, rel, a.min_age_months, R, "elasticity_all_months")
        R["elasticity_events_all_months"] = int(info_all.treated.sum())
        R["elasticity_events_positive_months"] = int(info.treated.sum())
        el, dr = elasticity(f_all, f_pos, a.boot_iv, rng, R)
        el.to_csv(os.path.join(a.out, "elasticity_poisson_iv.csv"), index=False)
        dr.to_csv(os.path.join(a.out, "bootstrap_draws_iv.csv"), index=False)
        R["elasticity"] = el.to_dict(orient="records")

    with open(os.path.join(a.out, "results.json"), "w") as fh:
        json.dump(R, fh, indent=1, default=float)
    log("done")


if __name__ == "__main__":
    main()
