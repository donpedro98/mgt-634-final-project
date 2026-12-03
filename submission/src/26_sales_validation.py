"""SALES_VALIDATION_RUNBOOK.md step V3: do our sales stand-ins track developers' own published Steam sales?

Input: output/sales_validation/cases.csv (V2: one row per qualifying case; columns case_id, appid, discount_start
  [YYYY-MM-DD or YYYY-MM], sale_group [publisher_timed / platform_sale], real_lift [ln(sales per day in the discount
  window / per day in the baseline)], plus descriptive columns).
Steam review histograms for the case games (same public endpoint as 01_download.py, >= 1.5 s between requests) are
  saved to <raw>/steam/review_histograms_validation/<appid>.json (kept on scratch; not redistributed).
Stand-ins for each case (pre-registered in DECISIONS.md, V0):
  review lift = ln q_m - mean(ln q_{m-3..m-1}), q = monthly review count (all rollups summed to calendar months),
    m = month the discount starts; requires q > 0 in all four months.
  top-100 lift = mean top-100 indicator in weeks 0-1 minus weeks -4..-1 (Steam weekly Top Sellers, weeks start on
    Tuesday, output/itad/topsellers_2019_2026.parquet); only for games with >= 4 top-100 weeks (the X6.A universe rule)
    and a discount start known to the day.
Comparison: Spearman rho (bootstrap 95% CI, 2,000 resamples, seed 634), share of cases with both lifts positive,
  OLS slope of review lift on real lift (bootstrap CI), and the same by sale group if each has >= 8 cases.

Output: output/sales_validation/ {comparison.csv, summary.json, fig_check_real_vs_review.csv, figures/...}

Example:
  sbatch --job-name=v3_sales --mem=8G --time=00:30:00 run_py.sbatch 26_sales_validation.py
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

UA = {"User-Agent": "Mozilla/5.0 (academic research; MGT634 course project)"}
URL = "https://store.steampowered.com/appreviewhistogram/%d?l=english&review_score_preference=0"
SEED = 634
NBOOT = 2000


def fetch(url, tries=5, timeout=60):
    wait = 5
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if k < tries - 1 and not (isinstance(e, urllib.error.HTTPError) and e.code not in (429, 500, 502, 503, 504)):
                time.sleep(wait)
                wait *= 2
                continue
            raise


def histograms(raw, appids, sleep):
    d = os.path.join(raw, "steam", "review_histograms_validation")
    os.makedirs(d, exist_ok=True)
    failed = []
    for a in appids:
        p = os.path.join(d, "%d.json" % a)
        if os.path.exists(p):
            continue
        try:
            j = json.loads(fetch(URL % a))
            if j.get("success") == 1:
                json.dump(j, open(p + ".part", "w"))
                os.replace(p + ".part", p)
            else:
                failed.append(a)
        except Exception as e:  # logged; the case gets no review lift
            print("histogram %d failed: %s" % (a, e), flush=True)
            failed.append(a)
        time.sleep(sleep)
    rows, types = [], {}
    for a in appids:
        p = os.path.join(d, "%d.json" % a)
        if not os.path.exists(p):
            continue
        r = json.load(open(p)).get("results", {})
        types[int(a)] = r.get("rollup_type")
        for x in r.get("rollups", []):
            m = pd.Timestamp(x["date"], unit="s", tz="UTC").tz_localize(None).to_period("M")
            rows.append((int(a), m, x["recommendations_up"] + x["recommendations_down"]))
    q = pd.DataFrame(rows, columns=["appid", "month", "q"]).groupby(["appid", "month"], as_index=False).q.sum()
    return q, types, failed


def review_lift(q, appid, month):
    s = q[q.appid == appid].set_index("month").q
    ms = [month - k for k in (0, 1, 2, 3)]
    v = [s.get(m, 0) for m in ms]   # a month with no rollup had no reviews
    if min(v) <= 0:
        return np.nan, v
    return float(np.log(v[0]) - np.mean(np.log(v[1:]))), v


def top100_lift(ts, appid, day):
    g = ts[ts.appid == appid]
    if len(g) < 4 or pd.isna(day):
        return np.nan
    wk0 = day - pd.Timedelta(days=(day.day_of_week - 1) % 7)
    weeks = set(g.week_start)
    first, last = ts.week_start.min(), ts.week_start.max()
    w = lambda k: wk0 + pd.Timedelta(weeks=k)  # noqa: E731
    if w(-4) < first or w(1) > last:
        return np.nan
    ind = lambda k: float(w(k) in weeks)  # noqa: E731
    return (ind(0) + ind(1)) / 2 - np.mean([ind(k) for k in (-4, -3, -2, -1)])


def spearman(x, y):
    return float(pd.Series(x).corr(pd.Series(y), method="spearman"))


def stats(d, label):
    d = d.dropna(subset=["real_lift", "review_lift"])
    n = len(d)
    out = dict(group=label, n=int(n))
    if n < 3:
        return out
    x, y = d.real_lift.to_numpy(float), d.review_lift.to_numpy(float)
    rng = np.random.RandomState(SEED)
    rho_b, slope_b = [], []
    for _ in range(NBOOT):
        i = rng.randint(0, n, n)
        if np.std(x[i]) > 0 and np.std(y[i]) > 0:
            rho_b.append(spearman(x[i], y[i]))
            slope_b.append(np.polyfit(x[i], y[i], 1)[0])
    slope, icpt = np.polyfit(x, y, 1)
    out.update(spearman=spearman(x, y), spearman_ci95=[float(np.nanpercentile(rho_b, 2.5)), float(np.nanpercentile(rho_b, 97.5))],
               both_positive_share=float(np.mean((x > 0) & (y > 0))), real_positive_share=float(np.mean(x > 0)),
               review_positive_share=float(np.mean(y > 0)), ols_slope=float(slope), ols_intercept=float(icpt),
               ols_slope_ci95=[float(np.percentile(slope_b, 2.5)), float(np.percentile(slope_b, 97.5))],
               mean_real_lift=float(x.mean()), mean_review_lift=float(y.mean()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", default="output/sales_validation/cases.csv")
    ap.add_argument("--raw", default="/gpfs/scratch60/%s/steam_data" % os.environ.get("USER", "ddn23"))
    ap.add_argument("--topsellers", default="output/itad/topsellers_2019_2026.parquet")
    ap.add_argument("--out", default="output/sales_validation")
    ap.add_argument("--sleep", type=float, default=1.5)
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "comparison.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    C = pd.read_csv(a.cases)
    C = C[C.appid.notna()].copy()
    C["appid"] = C.appid.astype(int)
    C["start_month"] = pd.PeriodIndex(C.discount_start.astype(str).str[:7], freq="M")
    C["start_day"] = pd.to_datetime(C.discount_start.where(C.discount_start.astype(str).str.len() == 10), errors="coerce")
    q, types, failed = histograms(a.raw, sorted(C.appid.unique()), a.sleep)
    ts = pd.read_parquet(a.topsellers, columns=["week_start", "appid"]) if os.path.exists(a.topsellers) else None
    rl, qs, tl = [], [], []
    for r in C.itertuples():
        v, qq = review_lift(q, r.appid, r.start_month)
        rl.append(v)
        qs.append("|".join(str(int(x)) for x in qq))
        tl.append(top100_lift(ts, r.appid, r.start_day) if ts is not None else np.nan)
    C["review_lift"], C["q_m_m1_m2_m3"], C["top100_lift"] = rl, qs, tl
    C["rollup_type"] = C.appid.map(types)
    C.drop(columns=["start_day"]).to_csv(os.path.join(a.out, "comparison.csv"), index=False)
    S = dict(n_cases=int(len(C)), n_with_review_lift=int(C.review_lift.notna().sum()),
             n_with_top100_lift=int(C.top100_lift.notna().sum()), histogram_failures=[int(x) for x in failed],
             rollup_types={str(k): int(v) for k, v in pd.Series(types).value_counts().items()},
             all=stats(C, "all"))
    groups = {g: d for g, d in C.groupby("sale_group")}
    S["by_sale_group"] = {g: stats(d, g) for g, d in groups.items() if d.review_lift.notna().sum() >= 8}
    if C.top100_lift.notna().sum() >= 3:
        d = C.dropna(subset=["real_lift", "top100_lift"])
        S["top100"] = dict(n=int(len(d)), spearman=spearman(d.real_lift, d.top100_lift))
    S["note"] = "validation check on self-selected, mostly small games; not a sales dataset"
    json.dump(S, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    F = C.dropna(subset=["real_lift", "review_lift"])[["case_id", "game_name", "sale_group", "real_lift", "review_lift"]]
    F.to_csv(os.path.join(a.out, "fig_check_real_vs_review.csv"), index=False)
    fig, ax = plt.subplots(figsize=(5, 4))
    for g, mk in (("publisher_timed", "o"), ("platform_sale", "s")):
        d = F[F.sale_group == g]
        ax.scatter(d.real_lift, d.review_lift, marker=mk, s=28, color="#555555" if mk == "o" else "#b05a2a", label=g)
    lim = [min(F.real_lift.min(), F.review_lift.min(), 0) - 0.2, max(F.real_lift.max(), F.review_lift.max()) + 0.2] if len(F) else [0, 1]
    ax.plot(lim, lim, ls="--", lw=0.8, color="#999999")
    ax.axhline(0, lw=0.6, color="#cccccc")
    ax.set_xlabel("Real sales lift (log, developer-reported)")
    ax.set_ylabel("Review lift, month of the discount (log)")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "figures", "fig_check_real_vs_review.png"), dpi=200)
    print(json.dumps(S, indent=1))


if __name__ == "__main__":
    main()
