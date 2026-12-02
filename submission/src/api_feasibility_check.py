"""Feasibility check of the live Steam endpoints on games from the Mendeley sample.

Usage: uv run python -I api_feasibility_check.py RAW_DIR OUT_DIR
  - review histogram (monthly up/down counts) for 25 random sample games
  - store appdetails for 10 of them
  - how many pages of the new reviews API (IUserReviewsService/GetAppReviews) it takes
    to reach April 2019 for one mid-sized game
Writes OUT_DIR/api_check.json. Polite: one request per ~1.5 s.
"""
import glob
import json
import os
import random
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

sys.stdout.reconfigure(encoding="utf-8")
RAW, OUT = sys.argv[1], sys.argv[2]
UA = {"User-Agent": "Mozilla/5.0 (research feasibility check)"}


def get(url):
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            body = r.read()
        return json.loads(body), time.time() - t
    except Exception as e:  # noqa: BLE001
        return {"_error": str(e)}, time.time() - t


paid = sorted(int(os.path.splitext(os.path.basename(f))[0]) for f in glob.glob(os.path.join(RAW, "price", "**", "*.csv"), recursive=True))
random.seed(634)
sample = random.sample(paid, 25)
R = {"histogram": [], "appdetails": []}
for a in sample:
    j, dt = get(f"https://store.steampowered.com/appreviewhistogram/{a}?l=english&review_score_preference=0")
    ok = isinstance(j, dict) and j.get("success") == 1 and j["results"].get("rollups")
    first = datetime.fromtimestamp(j["results"]["rollups"][0]["date"], timezone.utc).strftime("%Y-%m") if ok else None
    R["histogram"].append(dict(appid=a, ok=bool(ok), months=len(j["results"]["rollups"]) if ok else 0, first=first,
                               rollup=j["results"].get("rollup_type") if ok else None, secs=round(dt, 2)))
    time.sleep(1.5)
for a in sample[:10]:
    j, dt = get(f"https://store.steampowered.com/api/appdetails?appids={a}&cc=us&l=english")
    d = j.get(str(a), {}) if isinstance(j, dict) else {}
    R["appdetails"].append(dict(appid=a, ok=bool(d.get("success")), has_price=bool(d.get("data", {}).get("price_overview")),
                                genres=[g["description"] for g in d.get("data", {}).get("genres", [])], secs=round(dt, 2)))
    time.sleep(1.5)

# reviews API paging depth for a mid-sized game (median total reviews among histogram successes)
tot = []
for h in R["histogram"]:
    if h["ok"]:
        j, _ = get(f"https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?appid={h['appid']}&num_per_page=1&language=all&filter=recent&cursor=%2A")
        n = j.get("response", {}).get("query_summary", {}).get("total_reviews") if isinstance(j, dict) else None
        tot.append((n or 0, h["appid"]))
        time.sleep(1.0)
tot.sort()
R["total_reviews_sample"] = [t for t, _ in tot]
n_mid, app_mid = tot[len(tot) // 2]
cursor, pages, oldest, t0 = "*", 0, None, time.time()
target = datetime(2019, 4, 1, tzinfo=timezone.utc).timestamp()
while pages < 120:
    url = ("https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?appid=%d&num_per_page=100&language=all"
           "&filter=recent&purchase_type=all&cursor=%s" % (app_mid, urllib.parse.quote(cursor)))
    j, _ = get(url)
    rv = j.get("response", {}).get("reviews", []) if isinstance(j, dict) else []
    pages += 1
    if not rv:
        break
    oldest = min(r["timestamp_created"] for r in rv)
    cursor = j["response"].get("cursor") or ""
    if oldest < target or not cursor:
        break
    time.sleep(1.0)
R["paging_test"] = dict(appid=app_mid, total_reviews=n_mid, pages=pages, secs=round(time.time() - t0, 1),
                        oldest=datetime.fromtimestamp(oldest, timezone.utc).strftime("%Y-%m-%d") if oldest else None,
                        reached_apr_2019=bool(oldest and oldest < target))
h = R["histogram"]
R["summary"] = dict(histogram_ok=sum(x["ok"] for x in h), histogram_n=len(h),
                    histogram_monthly=all(x["rollup"] == "month" for x in h if x["ok"]),
                    appdetails_ok=sum(x["ok"] for x in R["appdetails"]), appdetails_with_price=sum(x["has_price"] for x in R["appdetails"]),
                    median_secs=sorted(x["secs"] for x in h)[len(h) // 2])
os.makedirs(OUT, exist_ok=True)
json.dump(R, open(os.path.join(OUT, "api_check.json"), "w"), indent=1)
print(json.dumps(R["summary"], indent=1)); print("paging:", R["paging_test"]); print("total reviews in sample:", R["total_reviews_sample"])
print("appdetails:", [(x["appid"], x["ok"], x["has_price"], x["genres"][:2]) for x in R["appdetails"]])
