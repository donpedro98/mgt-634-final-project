"""Phase 3: stacked event study of the player response to discounts (runbook section 4).

Design 1 (platform): one stack per platform sale window. Treated = games discounted on the sale's first day;
  controls = games not discounted on any day from -14 to +21 (all those days price-observed).
Design 2 (publisher): one stack per clean publisher-timed discount (custom spell, no discount in the 14 days before),
  whose -14..+21 window does not touch a platform sale. Controls = the 5 games closest in pre-period log players
  among games not discounted on any day of the same calendar window (matching with replacement).
Model, on the stacked data: y = sum_k b_k 1[event day = k] x treated + game x stack FE + day x stack FE, k = -1 omitted,
  y = log(players_mean + 1), SEs clustered by game. Panels are balanced within stack, so the two-way FE are removed
  exactly by two-way demeaning within stack.

Usage: uv run python -I 03_event_study.py --panels output/panels_v2 --out output/event_study
Refuses to overwrite existing outputs; pass a new --out for a rerun.

v2 (Iteration 2, IMPROVEMENTS_RUNBOOK.md rule 7): a copy of 03_event_study.py with extra options. With no new flags it
reproduces the Iteration 1 outputs (checked in output/_repro_check/03/).
  --exclude-news PATH --news-days N   (I3) drop publisher events with an is_update post (news_items.parquet) within
                                      +-N days of the start. All stacks are still built first (same matching and random
                                      tie-breaks), so the result is exactly the baseline minus the flagged events.
                                      Also writes news_overlap.json: share of events vs matched controls with an update.
  --news-flag COL                     (I3) which news_items column marks an update (default is_update; e.g. is_dev_update)
  --ref-window -7,-2                  (I7) report effects relative to the mean of event days -7..-2 instead of day -1
                                      (the regression still omits day -1; coefficients are re-normalised, with the
                                      covariance). Pre-trend test: days -14..-2 all equal (12 restrictions), so the
                                      day -1 dip is not tested. Default "-1": Iteration 1.
  --match-on level,slope              (I7) publisher controls: the 5 nearest on the pre-period mean AND the slope of
                                      log players over days -14..-1 (each standardised by its spread in the pool).
                                      Default "level": Iteration 1.
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

K = np.arange(-14, 22)          # event days
KREG = K[K != -1]               # k = -1 omitted
PRE = (-14, -2)                 # pre-trend test: b_-14 .. b_-2 jointly 0
WEEK1 = (0, 6)
LATE = (15, 21)
N_MATCH = 5
SEED = 634
MATCH = "level"                 # I7: "level" (Iteration 1) or "level,slope"
DEPTH_BINS = [0, 24, 49, 74, 100]
DEPTH_LABELS = ["1-24%", "25-49%", "50-74%", "75%+"]
PILOT = dict(platform_week1_pct=36.0, publisher_week1_pct=61.0)   # pilot: raw means vs the pre-week, no controls

# chart style (runbook section 1)
OLIVE, RUST, SAGE, SALMON, GRAY, PALE = "#636e4f", "#993f2a", "#a3ae8d", "#d1725c", "#999999", "#fbebb7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#cccccc", "axes.grid": True,
                     "grid.color": "#eeeeee", "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.spines.top": False,
                     "axes.spines.right": False, "xtick.color": "#666666", "ytick.color": "#666666",
                     "axes.labelcolor": "#666666", "figure.facecolor": "white", "axes.facecolor": "white",
                     "savefig.dpi": 200, "savefig.bbox": "tight"})

T0 = time.time()
S = {}


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


# ---------------------------------------------------------------- data
def load(panels):
    gd = pd.read_parquet(os.path.join(panels, "game_day.parquet"), columns=["appid", "date", "on_discount", "discount", "price_observed"])
    pl = pd.read_parquet(os.path.join(panels, "players_daily.parquet"), columns=["appid", "date", "players_mean"])
    sp = pd.read_parquet(os.path.join(panels, "spells.parquet"))
    gs = pd.read_parquet(os.path.join(panels, "games.parquet"))
    wins = pd.read_csv(os.path.join(panels, "sale_windows.csv"), parse_dates=["start", "end"])
    ids = np.array(sorted(gd.appid.unique()))
    pdays = pd.date_range(pl.date.min(), gd.date.max())
    # wide matrices: games x days
    gd["d"] = np.where(gd.price_observed, gd.on_discount.to_numpy(dtype=float, na_value=np.nan), np.nan)
    disc = gd.pivot(index="appid", columns="date", values="d")
    disc = disc.reindex(index=ids, columns=pdays)               # days before 2019-04-07 are NaN (no prices)
    depth = gd.pivot(index="appid", columns="date", values="discount").reindex(index=ids, columns=pdays)
    y = np.log(pl.pivot(index="appid", columns="date", values="players_mean").reindex(index=ids, columns=pdays) + 1)
    sale_day = pd.Series(False, index=pdays)
    for w in wins.itertuples():
        sale_day[(pdays >= w.start) & (pdays <= w.end)] = True
    return dict(ids=ids, days=pdays, disc=disc.values, depth=depth.values, y=y.values, sp=sp, gs=gs.set_index("appid"),
                wins=wins, sale_day=sale_day.values)


def window(D, day):
    i = D["days"].get_loc(day)
    return np.arange(i - 14, i + 22)


def complete_y(D, rows, cols):
    return ~np.isnan(D["y"][np.ix_(rows, cols)]).any(axis=1)


def stack_frame(D, stack, treated_rows, control_rows, cols, extra=None):
    """Long frame for one stack: (#units x 36) rows."""
    units = np.concatenate([treated_rows, control_rows])
    tr = np.r_[np.ones(len(treated_rows), int), np.zeros(len(control_rows), int)]
    yy = D["y"][np.ix_(units, cols)]
    f = pd.DataFrame({"stack": stack, "appid": np.repeat(D["ids"][units], len(K)), "unit": np.repeat(np.arange(len(units)), len(K)),
                      "k": np.tile(K, len(units)), "treated": np.repeat(tr, len(K)), "y": yy.ravel()})
    if extra is not None:
        for c, v in extra.items():
            f[c] = np.repeat(np.r_[v, [np.nan] * len(control_rows)] if len(v) == len(treated_rows) else v, len(K))
    return f


# ---------------------------------------------------------------- designs
def platform_stacks(D, clean_treated=False):
    frames, info = [], []
    for w in D["wins"].itertuples():
        cols = window(D, w.start)
        dw = D["disc"][:, cols]
        d0 = dw[:, 14]
        treated = d0 == 1
        if clean_treated:
            pre = dw[:, :14]
            treated &= (~np.isnan(pre).any(axis=1)) & (np.nansum(pre, axis=1) == 0)
        control = (~np.isnan(dw).any(axis=1)) & (np.nansum(dw, axis=1) == 0)
        yc = complete_y(D, np.arange(len(D["ids"])), cols)
        miss = np.isnan(D["y"][:, cols]).mean(axis=1)
        tr, co = np.where(treated & yc)[0], np.where(control & yc)[0]
        info.append(dict(stack=int(w.sale_window_id), name=w.name, start=str(w.start.date()), treated=len(tr), controls=len(co),
                         dropped_players_gt10pct=int(((treated | control) & (miss > 0.10)).sum()),
                         dropped_players_any_missing=int(((treated | control) & ~yc).sum())))
        dep = D["depth"][tr, cols[14]]
        frames.append(stack_frame(D, int(w.sale_window_id), tr, co, cols, extra={"depth0": dep}))
    return pd.concat(frames, ignore_index=True), info


def publisher_stacks(D):
    sp = D["sp"]
    days = D["days"]
    first_ok = pd.Timestamp("2019-04-07") + pd.Timedelta(days=14)     # pre-period needs price data
    last_ok = days[-1] - pd.Timedelta(days=21)
    ev = sp[sp.custom & sp.clean & (sp.start >= first_ok) & (sp.start <= last_ok)].copy()
    S["publisher_candidate_events"] = int(len(ev))
    pos = {a: i for i, a in enumerate(D["ids"])}
    rng = np.random.default_rng(SEED)
    frames, n_overlap, n_noctrl, n_ymiss = [], 0, 0, 0
    yall_ok = {}
    for e in ev.sort_values("start").itertuples():
        cols = window(D, e.start)
        if D["sale_day"][cols].any():
            n_overlap += 1
            continue
        r = pos[e.appid]
        if np.isnan(D["y"][r, cols]).any():
            n_ymiss += 1
            continue
        key = e.start
        if key not in yall_ok:
            dw = D["disc"][:, cols]
            ok = (~np.isnan(dw).any(axis=1)) & (np.nansum(dw, axis=1) == 0) & complete_y(D, np.arange(len(D["ids"])), cols)
            yall_ok[key] = np.where(ok)[0]
        pool = yall_ok[key][yall_ok[key] != r]
        if len(pool) < N_MATCH:
            n_noctrl += 1
            continue
        pre_t = D["y"][r, cols[:14]].mean()
        pre_c = D["y"][np.ix_(pool, cols[:14])].mean(axis=1)
        if MATCH == "level":
            dist = np.abs(pre_c - pre_t) + rng.uniform(0, 1e-9, len(pool))      # random tie-break
        else:                                            # I7: level and slope over days -14..-1, standardised
            xs = np.arange(14) - 6.5
            sl_t = float(xs @ D["y"][r, cols[:14]]) / float(xs @ xs)
            sl_c = D["y"][np.ix_(pool, cols[:14])] @ xs / float(xs @ xs)
            s1, s2 = pre_c.std() or 1.0, sl_c.std() or 1.0
            dist = np.hypot((pre_c - pre_t) / s1, (sl_c - sl_t) / s2) + rng.uniform(0, 1e-9, len(pool))
        co = pool[np.argsort(dist)[:N_MATCH]]
        frames.append(stack_frame(D, int(e.spell_id), np.array([r]), co, cols, extra={"depth0": np.array([D["depth"][r, cols[14]]])}))
    S["publisher_events_dropped_window_touches_sale"] = n_overlap
    S["publisher_events_dropped_players_missing"] = n_ymiss
    S["publisher_events_dropped_too_few_controls"] = n_noctrl
    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------- v2: news / updates confound (I3)
def news_flags(fu, sp, path, days, flag="is_update"):
    """For each publisher stack: does the treated game, and each matched control, have an is_update post within
    +-days of the event start? Returns (per-unit table, summary dict)."""
    nw = pd.read_parquet(path, columns=["appid", "date", "is_announcement"] + ([] if flag == "is_announcement" else [flag]))
    nw["date"] = pd.to_datetime(nw["date"])
    upd = nw[nw[flag]].groupby("appid")["date"].apply(lambda s: np.sort(s.values.astype("datetime64[D]")))
    ann = nw[nw.is_announcement].groupby("appid")["date"].apply(lambda s: np.sort(s.values.astype("datetime64[D]")))
    start = sp.set_index("spell_id").start
    u = fu[["stack", "unit", "appid", "treated"]].drop_duplicates(["stack", "unit"]).copy()
    u["event_start"] = u["stack"].map(start).values.astype("datetime64[D]")

    def near(table, a, d):
        x = table.get(a)
        if x is None:
            return False
        lo, hi = np.searchsorted(x, d - np.timedelta64(days, "D")), np.searchsorted(x, d + np.timedelta64(days, "D"), side="right")
        return hi > lo

    days0 = u.event_start.values.astype("datetime64[D]")   # numpy days: a pandas Timestamp cannot be compared with x
    u["update_near"] = [near(upd, a, d) for a, d in zip(u.appid.values, days0)]
    u["announcement_near"] = [near(ann, a, d) for a, d in zip(u.appid.values, days0)]
    t, c = u[u.treated == 1], u[u.treated == 0]
    games_with_news = set(nw.appid)
    s = dict(news_file=path, news_days=days, news_flag=flag,
             events=int(len(t)), events_with_update=int(t.update_near.sum()),
             share_events_with_update=round(float(t.update_near.mean()), 4),
             control_units=int(len(c)), share_controls_with_update=round(float(c.update_near.mean()), 4),
             share_events_with_announcement=round(float(t.announcement_near.mean()), 4),
             share_controls_with_announcement=round(float(c.announcement_near.mean()), 4),
             share_event_games_with_any_news=round(float(t.appid.isin(games_with_news).mean()), 4),
             share_control_units_with_any_news=round(float(c.appid.isin(games_with_news).mean()), 4),
             note="update/announcement within +-news_days of the event start; controls = the matched controls of the "
                  "same events, evaluated on the same calendar days (so the comparison holds dates fixed)")
    # difference in shares with an event-clustered SE: per event, treated flag minus mean of its controls
    cm = c.groupby("stack").update_near.mean()
    dd = t.set_index("stack").update_near.astype(float) - cm.reindex(t["stack"]).values
    s["diff_events_minus_controls"] = round(float(dd.mean()), 4)
    s["diff_se"] = round(float(dd.std(ddof=1) / np.sqrt(len(dd))), 4)
    return u, s


# ---------------------------------------------------------------- estimation
REF = (-1, -1)                  # I7: reference window (default day -1, as Iteration 1)


def renorm(b, V):
    """I7: re-normalise coefficients (k = -1 omitted, so b_-1 = 0) to the mean of the reference window REF."""
    if REF == (-1, -1):
        return b, V
    full = list(KREG)
    w = np.zeros(len(full))
    for j, k in enumerate(full):
        if REF[0] <= k <= REF[1]:
            w[j] = 1.0 / (REF[1] - REF[0] + 1)          # b_-1 = 0 contributes nothing if -1 is in the window
    A = np.eye(len(full)) - np.outer(np.ones(len(full)), w)
    return A @ b, A @ V @ A.T


def estimate(f):
    """Two-way demeaning within stack (balanced), OLS on event-day x treated dummies, cluster by appid."""
    f = f.copy()
    X = np.zeros((len(f), len(KREG)))
    for j, k in enumerate(KREG):
        X[:, j] = ((f.k.values == k) & (f.treated.values == 1)).astype(float)
    cols = ["_y"] + ["_x%d" % j for j in range(len(KREG))]
    M = pd.DataFrame(np.column_stack([f.y.values, X]), columns=cols)
    su = f["stack"].astype(str) + "_" + f.unit.astype(str)
    sk = f["stack"].astype(str) + "_" + f.k.astype(str)
    M = M - M.groupby(su.values).transform("mean") - M.groupby(sk.values).transform("mean") + M.groupby(f["stack"].values).transform("mean")
    res = sm.OLS(M["_y"].values, M[cols[1:]].values).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(f.appid)[0]})
    b, V = res.params, res.cov_params()
    b_raw = b
    b, V = renorm(b, V)
    G = f.appid.nunique()
    out = dict(b=b, V=V, b_raw=b_raw, G=G, n=len(f), n_stacks=int(f["stack"].nunique()),
               n_treated_units=int(f[f.treated == 1].groupby(["stack", "unit"]).ngroups),
               n_control_units=int(f[f.treated == 0].groupby(["stack", "unit"]).ngroups),
               n_treated_games=int(f[f.treated == 1].appid.nunique()))
    if REF == (-1, -1):
        out["pre"] = wald(b, V, [j for j, k in enumerate(KREG) if PRE[0] <= k <= PRE[1]], G)
    else:                                                # I7: days -14..-2 all equal (differences from day -2)
        idx = [j for j, k in enumerate(KREG) if PRE[0] <= k <= PRE[1]]
        j2 = list(KREG).index(-2)
        R = np.zeros((len(idx) - 1, len(b)))
        for r, j in enumerate([j for j in idx if j != j2]):
            R[r, j], R[r, j2] = 1.0, -1.0
        out["pre"] = wald_R(b, V, R, G)
    out["week1"] = lincomb(b, V, [j for j, k in enumerate(KREG) if WEEK1[0] <= k <= WEEK1[1]])
    out["late"] = lincomb(b, V, [j for j, k in enumerate(KREG) if LATE[0] <= k <= LATE[1]])
    return out


