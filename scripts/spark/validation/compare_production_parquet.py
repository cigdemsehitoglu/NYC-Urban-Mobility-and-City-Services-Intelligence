from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from scripts.spark.validation.compare_duckdb_spark import (
    ACCEPTED_DISCRETE_COLUMNS,
    REJECTED_DISCRETE_COLUMNS,
    ACCEPTED_METRICS,
    REJECTED_METRICS,
    compare_multisets,
)


BASE_COLUMNS = [
    "VendorID",
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "passenger_count",
    "trip_distance",
    "RatecodeID",
    "store_and_fwd_flag",
    "PULocationID",
    "DOLocationID",
    "payment_type",
    "fare_amount",
    "extra",
    "mta_tax",
    "tip_amount",
    "tolls_amount",
    "improvement_surcharge",
    "total_amount",
    "congestion_surcharge",
    "Airport_fee",
    "source_file",
    "source_month",
]

ALLOWED_TYPE_DIFFERENCES = {
    "pickup_year": ("int", "bigint"),
    "pickup_month": ("int", "bigint"),
    "pickup_hour": ("int", "bigint"),
    "pickup_day_of_week": ("int", "bigint"),
}


def parse_arguments():
    parser = argparse.ArgumentParser(
        description=(
            "Direct row-level multiset comparison of published "
            "Spark and DuckDB TLC Parquet outputs."
        )
    )

    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        "--month",
        default="2024-01",
        help="One source month in YYYY-MM format. Default: 2024-01.",
    )

    group.add_argument(
        "--all",
        action="store_true",
        help="Compare all 12 months of 2024.",
    )

    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def resolve_project_path(root: Path, value: str) -> Path:
    candidate = Path(value)

    if not candidate.is_absolute():
        candidate = root / candidate

    resolved = candidate.resolve()

    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise RuntimeError(
            f"Manifest path escapes project root: {value}"
        ) from exc

    return resolved


