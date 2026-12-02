"""Step I1 (IMPROVEMENTS_RUNBOOK.md): Steam's weekly Top Sellers chart, 2019-2020.

Downloads one JSON per week from IStoreTopSellersService/GetWeeklyTopSellers (no key needed)
and builds a game x week rank panel. The download uses the standard library only, like
01_download.py, and is resumable: rerun the same command and it skips weeks already on disk.
The panel step needs pandas (project venv) and refuses to overwrite existing outputs.

Do NOT use the item price fields (best_purchase_option): they show today's price, not the
price in that week. The chart is the top 100 only.

Examples:
  python -I 10_download_topsellers.py --data /gpfs/scratch60/$USER/steam_data --out output/topsellers
  python -I 10_download_topsellers.py --data DIR --skip-panel --through 2026-11-17   # extend raw download only
  sbatch --job-name=topsellers run_py.sbatch 10_download_topsellers.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import glob
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

API = "https://api.steampowered.com/IStoreTopSellersService/GetWeeklyTopSellers/v1/"
UA = {"User-Agent": "Mozilla/5.0 (academic research; MGT634 course project)"}
FIRST_WEEK = date(2019, 1, 1)   # a Tuesday; Steam's chart weeks start on Tuesday
LAST_WEEK = date(2020, 9, 1)


def log(msg, fh=None):
    line = "%s  %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    if fh:
        fh.write(line + "\n")
        fh.flush()


def fetch(url, tries=5, timeout=60):
    """GET with retries and exponential backoff on 429 / 5xx / network errors."""
    wait = 5
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and k < tries - 1:
                time.sleep(wait)
                wait *= 2
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k < tries - 1:
                time.sleep(wait)
                wait *= 2
                continue
            raise


def tuesdays(first, last):
    assert first.weekday() == 1, "first week must be a Tuesday"
    d = first
    while d <= last:
        yield d
        d += timedelta(days=7)


def unix(d):
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


def week_url(d):
    q = {"country_code": "US", "context": {"language": "english", "country_code": "US"},
         "page_start": 0, "page_count": 100, "start_date": unix(d)}
    return API + "?input_json=" + urllib.parse.quote(json.dumps(q, separators=(",", ":")))


def download(raw_dir, weeks, sleep, lf):
    os.makedirs(raw_dir, exist_ok=True)
    todo = [d for d in weeks if not os.path.exists(os.path.join(raw_dir, "US_%s.json" % d))]
    log("topsellers: %d of %d weeks still to fetch" % (len(todo), len(weeks)), lf)
    bad = []
    for i, d in enumerate(todo, 1):
        try:
            j = json.loads(fetch(week_url(d)))
            r = j.get("response", {})
            if not r.get("ranks"):
                raise ValueError("no ranks in response")
            j["_requested_start_date"] = unix(d)
            tmp = os.path.join(raw_dir, "US_%s.json.part" % d)
            json.dump(j, open(tmp, "w"))
            os.replace(tmp, os.path.join(raw_dir, "US_%s.json" % d))
        except Exception as e:  # keep going; failures are logged and retried on the next run
            bad.append(str(d))
            log("topsellers: week %s failed: %s" % (d, e), lf)
        if i % 20 == 0:
            log("topsellers: %d/%d done, %d failed so far" % (i, len(todo), len(bad)), lf)
        time.sleep(sleep)
    json.dump(bad, open(os.path.join(raw_dir, "_failed_last_run.json"), "w"))
    log("topsellers: download finished; %d failed (rerun to retry them)" % len(bad), lf)
    return bad


def build_panel(raw_dir, weeks, panels, out, lf):
    import pandas as pd  # only the panel step needs the venv

    rows, echoed = [], {}
    for d in weeks:
        path = os.path.join(raw_dir, "US_%s.json" % d)
        if not os.path.exists(path):
            sys.exit("missing raw week %s; rerun the download first" % d)
        j = json.load(open(path))
        r = j["response"]
        ws = datetime.fromtimestamp(int(r["start_date"]), tz=timezone.utc).date()
        echoed[str(d)] = str(ws)
        for x in r["ranks"]:
            it = x.get("item", {})
            rows.append({"week_start": ws, "requested_week": d, "appid": int(x["appid"]), "rank": int(x["rank"]),
                         "last_week_rank": x.get("last_week_rank"), "consecutive_weeks": x.get("consecutive_weeks"),
                         "item_type": it.get("type"), "name": it.get("name")})
    df = pd.DataFrame(rows)
    df["week_start"] = pd.to_datetime(df["week_start"])
    df["requested_week"] = pd.to_datetime(df["requested_week"])
    for c in ("last_week_rank", "consecutive_weeks", "item_type"):
        df[c] = df[c].astype("Int64")

    games = pd.read_parquet(os.path.join(panels, "games.parquet"), columns=["appid"])
    sample = set(games["appid"].astype(int))
    df["in_sample"] = df["appid"].isin(sample)

    # checks (runbook I1): no duplicate weeks, 100 rows per week, ranks 1..100 unique within week
    n_weeks = df["week_start"].nunique()
    checks = {
        "weeks_requested": len(weeks),
        "weeks_distinct_echoed": int(n_weeks),
        "no_duplicate_weeks": bool(n_weeks == len(weeks)),
        "echoed_equals_requested": bool((df["week_start"] == df["requested_week"]).all()),
        "all_weeks_tuesday": bool((df["week_start"].dt.dayofweek == 1).all()),
    }
    per_week = df.groupby("week_start")["rank"].agg(["size", "nunique", "min", "max"])
    checks["rows_per_week_min_max"] = [int(per_week["size"].min()), int(per_week["size"].max())]
    checks["ranks_1_to_100_unique_every_week"] = bool(
        ((per_week["size"] == 100) & (per_week["nunique"] == 100) & (per_week["min"] == 1) & (per_week["max"] == 100)).all())
    checks["appid_unique_within_week"] = bool(not df.duplicated(["week_start", "appid"]).any())
    for k, v in checks.items():
        log("check %s: %s" % (k, v), lf)
    if not checks["no_duplicate_weeks"]:
        sys.exit("duplicate weeks in the echoed start_date; see log")

    cols = ["week_start", "appid", "rank", "last_week_rank", "consecutive_weeks", "in_sample", "item_type", "name"]
    df = df.sort_values(["week_start", "rank"])[cols].reset_index(drop=True)

    # coverage: in-sample games, game-weeks, and spells that start while the game is in the top 100
    ins = df[df["in_sample"]]
    spells = pd.read_parquet(os.path.join(panels, "spells.parquet"), columns=["appid", "start", "custom", "clean"])
    spells["start"] = pd.to_datetime(spells["start"])
    first, last_end = df["week_start"].min(), df["week_start"].max() + pd.Timedelta(days=6)
    sp = spells[(spells["start"] >= first) & (spells["start"] <= last_end)].copy()
    # Steam weeks start Tuesday: map each start day to the Tuesday on or before it
    sp["week_start"] = sp["start"] - pd.to_timedelta((sp["start"].dt.dayofweek - 1) % 7, unit="D")
    top = set(zip(ins["appid"], ins["week_start"]))
    sp["in_top100"] = [(a, w) in top for a, w in zip(sp["appid"], sp["week_start"])]
    cc = sp[sp["custom"] & sp["clean"]]
    n_ins_games = int(ins["appid"].nunique())
    coverage = {
        "weeks": int(n_weeks),
        "first_week": str(first.date()), "last_week": str(df["week_start"].max().date()),
        "rows": int(len(df)),
        "distinct_appids": int(df["appid"].nunique()),
        "non_game_rows_item_type_ne_0": int((df["item_type"] != 0).sum()),
        "distinct_in_sample_games": n_ins_games,
        "in_sample_game_weeks": int(len(ins)),
        "in_sample_rows_per_week_mean": round(len(ins) / n_weeks, 2),
        "in_sample_rows_per_week_min_max": [int(ins.groupby("week_start").size().reindex(df["week_start"].unique(), fill_value=0).min()),
                                            int(ins.groupby("week_start").size().max())],
        "in_sample_games_with_ge4_weeks_2019-05_2020-07": int(
            ins[(ins["week_start"] >= "2019-05-01") & (ins["week_start"] <= "2020-07-31")]
            .groupby("appid").size().ge(4).sum()),
        "spells_starting_in_window": int(len(sp)),
        "share_spells_starting_in_top100": round(float(sp["in_top100"].mean()), 4),
        "clean_custom_spells_starting_in_window": int(len(cc)),
        "share_clean_custom_spells_starting_in_top100": round(float(cc["in_top100"].mean()), 4),
        "n_clean_custom_spells_starting_in_top100": int(cc["in_top100"].sum()),
        "meets_100_game_target": bool(n_ins_games >= 100),
        "checks": checks,
        "note": ("in_sample = appid in output/panels_v2/games.parquet. A spell 'starts in the top 100' if the game is "
                 "ranked in the Steam week (Tue-Mon) containing its start day. Spells are those in spells.parquet "
                 "whose start falls between the first week_start and the last week's Monday."),
    }
    os.makedirs(out, exist_ok=True)
    df.to_parquet(os.path.join(out, "weekly_ranks.parquet"), index=False)
    json.dump(coverage, open(os.path.join(out, "coverage.json"), "w"), indent=1)
    for k, v in coverage.items():
        if k != "checks":
            log("coverage %s: %s" % (k, v), lf)
    if not coverage["meets_100_game_target"]:
        log("WARNING: only %d distinct in-sample games (target >= 100); report at CHECKPOINT D" % n_ins_games, lf)
    log("wrote %s/weekly_ranks.parquet and coverage.json" % out, lf)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="raw data folder, e.g. /gpfs/scratch60/$USER/steam_data")
    ap.add_argument("--out", default="output/topsellers", help="panel output folder (must not already hold outputs)")
    ap.add_argument("--panels", default="output/panels_v2", help="folder with games.parquet and spells.parquet")
    ap.add_argument("--through", default="", help="last week to download, YYYY-MM-DD (default 2020-09-01); "
                    "the panel always covers 2019-01-01..2020-09-01")
    ap.add_argument("--sleep", type=float, default=1.0, help="seconds between requests (default 1.0)")
    ap.add_argument("--skip-panel", action="store_true", help="download only")
    a = ap.parse_args()

    data = os.path.abspath(os.path.expanduser(a.data))
    raw_dir = os.path.join(data, "steam", "topsellers")
    out = os.path.abspath(a.out)
    if not a.skip_panel:
        existing = [p for p in ("weekly_ranks.parquet", "coverage.json") if os.path.exists(os.path.join(out, p))]
        if existing:
            sys.exit("refusing to overwrite %s in %s; pass a new --out (e.g. %s_v2)" % (existing, out, out))
    os.makedirs(os.path.join(data, "logs"), exist_ok=True)
    lf = open(os.path.join(data, "logs", "topsellers_%s.log" % datetime.now().strftime("%Y%m%d_%H%M%S")), "w")

    through = max(date.fromisoformat(a.through), LAST_WEEK) if a.through else LAST_WEEK
    weeks_dl = list(tuesdays(FIRST_WEEK, through))
    log("raw folder: %s | weeks %s..%s (%d)" % (raw_dir, weeks_dl[0], weeks_dl[-1], len(weeks_dl)), lf)
    download(raw_dir, weeks_dl, a.sleep, lf)
    if not a.skip_panel:
        build_panel(raw_dir, list(tuesdays(FIRST_WEEK, LAST_WEEK)), a.panels, out, lf)
    log("done", lf)


if __name__ == "__main__":
    main()
