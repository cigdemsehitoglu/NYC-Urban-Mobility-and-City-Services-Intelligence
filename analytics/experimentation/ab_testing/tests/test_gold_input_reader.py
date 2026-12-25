import json
import sys
import tempfile
from pathlib import Path
import unittest

try:
    import duckdb
except ImportError:
    duckdb = None
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nyc_ab_testing.data import load_zone_daily


@unittest.skipIf(duckdb is None, "DuckDB is not installed in the packaging container; project .venv has DuckDB.")
class GoldInputReaderTests(unittest.TestCase):
    def test_loads_synthetic_complete_calendar_fixture(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "fact_tlc_zone_daily_2024.parquet"
            dates = pd.date_range("2024-01-01", "2024-12-31", freq="D")
            rows = []
            for zone in range(1, 25):
                for day_index, date in enumerate(dates):
                    rows.append({"pickup_date": date.date(), "pickup_location_id": zone, "trip_count": float((zone * 3 + day_index) % 50 + 1)})
            frame = pd.DataFrame(rows)
            connection = duckdb.connect()
            connection.register("fixture", frame)
            connection.execute(f"COPY fixture TO '{path.as_posix()}' (FORMAT PARQUET)")
            connection.close()

            config = {
                "source_table": "fact_tlc_zone_daily_2024",
                "year": 2024,
                "baseline_period": {"start": "2024-01-01", "end": "2024-06-30"},
                "evaluation_period": {"start": "2024-07-01", "end": "2024-12-31"},
                "data_columns": {"date": None, "zone": None, "trip_count": None},
                "column_candidates": {
                    "date": ["pickup_date"],
                    "zone": ["pickup_location_id"],
                    "trip_count": ["trip_count"],
                },
                "data_assumptions": {
                    "allow_duplicate_zone_date_grain": False,
                    "require_all_dates_in_year_at_least_once": True,
                    "interpret_absent_zone_day_as_zero_trips": True,
                },
                "provenance": {"hash_input_files_sha256": True, "max_input_file_hashes": 10},
            }
            _, units, quality, hashes = load_zone_daily([path], config)
            self.assertEqual(len(units), 24)
            self.assertEqual(quality["calendar_days_observed"], 366)
            self.assertEqual(quality["absent_zone_day_combinations_zero_filled"], 0)
            self.assertEqual(len(hashes), 1)
            self.assertEqual(quality["baseline_days"], 182)
            self.assertEqual(quality["evaluation_days"], 184)


if __name__ == "__main__":
    unittest.main()
