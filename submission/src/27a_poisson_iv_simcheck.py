"""Step Q1.4 (DECISIONS.md): check that 27_poisson.py's Poisson IV recovers a known elasticity on simulated data.

Simulates stacks shaped like the elasticity design: per stack, treated and control units observed in months
-3..+1, a stack-unit effect (many low-demand units, so many zero months), a stack x month effect, and a discount
that lowers the treated units' price in months 0 and +1. Price is endogenous: it rises with the demand shock.
Reviews are Poisson counts with mean exp(beta ln p + mu + lambda + xi), E[exp(xi)] = 1.

For each replication it estimates, with one instrument at a time (D+0, D+1):
  - Poisson IV (27_poisson.poisson_iv) on all months, zeros included;
  - 2SLS of ln q on ln p on units with reviews in every month (the shipped estimator's sample), for comparison.
    Q5.2: until 3 Dec this dropped single zero months instead, which leaves unbalanced stacks that 23's
    demean_stack cannot handle, so its 2SLS benchmark was wrong (Conor Flanigan's review, PR #19).
Passes if each Poisson IV's mean over replications is within TOL of beta. Exits non-zero otherwise.

Usage:
  uv run --group ppml python -I 27a_poisson_iv_simcheck.py                     # writes output/poisson_simcheck/check.json
  uv run --group ppml python -I 27a_poisson_iv_simcheck.py --beta -2 --out output/poisson_simcheck_b2
"""
import argparse
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("p27", os.path.join(HERE, "27_poisson.py"))
p27 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p27)

TOL = 0.05


def simulate(rng, beta, n_stacks=40, n_tr=30, n_ctrl=300):
    K = [-3, -2, -1, 0, 1]
    rows = []
    appid = 0
    for s in range(n_stacks):
        lam = rng.normal(0, 0.2, len(K))
        for tr in [1] * n_tr + [0] * n_ctrl:
            appid += 1
            mu = rng.normal(-0.3, 1.2)                         # low-demand units have many zero months
            lp0 = rng.normal(np.log(15), 0.5)
            depth = rng.uniform(0.2, 0.7) if tr else 0.0
            for j, k in enumerate(K):
                xi = rng.normal(-0.5 * 0.3 ** 2, 0.3)           # E[exp(xi)] = 1
                disc = depth if (tr and k in (0, 1)) else 0.0
                lp = lp0 + np.log(1 - disc) + 0.5 * xi + rng.normal(0, 0.05)   # price rises with demand: endogenous
                m = np.exp(beta * (lp - np.log(15)) + mu + lam[j] + xi)
                rows.append((s, appid, k, tr, np.exp(lp), rng.poisson(m)))
    return pd.DataFrame(rows, columns=["stack", "appid", "k", "treated", "price_avg", "q_reviews"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--beta", type=float, default=-3.0)
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--seed", type=int, default=634)
    ap.add_argument("--out", default="output/poisson_simcheck")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "check.json")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    rng = np.random.default_rng(a.seed)
    rec = []
    for r in range(a.reps):
        f = simulate(rng, a.beta)
        f_all, _ = p27.drop_allzero(f)
        f_pos = f[f.groupby(["stack", "appid"]).q_reviews.transform("min") > 0]      # as need_q_pos=True in 23
        for inst in ("D+0", "D+1"):
            q, X, W, u, t = p27.iv_arrays(f_all, "log", inst)
            tsls = p27.tsls_single(f_pos, "log", inst)[0]
            th, ok, nrm = p27.poisson_iv(q, X, W, u, t, start=[tsls, 0, 0])
            rec.append({"rep": r, "instrument": inst, "poisson_iv": float(th[0]), "converged": ok, "moment_norm": nrm,
                        "tsls_balanced_positive": tsls, "share_zero_months": float((f.q_reviews == 0).mean())})
    d = pd.DataFrame(rec)
    check = {"true_beta": a.beta, "reps": a.reps, "seed": a.seed, "tolerance": TOL,
             "share_zero_months": float(d.share_zero_months.mean()), "all_converged": bool(d.converged.all())}
    for inst, g in d.groupby("instrument"):
        check[inst] = {"poisson_iv_mean": float(g.poisson_iv.mean()), "poisson_iv_sd": float(g.poisson_iv.std(ddof=1)),
                       "tsls_balanced_positive_mean": float(g.tsls_balanced_positive.mean()),
                       "tsls_balanced_positive_sd": float(g.tsls_balanced_positive.std(ddof=1))}
    check["pass"] = bool(check["all_converged"] and all(abs(check[i]["poisson_iv_mean"] - a.beta) <= TOL
                                                        for i in ("D+0", "D+1")))
    os.makedirs(a.out, exist_ok=True)
    d.to_csv(os.path.join(a.out, "replications.csv"), index=False)
    with open(os.path.join(a.out, "check.json"), "w") as fh:
        json.dump(check, fh, indent=1)
    print(json.dumps(check, indent=1))
    sys.exit(0 if check["pass"] else 1)


if __name__ == "__main__":
    main()
