#!/usr/bin/env python3
"""Create compact, validated CSV inputs for the R Analytics phase.

Reads the published annual TLC Gold Parquet outputs only. It never writes to
Gold, Silver, dbt, or source datasets. DuckDB is imported from the project's
existing virtual environment; no Python package installation is performed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EXPECTED_TRIPS = 41_155_924
REQUIRED_TABLES = {
    "dim_date_2024": "dim_date_2024.parquet",
    "daily": "fact_tlc_daily_2024.parquet",
    "hourly": "fact_tlc_hourly_2024.parquet",
    "zone_daily": "fact_tlc_zone_daily_2024.parquet",
    "payment_daily": "fact_tlc_payment_daily_2024.parquet",
    "exceptions": "exception_tlc_out_of_scope_2024.parquet",
}
FACTS = ("daily", "hourly", "zone_daily", "payment_daily")


def sql_path(path: Path) -> str:
    return "'" + str(path.resolve()).replace("'", "''") + "'"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rows(con: Any, query: str) -> list[dict[str, Any]]:
    cur = con.execute(query)
    names = [item[0] for item in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def export_csv(con: Any, query: str, path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"COPY ({query}) TO {sql_path(path)} "
        "(FORMAT CSV, HEADER TRUE, DELIMITER ',', QUOTE '\"', ESCAPE '\"')"
    )
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return max(sum(1 for _ in csv.reader(handle)) - 1, 0)


def find_latest_pass_report(project_root: Path) -> Path:
    report_root = project_root / "reports" / "gold"
    candidates = sorted(
        report_root.glob("annual_tlc_gold_postbuild_validation_*/postbuild_validation.json"),
        key=lambda p: p.parent.name,
        reverse=True,
    )
    for candidate in candidates:
        try:
            payload = json.loads(candidate.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if (
            payload.get("status") == "PASS"
            and payload.get("checks_total") == 44
            and payload.get("checks_passed") == 44
            and payload.get("checks_failed") == 0
        ):
            return candidate
    raise RuntimeError(
        "A completed 44/44 independent Gold validation report was not found under reports/gold. "
        "Run the existing read-only Gold validator before starting R Analytics."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--gold-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--expected-trips", type=int, default=EXPECTED_TRIPS)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()

    project_root = args.project_root.resolve()
    gold_root = args.gold_root.resolve()
    output_dir = args.output_dir.resolve()

    if not project_root.is_dir():
        raise FileNotFoundError(f"Project root does not exist: {project_root}")
    if not gold_root.is_dir():
        raise FileNotFoundError(f"Annual Gold directory does not exist: {gold_root}")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Input output directory is not empty; refusing to overwrite: {output_dir}")

    validation_report = find_latest_pass_report(project_root)
    parquet_paths = {key: gold_root / filename for key, filename in REQUIRED_TABLES.items()}
    missing = [str(path) for path in parquet_paths.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Required Gold Parquet files are missing:\n" + "\n".join(missing))

    try:
        import duckdb  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is not available in the project .venv. The project setup previously used DuckDB 2.0.1; "
            "activate that environment and verify .venv\\Scripts\\python.exe before retrying."
        ) from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(database=":memory:")
    con.execute(f"SET threads = {max(1, min(args.threads, 8))}")

    try:
        # Verify physical schemas and the trip population before producing any extract.
        schema: dict[str, list[dict[str, Any]]] = {}
        row_counts: dict[str, int] = {}
        trip_sums: dict[str, int] = {}
        for key, path in parquet_paths.items():
            schema[key] = rows(con, f"DESCRIBE SELECT * FROM read_parquet({sql_path(path)})")
            row_counts[key] = int(con.execute(
                f"SELECT COUNT(*) FROM read_parquet({sql_path(path)})"
            ).fetchone()[0])
            if key in FACTS:
                trip_sums[key] = int(con.execute(
                    f"SELECT COALESCE(SUM(trip_count), 0) FROM read_parquet({sql_path(path)})"
                ).fetchone()[0])

        if row_counts["dim_date_2024"] != 366:
            raise RuntimeError(f"Date dimension must contain 366 rows; found {row_counts['dim_date_2024']}.")
        if row_counts["exceptions"] != 56:
            raise RuntimeError(f"Expected 56 retained out-of-year exceptions; found {row_counts['exceptions']}.")
        bad_sums = {name: value for name, value in trip_sums.items() if value != args.expected_trips}
        if bad_sums:
            raise RuntimeError(f"Gold fact trip totals do not reconcile to {args.expected_trips:,}: {bad_sums}")

        def colset(key: str) -> set[str]:
            return {str(r["column_name"]).lower() for r in schema[key]}

        required_columns = {
            "daily": {"calendar_date", "trip_count", "negative_fare_trip_count"},
            "hourly": {"calendar_date", "pickup_hour", "trip_count"},
            "zone_daily": {"calendar_date", "pickup_location_id", "trip_count"},
            "payment_daily": {"calendar_date", "payment_type", "trip_count"},
        }
        for key, required in required_columns.items():
            missing_cols = required - colset(key)
            if missing_cols:
                raise RuntimeError(f"{key} Gold schema missing required columns: {sorted(missing_cols)}")

        daily_file = sql_path(parquet_paths["daily"])
        hourly_file = sql_path(parquet_paths["hourly"])
        zone_file = sql_path(parquet_paths["zone_daily"])
        payment_file = sql_path(parquet_paths["payment_daily"])

        queries = {
            "daily.csv": f"""
                SELECT CAST(calendar_date AS DATE) AS calendar_date,
                       CAST(EXTRACT(DOW FROM CAST(calendar_date AS DATE)) AS INTEGER) AS weekday_sunday_zero,
                       strftime(CAST(calendar_date AS DATE), '%A') AS weekday_name,
                       CAST(EXTRACT(MONTH FROM CAST(calendar_date AS DATE)) AS INTEGER) AS month_number,
                       strftime(CAST(calendar_date AS DATE), '%B') AS month_name,
                       CAST(trip_count AS BIGINT) AS trip_count,
                       CAST(total_amount_sum AS DOUBLE) AS total_amount_sum,
                       CAST(avg_total_amount AS DOUBLE) AS avg_total_amount,
                       CAST(trip_distance_sum AS DOUBLE) AS trip_distance_sum,
                       CAST(avg_trip_distance AS DOUBLE) AS avg_trip_distance,
                       CAST(negative_fare_trip_count AS BIGINT) AS negative_fare_trip_count
                FROM read_parquet({daily_file}) ORDER BY calendar_date
            """,
            "hourly.csv": f"""
                SELECT CAST(calendar_date AS DATE) AS calendar_date,
                       CAST(EXTRACT(DOW FROM CAST(calendar_date AS DATE)) AS INTEGER) AS weekday_sunday_zero,
                       strftime(CAST(calendar_date AS DATE), '%A') AS weekday_name,
                       CAST(EXTRACT(MONTH FROM CAST(calendar_date AS DATE)) AS INTEGER) AS month_number,
                       CAST(pickup_hour AS INTEGER) AS pickup_hour,
                       CAST(trip_count AS BIGINT) AS trip_count,
                       CAST(total_amount_sum AS DOUBLE) AS total_amount_sum,
                       CAST(avg_total_amount AS DOUBLE) AS avg_total_amount,
                       CAST(trip_distance_sum AS DOUBLE) AS trip_distance_sum,
                       CAST(avg_trip_distance AS DOUBLE) AS avg_trip_distance
                FROM read_parquet({hourly_file}) ORDER BY calendar_date, pickup_hour
            """,
            "monthly.csv": f"""
                SELECT CAST(EXTRACT(MONTH FROM CAST(calendar_date AS DATE)) AS INTEGER) AS month_number,
                       strftime(CAST(calendar_date AS DATE), '%B') AS month_name,
                       COUNT(*)::INTEGER AS days_in_month,
                       SUM(trip_count)::BIGINT AS trip_count,
                       AVG(trip_count)::DOUBLE AS avg_daily_trip_count,
                       MIN(trip_count)::BIGINT AS min_daily_trip_count,
                       MAX(trip_count)::BIGINT AS max_daily_trip_count,
                       SUM(negative_fare_trip_count)::BIGINT AS negative_fare_trip_count
                FROM read_parquet({daily_file})
                GROUP BY 1, 2 ORDER BY 1
            """,
            "weekly.csv": f"""
                SELECT CAST(DATE_TRUNC('week', CAST(calendar_date AS DATE)) AS DATE) AS week_start_monday,
                       COUNT(*)::INTEGER AS days_in_week,
                       SUM(trip_count)::BIGINT AS trip_count,
                       AVG(trip_count)::DOUBLE AS avg_daily_trip_count
                FROM read_parquet({daily_file})
                GROUP BY 1 ORDER BY 1
            """,
            "weekday_hour_profile.csv": f"""
                SELECT CASE WHEN EXTRACT(DOW FROM CAST(calendar_date AS DATE)) IN (0, 6)
                            THEN 'Weekend' ELSE 'Weekday' END AS day_type,
                       CAST(pickup_hour AS INTEGER) AS pickup_hour,
                       COUNT(DISTINCT CAST(calendar_date AS DATE))::INTEGER AS observed_days,
                       SUM(trip_count)::BIGINT AS total_trips,
                       (SUM(trip_count) / NULLIF(COUNT(DISTINCT CAST(calendar_date AS DATE)), 0))::DOUBLE
                           AS mean_trips_per_day
                FROM read_parquet({hourly_file})
                GROUP BY 1, 2 ORDER BY 1, 2
            """,
            "zone_annual.csv": f"""
                SELECT pickup_location_id,
                       SUM(trip_count)::BIGINT AS trip_count,
                       COUNT(DISTINCT CAST(calendar_date AS DATE))::INTEGER AS active_days,
                       COUNT(DISTINCT EXTRACT(MONTH FROM CAST(calendar_date AS DATE)))::INTEGER AS active_months,
                       SUM(total_amount_sum)::DOUBLE AS total_amount_sum
                FROM read_parquet({zone_file})
                GROUP BY 1 ORDER BY trip_count DESC NULLS LAST
            """,
            "zone_monthly.csv": f"""
                SELECT CAST(EXTRACT(MONTH FROM CAST(calendar_date AS DATE)) AS INTEGER) AS month_number,
                       strftime(CAST(calendar_date AS DATE), '%B') AS month_name,
                       pickup_location_id,
                       SUM(trip_count)::BIGINT AS trip_count
                FROM read_parquet({zone_file})
                GROUP BY 1, 2, 3 ORDER BY 1, trip_count DESC NULLS LAST
            """,
            "payment_annual.csv": f"""
                SELECT payment_type,
                       SUM(trip_count)::BIGINT AS trip_count,
                       SUM(total_amount_sum)::DOUBLE AS total_amount_sum,
                       COUNT(DISTINCT CAST(calendar_date AS DATE))::INTEGER AS active_days
                FROM read_parquet({payment_file})
                GROUP BY 1 ORDER BY trip_count DESC NULLS LAST
            """,
            "payment_monthly.csv": f"""
                SELECT CAST(EXTRACT(MONTH FROM CAST(calendar_date AS DATE)) AS INTEGER) AS month_number,
                       strftime(CAST(calendar_date AS DATE), '%B') AS month_name,
                       payment_type,
                       SUM(trip_count)::BIGINT AS trip_count
                FROM read_parquet({payment_file})
                GROUP BY 1, 2, 3 ORDER BY 1, trip_count DESC NULLS LAST
            """,
        }

        export_counts: dict[str, int] = {}
        for filename, query in queries.items():
            export_counts[filename] = export_csv(con, query, output_dir / filename)

        # Guard the extracted daily/hourly grains independently of the source validator.
        if export_counts["daily.csv"] != 366:
            raise RuntimeError(f"Daily extract expected 366 rows, found {export_counts['daily.csv']}.")
        if export_counts["hourly.csv"] != 8784:
            raise RuntimeError(f"Hourly extract expected 8,784 rows, found {export_counts['hourly.csv']}.")

        null_groups = rows(con, f"""
            SELECT
              (SELECT COUNT(*) FROM read_parquet({zone_file}) WHERE pickup_location_id IS NULL) AS null_zone_groups,
              (SELECT COUNT(*) FROM read_parquet({payment_file}) WHERE payment_type IS NULL) AS null_payment_groups
        """)[0]

        manifest = {
            "project": "NYC Urban Mobility & City Services Intelligence",
            "phase": "R Analytics",
            "run_created_utc": datetime.now(timezone.utc).isoformat(),
            "calendar_year": 2024,
            "duckdb_version": duckdb.__version__,
            "gold_root": str(gold_root),
            "gold_inputs": {
                key: {
                    "path": str(path),
                    "rows": row_counts[key],
                    "size_bytes": path.stat().st_size,
                    "sha256": sha256(path),
                    "schema": schema[key],
                }
                for key, path in parquet_paths.items()
            },
            "independent_gold_validation": {
                "path": str(validation_report),
                "status": "PASS",
                "checks_total": 44,
                "checks_passed": 44,
                "checks_failed": 0,
                "sha256": sha256(validation_report),
            },
            "fact_trip_count_sums": trip_sums,
            "expected_trip_count": args.expected_trips,
            "null_dimension_groups": null_groups,
            "csv_exports": {
                filename: {
                    "rows": row_count,
                    "size_bytes": (output_dir / filename).stat().st_size,
                    "sha256": sha256(output_dir / filename),
                }
                for filename, row_count in export_counts.items()
            },
            "interpretation_guardrails": [
                "This phase analyzes yellow taxi trip aggregates, not unique passengers or persons.",
                "Payment type values are source codes; no labels are inferred.",
                "NULL pickup-location and payment-type groups are retained.",
                "The 2024 annual TLC dataset is not joined to Q2-only 311 or NOAA snapshots.",
                "Historical observational data do not constitute randomized A/B test evidence.",
                "Trend and association outputs are not causal estimates.",
            ],
        }
        (output_dir / "input_manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False, default=str) + "\n",
            encoding="utf-8",
        )

        print("=== R ANALYTICS INPUT PREPARATION: PASS ===")
        print(f"Gold root (read-only): {gold_root}")
        print(f"Independent validation: 44/44 PASS ({validation_report})")
        print(f"Gold trip total: {args.expected_trips:,}")
        print("Fact reconciliation: " + ", ".join(f"{k}={v:,}" for k, v in trip_sums.items()))
        print(f"CSV tables created: {len(export_counts)}")
        for filename, count in export_counts.items():
            print(f"  {filename}: {count:,} rows")
        print(f"NULL pickup-location fact rows retained: {null_groups['null_zone_groups']}")
        print(f"NULL payment-type fact rows retained: {null_groups['null_payment_groups']}")
        print(f"Input folder: {output_dir}")
        print("Gold, Silver, Q2 Gold, dbt, and build artifacts were not modified.")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 - CLI should emit a clear failure reason.
        print(f"R Analytics input preparation FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
