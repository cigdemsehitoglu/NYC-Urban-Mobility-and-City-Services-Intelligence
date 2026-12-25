from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import duckdb


def create_fixture(path: Path) -> None:
    """Create the same compact TLC-like Parquet fixture used by the recovery tests."""
    path.parent.mkdir(parents=True, exist_ok=True)

    rows = [
        ("2024-01-05 09:00:00", "2024-01-05 09:20:00", 2.0, 1, 2, 10.0, 1, 1),
        ("2024-01-05 10:00:00", "2024-01-05 10:30:00", 0.0, 1, 2, 5.0, 1, 1),
        ("2024-01-05 11:00:00", "2024-01-05 11:20:00", -1.0, 1, 2, 8.0, 1, 1),
    ]
    column_names = [
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "trip_distance",
        "PULocationID",
        "DOLocationID",
        "fare_amount",
        "passenger_count",
        "RatecodeID",
    ]
    column_types = [
        "TIMESTAMP",
        "TIMESTAMP",
        "DOUBLE",
        "INTEGER",
        "INTEGER",
        "DOUBLE",
        "INTEGER",
        "INTEGER",
    ]

    con = duckdb.connect()
    try:
        columns_sql = ", ".join(
            f'"{name}" {dtype}' for name, dtype in zip(column_names, column_types)
        )
        con.execute(f"CREATE TABLE fixture ({columns_sql})")
        placeholders = ", ".join("?" for _ in column_names)
        normalized_rows = [
            (
                datetime.fromisoformat(row[0]),
                datetime.fromisoformat(row[1]),
                *row[2:],
            )
            for row in rows
        ]
        con.executemany(
            f"INSERT INTO fixture VALUES ({placeholders})", normalized_rows
        )
        escaped_path = path.resolve().as_posix().replace("'", "''")
        con.execute(
            f"COPY fixture TO '{escaped_path}' (FORMAT PARQUET, COMPRESSION ZSTD)"
        )
    finally:
        con.close()


def run_pipeline(
    pipeline_path: Path, project_root: Path, env: dict[str, str], label: str
) -> subprocess.CompletedProcess[str]:
    print(f"\n========== {label} ==========")
    result = subprocess.run(
        [sys.executable, str(pipeline_path)],
        cwd=project_root,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=300,
    )
    print("Exit code:", result.returncode)
    print(result.stdout)
    if result.stderr.strip():
        print("STDERR:")
        print(result.stderr)
    return result


def resolve_manifest_path(project_root: Path, relative_path: str) -> Path:
    candidate = (project_root / relative_path).resolve()
    try:
        candidate.relative_to(project_root.resolve())
    except ValueError as exc:
        raise AssertionError(f"Manifest path escapes PROJECT_ROOT: {relative_path}") from exc
    if not candidate.is_file():
        raise AssertionError(f"Manifest target does not exist: {candidate}")
    return candidate


