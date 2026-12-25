from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from scripts.spark.transformations import transform_tlc_trips


ACCEPTED_DISCRETE_COLUMNS = [
    "pickup_date",
    "pickup_year",
    "pickup_month",
    "pickup_hour",
    "pickup_day_of_week",
    "reject_reason",
    "quality_zero_distance",
    "quality_negative_fare",
    "quality_missing_passenger_count",
    "quality_distance_over_100",
    "quality_distance_over_500",
    "quality_distance_over_1000",
    "quality_speed_over_100",
    "quality_extreme_distance_missing_ratecode",
    "quality_missing_ratecode",
    "quality_review_required",
    "quality_status",
]

REJECTED_DISCRETE_COLUMNS = [
    "reject_reason",
]

ACCEPTED_METRICS = [
    "trip_duration_minutes",
    "trip_speed_mph",
    "fare_per_mile",
]

REJECTED_METRICS = [
    "trip_duration_minutes",
]

METRIC_TOLERANCES = {
    "trip_duration_minutes": 1e-9,
    "trip_speed_mph": 1e-9,
    "fare_per_mile": 1e-9,
}

JSON_OPTIONS = {
    "ignoreNullFields": "false",
    "timestampFormat": "yyyy-MM-dd'T'HH:mm:ss.SSSSSS",
    "dateFormat": "yyyy-MM-dd",
    "timeZone": "UTC",
    "locale": "en-US",
}


def parse_arguments():
    parser = argparse.ArgumentParser(
        description=(
            "Compare DuckDB and Spark TLC transformations "
            "using row-level multiset fingerprints."
        )
    )

    parser.add_argument(
        "--month",
        default="2024-01",
        help="Source month in YYYY-MM format.",
    )

    return parser.parse_args()


def resolve_project_path(root: Path, value: str) -> Path:
    path = Path(value)

    if not path.is_absolute():
        path = root / path

    path = path.resolve()

    if not path.is_relative_to(root.resolve()):
        raise RuntimeError(
            f"Path escapes project root: {path}"
        )

    return path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(8 * 1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def build_multiset_summary(
    df: DataFrame,
    payload_columns: list[str],
    metric_columns: list[str],
) -> DataFrame:
    """
    Build a duplicate-aware row fingerprint summary.

    SHA-256 fingerprints represent every categorical and source field.
    Derived floating-point metrics are compared separately.

    Group counts preserve duplicate row multiplicity.
    """
    required = list(dict.fromkeys(
        payload_columns + metric_columns
    ))

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            "Columns missing from comparison DataFrame: "
            + ", ".join(missing)
        )

    # Canonicalize platform-dependent and integer representations
    # before serialization. Source data itself remains unchanged.
    canonical_integer_dimensions = {
        "pickup_year",
        "pickup_month",
        "pickup_hour",
        "pickup_day_of_week",
    }

    canonical_payload_fields = []

    for column in payload_columns:
        expression = F.col(column)

        if column == "source_file":
            # Windows backslash and DuckDB forward-slash paths
            # must identify the same source file.
            expression = F.translate(
                expression,
                chr(92),
                "/",
            )

        elif column in canonical_integer_dimensions:
            # Spark int and DuckDB bigint have identical values,
            # but their schema types should not affect row identity.
            expression = expression.cast("long")

        canonical_payload_fields.append(
            expression.alias(column)
        )

    payload = F.to_json(
        F.struct(*canonical_payload_fields),
        JSON_OPTIONS,
    )

    keyed = df.select(
        F.sha2(payload, 256).alias("row_fingerprint"),
        *[F.col(column) for column in metric_columns],
    )

    aggregations = [
        F.count(F.lit(1)).alias("row_count"),
    ]

    for metric in metric_columns:
        column = F.col(metric)

        aggregations.extend(
            [
                F.sum(
                    F.when(column.isNull(), 1).otherwise(0)
                ).alias(f"{metric}__null_count"),

                F.sum(
                    F.when(F.isnan(column), 1).otherwise(0)
                ).alias(f"{metric}__nan_count"),

                F.min(column).alias(f"{metric}__min"),
                F.max(column).alias(f"{metric}__max"),
            ]
        )

    return keyed.groupBy("row_fingerprint").agg(
        *aggregations
    )


