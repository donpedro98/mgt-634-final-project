"""Phase 6 (optional): predict the first-week player lift of a discount (runbook section 7).

Outcome, per clean discount spell (no discount in the 14 days before):
  lift = [mean log(players+1), days 0..6] - [mean log(players+1), days -7..-1]
         minus the median of the same change among games with no discount on any day -7..+6 (same calendar days).
Features: depth, sale context (overlaps / starts in a platform sale), nest (both definitions), age, cumulative review
  score (previous month), top-30 user tags (dummies), list price, pre-period player level.
Models: LASSO (CV on the training set) and gradient boosting; baselines: training mean and depth-only OLS.
Split: train = events whose first week ends before the Summer 2020 sale (start <= 2020-06-18);
  test = events starting in the Summer 2020 sale window (2020-06-25 .. 2020-07-08).

Usage: python -I 06_predict_lift.py --panels output/panels_v2 --out output/prediction

06b_predict_lift_v2.py (PREDICTION_RUNBOOK.md, 1 Dec 2026): a copy of 06_predict_lift.py. Without --v2 it runs v1
unchanged (default --out output/_repro_check/06b, the P1 reproduction check). --v2 adds Model 8 v2 (Class 22 method:
forward validation, baselines, forest, model average; test scored once). See PREDICTION_RUNBOOK.md section 3.1.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LassoCV, LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OLIVE, RUST, GRAY = "#636e4f", "#993f2a", "#999999"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#cccccc", "axes.grid": True,
                     "grid.color": "#eeeeee", "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.spines.top": False,
                     "axes.spines.right": False, "xtick.color": "#666666", "ytick.color": "#666666",
                     "axes.labelcolor": "#666666", "figure.facecolor": "white", "axes.facecolor": "white",
                     "savefig.dpi": 200, "savefig.bbox": "tight"})
TRAIN_END = pd.Timestamp("2020-06-18")
TEST = (pd.Timestamp("2020-06-25"), pd.Timestamp("2020-07-08"))
N_TAGS = 30
SEED = 634


def build(panels):
    gd = pd.read_parquet(os.path.join(panels, "game_day.parquet"), columns=["appid", "date", "on_discount", "price_observed"])
    pl = pd.read_parquet(os.path.join(panels, "players_daily.parquet"), columns=["appid", "date", "players_mean"])
    sp = pd.read_parquet(os.path.join(panels, "spells.parquet"))
    gs = pd.read_parquet(os.path.join(panels, "games.parquet")).set_index("appid")
    gm = pd.read_parquet(os.path.join(panels, "game_month.parquet"), columns=["appid", "month", "cum_score_prev"])
    ids = np.array(sorted(gd.appid.unique()))
    days = pd.date_range(pl.date.min(), gd.date.max())
    y = np.log(pl.pivot(index="appid", columns="date", values="players_mean").reindex(index=ids, columns=days) + 1).values
    gd["d"] = np.where(gd.price_observed, gd.on_discount.to_numpy(dtype=float, na_value=np.nan), np.nan)
    disc = gd.pivot(index="appid", columns="date", values="d").reindex(index=ids, columns=days).values
    pos = {a: i for i, a in enumerate(ids)}
    ev = sp[sp.clean].copy()
    ev = ev[(ev.start >= days[0] + pd.Timedelta(days=7)) & (ev.start <= days[-1] - pd.Timedelta(days=6))]
    ctrl_cache, rows = {}, []
    for e in ev.itertuples():
        i0 = days.get_loc(e.start)
        pre, post = slice(i0 - 7, i0), slice(i0, i0 + 7)
        if e.start not in ctrl_cache:
            dw = disc[:, i0 - 7:i0 + 7]
            ok = (~np.isnan(dw).any(axis=1)) & (np.nansum(dw, axis=1) == 0)
            ch = y[ok, post].mean(axis=1) - y[ok, pre].mean(axis=1)
            ctrl_cache[e.start] = (float(np.nanmedian(ch)) if ok.sum() >= 20 else np.nan, int(ok.sum()))
        cmed, nctrl = ctrl_cache[e.start]
        r = pos[e.appid]
        rows.append(dict(spell_id=e.spell_id, appid=e.appid, start=e.start, depth=e.depth, overlaps_sale=e.overlaps_sale,
                         starts_in_sale=e.starts_in_sale, list_price=e.list_price, pre_level=y[r, pre].mean(),
                         change=y[r, post].mean() - y[r, pre].mean(), control_change=cmed, n_controls=nctrl))
    E = pd.DataFrame(rows)
    E["lift"] = E.change - E.control_change
    E = E.dropna(subset=["lift", "pre_level"])
    rel = E.appid.map(gs.release_date)
    E["age_years"] = (E.start - rel).dt.days / 365.25
    E["month"] = E.start.dt.to_period("M").astype(str)
    E = E.merge(gm, on=["appid", "month"], how="left")
    E["nest_genre"] = E.appid.map(gs.nest_genre)
    E["nest_tag"] = E.appid.map(gs.nest_tag)
    tags = gs.tags.fillna("").str.split("|")
    top = pd.Series([t for ts in tags for t in ts if t]).value_counts().head(N_TAGS).index
    for t in top:
        E["tag_" + t] = E.appid.map(tags.map(lambda ts: int(t in ts))).astype(float)
    X = pd.concat([E[["depth", "list_price", "pre_level", "age_years", "cum_score_prev"]].astype(float),
                   E[["overlaps_sale", "starts_in_sale"]].astype(float),
                   pd.get_dummies(E.nest_genre, prefix="genre", dtype=float), pd.get_dummies(E.nest_tag, prefix="tagnest", dtype=float),
                   E[["tag_" + t for t in top]]], axis=1)
    return E, X, list(top)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panels", default="output/panels_v2")
    ap.add_argument("--out", default="output/_repro_check/06b")
    ap.add_argument("--audit", action="store_true", help="P2: write the input-availability table to --out")
    ap.add_argument("--v2", action="store_true", help="P3-P4: Model 8 v2 (forward validation, test scored once)")
    ap.add_argument("--smoke", action="store_true", help="with --v2: code check only (tiny grids, F1-F2 folds, F3 block as 'test'); never touches the Summer 2020 test events")
    a = ap.parse_args()
    if a.audit:
        return run_audit(a)
    if a.v2:
        return run_v2(a)
    if os.path.exists(os.path.join(a.out, "summary.json")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    E, X, top = build(a.panels)
    tr = (E.start <= TRAIN_END).values
    te = ((E.start >= TEST[0]) & (E.start <= TEST[1])).values
    # fill missing numeric features with training medians (age: 4 games; score: earliest months)
    med = X[tr].median()
    X = X.fillna(med)
    y = E.lift.values
    S = dict(n_events=int(len(E)), n_train=int(tr.sum()), n_test=int(te.sum()), train_end=str(TRAIN_END.date()),
             test_window=[str(TEST[0].date()), str(TEST[1].date())], top_tags=top,
             lift_mean_train=float(y[tr].mean()), lift_mean_test=float(y[te].mean()),
             lift_mean_train_pct=float(100 * (np.exp(y[tr].mean()) - 1)), lift_mean_test_pct=float(100 * (np.exp(y[te].mean()) - 1)))
    models = {
        "train_mean": None,
        "depth_only_ols": make_pipeline(StandardScaler(), LinearRegression()),
        "lasso": make_pipeline(StandardScaler(), LassoCV(cv=5, random_state=SEED, alphas=100, max_iter=20000)),
        "gradient_boosting": HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, max_leaf_nodes=15,
                                                          min_samples_leaf=40, l2_regularization=1.0, random_state=SEED),
    }
    preds, res = {}, {}
    for name, m in models.items():
        if m is None:
            p = np.full(te.sum(), y[tr].mean())
        elif name == "depth_only_ols":
            m.fit(X.loc[tr, ["depth"]], y[tr])
            p = m.predict(X.loc[te, ["depth"]])
        else:
            m.fit(X[tr], y[tr])
            p = m.predict(X[te])
        preds[name] = p
        res[name] = dict(r2_oos=float(r2_score(y[te], p)), mae_oos=float(mean_absolute_error(y[te], p)))
        print(name, res[name], flush=True)
    S["models"] = res
    las = models["lasso"][-1]
    coef = pd.Series(las.coef_, index=X.columns)
    S["lasso_alpha"] = float(las.alpha_)
    S["lasso_nonzero"] = int((coef != 0).sum())
    S["lasso_top"] = {k: float(v) for k, v in coef[coef != 0].abs().sort_values(ascending=False).head(12).items()}
    S["lasso_top_signed"] = {k: float(coef[k]) for k in S["lasso_top"]}
    pi = permutation_importance(models["gradient_boosting"], X[te], y[te], n_repeats=20, random_state=SEED, scoring="r2")
    imp = pd.Series(pi.importances_mean, index=X.columns).sort_values(ascending=False)
    S["gbm_permutation_importance_top"] = {k: float(v) for k, v in imp.head(12).items()}
    pd.DataFrame({"feature": X.columns, "lasso_coef_std": coef.values, "gbm_perm_importance_r2": imp.reindex(X.columns).values}).to_csv(
        os.path.join(a.out, "feature_importance.csv"), index=False)
    out = E.loc[te, ["spell_id", "appid", "start", "depth", "lift"]].copy()
    for k, v in preds.items():
        out["pred_" + k] = v
    out.to_csv(os.path.join(a.out, "test_predictions.csv"), index=False)
    E.drop(columns=[c for c in E.columns if c.startswith("tag_")]).to_parquet(os.path.join(a.out, "events.parquet"), index=False)
    json.dump(S, open(os.path.join(a.out, "summary.json"), "w"), indent=1)

    # figures: predicted vs actual (test), top features
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1), sharey=True)
    for ax, name, col, lab in [(axes[0], "lasso", OLIVE, "LASSO"), (axes[1], "gradient_boosting", RUST, "Gradient boosting")]:
        ax.scatter(100 * (np.exp(preds[name]) - 1), 100 * (np.exp(y[te]) - 1), s=10, color=col, alpha=0.5, lw=0)
        lim = [-60, 250]
        ax.plot(lim, lim, color=GRAY, lw=0.8, ls="--")
        ax.set_xlim(-30, 150)
        ax.set_ylim(*lim)
        ax.set_xlabel("Predicted first-week lift (%)")
        ax.annotate("%s\nout-of-sample R² %.2f, MAE %.2f" % (lab, res[name]["r2_oos"], res[name]["mae_oos"]), (0.03, 0.97),
                    xycoords="axes fraction", va="top", ha="left", color=col, fontsize=8.5, fontweight="bold")
    axes[0].set_ylabel("Actual first-week lift (%), Summer 2020")
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "figures", "fig_predicted_vs_actual.png"))
    plt.close(fig)
    t = imp.head(10)[::-1]
    fig, ax = plt.subplots(figsize=(5.6, 3.0))
    ax.hlines(range(len(t)), 0, t.values, color=RUST, lw=2)
    ax.scatter(t.values, range(len(t)), s=30, color=RUST, edgecolor="white", linewidth=1.2, zorder=3)
    ax.set_yticks(range(len(t)), [s.replace("tagnest_", "nest (tag): ").replace("genre_", "nest (genre): ").replace("tag_", "tag: ").replace("_", " ") for s in t.index])
    ax.axvline(0, color=GRAY, lw=0.8)
    ax.set_xlabel("Drop in out-of-sample R² when shuffled (gradient boosting)")
    fig.savefig(os.path.join(a.out, "figures", "fig_feature_importance.png"))
    plt.close(fig)
    print(json.dumps(S, indent=1))


# ======================================================================================================================
# Model 8 v2 (PREDICTION_RUNBOOK.md section 3.1, pre-registered in DECISIONS.md 1 Dec 2026). Everything below is new;
# the v1 code above is unchanged and runs when neither --audit nor --v2 is given.
# Method (Class 22): settings chosen by mean validation MAE over forward folds (7-day embargo), refit on all
# development events, test block (Summer 2020) scored once. Scaling/imputation fit on training rows inside a Pipeline.
# ======================================================================================================================
import datetime  # noqa: E402
import time  # noqa: E402

from sklearn.ensemble import RandomForestRegressor  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import Lasso, Ridge  # noqa: E402
from sklearn.metrics import mean_squared_error  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402

V2_FOLDS = [("F1", "2019-11-24", "2019-12-01", "2020-01-31"),
            ("F2", "2020-01-25", "2020-02-01", "2020-03-31"),
            ("F3", "2020-03-25", "2020-04-01", "2020-06-18")]
EMBARGO_DAYS = 7
HIST = ["hist_n_prev", "hist_prev_lift", "hist_mean_lift", "hist_days_since_prev", "hist_prev_depth", "hist_none"]
SIMPLICITY = dict(train_mean=0, last_lift=0, cell_mean=1, ols=2, lasso=3, ridge=3, average=4, forest=5, boosting=5)
TIE_TOL = 0.002
BOOST_ITERS = [50, 100, 200, 400, 800]
V1_BOOST = dict(v1_setting=True, max_iter=400, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=1.0)
CAVEAT = ("association used for forecasting; not the effect of changing this input (Models 1-4 answer that)")
R4_NOTE = ("Test window previously seen: the Summer 2020 test events were scored for v1 on 18 Nov 2026 and v1's test bias "
           "was seen on 1 Dec 2026 before this design was written, so the v2 test block is not a clean holdout (R4).")


def ts():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def pct(x):
    return 100 * (np.exp(x) - 1)


def add_history(E, lift_col="lift", embargo_days=EMBARGO_DAYS):
    """Game-history features from the game's earlier events whose outcome window ended before this event starts
    (earlier start <= start - embargo_days, R5). Returns a DataFrame aligned with E.index."""
    H = pd.DataFrame(index=E.index, columns=HIST, dtype=float)
    min_gap = np.inf
    for _, g in E.sort_values("start").groupby("appid"):
        s = g.start.values.astype("datetime64[D]")
        lv, dv = g[lift_col].to_numpy(float), g.depth.to_numpy(float)
        for j, (ix, si) in enumerate(zip(g.index, s)):
            k = int(np.searchsorted(s, si - np.timedelta64(embargo_days, "D"), side="right"))
            if j > 0:
                min_gap = min(min_gap, int((si - s[j - 1]) / np.timedelta64(1, "D")))
            H.at[ix, "hist_n_prev"] = k
            H.at[ix, "hist_none"] = float(k == 0)
            if k:
                H.at[ix, "hist_prev_lift"] = lv[k - 1]
                H.at[ix, "hist_mean_lift"] = lv[:k].mean()
                H.at[ix, "hist_days_since_prev"] = (si - s[k - 1]) / np.timedelta64(1, "D")
                H.at[ix, "hist_prev_depth"] = dv[k - 1]
    return H, (None if not np.isfinite(min_gap) else int(min_gap))


def depth_bin(d):
    return np.select([d < 25, d < 50, d < 75], ["1-24", "25-49", "50-74"], "75+")


def lin_pipe(m):
    return Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("m", m)])


def tree_pipe(m):
    return Pipeline([("imp", SimpleImputer(strategy="median")), ("m", m)])


def make_model(name, s, n_jobs=4):
    if name == "ols":
        return lin_pipe(LinearRegression())
    if name == "ridge":
        return lin_pipe(Ridge(alpha=s["alpha"]))
    if name == "lasso":
        return lin_pipe(Lasso(alpha=s["alpha"], max_iter=50000))
    if name == "forest":
        return tree_pipe(RandomForestRegressor(n_estimators=300, min_samples_leaf=s["min_samples_leaf"],
                                               max_features=s["max_features"], random_state=SEED, n_jobs=n_jobs))
    if name == "boosting":
        if s.get("v1_setting"):
            return tree_pipe(HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=40,
                                                           l2_regularization=1.0, random_state=SEED, early_stopping=False))
        return tree_pipe(HistGradientBoostingRegressor(learning_rate=s["learning_rate"], max_depth=s["max_depth"],
                                                       min_samples_leaf=s["min_samples_leaf"], max_iter=s["max_iter"],
                                                       random_state=SEED, early_stopping=False))
    raise ValueError(name)


def grid_settings():
    """Pre-registered grids (section 3.1). Boosting settings that differ only in max_iter are fitted once at the
    largest max_iter and read off with staged_predict (identical to separate fits: no subsampling, no early stopping)."""
    G = [("ols", {})]
    G += [("ridge", {"alpha": float(a)}) for a in np.logspace(-2, 4, 25)]
    G += [("lasso", {"alpha": float(a)}) for a in np.logspace(-4, 0, 25)]
    G += [("forest", {"min_samples_leaf": l, "max_features": f}) for l in (5, 20, 50) for f in (0.33, 1.0)]
    G += [("boosting", {"learning_rate": lr, "max_depth": d, "min_samples_leaf": l, "max_iter": BOOST_ITERS})
          for lr in (0.03, 0.1) for d in (2, 3, 4) for l in (20, 50)]
    G += [("boosting", dict(V1_BOOST))]
    return G


def skey(s):
    return json.dumps(s, sort_keys=True)


def fit_predict(name, s, Xtr, ytr, Xev_list, n_jobs=4):
    """Fit one model; return {setting_key: [pred for each eval frame]} (several keys for a staged boosting fit)."""
    if name == "boosting" and isinstance(s.get("max_iter"), list):
        iters = s["max_iter"]
        m = make_model(name, dict(s, max_iter=max(iters)), n_jobs).fit(Xtr, ytr)
        out = {skey(dict(s, max_iter=k)): [] for k in iters}
        for Xe in Xev_list:
            Z = m[:-1].transform(Xe)
            for k, p in enumerate(m[-1].staged_predict(Z), start=1):
                if k in iters:
                    out[skey(dict(s, max_iter=k))].append(p)
        return out, m
    m = make_model(name, s, n_jobs).fit(Xtr, ytr)
    return {skey(s): [m.predict(Xe) for Xe in Xev_list]}, m


def baseline_preds(name, Etr, ytr, Eev, Hev):
    mu = float(ytr.mean())
    if name == "train_mean":
        return np.full(len(Eev), mu)
    if name == "last_lift":
        p = Hev.hist_prev_lift.to_numpy(float)
        return np.where(np.isfinite(p), p, mu)
    if name == "cell_mean":
        ktr = pd.Series(depth_bin(Etr.depth.to_numpy(float))) + "|" + Etr.starts_in_sale.astype(bool).astype(str).values
        cm = pd.Series(ytr).groupby(ktr.values).mean()
        kev = pd.Series(depth_bin(Eev.depth.to_numpy(float))) + "|" + Eev.starts_in_sale.astype(bool).astype(str).values
        return kev.map(cm).fillna(mu).to_numpy(float)
    raise ValueError(name)


def err(y, p):
    return dict(mae=float(mean_absolute_error(y, p)), rmse=float(np.sqrt(mean_squared_error(y, p))), bias=float(np.mean(y - p)))


def ranking(y, p):
    """Actual mean lift by predicted quintile, Spearman rho, top vs bottom half (ties broken by order: rank 'first')."""
    if np.nanstd(p) < 1e-12:
        return None, None
    r = pd.Series(p).rank(method="first").to_numpy()
    q = pd.qcut(r, 5, labels=False) + 1
    Q = pd.DataFrame({"quintile": q, "pred": p, "actual": y}).groupby("quintile").agg(
        n=("actual", "size"), mean_pred=("pred", "mean"), mean_actual=("actual", "mean")).reset_index()
    Q["mean_pred_pct"], Q["mean_actual_pct"] = pct(Q.mean_pred), pct(Q.mean_actual)
    top = r > len(r) / 2
    R = dict(spearman=float(pd.Series(p).corr(pd.Series(y), method="spearman")),
             top_half_mean_actual=float(y[top].mean()), bottom_half_mean_actual=float(y[~top].mean()),
             top_half_mean_actual_pct=float(pct(y[top].mean())), bottom_half_mean_actual_pct=float(pct(y[~top].mean())),
             quintile_mean_actual_pct=[float(v) for v in Q.mean_actual_pct])
    return Q, R


def widen_candidates(name, s):
    """R7: one widening step beyond a grid edge, per dimension, other settings held at the chosen values."""
    out = []
    if name in ("ridge", "lasso"):
        lo, hi = (-2, 4) if name == "ridge" else (-4, 0)
        la = np.log10(s["alpha"])
        if abs(la - lo) < 1e-9:
            out += [("alpha_low", dict(s, alpha=float(a))) for a in np.logspace(lo - 2, lo, 9)[:-1]]
        if abs(la - hi) < 1e-9:
            out += [("alpha_high", dict(s, alpha=float(a))) for a in np.logspace(hi, hi + 2, 9)[1:]]
    elif name == "forest":
        if s["min_samples_leaf"] == 5:
            out.append(("leaf_low", dict(s, min_samples_leaf=2)))
        if s["min_samples_leaf"] == 50:
            out.append(("leaf_high", dict(s, min_samples_leaf=100)))
        if s["max_features"] == 0.33:
            out.append(("max_features_low", dict(s, max_features=0.2)))
    elif name == "boosting" and not s.get("v1_setting"):
        for dim, lo, hi, vlo, vhi in [("learning_rate", 0.03, 0.1, 0.01, 0.2), ("max_depth", 2, 4, 1, 6),
                                      ("min_samples_leaf", 20, 50, 10, 100), ("max_iter", 50, 800, 25, 1600)]:
            if s[dim] == lo:
                out.append((dim + "_low", dict(s, **{dim: vlo})))
            if s[dim] == hi:
                out.append((dim + "_high", dict(s, **{dim: vhi})))
    return out


def edge_note(name, s):
    notes = []
    if name == "forest" and s["max_features"] == 1.0:
        notes.append("max_features=1.0 is the upper bound of the parameter (all features); cannot widen")
    return notes


class Selector:
    """Forward-validation search shared by Model 8 v2 and Model 8b (25_predict_top100.py)."""

    def __init__(self, E, H, FS, y, folds, log=print, n_jobs=4):
        self.E, self.H, self.FS, self.y, self.folds, self.log, self.n_jobs = E, H, FS, y, folds, log, n_jobs
        self.rows, self.preds = [], {}   # preds[(model, key, fs)] = {fold: array}

    def masks(self, tr_end, va_lo, va_hi):
        st = self.E.start
        return (st <= pd.Timestamp(tr_end)).values, ((st >= pd.Timestamp(va_lo)) & (st <= pd.Timestamp(va_hi))).values

    def record(self, model, key, fs, fold, yv, p, n_tr, stage):
        self.preds.setdefault((model, key, fs), {})[fold] = p
        self.rows.append(dict(model=model, setting=key, feature_set=fs, fold=fold, n_train=int(n_tr), n_val=int(len(yv)),
                              stage=stage, **err(yv, p)))

    def run_baselines(self):
        for fold, tr_end, va_lo, va_hi in self.folds:
            tr, va = self.masks(tr_end, va_lo, va_hi)
            for b in ("train_mean", "last_lift", "cell_mean"):
                p = baseline_preds(b, self.E[tr], self.y[tr], self.E[va], self.H[va])
                self.record(b, "{}", "-", fold, self.y[va], p, tr.sum(), "grid")

    def run(self, settings, fs_names, stage="grid"):
        for fold, tr_end, va_lo, va_hi in self.folds:
            tr, va = self.masks(tr_end, va_lo, va_hi)
            for fs in fs_names:
                X = self.FS[fs]
                for name, s in settings:
                    t0 = time.time()
                    out, _ = fit_predict(name, s, X[tr], self.y[tr], [X[va]], self.n_jobs)
                    for k, (p,) in out.items():
                        self.record(name, k, fs, fold, self.y[va], p, tr.sum(), stage)
                    if name in ("forest", "boosting"):
                        self.log("  %s %s %-8s %s %.1fs" % (fold, fs, name, skey(s)[:90], time.time() - t0))

    def table(self):
        return pd.DataFrame(self.rows)

    def mean_scores(self):
        V = self.table()
        nf = len(self.folds)
        M = V.groupby(["model", "setting", "feature_set"]).agg(val_mae=("mae", "mean"), val_rmse=("rmse", "mean"),
                                                               val_bias=("bias", "mean"), n_folds=("fold", "nunique")).reset_index()
        return M[M.n_folds == nf]

    def best(self, model):
        M = self.mean_scores()
        M = M[M.model == model].sort_values("val_mae")
        r = M.iloc[0]
        return dict(model=model, setting=json.loads(r.setting), feature_set=r.feature_set, val_mae=float(r.val_mae))

    def widen(self, model):
        """R7 (one widening, logged)."""
        b = self.best(model)
        cands = widen_candidates(model, b["setting"])
        log = dict(chosen_before=b, widened=[c[0] for c in cands], notes=edge_note(model, b["setting"]))
        if cands:
            self.run([(model, s) for _, s in cands], [b["feature_set"]], stage="widen")
            b2 = self.best(model)
            log["chosen_after"] = b2
            b2_edge = [c[0] for c in widen_candidates(model, b2["setting"])] if b2["setting"] != b["setting"] else []
            if b2_edge:
                log["notes"].append("after widening the choice is at the new edge (%s); not widened again (R7: once)" % ", ".join(b2_edge))
        return log

    def average_preds(self, chosen):
        out = {}
        for fold, *_ in self.folds:
            ps = [self.preds[(m, skey(chosen[m]["setting"]), chosen[m]["feature_set"])][fold] for m in ("lasso", "forest", "boosting")]
            out[fold] = np.mean(ps, axis=0)
        return out


def choose_winner(val_mae):
    """Lowest mean validation MAE; ties within TIE_TOL go to the simpler model (section 3.1)."""
    best = min(val_mae.values())
    near = [m for m, v in val_mae.items() if v <= best + TIE_TOL]
    return sorted(near, key=lambda m: (SIMPLICITY[m], val_mae[m]))[0], near


class Fitted:
    """A chosen forecast refit on a training set; predict(Eev, Hev, Fev) where Fev is the full feature frame."""

    def __init__(self, name, ch, Etr, ytr, FStr):
        self.name, self.ch = name, ch
        self.Etr, self.ytr = Etr, ytr
        if name in ("train_mean", "last_lift", "cell_mean"):
            self.cols, self.m = [], None
        elif name == "average":
            self.parts = [Fitted(k, ch, Etr, ytr, FStr) for k in ("lasso", "forest", "boosting")]
            self.cols = sorted(set(c for p_ in self.parts for c in p_.cols))
        else:
            X = FStr[ch[name]["feature_set"]]
            self.cols = list(X.columns)
            self.m = make_model(name, ch[name]["setting"]).fit(X, ytr)

    def predict(self, Eev, Hev, Fev):
        if self.name in ("train_mean", "last_lift", "cell_mean"):
            return baseline_preds(self.name, self.Etr, self.ytr, Eev, Hev)
        if self.name == "average":
            return np.mean([p_.predict(Eev, Hev, Fev) for p_ in self.parts], axis=0)
        return self.m.predict(Fev[self.cols])


def perm_importance(f, Eev, Hev, Fev, yv, n_repeats=20, seed=SEED):
    """Permutation importance (increase in MAE when one input is shuffled) on an evaluation block."""
    rng = np.random.RandomState(seed)
    base = mean_absolute_error(yv, f.predict(Eev, Hev, Fev))
    rows = []
    for c in f.cols:
        inc = []
        for _ in range(n_repeats):
            F2 = Fev.copy()
            F2[c] = rng.permutation(F2[c].to_numpy())
            inc.append(mean_absolute_error(yv, f.predict(Eev, Hev, F2)) - base)
        rows.append(dict(feature=c, mae_increase_mean=float(np.mean(inc)), mae_increase_sd=float(np.std(inc))))
    return pd.DataFrame(rows).sort_values("mae_increase_mean", ascending=False), float(base)


def v2_frames(E, X):
    """Feature sets: A (v1 inputs), A_notags (A without user-tag dummies and the tag nest; P2), B (A + game history)."""
    H, min_gap = add_history(E)
    A = X.copy()
    A_nt = X[[c for c in X.columns if not (c.startswith("tag_") or c.startswith("tagnest_"))]].copy()
    B = pd.concat([A, H.astype(float)], axis=1)
    return dict(A=A, A_notags=A_nt, B=B), H, min_gap


def run_audit(a):
    """P2: input-availability (leakage) audit -> feature_availability.csv, audit_checks.json."""
    f = os.path.join(a.out, "feature_availability.csv")
    if os.path.exists(f):
        sys.exit("refusing to overwrite %s" % f)
    os.makedirs(a.out, exist_ok=True)
    E, X, top = build(a.panels)
    gd = pd.read_parquet(os.path.join(a.panels, "game_day.parquet"), columns=["appid", "date", "discount"])
    gs = pd.read_parquet(os.path.join(a.panels, "games.parquet"))
    sp = pd.read_parquet(os.path.join(a.panels, "spells.parquet"), columns=["spell_id", "end", "days"])
    d0 = E[["appid", "start", "depth", "spell_id"]].merge(gd.rename(columns={"date": "start", "discount": "depth_day0"}),
                                                          on=["appid", "start"], how="left")
    d0 = d0.merge(sp, on="spell_id", how="left")
    same = (d0.depth_day0 == d0.depth)
    H, min_gap = add_history(E)
    C = dict(
        n_events=int(len(E)),
        depth_equals_day0_share=float(same.mean()),
        depth_minus_day0_mean_pts=float((d0.depth - d0.depth_day0).mean()),
        depth_minus_day0_share_gt5pts=float(((d0.depth - d0.depth_day0) > 5).mean()),
        depth_deeper_later_share_starts_in_sale=float((~same[E.starts_in_sale.values.astype(bool)]).mean()),
        depth_deeper_later_share_not_starts_in_sale=float((~same[~E.starts_in_sale.values.astype(bool)]).mean()),
        spell_days_median=float(d0.days.median()),
        overlaps_but_not_starts_in_sale_share=float((E.overlaps_sale.astype(bool) & ~E.starts_in_sale.astype(bool)).mean()),
        history_min_days_between_consecutive_events=min_gap,
        history_events_with_any_history_share=float((H.hist_n_prev > 0).mean()),
        cum_score_prev_missing_share=float(E.cum_score_prev.isna().mean()),
        genre_source_counts={str(k): int(v) for k, v in gs.genre_source.value_counts().items()},
        release_source_counts={str(k): int(v) for k, v in gs.release_source.value_counts().items()},
        mendeley_files_uploaded="2020-08-17T08:35Z (Mendeley public API: applicationTags.csv, applicationGenres.csv, "
                                "applicationInformation.csv created_date; dataset published 2020-08-17)",
        mendeley_tags_source="SteamSpy API (dataset description); collection date not documented; app list chosen 2017-12-11",
        last_event_start=str(E.start.max().date()),
        top_tags=top,
    )
    snap = ("Mendeley applicationTags.csv (SteamSpy tags) uploaded 2020-08-17, after every event (last event start %s); "
            "collection date undocumented, so treated as a snapshot possibly taken after the event" % C["last_event_start"])
    R = [
        ("depth", "spell depth: max Discount (%) over the spell's days", "panels_v2/spells.parquet (Mendeley PriceHistory)",
         "before_event", "publisher sets the discount when the spell starts; on %.1f%% of events the max equals day 0's discount "
         "(mean gap %.2f pts; >5 pts on %.1f%%), so a later deepening inside the spell leaks a little" % (
             100 * C["depth_equals_day0_share"], C["depth_minus_day0_mean_pts"], 100 * C["depth_minus_day0_share_gt5pts"]),
         "use_with_caveat" if C["depth_equals_day0_share"] < 0.99 else "use"),
        ("list_price", "Initialprice on the spell's first day (USD)", "panels_v2/spells.parquet", "before_event",
         "price on day 0, shown on the store when the discount starts", "use"),
        ("pre_level", "mean log(players+1), days -7..-1", "panels_v2/players_daily.parquet", "before_event",
         "06_predict_lift.py build(): pre = slice(i0 - 7, i0), i.e. days -7..-1 only", "use"),
        ("age_years", "years from release date to event start", "panels_v2/games.parquet release_date", "before_event",
         "release date is fixed and known; source counts %s" % C["release_source_counts"], "use"),
        ("cum_score_prev", "share positive of all reviews written up to the end of the month before the event month",
         "panels_v2/game_month.parquet (Steam review histogram, downloaded 18 Nov 2026)", "before_event",
         "02_build_panels.py: rollups strictly before the month (searchsorted side='left'), merged on the event month; "
         "caveat: the 2026 histogram counts reviews by write date with their current up/down state (later edits or deletions)",
         "use_with_caveat"),
        ("overlaps_sale", "any day of the spell is in a platform sale window", "panels_v2/spells.parquet, sale_windows.csv",
         "before_event", "Valve announces sale dates in advance and a Steam discount is scheduled with its end date; but in the "
         "data the spell end is observed after the fact (%.1f%% of events overlap a sale without starting in it)"
         % (100 * C["overlaps_but_not_starts_in_sale_share"]), "use_with_caveat"),
        ("starts_in_sale", "spell starts on a platform sale day", "panels_v2/spells.parquet, sale_windows.csv", "before_event",
         "Valve announces sale dates in advance; windows detected from the price data match the six known sales", "use"),
    ]
    for c in [c for c in X.columns if c.startswith("genre_")]:
        R.append((c, "nest, definition 1 (first listed Steam genre)", "panels_v2/games.parquet (Mendeley applicationGenres.csv; "
                  "Steam appdetails 18 Nov 2026 if missing)", "static_snapshot",
                  "store genres from the Mendeley snapshot (uploaded 2020-08-17) or a 2026 download; source counts %s; "
                  "genres rarely change" % C["genre_source_counts"], "use_with_caveat"))
    for c in [c for c in X.columns if c.startswith("tagnest_")]:
        R.append((c, "nest, definition 2 (first nest label among user tags)", "panels_v2/games.parquet (Mendeley applicationTags.csv)",
                  "static_snapshot", snap + "; v2 adds feature set A_notags so validation shows whether tags matter", "use_with_caveat"))
    for t in top:
        R.append(("tag_" + t, "user tag '%s' among the game's first 20 tags" % t, "panels_v2/games.parquet (Mendeley applicationTags.csv)",
                  "static_snapshot", snap + "; the top-30 list is chosen on all games' tags without outcomes (not outcome "
                  "leakage); v2 adds feature set A_notags", "use_with_caveat"))
    for c, m in [("hist_n_prev", "number of the game's earlier clean events (in the event sample)"),
                 ("hist_prev_lift", "the previous event's first-week lift"),
                 ("hist_mean_lift", "mean lift over the game's earlier events"),
                 ("hist_days_since_prev", "days since the previous event started"),
                 ("hist_prev_depth", "the previous event's depth"),
                 ("hist_none", "1 if the game has no earlier event (history features then imputed with the training median)")]:
        R.append((c, m, "built here from earlier events (feature set B)", "before_event",
                  "uses only earlier events whose days 0-6 ended before this event starts (start <= event start - 7 days, R5); "
                  "consecutive clean events of a game are >= %s days apart, so every earlier event qualifies" % min_gap, "use"))
    R += [
        ("spell end / days / post-period", "the spell's own end date, length and days 0+ outcomes", "panels_v2/spells.parquet",
         "after_event", "known only after the discount ends", "drop"),
        ("control_change, n_controls", "control games' change in days -7..+6", "built in build()", "after_event",
         "uses days 0..6", "drop"),
        ("post_level (tripwire)", "the event's own mean log players, days 0..6", "built in build()", "after_event",
         "deliberately leaked input for the leakage tripwire only (P2); never a candidate model", "drop"),
        ("lift", "outcome: log first-week player lift vs undiscounted games", "built in build()", "after_event", "outcome", "drop"),
        ("spell_id, appid, start", "identifiers", "panels_v2/spells.parquet", "identifier",
         "start is used only to order events and define folds", "drop"),
    ]
    T = pd.DataFrame(R, columns=["feature", "meaning", "source_file", "known_when", "evidence", "verdict"])
    T.to_csv(f, index=False)
    json.dump(C, open(os.path.join(a.out, "audit_checks.json"), "w"), indent=1)
    print(T.to_string(max_colwidth=60))
    print(json.dumps(C, indent=1))


def run_v2(a):
    if os.path.exists(os.path.join(a.out, "validation_scores.csv")):
        sys.exit("refusing to overwrite %s" % a.out)
    os.makedirs(os.path.join(a.out, "figures"), exist_ok=True)
    t_start = ts()
    E, X, top = build(a.panels)
    y = E.lift.to_numpy(float)
    FS, H, min_gap = v2_frames(E, X)
    folds, dev_end, test_win = V2_FOLDS, TRAIN_END, TEST
    if a.smoke:   # code check: the "test" is F3's validation block; the Summer 2020 events are dropped
        folds, dev_end, test_win = V2_FOLDS[:2], pd.Timestamp("2020-03-25"), (pd.Timestamp("2020-04-01"), pd.Timestamp("2020-06-18"))
        keep = (E.start <= TRAIN_END).values
        E, y, H = E[keep], y[keep], H[keep]
        FS = {k: v[keep] for k, v in FS.items()}
    dev = (E.start <= dev_end).values
    te = ((E.start >= test_win[0]) & (E.start <= test_win[1])).values
    S = dict(started=t_start, method="PREDICTION_RUNBOOK.md 3.1 (pre-registered in DECISIONS.md 1 Dec 2026)", r4_note=R4_NOTE,
             n_events=int(len(E)), n_dev=int(dev.sum()), n_test=int(te.sum()),
             feature_sets={k: len(v.columns) for k, v in FS.items()}, history_min_gap_days=min_gap)
    folds_info = []
    for fold, tr_end, va_lo, va_hi in folds:
        tr = (E.start <= pd.Timestamp(tr_end)).values
        va = ((E.start >= pd.Timestamp(va_lo)) & (E.start <= pd.Timestamp(va_hi))).values
        assert (pd.Timestamp(va_lo) - pd.Timestamp(tr_end)).days >= EMBARGO_DAYS
        folds_info.append(dict(fold=fold, train_end=tr_end, val=[va_lo, va_hi], n_train=int(tr.sum()), n_val=int(va.sum()),
                               val_mean_lift=float(y[va].mean()), f1_train_below_2000=bool(fold == "F1" and tr.sum() < 2000)))
        print("fold", folds_info[-1], flush=True)
    S["folds"] = folds_info

    # --- validation search ---
    sel = Selector(E, H, FS, y, folds)
    sel.run_baselines()
    G = grid_settings()
    if a.smoke:
        G = [g for g in G if g[0] == "ols"] + [g for g in G if g[0] == "ridge"][:2] + [g for g in G if g[0] == "lasso"][-2:] + \
            [g for g in G if g[0] == "forest"][-1:] + [g for g in G if g[0] == "boosting"][:1] + [g for g in G if g[0] == "boosting"][-1:]
    sel.run(G, list(FS))
    widen_log = {m: sel.widen(m) for m in ("ridge", "lasso", "forest", "boosting")}
    chosen = {m: sel.best(m) for m in ("train_mean", "last_lift", "cell_mean", "ols", "ridge", "lasso", "forest", "boosting")}
    avg = sel.average_preds(chosen)
    for fold, tr_end, va_lo, va_hi in folds:
        _, va = sel.masks(tr_end, va_lo, va_hi)
        sel.record("average", "{}", "chosen lasso+forest+boosting", fold, y[va], avg[fold], 0, "grid")
    chosen["average"] = dict(model="average", setting={}, feature_set="chosen lasso+forest+boosting",
                             val_mae=float(np.mean([mean_absolute_error(y[sel.masks(*f[1:])[1]], avg[f[0]]) for f in folds])))
    val_mae = {m: c["val_mae"] for m, c in chosen.items()}
    winner, near = choose_winner(val_mae)
    print("validation MAE:", json.dumps(val_mae, indent=1), "winner", winner, flush=True)

    # leakage tripwire (P2): OLS on A + the event's own post-period mean players; never a candidate
    trip = []
    post = (E.pre_level + E.change).to_numpy(float)
    for fold, tr_end, va_lo, va_hi in folds:
        tr, va = sel.masks(tr_end, va_lo, va_hi)
        XL = FS["A"].assign(post_level_LEAKED=post)
        p = make_model("ols", {}).fit(XL[tr], y[tr]).predict(XL[va])
        ph = sel.preds[("ols", "{}", "A")][fold]
        trip.append(dict(fold=fold, ols_A_val_mae=mean_absolute_error(y[va], ph), ols_A_plus_leaked_post_level_val_mae=mean_absolute_error(y[va], p)))
    trip = pd.DataFrame(trip)
    trip.loc[len(trip)] = ["mean", trip.ols_A_val_mae.mean(), trip.ols_A_plus_leaked_post_level_val_mae.mean()]
    trip.to_csv(os.path.join(a.out, "leakage_tripwire.csv"), index=False)

    V = sel.table()
    V.to_csv(os.path.join(a.out, "validation_scores.csv"), index=False)
    C = dict(chosen=chosen, winner=winner, within_tie_tolerance=near, tie_tolerance=TIE_TOL,
             simplicity_order=SIMPLICITY, widening_R7=widen_log, chosen_at=ts())
    json.dump(C, open(os.path.join(a.out, "chosen_settings.json"), "w"), indent=1, default=str)

    # --- refit on all development events, score the test block ONCE ---
    Edev, Ete = E[dev], E[te]
    FSdev = {k: v[dev] for k, v in FS.items()}
    names = ["train_mean", "last_lift", "cell_mean", "ols", "ridge", "lasso", "forest", "boosting", "average"]
    fitted = {m: Fitted(m, chosen, Edev, y[dev], FSdev) for m in names}
    S["test_scored_at"] = ts()
    print("SMOKE: F3 block scored at" if a.smoke else "TEST SCORED (first and only time) at", S["test_scored_at"], flush=True)
    Fte = FS["B"][te]
    P = {m: fitted[m].predict(Ete, H[te], Fte) for m in names}
    yt = y[te]
    rows, Qall, Rk = [], [], {}
    for m in names:
        r = dict(model=m, val_mae=val_mae[m], **err(yt, P[m]), r2=float(r2_score(yt, P[m])), winner=m == winner,
                 feature_set=chosen[m]["feature_set"], setting=skey(chosen[m]["setting"]))
        Q, R = ranking(yt, P[m])
        if Q is not None:
            Qall.append(Q.assign(model=m))
            Rk[m] = R
            r.update({k: v for k, v in R.items() if k != "quintile_mean_actual_pct"})
        rows.append(r)
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(a.out, "test_scores.csv"), index=False)
    pd.concat(Qall)[["model", "quintile", "n", "mean_pred", "mean_actual", "mean_pred_pct", "mean_actual_pct"]].to_csv(
        os.path.join(a.out, "quintiles.csv"), index=False)
    out = Ete[["spell_id", "appid", "start", "depth", "starts_in_sale", "overlaps_sale", "lift"]].copy()
    for m in names:
        out["pred_" + m] = P[m]
    out.to_csv(os.path.join(a.out, "test_predictions.csv"), index=False)
    print(T.to_string(), flush=True)

    # --- P4 read-outs ---
    # 1. bias per validation fold and on the test block, every forecast (chosen settings)
    B = []
    for m in names:
        for fold, tr_end, va_lo, va_hi in folds:
            if m == "average":
                p = avg[fold]
            else:
                p = sel.preds[(m, skey(chosen[m]["setting"]), chosen[m]["feature_set"])][fold]
            _, va = sel.masks(tr_end, va_lo, va_hi)
            B.append(dict(model=m, block=fold, n=int(va.sum()), **err(y[va], p)))
        B.append(dict(model=m, block="test", n=int(te.sum()), **err(yt, P[m])))
    pd.DataFrame(B).to_csv(os.path.join(a.out, "bias_by_block.csv"), index=False)
    # test vs development inputs
    cols = ["lift", "depth", "starts_in_sale", "overlaps_sale", "pre_level", "age_years", "list_price", "cum_score_prev"]
    Z = E[cols].astype(float).assign(hist_any=(H.hist_n_prev > 0).astype(float), hist_prev_lift=H.hist_prev_lift.astype(float))
    D = pd.DataFrame({"dev_mean": Z[dev].mean(), "test_mean": Z[te].mean(),
                      "F3_val_mean": Z[sel.masks(*folds[-1][1:])[1]].mean()})
    D["test_minus_dev"] = D.test_mean - D.dev_mean
    D.rename_axis("input").to_csv(os.path.join(a.out, "test_vs_dev_inputs.csv"))
    # mean lift of sale-start events in each platform sale
    sw = pd.read_csv(os.path.join(a.panels, "sale_windows.csv"), parse_dates=["start", "end"])
    L = []
    for r in sw.itertuples():
        k = ((E.start >= r.start) & (E.start <= r.end) & E.starts_in_sale.astype(bool)).values
        L.append(dict(sale=r.name, start=str(r.start.date()), n_events=int(k.sum()), mean_lift=float(y[k].mean()) if k.any() else np.nan,
                      mean_lift_pct=float(pct(y[k].mean())) if k.any() else np.nan, mean_depth=float(E.depth[k].mean()) if k.any() else np.nan,
                      mean_pre_level=float(E.pre_level[k].mean()) if k.any() else np.nan, block="test" if r.start >= test_win[0] else "development"))
    k = dev & ~E.starts_in_sale.astype(bool).values
    L.append(dict(sale="development, not starting in a sale", start="", n_events=int(k.sum()), mean_lift=float(y[k].mean()),
                  mean_lift_pct=float(pct(y[k].mean())), mean_depth=float(E.depth[k].mean()), mean_pre_level=float(E.pre_level[k].mean()),
                  block="development"))
    pd.DataFrame(L).to_csv(os.path.join(a.out, "sale_start_lift_by_sale.csv"), index=False)
    # bias on the test block by sale start (read-out of the saved test predictions; no refit)
    G = []
    for m in names:
        for g, k in [("starts_in_sale", Ete.starts_in_sale.astype(bool).values), ("not_starts_in_sale", ~Ete.starts_in_sale.astype(bool).values)]:
            if k.any():
                G.append(dict(model=m, group=g, n=int(k.sum()), **err(yt[k], P[m][k])))
    pd.DataFrame(G).to_csv(os.path.join(a.out, "test_bias_by_group.csv"), index=False)

    # 3. importance: permutation (MAE) for the winner on F3's validation block, refit on F3's training rows
    imp_model = winner if winner not in ("train_mean", "last_lift", "cell_mean") else "boosting"
    tr3, va3 = sel.masks(*folds[-1][1:])
    f3 = Fitted(imp_model, chosen, E[tr3], y[tr3], {k: v[tr3] for k, v in FS.items()})
    PI, base3 = perm_importance(f3, E[va3], H[va3], FS["B"][va3], y[va3])
    PI.insert(0, "model", imp_model)
    PI["block"] = "F3 validation (2020-04-01..2020-06-18); model fit on F3 training rows"
    PI["note"] = CAVEAT
    PI.to_csv(os.path.join(a.out, "permutation_importance.csv"), index=False)
    las = fitted["lasso"].m[-1]
    coef = pd.Series(las.coef_, index=fitted["lasso"].m[:-1].get_feature_names_out())
    pd.DataFrame({"feature": coef.index, "coef_std": coef.values, "nonzero": coef.values != 0, "note": CAVEAT + "; a zero "
                  "coefficient is not proof of no effect"}).to_csv(os.path.join(a.out, "lasso_coefficients.csv"), index=False)

    # 4. check-only figure + its CSVs (R8)
    SB = T[["model", "val_mae", "mae"]].rename(columns={"mae": "test_mae"})
    SB.to_csv(os.path.join(a.out, "fig_scoreboard.csv"), index=False)
    fq = pd.concat(Qall)
    fq = fq[fq.model.isin([winner, "average", "last_lift"])]
    fq.to_csv(os.path.join(a.out, "fig_quintiles.csv"), index=False)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    ax = axes[0]
    yy = np.arange(len(SB))
    ax.scatter(SB.val_mae, yy, color=OLIVE, s=25, zorder=3)
    ax.scatter(SB.test_mae, yy, color=RUST, s=25, marker="s", zorder=3)
    ax.set_yticks(yy, SB.model)
    ax.set_xlabel("MAE (log points): circle = validation mean, square = test")
    ax = axes[1]
    qw = fq[fq.model == winner]
    ax.bar(qw.quintile, qw.mean_actual_pct, color=RUST)
    for q_, v in zip(qw.quintile, qw.mean_actual_pct):
        ax.annotate("%.0f%%" % v, (q_, v), ha="center", va="bottom", fontsize=8)
    ax.set_xlabel("Predicted-lift quintile (%s), Summer 2020 test" % winner)
    ax.set_ylabel("Actual mean first-week lift (%)")
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "figures", "fig_check_scoreboard_quintiles.png"))
    plt.close(fig)

    S.update(winner=winner, chosen={m: dict(feature_set=c["feature_set"], setting=c["setting"], val_mae=c["val_mae"]) for m, c in chosen.items()},
             test={r["model"]: {k: r[k] for k in ("mae", "rmse", "r2", "bias", "spearman", "top_half_mean_actual_pct",
                                                  "bottom_half_mean_actual_pct") if k in r and pd.notna(r[k])} for r in rows},
             quintile_mean_actual_pct={m: R["quintile_mean_actual_pct"] for m, R in Rk.items()},
             validation_picked_test_best=bool(T.loc[T.mae.idxmin(), "model"] == winner), test_best=str(T.loc[T.mae.idxmin(), "model"]),
             leakage_tripwire_mean_val_mae=dict(ols_A=float(trip.iloc[-1, 1]), ols_A_plus_leaked=float(trip.iloc[-1, 2])),
             permutation_importance_model=imp_model, permutation_importance_top=PI.head(12).set_index("feature").mae_increase_mean.to_dict(),
             lasso_nonzero=int((coef != 0).sum()), lasso_n_inputs=int(len(coef)),
             lift_mean_dev=float(y[dev].mean()), lift_mean_test=float(yt.mean()),
             v1_reference=dict(boosting_mae=0.20702016916404062, boosting_r2=0.11018440778924987, train_mean_mae=0.25998672038906345,
                               source="output/prediction/summary.json"),
             finished=ts(), caveat=CAVEAT)
    json.dump(S, open(os.path.join(a.out, "summary.json"), "w"), indent=1, default=str)
    print(json.dumps(S, indent=1, default=str))

if __name__ == "__main__":
    main()
