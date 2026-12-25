import sys
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nyc_ab_testing.design import assign_stratified, balance_diagnostics
from nyc_ab_testing.simulation import create_synthetic_outcomes
from nyc_ab_testing.inference import stratified_permutation_test, stratified_welch_test


class DesignAndSimulationTests(unittest.TestCase):
    def setUp(self):
        self.units = pd.DataFrame({
            "zone_id": [str(i) for i in range(1, 101)],
            "baseline_mean_daily_trips": np.linspace(1, 1000, 100),
            "evaluation_mean_daily_trips": np.linspace(2, 1200, 100),
            "baseline_total_trips": np.linspace(180, 182000, 100),
            "evaluation_total_trips": np.linspace(368, 220800, 100),
        })

    def test_stratified_assignment_is_reproducible_and_balanced(self):
        first = assign_stratified(self.units, strata_count=4, seed=42)
        second = assign_stratified(self.units, strata_count=4, seed=42)
        self.assertEqual(first["assignment"].tolist(), second["assignment"].tolist())
        self.assertLessEqual(abs((first["treatment_flag"] == 1).sum() - (first["treatment_flag"] == 0).sum()), 4)
        balance, diagnostics = balance_diagnostics(first)
        self.assertEqual(len(balance), 4)
        self.assertEqual(diagnostics["control_zones"] + diagnostics["treatment_zones"], 100)

    def test_synthetic_effect_changes_treatment_only(self):
        values = np.array([100.0, 200.0, 300.0, 400.0])
        assignment = np.array([0, 1, 0, 1])
        changed = create_synthetic_outcomes(values, assignment, 5.0)
        np.testing.assert_allclose(changed, [100.0, 190.0, 300.0, 380.0])

    def test_permutation_is_reproducible(self):
        y = np.array([10, 11, 12, 13, 8, 9, 10, 11], dtype=float)
        assignment = np.array([0, 1, 0, 1, 0, 1, 0, 1], dtype=np.int8)
        strata = np.array([0, 0, 0, 0, 1, 1, 1, 1])
        a = stratified_permutation_test(y, assignment, strata, permutations=250, seed=7)
        b = stratified_permutation_test(y, assignment, strata, permutations=250, seed=7)
        self.assertEqual(a["two_sided_p_value"], b["two_sided_p_value"])


    def test_baseline_adjusted_change_detects_synthetic_reduction(self):
        rng = np.random.default_rng(2026)
        n_per_stratum = 40
        strata = np.repeat(np.arange(4), n_per_stratum)
        baseline = np.repeat([100.0, 200.0, 300.0, 400.0], n_per_stratum) + rng.normal(0, 3, 4 * n_per_stratum)
        evaluation = baseline + np.repeat([4.0, 7.0, 10.0, 12.0], n_per_stratum) + rng.normal(0, 1.0, 4 * n_per_stratum)
        assignment = np.zeros(4 * n_per_stratum, dtype=np.int8)
        for stratum in np.unique(strata):
            indices = np.flatnonzero(strata == stratum)
            assignment[rng.permutation(indices)[: n_per_stratum // 2]] = 1
        synthetic_evaluation = create_synthetic_outcomes(evaluation, assignment, 5.0)
        change = synthetic_evaluation - baseline
        result = stratified_welch_test(change, assignment, strata)
        self.assertLess(result["difference_treatment_minus_control"], 0.0)
        self.assertEqual(result["estimator"], "stratum-weighted difference in baseline-adjusted changes")
        self.assertEqual(result["strata_n"], 4)

    def test_stratified_change_score_permutation_is_directional_and_reproducible(self):
        rng = np.random.default_rng(77)
        strata = np.repeat(np.arange(4), 30)
        baseline = np.repeat([100.0, 200.0, 300.0, 400.0], 30)
        evaluation = baseline + rng.normal(4.0, 1.0, 120)
        assignment = np.zeros(120, dtype=np.int8)
        for stratum in np.unique(strata):
            indices = np.flatnonzero(strata == stratum)
            assignment[rng.permutation(indices)[:15]] = 1
        synthetic = create_synthetic_outcomes(evaluation, assignment, 5.0)
        changes = synthetic - baseline
        first = stratified_permutation_test(changes, assignment, strata, 1000, 991)
        second = stratified_permutation_test(changes, assignment, strata, 1000, 991)
        self.assertLess(first["observed_difference_treatment_minus_control"], 0.0)
        self.assertEqual(first["two_sided_p_value"], second["two_sided_p_value"])


if __name__ == "__main__":
    unittest.main()
