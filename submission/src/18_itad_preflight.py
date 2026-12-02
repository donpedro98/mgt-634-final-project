"""Step X0 (ITAD_EXPANSION_RUNBOOK.md): ITAD preflight.

1. Key check (itad_common.check_key): ~/.itad_key exists, is a regular non-empty file with mode 600,
   and a test lookup of Steam appid 620 (Portal 2) returns HTTP 200 with a game found.
2. Confirms the endpoints we will use, with one small call each:
   GET  /service/shops/v1                 Steam's shop id (expected 61)
   POST /lookup/id/shop/61/v1             bulk Steam appid -> ITAD id
   GET  /games/history/v2                 price log, country=US, shops=61, since=2019-01-01
3. Writes output/itad/preflight.json (no key, no raw prices: only statuses, counts and dates).
   Raw responses go to scratch (<data>/itad/preflight/), per rule E3.

About 5 requests, at most 1 per second. Never overwrites: if preflight.json exists it writes
preflight_v2.json, _v3, ...

Example:
  sbatch --job-name=itad_pre run_py.sbatch 18_itad_preflight.py --data /gpfs/scratch60/$USER/steam_data
"""
import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # python -I drops the script dir
import itad_common as ic  # noqa: E402

LIMITS_DOC = {
    "source": "https://docs.isthereanydeal.com/ (OpenAPI 2.11.0, read 2026-11-20)",
    "documented": "1000 requests per 5-minute window (accounts with verified email); 429 + Retry-After when exceeded",
    "used": "1 request at a time, min 1.0 s between requests, honour Retry-After, 60 s wait on bare 429, stop after 5 errors in a row",
}


def next_free(path):
    if not os.path.exists(path):
        return path
    root, ext = os.path.splitext(path)
    k = 2
    while os.path.exists("%s_v%d%s" % (root, k, ext)):
        k += 1
    return "%s_v%d%s" % (root, k, ext)


def rate_headers(h):
    return {k: v for k, v in h.items() if any(s in k.lower() for s in ("ratelimit", "rate-limit", "retry"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="steam_data root on scratch")
    ap.add_argument("--out", default="output/itad")
    a = ap.parse_args()
    raw_dir = os.path.join(a.data, "itad", "preflight")
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(a.out, exist_ok=True)

    client, key_st = ic.check_key()
    res = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "key_file": {k: key_st[k] for k in ("path", "regular_file", "mode", "key_length")},
           "key_test": {k: key_st[k] for k in ("test_request", "test_status", "test_found", "test_game")},
           "auth": "ITAD-API-Key header (key never in URLs)",
           "limits": LIMITS_DOC, "endpoints": {}, "rate_headers_seen": rate_headers(client.last_headers)}
    itad_id = key_st["test_game"]["id"]

    # Steam's shop id
    code, js, h = client.request("GET", "/service/shops/v1", {"country": "US"})
    steam = [s for s in (js or []) if str(s.get("title", "")).lower() == "steam"]
    res["endpoints"]["GET /service/shops/v1"] = {"status": code, "n_shops": len(js or []),
                                                 "steam": steam[0] if steam else None}
    res["rate_headers_seen"].update(rate_headers(h))
    shop = steam[0]["id"] if steam else ic.STEAM_SHOP
    ic.log("shops: HTTP %s, Steam id = %s" % (code, shop))

    # bulk lookup (app/1 does not exist: expect null)
    probe = ["app/620", "app/220", "app/730", "app/1"]
    code, js, h = client.request("POST", "/lookup/id/shop/%d/v1" % shop, body=probe)
    res["endpoints"]["POST /lookup/id/shop/{shop}/v1"] = {
        "status": code, "sent": probe, "returned_keys": sorted((js or {}).keys()),
        "n_found": sum(v is not None for v in (js or {}).values()),
        "app620_matches_single_lookup": (js or {}).get("app/620") == itad_id}
    res["rate_headers_seen"].update(rate_headers(h))
    ic.log("bulk lookup: HTTP %s, %s" % (code, res["endpoints"]["POST /lookup/id/shop/{shop}/v1"]))

    # history, US Steam, since 2019-01-01
    params = {"id": itad_id, "country": "US", "shops": shop, "since": "2019-01-01T00:00:00Z"}
    code, js, h = client.request("GET", "/games/history/v2", params)
    with open(os.path.join(raw_dir, "history_620.json"), "w") as f:
        json.dump(js, f)
    rows = js or []
    ts = sorted(r["timestamp"] for r in rows)
    deals = [r["deal"] for r in rows if r.get("deal")]
    years = Counter(t[:4] for t in ts)
    res["endpoints"]["GET /games/history/v2"] = {
        "status": code, "params": {k: v for k, v in params.items() if k != "id"},
        "n_entries": len(rows), "n_null_deal": sum(r.get("deal") is None for r in rows),
        "earliest": ts[0] if ts else None, "latest": ts[-1] if ts else None,
        "entries_by_year": dict(sorted(years.items())),
        "shops_in_response": sorted({r["shop"]["id"] for r in rows}),
        "currencies": sorted({d["price"]["currency"] for d in deals}),
        "cut_values": sorted({d["cut"] for d in deals}),
        "order": ("newest first" if len(rows) > 1 and rows[0]["timestamp"] > rows[-1]["timestamp"] else "oldest first/1 row"),
        "reaches_2019": bool(ts) and ts[0] < "2020-01-01"}
    res["rate_headers_seen"].update(rate_headers(h))
    ic.log("history: HTTP %s, %s" % (code, {k: res["endpoints"]["GET /games/history/v2"][k]
                                            for k in ("n_entries", "earliest", "latest", "reaches_2019")}))

    res["n_requests"] = client.n_requests
    out = next_free(os.path.join(a.out, "preflight.json"))
    with open(out, "w") as f:
        f.write(ic.redact(json.dumps(res, indent=1)))
    ic.log("wrote %s" % out)


if __name__ == "__main__":
    main()
