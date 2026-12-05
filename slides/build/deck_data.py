"""Every number on the 10-slide deck, read from results files.

Nothing here is typed by hand: each value is read from a CSV or JSON under the
results root and recorded with the file it came from, so the speaker notes can
list the source of every number (slides/SLIDE_DESIGN.md, section 5).

Use the shipped tables in `submission/results/`. See slides/build/README.md.
"""
import csv
import json
import math
from pathlib import Path


class Results:
    def __init__(self, root):
        self.root = Path(root)
        self.used = {}          # key -> relative file

    # ---- readers -------------------------------------------------------
    def rows(self, rel, **where):
        path = self.root / rel
        if not path.exists():
            raise SystemExit(f"missing results file: {path}")
        with open(path, newline="", encoding="utf-8") as f:
            out = [r for r in csv.DictReader(f)
                   if all(r.get(k) == str(v) for k, v in where.items())]
        return out

    def row(self, rel, **where):
        rs = self.rows(rel, **where)
        if len(rs) != 1:
            raise SystemExit(f"{rel} {where}: expected 1 row, got {len(rs)}")
        return rs[0]

    def json(self, rel):
        path = self.root / rel
        if not path.exists():
            raise SystemExit(f"missing results file: {path}")
        with open(path, encoding="utf-8") as f:
            return json.loads(f.read().replace("NaN", "null"))

    def get(self, key, rel, value):
        self.used[key] = rel
        return float(value)