def numeric_value_mismatch(
    spark_value,
    duckdb_value,
    tolerance: float,
):
    """
    Compare nullable floating-point values with NaN awareness.
    """
    null_mismatch = (
        spark_value.isNull()
        != duckdb_value.isNull()
    )

    both_non_null = (
        spark_value.isNotNull()
        & duckdb_value.isNotNull()
    )

    spark_nan = F.isnan(spark_value)
    duckdb_nan = F.isnan(duckdb_value)

    nan_mismatch = (
        both_non_null
        & (spark_nan != duckdb_nan)
    )

    finite_difference = (
        both_non_null
        & (~spark_nan)
        & (~duckdb_nan)
        & (
            F.abs(spark_value - duckdb_value)
            > F.lit(tolerance)
        )
    )

    return (
        null_mismatch
        | nan_mismatch
        | finite_difference
    )


def compare_multisets(
    spark_df: DataFrame,
    duckdb_df: DataFrame,
    payload_columns: list[str],
    metric_columns: list[str],
    label: str,
) -> dict:
    spark_summary = build_multiset_summary(
        spark_df,
        payload_columns,
        metric_columns,
    )

    duckdb_summary = build_multiset_summary(
        duckdb_df,
        payload_columns,
        metric_columns,
    )

    spark_columns = [
        column
        for column in spark_summary.columns
        if column != "row_fingerprint"
    ]

    duckdb_columns = [
        column
        for column in duckdb_summary.columns
        if column != "row_fingerprint"
    ]

    left = spark_summary.select(
        F.col("row_fingerprint").alias("spark_fingerprint"),
        *[
            F.col(column).alias(f"spark__{column}")
            for column in spark_columns
        ],
    )

    right = duckdb_summary.select(
        F.col("row_fingerprint").alias("duckdb_fingerprint"),
        *[
            F.col(column).alias(f"duckdb__{column}")
            for column in duckdb_columns
        ],
    )

    joined = left.join(
        right,
        F.col("spark_fingerprint")
        == F.col("duckdb_fingerprint"),
        "full_outer",
    )

    spark_fp = F.col("spark_fingerprint")
    duckdb_fp = F.col("duckdb_fingerprint")

    spark_present = spark_fp.isNotNull()
    duckdb_present = duckdb_fp.isNotNull()

    both_present = spark_present & duckdb_present

    spark_count = F.col("spark__row_count")
    duckdb_count = F.col("duckdb__row_count")

    fingerprint_only_spark = (
        spark_present & (~duckdb_present)
    )

    fingerprint_only_duckdb = (
        duckdb_present & (~spark_present)
    )

    multiplicity_mismatch = (
        both_present
        & (spark_count != duckdb_count)
    )

    metric_conditions = {}

    for metric in metric_columns:
        spark_nulls = F.col(
            f"spark__{metric}__null_count"
        )
        duckdb_nulls = F.col(
            f"duckdb__{metric}__null_count"
        )

        spark_nans = F.col(
            f"spark__{metric}__nan_count"
        )
        duckdb_nans = F.col(
            f"duckdb__{metric}__nan_count"
        )

        spark_min = F.col(f"spark__{metric}__min")
        duckdb_min = F.col(f"duckdb__{metric}__min")

        spark_max = F.col(f"spark__{metric}__max")
        duckdb_max = F.col(f"duckdb__{metric}__max")

        tolerance = METRIC_TOLERANCES[metric]

        metric_conditions[metric] = (
            (spark_nulls != duckdb_nulls)
            | (spark_nans != duckdb_nans)
            | numeric_value_mismatch(
                spark_min,
                duckdb_min,
                tolerance,
            )
            | numeric_value_mismatch(
                spark_max,
                duckdb_max,
                tolerance,
            )
        )

    any_metric_mismatch = F.lit(False)

    for condition in metric_conditions.values():
        any_metric_mismatch = (
            any_metric_mismatch | condition
        )

    numeric_mismatch = (
        both_present & any_metric_mismatch
    )

    mismatch_group = (
        fingerprint_only_spark
        | fingerprint_only_duckdb
        | multiplicity_mismatch
        | numeric_mismatch
    )

    summary_expressions = [
        F.count(F.lit(1)).alias("fingerprint_groups_union"),

        F.sum(
            F.when(fingerprint_only_spark, 1).otherwise(0)
        ).alias("fingerprint_groups_only_in_spark"),

        F.sum(
            F.when(fingerprint_only_duckdb, 1).otherwise(0)
        ).alias("fingerprint_groups_only_in_duckdb"),

        F.sum(
            F.when(multiplicity_mismatch, 1).otherwise(0)
        ).alias("multiplicity_mismatch_groups"),

        F.sum(
            F.when(numeric_mismatch, 1).otherwise(0)
        ).alias("numeric_mismatch_groups"),

        F.sum(
            F.when(mismatch_group, 1).otherwise(0)
        ).alias("total_mismatch_groups"),

        F.sum(
            F.coalesce(spark_count, F.lit(0))
        ).alias("spark_rows_represented"),

        F.sum(
            F.coalesce(duckdb_count, F.lit(0))
        ).alias("duckdb_rows_represented"),
    ]

    for metric, condition in metric_conditions.items():
        summary_expressions.append(
            F.sum(
                F.when(
                    both_present & condition,
                    1,
                ).otherwise(0)
            ).alias(f"{metric}__mismatch_groups")
        )

    stats_row = joined.agg(
        *summary_expressions
    ).first()

    stats = stats_row.asDict()

    for key, value in list(stats.items()):
        if value is None:
            stats[key] = 0

    sample = []

    if stats["total_mismatch_groups"] > 0:
        sample_rows = (
            joined
            .filter(mismatch_group)
            .select(
                F.coalesce(
                    spark_fp,
                    duckdb_fp,
                ).alias("row_fingerprint"),
                spark_count.alias("spark_row_count"),
                duckdb_count.alias("duckdb_row_count"),
            )
            .limit(10)
            .collect()
        )

        sample = [
            row.asDict()
            for row in sample_rows
        ]

    checks = {
        "No fingerprints only in Spark": (
            stats["fingerprint_groups_only_in_spark"] == 0
        ),
        "No fingerprints only in DuckDB": (
            stats["fingerprint_groups_only_in_duckdb"] == 0
        ),
        "Duplicate multiplicities match": (
            stats["multiplicity_mismatch_groups"] == 0
        ),
        "Derived numeric metrics match within tolerance": (
            stats["numeric_mismatch_groups"] == 0
        ),
        "Total represented row counts match": (
            stats["spark_rows_represented"]
            == stats["duckdb_rows_represented"]
        ),
    }

    result = {
        "partition": label,
        "checks": checks,
        "checks_passed": sum(checks.values()),
        "checks_total": len(checks),
        "multiset_match": all(checks.values()),
        "statistics": stats,
        "metric_tolerances": {
            metric: METRIC_TOLERANCES[metric]
            for metric in metric_columns
        },
        "mismatch_sample": sample,
    }

    return result


