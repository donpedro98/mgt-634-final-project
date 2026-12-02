"""Pilot analysis for the Steam discount proposal (MGT 634 final project).

Uses the public Mendeley "Steam Games Dataset" (CC BY 4.0, doi:10.17632/ycy3sy3vj2.1):
daily prices (Apr 2019 - Aug 2020) for 1,512 paid games and hourly player counts
(Dec 2017 - Aug 2020) for the 1,000 games in PlayerCountHistoryPart2.zip.

Usage: uv run python -I pilot_analysis.py RAW_DIR OUT_DIR
  RAW_DIR holds the unzipped Mendeley files: price/, players2/, application*.csv
  OUT_DIR receives figures (PNG) and pilot_summary.json
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import upshot_style as us

sys.stdout.reconfigure(encoding="utf-8")
RAW, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
us.use()
S = {}

# ---------------------------------------------------------------- prices
rows = []
for f in glob.glob(os.path.join(RAW, "price", "**", "*.csv"), recursive=True):
    d = pd.read_csv(f)
    d["appid"] = int(os.path.splitext(os.path.basename(f))[0])
    rows.append(d)
pr = pd.concat(rows, ignore_index=True)
pr["Date"] = pd.to_datetime(pr["Date"])
pr["disc"] = pr["Discount"].clip(lower=0)
pr["on"] = pr["disc"] > 0
S["price_games"] = int(pr.appid.nunique())
S["price_days"] = int(pr.Date.nunique())
S["price_first"], S["price_last"] = str(pr.Date.min().date()), str(pr.Date.max().date())
S["game_days"] = int(len(pr))
S["share_game_days_discounted"] = round(float(pr.on.mean()), 3)
S["games_ever_discounted"] = int(pr.groupby("appid").on.any().sum())
S["median_list_price"] = float(pr.groupby("appid").Initialprice.median().median())

# platform-wide sale windows: days when an unusually large share of games is discounted
daily = pr.groupby("Date").on.mean().rename("share").to_frame()
base = daily.share.median()
daily["sale"] = daily.share >= max(0.30, 2.5 * base)
runs = (daily.sale != daily.sale.shift()).cumsum()
wins = (daily[daily.sale].groupby(runs[daily.sale])
        .agg(start=("share", lambda s: s.index.min()), end=("share", lambda s: s.index.max()),
             peak=("share", "max")))
wins = wins[(wins.end - wins.start).dt.days >= 2]
S["median_daily_share_discounted"] = round(float(base), 3)
S["sale_windows"] = [dict(start=str(r.start.date()), end=str(r.end.date()), days=int((r.end - r.start).days + 1),
                          peak_share=round(float(r.peak), 3)) for r in wins.itertuples()]
sale_days = set(daily.index[daily.sale])
print("sale windows:", json.dumps(S["sale_windows"], indent=1))

# discount spells
pr = pr.sort_values(["appid", "Date"])
pr["spell"] = (pr.on != pr.groupby("appid").on.shift()).cumsum()
sp = (pr[pr.on].groupby(["appid", "spell"])
      .agg(start=("Date", "min"), end=("Date", "max"), depth=("disc", "max"), list_price=("Initialprice", "first"))
      .reset_index())
sp["days"] = (sp.end - sp.start).dt.days + 1
sp["in_sale"] = sp.start.isin(sale_days) | sp.end.isin(sale_days)
S["spells"] = int(len(sp))
S["spells_per_game_median"] = float(sp.groupby("appid").size().median())
S["spell_days_median"] = float(sp.days.median())
S["depth_median"] = float(sp.depth.median())
S["depth_quartiles"] = [float(x) for x in sp.depth.quantile([.25, .5, .75])]
S["share_spells_touching_platform_sale"] = round(float(sp.in_sale.mean()), 3)
S["depth_in_sale_median"] = float(sp.loc[sp.in_sale, "depth"].median())
S["depth_off_sale_median"] = float(sp.loc[~sp.in_sale, "depth"].median())
S["depth_bins"] = {str(k): int(v) for k, v in pd.cut(sp.depth, [0, 24, 49, 74, 100]).value_counts().sort_index().items()}

# Figure 1: share of games discounted each day, platform sales shaded
fig, ax = plt.subplots(figsize=(6.46, 3.4))
for r in wins.itertuples():
    ax.axvspan(r.start, r.end + pd.Timedelta(days=1), color=us.NEUTRAL, lw=0, zorder=0)
ax.plot(daily.index, daily.share * 100, color=us.DARK_GREEN, lw=1.4, zorder=3)
ax.set_ylabel("Share of games on discount (%)", fontsize=9.5, color="#666666")
ax.set_ylim(0, 108)
ax.margins(x=0.01)
NAMES = {(6, 2019): "Summer", (10, 2019): "Halloween", (11, 2019): "Autumn", (12, 2019): "Winter",
         (1, 2020): "Lunar NY", (6, 2020): "Summer"}
for r in wins.itertuples():
    nm = NAMES.get((r.start.month, r.start.year), "")
    ax.annotate(nm, (r.start + (r.end - r.start) / 2, r.peak * 100), xytext=(0, 4), textcoords="offset points",
                ha="center", va="bottom", fontsize=8.4, color="#737373", style="italic")
import matplotlib.dates as mdates
ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
us.save(fig, os.path.join(OUT, "fig1_share_discounted.png"))
plt.close(fig)

# ---------------------------------------------------------------- players
pp = []
paid = set(pr.appid.unique())
for f in glob.glob(os.path.join(RAW, "players2", "**", "*.csv"), recursive=True):
    a = int(os.path.splitext(os.path.basename(f))[0])
    if a not in paid:
        continue
    d = pd.read_csv(f, parse_dates=["Time"])
    d = d[d.Time >= "2019-03-01"]
    g = d.groupby(d.Time.dt.floor("D")).Playercount.mean().rename("players").reset_index().rename(columns={"Time": "Date"})
    g["appid"] = a
    pp.append(g)
pl = pd.concat(pp, ignore_index=True)
S["player_games_paid_overlap"] = int(pl.appid.nunique())
S["player_median_daily_avg"] = float(pl.groupby("appid").players.median().median())

# event study: log players relative to the pre-week, around discount starts
pl = pl.set_index(["appid", "Date"]).sort_index()
ev = []
for r in sp.itertuples():
    if r.appid not in pl.index.get_level_values(0):
        continue
    s = pl.loc[r.appid].players
    win = pd.date_range(r.start - pd.Timedelta(days=14), r.start + pd.Timedelta(days=21))
    w = s.reindex(win)
    pre = w.iloc[7:14]
    if pre.isna().any() or (pre <= 0).any() or w.isna().mean() > 0.1:
        continue
    # require no discount in the 14 days before the start (clean event)
    prev = pr[(pr.appid == r.appid) & (pr.Date >= r.start - pd.Timedelta(days=14)) & (pr.Date < r.start)]
    if prev.on.any():
        continue
    rel = np.log(w.clip(lower=0.5) / pre.mean())
    ev.append(pd.DataFrame({"k": np.arange(-14, 22), "y": rel.values, "in_sale": r.in_sale, "depth": r.depth, "appid": r.appid}))
E = pd.concat(ev, ignore_index=True)
S["event_spells_used"] = int(E.groupby(["appid", "depth", "in_sale"]).ngroups)
S["event_games_used"] = int(E.appid.nunique())


def path(df):
    m = df.groupby("k").y.mean()
    se = df.groupby("k").y.std() / np.sqrt(df.groupby("k").y.count())
    return m, se


fig, ax = plt.subplots(figsize=(6.46, 3.6))
ax.axvline(0, color="#999999", lw=0.72, zorder=1)
ax.axhline(0, color="#999999", lw=0.72, zorder=1)
for flag, col, lab, at, off in [(True, us.DARK_GREEN, "Discount starts in a\nplatform-wide sale", 14, (6, 18)),
                                (False, us.RUST, "Publisher-timed discount", 3, (8, 4))]:
    m, se = path(E[E.in_sale == flag])
    ax.fill_between(m.index, (m - 1.96 * se) * 100, (m + 1.96 * se) * 100, color=col, alpha=0.15, lw=0)
    ax.plot(m.index, m * 100, color=col, lw=1.8)
    ax.annotate(lab, (at, m.loc[at] * 100), xytext=off, textcoords="offset points",
                va="bottom", ha="left", fontsize=9.5, color=col, family="Franklin Gothic Demi", linespacing=1.24)
    S[f"event_day1to7_pct_{'sale' if flag else 'off'}"] = round(float((np.exp(m.loc[0:6].mean()) - 1) * 100), 1)
    S[f"event_pre_pct_{'sale' if flag else 'off'}"] = round(float((np.exp(m.loc[-14:-8].mean()) - 1) * 100), 1)
    S[f"event_n_{'sale' if flag else 'off'}"] = int(E[E.in_sale == flag].groupby(["appid", "depth"]).ngroups)
ax.set_xlim(-14, 21.5)
ax.set_xlabel("Days since discount starts", fontsize=9.5, color="#666666")
ax.set_ylabel("Daily players vs. week before (%)", fontsize=9.5, color="#666666")
us.save(fig, os.path.join(OUT, "fig3_event_study_players.png"))
plt.close(fig)

# depth gradient: average day 0-6 lift by depth bin (descriptive, not causal)
E["bin"] = pd.cut(E.depth, [0, 24, 49, 74, 100], labels=["1-24%", "25-49%", "50-74%", "75%+"])
g = E[(E.k >= 0) & (E.k <= 6)].groupby(["bin", "appid", "depth"], observed=True).y.mean().groupby("bin", observed=True).agg(["mean", "count"])
S["lift_by_depth_pct"] = {str(k): dict(lift=round(float((np.exp(v["mean"]) - 1) * 100), 1), n=int(v["count"])) for k, v in g.iterrows()}

# Figure 2 (replaces the depth histogram): first-week player lift by discount depth
sp_lift = E[(E.k >= 0) & (E.k <= 6)].groupby(["bin", "appid", "depth"], observed=True).y.mean().reset_index()
fig, ax = plt.subplots(figsize=(6.46, 3.2))
ax.axhline(0, color="#999999", lw=0.72, zorder=1)
for i, (b, grp) in enumerate(sp_lift.groupby("bin", observed=True)):
    m = grp.y.mean(); se = grp.y.std() / np.sqrt(len(grp))
    lo, hi = (np.exp(m - 1.96 * se) - 1) * 100, (np.exp(m + 1.96 * se) - 1) * 100
    v = (np.exp(m) - 1) * 100
    ax.plot([i, i], [lo, hi], color=us.DARK_GREEN, lw=1.8, solid_capstyle="round", zorder=2)
    us.scatter(ax, [i], [v], c=us.DARK_GREEN) if hasattr(us, "scatter") else ax.scatter([i], [v], color=us.DARK_GREEN, zorder=3)
    us.label_point(ax, i, v, f"+{v:.0f}%", side="right")
    ax.annotate(f"n = {len(grp):,}", (i, lo), xytext=(0, -12), textcoords="offset points", ha="center",
                fontsize=8.6, color="#737373", style="italic")
ax.set_xticks(range(4), ["1–24% off", "25–49% off", "50–74% off", "75%+ off"])
ax.set_xlim(-0.5, 3.7)
ax.set_ylim(-10, 85)
ax.set_ylabel("First-week player lift (%)", fontsize=9.5, color="#666666")
us.save(fig, os.path.join(OUT, "fig2_lift_by_depth.png"))
plt.close(fig)

# ---------------------------------------------------------------- metadata for nests
gen = pd.read_csv(os.path.join(RAW, "applicationGenres.csv"), header=None, names=list(range(12)), engine="python", encoding="cp1252")
gen = gen.rename(columns={0: "appid"})
gen = gen[gen.appid.isin(paid)]
first = gen[1].fillna("Unknown")
S["primary_genre_counts"] = {str(k): int(v) for k, v in first.value_counts().head(8).items()}
info = pd.read_csv(os.path.join(RAW, "applicationInformation.csv"), encoding="cp1252")
S["types"] = {str(k): int(v) for k, v in info.type.value_counts().items()}

json.dump(S, open(os.path.join(OUT, "pilot_summary.json"), "w"), indent=1)
print(json.dumps(S, indent=1))
