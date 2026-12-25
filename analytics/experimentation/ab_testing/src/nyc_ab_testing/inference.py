from __future__ import annotations

import math
from typing import Any

import numpy as np


def _beta_continued_fraction(a: float, b: float, x: float) -> float:
    max_iter = 300
    eps = 3.0e-14
    fp_min = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fp_min:
        d = fp_min
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fp_min:
            d = fp_min
        c = 1.0 + aa / c
        if abs(c) < fp_min:
            c = fp_min
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fp_min:
            d = fp_min
        c = 1.0 + aa / c
        if abs(c) < fp_min:
            c = fp_min
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def regularized_incomplete_beta(x: float, a: float, b: float) -> float:
    if a <= 0 or b <= 0:
        raise ValueError("Beta shape parameters must be positive.")
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    log_bt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    bt = math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        value = bt * _beta_continued_fraction(a, b, x) / a
    else:
        value = 1.0 - bt * _beta_continued_fraction(b, a, 1.0 - x) / b
    return min(1.0, max(0.0, value))


def student_t_cdf(value: float, degrees_freedom: float) -> float:
    if degrees_freedom <= 0:
        raise ValueError("Degrees of freedom must be positive.")
    if value == 0:
        return 0.5
    x = degrees_freedom / (degrees_freedom + value * value)
    ib = regularized_incomplete_beta(x, degrees_freedom / 2.0, 0.5)
    return 1.0 - 0.5 * ib if value > 0 else 0.5 * ib


def student_t_ppf(probability: float, degrees_freedom: float) -> float:
    if not 0 < probability < 1:
        raise ValueError("Probability must be between zero and one.")
    if probability == 0.5:
        return 0.0
    if probability < 0.5:
        return -student_t_ppf(1.0 - probability, degrees_freedom)
    low, high = 0.0, 1.0
    while student_t_cdf(high, degrees_freedom) < probability:
        high *= 2.0
        if high > 1.0e6:
            raise ArithmeticError("Could not bracket Student-t quantile.")
    for _ in range(100):
        mid = (low + high) / 2.0
        if student_t_cdf(mid, degrees_freedom) < probability:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def classify_null_calibration(ci_low: float, ci_high: float, alpha: float = 0.05) -> str:
    """Classify null rejection-rate uncertainty against the nominal Type I error.

    A CI wholly below alpha is conservative control, not nominal calibration.
    A CI containing alpha is nominal-alpha compatible; one wholly above alpha
    indicates anti-conservative Type I error under the tested calibration DGP.
    """
    if not (0.0 <= ci_low <= ci_high <= 1.0):
        raise ValueError("Null calibration interval must satisfy 0 <= low <= high <= 1.")
    if not (0.0 < alpha < 1.0):
        raise ValueError("Nominal alpha must be between 0 and 1.")
    if ci_low <= alpha <= ci_high:
        return "NOMINAL_ALPHA_COMPATIBLE"
    if ci_high < alpha:
        return "CONSERVATIVE_TYPE_I_ERROR_CONTROL"
    return "ANTI_CONSERVATIVE_TYPE_I_ERROR"


