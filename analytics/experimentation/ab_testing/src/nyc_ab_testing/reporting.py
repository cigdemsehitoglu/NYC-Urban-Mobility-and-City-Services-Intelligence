from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import numpy as np


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def build_group_summary(assignments: pd.DataFrame, synthetic_outcomes: pd.Series) -> pd.DataFrame:
    rows = []
    for flag, label in [(0, "CONTROL"), (1, "TREATMENT")]:
        group = assignments.loc[assignments["treatment_flag"] == flag]
        synthetic = synthetic_outcomes.loc[group.index]
        change = synthetic.to_numpy(dtype=float) - group["baseline_mean_daily_trips"].to_numpy(dtype=float)
        rows.append({
            "group": label,
            "zones": int(len(group)),
            "baseline_mean_daily_trips": float(group["baseline_mean_daily_trips"].mean()),
            "historical_evaluation_mean_daily_trips": float(group["evaluation_mean_daily_trips"].mean()),
            "synthetic_evaluation_mean_daily_trips": float(synthetic.mean()),
            "historical_change_trips_per_zone_day": float(
                (group["evaluation_mean_daily_trips"] - group["baseline_mean_daily_trips"]).mean()
            ),
            "synthetic_change_trips_per_zone_day": float(np.mean(change)),
        })
    return pd.DataFrame(rows)

