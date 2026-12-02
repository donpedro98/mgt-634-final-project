"""Phase 2: build the analysis panels for the Steam discount project (MGT 634 final project).

Turns the raw downloads from 01_download.py into tidy panels (runbook section 3):
  game_day.parquet      one row per game x day, 2019-04-07 .. 2020-08-12 (full grid)
  game_month.parquet    one row per game x month, 2019-05 .. 2020-07, with rival instruments
  spells.parquet        one row per discount spell
  players_daily.parquet daily player mean/max from 2019-03-01 (event-study pre-periods)
  sale_windows.csv      the platform-wide sale windows
  cooldown_gaps.csv     gaps between custom discounts (evidence for the cool-down rule)
  data_dictionary.md    every column documented
  build_report.json     checks, counts and missing-data numbers

Usage (as a Slurm job, see 02_build_panels.sbatch):
  python -I 02_build_panels.py --raw /gpfs/scratch60/$USER/steam_data --out output/panels
Refuses to overwrite: if any output file already exists, pass a new --out (e.g. output/panels_v2).
"""
import argparse
import glob
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import pyarrow.csv as pacsv

# ---------------------------------------------------------------- settings (each logged in DECISIONS.md)
COOLDOWN_DAYS = 42            # pre-March-2022 Steam rule (6 weeks); CHECKPOINT A confirms or drops it
PLAYER_START = "2019-03-01"   # leaves room for event-study pre-periods
PLAYER_END = "2020-08-31"
MONTHS = pd.period_range("2019-05", "2020-07", freq="M")   # full months only
NESTS = ["Action", "Adventure", "Indie", "Casual", "RPG", "Strategy", "Simulation"]
# Steam monthly active users, Valve's Year in Review posts (2019: 95M; 2020: 120.4M)
MAU = {2019: 95.0e6, 2020: 120.4e6}
# Checkpoint A sample rule (team, 18 Nov 2026): drop DLC / mods and games released on or after 2019-05-01
DROP_TYPES = {"dlc", "mod"}
RELEASED_BEFORE = "2019-05-01"
PILOT_WINDOWS = [("2019-06-25", "2019-07-08"), ("2019-10-28", "2019-10-31"), ("2019-11-26", "2019-12-02"),
                 ("2019-12-19", "2020-01-01"), ("2020-01-23", "2020-01-26"), ("2020-06-25", "2020-07-08")]
PILOT = dict(price_games=1512, price_days=494, share_game_days_discounted=0.159, spells=13297, depth_median=70.0)

R = {}   # build report
T0 = time.time()


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


def appid_of(path):
    return int(os.path.splitext(os.path.basename(path))[0])


# ---------------------------------------------------------------- prices
def load_prices(raw):
    files = sorted(glob.glob(os.path.join(raw, "mendeley", "PriceHistory", "**", "*.csv"), recursive=True))
    parts = []
    for f in files:
        d = pd.read_csv(f)
        d["appid"] = appid_of(f)
        parts.append(d)
    pr = pd.concat(parts, ignore_index=True)
    pr["Date"] = pd.to_datetime(pr["Date"])
    R["price_files"] = len(files)
    R["price_rows"] = int(len(pr))
    R["price_duplicate_rows"] = int(pr.duplicated(["appid", "Date"]).sum())
    pr = pr.drop_duplicates(["appid", "Date"], keep="first")
    R["price_err_final_gt_initial"] = int((pr.Finalprice > pr.Initialprice + 1e-9).sum())
    R["price_err_discount_gt_100"] = int((pr.Discount > 100).sum())
    R["price_err_discount_negative"] = int((pr.Discount < 0).sum())
    pr["data_error"] = (pr.Finalprice > pr.Initialprice + 1e-9) | (pr.Discount > 100) | (pr.Discount < 0)
    pr["discount"] = pr["Discount"].clip(lower=0)          # same as the pilot
    pr["on_discount"] = pr["discount"] > 0
    return pr.sort_values(["appid", "Date"]).reset_index(drop=True)


def find_sale_windows(pr):
    """Pilot rule: share discounted >= max(0.30, 2.5 x median daily share); runs with end - start >= 2 days."""
    daily = pr.groupby("Date").on_discount.mean().rename("share").to_frame()
    base = float(daily.share.median())
    thr = max(0.30, 2.5 * base)
    daily["sale"] = daily.share >= thr
    runs = (daily.sale != daily.sale.shift()).cumsum()
    w = (daily[daily.sale].groupby(runs[daily.sale])
         .agg(start=("share", lambda s: s.index.min()), end=("share", lambda s: s.index.max()),
              peak_share=("share", "max")).reset_index(drop=True))
    R["sale_runs_before_length_filter"] = int(len(w))
    w = w[(w.end - w.start).dt.days >= 2].reset_index(drop=True)
    w["days"] = (w.end - w.start).dt.days + 1
    w.insert(0, "sale_window_id", np.arange(1, len(w) + 1))
    names = {(6, 2019): "Summer 2019", (10, 2019): "Halloween 2019", (11, 2019): "Autumn 2019",
             (12, 2019): "Winter 2019", (1, 2020): "Lunar New Year 2020", (6, 2020): "Summer 2020"}
    w["name"] = [names.get((s.month, s.year), "") for s in w.start]
    R["median_daily_share_discounted"] = round(base, 4)
    R["sale_threshold"] = round(thr, 4)
    found = [(str(a.date()), str(b.date())) for a, b in zip(w.start, w.end)]
    R["sale_windows_found"] = found
    R["sale_windows_match_pilot"] = found == PILOT_WINDOWS
    assert found == PILOT_WINDOWS, "sale windows differ from the pilot's 6: %s" % found
    return w, daily


