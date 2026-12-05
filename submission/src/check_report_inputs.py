"""Check inputs for the portable copy of 07_build_report_v2.py without reading panels."""
import argparse
import json
from pathlib import Path


# Relative to src/output. Keep this list in step with the report's input and figure calls.
REQUIRED = """
panels/build_report.json
panels_v2/build_report.json
panels_v2/sale_windows.csv
panels_v2/spells.parquet
panels_v2/game_day.parquet
panels_v2/data_dictionary.md
event_study/summary.json
event_study/heterogeneity.csv
event_study/coefs_platform.csv
event_study/coefs_publisher.csv
event_study/figures/fig_event_study_paths.png
event_study/figures/fig_event_study_depth.png
event_study/figures/fig_event_study_heterogeneity.png
event_study_v2/ref_m7_m2/summary.json
event_study_v2/match_level_slope/summary.json
event_study_v2/ref_and_match/summary.json
demand/results_table.csv
demand/crosscheck.json
demand/diagnostics/diagnostics.csv
demand/diagnostics/reduced_form.csv
demand/event_alpha/headline.json
demand/event_alpha/figures/fig_alpha_event_study.png
optimal_v2/summary.json
optimal_v2/summary_by_nest.csv
optimal_v2/optimal_by_game_month.parquet
optimal_v2/figures/fig_optimal_vs_actual_discount.png
optimal_v2/figures/fig_revenue_gain_by_tier_and_nest.png
itad/id_map_coverage.json
itad/panels/sale_windows_itad.csv
itad/validation/validation.json
itad/event_studies/revenue_rank_summary.csv
itad/event_studies/payoff_summary.csv
itad/event_studies/coefs_payoff.csv
itad/event_studies/payoff_pretrend_adjusted.csv
itad/event_studies/alpha_by_tier.csv
itad/event_studies/summary.json
itad/event_studies/figures/fig_revenue_rank.png
itad/event_studies/figures/fig_payoff.png
itad/event_studies_refwindow/rank_refwindow_summary.csv
itad/cooldown/summary.json
itad/cooldown/did_summary.csv
itad/cooldown/figures/fig_cooldown_gaps.png
nested_logit/n1/results_table.csv
nested_logit/n2/results.csv
nested_logit/n3/results.csv
nested_logit/panel_checks.json
nested_logit/summary_v2/counterfactuals.csv
nested_logit/summary_v2/implications.csv
nested_logit/summary_v2/summary.json
saturation_v2/saturation_results.csv
saturation_v2/events_summary.json
rule_timed/rule_timed_summary.csv
""".split()

# Snapshot cutoffs from docs/DECISIONS_ITAD.md, X1 and X3.
METADATA = {
    "itad/topsellers_2019_2026_checks.json": {
        "last_week": "2026-11-10", "weeks_loaded": 411, "weeks_missing_on_disk": [],
    },
    "itad/build_report.json": {"last_full_day": "2026-11-19", "convention": "pacific_end"},
}


def check(output, appendix):
    errors = []
    warnings = []
    required = REQUIRED.copy()
    if (output / "prediction/summary.json").exists():
        required.extend(["prediction/summary.json", "prediction/figures/fig_predicted_vs_actual.png"])
    else:
        warnings.append("Missing prediction/summary.json. The builder will skip the original prediction section.")
    for name in required:
        path = output / name
        if not path.is_file() or not path.stat().st_size:
            errors.append(f"Missing or empty {name}")
    if not appendix.is_file() or not appendix.stat().st_size:
        errors.append("Missing or empty submission/docs/DECISIONS.md")
    counts = output / "panels/build_report.json"
    if counts.is_file() and counts.stat().st_size:
        try:
            report = json.loads(counts.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            errors.append("Cannot read panels/build_report.json as UTF-8 JSON")
        else:
            for part in (1, 2):
                key = f"PlayerCountHistoryPart{part}_files"
                if not isinstance(report, dict) or key not in report:
                    errors.append(f"Missing {key} in panels/build_report.json. Use the original uncached build log.")
    if (output / "report_figures/fig1_sale_calendar.png").exists():
        warnings.append("The builder reuses the saved sale calendar. Check that it matches the selected panels.")
    for name, expected in METADATA.items():
        path = output / name
        if not path.is_file():
            warnings.append(f"Cannot verify snapshot dates without {name}")
            continue
        try:
            actual = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            errors.append(f"Cannot read {name} as UTF-8 JSON")
            continue
        for key, value in expected.items():
            if not isinstance(actual, dict) or actual.get(key) != value:
                errors.append(f"{name} differs from the baseline. Expected {key} = {value!r}")
    return errors, warnings


def main():
    src = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=src / "output",
                        help="inspect another output tree, such as ../results (does not redirect the builder)")
    args = parser.parse_args()
    errors, warnings = check(args.output, src.parent / "docs/DECISIONS.md")
    for message in warnings:
        print("Warning -", message)
    for message in errors:
        print("Error -", message)
    print(f"{len(errors)} errors, {len(warnings)} warnings. Checked file presence, size and available date metadata.")
    print("See the submission README for the portable builder and staging instructions. This check does not validate estimates.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
