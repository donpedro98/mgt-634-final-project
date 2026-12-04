"""Step U2: chart of estimated units around publisher-timed discounts (28_rank_units_event_study.py), team style.

Reads only <in>/coefs_units.csv and <in>/summary.json. Draws the weekly event-study path of ln estimated units
at the low and high ends of the b range, as % vs controls, for the headline sample (rank-101 floor).
Writes <in>/<name>.{pdf,svg,png}; refuses to overwrite.

Usage:
  uv run python -I 28c_rank_units_chart.py --in output/rank_units_u2_v2
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "style"))

import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
import pandas as pd               # noqa: E402
import mck_style as mck           # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="inp", default="output/rank_units_u2")
    ap.add_argument("--name", default="fig_units_event_study")
    ap.add_argument("--design", default="publisher")
    ap.add_argument("--spec", default="pooled_rank101_floor")
    a = ap.parse_args()
    out = os.path.join(a.inp, a.name)
    if any(os.path.exists(out + ext) for ext in (".pdf", ".svg", ".png")):
        sys.exit("refusing to overwrite %s.*; pass a new --name" % out)
    S = json.load(open(os.path.join(a.inp, "summary.json")))
    c = pd.read_csv(os.path.join(a.inp, "coefs_units.csv"))
    c = c[(c.design == a.design) & (c.spec == a.spec)]
    blo, bhi = min(S["b_values"]), max(S["b_values"])
    series = [("lu_%.2f" % blo, "Estimated units, b = %.2f (U1 calibration)" % blo, mck.CYAN),
              ("lu_%.2f" % bhi, "Estimated units, b = %.2f (app-store benchmark)" % bhi, mck.NAVY),
              ("lnp", "Price paid", mck.GRAY)]
    n_ev = [r for r in S["A"] if r["design"] == a.design and r["spec"] == a.spec and r["outcome"] == "lnp"][0]["n_treated"]
    rev = {r["outcome"]: r["pct_wk0_1"] for r in S["A"] if r["design"] == a.design and r["spec"] == a.spec}
    rev_lo, rev_hi = rev["lr_%.2f" % blo], rev["lr_%.2f" % bhi]

    mck.apply()
    fig, ax = plt.subplots(figsize=(7.28, 4.6))
    fig.subplots_adjust(left=0.085, right=0.96, top=0.78, bottom=0.2)
    mck.title(fig, "Weekly units around a publisher-timed discount,", "% vs games not discounted", footnote=1)
    mck.legend_row(fig, [s[1] for s in series], [s[2] for s in series], y=0.885)
    vals = []
    for j, (y, _, col) in enumerate(series):
        t = c[c.outcome == y][["k", "beta", "se"]]
        t = pd.concat([t, pd.DataFrame({"k": [-1], "beta": [0.0], "se": [0.0]})]).sort_values("k")
        x = t.k.to_numpy() + (j - 1) * 0.12
        pct = 100 * (np.exp(t.beta) - 1)
        lo, hi = 100 * (np.exp(t.beta - 1.96 * t.se) - 1), 100 * (np.exp(t.beta + 1.96 * t.se) - 1)
        ax.vlines(x, lo, hi, color=col, lw=1.6)
        ax.plot(x, pct, color=col, lw=1.2)
        ax.scatter(x, pct, s=22, color=col, zorder=3, linewidths=0)
        vals += list(lo) + list(hi)
    ax.axhline(0, color=mck.TICK_TEXT, lw=0.6)
    ax.axvline(-0.5, color=mck.TICK_TEXT, lw=0.6, ls=":")
    ax.set_xticks(range(-4, 7))
    ax.set_xticklabels(["Week %d" % k if k == -4 else str(k) for k in range(-4, 7)])
    lo_, hi_ = np.floor(min(vals) / 25) * 25, np.ceil(max(vals) / 25) * 25
    ax.set_ylim(lo_, hi_)
    mck.style_value_axis(ax, 25)
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)
    fig.text(0.055, 0.035,
             "1. ln units = b × (−ln rank) − ln price paid. Chart-implied revenue, b × (−ln rank), rises %+.0f%% to %+.0f%% in weeks 0–1; the rest of the units "
             "gain is the price cut, by construction.\n"
             "Weeks off the US top-100 chart count as rank 101, so the lift is a lower bound. Stacked event study, week −1 = 0, 95%% CIs, SEs by game; "
             "%s discounts, 2019–2026.\n"
             "Sources: Steam weekly top sellers; prices from IsThereAnyDeal (isthereanydeal.com)."
             % (rev_lo, rev_hi, "{:,}".format(n_ev)), fontsize=6.5, color=mck.TICK_TEXT, ha="left", va="bottom")
    mck.save(fig, out)
    print("wrote %s.pdf" % out)


if __name__ == "__main__":
    main()
