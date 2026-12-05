"""Analysis 3 chart (DECISIONS.md D3): revenue against discount depth, static and dynamic, team style.

Reads only <in>/results.json, <in>/path_depth.csv and <in>/fatigue_depth_scale.csv from 29_dynamic_discount.py. For one price tier, at the optimal
length and gap, draws
  - dynamic: R(d) with fatigue, decay within the discount and the pre-discount dip (path_depth.R_dynamic);
  - static: the same cycle with none of them, (L * r(d) + G) / (L + G), r = revenue per discount day
    (path_depth.short_run_rev_per_discount_day),
both as % above never discounting, and marks both optima and the observed median depth.
Writes <in>/<name>.{pdf,svg,png}; refuses to overwrite.

Usage:
  uv run python -I 29c_dynamic_discount_chart.py --in output/dynamic_discount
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
    ap.add_argument("--in", dest="inp", default="output/dynamic_discount")
    ap.add_argument("--name", default="fig_dynamic_discount")
    ap.add_argument("--tier", default="pooled")
    a = ap.parse_args()
    out = os.path.join(a.inp, a.name)
    if any(os.path.exists(out + ext) for ext in (".pdf", ".svg", ".png")):
        sys.exit("refusing to overwrite %s.*; pass a new --name" % out)
    S = json.load(open(os.path.join(a.inp, "results.json")))[a.tier]
    p = pd.read_csv(os.path.join(a.inp, "path_depth.csv"))
    p = p[p.tier == a.tier].sort_values("depth")
    L, G = S["optimum"]["L"], S["optimum"]["G"]
    dyn = 100 * (p.R_dynamic.to_numpy() - 1)
    sta = 100 * ((L * p.short_run_rev_per_discount_day.to_numpy() + G) / (L + G) - 1)
    x = p.depth.to_numpy()
    d_dyn, d_sta, d_obs = S["optimum"]["depth"], S["static_optimum_depth"], S["observed_policy"]["depth"]
    B = S["bootstrap"]["depth"]
    fz = pd.read_csv(os.path.join(a.inp, "fatigue_depth_scale.csv")).set_index(["tier", "label"])
    f_lo = int(fz.loc[(a.tier, "as_shipped"), "depth"])
    f_hi = int(fz.loc[(a.tier, "review_clean_spec"), "depth"])

    mck.apply()
    fig, ax = plt.subplots(figsize=(7.28, 4.6))
    fig.subplots_adjust(left=0.085, right=0.96, top=0.78, bottom=0.20)
    mck.title(fig, "Revenue by discount depth,", "%% above never discounting (%d days on sale, then %d days off)" % (L, G),
              footnote=1)
    mck.legend_row(fig, ["With fatigue, decay and pre-discount dip (dynamic)", "Each discount on its own (static)"],
                   [mck.CYAN, mck.GRAY], y=0.885)
    ax.plot(x, sta, color=mck.GRAY, lw=1.6)
    ax.plot(x, dyn, color=mck.CYAN, lw=2.0)
    hi = np.ceil(max(dyn.max(), sta.max()) / 10) * 10
    lo = min(0, np.floor(min(dyn.min(), sta.min()) / 10) * 10)
    ax.set_ylim(lo, hi)
    ax.set_xlim(10, 90)
    ax.set_xticks(range(10, 91, 10))
    ax.set_xticklabels(["%d%%" % v if v == 10 else str(v) for v in range(10, 91, 10)])
    mck.style_value_axis(ax, 10)
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)
    yd = dyn[x == d_dyn][0]
    ys = dyn[x == d_sta][0]
    mck.marker(ax, d_dyn, yd)
    mck.marker(ax, d_sta, ys)
    gain = 100 * (S["optimum"]["R"] / S["R_static_depth_at_opt_L_G"] - 1)
    mck.callout(ax, (d_dyn, yd + 0.20 * (hi - lo)), "%d%%" % d_dyn, "dynamic optimum",
                "%d–%d%% across fatigue estimates²" % (f_lo, f_hi))
    mck.callout(ax, (d_sta - 9, ys - 0.24 * (hi - lo)), "%d%%" % d_sta, "static optimum",
                "= observed median" if d_obs == d_sta else "observed median %d%%" % d_obs)
    mck.note(ax, ((d_dyn + d_sta) / 2, lo + 0.06 * (hi - lo)), "+%.0f%% revenue at %d%% vs %d%%" % (gain, d_dyn, d_sta),
             ha="center")
    fig.text(0.055, 0.035,
             "1. Steady cycle of custom discounts under Steam's rules (1–14 days, 30 days between discounts; seasonal sales left out). "
             "Gain now: logit with Model 3's α = %.3f per \\$ at list \\$%.2f.\n"
             "Fatigue and gap effects: Model 6 (publisher-timed); decay: Model 1; dip: Model 2. 95%% of 1,000 bootstrap draws put the "
             "dynamic optimum: %.0f–%.0f%%.\n"
             "2. Low end: Model 6's top-100 fatigue term as estimated; high end: scaled to the clean-baseline review spec (DECISIONS D3.4). "
             "Prices from IsThereAnyDeal (isthereanydeal.com)." % (S["alpha"], S["list_price"], B["p2_5"], B["p97_5"]),
             fontsize=6.5, color=mck.TICK_TEXT, ha="left", va="bottom")
    mck.save(fig, out)
    print("wrote %s.pdf" % out)


if __name__ == "__main__":
    main()
