from __future__ import annotations

import numpy as np
import pandas as pd


def assign_stratified(units: pd.DataFrame, strata_count: int, seed: int) -> pd.DataFrame:
    if len(units) < 20:
        raise ValueError("At least 20 randomization units are required.")
    if strata_count < 2:
        raise ValueError("At least two randomization strata are required.")

    result = units.copy().reset_index(drop=True)
    ranks = result["baseline_mean_daily_trips"].rank(method="first")
    q = min(int(strata_count), len(result))
    result["stratum"] = pd.qcut(ranks, q=q, labels=False, duplicates="drop").astype(int)

    rng = np.random.default_rng(int(seed))
    assignment = np.zeros(len(result), dtype=np.int8)
    for _, group in result.groupby("stratum", sort=True):
        indices = group.index.to_numpy()
        shuffled = rng.permutation(indices)
        n_treatment = len(shuffled) // 2
        assignment[shuffled[:n_treatment]] = 1

    result["assignment"] = np.where(assignment == 1, "TREATMENT", "CONTROL")
    result["treatment_flag"] = assignment
    result["random_seed"] = int(seed)
    result["randomization_unit"] = "pickup_zone"
    return result


def balance_diagnostics(assignments: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    control = assignments.loc[assignments["treatment_flag"] == 0, "baseline_mean_daily_trips"].to_numpy(dtype=float)
    treatment = assignments.loc[assignments["treatment_flag"] == 1, "baseline_mean_daily_trips"].to_numpy(dtype=float)
    if len(control) < 2 or len(treatment) < 2:
        raise ValueError("Both groups need at least two zones.")
    var_c = float(np.var(control, ddof=1))
    var_t = float(np.var(treatment, ddof=1))
    pooled = np.sqrt(((len(control) - 1) * var_c + (len(treatment) - 1) * var_t) / (len(control) + len(treatment) - 2))
    smd = float((np.mean(treatment) - np.mean(control)) / pooled) if pooled > 0 else 0.0

    rows = []
    for label, frame in assignments.groupby("stratum", sort=True):
        c = frame.loc[frame["treatment_flag"] == 0, "baseline_mean_daily_trips"]
        t = frame.loc[frame["treatment_flag"] == 1, "baseline_mean_daily_trips"]
        rows.append({
            "stratum": int(label),
            "control_zones": int(len(c)),
            "treatment_zones": int(len(t)),
            "control_baseline_mean": float(c.mean()) if len(c) else None,
            "treatment_baseline_mean": float(t.mean()) if len(t) else None,
        })
    diagnostics = {
        "control_zones": int(len(control)),
        "treatment_zones": int(len(treatment)),
        "baseline_control_mean": float(np.mean(control)),
        "baseline_treatment_mean": float(np.mean(treatment)),
        "baseline_standardized_mean_difference": smd,
        "absolute_smd_below_0_1": bool(abs(smd) < 0.1),
    }
    return pd.DataFrame(rows), diagnostics


def randomize_within_strata(strata: np.ndarray, original_assignment: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    new_assignment = np.zeros(len(strata), dtype=np.int8)
    for stratum in np.unique(strata):
        indices = np.flatnonzero(strata == stratum)
        n_treatment = int(np.sum(original_assignment[indices]))
        shuffled = rng.permutation(indices)
        new_assignment[shuffled[:n_treatment]] = 1
    return new_assignment
