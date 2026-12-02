"""Step X3 (ITAD_EXPANSION_RUNBOOK.md): download ITAD Steam price histories.

One GET /games/history/v2 per ITAD id: country=US, shops=61 (Steam), since=2019-01-01T00:00:00Z.
The endpoint has no documented pagination or cap (without `since` it returns only 3 months).
Raw output: one JSON per appid in <data>/itad/history/<appid>.json:
  {"appid", "itad_id", "fetched_at", "params", "history": [... as returned, newest first ...]}
If several appids share one ITAD id, the id is requested once and saved under each appid.

Resumable: appids already on disk are skipped, so a rerun only fills gaps (rule E3: no repeated full
pulls). Failed appids go to _failed_last_run.json. Rate limits (E2) are enforced by itad_common:
one request at a time, >= 1 s apart, Retry-After honoured, stop after 5 errors in a row.
Mendeley games are requested first, then top-seller-only games. ITAD enforced 100 requests per
5-minute window on 20 Nov 2026 (documented: 1000), so the full run uses --min-interval 3.2.

Example:
  sbatch --job-name=itad_hist run_py.sbatch 21_itad_history.py --data /gpfs/scratch60/$USER/steam_data
  ... --max 20      # small test run
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # python -I drops the script dir
import itad_common as ic  # noqa: E402

SINCE = "2019-01-01T00:00:00Z"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="steam_data root on scratch")
    ap.add_argument("--id-map", default="output/itad/id_map.parquet")
    ap.add_argument("--max", type=int, default=0, help="request at most this many ITAD ids (0 = all)")
    ap.add_argument("--min-interval", type=float, default=ic.MIN_INTERVAL,
                    help="seconds between requests (>= 1.0); 3.2 after the 429s of 20 Nov 2026")
    a = ap.parse_args()
    raw_dir = os.path.join(os.path.expanduser(a.data), "itad", "history")
    os.makedirs(raw_dir, exist_ok=True)
    lf = open(os.path.join(raw_dir, "_history.log"), "a")

    client, _ = ic.check_key(lf)
    client.min_interval = max(a.min_interval, ic.MIN_INTERVAL)
    ic.log("min interval between requests: %.1f s" % client.min_interval, lf)

    m = pd.read_parquet(a.id_map)
    m = m[m["found"]].copy()
    m["prio"] = (m["source_list"] == "topsellers").astype(int)        # Mendeley/both first
    m = m.sort_values(["prio", "appid"])
    m["done"] = [os.path.exists(os.path.join(raw_dir, "%d.json" % x)) for x in m["appid"]]
    todo = m[~m["done"]]
    groups = list(todo.groupby("itad_id", sort=False)["appid"].apply(list).items())   # keeps priority order
    if a.max:
        groups = groups[:a.max]
    ic.log("history: %d appids found in id map, %d on disk, %d ITAD ids to request now"
           % (len(m), int(m["done"].sum()), len(groups)), lf)

    params = {"country": "US", "shops": ic.STEAM_SHOP, "since": SINCE}
    failed, n_ok = [], 0
    try:
        for i, (itad_id, appids) in enumerate(groups, 1):
            code, js, _ = client.request("GET", "/games/history/v2", dict(params, id=itad_id))
            if code != 200 or not isinstance(js, list):
                failed += appids
                ic.log("id %s (appids %s): HTTP %s" % (itad_id, appids, code), lf)
            else:
                stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
                for appid in appids:
                    path = os.path.join(raw_dir, "%d.json" % appid)
                    json.dump({"appid": int(appid), "itad_id": itad_id, "fetched_at": stamp, "params": params,
                               "history": js}, open(path + ".part", "w"))
                    os.replace(path + ".part", path)
                n_ok += 1
            if i % 100 == 0:
                ic.log("history: %d/%d ids done, %d appids failed so far" % (i, len(groups), len(failed)), lf)
    except ic.TooManyErrors as e:
        rest = [x for _, ap_ in groups[i:] for x in ap_]
        ic.log("%s; %d ids not attempted (rerun to resume)" % (e, len(rest)), lf)
        failed += appids
    finally:
        json.dump([int(x) for x in failed], open(os.path.join(raw_dir, "_failed_last_run.json"), "w"))
    ic.log("history: finished; %d ids saved, %d appids failed, %d requests, %d HTTP 429s"
           % (n_ok, len(failed), client.n_requests, getattr(client, "n_429", 0)), lf)
    if client.consec_errors >= ic.MAX_CONSEC_ERRORS:
        sys.exit(3)


if __name__ == "__main__":
    main()