def load_manifest(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(path)

    with path.open("r", encoding="utf-8") as stream:
        manifest = json.load(stream)

    if not isinstance(manifest.get("files"), dict):
        raise RuntimeError(
            f"Manifest does not contain a valid files mapping: {path}"
        )

    return manifest


def normalized_path(value) -> str | None:
    if value is None:
        return None

    return str(value).replace(chr(92), "/").casefold()


def validate_and_normalize_source_identity(
    df,
    expected_source: str,
    expected_month: str,
    canonical_source: str,
    label: str,
):
    required = {"source_file", "source_month"}

    if not required.issubset(set(df.columns)):
        raise RuntimeError(
            f"{label}: source identity columns are missing."
        )

    rows = (
        df.select("source_file", "source_month")
        .distinct()
        .collect()
    )

    observed = {
        (
            normalized_path(row["source_file"]),
            row["source_month"],
        )
        for row in rows
    }

    expected = {
        (
            normalized_path(expected_source),
            expected_month,
        )
    }

    if observed != expected:
        raise RuntimeError(
            f"{label}: source identity mismatch. "
            f"Expected={expected}; observed={observed}"
        )

    # Both pipelines are now represented by the same stable,
    # project-relative source identifier.
    return df.withColumn(
        "source_file",
        F.lit(canonical_source),
    )


def validate_schema_compatibility(
    spark_df,
    duck_df,
    label: str,
):
    if spark_df.columns != duck_df.columns:
        raise RuntimeError(
            f"{label}: column names or order differ. "
            f"Spark={spark_df.columns}; DuckDB={duck_df.columns}"
        )

    spark_types = {
        field.name: field.dataType.simpleString()
        for field in spark_df.schema.fields
    }

    duck_types = {
        field.name: field.dataType.simpleString()
        for field in duck_df.schema.fields
    }

    differences = {
        name: (spark_types[name], duck_types[name])
        for name in spark_types
        if spark_types[name] != duck_types[name]
    }

    unexpected = {
        name: pair
        for name, pair in differences.items()
        if ALLOWED_TYPE_DIFFERENCES.get(name) != pair
    }

    if unexpected:
        raise RuntimeError(
            f"{label}: unexpected data type differences: {unexpected}"
        )

    return {
        name: {
            "spark": pair[0],
            "duckdb": pair[1],
        }
        for name, pair in differences.items()
    }


def atomic_write_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = path.with_name(
        path.name + f".{os.getpid()}.tmp"
    )

    try:
        with temporary_path.open("w", encoding="utf-8") as stream:
            json.dump(
                payload,
                stream,
                indent=2,
                ensure_ascii=False,
            )
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(temporary_path, path)

    finally:
        temporary_path.unlink(missing_ok=True)


def process_month(
    spark,
    root: Path,
    month: str,
    spark_manifest: dict,
    duck_manifest: dict,
):
    spark_entry = spark_manifest["files"].get(month)
    duck_entry = duck_manifest["files"].get(month)

    if not spark_entry or not duck_entry:
        raise RuntimeError(
            f"Month {month} is missing from one or both manifests."
        )

    for label, entry in (
        ("Spark", spark_entry),
        ("DuckDB", duck_entry),
    ):
        status = entry.get("status")

        if status is not None and status != "SUCCESS":
            raise RuntimeError(
                f"{label} manifest status is not SUCCESS for {month}: "
                f"{status}"
            )

    source_relative = (
        Path("data/bronze/tlc/yellow_tripdata_2024_raw")
        / f"yellow_tripdata_{month}.parquet"
    )

    source_path = (root / source_relative).resolve()

    if not source_path.is_file():
        raise FileNotFoundError(source_path)

    spark_source_hash = spark_entry["source_sha256"]
    duck_source_hash = duck_entry["sha256"]
    actual_source_hash = sha256_file(source_path)

    hashes_match = (
        spark_source_hash == duck_source_hash
        and actual_source_hash == spark_source_hash
    )

    if not hashes_match:
        raise RuntimeError(
            f"{month}: source SHA-256 mismatch. "
            f"Spark={spark_source_hash}; "
            f"DuckDB={duck_source_hash}; "
            f"Actual={actual_source_hash}"
        )

    canonical_source = source_relative.as_posix()
    duck_source_identifier = source_path.as_posix()

    print(f"\n{'=' * 72}")
    print("MONTH:", month)
    print("SOURCE SHA-256:", actual_source_hash)
    print("SOURCE:", source_path)

    kind_results = {}
    kind_schema_differences = {}
    kind_expected_counts = {}

    for kind in ("accepted", "rejected"):
        spark_path = resolve_project_path(
            root,
            spark_entry[f"{kind}_path"],
        )

        duck_path = resolve_project_path(
            root,
            duck_entry[f"{kind}_path"],
        )

        if not spark_path.is_dir():
            raise FileNotFoundError(
                f"Spark {kind} output directory is missing: {spark_path}"
            )

        if not duck_path.is_file():
            raise FileNotFoundError(
                f"DuckDB {kind} output file is missing: {duck_path}"
            )

        print(f"\n{kind.upper()} PARQUET")
        print("Spark:", spark_path)
        print("DuckDB:", duck_path)

        spark_df = spark.read.parquet(str(spark_path))
        duck_df = spark.read.parquet(str(duck_path))

        schema_differences = validate_schema_compatibility(
            spark_df,
            duck_df,
            f"{month} {kind}",
        )

        kind_schema_differences[kind] = schema_differences

        print("Schema compatibility: PASS")
        print("Allowed type differences:", schema_differences)

        spark_df = validate_and_normalize_source_identity(
            spark_df,
            expected_source=canonical_source,
            expected_month=month,
            canonical_source=canonical_source,
            label=f"Spark {kind}",
        )

        duck_df = validate_and_normalize_source_identity(
            duck_df,
            expected_source=duck_source_identifier,
            expected_month=month,
            canonical_source=canonical_source,
            label=f"DuckDB {kind}",
        )

        if kind == "accepted":
            discrete_columns = ACCEPTED_DISCRETE_COLUMNS
            metric_columns = ACCEPTED_METRICS
            spark_manifest_count = int(
                spark_entry["accepted_count"]
            )
            duck_manifest_count = int(
                duck_entry["accepted_records"]
            )
        else:
            discrete_columns = REJECTED_DISCRETE_COLUMNS
            metric_columns = REJECTED_METRICS
            spark_manifest_count = int(
                spark_entry["rejected_count"]
            )
            duck_manifest_count = int(
                duck_entry["rejected_records"]
            )

        payload_columns = BASE_COLUMNS + discrete_columns

        required_columns = (
            set(payload_columns) | set(metric_columns)
        )

        missing_spark = required_columns - set(spark_df.columns)
        missing_duck = required_columns - set(duck_df.columns)

        if missing_spark or missing_duck:
            raise RuntimeError(
                f"{month} {kind}: required columns are missing. "
                f"Spark={sorted(missing_spark)}; "
                f"DuckDB={sorted(missing_duck)}"
            )

        result = compare_multisets(
            spark_df,
            duck_df,
            payload_columns,
            metric_columns,
            f"{month}:{kind}",
        )

        spark_rows = int(
            result["statistics"]["spark_rows_represented"]
        )
        duck_rows = int(
            result["statistics"]["duckdb_rows_represented"]
        )

        checks = {
            "Spark rows match Spark manifest": (
                spark_rows == spark_manifest_count
            ),
            "DuckDB rows match DuckDB manifest": (
                duck_rows == duck_manifest_count
            ),
            "Spark and DuckDB row counts match": (
                spark_rows == duck_rows
            ),
            "Row-level multiset parity": (
                result["multiset_match"]
            ),
        }

        kind_results[kind] = {
            "status": (
                "PASS" if all(checks.values()) else "FAIL"
            ),
            "checks": checks,
            "spark_manifest_count": spark_manifest_count,
            "duckdb_manifest_count": duck_manifest_count,
            "spark_rows_read": spark_rows,
            "duckdb_rows_read": duck_rows,
            "schema_type_differences": schema_differences,
            "multiset_comparison": result,
        }

        kind_expected_counts[kind] = {
            "spark": spark_manifest_count,
            "duckdb": duck_manifest_count,
        }

        print("Spark rows:", spark_rows)
        print("DuckDB rows:", duck_rows)

        for check_name, passed in checks.items():
            print(
                f"[{'PASS' if passed else 'FAIL'}] {check_name}"
            )

    spark_input_total = (
        kind_expected_counts["accepted"]["spark"]
        + kind_expected_counts["rejected"]["spark"]
    )

    duck_input_total = int(duck_entry["input_records"])

    duck_output_total = (
        kind_expected_counts["accepted"]["duckdb"]
        + kind_expected_counts["rejected"]["duckdb"]
    )

    month_checks = {
        "Actual source SHA-256 matches both manifests": hashes_match,
        "Spark accepted and rejected counts balance": (
            spark_input_total == duck_input_total
        ),
        "DuckDB accepted and rejected counts balance": (
            duck_output_total == duck_input_total
        ),
        "Accepted partition parity": (
            kind_results["accepted"]["status"] == "PASS"
        ),
        "Rejected partition parity": (
            kind_results["rejected"]["status"] == "PASS"
        ),
    }

    month_result = {
        "month": month,
        "status": (
            "PASS" if all(month_checks.values()) else "FAIL"
        ),
        "source_path": str(source_path),
        "source_sha256": actual_source_hash,
        "input_records": duck_input_total,
        "spark_input_reconciled": spark_input_total,
        "duckdb_output_reconciled": duck_output_total,
        "checks": month_checks,
        "partitions": kind_results,
    }

    for check_name, passed in month_checks.items():
        print(
            f"[{'PASS' if passed else 'FAIL'}] {check_name}"
        )

    print(
        f"\nMONTH {month}: {month_result['status']}"
    )

    return month_result


def main():
    args = parse_arguments()

    root = Path(__file__).resolve().parents[3]

    if args.all:
        months = [
            f"2024-{number:02d}"
            for number in range(1, 13)
        ]
    else:
        import re

        if not re.fullmatch(r"2024-(0[1-9]|1[0-2])", args.month):
            raise ValueError(
                "Month must be in YYYY-MM format and within 2024."
            )

        months = [args.month]

    spark_root = (
        root
        / "data/silver/tlc/"
        / "yellow_trips_2024_spark_incremental_v1"
    )

    duck_root = (
        root
        / "data/silver/tlc/"
        / "yellow_trips_2024_incremental_v1"
    )

    spark_manifest = load_manifest(
        spark_root / "manifest.json"
    )

    duck_manifest = load_manifest(
        duck_root / "manifest.json"
    )

    required_environment = (
        "SPARK_LOCAL_DIRS",
        "HADOOP_HOME",
    )

    missing_environment = [
        name
        for name in required_environment
        if not os.environ.get(name)
    ]

    if missing_environment:
        raise RuntimeError(
            "Missing required environment variables: "
            + ", ".join(missing_environment)
        )

    spark = None
    monthly_results = []

    try:
        spark = (
            SparkSession.builder
            .master("local[2]")
            .appName("NYC-TLC-Production-Parquet-Parity")
            .config("spark.ui.enabled", "false")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config(
                "spark.local.dir",
                os.environ["SPARK_LOCAL_DIRS"],
            )
            .config(
                "spark.hadoop.hadoop.home.dir",
                os.environ["HADOOP_HOME"],
            )
            .config("spark.sql.session.timeZone", "UTC")
            .config(
                "spark.sql.parquet.inferTimestampNTZ.enabled",
                "true",
            )
            .config("spark.sql.shuffle.partitions", "8")
            .config("spark.sql.adaptive.enabled", "true")
            .config("spark.eventLog.enabled", "false")
            .getOrCreate()
        )

        spark.sparkContext.setLogLevel("WARN")

        print("Spark version:", spark.version)
        print("Execution mode: local[2]")
        print("Months:", months)
        print("Mode: direct production Parquet comparison")

        for month in months:
            try:
                result = process_month(
                    spark,
                    root,
                    month,
                    spark_manifest,
                    duck_manifest,
                )
                monthly_results.append(result)

            except Exception as exc:
                monthly_results.append({
                    "month": month,
                    "status": "ERROR",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                })

                print(
                    f"\nMONTH {month}: ERROR - "
                    f"{type(exc).__name__}: {exc}"
                )

    finally:
        if spark is not None:
            spark.stop()

    successful_results = [
        item
        for item in monthly_results
        if item["status"] == "PASS"
    ]

    totals = {
        "months_requested": len(months),
        "months_passed": len(successful_results),
        "months_failed_or_error": (
            len(monthly_results) - len(successful_results)
        ),
        "input_records": sum(
            item.get("input_records", 0)
            for item in monthly_results
        ),
        "spark_input_reconciled": sum(
            item.get("spark_input_reconciled", 0)
            for item in monthly_results
        ),
        "duckdb_output_reconciled": sum(
            item.get("duckdb_output_reconciled", 0)
            for item in monthly_results
        ),
    }

    annual_checks = {
        "All requested months completed successfully": (
            totals["months_passed"] == len(months)
        ),
        "Spark input reconciliation matches DuckDB input": (
            totals["spark_input_reconciled"]
            == totals["input_records"]
        ),
        "DuckDB output reconciliation matches DuckDB input": (
            totals["duckdb_output_reconciled"]
            == totals["input_records"]
        ),
    }

    report = {
        "status": (
            "PASS" if all(annual_checks.values()) else "FAIL"
        ),
        "validation_type": (
            "Direct comparison of published Spark and DuckDB "
            "accepted/rejected Parquet outputs"
        ),
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "spark_version": (
            spark.version if spark is not None else None
        ),
        "months": months,
        "totals": totals,
        "annual_checks": annual_checks,
        "monthly_results": monthly_results,
        "methodology": {
            "row_identity": (
                "Reuses the existing comparator's SHA-256 "
                "canonical JSON row fingerprint and duplicate "
                "multiplicity comparison."
            ),
            "numeric_metrics": (
                "Reuses the existing per-fingerprint numeric "
                "min/max and null/NaN comparison with its "
                "documented tolerances."
            ),
            "source_file_normalization": (
                "Both stored source identifiers are validated "
                "against their expected representation and then "
                "mapped to the same project-relative path."
            ),
            "source_transformations": (
                "No source transformation or production ETL "
                "is executed by this validator."
            ),
        },
    }

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S")

    report_dir = (
        root / "reports/spark/production_parity"
    )

    report_name = (
        f"production_parity_{'all' if args.all else months[0]}_"
        f"{timestamp}.json"
    )

    report_path = report_dir / report_name

    atomic_write_json(report_path, report)

    print("\n=== PRODUCTION PARITY SUMMARY ===")
    print(json.dumps(totals, indent=2))
    print("\n=== ANNUAL CHECKS ===")

    for name, passed in annual_checks.items():
        print(f"[{'PASS' if passed else 'FAIL'}] {name}")

    print("\nEvidence report:", report_path)
    print(
        "\nPRODUCTION PARQUET PARITY:",
        report["status"],
    )

    if report["status"] != "PASS":
        raise SystemExit(
            "PRODUCTION PARQUET PARITY: FAILED"
        )


if __name__ == "__main__":
    main()
