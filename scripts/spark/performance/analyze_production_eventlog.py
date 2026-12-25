from __future__ import annotations

import argparse
import json
import os
import statistics

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import SparkSession


TARGET_SPARK_PROPERTIES = {
    "spark.master",
    "spark.app.name",
    "spark.sql.adaptive.enabled",
    "spark.sql.adaptive.coalescePartitions.enabled",
    "spark.sql.shuffle.partitions",
    "spark.serializer",
    "spark.driver.memory",
    "spark.executor.memory",
    "spark.local.dir",
}


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Analyze Spark production event logs."
    )

    parser.add_argument(
        "--event-log-root",
        default=os.environ.get(
            "NYC_SPARK_RUNTIME_EVENT_LOG_DIR",
            r"D:\NYC_Mobility_Deequ_Cluster\event-logs",
        ),
    )

    parser.add_argument(
        "--event-log",
        default=None,
        help="Optional explicit event log file.",
    )

    parser.add_argument(
        "--min-duration-seconds",
        type=int,
        default=90,
    )

    return parser.parse_args()


def safe_int(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def safe_timestamp(value):
    if value is None:
        return None

    try:
        return datetime.fromtimestamp(
            int(value) / 1000,
            tz=timezone.utc,
        ).isoformat()
    except (TypeError, ValueError, OverflowError):
        return None


def read_zstd_event_log(spark, path: Path):
    """
    Read Spark's Zstandard-compressed event log using
    the zstd-jni library bundled with the Spark runtime.
    """

    jvm = spark.sparkContext._jvm

    input_stream = jvm.com.github.luben.zstd.ZstdInputStream(
        jvm.java.io.FileInputStream(str(path))
    )

    reader = jvm.java.io.BufferedReader(
        jvm.java.io.InputStreamReader(
            input_stream,
            "UTF-8",
        )
    )

    events = []
    malformed_lines = 0

    try:
        while True:
            line = reader.readLine()

            if line is None:
                break

            try:
                events.append(json.loads(str(line)))
            except json.JSONDecodeError:
                malformed_lines += 1

    finally:
        reader.close()

    return events, malformed_lines


def extract_application_metadata(events):
    start = None
    end = None
    app_name = None
    app_id = None

    for event in events:
        event_type = event.get("Event")

        if event_type == "SparkListenerApplicationStart":
            start = safe_int(event.get("Timestamp"))
            app_name = event.get("App Name")
            app_id = event.get("App ID")

        elif event_type == "SparkListenerApplicationEnd":
            end = safe_int(event.get("Timestamp"))

    duration = (
        end - start
        if start is not None and end is not None
        else None
    )

    return {
        "application_name": app_name,
        "application_id": app_id,
        "start_timestamp_ms": start,
        "end_timestamp_ms": end,
        "start_utc": safe_timestamp(start),
        "end_utc": safe_timestamp(end),
        "duration_ms": duration,
        "duration_seconds": (
            round(duration / 1000, 3)
            if duration is not None
            else None
        ),
    }


def inspect_event_log(path: Path, events, malformed_lines: int):
    event_counts = Counter(
        event.get("Event", "UNKNOWN")
        for event in events
    )

    application = extract_application_metadata(events)

    return {
        "path": str(path),
        "file_size_bytes": path.stat().st_size,
        "event_count": len(events),
        "malformed_lines": malformed_lines,
        "event_counts": dict(event_counts),
        **application,
        "_events": events,
    }


def get_metric(metrics, section, name):
    section_data = metrics.get(section) or {}
    return safe_int(section_data.get(name))


def summarize_task_metrics(events):
    task_events = [
        event
        for event in events
        if event.get("Event") == "SparkListenerTaskEnd"
    ]

    successful = []
    failed = []

    task_durations = []

    metric_totals = {
        "executor_run_time_ms": 0,
        "executor_cpu_time_ns": 0,
        "executor_deserialize_time_ms": 0,
        "jvm_gc_time_ms": 0,
        "result_serialization_time_ms": 0,
        "memory_bytes_spilled": 0,
        "disk_bytes_spilled": 0,
        "input_bytes_read": 0,
        "input_records_read": 0,
        "output_bytes_written": 0,
        "output_records_written": 0,
        "shuffle_remote_bytes_read": 0,
        "shuffle_local_bytes_read": 0,
        "shuffle_records_read": 0,
        "shuffle_fetch_wait_time_ms": 0,
        "shuffle_bytes_written": 0,
        "shuffle_records_written": 0,
        "shuffle_write_time_ns": 0,
    }

    for event in task_events:
        info = event.get("Task Info") or {}
        metrics = event.get("Task Metrics") or {}
        reason = event.get("Task End Reason") or {}

        is_successful = info.get(
            "Successful",
            reason.get("Reason") == "Success",
        )

        if is_successful:
            successful.append(event)
        else:
            failed.append(event)

        launch = safe_int(info.get("Launch Time"))
        finish = safe_int(info.get("Finish Time"))

        if launch and finish >= launch:
            task_durations.append(finish - launch)

        metric_totals["executor_run_time_ms"] += safe_int(
            metrics.get("Executor Run Time")
        )

        metric_totals["executor_cpu_time_ns"] += safe_int(
            metrics.get("Executor CPU Time")
        )

        metric_totals["executor_deserialize_time_ms"] += safe_int(
            metrics.get("Executor Deserialize Time")
        )

        metric_totals["jvm_gc_time_ms"] += safe_int(
            metrics.get("JVM GC Time")
        )

        metric_totals["result_serialization_time_ms"] += safe_int(
            metrics.get("Result Serialization Time")
        )

        metric_totals["memory_bytes_spilled"] += safe_int(
            metrics.get("Memory Bytes Spilled")
        )

        metric_totals["disk_bytes_spilled"] += safe_int(
            metrics.get("Disk Bytes Spilled")
        )

        metric_totals["input_bytes_read"] += get_metric(
            metrics, "Input Metrics", "Bytes Read"
        )

        metric_totals["input_records_read"] += get_metric(
            metrics, "Input Metrics", "Records Read"
        )

        metric_totals["output_bytes_written"] += get_metric(
            metrics, "Output Metrics", "Bytes Written"
        )

        metric_totals["output_records_written"] += get_metric(
            metrics, "Output Metrics", "Records Written"
        )

        metric_totals["shuffle_remote_bytes_read"] += get_metric(
            metrics, "Shuffle Read Metrics", "Remote Bytes Read"
        )

        metric_totals["shuffle_local_bytes_read"] += get_metric(
            metrics, "Shuffle Read Metrics", "Local Bytes Read"
        )

        metric_totals["shuffle_records_read"] += get_metric(
            metrics, "Shuffle Read Metrics", "Total Records Read"
        )

        metric_totals["shuffle_fetch_wait_time_ms"] += get_metric(
            metrics, "Shuffle Read Metrics", "Fetch Wait Time"
        )

        metric_totals["shuffle_bytes_written"] += get_metric(
            metrics, "Shuffle Write Metrics", "Shuffle Bytes Written"
        )

        metric_totals["shuffle_records_written"] += get_metric(
            metrics, "Shuffle Write Metrics", "Shuffle Records Written"
        )

        metric_totals["shuffle_write_time_ns"] += get_metric(
            metrics, "Shuffle Write Metrics", "Shuffle Write Time"
        )

    metric_totals["executor_cpu_time_seconds"] = round(
        metric_totals["executor_cpu_time_ns"] / 1_000_000_000,
        3,
    )

    metric_totals["shuffle_write_time_ms"] = round(
        metric_totals["shuffle_write_time_ns"] / 1_000_000,
        3,
    )

    metric_totals["memory_bytes_spilled_mb"] = round(
        metric_totals["memory_bytes_spilled"] / (1024 ** 2),
        3,
    )

    metric_totals["disk_bytes_spilled_mb"] = round(
        metric_totals["disk_bytes_spilled"] / (1024 ** 2),
        3,
    )

    metric_totals["input_bytes_read_mb"] = round(
        metric_totals["input_bytes_read"] / (1024 ** 2),
        3,
    )

    metric_totals["output_bytes_written_mb"] = round(
        metric_totals["output_bytes_written"] / (1024 ** 2),
        3,
    )

    metric_totals["shuffle_read_bytes_total"] = (
        metric_totals["shuffle_remote_bytes_read"]
        + metric_totals["shuffle_local_bytes_read"]
    )

    metric_totals["shuffle_read_mb"] = round(
        metric_totals["shuffle_read_bytes_total"] / (1024 ** 2),
        3,
    )

    metric_totals["shuffle_write_mb"] = round(
        metric_totals["shuffle_bytes_written"] / (1024 ** 2),
        3,
    )

    metric_totals["task_attempts"] = len(task_events)
    metric_totals["successful_task_attempts"] = len(successful)
    metric_totals["failed_task_attempts"] = len(failed)

    metric_totals["task_duration_ms"] = {
        "minimum": min(task_durations) if task_durations else None,
        "median": (
            round(statistics.median(task_durations), 3)
            if task_durations
            else None
        ),
        "maximum": max(task_durations) if task_durations else None,
        "average": (
            round(statistics.mean(task_durations), 3)
            if task_durations
            else None
        ),
    }

    return metric_totals


def summarize_jobs(events):
    jobs = {}

    for event in events:
        event_type = event.get("Event")

        if event_type == "SparkListenerJobStart":
            job_id = str(event.get("Job ID"))

            jobs.setdefault(job_id, {})
            jobs[job_id].update({
                "job_id": safe_int(event.get("Job ID")),
                "submission_time_ms": safe_int(
                    event.get("Submission Time")
                ),
                "stage_ids": [
                    safe_int(stage.get("Stage ID"))
                    for stage in event.get("Stage Infos", [])
                ],
            })

        elif event_type == "SparkListenerJobEnd":
            job_id = str(event.get("Job ID"))

            jobs.setdefault(job_id, {})

            result = event.get("Job Result") or {}

            jobs[job_id].update({
                "completion_time_ms": safe_int(
                    event.get("Completion Time")
                ),
                "result": result.get("Result", str(result)),
            })

    results = []

    for job in jobs.values():
        start = job.get("submission_time_ms")
        end = job.get("completion_time_ms")

        job["duration_ms"] = (
            end - start
            if start is not None and end is not None
            else None
        )

        job["start_utc"] = safe_timestamp(start)
        job["end_utc"] = safe_timestamp(end)

        results.append(job)

    results.sort(
        key=lambda item: item.get("duration_ms") or 0,
        reverse=True,
    )

    return results


def summarize_stages(events):
    stages = {}

    for event in events:
        event_type = event.get("Event")

        if event_type not in (
            "SparkListenerStageSubmitted",
            "SparkListenerStageCompleted",
        ):
            continue

        info = event.get("Stage Info") or {}

        stage_id = safe_int(info.get("Stage ID"))
        attempt = safe_int(info.get("Stage Attempt ID"))

        key = (stage_id, attempt)

        stage = stages.setdefault(key, {
            "stage_id": stage_id,
            "attempt": attempt,
        })

        stage["name"] = info.get("Stage Name")
        stage["number_of_tasks"] = safe_int(
            info.get("Number of Tasks")
        )

        stage["submission_time_ms"] = safe_int(
            info.get("Submission Time")
        ) or stage.get("submission_time_ms")

        if event_type == "SparkListenerStageCompleted":
            stage["completion_time_ms"] = safe_int(
                info.get("Completion Time")
            )

            stage["failure_reason"] = info.get("Failure Reason")

    results = []

    for stage in stages.values():
        start = stage.get("submission_time_ms")
        end = stage.get("completion_time_ms")

        stage["duration_ms"] = (
            end - start
            if start is not None and end is not None
            else None
        )

        stage["status"] = (
            "FAILED"
            if stage.get("failure_reason")
            else (
                "COMPLETED"
                if end is not None
                else "INCOMPLETE"
            )
        )

        results.append(stage)

    results.sort(
        key=lambda item: item.get("duration_ms") or 0,
        reverse=True,
    )

    completed = [
        item for item in results
        if item["status"] == "COMPLETED"
    ]

    return {
        "stage_attempts": len(results),
        "completed_stage_attempts": len(completed),
        "failed_stage_attempts": sum(
            1 for item in results if item["status"] == "FAILED"
        ),
        "incomplete_stage_attempts": sum(
            1 for item in results if item["status"] == "INCOMPLETE"
        ),
        "sum_of_stage_durations_ms": sum(
            item.get("duration_ms") or 0
            for item in completed
        ),
        "longest_stages": results[:15],
    }


def extract_spark_properties(events):
    properties = {}

    for event in events:
        event_name = str(event.get("Event", "")).rsplit(".", 1)[-1]

        if event_name != "SparkListenerEnvironmentUpdate":
            continue

        # Spark event log versions may store properties inside
        # Environment Details rather than at the event root.
        environment = event.get("Environment Details") or {}

        if not isinstance(environment, dict):
            environment = {}

        pairs = event.get("Spark Properties")

        if pairs is None:
            pairs = environment.get("Spark Properties", [])

        if isinstance(pairs, dict):
            pairs = list(pairs.items())

        for pair in pairs or []:
            if isinstance(pair, dict):
                key = pair.get("key")
                value = pair.get("value")
            elif isinstance(pair, (list, tuple)) and len(pair) == 2:
                key, value = pair
            else:
                continue

            if key in TARGET_SPARK_PROPERTIES:
                properties[str(key)] = value

    return properties


def summarize_sql_events(events):
    """
    Extract SQL execution lifecycle events and physical plan evidence.
    Supports fully qualified Spark event names.
    """

    event_counts = Counter()
    executions = {}

    def short_event_name(event):
        return str(event.get("Event", "")).rsplit(".", 1)[-1]

    def get_execution(event):
        execution_id = event.get(
            "executionId",
            event.get("Execution ID", "unknown"),
        )

        key = str(execution_id)

        return executions.setdefault(
            key,
            {
                "execution_id": execution_id,
                "adaptive_plan_update_count": 0,
                "plan_node_counts": {},
            },
        )

    def collect_plan_nodes(node, counts):
        if isinstance(node, dict):
            name = (
                node.get("nodeName")
                or node.get("Node Name")
                or node.get("name")
            )

            if name:
                counts[str(name)] += 1

            children = (
                node.get("children")
                or node.get("Children")
                or []
            )

            if isinstance(children, list):
                for child in children:
                    collect_plan_nodes(child, counts)

        elif isinstance(node, list):
            for child in node:
                collect_plan_nodes(child, counts)

    for event in events:
        name = short_event_name(event)

        if not name.startswith("SparkListenerSQL"):
            continue

        event_counts[name] += 1

        if name == "SparkListenerSQLExecutionStart":
            execution = get_execution(event)

            execution["description"] = event.get("description")
            execution["details"] = event.get("details")
            execution["start_time"] = event.get("time")

            execution["physical_plan_description"] = (
                event.get("physicalPlanDescription")
                or event.get("Physical Plan Description")
            )

            plan_info = (
                event.get("sparkPlanInfo")
                or event.get("Spark Plan Info")
            )

            if plan_info:
                counts = Counter()
                collect_plan_nodes(plan_info, counts)
                execution["plan_node_counts"] = dict(counts)

            execution["modified_configs"] = (
                event.get("modifiedConfigs")
                or event.get("Modified Configs")
            )

        elif name == "SparkListenerSQLAdaptiveExecutionUpdate":
            execution = get_execution(event)

            execution["adaptive_plan_update_count"] += 1

            updated_plan = (
                event.get("physicalPlanDescription")
                or event.get("Physical Plan Description")
            )

            if updated_plan:
                execution["physical_plan_description"] = updated_plan

            plan_info = (
                event.get("sparkPlanInfo")
                or event.get("Spark Plan Info")
            )

            if plan_info:
                counts = Counter()
                collect_plan_nodes(plan_info, counts)
                execution["plan_node_counts"] = dict(counts)

        elif name == "SparkListenerSQLExecutionEnd":
            execution = get_execution(event)
            execution["end_time"] = event.get("time")

    results = []

    for execution in executions.values():
        plan = execution.get("physical_plan_description") or ""
        node_names = execution.get("plan_node_counts", {})

        plan_text = str(plan)

        execution["has_adaptive_plan"] = (
            "AdaptiveSparkPlan" in plan_text
            or any(
                "AdaptiveSparkPlan" in name
                for name in node_names
            )
        )

        execution["physical_plan_description"] = (
            plan_text[:20000] if plan_text else None
        )

        results.append(execution)

    results.sort(
        key=lambda item: str(item.get("execution_id"))
    )

    return {
        "sql_event_counts": dict(event_counts),
        "sql_execution_count": len(results),
        "adaptive_plan_update_events": sum(
            item["adaptive_plan_update_count"]
            for item in results
        ),
        "executions": results,
    }

def inspect_event_candidate(spark, path):
    events, malformed = read_zstd_event_log(spark, path)

    metadata = inspect_event_log(
        path,
        events,
        malformed,
    )

    metadata.pop("_events")

    return metadata, events


def main():
    args = parse_arguments()

    root = Path(__file__).resolve().parents[3]

    event_root = Path(args.event_log_root).resolve()

    if args.event_log:
        candidates = [Path(args.event_log).resolve()]
    else:
        candidates = sorted(
            list(event_root.rglob("*.zstd"))
            + list(event_root.rglob("*.zst"))
        )

    if not candidates:
        raise FileNotFoundError(
            f"No Zstandard event logs found under: {event_root}"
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

    spark = None
    parsed_candidates = []

    try:
        spark = (
            SparkSession.builder
            .master("local[2]")
            .appName("NYC-TLC-EventLog-Performance-Analysis")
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
            .config("spark.eventLog.enabled", "false")
            .getOrCreate()
        )

        spark.sparkContext.setLogLevel("ERROR")

        print("Spark runtime:", spark.version)
        print("Event log root:", event_root)
        print("Candidate files:", len(candidates))

        for path in candidates:
            if not path.is_file():
                continue

            metadata, events = inspect_event_candidate(
                spark,
                path,
            )

            parsed_candidates.append({
                "metadata": metadata,
                "events": events,
            })

            print(
                "\nCandidate:",
                path,
                "| Size:",
                metadata["file_size_bytes"],
                "| Events:",
                metadata["event_count"],
                "| App:",
                metadata["application_name"],
                "| Duration:",
                metadata["duration_seconds"],
                "seconds",
            )

    finally:
        if spark is not None:
            spark.stop()

    if not parsed_candidates:
        raise RuntimeError(
            "No event log candidates could be parsed."
        )

    eligible = [
        item
        for item in parsed_candidates
        if item["metadata"]["duration_seconds"] is not None
    ]

    if not eligible:
        raise RuntimeError(
            "No candidate has both application start and end events."
        )

    eligible.sort(
        key=lambda item: (
            item["metadata"]["duration_seconds"],
            item["metadata"]["event_count"],
            item["metadata"]["file_size_bytes"],
        ),
        reverse=True,
    )

    selected = eligible[0]
    metadata = selected["metadata"]
    events = selected["events"]

    if metadata["duration_seconds"] < args.min_duration_seconds:
        raise RuntimeError(
            "Selected event log is too short to identify as the "
            "production run. Use --event-log to specify the correct file."
        )

    print("\n=== SELECTED PRODUCTION EVENT LOG ===")
    print(metadata["path"])
    print("Application:", metadata["application_name"])
    print("Duration:", metadata["duration_seconds"], "seconds")

    event_counts = Counter(
        event.get("Event", "UNKNOWN")
        for event in events
    )

    task_metrics = summarize_task_metrics(events)
    jobs = summarize_jobs(events)
    stages = summarize_stages(events)
    properties = extract_spark_properties(events)
    sql_execution_metrics = summarize_sql_events(events)

    candidate_inventory = [
        item["metadata"]
        for item in parsed_candidates
    ]

    parity_dir = (
        root / "reports/spark/production_parity"
    )

    parity_files = sorted(
        parity_dir.glob("production_parity_all_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    parity_summary = None

    if parity_files:
        parity_path = parity_files[0]

        parity_data = json.loads(
            parity_path.read_text(encoding="utf-8")
        )

        parity_summary = {
            "report_path": str(parity_path),
            "status": parity_data.get("status"),
            "totals": parity_data.get("totals"),
            "annual_checks": parity_data.get("annual_checks"),
        }

    report = {
        "status": "PASS",
        "analysis_type": "Spark production event log performance analysis",
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "spark_version": "4.1.4",
        "execution_mode": "local[2]",
        "selected_event_log": metadata,
        "candidate_inventory": candidate_inventory,
        "event_counts": dict(event_counts),
        "application_metrics": {
            "duration_seconds": metadata["duration_seconds"],
            "start_utc": metadata["start_utc"],
            "end_utc": metadata["end_utc"],
        },
        "job_metrics": {
            "job_count": len(jobs),
            "jobs": jobs,
        },
        "stage_metrics": stages,
        "task_and_executor_metrics": task_metrics,
        "spark_properties": properties,
        "sql_execution_metrics": sql_execution_metrics,
        "production_parity_reference": parity_summary,
        "limitations": [
            "Stage durations overlap when stages execute concurrently; "
            "their sum is not application wall-clock duration.",
            "Executor runtime is summed across task attempts and is not "
            "equivalent to application elapsed time.",
            "Task metrics may include failed or retried attempts.",
            "Event log metrics describe the recorded Spark application, "
            "not all system-level CPU or memory utilization.",
        ],
    }

    output_dir = root / "reports/spark/performance"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S")

    report_path = (
        output_dir
        / f"production_eventlog_performance_{timestamp}.json"
    )

    temporary_path = report_path.with_suffix(".json.tmp")

    try:
        with temporary_path.open("w", encoding="utf-8") as stream:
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

    print("\n=== APPLICATION ===")
    print("Duration:", metadata["duration_seconds"], "seconds")
    print("Application:", metadata["application_name"])
    print("Application ID:", metadata["application_id"])

    print("\n=== JOBS ===")
    print("Job count:", len(jobs))

    for job in jobs[:10]:
        print(
            f"Job {job.get('job_id')}: "
            f"{job.get('result')} | "
            f"{job.get('duration_ms')} ms"
        )

    print("\n=== STAGES ===")
    print("Stage attempts:", stages["stage_attempts"])
    print("Completed:", stages["completed_stage_attempts"])
    print("Failed:", stages["failed_stage_attempts"])
    print("Incomplete:", stages["incomplete_stage_attempts"])

    print("\n=== TASKS / EXECUTOR ===")

    for key, value in task_metrics.items():
        print(f"{key}: {value}")

    print("\n=== SHUFFLE / SPILL ===")
    for key in (
        "shuffle_read_mb",
        "shuffle_write_mb",
        "shuffle_records_read",
        "shuffle_records_written",
        "memory_bytes_spilled_mb",
        "disk_bytes_spilled_mb",
        "shuffle_fetch_wait_time_ms",
    ):
        print(f"{key}: {task_metrics[key]}")

    print("\n=== SPARK PROPERTIES ===")
    print(json.dumps(properties, indent=2))

    print("\n=== SQL / AQE EXECUTIONS ===")
    print("SQL executions:", sql_execution_metrics["sql_execution_count"])
    print(
        "Adaptive plan updates:",
        sql_execution_metrics["adaptive_plan_update_events"],
    )
    print(
        "SQL event counts:",
        json.dumps(
            sql_execution_metrics["sql_event_counts"],
            indent=2,
        ),
    )

    for execution in sql_execution_metrics["executions"]:
        print(
            "Execution:",
            execution["execution_id"],
            "| Adaptive plan:",
            execution["has_adaptive_plan"],
            "| AQE updates:",
            execution["adaptive_plan_update_count"],
            "| Description:",
            execution.get("description"),
        )

    print("\n=== PARITY REFERENCE ===")
    print(json.dumps(parity_summary, indent=2))

    print("\nEvidence report:", report_path)
    print("EVENT LOG PERFORMANCE ANALYSIS: PASS")


if __name__ == "__main__":
    main()