"""Airflow 3 DAG for the annual NYC TLC incremental Silver pipeline.

Deployment contract:
- Mount/clone the project into the Airflow runtime and set NYC_PROJECT_ROOT.
- Ensure NYC_PIPELINE_PYTHON points to a Python interpreter with DuckDB installed.
- This DAG is intentionally unscheduled: the 2024 source set is historical.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.sdk import dag, task

PROJECT_ROOT_ENV = "NYC_PROJECT_ROOT"
DEFAULT_PROJECT_ROOT = "/opt/airflow/project"
PYTHON_ENV = "NYC_PIPELINE_PYTHON"


def _project_root() -> Path:
    root = Path(os.environ.get(PROJECT_ROOT_ENV, DEFAULT_PROJECT_ROOT)).expanduser()
    if not root.is_dir():
        raise FileNotFoundError(
            f"Project root is unavailable: {root}. Mount the project and set {PROJECT_ROOT_ENV}."
        )
    return root.resolve()


def _python_executable() -> str:
    return os.environ.get(PYTHON_ENV, sys.executable)


def _run_checked(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        cwd=str(cwd),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
        env=os.environ.copy(),
    )
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)
    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode, command, output=result.stdout, stderr=result.stderr
        )
    return result


@dag(
    dag_id="nyc_tlc_annual_incremental_silver",
    description="Validate Bronze, process annual TLC files incrementally, and generate monitoring outputs.",
    schedule=None,
    start_date=pendulum.datetime(2024, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "data-engineering",
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    },
    tags=["nyc", "tlc", "bronze", "silver", "incremental", "monitoring"],
)
def nyc_tlc_annual_incremental_silver():
    @task
    def validate_bronze_inventory() -> int:
        root = _project_root()
        raw_dir = root / "data/bronze/tlc/yellow_tripdata_2024_raw"
        if not raw_dir.is_dir():
            raise FileNotFoundError(f"Bronze TLC directory not found: {raw_dir}")

        expected = {f"yellow_tripdata_2024-{month:02d}.parquet" for month in range(1, 13)}
        discovered = {path.name for path in raw_dir.glob("yellow_tripdata_2024-*.parquet")}
        missing = sorted(expected - discovered)
        unexpected = sorted(discovered - expected)
        if missing or unexpected:
            raise ValueError(
                f"Bronze inventory mismatch. Missing={missing}; unexpected={unexpected}"
            )
        print(f"Bronze inventory validated: {len(discovered)} monthly Parquet files.")
        return len(discovered)

    @task
    def run_incremental_silver_etl(source_file_count: int) -> str:
        if source_file_count != 12:
            raise ValueError(f"Expected 12 source files, received {source_file_count}.")
        root = _project_root()
        script = root / "scripts/etl/tlc_incremental_pipeline.py"
        if not script.is_file():
            raise FileNotFoundError(f"Incremental ETL script not found: {script}")

        _run_checked([_python_executable(), str(script)], root)
        return str(root / "data/silver/tlc/yellow_trips_2024_incremental_v1")

    @task
    def generate_monitoring_report(silver_output: str) -> str:
        root = _project_root()
        if not Path(silver_output).is_dir():
            raise FileNotFoundError(f"Silver output directory not found: {silver_output}")
        script = root / "scripts/monitoring/generate_pipeline_monitoring.py"
        if not script.is_file():
            raise FileNotFoundError(f"Monitoring script not found: {script}")

        result = _run_checked([_python_executable(), str(script)], root)
        match = re.search(r"^Report directory:\s*(.+?)\s*$", result.stdout, re.MULTILINE)
        if not match:
            raise RuntimeError("Monitoring script did not report its output directory.")
        report_dir = Path(match.group(1).strip())
        if not report_dir.is_absolute():
            report_dir = root / report_dir
        return str(report_dir.resolve())

    @task
    def validate_monitoring_report(report_directory: str) -> None:
        report_dir = Path(report_directory)
        required_files = {
            "run_summary.csv",
            "file_processing_summary.csv",
            "event_summary.csv",
            "pipeline_metrics.json",
            "pipeline_monitoring_report.md",
        }
        missing = sorted(name for name in required_files if not (report_dir / name).is_file())
        empty = sorted(
            name for name in required_files
            if (report_dir / name).is_file() and (report_dir / name).stat().st_size == 0
        )
        if missing or empty:
            raise RuntimeError(f"Monitoring output incomplete. Missing={missing}; empty={empty}")
        print(f"Monitoring report validated: {report_dir}")

    inventory = validate_bronze_inventory()
    silver = run_incremental_silver_etl(inventory)
    monitoring = generate_monitoring_report(silver)
    validate_monitoring_report(monitoring)


nyc_tlc_annual_incremental_silver()
