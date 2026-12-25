import sys
from pathlib import Path
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nyc_ab_testing.inference import regularized_incomplete_beta, student_t_cdf, student_t_ppf, welch_test, stratified_welch_test
from nyc_ab_testing.simulation import estimate_power_curve


class StatisticalPrimitiveTests(unittest.TestCase):
    def test_beta_symmetry(self):
        left = regularized_incomplete_beta(0.3, 2.5, 4.0)
        right = 1.0 - regularized_incomplete_beta(0.7, 4.0, 2.5)
        self.assertAlmostEqual(left, right, places=10)

    def test_student_t_known_quantile_df_one(self):
        critical = student_t_ppf(0.975, 1.0)
        self.assertAlmostEqual(critical, 12.706204736, places=6)
        self.assertAlmostEqual(student_t_cdf(critical, 1.0), 0.975, places=9)

    def test_welch_detects_separated_groups(self):
        result = welch_test([2, 3, 4, 3, 2], [10, 11, 12, 10, 11])
        self.assertLess(result["difference_treatment_minus_control"], 0)
        self.assertLess(result["welch_two_sided_p_value"], 0.01)
        self.assertLess(result["difference_ci_high"], 0)


    def test_stratified_welch_uses_common_stratum_weights(self):
        outcomes = [1, 3, 2, 4, 10, 12, 11, 13]
        assignment = [0, 1, 0, 1, 0, 1, 0, 1]
        strata = [0, 0, 0, 0, 1, 1, 1, 1]
        result = stratified_welch_test(outcomes, assignment, strata)
        self.assertAlmostEqual(result["difference_treatment_minus_control"], 2.0)
        self.assertEqual(result["strata_n"], 2)
        self.assertLess(result["difference_ci_low"], result["difference_ci_high"])


    def test_null_power_calibration_is_near_nominal_alpha(self):
        rng = np.random.default_rng(20261223)
        n_per_stratum = 30
        strata = np.repeat(np.arange(4), n_per_stratum)
        baseline = np.repeat([100.0, 200.0, 300.0, 400.0], n_per_stratum) + rng.normal(0, 3, 4 * n_per_stratum)
        evaluation = baseline + np.repeat([3.0, 5.0, 8.0, 12.0], n_per_stratum) + rng.normal(0, 10, 4 * n_per_stratum)
        assignment = np.zeros(4 * n_per_stratum, dtype=np.int8)
        for stratum in np.unique(strata):
            indices = np.flatnonzero(strata == stratum)
            assignment[rng.permutation(indices)[: n_per_stratum // 2]] = 1
        power = estimate_power_curve(
            baseline, evaluation, strata, assignment, [0.0], 2000, 0.05, 123
        )
        null = power.iloc[0]
        self.assertTrue(bool(null["null_calibration_includes_nominal_alpha"]))
        self.assertGreaterEqual(float(null["monte_carlo_95pct_ci_low"]), 0.0)
        self.assertLessEqual(float(null["monte_carlo_95pct_ci_high"]), 1.0)




class NullCalibrationClassificationTests(unittest.TestCase):
    def test_interval_below_alpha_is_conservative_control(self):
        from nyc_ab_testing.inference import classify_null_calibration
        self.assertEqual(
            classify_null_calibration(0.0238, 0.0390, 0.05),
            "CONSERVATIVE_TYPE_I_ERROR_CONTROL",
        )

    def test_interval_containing_alpha_is_nominal_compatible(self):
        from nyc_ab_testing.inference import classify_null_calibration
        self.assertEqual(
            classify_null_calibration(0.04, 0.06, 0.05),
            "NOMINAL_ALPHA_COMPATIBLE",
        )

    def test_interval_above_alpha_is_anti_conservative(self):
        from nyc_ab_testing.inference import classify_null_calibration
        self.assertEqual(
            classify_null_calibration(0.06, 0.08, 0.05),
            "ANTI_CONSERVATIVE_TYPE_I_ERROR",
        )

    def test_invalid_interval_is_rejected(self):
        from nyc_ab_testing.inference import classify_null_calibration
        with self.assertRaises(ValueError):
            classify_null_calibration(0.08, 0.06, 0.05)


if __name__ == "__main__":
    unittest.main()
