from __future__ import annotations

import csv
import json
import os
import shutil
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb


ROOT = Path(__file__).resolve().parents[2]
PIPELINE_OUTPUT = (
    ROOT / "data/silver/tlc/yellow_trips_2024_incremental_v1"
)
MANIFEST_PATH = PIPELINE_OUTPUT / "manifest.json"
RUN_LOG_PATH = PIPELINE_OUTPUT / "runs/run_log.jsonl"
REPORT_ROOT = ROOT / "reports/monitoring"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def json_default(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=json_default)


def sql_string(value: str | Path) -> str:
    return "'" + str(value).replace("\\", "/").replace("'", "''") + "'"


def resolve_project_path(value: str | None) -> Path | None:
    if not value:
        return None
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    return candidate.resolve()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
            if not isinstance(item, dict):
                raise ValueError(f"Expected JSON object at line {line_number}")
            records.append(item)
    return records


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def output_file_check(
    con: duckdb.DuckDBPyConnection,
    path: Path | None,
    expected_rows: int,
) -> dict[str, Any]:
    if path is None:
        return {
            "exists": False,
            "readable": False,
            "actual_rows": None,
            "expected_rows": expected_rows,
            "column_count": 0,
            "size_bytes": None,
            "passed": False,
            "error": "Path is missing from the manifest.",
        }

    if not path.is_file():
        return {
            "exists": False,
            "readable": False,
            "actual_rows": None,
            "expected_rows": expected_rows,
            "column_count": 0,
            "size_bytes": None,
            "passed": False,
            "error": f"File not found: {path}",
        }

    try:
        actual_rows = int(
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet({sql_string(path)})"
            ).fetchone()[0]
        )
        schema = con.execute(
            f"DESCRIBE SELECT * FROM read_parquet({sql_string(path)})"
        ).fetchall()
        column_count = len(schema)
        passed = actual_rows == expected_rows and column_count > 0
        return {
            "exists": True,
            "readable": True,
            "actual_rows": actual_rows,
            "expected_rows": expected_rows,
            "column_count": column_count,
            "size_bytes": path.stat().st_size,
            "passed": passed,
            "error": None if passed else "Row count mismatch or empty schema.",
        }
    except Exception as exc:  # A corrupt or incompatible Parquet should be reported, not hide the rest.
        return {
            "exists": True,
            "readable": False,
            "actual_rows": None,
            "expected_rows": expected_rows,
            "column_count": 0,
            "size_bytes": path.stat().st_size,
            "passed": False,
            "error": f"{type(exc).__name__}: {exc}",
        }


