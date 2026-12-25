"""Unit tests for Spark Parquet ingestion metadata and source inventory."""

from __future__ import annotations

import hashlib
import tempfile
import unittest

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from scripts.spark.config import SparkPipelineConfig
from scripts.spark.ingestion import (
    build_source_inventory,
    discover_monthly_files,
    expected_month_keys,
    inspect_parquet_file,
    sha256_file,
)
from scripts.spark.schema_contract import EXPECTED_SCHEMA


ARROW_TYPES = {
    "int32": pa.int32(),
    "int64": pa.int64(),
    "double": pa.float64(),
    "large_string": pa.large_string(),
    "timestamp[us]": pa.timestamp("us"),
}


def create_source_file(
    path: Path,
    *,
    drop_column: str | None = None,
) -> Path:
    """Write a tiny Parquet file using the observed TLC field types."""

    path.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        pa.field(
            name,
            ARROW_TYPES[data_type],
            nullable=True,
        )
        for name, data_type in EXPECTED_SCHEMA.items()
        if name != drop_column
    ]

    schema = pa.schema(fields)

    arrays = [
        pa.array([None, None], type=field.type)
        for field in schema
    ]

    table = pa.Table.from_arrays(
        arrays,
        schema=schema,
    )

    pq.write_table(
        table,
        path,
        row_group_size=1,
        compression="zstd",
    )

    return path


class TestSparkIngestion(unittest.TestCase):

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.raw = self.root / "data/bronze/tlc/yellow_tripdata_2024_raw"
        self.env = {
            "NYC_SPARK_PROJECT_ROOT": str(self.root),
        }

        self.raw.mkdir(parents=True)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def config(self) -> SparkPipelineConfig:
        return SparkPipelineConfig.from_env(self.env)

    def test_expected_month_keys(self) -> None:
        months = expected_month_keys(2024)

        self.assertEqual(len(months), 12)
        self.assertEqual(months[0], "2024-01")
        self.assertEqual(months[-1], "2024-12")

    def test_monthly_file_discovery(self) -> None:
        for month in (1, 2, 3):
            create_source_file(
                self.raw / f"yellow_tripdata_2024-{month:02d}.parquet"
            )

        discovered = discover_monthly_files(
            self.raw,
            require_all_months=False,
        )

        self.assertEqual(len(discovered), 3)
        self.assertEqual(
            [item[0] for item in discovered],
            ["2024-01", "2024-02", "2024-03"],
        )

    def test_missing_month_is_detected(self) -> None:
        create_source_file(
            self.raw / "yellow_tripdata_2024-01.parquet"
        )

        with self.assertRaisesRegex(ValueError, "Missing monthly"):
            discover_monthly_files(self.raw)

    def test_unexpected_parquet_filename_is_rejected(self) -> None:
        (self.raw / "unexpected.parquet").write_bytes(b"not-parquet")

        with self.assertRaisesRegex(ValueError, "Unexpected Parquet"):
            discover_monthly_files(
                self.raw,
                require_all_months=False,
            )

    def test_sha256_matches_standard_hashlib(self) -> None:
        path = self.raw / "checksum.bin"
        content = b"NYC TLC Spark ingestion checksum test"
        path.write_bytes(content)

        expected = hashlib.sha256(content).hexdigest()

        self.assertEqual(sha256_file(path, chunk_size=5), expected)

    def test_parquet_metadata_and_schema_validation(self) -> None:
        path = create_source_file(
            self.raw / "yellow_tripdata_2024-01.parquet"
        )

        result = inspect_parquet_file(
            path,
            project_root=self.root,
            raw_data_dir=self.raw,
        )

        self.assertEqual(result.month_key, "2024-01")
        self.assertEqual(result.row_count, 2)
        self.assertEqual(result.row_group_count, 2)
        self.assertEqual(result.row_group_rows_min, 1)
        self.assertEqual(result.row_group_rows_max, 1)
        self.assertEqual(result.schema_column_count, 19)
        self.assertTrue(result.schema_valid)
        self.assertEqual(len(result.sha256), 64)
        self.assertEqual(len(result.schema_fingerprint), 64)

    def test_missing_required_column_is_reported_in_inventory(self) -> None:
        create_source_file(
            self.raw / "yellow_tripdata_2024-01.parquet",
            drop_column="RatecodeID",
        )

        inventory = build_source_inventory(
            self.config(),
            require_all_months=False,
        )

        self.assertEqual(len(inventory.files), 1)
        self.assertFalse(inventory.files[0].schema_valid)
        self.assertEqual(inventory.invalid_schema_file_count, 1)
        self.assertFalse(inventory.is_valid)

    def test_one_corrupt_month_does_not_hide_other_months(self) -> None:
        create_source_file(
            self.raw / "yellow_tripdata_2024-01.parquet"
        )

        corrupt = self.raw / "yellow_tripdata_2024-02.parquet"
        corrupt.write_bytes(b"corrupt parquet content")

        inventory = build_source_inventory(
            self.config(),
            require_all_months=False,
        )

        self.assertEqual(inventory.discovered_file_count, 2)
        self.assertEqual(inventory.inspected_file_count, 1)
        self.assertEqual(len(inventory.failures), 1)
        self.assertEqual(
            inventory.failures[0].month_key,
            "2024-02",
        )

    def test_project_source_boundary_is_enforced(self) -> None:
        outside = self.root.parent / "outside.parquet"
        create_source_file(outside)

        with self.assertRaisesRegex(ValueError, "inside"):
            inspect_parquet_file(
                outside,
                project_root=self.root,
                raw_data_dir=self.raw,
            )

        outside.unlink(missing_ok=True)

    def test_complete_twelve_month_inventory(self) -> None:
        for month in range(1, 13):
            create_source_file(
                self.raw / f"yellow_tripdata_2024-{month:02d}.parquet"
            )

        inventory = build_source_inventory(self.config())

        self.assertEqual(inventory.discovered_file_count, 12)
        self.assertEqual(inventory.inspected_file_count, 12)
        self.assertEqual(inventory.total_records, 24)
        self.assertEqual(inventory.total_row_groups, 24)
        self.assertEqual(inventory.schema_valid_file_count, 12)
        self.assertTrue(inventory.is_valid)

    def test_inventory_serialization(self) -> None:
        create_source_file(
            self.raw / "yellow_tripdata_2024-01.parquet"
        )

        inventory = build_source_inventory(
            self.config(),
            require_all_months=False,
        )

        payload = inventory.to_dict()

        self.assertIn("files", payload)
        self.assertIn("failures", payload)
        self.assertEqual(payload["expected_year"], 2024)
        self.assertIn("is_valid", payload)


if __name__ == "__main__":
    unittest.main()