def welch_test(treatment: np.ndarray, control: np.ndarray, alpha: float = 0.05) -> dict[str, Any]:
    """Unstratified Welch test; retained as a secondary descriptive cross-check."""
    treatment = np.asarray(treatment, dtype=float)
    control = np.asarray(control, dtype=float)
    if len(treatment) < 2 or len(control) < 2:
        raise ValueError("Welch test requires at least two observations per group.")
    mean_t = float(np.mean(treatment))
    mean_c = float(np.mean(control))
    var_t = float(np.var(treatment, ddof=1))
    var_c = float(np.var(control, ddof=1))
    term_t = var_t / len(treatment)
    term_c = var_c / len(control)
    standard_error = math.sqrt(term_t + term_c)
    difference = mean_t - mean_c
    if standard_error == 0:
        t_stat = 0.0 if difference == 0 else math.copysign(float("inf"), difference)
        df = float(len(treatment) + len(control) - 2)
        p_value = 1.0 if difference == 0 else 0.0
        ci_low = difference
        ci_high = difference
    else:
        t_stat = difference / standard_error
        denominator = (term_t * term_t) / (len(treatment) - 1) + (term_c * term_c) / (len(control) - 1)
        df = ((term_t + term_c) ** 2) / denominator if denominator > 0 else float(len(treatment) + len(control) - 2)
        p_value = min(1.0, 2.0 * (1.0 - student_t_cdf(abs(t_stat), df)))
        critical = student_t_ppf(1.0 - alpha / 2.0, df)
        ci_low = difference - critical * standard_error
        ci_high = difference + critical * standard_error
    relative_pct = ((mean_t / mean_c) - 1.0) * 100.0 if mean_c != 0 else None
    return {
        "treatment_n": int(len(treatment)),
        "control_n": int(len(control)),
        "treatment_mean": mean_t,
        "control_mean": mean_c,
        "difference_treatment_minus_control": float(difference),
        "welch_t_statistic": float(t_stat),
        "welch_degrees_freedom": float(df),
        "welch_two_sided_p_value": float(p_value),
        "difference_ci_level": 1.0 - alpha,
        "difference_ci_low": float(ci_low),
        "difference_ci_high": float(ci_high),
        "alpha": float(alpha),
    }


def stratified_welch_test(
    outcomes: np.ndarray,
    assignment: np.ndarray,
    strata: np.ndarray,
    alpha: float = 0.05,
    include_ci: bool = True,
) -> dict[str, Any]:
    """Stratum-weighted difference in means with a Satterthwaite t approximation."""
    outcomes = np.asarray(outcomes, dtype=float)
    assignment = np.asarray(assignment, dtype=np.int8)
    strata = np.asarray(strata)
    if not (len(outcomes) == len(assignment) == len(strata)):
        raise ValueError("Outcomes, assignments and strata must have equal lengths.")
    if not np.isfinite(outcomes).all():
        raise ValueError("Outcomes must be finite.")
    if set(np.unique(assignment).tolist()) != {0, 1}:
        raise ValueError("Both treatment and control assignments are required.")

    mean_t = 0.0
    mean_c = 0.0
    variance = 0.0
    denominator = 0.0
    for value in np.unique(strata):
        indices = np.flatnonzero(strata == value)
        weight = len(indices) / len(outcomes)
        t = outcomes[indices[assignment[indices] == 1]]
        c = outcomes[indices[assignment[indices] == 0]]
        if len(t) < 2 or len(c) < 2:
            raise ValueError(f"Each stratum requires at least two treatment and two control units; stratum={value!r}.")
        mean_t += weight * float(np.mean(t))
        mean_c += weight * float(np.mean(c))
        term_t = weight * weight * float(np.var(t, ddof=1)) / len(t)
        term_c = weight * weight * float(np.var(c, ddof=1)) / len(c)
        variance += term_t + term_c
        denominator += term_t * term_t / (len(t) - 1) + term_c * term_c / (len(c) - 1)
    difference = mean_t - mean_c
    df = variance * variance / denominator if denominator > 0 else float(len(outcomes) - len(np.unique(strata)) - 1)
    standard_error = math.sqrt(max(variance, 0.0))
    if standard_error == 0:
        t_stat = 0.0 if difference == 0 else math.copysign(float("inf"), difference)
        p_value = 1.0 if difference == 0 else 0.0
        ci_low = difference
        ci_high = difference
    else:
        t_stat = difference / standard_error
        p_value = min(1.0, 2.0 * (1.0 - student_t_cdf(abs(t_stat), df)))
        if include_ci:
            critical = student_t_ppf(1.0 - alpha / 2.0, df)
            ci_low = difference - critical * standard_error
            ci_high = difference + critical * standard_error
        else:
            ci_low = None
            ci_high = None
    return {
        "estimator": "stratum-weighted difference in baseline-adjusted changes",
        "outcome_definition": "evaluation_mean_daily_trips - baseline_mean_daily_trips",
        "treatment_n": int(np.sum(assignment == 1)),
        "control_n": int(np.sum(assignment == 0)),
        "strata_n": int(len(np.unique(strata))),
        "treatment_mean_change": float(mean_t),
        "control_mean_change": float(mean_c),
        "treatment_mean": float(mean_t),
        "control_mean": float(mean_c),
        "difference_treatment_minus_control": float(difference),
        "welch_t_statistic": float(t_stat),
        "welch_degrees_freedom": float(df),
        "welch_two_sided_p_value": float(p_value),
        "difference_ci_level": 1.0 - alpha,
        "difference_ci_low": float(ci_low) if ci_low is not None else None,
        "difference_ci_high": float(ci_high) if ci_high is not None else None,
        "standard_error": float(standard_error),
        "alpha": float(alpha),
    }


