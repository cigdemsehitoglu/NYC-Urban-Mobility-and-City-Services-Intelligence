from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from google.cloud import bigquery


MODELS = [
    "int_311_daily_borough_enriched",
    "int_tlc_daily_enriched",
    "int_tlc_zone_daily_enriched",
    "int_weather_daily_enriched",
]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate compiled dbt intermediate SQL using BigQuery dry-run."
    )
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--location", default="europe-west6")
    parser.add_argument("--compiled-dir", required=True)
    parser.add_argument("--report-dir", required=True)
    args = parser.parse_args()

    compiled_dir = Path(args.compiled_dir).resolve()
    report_dir = Path(args.report_dir).resolve()

    if not compiled_dir.is_dir():
        raise FileNotFoundError(
            f"Compiled SQL directory not found: {compiled_dir}"
        )

    report_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_path = report_dir / (
        f"bigquery_intermediate_dry_run_{timestamp}.csv"
    )

    client = bigquery.Client(
        project=args.project_id,
        location=args.location,
    )

    job_config = bigquery.QueryJobConfig(
        dry_run=True,
        use_query_cache=False,
        use_legacy_sql=False,
    )

    results = []

    for model in MODELS:
        print(f"\n=== DRY RUN: {model} ===")

        matches = list(compiled_dir.rglob(f"{model}.sql"))

        if len(matches) != 1:
            error = (
                f"Expected exactly one compiled SQL file; "
                f"found {len(matches)}."
            )
            print(f"FAIL: {error}")

            results.append({
                "model": model,
                "target_dataset": "dbt_intermediate",
                "status": "FAIL",
                "sql_file": "",
                "bytes_processed": "",
                "error": error,
                "verified_at_utc": datetime.now(timezone.utc).isoformat(),
            })
            continue

        sql_file = matches[0]

        try:
            sql = sql_file.read_text(encoding="utf-8-sig")

            if not sql.strip():
                raise ValueError("Compiled SQL file is empty.")

            job = client.query(
                sql,
                job_config=job_config,
                location=args.location,
            )

            bytes_processed = job.total_bytes_processed

            print("PASS")
            print(f"SQL file: {sql_file}")
            print(f"Estimated bytes: {bytes_processed}")

            results.append({
                "model": model,
                "target_dataset": "dbt_intermediate",
                "status": "PASS",
                "sql_file": str(sql_file),
                "bytes_processed": bytes_processed,
                "error": "",
                "verified_at_utc": datetime.now(timezone.utc).isoformat(),
            })

        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            print(f"FAIL: {error}")

            results.append({
                "model": model,
                "target_dataset": "dbt_intermediate",
                "status": "FAIL",
                "sql_file": str(sql_file),
                "bytes_processed": "",
                "error": error,
                "verified_at_utc": datetime.now(timezone.utc).isoformat(),
            })

    fieldnames = [
        "model",
        "target_dataset",
        "status",
        "sql_file",
        "bytes_processed",
        "error",
        "verified_at_utc",
    ]

    with report_path.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    passed = sum(r["status"] == "PASS" for r in results)
    failed = sum(r["status"] == "FAIL" for r in results)

    print("\n=== INTERMEDIATE DRY-RUN SUMMARY ===")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Evidence: {report_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"FATAL: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)