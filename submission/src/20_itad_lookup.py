"""Step X2 (ITAD_EXPANSION_RUNBOOK.md): map Steam appids to ITAD game ids.

Appids to map:
  - the Mendeley sample games (output/panels_v2/games.parquet; DLC/mods already dropped there);
  - every appid ever in the weekly top 100, 2019-2026 (output/itad/topsellers_2019_2026.parquet),
    minus known non-game item types: 4 = DLC, 6 = software, 10 = hardware, 11 = soundtrack (unless
    the appid is a Mendeley game). Kept: 0 = game, 14 (Call of Duty MW3 / BO6), and missing types
    (F1 2019, MahjongSoul and a few unnamed items; unmatched ones are reported).
Bulk lookup POST /lookup/id/shop/61/v1 in batches of 100 (no documented maximum), at most 1 request
per second (itad_common). Raw responses go to scratch <data>/itad/lookup/ (resumable: batches already
saved are not re-requested).

Outputs (refuses to overwrite):
  output/itad/id_map.parquet         appid, itad_id, source_list (mendeley/topsellers/both), found
  output/itad/id_map_unmatched.csv   unmatched appids with name and item_type
  output/itad/id_map_coverage.json   shares found by source list; the exclusion counts

Example:
  sbatch --job-name=itad_lookup run_py.sbatch 20_itad_lookup.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # python -I drops the script dir
import itad_common as ic  # noqa: E402

BATCH = 100
NON_GAME_TYPES = [4, 6, 10, 11]   # Steam chart item_type: DLC, software, hardware, soundtrack


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="steam_data root on scratch")
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--topsellers", default="output/itad/topsellers_2019_2026.parquet")
    ap.add_argument("--out", default="output/itad")
    a = ap.parse_args()
    outs = {k: os.path.join(a.out, f) for k, f in
            (("map", "id_map.parquet"), ("unm", "id_map_unmatched.csv"), ("cov", "id_map_coverage.json"))}
    for p in outs.values():
        if os.path.exists(p):
            sys.exit("refusing to overwrite %s; pass a new --out" % p)
    raw_dir = os.path.join(os.path.expanduser(a.data), "itad", "lookup")
    os.makedirs(raw_dir, exist_ok=True)
    lf = open(os.path.join(raw_dir, "_lookup.log"), "a")

    client, _ = ic.check_key(lf)

    games = pd.read_parquet(os.path.join(a.panels, "games.parquet"), columns=["appid", "name"])
    men = set(games["appid"].astype(int))
    ts = pd.read_parquet(a.topsellers, columns=["appid", "item_type", "name"])
    ts_types = ts.groupby("appid")["item_type"].agg(lambda s: s.dropna().iloc[0] if s.notna().any() else pd.NA)
    ts_names = ts.groupby("appid")["name"].first()
    non_game = ts_types.isin(NON_GAME_TYPES).fillna(False)
    keep_ts = set(ts_types.index[~non_game]) | (set(ts_types.index) & men)
    excluded = ts_types[~ts_types.index.isin(keep_ts) & ~ts_types.index.isin(men)]
    tsl = set(keep_ts)

    appids = sorted(men | tsl)
    ic.log("to map: %d (Mendeley %d, top-seller games %d, overlap %d); excluded top-seller items %d %s"
           % (len(appids), len(men), len(tsl), len(men & tsl), len(excluded),
              {str(k): int(v) for k, v in excluded.value_counts(dropna=False).items()}), lf)

    result = {}
    batches = [appids[i:i + BATCH] for i in range(0, len(appids), BATCH)]
    for b, chunk in enumerate(batches):
        path = os.path.join(raw_dir, "batch_%03d.json" % b)
        if os.path.exists(path):
            saved = json.load(open(path))
            if saved.get("sent") == ["app/%d" % x for x in chunk]:
                result.update(saved["response"])
                continue
            sys.exit("%s holds a different batch; the appid list changed. Use a new --data/itad/lookup folder." % path)
        body = ["app/%d" % x for x in chunk]
        code, js, _ = client.request("POST", "/lookup/id/shop/%d/v1" % ic.STEAM_SHOP, body=body)
        if code != 200 or not isinstance(js, dict):
            ic.log("batch %d failed: HTTP %s; rerun to resume" % (b, code), lf)
            sys.exit(3)
        tmp = path + ".part"
        json.dump({"sent": body, "response": js}, open(tmp, "w"))
        os.replace(tmp, path)
        result.update(js)
        ic.log("batch %d/%d: %d of %d found" % (b + 1, len(batches), sum(v is not None for v in js.values()), len(body)), lf)

    df = pd.DataFrame({"appid": appids})
    df["itad_id"] = [result.get("app/%d" % x) for x in appids]
    df["found"] = df["itad_id"].notna()
    df["source_list"] = ["both" if (x in men and x in tsl) else ("mendeley" if x in men else "topsellers") for x in appids]
    df = df[["appid", "itad_id", "source_list", "found"]]

    names = games.set_index("appid")["name"].combine_first(ts_names)
    unm = df[~df["found"]].copy()
    unm["name"] = unm["appid"].map(names)
    unm["item_type"] = unm["appid"].map(ts_types)

    def share(mask):
        sub = df[mask]
        return {"n": int(len(sub)), "found": int(sub["found"].sum()), "share": round(float(sub["found"].mean()), 4)}

    cov = {"n_appids": len(df), "n_requests": client.n_requests,
           "mendeley": share(df["source_list"].isin(["mendeley", "both"])),
           "topsellers": share(df["source_list"].isin(["topsellers", "both"])),
           "topsellers_only": share(df["source_list"] == "topsellers"),
           "both": share(df["source_list"] == "both"),
           "duplicate_itad_ids": int(df.loc[df["found"], "itad_id"].duplicated(keep=False).sum()),
           "excluded_topseller_items": {"rule": "drop item_type in %s (DLC, software, hardware, soundtrack) unless a Mendeley game" % NON_GAME_TYPES,
                                        "n": int(len(excluded)),
                                        "by_item_type": {str(k): int(v) for k, v in excluded.value_counts(dropna=False).items()}}}
    os.makedirs(a.out, exist_ok=True)
    df.to_parquet(outs["map"], index=False)
    unm.to_csv(outs["unm"], index=False)
    json.dump(cov, open(outs["cov"], "w"), indent=1)
    ic.log("coverage: %s" % json.dumps(cov), lf)
    ic.log("wrote %s" % ", ".join(outs.values()), lf)


if __name__ == "__main__":
    main()