def summarize_runs(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        run_id = str(event.get("run_id", "UNKNOWN"))
        by_run[run_id].append(event)

    summaries: list[dict[str, Any]] = []
    for run_id, run_events in sorted(by_run.items()):
        start_event = next(
            (item for item in run_events if item.get("event") == "RUN_STARTED"),
            None,
        )
        end_event = next(
            (item for item in reversed(run_events) if item.get("event") == "RUN_COMPLETED"),
            None,
        )
        start_dt = parse_timestamp(start_event.get("timestamp_utc")) if start_event else None
        end_dt = parse_timestamp(end_event.get("timestamp_utc")) if end_event else None
        duration = (end_dt - start_dt).total_seconds() if start_dt and end_dt else None
        event_counts = Counter(str(item.get("event", "UNKNOWN")) for item in run_events)
        totals = (end_event or {}).get("totals") or {}
        failures = (end_event or {}).get("failures") or []

        summaries.append(
            {
                "run_id": run_id,
                "started_at_utc": start_event.get("timestamp_utc") if start_event else None,
                "completed_at_utc": end_event.get("timestamp_utc") if end_event else None,
                "duration_seconds": round(duration, 3) if duration is not None else None,
                "status": (end_event or {}).get("status", "INCOMPLETE"),
                "source_file_count": (start_event or {}).get("source_file_count"),
                "input_records": totals.get("input"),
                "accepted_records": totals.get("accepted"),
                "rejected_records": totals.get("rejected"),
                "successful_files": totals.get("success"),
                "skipped_files": totals.get("skipped"),
                "failure_count": len(failures),
                "file_started_events": event_counts.get("FILE_STARTED", 0),
                "file_success_events": event_counts.get("FILE_SUCCESS", 0),
                "file_skipped_events": event_counts.get("SKIPPED_UNCHANGED", 0),
                "file_failed_events": event_counts.get("FILE_FAILED", 0),
                "staging_cleanup_events": event_counts.get("RUN_STAGING_CLEANUP", 0),
                "event_counts_json": json_text(dict(sorted(event_counts.items()))),
                "failures_json": json_text(failures),
            }
        )
    return summaries


def summarize_files(
    manifest: dict[str, Any],
    events: list[dict[str, Any]],
    con: duckdb.DuckDBPyConnection,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    events_by_month: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        month = event.get("month")
        if month:
            events_by_month[str(month)].append(event)

    rows: list[dict[str, Any]] = []
    validation_issues: list[dict[str, Any]] = []
    manifest_files = manifest.get("files") or {}

    for month, entry in sorted(manifest_files.items()):
        accepted_path = resolve_project_path(entry.get("accepted_path"))
        rejected_path = resolve_project_path(entry.get("rejected_path"))
        accepted_expected = int(entry.get("accepted_records", 0))
        rejected_expected = int(entry.get("rejected_records", 0))
        input_records = int(entry.get("input_records", 0))

        accepted_check = output_file_check(con, accepted_path, accepted_expected)
        rejected_check = output_file_check(con, rejected_path, rejected_expected)
        manifest_validation = entry.get("validation") or {}
        false_checks = [key for key, value in manifest_validation.items() if value is not True]
        record_balance = input_records == accepted_expected + rejected_expected
        source_hash = str(entry.get("sha256") or "")
        source_hash_valid = len(source_hash) == 64

        month_events = sorted(
            events_by_month.get(str(month), []),
            key=lambda item: parse_timestamp(item.get("timestamp_utc")) or datetime.min.replace(tzinfo=timezone.utc),
        )
        event_counts = Counter(str(item.get("event", "UNKNOWN")) for item in month_events)
        latest_event = month_events[-1] if month_events else {}

        checks = {
            "manifest_status_success": entry.get("status") == "SUCCESS",
            "record_balance": record_balance,
            "source_sha256_length_64": source_hash_valid,
            "accepted_output_valid": accepted_check["passed"],
            "rejected_output_valid": rejected_check["passed"],
            "manifest_validation_flags": not false_checks,
        }
        month_passed = all(checks.values())
        if not month_passed:
            validation_issues.append(
                {
                    "month": month,
                    "failed_checks": [key for key, value in checks.items() if not value],
                    "manifest_false_flags": false_checks,
                    "accepted_error": accepted_check["error"],
                    "rejected_error": rejected_check["error"],
                }
            )

        row = {
            "month": month,
            "source_file": entry.get("source_file"),
            "manifest_status": entry.get("status"),
            "manifest_run_id": entry.get("run_id"),
            "processed_at_utc": entry.get("processed_at_utc"),
            "source_sha256": source_hash,
            "schema_fingerprint": entry.get("schema_fingerprint"),
            "source_size_bytes": entry.get("source_size_bytes"),
            "input_records": input_records,
            "accepted_records": accepted_expected,
            "rejected_records": rejected_expected,
            "acceptance_rate_pct": entry.get("acceptance_rate_pct"),
            "rejection_rate_pct": entry.get("rejection_rate_pct"),
            "accepted_outside_2024_pickup_date_records": entry.get("accepted_outside_2024_pickup_date_records", 0),
            "accepted_parquet_rows_actual": accepted_check["actual_rows"],
            "rejected_parquet_rows_actual": rejected_check["actual_rows"],
            "accepted_parquet_columns": accepted_check["column_count"],
            "rejected_parquet_columns": rejected_check["column_count"],
            "accepted_parquet_bytes": accepted_check["size_bytes"],
            "rejected_parquet_bytes": rejected_check["size_bytes"],
            "record_balance_pass": record_balance,
            "accepted_parquet_pass": accepted_check["passed"],
            "rejected_parquet_pass": rejected_check["passed"],
            "manifest_validation_pass": not false_checks,
            "month_validation_status": "PASS" if month_passed else "FAIL",
            "latest_event": latest_event.get("event"),
            "latest_event_at_utc": latest_event.get("timestamp_utc"),
            "file_started_events": event_counts.get("FILE_STARTED", 0),
            "file_success_events": event_counts.get("FILE_SUCCESS", 0),
            "file_skipped_events": event_counts.get("SKIPPED_UNCHANGED", 0),
            "file_failed_events": event_counts.get("FILE_FAILED", 0),
            "quality_status_counts_json": json_text(entry.get("quality_status_counts", {})),
            "reject_reason_counts_json": json_text(entry.get("reject_reason_counts", {})),
            "validation_flags_json": json_text(manifest_validation),
            "accepted_path": entry.get("accepted_path"),
            "rejected_path": entry.get("rejected_path"),
            "accepted_file_error": accepted_check["error"],
            "rejected_file_error": rejected_check["error"],
        }
        rows.append(row)

    return rows, validation_issues


def sum_nested_counts(files: dict[str, dict[str, Any]], field: str) -> dict[str, int]:
    totals: Counter[str] = Counter()
    for entry in files.values():
        for key, value in (entry.get(field) or {}).items():
            try:
                totals[str(key)] += int(value)
            except (TypeError, ValueError):
                continue
    return dict(sorted(totals.items()))


def build_markdown_report(
    generated_at: str,
    manifest: dict[str, Any],
    metrics: dict[str, Any],
    run_rows: list[dict[str, Any]],
    file_rows: list[dict[str, Any]],
    issues: list[dict[str, Any]],
) -> str:
    lines = [
        "# NYC TLC Incremental Pipeline Monitoring Report",
        "",
        f"- Generated at (UTC): `{generated_at}`",
        f"- Pipeline: `{manifest.get('pipeline', 'Unknown')}`",
        f"- Pipeline version: `{manifest.get('pipeline_version', 'Unknown')}`",
        f"- Monitoring status: **{metrics['monitoring_status']}**",
        "",
        "## Current Silver manifest totals",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Input records | {metrics['record_totals']['input']:,} |",
        f"| Accepted records | {metrics['record_totals']['accepted']:,} |",
        f"| Rejected records | {metrics['record_totals']['rejected']:,} |",
        f"| Acceptance rate | {metrics['rates']['acceptance_rate_pct']:.4f}% |",
        f"| Rejection rate | {metrics['rates']['rejection_rate_pct']:.4f}% |",
        f"| Monthly manifest entries | {metrics['manifest']['monthly_entries']} |",
        f"| Monthly checks passed | {metrics['manifest']['months_passed']} |",
        f"| Monthly checks failed | {metrics['manifest']['months_failed']} |",
        "",
        "## Run history",
        "",
        "| Run ID | Status | Duration (s) | Success | Skipped | Failures |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in run_rows:
        duration = "N/A" if row["duration_seconds"] is None else f"{row['duration_seconds']:.3f}"
        lines.append(
            f"| `{row['run_id']}` | {row['status']} | {duration} | "
            f"{row['successful_files'] if row['successful_files'] is not None else 'N/A'} | "
            f"{row['skipped_files'] if row['skipped_files'] is not None else 'N/A'} | {row['failure_count']} |"
        )
    lines.extend(
        [
            "",
            "## Data quality profile",
            "",
            "### Accepted record quality status",
            "",
            "| Status | Records |",
            "|---|---:|",
        ]
    )
    for name, count in metrics["quality_status_counts"].items():
        lines.append(f"| {name} | {count:,} |")
    lines.extend(
        [
            "",
            "### Rejected record reasons",
            "",
            "| Reject reason | Records |",
            "|---|---:|",
        ]
    )
    for name, count in metrics["reject_reason_counts"].items():
        lines.append(f"| {name} | {count:,} |")
    lines.extend(
        [
            "",
            "## Parquet and manifest validation",
            "",
            f"- Parquet files checked: {metrics['parquet']['files_checked']}",
            f"- Parquet files passed: {metrics['parquet']['files_passed']}",
            f"- Parquet files failed: {metrics['parquet']['files_failed']}",
            f"- Manifest validation flags passed: {metrics['manifest']['validation_flags_passed']}",
            f"- Manifest validation flags failed: {metrics['manifest']['validation_flags_failed']}",
            "",
            "## Issues requiring review",
            "",
        ]
    )
    if issues:
        for issue in issues:
            lines.append(
                f"- **{issue['month']}** — failed checks: "
                f"{', '.join(issue['failed_checks']) or 'None'}; "
                f"manifest flags: {', '.join(issue['manifest_false_flags']) or 'None'}; "
                f"accepted error: {issue['accepted_error'] or 'None'}; "
                f"rejected error: {issue['rejected_error'] or 'None'}."
            )
    else:
        lines.append("- No monthly manifest or Parquet validation issues detected.")
    lines.extend(
        [
            "",
            "## Interpretation notes",
            "",
            "- Run history is derived from `run_log.jsonl`; current monthly file state is derived from `manifest.json`.",
            "- Accepted and rejected Parquet row counts are checked against the corresponding manifest values.",
            "- A skipped month is not a failed month: it indicates an unchanged source checksum and reusable prior outputs.",
            "- Source files, manifest, and run log are read-only inputs to this monitoring process.",
            "- This report is an operational snapshot, not a claim of business or causal interpretation.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    if not MANIFEST_PATH.is_file():
        raise FileNotFoundError(f"Manifest not found: {MANIFEST_PATH}")
    if not RUN_LOG_PATH.is_file():
        raise FileNotFoundError(f"Run log not found: {RUN_LOG_PATH}")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    events = read_jsonl(RUN_LOG_PATH)
    generated_at = utc_now()

    REPORT_ROOT.mkdir(parents=True, exist_ok=True)
    snapshot_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
    final_dir = REPORT_ROOT / f"monitoring_{snapshot_id}"
    temp_dir = REPORT_ROOT / f".tmp_monitoring_{snapshot_id}"
    temp_dir.mkdir(parents=False, exist_ok=False)

    try:
        con = duckdb.connect(database=":memory:")
        try:
            run_rows = summarize_runs(events)
            file_rows, validation_issues = summarize_files(manifest, events, con)
        finally:
            con.close()

        event_counts = Counter(str(item.get("event", "UNKNOWN")) for item in events)
        run_status_counts = Counter(row["status"] for row in run_rows)
        manifest_files = manifest.get("files") or {}

        input_total = sum(int(entry.get("input_records", 0)) for entry in manifest_files.values())
        accepted_total = sum(int(entry.get("accepted_records", 0)) for entry in manifest_files.values())
        rejected_total = sum(int(entry.get("rejected_records", 0)) for entry in manifest_files.values())
        total_records = input_total
        acceptance_rate = (accepted_total / total_records * 100.0) if total_records else 0.0
        rejection_rate = (rejected_total / total_records * 100.0) if total_records else 0.0

        parquet_files_checked = len(file_rows) * 2
        parquet_files_passed = sum(
            int(row["accepted_parquet_pass"]) + int(row["rejected_parquet_pass"])
            for row in file_rows
        )
        parquet_files_failed = parquet_files_checked - parquet_files_passed
        manifest_flags_passed = sum(
            1
            for entry in manifest_files.values()
            for value in (entry.get("validation") or {}).values()
            if value is True
        )
        manifest_flags_failed = sum(
            1
            for entry in manifest_files.values()
            for value in (entry.get("validation") or {}).values()
            if value is not True
        )

        quality_status_counts = sum_nested_counts(manifest_files, "quality_status_counts")
        reject_reason_counts = sum_nested_counts(manifest_files, "reject_reason_counts")
        failed_runs = sum(1 for row in run_rows if row["status"] == "FAILED")
        incomplete_runs = sum(1 for row in run_rows if row["status"] == "INCOMPLETE")

        all_runs_successful_or_incomplete_free = failed_runs == 0 and incomplete_runs == 0
        monitoring_pass = (
            len(manifest_files) > 0
            and not validation_issues
            and parquet_files_failed == 0
            and all_runs_successful_or_incomplete_free
        )

        metrics = {
            "generated_at_utc": generated_at,
            "pipeline": manifest.get("pipeline"),
            "pipeline_version": manifest.get("pipeline_version"),
            "monitoring_status": "PASS" if monitoring_pass else "WARNING",
            "source_artifacts": {
                "manifest": str(MANIFEST_PATH.relative_to(ROOT)),
                "run_log": str(RUN_LOG_PATH.relative_to(ROOT)),
            },
            "record_totals": {
                "input": input_total,
                "accepted": accepted_total,
                "rejected": rejected_total,
            },
            "rates": {
                "acceptance_rate_pct": round(acceptance_rate, 4),
                "rejection_rate_pct": round(rejection_rate, 4),
            },
            "manifest": {
                "monthly_entries": len(manifest_files),
                "months_passed": sum(1 for row in file_rows if row["month_validation_status"] == "PASS"),
                "months_failed": sum(1 for row in file_rows if row["month_validation_status"] != "PASS"),
                "validation_flags_passed": manifest_flags_passed,
                "validation_flags_failed": manifest_flags_failed,
            },
            "parquet": {
                "files_checked": parquet_files_checked,
                "files_passed": parquet_files_passed,
                "files_failed": parquet_files_failed,
                "total_bytes": sum(
                    int(row.get("accepted_parquet_bytes") or 0)
                    + int(row.get("rejected_parquet_bytes") or 0)
                    for row in file_rows
                ),
            },
            "runs": {
                "run_count": len(run_rows),
                "status_counts": dict(sorted(run_status_counts.items())),
                "failed_runs": failed_runs,
                "incomplete_runs": incomplete_runs,
            },
            "events": {
                "total_events": len(events),
                "event_counts": dict(sorted(event_counts.items())),
            },
            "quality_status_counts": quality_status_counts,
            "reject_reason_counts": reject_reason_counts,
            "validation_issues": validation_issues,
            "interpretation": {
                "skipped_unchanged_is_not_failure": True,
                "source_artifacts_modified": False,
                "output_snapshot_is_timestamped": True,
            },
        }

        run_fields = [
            "run_id", "started_at_utc", "completed_at_utc", "duration_seconds", "status",
            "source_file_count", "input_records", "accepted_records", "rejected_records",
            "successful_files", "skipped_files", "failure_count", "file_started_events",
            "file_success_events", "file_skipped_events", "file_failed_events",
            "staging_cleanup_events", "event_counts_json", "failures_json",
        ]
        file_fields = list(file_rows[0].keys()) if file_rows else ["month", "month_validation_status"]
        event_rows = []
        for event_type, count in sorted(event_counts.items()):
            matching = [item for item in events if item.get("event") == event_type]
            timestamps = [
                parse_timestamp(item.get("timestamp_utc"))
                for item in matching
            ]
            timestamps = [value for value in timestamps if value is not None]
            event_rows.append(
                {
                    "event_type": event_type,
                    "event_count": count,
                    "first_event_at_utc": min(timestamps).isoformat() if timestamps else None,
                    "last_event_at_utc": max(timestamps).isoformat() if timestamps else None,
                }
            )

        write_csv(temp_dir / "run_summary.csv", run_rows, run_fields)
        write_csv(temp_dir / "file_processing_summary.csv", file_rows, file_fields)
        write_csv(
            temp_dir / "event_summary.csv",
            event_rows,
            ["event_type", "event_count", "first_event_at_utc", "last_event_at_utc"],
        )
        (temp_dir / "pipeline_metrics.json").write_text(
            json.dumps(metrics, indent=2, ensure_ascii=False, default=json_default) + "\n",
            encoding="utf-8",
        )
        (temp_dir / "pipeline_monitoring_report.md").write_text(
            build_markdown_report(
                generated_at,
                manifest,
                metrics,
                run_rows,
                file_rows,
                validation_issues,
            ),
            encoding="utf-8",
        )

        if final_dir.exists():
            raise FileExistsError(f"Refusing to overwrite monitoring snapshot: {final_dir}")
        os.replace(temp_dir, final_dir)

        print("PIPELINE MONITORING: COMPLETE")
        print(f"Status: {metrics['monitoring_status']}")
        print(f"Runs summarized: {len(run_rows)}")
        print(f"Monthly entries: {len(file_rows)}")
        print(f"Parquet files checked: {parquet_files_checked}")
        print(f"Parquet files passed: {parquet_files_passed}")
        print(f"Parquet files failed: {parquet_files_failed}")
        print(f"Input records: {input_total:,}")
        print(f"Accepted records: {accepted_total:,}")
        print(f"Rejected records: {rejected_total:,}")
        print(f"Report directory: {final_dir}")
        return 0 if monitoring_pass else 2

    except Exception:
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