def build_spells(pr, wins):
    """Spells = runs of consecutive observed rows with on_discount (pilot rule: missing days do not split a spell)."""
    pr["spell_run"] = (pr.on_discount != pr.groupby("appid").on_discount.shift()).cumsum()
    sp = (pr[pr.on_discount].groupby(["appid", "spell_run"])
          .agg(start=("Date", "min"), end=("Date", "max"), depth=("discount", "max"),
               list_price=("Initialprice", "first"), n_obs_days=("Date", "size")).reset_index())
    sp["days"] = (sp.end - sp.start).dt.days + 1
    sale_day = set()
    for r in wins.itertuples():
        sale_day.update(pd.date_range(r.start, r.end))
    sp["starts_in_sale"] = sp.start.isin(sale_day)
    sp["touches_sale_pilot"] = sp.start.isin(sale_day) | sp.end.isin(sale_day)   # pilot's definition
    ov = np.zeros(len(sp), bool)
    for r in wins.itertuples():
        ov |= (sp.start <= r.end).values & (sp.end >= r.start).values
    sp["overlaps_sale"] = ov
    sp["custom"] = ~sp.overlaps_sale          # publisher-timed (non-platform) discount
    sp = sp.sort_values(["appid", "start"]).reset_index(drop=True)
    sp.insert(0, "spell_id", np.arange(1, len(sp) + 1))
    # clean event: no discount in the previous 14 days, and those 14 days are observed
    first_day = pr.groupby("appid").Date.min()
    prev_end = sp.groupby("appid").end.shift()
    sp["days_since_prev_spell"] = (sp.start - prev_end).dt.days - 1        # discount-free days in between
    obs = pr.set_index(["appid", "Date"]).index
    pre_obs = np.array([sum((a, s - pd.Timedelta(days=k)) in obs for k in range(1, 15))
                        for a, s in zip(sp.appid, sp.start)])
    sp["pre14_observed_days"] = pre_obs
    no_prev = prev_end.isna() | (sp.days_since_prev_spell >= 14)
    sp["clean"] = no_prev & (pre_obs == 14)
    sp["clean_pilot"] = no_prev                  # pilot did not require the 14 days to be observed
    sp["left_censored"] = sp.start == sp.appid.map(first_day)
    pr["spell_id"] = pr.spell_run.map(sp.set_index("spell_run").spell_id).where(pr.on_discount).astype("Int64")
    pr.drop(columns="spell_run", inplace=True)
    return sp.drop(columns="spell_run")


def cooldown_evidence(sp):
    """Gaps (discount-free days) between the end of a custom spell and the start of the next spell."""
    rows = []
    for a, g in sp.groupby("appid"):
        g = g.sort_values("start")
        for prev, nxt in zip(g.itertuples(), g.iloc[1:].itertuples()):
            if prev.custom:
                rows.append(dict(appid=a, prev_end=prev.end, next_start=nxt.start,
                                 gap_days=(nxt.start - prev.end).days - 1, next_custom=nxt.custom))
    gp = pd.DataFrame(rows)
    out = {}
    for lab, sub in [("next_custom", gp[gp.next_custom]), ("next_platform", gp[~gp.next_custom])]:
        g = sub.gap_days
        out[lab] = dict(n=int(len(g)), share_lt_14=round(float((g < 14).mean()), 4),
                        share_lt_28=round(float((g < 28).mean()), 4), share_lt_42=round(float((g < 42).mean()), 4),
                        p01=float(g.quantile(.01)), p05=float(g.quantile(.05)), median=float(g.median()))
    R["cooldown_gap_evidence"] = out
    return gp


def cooldown_flags(grid, sp):
    """cooldown_eligible on day d: last custom spell ended >= COOLDOWN_DAYS before d.
    Before any custom spell is observed: eligible once COOLDOWN_DAYS have passed since the game's first price day
    (otherwise unknown -> NaN, because a custom discount may have ended just before the data start)."""
    cs = sp[sp.custom][["appid", "end"]].rename(columns={"end": "last_custom_end"}).sort_values("last_custom_end")
    g = grid[["appid", "date"]].reset_index().sort_values("date")
    # last custom spell that ended strictly before day d
    cs["key"] = cs.last_custom_end + pd.Timedelta(days=1)
    g = pd.merge_asof(g, cs[["appid", "key", "last_custom_end"]].sort_values("key"), left_on="date", right_on="key",
                      by="appid", direction="backward")
    since = (g.date - g.last_custom_end).dt.days
    first = grid.groupby("appid").first_price_date.first()
    since_start = (g.date - g.appid.map(first)).dt.days
    elig = pd.Series(np.nan, index=g.index)
    has = g.last_custom_end.notna()
    elig[has] = (since[has] >= COOLDOWN_DAYS).astype(float)
    elig[~has & (since_start >= COOLDOWN_DAYS)] = 1.0
    g["cooldown_eligible"] = elig.values
    return g.set_index("index").cooldown_eligible.reindex(grid.index)


