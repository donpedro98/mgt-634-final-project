"""Phase 4 diagnostics: why the IV demand estimates fail the validity rules (alpha > 0, 0 <= lambda < 1).

Changes one thing at a time, starting from spec (b) 2SLS logit and (c) 2SLS nested logit (nest = genre and tag):
instrument set (sale interactions only, rival characteristics only, each instrument alone), month FE on/off,
and the sale_share control. Also reports the reduced form (demeaned y on each instrument).
Reuses the data and share code of 04_demand.py.

Usage: uv run python -I 04b_demand_diagnostics.py --panels output/panels_v2 --out output/demand/diagnostics
"""
import argparse
import importlib.util
import os
import sys

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS, IVGMM

spec = importlib.util.spec_from_file_location("demand", os.path.join(os.path.dirname(os.path.abspath(__file__)), "04_demand.py"))
dm_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dm_mod)


def fit(gm, nest, nested, Z, month_fe, sale_ctrl=True):
    d = dm_mod.shares(gm, "nest_" + nest, 1.0, False)
    x = [v for v in dm_mod.X_VARS if sale_ctrl or v != "sale_share"]
    if month_fe:
        x = [v for v in x if v not in ("december", "sale_share")]
        md = pd.get_dummies(d.month, prefix="m", drop_first=True).astype(float)
        d = pd.concat([d, md], axis=1)
        x += list(md.columns)
    endog = ["price_avg"] + (["ln_sjg"] if nested else [])
    Zr = [z + "_" + nest if z in dm_mod.Z_RIVAL else z for z in Z]
    d, dm = dm_mod.demean(d, ["y"] + x + endog + Zr)
    cl = pd.Series(pd.factorize(d.appid)[0], index=d.index)
    r = IV2SLS(dm.y, dm[x], dm[endog], dm[Zr]).fit(cov_type="clustered", clusters=cl)
    fs = r.first_stage.diagnostics
    out = dict(alpha=-r.params["price_avg"], alpha_se=r.std_errors["price_avg"],
               lam=r.params["ln_sjg"] if nested else 0.0, lam_se=r.std_errors["ln_sjg"] if nested else 0.0,
               F_price=fs.loc["price_avg", "f.stat"], F_lnsjg=fs.loc["ln_sjg", "f.stat"] if nested else np.nan, n=int(r.nobs))
    if len(Zr) > len(endog):
        g = IVGMM(dm.y, dm[x], dm[endog], dm[Zr], weight_type="clustered", clusters=cl.values).fit(cov_type="clustered", clusters=cl)
        out["J"], out["J_p"] = g.j_stat.stat, g.j_stat.pval
    out["valid"] = bool(out["alpha"] > 0 and 0 <= out["lam"] < 1)
    return out


def reduced_form(gm, nest, month_fe):
    d = dm_mod.shares(gm, "nest_" + nest, 1.0, False)
    x = list(dm_mod.X_VARS)
    if month_fe:
        x = [v for v in x if v not in ("december", "sale_share")]
        md = pd.get_dummies(d.month, prefix="m", drop_first=True).astype(float)
        d = pd.concat([d, md], axis=1)
        x += list(md.columns)
    Z = dm_mod.Z_SALE + [z + "_" + nest for z in dm_mod.Z_RIVAL]
    d, dm = dm_mod.demean(d, ["y", "price_avg", "ln_sjg"] + x + Z)
    cl = pd.Series(pd.factorize(d.appid)[0], index=d.index)
    rows = []
    for z in Z:
        for dep in ["y", "price_avg", "ln_sjg"]:
            r = IV2SLS(dm[dep], dm[x + [z]], None, None).fit(cov_type="clustered", clusters=cl)
            rows.append(dict(nest=nest, month_fe=month_fe, instrument=z, dependent=dep, coef=r.params[z], se=r.std_errors[z], t=r.tstats[z]))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panels", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if os.path.exists(os.path.join(a.out, "diagnostics.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(a.out, exist_ok=True)
    gm, _ = dm_mod.load(a.panels)
    ZS, ZR = dm_mod.Z_SALE, dm_mod.Z_RIVAL
    rows = []
    for nest in ["genre", "tag"]:
        for mfe in [False, True]:
            sets = [("all 8", ZS + ZR), ("sale interactions (3)", ZS), ("rival characteristics (5)", ZR)]
            for lab, Z in sets:
                for nested in [False, True]:
                    rows.append(dict(step="instrument set", nest=nest, month_fe=mfe, model="nested logit" if nested else "logit",
                                     instruments=lab, sale_control=True) | fit(gm, nest, nested, Z, mfe))
            for z in ZS + ZR:                               # just-identified logit, one instrument at a time
                rows.append(dict(step="single instrument", nest=nest, month_fe=mfe, model="logit", instruments=z, sale_control=True)
                            | fit(gm, nest, False, [z], mfe))
            if not mfe:
                for nested in [False, True]:
                    rows.append(dict(step="drop sale_share control", nest=nest, month_fe=mfe, model="nested logit" if nested else "logit",
                                     instruments="all 8", sale_control=False) | fit(gm, nest, nested, ZS + ZR, mfe, sale_ctrl=False))
            print("done: nest %s, month FE %s" % (nest, mfe), flush=True)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(a.out, "diagnostics.csv"), index=False)
    rf = pd.DataFrame([r for nest in ["genre", "tag"] for mfe in [False, True] for r in reduced_form(gm, nest, mfe)])
    rf.to_csv(os.path.join(a.out, "reduced_form.csv"), index=False)
    pd.set_option("display.width", 250)
    print(t.round(4).to_string())
    print(rf[rf.nest == "genre"].round(4).to_string())


if __name__ == "__main__":
    main()
