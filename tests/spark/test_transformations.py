from __future__ import annotations

import unittest

from datetime import datetime, timedelta

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampNTZType,
)

from scripts.spark.transformations import transform_tlc_trips


BASE = datetime(2024, 1, 1, 10, 0, 0)


def build_schema(timestamp_type=None):
    if timestamp_type is None:
        timestamp_type = TimestampNTZType()

    return StructType(
        [
            StructField("trip_id", StringType(), False),
            StructField("tpep_pickup_datetime", timestamp_type, True),
            StructField("tpep_dropoff_datetime", timestamp_type, True),
            StructField("trip_distance", DoubleType(), True),
            StructField("PULocationID", IntegerType(), True),
            StructField("DOLocationID", IntegerType(), True),
            StructField("fare_amount", DoubleType(), True),
            StructField("passenger_count", LongType(), True),
            StructField("RatecodeID", LongType(), True),
        ]
    )


def make_row(
    trip_id,
    *,
    pickup=BASE,
    dropoff=BASE + timedelta(minutes=30),
    distance=10.0,
    pu=1,
    do=2,
    fare=25.0,
    passenger=1,
    ratecode=1,
):
    return (
        trip_id,
        pickup,
        dropoff,
        distance,
        pu,
        do,
        fare,
        passenger,
        ratecode,
    )


def collect_by_id(df):
    return {
        row["trip_id"]: row.asDict(recursive=True)
        for row in df.collect()
    }


