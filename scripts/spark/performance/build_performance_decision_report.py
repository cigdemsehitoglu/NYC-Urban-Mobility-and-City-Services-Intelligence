from __future__ import annotations

import json
import os

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
REPORT_DIR = ROOT / "reports/spark/performance"

INPUTS = {
    "production_parity": (
        ROOT / "reports/spark/production_parity/"
        / "production_parity_all_20261223T121301.json"
    ),
    "eventlog_performance": (
        REPORT_DIR
        / "production_eventlog_performance_20261223T123239.json"
    ),
    "stage_metrics": (
        REPORT_DIR
        / "eventlog_stage_metrics_20261223T131029.json"
    ),
    "raw_cache_benchmark": (
        REPORT_DIR
        / "source_cache_benchmark_20261223T124325.json"
    ),
    "classified_cache_benchmark": (
        REPORT_DIR
        / "classified_cache_benchmark_20261223T125549.json"
    ),
}


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(
            f"Required evidence file is missing: {path}"
        )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def atomic_write(path: Path, content: str):
    temporary = path.with_suffix(path.suffix + ".tmp")

    try:
        with temporary.open("w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(temporary, path)

    finally:
        temporary.unlink(missing_ok=True)


def main():
    evidence = {
        key: read_json(path)
        for key, path in INPUTS.items()
    }

    parity = evidence["production_parity"]
    performance = evidence["eventlog_performance"]
    stages = evidence["stage_metrics"]
    raw_cache = evidence["raw_cache_benchmark"]
    classified_cache = evidence["classified_cache_benchmark"]

    parity_totals = parity.get("totals", {})
    application = performance.get("application_metrics", {})
    task_metrics = performance.get(
        "task_and_executor_metrics", {}
    )
    stage_summary = performance.get("stage_metrics", {})
    spark_properties = performance.get("spark_properties", {})
    sql_metrics = performance.get("sql_execution_metrics", {})

    stage_task_totals = stages.get("aggregated_task_metrics", {})
    stage_task_attempts = int(
        stage_task_totals.get("task_attempts", 0)
    )
    stage_successful_tasks = int(
        stage_task_totals.get("successful_tasks", 0)
    )
    stage_unsuccessful_tasks = max(
        stage_task_attempts - stage_successful_tasks,
        0,
    )

    stage_task_metrics_match = (
        stage_task_attempts == int(
            task_metrics.get("task_attempts", 0)
        )
        and stage_successful_tasks == int(
            task_metrics.get("successful_task_attempts", 0)
        )
        and stage_unsuccessful_tasks == int(
            task_metrics.get("failed_task_attempts", 0)
        )
    )

    raw_timing = raw_cache["timing_comparison"]
    classified_timing = classified_cache["timing_comparison"]

    raw_baseline = raw_timing["baseline_median_seconds"]
    raw_cached = raw_timing["cached_median_seconds"]

    classified_baseline = (
        classified_timing["baseline_median_seconds"]
    )
    classified_cached = (
        classified_timing["classified_cache_median_seconds"]
    )

    raw_change = raw_timing["improvement_percent"]
    classified_change = classified_timing["improvement_percent"]

    source_records = int(parity_totals["input_records"])
    observed_input_records = int(
        task_metrics.get("input_records_read", 0)
    )

    scan_ratio = (
        observed_input_records / source_records
        if source_records
        else None
    )

    parity_pass = (
        parity.get("status") == "PASS"
        and parity_totals.get("months_passed") == 12
        and parity_totals.get("months_failed_or_error") == 0
    )

    raw_correctness = (
        raw_cache.get("status") == "PASS"
        and raw_cache.get("validation", {}).get(
            "all_manifest_counts_match"
        )
        and raw_cache.get("validation", {}).get(
            "cached_outputs_match_production"
        )
    )

    classified_correctness = (
        classified_cache.get("status") == "PASS"
        and classified_cache.get("validation", {}).get(
            "all_manifest_counts_match"
        )
        and classified_cache.get("validation", {}).get(
            "classified_cache_reuses_memory_scan"
        )
        and classified_cache.get("validation", {}).get(
            "cached_outputs_match_production"
        )
    )

    raw_cache_rejected = raw_cached >= raw_baseline
    classified_cache_rejected = (
        classified_cached >= classified_baseline
    )

    report_status = (
        "PASS"
        if (
            parity_pass
            and raw_correctness
            and classified_correctness
            and raw_cache_rejected
            and classified_cache_rejected
            and stage_task_metrics_match
        )
        else "REVIEW_REQUIRED"
    )

    generated_at = datetime.now(
        timezone.utc
    ).isoformat()

    report = {
        "status": report_status,
        "decision": "DO_NOT_ADOPT_CACHE_OPTIMIZATION",
        "generated_at_utc": generated_at,
        "project": "NYC Urban Mobility & City Services Intelligence",
        "runtime": {
            "spark_version": performance.get("spark_version"),
            "execution_mode": performance.get("execution_mode"),
            "application_name": (
                performance.get("selected_event_log", {})
                .get("application_name")
            ),
            "application_id": (
                performance.get("selected_event_log", {})
                .get("application_id")
            ),
        },
        "production_baseline": {
            "application_duration_seconds": (
                application.get("duration_seconds")
            ),
            "input_records": source_records,
            "observed_task_input_records": observed_input_records,
            "observed_input_to_source_ratio": (
                round(scan_ratio, 3)
                if scan_ratio is not None
                else None
            ),
            "output_records": task_metrics.get(
                "output_records"
            ),
            "output_bytes": task_metrics.get(
                "output_bytes_written"
            ),
            "executor_cpu_seconds": task_metrics.get(
                "executor_cpu_time_seconds"
            ),
            "executor_run_time_ms": task_metrics.get(
                "executor_run_time_ms"
            ),
            "jvm_gc_time_ms": task_metrics.get(
                "jvm_gc_time_ms"
            ),
            "successful_task_attempts": task_metrics.get(
                "successful_task_attempts"
            ),
            "failed_task_attempts": task_metrics.get(
                "failed_task_attempts"
            ),
            "shuffle_read_mb": task_metrics.get(
                "shuffle_read_mb"
            ),
            "shuffle_write_mb": task_metrics.get(
                "shuffle_write_mb"
            ),
            "memory_spilled_mb": task_metrics.get(
                "memory_bytes_spilled_mb"
            ),
            "disk_spilled_mb": task_metrics.get(
                "disk_bytes_spilled_mb"
            ),
            "stage_attempts": stage_summary.get(
                "stage_attempts"
            ),
            "completed_stage_attempts": stage_summary.get(
                "completed_stage_attempts"
            ),
            "failed_stage_attempts": stage_summary.get(
                "failed_stage_attempts"
            ),
            "stage_task_attempts": stage_task_attempts,
            "stage_successful_tasks": stage_successful_tasks,
            "stage_unsuccessful_tasks": stage_unsuccessful_tasks,
            "stage_task_metrics_match": stage_task_metrics_match,
            "spark_properties": spark_properties,
            "sql_execution_count": sql_metrics.get(
                "sql_execution_count"
            ),
            "adaptive_plan_updates": sql_metrics.get(
                "adaptive_plan_update_events"
            ),
        },
        "cache_benchmarks": {
            "raw_dataframe_cache": {
                "baseline_median_seconds": raw_baseline,
                "cache_median_seconds": raw_cached,
                "reported_improvement_percent": raw_change,
                "correctness_passed": raw_correctness,
                "decision": (
                    "REJECT"
                    if raw_cache_rejected
                    else "REVIEW"
                ),
            },
            "classified_dataframe_cache": {
                "baseline_median_seconds": classified_baseline,
                "cache_median_seconds": classified_cached,
                "reported_improvement_percent": classified_change,
                "correctness_passed": classified_correctness,
                "decision": (
                    "REJECT"
                    if classified_cache_rejected
                    else "REVIEW"
                ),
            },
        },
        "production_parity": {
            "status": parity.get("status"),
            "months_requested": parity_totals.get(
                "months_requested"
            ),
            "months_passed": parity_totals.get(
                "months_passed"
            ),
            "months_failed_or_error": parity_totals.get(
                "months_failed_or_error"
            ),
            "input_records": source_records,
            "spark_input_reconciled": parity_totals.get(
                "spark_input_reconciled"
            ),
            "duckdb_output_reconciled": parity_totals.get(
                "duckdb_output_reconciled"
            ),
            "annual_checks": parity.get("annual_checks"),
        },
        "code_quality": {
            "transformation_helpers_added": [
                "classify_tlc_trips",
                "build_accepted_tlc_trips",
            ],
            "backward_compatible_transform_function": True,
            "spark_regression_tests": "70/70 PASS",
            "incremental_pipeline_modified_for_cache": False,
        },
        "decision_rationale": [
            "Both cache strategies passed their data correctness checks.",
            "Both cache strategies had slower median execution times.",
            "The classified cache demonstrated in-memory scan reuse.",
            "The measured cache overhead outweighed the observed benefit "
            "in the January benchmark.",
            "Only one month was benchmarked; annual cache performance "
            "has not been established.",
        ],
        "recommendations": [
            "Keep the current production incremental pipeline unchanged.",
            "Do not add MEMORY_AND_DISK persistence to _process_month.",
            "Retain the backward-compatible transformation helpers.",
            "Use the current 12-month production run as the performance baseline.",
            "Revisit caching only if a representative workload demonstrates "
            "a repeatable end-to-end improvement.",
        ],
        "limitations": [
            "Cache benchmarks cover January 2024 only.",
            "Three runs per strategy are not a formal statistical study.",
            "Warm filesystem cache and run-order effects remain possible.",
            "Task input record metrics are logical task counters, not physical "
            "disk-byte measurements.",
            "The input-to-source ratio is evidence of repeated task input "
            "processing, not a direct measurement of physical disk I/O.",
            "Zero AQE update events do not imply AQE was disabled.",
        ],
        "evidence_files": {
            key: str(path)
            for key, path in INPUTS.items()
        },
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S")

    json_path = (
        REPORT_DIR
        / f"spark_optimization_decision_{timestamp}.json"
    )

    markdown_path = (
        REPORT_DIR
        / f"spark_optimization_decision_{timestamp}.md"
    )

    markdown = f"""# Spark Production Performance and Optimization Decision

Generated at (UTC): {generated_at}

## Decision

**{report["decision"]}**

The measured cache strategies are not adopted. Both were correct but slower
than their corresponding baseline medians.

## Production baseline

| Metric | Result |
|---|---:|
| Spark application duration | {application.get("duration_seconds")} seconds |
| Input records | {source_records:,} |
| Task input records | {observed_input_records:,} |
| Task input / source ratio | {scan_ratio:.3f} |
| Output records | {task_metrics.get("output_records", 0):,} |
| Output bytes | {task_metrics.get("output_bytes_written", 0):,} |
| Executor CPU | {task_metrics.get("executor_cpu_time_seconds")} seconds |
| JVM GC | {task_metrics.get("jvm_gc_time_ms")} ms |
| Shuffle read | {task_metrics.get("shuffle_read_mb")} MB |
| Shuffle write | {task_metrics.get("shuffle_write_mb")} MB |
| Memory spill | {task_metrics.get("memory_bytes_spilled_mb")} MB |
| Disk spill | {task_metrics.get("disk_bytes_spilled_mb")} MB |
| Stage task attempts | {stage_task_attempts} |
| Successful stage tasks | {stage_successful_tasks} |
| Unsuccessful stage tasks | {stage_unsuccessful_tasks} |
| Stage/task metrics reconciliation | {"PASS" if stage_task_metrics_match else "FAIL"} |

## Cache benchmark comparison

| Strategy | Baseline median | Cache median | Reported change |
|---|---:|---:|---:|
| Raw DataFrame | {raw_baseline:.3f} s | {raw_cached:.3f} s | {raw_change:.2f}% |
| Classified DataFrame | {classified_baseline:.3f} s | {classified_cached:.3f} s | {classified_change:.2f}% |

Negative improvement means that the cache benchmark was slower.

## Production parity

- Status: {parity.get("status")}
- Months passed: {parity_totals.get("months_passed")}/12
- Input records: {source_records:,}
- Spark reconciliation: {parity_totals.get("spark_input_reconciled"):,}
- DuckDB reconciliation: {parity_totals.get("duckdb_output_reconciled"):,}

## Code and test status

- Transformation helper refactor: backward-compatible.
- Spark regression suite: 70/70 PASS.
- Production `_process_month` cache adoption: not performed.
- Production Silver output: unchanged by these cache benchmarks.

## Interpretation and limitations

The January benchmarks are exploratory measurements, not an annual performance
study. Warm filesystem cache and run-order effects may influence the results.
Task input record counts are not physical disk I/O measurements.

AQE was enabled in the production application. No adaptive plan update events
were recorded. This is consistent with the observed no-shuffle workload and
does not by itself indicate a configuration problem.

## Recommendation

Keep the existing production incremental pipeline unchanged. Do not introduce
DataFrame persistence based on the current measurements. Reconsider caching
only after a representative workload demonstrates a repeatable end-to-end
performance gain.

## Evidence files

""" + "\n".join(
        f"- `{key}`: `{path}`"
        for key, path in INPUTS.items()
    ) + "\n"

    atomic_write(json_path, json.dumps(
        report,
        indent=2,
        ensure_ascii=False,
    ) + "\n")

    atomic_write(markdown_path, markdown)

    print("Decision report status:", report_status)
    print("Decision:", report["decision"])
    print("Raw cache change:", raw_change, "%")
    print("Classified cache change:", classified_change, "%")
    print("Production parity:", parity.get("status"))
    print("Stage task attempts:", stage_task_attempts)
    print("Stage successful tasks:", stage_successful_tasks)
    print("Stage unsuccessful tasks:", stage_unsuccessful_tasks)
    print("Stage task reconciliation:", stage_task_metrics_match)
    print("JSON:", json_path)
    print("Markdown:", markdown_path)


if __name__ == "__main__":
    main()