def wald(b, V, idx, G):
    bb, VV = b[idx], V[np.ix_(idx, idx)]
    chi2 = float(bb @ np.linalg.solve(VV, bb))
    q = len(idx)
    F = chi2 / q
    return dict(F=round(F, 3), df1=q, df2=G - 1, p=float(stats.f.sf(F, q, G - 1)))


def wald_R(b, V, R, G):
    rb = R @ b
    chi2 = float(rb @ np.linalg.solve(R @ V @ R.T, rb))
    q = R.shape[0]
    F = chi2 / q
    return dict(F=round(F, 3), df1=q, df2=G - 1, p=float(stats.f.sf(F, q, G - 1)))


def lincomb(b, V, idx):
    w = np.zeros(len(b))
    w[idx] = 1 / len(idx)
    est, se = float(w @ b), float(np.sqrt(w @ V @ w))
    return dict(beta=est, se=se, pct=100 * (np.exp(est) - 1), ci_lo_pct=100 * (np.exp(est - 1.96 * se) - 1),
                ci_hi_pct=100 * (np.exp(est + 1.96 * se) - 1))


def coef_table(r):
    se = np.sqrt(np.diag(r["V"]))
    t = pd.DataFrame({"k": KREG, "beta": r["b"], "se": se})
    b_m1 = 0.0
    if REF != (-1, -1):                                  # I7: day -1 relative to the reference window
        w = np.array([1.0 / (REF[1] - REF[0] + 1) if REF[0] <= k <= REF[1] else 0.0 for k in KREG])
        b_m1 = -float(w @ r["b_raw"]) if "b_raw" in r else np.nan
    t = pd.concat([t, pd.DataFrame({"k": [-1], "beta": [b_m1], "se": [np.nan if REF != (-1, -1) else 0.0]})]).sort_values("k").reset_index(drop=True)
    t["ci_lo"], t["ci_hi"] = t.beta - 1.96 * t.se, t.beta + 1.96 * t.se
    for c in ["beta", "ci_lo", "ci_hi"]:
        t[c + "_pct"] = 100 * (np.exp(t[c]) - 1)
    return t