class TestTlcTransformations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .master("local[1]")
            .appName("NYC-TLC-Transformation-Tests")
            .config("spark.ui.enabled", "false")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.sql.shuffle.partitions", "2")
            .config("spark.sql.session.timeZone", "UTC")
            .getOrCreate()
        )
        cls.spark.sparkContext.setLogLevel("ERROR")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "spark"):
            cls.spark.stop()

    def make_df(self, rows, timestamp_type=None):
        return self.spark.createDataFrame(
            rows,
            schema=build_schema(timestamp_type),
        )

    def test_rejection_priority_and_accepted_rejected_separation(self):
        rows = [
            make_row(
                "valid",
            ),
            make_row(
                "missing_pickup",
                pickup=None,
                dropoff=None,
                distance=None,
                pu=0,
                do=0,
            ),
            make_row(
                "missing_dropoff",
                dropoff=None,
                distance=None,
                pu=0,
                do=0,
            ),
            make_row(
                "invalid_time_order",
                dropoff=BASE,
                distance=-1.0,
                pu=0,
                do=0,
            ),
            make_row(
                "duration_over_24_hours",
                dropoff=BASE + timedelta(minutes=1441),
                distance=-1.0,
                pu=0,
                do=0,
            ),
            make_row(
                "missing_distance",
                distance=None,
                pu=0,
                do=0,
            ),
            make_row(
                "negative_distance",
                distance=-1.0,
                pu=0,
                do=0,
            ),
            make_row(
                "invalid_pickup_location",
                pu=0,
            ),
            make_row(
                "invalid_dropoff_location",
                do=0,
            ),
        ]

        source = self.make_df(rows)
        accepted, rejected = transform_tlc_trips(source)

        actual_rejections = {
            row["trip_id"]: row["reject_reason"]
            for row in rejected.collect()
        }

        expected_rejections = {
            "missing_pickup": "MISSING_PICKUP_DATETIME",
            "missing_dropoff": "MISSING_DROPOFF_DATETIME",
            "invalid_time_order": "INVALID_TIME_ORDER",
            "duration_over_24_hours": "DURATION_OVER_24_HOURS",
            "missing_distance": "MISSING_TRIP_DISTANCE",
            "negative_distance": "NEGATIVE_TRIP_DISTANCE",
            "invalid_pickup_location": "INVALID_PICKUP_LOCATION",
            "invalid_dropoff_location": "INVALID_DROPOFF_LOCATION",
        }

        self.assertEqual(expected_rejections, actual_rejections)

        accepted_ids = {
            row["trip_id"]
            for row in accepted.select("trip_id").collect()
        }

        self.assertEqual({"valid"}, accepted_ids)
        self.assertNotIn("quality_status", rejected.columns)
        self.assertIn("quality_status", accepted.columns)

    def test_exact_24_hour_boundary_and_time_dimensions(self):
        source = self.make_df(
            [
                make_row(
                    "exact_24_hours",
                    dropoff=BASE + timedelta(hours=24),
                    distance=48.0,
                    fare=96.0,
                )
            ]
        )

        accepted, rejected = transform_tlc_trips(source)

        self.assertEqual(0, rejected.count())
        self.assertEqual(1, accepted.count())

        row = accepted.first()

        self.assertAlmostEqual(
            1440.0,
            row["trip_duration_minutes"],
            places=6,
        )
        self.assertEqual(datetime(2024, 1, 1).date(), row["pickup_date"])
        self.assertEqual(2024, row["pickup_year"])
        self.assertEqual(1, row["pickup_month"])
        self.assertEqual(10, row["pickup_hour"])

        # DuckDB convention: Sunday=0, Monday=1, ..., Saturday=6.
        self.assertEqual(1, row["pickup_day_of_week"])

        self.assertAlmostEqual(2.0, row["trip_speed_mph"], places=6)
        self.assertAlmostEqual(2.0, row["fare_per_mile"], places=6)
        self.assertEqual("CLEAN", row["quality_status"])

    def test_quality_thresholds_and_flags(self):
        rows = [
            make_row("clean"),
            make_row("zero_distance", distance=0.0),
            make_row(
                "exact_100",
                dropoff=BASE + timedelta(hours=1),
                distance=100.0,
                fare=100.0,
            ),
            make_row(
                "over_100",
                dropoff=BASE + timedelta(hours=2),
                distance=101.0,
                fare=101.0,
            ),
            make_row(
                "exact_500",
                dropoff=BASE + timedelta(hours=10),
                distance=500.0,
                fare=1000.0,
            ),
            make_row(
                "over_500",
                dropoff=BASE + timedelta(hours=10),
                distance=501.0,
                fare=1002.0,
            ),
            make_row(
                "exact_1000",
                dropoff=BASE + timedelta(hours=20),
                distance=1000.0,
                fare=2000.0,
            ),
            make_row(
                "over_1000",
                dropoff=BASE + timedelta(hours=20),
                distance=1001.0,
                fare=2002.0,
            ),
            make_row(
                "over_1000_missing_ratecode",
                dropoff=BASE + timedelta(hours=20),
                distance=1001.0,
                fare=2002.0,
                ratecode=None,
            ),
            make_row(
                "negative_fare",
                fare=-1.0,
            ),
            make_row(
                "missing_passenger",
                passenger=None,
            ),
            make_row(
                "missing_ratecode",
                ratecode=None,
            ),
            make_row(
                "speed_over_100",
                dropoff=BASE + timedelta(minutes=30),
                distance=101.0,
                fare=202.0,
            ),
        ]

        accepted, rejected = transform_tlc_trips(
            self.make_df(rows)
        )

        self.assertEqual(0, rejected.count())

        results = collect_by_id(accepted)

        expected_statuses = {
            "clean": "CLEAN",
            "zero_distance": "REVIEW",
            "exact_100": "CLEAN",
            "over_100": "REVIEW",
            "exact_500": "REVIEW",
            "over_500": "REVIEW",
            "exact_1000": "REVIEW",
            "over_1000": "HIGH_PRIORITY_REVIEW",
            "over_1000_missing_ratecode": "HIGH_PRIORITY_REVIEW",
            "negative_fare": "REVIEW",
            "missing_passenger": "REVIEW",
            "missing_ratecode": "REVIEW",
            "speed_over_100": "REVIEW",
        }

        self.assertEqual(
            expected_statuses,
            {
                trip_id: row["quality_status"]
                for trip_id, row in results.items()
            },
        )

        self.assertTrue(results["zero_distance"]["quality_zero_distance"])
        self.assertIsNone(results["zero_distance"]["fare_per_mile"])
        self.assertAlmostEqual(
            0.0,
            results["zero_distance"]["trip_speed_mph"],
            places=6,
        )

        self.assertFalse(results["exact_100"]["quality_distance_over_100"])
        self.assertFalse(results["exact_100"]["quality_speed_over_100"])
        self.assertFalse(results["exact_100"]["quality_review_required"])

        self.assertTrue(results["over_100"]["quality_distance_over_100"])

        self.assertFalse(results["exact_500"]["quality_distance_over_500"])
        self.assertTrue(results["over_500"]["quality_distance_over_500"])

        self.assertFalse(results["exact_1000"]["quality_distance_over_1000"])
        self.assertTrue(results["over_1000"]["quality_distance_over_1000"])

        self.assertFalse(
            results["over_1000"]["quality_extreme_distance_missing_ratecode"]
        )
        self.assertTrue(
            results["over_1000_missing_ratecode"][
                "quality_extreme_distance_missing_ratecode"
            ]
        )

        self.assertTrue(
            results["negative_fare"]["quality_negative_fare"]
        )
        self.assertTrue(
            results["missing_passenger"]["quality_missing_passenger_count"]
        )
        self.assertTrue(
            results["missing_ratecode"]["quality_missing_ratecode"]
        )
        self.assertTrue(
            results["speed_over_100"]["quality_speed_over_100"]
        )

    def test_nullable_fare_preserves_sql_three_valued_logic(self):
        source = self.make_df(
            [
                make_row(
                    "null_fare",
                    fare=None,
                )
            ]
        )

        accepted, rejected = transform_tlc_trips(source)

        self.assertEqual(0, rejected.count())
        row = accepted.first()

        self.assertIsNone(row["quality_negative_fare"])
        self.assertIsNone(row["quality_review_required"])
        self.assertIsNone(row["fare_per_mile"])

        # SQL CASE WHEN NULL is not TRUE, so the DuckDB result is CLEAN.
        self.assertEqual("CLEAN", row["quality_status"])

    def test_timestamp_ntz_input_is_supported(self):
        source = self.make_df(
            [
                make_row("ntz_trip")
            ],
            timestamp_type=TimestampNTZType(),
        )

        accepted, rejected = transform_tlc_trips(source)

        self.assertEqual(0, rejected.count())
        row = accepted.first()

        self.assertAlmostEqual(
            30.0,
            row["trip_duration_minutes"],
            places=6,
        )
        self.assertAlmostEqual(
            20.0,
            row["trip_speed_mph"],
            places=6,
        )

    def test_source_metadata_is_added_to_both_outputs(self):
        source = self.make_df(
            [
                make_row("accepted"),
                make_row("rejected", distance=-1.0),
            ]
        )

        accepted, rejected = transform_tlc_trips(
            source,
            source_file="yellow_tripdata_2024-01.parquet",
            source_month="2024-01",
        )

        accepted_row = accepted.first()
        rejected_row = rejected.first()

        for row in (accepted_row, rejected_row):
            self.assertEqual(
                "yellow_tripdata_2024-01.parquet",
                row["source_file"],
            )
            self.assertEqual("2024-01", row["source_month"])

    def test_missing_required_columns_are_rejected(self):
        source = self.make_df(
            [
                make_row("valid")
            ]
        ).drop("RatecodeID")

        with self.assertRaisesRegex(
            ValueError,
            "RatecodeID",
        ):
            transform_tlc_trips(source)

    def test_reserved_output_column_collision_is_rejected(self):
        source = self.make_df(
            [
                make_row("valid")
            ]
        ).withColumn(
            "quality_status",
            F.lit("EXISTING"),
        )

        with self.assertRaisesRegex(
            ValueError,
            "quality_status",
        ):
            transform_tlc_trips(source)


if __name__ == "__main__":
    unittest.main()