# ---------------------------------------------------------------- players
def load_players(raw, keep_ids, cache):
    if os.path.exists(cache):
        log("players: reusing cache %s" % cache)
        return pd.read_parquet(cache)
    parts, miss = [], []
    for part, per_day in [("PlayerCountHistoryPart1", 288), ("PlayerCountHistoryPart2", 24)]:
        files = sorted(glob.glob(os.path.join(raw, "mendeley", part, "**", "*.csv"), recursive=True))
        R["%s_files" % part] = len(files)
        used = 0
        for i, f in enumerate(files):
            a = appid_of(f)
            if a not in keep_ids:
                continue
            t = pacsv.read_csv(f, convert_options=pacsv.ConvertOptions(
                column_types={"Time": "string", "Playercount": "float64"})).to_pandas()
            t = t[(t.Time >= PLAYER_START) & (t.Time < "2020-09-01")]
            if t.empty:
                continue
            t["date"] = pd.to_datetime(t.Time.str.slice(0, 10))
            d = t.groupby("date").Playercount.agg(players_mean="mean", players_max="max", n_obs="size").reset_index()
            d["appid"] = a
            d["player_source"] = "part1_5min" if per_day == 288 else "part2_hourly"
            d["obs_per_day_expected"] = per_day
            parts.append(d)
            used += 1
            if (i + 1) % 200 == 0:
                log("players: %s %d/%d files" % (part, i + 1, len(files)))
        R["%s_paid_games_used" % part] = used
    pl = pd.concat(parts, ignore_index=True)
    dup = pl.duplicated(["appid", "date"]).sum()
    R["players_games_in_both_parts"] = int(pl.groupby("appid").player_source.nunique().gt(1).sum())
    if dup:   # a game in both parts: keep the 5-minute series
        pl = pl.sort_values("obs_per_day_expected", ascending=False).drop_duplicates(["appid", "date"])
    pl = pl.sort_values(["appid", "date"]).reset_index(drop=True)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    pl.to_parquet(cache, index=False)
    return pl


# ---------------------------------------------------------------- metadata
def read_ragged(path):
    rows = []
    with open(path, encoding="cp1252") as fh:
        for line in fh:
            parts = [p.strip() for p in line.rstrip("\r\n").split(",")]
            if parts and parts[0].isdigit():
                rows.append((int(parts[0]), [p for p in parts[1:] if p]))
    return dict(rows)


def load_meta(raw, ids):
    m = os.path.join(raw, "mendeley")
    info = pd.read_csv(os.path.join(m, "applicationInformation.csv"), encoding="cp1252")
    info = info.drop_duplicates("appid").set_index("appid")
    genres = read_ragged(os.path.join(m, "applicationGenres.csv"))
    pubs = read_ragged(os.path.join(m, "applicationPublishers.csv"))
    tags = read_ragged(os.path.join(m, "applicationTags.csv"))
    rows = []
    n_ad_ok = 0
    for a in ids:
        ad = {}
        p = os.path.join(raw, "steam", "appdetails", "%d.json" % a)
        if os.path.exists(p):
            j = json.load(open(p)).get(str(a), {})
            if j.get("success"):
                ad = j.get("data", {})
                n_ad_ok += 1
        g_m = genres.get(a, [])
        g_ad = [x["description"] for x in ad.get("genres", [])]
        g_list, g_src = (g_m, "mendeley") if g_m else ((g_ad, "appdetails") if g_ad else ([], "none"))
        nest_genre = next((x for x in g_list if x in NESTS), "Other")
        tg = tags.get(a, [])
        nest_tag = next((x for x in tg if x in NESTS), "Other")      # user tags are ordered by votes
        pub_m = pubs.get(a, [])
        pub_ad = ad.get("publishers", [])
        pub, pub_src = (pub_m[0], "mendeley") if pub_m else ((pub_ad[0], "appdetails") if pub_ad and pub_ad[0] else (None, "none"))
        rd_m = pd.to_datetime(info.releasedate.get(a), format="%d-%b-%y", errors="coerce") if a in info.index else pd.NaT
        rd_ad = pd.to_datetime(ad.get("release_date", {}).get("date"), format="mixed", errors="coerce") if ad else pd.NaT
        rd, rd_src = (rd_m, "mendeley") if pd.notna(rd_m) else ((rd_ad, "appdetails") if pd.notna(rd_ad) else (pd.NaT, "none"))
        mc = ad.get("metacritic", {}).get("score") if ad else None
        rows.append(dict(appid=a, name=info["name"].get(a) if a in info.index else ad.get("name"),
                         type=(info["type"].get(a) if a in info.index and pd.notna(info["type"].get(a)) else ad.get("type")),
                         freetoplay=info["freetoplay"].get(a) if a in info.index else None,
                         genres="|".join(g_list), genre_source=g_src, nest_genre=nest_genre, nest_tag=nest_tag,
                         nest_first_listed=(g_list[0] if g_list else None),
                         publisher=pub, publisher_source=pub_src, release_date=rd, release_source=rd_src,
                         metacritic=mc, appdetails_ok=bool(ad), tags="|".join(tags.get(a, [])[:20])))
    md = pd.DataFrame(rows)
    R["meta_games"] = int(len(md))
    R["meta_appdetails_ok"] = n_ad_ok
    for c in ["genre_source", "publisher_source", "release_source", "nest_genre", "nest_tag"]:
        R["meta_%s_counts" % c] = {str(k): int(v) for k, v in md[c].value_counts(dropna=False).items()}
    R["meta_first_listed_genre_counts"] = {str(k): int(v) for k, v in md.nest_first_listed.value_counts(dropna=False).head(12).items()}
    gl = [genres.get(a, []) for a in ids]
    R["meta_genre_lists_alphabetical_share"] = round(float(np.mean([x == sorted(x) for x in gl if len(x) > 1])), 3)
    R["meta_has_indie_genre"] = int(sum("Indie" in x for x in gl))
    R["meta_types"] = {str(k): int(v) for k, v in md.type.value_counts(dropna=False).items()}
    R["meta_nest_genre_x_tag"] = {"%s|%s" % k: int(v) for k, v in md.groupby(["nest_genre", "nest_tag"]).size().items()}
    R["meta_freetoplay_flag_counts"] = {str(k): int(v) for k, v in md.freetoplay.value_counts(dropna=False).items()}
    return md