def main():
    args = parse_arguments()

    if not re.fullmatch(r"2024-(0[1-9]|1[0-2])", args.month):
        raise ValueError(
            "Month must be in YYYY-MM format and within 2024."
        )

    root = Path(__file__).resolve().parents[3]

    raw_root = (
        root / "data/bronze/tlc/yellow_tripdata_2024_raw"
    )

    duckdb_root = (
        root
        / "data/silver/tlc/yellow_trips_2024_incremental_v1"
    )

    manifest_path = duckdb_root / "manifest.json"

    source_path = (
        raw_root
        / f"yellow_tripdata_{args.month}.parquet"
    )

    if not source_path.is_file():
        raise FileNotFoundError(source_path)

    with manifest_path.open("r", encoding="utf-8") as stream:
        manifest = json.load(stream)

    entry = manifest.get("files", {}).get(args.month)

    if not entry:
        raise RuntimeError(
            f"Month {args.month} not found in DuckDB manifest."
        )

    if entry.get("status") != "SUCCESS":
        raise RuntimeError(
            f"DuckDB month status is not SUCCESS: {args.month}"
        )

    source_hash = sha256_file(source_path)

    if source_hash != entry["sha256"]:
        raise RuntimeError(
            "Source SHA-256 does not match DuckDB manifest."
        )

    accepted_path = resolve_project_path(
        root,
        entry["accepted_path"],
    )

    rejected_path = resolve_project_path(
        root,
        entry["rejected_path"],
    )

    if not accepted_path.is_file() or not rejected_path.is_file():
        raise FileNotFoundError(
            "DuckDB accepted/rejected Parquet output is missing."
        )

    base_columns = (
        [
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
        ]
        + ["source_file", "source_month"]
    )

    print("=== ROW-LEVEL MULTISET VALIDATION ===")
    print("Month:", args.month)
    print("Source SHA256:", source_hash)
    print("DuckDB manifest status:", entry["status"])
    print("Spark runtime:", "4.1.4")
    print("Source:", source_path)
    print("Accepted reference:", accepted_path)
    print("Rejected reference:", rejected_path)

    spark = None

    try:
        spark = (
            SparkSession.builder
            .master("local[2]")
            .appName(
                f"NYC-TLC-Row-Multiset-Parity-{args.month}"
            )
            .config("spark.ui.enabled", "false")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config(
                "spark.local.dir",
                os.environ["SPARK_LOCAL_DIRS"],
            )
            .config(
                "spark.pyspark.python",
                sys.executable,
            )
            .config(
                "spark.pyspark.driver.python",
                sys.executable,
            )
            .config("spark.sql.session.timeZone", "UTC")
            .config(
                "spark.sql.parquet.inferTimestampNTZ.enabled",
                "true",
            )
            .config("spark.sql.shuffle.partitions", "8")
            .config("spark.sql.adaptive.enabled", "true")
            .getOrCreate()
        )

        spark.sparkContext.setLogLevel("WARN")

        source_df = spark.read.parquet(str(source_path))

        spark_accepted, spark_rejected = transform_tlc_trips(
            source_df,
            source_file=str(source_path.resolve()),
            source_month=args.month,
        )

        duckdb_accepted = spark.read.parquet(
            str(accepted_path)
        )

        duckdb_rejected = spark.read.parquet(
            str(rejected_path)
        )

        source_columns = source_df.columns

        expected_base_columns = (
            source_columns + ["source_file", "source_month"]
        )

        if expected_base_columns != base_columns:
            raise RuntimeError(
                "Unexpected source schema/order. "
                f"Observed: {expected_base_columns}"
            )

        print("\n=== SOURCE RECORD COUNT ===")

        source_count = source_df.count()

        print("Source records:", source_count)
        print("Manifest input:", entry["input_records"])

        if source_count != int(entry["input_records"]):
            raise RuntimeError(
                "Source record count does not match manifest."
            )

        print("\n=== ACCEPTED MULTISET COMPARISON ===")

        accepted_payload = (
            base_columns + ACCEPTED_DISCRETE_COLUMNS
        )

        accepted_result = compare_multisets(
            spark_accepted,
            duckdb_accepted,
            accepted_payload,
            ACCEPTED_METRICS,
            "accepted",
        )

        print(json.dumps(
            accepted_result,
            indent=2,
            ensure_ascii=False,
        ))

        print("\n=== REJECTED MULTISET COMPARISON ===")

        rejected_payload = (
            base_columns + REJECTED_DISCRETE_COLUMNS
        )

        rejected_result = compare_multisets(
            spark_rejected,
            duckdb_rejected,
            rejected_payload,
            REJECTED_METRICS,
            "rejected",
        )

        print(json.dumps(
            rejected_result,
            indent=2,
            ensure_ascii=False,
        ))

        spark_accepted_rows = (
            accepted_result["statistics"]["spark_rows_represented"]
        )
        spark_rejected_rows = (
            rejected_result["statistics"]["spark_rows_represented"]
        )

        duckdb_accepted_rows = (
            accepted_result["statistics"]["duckdb_rows_represented"]
        )
        duckdb_rejected_rows = (
            rejected_result["statistics"]["duckdb_rows_represented"]
        )

        checks = {
            "Source checksum matches manifest": (
                source_hash == entry["sha256"]
            ),
            "Source count matches manifest": (
                source_count == int(entry["input_records"])
            ),
            "Accepted Spark count matches manifest": (
                spark_accepted_rows
                == int(entry["accepted_records"])
            ),
            "Rejected Spark count matches manifest": (
                spark_rejected_rows
                == int(entry["rejected_records"])
            ),
            "DuckDB accepted count matches manifest": (
                duckdb_accepted_rows
                == int(entry["accepted_records"])
            ),
            "DuckDB rejected count matches manifest": (
                duckdb_rejected_rows
                == int(entry["rejected_records"])
            ),
            "Accepted row-level multiset matches": (
                accepted_result["multiset_match"]
            ),
            "Rejected row-level multiset matches": (
                rejected_result["multiset_match"]
            ),
            "Spark record balance matches source": (
                spark_accepted_rows + spark_rejected_rows
                == source_count
            ),
        }

        report = {
            "status": (
                "PASS" if all(checks.values()) else "FAIL"
            ),
            "month": args.month,
            "generated_at_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "spark_version": spark.version,
            "source_path": str(source_path),
            "source_sha256": source_hash,
            "duckdb_manifest": {
                "pipeline_version": entry["pipeline_version"],
                "run_id": entry["run_id"],
                "input_records": entry["input_records"],
                "accepted_records": entry["accepted_records"],
                "rejected_records": entry["rejected_records"],
                "accepted_path": str(accepted_path),
                "rejected_path": str(rejected_path),
            },
            "accepted": accepted_result,
            "rejected": rejected_result,
            "checks": checks,
            "checks_passed": sum(checks.values()),
            "checks_total": len(checks),
            "row_identity_method": (
                "SHA-256 of canonical JSON source and discrete "
                "transformation fields, grouped by fingerprint "
                "with duplicate multiplicity counts."
            ),
            "numeric_comparison": (
                "Per-fingerprint min/max and null/NaN counts; "
                "absolute tolerance 1e-9."
            ),
            "limitations": [
                "SHA-256 collision probability is negligible but non-zero.",
                "Derived numeric values are compared with tolerance, "
                "not bitwise equality.",
            ],
        }

        report_dir = (
            root / "reports/spark/duckdb_comparison"
        )
        report_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now(
            timezone.utc
        ).strftime("%Y%m%dT%H%M%S_%fZ")

        report_path = (
            report_dir
            / f"row_multiset_parity_{args.month}_{timestamp}.json"
        )

        temporary_path = report_path.with_name(
            report_path.name + ".tmp"
        )

        try:
            with temporary_path.open(
                "x",
                encoding="utf-8",
            ) as stream:
                json.dump(
                    report,
                    stream,
                    indent=2,
                    ensure_ascii=False,
                )
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())

            os.replace(temporary_path, report_path)

        finally:
            temporary_path.unlink(missing_ok=True)

        print("\n=== FINAL PARITY CHECKS ===")

        for name, passed in checks.items():
            print(
                f"[{'PASS' if passed else 'FAIL'}] {name}"
            )

        print(
            f"\nChecks passed: {sum(checks.values())}/"
            f"{len(checks)}"
        )
        print("Evidence report:", report_path)

        if not all(checks.values()):
            raise SystemExit(
                "DUCKDB-SPARK ROW-LEVEL MULTISET PARITY: FAILED"
            )

        print(
            "\nDUCKDB-SPARK ROW-LEVEL MULTISET PARITY: PASS"
        )

    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    main()