def _stratified_difference(outcomes: np.ndarray, assignment: np.ndarray, strata: np.ndarray) -> float:
    outcomes = np.asarray(outcomes, dtype=float)
    assignment = np.asarray(assignment, dtype=np.int8)
    strata = np.asarray(strata)
    if not (len(outcomes) == len(assignment) == len(strata)):
        raise ValueError("Outcomes, assignments and strata must have equal lengths.")
    if not np.isfinite(outcomes).all():
        raise ValueError("Outcomes must be finite.")
    result = 0.0
    n_total = len(outcomes)
    for value in np.unique(strata):
        indices = np.flatnonzero(strata == value)
        local = assignment[indices]
        treatment = outcomes[indices[local == 1]]
        control = outcomes[indices[local == 0]]
        if len(treatment) == 0 or len(control) == 0:
            raise ValueError(f"Both groups are required in stratum {value!r}.")
        result += (len(indices) / n_total) * (float(np.mean(treatment)) - float(np.mean(control)))
    return float(result)


def stratified_permutation_test(
    outcomes: np.ndarray,
    assignment: np.ndarray,
    strata: np.ndarray,
    permutations: int,
    seed: int,
) -> dict[str, Any]:
    outcomes = np.asarray(outcomes, dtype=float)
    assignment = np.asarray(assignment, dtype=np.int8)
    strata = np.asarray(strata)
    if int(permutations) < 1:
        raise ValueError("At least one permutation is required.")
    observed = _stratified_difference(outcomes, assignment, strata)
    rng = np.random.default_rng(seed)
    simulated = np.empty(int(permutations), dtype=float)
    stratum_indices = [np.flatnonzero(strata == value) for value in np.unique(strata)]
    treatment_counts = [int(assignment[index].sum()) for index in stratum_indices]
    n_total = len(outcomes)
    for iteration in range(int(permutations)):
        permuted = np.zeros(len(assignment), dtype=np.int8)
        for indices, count in zip(stratum_indices, treatment_counts):
            if count:
                chosen = rng.choice(indices, size=count, replace=False)
                permuted[chosen] = 1
        simulated[iteration] = _stratified_difference(outcomes, permuted, strata)
    extreme_two_sided = int(np.count_nonzero(np.abs(simulated) >= abs(observed)))
    extreme_reduction = int(np.count_nonzero(simulated <= observed))
    return {
        "observed_difference_treatment_minus_control": observed,
        "permutations": int(permutations),
        "seed": int(seed),
        "two_sided_p_value": float((extreme_two_sided + 1) / (permutations + 1)),
        "one_sided_reduction_p_value": float((extreme_reduction + 1) / (permutations + 1)),
        "null_hypothesis": "No treatment effect under the stratified randomization scheme.",
        "test_type": "Stratified randomization permutation test on baseline-adjusted changes",
        "statistic": "Stratum-weighted treatment-control difference in evaluation-minus-baseline means",
    }
