"""Step X1 (ITAD_EXPANSION_RUNBOOK.md): long weekly top-sellers panel, 2019-01 to 2026-11.

Reads every weekly JSON that 10_download_topsellers.py saved in <data>/steam/topsellers/ (run first:
10_download_topsellers.py --skip-panel --through <last full week>) and writes
output/itad/topsellers_2019_2026.parquet with one row per week x rank:
  week_start, appid, rank, last_week_rank, consecutive_weeks, in_mendeley_sample, item_type, name
(item_type and name are kept for the non-game rule in X2) plus topsellers_2019_2026_checks.json.

Does not touch output/topsellers/ (the other session's 2019-2020 panel). Refuses to overwrite.

Example:
  sbatch --job-name=ts_long run_py.sbatch 19_build_topsellers_long.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import glob
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

import pandas as pd

FIRST_WEEK = date(2019, 1, 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="steam_data root on scratch")
    ap.add_argument("--panels", default="output/panels_v2", help="folder with games.parquet (Mendeley sample)")
    ap.add_argument("--out", default="output/itad")
    ap.add_argument("--through", default="", help="last week_start to include, YYYY-MM-DD (default: last file on disk)")
    a = ap.parse_args()

    out_pq = os.path.join(a.out, "topsellers_2019_2026.parquet")
    out_js = os.path.join(a.out, "topsellers_2019_2026_checks.json")
    for p in (out_pq, out_js):
        if os.path.exists(p):
            sys.exit("refusing to overwrite %s; pass a new --out" % p)

    raw_dir = os.path.join(os.path.expanduser(a.data), "steam", "topsellers")
    files = sorted(glob.glob(os.path.join(raw_dir, "US_????-??-??.json")))
    on_disk = [date.fromisoformat(os.path.basename(f)[3:13]) for f in files]
    last = date.fromisoformat(a.through) if a.through else max(on_disk)
    expected = []
    d = FIRST_WEEK
    while d <= last:
        expected.append(d)
        d += timedelta(days=7)
    missing = sorted(set(expected) - set(on_disk))

    rows, echoed = [], {}
    for d in expected:
        path = os.path.join(raw_dir, "US_%s.json" % d)
        if not os.path.exists(path):
            continue
        r = json.load(open(path))["response"]
        ws = datetime.fromtimestamp(int(r["start_date"]), tz=timezone.utc).date()
        echoed[str(d)] = str(ws)
        for x in r["ranks"]:
            it = x.get("item", {})
            rows.append({"week_start": ws, "requested_week": d, "appid": int(x["appid"]), "rank": int(x["rank"]),
                         "last_week_rank": x.get("last_week_rank"), "consecutive_weeks": x.get("consecutive_weeks"),
                         "item_type": it.get("type"), "name": it.get("name")})
    df = pd.DataFrame(rows)
    for c in ("week_start", "requested_week"):
        df[c] = pd.to_datetime(df[c])
    for c in ("last_week_rank", "consecutive_weeks", "item_type"):
        df[c] = df[c].astype("Int64")
    sample = set(pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid"])["appid"].astype(int))
    df["in_mendeley_sample"] = df["appid"].isin(sample)

    per_week = df.groupby("week_start")["rank"].agg(["size", "nunique", "min", "max"])
    full = (per_week["size"] == 100) & (per_week["nunique"] == 100) & (per_week["min"] == 1) & (per_week["max"] == 100)
    n_weeks = int(df["week_start"].nunique())
    checks = {
        "first_week": str(expected[0]), "last_week": str(expected[-1]),
        "weeks_expected": len(expected), "weeks_missing_on_disk": [str(x) for x in missing],
        "weeks_loaded": int(df["requested_week"].nunique()), "weeks_distinct_echoed": n_weeks,
        "no_duplicate_weeks": bool(n_weeks == df["requested_week"].nunique()),
        "echoed_equals_requested": bool((df["week_start"] == df["requested_week"]).all()),
        "all_weeks_tuesday": bool((df["week_start"].dt.dayofweek == 1).all()),
        "rows_per_week_min_max": [int(per_week["size"].min()), int(per_week["size"].max())],
        "weeks_not_exactly_ranks_1_to_100": [str(w.date()) for w in per_week.index[~full]],
        "appid_unique_within_week": bool(not df.duplicated(["week_start", "appid"]).any()),
        "rows": int(len(df)),
        "distinct_appids_ever_top100": int(df["appid"].nunique()),
        "distinct_appids_ever_top100_item_type_0": int(df.loc[df["item_type"] == 0, "appid"].nunique()),
        "item_type_counts_rows": {str(k): int(v) for k, v in df["item_type"].value_counts(dropna=False).items()},
        "distinct_mendeley_games_ever_top100": int(df.loc[df["in_mendeley_sample"], "appid"].nunique()),
        "distinct_appids_by_year": {str(k): int(v) for k, v in df.groupby(df["week_start"].dt.year)["appid"].nunique().items()},
        "mendeley_rows_per_week_mean_by_year": {str(k): round(float(v), 2) for k, v in
                                                df.groupby(df["week_start"].dt.year)["in_mendeley_sample"].sum()
                                                .div(df.groupby(df["week_start"].dt.year)["week_start"].nunique()).items()},
    }
    for k, v in checks.items():
        print("check %s: %s" % (k, v), flush=True)
    if not checks["no_duplicate_weeks"]:
        sys.exit("duplicate weeks in the echoed start_date; nothing written")

    cols = ["week_start", "appid", "rank", "last_week_rank", "consecutive_weeks", "in_mendeley_sample", "item_type", "name"]
    df = df.sort_values(["week_start", "rank"])[cols].reset_index(drop=True)
    os.makedirs(a.out, exist_ok=True)
    df.to_parquet(out_pq, index=False)
    json.dump(checks, open(out_js, "w"), indent=1)
    print("wrote %s and %s" % (out_pq, out_js), flush=True)


if __name__ == "__main__":
    main()
