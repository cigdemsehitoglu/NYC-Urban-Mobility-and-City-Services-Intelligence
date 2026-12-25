from __future__ import annotations

import json
import math
import os
import sys
import traceback

from datetime import datetime, timezone
from pathlib import Path

os.environ["SPARK_VERSION"] = "4.1"

import pydeequ
import pyspark

from pyspark.sql import SparkSession

from pydeequ.analyzers import (
    AnalysisRunner,
    AnalyzerContext,
    Size,
    Completeness,
    Minimum,
    Maximum,
)

from pydeequ.checks import Check, CheckLevel

from pydeequ.verification import (
    VerificationSuite,
    VerificationResult,
)


SILVER_ROOT = Path(sys.argv[1])
MONTH = sys.argv[2]
IVY_CACHE = sys.argv[3]
SPARK_LOCAL = sys.argv[4]
REPORT_PATH = Path(sys.argv[5])
APP_NAME = sys.argv[6]

QUALITY_FLAGS = [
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
]

SOURCE_FLAG_RULES = [
    (
        "zero_distance_flag_matches_source",
        "quality_zero_distance <=> (trip_distance = 0.0)",
    ),
    (
        "negative_fare_flag_matches_source",
        "quality_negative_fare <=> (fare_amount < 0.0)",
    ),
    (
        "missing_passenger_flag_matches_source",
        "quality_missing_passenger_count <=> (passenger_count IS NULL)",
    ),
    (
        "distance_over_100_flag_matches_source",
        "quality_distance_over_100 <=> (trip_distance > 100.0)",
    ),
    (
        "distance_over_500_flag_matches_source",
        "quality_distance_over_500 <=> (trip_distance > 500.0)",
    ),
    (
        "distance_over_1000_flag_matches_source",
        "quality_distance_over_1000 <=> (trip_distance > 1000.0)",
    ),
    (
        "speed_over_100_flag_matches_source",
        "quality_speed_over_100 <=> (trip_speed_mph > 100.0)",
    ),
    (
        "extreme_distance_ratecode_flag_matches_source",
        """
        quality_extreme_distance_missing_ratecode
        <=> (
            trip_distance > 1000.0
            AND RatecodeID IS NULL
        )
        """,
    ),
    (
        "missing_ratecode_flag_matches_source",
        "quality_missing_ratecode <=> (RatecodeID IS NULL)",
    ),
]

STATUS_RULE = """
quality_status <=> CASE
    WHEN trip_distance > 1000.0
        THEN 'HIGH_PRIORITY_REVIEW'
    WHEN trip_distance > 500.0
        THEN 'REVIEW'
    WHEN quality_review_required
        THEN 'REVIEW'
    ELSE 'CLEAN'
END
"""


ACTIVE_SPARK_SESSION = None


def json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None

    if isinstance(value, dict):
        return {
            str(key): json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]

    if hasattr(value, "isoformat"):
        return value.isoformat()

    return value


def collect_rows(dataframe):
    return [
        row.asDict(recursive=True)
        for row in dataframe.collect()
    ]


def find_parquet_files(month_root, category):
    category_dirs = sorted(
        path
        for path in month_root.rglob(category)
        if path.is_dir()
    )

    return sorted(
        file
        for directory in category_dirs
        for file in directory.glob("*.parquet")
    )


def run_verification(spark, dataframe, check):
    result = (
        VerificationSuite(spark)
        .onData(dataframe)
        .addCheck(check)
        .run()
    )

    result_dataframe = VerificationResult.checkResultsAsDataFrame(
        spark,
        result,
    )

    rows = collect_rows(result_dataframe)

    failed = [
        row
        for row in rows
        if str(row.get("constraint_status", "")).lower() != "success"
    ]

    return {
        "overall_status": str(result.status),
        "constraint_count": len(rows),
        "failed_constraint_count": len(failed),
        "constraints": rows,
    }


def run_analysis(spark, dataframe, analyzers):
    runner = AnalysisRunner(spark).onData(dataframe)

    for analyzer in analyzers:
        runner = runner.addAnalyzer(analyzer)

    result = runner.run()

    metrics_dataframe = AnalyzerContext.successMetricsAsDataFrame(
        spark,
        result,
    )

    return collect_rows(metrics_dataframe)


