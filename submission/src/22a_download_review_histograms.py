"""ITAD expansion, before X6 (CHECKPOINT F decision: sample = all 3,673 games): Steam review histograms
for the top-seller-only games, which have none (the 18 Nov 2026 download covered the Mendeley sample only).

Same endpoint and success check as 01_download.py (appreviewhistogram, success == 1, monthly rollups
since launch), saved to a NEW folder so the 18 Nov files stay untouched:
  <data>/steam/review_histograms_2026-11-20/<appid>.json
Standard library only; resumable (skips files on disk); failures in _failed_last_run.json.
Steam, not ITAD: no key involved. Polite rate: 1 request per second.

Example:
  sbatch --job-name=hist_ts --time=02:00:00 run_py.sbatch 22a_download_review_histograms.py --data /gpfs/scratch60/$USER/steam_data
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
URL = "https://store.steampowered.com/appreviewhistogram/%d?l=english&review_score_preference=0"
SUB = "review_histograms_2026-11-20"


def log(msg, fh=None):
    line = "%s  %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    if fh:
        fh.write(line + "\n")
        fh.flush()


def fetch(url, tries=5, timeout=60):
    """GET with retries and exponential backoff on 429 / 5xx / network errors (as 01_download.py)."""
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="steam_data root on scratch")
    ap.add_argument("--id-map", default="output/itad/id_map.parquet")
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--limit", type=int, default=0, help="fetch at most this many (test)")
    a = ap.parse_args()
    import pandas as pd   # only to read the id map

    m = pd.read_parquet(a.id_map)
    ids = sorted(int(x) for x in m.loc[m.found & (m.source_list == "topsellers"), "appid"])
    d = os.path.join(os.path.expanduser(a.data), "steam", SUB)
    os.makedirs(d, exist_ok=True)
    lf = open(os.path.join(d, "_download.log"), "a")
    todo = [x for x in ids if not os.path.exists(os.path.join(d, "%d.json" % x))]
    if a.limit:
        todo = todo[:a.limit]
    log("%s: %d top-seller-only appids, %d still to fetch" % (SUB, len(ids), len(todo)), lf)
    bad, nofail = [], 0
    for i, x in enumerate(todo, 1):
        try:
            j = json.loads(fetch(URL % x))
            if j.get("success") == 1:
                tmp = os.path.join(d, "%d.json.part" % x)
                json.dump(j, open(tmp, "w"))
                os.replace(tmp, os.path.join(d, "%d.json" % x))
            else:
                bad.append(x)
                nofail += 1
        except Exception as e:  # keep going; retried on the next run
            bad.append(x)
            log("app %d failed: %s" % (x, e), lf)
        if i % 100 == 0:
            log("%d/%d done, %d failed so far" % (i, len(todo), len(bad)), lf)
        time.sleep(a.sleep)
    json.dump(bad, open(os.path.join(d, "_failed_last_run.json"), "w"))
    log("finished; %d failed (%d answered success != 1); rerun to retry" % (len(bad), nofail), lf)


if __name__ == "__main__":
    sys.exit(main())
