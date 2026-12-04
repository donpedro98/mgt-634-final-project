"""Step U2: Models 1 and 3 on estimated weekly units, 2019-2026 (docs/analysis_plan.md, analysis 1; DECISIONS.md U2).

Step U1 (25_rank_to_units.py) calibrated weekly revenue R = A_t * rank^(-b). Estimated weekly units are
revenue / price paid, so

    ln units = ln A_t + b * neg_log_rank - ln p

where neg_log_rank = -ln(rank) and p is the week's average price paid (ITAD daily final prices). ln A_t is
common to every game in a week, so the week x stack fixed effects absorb it and only b is needed. Because
the outcome is linear in b, every estimate below is (b x the neg_log_rank estimate) - (the ln p estimate).
The script reports both pieces and the combination at each b in --b.

Weeks off the chart: the panel codes them as rank 101 (neg_log_rank = -ln 101), as Model 1 does. With that
floor the units lift is a lower bound for games that enter the chart (U2.2). A check restricts to units
charted in all 11 weeks of the window, where nothing is censored.

Parts
  A. Model 1 on units: 23_itad_event_studies.py's weekly stacks (same designs, universe, windows and
     controls, imported unchanged), outcomes neg_log_rank, ln p, chart-implied ln revenue
     b * neg_log_rank, and ln units(b). Weeks -4..+6, ref -1.
     A reproduction check reruns top100 on the same stacks and compares with the reference
     revenue_rank_summary.csv.
  B. Model 3 on units (weekly analogue of 23's part C): publisher-timed stacks restricted to weeks
     -4..+1; 2SLS of y on ln p with treated x week 0 and treated x week +1 as instruments and the
     week -4..-2 dummies as exogenous controls, after the two-way within transform; SEs by game.
     Elasticity of units(b) = b * (2SLS coefficient of neg_log_rank) - 1, reported directly. The -1 is not
     estimated: units are defined as revenue / price, so only b * (rank coefficient), the chart-implied revenue
     elasticity, comes from the data. Weekly and in weeks 0-1 only, so a different estimand from Model 3's
     monthly review elasticity. First-stage strength: linearmodels' robust Wald statistic, chi2(2), and F = Wald / 2.

Usage (from submission/src/; ITAD panels are never committed, so point --itad at your local copy):
  uv run python -I 28_rank_units_event_study.py --itad <folder with panels/> --out output/rank_units_u2
  options: --b 0.39,0.46,0.51,0.95  --reference ../results/itad/event_studies/revenue_rank_summary.csv
Price source: IsThereAnyDeal (isthereanydeal.com).
"""
import argparse
import importlib.util
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("es23", os.path.join(HERE, "23_itad_event_studies.py"))
es23 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(es23)

KW = es23.KW                      # weeks -4..+6
KIV = [-4, -3, -2, -1, 0, 1]
NLR_FLOOR = -np.log(101.0)
T0 = time.time()


def log(msg):
    print("%6.0fs  %s" % (time.time() - T0, msg), flush=True)


def check(cond, msg):
    if not cond:
        sys.exit("CHECK FAILED: " + msg)
    log("check ok: " + msg)


# ---------------------------------------------------------------- data
def weekly_price(gd):
    """Average daily final price over the observed days of each Tuesday-to-Monday week."""
    d = gd[gd.price_observed].copy()
    d["week_start"] = d.date.dt.normalize() - pd.to_timedelta((d.date.dt.day_of_week - 1) % 7, unit="D")
    wp = d.groupby(["appid", "week_start"], as_index=False).agg(price_paid=("final_price", "mean"),
                                                                n_days=("final_price", "size"))
    check(wp.n_days.max() <= 7, "at most 7 observed days per game-week")
    return wp


