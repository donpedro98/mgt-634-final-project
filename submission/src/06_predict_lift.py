"""Phase 6 (optional): predict the first-week player lift of a discount (runbook section 7).

Outcome, per clean discount spell (no discount in the 14 days before):
  lift = [mean log(players+1), days 0..6] - [mean log(players+1), days -7..-1]
         minus the median of the same change among games with no discount on any day -7..+6 (same calendar days).
Features: depth, sale context (overlaps / starts in a platform sale), nest (both definitions), age, cumulative review
  score (previous month), top-30 user tags (dummies), list price, pre-period player level.
Models: LASSO (CV on the training set) and gradient boosting; baselines: training mean and depth-only OLS.
Split: train = events whose first week ends before the Summer 2020 sale (start <= 2020-06-18);
  test = events starting in the Summer 2020 sale window (2020-06-25 .. 2020-07-08).

Usage: uv run python -I 06_predict_lift.py --panels output/panels_v2 --out output/prediction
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
    ap.add_argument("--panels", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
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


if __name__ == "__main__":
    main()
