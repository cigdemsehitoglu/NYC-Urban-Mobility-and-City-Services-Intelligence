"""End-to-end tests for Spark incremental processing."""

from __future__ import annotations

import os
import tempfile
import unittest

from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from pyspark.sql import SparkSession

from scripts.spark.config import SparkPipelineConfig
from scripts.spark.incremental_pipeline import (
    PIPELINE_NAME,
    PIPELINE_VERSION,
    run_spark_incremental_pipeline,
)
from scripts.spark.storage import (
    StoragePaths,
    load_manifest,
)


class TestSparkIncrementalIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        hadoop_home = os.environ.get("HADOOP_HOME")

        if not hadoop_home:
            raise RuntimeError("HADOOP_HOME is not configured.")

        if not (Path(hadoop_home) / "bin" / "winutils.exe").is_file():
            raise RuntimeError("winutils.exe is missing.")

        cls.spark = (
            SparkSession.builder
            .master("local[2]")
            .appName("NYC-TLC-Incremental-Integration-Test")
            .config("spark.ui.enabled", "false")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "2")
            .config("spark.sql.adaptive.enabled", "true")
            .config("spark.hadoop.hadoop.home.dir", hadoop_home)
            .getOrCreate()
        )

        cls.spark.sparkContext.setLogLevel("ERROR")

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix="nyc_spark_incremental_"
        )

        self.root = Path(self.temp.name).resolve()

        self.raw_dir = (
            self.root / "data" / "bronze" / "tlc"
            / "yellow_tripdata_2024_raw"
        )

        self.output_dir = (
            self.root / "data" / "silver" / "tlc"
            / "yellow_trips_2024_spark_test"
        )

        self.report_dir = self.root / "reports" / "spark"
        self.temp_dir = self.root / "temp" / "spark"

        self.raw_dir.mkdir(parents=True)

        self.config = SparkPipelineConfig(
            project_root=self.root,
            raw_data_dir=self.raw_dir,
            output_dir=self.output_dir,
            report_dir=self.report_dir,
            temp_dir=self.temp_dir,
            master="local[2]",
            app_name="NYC-TLC-Incremental-Integration-Test",
            shuffle_partitions=2,
            adaptive_enabled=True,
            session_timezone="UTC",
        )

        self.paths = StoragePaths.from_config(self.config)
        self.paths.ensure_directories()

        self.arrow_schema = pa.schema([
            pa.field("VendorID", pa.int32()),
            pa.field("tpep_pickup_datetime", pa.timestamp("us")),
            pa.field("tpep_dropoff_datetime", pa.timestamp("us")),
            pa.field("passenger_count", pa.int64()),
            pa.field("trip_distance", pa.float64()),
            pa.field("RatecodeID", pa.int64()),
            pa.field("store_and_fwd_flag", pa.large_string()),
            pa.field("PULocationID", pa.int32()),
            pa.field("DOLocationID", pa.int32()),
            pa.field("payment_type", pa.int64()),
            pa.field("fare_amount", pa.float64()),
            pa.field("extra", pa.float64()),
            pa.field("mta_tax", pa.float64()),
            pa.field("tip_amount", pa.float64()),
            pa.field("tolls_amount", pa.float64()),
            pa.field("improvement_surcharge", pa.float64()),
            pa.field("total_amount", pa.float64()),
            pa.field("congestion_surcharge", pa.float64()),
            pa.field("Airport_fee", pa.float64()),
        ])

        self.months = tuple(
            f"2024-{month:02d}"
            for month in range(1, 13)
        )

        for month in range(1, 13):
            self._write_month(month)

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def _make_row(
        pickup,
        dropoff,
        distance,
        pickup_location,
        dropoff_location,
        fare,
    ):
        return {
            "VendorID": 2,
            "tpep_pickup_datetime": pickup,
            "tpep_dropoff_datetime": dropoff,
            "passenger_count": 1,
            "trip_distance": float(distance),
            "RatecodeID": 1,
            "store_and_fwd_flag": "N",
            "PULocationID": pickup_location,
            "DOLocationID": dropoff_location,
            "payment_type": 1,
            "fare_amount": float(fare),
            "extra": 0.5,
            "mta_tax": 0.5,
            "tip_amount": 2.0,
            "tolls_amount": 0.0,
            "improvement_surcharge": 0.3,
            "total_amount": float(fare) + 3.3,
            "congestion_surcharge": 2.5,
            "Airport_fee": 0.0,
        }

    def _write_month(self, month, review_distance=120.0):
        source_date = lambda hour, minute: datetime(
            2024, month, 5, hour, minute, 0
        )

        rows = [
            # Valid, ordinary trip.
            self._make_row(
                source_date(8, 0),
                source_date(8, 15),
                2.0,
                186,
                79,
                12.0,
            ),

            # Rejected: invalid time order.
            self._make_row(
                source_date(10, 30),
                source_date(10, 20),
                1.5,
                186,
                79,
                8.0,
            ),

            # Accepted, but requires quality review.
            self._make_row(
                source_date(13, 0),
                source_date(13, 30),
                review_distance,
                132,
                265,
                180.0,
            ),
        ]

        table = pa.Table.from_pylist(
            rows,
            schema=self.arrow_schema,
        )

        path = (
            self.raw_dir
            / f"yellow_tripdata_2024-{month:02d}.parquet"
        )

        pq.write_table(
            table,
            path,
            compression="snappy",
        )

        return path

    def _assert_staging_is_empty(self):
        remaining = list(self.paths.staging_dir.iterdir())

        self.assertEqual(
            remaining,
            [],
            f"Run-level staging directories remain: {remaining}",
        )

    def test_initial_run_idempotency_and_single_month_reprocessing(self):
        # ----------------------------------------------------
        # RUN 1: PROCESS ALL 12 MONTHS
        # ----------------------------------------------------

        first = run_spark_incremental_pipeline(
            self.config,
            spark=self.spark,
            expected_year=2024,
            require_all_months=True,
        )

        self.assertEqual(
            first.status,
            "SUCCESS",
            msg=(
                f"First run failed. "
                f"failed_months={first.failed_months!r}; "
                f"processed={first.processed_months!r}; "
                f"skipped={first.skipped_months!r}; "
                f"report={first.report_path!r}"
            ),
        )
        self.assertEqual(first.source_month_count, 12)
        self.assertEqual(first.source_records, 36)

        self.assertEqual(first.processed_months, self.months)
        self.assertEqual(first.skipped_months, ())
        self.assertEqual(first.recovered_months, ())
        self.assertEqual(first.failed_months, ())

        self.assertEqual(first.published_input_records, 36)
        self.assertEqual(first.accepted_records, 24)
        self.assertEqual(first.rejected_records, 12)

        self.assertEqual(
            first.published_input_records,
            first.accepted_records + first.rejected_records,
        )

        manifest = load_manifest(
            self.paths.manifest_path,
            pipeline_name=PIPELINE_NAME,
        )

        self.assertEqual(len(manifest["files"]), 12)

        march_first = manifest["files"]["2024-03"]

        self.assertEqual(march_first["status"], "SUCCESS")
        self.assertEqual(march_first["pipeline_version"], PIPELINE_VERSION)
        self.assertEqual(march_first["source_row_count"], 3)
        self.assertEqual(march_first["accepted_count"], 2)
        self.assertEqual(march_first["rejected_count"], 1)

        old_march_output = (
            self.root / march_first["output_directory"]
        )

        self.assertTrue(old_march_output.is_dir())

        # Check actual accepted quality classifications.
        accepted = self.spark.read.parquet(
            str(self.root / march_first["accepted_path"])
        )

        quality_counts = {
            row["quality_status"]: row["count"]
            for row in accepted.groupBy("quality_status").count().collect()
        }

        self.assertEqual(
            quality_counts,
            {"CLEAN": 1, "REVIEW": 1},
        )

        # Check actual rejection reason.
        rejected = self.spark.read.parquet(
            str(self.root / march_first["rejected_path"])
        )

        rejection_counts = {
            row["reject_reason"]: row["count"]
            for row in rejected.groupBy("reject_reason").count().collect()
        }

        self.assertEqual(
            rejection_counts,
            {"INVALID_TIME_ORDER": 1},
        )

        first_report = self.root / first.report_path
        self.assertTrue(first_report.is_file())

        self._assert_staging_is_empty()

        # ----------------------------------------------------
        # RUN 2: NO SOURCE CHANGES, SKIP ALL MONTHS
        # ----------------------------------------------------

        second = run_spark_incremental_pipeline(
            self.config,
            spark=self.spark,
            expected_year=2024,
            require_all_months=True,
        )

        self.assertEqual(second.status, "SUCCESS")
        self.assertEqual(second.processed_months, ())
        self.assertEqual(second.skipped_months, self.months)
        self.assertEqual(second.recovered_months, ())
        self.assertEqual(second.failed_months, ())

        self.assertEqual(second.published_input_records, 36)
        self.assertEqual(second.accepted_records, 24)
        self.assertEqual(second.rejected_records, 12)

        self._assert_staging_is_empty()

        # ----------------------------------------------------
        # RUN 3: CHANGE MARCH ONLY
        # ----------------------------------------------------

        self._write_month(
            3,
            review_distance=125.0,
        )

        third = run_spark_incremental_pipeline(
            self.config,
            spark=self.spark,
            expected_year=2024,
            require_all_months=True,
        )

        expected_skipped = tuple(
            month
            for month in self.months
            if month != "2024-03"
        )

        self.assertEqual(third.status, "SUCCESS")
        self.assertEqual(
            third.processed_months,
            ("2024-03",),
        )
        self.assertEqual(
            third.skipped_months,
            expected_skipped,
        )
        self.assertEqual(third.recovered_months, ())
        self.assertEqual(third.failed_months, ())

        self.assertEqual(third.source_records, 36)
        self.assertEqual(third.published_input_records, 36)
        self.assertEqual(third.accepted_records, 24)
        self.assertEqual(third.rejected_records, 12)

        updated_manifest = load_manifest(
            self.paths.manifest_path,
            pipeline_name=PIPELINE_NAME,
        )

        march_updated = updated_manifest["files"]["2024-03"]

        self.assertNotEqual(
            march_first["source_sha256"],
            march_updated["source_sha256"],
        )

        new_march_output = (
            self.root / march_updated["output_directory"]
        )

        self.assertTrue(new_march_output.is_dir())

        # Immutable publication: old version must remain intact.
        self.assertTrue(old_march_output.is_dir())

        self.assertNotEqual(
            old_march_output,
            new_march_output,
        )

        self.assertTrue(
            (self.root / third.report_path).is_file()
        )

        self._assert_staging_is_empty()

        print("\nINTEGRATION SCENARIO RESULTS")
        print("Run 1: 12 months processed")
        print("Run 2: 12 months skipped")
        print("Run 3: 1 changed month processed, 11 skipped")
        print("Total source rows per run: 36")
        print("Accepted rows per run: 24")
        print("Rejected rows per run: 12")
        print("Immutable previous publication: preserved")
        print("Run-level staging cleanup: verified")
        print("INCREMENTAL END-TO-END: PASS")


if __name__ == "__main__":
    unittest.main()
