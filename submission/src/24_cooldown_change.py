"""Step X7 (ITAD_EXPANSION_RUNBOOK.md): Valve's 28 Mar 2022 cool-down change (6 weeks -> 28 days) as a natural
experiment, on the ITAD panels (price source: IsThereAnyDeal, isthereanydeal.com).

1. First stage: discount-free gaps between consecutive publisher-timed (custom) spells.
   - histogram of gaps by half-year (gap_hist_by_halfyear.csv, figure);
   - share of gaps at 42 (+-1), 28 and 30 days by month of the next start (gap_shares_by_month.csv);
   - date of the 28 -> 30 change: first month from which gaps at exactly 30 days outnumber gaps at exactly 28 for
     3 consecutive months (both counts reported; the day convention can shift a gap by one day).
2. Groups (behaviour in the 12 months before 28 Mar 2022):
   constrained   = restarted a custom discount after a 41-43-day gap at least twice;
   unconstrained = had at least two custom spells in those 12 months but no gap of 41-43 days.
3. Difference-in-differences, game x month, 2021-03..2022-02 (pre) vs 2022-04..2023-03 (post), March 2022 skipped.
   Outcomes: discount days, discount starts (all and custom), mean depth of spells starting in the month,
   top-100 weeks (top-seller universe), ln(1+reviews), ln(1+R_upper). Game FE + month FE, SEs clustered by game
   (linearmodels PanelOLS). Event-study version by month relative to 2022-03 (reference 2022-02).
4. Per-discount lift before vs after: for clean custom spells of the two groups, the log change in reviews from
   the 3 months before to the start month, and the top-100 change from week -1 to weeks 0-1; regressed on
   constrained x post with game FE, plus the number of the game's spells in the previous 180 days (link to I8).

Threats to report: Steam Deck launch (25 Feb 2022) and the 2022 discount-rule changes (same announcement);
post-COVID demand decline (month FE absorb common shocks); the groups are selected on behaviour (pre-trends shown).

Example:
  sbatch --job-name=itad_cd --mem=32G --time=01:00:00 run_py.sbatch 24_cooldown_change.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import importlib.util
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OLIVE, RUST, GRAY, INK = "#636e4f", "#993f2a", "#999999", "#333333"
CHANGE = pd.Timestamp("2022-03-28")
PRE = ("2021-03", "2022-02")
POST = ("2022-04", "2023-03")
T0 = time.time()

_spec = importlib.util.spec_from_file_location("es23", os.path.join(os.path.dirname(os.path.abspath(__file__)), "23_itad_event_studies.py"))
es23 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(es23)


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


def gaps(sp):
    c = sp[sp.custom].sort_values(["appid", "start"]).copy()
    c["prev_end"] = c.groupby("appid").end.shift()
    c = c[c.prev_end.notna()].copy()
    c["gap"] = (c.start - c.prev_end).dt.days - 1
    c["month"] = c.start.dt.to_period("M").astype(str)
    c["half"] = c.start.dt.year.astype(str) + np.where(c.start.dt.month <= 6, "H1", "H2")
    return c


def first_stage(g, out):
    g = g[(g.gap >= 0) & (g.gap <= 120)]
    hist = g.groupby(["half", "gap"]).size().unstack("half", fill_value=0)
    hist.to_csv(os.path.join(out, "gap_hist_by_halfyear.csv"))
    m = g.groupby("month").agg(n=("gap", "size"),
                               at_41_43=("gap", lambda x: x.between(41, 43).sum()),
                               at_27_29=("gap", lambda x: x.between(27, 29).sum()),
                               at_28=("gap", lambda x: (x == 28).sum()), at_29=("gap", lambda x: (x == 29).sum()),
                               at_30=("gap", lambda x: (x == 30).sum()), at_31=("gap", lambda x: (x == 31).sum()),
                               at_27=("gap", lambda x: (x == 27).sum()), lt_28=("gap", lambda x: (x < 27).sum()))
    for c in ("at_41_43", "at_27_29", "at_28", "at_30"):
        m["share_" + c] = m[c] / m.n
    m.to_csv(os.path.join(out, "gap_shares_by_month.csv"))
    post = m[m.index >= "2022-04"]
    later = (post.at_30 > post.at_28).astype(int)
    run = later.groupby((later != later.shift()).cumsum()).transform("size") * later
    start = run[run >= 3].index.min() if (run >= 3).any() else None
    # modes by half-year (the binding limit shows up as the most common gap in 20..50)
    modes = {h: int(hist[h].loc[20:50].idxmax()) for h in hist.columns}
    fig_gaps(hist, os.path.join(out, "figures", "fig_cooldown_gaps.png"))
    return {"gap_mode_20_50_by_halfyear": modes, "first_month_30_beats_28_for_3_months": start,
            "custom_gaps_total": int(len(g))}


def fig_gaps(hist, path):
    halves = list(hist.columns)
    pick = [h for h in ("2021H1", "2021H2", "2022H2", "2023H2", "2025H2") if h in halves]
    fig, axes = plt.subplots(len(pick), 1, figsize=(6.8, 1.35 * len(pick) + 0.6), sharex=True)
    axes = np.atleast_1d(axes)
    for ax, h in zip(axes, pick):
        x = hist[h].loc[0:70]
        ax.bar(x.index, x.values, width=0.8, color=OLIVE if h < "2022" else RUST)
        for d in (28, 30, 42):
            ax.axvline(d, color=GRAY, lw=0.8, ls=":")
        ax.set_ylabel(h, rotation=0, ha="right", va="center", color=INK)
        ax.tick_params(axis="y", labelsize=7)
    axes[0].set_title("Discount-free days between publisher discounts (dotted: 28, 30, 42 days)", fontsize=9, loc="left", color=INK)
    axes[-1].set_xlabel("Gap in days")
    fig.text(0.01, 0.005, "Price source: IsThereAnyDeal", fontsize=7, color=GRAY)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def groups(g):
    w = g[(g.start >= CHANGE - pd.DateOffset(months=12)) & (g.start < CHANGE)]
    at = w.groupby("appid").gap.apply(lambda x: x.between(41, 43).sum())
    n = w.groupby("appid").size()
    con = set(at.index[at >= 2])
    unc = set(at.index[(at == 0) & (n >= 1)])     # n gaps >= 1 means >= 2 custom spells
    return con, unc


def did(panel, ycols, con, unc, out, label):
    d = panel[panel.appid.isin(con | unc)].copy()
    d = d[((d.month >= PRE[0]) & (d.month <= PRE[1])) | ((d.month >= POST[0]) & (d.month <= POST[1]))]
    d["treat"] = d.appid.isin(con).astype(float)
    d["post"] = (d.month >= POST[0]).astype(float)
    d["tp"] = d.treat * d.post
    d["mdate"] = pd.PeriodIndex(d.month, freq="M").start_time
    rows, paths = [], []
    rel = ((pd.PeriodIndex(d.month, freq="M") - pd.Period("2022-03", "M")).map(lambda o: o.n)).astype(int)
    d["rel"] = np.asarray(rel)
    for y in ycols:
        s = d[["appid", "mdate", y, "tp", "treat", "rel"]].dropna()
        if s.appid.nunique() < 20:
            continue
        p = s.set_index(["appid", "mdate"])
        r = PanelOLS(p[y], p[["tp"]], entity_effects=True, time_effects=True).fit(cov_type="clustered", cluster_entity=True)
        pre_mean = float(s[(s.treat == 1) & (s.rel < 0)][y].mean())
        rows.append({"sample": label, "outcome": y, "did": float(r.params["tp"]), "se": float(r.std_errors["tp"]),
                     "p": float(r.pvalues["tp"]), "n_obs": int(r.nobs), "n_constrained": int(s[s.treat == 1].appid.nunique()),
                     "n_unconstrained": int(s[s.treat == 0].appid.nunique()), "constrained_pre_mean": pre_mean})
        # event study by month, reference rel = -1 (2022-02)
        rels = sorted(s.rel.unique())
        cols = []
        for k in rels:
            if k == -1:
                continue
            c = "R%+d" % k
            s[c] = ((s.rel == k) & (s.treat == 1)).astype(float)
            cols.append(c)
        p = s.set_index(["appid", "mdate"])
        e = PanelOLS(p[y], p[cols], entity_effects=True, time_effects=True).fit(cov_type="clustered", cluster_entity=True)
        pre_cols = [c for c in cols if int(c[1:]) < -1]
        try:
            R = np.zeros((len(pre_cols), len(cols)))
            for i, c in enumerate(pre_cols):
                R[i, cols.index(c)] = 1
            wt = e.wald_test(restriction=R, value=np.zeros(len(pre_cols)))
            rows[-1].update({"pretrend_wald_p": float(wt.pval), "pretrend_months": len(pre_cols)})
        except Exception as ex:   # report, do not fail
            rows[-1].update({"pretrend_wald_p": None, "pretrend_note": str(ex)[:120]})
        paths.append(pd.DataFrame({"sample": label, "outcome": y, "rel": [int(c[1:]) for c in cols],
                                   "beta": e.params[cols].values, "se": e.std_errors[cols].values}))
    return pd.DataFrame(rows), (pd.concat(paths, ignore_index=True) if paths else pd.DataFrame())


def fig_did(paths, path):
    ys = [("discount_days", "Discount days per month"), ("starts_custom", "Publisher discount starts"),
          ("ln1p_q", "ln(1 + reviews)"), ("ln1p_R_upper", "ln(1 + revenue proxy)")]
    ys = [y for y in ys if y[0] in set(paths.outcome)]
    fig, axes = plt.subplots(len(ys), 1, figsize=(6.8, 1.7 * len(ys) + 0.5), sharex=True)
    axes = np.atleast_1d(axes)
    for ax, (y, lab) in zip(axes, ys):
        t = paths[(paths["sample"] == "all") & (paths.outcome == y)]
        t = pd.concat([t, pd.DataFrame({"rel": [-1], "beta": [0.0], "se": [0.0]})]).sort_values("rel")
        ax.axhline(0, color=GRAY, lw=0.8)
        ax.axvline(0, color=GRAY, lw=0.8, ls=":")
        ax.vlines(t.rel, t.beta - 1.96 * t.se, t.beta + 1.96 * t.se, color=OLIVE, lw=1.5)
        ax.scatter(t.rel, t.beta, s=16, color=OLIVE, zorder=3)
        ax.set_title(lab + ": constrained minus unconstrained", fontsize=8, loc="left", color=INK)
    axes[-1].set_xlabel("Months relative to March 2022 (cool-down 42 -> 28 days; Mar 2022 skipped)")
    fig.text(0.01, 0.005, "Price source: IsThereAnyDeal", fontsize=7, color=GRAY)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--out", default="output/itad/cooldown")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "summary.json")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    P = os.path.join(a.itad, "panels")
    men = set(pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid"]).appid.astype(int))
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    S = {"price_source": "IsThereAnyDeal (isthereanydeal.com)", "change_date": str(CHANGE.date()),
         "platform_windows": "all 34 (CHECKPOINT F)"}

    g = gaps(sp)
    S["first_stage"] = first_stage(g, a.out)
    log("first stage: %s" % S["first_stage"])
    con, unc = groups(g)
    S["groups"] = {"constrained": len(con), "unconstrained": len(unc),
                   "constrained_mendeley": len(con & men), "unconstrained_mendeley": len(unc & men)}
    log("groups: %s" % S["groups"])
    pd.DataFrame({"appid": sorted(con | unc), "constrained": [x in con for x in sorted(con | unc)]}).to_csv(
        os.path.join(a.out, "groups.csv"), index=False)

    # game x month outcomes
    gm = pd.read_parquet(os.path.join(P, "game_month_itad.parquet"),
                         columns=["appid", "month", "price_avg", "share_days_disc", "n_price_days"])
    gm = gm[gm.appid.isin(con | unc)]
    raw = os.path.expanduser(a.data)
    rv = es23.load_reviews([os.path.join(raw, "steam", "review_histograms"),
                            os.path.join(raw, "steam", "review_histograms_2026-11-20")], sorted(gm.appid.unique()))
    have = set(rv.appid)
    gm = gm.merge(rv.rename(columns={"q": "q_reviews"}), on=["appid", "month"], how="left")
    gm.loc[gm.appid.isin(have), "q_reviews"] = gm.loc[gm.appid.isin(have), "q_reviews"].fillna(0)
    gm["discount_days"] = gm.share_days_disc * gm.n_price_days
    sp2 = sp[sp.appid.isin(con | unc)].assign(month=lambda x: x.start.dt.to_period("M").astype(str))
    st = sp2.groupby(["appid", "month"]).agg(starts_all=("spell_id", "size"), starts_custom=("custom", "sum"),
                                             mean_depth_new=("depth", "mean")).reset_index()
    gm = gm.merge(st, on=["appid", "month"], how="left")
    gm[["starts_all", "starts_custom"]] = gm[["starts_all", "starts_custom"]].fillna(0)
    gm["ln1p_q"] = np.log1p(gm.q_reviews)
    gm["ln1p_R_upper"] = np.log1p(gm.price_avg * gm.q_reviews)
    gw = pd.read_parquet(os.path.join(P, "game_week_itad.parquet"), columns=["appid", "week_start", "top100"])
    gw = gw[gw.appid.isin(con | unc)]
    gw["month"] = gw.week_start.dt.to_period("M").astype(str)
    gm = gm.merge(gw.groupby(["appid", "month"]).top100.sum().rename("top100_weeks").reset_index(), on=["appid", "month"], how="left")
    ycols = ["discount_days", "starts_all", "starts_custom", "mean_depth_new", "top100_weeks", "ln1p_q", "ln1p_R_upper"]
    res, paths = [], []
    for label, ids in (("all", con | unc), ("mendeley_only", (con | unc) & men)):
        r, pth = did(gm[gm.appid.isin(ids)], ycols, con & ids, unc & ids, a.out, label)
        res.append(r)
        paths.append(pth)
        log("DiD %s:\n%s" % (label, r.round(4).to_string()))
    res = pd.concat(res, ignore_index=True)
    paths = pd.concat(paths, ignore_index=True)
    res.to_csv(os.path.join(a.out, "did_summary.csv"), index=False)
    paths.to_csv(os.path.join(a.out, "did_event_study.csv"), index=False)
    fig_did(paths, os.path.join(a.out, "figures", "fig_cooldown_did.png"))

    # per-discount lift before vs after
    ev = sp[sp.custom & sp.clean & ~sp.left_censored & sp.appid.isin(con | unc)].copy()
    ev = ev[((ev.start >= CHANGE - pd.DateOffset(months=12)) & (ev.start < CHANGE - pd.DateOffset(days=3))) |
            ((ev.start >= CHANGE + pd.DateOffset(days=4)) & (ev.start < CHANGE + pd.DateOffset(months=12)))]
    starts = {x: np.sort(v.values.astype("datetime64[D]")) for x, v in sp[sp.appid.isin(con | unc)].groupby("appid").start}
    ev["n_spells_prev180"] = [int(np.searchsorted(starts[x], np.datetime64(s.date()), "left")
                                  - np.searchsorted(starts[x], np.datetime64((s - pd.Timedelta(days=180)).date()), "left"))
                              for x, s in zip(ev.appid, ev.start)]
    ev["month"] = ev.start.dt.to_period("M")
    q = gm.set_index(["appid", "month"]).q_reviews
    def qv(x, m):
        return q.get((x, str(m)), np.nan)
    ev["lift_reviews"] = [np.log1p(qv(x, m)) - np.log1p(np.nanmean([qv(x, m - j) for j in (1, 2, 3)]))
                          for x, m in zip(ev.appid, ev.month)]
    ev["post"] = (ev.start >= CHANGE).astype(float)
    ev["treat"] = ev.appid.isin(con).astype(float)
    ev["tp"] = ev.post * ev.treat
    e = ev.dropna(subset=["lift_reviews"]).copy()
    e["t"] = e.start
    p = e.set_index(["appid", "t"])
    lift = {}
    for spec, X in (("did", ["tp", "post"]), ("did_plus_prev180", ["tp", "post", "n_spells_prev180"])):
        r = PanelOLS(p.lift_reviews, p[X], entity_effects=True).fit(cov_type="clustered", cluster_entity=True)
        lift[spec] = {c: {"coef": float(r.params[c]), "se": float(r.std_errors[c])} for c in X}
        lift[spec]["n_events"] = int(r.nobs)
    lift["mean_lift_by_group_period"] = e.groupby(["treat", "post"]).lift_reviews.agg(["mean", "size"]).reset_index().to_dict("records")
    S["per_discount_lift_reviews"] = lift
    ev.drop(columns=["month"]).to_csv(os.path.join(a.out, "lift_events.csv"), index=False)
    S["did"] = res.to_dict(orient="records")
    S["threats"] = ["Steam Deck launch 25 Feb 2022 and the discount-rule changes announced with the cool-down change",
                    "post-COVID demand decline (common shocks absorbed by month FE)",
                    "constrained group selected on pre-period behaviour: see the pre-period coefficients"]
    json.dump(S, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=str)
    log("lift: %s" % json.dumps(lift, default=str)[:800])
    log("done")


if __name__ == "__main__":
    main()
