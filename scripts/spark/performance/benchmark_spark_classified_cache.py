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
from pyspark.sql import functions as F

from scripts.spark.incremental_pipeline import align_optional_columns
from scripts.spark.transformations import (
    classify_tlc_trips,
    build_accepted_tlc_trips,
    transform_tlc_trips,
)

from scripts.spark.validation.compare_duckdb_spark import (
    ACCEPTED_DISCRETE_COLUMNS,
    REJECTED_DISCRETE_COLUMNS,
    ACCEPTED_METRICS,
    REJECTED_METRICS,
    compare_multisets,
)


MONTH = "2024-01"

SOURCE_RELATIVE = (
    Path("data/bronze/tlc/yellow_tripdata_2024_raw")
    / f"yellow_tripdata_{MONTH}.parquet"
)

SPARK_ROOT = (
    ROOT
    / "data/silver/tlc/"
    / "yellow_trips_2024_spark_incremental_v1"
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


def parquet_size(path: Path) -> int:
    return sum(
        item.stat().st_size
        for item in path.rglob("*.parquet")
    )


def get_physical_plan(df) -> str:
    return str(
        df._jdf.queryExecution()
        .executedPlan()
        .toString()
    )


def inspect_cache_plan(plan: str) -> dict:
    return {
        "contains_in_memory_table_scan": (
            "InMemoryTableScan" in plan
        ),
        "contains_parquet_scan": (
            "Scan parquet" in plan
        ),
        "contains_filter": (
            "Filter" in plan
        ),
    }


def run_case(
    spark,
    scratch_root: Path,
    source_path: Path,
    source_relative: str,
    mode: str,
    iteration: int,
    expected_accepted: int,
    expected_rejected: int,
):
    case_name = f"{mode}_{iteration:02d}"
    case_root = scratch_root / case_name

    accepted_path = case_root / "accepted"
    rejected_path = case_root / "rejected"

    if case_root.exists():
        raise FileExistsError(case_root)

    case_root.mkdir(parents=True)

    classified_df = None
    persisted = False
    storage_info = None

    accepted_plan = ""
    rejected_plan = ""

    spark.catalog.clearCache()

    started = time.perf_counter()

    try:
        source_df = spark.read.parquet(str(source_path))
        aligned_df = align_optional_columns(source_df)

        if mode == "baseline":
            accepted_df, rejected_df = transform_tlc_trips(
                aligned_df,
                source_file=source_relative,
                source_month=MONTH,
            )

        elif mode == "classified_cache":
            classified_df = classify_tlc_trips(
                aligned_df,
                source_file=source_relative,
                source_month=MONTH,
            )

            classified_df.persist(
                StorageLevel.MEMORY_AND_DISK
            )

            persisted = True

            level = classified_df.storageLevel

            storage_info = {
                "use_memory": bool(level.useMemory),
                "use_disk": bool(level.useDisk),
                "deserialized": bool(level.deserialized),
                "replication": int(level.replication),
            }

            accepted_df = build_accepted_tlc_trips(
                classified_df
            )

            rejected_df = classified_df.filter(
                F.col("reject_reason").isNotNull()
            )

        else:
            raise ValueError(f"Unknown benchmark mode: {mode}")

        accepted_plan = get_physical_plan(accepted_df)

        (
            accepted_df.write
            .mode("errorifexists")
            .option("compression", "snappy")
            .parquet(str(accepted_path))
        )

        # For the cached case, the first write has now materialized
        # the persisted classified DataFrame.
        rejected_plan = get_physical_plan(rejected_df)

        (
            rejected_df.write
            .mode("errorifexists")
            .option("compression", "snappy")
            .parquet(str(rejected_path))
        )

    finally:
        if persisted and classified_df is not None:
            classified_df.unpersist(blocking=True)

        spark.catalog.clearCache()

    elapsed = time.perf_counter() - started

    accepted_count = parquet_row_count(accepted_path)
    rejected_count = parquet_row_count(rejected_path)

    total_count = accepted_count + rejected_count

    counts_match = (
        accepted_count == expected_accepted
        and rejected_count == expected_rejected
        and total_count == expected_accepted + expected_rejected
    )

    return {
        "case": case_name,
        "mode": mode,
        "elapsed_seconds": round(elapsed, 3),
        "accepted_records": accepted_count,
        "rejected_records": rejected_count,
        "total_records": total_count,
        "accepted_bytes": parquet_size(accepted_path),
        "rejected_bytes": parquet_size(rejected_path),
        "manifest_counts_match": counts_match,
        "storage_level": storage_info,
        "accepted_plan": inspect_cache_plan(accepted_plan),
        "rejected_plan": inspect_cache_plan(rejected_plan),
        "accepted_path": str(accepted_path),
        "rejected_path": str(rejected_path),
    }


def compare_with_production(
    spark,
    candidate: dict,
    manifest_entry: dict,
):
    candidate_accepted = spark.read.parquet(
        candidate["accepted_path"]
    )

    candidate_rejected = spark.read.parquet(
        candidate["rejected_path"]
    )

    production_accepted_path = (
        ROOT / manifest_entry["accepted_path"]
    ).resolve()

    production_rejected_path = (
        ROOT / manifest_entry["rejected_path"]
    ).resolve()

    production_accepted = spark.read.parquet(
        str(production_accepted_path)
    )

    production_rejected = spark.read.parquet(
        str(production_rejected_path)
    )

    accepted_result = compare_multisets(
        candidate_accepted,
        production_accepted,
        BASE_COLUMNS + ACCEPTED_DISCRETE_COLUMNS,
        ACCEPTED_METRICS,
        "classified_cache_vs_production_accepted",
    )

    rejected_result = compare_multisets(
        candidate_rejected,
        production_rejected,
        BASE_COLUMNS + REJECTED_DISCRETE_COLUMNS,
        REJECTED_METRICS,
        "classified_cache_vs_production_rejected",
    )

    return {
        "accepted": accepted_result,
        "rejected": rejected_result,
        "both_partitions_match": (
            accepted_result["multiset_match"]
            and rejected_result["multiset_match"]
        ),
    }


def main():
    source_path = (ROOT / SOURCE_RELATIVE).resolve()
    source_relative = SOURCE_RELATIVE.as_posix()

    manifest_path = SPARK_ROOT / "manifest.json"

    if not source_path.is_file():
        raise FileNotFoundError(source_path)

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    entry = manifest["files"][MONTH]

    if entry.get("status") != "SUCCESS":
        raise RuntimeError(
            "Production manifest entry is not SUCCESS."
        )

    source_hash = sha256_file(source_path)

    if source_hash != entry["source_sha256"]:
        raise RuntimeError(
            "Source SHA-256 differs from production manifest."
        )

    expected_accepted = int(entry["accepted_count"])
    expected_rejected = int(entry["rejected_count"])

    expected_input = (
        expected_accepted + expected_rejected
    )

    for name in (
        "SPARK_HOME",
        "HADOOP_HOME",
        "SPARK_LOCAL_DIRS",
    ):
        if not os.environ.get(name):
            raise RuntimeError(
                f"Missing environment variable: {name}"
            )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S")

    scratch_root = (
        ROOT
        / "temp/spark/classified_cache_benchmark"
        / f"{MONTH}_{timestamp}"
    )

    if scratch_root.exists():
        raise FileExistsError(scratch_root)

    scratch_root.mkdir(parents=True)

    spark = None
    runs = []
    parity = None

    schedule = [
        ("baseline", 1),
        ("classified_cache", 1),
        ("classified_cache", 2),
        ("baseline", 2),
        ("baseline", 3),
        ("classified_cache", 3),
    ]

    try:
        spark = (
            SparkSession.builder
            .master("local[2]")
            .appName("NYC-TLC-Classified-Cache-Benchmark")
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
            .config(
                "spark.sql.adaptive.coalescePartitions.enabled",
                "true",
            )
            .config("spark.eventLog.enabled", "false")
            .getOrCreate()
        )

        spark.sparkContext.setLogLevel("WARN")

        print("Spark:", spark.version)
        print("Execution: local[2]")
        print("Month:", MONTH)
        print("Source SHA-256:", source_hash)
        print("Expected input:", expected_input)
        print("Expected accepted:", expected_accepted)
        print("Expected rejected:", expected_rejected)
        print("Schedule:", schedule)
        print("Scratch:", scratch_root)

        for mode, iteration in schedule:
            print(
                f"\n=== {mode.upper()} / ITERATION {iteration} ==="
            )

            result = run_case(
                spark=spark,
                scratch_root=scratch_root,
                source_path=source_path,
                source_relative=source_relative,
                mode=mode,
                iteration=iteration,
                expected_accepted=expected_accepted,
                expected_rejected=expected_rejected,
            )

            runs.append(result)

            print("Elapsed:", result["elapsed_seconds"], "seconds")
            print("Accepted:", result["accepted_records"])
            print("Rejected:", result["rejected_records"])
            print("Counts match:", result["manifest_counts_match"])
            print("Storage:", result["storage_level"])
            print("Accepted plan:", result["accepted_plan"])
            print("Rejected plan:", result["rejected_plan"])

        cache_runs = [
            item for item in runs
            if item["mode"] == "classified_cache"
        ]

        final_cached = cache_runs[-1]

        print("\nComparing cached output with production...")

        parity = compare_with_production(
            spark,
            final_cached,
            entry,
        )

    finally:
        if spark is not None:
            spark.stop()

    baseline_runs = [
        item for item in runs
        if item["mode"] == "baseline"
    ]

    cache_runs = [
        item for item in runs
        if item["mode"] == "classified_cache"
    ]

    baseline_median = statistics.median(
        item["elapsed_seconds"]
        for item in baseline_runs
    )

    cache_median = statistics.median(
        item["elapsed_seconds"]
        for item in cache_runs
    )

    improvement = (
        (baseline_median - cache_median)
        / baseline_median * 100
        if baseline_median > 0
        else None
    )

    counts_match = all(
        item["manifest_counts_match"]
        for item in runs
    )

    cache_reuse = all(
        item["rejected_plan"][
            "contains_in_memory_table_scan"
        ]
        for item in cache_runs
    )

    parity_pass = bool(
        parity and parity["both_partitions_match"]
    )

    correctness_pass = (
        counts_match
        and cache_reuse
        and parity_pass
    )

    report = {
        "status": "PASS" if correctness_pass else "FAIL",
        "benchmark_type": (
            "Classified DataFrame MEMORY_AND_DISK benchmark"
        ),
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "spark_version": "4.1.4",
        "execution_mode": "local[2]",
        "month": MONTH,
        "source_sha256": source_hash,
        "expected_counts": {
            "input": expected_input,
            "accepted": expected_accepted,
            "rejected": expected_rejected,
        },
        "schedule": [
            f"{mode}_{iteration:02d}"
            for mode, iteration in schedule
        ],
        "runs": runs,
        "timing_comparison": {
            "baseline_median_seconds": round(
                baseline_median, 3
            ),
            "classified_cache_median_seconds": round(
                cache_median, 3
            ),
            "improvement_percent": (
                round(improvement, 2)
                if improvement is not None
                else None
            ),
            "cache_faster": cache_median < baseline_median,
        },
        "validation": {
            "all_manifest_counts_match": counts_match,
            "classified_cache_reuses_memory_scan": cache_reuse,
            "cached_outputs_match_production": parity_pass,
        },
        "production_parity": parity,
        "recommend_adoption": (
            correctness_pass
            and cache_median < baseline_median
        ),
        "scratch_output_root": str(scratch_root),
        "limitations": [
            "Single-month benchmark only.",
            "Three runs per strategy; not a formal statistical study.",
            "Warm OS filesystem cache can affect later iterations.",
            "MEMORY_AND_DISK can increase local disk and memory pressure.",
            "Production Silver outputs are never modified.",
        ],
    }

    report_dir = ROOT / "reports/spark/performance"
    report_dir.mkdir(parents=True, exist_ok=True)

    report_path = (
        report_dir
        / f"classified_cache_benchmark_{timestamp}.json"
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

    print("\n=== FINAL BENCHMARK ===")
    print("Baseline median:", baseline_median)
    print("Classified cache median:", cache_median)
    print("Improvement (%):", improvement)
    print("Cache reuse confirmed:", cache_reuse)
    print("Manifest counts match:", counts_match)
    print("Production parity:", parity_pass)
    print("Recommend adoption:", report["recommend_adoption"])
    print("Validation status:", report["status"])
    print("Evidence report:", report_path)
    print("Scratch outputs:", scratch_root)


if __name__ == "__main__":
    main()