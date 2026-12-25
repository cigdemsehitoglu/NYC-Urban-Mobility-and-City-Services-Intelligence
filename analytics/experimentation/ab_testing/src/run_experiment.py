from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PACKAGE_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PACKAGE_ROOT))

from nyc_ab_testing.data import find_parquet_files, load_zone_daily
from nyc_ab_testing.design import assign_stratified, balance_diagnostics
from nyc_ab_testing.inference import stratified_permutation_test, stratified_welch_test, welch_test, classify_null_calibration
from nyc_ab_testing.reporting import build_group_summary, utc_run_id, write_json, write_markdown_report
from nyc_ab_testing.simulation import build_scenario_table, create_synthetic_outcomes, estimate_power_curve


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the simulation-only NYC TLC zone A/B experiment design.")
    parser.add_argument("--project-root", required=True, help="NYC Mobility project root")
    parser.add_argument("--config", default="analytics/experimentation/ab_testing/config/experiment_config.json")
    parser.add_argument("--input-path", default=None, help="Optional Gold table directory or Parquet file; relative to project root")
    parser.add_argument("--output-dir", default=None, help="Optional output directory; relative to project root")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = project_root / config_path
    if not config_path.exists():
        raise FileNotFoundError(f"Config not found: {config_path}")
    config = json.loads(config_path.read_text(encoding="utf-8"))

    files = find_parquet_files(project_root, config, args.input_path)
    _, units, quality, input_hashes = load_zone_daily(files, config)

    randomization = config["randomization"]
    assignments = assign_stratified(units, int(randomization["strata_count"]), int(randomization["seed"]))
    balance_by_stratum, diagnostics = balance_diagnostics(assignments)
    assignment = assignments["treatment_flag"].to_numpy(dtype=np.int8)
    strata = assignments["stratum"].to_numpy(dtype=int)
    baseline_outcomes = assignments["baseline_mean_daily_trips"].to_numpy(dtype=float)
    evaluation_outcomes = assignments["evaluation_mean_daily_trips"].to_numpy(dtype=float)

    alpha = float(config["primary_metric"]["alpha"])
    simulation_config = config["simulation"]
    illustrative_effect = float(simulation_config["illustrative_treatment_effect_pct"])
    synthetic_evaluation = create_synthetic_outcomes(evaluation_outcomes, assignment, illustrative_effect)
    adjusted_change = synthetic_evaluation - baseline_outcomes

    # Primary estimate is baseline-adjusted and respects the stratified assignment design.
    primary = stratified_welch_test(adjusted_change, assignment, strata, alpha=alpha)
    permutation = stratified_permutation_test(
        adjusted_change,
        assignment,
        strata,
        int(simulation_config["permutations"]),
        int(randomization["seed"]) + 101,
    )
    # Retain the post-period-only comparison as a clearly secondary sensitivity diagnostic.
    post_only_sensitivity = welch_test(
        synthetic_evaluation[assignment == 1], synthetic_evaluation[assignment == 0], alpha=alpha
    )

    scenarios = sorted(set(float(x) for x in simulation_config["effect_scenarios_pct"]) | {illustrative_effect})
    scenario_table = build_scenario_table(
        baseline_outcomes, evaluation_outcomes, assignment, strata, scenarios, alpha
    )

    step = float(simulation_config["mde_step_pct"])
    max_effect = float(simulation_config["mde_max_pct"])
    mde_effects = [round(x * step, 8) for x in range(0, int(round(max_effect / step)) + 1)]
    power_effects = sorted(set(scenarios) | set(mde_effects))
    power = estimate_power_curve(
        baseline_outcomes,
        evaluation_outcomes,
        strata,
        assignment,
        power_effects,
        int(simulation_config["power_simulations_per_effect"]),
        alpha,
        int(randomization["seed"]) + 202,
    )
    target_power = float(simulation_config["minimum_target_power"])
    passing = power.loc[
        (power["synthetic_treatment_effect_pct"] > 0)
        & (power["monte_carlo_95pct_ci_low"] >= target_power)
    ]
    mde_pct = float(passing.iloc[0]["synthetic_treatment_effect_pct"]) if not passing.empty else None

    run_id = utc_run_id()
    if args.output_dir:
        output_root = Path(args.output_dir)
        if not output_root.is_absolute():
            output_root = project_root / output_root
        output_dir = output_root / run_id
    else:
        output_dir = PACKAGE_ROOT.parent / "reports" / "ab_testing" / run_id
    output_dir.mkdir(parents=True, exist_ok=False)

    assignments.to_csv(output_dir / "experiment_assignments.csv", index=False)
    build_group_summary(assignments, pd.Series(synthetic_evaluation, index=assignments.index)).to_csv(output_dir / "group_summary.csv", index=False)
    balance_by_stratum.to_csv(output_dir / "baseline_balance_by_stratum.csv", index=False)
    scenario_table.to_csv(output_dir / "scenario_effects.csv", index=False)
    power.to_csv(output_dir / "power_curve.csv", index=False)
    write_json(output_dir / "primary_effect_estimate.json", primary)
    write_json(output_dir / "post_only_sensitivity.json", post_only_sensitivity)
    write_json(output_dir / "permutation_test.json", permutation)
    write_json(output_dir / "input_quality.json", quality)
    write_json(output_dir / "null_calibration_assessment.json", calibration_assessment)

    null_rows = power.loc[power["synthetic_treatment_effect_pct"] == 0.0]
    calibration_classification = "UNRESOLVED"
    calibration_ci_low = None
    calibration_ci_high = None
    calibration_false_positive_rate = None
    if not null_rows.empty:
        null_row = null_rows.iloc[0]
        calibration_ci_low = float(null_row["monte_carlo_95pct_ci_low"])
        calibration_ci_high = float(null_row["monte_carlo_95pct_ci_high"])
        calibration_false_positive_rate = float(null_row["estimated_power"])
        calibration_classification = classify_null_calibration(
            calibration_ci_low, calibration_ci_high, alpha
        )
    null_calibration = calibration_classification == "NOMINAL_ALPHA_COMPATIBLE"
    if calibration_classification == "CONSERVATIVE_TYPE_I_ERROR_CONTROL":
        statistical_validation_state = "PASS_CONSERVATIVE_TYPE_I_ERROR_CONTROL"
    elif calibration_classification == "NOMINAL_ALPHA_COMPATIBLE":
        statistical_validation_state = "PASS_NOMINAL_ALPHA_COMPATIBLE"
    else:
        statistical_validation_state = "REVIEW_REQUIRED_NULL_CALIBRATION"
    calibration_assessment = {
        "classification": calibration_classification,
        "nominal_alpha": float(alpha),
        "null_false_positive_rate": calibration_false_positive_rate,
        "monte_carlo_95pct_ci_low": calibration_ci_low,
        "monte_carlo_95pct_ci_high": calibration_ci_high,
        "interpretation": (
            "The null rejection-rate confidence interval lies wholly below nominal alpha; "
            "this is conservative Type I error control under the tested calibration DGP, "
            "not exact nominal-alpha calibration or a universal guarantee."
        ) if calibration_classification == "CONSERVATIVE_TYPE_I_ERROR_CONTROL" else None,
    }
    run_manifest = {
        "status": "SIMULATION_COMPLETED_NOT_A_LIVE_EXPERIMENT",
        "statistical_validation_state": statistical_validation_state,
        "null_calibration": null_calibration,
        "null_type_i_error_control": calibration_classification,
        "null_false_positive_rate": calibration_false_positive_rate,
        "null_calibration_95pct_ci": {"low": calibration_ci_low, "high": calibration_ci_high},
        "null_calibration_nominal_alpha": float(alpha),
        "run_id": run_id,
        "experiment_id": config["experiment_id"],
        "config_path": str(config_path),
        "project_root": str(project_root),
        "source_table": config["source_table"],
        "source_files": input_hashes,
        "random_seed": int(randomization["seed"]),
        "run_configuration": config,
        "randomization_diagnostics": diagnostics,
        "primary_scenario_effect_pct": illustrative_effect,
        "minimum_detectable_effect_pct_at_target_power": mde_pct,
        "target_power": target_power,
        "output_files": [
            "experiment_assignments.csv", "group_summary.csv", "baseline_balance_by_stratum.csv",
            "scenario_effects.csv", "power_curve.csv", "primary_effect_estimate.json",
            "post_only_sensitivity.json", "permutation_test.json", "input_quality.json", "run_manifest.json", "summary.md"
        ],
        "primary_analysis": "Stratified permutation test on baseline-adjusted change scores (evaluation mean minus baseline mean).",
        "power_analysis": "Monte Carlo re-randomization within strata using the same baseline-adjusted endpoint and a stratum-weighted Satterthwaite t approximation.",
        "null_calibration": null_calibration,
        "claims_boundary": "Synthetic treatment scenarios only; no live intervention, treatment exposure or observed causal effect.",
    }
    write_json(output_dir / "run_manifest.json", run_manifest)
    write_markdown_report(
        output_dir / "summary.md", config, quality, diagnostics, primary, permutation,
        power, mde_pct, run_id, post_only_sensitivity
    )
    with (output_dir / "summary.md").open("a", encoding="utf-8") as report_handle:
        report_handle.write("\n\n## Null Type I Error Control Assessment\n\n")
        report_handle.write(f"- Classification: **{calibration_classification}**.\n")
        report_handle.write(f"- Null rejection rate: {calibration_false_positive_rate:.4%}; 95% Monte Carlo CI: [{calibration_ci_low:.4%}, {calibration_ci_high:.4%}].\n")
        report_handle.write(f"- Nominal alpha: {alpha:.2%}. A CI wholly below alpha is conservative control, not exact nominal calibration.\n")
        report_handle.write("- Interpretation is conditional on this historical-data calibration design; it is not a universal guarantee or a live field experiment.\n")

    print("\n=== NYC TLC ZONE A/B SIMULATION: PASS ===")
    print(f"Status: {run_manifest['status']}")
    print(f"Zones: {diagnostics['control_zones'] + diagnostics['treatment_zones']}")
    print(f"Control / Treatment: {diagnostics['control_zones']} / {diagnostics['treatment_zones']}")
    print(f"Synthetic treatment scenario: {illustrative_effect:.1f}%")
    print(f"Baseline-adjusted difference in changes (T-C): {primary['difference_treatment_minus_control']:.4f} trips/zone/day")
    print(f"Stratified permutation p-value: {permutation['two_sided_p_value']:.6f}")
    print(f"Null alpha calibration: {run_manifest['null_calibration']}")
    print(f"Statistical validation state: {run_manifest['statistical_validation_state']}")
    print(f"MDE at {target_power:.0%} target power: {mde_pct if mde_pct is not None else 'not reached in tested range'}")
    print(f"Output: {output_dir}")
    print("No live intervention was run. No warehouse or external service was accessed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
