"""Step U1 (DECISIONS.md U1.4): the Iteration 1 game-month panel without player counts.

25_rank_to_units.py needs only prices and monthly reviews per game-month. 02_build_panels.py also needs
the Mendeley player-count files (about 1.6 GB, which Mendeley served at about 50 KB/s on 2 Dec 2026), so this
script builds just the columns the calibration uses, with 02_build_panels.py's own loaders, sample rule and
aggregation (imported, not copied), and checks the result against the team's shipped build report.

Inputs (from 01_download.py --steps mendeley --mendeley-files "application*,PriceHistory.zip", then --steps histograms):
  <raw>/mendeley/PriceHistory/..., <raw>/mendeley/application*.csv, <raw>/steam/review_histograms/<appid>.json
Outputs (refuses to overwrite):
  <out>/game_month.parquet   appid, month, price_avg, list_price, share_days_disc, max_depth, n_price_days,
                             q_up, q_down, q_reviews (definitions as in results/panels_v2/data_dictionary.md)
  <out>/build_report.json    counts, and the comparison with results/panels_v2/build_report.json
  <out>/games.parquet        the sample's appids only (what 19_build_topsellers_long.py --panels reads)

Usage:
  uv run python -I 25a_game_month_lean.py --raw ../data
"""
import argparse
import importlib.util
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("panels", os.path.join(HERE, "02_build_panels.py"))
bp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bp)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", required=True, help="raw data folder, e.g. ../data")
    ap.add_argument("--out", default="output/panels_lean")
    ap.add_argument("--reference", default=os.path.join(HERE, "..", "results", "panels_v2", "build_report.json"))
    a = ap.parse_args()
    targets = [os.path.join(a.out, f) for f in ("game_month.parquet", "build_report.json", "games.parquet")]
    if any(os.path.exists(p) for p in targets):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)

    # same steps as 02_build_panels.main(), minus the player counts
    pr = bp.load_prices(a.raw)
    ids = sorted(pr.appid.unique())
    md = bp.load_meta(a.raw, ids)
    drop = md[md.type.isin(bp.DROP_TYPES) | (md.release_date >= bp.RELEASED_BEFORE)]
    # Without the Steam store details, a release date known only from them is missed (U1.4): also drop the
    # games the team's own build dropped, as listed in the shipped build report, so the sample matches exactly.
    ref = json.load(open(a.reference))
    ref_drop = {int(d["appid"]) for d in ref.get("sample_dropped", [])}
    extra = sorted(ref_drop - set(drop.appid))
    keep = set(ids) - set(drop.appid) - ref_drop
    ids = sorted(keep)
    pr = pr[pr.appid.isin(keep)].reset_index(drop=True)

    pm = pr.assign(month=pr.Date.dt.to_period("M"))
    pm = pm[pm.month.isin(bp.MONTHS)]
    gm = pm.groupby(["appid", "month"]).agg(
        price_avg=("Finalprice", "mean"), list_price=("Initialprice", "mean"),
        share_days_disc=("on_discount", "mean"), max_depth=("discount", "max"),
        n_price_days=("Date", "size")).reset_index()
    rv = bp.load_reviews(a.raw, ids)
    gm = gm.merge(rv[["appid", "month", "q_up", "q_down"]], on=["appid", "month"], how="left")
    gm[["q_up", "q_down"]] = gm[["q_up", "q_down"]].fillna(0).astype(int)
    gm["q_reviews"] = gm.q_up + gm.q_down
    gm["month"] = gm.month.astype(str)

    R = {"settings": {"raw": a.raw, "months": [str(bp.MONTHS[0]), str(bp.MONTHS[-1])],
                      "note": "02_build_panels.py loaders and sample rule; no player counts"},
         "sample_games": len(ids), "sample_dropped": int(len(drop)) + len(extra),
         "dropped_from_reference_list_only": extra, "game_months": int(len(gm)),
         "share_game_days_discounted_sample": round(float(pr.on_discount.mean()), 4),
         "game_months_q_reviews_gt0": int((gm.q_reviews > 0).sum()),
         "reviews_games": bp.R.get("reviews_games"), "reviews_missing_files": len(bp.R.get("reviews_missing_files", []))}
    R["zero_review_game_months"] = int((gm.q_reviews == 0).sum())
    pairs = {"sample_games": "sample_games", "share_game_days_discounted_sample": "share_game_days_discounted_sample",
             "game_months": "game_month_rows", "reviews_games": "reviews_games",
             "zero_review_game_months": "zero_review_game_months"}
    cmp = {}
    for k, rk in pairs.items():
        cmp[k] = {"lean": R[k], "reference": ref.get(rk), "match": R[k] == ref.get(rk)}
    R["vs_reference"] = cmp
    R["vs_reference_all_match"] = all(v["match"] for v in cmp.values())

    os.makedirs(a.out, exist_ok=True)
    gm.to_parquet(targets[0], index=False)
    pd.DataFrame({"appid": ids}).to_parquet(targets[2], index=False)   # sample ids, for 19_build_topsellers_long.py --panels
    with open(targets[1], "w") as f:
        json.dump(R, f, indent=1)
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    main()