def attach_price(f, weeks, wp):
    """Add the price paid in each stacked game-week (week = stack + k)."""
    n0 = len(f)
    f = f.copy()
    f["week"] = weeks[(f["stack"].to_numpy() + f.k.to_numpy())]
    f = f.merge(wp[["appid", "week_start", "price_paid", "n_days"]].rename(columns={"week_start": "week"}),
                on=["appid", "week"], how="left")
    check(len(f) == n0, "price merge keeps the row count (%d)" % n0)
    check(f.price_paid.notna().all(), "every stacked game-week has a price (all units have 7 price days in all 11 weeks)")
    check((f.n_days == 7).all(), "every stacked game-week has exactly 7 observed price days")
    return f


def drop_free_units(f):
    """ln p needs p > 0: drop stack-units with a zero price in any week of the window."""
    bad = f.groupby(["stack", "appid"]).price_paid.transform("min") <= 0
    n_units = f.groupby(["stack", "appid"]).ngroups
    n_bad = f[bad].groupby(["stack", "appid"]).ngroups
    n_bad_tr = f[bad & (f.treated == 1)].groupby(["stack", "appid"]).ngroups
    g = f[~bad].copy()
    log("free-price drop: %d of %d stack-units (%d treated), %d -> %d rows" % (n_bad, n_units, n_bad_tr, len(f), len(g)))
    return g, {"units_before": int(n_units), "units_dropped": int(n_bad), "treated_units_dropped": int(n_bad_tr),
               "rows_before": int(len(f)), "rows_after": int(len(g))}


def add_outcomes(f, bs):
    f["lnp"] = np.log(f.price_paid)
    for b in bs:
        f["lr_%.2f" % b] = b * f.neg_log_rank                  # chart-implied ln revenue (up to ln A_t)
        f["lu_%.2f" % b] = f["lr_%.2f" % b] - f.lnp
    return f


# ---------------------------------------------------------------- A. event study
def summarize(f, y, label, design):
    b, V, ks_, path, res = es23.run_es(f, y, KW, -1, label)
    i01 = [ks_.index(0), ks_.index(1)]
    i26 = [ks_.index(k) for k in range(2, 7)]
    e01, s01 = es23.lincomb(b, V, i01)
    e26, s26 = es23.lincomb(b, V, i26)
    res.update({"design": design, "avg_wk0_1": e01, "se_wk0_1": s01, "avg_wk2_6": e26, "se_wk2_6": s26,
                "pct_wk0_1": 100 * (np.exp(e01) - 1) if y != "top100" else np.nan,
                "pct_wk2_6": 100 * (np.exp(e26) - 1) if y != "top100" else np.nan})
    path["design"] = design
    return res, path


def part_a(stacks, bs, outdir):
    rows, paths = [], []
    for (design, sample), f in stacks.items():
        ys = (["top100"] if sample.startswith("pooled") else []) + ["neg_log_rank", "lnp"] + ["lr_%.2f" % b for b in bs] + ["lu_%.2f" % b for b in bs]
        for y in ys:
            res, path = summarize(f, y, sample, design)
            res["b"] = float(y[3:]) if y[:3] in ("lu_", "lr_") else np.nan
            rows.append(res)
            paths.append(path)
        log("A %s / %s: %d rows, %d events" % (design, sample, len(f),
                                               f[f.treated == 1].groupby(["stack", "appid"]).ngroups))
    summ = pd.DataFrame(rows)
    pth = pd.concat(paths, ignore_index=True)
    summ.to_csv(os.path.join(outdir, "units_event_study_summary.csv"), index=False)
    pth.to_csv(os.path.join(outdir, "coefs_units.csv"), index=False)
    return summ


