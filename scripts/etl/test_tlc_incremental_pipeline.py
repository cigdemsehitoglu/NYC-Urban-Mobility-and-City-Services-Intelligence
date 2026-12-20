from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from collections import Counter
from pathlib import Path

import duckdb


PROJECT_ROOT = Path.cwd()
SOURCE_PIPELINE = PROJECT_ROOT / "scripts" / "etl" / "tlc_incremental_pipeline.py"


def make_source_file(path: Path, rows: list[tuple], include_ratecode: bool = True) -> None:
    """Create a compact synthetic TLC-like Parquet input for isolated testing."""
    path.parent.mkdir(parents=True, exist_ok=True)

    column_names = [
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "trip_distance",
        "PULocationID",
        "DOLocationID",
        "fare_amount",
        "passenger_count",
    ]
    column_types = [
        "TIMESTAMP",
        "TIMESTAMP",
        "DOUBLE",
        "INTEGER",
        "INTEGER",
        "DOUBLE",
        "INTEGER",
    ]

    if include_ratecode:
        column_names.append("RatecodeID")
        column_types.append("INTEGER")

    if not rows:
        raise ValueError("Test source must contain at least one row.")

    expected_width = len(column_names)
    if any(len(row) != expected_width for row in rows):
        raise ValueError(
            f"Each row must contain {expected_width} values; "
            "row width does not match the requested schema."
        )

    con = duckdb.connect()
    try:
        columns_sql = ", ".join(
            f'"{name}" {dtype}' for name, dtype in zip(column_names, column_types)
        )
        con.execute(f"CREATE TABLE fixture ({columns_sql})")
        placeholders = ", ".join("?" for _ in column_names)
        normalized_rows = [
            (
                datetime.fromisoformat(row[0]) if isinstance(row[0], str) else row[0],
                datetime.fromisoformat(row[1]) if isinstance(row[1], str) else row[1],
                *row[2:],
            )
            for row in rows
        ]
        con.executemany(
            f"INSERT INTO fixture VALUES ({placeholders})",
            normalized_rows,
        )
        escaped_path = path.resolve().as_posix().replace("'", "''")
        con.execute(
            f"COPY fixture TO '{escaped_path}' "
            "(FORMAT PARQUET, COMPRESSION ZSTD)"
        )
    finally:
        con.close()


def run_pipeline(script_path: Path, test_root: Path, label: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=test_root,
        text=True,
        capture_output=True,
        check=False,
    )
    print(f"\n=== {label} ===")
    print("Exit code:", result.returncode)
    useful_lines = [
        line for line in result.stdout.splitlines()
        if line.startswith(("SUCCESS ", "SKIPPED ", "FAILED ", "INCREMENTAL PIPELINE SUMMARY"))
        or '"status"' in line
        or '"input"' in line
        or '"accepted"' in line
        or '"rejected"' in line
        or '"success"' in line
        or '"skipped"' in line
        or '"failures"' in line
    ]
    print("\n".join(useful_lines[-24:]) if useful_lines else result.stdout[-2000:])
    if result.stderr.strip():
        print("STDERR:")
        print(result.stderr[-2000:])
    return result


def load_manifest(output_root: Path) -> dict:
    return json.loads((output_root / "manifest.json").read_text(encoding="utf-8"))


