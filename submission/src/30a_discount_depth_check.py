"""Step O (DECISIONS.md O1.5): known-answer checks of 30_discount_depth_robustness.py's model and solver. No data needed.

1. Closed form. With the sale covering the whole month (L = 30) and no fatigue, the logit model's revenue is
   30 (1 - d) exp(|e| d / rbar), maximized at d* = 1 - rbar / |e|. The grid and the Session 21 iteration must find it.
2. Corner. With a constant elasticity e < -1 and L = 30, revenue 30 (1 - d) ** (1 + e) rises with depth, so the best
   depth is the 95% cap.
3. Accounting. With no demand response (e = 0) the gain is exactly -100 d L / (L + g): the discount only gives money
   away on the sale days.
Exits non-zero if any check fails.

Usage (from submission/src/):
  uv run python -I 30a_discount_depth_check.py
"""
import importlib.util
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("o29", os.path.join(HERE, "30_discount_depth_robustness.py"))
o29 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(o29)

FAT = {"mean_prev_depth": 57.0, "mean_log1p_gap": 5.0}       # irrelevant when the fatigue coefficients are zero
fails = []


def check(name, ok, detail):
    print("%-4s %s: %s" % ("ok" if ok else "FAIL", name, detail))
    if not ok:
        fails.append(name)


for e, rbar in ((-3.65, 0.997), (-2.25, 0.997), (-3.0, 0.9), (-5.0, 1.0)):
    truth = 100 * (1 - rbar / abs(e))
    d, G, _ = o29.best_depth(30, 31, e, rbar, "logit", FAT, 0.0, 0.0)
    path, curv = o29.iterate_depth(30, 31, e, rbar, "logit", FAT, 0.0, 0.0)
    it = path[-1]["depth_pct"]
    check("closed form e=%.2f rbar=%.3f" % (e, rbar), abs(d - truth) <= 0.5 and abs(it - truth) < 1e-4 and curv < 0,
          "truth %.4f%%, grid %d%%, iteration %.4f%% in %d steps, curvature %.4f" % (truth, d, it, len(path) - 1, curv))

for e in (-1.5, -3.65):
    d, _, _ = o29.best_depth(30, 31, e, 0.997, "constant", FAT, 0.0, 0.0)
    check("corner e=%.2f" % e, d == 95, "best depth %d%% (expected the 95%% cap)" % d)

worst = 0.0
for d in (10, 33, 67, 95):
    for L in (1, 7, 14):
        for g in (30, 31, 90, 365):
            got = float(o29.gain(d, L, g, 0.0, 0.997, "logit", FAT, 0.0, 0.0))
            worst = max(worst, abs(got - (-100 * (d / 100) * L / (L + g))))
check("accounting with no demand response", worst < 1e-10, "largest error %.2e" % worst)

sys.exit(1 if fails else 0)