# ---------------------------------------------------------------- reviews
def load_reviews(raw, ids):
    rows, bad_type, bad_date, missing = [], 0, 0, []
    for a in ids:
        p = os.path.join(raw, "steam", "review_histograms", "%d.json" % a)
        if not os.path.exists(p):
            missing.append(a)
            continue
        r = json.load(open(p)).get("results", {})
        if r.get("rollup_type") != "month":
            bad_type += 1
        for x in r.get("rollups", []):
            ts = pd.Timestamp(x["date"], unit="s", tz="UTC")
            if not (ts.day == 1 and ts.hour == 0 and ts.minute == 0):
                bad_date += 1
            rows.append((a, ts.tz_localize(None).to_period("M"), x["recommendations_up"], x["recommendations_down"]))
    rv = pd.DataFrame(rows, columns=["appid", "month", "q_up", "q_down"])
    R["reviews_games"] = int(rv.appid.nunique())
    R["reviews_missing_files"] = missing
    R["reviews_rollup_type_not_month"] = bad_type
    R["reviews_dates_not_month_start"] = bad_date
    R["reviews_duplicate_months"] = int(rv.duplicated(["appid", "month"]).sum())
    rv = rv.groupby(["appid", "month"], as_index=False)[["q_up", "q_down"]].sum()
    return rv


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--full-sample", action="store_true", help="keep all 1,512 games (the v1 panels); default applies the Checkpoint A sample rule")
    ap.add_argument("--player-cache", default=None, help="default: <raw>/derived/players_daily_from_%s.parquet" % PLAYER_START)
    a = ap.parse_args()
    out = a.out
    targets = ["game_day.parquet", "game_month.parquet", "spells.parquet", "players_daily.parquet",
               "games.parquet", "sale_windows.csv", "cooldown_gaps.csv", "data_dictionary.md", "build_report.json"]
    clash = [t for t in targets if os.path.exists(os.path.join(out, t))]
    if clash:
        sys.exit("refusing to overwrite %s in %s; pass a new --out (e.g. output/panels_v2)" % (clash, out))
    os.makedirs(out, exist_ok=True)
    R["run_started"] = time.strftime("%Y-%m-%d %H:%M:%S")
    R["settings"] = dict(COOLDOWN_DAYS=COOLDOWN_DAYS, PLAYER_START=PLAYER_START, months=[str(MONTHS[0]), str(MONTHS[-1])],
                         nests=NESTS, MAU=MAU, full_sample=a.full_sample, DROP_TYPES=sorted(DROP_TYPES),
                         RELEASED_BEFORE=RELEASED_BEFORE)

    # prices, sale windows, spells
    pr = load_prices(a.raw)
    ids = sorted(pr.appid.unique())
    log("prices: %d rows, %d games" % (len(pr), len(ids)))
    wins, daily = find_sale_windows(pr)
    sp = build_spells(pr, wins)
    gaps = cooldown_evidence(sp)
    log("spells: %d; sale windows: %d" % (len(sp), len(wins)))
    # pilot benchmarks are defined on all 1,512 games, so check them before the sample rule
    now = dict(price_games=len(ids), price_days=int(pr.Date.nunique()), share_game_days_discounted=round(float(pr.on_discount.mean()), 4),
               spells=int(len(sp)), depth_median=float(sp.depth.median()))
    R["vs_pilot"] = {k: dict(pilot=v, now=now[k], match=bool(abs(now[k] - v) < 0.0006 if isinstance(v, float) and v < 1 else now[k] == v))
                     for k, v in PILOT.items()}
    R["vs_pilot_all_match"] = all(v["match"] for v in R["vs_pilot"].values())

    # metadata and the sample rule
    md = load_meta(a.raw, ids)
    delisted = md[~md.appdetails_ok]
    R["delisted_41_missing_genre"] = int((delisted.genre_source == "none").sum())
    R["delisted_41_missing_release"] = int((delisted.release_source == "none").sum())
    R["delisted_41_missing_publisher"] = int((delisted.publisher_source == "none").sum())
    R["delisted_n"] = int(len(delisted))
    R["released_after_2019_05_01"] = int((md.release_date >= RELEASED_BEFORE).sum())
    R["release_date_missing"] = int(md.release_date.isna().sum())
    drop = md[md.type.isin(DROP_TYPES) | (md.release_date >= RELEASED_BEFORE)]
    if a.full_sample:
        drop = drop.iloc[0:0]
    R["sample_dropped"] = [dict(appid=int(r.appid), name=r.name, type=r.type, release_date=str(r.release_date)[:10])
                           for r in drop.itertuples()]
    keep = set(ids) - set(drop.appid)
    ids = sorted(keep)
    pr = pr[pr.appid.isin(keep)].reset_index(drop=True)
    sp = sp[sp.appid.isin(keep)].reset_index(drop=True)
    md = md[md.appid.isin(keep)].reset_index(drop=True)
    R["sample_games"] = len(ids)
    log("sample: %d games kept, %d dropped" % (len(ids), len(drop)))

    # full game x day grid over the price period
    days = pd.date_range(pr.Date.min(), pr.Date.max())
    grid = pd.MultiIndex.from_product([ids, days], names=["appid", "date"]).to_frame(index=False)
    p = pr.rename(columns={"Date": "date", "Initialprice": "list_price", "Finalprice": "final_price"})
    grid = grid.merge(p[["appid", "date", "list_price", "final_price", "discount", "on_discount", "data_error", "spell_id"]],
                      on=["appid", "date"], how="left")
    grid["on_discount"] = grid.on_discount.astype("boolean")
    grid["data_error"] = grid.data_error.astype("boolean")
    grid["price_observed"] = grid.list_price.notna()
    first = pr.groupby("appid").Date.min()
    last = pr.groupby("appid").Date.max()
    grid["first_price_date"] = grid.appid.map(first)
    inside = (grid.date >= grid.first_price_date) & (grid.date <= grid.appid.map(last))
    R["price_days_total"] = int(len(days))
    R["price_game_days_observed"] = int(grid.price_observed.sum())
    R["price_games_full_494_days"] = int(pr.groupby("appid").size().eq(len(days)).sum())
    R["price_missing_days_leading"] = int((grid.date < grid.first_price_date).sum())
    R["price_missing_days_trailing"] = int((grid.date > grid.appid.map(last)).sum())
    R["price_missing_days_internal"] = int((inside & ~grid.price_observed).sum())
    R["price_games_with_internal_gaps"] = int(grid[inside & ~grid.price_observed].appid.nunique())
    R["share_game_days_discounted_sample"] = round(float(pr.on_discount.mean()), 4)
    R["games_ever_discounted"] = int(pr.groupby("appid").on_discount.any().sum())

    # sale-window ids on the grid
    grid["sale_window_id"] = pd.array([pd.NA] * len(grid), dtype="Int64")
    for r in wins.itertuples():
        grid.loc[(grid.date >= r.start) & (grid.date <= r.end), "sale_window_id"] = r.sale_window_id
    grid["in_sale_window"] = grid.sale_window_id.notna()
    grid["cooldown_eligible"] = cooldown_flags(grid, sp)
    log("grid: %d rows" % len(grid))

    # players
    cache = a.player_cache or os.path.join(a.raw, "derived", "players_daily_from_%s.parquet" % PLAYER_START)
    pl = load_players(a.raw, set(ids), cache)
    pl = pl[pl.appid.isin(set(ids))].reset_index(drop=True)
    grid = grid.merge(pl[["appid", "date", "players_mean", "players_max", "n_obs", "player_source"]]
                      .rename(columns={"n_obs": "players_n_obs"}), on=["appid", "date"], how="left")
    pg = pl.groupby("appid")
    R["players_paid_games"] = int(pl.appid.nunique())
    R["players_by_source"] = {str(k): int(v) for k, v in pl.groupby("player_source").appid.nunique().items()}
    pdays = pd.date_range(PLAYER_START, pr.Date.max())
    have = pl[pl.date.isin(pdays)].groupby("appid").date.nunique()
    R["players_window"] = [str(pdays[0].date()), str(pdays[-1].date())]
    R["players_missing_days_total"] = int((len(pdays) - have).sum())
    R["players_games_missing_gt_10pct_days"] = int(((len(pdays) - have) / len(pdays) > 0.10).sum())
    R["players_day_obs_completeness_median"] = round(float((pl.n_obs / pl.obs_per_day_expected).median()), 3)
    R["players_days_lt_half_expected_obs"] = int((pl.n_obs < 0.5 * pl.obs_per_day_expected).sum())
    log("players: %d games" % pl.appid.nunique())

    # game x month
    pm = pr.assign(month=pr.Date.dt.to_period("M"))
    pm = pm[pm.month.isin(MONTHS)]
    gm = pm.groupby(["appid", "month"]).agg(
        price_avg=("Finalprice", "mean"), list_price=("Initialprice", "mean"),
        share_days_disc=("on_discount", "mean"), max_depth=("discount", "max"),
        n_price_days=("Date", "size")).reset_index()
    rv = load_reviews(a.raw, ids)
    rv = rv.sort_values(["appid", "month"])
    gm = gm.merge(rv[["appid", "month", "q_up", "q_down"]], on=["appid", "month"], how="left")
    gm[["q_up", "q_down"]] = gm[["q_up", "q_down"]].fillna(0).astype(int)
    gm["q_reviews"] = gm.q_up + gm.q_down
    # running totals up to the previous month (all history, including months with no reviews)
    prev = []
    for a_, g in rv.groupby("appid"):
        up, al = g.q_up.cumsum().values, (g.q_up + g.q_down).cumsum().values
        mo = g.month.values
        for m in MONTHS:
            k = np.searchsorted(mo, m, side="left")   # rollups strictly before m
            prev.append((a_, m, int(up[k - 1]) if k else 0, int(al[k - 1]) if k else 0))
    prev = pd.DataFrame(prev, columns=["appid", "month", "cum_up_prev", "cum_all_prev"])
    gm = gm.merge(prev, on=["appid", "month"], how="left")
    gm["cum_score_prev"] = np.where(gm.cum_all_prev > 0, gm.cum_up_prev / gm.cum_all_prev.where(gm.cum_all_prev > 0), np.nan)
    gm = gm.merge(md[["appid", "nest_genre", "nest_tag", "publisher", "release_date", "metacritic"]], on="appid", how="left")
    ms = gm.month.dt.start_time
    gm["age_months"] = ((ms.dt.year - gm.release_date.dt.year) * 12 + (ms.dt.month - gm.release_date.dt.month)).astype("Int64")
    sale_months = set()
    for r in wins.itertuples():
        sale_months.update(pd.date_range(r.start, r.end).to_period("M"))
    gm["in_sale_month"] = gm.month.isin(sale_months)
    sdays = pd.Series(1, index=pd.DatetimeIndex(sorted(set().union(*[set(pd.date_range(r.start, r.end)) for r in wins.itertuples()]))))
    gm["sale_days_in_month"] = gm.month.map(sdays.groupby(sdays.index.to_period("M")).sum()).fillna(0).astype(int)
    cd = grid.assign(month=grid.date.dt.to_period("M")).groupby(["appid", "month"]).cooldown_eligible.mean()
    gm = gm.merge(cd.rename("share_days_cooldown_eligible").reset_index(), on=["appid", "month"], how="left")
    gm["market_size"] = gm.month.dt.year.map(MAU)

    # rival instruments within nest x month, for each nest definition; rival = another publisher's game
    gm["pubkey"] = gm.publisher.fillna("__nopub_" + gm.appid.astype(str))   # no publisher: its own publisher
    gm["disc_any"] = (gm.share_days_disc > 0).astype(int)
    gm["one"] = 1
    gm["score_ok"] = gm.cum_score_prev.notna().astype(int)
    gm["score0"] = gm.cum_score_prev.fillna(0)
    gm["age_ok"] = gm.age_months.notna().astype(int)
    gm["age0"] = gm.age_months.fillna(0).astype(float)
    cols = ["one", "disc_any", "score0", "score_ok", "age0", "age_ok"]
    for nc, sfx in [("nest_genre", "genre"), ("nest_tag", "tag")]:
        nt = gm.groupby([nc, "month"])[cols].transform("sum")
        pt = gm.groupby([nc, "month", "pubkey"])[cols].transform("sum")
        rv_ = nt - pt
        gm["n_rivals_" + sfx] = rv_.one.astype(int)
        gm["n_rivals_disc_" + sfx] = rv_.disc_any.astype(int)
        gm["rival_score_sum_" + sfx] = rv_.score0
        gm["rival_score_mean_" + sfx] = rv_.score0 / rv_.score_ok.where(rv_.score_ok > 0)
        gm["rival_age_mean_" + sfx] = rv_.age0 / rv_.age_ok.where(rv_.age_ok > 0)
        gm["n_own_pub_nest_" + sfx] = (pt.one - 1).astype(int)
    gm = gm.drop(columns=["pubkey", "disc_any", "one", "score_ok", "score0", "age_ok", "age0", "release_date"])
    gm["month"] = gm.month.astype(str)
    log("game_month: %d rows" % len(gm))

    # checks
    assert not grid.duplicated(["appid", "date"]).any(), "duplicate (appid, date)"
    assert not gm.duplicated(["appid", "month"]).any(), "duplicate (appid, month)"
    R["game_day_rows"] = int(len(grid))
    R["game_month_rows"] = int(len(gm))
    R["game_month_games"] = int(gm.appid.nunique())
    R["spells"] = int(len(sp))
    R["spells_per_game_median"] = float(sp.groupby("appid").size().median())
    R["spell_days_median"] = float(sp.days.median())
    R["depth_median"] = float(sp.depth.median())
    R["spells_overlapping_sale_share"] = round(float(sp.overlaps_sale.mean()), 4)
    R["spells_touching_sale_pilot_def_share"] = round(float(sp.touches_sale_pilot.mean()), 4)
    R["spells_clean"] = int(sp.clean.sum())
    R["spells_clean_pilot_def"] = int(sp.clean_pilot.sum())
    R["spells_custom"] = int(sp.custom.sum())
    R["spells_left_censored"] = int(sp.left_censored.sum())
    z = gm.q_reviews == 0
    R["zero_review_game_months"] = int(z.sum())
    R["zero_review_share"] = round(float(z.mean()), 4)
    for nc in ["nest_genre", "nest_tag"]:
        R["zero_review_share_by_" + nc] = {k: round(float(v), 4) for k, v in z.groupby(gm[nc]).mean().items()}
        R["games_by_" + nc] = {k: int(v) for k, v in gm.groupby(nc).appid.nunique().items()}
    post = gm.age_months.fillna(0) >= 0
    R["zero_review_share_released_months"] = round(float(z[post].mean()), 4)
    R["games_all_months_zero_reviews"] = int(z.groupby(gm.appid).all().sum())
    R["game_months_before_release"] = int((gm.age_months < 0).sum())
    R["game_months_missing_cum_score"] = int(gm.cum_score_prev.isna().sum())
    R["game_month_partial_price_months"] = int((gm.n_price_days < gm.month.map(lambda m: pd.Period(m).days_in_month)).sum())
    # write
    grid_out = grid[["appid", "date", "list_price", "final_price", "discount", "on_discount", "data_error", "price_observed",
                     "spell_id", "in_sale_window", "sale_window_id", "cooldown_eligible",
                     "players_mean", "players_max", "players_n_obs", "player_source"]]
    grid_out.to_parquet(os.path.join(out, "game_day.parquet"), index=False)
    gm.to_parquet(os.path.join(out, "game_month.parquet"), index=False)
    sp.to_parquet(os.path.join(out, "spells.parquet"), index=False)
    md.to_parquet(os.path.join(out, "games.parquet"), index=False)
    pl.to_parquet(os.path.join(out, "players_daily.parquet"), index=False)
    w = wins.copy()
    w["start"], w["end"] = w.start.dt.date, w.end.dt.date
    w.to_csv(os.path.join(out, "sale_windows.csv"), index=False)
    gaps.to_csv(os.path.join(out, "cooldown_gaps.csv"), index=False)
    write_dictionary(os.path.join(out, "data_dictionary.md"))
    R["run_seconds"] = round(time.time() - T0)
    json.dump(R, open(os.path.join(out, "build_report.json"), "w"), indent=1, default=str)
    log("done")
    print(json.dumps(R, indent=1, default=str))


