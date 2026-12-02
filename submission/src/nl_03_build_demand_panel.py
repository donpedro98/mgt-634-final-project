"""NESTED_LOGIT_RUNBOOK.md P3: the 2019-2026 demand panel for N1-N3.

Writes output/nested_logit/panel/demand_month.parquet (ITAD-derived prices: excluded from submission, rule L7)
plus panel/spells.parquet (the ITAD spells in the column layout nl_01 reads) and panel_checks.json.

Inputs (read-only): output/itad/panels/{game_month_itad, spells_itad}.parquet, sale_windows_itad.csv;
output/nested_logit/games_nests.parquet (P2); output/panels_v2/games.parquet and game_month.parquet (check);
output/itad/cooldown/groups.csv (X7 constrained games); review histograms in both scratch folders.

Rows: game-months 2019-01..2026-10 with >= 15 observed price days, price > 0, age >= 0 (when known).
Samples (flag columns): in_mendeley; in_wide = all paid games with a nest and no P2 exclusion.
Sample-specific columns end in _mendeley or _wide; nl_01 --use-suffix maps them to Iteration 1's names.

Copied code (rule L2): reviews parser from 23_itad_event_studies.py load_reviews (lines 634-646), extended to keep
up/down votes; running review totals and rival instruments from 02_build_panels.py (lines 421-470).

Example:
  sbatch --job-name=nl_p3 --mem=32G --time=01:00:00 run_py.sbatch nl_03_build_demand_panel.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

# Valve "Steam Year in Review" monthly active users. 2019, 2020: Iteration 1 (D6). 2021: 132M (Steam Year in
# Review 2021, March 2022; PC Gamer, "Steam had 69 million daily users in 2021"). No official MAU published for
# 2022-2026 (checked 20 Nov 2026): 132M carried forward and flagged (market_size_flag).
MAU = {2019: 95.0e6, 2020: 120.4e6, 2021: 132.0e6}
MAU_CARRY = 132.0e6
POST = "2022-04"                  # z_constrained_post: months from Apr 2022 (cool-down change 28 Mar 2022, X7)
MONTH_LO, MONTH_HI = "2019-01", "2026-10"
MIN_PRICE_DAYS = 15
T0 = time.time()


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


def load_reviews(dirs, ids):
    """23_itad_event_studies.py load_reviews, keeping up and down votes (needed for cum_score_prev)."""
    rows = []
    for a in ids:
        for d in dirs:
            p = os.path.join(d, "%d.json" % a)
            if os.path.exists(p):
                r = json.load(open(p)).get("results", {})
                for x in r.get("rollups", []):
                    ts = pd.Timestamp(x["date"], unit="s", tz="UTC").tz_localize(None).to_period("M")
                    rows.append((a, str(ts), x["recommendations_up"], x["recommendations_down"]))
                break
    rv = pd.DataFrame(rows, columns=["appid", "month", "q_up", "q_down"])
    return rv.groupby(["appid", "month"], as_index=False)[["q_up", "q_down"]].sum()


def rivals(gm, nest_col, sfx, in_col):
    """02_build_panels.py lines 452-469: rival = another publisher's game in the same nest and month, within the sample."""
    d = gm[gm[in_col]].copy()
    d["pubkey"] = d.publisher.fillna("__nopub_" + d.appid.astype(str))
    d["disc_any"] = (d.share_days_disc > 0).astype(int)
    d["one"] = 1
    d["score_ok"] = d.cum_score_prev.notna().astype(int)
    d["score0"] = d.cum_score_prev.fillna(0)
    d["age_ok"] = d.age_months.notna().astype(int)
    d["age0"] = d.age_months.astype(float).fillna(0)
    cols = ["one", "disc_any", "score0", "score_ok", "age0", "age_ok"]
    nt = d.groupby([nest_col, "month"])[cols].transform("sum")
    pt = d.groupby([nest_col, "month", "pubkey"])[cols].transform("sum")
    rv_ = nt - pt
    out = pd.DataFrame(index=d.index)
    out["n_rivals_" + sfx] = rv_.one.astype(int)
    out["n_rivals_disc_" + sfx] = rv_.disc_any.astype(int)
    out["rival_score_sum_" + sfx] = rv_.score0
    out["rival_score_mean_" + sfx] = rv_.score0 / rv_.score_ok.where(rv_.score_ok > 0)
    out["rival_age_mean_" + sfx] = rv_.age0 / rv_.age_ok.where(rv_.age_ok > 0)
    return out


