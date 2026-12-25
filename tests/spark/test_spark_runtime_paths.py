"""Tests for Windows-safe Spark JVM runtime paths."""

from __future__ import annotations

import os
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.spark.config import SparkPipelineConfig
from scripts.spark.incremental_pipeline import (
    PipelineError,
    _build_spark_runtime_conf,
)


class TestSparkRuntimePaths(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()

        self.config = SparkPipelineConfig(
            project_root=self.root,
            raw_data_dir=self.root / "raw",
            output_dir=self.root / "output",
            report_dir=self.root / "reports",
            temp_dir=self.root / "temp",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_runtime_paths_override_project_paths(self):
        local_dir = self.root / "runtime" / "spark-local"
        event_dir = self.root / "runtime" / "event-logs"

        with patch.dict(os.environ, {
            "NYC_SPARK_RUNTIME_LOCAL_DIR": str(local_dir),
            "NYC_SPARK_RUNTIME_EVENT_LOG_DIR": str(event_dir),
        }):
            runtime_conf = _build_spark_runtime_conf(self.config)

        self.assertEqual(
            runtime_conf["spark.local.dir"],
            str(local_dir.resolve()),
        )

        self.assertEqual(
            runtime_conf["spark.eventLog.dir"],
            event_dir.resolve().as_uri(),
        )

        self.assertTrue(local_dir.is_dir())
        self.assertTrue(event_dir.is_dir())

        self.assertEqual(
            self.config.report_dir,
            self.root / "reports",
        )

    def test_local_directory_with_spaces_is_rejected(self):
        local_dir = self.root / "unsafe local" / "spark"
        event_dir = self.root / "runtime" / "event-logs"

        with patch.dict(os.environ, {
            "NYC_SPARK_RUNTIME_LOCAL_DIR": str(local_dir),
            "NYC_SPARK_RUNTIME_EVENT_LOG_DIR": str(event_dir),
        }):
            with self.assertRaisesRegex(PipelineError, "whitespace"):
                _build_spark_runtime_conf(self.config)

    def test_event_log_directory_with_ampersand_is_rejected(self):
        local_dir = self.root / "runtime" / "spark-local"
        event_dir = self.root / "runtime" / "event&logs"

        with patch.dict(os.environ, {
            "NYC_SPARK_RUNTIME_LOCAL_DIR": str(local_dir),
            "NYC_SPARK_RUNTIME_EVENT_LOG_DIR": str(event_dir),
        }):
            with self.assertRaisesRegex(
                PipelineError,
                "whitespace or '&'",
            ):
                _build_spark_runtime_conf(self.config)

    def test_missing_runtime_environment_variables_are_rejected(self):
        with patch.dict(os.environ, {
            "NYC_SPARK_RUNTIME_LOCAL_DIR": "",
            "NYC_SPARK_RUNTIME_EVENT_LOG_DIR": "",
        }):
            with self.assertRaisesRegex(PipelineError, "must be configured"):
                _build_spark_runtime_conf(self.config)


if __name__ == "__main__":
    unittest.main()
