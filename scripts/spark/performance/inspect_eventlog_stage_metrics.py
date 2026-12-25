from __future__ import annotations

import json
import os

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import SparkSession

from scripts.spark.performance.analyze_production_eventlog import (
    read_zstd_event_log,
)


EVENT_LOG = Path(
    r"D:\NYC_Mobility_Deequ_Cluster\event-logs"
    r"\eventlog_v2_local-1798024131721"
    r"\events_1_local-1798024131721.zstd"
)


def integer(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def event_name(event):
    return str(event.get("Event", "")).rsplit(".", 1)[-1]


def add_metrics(target, event):
    task = event.get("Task Info") or {}
    metrics = event.get("Task Metrics") or {}

    input_metrics = metrics.get("Input Metrics") or {}
    output_metrics = metrics.get("Output Metrics") or {}
    shuffle_read = metrics.get("Shuffle Read Metrics") or {}
    shuffle_write = metrics.get("Shuffle Write Metrics") or {}

    target["task_attempts"] += 1

    # Task Info may not contain a Successful flag in Spark event logs.
    # In that case, derive success from Task End Reason.
    successful = task.get("Successful")

    if successful is None:
        end_reason = event.get("Task End Reason") or {}
        successful = (
            isinstance(end_reason, dict)
            and end_reason.get("Reason") == "Success"
        )

    if successful:
        target["successful_tasks"] += 1
    else:
        target["unsuccessful_tasks"] += 1

    target["input_records"] += integer(
        input_metrics.get("Records Read")
    )
    target["input_bytes"] += integer(
        input_metrics.get("Bytes Read")
    )

    target["output_records"] += integer(
        output_metrics.get("Records Written")
    )
    target["output_bytes"] += integer(
        output_metrics.get("Bytes Written")
    )

    target["executor_run_time_ms"] += integer(
        metrics.get("Executor Run Time")
    )
    target["executor_cpu_time_ns"] += integer(
        metrics.get("Executor CPU Time")
    )
    target["jvm_gc_time_ms"] += integer(
        metrics.get("JVM GC Time")
    )

    target["shuffle_read_bytes"] += (
        integer(shuffle_read.get("Remote Bytes Read"))
        + integer(shuffle_read.get("Local Bytes Read"))
    )
    target["shuffle_read_records"] += integer(
        shuffle_read.get("Total Records Read")
    )
    target["shuffle_write_bytes"] += integer(
        shuffle_write.get("Shuffle Bytes Written")
    )
    target["shuffle_write_records"] += integer(
        shuffle_write.get("Shuffle Records Written")
    )

    target["memory_spilled_bytes"] += integer(
        metrics.get("Memory Bytes Spilled")
    )
    target["disk_spilled_bytes"] += integer(
        metrics.get("Disk Bytes Spilled")
    )


def main():
    if not EVENT_LOG.is_file():
        raise FileNotFoundError(EVENT_LOG)

    for name in (
        "SPARK_HOME",
        "HADOOP_HOME",
        "SPARK_LOCAL_DIRS",
    ):
        if not os.environ.get(name):
            raise RuntimeError(
                f"Missing environment variable: {name}"
            )

    spark = (
        SparkSession.builder
        .master("local[2]")
        .appName("NYC-TLC-EventLog-Stage-Inspection")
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
        .config("spark.eventLog.enabled", "false")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("ERROR")

    try:
        events, malformed = read_zstd_event_log(
            spark,
            EVENT_LOG,
        )
    finally:
        spark.stop()

    print("Event log:", EVENT_LOG)
    print("Total events:", len(events))
    print("Malformed lines:", malformed)

    stages = {}
    jobs = {}
    sql_events = []
    total_metrics = defaultdict(int)

    for event in events:
        name = event_name(event)

        if name == "SparkListenerStageSubmitted":
            info = event.get("Stage Info") or {}

            stage_id = integer(info.get("Stage ID"))
            attempt = integer(info.get("Stage Attempt ID"))
            key = (stage_id, attempt)

            stage = stages.setdefault(
                key,
                {
                    "stage_id": stage_id,
                    "attempt": attempt,
                    "name": info.get("Stage Name"),
                    "number_of_tasks": integer(
                        info.get("Number of Tasks")
                    ),
                    "submission_time_ms": integer(
                        info.get("Submission Time")
                    ),
                    "completion_time_ms": None,
                    "failure_reason": None,
                    "metrics": defaultdict(int),
                },
            )

            stage["name"] = info.get("Stage Name")
            stage["number_of_tasks"] = integer(
                info.get("Number of Tasks")
            )

        elif name == "SparkListenerStageCompleted":
            info = event.get("Stage Info") or {}

            key = (
                integer(info.get("Stage ID")),
                integer(info.get("Stage Attempt ID")),
            )

            stage = stages.setdefault(
                key,
                {
                    "stage_id": key[0],
                    "attempt": key[1],
                    "metrics": defaultdict(int),
                },
            )

            stage["completion_time_ms"] = integer(
                info.get("Completion Time")
            )
            stage["failure_reason"] = info.get("Failure Reason")

            if info.get("Stage Name"):
                stage["name"] = info["Stage Name"]

            if info.get("Number of Tasks") is not None:
                stage["number_of_tasks"] = integer(
                    info["Number of Tasks"]
                )

        elif name == "SparkListenerTaskEnd":
            task_info = event.get("Task Info") or {}

            stage_id = integer(event.get("Stage ID"))
            attempt = integer(event.get("Stage Attempt ID"))
            key = (stage_id, attempt)

            stage = stages.setdefault(
                key,
                {
                    "stage_id": stage_id,
                    "attempt": attempt,
                    "name": None,
                    "number_of_tasks": None,
                    "submission_time_ms": None,
                    "completion_time_ms": None,
                    "failure_reason": None,
                    "metrics": defaultdict(int),
                },
            )

            add_metrics(stage["metrics"], event)
            add_metrics(total_metrics, event)

        elif name == "SparkListenerJobStart":
            job_id = integer(event.get("Job ID"))

            stage_ids = [
                integer(item.get("Stage ID"))
                for item in event.get("Stage Infos", [])
            ]

            jobs[job_id] = {
                "job_id": job_id,
                "stage_ids": stage_ids,
                "submission_time_ms": integer(
                    event.get("Submission Time")
                ),
                "completion_time_ms": None,
                "result": None,
            }

        elif name == "SparkListenerJobEnd":
            job_id = integer(event.get("Job ID"))

            job = jobs.setdefault(
                job_id,
                {"job_id": job_id, "stage_ids": []},
            )

            job["completion_time_ms"] = integer(
                event.get("Completion Time")
            )

            result = event.get("Job Result") or {}
            job["result"] = result.get("Result", str(result))

        elif name.startswith("SparkListenerSQL"):
            sql_events.append(event)

    print("\n=== JOB TO STAGE MAPPING ===")

    for job_id in sorted(jobs):
        job = jobs[job_id]

        print(
            "Job:",
            job_id,
            "| Stages:",
            job.get("stage_ids"),
            "| Result:",
            job.get("result"),
        )

    stage_results = []

    print("\n=== STAGE-LEVEL TASK METRICS ===")

    for key in sorted(stages):
        stage = stages[key]
        metrics = dict(stage.get("metrics", {}))

        start = stage.get("submission_time_ms")
        end = stage.get("completion_time_ms")

        duration = (
            end - start
            if start and end is not None and end >= start
            else None
        )

        result = {
            "stage_id": stage["stage_id"],
            "attempt": stage["attempt"],
            "name": stage.get("name"),
            "expected_tasks": stage.get("number_of_tasks"),
            "duration_ms": duration,
            "status": (
                "FAILED"
                if stage.get("failure_reason")
                else (
                    "COMPLETED"
                    if end is not None
                    else "INCOMPLETE"
                )
            ),
            "failure_reason": stage.get("failure_reason"),
            "metrics": metrics,
        }

        stage_results.append(result)

        print(
            f"Stage {result['stage_id']} "
            f"Attempt {result['attempt']} | "
            f"{result['status']} | "
            f"Duration={duration} ms | "
            f"Tasks={metrics.get('task_attempts', 0)} | "
            f"Input records={metrics.get('input_records', 0):,} | "
            f"Input MB={metrics.get('input_bytes', 0) / 1048576:.3f} | "
            f"Output records={metrics.get('output_records', 0):,} | "
            f"Output MB={metrics.get('output_bytes', 0) / 1048576:.3f} | "
            f"Shuffle read={metrics.get('shuffle_read_bytes', 0)} | "
            f"Shuffle write={metrics.get('shuffle_write_bytes', 0)}"
        )

    print("\n=== AGGREGATED TASK METRICS ===")

    for key, value in sorted(total_metrics.items()):
        print(f"{key}: {value}")

    print("\n=== SQL EXECUTION EVENT PAYLOADS ===")

    sql_start_count = 0
    adaptive_update_count = 0

    for event in sql_events:
        name = event_name(event)

        if name == "SparkListenerSQLAdaptiveExecutionUpdate":
            adaptive_update_count += 1

        if name != "SparkListenerSQLExecutionStart":
            continue

        sql_start_count += 1

        if sql_start_count > 3:
            continue

        print(f"\n--- SQL START SAMPLE {sql_start_count} ---")
        print("Keys:", sorted(event.keys()))

        for field in (
            "executionId",
            "description",
            "details",
            "physicalPlanDescription",
            "sparkPlanInfo",
            "modifiedConfigs",
            "time",
        ):
            value = event.get(field)

            if value is None:
                continue

            rendered = json.dumps(
                value,
                ensure_ascii=False,
                default=str,
            )

            print(f"\n{field}:")
            print(rendered[:6000])

    print("\nSQL start events:", sql_start_count)
    print("Adaptive execution update events:", adaptive_update_count)

    report = {
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "event_log": str(EVENT_LOG),
        "event_count": len(events),
        "malformed_lines": malformed,
        "job_count": len(jobs),
        "stage_attempt_count": len(stage_results),
        "stages": stage_results,
        "aggregated_task_metrics": dict(total_metrics),
        "sql_start_events": sql_start_count,
        "adaptive_execution_update_events": adaptive_update_count,
    }

    output_dir = (
        Path(__file__).resolve().parents[3]
        / "reports/spark/performance"
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S")

    report_path = (
        output_dir
        / f"eventlog_stage_metrics_{timestamp}.json"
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

    print("\nEvidence report:", report_path)
    print("STAGE METRIC INSPECTION: COMPLETE")


if __name__ == "__main__":
    main()