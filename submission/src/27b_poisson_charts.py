"""Step Q: charts for the Poisson results (27_poisson.py), in the team's chart style.

Reads only the two runs' files, so every number on the charts comes from them:
  <all>/coefs_payoff_ppml.csv, <all>/results.json        pre-registered sample (output/poisson)
  <age>/coefs_payoff_ppml.csv, <age>/results.json        6-month launch rule (Q3, post-hoc; output/poisson_age6)
Writes <age>/fig_payoff_paths.{pdf,svg,png} and <age>/fig_elasticity.{pdf,svg,png}. Refuses to overwrite.

Usage:
  uv run python -I 27b_poisson_charts.py
  uv run python -I 27b_poisson_charts.py --all output/poisson --age output/poisson_age6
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

KS = [-3, -2, -1, 0, 1, 2, 3]


def path(df, outcome, column):
    d = df[(df.outcome == outcome) & (df.column == column)].set_index("k").beta
    return np.array([0.0 if k == -1 else float(d[k]) for k in KS])


def payoff_chart(all_dir, age_dir, out):
    ca = pd.read_csv(os.path.join(all_dir, "coefs_payoff_ppml.csv"))
    cg = pd.read_csv(os.path.join(age_dir, "coefs_payoff_ppml.csv"))
    series = [("Log-OLS, games older than 6 months", path(cg, "q_reviews", "a_logols_balanced"), mck.GRAY),
              ("Poisson, games older than 6 months", path(cg, "q_reviews", "c_ppml_all"), mck.CYAN),
              ("Poisson, all games (pre-registered)", path(ca, "q_reviews", "c_ppml_all"), mck.NAVY)]
    mck.apply()
    fig, ax = plt.subplots(figsize=(7.28, 4.6))
    fig.subplots_adjust(left=0.085, right=0.96, top=0.79, bottom=0.2)
    mck.title(fig, "Reviews around a publisher's discount,", "log points relative to the month before", footnote=1)
    mck.legend_row(fig, [s[0] for s in series], [s[2] for s in series], y=0.885)
    for _, y, col in series:
        ax.plot(KS, y, color=col, lw=1.6, marker="o", ms=4, zorder=3)
    ax.axhline(0, color=mck.TICK_TEXT, lw=0.6, zorder=1)
    ax.axvline(-0.5, color=mck.RULE, lw=0.8, zorder=0)
    ax.set_xticks(KS)
    lab = lambda k: ("%+d" % k).replace("-", "\u2212")
    ax.set_xticklabels(["Month " + lab(k) if k == -3 else ("Discount starts" if k == 0 else lab(k)) for k in KS])
    lo = np.floor(min(min(s[1]) for s in series) * 4) / 4
    hi = np.ceil(max(max(s[1]) for s in series) * 4) / 4
    ax.set_ylim(lo, hi)
    mck.style_value_axis(ax, 0.25)
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)
    fig.text(0.055, 0.03,
             "1. Stacked event study of monthly Steam reviews, publisher-timed discounts against games with no discount in months −3 to +3; "
             "stack-unit and stack × month effects.\nLog-OLS uses games with reviews in all 7 months; Poisson keeps months with zero reviews. "
             "The 6-month rule (drop games released < 6 months before the event) was added after seeing results.\n"
             "Sources: IsThereAnyDeal (isthereanydeal.com), used with permission; Steam review histograms; team analysis.",
             fontsize=6.5, color=mck.TICK_TEXT, ha="left", va="bottom")
    mck.save(fig, out)


def elasticity_chart(all_dir, age_dir, out):
    rows = []
    for label, d in (("All games (pre-registered)", all_dir), ("Games older than 6 months", age_dir)):
        el = pd.DataFrame(json.load(open(os.path.join(d, "results.json")))["elasticity"])
        r = el[(el.spec == "log") & (el.instrument == "D+0")].iloc[0]
        rows.append((label, r))
    mck.apply()
    fig, ax = plt.subplots(figsize=(7.28, 4.0))
    fig.subplots_adjust(left=0.36, right=0.96, top=0.76, bottom=0.22)
    mck.title(fig, "Price elasticity of reviews,", "instrument: the discount month", footnote=1)
    mck.legend_row(fig, ["2SLS on log reviews, months with reviews", "Poisson IV, all months"], [mck.GRAY, mck.CYAN], y=0.87)
    ylabels, y = [], 0
    for label, r in rows:
        for name, est, lo, hi, col in (("2SLS", r.tsls_logq_coef, r.tsls_logq_coef - 1.96 * r.tsls_logq_se,
                                         r.tsls_logq_coef + 1.96 * r.tsls_logq_se, mck.GRAY),
                                        ("Poisson IV", r.piv_all_months_coef, r.piv_all_months_ci_lo, r.piv_all_months_ci_hi, mck.CYAN)):
            ax.plot([lo, hi], [y, y], color=col, lw=2.2, solid_capstyle="butt", zorder=2)
            ax.plot([est], [y], "o", color=col, ms=6, zorder=3)
            ax.text(est, y + 0.28, ("%.2f" % est).replace("-", "\u2212"), ha="center", va="bottom", fontsize=mck.SIZE_BODY)
            ylabels.append("%s: %s" % (label, name))
            y -= 1
        y -= 0.5
    yt = [0, -1, -2.5, -3.5]
    ax.set_yticks(yt)
    ax.set_yticklabels(ylabels)
    ax.axvline(0, color=mck.TICK_TEXT, lw=0.6)
    ax.grid(False)
    ax.grid(axis="x", color=mck.RULE, lw=0.5)
    ax.tick_params(axis="y", which="both", length=0)
    ax.set_ylim(-4.0, 0.7)
    xmin = min(min(r.tsls_logq_coef - 1.96 * r.tsls_logq_se, r.piv_all_months_ci_lo) for _, r in rows)
    ax.set_xlim(np.floor(xmin) - 0.25, 0.5)
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.text(0.055, 0.03,
             "1. Effect of a 1% price change on monthly reviews; lines are 95% intervals (2SLS: clustered by game; Poisson IV: "
             "200-draw game bootstrap). Just identified with\nthe discount-month instrument; the month +1 instrument has no stable "
             "Poisson IV solution (DECISIONS.md Q3). The 6-month rule was added after seeing results.\n"
             "Sources: IsThereAnyDeal (isthereanydeal.com), used with permission; Steam review histograms; team analysis.",
             fontsize=6.5, color=mck.TICK_TEXT, ha="left", va="bottom")
    mck.save(fig, out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", default="output/poisson")
    ap.add_argument("--age", default="output/poisson_age6")
    a = ap.parse_args()
    outs = [os.path.join(a.age, n) for n in ("fig_payoff_paths", "fig_elasticity")]
    if any(os.path.exists(o + ext) for o in outs for ext in (".pdf", ".svg", ".png")):
        sys.exit("refusing to overwrite the charts in %s" % a.age)
    payoff_chart(a.all, a.age, outs[0])
    elasticity_chart(a.all, a.age, outs[1])
    print("wrote %s.pdf and %s.pdf" % tuple(outs))


if __name__ == "__main__":
    main()