def summarize(r):
    return dict(week1=rnd(r["week1"]), late_days_15_21=rnd(r["late"]), pretrend=r["pre"], n_rows=r["n"], n_stacks=r["n_stacks"],
                n_treated_units=r["n_treated_units"], n_control_units=r["n_control_units"], n_treated_games=r["n_treated_games"],
                n_clusters=r["G"])


def rnd(d):
    return {k: round(v, 4) for k, v in d.items()}


# ---------------------------------------------------------------- heterogeneity
def add_traits(f, D):
    gs = D["gs"]
    t = f[f.treated == 1]
    first = t.groupby(["stack", "unit"]).first()
    pre = t[(t.k >= -14) & (t.k <= -1)].groupby(["stack", "unit"]).y.mean().rename("pre_y")
    first = first.join(pre)
    first["depth_bin"] = pd.cut(first.depth0, DEPTH_BINS, labels=DEPTH_LABELS)
    first["nest_genre"] = first.appid.map(gs.nest_genre)
    first["nest_tag"] = first.appid.map(gs.nest_tag)
    return first


def heterogeneity(f, D, design, event_dates):
    tr = add_traits(f, D)
    rel = tr.appid.map(D["gs"].release_date)
    edate = pd.Series([event_dates[s] for s in tr.index.get_level_values(0)], index=tr.index)
    age_y = (edate - rel).dt.days / 365.25
    tr["age_bin"] = pd.cut(age_y, [-1e9, 1, 3, 1e9], labels=["<1 year", "1-3 years", ">3 years"])
    tr["pre_level"] = pd.qcut(tr.pre_y, 3, labels=["low", "middle", "high"])
    S["%s_pre_level_cutoffs_players" % design] = [round(float(np.exp(x) - 1), 1) for x in tr.pre_y.quantile([1 / 3, 2 / 3])]
    fkey = f["stack"].values * 10000 + f.unit.values
    rows = []
    for dim in ["depth_bin", "nest_genre", "nest_tag", "age_bin", "pre_level"]:
        for g, sub in tr.groupby(dim, observed=True):
            keep = np.array([s_ * 10000 + u for s_, u in sub.index])
            m = (f.treated == 0) | pd.Series(np.isin(fkey, keep), index=f.index)
            # publisher design: keep only the matched controls of the kept events
            if design == "publisher":
                m &= f["stack"].isin(sub.index.get_level_values(0))
            ff = f[m]
            if ff[ff.treated == 1].empty:
                continue
            r = estimate(ff)
            rows.append(dict(design=design, dimension=dim, group=str(g), n_treated_units=r["n_treated_units"],
                             n_treated_games=r["n_treated_games"], week1_beta=r["week1"]["beta"], week1_se=r["week1"]["se"],
                             week1_pct=r["week1"]["pct"], week1_ci_lo_pct=r["week1"]["ci_lo_pct"], week1_ci_hi_pct=r["week1"]["ci_hi_pct"],
                             late_pct=r["late"]["pct"], pretrend_p=r["pre"]["p"]))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- figures
