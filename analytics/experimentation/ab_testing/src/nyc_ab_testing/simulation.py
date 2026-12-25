from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .design import randomize_within_strata
from .inference import stratified_welch_test


def create_synthetic_outcomes(
    actual_evaluation_outcomes: np.ndarray,
    assignment: np.ndarray,
    treatment_effect_pct: float,
) -> np.ndarray:
    """Apply an explicitly synthetic multiplicative reduction to treatment units only."""
    if not 0 <= treatment_effect_pct < 100:
        raise ValueError("Treatment effect percentage must be between 0 and 100.")
    outcomes = np.asarray(actual_evaluation_outcomes, dtype=float).copy()
    assignment = np.asarray(assignment, dtype=np.int8)
    if len(outcomes) != len(assignment):
        raise ValueError("Outcomes and assignment must have equal lengths.")
    outcomes[assignment == 1] *= 1.0 - (treatment_effect_pct / 100.0)
    return outcomes


def build_scenario_table(
    baseline_outcomes: np.ndarray,
    evaluation_outcomes: np.ndarray,
    assignment: np.ndarray,
    strata: np.ndarray,
    scenarios_pct: list[float],
    alpha: float,
) -> pd.DataFrame:
    rows = []
    for effect_pct in scenarios_pct:
        synthetic_evaluation = create_synthetic_outcomes(evaluation_outcomes, assignment, float(effect_pct))
        adjusted_change = synthetic_evaluation - np.asarray(baseline_outcomes, dtype=float)
        result = stratified_welch_test(adjusted_change, assignment, strata, alpha=alpha)
        rows.append({
            "synthetic_treatment_effect_pct": float(effect_pct),
            "treatment_mean_change_trips_per_zone_day": result["treatment_mean_change"],
            "control_mean_change_trips_per_zone_day": result["control_mean_change"],
            "difference_in_changes_treatment_minus_control": result["difference_treatment_minus_control"],
            "welch_two_sided_p_value": result["welch_two_sided_p_value"],
            "confidence_interval_low": result["difference_ci_low"],
            "confidence_interval_high": result["difference_ci_high"],
        })
    return pd.DataFrame(rows)


def _wilson_interval(successes: int, trials: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if trials <= 0:
        raise ValueError("Trials must be positive.")
    p = successes / trials
    denominator = 1.0 + (z * z / trials)
    center = (p + z * z / (2.0 * trials)) / denominator
    half = (z / denominator) * math.sqrt((p * (1.0 - p) / trials) + (z * z / (4.0 * trials * trials)))
    return max(0.0, center - half), min(1.0, center + half)


def estimate_power_curve(
    baseline_outcomes: np.ndarray,
    evaluation_outcomes: np.ndarray,
    strata: np.ndarray,
    original_assignment: np.ndarray,
    effects_pct: list[float],
    simulations: int,
    alpha: float,
    seed: int,
) -> pd.DataFrame:
    """Estimate power using the same baseline-adjusted, stratum-weighted test statistic.

    Re-randomization preserves the observed treatment count in every original stratum.
    The parametric Satterthwaite t approximation is used for the high-volume power loop;
    the primary observed result remains the exact-scheme Monte Carlo permutation test.
    """
    baseline_outcomes = np.asarray(baseline_outcomes, dtype=float)
    evaluation_outcomes = np.asarray(evaluation_outcomes, dtype=float)
    strata = np.asarray(strata)
    original_assignment = np.asarray(original_assignment, dtype=np.int8)
    if not (len(baseline_outcomes) == len(evaluation_outcomes) == len(strata) == len(original_assignment)):
        raise ValueError("Baseline, evaluation, strata and assignment arrays must have equal lengths.")
    if simulations < 100:
        raise ValueError("At least 100 simulations per effect are required for a useful power diagnostic.")
    rng = np.random.default_rng(seed)
    rows = []
    for effect_pct in effects_pct:
        significant = 0
        for _ in range(int(simulations)):
            assignment = randomize_within_strata(strata, original_assignment, rng)
            synthetic_evaluation = create_synthetic_outcomes(evaluation_outcomes, assignment, float(effect_pct))
            adjusted_change = synthetic_evaluation - baseline_outcomes
            result = stratified_welch_test(
                adjusted_change, assignment, strata, alpha=alpha, include_ci=False
            )
            if result["welch_two_sided_p_value"] < alpha:
                significant += 1
        power = significant / float(simulations)
        mc_low, mc_high = _wilson_interval(significant, simulations)
        rows.append({
            "synthetic_treatment_effect_pct": float(effect_pct),
            "simulations": int(simulations),
            "significant_simulations": int(significant),
            "estimated_power": float(power),
            "monte_carlo_standard_error": float(np.sqrt(power * (1.0 - power) / simulations)),
            "monte_carlo_95pct_ci_low": float(mc_low),
            "monte_carlo_95pct_ci_high": float(mc_high),
            "alpha": float(alpha),
            "test_method": "Stratified Satterthwaite t-test on baseline-adjusted changes",
        })
    result = pd.DataFrame(rows).sort_values("synthetic_treatment_effect_pct").reset_index(drop=True)
    result["mde_lower_bound_at_target_power"] = result["monte_carlo_95pct_ci_low"]
    result["is_null_scenario"] = result["synthetic_treatment_effect_pct"] == 0.0
    if result["is_null_scenario"].any():
        null_row = result.loc[result["is_null_scenario"]].iloc[0]
        null_rate = float(null_row["estimated_power"])
        null_low = float(null_row["monte_carlo_95pct_ci_low"])
        null_high = float(null_row["monte_carlo_95pct_ci_high"])
        calibrated = null_low <= alpha <= null_high
        result["null_rejection_rate"] = null_rate
        result["null_calibration_ci_low"] = null_low
        result["null_calibration_ci_high"] = null_high
        result["null_calibration_includes_nominal_alpha"] = bool(calibrated)
    else:
        result["null_rejection_rate"] = np.nan
        result["null_calibration_ci_low"] = np.nan
        result["null_calibration_ci_high"] = np.nan
        result["null_calibration_includes_nominal_alpha"] = False
    return result
