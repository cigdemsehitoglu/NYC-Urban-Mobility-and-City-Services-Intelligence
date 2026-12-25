"""Centralized, environment-driven Spark pipeline configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Mapping


def _resolve_path(
    value: str | None,
    default: Path,
    root: Path,
) -> Path:
    candidate = Path(value).expanduser() if value else default

    if not candidate.is_absolute():
        candidate = root / candidate

    return candidate.resolve()


def _parse_bool(name: str, value: str) -> bool:
    normalized = value.strip().lower()

    if normalized in {"1", "true", "yes", "on"}:
        return True

    if normalized in {"0", "false", "no", "off"}:
        return False

    raise ValueError(
        f"{name} must be a boolean value; received {value!r}."
    )


def _parse_positive_int(name: str, value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError(
            f"{name} must be a positive integer."
        ) from exc

    if parsed < 1:
        raise ValueError(
            f"{name} must be a positive integer."
        )

    return parsed


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


@dataclass(frozen=True)
class SparkPipelineConfig:
    """Immutable runtime configuration for the NYC Spark pipeline."""

    project_root: Path
    raw_data_dir: Path
    output_dir: Path
    report_dir: Path
    temp_dir: Path

    master: str = "local[2]"
    app_name: str = "NYC-TLC-Spark-Engineering"

    shuffle_partitions: int = 8
    adaptive_enabled: bool = True
    session_timezone: str = "UTC"

    driver_memory: str = "2g"
    executor_memory: str = "2g"

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
    ) -> "SparkPipelineConfig":
        """Build configuration from environment variables."""

        env = os.environ if environ is None else environ

        root_value = (
            env.get("NYC_SPARK_PROJECT_ROOT")
            or env.get("PROJECT_ROOT")
        )

        root = (
            Path(root_value).expanduser().resolve()
            if root_value
            else Path(__file__).resolve().parents[2]
        )

        raw_data_dir = _resolve_path(
            env.get("NYC_SPARK_RAW_DIR"),
            Path("data/bronze/tlc/yellow_tripdata_2024_raw"),
            root,
        )

        output_dir = _resolve_path(
            env.get("NYC_SPARK_OUTPUT_DIR"),
            Path("data/silver/tlc/yellow_trips_2024_spark_v1"),
            root,
        )

        report_dir = _resolve_path(
            env.get("NYC_SPARK_REPORT_DIR"),
            Path("reports/spark"),
            root,
        )

        temp_dir = _resolve_path(
            env.get("NYC_SPARK_TEMP_DIR"),
            Path("temp/spark"),
            root,
        )

        shuffle_partitions = _parse_positive_int(
            "NYC_SPARK_SHUFFLE_PARTITIONS",
            env.get("NYC_SPARK_SHUFFLE_PARTITIONS", "8"),
        )

        adaptive_enabled = _parse_bool(
            "NYC_SPARK_ADAPTIVE_ENABLED",
            env.get("NYC_SPARK_ADAPTIVE_ENABLED", "true"),
        )

        return cls(
            project_root=root,
            raw_data_dir=raw_data_dir,
            output_dir=output_dir,
            report_dir=report_dir,
            temp_dir=temp_dir,
            master=env.get("NYC_SPARK_MASTER", "local[2]").strip(),
            app_name=env.get(
                "NYC_SPARK_APP_NAME",
                "NYC-TLC-Spark-Engineering",
            ).strip(),
            shuffle_partitions=shuffle_partitions,
            adaptive_enabled=adaptive_enabled,
            session_timezone=env.get(
                "NYC_SPARK_TIMEZONE",
                "UTC",
            ).strip(),
            driver_memory=env.get(
                "NYC_SPARK_DRIVER_MEMORY",
                "2g",
            ).strip(),
            executor_memory=env.get(
                "NYC_SPARK_EXECUTOR_MEMORY",
                "2g",
            ).strip(),
        )

    def __post_init__(self) -> None:
        if not self.master:
            raise ValueError("Spark master must not be empty.")

        if not self.app_name:
            raise ValueError("Spark application name must not be empty.")

        if not self.session_timezone:
            raise ValueError("Spark session timezone must not be empty.")

        if not self.driver_memory or not self.executor_memory:
            raise ValueError("Spark memory settings must not be empty.")

        if self.shuffle_partitions < 1:
            raise ValueError("shuffle_partitions must be positive.")

        for name, path in (
            ("raw_data_dir", self.raw_data_dir),
            ("output_dir", self.output_dir),
            ("report_dir", self.report_dir),
        ):
            if not _is_within(path, self.project_root):
                raise ValueError(
                    f"{name} must remain inside project_root: {path}"
                )

        if (
            _is_within(self.output_dir, self.raw_data_dir)
            or _is_within(self.raw_data_dir, self.output_dir)
        ):
            raise ValueError(
                "Spark source and output directories must not overlap."
            )

        if (
            _is_within(self.output_dir, self.report_dir)
            or _is_within(self.report_dir, self.output_dir)
        ):
            raise ValueError(
                "Spark output and report directories must not overlap."
            )

        if self.temp_dir in {
            self.raw_data_dir,
            self.output_dir,
            self.report_dir,
        }:
            raise ValueError(
                "Spark temporary directory must be separate."
            )

    @property
    def event_log_dir(self) -> Path:
        return self.report_dir / "event_logs"

    def prepare_directories(self) -> None:
        """Create output, report, temporary, and event-log directories."""

        for path in (
            self.output_dir,
            self.report_dir,
            self.temp_dir,
            self.event_log_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    def spark_conf(self) -> dict[str, str]:
        """Return Spark SQL and runtime settings for SparkSession.builder."""

        return {
            "spark.sql.shuffle.partitions": str(
                self.shuffle_partitions
            ),
            "spark.sql.adaptive.enabled": str(
                self.adaptive_enabled
            ).lower(),
            "spark.sql.adaptive.coalescePartitions.enabled": str(
                self.adaptive_enabled
            ).lower(),
            "spark.sql.adaptive.skewJoin.enabled": str(
                self.adaptive_enabled
            ).lower(),
            "spark.sql.session.timeZone": self.session_timezone,
            "spark.sql.parquet.filterPushdown": "true",
            "spark.sql.parquet.enableVectorizedReader": "true",
            "spark.speculation": "false",
            "spark.driver.memory": self.driver_memory,
            "spark.executor.memory": self.executor_memory,
            "spark.driver.host": "127.0.0.1",
            "spark.driver.bindAddress": "127.0.0.1",
            "spark.local.dir": str(self.temp_dir),
            "spark.eventLog.enabled": "true",
            "spark.eventLog.dir": self.event_log_dir.as_uri(),
        }