def build_accepted_check(spark):
    check = Check(
        spark,
        CheckLevel.Error,
        f"NYC TLC {MONTH} accepted quality contract",
    )

    check = (
        check
        .hasSize(lambda count: count > 0)
        .isComplete("source_file")
        .isComplete("source_month")
        .isComplete("quality_status")
        .isContainedIn(
            "source_month",
            [MONTH],
        )
        .isContainedIn(
            "quality_status",
            [
                "CLEAN",
                "REVIEW",
                "HIGH_PRIORITY_REVIEW",
            ],
        )
    )

    # The January profile showed zero nulls for every quality flag.
    for flag in QUALITY_FLAGS:
        check = check.isComplete(flag)

    # Null-safe comparisons are important because some source fields
    # can legitimately be null and the corresponding flags are nullable.
    for rule_name, sql_condition in SOURCE_FLAG_RULES:
        normalized_condition = " ".join(sql_condition.split())

        check = check.satisfies(
            normalized_condition,
            rule_name,
            lambda fraction: fraction == 1.0,
        )

    # Reproduce source transformation status precedence independently.
    check = check.satisfies(
        " ".join(STATUS_RULE.split()),
        "quality_status_matches_source_precedence",
        lambda fraction: fraction == 1.0,
    )

    return check


def build_rejected_check(spark):
    check = Check(
        spark,
        CheckLevel.Error,
        f"NYC TLC {MONTH} rejected data contract",
    )

    check = (
        check
        .hasSize(lambda count: count > 0)
        .isComplete("source_file")
        .isComplete("source_month")
        .isComplete("reject_reason")
        .isContainedIn("source_month", [MONTH])
        .isContainedIn(
            "reject_reason",
            [
                "MISSING_PICKUP_DATETIME",
                "MISSING_DROPOFF_DATETIME",
                "INVALID_TIME_ORDER",
                "DURATION_OVER_24_HOURS",
                "MISSING_TRIP_DISTANCE",
                "NEGATIVE_TRIP_DISTANCE",
                "INVALID_PICKUP_LOCATION",
                "INVALID_DROPOFF_LOCATION",
            ],
        )
    )

    return check