def main() -> int:
    project_root = Path(__file__).resolve().parents[2]
    pipeline_source = project_root / "scripts" / "etl" / "tlc_incremental_pipeline.py"
    if not pipeline_source.is_file():
        raise FileNotFoundError(f"ETL pipeline not found: {pipeline_source}")

    print("Runtime override integration test")
    print("Project:", project_root)
    print("Python:", sys.version.split()[0])
    print("DuckDB:", duckdb.__version__)
    print("Real Bronze/Silver directories will not be used.")

    with tempfile.TemporaryDirectory(prefix="nyc_tlc_runtime_override_") as temporary_dir:
        temp_root = Path(temporary_dir)
        fixture_root = temp_root / "fixture_project"
        test_pipeline = fixture_root / "scripts" / "etl" / "tlc_incremental_pipeline.py"
        raw_dir = fixture_root / "data" / "bronze" / "tlc" / "yellow_tripdata_2024_raw"
        output_dir = fixture_root / "data" / "silver" / "tlc" / "runtime_override_test"
        duckdb_temp_dir = temp_root / "duckdb_scratch_outside_project"

        test_pipeline.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pipeline_source, test_pipeline)
        source_file = raw_dir / "yellow_tripdata_2024-01.parquet"
        create_fixture(source_file)

        env = os.environ.copy()
        env.update(
            {
                "PROJECT_ROOT": str(fixture_root.resolve()),
                "RAW_DATA_DIR": "data/bronze/tlc/yellow_tripdata_2024_raw",
                "OUTPUT_DIR": "data/silver/tlc/runtime_override_test",
                "DUCKDB_TEMP_DIR": str(duckdb_temp_dir.resolve()),
                "DUCKDB_MEMORY_LIMIT": "256MB",
                "DUCKDB_THREADS": "2",
            }
        )

        # Test 1: execute the real ETL entry point with explicit runtime overrides.
        first = run_pipeline(
            test_pipeline, fixture_root, env, "TEST 1 - ENVIRONMENT-DRIVEN INITIAL LOAD"
        )
        if first.returncode != 0:
            raise AssertionError("Initial environment-driven ETL run failed.")
        for expected in (
            "DuckDB memory limit: 256MB",
            "DuckDB threads: 2",
            str(duckdb_temp_dir.resolve()),
            "SUCCESS 2024-01: input=3, accepted=2, rejected=1",
        ):
            if expected not in first.stdout:
                raise AssertionError(f"Expected runtime output not found: {expected}")

        manifest_path = output_dir / "manifest.json"
        run_log_path = output_dir / "runs" / "run_log.jsonl"
        if not manifest_path.is_file() or not run_log_path.is_file():
            raise AssertionError("Manifest or run log was not created in OUTPUT_DIR.")
        if not duckdb_temp_dir.is_dir():
            raise AssertionError("Configured external DuckDB temp directory was not created.")

        manifest_first = json.loads(manifest_path.read_text(encoding="utf-8"))
        entry = manifest_first["files"]["2024-01"]
        counts = (
            entry["input_records"],
            entry["accepted_records"],
            entry["rejected_records"],
        )
        if counts != (3, 2, 1):
            raise AssertionError(f"Unexpected manifest row counts: {counts}")
        if entry["status"] != "SUCCESS":
            raise AssertionError(f"Unexpected manifest status: {entry['status']}")

        source_resolved = resolve_manifest_path(fixture_root, entry["source_path"])
        accepted_resolved = resolve_manifest_path(fixture_root, entry["accepted_path"])
        rejected_resolved = resolve_manifest_path(fixture_root, entry["rejected_path"])
        if source_resolved != source_file.resolve():
            raise AssertionError("Manifest source_path does not resolve to the fixture source.")

        # Test 2: unchanged input must be skipped on the second run.
        second = run_pipeline(
            test_pipeline, fixture_root, env, "TEST 2 - IDEMPOTENT RERUN"
        )
        if second.returncode != 0 or "SKIPPED 2024-01" not in second.stdout:
            raise AssertionError("Unchanged source was not skipped successfully.")

        events = [
            json.loads(line)
            for line in run_log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        completed = [event for event in events if event.get("event") == "RUN_COMPLETED"]
        skipped = [event for event in events if event.get("event") == "SKIPPED_UNCHANGED"]
        if len(completed) != 2 or any(event.get("status") != "SUCCESS" for event in completed):
            raise AssertionError("Expected two successful RUN_COMPLETED events.")
        if len(skipped) != 1:
            raise AssertionError(f"Expected one SKIPPED_UNCHANGED event, found {len(skipped)}.")

        print("\n========== OUTPUT VALIDATION ==========")
        print("Manifest:", manifest_path.is_file())
        print("Run log:", run_log_path.is_file())
        print("Source:", source_resolved.is_file())
        print("Accepted Parquet:", accepted_resolved.is_file())
        print("Rejected Parquet:", rejected_resolved.is_file())
        print("External DuckDB temp directory:", duckdb_temp_dir.is_dir())
        print("Manifest counts (input, accepted, rejected):", counts)
        print("Completed runs:", len(completed))
        print("Idempotent skips:", len(skipped))
        print("\nRUNTIME OVERRIDE ETL INTEGRATION: PASS")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"\nRUNTIME OVERRIDE ETL INTEGRATION: FAIL - {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