def load_events(output_root: Path) -> list[dict]:
    log_path = output_root / "runs" / "run_log.jsonl"
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main() -> int:
    if not SOURCE_PIPELINE.is_file():
        raise FileNotFoundError(f"Pipeline script not found: {SOURCE_PIPELINE}")

    # All pipeline executions occur in a temporary project root.
    # The real Bronze and Silver folders are never read or modified by the test runs.
    with tempfile.TemporaryDirectory(prefix="nyc_tlc_incremental_test_") as temp_dir:
        test_root = Path(temp_dir) / "fixture_project"
        test_script = test_root / "scripts" / "etl" / "tlc_incremental_pipeline.py"
        raw_dir = test_root / "data" / "bronze" / "tlc" / "yellow_tripdata_2024_raw"
        output_root = test_root / "data" / "silver" / "tlc" / "yellow_trips_2024_incremental_v1"

        test_script.parent.mkdir(parents=True, exist_ok=True)
        raw_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE_PIPELINE, test_script)

        source_file = raw_dir / "yellow_tripdata_2024-01.parquet"

        # Version A: 2 accepted rows and 1 rejected row.
        rows_a = [
            ("2024-01-05 09:00:00", "2024-01-05 09:20:00", 2.0, 1, 2, 10.0, 1, 1),
            ("2024-01-05 10:00:00", "2024-01-05 10:30:00", 0.0, 1, 2, 5.0, 1, 1),
            ("2024-01-05 11:00:00", "2024-01-05 11:20:00", -1.0, 1, 2, 8.0, 1, 1),
        ]
        make_source_file(source_file, rows_a)

        first = run_pipeline(test_script, test_root, "TEST 1 — INITIAL LOAD")
        assert first.returncode == 0, "Initial load should succeed."
        manifest_a = load_manifest(output_root)
        entry_a = manifest_a["files"]["2024-01"]
        assert (entry_a["input_records"], entry_a["accepted_records"], entry_a["rejected_records"]) == (3, 2, 1)
        path_a = test_root / entry_a["accepted_path"]
        assert path_a.is_file()

        second = run_pipeline(test_script, test_root, "TEST 2 — IDEMPOTENT RERUN")
        assert second.returncode == 0, "Unchanged rerun should succeed."
        assert "SKIPPED 2024-01" in second.stdout, "Unchanged source should be skipped."

        # Version B: changed valid source. A new checksum must create a new version.
        rows_b = rows_a + [
            ("2024-01-06 08:00:00", "2024-01-06 08:15:00", 1.5, 3, 4, 9.0, 2, 1),
        ]
        make_source_file(source_file, rows_b)
        changed = run_pipeline(test_script, test_root, "TEST 3 — CHANGED SOURCE REPROCESSING")
        assert changed.returncode == 0, "Changed source should be reprocessed successfully."
        manifest_b = load_manifest(output_root)
        entry_b = manifest_b["files"]["2024-01"]
        assert entry_b["sha256"] != entry_a["sha256"], "Checksum should change."
        assert (entry_b["input_records"], entry_b["accepted_records"], entry_b["rejected_records"]) == (4, 3, 1)
        assert entry_b["accepted_path"] != entry_a["accepted_path"], "New source version should use a new output path."
        assert path_a.is_file(), "Previous immutable output version should remain available."

        # Intentionally break the schema. RatecodeID is required by the current ETL rules.
        # This simulates a per-file processing failure without touching the real source files.
        rows_invalid = [row[:-1] for row in rows_b]
        make_source_file(source_file, rows_invalid, include_ratecode=False)
        failed = run_pipeline(test_script, test_root, "TEST 4 — CONTROLLED SCHEMA FAILURE")
        assert failed.returncode == 1, "Invalid source schema should fail the run."
        assert "FAILED 2024-01" in failed.stdout, "Failure should be recorded for the month."

        manifest_after_failure = load_manifest(output_root)
        entry_after_failure = manifest_after_failure["files"]["2024-01"]
        assert entry_after_failure["sha256"] == entry_b["sha256"], (
            "Failed processing must not replace the last successful manifest entry."
        )
        assert (test_root / entry_after_failure["accepted_path"]).is_file()
        assert (test_root / entry_after_failure["rejected_path"]).is_file()

        # Version C: repair the schema and change the valid source content.
        # A fresh run must retry because its checksum differs from the last success.
        rows_c = rows_b + [
            ("2024-01-07 12:00:00", "2024-01-07 12:25:00", 3.0, 5, 6, 14.0, 1, 1),
        ]
        make_source_file(source_file, rows_c)
        recovered = run_pipeline(test_script, test_root, "TEST 5 — RETRY AFTER FAILURE")
        assert recovered.returncode == 0, "Repaired source should process successfully."
        manifest_c = load_manifest(output_root)
        entry_c = manifest_c["files"]["2024-01"]
        assert entry_c["sha256"] != entry_b["sha256"]
        assert (entry_c["input_records"], entry_c["accepted_records"], entry_c["rejected_records"]) == (5, 4, 1)

        final_skip = run_pipeline(test_script, test_root, "TEST 6 — POST-RECOVERY IDEMPOTENCY")
        assert final_skip.returncode == 0
        assert "SKIPPED 2024-01" in final_skip.stdout

        events = load_events(output_root)
        event_counts = Counter(event["event"] for event in events)
        completed_statuses = [
            event.get("status")
            for event in events
            if event.get("event") == "RUN_COMPLETED"
        ]

        assert event_counts["FILE_FAILED"] == 1, "Exactly one controlled failure should be logged."
        assert "FAILED" in completed_statuses, "Failed run status should be logged."
        assert completed_statuses.count("SUCCESS") == 5, "Expected five successful runs."
        assert event_counts["SKIPPED_UNCHANGED"] == 2, "Expected two idempotent skips."

        staging_root = output_root / "_staging"
        orphan_staging_dirs = [p for p in staging_root.rglob("*") if p.is_dir()] if staging_root.exists() else []

        print("\n=== TEST EVENT COUNTS ===")
        for event, count in sorted(event_counts.items()):
            print(f"{event}: {count}")
        print("RUN_COMPLETED statuses:", completed_statuses)
        print("Orphan staging directories after simulated failure:", len(orphan_staging_dirs))
        print("Previous successful partition preserved:", path_a.is_file())
        print("All test files isolated in temporary directory:", True)
        print("\nINCREMENTAL FAILURE / RECOVERY TESTS: PASS")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"\nINCREMENTAL TESTS: FAIL — {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
