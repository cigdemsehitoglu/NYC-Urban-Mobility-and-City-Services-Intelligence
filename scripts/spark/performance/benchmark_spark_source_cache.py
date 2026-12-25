from __future__ import annotations

import hashlib
import json
import os
import statistics
import sys
import time

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import pyarrow.parquet as pq

from pyspark import StorageLevel
from pyspark.sql import SparkSession

from scripts.spark.incremental_pipeline import align_optional_columns
from scripts.spark.transformations import transform_tlc_trips

from scripts.spark.validation.compare_duckdb_spark import (
    ACCEPTED_DISCRETE_COLUMNS,
    REJECTED_DISCRETE_COLUMNS,
    ACCEPTED_METRICS,
    REJECTED_METRICS,
    compare_multisets,
)


MONTH = "2024-01"

RAW_RELATIVE_PATH = (
    Path("data/bronze/tlc/yellow_tripdata_2024_raw")
    / f"yellow_tripdata_{MONTH}.parquet"
)

SPARK_OUTPUT_ROOT = (
    ROOT
    / "data/silver/tlc/"
    / "yellow_trips_2024_spark_incremental_v1"
)

REPORT_ROOT = ROOT / "reports/spark/performance"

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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def parquet_row_count(path: Path) -> int:
    files = sorted(path.rglob("*.parquet"))

    if not files:
        raise RuntimeError(
            f"No Parquet files found under {path}"
        )

    return sum(
        pq.ParquetFile(file).metadata.num_rows
        for file in files
    )


def parquet_size_bytes(path: Path) -> int:
    return sum(
        file.stat().st_size
        for file in path.rglob("*.parquet")
    )


def physical_plan(df) -> str:
    return str(
        df._jdf.queryExecution()
        .executedPlan()
        .toString()
    )


def write_case(
    spark,
    scratch_root: Path,
    mode: str,
    iteration: int,
    source_path: Path,
    source_relative: str,
):
    case_name = f"{mode}_{iteration:02d}"
    case_root = scratch_root / case_name

    accepted_path = case_root / "accepted"
    rejected_path = case_root / "rejected"

    if case_root.exists():
        raise FileExistsError(case_root)

    case_root.mkdir(parents=True)

    aligned_df = None
    persisted = False

    started = time.perf_counter()

    try:
        source_df = spark.read.parquet(str(source_path))
        aligned_df = align_optional_columns(source_df)

        storage_level = None

        if mode == "cached":
            aligned_df.persist(StorageLevel.MEMORY_AND_DISK)
            persisted = True

            storage_level = {
                "memory": aligned_df.storageLevel.useMemory,
                "disk": aligned_df.storageLevel.useDisk,
            }

        accepted_df, rejected_df = transform_tlc_trips(
            aligned_df,
            source_file=source_relative,
            source_month=MONTH,
        )

        accepted_plan = physical_plan(accepted_df)

        (
            accepted_df.write
            .mode("errorifexists")
            .option("compression", "snappy")
            .parquet(str(accepted_path))
        )

        # The accepted write has materialized the shared cache.
        # Inspect rejected lineage before triggering its write.
        rejected_plan = physical_plan(rejected_df)

        (
            rejected_df.write
            .mode("errorifexists")
            .option("compression", "snappy")
            .parquet(str(rejected_path))
        )

    finally:
        if persisted and aligned_df is not None:
            aligned_df.unpersist(blocking=True)

    elapsed_seconds = time.perf_counter() - started

    accepted_count = parquet_row_count(accepted_path)
    rejected_count = parquet_row_count(rejected_path)

    return {
        "case": case_name,
        "mode": mode,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "accepted_records": accepted_count,
        "rejected_records": rejected_count,
        "total_records": accepted_count + rejected_count,
        "accepted_bytes": parquet_size_bytes(accepted_path),
        "rejected_bytes": parquet_size_bytes(rejected_path),
        "storage_level": storage_level,
        "accepted_plan": {
            "contains_parquet_scan": "Scan parquet" in accepted_plan,
            "contains_in_memory_scan": (
                "InMemoryTableScan" in accepted_plan
            ),
        },
        "rejected_plan": {
            "contains_parquet_scan": "Scan parquet" in rejected_plan,
            "contains_in_memory_scan": (
                "InMemoryTableScan" in rejected_plan
            ),
        },
        "accepted_path": str(accepted_path),
        "rejected_path": str(rejected_path),
        "rejected_plan_excerpt": rejected_plan[:12000],
    }


