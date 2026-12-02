"""Step I3 (IMPROVEMENTS_RUNBOOK.md): Steam news / product-update posts for the sample games.

For each game in games.parquet, pages backwards through ISteamNews/GetNewsForApp/v2 (no key needed)
with `enddate`, starting at 2020-09-01, until the oldest post is before 2019-03-01 (or the feed runs out).
Raw: one JSON per game in <data>/steam/news/<appid>.json (resumable: games already on disk are skipped).
Panel: output/news/news_items.parquet with appid, date, feedlabel, feedname, is_external_url, title and
the flags is_update / is_announcement (definitions below). Refuses to overwrite existing outputs.

  is_update        feedname == "steam_updates", or feedlabel contains "Update", or title matches /update|patch|hotfix/i
  is_announcement  a post by the developer on Steam: feedname is one of Steam's own developer feeds
                   (steam_community_announcements, steam_updates). The runbook's "not an external URL" test cannot be
                   used: the API marks every post, developer posts included, is_external_url = True (checked 19 Nov).
  is_dev_update    is_update & is_announcement (excludes press articles whose title mentions an update)

Examples:
  python -I 12_download_news.py --data /gpfs/scratch60/$USER/steam_data --limit 5 --out output/_test_news
  sbatch --job-name=news run_py.sbatch 12_download_news.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

API = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=%d&count=100&enddate=%d&maxlength=1"
UA = {"User-Agent": "Mozilla/5.0 (academic research; MGT634 course project)"}
END = int(datetime(2020, 9, 1, tzinfo=timezone.utc).timestamp())
STOP = int(datetime(2019, 3, 1, tzinfo=timezone.utc).timestamp())
DEV_FEEDS = {"steam_community_announcements", "steam_updates"}
UPDATE_RE = re.compile(r"update|patch|hotfix", re.I)
MAX_PAGES = 60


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


def fetch_game(appid, sleep):
    """Page backwards from END until the oldest post is before STOP. Returns (items, pages, reason)."""
    items, seen, enddate = [], set(), END
    for page in range(1, MAX_PAGES + 1):
        j = json.loads(fetch(API % (appid, enddate)))
        got = j.get("appnews", {}).get("newsitems", [])
        new = [x for x in got if x.get("gid") not in seen]
        for x in new:
            seen.add(x.get("gid"))
            x.pop("contents", None)   # maxlength=1 already truncates it; drop to keep files small
            items.append(x)
        time.sleep(sleep)
        if not got:
            return items, page, "feed_exhausted"
        oldest = min(int(x["date"]) for x in got)
        if oldest < STOP:
            return items, page, "reached_stop_date"
        if len(got) < 100:
            return items, page, "feed_exhausted"
        if not new:
            return items, page, "no_new_items"   # >= 100 posts share one timestamp; cannot page further
        # same-second posts may straddle pages: keep enddate at the oldest timestamp and de-duplicate by gid
        enddate = oldest if oldest < enddate else oldest - 1
    return items, MAX_PAGES, "max_pages"


def download(ids, raw_dir, sleep, limit, lf):
    os.makedirs(raw_dir, exist_ok=True)
    todo = [a for a in ids if not os.path.exists(os.path.join(raw_dir, "%d.json" % a))]
    if limit:
        todo = todo[:limit]
    log("news: %d of %d games still to fetch" % (len(todo), len(ids)), lf)
    bad = []
    for i, a in enumerate(todo, 1):
        try:
            items, pages, reason = fetch_game(a, sleep)
            tmp = os.path.join(raw_dir, "%d.json.part" % a)
            json.dump({"appid": a, "enddate_start": END, "stop_before": STOP, "pages": pages, "stop_reason": reason,
                       "fetched": datetime.now().isoformat(timespec="seconds"), "newsitems": items}, open(tmp, "w"))
            os.replace(tmp, os.path.join(raw_dir, "%d.json" % a))
        except Exception as e:  # keep going; failures are logged and retried on the next run
            bad.append(a)
            log("news: app %d failed: %s" % (a, e), lf)
            time.sleep(sleep)
        if i % 100 == 0:
            log("news: %d/%d done, %d failed so far" % (i, len(todo), len(bad)), lf)
    json.dump(bad, open(os.path.join(raw_dir, "_failed_last_run.json"), "w"))
    log("news: download finished; %d failed (rerun to retry them)" % len(bad), lf)
    return bad


def build_panel(ids, raw_dir, out, lf):
    import pandas as pd

    rows, meta, missing = [], [], []
    for a in ids:
        p = os.path.join(raw_dir, "%d.json" % a)
        if not os.path.exists(p):
            missing.append(a)
            continue
        j = json.load(open(p))
        meta.append({"appid": a, "pages": j["pages"], "stop_reason": j["stop_reason"], "n_items_raw": len(j["newsitems"])})
        for x in j["newsitems"]:
            rows.append({"appid": a, "gid": str(x.get("gid")), "date_unix": int(x["date"]), "feedlabel": x.get("feedlabel") or "",
                         "feedname": x.get("feedname") or "", "feed_type": x.get("feed_type"),
                         "is_external_url": bool(x.get("is_external_url")), "author": x.get("author") or "",
                         "title": x.get("title") or ""})
    if missing:
        log("WARNING: %d games have no raw news file (download failed?): %s" % (len(missing), missing[:20]), lf)
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date_unix"], unit="s", utc=True).dt.tz_localize(None).dt.normalize()
    df["datetime_utc"] = pd.to_datetime(df["date_unix"], unit="s")
    n_all = len(df)
    df = df.drop_duplicates(["appid", "gid"])
    df = df[(df["date_unix"] >= STOP) & (df["date_unix"] < END)].copy()
    df["is_update"] = ((df["feedname"] == "steam_updates") | df["feedlabel"].str.contains("Update", regex=False)
                       | df["title"].str.contains(UPDATE_RE))
    df["is_announcement"] = df["feedname"].isin(DEV_FEEDS)
    df["is_dev_update"] = df["is_update"] & df["is_announcement"]
    cols = ["appid", "date", "datetime_utc", "feedlabel", "feedname", "feed_type", "is_external_url", "author", "title",
            "gid", "is_update", "is_announcement", "is_dev_update"]
    df = df.sort_values(["appid", "datetime_utc"])[cols].reset_index(drop=True)
    meta = pd.DataFrame(meta)

    os.makedirs(out, exist_ok=True)
    df.to_parquet(os.path.join(out, "news_items.parquet"), index=False)
    meta.to_csv(os.path.join(out, "download_status.csv"), index=False)
    s = {
        "games_requested": len(ids), "games_with_raw_file": int(len(meta)), "games_missing_raw_file": len(missing),
        "stop_reasons": meta["stop_reason"].value_counts().to_dict(),
        "items_downloaded_incl_outside_window": n_all,
        "items_2019-03-01_to_2020-08-31": int(len(df)),
        "games_with_any_item": int(df["appid"].nunique()),
        "games_with_any_update": int(df.loc[df["is_update"], "appid"].nunique()),
        "items_is_update": int(df["is_update"].sum()),
        "items_is_announcement": int(df["is_announcement"].sum()),
        "items_is_dev_update": int(df["is_dev_update"].sum()),
        "items_external": int(df["is_external_url"].sum()),
        "is_update_by_rule": {
            "feedname_steam_updates": int((df["feedname"] == "steam_updates").sum()),
            "feedlabel_contains_Update": int(df["feedlabel"].str.contains("Update", regex=False).sum()),
            "title_regex": int(df["title"].str.contains(UPDATE_RE).sum()),
        },
        "top_feednames": df["feedname"].value_counts().head(15).to_dict(),
        "top_feedlabels": df["feedlabel"].value_counts().head(15).to_dict(),
        "definitions": {"is_update": "feedname == steam_updates | 'Update' in feedlabel | title ~ /update|patch|hotfix/i",
                        "is_announcement": "feedname in %s (is_external_url is True for every post)" % sorted(DEV_FEEDS),
                        "is_dev_update": "is_update & is_announcement",
                        "date": "UTC calendar day of the post"},
    }
    json.dump(s, open(os.path.join(out, "summary.json"), "w"), indent=1)
    for k, v in s.items():
        log("news panel %s: %s" % (k, v), lf)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="raw data folder, e.g. /gpfs/scratch60/$USER/steam_data")
    ap.add_argument("--out", default="output/news", help="panel output folder (must not already hold outputs)")
    ap.add_argument("--panels", default="output/panels_v2", help="folder with games.parquet")
    ap.add_argument("--sleep", type=float, default=1.0, help="seconds between requests (default 1.0)")
    ap.add_argument("--limit", type=int, default=0, help="only fetch this many games (for testing)")
    ap.add_argument("--skip-panel", action="store_true", help="download only")
    a = ap.parse_args()

    import pandas as pd
    ids = sorted(int(x) for x in pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid"])["appid"])
    out = os.path.abspath(a.out)
    if not a.skip_panel:
        clash = [p for p in ("news_items.parquet", "summary.json") if os.path.exists(os.path.join(out, p))]
        if clash:
            sys.exit("refusing to overwrite %s in %s; pass a new --out" % (clash, out))
    data = os.path.abspath(os.path.expanduser(a.data))
    raw_dir = os.path.join(data, "steam", "news")
    os.makedirs(os.path.join(data, "logs"), exist_ok=True)
    lf = open(os.path.join(data, "logs", "news_%s.log" % datetime.now().strftime("%Y%m%d_%H%M%S")), "w")
    log("raw folder: %s | %d games | window %s..%s" % (raw_dir, len(ids), datetime.utcfromtimestamp(STOP).date(),
                                                       datetime.utcfromtimestamp(END).date()), lf)
    download(ids, raw_dir, a.sleep, a.limit, lf)
    if not a.skip_panel:
        build_panel(ids[:a.limit] if a.limit else ids, raw_dir, out, lf)
    log("done", lf)


if __name__ == "__main__":
    main()
