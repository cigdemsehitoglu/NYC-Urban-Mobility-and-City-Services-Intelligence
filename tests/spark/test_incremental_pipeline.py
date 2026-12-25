"""Unit tests for the Spark incremental pipeline helpers."""

from __future__ import annotations

import tempfile
import unittest

from datetime import datetime
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampNTZType,
)

from scripts.spark.config import SparkPipelineConfig
from scripts.spark.ingestion import SourceFileMetadata
from scripts.spark.incremental_pipeline import (
    PIPELINE_VERSION,
    align_optional_columns,
    count_parquet_rows,
    manifest_entry_is_reusable,
)
from scripts.spark.schema_contract import EXPECTED_SCHEMA
from scripts.spark.storage import (
    StoragePaths,
    build_version_directory,
)


class TestSparkIncrementalPipeline(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder
            .master("local[1]")
            .appName("NYC-Spark-Incremental-Unit-Tests")
            .config("spark.ui.enabled", "false")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "2")
            .getOrCreate()
        )

        cls.spark.sparkContext.setLogLevel("ERROR")

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_directory.name).resolve()

        self.raw_dir = (
            self.root / "data" / "bronze" / "tlc"
        )
        self.output_dir = (
            self.root / "data" / "silver" / "tlc" / "spark_output"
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
            master="local[1]",
            shuffle_partitions=2,
        )

        self.paths = StoragePaths.from_config(self.config)
        self.paths.ensure_directories()

        self.required_schema = StructType([
            StructField(
                "tpep_pickup_datetime",
                TimestampNTZType(),
                True,
            ),
            StructField(
                "tpep_dropoff_datetime",
                TimestampNTZType(),
                True,
            ),
            StructField("trip_distance", DoubleType(), True),
            StructField("PULocationID", IntegerType(), True),
            StructField("DOLocationID", IntegerType(), True),
            StructField("fare_amount", DoubleType(), True),
            StructField("passenger_count", LongType(), True),
            StructField("RatecodeID", LongType(), True),
        ])

        self.required_rows = [
            (
                datetime(2024, 1, 1, 8, 0, 0),
                datetime(2024, 1, 1, 8, 15, 0),
                1.2,
                186,
                79,
                12.0,
                1,
                1,
            )
        ]

        self.required_df = self.spark.createDataFrame(
            self.required_rows,
            self.required_schema,
        )

    def tearDown(self):
        self.temp_directory.cleanup()

    def _source_metadata(self):
        return SourceFileMetadata(
            month_key="2024-01",
            file_name="yellow_tripdata_2024-01.parquet",
            relative_path=(
                "data/bronze/tlc/yellow_tripdata_2024-01.parquet"
            ),
            file_size_bytes=123,
            sha256="a" * 64,
            row_count=3,
            row_group_count=1,
            row_group_rows_min=3,
            row_group_rows_max=3,
            row_group_compressed_bytes=10,
            row_group_uncompressed_bytes=20,
            schema_column_count=19,
            schema_fingerprint="b" * 64,
            schema_contract_version="1.0.0",
            schema_valid=True,
            schema_validation={},
            row_groups=(),
        )

    def _create_valid_publication(self, source):
        final_directory = build_version_directory(
            self.paths,
            month_key=source.month_key,
            pipeline_version=PIPELINE_VERSION,
            schema_fingerprint=source.schema_fingerprint,
            source_sha256=source.sha256,
        )

        accepted_path = final_directory / "accepted"
        rejected_path = final_directory / "rejected"

        self.spark.createDataFrame(
            [(1,), (2,)],
            "value INT",
        ).write.parquet(str(accepted_path))

        self.spark.createDataFrame(
            [(3,)],
            "value INT",
        ).write.parquet(str(rejected_path))

        return final_directory

    def test_optional_columns_are_added_as_typed_nulls(self):
        result = align_optional_columns(self.required_df)

        self.assertEqual(
            result.columns,
            list(EXPECTED_SCHEMA.keys()),
        )

        row = result.first()

        self.assertIsNone(row["VendorID"])
        self.assertIsNone(row["store_and_fwd_flag"])
        self.assertIsNone(row["payment_type"])

        field_types = {
            field.name: field.dataType
            for field in result.schema.fields
        }

        self.assertIsInstance(field_types["VendorID"], IntegerType)
        self.assertIsInstance(field_types["payment_type"], LongType)
        self.assertIsInstance(field_types["store_and_fwd_flag"], StringType)

    def test_existing_optional_column_values_are_preserved(self):
        from pyspark.sql import functions as F

        source = self.required_df.withColumn(
            "VendorID",
            F.lit(2).cast("int"),
        )

        result = align_optional_columns(source)

        self.assertEqual(result.first()["VendorID"], 2)
        self.assertIsInstance(
            result.schema["VendorID"].dataType,
            IntegerType,
        )

    def test_missing_required_column_is_rejected(self):
        source = self.required_df.drop("RatecodeID")

        with self.assertRaisesRegex(
            ValueError,
            "Missing required columns",
        ):
            align_optional_columns(source)

    def test_unexpected_column_is_rejected(self):
        from pyspark.sql import functions as F

        source = self.required_df.withColumn(
            "unexpected_column",
            F.lit(1),
        )

        with self.assertRaisesRegex(
            ValueError,
            "Unexpected source columns",
        ):
            align_optional_columns(source)

    def test_parquet_row_count_uses_written_file_metadata(self):
        directory = self.root / "parquet_count"

        source = self.spark.createDataFrame(
            [(1,), (2,), (3,)],
            "value INT",
        ).repartition(2)

        source.write.parquet(str(directory))

        self.assertEqual(
            count_parquet_rows(directory),
            3,
        )

    def test_empty_parquet_dataset_has_zero_rows(self):
        directory = self.root / "empty_parquet"

        empty_schema = StructType([
            StructField("value", IntegerType(), True)
        ])

        self.spark.createDataFrame(
            [],
            empty_schema,
        ).write.parquet(str(directory))

        self.assertEqual(
            count_parquet_rows(directory),
            0,
        )

    def test_missing_parquet_directory_is_rejected(self):
        with self.assertRaises(FileNotFoundError):
            count_parquet_rows(
                self.root / "does_not_exist"
            )

    def test_manifest_entry_is_reusable_when_all_checks_match(self):
        source = self._source_metadata()
        final_directory = self._create_valid_publication(source)

        entry = {
            "status": "SUCCESS",
            "pipeline_version": PIPELINE_VERSION,
            "schema_contract_version": source.schema_contract_version,
            "source_file": source.relative_path,
            "source_sha256": source.sha256,
            "schema_fingerprint": source.schema_fingerprint,
            "input_count": 3,
            "accepted_count": 2,
            "rejected_count": 1,
            "output_directory": self.paths.relative_path(final_directory),
            "accepted_path": self.paths.relative_path(
                final_directory / "accepted"
            ),
            "rejected_path": self.paths.relative_path(
                final_directory / "rejected"
            ),
        }

        self.assertTrue(
            manifest_entry_is_reusable(
                entry,
                source,
                self.paths,
            )
        )

    def test_manifest_entry_with_wrong_count_is_not_reusable(self):
        source = self._source_metadata()
        final_directory = self._create_valid_publication(source)

        entry = {
            "status": "SUCCESS",
            "pipeline_version": PIPELINE_VERSION,
            "schema_contract_version": source.schema_contract_version,
            "source_file": source.relative_path,
            "source_sha256": source.sha256,
            "schema_fingerprint": source.schema_fingerprint,
            "input_count": 3,
            "accepted_count": 3,
            "rejected_count": 0,
            "output_directory": self.paths.relative_path(final_directory),
            "accepted_path": self.paths.relative_path(
                final_directory / "accepted"
            ),
            "rejected_path": self.paths.relative_path(
                final_directory / "rejected"
            ),
        }

        self.assertFalse(
            manifest_entry_is_reusable(
                entry,
                source,
                self.paths,
            )
        )

    def test_manifest_entry_with_changed_source_is_not_reusable(self):
        source = self._source_metadata()
        final_directory = self._create_valid_publication(source)

        entry = {
            "status": "SUCCESS",
            "pipeline_version": PIPELINE_VERSION,
            "schema_contract_version": source.schema_contract_version,
            "source_file": source.relative_path,
            "source_sha256": "c" * 64,
            "schema_fingerprint": source.schema_fingerprint,
            "input_count": 3,
            "accepted_count": 2,
            "rejected_count": 1,
            "output_directory": self.paths.relative_path(final_directory),
            "accepted_path": self.paths.relative_path(
                final_directory / "accepted"
            ),
            "rejected_path": self.paths.relative_path(
                final_directory / "rejected"
            ),
        }

        self.assertFalse(
            manifest_entry_is_reusable(
                entry,
                source,
                self.paths,
            )
        )

    def test_manifest_entry_with_wrong_output_path_is_not_reusable(self):
        source = self._source_metadata()
        final_directory = self._create_valid_publication(source)

        entry = {
            "status": "SUCCESS",
            "pipeline_version": PIPELINE_VERSION,
            "schema_contract_version": source.schema_contract_version,
            "source_file": source.relative_path,
            "source_sha256": source.sha256,
            "schema_fingerprint": source.schema_fingerprint,
            "input_count": 3,
            "accepted_count": 2,
            "rejected_count": 1,
            "output_directory": "outside/unexpected/path",
            "accepted_path": self.paths.relative_path(
                final_directory / "accepted"
            ),
            "rejected_path": self.paths.relative_path(
                final_directory / "rejected"
            ),
        }

        self.assertFalse(
            manifest_entry_is_reusable(
                entry,
                source,
                self.paths,
            )
        )


if __name__ == "__main__":
    unittest.main()