def fig_paths(cp, cu, path):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1), sharey=True)
    for ax, t, col, lab in [(axes[0], cp, OLIVE, "Platform-wide sale"),
                            (axes[1], cu, RUST, "Publisher-timed discount")]:
        ax.axvspan(-0.5, 6.5, color=PALE, lw=0, zorder=0)
        ax.axhline(0, color=GRAY, lw=0.8, zorder=1)
        ax.axvline(-0.5, color=GRAY, lw=0.8, ls=":", zorder=1)
        ax.fill_between(t.k, t.ci_lo_pct, t.ci_hi_pct, color=col, alpha=0.18, lw=0, zorder=2)
        ax.plot(t.k, t.beta_pct, color=col, lw=2, zorder=3)
        ax.annotate(lab, (0.02, 0.97), xycoords="axes fraction", va="top", ha="left", color=col, fontsize=9, fontweight="bold")
        ax.set_xlim(-14.5, 21.5)
        ax.set_xticks([-14, -7, 0, 7, 14, 21])
        ax.set_xlabel("Days since discount starts")
    axes[0].set_ylabel("Daily players vs. controls (%)")
    axes[1].annotate("first week", (3, axes[1].get_ylim()[0]), xytext=(0, 3), textcoords="offset points", ha="center",
                     va="bottom", fontsize=8, color="#737373", style="italic")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_depth(het, path):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True)
    for ax, design, col, lab in [(axes[0], "platform", OLIVE, "Platform sale"), (axes[1], "publisher", RUST, "Publisher-timed")]:
        h = het[(het.design == design) & (het.dimension == "depth_bin")].set_index("group").reindex(DEPTH_LABELS).dropna(subset=["week1_pct"])
        x = np.arange(len(h))
        ax.axhline(0, color=GRAY, lw=0.8)
        ax.vlines(x, h.week1_ci_lo_pct, h.week1_ci_hi_pct, color=col, lw=2)
        ax.scatter(x, h.week1_pct, s=40, color=col, edgecolor="white", linewidth=1.5, zorder=3)
        for xi, (v, n) in enumerate(zip(h.week1_pct, h.n_treated_units)):
            ax.annotate("%+.0f%%" % v, (xi, v), xytext=(7, 0), textcoords="offset points", va="center", fontsize=8.5, color="#333333")
            ax.annotate("n = {:,}".format(n), (xi, 0), xytext=(0, -4), textcoords="offset points", ha="center", va="top",
                        fontsize=7.5, color="#737373", style="italic")
        ax.set_xticks(x, [g.replace("-", "–") + " off" for g in h.index], fontsize=8)
        ax.set_xlim(-0.5, len(h) - 0.3)
        ax.annotate(lab, (0.03, 0.97), xycoords="axes fraction", va="top", ha="left", color=col, fontsize=9, fontweight="bold")
    hd = het[het.dimension == "depth_bin"]
    axes[0].set_ylim(-9, 1.12 * float(hd.week1_ci_hi_pct.max()))     # shared y: room for the n labels and the top CI
    axes[0].set_ylabel("First-week player effect (%)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_forest(het, path):
    order = ["depth_bin", "age_bin", "pre_level", "nest_genre", "nest_tag"]
    names = {"depth_bin": "Depth", "age_bin": "Game age", "pre_level": "Pre-period players", "nest_genre": "Nest (genre)",
             "nest_tag": "Nest (tag)"}
    h0 = het[het.design == "platform"]
    labels = []
    for d in order:
        for g in h0[h0.dimension == d].group:
            labels.append((d, g))
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 0.19 * len(labels) + 0.9), sharey=True)
    for ax, design, col, lab in [(axes[0], "platform", OLIVE, "Platform sale"), (axes[1], "publisher", RUST, "Publisher-timed")]:
        h = het[het.design == design].set_index(["dimension", "group"])
        ax.axvline(0, color=GRAY, lw=0.8)
        for i, key in enumerate(labels):
            if key not in h.index:
                continue
            r = h.loc[key]
            ax.hlines(i, r.week1_ci_lo_pct, r.week1_ci_hi_pct, color=col, lw=1.6)
            ax.scatter([r.week1_pct], [i], s=22, color=col, edgecolor="white", linewidth=1, zorder=3)
        ax.set_xlabel("First-week player effect (%)")
        ax.annotate(lab, (0, 1.01), xycoords="axes fraction", va="bottom", ha="left", color=col, fontsize=9, fontweight="bold")
    axes[0].set_yticks(range(len(labels)), ["%s: %s" % (names[d], g) for d, g in labels], fontsize=7.5)
    axes[0].invert_yaxis()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def redraw(out):
    fd = os.path.join(out, "figures")
    old = os.path.join(fd, "superseded_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(old)
    for f in os.listdir(fd):
        if f.endswith(".png"):
            os.rename(os.path.join(fd, f), os.path.join(old, f))
    cp, cu = pd.read_csv(os.path.join(out, "coefs_platform.csv")), pd.read_csv(os.path.join(out, "coefs_publisher.csv"))
    het = pd.read_csv(os.path.join(out, "heterogeneity.csv"))
    fig_paths(cp, cu, os.path.join(fd, "fig_event_study_paths.png"))
    fig_depth(het, os.path.join(fd, "fig_event_study_depth.png"))
    fig_forest(het, os.path.join(fd, "fig_event_study_heterogeneity.png"))
    log("figures redrawn; previous versions in %s" % old)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--redraw", action="store_true", help="only redraw the figures from the saved CSVs (old PNGs are moved, not deleted)")
    ap.add_argument("--exclude-news", default="", help="v2 (I3): news_items.parquet; drop publisher events with an update nearby")
    ap.add_argument("--news-days", type=int, default=7, help="v2 (I3): +- days around the start for --exclude-news (default 7)")
    ap.add_argument("--news-flag", default="is_update", help="v2 (I3): news_items column that marks an update (default is_update)")
    ap.add_argument("--ref-window", default="-1", help="v2 (I7): reference days, e.g. -7,-2 (default -1: Iteration 1)")
    ap.add_argument("--match-on", default="level", choices=["level", "level,slope"], help="v2 (I7): publisher control matching")
    a = ap.parse_args()
    global REF, MATCH
    r_ = [int(x) for x in a.ref_window.split(",")]
    REF = (r_[0], r_[-1])
    MATCH = a.match_on
    if a.redraw:
        return redraw(a.out)
    targets = ["coefs_platform.csv", "coefs_publisher.csv", "coefs_platform_clean.csv", "heterogeneity.csv", "summary.json",
               "news_overlap.json", "news_flags_publisher.csv", "coefs_publisher_all_events.csv"]
    clash = [t for t in targets if os.path.exists(os.path.join(a.out, t))]
    if clash:
        sys.exit("refusing to overwrite %s in %s; pass a new --out" % (clash, a.out))
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    S["settings"] = dict(panels=a.panels, **({"ref_window": list(REF)} if REF != (-1, -1) else {}),
                         **({"match_on": MATCH} if MATCH != "level" else {}), window=[int(K[0]), int(K[-1])], omitted=-1, pretrend_days=list(PRE), week1=list(WEEK1),
                         late=list(LATE), n_match=N_MATCH, seed=SEED, outcome="log(players_mean + 1)", cluster="appid")

    D = load(a.panels)
    log("loaded %d games x %d days" % D["y"].shape)

    fp, info = platform_stacks(D)
    S["platform_stacks"] = info
    rp = estimate(fp)
    S["platform"] = summarize(rp)
    log("platform: week1 %+.1f%%, pre-trend p = %.3f" % (rp["week1"]["pct"], rp["pre"]["p"]))

    fc, info_c = platform_stacks(D, clean_treated=True)
    S["platform_clean_stacks"] = info_c
    rc = estimate(fc)
    S["platform_clean_treated"] = summarize(rc)
    log("platform (clean treated): week1 %+.1f%%, pre-trend p = %.3f" % (rc["week1"]["pct"], rc["pre"]["p"]))

    fu = publisher_stacks(D)
    if a.exclude_news:
        S["settings"].update(exclude_news=a.exclude_news, news_days=a.news_days, news_flag=a.news_flag)
        ru_all = estimate(fu)
        S["publisher_all_events"] = summarize(ru_all)
        coef_table(ru_all).to_csv(os.path.join(a.out, "coefs_publisher_all_events.csv"), index=False)
        units, ns = news_flags(fu, D["sp"], a.exclude_news, a.news_days, a.news_flag)
        units.to_csv(os.path.join(a.out, "news_flags_publisher.csv"), index=False)
        drop = set(units.loc[(units.treated == 1) & units.update_near, "stack"])
        fu = fu[~fu["stack"].isin(drop)]
        ns["events_dropped"] = len(drop)
        S["news_overlap"] = ns
        json.dump(ns, open(os.path.join(a.out, "news_overlap.json"), "w"), indent=1)
        log("news: %d of %d publisher events have an update within +-%d days (controls: %.1f%%); dropped"
            % (len(drop), ns["events"], a.news_days, 100 * ns["share_controls_with_update"]))
    ru = estimate(fu)
    S["publisher"] = summarize(ru)
    log("publisher: week1 %+.1f%%, pre-trend p = %.3f, events %d" % (ru["week1"]["pct"], ru["pre"]["p"], ru["n_treated_units"]))

    S["pilot_comparison"] = dict(pilot_platform_week1_pct=PILOT["platform_week1_pct"], now_platform_week1_pct=round(rp["week1"]["pct"], 1),
                                 pilot_publisher_week1_pct=PILOT["publisher_week1_pct"], now_publisher_week1_pct=round(ru["week1"]["pct"], 1),
                                 note="pilot = raw change vs the pre-week, no control group; now = difference from controls with FE")

    # heterogeneity
    wdate = {int(w.sale_window_id): w.start for w in D["wins"].itertuples()}
    sdate = D["sp"].set_index("spell_id").start.to_dict()
    hp = heterogeneity(fp, D, "platform", wdate)
    hu = heterogeneity(fu, D, "publisher", sdate)
    het = pd.concat([hp, hu], ignore_index=True)
    log("heterogeneity: %d subgroup regressions" % len(het))

    cp, cu, cc = coef_table(rp), coef_table(ru), coef_table(rc)
    cp.to_csv(os.path.join(a.out, "coefs_platform.csv"), index=False)
    cu.to_csv(os.path.join(a.out, "coefs_publisher.csv"), index=False)
    cc.to_csv(os.path.join(a.out, "coefs_platform_clean.csv"), index=False)
    het.to_csv(os.path.join(a.out, "heterogeneity.csv"), index=False)
    S["decay_check"] = dict(platform_late_pct=round(rp["late"]["pct"], 2), publisher_late_pct=round(ru["late"]["pct"], 2),
                            platform_day21_pct=round(float(cp.beta_pct.iloc[-1]), 2), publisher_day21_pct=round(float(cu.beta_pct.iloc[-1]), 2))
    fig_paths(cp, cu, os.path.join(a.out, "figures", "fig_event_study_paths.png"))
    fig_depth(het, os.path.join(a.out, "figures", "fig_event_study_depth.png"))
    fig_forest(het, os.path.join(a.out, "figures", "fig_event_study_heterogeneity.png"))
    S["run_seconds"] = round(time.time() - T0)
    json.dump(S, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=str)
    print(json.dumps(S, indent=1, default=str))


if __name__ == "__main__":
    main()