def write_markdown_report(
    path: Path,
    config: dict[str, Any],
    quality: dict[str, Any],
    diagnostics: dict[str, Any],
    primary: dict[str, Any],
    permutation: dict[str, Any],
    power: pd.DataFrame,
    mde_pct: float | None,
    run_id: str,
    post_only_sensitivity: dict[str, Any],
) -> None:
    effect = float(config["simulation"]["illustrative_treatment_effect_pct"])
    achieved = "not reached within tested grid" if mde_pct is None else f"{mde_pct:.1f}%"
    null_rows = power.loc[power["synthetic_treatment_effect_pct"] == 0.0]
    if not null_rows.empty:
        null_row = null_rows.iloc[0]
        null_calibration = (
            f"{null_row['estimated_power']:.4f} (95% Monte Carlo interval "
            f"[{null_row['monte_carlo_95pct_ci_low']:.4f}, {null_row['monte_carlo_95pct_ci_high']:.4f}]); "
            f"nominal alpha inside interval: {bool(null_row['null_calibration_includes_nominal_alpha'])}"
        )
    else:
        null_calibration = "not evaluated (0% effect scenario missing)"
    lines = [
        "# NYC TLC Pickup-Zone A/B Experiment Simulation Report",
        "",
        f"- Run ID: `{run_id}`",
        f"- Experiment ID: `{config['experiment_id']}`",
        "- Status: **SIMULATION ONLY — NOT A LIVE FIELD EXPERIMENT**",
        "",
        "## Executive interpretation",
        "",
        f"This run applies an illustrative **{effect:.1f}% synthetic reduction** to the evaluation-period outcome for randomly assigned treatment zones. "
        "The reduction is injected by code; it was not observed in NYC operations. No real intervention or treatment exposure exists in this dataset.",
        "",
        "The primary endpoint is a zone-level change score (evaluation-period mean daily trips minus baseline-period mean daily trips). "
        "This baseline adjustment prevents the post-period-only comparison from being interpreted without accounting for pre-period differences.",
        "",
        "## Design",
        "",
        f"- Randomization unit: pickup zone ({diagnostics['control_zones'] + diagnostics['treatment_zones']} zones).",
        f"- Allocation: {diagnostics['treatment_zones']} treatment / {diagnostics['control_zones']} control.",
        f"- Stratification: {config['randomization']['strata_count']} baseline-demand strata; seed `{config['randomization']['seed']}`.",
        f"- Baseline: {config['baseline_period']['start']} to {config['baseline_period']['end']}.",
        f"- Evaluation: {config['evaluation_period']['start']} to {config['evaluation_period']['end']}.",
        f"- Primary metric: `{config['primary_metric']['name']}`; analysis outcome is evaluation minus baseline daily trips per zone.",
        "- Primary inference: stratified randomization permutation test on the stratum-weighted difference in change scores.",
        "- Parametric cross-check and power approximation: stratum-weighted Satterthwaite t-test on the same change-score endpoint.",
        "",
        "## Primary synthetic scenario",
        "",
        f"- Treatment mean change: {primary['treatment_mean_change']:.4f} trips/zone/day.",
        f"- Control mean change: {primary['control_mean_change']:.4f} trips/zone/day.",
        f"- Difference in changes (treatment minus control): {primary['difference_treatment_minus_control']:.4f} trips/zone/day.",
        f"- Parametric two-sided p-value: {primary['welch_two_sided_p_value']:.6f}.",
        f"- Parametric {primary['difference_ci_level'] * 100:.0f}% CI: [{primary['difference_ci_low']:.4f}, {primary['difference_ci_high']:.4f}].",
        f"- Stratified permutation two-sided p-value: {permutation['two_sided_p_value']:.6f} ({permutation['permutations']} permutations).",
        f"- Directional reduction p-value (secondary): {permutation['one_sided_reduction_p_value']:.6f}.",
        f"- Post-period-only unadjusted sensitivity difference: {post_only_sensitivity['difference_treatment_minus_control']:.4f} trips/zone/day; Welch p={post_only_sensitivity['welch_two_sided_p_value']:.6f}. This is secondary and is not the primary baseline-adjusted estimate.",
        "",
        "## Randomization and data-quality diagnostics",
        "",
        f"- Baseline standardized mean difference: {diagnostics['baseline_standardized_mean_difference']:.4f}.",
        f"- Absolute baseline SMD below 0.10: {diagnostics['absolute_smd_below_0_1']} (diagnostic threshold, not a guarantee of equivalence).",
        f"- Source rows: {quality['raw_rows']}; unique pickup zones: {quality['unique_pickup_zones']}.",
        f"- Global calendar dates present: {quality['calendar_days_observed']}/{quality['calendar_days_expected']}.",
        f"- Zone/date observation coverage: {quality['zone_day_observation_coverage_pct']:.4f}%.",
        f"- Absent zone/date pairs zero-filled: {quality['absent_zone_day_combinations_zero_filled']}.",
        "- Zero-fill is an explicit assumption: absent zone/date rows are interpreted as zero trips. Validate this against the Gold model contract before interpreting results.",
        "",
        "## Power and minimum detectable effect diagnostics",
        "",
        f"- Target power: {config['simulation']['minimum_target_power']:.0%}.",
        f"- First tested effect whose 95% Monte Carlo lower bound reaches target power: {achieved}.",
        f"- Null rejection rate at 0% synthetic effect: {null_calibration}.",
        "- Power simulation re-randomizes treatment within the observed strata and applies the synthetic effect only to re-randomized treatment zones.",
        "- Power uses the same baseline-adjusted change endpoint and stratum-weighted Satterthwaite t approximation; the observed primary p-value uses the stratified randomization permutation test.",
        "- `estimated_power` is the raw Monte Carlo estimate. MDE qualification uses the lower bound of the 95% Monte Carlo Wilson interval, not a smoothed point estimate.",
        "- Monte Carlo intervals quantify simulation error, not uncertainty about a future live intervention.",
        "",
        "## Limitations and permitted claims",
        "",
        "1. No intervention was deployed and no actual treatment exposure was recorded.",
        "2. Treatment outcomes are synthetic counterfactuals created by multiplying treated-zone evaluation outcomes by the configured reduction factor.",
        "3. Zone-level interference is plausible: taxi demand and driver supply can move across adjacent zones. The no-interference assumption is not established.",
        "4. Daily pickup-trip volume alone does not measure waiting time, congestion, safety, passenger welfare or service quality.",
        "5. The first/second-half split is a historical design exercise; baseline adjustment does not remove seasonality, macro changes, or other time-varying confounding in observed NYC history.",
        "6. Missing zone/date combinations are zero-filled by explicit assumption; incomplete source capture could bias results.",
        "7. The randomization is simulated over historical zones; it is not an actual assignment or deployment.",
        "",
        "**Permitted portfolio wording:** ‘Built and validated a reproducible, stratified pickup-zone A/B experiment simulation using historical TLC zone-day data, baseline-adjusted change outcomes, randomization inference, and Monte Carlo power diagnostics.’",
        "",
        "**Not permitted:** ‘Ran a live NYC taxi A/B test’, ‘proved a real intervention reduced demand’, or ‘estimated a causal policy effect from observed treatment data’. ",
        "",
        "## Files produced",
        "",
        "- `experiment_assignments.csv`",
        "- `group_summary.csv`",
        "- `baseline_balance_by_stratum.csv`",
        "- `scenario_effects.csv`",
        "- `power_curve.csv`",
        "- `primary_effect_estimate.json`",
        "- `post_only_sensitivity.json`",
        "- `permutation_test.json`",
        "- `input_quality.json`",
        "- `run_manifest.json`",
        "- `summary.md`",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")

def utc_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
