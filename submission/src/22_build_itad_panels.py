"""Steps X4 and X5 (ITAD_EXPANSION_RUNBOOK.md): ITAD daily/spell/window/monthly/weekly panels + validation.

Inputs: raw ITAD histories (<data>/itad/history/<appid>.json from 21_itad_history.py), the id map and
long top-sellers panel (output/itad/), Iteration 1 panels (output/panels_v2/) and the review
histograms of 18 Nov 2026 (<data>/steam/review_histograms/).

Daily price = step function of ITAD's price log: the state on day d is the last log entry at or before
the end of day d. Three day conventions are built for validation against Mendeley (Apr 2019 - Aug 2020):
  utc_end      day d ends 24:00 UTC
  pacific_end  day d ends 24:00 US/Pacific (Steam sales start 10:00 PT)
  utc_start    state at 00:00 UTC of day d (diagnostic: a scraper that runs at midnight UTC)
The convention with the highest price agreement is used for every panel (override with --convention).

Unobserved days (price_observed = False): before a game's first log entry; after an entry with
deal = null until the next priced entry; and from a timestamp where ITAD lists several disagreeing
states (seen at the since=2019-01-01 boundary) until the next entry.

Outputs (refuses to overwrite; panels hold ITAD prices and are excluded from the submission, rule E3):
  output/itad/panels/game_day_itad.parquet, spells_itad.parquet, sale_windows_itad.csv,
                     game_month_itad.parquet, game_week_itad.parquet, _validation_disagreements.csv
  output/itad/validation/validation.json, conventions.csv, sale_windows_overlap.csv (aggregates only)
  output/itad/history_coverage.json, event_counts_by_year.csv, build_report.json

Example:
  sbatch --job-name=itad_panels --mem=48G run_py.sbatch 22_build_itad_panels.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import glob
import json
import os
import sys
import time
from datetime import date

import numpy as np
import pandas as pd

SINCE = pd.Timestamp("2019-01-01", tz="UTC")
CONVENTIONS = {"utc_end": ("UTC", False), "pacific_end": ("America/Los_Angeles", False), "utc_start": ("UTC", True)}
MONTH_FIRST, MONTH_LAST = "2019-01", "2026-10"
FIRST_WEEK = "2019-01-01"
OVERLAP = ("2019-04-07", "2020-08-12")          # Mendeley price coverage (output/panels_v2/game_day)
PILOT_WINDOWS = [("2019-06-25", "2019-07-08"), ("2019-10-28", "2019-10-31"), ("2019-11-26", "2019-12-02"),
                 ("2019-12-19", "2020-01-01"), ("2020-01-23", "2020-01-26"), ("2020-06-25", "2020-07-08")]
COOLDOWN_CHANGE = "2022-03-28"
R = {}
T0 = time.time()


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


# ---------------------------------------------------------------- raw histories
def load_histories(hist_dir, appids):
    rows, meta = [], []
    for a in appids:
        p = os.path.join(hist_dir, "%d.json" % a)
        if not os.path.exists(p):
            meta.append((a, False, None, 0))
            continue
        j = json.load(open(p))
        h = j["history"]
        meta.append((a, True, j["fetched_at"], len(h)))
        for k, x in enumerate(h):
            d = x.get("deal")
            rows.append((a, x["timestamp"], k, int(x["shop"]["id"]),
                         d["price"]["amount"] if d else np.nan, d["regular"]["amount"] if d else np.nan,
                         d["cut"] if d else np.nan, d["price"]["currency"] if d else None, d is None))
    e = pd.DataFrame(rows, columns=["appid", "ts", "pos", "shop", "price", "regular", "cut", "currency", "null_deal"])
    e["ts"] = pd.to_datetime(e["ts"], utc=True, format="ISO8601")
    m = pd.DataFrame(meta, columns=["appid", "file", "fetched_at", "n_entries"])
    return e, m


def collapse_ties(e):
    """One state per (appid, timestamp). Disagreeing states at one timestamp -> ambiguous (unobserved)."""
    e = e.sort_values(["appid", "ts", "pos"])
    key = e[["price", "regular", "cut"]].round(4).astype(str).agg("|".join, axis=1) + e["null_deal"].astype(str)
    g = e.assign(key=key).groupby(["appid", "ts"], sort=False)
    nstates = g["key"].nunique()
    first = g.first()
    first["ambiguous"] = nstates > 1
    first["n_tied"] = g.size()
    c = first.reset_index()
    R["log_entries"] = int(len(e))
    R["timestamps_with_ties"] = int((c.n_tied > 1).sum())
    R["timestamps_ambiguous"] = int(c.ambiguous.sum())
    R["timestamps_ambiguous_at_since"] = int((c.ambiguous & (c.ts == SINCE)).sum())
    R["games_ambiguous_at_since"] = int(c.loc[c.ambiguous & (c.ts == SINCE), "appid"].nunique())
    R["timestamps_ambiguous_elsewhere"] = int((c.ambiguous & (c.ts != SINCE)).sum())
    return c.sort_values(["appid", "ts"]).reset_index(drop=True)


def eff_days(ts, conv):
    tz, start = CONVENTIONS[conv]
    loc = ts.dt.tz_convert(tz)
    if start:     # state at 00:00 of day d: an entry applies from the next local midnight on
        d = (loc - pd.Timedelta(microseconds=1)).dt.normalize() + pd.Timedelta(days=1)
    else:         # state at end of day d: an entry applies from its own local day
        d = loc.dt.normalize()
    return d.dt.tz_localize(None).values.astype("datetime64[D]")


def build_daily(c, conv, days, appids=None):
    """Game x day grid. c = collapsed log (one state per appid, ts)."""
    if appids is not None:
        c = c[c.appid.isin(appids)]
    c = c.assign(eff=eff_days(c.ts, conv))
    out = []
    nd = len(days)
    dd = days.values.astype("datetime64[D]")
    for a, g in c.groupby("appid", sort=True):
        idx = np.searchsorted(g.eff.values, dd, side="right") - 1
        has = idx >= 0
        j = np.where(has, idx, 0)
        price, reg, cut = g.price.values[j], g.regular.values[j], g.cut.values[j]
        bad = g.ambiguous.values[j] | g.null_deal.values[j]
        obs = has & ~bad
        out.append(pd.DataFrame({"appid": np.full(nd, a), "date": days.values,
                                 "list_price": np.where(obs, reg, np.nan), "final_price": np.where(obs, price, np.nan),
                                 "discount": np.where(obs, cut, np.nan), "price_observed": obs}))
    d = pd.concat(out, ignore_index=True)
    d["on_discount"] = (d.discount > 0) & d.price_observed
    return d[["appid", "date", "list_price", "final_price", "discount", "on_discount", "price_observed"]]


# ---------------------------------------------------------------- windows and spells (Iteration 1 rules D2, D3)
def find_windows(daily, sample, lo=None, hi=None):
    d = daily[daily.appid.isin(sample) & daily.price_observed]
    if lo is not None:
        d = d[(d.date >= lo) & (d.date <= hi)]
    sh = d.groupby("date").on_discount.mean().rename("share").to_frame()
    base = float(sh.share.median())
    thr = max(0.30, 2.5 * base)
    sh["sale"] = sh.share >= thr
    runs = (sh.sale != sh.sale.shift()).cumsum()
    w = (sh[sh.sale].groupby(runs[sh.sale])
         .agg(start=("share", lambda s: s.index.min()), end=("share", lambda s: s.index.max()),
              peak_share=("share", "max")).reset_index(drop=True))
    n_runs = len(w)
    w = w[(w.end - w.start).dt.days >= 2].reset_index(drop=True)
    w["days"] = (w.end - w.start).dt.days + 1
    w.insert(0, "sale_window_id", np.arange(1, len(w) + 1))
    return w, {"median_daily_share": round(base, 4), "threshold": round(thr, 4), "runs_before_length_filter": n_runs,
               "windows": int(len(w))}, sh


def label_window(s, e, days):
    m, dd = s.month, s.day
    if (m == 12 and dd >= 15) or (m == 1 and dd <= 5 and days >= 10):
        return "Winter", True
    if m in (6, 7) and days >= 10:
        return "Summer", True
    if (m == 11 and days >= 6) or (((m == 9 and dd >= 25) or (m == 10 and dd <= 10)) and days >= 7):
        return "Autumn", True
    if m == 3 and days >= 6:
        return "Spring", True
    if m in (1, 2) and 3 <= days <= 9:
        return "Lunar New Year", True
    if (m == 10 and dd >= 20) or (m == 11 and dd <= 3):
        return "Halloween (themed)", False
    return "other / themed fest", False


def build_spells(daily, wins):
    d = daily[daily.price_observed].sort_values(["appid", "date"]).reset_index(drop=True)
    run = (d.on_discount != d.groupby("appid").on_discount.shift()) | (d.appid != d.appid.shift())
    d["run"] = run.cumsum()
    sp = (d[d.on_discount].groupby(["appid", "run"])
          .agg(start=("date", "min"), end=("date", "max"), depth=("discount", "max"),
               list_price=("list_price", "first"), n_obs_days=("date", "size")).reset_index())
    sp["days"] = (sp.end - sp.start).dt.days + 1
    sale_day = set()
    for r in wins.itertuples():
        sale_day.update(pd.date_range(r.start, r.end))
    sp["starts_in_sale"] = sp.start.isin(sale_day)
    ov = np.zeros(len(sp), bool)
    wid = np.zeros(len(sp), int)
    for r in wins.itertuples():
        hit = (sp.start <= r.end).values & (sp.end >= r.start).values
        wid = np.where(hit & (wid == 0), r.sale_window_id, wid)
        ov |= hit
    sp["overlaps_sale"] = ov
    sp["sale_window_id"] = wid
    sp["custom"] = ~sp.overlaps_sale
    sp = sp.sort_values(["appid", "start"]).reset_index(drop=True)
    prev_end = sp.groupby("appid").end.shift()
    sp["days_since_prev_spell"] = (sp.start - prev_end).dt.days - 1
    # 14 days before the start observed? (cumulative count of observed days per game)
    full = daily[["appid", "date", "price_observed"]].sort_values(["appid", "date"])
    full["cum_obs"] = full.groupby("appid").price_observed.cumsum()
    ci = full.set_index(["appid", "date"]).cum_obs
    k1 = list(zip(sp.appid, sp.start - pd.Timedelta(days=1)))
    k15 = list(zip(sp.appid, sp.start - pd.Timedelta(days=15)))
    c1 = ci.reindex(k1).fillna(0).values
    c15 = ci.reindex(k15).fillna(0).values
    sp["pre14_observed_days"] = (c1 - c15).astype(int)
    no_prev = prev_end.isna() | (sp.days_since_prev_spell >= 14)
    sp["clean"] = no_prev & (sp.pre14_observed_days == 14)
    first_obs = d.groupby("appid").date.min()
    sp["left_censored"] = sp.start == sp.appid.map(first_obs)
    sp.insert(0, "spell_id", np.arange(1, len(sp) + 1))
    return sp.drop(columns="run")


# ---------------------------------------------------------------- validation (X5)
def validate(daily_by_conv, spells_by_conv, men_day, men_sp):
    rows, out = [], {}
    md = men_day[men_day.price_observed][["appid", "date", "final_price", "on_discount", "discount"]]
    for conv, dl in daily_by_conv.items():
        j = md.merge(dl[["appid", "date", "final_price", "on_discount", "discount", "price_observed"]],
                     on=["appid", "date"], suffixes=("_m", "_i"))
        both = j[j.price_observed]
        agree = (both.final_price_m - both.final_price_i).abs() <= 0.01 + 1e-9
        disc_agree = both.on_discount_m == both.on_discount_i
        # spells: Mendeley spells (not left-censored) matched by an ITAD spell starting within +-1 day, and reverse
        isp = spells_by_conv[conv]
        msp = men_sp[~men_sp.left_censored & men_sp.appid.isin(set(dl.appid))][["appid", "start", "depth"]]
        lo, hi = pd.Timestamp(OVERLAP[0]) + pd.Timedelta(days=1), pd.Timestamp(OVERLAP[1])
        obs_days = md.set_index(["appid", "date"]).index
        isp_o = isp[(isp.start >= lo) & (isp.start <= hi)]
        isp_o = isp_o[pd.MultiIndex.from_arrays([isp_o.appid, isp_o.start]).isin(obs_days)
                      & isp_o.appid.isin(set(msp.appid) | set(md.appid))]

        def match(a, b):
            m = a.merge(b, on="appid", suffixes=("", "_o"))
            m["gap"] = (m.start - m.start_o).dt.days.abs()
            m = m[m.gap <= 1].sort_values("gap").drop_duplicates(["appid", "start"])
            return m

        mi = match(msp, isp_o[["appid", "start", "depth"]])
        im = match(isp_o[["appid", "start", "depth"]], msp)
        r = {"convention": conv, "game_days_compared": int(len(both)), "games": int(both.appid.nunique()),
             "mendeley_days_without_itad_price": int((~j.price_observed).sum()),
             "price_agree_share": round(float(agree.mean()), 4),
             "on_discount_agree_share": round(float(disc_agree.mean()), 4),
             "mendeley_spells": int(len(msp)), "mendeley_spells_matched_pm1": int(len(mi)),
             "mendeley_spells_matched_share": round(len(mi) / max(len(msp), 1), 4),
             "mendeley_spells_matched_exact_day": int((mi.gap == 0).sum()),
             "itad_spells_in_overlap": int(len(isp_o)), "itad_spells_matched_pm1": int(len(im)),
             "itad_spells_matched_share": round(len(im) / max(len(isp_o), 1), 4),
             "depth_abs_diff_median_matched": float((mi.depth - mi.depth_o).abs().median()),
             "depth_abs_diff_share_le1_matched": round(float(((mi.depth - mi.depth_o).abs() <= 1).mean()), 4)}
        # per-game agreement: how concentrated are the disagreements?
        pg = agree.groupby(both.appid).mean()
        r["games_price_agree_lt_50pct"] = int((pg < 0.5).sum())
        r["price_agree_share_excl_games_lt_50pct"] = round(float(agree[both.appid.map(pg) >= 0.5].mean()), 4)
        rows.append(r)
        out[conv] = (both[~agree], pg)
    return pd.DataFrame(rows), out


# ---------------------------------------------------------------- reviews (same as Iteration 1)
def load_reviews(raw, ids):
    rows, missing = [], []
    for a in ids:
        p = os.path.join(raw, "steam", "review_histograms", "%d.json" % a)
        if not os.path.exists(p):
            missing.append(int(a))
            continue
        r = json.load(open(p)).get("results", {})
        for x in r.get("rollups", []):
            ts = pd.Timestamp(x["date"], unit="s", tz="UTC")
            rows.append((a, ts.tz_localize(None).to_period("M"), x["recommendations_up"], x["recommendations_down"]))
    rv = pd.DataFrame(rows, columns=["appid", "month", "q_up", "q_down"])
    R["reviews_missing_files"] = len(missing)
    R["reviews_last_rollup_month_counts_top"] = {str(k): int(v) for k, v in
                                                 rv.groupby("appid").month.max().value_counts().head(5).items()}
    return rv.groupby(["appid", "month"], as_index=False)[["q_up", "q_down"]].sum()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="steam_data root on scratch")
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--convention", default="", choices=["", *CONVENTIONS], help="force a day convention")
    ap.add_argument("--end", default="", help="last full day (default: day before the earliest fetch)")
    ap.add_argument("--require-complete", action="store_true",
                    help="exit before writing anything if any appid in the id map has no history file")
    ap.add_argument("--test", type=int, default=0, help="use only the first N appids with a history file (dry run)")
    a = ap.parse_args()
    raw = os.path.expanduser(a.data)
    P = os.path.join(a.itad, "panels")
    V = os.path.join(a.itad, "validation")
    if a.test:
        P, V = os.path.join(a.itad, "_test", "panels"), os.path.join(a.itad, "_test", "validation")
    targets = [os.path.join(P, f) for f in ("game_day_itad.parquet", "spells_itad.parquet", "sale_windows_itad.csv",
                                            "game_month_itad.parquet", "game_week_itad.parquet")]
    targets += [os.path.join(V, "validation.json")]
    if not a.test:
        targets += [os.path.join(a.itad, f) for f in ("history_coverage.json", "event_counts_by_year.csv", "build_report.json")]
    if any(os.path.exists(t) for t in targets):
        sys.exit("refusing to overwrite: %s" % [t for t in targets if os.path.exists(t)])
    os.makedirs(P, exist_ok=True)
    os.makedirs(V, exist_ok=True)

    idm = pd.read_parquet(os.path.join(a.itad, "id_map.parquet"))
    idm = idm[idm.found]
    games = pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid", "release_date"])
    men = set(games.appid.astype(int))
    hist_dir = os.path.join(raw, "itad", "history")
    appids = sorted(idm.appid.astype(int))
    if a.test:
        have = [x for x in appids if os.path.exists(os.path.join(hist_dir, "%d.json" % x))]
        appids = sorted(have[:a.test])
    e, meta = load_histories(hist_dir, appids)
    log("histories: %d appids in id map, %d files, %d log entries" % (len(appids), int(meta.file.sum()), len(e)))
    if a.require_complete and not meta.file.all():
        sys.exit("download incomplete: %d of %d appids have no history file; rerun 21_itad_history.py first"
                 % (int((~meta.file).sum()), len(appids)))

    # ---- X3 checks: coverage of the download
    first_ts = e.groupby("appid").ts.min()
    fa = pd.to_datetime(meta.fetched_at.dropna(), utc=True)
    end = pd.Timestamp(a.end) if a.end else (fa.min().tz_convert("UTC").tz_localize(None).normalize() - pd.Timedelta(days=1))
    cov = {"appids_in_id_map": len(appids), "files": int(meta.file.sum()),
           "missing_files": int((~meta.file).sum()),
           "empty_histories": int(((meta.n_entries == 0) & meta.file).sum()),
           "fetched_first_last": [str(fa.min()), str(fa.max())] if len(fa) else None,
           "entries_per_game_median": float(meta.loc[meta.file, "n_entries"].median()),
           "first_entry_at_since_boundary": int((first_ts == SINCE).sum()),
           "first_entry_year_counts": {str(k): int(v) for k, v in first_ts.dt.year.value_counts().sort_index().items()},
           "first_entry_quantiles": {str(q): str(first_ts.quantile(q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
           "non_steam_entries": int((e.shop != 61).sum()),
           "non_usd_entries": int(((e.currency != "USD") & e.currency.notna()).sum()),
           "null_deal_entries": int(e.null_deal.sum()), "null_deal_games": int(e.loc[e.null_deal, "appid"].nunique()),
           "last_full_day": str(end.date())}
    for grp, ids in (("mendeley", men), ("topsellers_only", set(idm.appid[idm.source_list == "topsellers"]))):
        f = first_ts[first_ts.index.isin(ids)]
        cov["first_entry_by_year_" + grp] = {str(k): int(v) for k, v in f.dt.year.value_counts().sort_index().items()}
    log("coverage: %s" % cov)
    c = collapse_ties(e)
    log("ties: %s" % {k: R[k] for k in R if k.startswith(("timestamps", "games_amb"))})

    # ---- X5 first: choose the day convention on the overlap
    men_day = pd.read_parquet(os.path.join(a.panels, "game_day.parquet"),
                              columns=["appid", "date", "final_price", "discount", "on_discount", "price_observed"])
    men_sp = pd.read_parquet(os.path.join(a.panels, "spells.parquet"))
    men_ids = sorted(men & set(appids))
    ov_days = pd.date_range("2019-01-01", OVERLAP[1], freq="D")
    dconv, sconv = {}, {}
    win_full_for_validation = None
    for conv in CONVENTIONS:
        dl = build_daily(c, conv, ov_days, men_ids)
        w, _, _ = find_windows(dl, men, OVERLAP[0], OVERLAP[1])
        dconv[conv], sconv[conv] = dl, build_spells(dl, w)
    vt, dis = validate(dconv, sconv, men_day, men_sp)
    vt.to_csv(os.path.join(V, "conventions.csv"), index=False)
    log("validation by convention:\n%s" % vt.T.to_string())
    conv = a.convention or vt.sort_values("price_agree_share", ascending=False).convention.iloc[0]
    log("day convention used: %s" % conv)

    # sale windows on the overlap (Iteration 1 rule, Mendeley games, overlap-period median)
    w_ov, w_ov_info, _ = find_windows(dconv[conv], men, OVERLAP[0], OVERLAP[1])
    found = [(str(s.date()), str(t.date())) for s, t in zip(w_ov.start, w_ov.end)]
    w_ov["iter1_match_exact"] = [f in PILOT_WINDOWS for f in found]
    w_ov["iter1_match_pm1"] = [any(abs((s - pd.Timestamp(p0)).days) <= 1 and abs((t - pd.Timestamp(p1)).days) <= 1
                                   for p0, p1 in PILOT_WINDOWS) for s, t in zip(w_ov.start, w_ov.end)]
    w_ov.to_csv(os.path.join(V, "sale_windows_overlap.csv"), index=False)
    best = vt.set_index("convention").loc[conv]
    val = {"convention_used": conv, "convention_rule": "highest price agreement on the overlap" if not a.convention else "forced",
           "by_convention": vt.to_dict(orient="records"),
           "sale_windows_overlap": {**w_ov_info, "found": found, "iteration1": PILOT_WINDOWS,
                                    "reproduces_iteration1_exact": found == PILOT_WINDOWS,
                                    "iteration1_windows_matched_pm1": int(sum(
                                        any(abs((s - pd.Timestamp(p0)).days) <= 1 and abs((t - pd.Timestamp(p1)).days) <= 1
                                            for s, t in zip(w_ov.start, w_ov.end)) for p0, p1 in PILOT_WINDOWS))},
           "targets": {"price_agree_ge_0.90": bool(best.price_agree_share >= 0.90),
                       "mendeley_spells_matched_ge_0.90": bool(best.mendeley_spells_matched_share >= 0.90),
                       "itad_spells_matched_ge_0.90": bool(best.itad_spells_matched_share >= 0.90)}}
    bad, pg = dis[conv]
    ex = bad.assign(diff=bad.final_price_i - bad.final_price_m)
    ex = ex.merge(pg.rename("game_agree_share").reset_index(), on="appid")
    ex.sample(min(200, len(ex)), random_state=1).sort_values(["appid", "date"]).to_csv(
        os.path.join(P, "_validation_disagreements.csv"), index=False)       # holds ITAD prices -> panels/
    val["disagreement_patterns"] = {
        "n": int(len(ex)),
        "itad_on_discount_mendeley_not": int((ex.on_discount_i & ~ex.on_discount_m).sum()),
        "mendeley_on_discount_itad_not": int((~ex.on_discount_i & ex.on_discount_m).sum()),
        "both_on_discount_depth_differs": int((ex.on_discount_i & ex.on_discount_m).sum()),
        "neither_on_discount_list_differs": int((~ex.on_discount_i & ~ex.on_discount_m).sum()),
        "games_with_any_disagreement": int(ex.appid.nunique()),
        "share_in_games_agree_lt_50pct": round(float((ex.game_agree_share < 0.5).mean()), 4) if len(ex) else None}
    json.dump(val, open(os.path.join(V, "validation.json"), "w"), indent=1, default=str)
    log("validation: %s" % json.dumps({k: val[k] for k in ("convention_used", "targets", "disagreement_patterns")}))
    log("sale windows on overlap: %s; reproduces Iteration 1: %s" % (found, found == PILOT_WINDOWS))
    del dconv, sconv

    # ---- X4 full panels with the chosen convention
    days = pd.date_range("2019-01-01", end, freq="D")
    daily = build_daily(c, conv, days)
    daily["in_mendeley"] = daily.appid.isin(men)
    log("game_day: %d rows, %d games, observed share %.3f" % (len(daily), daily.appid.nunique(), daily.price_observed.mean()))

    wins, w_info, share = find_windows(daily, men)
    lab = [label_window(s, t, n) for s, t, n in zip(wins.start, wins.end, wins.days)]
    early_autumn = {s.year for (l, _), s in zip(lab, wins.start) if l == "Autumn" and s.month in (9, 10)}
    lab = [("other / themed fest", False) if (l == "Autumn" and s.month == 11 and s.year in early_autumn) else (l, k)
           for (l, k), s in zip(lab, wins.start)]      # Autumn moved to late Sep/Oct (2025-): Nov window is not it
    wins["label_guess"] = [x[0] + " " + str(s.year) for x, s in zip(lab, wins.start)]
    wins["seasonal_guess"] = [x[1] for x in lab]
    wins["probably_themed_fest"] = ~wins.seasonal_guess
    wins["month"] = wins.start.dt.strftime("%Y-%m")
    wins["after_cooldown_change"] = wins.start >= pd.Timestamp(COOLDOWN_CHANGE)
    wins.to_csv(os.path.join(P, "sale_windows_itad.csv"), index=False)
    share.reset_index().to_csv(os.path.join(V, "daily_share_discounted_mendeley.csv"), index=False)   # aggregate only
    log("sale windows 2019-%s: %s\n%s" % (end.year, w_info, wins.to_string()))

    sp = build_spells(daily, wins)
    sp["in_mendeley"] = sp.appid.isin(men)
    sp["year"] = sp.start.dt.year
    sp["period"] = np.select([sp.start < "2021-01-01", sp.start < COOLDOWN_CHANGE], ["2019-20", "2021-Mar2022"], "Apr2022+")
    log("spells: %d (clean %d, clean custom %d)" % (len(sp), int(sp.clean.sum()), int((sp.clean & sp.custom).sum())))

    ev = (sp[sp.clean & ~sp.left_censored]
          .assign(universe=lambda x: np.where(x.in_mendeley, "mendeley", "topsellers_only"),
                  design=lambda x: np.where(x.custom, "publisher_timed", "platform"))
          .groupby(["universe", "design", "year"]).size().unstack("year", fill_value=0))
    ev_all = sp.assign(design=np.where(sp.custom, "publisher_timed", "platform")).groupby(["design", "year"]).size().unstack(
        "year", fill_value=0)
    ev_all.index = pd.MultiIndex.from_product([["all_spells_all_games"], ev_all.index])
    ev = pd.concat([ev, ev_all])

    # ---- monthly panel
    dm = daily[daily.price_observed].assign(month=daily.date.dt.to_period("M"))
    dm = dm[(dm.month >= pd.Period(MONTH_FIRST)) & (dm.month <= pd.Period(MONTH_LAST))]
    gm = dm.groupby(["appid", "month"]).agg(price_avg=("final_price", "mean"), list_price=("list_price", "mean"),
                                           share_days_disc=("on_discount", "mean"), max_depth=("discount", "max"),
                                           n_price_days=("date", "size")).reset_index()
    rv = load_reviews(raw, sorted(men & set(appids))).sort_values(["appid", "month"])
    gm = gm.merge(rv, on=["appid", "month"], how="left")
    has_hist = gm.appid.isin(set(rv.appid))
    for col in ("q_up", "q_down"):
        gm[col] = gm[col].where(~has_hist, gm[col].fillna(0))      # 0 when a histogram exists, NaN when none
    gm["q_reviews"] = gm.q_up + gm.q_down
    months = pd.period_range(MONTH_FIRST, MONTH_LAST, freq="M")
    prev = []
    for a_, g in rv.groupby("appid"):
        up, al = g.q_up.cumsum().values, (g.q_up + g.q_down).cumsum().values
        mo = pd.PeriodIndex(g.month).asi8
        k = np.searchsorted(mo, months.asi8, side="left")
        prev.append(pd.DataFrame({"appid": a_, "month": months, "cum_up_prev": np.where(k > 0, up[k - 1], 0),
                                  "cum_all_prev": np.where(k > 0, al[k - 1], 0)}))
    prev = pd.concat(prev, ignore_index=True)
    gm = gm.merge(prev, on=["appid", "month"], how="left")
    gm["cum_score_prev"] = gm.cum_up_prev / gm.cum_all_prev.where(gm.cum_all_prev > 0)
    gm = gm.merge(games, on="appid", how="left")
    ms = gm.month.dt.start_time
    gm["age_months"] = ((ms.dt.year - gm.release_date.dt.year) * 12 + (ms.dt.month - gm.release_date.dt.month)).astype("Int64")
    gm["in_mendeley"] = gm.appid.isin(men)
    gm["month"] = gm.month.astype(str)
    gm = gm.drop(columns=["release_date"])
    assert not gm.duplicated(["appid", "month"]).any()
    log("game_month: %d rows, %d games" % (len(gm), gm.appid.nunique()))

    # ---- weekly panel (top-seller universe)
    ts = pd.read_parquet(os.path.join(a.itad, "topsellers_2019_2026.parquet"), columns=["week_start", "appid", "rank"])
    uni = sorted(set(idm.appid[idm.source_list.isin(["topsellers", "both"])]) & set(appids))
    weeks = pd.date_range(FIRST_WEEK, ts.week_start.max(), freq="7D")
    gw = pd.MultiIndex.from_product([uni, weeks], names=["appid", "week_start"]).to_frame(index=False)
    gw = gw.merge(ts, on=["week_start", "appid"], how="left")
    gw["top100"] = gw["rank"].notna().astype(int)
    gw["neg_log_rank"] = -np.log(gw["rank"].fillna(101).clip(upper=101))
    dw = daily[daily.appid.isin(uni)].copy()
    dw["week_start"] = dw.date - pd.to_timedelta((dw.date.dt.day_of_week - 1) % 7, unit="D")
    wk = dw.groupby(["appid", "week_start"]).agg(
        n_price_days=("price_observed", "sum"), on_discount_any=("on_discount", "any"),
        share_days_disc=("on_discount", "mean"), max_depth=("discount", "max"),
        list_price=("list_price", "mean")).reset_index()
    first_day = dw[dw.date == dw.week_start][["appid", "week_start", "on_discount", "discount"]].rename(
        columns={"on_discount": "on_discount_week_start", "discount": "depth_week_start"})
    gw = gw.merge(wk, on=["appid", "week_start"], how="left").merge(first_day, on=["appid", "week_start"], how="left")
    gw["in_mendeley"] = gw.appid.isin(men)
    log("game_week: %d rows, %d games, %d weeks" % (len(gw), len(uni), len(weeks)))

    # ---- write
    daily.to_parquet(targets[0], index=False)
    sp.to_parquet(targets[1], index=False)
    gm.to_parquet(targets[3], index=False)
    gw.to_parquet(targets[4], index=False)
    if not a.test:
        json.dump(cov, open(os.path.join(a.itad, "history_coverage.json"), "w"), indent=1)
        ev.to_csv(os.path.join(a.itad, "event_counts_by_year.csv"))
    else:
        ev.to_csv(os.path.join(P, "event_counts_by_year.csv"))
    R.update({"convention": conv, "last_full_day": str(end.date()), "windows": w_info,
              "game_day_rows": int(len(daily)), "spells": int(len(sp)), "game_month_rows": int(len(gm)),
              "game_week_rows": int(len(gw))})
    json.dump(R, open(os.path.join(a.itad if not a.test else P, "build_report.json"), "w"), indent=1, default=str)
    log("event counts (clean, not left-censored):\n%s" % ev.to_string())
    log("done")


if __name__ == "__main__":
    main()
