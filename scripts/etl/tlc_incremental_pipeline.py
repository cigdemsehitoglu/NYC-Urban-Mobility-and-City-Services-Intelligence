from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

import duckdb

_PROJECT_ROOT_ENV = os.environ.get("PROJECT_ROOT")
ROOT = (
    Path(_PROJECT_ROOT_ENV).expanduser().resolve()
    if _PROJECT_ROOT_ENV
    else Path(__file__).resolve().parents[2]
)


def configured_path(variable_name: str, default: Path) -> Path:
    """Resolve an optional path setting relative to PROJECT_ROOT."""
    configured_value = os.environ.get(variable_name)
    candidate = Path(configured_value).expanduser() if configured_value else default
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    return candidate.resolve()


def require_path_within_root(variable_name: str, path: Path) -> None:
    """Keep manifest paths portable by requiring data paths under PROJECT_ROOT."""
    try:
        path.relative_to(ROOT)
    except ValueError as exc:
        raise ValueError(
            f"{variable_name} must be inside PROJECT_ROOT so manifest paths remain portable: {path}"
        ) from exc


RAW = configured_path(
    "RAW_DATA_DIR", ROOT / "data/bronze/tlc/yellow_tripdata_2024_raw"
)
OUTPUT = configured_path(
    "OUTPUT_DIR", ROOT / "data/silver/tlc/yellow_trips_2024_incremental_v1"
)
PARTITIONS = OUTPUT / "partitions"
STAGING = OUTPUT / "_staging"
RUNS = OUTPUT / "runs"
DUCKDB_TEMP = configured_path("DUCKDB_TEMP_DIR", OUTPUT / "duckdb_temp")
MANIFEST_PATH = OUTPUT / "manifest.json"
RUN_LOG_PATH = RUNS / "run_log.jsonl"

require_path_within_root("RAW_DATA_DIR", RAW)
require_path_within_root("OUTPUT_DIR", OUTPUT)

DUCKDB_MEMORY_LIMIT = os.environ.get("DUCKDB_MEMORY_LIMIT", "6GB").strip()
if not DUCKDB_MEMORY_LIMIT:
    raise ValueError("DUCKDB_MEMORY_LIMIT must not be empty.")

try:
    DUCKDB_THREADS = int(os.environ.get("DUCKDB_THREADS", "4"))
except ValueError as exc:
    raise ValueError("DUCKDB_THREADS must be a positive integer.") from exc

if DUCKDB_THREADS < 1:
    raise ValueError("DUCKDB_THREADS must be a positive integer.")

