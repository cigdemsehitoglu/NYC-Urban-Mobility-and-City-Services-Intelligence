import json
from pathlib import Path
import unittest


class ExperimentConfigTests(unittest.TestCase):
    def test_pre_registered_periods_and_claim_boundary(self):
        config_path = Path(__file__).resolve().parents[1] / "config" / "experiment_config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        self.assertEqual(config["status"], "SIMULATION_ONLY_NOT_A_LIVE_EXPERIMENT")
        self.assertEqual(config["baseline_period"]["start"], "2024-01-01")
        self.assertEqual(config["baseline_period"]["end"], "2024-06-30")
        self.assertEqual(config["evaluation_period"]["start"], "2024-07-01")
        self.assertEqual(config["evaluation_period"]["end"], "2024-12-31")
        self.assertEqual(config["randomization"]["strata_count"], 4)
        self.assertEqual(config["simulation"]["illustrative_treatment_effect_pct"], 5.0)
        self.assertTrue(config["data_assumptions"]["interpret_absent_zone_day_as_zero_trips"])
        self.assertEqual(config["data_columns"]["date"], "calendar_date")
        self.assertEqual(config["data_columns"]["zone"], "pickup_location_id")
        self.assertEqual(config["data_columns"]["trip_count"], "trip_count")
        self.assertEqual(config["primary_metric"]["analysis"], "stratified_randomization_permutation_test_on_baseline_adjusted_change_scores")
        self.assertGreaterEqual(config["simulation"]["power_simulations_per_effect"], 2000)


if __name__ == "__main__":
    unittest.main()