DICT = {
    "game_day.parquet": ("One row per game x day, full grid 2019-04-07..2020-08-12 (sample games x 494 days). Key: (appid, date).", [
        ("appid", "Steam app id"), ("date", "calendar day"),
        ("list_price", "Mendeley Initialprice (USD); NaN if the day is missing"),
        ("final_price", "Mendeley Finalprice (USD), price actually charged"),
        ("discount", "Mendeley Discount (%), clipped below at 0"),
        ("on_discount", "discount > 0"),
        ("data_error", "Finalprice > Initialprice, Discount > 100 or Discount < 0 (counted in build_report.json)"),
        ("price_observed", "the day has a price row"),
        ("spell_id", "discount spell the day belongs to (spells.parquet); NA if not on discount"),
        ("in_sale_window", "day falls inside a platform-wide sale window (sale_windows.csv)"),
        ("sale_window_id", "which window; NA outside windows"),
        ("cooldown_eligible", "1 if the game's last custom (non-platform) spell ended >= COOLDOWN_DAYS before the day; "
                              "1 if no custom spell yet and >= COOLDOWN_DAYS since the first price day; NaN if unknown"),
        ("players_mean", "mean concurrent players that day (Mendeley player counts); NaN if the game has no player file"),
        ("players_max", "max concurrent players that day"),
        ("players_n_obs", "number of player readings that day (288 expected for part1, 24 for part2)"),
        ("player_source", "part1_5min (top 1,000 apps) or part2_hourly (next 1,000)")]),
    "game_month.parquet": ("One row per game x month, 2019-05..2020-07, for months with at least one price day. Key: (appid, month).", [
        ("appid", "Steam app id"), ("month", "YYYY-MM"),
        ("price_avg", "p_jt: mean Finalprice over the observed days in the month"),
        ("list_price", "mean Initialprice over the observed days"),
        ("share_days_disc", "share of observed days on discount"), ("max_depth", "max Discount (%) in the month"),
        ("n_price_days", "observed price days in the month"),
        ("q_up", "positive reviews written in the month (Steam review histogram)"),
        ("q_down", "negative reviews written in the month"),
        ("q_reviews", "q_jt = q_up + q_down; 0 if no rollup for the month"),
        ("cum_up_prev", "positive reviews from launch to the end of the previous month"),
        ("cum_all_prev", "all reviews from launch to the end of the previous month"),
        ("cum_score_prev", "cum_up_prev / cum_all_prev; NaN if no earlier reviews"),
        ("nest_genre", "nest, definition 1: first listed Steam genre in {Action, Adventure, Indie, Casual, RPG, Strategy, Simulation}, "
                       "else Other (genre lists are mostly alphabetical)"),
        ("nest_tag", "nest, definition 2: first of the same labels among the game's user tags (ordered by votes), else Other"),
        ("publisher", "first listed publisher (Mendeley; Steam appdetails if missing)"),
        ("metacritic", "Metacritic score from Steam appdetails; NaN if none"),
        ("age_months", "months from release month to this month (negative before release)"),
        ("in_sale_month", "any platform sale-window day falls in the month"),
        ("sale_days_in_month", "number of sale-window days in the month"),
        ("share_days_cooldown_eligible", "mean of game_day.cooldown_eligible over the month's days (NaN days ignored)"),
        ("market_size", "M_t: Steam monthly active users for the calendar year (Valve Year in Review: 2019 95M, 2020 120.4M)"),
        ("n_rivals_{genre,tag}", "games of other publishers in the same nest and month (suffix = nest definition)"),
        ("n_rivals_disc_{genre,tag}", "of those, games with any discount day in the month"),
        ("rival_score_sum_{genre,tag}", "sum of rivals' cum_score_prev (missing scores count as 0)"),
        ("rival_score_mean_{genre,tag}", "mean of rivals' cum_score_prev over rivals with a score"),
        ("rival_age_mean_{genre,tag}", "mean rival age_months over rivals with a release date"),
        ("n_own_pub_nest_{genre,tag}", "other games of the same publisher in the same nest and month")]),
    "spells.parquet": ("One row per discount spell (run of consecutive observed days with on_discount; missing days do not split a spell, as in the pilot).", [
        ("spell_id", "id, matches game_day.spell_id"), ("appid", "Steam app id"),
        ("start", "first day"), ("end", "last day"), ("days", "end - start + 1"), ("n_obs_days", "observed days in the spell"),
        ("depth", "max Discount (%)"), ("list_price", "Initialprice on the first day"),
        ("starts_in_sale", "start day is in a sale window"),
        ("touches_sale_pilot", "start or end day is in a sale window (pilot's definition)"),
        ("overlaps_sale", "any day of the spell is in a sale window"),
        ("custom", "not overlaps_sale: a publisher-timed discount"),
        ("days_since_prev_spell", "discount-free days since the game's previous spell; NaN for the first spell"),
        ("pre14_observed_days", "price-observed days among the 14 days before start"),
        ("clean", "no discount in the previous 14 days, and all 14 days observed (event-study sample)"),
        ("clean_pilot", "no discount in the previous 14 days (pilot's rule, allows unobserved days)"),
        ("left_censored", "spell starts on the game's first price day, so its true start is unknown")]),
    "players_daily.parquet": ("Daily player aggregates for the 1,512 priced games that have a player file, from 2019-03-01. Key: (appid, date).", [
        ("date", "day (timestamps truncated to the date as given)"), ("players_mean", "mean of the readings"),
        ("players_max", "max of the readings"), ("n_obs", "readings that day"), ("appid", "Steam app id"),
        ("player_source", "part1_5min or part2_hourly"), ("obs_per_day_expected", "288 or 24")]),
    "games.parquet": ("One row per game: metadata (Mendeley first, Steam appdetails to fill gaps).", [
        ("appid", "Steam app id"), ("name", "title"), ("type", "app type"), ("freetoplay", "Mendeley free-to-play flag"),
        ("genres", "genre list, | separated, in listed order"), ("genre_source", "mendeley / appdetails / none"),
        ("nest_genre", "see game_month.nest_genre"), ("nest_tag", "see game_month.nest_tag"),
        ("nest_first_listed", "the literal first listed genre"),
        ("publisher", "first listed publisher"), ("publisher_source", "mendeley / appdetails / none"),
        ("release_date", "release date"), ("release_source", "mendeley / appdetails / none"),
        ("metacritic", "Metacritic score"), ("appdetails_ok", "Steam store API returned data (False = delisted)"),
        ("tags", "first 20 user tags, | separated")]),
    "sale_windows.csv": ("Platform-wide sale windows found from the price data (pilot rule).", [
        ("sale_window_id", "1..6"), ("start", "first day"), ("end", "last day"), ("peak_share", "max share of games discounted"),
        ("days", "length"), ("name", "Steam sale name")]),
    "cooldown_gaps.csv": ("For every custom spell followed by another spell of the same game: the discount-free gap. "
                          "Computed on all 1,512 games (evidence for the cool-down rule; the variable is not used as an instrument).", [
        ("appid", "Steam app id"), ("prev_end", "end of the custom spell"), ("next_start", "start of the next spell"),
        ("gap_days", "discount-free days in between"), ("next_custom", "the next spell is also custom")]),
}


def write_dictionary(path):
    with open(path, "w") as fh:
        fh.write("# Data dictionary: `output/panels/`\n\nBuilt by `02_build_panels.py`. Raw sources: Mendeley Steam Games Dataset "
                 "(CC BY 4.0, doi:10.17632/ycy3sy3vj2.1) and the Steam review-histogram and appdetails endpoints "
                 "(downloaded 18 Nov 2026 by `01_download.py`). Settings: COOLDOWN_DAYS = %d.\n\n"
                 "**Sample (Checkpoint A):** DLC and mods dropped, and games released on or after %s dropped; "
                 "see `sample_dropped` in `build_report.json`. Sale windows and the pilot checks use all 1,512 games.\n"
                 % (COOLDOWN_DAYS, RELEASED_BEFORE))
        for f, (desc, cols) in DICT.items():
            fh.write("\n## `%s`\n\n%s\n\n| Column | Meaning |\n|---|---|\n" % (f, desc))
            for c, m in cols:
                fh.write("| `%s` | %s |\n" % (c, m))


if __name__ == "__main__":
    main()