def within_share(gm, nest_col, in_col):
    """s(j|g,t) over games of the sample in the same nest and month with q > 0 (ln undefined at zero)."""
    ok = gm[in_col] & (gm.q_reviews > 0) & gm[nest_col].notna()
    s = pd.Series(np.nan, index=gm.index)
    tot = gm[ok].groupby([nest_col, "month"]).q_reviews.transform("sum")
    s[ok] = gm.loc[ok, "q_reviews"] / tot
    return s


def entry(gm, games, nest_col, in_col):
    """z_entry_t: sample games in the nest released in month t; z_entry_6m: released in t-6..t-1."""
    g = games[games[in_col] & games.release_date.notna()].copy()
    g["rm"] = g.release_date.dt.to_period("M")
    cnt = g.groupby([nest_col, "rm"]).size()
    months = pd.period_range("2018-06", MONTH_HI, freq="M")
    nests = sorted(gm[nest_col].dropna().unique())
    full = cnt.reindex(pd.MultiIndex.from_product([nests, months], names=[nest_col, "rm"]), fill_value=0)
    t = full.unstack(nest_col)
    e6 = t.shift(1).rolling(6, min_periods=6).sum()
    t.index, e6.index = t.index.astype(str), e6.index.astype(str)
    z = pd.DataFrame({"z_t": t.stack(), "z_6": e6.stack()}).rename_axis(["month", nest_col]).reset_index()
    m = gm[["month", nest_col]].merge(z, on=["month", nest_col], how="left")
    m.index = gm.index
    return m.z_t.where(gm[in_col]), m.z_6.where(gm[in_col])


def rivals_constrained_post(gm, nest_col, in_col):
    """Share of the nest's other sample games (same month) that are constrained, x post."""
    d = gm[gm[in_col]]
    n = d.groupby([nest_col, "month"]).appid.transform("size")
    c = d.groupby([nest_col, "month"]).constrained.transform("sum")
    share = (c - d.constrained) / (n - 1).where(n > 1)
    return (share * (d.month >= POST)).reindex(gm.index)


