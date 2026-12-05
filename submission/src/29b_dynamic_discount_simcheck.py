"""Analysis 3 check (DECISIONS.md D3.2): test 29_dynamic_discount.py against answers known in advance.

1. Closed form: with no fatigue, no decay and no dip, revenue per discount day is (1-d) e^{aPd}, maximized at
   d = 1 - 1/(aP), and every extra discount day pays, so the optimizer must return that depth (to the grid point),
   L = 14 and G = 30. Done for three values of aP.
2. Day-by-day simulation: for 200 random policies and random parameters, simulate 20 cycles day by day (fatigue from
   the actual previous depth, gap and count of starts in the previous 180 days; within-spell weights by day; the dip
   on the 30 days before each start) and compare average daily revenue over the last 10 cycles with the cycle formula.
3. Share iteration: foc_iteration must satisfy p = 1/(a(1-s(p))) and reduce to 1/a as s0 -> 0.
Stops with an error on any failure. No data needed.

Example:
  uv run python -I 29b_dynamic_discount_simcheck.py
"""
import importlib.util
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("dd", os.path.join(HERE, "29_dynamic_discount.py"))
dd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dd)


def base(aP, **kw):
    p = dict(aP=aP, s0=1e-9, b_dep=0.0, b_gap=0.0, b_n=0.0, lift=0.1, m_dep=50.0, m_gap=3.5, m_n=3.0,
             delta=0.0, dip_days=30, use_fatigue=False, w=np.ones(21))
    p.update(kw)
    return p


def simulate(depth, L, G, p, cycles=20, keep=10):
    """Average daily revenue over the last `keep` cycles of a day-by-day simulation."""
    C = L + G
    starts = [c * C for c in range(cycles)]
    d = depth / 100.0
    m = dd.multiplier(d, p["aP"], p["s0"])
    rev = np.zeros(cycles * C)
    for c, s in enumerate(starts):
        if c == 0:
            F = 1.0
        else:
            n180 = sum(1 for x in starts[:c] if x >= s - 180)
            gap = s - (starts[c - 1] + L)
            F = max(0.0, 1 + (p["b_dep"] * (depth - p["m_dep"]) + p["b_gap"] * (np.log1p(gap) - p["m_gap"])
                              + p["b_n"] * (n180 - p["m_n"])) / p["lift"]) if p["use_fatigue"] else 1.0
        for t in range(L):
            rev[s + t] = (1 - d) * (1 + (m - 1) * F * p["w"][t])
        for t in range(s + L, s + C):
            nxt = s + C
            rev[t] = np.exp(-p["delta"]) if nxt - t <= p["dip_days"] else 1.0
    return rev[(cycles - keep) * C:].mean()


def main():
    # 1. closed form
    for aP in (2.0, 3.0, 4.88):
        best = dd.optimize(base(aP))[0]
        d_true = 100 * (1 - 1 / aP)
        assert abs(best["depth"] - d_true) <= 0.5 + 1e-9, (aP, best, d_true)
        assert best["L"] == 14 and best["G"] == 30, best
        print("closed form aP %.2f: optimizer d %d, true %.2f, L %d, G %d  OK" % (aP, best["depth"], d_true, best["L"], best["G"]))

    # 2. day-level simulation vs cycle formula
    rng = np.random.default_rng(634)
    worst = 0.0
    for _ in range(200):
        w = dd.week_weights(rng.uniform(0.05, 0.3, 3), rng.uniform(7, 12))
        p = base(rng.uniform(1.5, 5), s0=rng.choice([1e-6, 0.01, 0.05]), b_dep=rng.uniform(-0.005, 0),
                 b_gap=rng.uniform(0, 0.1), b_n=rng.uniform(-0.01, 0.01), lift=rng.uniform(0.08, 0.2),
                 m_dep=rng.uniform(40, 70), m_gap=rng.uniform(3, 4), m_n=rng.uniform(2, 4),
                 delta=rng.uniform(0, 0.3), use_fatigue=True, w=w)
        depth, L, G = int(rng.integers(10, 91)), int(rng.integers(1, 15)), int(rng.integers(30, 200))
        a, b = simulate(depth, L, G, p), float(dd.cycle_revenue(depth, L, G, p))
        worst = max(worst, abs(a - b))
    assert worst < 1e-9, worst
    print("day-level simulation vs formula, 200 random policies: max abs gap %.2e  OK" % worst)

    # 3. share iteration
    for s0 in (1e-6, 0.01, 0.2):
        r = dd.foc_iteration(0.15, 20.0, s0)
        assert r["converged"] and abs(r["p_star"] - 1 / (0.15 * (1 - r["share_at_p_star"]))) < 1e-8
        print("FOC iteration s0 %.0e: p* %.4f in %d steps (1/a = %.4f)  OK" % (s0, r["p_star"], r["steps"], 1 / 0.15))
    assert abs(dd.foc_iteration(0.15, 20.0, 1e-9)["p_star"] - 1 / 0.15) < 1e-6
    print("all checks passed")


if __name__ == "__main__":
    main()