# ---------------------------------------------------------------- B. weekly IV elasticity
def iv_fit(f, y):
    f = f[f.k.isin(KIV)].copy()
    cols = es23.event_dummies(f, KIV, -1)                 # D-4, D-3, D-2, D+0, D+1
    unit = (f["stack"].astype(np.int64) * 10_000_000 + f.appid.astype(np.int64)).to_numpy()
    tim = (f["stack"].astype(np.int64) * 100 + (f.k + 50)).to_numpy()
    names = [y, "lnp"] + cols
    dm = pd.DataFrame(es23.demean_stack(f, names, unit, tim), columns=names)
    cl = pd.Series(pd.factorize(f.appid)[0])
    exog, inst = ["D-4", "D-3", "D-2"], ["D+0", "D+1"]
    r = IV2SLS(dm[y], dm[exog], dm[["lnp"]], dm[inst]).fit(cov_type="clustered", clusters=cl)
    fs = r.first_stage.diagnostics
    # linearmodels reports a robust Wald statistic, chi2(number of instruments), not an F; F = Wald / instruments
    check(str(fs.loc["lnp", "f.dist"]) == "chi2(%d)" % len(inst), "first-stage statistic is chi2(%d)" % len(inst))
    wald = float(fs.loc["lnp", "f.stat"])
    return {"coef": float(r.params["lnp"]), "se": float(r.std_errors["lnp"]),
            "first_stage_wald_chi2": wald, "first_stage_F": wald / len(inst), "n_obs": int(r.nobs),
            "n_events": int(f[f.treated == 1].groupby(["stack", "appid"]).ngroups), "n_games": int(f.appid.nunique())}


def part_b(stacks, bs, outdir):
    rows = []
    for (design, sample), f in stacks.items():
        if design != "publisher":
            continue
        base = iv_fit(f, "neg_log_rank")
        rows.append({"design": design, "sample": sample, "outcome": "neg_log_rank", "b": np.nan, **base})
        for b in bs:
            r = iv_fit(f, "lu_%.2f" % b)
            # the -1 is not estimated: units are defined as revenue / price, so it holds by construction
            r["elasticity_from_formula"] = b * base["coef"] - 1
            r["revenue_elasticity_chart_implied"] = b * base["coef"]
            rows.append({"design": design, "sample": sample, "outcome": "ln_units", "b": b, **r})
        log("B %s / %s: rank coef %.3f (%.3f), first-stage F %.0f (Wald %.0f)" % (design, sample, base["coef"], base["se"],
                                                                                  base["first_stage_F"], base["first_stage_wald_chi2"]))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(outdir, "units_iv_elasticity.csv"), index=False)
    return out


# ---------------------------------------------------------------- pipeline
def build_stacks(gw, wp, sp, wins, universe, bs, designs=("publisher", "platform")):
    weeks = pd.DatetimeIndex(np.sort(gw.week_start.unique()))
    stacks, info, repro = {}, {}, []
    for design in designs:
        f = es23.weekly_stacks(gw, sp, wins, design, universe)
        r_top, _ = summarize(f, "top100", "pooled", design)       # reproduction of Model 1 on the same stacks
        repro.append(r_top)
        f = attach_price(f, weeks, wp)
        f, drop = drop_free_units(f)
        f = add_outcomes(f, bs)
        info[design] = drop
        stacks[(design, "pooled_rank101_floor")] = f
        allc = f.groupby(["stack", "appid"]).top100.transform("min") == 1
        g = f[allc]
        n_tr = g[g.treated == 1].groupby(["stack", "appid"]).ngroups
        n_ct = g[g.treated == 0].groupby(["stack", "appid"]).ngroups
        info[design]["charted_all_11_weeks"] = {"treated_units": int(n_tr), "control_units": int(n_ct), "rows": int(len(g))}
        log("%s charted in all 11 weeks: %d treated, %d control units" % (design, n_tr, n_ct))
        if n_tr >= 30 and n_ct >= 30:
            # stacks need both groups; keep stacks that still have each
            ok = g.groupby("stack").treated.transform(lambda t: t.min() == 0 and t.max() == 1)
            stacks[(design, "charted_all_11_weeks")] = g[ok]
        floor_share = float((f.neg_log_rank <= NLR_FLOOR + 1e-9).mean())
        info[design]["share_rows_at_rank101_floor"] = floor_share
    return stacks, info, pd.DataFrame(repro)


