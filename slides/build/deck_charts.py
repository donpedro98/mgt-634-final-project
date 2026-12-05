"""Charts for the 10-slide deck, drawn from results files in the course chart style.

Each chart is drawn at 1/1.5 of its slot on the slide (slides/SLIDE_DESIGN.md,
section 8) and has no title: the slide's panel header carries it.

Run from submission/:
    MCK_SANS="Liberation Sans" uv run --group deck python -I ../slides/build/deck_charts.py \
        --results results --out ../slides/build/charts
"""
import argparse
import csv
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "submission" / "style"))
sys.path.insert(0, str(HERE))

import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.patheffects as pe  # noqa: E402
from matplotlib.ticker import FixedLocator, NullLocator  # noqa: E402
import mck_style as mck  # noqa: E402
import deck_data as dd  # noqa: E402

MINUS = "−"


def fmt_signed(x, d=0):
    s = f"{abs(x):.{d}f}"
    return (MINUS + s) if x < 0 else s


def read(path, **where):
    with open(path, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f)
                if all(r.get(k) == str(v) for k, v in where.items())]


def fig_for(slot_w, slot_h):
    return plt.figure(figsize=(slot_w / 1.5, slot_h / 1.5))


def minus_ticks(ax, axis="y", d=0, suffix=""):
    getter = ax.get_yticks if axis == "y" else ax.get_xticks
    ticks = getter()
    labels = [fmt_signed(t, d) + suffix for t in ticks]
    if axis == "y":
        ax.yaxis.set_major_locator(FixedLocator(ticks))
        ax.set_yticklabels(labels)
    else:
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.set_xticklabels(labels)