PIPELINE_NAME = "NYC TLC Yellow Taxi Incremental Silver ETL"
PIPELINE_VERSION = "1.0.0"
FILE_PATTERN = re.compile(r"yellow_tripdata_(\d{4})-(\d{2})\.parquet$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sql_literal(value: str | Path) -> str:
    text = str(value).replace("\\", "/").replace("'", "''")
    return f"'{text}'"


def quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def get_unified_schema(
    con: duckdb.DuckDBPyConnection, source_files: list[tuple[str, Path]]
) -> list[tuple[str, str]]:
    file_list = "[" + ", ".join(
        sql_literal(path.resolve()) for _, path in source_files
    ) + "]"
    rows = con.execute(
        f"DESCRIBE SELECT * FROM read_parquet({file_list}, union_by_name = true)"
    ).fetchall()
    return [(str(row[0]), str(row[1])) for row in rows]


def get_file_schema(
    con: duckdb.DuckDBPyConnection, source_path: Path
) -> dict[str, str]:
    rows = con.execute(
        f"DESCRIBE SELECT * FROM read_parquet({sql_literal(source_path.resolve())})"
    ).fetchall()
    return {str(row[0]): str(row[1]) for row in rows}


def schema_fingerprint(schema: list[tuple[str, str]]) -> str:
    encoded = json.dumps(schema, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def relative_to_root(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def append_run_event(event: str, run_id: str, **details: object) -> None:
    payload = {
        "timestamp_utc": utc_now(),
        "run_id": run_id,
        "event": event,
        **details,
    }
    with RUN_LOG_PATH.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        return {
            "pipeline": PIPELINE_NAME,
            "pipeline_version": PIPELINE_VERSION,
            "created_at_utc": utc_now(),
            "updated_at_utc": utc_now(),
            "files": {},
        }

    with MANIFEST_PATH.open("r", encoding="utf-8") as stream:
        manifest = json.load(stream)

    if manifest.get("pipeline") != PIPELINE_NAME:
        raise RuntimeError("Manifest belongs to a different pipeline.")
    if not isinstance(manifest.get("files"), dict):
        raise RuntimeError("Manifest structure is invalid: 'files' must be an object.")
    return manifest


def save_manifest_atomic(manifest: dict) -> None:
    manifest["pipeline_version"] = PIPELINE_VERSION
    manifest["updated_at_utc"] = utc_now()
    temporary_path = MANIFEST_PATH.with_name(
        f"{MANIFEST_PATH.name}.{uuid.uuid4().hex}.tmp"
    )
    with temporary_path.open("w", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=4, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary_path, MANIFEST_PATH)


def discover_source_files() -> list[tuple[str, Path]]:
    if not RAW.exists():
        raise FileNotFoundError(f"Bronze source directory not found: {RAW}")

    parquet_files = sorted(RAW.glob("*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(f"No Parquet source files found in: {RAW}")

    discovered: list[tuple[str, Path]] = []
    seen_months: set[str] = set()

    for path in parquet_files:
        match = FILE_PATTERN.fullmatch(path.name)
        if not match:
            raise RuntimeError(f"Unexpected Parquet filename: {path.name}")

        year, month_number = match.groups()
        if not 1 <= int(month_number) <= 12:
            raise RuntimeError(f"Invalid month in filename: {path.name}")

        month_key = f"{year}-{month_number}"
        if month_key in seen_months:
            raise RuntimeError(f"More than one source file found for {month_key}.")

        seen_months.add(month_key)
        discovered.append((month_key, path))

    return discovered


def build_classified_cte(
    source_path: Path,
    month_key: str,
    unified_schema: list[tuple[str, str]],
    file_schema: dict[str, str],
) -> str:
    aligned_columns = []
    for column_name, common_type in unified_schema:
        quoted_name = quote_identifier(column_name)
        if column_name in file_schema:
            expression = f"CAST({quoted_name} AS {common_type})"
        else:
            expression = f"CAST(NULL AS {common_type})"
        aligned_columns.append(f"{expression} AS {quoted_name}")

    aligned_columns.extend(
        [
            f"{sql_literal(source_path.resolve())} AS source_file",
            f"{sql_literal(month_key)} AS source_month",
        ]
    )
    source_select = ",\n            ".join(aligned_columns)

    return f"""
    WITH source_data AS (
        SELECT
            {source_select}
        FROM read_parquet({sql_literal(source_path.resolve())})
    ),
    derived AS (
        SELECT
            *,
            date_diff(
                'second',
                tpep_pickup_datetime,
                tpep_dropoff_datetime
            ) / 60.0 AS trip_duration_minutes
        FROM source_data
    ),
    classified AS (
        SELECT
            *,
            CASE
                WHEN tpep_pickup_datetime IS NULL
                    THEN 'MISSING_PICKUP_DATETIME'
                WHEN tpep_dropoff_datetime IS NULL
                    THEN 'MISSING_DROPOFF_DATETIME'
                WHEN tpep_dropoff_datetime <= tpep_pickup_datetime
                    THEN 'INVALID_TIME_ORDER'
                WHEN trip_duration_minutes > 1440
                    THEN 'DURATION_OVER_24_HOURS'
                WHEN trip_distance IS NULL
                    THEN 'MISSING_TRIP_DISTANCE'
                WHEN trip_distance < 0
                    THEN 'NEGATIVE_TRIP_DISTANCE'
                WHEN PULocationID IS NULL OR PULocationID <= 0
                    THEN 'INVALID_PICKUP_LOCATION'
                WHEN DOLocationID IS NULL OR DOLocationID <= 0
                    THEN 'INVALID_DROPOFF_LOCATION'
                ELSE NULL
            END AS reject_reason
        FROM derived
    )
    """


def count_rows(con: duckdb.DuckDBPyConnection, parquet_path: Path) -> int:
    return int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet({sql_literal(parquet_path)})"
        ).fetchone()[0]
    )


def grouped_counts(
    con: duckdb.DuckDBPyConnection, parquet_path: Path, column: str
) -> dict[str, int]:
    rows = con.execute(
        f"""
        SELECT {column}, COUNT(*)
        FROM read_parquet({sql_literal(parquet_path)})
        GROUP BY {column}
        ORDER BY {column}
        """
    ).fetchall()
    return {str(key): int(value) for key, value in rows}


def process_source_file(
    con: duckdb.DuckDBPyConnection,
    month_key: str,
    source_path: Path,
    file_hash: str,
    run_id: str,
    manifest: dict,
    unified_schema: list[tuple[str, str]],
    file_schema: dict[str, str],
    schema_hash: str,
) -> tuple[str, int, int, int]:
    source_stat = source_path.stat()
    previous = manifest["files"].get(month_key, {})

    if (
        previous.get("status") == "SUCCESS"
        and previous.get("pipeline_version") == PIPELINE_VERSION
        and previous.get("sha256") == file_hash
        and previous.get("schema_fingerprint") == schema_hash
    ):
        previous_accepted = ROOT / previous.get("accepted_path", "__missing__")
        previous_rejected = ROOT / previous.get("rejected_path", "__missing__")
        if previous_accepted.is_file() and previous_rejected.is_file():
            append_run_event(
                "SKIPPED_UNCHANGED",
                run_id,
                month=month_key,
                source_file=source_path.name,
                sha256=file_hash,
                reason="SHA-256 unchanged and prior outputs exist.",
            )
            print(f"SKIPPED {month_key}: source checksum unchanged.")
            return "SKIPPED", int(previous["input_records"]), int(previous["accepted_records"]), int(previous["rejected_records"])

    append_run_event(
        "FILE_STARTED",
        run_id,
        month=month_key,
        source_file=source_path.name,
        sha256=file_hash,
    )

    stage_dir = STAGING / run_id / month_key
    stage_dir.mkdir(parents=True, exist_ok=False)
    stage_accepted = stage_dir / "accepted.parquet"
    stage_rejected = stage_dir / "rejected.parquet"

    classified = build_classified_cte(
        source_path, month_key, unified_schema, file_schema
    )

    accepted_select = f"""
        {classified}
        SELECT
            *,
            CAST(tpep_pickup_datetime AS DATE) AS pickup_date,
            YEAR(tpep_pickup_datetime) AS pickup_year,
            MONTH(tpep_pickup_datetime) AS pickup_month,
            HOUR(tpep_pickup_datetime) AS pickup_hour,
            DAYOFWEEK(tpep_pickup_datetime) AS pickup_day_of_week,
            trip_distance /
                NULLIF(trip_duration_minutes / 60.0, 0)
                AS trip_speed_mph,
            fare_amount /
                NULLIF(trip_distance, 0)
                AS fare_per_mile,
            (trip_distance = 0) AS quality_zero_distance,
            (fare_amount < 0) AS quality_negative_fare,
            (passenger_count IS NULL) AS quality_missing_passenger_count,
            (trip_distance > 100) AS quality_distance_over_100,
            (trip_distance > 500) AS quality_distance_over_500,
            (trip_distance > 1000) AS quality_distance_over_1000,
            (
                trip_distance /
                NULLIF(trip_duration_minutes / 60.0, 0)
            ) > 100 AS quality_speed_over_100,
            (
                trip_distance > 1000
                AND RatecodeID IS NULL
            ) AS quality_extreme_distance_missing_ratecode,
            (RatecodeID IS NULL) AS quality_missing_ratecode,
            (
                trip_distance = 0
                OR fare_amount < 0
                OR passenger_count IS NULL
                OR trip_distance > 100
                OR (
                    trip_distance /
                    NULLIF(trip_duration_minutes / 60.0, 0)
                ) > 100
                OR RatecodeID IS NULL
            ) AS quality_review_required,
            CASE
                WHEN trip_distance > 1000 AND RatecodeID IS NULL
                    THEN 'HIGH_PRIORITY_REVIEW'
                WHEN trip_distance > 1000
                    THEN 'HIGH_PRIORITY_REVIEW'
                WHEN trip_distance > 500
                    THEN 'REVIEW'
                WHEN (
                    trip_distance = 0
                    OR fare_amount < 0
                    OR passenger_count IS NULL
                    OR trip_distance > 100
                    OR (
                        trip_distance /
                        NULLIF(trip_duration_minutes / 60.0, 0)
                    ) > 100
                    OR RatecodeID IS NULL
                )
                    THEN 'REVIEW'
                ELSE 'CLEAN'
            END AS quality_status
        FROM classified
        WHERE reject_reason IS NULL
    """

    rejected_select = f"""
        {classified}
        SELECT *
        FROM classified
        WHERE reject_reason IS NOT NULL
    """

    con.execute(
        f"COPY ({accepted_select}) TO {sql_literal(stage_accepted)} "
        "(FORMAT PARQUET, COMPRESSION ZSTD)"
    )
    con.execute(
        f"COPY ({rejected_select}) TO {sql_literal(stage_rejected)} "
        "(FORMAT PARQUET, COMPRESSION ZSTD)"
    )

    input_count = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet({sql_literal(source_path)})"
        ).fetchone()[0]
    )
    accepted_count = count_rows(con, stage_accepted)
    rejected_count = count_rows(con, stage_rejected)

    source_month_mismatches = int(
        con.execute(
            f"""
            SELECT
                (SELECT COUNT(*) FROM read_parquet({sql_literal(stage_accepted)})
                 WHERE source_month IS DISTINCT FROM '{month_key}')
                +
                (SELECT COUNT(*) FROM read_parquet({sql_literal(stage_rejected)})
                 WHERE source_month IS DISTINCT FROM '{month_key}')
            """
        ).fetchone()[0]
    )

    validation = {
        "record_balance": input_count == accepted_count + rejected_count,
        "accepted_parquet_exists": stage_accepted.is_file(),
        "rejected_parquet_exists": stage_rejected.is_file(),
        "source_month_consistency": source_month_mismatches == 0,
    }

    if not all(validation.values()):
        raise RuntimeError(
            f"Validation failed for {month_key}: {json.dumps(validation)}"
        )

    version_root = PARTITIONS / month_key / PIPELINE_VERSION / schema_hash[:12]
    final_dir = version_root / file_hash[:16]
    version_root.mkdir(parents=True, exist_ok=True)

    if final_dir.exists():
        existing_accepted = final_dir / "accepted.parquet"
        existing_rejected = final_dir / "rejected.parquet"
        reusable = False
        if existing_accepted.is_file() and existing_rejected.is_file():
            try:
                reusable = (
                    count_rows(con, existing_accepted) == accepted_count
                    and count_rows(con, existing_rejected) == rejected_count
                )
            except Exception:
                reusable = False

        if reusable:
            shutil.rmtree(stage_dir)
        else:
            final_dir = version_root / f"{file_hash[:16]}_{run_id}"
            os.replace(stage_dir, final_dir)
    else:
        os.replace(stage_dir, final_dir)

    # A successful atomic move leaves an empty run-level staging directory.
    # Remove that empty parent so successful runs do not accumulate orphan folders.
    cleanup_empty_run_staging(run_id)

    final_accepted = final_dir / "accepted.parquet"
    final_rejected = final_dir / "rejected.parquet"

    quality_status_counts = grouped_counts(
        con, final_accepted, "quality_status"
    )
    reject_reason_counts = grouped_counts(
        con, final_rejected, "reject_reason"
    )

    outside_2024_count = int(
        con.execute(
            f"""
            SELECT COUNT(*)
            FROM read_parquet({sql_literal(final_accepted)})
            WHERE pickup_date < DATE '2024-01-01'
               OR pickup_date >= DATE '2025-01-01'
            """
        ).fetchone()[0]
    )

    entry = {
        "status": "SUCCESS",
        "pipeline_version": PIPELINE_VERSION,
        "source_file": source_path.name,
        "source_path": relative_to_root(source_path),
        "source_size_bytes": int(source_stat.st_size),
        "source_mtime_utc": datetime.fromtimestamp(
            source_stat.st_mtime, timezone.utc
        ).isoformat(),
        "sha256": file_hash,
        "schema_fingerprint": schema_hash,
        "unified_schema_column_count": len(unified_schema),
        "run_id": run_id,
        "processed_at_utc": utc_now(),
        "input_records": input_count,
        "accepted_records": accepted_count,
        "rejected_records": rejected_count,
        "acceptance_rate_pct": round(accepted_count / input_count * 100, 4)
        if input_count else 0.0,
        "rejection_rate_pct": round(rejected_count / input_count * 100, 4)
        if input_count else 0.0,
        "accepted_outside_2024_pickup_date_records": outside_2024_count,
        "quality_status_counts": quality_status_counts,
        "reject_reason_counts": reject_reason_counts,
        "validation": validation,
        "accepted_path": relative_to_root(final_accepted),
        "rejected_path": relative_to_root(final_rejected),
    }

    manifest["files"][month_key] = entry
    save_manifest_atomic(manifest)

    append_run_event(
        "FILE_SUCCESS",
        run_id,
        month=month_key,
        source_file=source_path.name,
        input_records=input_count,
        accepted_records=accepted_count,
        rejected_records=rejected_count,
        accepted_path=entry["accepted_path"],
        rejected_path=entry["rejected_path"],
        validation=validation,
    )

    print(
        f"SUCCESS {month_key}: input={input_count:,}, "
        f"accepted={accepted_count:,}, rejected={rejected_count:,}"
    )
    return "SUCCESS", input_count, accepted_count, rejected_count


def cleanup_empty_run_staging(run_id: str) -> None:
    """Remove an empty run-level staging folder after a commit or cleanup."""
    run_stage_dir = STAGING / run_id
    if run_stage_dir.exists() and not any(run_stage_dir.iterdir()):
        run_stage_dir.rmdir()


def cleanup_failed_staging(run_id: str, month_key: str) -> None:
    """Remove only the temporary directory for the failed file in this run."""
    failed_stage_dir = STAGING / run_id / month_key
    if failed_stage_dir.exists():
        shutil.rmtree(failed_stage_dir)
    cleanup_empty_run_staging(run_id)


def cleanup_run_staging(run_id: str) -> None:
    """Remove any remaining temporary files for this run after processing ends."""
    run_stage_dir = STAGING / run_id
    if not run_stage_dir.exists():
        return

    staging_root = STAGING.resolve()
    resolved_run_dir = run_stage_dir.resolve()
    if resolved_run_dir.parent != staging_root:
        raise RuntimeError(
            f"Refusing to clean staging path outside the staging root: {resolved_run_dir}"
        )

    shutil.rmtree(resolved_run_dir)


def main() -> int:
    source_files = discover_source_files()

    OUTPUT.mkdir(parents=True, exist_ok=True)
    PARTITIONS.mkdir(parents=True, exist_ok=True)
    STAGING.mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    DUCKDB_TEMP.mkdir(parents=True, exist_ok=True)

    manifest = load_manifest()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]

    print(f"Pipeline: {PIPELINE_NAME}")
    print(f"Version: {PIPELINE_VERSION}")
    print(f"Source files discovered: {len(source_files)}")
    print(f"Output: {OUTPUT}")
    print(f"DuckDB memory limit: {DUCKDB_MEMORY_LIMIT}")
    print(f"DuckDB threads: {DUCKDB_THREADS}")
    print(f"DuckDB temporary directory: {DUCKDB_TEMP}")

    append_run_event(
        "RUN_STARTED",
        run_id,
        source_file_count=len(source_files),
        source_directory=relative_to_root(RAW),
    )

    connection = duckdb.connect()
    connection.execute(f"SET memory_limit = {sql_literal(DUCKDB_MEMORY_LIMIT)}")
    connection.execute(f"SET threads = {DUCKDB_THREADS}")
    connection.execute(f"SET temp_directory = {sql_literal(DUCKDB_TEMP)}")

    totals = {"input": 0, "accepted": 0, "rejected": 0, "success": 0, "skipped": 0}
    failures: list[dict[str, str]] = []

    try:
        unified_schema = get_unified_schema(connection, source_files)
        schema_hash = schema_fingerprint(unified_schema)
        print(f"Unified source columns: {len(unified_schema)}")
        print(f"Schema fingerprint: {schema_hash}")

        for month_key, source_path in source_files:
            try:
                file_hash = sha256_file(source_path)
                file_schema = get_file_schema(connection, source_path)
                status, input_count, accepted_count, rejected_count = process_source_file(
                    connection,
                    month_key,
                    source_path,
                    file_hash,
                    run_id,
                    manifest,
                    unified_schema,
                    file_schema,
                    schema_hash,
                )
                totals["input"] += input_count
                totals["accepted"] += accepted_count
                totals["rejected"] += rejected_count
                totals["success" if status == "SUCCESS" else "skipped"] += 1
            except Exception as exc:
                failure = {
                    "month": month_key,
                    "source_file": source_path.name,
                    "error": f"{type(exc).__name__}: {exc}",
                }
                try:
                    cleanup_failed_staging(run_id, month_key)
                    failure["staging_cleanup"] = "SUCCESS"
                except Exception as cleanup_exc:
                    failure["staging_cleanup"] = "FAILED"
                    failure["staging_cleanup_error"] = (
                        f"{type(cleanup_exc).__name__}: {cleanup_exc}"
                    )
                    append_run_event(
                        "STAGING_CLEANUP_FAILED",
                        run_id,
                        month=month_key,
                        error=failure["staging_cleanup_error"],
                    )
                failures.append(failure)
                append_run_event("FILE_FAILED", run_id, **failure)
                print(f"FAILED {month_key}: {failure['error']}")
    finally:
        connection.close()
        try:
            cleanup_run_staging(run_id)
            append_run_event("RUN_STAGING_CLEANUP", run_id, status="SUCCESS")
        except Exception as cleanup_exc:
            cleanup_error = f"{type(cleanup_exc).__name__}: {cleanup_exc}"
            failures.append(
                {
                    "scope": "run_staging",
                    "error": cleanup_error,
                }
            )
            append_run_event(
                "STAGING_CLEANUP_FAILED",
                run_id,
                scope="run_staging",
                error=cleanup_error,
            )
            print(f"STAGING CLEANUP FAILED: {cleanup_error}")

    run_status = "FAILED" if failures else "SUCCESS"
    append_run_event(
        "RUN_COMPLETED",
        run_id,
        status=run_status,
        totals=totals,
        failures=failures,
    )

    print("\nINCREMENTAL PIPELINE SUMMARY")
    print(json.dumps({"run_id": run_id, "status": run_status, "totals": totals, "failures": failures}, indent=4))
    print(f"Manifest: {MANIFEST_PATH}")
    print(f"Run log: {RUN_LOG_PATH}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
