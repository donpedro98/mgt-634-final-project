"""NESTED_LOGIT_RUNBOOK.md P2: genres, release dates and publishers for the 2,166 games added from the top-seller chart.

Download (default): Steam's free store endpoint, one request per game, single-threaded:
  https://store.steampowered.com/api/appdetails?appids=<id>&cc=us&l=english
No `filters` parameter: the filtered response (basic,genres,release_date) omits `publishers`, which the rival
instruments need (other publishers' games; tested on appid 620, 20 Nov 2026).
  - at most 1 request every 1.5 s; on HTTP 429 wait 5 minutes; stop after 5 errors in a row (rule L3);
  - raw JSON per game in <data>/steam/appdetails_nl_2026-11-20/<appid>.json; resumable (skips files on disk);
  - failures in _failed_last_run.json. No ITAD calls.

--build: writes output/nested_logit/games_nests.parquet for all 3,673 games:
  appid, name, type, is_free, genres, nest_genre, nest_genre_alpha, release_date, publisher, source
  (source = mendeley: from output/panels_v2/games.parquet; appdetails_nl: new). Nest rule copied from
  02_build_panels.py load_meta() (lines 233-253): the first listed genre in NESTS, else Other.
  Checks written to output/nested_logit/games_nests_checks.json.

Examples:
  sbatch --job-name=nl_p2 --time=02:00:00 run_py.sbatch nl_02_download_appdetails.py --data /gpfs/scratch60/$USER/steam_data
  python -I nl_02_download_appdetails.py --data /gpfs/scratch60/$USER/steam_data --build
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

UA = {"User-Agent": "Mozilla/5.0 (academic research; MGT634 course project)"}   # as 01_download.py
URL = "https://store.steampowered.com/api/appdetails?appids=%d&cc=us&l=english"
SUB = "appdetails_nl_2026-11-20"
NESTS = ["Action", "Adventure", "Indie", "Casual", "RPG", "Strategy", "Simulation"]   # 02_build_panels.py line 33
WAIT_429 = 300
MAX_CONSEC = 5


def log(msg, fh=None):
    line = "%s  %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    if fh:
        fh.write(line + "\n")
        fh.flush()


def nest_of(g_list):
    """02_build_panels.py: nest_genre = next((x for x in g_list if x in NESTS), "Other")."""
    return next((x for x in g_list if x in NESTS), "Other")


def download(a):
    import pandas as pd
    m = pd.read_parquet(a.id_map)
    ids = sorted(int(x) for x in m.loc[m.found & (m.source_list == "topsellers"), "appid"])
    d = os.path.join(os.path.expanduser(a.data), "steam", SUB)
    os.makedirs(d, exist_ok=True)
    lf = open(os.path.join(d, "_download.log"), "a")
    todo = [x for x in ids if not os.path.exists(os.path.join(d, "%d.json" % x))]
    if a.limit:
        todo = todo[:a.limit]
    log("%s: %d top-seller-only appids, %d still to fetch, %.1f s between requests" % (SUB, len(ids), len(todo), a.sleep), lf)
    bad, consec, n429, last = [], 0, 0, 0.0
    for i, x in enumerate(todo, 1):
        while True:
            wait = a.sleep - (time.time() - last)
            if wait > 0:
                time.sleep(wait)
            last = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(URL % x, headers=UA), timeout=60) as r:
                    body = r.read()
                j = json.loads(body)
                if not isinstance(j, dict) or str(x) not in j:
                    raise ValueError("empty or unexpected body")
                tmp = os.path.join(d, "%d.json.part" % x)
                open(tmp, "wb").write(body)
                os.replace(tmp, os.path.join(d, "%d.json" % x))
                consec = 0
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    n429 += 1
                    log("app %d: HTTP 429 (#%d); waiting %d s" % (x, n429, WAIT_429), lf)
                    time.sleep(WAIT_429)
                    continue
                err = "HTTP %d" % e.code
            except Exception as e:  # network error, bad JSON
                err = str(e)[:200]
            consec += 1
            bad.append(x)
            log("app %d failed: %s (%d in a row)" % (x, err, consec), lf)
            break
        if consec >= MAX_CONSEC:
            log("stopping: %d errors in a row" % consec, lf)
            break
        if i % 100 == 0:
            log("%d/%d done, %d failed, %d x 429" % (i, len(todo), len(bad), n429), lf)
    json.dump(bad, open(os.path.join(d, "_failed_last_run.json"), "w"))
    log("finished; %d failed, %d x 429; rerun to retry" % (len(bad), n429), lf)
    return 1 if consec >= MAX_CONSEC else 0


def build(a):
    import pandas as pd
    out = os.path.join(a.out, "games_nests.parquet")
    if os.path.exists(out):
        sys.exit("refusing to overwrite %s" % out)
    raw = os.path.expanduser(a.data)
    m = pd.read_parquet(a.id_map)
    g = pd.read_parquet(os.path.join(a.panels, "games.parquet"))
    rows = [dict(appid=int(r.appid), name=r.name, type=r.type, is_free=False, genres=r.genres, nest_genre=r.nest_genre,
                 nest_genre_alpha=nest_of(sorted(r.genres.split("|"))) if r.genres else "Other",
                 nest_tag=r.nest_tag, release_date=r.release_date, publisher=r.publisher, source="mendeley",
                 appdetails_success=None) for r in g.itertuples()]
    C = {"mendeley_games": len(rows)}
    # check 1: the copied nest rule reproduces the stored nest_genre from the stored genres
    rep = [nest_of(r["genres"].split("|")) if r["genres"] else "Other" for r in rows]
    C["nest_rule_reproduces_mendeley"] = int(sum(x == r["nest_genre"] for x, r in zip(rep, rows)))
    # check 2: how often appdetails' genre order (18 Nov files) gives the same nest as the Mendeley lists
    agree = agree_a = n_ad = 0
    for r in rows:
        p = os.path.join(raw, "steam", "appdetails", "%d.json" % r["appid"])
        if not (r["genres"] and os.path.exists(p)):
            continue
        j = json.load(open(p)).get(str(r["appid"]), {})
        gl = [x["description"] for x in (j.get("data") or {}).get("genres", [])] if j.get("success") else []
        if not gl:
            continue
        n_ad += 1
        agree += nest_of(gl) == r["nest_genre"]
        agree_a += nest_of(sorted(gl)) == r["nest_genre"]
    C["mendeley_with_appdetails_genres"] = n_ad
    C["appdetails_order_same_nest"] = int(agree)
    C["appdetails_sorted_same_nest"] = int(agree_a)
    # added games
    d = os.path.join(raw, "steam", SUB)
    ids = sorted(int(x) for x in m.loc[m.found & (m.source_list == "topsellers"), "appid"])
    miss = 0
    for x in ids:
        p = os.path.join(d, "%d.json" % x)
        if not os.path.exists(p):
            miss += 1
            continue
        j = json.load(open(p)).get(str(x), {})
        ad = (j.get("data") or {}) if j.get("success") else {}
        gl = [y["description"] for y in ad.get("genres", [])]
        rd = pd.to_datetime((ad.get("release_date") or {}).get("date"), format="mixed", errors="coerce") if ad else pd.NaT
        pubs = ad.get("publishers") or []
        rows.append(dict(appid=x, name=ad.get("name"), type=ad.get("type"), is_free=ad.get("is_free"),
                         genres="|".join(gl), nest_genre=nest_of(gl) if gl else "Other",
                         nest_genre_alpha=nest_of(sorted(gl)) if gl else "Other", nest_tag=None,
                         release_date=rd, publisher=(pubs[0] if pubs and pubs[0] else None), source="appdetails_nl",
                         appdetails_success=bool(j.get("success"))))
    df = pd.DataFrame(rows)
    df["release_date"] = pd.to_datetime(df.release_date)
    new = df[df.source == "appdetails_nl"]
    C.update({"added_games": len(ids), "added_missing_file": miss, "added_success_false": int((new.appdetails_success == False).sum()),
              "added_type_counts": {str(k): int(v) for k, v in new.type.value_counts(dropna=False).items()},
              "added_free": int((new.is_free == True).sum()), "added_no_genre": int((new.genres == "").sum()),
              "added_no_release_date": int(new.release_date.isna().sum()),
              "added_nest_genre": {k: int(v) for k, v in new.nest_genre.value_counts().items()},
              "added_nest_genre_alpha": {k: int(v) for k, v in new.nest_genre_alpha.value_counts().items()},
              "added_nest_order_vs_alpha_same": int((new.nest_genre == new.nest_genre_alpha).sum())})
    df["exclude_reason"] = None
    df.loc[(df.source == "appdetails_nl") & (df.appdetails_success != True), "exclude_reason"] = "success_false_or_missing"
    df.loc[df.exclude_reason.isna() & (df.source == "appdetails_nl") & (df.type != "game"), "exclude_reason"] = "type_not_game"
    df.loc[df.exclude_reason.isna() & (df.is_free == True), "exclude_reason"] = "free_to_play"
    C["exclusions"] = {str(k): int(v) for k, v in df.exclude_reason.value_counts(dropna=False).items()}
    os.makedirs(a.out, exist_ok=True)
    df.to_parquet(out, index=False)
    json.dump(C, open(os.path.join(a.out, "games_nests_checks.json"), "w"), indent=1, default=str)
    print(json.dumps(C, indent=1, default=str))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="steam_data root on scratch")
    ap.add_argument("--id-map", default="output/itad/id_map.parquet")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--out", default="output/nested_logit")
    ap.add_argument("--sleep", type=float, default=1.5)
    ap.add_argument("--limit", type=int, default=0, help="fetch at most this many (test)")
    ap.add_argument("--build", action="store_true")
    a = ap.parse_args()
    if a.sleep < 1.5:
        sys.exit("--sleep below 1.5 s is not allowed (rule L3)")
    return build(a) if a.build else download(a)


if __name__ == "__main__":
    sys.exit(main())
