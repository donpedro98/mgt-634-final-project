"""NESTED_LOGIT_RUNBOOK.md N3: nested logit identified from discount events (pre-registered in DECISIONS_NL.md).

Nested logit with small shares: d ln s_j = -alpha/(1-lambda) dp_j + lambda alpha/(1-lambda) sum_k s(k|g) dp_k + (month)
  =>  D ln q_j = b1 (-Dp_j) + b2 (-R_j) + stack FE + nest FE + e,   R_j = sum_{k in g, k != j} s(k|g,pre) Dp_k
      b1 = alpha/(1-lambda), b2 = -lambda alpha/(1-lambda)  =>  alpha = b1 + b2, lambda = -b2/b1.
(The j-own term -lambda s(j|g) alpha/(1-lambda) Dp_j is second order; the outside-good term is common to a month.)
The algebra is checked on a simulated nested logit before estimation (simulation_check.json).

Stacks: one per month m, 2019-04..2026-10. Treated: a clean custom spell starts in m and no discount day in
m-3..m-1. Controls: no discount day in m-3..m. D = month m minus the mean of m-3..m-1 (ln q and p). Units: q > 0
and price observed (>= 15 days) in all four months. Rival weights s(k|g,pre) = k's reviews in m-3..m-1 over the
nest's, over all sample games of the nest with prices observed in the four months and a review histogram.
platform_overlap: the game's own spell starting in m overlaps a platform window (a month-level indicator would
be collinear with the stack FE; judgment call logged). SEs clustered by game; alpha and lambda: 500-draw
game-clustered bootstrap (seed 634) and delta method.

Variants: 1 main; 2 custom-only months; 3a genre fests out; 3b nest x year FE; 4 IV for R_j (share-weighted
rivals reaching their cool-down limit in m); 5 by period; 6 Mendeley (genre, tag); 7 log price (D ln p).

Outputs: output/nested_logit/n3/{results.csv, simulation_check.json, binned_controls.csv};
regression frame (ITAD prices) in output/nested_logit/panel/n3_frame.parquet (excluded from submission).

Example:
  sbatch --job-name=nl_n3 --mem=32G --time=02:00:00 run_py.sbatch nl_05_event_nested_logit.py
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nl_common import demean_fe  # noqa: E402

C1, C2 = pd.Timestamp("2022-03-28"), pd.Timestamp("2023-03-01")    # cool-down 42 -> 28 days, 28 -> 30 days (X7)
T0 = time.time()


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


# ---------------------------------------------------------------- simulation check of the algebra
def simulate(alpha=0.15, lam=0.5, G=8, J=150, T=60, seed=634, depth=(0.2, 0.8), frac_month=1.0):
    rng = np.random.default_rng(seed)
    nest = np.repeat(np.arange(G), J)
    xi = rng.normal(-2, 1.0, G * J)
    p0 = rng.uniform(5, 40, G * J)

    def shares(p):
        d = (xi - alpha * p) / (1 - lam)
        D = np.bincount(nest, weights=np.exp(d))
        sjg = np.exp(d) / D[nest]
        IV = D ** (1 - lam)
        sg = IV / (1 + IV.sum())
        return sjg * sg[nest], sjg
    rows = []
    s0, sjg0 = shares(p0)
    for t in range(T):
        cut = rng.random(G * J) < 0.15
        if t % 5 == 0:                       # a "platform sale": one whole nest cuts
            cut |= nest == rng.integers(G)
        dp = np.where(cut, -p0 * rng.uniform(*depth, G * J) * frac_month, 0.0)   # frac_month: share of the month on discount
        s1, _ = shares(p0 + dp)
        S = np.bincount(nest, weights=sjg0 * dp)
        R = S[nest] - sjg0 * dp
        rows.append(pd.DataFrame({"t": t, "nest": nest, "dl": np.log(s1) - np.log(s0), "mdp": -dp, "mR": -R}))
    f = pd.concat(rows, ignore_index=True)
    M, _ = demean_fe(f[["dl", "mdp", "mR"]].to_numpy(), [f.t.to_numpy(), f.nest.to_numpy()])
    b = np.linalg.lstsq(M[:, 1:], M[:, 0], rcond=None)[0]
    return {"true_alpha": alpha, "true_lambda": lam, "b1": float(b[0]), "b2": float(b[1]),
            "alpha_hat": float(b[0] + b[1]), "lambda_hat": float(-b[1] / b[0]),
            "b1_theory": alpha / (1 - lam), "b2_theory": -lam * alpha / (1 - lam)}


# ---------------------------------------------------------------- frame
def eligible_months(sp):
    """Months in which each game reaches its cool-down limit after a custom spell (42 days before 28 Mar 2022,
    28 days from then, 30 days from 1 Mar 2023)."""
    c = sp[sp.custom][["appid", "end"]].copy()
    e42, e28, e30 = c.end + pd.Timedelta(days=42), c.end + pd.Timedelta(days=28), c.end + pd.Timedelta(days=30)
    el = np.where(e42 < C1, e42, np.where(np.maximum(e28, C1) < C2, np.maximum(e28, C1), np.maximum(e30, C2)))
    c["m"] = pd.to_datetime(el).to_period("M").astype(str)
    return set(zip(c.appid, c.m))


def build_frame(D, sp, smp, nest_col, log_price, elig):
    d = D[D["in_" + smp]].copy()
    apps = np.sort(d.appid.unique())
    months = [str(p) for p in pd.period_range("2019-01", "2026-10", freq="M")]
    ai = pd.Index(apps).get_indexer(d.appid)
    mi = pd.Index(months).get_indexer(d.month)
    A, M = len(apps), len(months)

    def arr(col, fill=np.nan):
        x = np.full((A, M), fill)
        x[ai, mi] = d[col].to_numpy(float)
        return x
    q, p, disc = arr("q_reviews"), arr("price_avg"), arr("share_days_disc")
    if log_price:
        p = np.log(p)
    nest = d.groupby("appid")[nest_col].first().reindex(apps).to_numpy()
    nest_codes = pd.factorize(nest)[0]
    cs = sp[sp.custom & sp.clean & ~sp.left_censored].copy()
    cs["m"] = cs.start.dt.to_period("M").astype(str)
    start = set(zip(cs.appid, cs.m))
    ovl = set(zip(cs.loc[cs.overlaps_sale, "appid"], cs.loc[cs.overlaps_sale, "m"]))
    fest = {}
    fcol = "genre_fest_flag_%s_%s" % ("genre" if nest_col == "nest_genre" else "tag", smp)
    if fcol in d:
        fest = d.groupby([nest_col, "month"])[fcol].first().fillna(False).to_dict()
    sale_m = set(d.loc[d.sale_days_in_month > 0, "month"])
    frames = []
    for t in range(3, M):
        m = months[t]
        win = slice(t - 3, t + 1)
        pw, qw, dw = p[:, win], q[:, win], disc[:, win]
        p_ok = np.isfinite(pw).all(axis=1)
        q_obs = np.isfinite(qw).all(axis=1)
        dp = pw[:, 3] - pw[:, :3].mean(axis=1)
        qpre = qw[:, :3].sum(axis=1)
        # rival pool: prices observed in all four months, histogram present
        pool = p_ok & q_obs
        wq = np.where(pool, qpre, 0.0)
        Q = np.bincount(nest_codes, weights=wq, minlength=nest_codes.max() + 1)
        S = np.bincount(nest_codes, weights=np.where(pool, wq * dp, 0.0), minlength=nest_codes.max() + 1)
        Qj = Q[nest_codes]
        R = (S[nest_codes] - wq * np.where(pool, dp, 0)) / np.where(Qj > 0, Qj, np.nan)
        el_now = np.array([(a, m) in elig for a in apps], float)
        E = np.bincount(nest_codes, weights=wq * el_now, minlength=nest_codes.max() + 1)
        Zr = (E[nest_codes] - wq * el_now) / np.where(Qj > 0, Qj, np.nan)
        unit = pool & (qw > 0).all(axis=1)
        pre_clean = (dw[:, :3] == 0).all(axis=1)
        st = np.array([(a, m) in start for a in apps])
        tr = unit & pre_clean & st
        ctrl = unit & (dw == 0).all(axis=1)
        keep = tr | ctrl
        if not keep.any():
            continue
        idx = np.where(keep)[0]
        dl = np.log(qw[idx, 3]) - np.log(qw[idx, :3]).mean(axis=1)
        frames.append(pd.DataFrame({
            "stack": m, "appid": apps[idx], "nest": nest[idx], "treated": tr[idx].astype(int), "dlnq": dl,
            "mdp": -dp[idx], "mR": -R[idx], "z_rival_elig": Zr[idx],
            "platform_overlap": np.array([(apps[i], m) in ovl for i in idx], float) * tr[idx],
            "month_has_platform": m in sale_m,
            "fest": np.array([bool(fest.get((nest[i], m), False)) for i in idx]),
            "nestyear": [str(nest[i]) + "_" + m[:4] for i in idx]}))
    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------- estimation
def ols_fe(f, fe_cols, w=None, iv=False):
    cols = ["dlnq", "mdp", "mR", "platform_overlap"] + (["z_rival_elig"] if iv else [])
    fes = [pd.factorize(f[c])[0] for c in fe_cols]
    M, _ = demean_fe(f[cols].to_numpy(float), fes, w=w)
    dm = pd.DataFrame(M, columns=cols, index=f.index)
    keep_po = dm.platform_overlap.std() > 1e-12
    x = ["mdp", "mR"] + (["platform_overlap"] if keep_po else [])
    if w is not None:
        sw = np.sqrt(w)
        b = np.linalg.lstsq(dm[x].to_numpy() * sw[:, None], dm.dlnq.to_numpy() * sw, rcond=None)[0]
        return b[0], b[1]
    cl = pd.Series(pd.factorize(f.appid)[0], index=f.index)
    if iv:
        xo = ["mdp"] + (["platform_overlap"] if keep_po else [])
        r = IV2SLS(dm.dlnq, dm[xo], dm[["mR"]], dm[["z_rival_elig"]]).fit(cov_type="clustered", clusters=cl, debiased=True)
        return r, float(r.first_stage.diagnostics.loc["mR", "f.stat"])
    r = IV2SLS(dm.dlnq, dm[x], None, None).fit(cov_type="clustered", clusters=cl, debiased=True)
    return r, None


def summarize(r):
    b, V = r.params, r.cov
    b1, b2 = float(b["mdp"]), float(b["mR"])
    v11, v22, v12 = float(V.loc["mdp", "mdp"]), float(V.loc["mR", "mR"]), float(V.loc["mdp", "mR"])
    a = b1 + b2
    a_se = np.sqrt(v11 + v22 + 2 * v12)
    lam = -b2 / b1
    g = np.array([b2 / b1 ** 2, -1 / b1])            # d lambda / d(b1, b2)
    lam_se = float(np.sqrt(g @ np.array([[v11, v12], [v12, v22]]) @ g))
    return dict(b1=b1, b1_se=np.sqrt(v11), b2=b2, b2_se=np.sqrt(v22), alpha=a, alpha_se=a_se, **{"lambda": lam},
                lambda_se_delta=lam_se, n=int(r.nobs))


def bootstrap(f, fe_cols, n_boot, rng):
    games = np.unique(f.appid)
    gi = pd.Index(games).get_indexer(f.appid)
    out = []
    for _ in range(n_boot):
        cnt = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
        w = cnt[gi]
        k = w > 0
        b1, b2 = ols_fe(f[k], fe_cols, w=w[k])
        out.append((b1 + b2, -b2 / b1 if b1 != 0 else np.nan, b1, b2))
    return np.array(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panel", default="output/nested_logit/panel/demand_month.parquet")
    ap.add_argument("--spells", default="output/itad/panels/spells_itad.parquet")
    ap.add_argument("--out", default="output/nested_logit/n3")
    ap.add_argument("--frame-out", default="output/nested_logit/panel/n3_frame.parquet")
    ap.add_argument("--boot", type=int, default=500)
    ap.add_argument("--sample-frac", type=float, default=1.0, help="share of games kept (timing test, L4)")
    ap.add_argument("--only", help="comma list of variant names (test)")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "results.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(a.out, exist_ok=True)
    grid = []
    for al, la in [(0.15, 0.5), (0.15, 0.2), (0.15, 0.0)]:
        for dep, fm in [((0.2, 0.8), 1.0), ((0.2, 0.8), 0.4), ((0.05, 0.3), 0.4)]:
            sim = simulate(alpha=al, lam=la, depth=dep, frac_month=fm)
            sim.update(depth=list(dep), frac_month=fm)
            grid.append(sim)
            log("simulation alpha %.2f lambda %.1f depth %s x %.1f month: alpha_hat %.4f lambda_hat %.4f (b1 %.4f vs %.4f)" % (
                al, la, dep, fm, sim["alpha_hat"], sim["lambda_hat"], sim["b1"], sim["b1_theory"]))
    json.dump({"note": "linear small-change approximation; exact when lambda = 0, overstates lambda and understates alpha "
                       "when lambda > 0, more so for larger price changes", "grid": grid},
              open(os.path.join(a.out, "simulation_check.json"), "w"), indent=1)
    D = pd.read_parquet(a.panel)
    if a.sample_frac < 1:
        g = np.sort(D.appid.unique())
        keep = np.random.default_rng(634).choice(g, int(len(g) * a.sample_frac), replace=False)
        D = D[D.appid.isin(keep)]
    sp = pd.read_parquet(a.spells)
    elig = eligible_months(sp)
    rng = np.random.default_rng(634)
    frames = {}

    def frame(smp, nest_col, logp):
        k = (smp, nest_col, logp)
        if k not in frames:
            frames[k] = build_frame(D, sp, smp, nest_col, logp, elig)
            log("frame %s: %d rows, %d treated, %d stacks" % (k, len(frames[k]), frames[k].treated.sum(), frames[k]["stack"].nunique()))
        return frames[k]

    V = [("1_main", ("wide", "nest_genre", False), lambda f: f, ["stack", "nest"], False),
         ("2_custom_only_months", ("wide", "nest_genre", False), lambda f: f[~f.month_has_platform], ["stack", "nest"], False),
         ("3a_no_genre_fests", ("wide", "nest_genre", False), lambda f: f[~f.fest], ["stack", "nest"], False),
         ("3b_nest_x_year_fe", ("wide", "nest_genre", False), lambda f: f, ["stack", "nest", "nestyear"], False),
         ("4_iv_rule_timed_rivals", ("wide", "nest_genre", False), lambda f: f.dropna(subset=["z_rival_elig"]), ["stack", "nest"], True),
         ("5a_before_2022-03", ("wide", "nest_genre", False), lambda f: f[f["stack"] <= "2022-02"], ["stack", "nest"], False),
         ("5b_from_2022-04", ("wide", "nest_genre", False), lambda f: f[f["stack"] >= "2022-04"], ["stack", "nest"], False),
         ("6a_mendeley_genre", ("mendeley", "nest_genre", False), lambda f: f, ["stack", "nest"], False),
         ("6b_mendeley_tag", ("mendeley", "nest_tag", False), lambda f: f, ["stack", "nest"], False),
         ("7_log_price", ("wide", "nest_genre", True), lambda f: f, ["stack", "nest"], False)]
    rows = []
    for name, fk, sel, fe_cols, iv in V:
        if a.only and name not in a.only.split(","):
            continue
        f = sel(frame(*fk)).dropna(subset=["dlnq", "mdp", "mR"]).reset_index(drop=True)
        t0 = time.time()
        r, fsF = ols_fe(f, fe_cols, iv=iv)
        row = dict(variant=name, sample=fk[0], nest=fk[1], price=("log" if fk[2] else "dollar"), fe="+".join(fe_cols),
                   estimator=("2SLS: mR instrumented by z_rival_elig" if iv else "OLS"), n_treated=int(f.treated.sum()),
                   n_controls=int((f.treated == 0).sum()), n_games=int(f.appid.nunique()), n_stacks=int(f["stack"].nunique()),
                   first_stage_F_mR=fsF, **summarize(r))
        if a.boot and not iv:
            B = bootstrap(f, fe_cols, a.boot, rng)
            row.update(boot_draws=len(B), alpha_lo=float(np.nanpercentile(B[:, 0], 2.5)), alpha_hi=float(np.nanpercentile(B[:, 0], 97.5)),
                       lambda_lo=float(np.nanpercentile(B[:, 1], 2.5)), lambda_hi=float(np.nanpercentile(B[:, 1], 97.5)),
                       alpha_boot_se=float(np.nanstd(B[:, 0], ddof=1)), lambda_boot_se=float(np.nanstd(B[:, 1], ddof=1)),
                       share_b2_negative=float((B[:, 3] < 0).mean()))
        else:
            row.update(alpha_lo=row["alpha"] - 1.96 * row["alpha_se"], alpha_hi=row["alpha"] + 1.96 * row["alpha_se"],
                       lambda_lo=row["lambda"] - 1.96 * row["lambda_se_delta"], lambda_hi=row["lambda"] + 1.96 * row["lambda_se_delta"])
        row["pass_sign"] = bool(row["alpha"] > 0 and row["alpha_lo"] > 0)
        row["pass_nesting"] = bool(0 <= row["lambda"] < 1)
        row["b2_negative"] = bool(row["b2"] < 0)
        row["valid"] = row["pass_sign"] and row["pass_nesting"] and (fsF is None or fsF >= 10)
        row["seconds"] = round(time.time() - t0, 1)
        rows.append(row)
        log("%-24s N %7d (tr %5d)  b1 %.4f (%.4f)  b2 %.4f (%.4f)  alpha %.4f [%.4f, %.4f]  lambda %.3f [%.3f, %.3f]  valid %s  %.0fs" % (
            name, row["n"], row["n_treated"], row["b1"], row["b1_se"], row["b2"], row["b2_se"], row["alpha"], row["alpha_lo"],
            row["alpha_hi"], row["lambda"], row["lambda_lo"], row["lambda_hi"], row["valid"], row["seconds"]))
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "results.csv"), index=False)
    # binned scatter for controls (N4 figure): D ln q vs -R_j after stack and nest FE
    f = frame("wide", "nest_genre", False)
    c = f[f.treated == 0].dropna(subset=["dlnq", "mR"]).reset_index(drop=True)
    M, _ = demean_fe(c[["dlnq", "mR"]].to_numpy(float), [pd.factorize(c["stack"])[0], pd.factorize(c.nest)[0]])
    b = pd.DataFrame({"mR": M[:, 1], "dlnq": M[:, 0]})
    b["bin"] = pd.qcut(b.mR, 20, labels=False, duplicates="drop")
    b.groupby("bin").agg(mR=("mR", "mean"), dlnq=("dlnq", "mean"), n=("mR", "size")).to_csv(os.path.join(a.out, "binned_controls.csv"))
    if a.sample_frac == 1 and not os.path.exists(a.frame_out):
        f.to_parquet(a.frame_out, index=False)
    log("done")


if __name__ == "__main__":
    main()