def run(gw, gd, sp, wins, bs, outdir, reference=None, designs=("publisher", "platform")):
    os.makedirs(outdir, exist_ok=True)
    check(not gw.duplicated(["appid", "week_start"]).any(), "game_week has one row per game-week")
    check(np.allclose(gw.loc[gw.top100 == 0, "neg_log_rank"], NLR_FLOOR), "off-chart weeks are coded as rank 101")
    check(gw.loc[gw.top100 == 1, "rank"].between(1, 100).all(), "charted ranks are 1..100")
    cnt = gw.groupby("appid").top100.sum()
    universe = set(cnt.index[cnt >= 4])
    log("universe: %d games in the top 100 at least 4 times" % len(universe))
    wp = weekly_price(gd)
    log("weekly prices: %d game-weeks" % len(wp))
    stacks, info, repro = build_stacks(gw, wp, sp, wins, universe, bs, designs)
    S = {"b_values": bs, "universe_games": len(universe), "samples": info, "price_source": "IsThereAnyDeal (isthereanydeal.com)"}
    repro.to_csv(os.path.join(outdir, "reproduction_top100.csv"), index=False)
    if reference is not None:
        ref = pd.read_csv(reference)
        ref = ref[(ref.spec == "pooled") & (ref.outcome == "top100")].set_index("design")
        diffs = {d: float(abs(repro.set_index("design").loc[d, "avg_wk0_1"] - ref.loc[d, "avg_wk0_1"])) for d in ref.index}
        S["reproduction_max_abs_diff_top100_wk0_1"] = max(diffs.values())
        check(max(diffs.values()) < 1e-9, "Model 1 top-100 estimates reproduce the reference exactly (%s)" % diffs)
    a = part_a(stacks, bs, outdir)
    b = part_b(stacks, bs, outdir)
    S["A"] = a[["design", "spec", "outcome", "b", "avg_wk0_1", "se_wk0_1", "pct_wk0_1", "avg_wk2_6", "se_wk2_6",
                "pct_wk2_6", "pretrend_p", "n_obs", "n_treated", "n_controls"]].to_dict(orient="records")
    S["B"] = b.to_dict(orient="records")
    json.dump(S, open(os.path.join(outdir, "summary.json"), "w"), indent=1, default=float)
    return S, a, b


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--itad", default="output/itad", help="folder that holds panels/ (game_week_itad, game_day_itad, spells, windows)")
    ap.add_argument("--out", default="output/rank_units_u2")
    ap.add_argument("--b", default="0.39,0.46,0.51,0.95")
    ap.add_argument("--reference", default="../results/itad/event_studies/revenue_rank_summary.csv")
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "summary.json")):
        sys.exit("refusing to overwrite %s; pass a new --out" % a.out)
    bs = [float(x) for x in a.b.split(",")]
    P = os.path.join(a.itad, "panels")
    gw = pd.read_parquet(os.path.join(P, "game_week_itad.parquet"))
    log("game_week: %d rows" % len(gw))
    gd = pd.read_parquet(os.path.join(P, "game_day_itad.parquet"), columns=["appid", "date", "final_price", "price_observed"])
    log("game_day: %d rows" % len(gd))
    sp = pd.read_parquet(os.path.join(P, "spells_itad.parquet"))
    wins = pd.read_csv(os.path.join(P, "sale_windows_itad.csv"), parse_dates=["start", "end"])
    log("spells: %d; sale windows: %d" % (len(sp), len(wins)))
    S, A, B = run(gw, gd, sp, wins, bs, a.out, a.reference if os.path.exists(a.reference) else None)
    pd.set_option("display.width", 200)
    log("A:\n%s" % A[["design", "spec", "outcome", "avg_wk0_1", "se_wk0_1", "pct_wk0_1", "pct_wk2_6", "pretrend_p", "n_treated"]].to_string())
    log("B:\n%s" % B.to_string())
    log("done")


if __name__ == "__main__":
    main()
