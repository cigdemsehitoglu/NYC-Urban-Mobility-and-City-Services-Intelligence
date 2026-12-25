#!/usr/bin/env python3
"""Build an annual 2024 TLC Gold model from accepted Spark Silver Parquet.

The full accepted Silver population is reconciled, but only valid 2024 pickup
records feed the annual facts. Accepted records outside the 2024 calendar year
are retained in a dedicated exception Parquet output; they are never silently
removed or mixed into 2024 aggregates.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


EXPECTED_YEAR_START = "2024-01-01"
EXPECTED_YEAR_END_EXCLUSIVE = "2025-01-01"


def sql_literal(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def json_default(value: Any) -> Any:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    return str(value)


def rows_as_dicts(cursor: Any) -> list[dict[str, Any]]:
    names = [item[0] for item in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def count_parquet(con: Any, path: Path) -> int:
    return int(con.execute(f"SELECT COUNT(*) FROM read_parquet({sql_literal(path)})").fetchone()[0])


def write_parquet(con: Any, query: str, path: Path) -> None:
    con.execute(
        f"COPY ({query}) TO {sql_literal(path)} "
        "(FORMAT PARQUET, COMPRESSION ZSTD)"
    )


def inspect_inputs(
    con: Any,
    silver_root: Path,
    expected_files: int,
    expected_rows: int,
    expected_scope_rows: int,
    expected_out_of_year_rows: int,
) -> tuple[list[Path], dict[str, Any]]:
    files = sorted(
        path for path in silver_root.rglob("*.parquet")
        if any(part.lower() == "accepted" for part in path.parts)
    )
    if not files:
        raise FileNotFoundError(
            f"No accepted Parquet files were found beneath: {silver_root}. "
            "Rejected Silver data will not be read."
        )
    if len(files) != expected_files:
        raise RuntimeError(
            f"Accepted Parquet file count mismatch: expected {expected_files}, found {len(files)}."
        )

    file_list = "[" + ", ".join(sql_literal(path) for path in files) + "]"
    con.execute(
        "CREATE TEMP VIEW accepted_silver AS "
        f"SELECT * FROM read_parquet({file_list}, union_by_name = true, filename = true)"
    )
    schema_rows = rows_as_dicts(con.execute("DESCRIBE accepted_silver"))
    columns = {str(row["column_name"]).lower(): str(row["column_name"]) for row in schema_rows}
    required = [
        "tpep_pickup_datetime", "pickup_date", "passenger_count", "trip_distance",
        "pulocationid", "payment_type", "fare_amount", "tip_amount", "total_amount",
        "source_file",
    ]
    missing = [name for name in required if name not in columns]
    if missing:
        raise RuntimeError(
            "Required columns are missing from accepted Silver: " + ", ".join(missing)
        )

    pickup_ts = f'TRY_CAST("{columns["tpep_pickup_datetime"]}" AS TIMESTAMP)'
    pickup_date = f'TRY_CAST("{columns["pickup_date"]}" AS DATE)'
    summary = rows_as_dicts(
        con.execute(
            f"""
            SELECT
                COUNT(*) AS accepted_rows,
                COUNT(*) FILTER (WHERE {pickup_ts} IS NULL) AS invalid_or_null_pickup_timestamps,
                COUNT(*) FILTER (WHERE {pickup_date} IS NULL) AS invalid_or_null_pickup_dates,
                COUNT(*) FILTER (
                    WHERE {pickup_date} IS DISTINCT FROM CAST({pickup_ts} AS DATE)
                ) AS pickup_date_timestamp_date_mismatches,
                COUNT(*) FILTER (
                    WHERE {pickup_ts} IS NOT NULL
                      AND {pickup_date} IS NOT NULL
                      AND {pickup_date} >= DATE '{EXPECTED_YEAR_START}'
                      AND {pickup_date} < DATE '{EXPECTED_YEAR_END_EXCLUSIVE}'
                      AND {pickup_date} = CAST({pickup_ts} AS DATE)
                ) AS in_scope_2024_rows,
                COUNT(*) FILTER (
                    WHERE {pickup_ts} IS NOT NULL
                      AND {pickup_date} IS NOT NULL
                      AND EXTRACT(YEAR FROM {pickup_date}) <> 2024
                      AND {pickup_date} = CAST({pickup_ts} AS DATE)
                ) AS valid_out_of_year_rows,
                MIN({pickup_ts}) AS min_pickup_timestamp,
                MAX({pickup_ts}) AS max_pickup_timestamp,
                MIN({pickup_date}) AS min_pickup_date,
                MAX({pickup_date}) AS max_pickup_date
            FROM accepted_silver
            """
        )
    )[0]

    actual_rows = int(summary["accepted_rows"])
    if actual_rows != expected_rows:
        raise RuntimeError(
            f"Accepted Silver row count mismatch: expected {expected_rows:,}, found {actual_rows:,}."
        )
    if int(summary["pickup_date_timestamp_date_mismatches"]) != 0:
        raise RuntimeError(
            "pickup_date does not match the date part of tpep_pickup_datetime for "
            f"{summary['pickup_date_timestamp_date_mismatches']:,} rows. "
            "The annual build stops rather than assigning an uncertain date."
        )
    if int(summary["invalid_or_null_pickup_timestamps"]) != 0 or int(summary["invalid_or_null_pickup_dates"]) != 0:
        raise RuntimeError(
            "Accepted Silver contains null/invalid pickup date values; "
            "review the diagnostic report before building Gold."
        )

    in_scope = int(summary["in_scope_2024_rows"])
    out_of_year = int(summary["valid_out_of_year_rows"])
    if in_scope != expected_scope_rows:
        raise RuntimeError(
            f"2024 in-scope row count mismatch: expected {expected_scope_rows:,}, found {in_scope:,}."
        )
    if out_of_year != expected_out_of_year_rows:
        raise RuntimeError(
            "Out-of-year row count mismatch: "
            f"expected {expected_out_of_year_rows:,}, found {out_of_year:,}."
        )
    if in_scope + out_of_year != actual_rows:
        raise RuntimeError(
            "Accepted Silver reconciliation failed: in-scope 2024 rows plus "
            "valid out-of-year rows do not equal the accepted row count."
        )

    # Source-level breakdown is persisted for traceability and later review.
    source_breakdown = rows_as_dicts(
        con.execute(
            f"""
            SELECT
                regexp_extract(
                    replace(CAST("{columns['source_file']}" AS VARCHAR), chr(92), '/'),
                    '[^/]+$', 0
                ) AS source_filename,
                COUNT(*) AS accepted_rows,
                COUNT(*) FILTER (
                    WHERE EXTRACT(YEAR FROM {pickup_date}) <> 2024
                ) AS out_of_year_rows,
                COUNT(*) FILTER (
                    WHERE EXTRACT(YEAR FROM {pickup_date}) = 2024
                ) AS in_year_rows
            FROM accepted_silver
            GROUP BY 1
            ORDER BY 1
            """
        )
    )

    distribution = rows_as_dicts(
        con.execute(
            f"""
            SELECT CAST(EXTRACT(YEAR FROM {pickup_date}) AS INTEGER) AS pickup_year,
                   COUNT(*) AS row_count,
                   MIN({pickup_ts}) AS min_pickup_timestamp,
                   MAX({pickup_ts}) AS max_pickup_timestamp
            FROM accepted_silver
            GROUP BY 1
            ORDER BY 1
            """
        )
    )

    return files, {
        **summary,
        "accepted_parquet_file_count": len(files),
        "source_file_breakdown": source_breakdown,
        "pickup_year_distribution": distribution,
    }


def build_models(con: Any, staging: Path, columns: dict[str, str]) -> dict[str, Any]:
    # Use exact source column casing while keeping all business logic explicit.
    c = {key: f'"{value}"' for key, value in columns.items()}
    pickup_ts = f'TRY_CAST({c["tpep_pickup_datetime"]} AS TIMESTAMP)'
    pickup_date = f'TRY_CAST({c["pickup_date"]} AS DATE)'
    scope_predicate = (
        f"{pickup_date} >= DATE '{EXPECTED_YEAR_START}' "
        f"AND {pickup_date} < DATE '{EXPECTED_YEAR_END_EXCLUSIVE}' "
        f"AND {pickup_date} = CAST({pickup_ts} AS DATE)"
    )

    con.execute(
        "CREATE TEMP VIEW accepted_2024 AS "
        "SELECT * FROM accepted_silver WHERE " + scope_predicate
    )

    exception_query = f"""
        SELECT *,
            CASE
                WHEN {pickup_ts} IS NULL OR {pickup_date} IS NULL
                    THEN 'INVALID_PICKUP_DATE_OR_TIMESTAMP'
                WHEN {pickup_date} IS DISTINCT FROM CAST({pickup_ts} AS DATE)
                    THEN 'PICKUP_DATE_TIMESTAMP_MISMATCH'
                ELSE 'OUT_OF_CALENDAR_YEAR_2024'
            END AS exception_reason,
            2024 AS target_calendar_year
        FROM accepted_silver
        WHERE NOT ({scope_predicate})
    """
    exception_path = staging / "exception_tlc_out_of_scope_2024.parquet"
    write_parquet(con, exception_query, exception_path)

    dim_date_path = staging / "dim_date_2024.parquet"
    write_parquet(
        con,
        f"""
        SELECT
            CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
            d AS calendar_date,
            EXTRACT(YEAR FROM d)::INTEGER AS calendar_year,
            EXTRACT(QUARTER FROM d)::INTEGER AS calendar_quarter,
            EXTRACT(MONTH FROM d)::INTEGER AS calendar_month,
            strftime(d, '%B') AS month_name,
            EXTRACT(WEEK FROM d)::INTEGER AS iso_week_number,
            EXTRACT(DAY FROM d)::INTEGER AS day_of_month,
            EXTRACT(DOW FROM d)::INTEGER AS day_of_week_sunday_zero,
            strftime(d, '%A') AS day_name,
            (EXTRACT(DOW FROM d) IN (0, 6)) AS is_weekend
        FROM generate_series(
            DATE '{EXPECTED_YEAR_START}',
            DATE '2024-12-31',
            INTERVAL 1 DAY
        ) AS dates(d)
        ORDER BY d
        """,
        dim_date_path,
    )

    daily_path = staging / "fact_tlc_daily_2024.parquet"
    daily_agg = f"""
        SELECT
            {pickup_date} AS calendar_date,
            COUNT(*)::BIGINT AS trip_count,
            SUM(TRY_CAST({c['passenger_count']} AS DOUBLE)) AS passenger_count_sum,
            AVG(TRY_CAST({c['passenger_count']} AS DOUBLE)) AS avg_passenger_count,
            SUM(TRY_CAST({c['trip_distance']} AS DOUBLE)) AS trip_distance_sum,
            AVG(TRY_CAST({c['trip_distance']} AS DOUBLE)) AS avg_trip_distance,
            SUM(TRY_CAST({c['fare_amount']} AS DOUBLE)) AS fare_amount_sum,
            AVG(TRY_CAST({c['fare_amount']} AS DOUBLE)) AS avg_fare_amount,
            SUM(TRY_CAST({c['tip_amount']} AS DOUBLE)) AS tip_amount_sum,
            SUM(TRY_CAST({c['total_amount']} AS DOUBLE)) AS total_amount_sum,
            AVG(TRY_CAST({c['total_amount']} AS DOUBLE)) AS avg_total_amount,
            COUNT(*) FILTER (WHERE TRY_CAST({c['fare_amount']} AS DOUBLE) < 0)::BIGINT
                AS negative_fare_trip_count
        FROM accepted_2024
        GROUP BY 1
    """
    write_parquet(
        con,
        f"""
        SELECT d.calendar_date,
               COALESCE(a.trip_count, 0)::BIGINT AS trip_count,
               COALESCE(a.passenger_count_sum, 0) AS passenger_count_sum,
               a.avg_passenger_count,
               COALESCE(a.trip_distance_sum, 0) AS trip_distance_sum,
               a.avg_trip_distance,
               COALESCE(a.fare_amount_sum, 0) AS fare_amount_sum,
               a.avg_fare_amount,
               COALESCE(a.tip_amount_sum, 0) AS tip_amount_sum,
               COALESCE(a.total_amount_sum, 0) AS total_amount_sum,
               a.avg_total_amount,
               COALESCE(a.negative_fare_trip_count, 0)::BIGINT AS negative_fare_trip_count
        FROM read_parquet({sql_literal(dim_date_path)}) d
        LEFT JOIN ({daily_agg}) a USING (calendar_date)
        ORDER BY d.calendar_date
        """,
        daily_path,
    )

    hourly_path = staging / "fact_tlc_hourly_2024.parquet"
    hourly_agg = f"""
        SELECT
            {pickup_date} AS calendar_date,
            EXTRACT(HOUR FROM {pickup_ts})::INTEGER AS pickup_hour,
            COUNT(*)::BIGINT AS trip_count,
            SUM(TRY_CAST({c['total_amount']} AS DOUBLE)) AS total_amount_sum,
            AVG(TRY_CAST({c['total_amount']} AS DOUBLE)) AS avg_total_amount,
            SUM(TRY_CAST({c['trip_distance']} AS DOUBLE)) AS trip_distance_sum,
            AVG(TRY_CAST({c['trip_distance']} AS DOUBLE)) AS avg_trip_distance
        FROM accepted_2024
        GROUP BY 1, 2
    """
    write_parquet(
        con,
        f"""
        SELECT d.calendar_date, h.pickup_hour,
               COALESCE(a.trip_count, 0)::BIGINT AS trip_count,
               COALESCE(a.total_amount_sum, 0) AS total_amount_sum,
               a.avg_total_amount,
               COALESCE(a.trip_distance_sum, 0) AS trip_distance_sum,
               a.avg_trip_distance
        FROM read_parquet({sql_literal(dim_date_path)}) d
        CROSS JOIN range(0, 24) AS h(pickup_hour)
        LEFT JOIN ({hourly_agg}) a
          ON a.calendar_date = d.calendar_date
         AND a.pickup_hour = h.pickup_hour
        ORDER BY d.calendar_date, h.pickup_hour
        """,
        hourly_path,
    )

    zone_path = staging / "fact_tlc_zone_daily_2024.parquet"
    write_parquet(
        con,
        f"""
        SELECT
            {pickup_date} AS calendar_date,
            TRY_CAST({c['pulocationid']} AS INTEGER) AS pickup_location_id,
            COUNT(*)::BIGINT AS trip_count,
            SUM(TRY_CAST({c['total_amount']} AS DOUBLE)) AS total_amount_sum,
            AVG(TRY_CAST({c['total_amount']} AS DOUBLE)) AS avg_total_amount,
            SUM(TRY_CAST({c['trip_distance']} AS DOUBLE)) AS trip_distance_sum,
            AVG(TRY_CAST({c['trip_distance']} AS DOUBLE)) AS avg_trip_distance
        FROM accepted_2024
        GROUP BY 1, 2
        ORDER BY 1, 2
        """,
        zone_path,
    )

    payment_path = staging / "fact_tlc_payment_daily_2024.parquet"
    write_parquet(
        con,
        f"""
        SELECT
            {pickup_date} AS calendar_date,
            TRY_CAST({c['payment_type']} AS INTEGER) AS payment_type,
            COUNT(*)::BIGINT AS trip_count,
            SUM(TRY_CAST({c['total_amount']} AS DOUBLE)) AS total_amount_sum,
            AVG(TRY_CAST({c['total_amount']} AS DOUBLE)) AS avg_total_amount,
            SUM(TRY_CAST({c['fare_amount']} AS DOUBLE)) AS fare_amount_sum,
            SUM(TRY_CAST({c['tip_amount']} AS DOUBLE)) AS tip_amount_sum
        FROM accepted_2024
        GROUP BY 1, 2
        ORDER BY 1, 2
        """,
        payment_path,
    )

    paths = {
        "dim_date_2024": dim_date_path,
        "fact_tlc_daily_2024": daily_path,
        "fact_tlc_hourly_2024": hourly_path,
        "fact_tlc_zone_daily_2024": zone_path,
        "fact_tlc_payment_daily_2024": payment_path,
        "exception_tlc_out_of_scope_2024": exception_path,
    }
    row_counts = {name: count_parquet(con, path) for name, path in paths.items()}

    fact_trip_counts = {
        "fact_tlc_daily_2024": int(con.execute(
            f"SELECT COALESCE(SUM(trip_count), 0) FROM read_parquet({sql_literal(daily_path)})"
        ).fetchone()[0]),
        "fact_tlc_hourly_2024": int(con.execute(
            f"SELECT COALESCE(SUM(trip_count), 0) FROM read_parquet({sql_literal(hourly_path)})"
        ).fetchone()[0]),
        "fact_tlc_zone_daily_2024": int(con.execute(
            f"SELECT COALESCE(SUM(trip_count), 0) FROM read_parquet({sql_literal(zone_path)})"
        ).fetchone()[0]),
        "fact_tlc_payment_daily_2024": int(con.execute(
            f"SELECT COALESCE(SUM(trip_count), 0) FROM read_parquet({sql_literal(payment_path)})"
        ).fetchone()[0]),
    }
    return {
        "output_row_counts": row_counts,
        "fact_trip_count_reconciliation": fact_trip_counts,
        "output_paths": {name: path.name for name, path in paths.items()},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--silver-root", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--expected-rows", type=int, default=41_155_980)
    parser.add_argument("--expected-files", type=int, default=24)
    parser.add_argument("--expected-in-scope-rows", type=int, default=41_155_924)
    parser.add_argument("--expected-out-of-year-rows", type=int, default=56)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    silver_root = Path(args.silver_root).resolve()
    output_dir = Path(args.output_dir).resolve()
    if not project_root.is_dir():
        raise FileNotFoundError(f"Project root not found: {project_root}")
    if not silver_root.is_dir():
        raise FileNotFoundError(f"Accepted Silver root not found: {silver_root}")
    if output_dir.exists():
        raise FileExistsError(
            f"Gold target already exists; refusing to overwrite: {output_dir}"
        )
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = output_dir.parent / (
        f".staging_tlc_annual_2024_v2_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_"
        f"{uuid.uuid4().hex[:6]}"
    )
    staging.mkdir(parents=False, exist_ok=False)

    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is required. Run with the project's .venv Python environment."
        ) from exc

    con = duckdb.connect(database=":memory:")
    try:
        con.execute(f"SET threads = {max(1, args.threads)}")
        print("NYC TLC ANNUAL GOLD BUILD v2")
        print(f"Project root: {project_root}")
        print(f"Accepted Spark Silver (read-only): {silver_root}")
        print(f"Output staging: {staging}")
        print(f"Final Gold target: {output_dir}")
        print("Scope: valid pickup dates in calendar year 2024")
        print("Out-of-year accepted rows will be retained in an exception Parquet.")

        files, input_summary = inspect_inputs(
            con,
            silver_root,
            expected_files=args.expected_files,
            expected_rows=args.expected_rows,
            expected_scope_rows=args.expected_in_scope_rows,
            expected_out_of_year_rows=args.expected_out_of_year_rows,
        )
        print(f"Accepted Parquet files: {len(files)}")
        print(f"Accepted Silver rows: {input_summary['accepted_rows']:,}")
        print(f"2024 in-scope rows: {input_summary['in_scope_2024_rows']:,}")
        print(f"Out-of-year exception rows: {input_summary['valid_out_of_year_rows']:,}")
        print("pickup_date/timestamp mismatches: 0")

        schema_rows = rows_as_dicts(con.execute("DESCRIBE accepted_silver"))
        columns = {str(row["column_name"]).lower(): str(row["column_name"]) for row in schema_rows}
        model_summary = build_models(con, staging, columns)

        expected_fact_total = args.expected_in_scope_rows
        reconciliations = model_summary["fact_trip_count_reconciliation"]
        failed_facts = {
            name: count for name, count in reconciliations.items()
            if count != expected_fact_total
        }
        if failed_facts:
            raise RuntimeError(
                "Fact trip-count reconciliation failed against the 2024 in-scope population: "
                + json.dumps(failed_facts)
            )
        if model_summary["output_row_counts"]["dim_date_2024"] != 366:
            raise RuntimeError("2024 date dimension must contain 366 calendar days.")
        if model_summary["output_row_counts"]["fact_tlc_daily_2024"] != 366:
            raise RuntimeError("Daily fact must contain one row for each of the 366 calendar days.")
        if model_summary["output_row_counts"]["fact_tlc_hourly_2024"] != 8784:
            raise RuntimeError("Hourly fact must contain 24 rows for each of the 366 calendar days.")
        if model_summary["output_row_counts"]["exception_tlc_out_of_scope_2024"] != args.expected_out_of_year_rows:
            raise RuntimeError("Exception output count does not match the expected 56 out-of-year rows.")

        report = {
            "status": "PASS",
            "model_version": "v2",
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "project_root": str(project_root),
            "silver_root_read_only": str(silver_root),
            "gold_target": str(output_dir),
            "calendar_year_scope": 2024,
            "input_summary": input_summary,
            **model_summary,
            "reconciliation": {
                "accepted_silver_rows": args.expected_rows,
                "in_scope_2024_rows": args.expected_in_scope_rows,
                "out_of_year_exception_rows": args.expected_out_of_year_rows,
                "accepted_rows_equal_scope_plus_exceptions": (
                    args.expected_rows == args.expected_in_scope_rows + args.expected_out_of_year_rows
                ),
                "all_fact_trip_counts_equal_in_scope_rows": all(
                    count == expected_fact_total for count in reconciliations.values()
                ),
            },
        }
        report_path = staging / "validation_report.json"
        report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False, default=json_default),
            encoding="utf-8",
        )
        manifest_path = staging / "build_manifest.json"
        manifest = {
            "status": "PASS",
            "generated_utc": report["generated_utc"],
            "model_version": "v2",
            "outputs": model_summary["output_paths"],
            "output_row_counts": model_summary["output_row_counts"],
        }
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False, default=json_default),
            encoding="utf-8",
        )

        # Validate the report is readable and final target is still absent.
        json.loads(report_path.read_text(encoding="utf-8"))
        if output_dir.exists():
            raise FileExistsError(
                f"Gold target appeared during the build; refusing to overwrite: {output_dir}"
            )
        staging.rename(output_dir)
        print("\nANNUAL TLC GOLD BUILD: PASS")
        print(f"Final Gold dataset: {output_dir}")
        print(f"Accepted Silver reconciliation: {args.expected_rows:,} = "
              f"{args.expected_in_scope_rows:,} in-scope + {args.expected_out_of_year_rows:,} exceptions")
        print("All four fact trip-count totals reconcile to the 2024 in-scope population.")
        print("Existing Q2 Gold, Silver, and dbt artifacts were not modified.")
        return 0
    except Exception:
        print(f"\nBUILD FAILED. Staging output retained for inspection: {staging}", file=sys.stderr)
        raise
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