# ---------------------------------------------------------------------------
def chart_rank_revenue(res, out, n):
    """Slide 2: revenue falls with rank (U1 calibration, 2019-20)."""
    rows = read(res / "rank_units/binned.csv")
    x = [float(r["rank_geo_mean"]) for r in rows]
    lx = [float(r["mean_ln_rank"]) for r in rows]
    y = [float(r["y_rev_resid"]) for r in rows]
    w = [float(r["n"]) for r in rows]
    fig = fig_for(5.9, 4.46)
    ax = fig.add_axes([0.10, 0.11, 0.86, 0.74])
    mx = sum(a * b for a, b in zip(lx, w)) / sum(w)
    my = sum(a * b for a, b in zip(y, w)) / sum(w)
    b = n["b_main"]
    xs = [min(lx) - 0.1, max(lx) + 0.1]
    ax.plot([math.exp(v) for v in xs], [my - b * (v - mx) for v in xs],
            color=mck.CYAN, lw=1.6, zorder=2)
    ax.scatter(x, y, s=22, color=mck.NAVY, zorder=3, linewidths=0)
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator([10, 20, 30, 50, 100]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticklabels(["Rank 10", "20", "30", "50", "100"])
    ax.set_xlim(9, 110)
    ax.set_ylim(-0.6, 0.6)
    mck.style_value_axis(ax, major=0.2)
    minus_ticks(ax, "y", 1)
    ax.axhline(0, color=mck.TICK_TEXT, lw=0.6, zorder=1)
    # centred in the empty band between the 0.4 and 0.6 gridlines, clear of the points and the line
    ax.text(105, 0.5, f"Line: linear fit, slope {MINUS}{b:.2f} (SE {n['b_main_se']:.2f})\n"
            f"Headline b (grid estimator): {n['b']:.2f} (SE {n['b_se']:.2f})",
            fontsize=mck.SIZE_BODY, ha="right", va="center")
    mck.legend_row(fig, ["Bin mean (about 40 game-months each)", "Fitted line"],
                   [mck.NAVY, mck.CYAN], x=0.10, y=0.93)
    mck.save(fig, out / "s2_rank_revenue")
    plt.close(fig)


def chart_units(res, out, n):
    """Slide 3: estimated units and price paid around a publisher discount."""
    f = res / "rank_units_u2/coefs_units.csv"
    series = [("lu_0.95", f"Estimated units, b = 0.95", mck.NAVY),
              ("lu_0.39", f"Estimated units, b = 0.39", mck.CYAN),
              ("lnp", "Price paid", mck.GRAY)]
    fig = fig_for(7.3, 4.46)
    ax = fig.add_axes([0.085, 0.10, 0.80, 0.75])
    for outc, lab, col in series:
        rows = read(f, outcome=outc, spec="pooled_rank101_floor", design="publisher")
        pts = sorted((int(r["k"]), float(r["beta"]), float(r["se"])) for r in rows)
        if -1 not in [p[0] for p in pts]:
            pts.append((-1, 0.0, 0.0))
            pts.sort()
        ks = [p[0] for p in pts]
        ys = [100 * (math.exp(p[1]) - 1) for p in pts]
        lo = [100 * (math.exp(p[1] - 1.96 * p[2]) - 1) for p in pts]
        hi = [100 * (math.exp(p[1] + 1.96 * p[2]) - 1) for p in pts]
        ax.vlines(ks, lo, hi, color=col, lw=0.9, zorder=2)
        ax.plot(ks, ys, color=col, lw=1.6, marker="o", ms=3.2, zorder=3)
    ax.axhline(0, color=mck.TICK_TEXT, lw=0.6, zorder=1)
    ax.axvline(-0.5, color=mck.ANNOT, lw=0.6, ls=(0, (2, 2)), zorder=1)
    # left of the dotted line, between the 75% and 100% gridlines, clear of the week 0 error bars
    ax.text(-0.6, 87.5, "Discount starts", fontsize=mck.SIZE_BODY, ha="right", va="center")
    ax.set_xlim(-4.4, 6.4)
    ax.set_ylim(-50, 110)
    ax.set_xticks(range(-4, 7))
    ax.set_xticklabels([("Week " if k == -4 else "") + fmt_signed(k) for k in range(-4, 7)])
    mck.style_value_axis(ax, major=25)
    minus_ticks(ax, "y", 0, "%")
    mck.legend_row(fig, ["Estimated units, b = 0.39", "Estimated units, b = 0.95",
                         "Average posted price"],
                   [mck.CYAN, mck.NAVY, mck.GRAY], x=0.085, y=0.93)
    mck.save(fig, out / "s3_units_event_study")
    plt.close(fig)


def interval_rows(ax, rows, xlim, label_x):
    """rows: list of (label, [(est, lo, hi, color, marker)]). Top row first."""
    nrow = len(rows)
    for i, (lab, pts) in enumerate(rows):
        yv = nrow - 1 - i
        ax.text(label_x, yv, lab, fontsize=mck.SIZE_BODY, ha="left", va="center",
                transform=ax.get_yaxis_transform())
        for j, (est, lo, hi, col, mk) in enumerate(pts):
            off = 0.0 if len(pts) == 1 else (0.14 if j == 0 else -0.14)
            if lo is not None:
                ax.hlines(yv + off, lo, hi, color=col, lw=1.1, zorder=2)
            ax.plot([est], [yv + off], marker=mk, color=col, ms=5, zorder=3,
                    linestyle="none")
        if i < nrow - 1:
            ax.plot([label_x, 1.0], [yv - 0.5, yv - 0.5], color=mck.RULE, lw=0.5,
                    zorder=0, clip_on=False, transform=ax.get_yaxis_transform())
    ax.set_ylim(-0.6, nrow - 0.4)
    ax.set_yticks([])
    ax.set_xlim(*xlim)
    for s in ("left", "right", "top"):
        ax.spines[s].set_visible(False)


def chart_payoff(res, out, n):
    """Slide 4: net payoff over four months, by estimator and baseline."""
    def pt(tag, base, o, col, mk):
        k = f"np_{tag}_{base}_{o}"
        return (n[k], n[k + "_lo"], n[k + "_hi"], col, mk)
    rows = []
    for tag, name in (("ols", "Log OLS"), ("all", "Poisson, all games"),
                      ("age6", "Poisson, games 6+ months old")):
        for base, bname in (("m1", "vs month −1"), ("pd", "vs months −3, −2")):
            rows.append((f"{name}, {bname}",
                         [pt(tag, base, "R_upper", mck.NAVY, "o"),
                          pt(tag, base, "R_lower", mck.BLUE, "s")]))
    fig = fig_for(8.45, 4.46)
    ax = fig.add_axes([0.47, 0.10, 0.50, 0.76])
    interval_rows(ax, rows, (-3.2, 2.2), -0.92)
    ax.axvline(0, color=mck.TICK_TEXT, lw=0.8, zorder=1)
    ax.set_xticks([-3, -2, -1, 0, 1, 2])
    minus_ticks(ax, "x", 0)
    ax.tick_params(axis="x", colors=mck.TICK_TEXT, labelsize=mck.SIZE_BODY)
    ax.text(0.15, nrow_top(rows), "Revenue rises →", fontsize=mck.SIZE_BODY, ha="left",
            va="bottom")
    ax.text(-0.15, nrow_top(rows), "← Revenue falls", fontsize=mck.SIZE_BODY,
            ha="right", va="bottom")
    mck.legend_row(fig, ["Average daily posted price",
                         "List price after the month’s largest discount"],
                   [mck.NAVY, mck.BLUE], x=0.035, y=0.95)
    mck.save(fig, out / "s4_payoff")
    plt.close(fig)


def nrow_top(rows):
    return len(rows) - 0.55


def chart_elasticity(res, out, n):
    """Slide 5: every elasticity estimate on one axis."""
    def ci(e, se):
        return (e, e - 1.96 * se, e + 1.96 * se)
    C, N_ = mck.CYAN, mck.NAVY
    rows = [
        ("Reviews, 2SLS, two instruments (headline)", [(*ci(n["eps"], n["eps_se"]), C, "o")]),
        ("Reviews, 2SLS, discount month only", [(*ci(n["tsls_d0_all"], n["tsls_d0_all_se"]), N_, "o")]),
        ("Reviews, same, games 6+ months old", [(*ci(n["tsls_d0_age6"], n["tsls_d0_age6_se"]), N_, "o")]),
        ("Reviews, Poisson IV, games 6+ months old", [(n["piv_age6"], n["piv_age6_lo"], n["piv_age6_hi"], N_, "o")]),
        ("Reviews, Poisson IV, all games", [(n["piv_all"], n["piv_all_lo"], n["piv_all_hi"], mck.GRAY, "o")]),
        ("Estimated units, pooled weekly sample", [(n["ue_fl_0.39"], n["ue_fl_0.95"], n["ue_fl_0.39"], N_, "D")]),
        ("Estimated units, games charted all 11 weeks", [(n["ue_ch_0.39"], n["ue_ch_0.95"], n["ue_ch_0.39"], N_, "D")]),
    ]
    fig = fig_for(7.5, 4.46)
    ax = fig.add_axes([0.50, 0.10, 0.47, 0.76])
    interval_rows(ax, rows, (-4.4, 0.4), -1.08)
    # mark both ends of the b range for the units rows
    for i, key in ((5, "fl"), (6, "ch")):
        yv = len(rows) - 1 - i
        ax.plot([n[f"ue_{key}_0.95"]], [yv], marker="D", color=N_, ms=5, zorder=3,
                markerfacecolor="white")
    ax.axvline(-1, color=mck.ANNOT, lw=0.8, ls=(0, (2, 2)), zorder=1)
    ax.axvline(0, color=mck.TICK_TEXT, lw=0.6, zorder=1)
    # left of the dotted line, so neither the dotted line nor the zero line runs through the label
    ax.text(-1.07, len(rows) - 0.55, "Unit elastic", fontsize=mck.SIZE_BODY,
            ha="right", va="bottom")
    ax.set_xticks([-4, -3, -2, -1, 0])
    minus_ticks(ax, "x", 0)
    ax.tick_params(axis="x", colors=mck.TICK_TEXT, labelsize=mck.SIZE_BODY)
    mck.legend_row(fig, ["Headline", "Other estimate", "Unstable (new launches)"],
                   [C, N_, mck.GRAY], x=0.035, y=0.95)
    fig.text(0.035, 0.895, "Reviews show 95% intervals. Units span b = 0.39 (filled) to 0.95 (open).",
             fontsize=mck.SIZE_BODY, color=mck.TICK_TEXT)
    mck.save(fig, out / "s5_elasticity")
    plt.close(fig)


def chart_depth(res, out, n):
    """Slide 6: revenue against discount depth in the two analysis 3 models."""
    fig = fig_for(8.45, 4.46)
    ax = fig.add_axes([0.075, 0.10, 0.80, 0.74])
    rows = read(res / "dynamic_discount/path_depth.csv", tier="pooled")
    d1 = [int(r["depth"]) for r in rows]
    y1 = [100 * (float(r["R_dynamic"]) - 1) for r in rows]
    series = [(d1, y1, mck.NAVY, "dyn")]
    for el, col in (("shipped_2sls", mck.BLUE), ("poisson_age6", mck.DEEP_BLUE)):
        rr = read(res / "discount_opt/depth_paths.csv", elasticity=el, form="logit",
                  fatigue="off", length="7")
        series.append(([int(r["depth"]) for r in rr], [float(r["gain_pct"]) for r in rr],
                       col, el))
    e1, e2 = dd.num(n["eps"], 2), dd.num(n["piv_age6"], 2)
    labels = {
        "dyn": (f"A, {n['dyn_L']:.0f} days on and {n['dyn_G']:.0f} off, with fatigue "
                f"(elasticity {dd.num(n['dyn_list_eps'], 2)} at list price)"),
        "shipped_2sls": f"B, 7 days on and {n['dp_gap']:.0f} off (elasticity {e1})",
        "poisson_age6": f"B, same timing (elasticity {e2}, Poisson IV)",
    }
    for xs, ys, col, key in series:
        ls = (0, (4, 2)) if key == "poisson_age6" else "-"
        ax.plot(xs, ys, color=col, lw=1.6, ls=ls, zorder=3)
        i = max(range(len(ys)), key=lambda j: ys[j])
        ax.plot([xs[i]], [ys[i]], marker="o", color=col, ms=5, zorder=4)
        ax.text(xs[i], ys[i] + 1.4, f"{xs[i]}%", ha="center", va="bottom",
                fontsize=mck.SIZE_BODY, fontweight="bold",
                path_effects=[pe.withStroke(linewidth=2.2, foreground="white")])
    ax.axvline(n["dyn_obs_depth"], color=mck.ANNOT, lw=0.8, ls=(0, (2, 2)), zorder=1)
    ax.text(n["dyn_obs_depth"] + 1, 36, "Typical depth since\nMarch 2022: "
            f"{n['dyn_obs_depth']:.0f}%", fontsize=mck.SIZE_BODY, ha="left", va="top")
    ax.axhline(0, color=mck.TICK_TEXT, lw=0.6, zorder=1)
    ax.set_xlim(10, 90)
    ax.set_ylim(-10, 40)
    ax.set_xticks(range(10, 91, 10))
    ax.set_xticklabels([f"{v}%" if v == 10 else f"{v}" for v in range(10, 91, 10)])
    mck.style_value_axis(ax, major=10)
    minus_ticks(ax, "y", 0, "%")
    mck.legend_row(fig, [labels["dyn"]], [mck.NAVY], x=0.075, y=0.955)
    mck.legend_row(fig, [labels["shipped_2sls"], labels["poisson_age6"]],
                   [mck.BLUE, mck.DEEP_BLUE], x=0.075, y=0.905)
    mck.save(fig, out / "s6_depth")
    plt.close(fig)


def chart_cooldown(res, out, n):
    """Slide 8: which gap custom discounts use, by month."""
    rows = read(res / "itad/cooldown/gap_shares_by_month.csv")
    import datetime as dt
    xs = [dt.date(int(r["month"][:4]), int(r["month"][5:7]), 15) for r in rows]
    fig = fig_for(6.6, 4.46)
    ax = fig.add_axes([0.09, 0.10, 0.88, 0.74])
    for col_name, col, lab in (("share_at_41_43", mck.NAVY, "41–43 days"),
                               ("share_at_27_29", mck.CYAN, "27–29 days"),
                               ("share_at_30", mck.BLUE, "30 days")):
        ys = [100 * float(r[col_name]) for r in rows]
        ax.plot(xs, ys, color=col, lw=1.3, zorder=3)
    ch = dt.date(2022, 3, 28)
    ax.axvline(ch, color=mck.ANNOT, lw=0.8, ls=(0, (2, 2)), zorder=1)
    ax.text(dt.date(2022, 4, 20), 58, f"28 Mar 2022:\nlimit cut from\n"
            f"{n['cd_mode_2021']:.0f} to {n['cd_mode_2022']:.0f} days",
            fontsize=mck.SIZE_BODY, ha="left", va="top")
    ax.set_ylim(0, 60)
    mck.style_value_axis(ax, major=20)
    ax.set_yticks([0, 20, 40, 60])
    ax.set_yticklabels(["0%", "20", "40", "60"])
    ax.set_xlim(dt.date(2019, 1, 1), dt.date(2026, 12, 1))
    ax.set_xticks([dt.date(y, 1, 1) for y in range(2019, 2027)])
    ax.set_xticklabels([str(y) for y in range(2019, 2027)])
    mck.legend_row(fig, ["41–43 days (old 42-day limit)", "27–29 days (new 28-day limit)",
                         "30 days"], [mck.NAVY, mck.CYAN, mck.BLUE], x=0.09, y=0.93)
    mck.save(fig, out / "s8_cooldown_gaps")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res, out = Path(a.results), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mck.apply()
    n, _ = dd.load(res)
    chart_rank_revenue(res, out, n)
    chart_units(res, out, n)
    chart_payoff(res, out, n)
    chart_elasticity(res, out, n)
    chart_depth(res, out, n)
    chart_cooldown(res, out, n)
    print("charts written to", out)


if __name__ == "__main__":
    main()