def fest_flag(gm, nest_col, in_col):
    """Nest-months outside platform windows where the share of the nest's games with a discount day is
    >= max(0.30, 2.5 x the nest's median share) (N3 variant 3)."""
    d = gm[gm[in_col]]
    sh = d.assign(disc=(d.share_days_disc > 0)).groupby([nest_col, "month"]).disc.mean().rename("share").reset_index()
    sale = d.groupby("month").sale_days_in_month.first()
    sh["platform"] = sh.month.map(sale) > 0
    med = sh.groupby(nest_col).share.transform("median")
    sh["fest"] = (~sh.platform) & (sh.share >= np.maximum(0.30, 2.5 * med))
    f = d[[nest_col, "month"]].merge(sh[[nest_col, "month", "fest"]], how="left", on=[nest_col, "month"]).fest
    f.index = d.index
    return f.reindex(gm.index), sh


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--itad", default="output/itad")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--nests-file", default="output/nested_logit/games_nests.parquet")
    ap.add_argument("--nest-col", default="nest_genre", help="column of games_nests used as the genre nest (P2 decision)")
    ap.add_argument("--out", default="output/nested_logit/panel")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "demand_month.parquet")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(a.out, exist_ok=True)
    C = {"nest_col_for_genre": a.nest_col, "min_price_days": MIN_PRICE_DAYS, "months": [MONTH_LO, MONTH_HI]}
    P = os.path.join(a.itad, "panels")

    # ---- base: ITAD game-months
    gm = pd.read_parquet(os.path.join(P, "game_month_itad.parquet"),
                         columns=["appid", "month", "price_avg", "list_price", "share_days_disc", "max_depth", "n_price_days"])
    gm = gm[(gm.month >= MONTH_LO) & (gm.month <= MONTH_HI)]
    C["rows_itad_2019_2026"] = int(len(gm))
    gm = gm[(gm.n_price_days >= MIN_PRICE_DAYS) & (gm.price_avg > 0)].copy()
    C["rows_after_price_filter"] = int(len(gm))

    # ---- games, nests, release dates, publishers
    games = pd.read_parquet(a.nests_file)
    games["genre_nest"] = games[a.nest_col]
    games["in_mendeley"] = games.source == "mendeley"
    games["in_wide"] = games.exclude_reason.isna() & games.genre_nest.notna()
    gm = gm.merge(games[["appid", "genre_nest", "nest_tag", "publisher", "release_date", "in_mendeley", "in_wide"]],
                  on="appid", how="inner")
    ms = pd.PeriodIndex(gm.month, freq="M").start_time
    rd = pd.to_datetime(gm.release_date)
    gm["age_months"] = ((ms.year - rd.dt.year) * 12 + (ms.month - rd.dt.month)).astype("Int64")
    C["rows_age_negative_dropped"] = int((gm.age_months < 0).sum())
    gm = gm[~(gm.age_months < 0).fillna(False)].copy()

    # ---- reviews (copied parser; check vs X6's parser output is identical by construction of q = up + down)
    raw = os.path.expanduser(a.data)
    dirs = [os.path.join(raw, "steam", "review_histograms"), os.path.join(raw, "steam", "review_histograms_2026-11-20")]
    rv = load_reviews(dirs, sorted(gm.appid.unique()))
    have = set(rv.appid)
    C["games_with_histograms"] = len(have)
    C["games_without_histograms"] = int(gm.appid.nunique() - len(have & set(gm.appid)))
    gm = gm.merge(rv, on=["appid", "month"], how="left")
    hv = gm.appid.isin(have)
    gm.loc[hv, ["q_up", "q_down"]] = gm.loc[hv, ["q_up", "q_down"]].fillna(0)
    gm["q_reviews"] = gm.q_up + gm.q_down
    rv = rv.sort_values(["appid", "month"])
    rv["cu"] = rv.groupby("appid").q_up.cumsum()
    rv["ca"] = rv.groupby("appid").q_up.cumsum() + rv.groupby("appid").q_down.cumsum()
    # totals strictly before the month (02_build_panels.py: searchsorted side="left", k - 1): a rollup in month r
    # counts for months >= r + 1. Integer month keys for merge_asof.
    key = pd.DataFrame({"appid": gm.appid.to_numpy(), "mk": pd.PeriodIndex(gm.month, freq="M").asi8}, index=gm.index)
    key = key.reset_index().sort_values("mk")
    rvk = pd.DataFrame({"appid": rv.appid.to_numpy(), "mk": pd.PeriodIndex(rv.month, freq="M").asi8 + 1,
                        "cu": rv.cu.to_numpy(), "ca": rv.ca.to_numpy()}).sort_values("mk")
    m = pd.merge_asof(key, rvk, on="mk", by="appid", direction="backward").set_index("index").reindex(gm.index)
    gm["cum_up_prev"] = m.cu.fillna(0).where(hv)
    gm["cum_all_prev"] = m.ca.fillna(0).where(hv)
    gm["cum_score_prev"] = gm.cum_up_prev / gm.cum_all_prev.where(gm.cum_all_prev > 0)

    # ---- sale calendar, market size, constrained group
    wins = pd.read_csv(os.path.join(P, "sale_windows_itad.csv"), parse_dates=["start", "end"])
    sd = pd.Series(1, index=pd.DatetimeIndex(sorted(set().union(*[set(pd.date_range(r.start, r.end)) for r in wins.itertuples()]))))
    sdm = sd.groupby(sd.index.to_period("M")).sum()
    sdm.index = sdm.index.astype(str)
    gm["sale_days_in_month"] = gm.month.map(sdm).fillna(0).astype(int)
    yr = gm.month.str.slice(0, 4).astype(int)
    gm["market_size"] = yr.map(MAU).fillna(MAU_CARRY)
    gm["market_size_flag"] = np.where(yr.isin(list(MAU)), "valve_yir", "carried_forward_2021")
    grp = pd.read_csv(os.path.join(a.itad, "cooldown", "groups.csv"))
    gm["constrained"] = gm.appid.isin(set(grp.loc[grp.constrained.astype(bool), "appid"]))
    gm["z_constrained_post"] = (gm.constrained & (gm.month >= POST)).astype(float)
    C["constrained_games_in_panel"] = int(gm.loc[gm.constrained, "appid"].nunique())

    # ---- event flags (N3)
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    cs = sp[sp.custom & sp.clean & ~sp.left_censored].assign(month=lambda s: s.start.dt.to_period("M").astype(str))
    gm["custom_start"] = pd.MultiIndex.from_frame(gm[["appid", "month"]]).isin(pd.MultiIndex.from_frame(cs[["appid", "month"]]))
    gm["platform_overlap"] = gm.sale_days_in_month > 0

    # ---- sample-specific columns
    samples = [("mendeley", "in_mendeley", [("genre_nest", "genre"), ("nest_tag", "tag")]),
               ("wide", "in_wide", [("genre_nest", "genre")])]
    for smp, in_col, nests in samples:
        for nc, sfx in nests:
            r = rivals(gm, nc, sfx, in_col)
            for c in r.columns:
                gm["%s_%s" % (c, smp)] = r[c].reindex(gm.index)
            gm["s_jg_%s_%s" % (sfx, smp)] = within_share(gm, nc, in_col)
            zt, z6 = entry(gm, games, nc, in_col)
            gm["z_entry_t_%s_%s" % (sfx, smp)] = zt
            gm["z_entry_6m_%s_%s" % (sfx, smp)] = z6
            gm["z_rivals_constrained_post_%s_%s" % (sfx, smp)] = rivals_constrained_post(gm, nc, in_col)
            ff, sh = fest_flag(gm, nc, in_col)
            gm["genre_fest_flag_%s_%s" % (sfx, smp)] = ff
            sh.to_csv(os.path.join(a.out, "nest_discount_share_%s_%s.csv" % (sfx, smp)), index=False)
    gm = gm.rename(columns={"genre_nest": "nest_genre"})
    gm["month"] = gm.month.astype(str)

    # ---- checks
    assert not gm.duplicated(["appid", "month"]).any(), "duplicate (appid, month)"
    for smp, in_col, nests in samples:
        d = gm[gm[in_col]]
        C["rows_%s" % smp] = int(len(d))
        C["games_%s" % smp] = int(d.appid.nunique())
        C["rows_by_year_%s" % smp] = {k: int(v) for k, v in d.month.str.slice(0, 4).value_counts().sort_index().items()}
        z = d.q_reviews == 0
        C["zero_review_share_%s" % smp] = round(float(z.mean()), 4)
        C["zero_review_share_by_year_%s" % smp] = {k: round(float(v), 4) for k, v in z.groupby(d.month.str.slice(0, 4)).mean().items()}
        C["no_histogram_rows_%s" % smp] = int(d.q_reviews.isna().sum())
        for nc, sfx in nests:
            s = gm.loc[gm[in_col], "s_jg_%s_%s" % (sfx, smp)]
            tot = s.groupby([gm.loc[gm[in_col], "nest_genre" if nc == "genre_nest" else nc], gm.loc[gm[in_col], "month"]]).sum()
            C["s_jg_sum_max_abs_dev_from_1_%s_%s" % (sfx, smp)] = float((tot[tot > 0] - 1).abs().max())
            C["fest_nest_months_%s_%s" % (sfx, smp)] = int(gm.loc[gm[in_col], "genre_fest_flag_%s_%s" % (sfx, smp)].fillna(False).groupby(
                [gm.loc[gm[in_col], "nest_genre" if nc == "genre_nest" else nc], gm.loc[gm[in_col], "month"]]).first().sum())
    # Mendeley 2019-05..2020-07 slice vs Iteration 1's panel
    old = pd.read_parquet(os.path.join(a.panels, "game_month.parquet"))
    mm = gm[gm.in_mendeley].merge(old, on=["appid", "month"], suffixes=("", "_i1"))
    C["slice_rows_matched"] = int(len(mm))
    C["slice_rows_iteration1"] = int(len(old))
    C["slice_corr"] = {c: round(float(mm[c].astype(float).corr(mm[c + "_i1"].astype(float))), 4)
                       for c in ["price_avg", "list_price", "share_days_disc", "max_depth", "q_reviews", "cum_score_prev",
                                 "age_months", "sale_days_in_month"]}
    C["slice_corr"].update({c: round(float(mm[c + "_mendeley"].astype(float).corr(mm[c].astype(float))), 4)
                            for c in ["n_rivals_genre", "n_rivals_disc_genre", "rival_score_sum_genre", "n_rivals_tag"]})
    C["slice_q_reviews_identical_share"] = round(float((mm.q_reviews == mm.q_reviews_i1).mean()), 4)
    C["slice_nest_genre_identical_share"] = round(float((mm.nest_genre == mm.nest_genre_i1).mean()), 4)

    # spells for nl_01's typical-depth instrument (ITAD spells, all spells as in Iteration 1)
    sp[["appid", "start", "depth"]].to_parquet(os.path.join(a.out, "spells.parquet"), index=False)
    gm.to_parquet(os.path.join(a.out, "demand_month.parquet"), index=False)
    json.dump(C, open(os.path.join(os.path.dirname(a.out.rstrip("/")), "panel_checks.json"), "w"), indent=1, default=str)
    log(json.dumps(C, indent=1, default=str))
    log("done: %d rows, %d columns" % gm.shape)


if __name__ == "__main__":
    main()
