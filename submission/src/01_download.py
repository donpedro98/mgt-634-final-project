"""Download everything the Steam discount project needs (MGT 634 final project).

Standard library only, so it runs on the cluster's system python3 (3.9+) with nothing
to install. Every step is resumable: rerun the same command and it skips what is done.

Steps (run all by default, or pick with --steps):
  mendeley        Mendeley "Steam Games Dataset" (CC BY 4.0): prices, player counts,
                  metadata. ~890 MB download, ~7 GB unzipped. Checksums verified.
  histograms      Steam monthly review counts (up/down) since launch, one JSON per game.
  appdetails      Steam store details (genres, categories, price, Metacritic), one JSON per game.
  recent_reviews  OPTIONAL extension: individual reviews from the last 365 days
                  (Steam's API does not go further back). Not in the default run.

Examples:
  python3 -I 01_download.py --out /gpfs/scratch60/$USER/steam_data                 # full run
  python3 -I 01_download.py --out DIR --steps histograms --limit 5                # quick test
  python3 -I 01_download.py --out DIR --steps mendeley --mendeley-files "application*,PriceHistory.zip"
"""
import argparse
import fnmatch
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime

MENDELEY_API = "https://data.mendeley.com/public-api/datasets/ycy3sy3vj2"
UA = {"User-Agent": "Mozilla/5.0 (academic research; MGT634 course project)"}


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


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def step_mendeley(out, patterns, lf):
    d = os.path.join(out, "mendeley")
    os.makedirs(d, exist_ok=True)
    meta = json.loads(fetch(MENDELEY_API))
    json.dump(meta, open(os.path.join(d, "dataset_metadata.json"), "w"), indent=1)
    for f in meta["files"]:
        name, size = f["filename"], f["size"]
        if patterns and not any(fnmatch.fnmatch(name, p) for p in patterns):
            continue
        dest = os.path.join(d, name)
        want = f["content_details"].get("sha256_hash")
        if os.path.exists(dest) and os.path.getsize(dest) == size and (not want or sha256(dest) == want):
            log("mendeley: %s already complete" % name, lf)
        else:
            log("mendeley: downloading %s (%.1f MB)" % (name, size / 1e6), lf)
            tmp = dest + ".part"
            req = urllib.request.Request(f["content_details"]["download_url"], headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as fh:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    fh.write(chunk)
            if want and sha256(tmp) != want:
                os.remove(tmp)
                raise RuntimeError("checksum mismatch for %s; rerun to retry" % name)
            os.replace(tmp, dest)
            log("mendeley: %s ok (checksum verified)" % name, lf)
        if name.endswith(".zip"):
            target = os.path.join(d, name[:-4])
            done = os.path.join(target, ".unzipped")
            if not os.path.exists(done):
                log("mendeley: unzipping %s" % name, lf)
                with zipfile.ZipFile(dest) as z:
                    z.extractall(target)
                open(done, "w").close()


def app_ids(out, only_paid):
    """All app ids from applicationInformation.csv; with only_paid, those with a price history."""
    info = os.path.join(out, "mendeley", "applicationInformation.csv")
    if not os.path.exists(info):
        sys.exit("Run the mendeley step first (needs applicationInformation.csv).")
    ids = []
    with open(info, encoding="cp1252") as f:
        next(f)
        for line in f:
            head = line.split(",", 1)[0].strip()
            if head.isdigit():
                ids.append(int(head))
    if only_paid:
        pdir = os.path.join(out, "mendeley", "PriceHistory")
        paid = set()
        for root, _, files in os.walk(pdir):
            paid.update(int(x[:-4]) for x in files if x.endswith(".csv") and x[:-4].isdigit())
        ids = [a for a in ids if a in paid]
    return ids


def per_app(out, ids, sub, url_fn, ok_fn, sleep, limit, lf):
    d = os.path.join(out, "steam", sub)
    os.makedirs(d, exist_ok=True)
    todo = [a for a in ids if not os.path.exists(os.path.join(d, "%d.json" % a))]
    if limit:
        todo = todo[:limit]
    log("%s: %d of %d apps still to fetch" % (sub, len(todo), len(ids)), lf)
    bad = []
    for i, a in enumerate(todo, 1):
        try:
            j = json.loads(fetch(url_fn(a)))
            if ok_fn(j, a):
                tmp = os.path.join(d, "%d.json.part" % a)
                json.dump(j, open(tmp, "w"))
                os.replace(tmp, os.path.join(d, "%d.json" % a))
            else:
                bad.append(a)
        except Exception as e:  # keep going; failures are logged and retried on the next run
            bad.append(a)
            log("%s: app %d failed: %s" % (sub, a, e), lf)
        if i % 100 == 0:
            log("%s: %d/%d done, %d failed so far" % (sub, i, len(todo), len(bad)), lf)
        time.sleep(sleep)
    json.dump(bad, open(os.path.join(d, "_failed_last_run.json"), "w"))
    log("%s: finished; %d failed (rerun to retry them)" % (sub, len(bad)), lf)


def step_recent_reviews(out, ids, sleep, limit, max_pages, lf):
    d = os.path.join(out, "steam", "recent_reviews")
    os.makedirs(d, exist_ok=True)
    todo = [a for a in ids if not os.path.exists(os.path.join(d, "%d.jsonl" % a))]
    if limit:
        todo = todo[:limit]
    log("recent_reviews: %d apps to fetch (last 365 days only, max %d pages of 100)" % (len(todo), max_pages), lf)
    for a in todo:
        cursor, rows = "*", []
        for _ in range(max_pages):
            url = ("https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?appid=%d&num_per_page=100"
                   "&language=all&purchase_type=all&filter=recent&day_range=365&cursor=%s" % (a, urllib.parse.quote(cursor)))
            try:
                r = json.loads(fetch(url)).get("response", {})
            except Exception as e:
                log("recent_reviews: app %d failed: %s" % (a, e), lf)
                break
            rv = r.get("reviews", [])
            for x in rv:  # keep what the analysis needs; drop review text and reviewer ids
                au = x.get("author", {})
                rows.append({"recommendationid": x.get("recommendationid"), "created": x.get("timestamp_created"),
                             "voted_up": x.get("voted_up"), "language": x.get("language"),
                             "playtime_at_review": au.get("playtime_at_review"), "playtime_forever": au.get("playtime_forever"),
                             "steam_purchase": x.get("steam_purchase"), "received_for_free": x.get("received_for_free")})
            nc = r.get("cursor")
            if not rv or not nc or nc == cursor:
                break
            cursor = nc
            time.sleep(sleep)
        with open(os.path.join(d, "%d.jsonl" % a), "w") as fh:
            for x in rows:
                fh.write(json.dumps(x) + "\n")
        time.sleep(sleep)
    log("recent_reviews: finished", lf)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="data folder, e.g. /gpfs/scratch60/$USER/steam_data")
    ap.add_argument("--steps", default="mendeley,histograms,appdetails",
                    help="comma list from: mendeley,histograms,appdetails,recent_reviews")
    ap.add_argument("--limit", type=int, default=0, help="only fetch this many apps per step (for testing)")
    ap.add_argument("--all-apps", action="store_true", help="also fetch free-to-play apps (default: paid games only)")
    ap.add_argument("--sleep", type=float, default=1.0, help="seconds between Steam requests (default 1.0)")
    ap.add_argument("--mendeley-files", default="", help="comma list of filename patterns to download (default: all)")
    ap.add_argument("--max-pages", type=int, default=50, help="recent_reviews: max pages of 100 reviews per game")
    a = ap.parse_args()

    out = os.path.abspath(os.path.expanduser(a.out))
    os.makedirs(os.path.join(out, "logs"), exist_ok=True)
    lf = open(os.path.join(out, "logs", "download_%s.log" % datetime.now().strftime("%Y%m%d_%H%M%S")), "w")
    steps = [s.strip() for s in a.steps.split(",") if s.strip()]
    log("output folder: %s | steps: %s" % (out, ", ".join(steps)), lf)

    if "mendeley" in steps:
        step_mendeley(out, [p.strip() for p in a.mendeley_files.split(",") if p.strip()], lf)
    need_ids = [s for s in steps if s != "mendeley"]
    ids = app_ids(out, only_paid=not a.all_apps) if need_ids else []
    if "histograms" in steps:
        per_app(out, ids, "review_histograms",
                lambda x: "https://store.steampowered.com/appreviewhistogram/%d?l=english&review_score_preference=0" % x,
                lambda j, x: j.get("success") == 1, a.sleep, a.limit, lf)
    if "appdetails" in steps:
        # the store API allows roughly 200 requests per 5 minutes; stay under it
        per_app(out, ids, "appdetails",
                lambda x: "https://store.steampowered.com/api/appdetails?appids=%d&cc=us&l=english" % x,
                lambda j, x: str(x) in j, max(a.sleep, 1.6), a.limit, lf)
    if "recent_reviews" in steps:
        step_recent_reviews(out, ids, a.sleep, a.limit, a.max_pages, lf)
    log("all requested steps finished", lf)


if __name__ == "__main__":
    main()