def compare_cached_with_production(
    spark,
    cached_result: dict,
    spark_entry: dict,
):
    candidate_accepted = spark.read.parquet(
        cached_result["accepted_path"]
    )

    candidate_rejected = spark.read.parquet(
        cached_result["rejected_path"]
    )

    reference_accepted_path = (
        ROOT / spark_entry["accepted_path"]
    ).resolve()

    reference_rejected_path = (
        ROOT / spark_entry["rejected_path"]
    ).resolve()

    reference_accepted = spark.read.parquet(
        str(reference_accepted_path)
    )

    reference_rejected = spark.read.parquet(
        str(reference_rejected_path)
    )

    accepted_result = compare_multisets(
        candidate_accepted,
        reference_accepted,
        BASE_COLUMNS + ACCEPTED_DISCRETE_COLUMNS,
        ACCEPTED_METRICS,
        "cached_vs_production_accepted",
    )

    rejected_result = compare_multisets(
        candidate_rejected,
        reference_rejected,
        BASE_COLUMNS + REJECTED_DISCRETE_COLUMNS,
        REJECTED_METRICS,
        "cached_vs_production_rejected",
    )

    return {
        "accepted": accepted_result,
        "rejected": rejected_result,
        "both_partitions_match": (
            accepted_result["multiset_match"]
            and rejected_result["multiset_match"]
        ),
        "reference": {
            "accepted_path": str(reference_accepted_path),
            "rejected_path": str(reference_rejected_path),
        },
    }