def main():
    global ACTIVE_SPARK_SESSION
    spark = None
    report = {
        "application": APP_NAME,
        "month": MONTH,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "spark_version_expected": "4.1.4",
        "pydeequ_version": pydeequ.__version__,
        "pyspark_version": pyspark.__version__,
        "deequ_maven_coordinate": pydeequ.deequ_maven_coord,
        "scope": {},
        "profiling": {},
        "verification": {},
        "status": "RUNNING",
    }

    month_root = SILVER_ROOT / "partitions" / MONTH

    accepted_files = find_parquet_files(month_root, "accepted")
    rejected_files = find_parquet_files(month_root, "rejected")

    if not accepted_files:
        raise RuntimeError("Accepted Parquet files not found.")

    if not rejected_files:
        raise RuntimeError("Rejected Parquet files not found.")

    print("Accepted Parquet files:", len(accepted_files))
    print("Rejected Parquet files:", len(rejected_files))

    spark = (
        SparkSession.builder
        .appName(APP_NAME)
        .master("local[2]")
        .config(
            "spark.jars.packages",
            pydeequ.deequ_maven_coord,
        )
        .config(
            "spark.jars.excludes",
            pydeequ.f2j_maven_coord,
        )
        .config("spark.jars.ivy", IVY_CACHE)
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.memory", "2g")
        .config("spark.executor.memory", "2g")
        .config("spark.local.dir", SPARK_LOCAL)
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.session.timeZone", "UTC")
        .config(
            "spark.sql.warehouse.dir",
            "file:///D:/NYC_Mobility_Deequ_Cluster/spark-warehouse",
        )
        .getOrCreate()
    )

    ACTIVE_SPARK_SESSION = spark

    spark.sparkContext.setLogLevel("WARN")

    if spark.version != "4.1.4":
        raise RuntimeError(
            f"Unexpected Spark version: {spark.version}"
        )

    loaded_jars = (
        spark.sparkContext._jsc.sc().listJars().toString()
    )

    if "deequ" not in loaded_jars.lower():
        raise RuntimeError("Deequ JAR not registered in Spark.")

    print("Spark:", spark.version)
    print("Deequ JAR registered: True")

    # Read only the monthly accepted and rejected partitions.
    accepted_df = spark.read.parquet(
        *[str(path) for path in accepted_files]
    )

    rejected_df = spark.read.parquet(
        *[str(path) for path in rejected_files]
    )

    accepted_required = {
        "source_file",
        "source_month",
        "quality_status",
        "passenger_count",
        "RatecodeID",
        "trip_distance",
        "trip_speed_mph",
        "fare_amount",
        *QUALITY_FLAGS,
    }

    rejected_required = {
        "source_file",
        "source_month",
        "reject_reason",
    }

    accepted_missing = sorted(
        accepted_required - set(accepted_df.columns)
    )

    rejected_missing = sorted(
        rejected_required - set(rejected_df.columns)
    )

    if accepted_missing:
        raise RuntimeError(
            f"Accepted schema missing columns: {accepted_missing}"
        )

    if rejected_missing:
        raise RuntimeError(
            f"Rejected schema missing columns: {rejected_missing}"
        )

    # Count the actual monthly input rows.
    accepted_count = accepted_df.count()
    rejected_count = rejected_df.count()

    report["scope"] = {
        "accepted_files": len(accepted_files),
        "rejected_files": len(rejected_files),
        "accepted_rows": accepted_count,
        "rejected_rows": rejected_count,
        "total_rows": accepted_count + rejected_count,
    }

    print("\nAccepted rows:", f"{accepted_count:,}")
    print("Rejected rows:", f"{rejected_count:,}")

    # --------------------------------------------------------
    # Accepted profiling
    # --------------------------------------------------------

    accepted_analyzers = [
        Size(),
        Completeness("source_file"),
        Completeness("source_month"),
        Completeness("quality_status"),
        Minimum("trip_distance"),
        Maximum("trip_distance"),
        Minimum("fare_amount"),
        Maximum("fare_amount"),
        Minimum("trip_speed_mph"),
        Maximum("trip_speed_mph"),
    ]

    for flag in QUALITY_FLAGS:
        accepted_analyzers.append(
            Completeness(flag)
        )

    print("\nRunning accepted profiling...")

    accepted_metrics = run_analysis(
        spark,
        accepted_df,
        accepted_analyzers,
    )

    report["profiling"]["accepted"] = accepted_metrics

    # --------------------------------------------------------
    # Rejected profiling
    # --------------------------------------------------------

    rejected_metrics = run_analysis(
        spark,
        rejected_df,
        [
            Size(),
            Completeness("source_file"),
            Completeness("source_month"),
            Completeness("reject_reason"),
        ],
    )

    report["profiling"]["rejected"] = rejected_metrics

    # --------------------------------------------------------
    # Accepted verification
    # --------------------------------------------------------

    print("\nRunning accepted quality contract...")

    accepted_check = build_accepted_check(spark)

    accepted_verification = run_verification(
        spark,
        accepted_df,
        accepted_check,
    )

    report["verification"]["accepted"] = accepted_verification

    # --------------------------------------------------------
    # Rejected verification
    # --------------------------------------------------------

    print("\nRunning rejected quality contract...")

    rejected_check = build_rejected_check(spark)

    rejected_verification = run_verification(
        spark,
        rejected_df,
        rejected_check,
    )

    report["verification"]["rejected"] = rejected_verification

    all_constraints = (
        accepted_verification["constraint_count"]
        + rejected_verification["constraint_count"]
    )

    failed_constraints = (
        accepted_verification["failed_constraint_count"]
        + rejected_verification["failed_constraint_count"]
    )

    report["summary"] = {
        "total_constraints": all_constraints,
        "failed_constraints": failed_constraints,
        "accepted_status": accepted_verification["overall_status"],
        "rejected_status": rejected_verification["overall_status"],
        "production_data_modified": False,
    }

    report["status"] = (
        "PASS"
        if all_constraints > 0 and failed_constraints == 0
        else "FAIL"
    )

    report["finished_at_utc"] = datetime.now(
        timezone.utc
    ).isoformat()

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    if REPORT_PATH.exists():
        raise FileExistsError(
            f"Refusing to overwrite report: {REPORT_PATH}"
        )

    safe_report = json_safe(report)

    temporary_path = REPORT_PATH.with_suffix(".json.tmp")

    temporary_path.write_text(
        json.dumps(
            safe_report,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(REPORT_PATH)

    print("\n=== DEEQU QUALITY CONTRACT RESULT ===")
    print("Accepted constraints:", accepted_verification["constraint_count"])
    print("Rejected constraints:", rejected_verification["constraint_count"])
    print("Total constraints:", all_constraints)
    print("Failed constraints:", failed_constraints)
    print("Contract status:", report["status"])
    print("Report:", REPORT_PATH)

    return 0 if report["status"] == "PASS" else 4


def entrypoint():
    global ACTIVE_SPARK_SESSION

    exit_code = 10

    try:
        exit_code = main()

    except Exception:
        print("\nDEEQU QUALITY CONTRACT EXECUTION ERROR")
        traceback.print_exc()
        exit_code = 10

    finally:
        if ACTIVE_SPARK_SESSION is not None:
            try:
                ACTIVE_SPARK_SESSION.stop()
                print("\nSpark session stopped in entrypoint cleanup.")
            except Exception:
                print("\nSpark session cleanup warning:")
                traceback.print_exc()
            finally:
                ACTIVE_SPARK_SESSION = None

    return exit_code


if __name__ == "__main__":
    sys.exit(entrypoint())