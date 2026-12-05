"""Step O: chart for 30_discount_depth_robustness.py, in the team's chart style.

Reads only <in>/depth_paths.csv and <in>/results.json. Draws the headline (logit, no fatigue, 7-day sale every
31 days): the change in a year's revenue against never discounting, by depth, for both elasticities, with each best
depth marked and the typical 67% shown. Writes <in>/fig_discount_depth.{pdf,svg,png}; refuses to overwrite.

Usage (from submission/src/; MCK_SANS matches the slides):
  MCK_SANS="Liberation Sans" uv run python -I 30b_discount_depth_chart.py --in output/discount_opt
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "style"))

import matplotlib.pyplot as plt   # noqa: E402
import pandas as pd               # noqa: E402
import mck_style as mck           # noqa: E402

LABELS = {"shipped_2sls": ("Elasticity −3.65 (shipped 2SLS, all games)", mck.NAVY),
          "poisson_age6": ("Elasticity −2.25 (Poisson IV, games 6+ months old)", mck.CYAN)}


def minus(x, fmt="%.0f"):
    return (fmt % x).replace("-", "−")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="inp", default="output/discount_opt")
    a = ap.parse_args()
    out = os.path.join(a.inp, "fig_discount_depth")
    if any(os.path.exists(out + ext) for ext in (".pdf", ".svg", ".png")):
        sys.exit("refusing to overwrite %s" % out)
    R = json.load(open(os.path.join(a.inp, "results.json")))
    typ = R["typical_policy"]
    p = pd.read_csv(os.path.join(a.inp, "depth_paths.csv"))
    p = p[(p.form == "logit") & (p.fatigue == "off") & (p.length == typ["length"])]
    allsc = pd.read_csv(os.path.join(a.inp, "scenarios.csv"))
    sel = (allsc.form == "logit") & (allsc.length == typ["length"])
    sc = allsc[sel & (allsc.fatigue == "off")].set_index("elasticity")
    fz = allsc[sel & (allsc.fatigue == "on")].set_index("elasticity")
    cycle = int(typ["length"] + typ["gap"])

    mck.apply()
    fig, ax = plt.subplots(figsize=(7.28, 4.6))
    fig.subplots_adjust(left=0.085, right=0.96, top=0.79, bottom=0.2)
    mck.title(fig, "Revenue from a %d-day discount every %d days, by depth," % (typ["length"], cycle),
              "% change in a year's revenue against never discounting", footnote=1)
    keys = ["shipped_2sls", "poisson_age6"]
    mck.legend_row(fig, [LABELS[k][0] for k in keys], [LABELS[k][1] for k in keys], y=0.885)
    for k in keys:
        s = p[p.elasticity == k]
        ax.plot(s.depth, s.gain_pct, color=LABELS[k][1], lw=1.8, zorder=3)
        d, gbest = int(sc.loc[k, "best_depth"]), float(sc.loc[k, "best_gain_pct"])
        mck.marker(ax, d, gbest, drop_line=False)
        ax.text(d, gbest + 0.9, "Best: %d%% off, %s%%" % (d, minus(gbest, "%+.1f")), ha="center", va="bottom",
                fontsize=mck.SIZE_BODY, fontweight="bold")
        t = float(sc.loc[k, "gain_at_typical_depth_pct"])
        mck.marker(ax, typ["depth"], t, drop_line=False)
        ax.text(typ["depth"] + 1.2, t, minus(t, "%+.1f") + "%", ha="left", va="center", fontsize=mck.SIZE_BODY)
    ax.axhline(0, color=mck.TICK_TEXT, lw=0.6, zorder=1)
    ax.axvline(typ["depth"], color=mck.BLACK, lw=0.7, ls=(0, (1, 2)), zorder=2)
    ax.text(typ["depth"] + 1.2, 19.3, "Typical discount\nin our data: %d%% off" % typ["depth"], ha="left", va="top",
            fontsize=mck.SIZE_BODY, fontstyle="italic")
    ax.set_xlim(10, 95)
    ax.set_xticks([10, 20, 30, 40, 50, 60, 70, 80, 90])
    ax.set_xticklabels(["%d%%" % x for x in (10, 20, 30, 40, 50, 60, 70, 80, 90)])
    ax.set_ylim(-20, 20)
    mck.style_value_axis(ax, 10)
    ax.set_yticks([-20, -10, 0, 10, 20])
    ax.set_yticklabels([minus(y) for y in (-20, -10, 0, 10, 20)])
    for s_ in ("left", "right", "top"):
        ax.spines[s_].set_visible(False)
    fig.text(0.055, 0.03,
             "1. One custom discount of %d days, %d days after the last one ended (the medians in our data); Steam's seasonal "
             "sales unchanged. Elasticities of monthly reviews with respect to the\nmonth's average price; logit demand "
             "calibrated to each; extra demand falls on sale days at the sale price. Discount fatigue left out (measured "
             "only for gaps of %d+ days);\nwith it the best depths fall to %d%% and %d%%. No costs. "
             "Sources: IsThereAnyDeal (isthereanydeal.com), used with permission; Steam reviews; team analysis."
             % (typ["length"], typ["gap"], round(R["fatigue"]["gap_p5"]), fz.loc[keys[0], "best_depth"],
                fz.loc[keys[1], "best_depth"]),
             fontsize=6.5, color=mck.TICK_TEXT, ha="left", va="bottom")
    mck.save(fig, out)
    print("wrote %s.pdf" % out)


if __name__ == "__main__":
    main()
