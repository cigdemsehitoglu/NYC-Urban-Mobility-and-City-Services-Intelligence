"""Unit tests for Spark runtime configuration."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.spark.config import SparkPipelineConfig


class TestSparkPipelineConfig(unittest.TestCase):

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()

        self.env = {
            "NYC_SPARK_PROJECT_ROOT": str(self.root),
        }

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_default_paths_are_separate(self) -> None:
        config = SparkPipelineConfig.from_env(self.env)

        self.assertEqual(
            config.raw_data_dir,
            self.root / "data/bronze/tlc/yellow_tripdata_2024_raw",
        )
        self.assertEqual(
            config.output_dir,
            self.root / "data/silver/tlc/yellow_trips_2024_spark_v1",
        )
        self.assertEqual(
            config.report_dir,
            self.root / "reports/spark",
        )
        self.assertNotEqual(
            config.raw_data_dir,
            config.output_dir,
        )

    def test_default_master_is_conservative(self) -> None:
        config = SparkPipelineConfig.from_env(self.env)

        self.assertEqual(config.master, "local[2]")
        self.assertEqual(config.driver_memory, "2g")
        self.assertEqual(config.executor_memory, "2g")

    def test_environment_overrides(self) -> None:
        env = {
            **self.env,
            "NYC_SPARK_MASTER": "local[4]",
            "NYC_SPARK_SHUFFLE_PARTITIONS": "12",
            "NYC_SPARK_ADAPTIVE_ENABLED": "false",
            "NYC_SPARK_TIMEZONE": "UTC",
            "NYC_SPARK_DRIVER_MEMORY": "6g",
        }

        config = SparkPipelineConfig.from_env(env)

        self.assertEqual(config.master, "local[4]")
        self.assertEqual(config.shuffle_partitions, 12)
        self.assertFalse(config.adaptive_enabled)
        self.assertEqual(config.driver_memory, "6g")

    def test_relative_paths_are_resolved_from_project_root(self) -> None:
        env = {
            **self.env,
            "NYC_SPARK_OUTPUT_DIR": "custom/spark-output",
        }

        config = SparkPipelineConfig.from_env(env)

        self.assertEqual(
            config.output_dir,
            self.root / "custom/spark-output",
        )

    def test_invalid_shuffle_partition_count_is_rejected(self) -> None:
        for value in ("0", "-1", "invalid"):
            with self.subTest(value=value):
                env = {
                    **self.env,
                    "NYC_SPARK_SHUFFLE_PARTITIONS": value,
                }

                with self.assertRaises(ValueError):
                    SparkPipelineConfig.from_env(env)

    def test_invalid_boolean_is_rejected(self) -> None:
        env = {
            **self.env,
            "NYC_SPARK_ADAPTIVE_ENABLED": "sometimes",
        }

        with self.assertRaises(ValueError):
            SparkPipelineConfig.from_env(env)

    def test_source_and_output_overlap_is_rejected(self) -> None:
        env = {
            **self.env,
            "NYC_SPARK_OUTPUT_DIR": "data/bronze/tlc",
        }

        with self.assertRaises(ValueError):
            SparkPipelineConfig.from_env(env)

    def test_output_outside_project_root_is_rejected(self) -> None:
        env = {
            **self.env,
            "NYC_SPARK_OUTPUT_DIR": str(self.root.parent / "outside"),
        }

        with self.assertRaises(ValueError):
            SparkPipelineConfig.from_env(env)

    def test_spark_conf_contains_aqe_and_event_logging(self) -> None:
        config = SparkPipelineConfig.from_env(self.env)
        spark_conf = config.spark_conf()

        self.assertEqual(
            spark_conf["spark.sql.adaptive.enabled"],
            "true",
        )
        self.assertEqual(
            spark_conf["spark.sql.shuffle.partitions"],
            "8",
        )
        self.assertEqual(
            spark_conf["spark.eventLog.enabled"],
            "true",
        )
        self.assertIn("spark.eventLog.dir", spark_conf)

    def test_prepare_directories_creates_only_spark_paths(self) -> None:
        config = SparkPipelineConfig.from_env(self.env)

        config.prepare_directories()

        self.assertTrue(config.output_dir.is_dir())
        self.assertTrue(config.report_dir.is_dir())
        self.assertTrue(config.temp_dir.is_dir())
        self.assertTrue(config.event_log_dir.is_dir())

        # The source directory must not be created or modified.
        self.assertFalse(config.raw_data_dir.exists())


if __name__ == "__main__":
    unittest.main()