"""Step U1: chart of the rank-to-revenue calibration (25_rank_to_units.py), in the team's chart style.

Reads only <in>/results.json and <in>/binned.csv, so every number on the chart comes from the calibration.
Writes <in>/fig_rank_revenue.{pdf,svg,png} (the PDF is the deliverable). Refuses to overwrite.

Usage:
  uv run python -I 25c_rank_units_chart.py                    # reads and writes output/rank_units/
  uv run python -I 25c_rank_units_chart.py --in output/rank_units_simcheck/estimate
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

RANK_TICKS = [1, 3, 10, 30, 100]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="inp", default="output/rank_units")
    ap.add_argument("--name", default="fig_rank_revenue")
    a = ap.parse_args()
    out = os.path.join(a.inp, a.name)
    if any(os.path.exists(out + ext) for ext in (".pdf", ".svg", ".png")):
        sys.exit("refusing to overwrite %s.*; pass a new --name" % out)

    R = json.load(open(os.path.join(a.inp, "results.json")))
    bins = pd.read_csv(os.path.join(a.inp, "binned.csv"))
    b = R["headline"]["b"]
    se = R["headline"]["b_se_bootstrap"]
    n_gm, n_games = "{:,}".format(R["sample_game_months"]), "{:,}".format(R["sample_games"])
    months = R.get("panel_months", ["", ""])

    # binned scatter: both axes net of game and month effects (rank mean added back); the line has the headline slope
    x = bins.mean_ln_rank.to_numpy()
    y = bins.y_rev_resid.to_numpy() - bins.y_rev_resid.mean()
    x0 = x.mean()
    xs = np.linspace(x.min() - 0.15, x.max() + 0.15, 50)
    ys = -b * (xs - x0)

    mck.apply()
    fig, ax = plt.subplots(figsize=(7.28, 4.6))
    fig.subplots_adjust(left=0.085, right=0.96, top=0.80, bottom=0.17)
    mck.title(fig, "Monthly revenue by Steam chart rank,", "log points relative to the game's usual month", footnote=1)
    mck.legend_row(fig, ["Game-months, binned by rank", "Fitted line"], [mck.CYAN, mck.NAVY], y=0.885)

    ax.plot(xs, ys, color=mck.NAVY, lw=1.4, zorder=3)
    ax.scatter(x, y, s=28, color=mck.CYAN, zorder=4, linewidths=0)
    ax.set_xticks(np.log(RANK_TICKS))
    ax.set_xticklabels(["Rank %d" % r if r == 1 else str(r) for r in RANK_TICKS])
    ax.set_xlim(-0.15, np.log(100) + 0.15)
    lo = np.floor(min(y.min(), ys.min()) * 2) / 2
    hi = np.ceil(max(y.max(), ys.max()) * 2) / 2
    ax.set_ylim(lo, hi)
    mck.style_value_axis(ax, 0.5)
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)

    imp = R["implied"]                               # in-sample ranks only (DECISIONS.md U1.6)
    mck.callout(ax, (np.log(4), (lo + hi) / 2), "%.2f" % b, unit="revenue elasticity of rank",
                sub="rank %d earns %.1f× rank %d" % (round(imp["rank_p10"]), imp["revenue_rank_p10_over_rank_p90"],
                                                     round(imp["rank_p90"])))
    fig.text(0.055, 0.045,
             "1. Revenue proxy = Steam reviews in the month × average price paid, after removing game and month effects; "
             "slope b = %.2f (bootstrap SE %.2f) from revenue proportional to rank^(−b).\n"
             "%s game-months of %s games fully on the weekly US top-100 chart, %s to %s. Sources: Steam weekly top sellers, "
             "Steam review histograms, Mendeley Steam Games Dataset (CC BY 4.0)." % (b, se, n_gm, n_games, months[0], months[1]),
             fontsize=6.5, color=mck.TICK_TEXT, ha="left", va="bottom")
    mck.save(fig, out)
    print("wrote %s.pdf" % out)


if __name__ == "__main__":
    main()