def main():
    month = MONTH

    source_path = (ROOT / RAW_RELATIVE_PATH).resolve()
    source_relative = RAW_RELATIVE_PATH.as_posix()

    if not source_path.is_file():
        raise FileNotFoundError(source_path)

    spark_manifest_path = SPARK_OUTPUT_ROOT / "manifest.json"

    if not spark_manifest_path.is_file():
        raise FileNotFoundError(spark_manifest_path)

    spark_manifest = json.loads(
        spark_manifest_path.read_text(encoding="utf-8")
    )

    spark_entry = spark_manifest["files"][month]

    if spark_entry.get("status") != "SUCCESS":
        raise RuntimeError(
            "Production Spark manifest entry is not SUCCESS."
        )

    actual_hash = sha256_file(source_path)

    if actual_hash != spark_entry["source_sha256"]:
        raise RuntimeError(
            "Source checksum does not match production manifest."
        )

    expected_accepted = int(spark_entry["accepted_count"])
    expected_rejected = int(spark_entry["rejected_count"])
    expected_input = expected_accepted + expected_rejected

    required_environment = (
        "SPARK_HOME",
        "HADOOP_HOME",
        "SPARK_LOCAL_DIRS",
    )

    for name in required_environment:
        if not os.environ.get(name):
            raise RuntimeError(
                f"Missing environment variable: {name}"
            )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S")

    scratch_root = (
        ROOT
        / "temp/spark/cache_benchmark"
        / f"{month}_{timestamp}"
    )

    if scratch_root.exists():
        raise FileExistsError(scratch_root)

    scratch_root.mkdir(parents=True)

    spark = None
    runs = []
    parity = None

    try:
        spark = (
            SparkSession.builder
            .master("local[2]")
            .appName("NYC-TLC-Source-Cache-Benchmark")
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
            .config("spark.sql.shuffle.partitions", "8")
            .config("spark.sql.adaptive.enabled", "true")
            .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
            .config("spark.eventLog.enabled", "false")
            .getOrCreate()
        )

        spark.sparkContext.setLogLevel("WARN")

        print("Spark:", spark.version)
        print("Mode: local[2]")
        print("Month:", month)
        print("Source SHA-256:", actual_hash)
        print("Expected input:", expected_input)
        print("Expected accepted:", expected_accepted)
        print("Expected rejected:", expected_rejected)
        print("Scratch:", scratch_root)

        # ABBA order reduces, but does not eliminate, warm-up bias.
        schedule = [
            ("baseline", 1),
            ("cached", 1),
            ("cached", 2),
            ("baseline", 2),
        ]

        for mode, iteration in schedule:
            print(
                f"\nStarting benchmark: {mode} "
                f"iteration {iteration}"
            )

            result = write_case(
                spark=spark,
                scratch_root=scratch_root,
                mode=mode,
                iteration=iteration,
                source_path=source_path,
                source_relative=source_relative,
            )

            count_check = (
                result["accepted_records"] == expected_accepted
                and result["rejected_records"] == expected_rejected
                and result["total_records"] == expected_input
            )

            result["manifest_counts_match"] = count_check
            runs.append(result)

            print("Elapsed:", result["elapsed_seconds"], "seconds")
            print("Accepted:", result["accepted_records"])
            print("Rejected:", result["rejected_records"])
            print("Total:", result["total_records"])
            print("Manifest counts match:", count_check)
            print("Accepted plan:", result["accepted_plan"])
            print("Rejected plan:", result["rejected_plan"])

        cached_runs = [
            item for item in runs
            if item["mode"] == "cached"
        ]

        baseline_runs = [
            item for item in runs
            if item["mode"] == "baseline"
        ]

        baseline_median = statistics.median(
            item["elapsed_seconds"]
            for item in baseline_runs
        )

        cached_median = statistics.median(
            item["elapsed_seconds"]
            for item in cached_runs
        )

        cache_reuse_confirmed = all(
            item["rejected_plan"]["contains_in_memory_scan"]
            for item in cached_runs
        )

        final_cached = cached_runs[-1]

        print("\nComparing cached output with production Spark output...")

        parity = compare_cached_with_production(
            spark,
            final_cached,
            spark_entry,
        )

    finally:
        if spark is not None:
            spark.stop()

    all_counts_match = all(
        item["manifest_counts_match"]
        for item in runs
    )

    baseline_median = statistics.median(
        item["elapsed_seconds"]
        for item in runs
        if item["mode"] == "baseline"
    )

    cached_median = statistics.median(
        item["elapsed_seconds"]
        for item in runs
        if item["mode"] == "cached"
    )

    improvement_pct = (
        (baseline_median - cached_median)
        / baseline_median * 100
        if baseline_median > 0
        else None
    )

    cache_reuse_confirmed = all(
        item["rejected_plan"]["contains_in_memory_scan"]
        for item in runs
        if item["mode"] == "cached"
    )

    parity_passed = bool(
        parity
        and parity["both_partitions_match"]
    )

    correctness_passed = (
        all_counts_match
        and cache_reuse_confirmed
        and parity_passed
    )

    report = {
        "status": "PASS" if correctness_passed else "FAIL",
        "benchmark_type": (
            "January single-month source DataFrame cache benchmark"
        ),
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "spark_version": "4.1.4",
        "execution_mode": "local[2]",
        "month": month,
        "source_path": str(source_path),
        "source_sha256": actual_hash,
        "expected_counts": {
            "input": expected_input,
            "accepted": expected_accepted,
            "rejected": expected_rejected,
        },
        "schedule": [
            "baseline_01",
            "cached_01",
            "cached_02",
            "baseline_02",
        ],
        "runs": runs,
        "timing_comparison": {
            "baseline_median_seconds": round(
                baseline_median, 3
            ),
            "cached_median_seconds": round(
                cached_median, 3
            ),
            "improvement_percent": (
                round(improvement_pct, 2)
                if improvement_pct is not None
                else None
            ),
            "cached_faster": (
                cached_median < baseline_median
            ),
        },
        "validation": {
            "all_manifest_counts_match": all_counts_match,
            "cached_rejected_plan_uses_memory_cache": (
                cache_reuse_confirmed
            ),
            "cached_outputs_match_production": parity_passed,
        },
        "production_parity": parity,
        "recommend_adoption": (
            correctness_passed
            and cached_median < baseline_median
        ),
        "scratch_output_root": str(scratch_root),
        "limitations": [
            "Single-month benchmark; annual performance is not established.",
            "ABBA execution order reduces but does not eliminate warm-up bias.",
            "Cache storage may use both memory and local disk.",
            "Benchmark timing excludes Spark session startup but includes "
            "source read, transformation, both writes and cache cleanup.",
            "Production output directories are not modified.",
        ],
    }

    REPORT_ROOT.mkdir(parents=True, exist_ok=True)

    report_path = (
        REPORT_ROOT
        / f"source_cache_benchmark_{timestamp}.json"
    )

    temporary_path = report_path.with_suffix(".json.tmp")

    try:
        with temporary_path.open("w", encoding="utf-8") as stream:
            json.dump(
                report,
                stream,
                indent=2,
                ensure_ascii=False,
                default=str,
            )
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(temporary_path, report_path)

    finally:
        temporary_path.unlink(missing_ok=True)

    print("\n=== BENCHMARK SUMMARY ===")
    print("Baseline median:", baseline_median)
    print("Cached median:", cached_median)
    print("Improvement (%):", improvement_pct)
    print("Cache reuse confirmed:", cache_reuse_confirmed)
    print("Output parity:", parity_passed)
    print("Recommend adoption:", report["recommend_adoption"])
    print("Validation status:", report["status"])
    print("Evidence report:", report_path)
    print("Scratch outputs:", scratch_root)


if __name__ == "__main__":
    main()