def load(root):
    """Return (numbers dict, Results) for the deck."""
    R = Results(root)
    n = {}

    # ---- Model 1: top-100 chance (Iteration 2) -----------------------
    f = "itad/event_studies/revenue_rank_summary.csv"
    pub = R.row(f, spec="pooled", outcome="top100", design="publisher")
    plat = R.row(f, spec="pooled", outcome="top100", design="platform")
    n["m1_pub"] = R.get("m1_pub", f, pub["avg_wk0_1"])
    n["m1_pub_se"] = R.get("m1_pub_se", f, pub["se_wk0_1"])
    n["m1_pub_late"] = R.get("m1_pub_late", f, pub["avg_wk2_6"])
    n["m1_pub_late_se"] = R.get("m1_pub_late_se", f, pub["se_wk2_6"])
    n["m1_pub_events"] = R.get("m1_pub_events", f, pub["n_treated"])
    n["m1_pub_games"] = R.get("m1_pub_games", f, pub["n_games"])
    n["m1_pub_obs"] = R.get("m1_pub_obs", f, pub["n_obs"])
    n["m1_pub_wkm1"] = R.get("m1_pub_wkm1", f, pub["treated_mean_wk_minus1"])
    n["m1_plat"] = R.get("m1_plat", f, plat["avg_wk0_1"])
    n["m1_plat_se"] = R.get("m1_plat_se", f, plat["se_wk0_1"])
    n["m1_plat_events"] = R.get("m1_plat_events", f, plat["n_treated"])

    f = "itad/event_studies_refwindow/rank_refwindow_summary.csv"
    r = R.row(f, design="publisher", spec="pooled", outcome="top100")
    n["m1_refwin"] = R.get("m1_refwin", f, r["refwin_avg_wk0_1"])

    f = "rule_timed/rule_timed_summary.csv"
    r = R.row(f, spec="pooled", outcome="top100")
    for k_out, k_in in [("rule", "rule_wk0_1"), ("rule_se", "rule_se_wk0_1"),
                        ("free", "free_wk0_1"), ("free_se", "free_se_wk0_1"),
                        ("rule_n", "n_events_rule"), ("free_n", "n_events_free"),
                        ("rule_pre_p", "rule_pretrend_p")]:
        n[k_out] = R.get(k_out, f, r[k_in])

    # ---- U2: estimated units (PR #23) ---------------------------------
    f = "rank_units_u2/units_event_study_summary.csv"
    for b in ("0.39", "0.95"):
        r = R.row(f, spec="pooled_rank101_floor", outcome=f"lu_{b}", design="publisher")
        n[f"u_pub_{b}"] = R.get(f"u_pub_{b}", f, r["pct_wk0_1"])
        n[f"u_pub_{b}_se"] = R.get(f"u_pub_{b}_se", f, r["se_wk0_1"])
        n[f"u_pub_late_{b}"] = R.get(f"u_pub_late_{b}", f, r["pct_wk2_6"])
        n["u_pub_events"] = R.get("u_pub_events", f, r["n_treated"])
        r = R.row(f, spec="charted_all_11_weeks", outcome=f"lu_{b}", design="publisher")
        n[f"u_ch_{b}"] = R.get(f"u_ch_{b}", f, r["pct_wk0_1"])
        n["u_ch_events"] = R.get("u_ch_events", f, r["n_treated"])
    for b in ("0.39", "0.95"):
        r = R.row(f, spec="pooled_rank101_floor", outcome=f"lr_{b}", design="publisher")
        n[f"u_rev_{b}"] = R.get(f"u_rev_{b}", f, r["pct_wk0_1"])
    r = R.row(f, spec="pooled_rank101_floor", outcome="lnp", design="publisher")
    n["u_price"] = R.get("u_price", f, r["pct_wk0_1"])
    n["u_price_late"] = R.get("u_price_late", f, r["pct_wk2_6"])
    r = R.row(f, spec="pooled_rank101_floor", outcome="top100", design="publisher")
    n["u_top100_reduced"] = R.get("u_top100_reduced", f, r["avg_wk0_1"])
    f = "rank_units_u2/units_iv_elasticity.csv"
    for spec, tag in (("pooled_rank101_floor", "fl"), ("charted_all_11_weeks", "ch")):
        for b in ("0.39", "0.95"):
            r = R.row(f, design="publisher", sample=spec, outcome="ln_units", b=b)
            n[f"ue_{tag}_{b}"] = R.get(f"ue_{tag}_{b}", f, r["coef"])
            n[f"ue_{tag}_{b}_se"] = R.get(f"ue_{tag}_{b}_se", f, r["se"])
            n[f"ue_{tag}_F"] = R.get(f"ue_{tag}_F", f, r["first_stage_F"])
            n[f"ue_{tag}_events"] = R.get(f"ue_{tag}_events", f, r["n_events"])

    # ---- U1: rank-to-revenue slope -------------------------------------
    f = "rank_units/results.json"
    d = R.json(f)
    n["b"] = R.get("b", f, d["headline"]["b"])
    n["b_se"] = R.get("b_se", f, d["headline"]["b_se_bootstrap"])
    n["b_main"] = R.get("b_main", f, d["main"]["b_hat"])
    n["b_main_se"] = R.get("b_main_se", f, d["main"]["b_se"])
    n["b_games"] = R.get("b_games", f, d["sample_games"])
    n["b_gm"] = R.get("b_gm", f, d["sample_game_months"])
    n["b_gt"] = R.get("b_gt", f, d["prior_garg_telang_b"])
    n["b_p10"] = R.get("b_p10", f, d["implied"]["rank_p10"])
    n["b_p90"] = R.get("b_p90", f, d["implied"]["rank_p90"])
    n["b_ratio"] = R.get("b_ratio", f, d["implied"]["revenue_rank_p10_over_rank_p90"])

    # ---- Model 2: payoff (log-OLS shipped; PPML merged in #16) --------
    f = "itad/event_studies/payoff_pretrend_adjusted.csv"
    for o in ("R_upper", "R_lower"):
        for base, tag in (("ref_m1", "m1"), ("pre_dip_m3_m2", "pd")):
            r = R.row(f, spec="pooled", outcome=o, baseline=base)
            k = f"np_ols_{tag}_{o}"
            n[k] = R.get(k, f, r["net_payoff"])
            n[k + "_lo"] = R.get(k + "_lo", f, r["np_ci_lo"])
            n[k + "_hi"] = R.get(k + "_hi", f, r["np_ci_hi"])
            n["np_ols_events"] = R.get("np_ols_events", f, r["n_treated"])
            n["np_ols_games"] = R.get("np_ols_games", f, r["n_games"])
    for folder, tag in (("poisson", "all"), ("poisson_age6", "age6")):
        f = f"{folder}/payoff_ppml.csv"
        for o in ("R_upper", "R_lower"):
            r = R.row(f, outcome=o, column="c_ppml_all")
            for base in ("m1", "pd"):
                col = "np_vs_month_m1" if base == "m1" else "np_vs_predip"
                k = f"np_{tag}_{base}_{o}"
                n[k] = R.get(k, f, r[col])
                n[k + "_lo"] = R.get(k + "_lo", f, r[col + "_ci_lo"])
                n[k + "_hi"] = R.get(k + "_hi", f, r[col + "_ci_hi"])
            n[f"np_{tag}_events"] = R.get(f"np_{tag}_events", f, r["n_treated_units"])
            n[f"np_{tag}_games"] = R.get(f"np_{tag}_games", f, r["n_games"])

    # ---- Model 3: elasticity -------------------------------------------
    f = "itad/event_studies/alpha_by_tier.csv"
    r = R.row(f, variant="all_event_months", subset="pooled", spec="log")
    n["eps"] = R.get("eps", f, r["elasticity"])
    n["eps_se"] = R.get("eps_se", f, r["se"])
    n["eps_F"] = R.get("eps_F", f, r["first_stage_F"])
    n["eps_J"] = R.get("eps_J", f, r["hansen_J_p"])
    n["eps_events"] = R.get("eps_events", f, r["n_events"])
    r = R.row(f, variant="all_event_months", subset="pooled", spec="dollar")
    n["alpha"] = R.get("alpha", f, r["alpha"])
    n["alpha_se"] = R.get("alpha_se", f, r["se"])
    for folder, tag in (("poisson", "all"), ("poisson_age6", "age6")):
        f = f"{folder}/elasticity_poisson_iv.csv"
        r = R.row(f, spec="log", instrument="D+0")
        n[f"tsls_d0_{tag}"] = R.get(f"tsls_d0_{tag}", f, r["tsls_logq_coef"])
        n[f"tsls_d0_{tag}_se"] = R.get(f"tsls_d0_{tag}_se", f, r["tsls_logq_se"])
        n[f"piv_{tag}"] = R.get(f"piv_{tag}", f, r["piv_all_months_coef"])
        n[f"piv_{tag}_lo"] = R.get(f"piv_{tag}_lo", f, r["piv_all_months_ci_lo"])
        n[f"piv_{tag}_hi"] = R.get(f"piv_{tag}_hi", f, r["piv_all_months_ci_hi"])

    f = "poisson_age6/elasticity_poisson_iv.csv"
    r = R.row(f, spec="log", instrument="D+1")
    n["piv_lag_failed"] = R.get("piv_lag_failed", f, r["boot_draws_failed"])
    n["piv_lag_draws"] = R.get("piv_lag_draws", f, r["boot_draws"])

    # ---- Analysis 3: Jacob's dynamic model (PR #24) --------------------
    f = "dynamic_discount/results.json"
    d = R.json(f)["pooled"]
    n["dyn_depth"] = R.get("dyn_depth", f, d["optimum"]["depth"])
    n["dyn_L"] = R.get("dyn_L", f, d["optimum"]["L"])
    n["dyn_G"] = R.get("dyn_G", f, d["optimum"]["G"])
    n["dyn_R"] = R.get("dyn_R", f, d["optimum"]["R"])
    n["dyn_static"] = R.get("dyn_static", f, d["static_optimum_depth"])
    n["dyn_obs_depth"] = R.get("dyn_obs_depth", f, d["observed_policy"]["depth"])
    n["dyn_obs_L"] = R.get("dyn_obs_L", f, d["observed_policy"]["L"])
    n["dyn_obs_G"] = R.get("dyn_obs_G", f, d["observed_policy"]["G"])
    n["dyn_gain"] = R.get("dyn_gain", f, d["gain_opt_vs_observed_pct"])
    n["dyn_d_lo"] = R.get("dyn_d_lo", f, d["bootstrap"]["depth"]["p2_5"])
    n["dyn_d_hi"] = R.get("dyn_d_hi", f, d["bootstrap"]["depth"]["p97_5"])
    n["dyn_G_lo"] = R.get("dyn_G_lo", f, d["bootstrap"]["G"]["p2_5"])
    n["dyn_G_hi"] = R.get("dyn_G_hi", f, d["bootstrap"]["G"]["p97_5"])
    n["dyn_G30"] = R.get("dyn_G30", f, d["bootstrap"]["share_G_at_30"])
    n["dyn_nofat"] = R.get("dyn_nofat", f, d["sensitivity"]["no_fatigue"]["depth"])
    n["dyn_pstar"] = R.get("dyn_pstar", f, d["foc_iteration_s0_small"]["p_star"])
    n["dyn_list"] = R.get("dyn_list", f, d["list_price"])
    n["dyn_list_eps"] = R.get("dyn_list_eps", f, d["elasticity_at_list"])

    f = "dynamic_discount/scenarios.csv"
    r = R.row(f, tier="pooled", scenario="fatigue_all_events")
    n["dyn_alt_depth"] = R.get("dyn_alt_depth", f, r["depth"])
    n["dyn_alt_gap"] = R.get("dyn_alt_gap", f, r["G"])

    f = "dynamic_discount/bootstrap_draws.csv"
    draws = R.rows(f, tier="pooled")
    hits = sum(int(row["G"]) == 30 for row in draws)
    if not draws or not math.isclose(hits / len(draws), n["dyn_G30"]):
        raise ValueError("Pooled draws disagree with the reported share at the 30-day minimum")
    n["dyn_min_hits"] = R.get("dyn_min_hits", f, hits)
    n["dyn_draws"] = R.get("dyn_draws", f, len(draws))

    f = "dynamic_discount/fatigue_depth_scale.csv"
    r = R.row(f, tier="pooled", label="as_shipped")
    n["dyn_rng_lo"] = R.get("dyn_rng_lo", f, r["depth"])
    n["dyn_rng_G_lo"] = R.get("dyn_rng_G_lo", f, r["G"])
    r = R.row(f, tier="pooled", label="review_clean_spec")
    n["dyn_rng_hi"] = R.get("dyn_rng_hi", f, r["depth"])
    n["dyn_rng_G_hi"] = R.get("dyn_rng_G_hi", f, r["G"])
    if n["dyn_rng_lo"] != n["dyn_depth"]:
        raise SystemExit("fatigue_depth_scale as_shipped depth differs from results.json optimum")

    # ---- Analysis 3: Don-Pedro's depth model (PR #25) ------------------
    f = "discount_opt/scenarios.csv"
    for el, tag in (("shipped_2sls", "2sls"), ("poisson_age6", "piv")):
        r = R.row(f, elasticity=el, form="logit", fatigue="off", length="7")
        n[f"dp_{tag}_depth"] = R.get(f"dp_{tag}_depth", f, r["best_depth"])
        n[f"dp_{tag}_gain"] = R.get(f"dp_{tag}_gain", f, r["best_gain_pct"])
        n[f"dp_{tag}_gain67"] = R.get(f"dp_{tag}_gain67", f, r["gain_at_typical_depth_pct"])
        n[f"dp_{tag}_loss67"] = R.get(f"dp_{tag}_loss67", f, r["typical_depth_loss_vs_best_pts"])
        n["dp_gap"] = R.get("dp_gap", f, r["gap"])

    # ---- Model 4: static counterfactual --------------------------------
    f = "nested_logit/summary_v2/counterfactuals.csv"
    n["_cf_file"] = f

    # ---- Model 6: fatigue -----------------------------------------------
    f = "saturation_v2/saturation_results.csv"
    r = R.row(f, spec="all_events", outcome="top100_lift_wk0_1")
    n["fat_depth"] = R.get("fat_depth", f, r["b_prev_depth"])
    n["fat_depth_se"] = R.get("fat_depth_se", f, r["se_prev_depth"])
    n["fat_gap"] = R.get("fat_gap", f, r["b_log_days_since_prev"])
    n["fat_gap_se"] = R.get("fat_gap_se", f, r["se_log_days_since_prev"])
    n["fat_n180"] = R.get("fat_n180", f, r["b_n_prev180"])
    n["fat_n180_se"] = R.get("fat_n180_se", f, r["se_n_prev180"])
    n["fat_mean"] = R.get("fat_mean", f, r["mean_outcome"])
    n["fat_events"] = R.get("fat_events", f, r["n_events"])
    r = R.row(f, spec="publisher_timed", outcome="top100_lift_wk0_1")
    n["fatp_depth"] = R.get("fatp_depth", f, r["b_prev_depth"])
    n["fatp_depth_se"] = R.get("fatp_depth_se", f, r["se_prev_depth"])
    n["fatp_gap"] = R.get("fatp_gap", f, r["b_log_days_since_prev"])
    n["fatp_gap_se"] = R.get("fatp_gap_se", f, r["se_log_days_since_prev"])
    n["fatp_n180"] = R.get("fatp_n180", f, r["b_n_prev180"])
    n["fatp_n180_se"] = R.get("fatp_n180_se", f, r["se_n_prev180"])
    n["fatp_events"] = R.get("fatp_events", f, r["n_events"])
    r = R.row(f, spec="pre3_clean (added after results)", outcome="review_lift_month0")
    n["fatc_depth"] = R.get("fatc_depth", f, r["b_prev_depth"])
    n["fatc_depth_se"] = R.get("fatc_depth_se", f, r["se_prev_depth"])
    n["fatc_gap"] = R.get("fatc_gap", f, r["b_log_days_since_prev"])
    n["fatc_gap_se"] = R.get("fatc_gap_se", f, r["se_log_days_since_prev"])
    n["fatc_events"] = R.get("fatc_events", f, r["n_events"])
    n["fatc_n91"] = R.get("fatc_n91", f, r["b_n_prev91_180"])
    n["fatc_n91_se"] = R.get("fatc_n91_se", f, r["se_n_prev91_180"])

    # ---- Model 7: nested logit N3 ----------------------------------------
    f = "nested_logit/n3/results.csv"
    r = R.row(f, variant="1_main")
    n["lam"] = R.get("lam", f, r["lambda"])
    n["lam_lo"] = R.get("lam_lo", f, r["lambda_lo"])
    n["lam_hi"] = R.get("lam_hi", f, r["lambda_hi"])
    n["nl_b1"] = R.get("nl_b1", f, r["b1"])
    n["nl_b1_se"] = R.get("nl_b1_se", f, r["b1_se"])
    n["nl_b2"] = R.get("nl_b2", f, r["b2"])
    n["nl_b2_se"] = R.get("nl_b2_se", f, r["b2_se"])
    n["nl_alpha"] = R.get("nl_alpha", f, r["alpha"])

    # ---- Model 5: 2022 cool-down change -------------------------------
    f = "itad/cooldown/did_summary.csv"
    top = R.row(f, sample="all", outcome="top100_weeks")
    n["cd_top_con"] = R.get("cd_top_con", f, top["n_constrained"])
    n["cd_top_unc"] = R.get("cd_top_unc", f, top["n_unconstrained"])
    for o in ("discount_days", "starts_custom", "top100_weeks", "ln1p_R_upper", "mean_depth_new"):
        r = R.row(f, sample="all", outcome=o)
        n[f"did_{o}"] = R.get(f"did_{o}", f, r["did"])
        n[f"did_{o}_se"] = R.get(f"did_{o}_se", f, r["se"])
        n[f"did_{o}_pre"] = R.get(f"did_{o}_pre", f, r["pretrend_wald_p"])
        n[f"did_{o}_n"] = R.get(f"did_{o}_n", f, r["n_obs"])
    f = "itad/cooldown/summary.json"
    d = R.json(f)
    n["cd_con"] = R.get("cd_con", f, d["groups"]["constrained"])
    n["cd_unc"] = R.get("cd_unc", f, d["groups"]["unconstrained"])
    gm = d["first_stage"]["gap_mode_20_50_by_halfyear"]
    n["cd_mode_2021"] = R.get("cd_mode_2021", f, gm["2021H2"])
    n["cd_mode_2022"] = R.get("cd_mode_2022", f, gm["2022H1"])
    n["cd_mode_2026"] = R.get("cd_mode_2026", f, gm["2026H1"])
    pd_ = d["per_discount_lift_reviews"]["did"]["tp"]
    n["cd_lift"] = R.get("cd_lift", f, pd_["coef"])
    n["cd_lift_se"] = R.get("cd_lift_se", f, pd_["se"])

    # ---- Data --------------------------------------------------------
    f = "itad/validation/validation.json"
    d = R.json(f)
    n["_validation"] = d
    f = "itad/history_coverage.json"
    n["_coverage"] = R.json(f)

    for group, folder in (("primary", ""), ("secondary", "secondary/")):
        f = f"sales_validation/{folder}comparison.csv"
        usable = [row for row in R.rows(f) if row["review_lift"].strip()]
        if not usable or not all(float(row["review_lift"]) > 0 for row in usable):
            raise ValueError(f"Revisit the sales comparison wording for {group} cases")
        key = "sales_" + group
        n[key] = R.get(key, f, len(usable))
        if group == "primary":
            n["sales_games"] = R.get("sales_games", f, len({row["appid"] for row in usable}))

    # ---- Model 8 and Iteration 1 (appendix) ----------------------------
    f = "prediction/summary.json"
    d = R.json(f)
    n["_pred"] = d
    f = "event_study/summary.json"
    n["_es1"] = R.json(f)
    f = "event_study_v2/match_level_slope/summary.json"
    d = R.json(f)["publisher"]
    n["es_slope"] = R.get("es_slope", f, d["week1"]["pct"])
    n["es_slope_lo"] = R.get("es_slope_lo", f, d["week1"]["ci_lo_pct"])
    n["es_slope_hi"] = R.get("es_slope_hi", f, d["week1"]["ci_hi_pct"])
    n["es_slope_pre"] = R.get("es_slope_pre", f, d["pretrend"]["p"])
    f = "prediction_v2/test_scores.csv"
    for m in ("train_mean", "ols", "lasso", "forest", "boosting", "average"):
        r = R.row(f, model=m)
        n[f"p2_{m}_mae"] = R.get(f"p2_{m}_mae", f, r["mae"])
        n[f"p2_{m}_r2"] = R.get(f"p2_{m}_r2", f, r["r2"])
    n["p2_bias"] = R.get("p2_bias", f, R.row(f, model="average")["bias"])
    f = "prediction_v2/quintiles.csv"
    low = R.row(f, model="average", quintile=1)
    high = R.row(f, model="average", quintile=5)
    n["p2_low_actual"] = R.get("p2_low_actual", f, low["mean_actual_pct"])
    n["p2_high_actual"] = R.get("p2_high_actual", f, high["mean_actual_pct"])
    n["p2_high_pred"] = R.get("p2_high_pred", f, high["mean_pred_pct"])
    n["_pred2"] = R.json("prediction_v2/summary.json")
    n["_br1"] = R.json("panels_v2/build_report.json")
    return n, R


# ---- formatting ----------------------------------------------------------
MINUS = "−"


def num(x, d=2, sign=False, comma=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        raise SystemExit("refusing to print a missing number")
    s = f"{abs(x):,.{d}f}" if comma else f"{abs(x):.{d}f}"
    if x < 0 and float(s.replace(",", "")) != 0:
        return MINUS + s
    return ("+" + s) if sign else s


def pp(x, d=1, sign=True):
    """Probability (0.19) -> '+19.0'"""
    return num(100 * x, d, sign)


def count(x):
    return f"{int(round(x)):,}"
