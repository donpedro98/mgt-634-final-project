"""Shared helpers for the nl_* scripts (NESTED_LOGIT_RUNBOOK.md): fixed-effect demeaning by alternating
projections, IV estimation with linearmodels, Sanderson-Windmeijer conditional first-stage F, validity flag."""
import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS, IVGMM
from scipy import stats

TOL = 1e-10


def demean_fe(M, fes, w=None, tol=TOL, maxit=5000):
    """Remove any number of fixed effects from the columns of M by alternating projections (method of
    Gaure 2013 / reghdfe) to a max absolute change < tol. fes: list of integer code arrays."""
    X = np.array(M, dtype=float, copy=True)
    if X.ndim == 1:
        X = X[:, None]
    w = np.ones(len(X)) if w is None else np.asarray(w, float)
    cnt = [np.bincount(g, weights=w) for g in fes]
    for it in range(maxit):
        delta = 0.0
        for g, c in zip(fes, cnt):
            for j in range(X.shape[1]):
                mu = np.bincount(g, weights=X[:, j] * w) / np.where(c > 0, c, 1)
                X[:, j] -= mu[g]
                delta = max(delta, float(np.abs(mu).max()))
        if delta < tol:
            return X, it + 1
    raise RuntimeError("alternating projections did not converge (delta %.3g)" % delta)


def drop_singletons(d, fe_cols):
    """Iteratively drop observations that are alone in any fixed-effect group (they carry no within variation)."""
    n0 = len(d)
    while True:
        keep = np.ones(len(d), bool)
        for c in fe_cols:
            keep &= d.groupby(c)[c].transform("size").to_numpy() > 1
        if keep.all():
            return d, n0 - len(d)
        d = d[keep]


def sw_fstats(dm, x, endog, Z, clusters):
    """Sanderson & Windmeijer (2016) conditional first-stage F for each endogenous variable, cluster-robust:
    residualise X_j on the other endogenous variables by 2SLS (instruments Z, exog x), then Wald-test Z in the
    OLS regression of that residual on [x, Z]; F_SW = Wald / (k_z - (p - 1))."""
    out = {}
    p, kz = len(endog), len(Z)
    for v in endog:
        others = [e for e in endog if e != v]
        if others:
            r = IV2SLS(dm[v], dm[x] if x else None, dm[others], dm[Z]).fit(cov_type="unadjusted")
            e = r.resids
        else:
            e = dm[v]
        o = IV2SLS(e, dm[x + Z], None, None).fit(cov_type="clustered", clusters=clusters, debiased=True)
        b = o.params[Z].to_numpy()
        V = o.cov.loc[Z, Z].to_numpy()
        W = float(b @ np.linalg.solve(V, b))
        df = kz - (p - 1)
        out[v] = {"sw_F": W / df, "sw_df": df, "sw_p": float(1 - stats.chi2.cdf(W, df))}
    return out


def fit_iv(dm, y, x, endog, Z, clusters):
    """2SLS (clustered by game, small-sample corrected) + 2-step GMM with clustered weights for Hansen J."""
    r = IV2SLS(dm[y], dm[x] if x else None, dm[endog], dm[Z]).fit(cov_type="clustered", clusters=clusters, debiased=True)
    fs = r.first_stage.diagnostics
    j = None
    if len(Z) > len(endog):
        g = IVGMM(dm[y], dm[x] if x else None, dm[endog], dm[Z], weight_type="clustered",
                  clusters=clusters.to_numpy()).fit(cov_type="clustered", clusters=clusters)
        j = g.j_stat
    return r, fs, j


def validity(alpha, alpha_se, lam=None, lam_se=None, fstats=None):
    lo = alpha - 1.96 * alpha_se
    sign = bool(alpha > 0 and lo > 0)
    nest = True if lam is None else bool(0 <= lam < 1)
    strong = True if not fstats else all(v["sw_F"] >= 10 for v in fstats.values())
    return {"pass_sign": sign, "pass_nesting": nest, "pass_strength": strong, "valid": sign and nest and strong}
