#!/usr/bin/env python3
"""Build tool-ready, reproducible NYC Mobility visualization extracts from local Gold Parquet.

Source Gold/Q2 Parquet files are read-only. Outputs are versioned under data/exports/visualization.
For Metabase, a separate SQLite serving snapshot is created from the same derived queries.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sqlite3
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

PACKAGE_VERSION = "1.0.0"
EXPECTED_GOLD_ROWS = 84_922
EXPECTED_GOLD_TRIPS = 41_155_924
EXPECTED_ZONES = 263
EXPECTED_DAYS = 366


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sql_path(path: Path) -> str:
    return "'" + str(path.resolve()).replace("'", "''") + "'"


def safe_identifier(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError(f"Unsafe SQL identifier: {value!r}")
    return '"' + value.replace('"', '""') + '"'


def csv_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, bytes):
        return value.hex()
    return value


def sqlite_type(duck_type: Any) -> str:
    value = str(duck_type).upper()
    if any(token in value for token in ("INT", "BOOL")):
        return "INTEGER"
    if any(token in value for token in ("FLOAT", "DOUBLE", "REAL", "DECIMAL")):
        return "REAL"
    if any(token in value for token in ("DATE", "TIME", "CHAR", "VARCHAR", "STRING", "UUID", "JSON")):
        return "TEXT"
    if "BLOB" in value or "BYTE" in value:
        return "BLOB"
    return "TEXT"


def find_column(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    by_lower = {column.lower(): column for column in columns}
    for candidate in candidates:
        if candidate.lower() in by_lower:
            return by_lower[candidate.lower()]
    return None


def discover_columns(connection: Any, parquet_path: Path) -> list[str]:
    relation = f"read_parquet({sql_path(parquet_path)})"
    result = connection.execute(f"DESCRIBE SELECT * FROM {relation}").fetchall()
    return [row[0] for row in result]


def export_query(
    connection: Any,
    query: str,
    csv_path: Path,
    sqlite_connection: sqlite3.Connection | None = None,
    sqlite_table: str | None = None,
) -> int:
    cursor = connection.execute(query)
    description = cursor.description or []
    columns = [item[0] for item in description]
    if not columns:
        raise ValueError(f"Query returned no columns for {csv_path.name}")

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    row_count = 0
    sqlite_insert = None
    if sqlite_connection is not None:
        if not sqlite_table:
            raise ValueError("sqlite_table is required when exporting to SQLite")
        table_name = safe_identifier(sqlite_table)
        declarations = [
            f"{safe_identifier(item[0])} {sqlite_type(item[1])}" for item in description
        ]
        sqlite_connection.execute(f"DROP TABLE IF EXISTS {table_name}")
        sqlite_connection.execute(f"CREATE TABLE {table_name} ({', '.join(declarations)})")
        placeholders = ",".join("?" for _ in columns)
        sqlite_insert = f"INSERT INTO {table_name} VALUES ({placeholders})"

    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        while True:
            batch = cursor.fetchmany(10_000)
            if not batch:
                break
            writer.writerows([[csv_value(value) for value in row] for row in batch])
            if sqlite_connection is not None and sqlite_insert:
                converted = []
                for row in batch:
                    converted.append(tuple(
                        value.isoformat() if isinstance(value, (date, datetime))
                        else float(value) if isinstance(value, Decimal)
                        else int(value) if isinstance(value, bool)
                        else value
                        for value in row
                    ))
                sqlite_connection.executemany(sqlite_insert, converted)
            row_count += len(batch)
    return row_count


def create_zone_queries(gold_zone_path: Path, q2_root: Path, connection: Any) -> tuple[dict[str, str], dict[str, Any]]:
    relation = f"read_parquet({sql_path(gold_zone_path)})"
    required = {
        "calendar_date", "pickup_location_id", "trip_count", "total_amount_sum",
        "avg_total_amount", "trip_distance_sum", "avg_trip_distance"
    }
    columns = set(discover_columns(connection, gold_zone_path))
    missing = sorted(required - columns)
    if missing:
        raise ValueError(f"Gold zone fact is missing required documented columns: {missing}")

    queries: dict[str, str] = {
        "tlc_zone_day_2024": f"""
            SELECT CAST(calendar_date AS DATE) AS calendar_date,
                   CAST(pickup_location_id AS BIGINT) AS pickup_location_id,
                   CAST(trip_count AS BIGINT) AS trip_count,
                   CAST(total_amount_sum AS DOUBLE) AS total_amount_sum,
                   CAST(avg_total_amount AS DOUBLE) AS avg_total_amount,
                   CAST(trip_distance_sum AS DOUBLE) AS trip_distance_sum,
                   CAST(avg_trip_distance AS DOUBLE) AS avg_trip_distance
            FROM {relation}
            ORDER BY calendar_date, pickup_location_id
        """,
        "tlc_daily_kpi_2024": f"""
            SELECT CAST(calendar_date AS DATE) AS calendar_date,
                   SUM(trip_count)::BIGINT AS trip_count,
                   COUNT(DISTINCT pickup_location_id)::INTEGER AS active_pickup_zones,
                   SUM(total_amount_sum)::DOUBLE AS total_amount_sum,
                   SUM(trip_distance_sum)::DOUBLE AS trip_distance_sum
            FROM {relation}
            GROUP BY calendar_date
            ORDER BY calendar_date
        """,
        "tlc_monthly_kpi_2024": f"""
            SELECT STRFTIME(calendar_date, '%Y-%m') AS year_month,
                   SUM(trip_count)::BIGINT AS trip_count,
                   COUNT(DISTINCT pickup_location_id)::INTEGER AS active_pickup_zones,
                   SUM(total_amount_sum)::DOUBLE AS total_amount_sum,
                   SUM(trip_distance_sum)::DOUBLE AS trip_distance_sum
            FROM {relation}
            GROUP BY 1
            ORDER BY 1
        """,
        "tlc_zone_summary_2024": f"""
            WITH annual AS (SELECT SUM(trip_count)::DOUBLE AS annual_trips FROM {relation}),
            zones AS (
                SELECT pickup_location_id,
                       SUM(trip_count)::BIGINT AS trip_count,
                       COUNT(DISTINCT calendar_date)::INTEGER AS active_days,
                       (SUM(trip_count) / {EXPECTED_DAYS}.0)::DOUBLE AS avg_trips_per_calendar_day,
                       SUM(total_amount_sum)::DOUBLE AS total_amount_sum,
                       SUM(trip_distance_sum)::DOUBLE AS trip_distance_sum
                FROM {relation}
                GROUP BY pickup_location_id
            )
            SELECT zones.*,
                   CASE WHEN annual.annual_trips > 0
                        THEN zones.trip_count / annual.annual_trips
                        ELSE NULL END AS annual_trip_share
            FROM zones CROSS JOIN annual
            ORDER BY trip_count DESC NULLS LAST
        """,
        "tlc_zone_monthly_2024": f"""
            SELECT pickup_location_id,
                   STRFTIME(calendar_date, '%Y-%m') AS year_month,
                   SUM(trip_count)::BIGINT AS trip_count
            FROM {relation}
            GROUP BY pickup_location_id, 2
            ORDER BY pickup_location_id, 2
        """,
    }

    lookup_info: dict[str, Any] = {"available": False, "path": None, "join_applied": False}
    dim_path = q2_root / "dim_zone.parquet"
    if dim_path.exists():
        dim_columns = discover_columns(connection, dim_path)
        id_col = find_column(dim_columns, ("pickup_location_id", "location_id", "locationid", "LocationID", "zone_id"))
        name_col = find_column(dim_columns, ("zone_name", "zone", "name"))
        borough_col = find_column(dim_columns, ("borough", "borough_name"))
        if id_col and (name_col or borough_col):
            dim_relation = f"read_parquet({sql_path(dim_path)})"
            name_expr = f"CAST(d.{safe_identifier(name_col)} AS VARCHAR)" if name_col else "NULL::VARCHAR"
            borough_expr = f"CAST(d.{safe_identifier(borough_col)} AS VARCHAR)" if borough_col else "NULL::VARCHAR"
            queries["tlc_zone_summary_enriched_2024"] = f"""
                SELECT z.*, {name_expr} AS zone_name, {borough_expr} AS borough
                FROM ({queries['tlc_zone_summary_2024']}) z
                LEFT JOIN {dim_relation} d
                  ON CAST(z.pickup_location_id AS BIGINT) = TRY_CAST(d.{safe_identifier(id_col)} AS BIGINT)
                ORDER BY z.trip_count DESC NULLS LAST
            """
            lookup_info = {
                "available": True,
                "path": str(dim_path),
                "join_applied": True,
                "id_column": id_col,
                "zone_name_column": name_col,
                "borough_column": borough_col,
                "scope_note": "Q2 Gold dimension is used as a stable ID/name lookup only; its provenance and coverage are retained in the manifest."
            }
    return queries, lookup_info


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--target", required=True, choices=("lookerstudio", "tableau", "metabase"))
    parser.add_argument("--output-dir")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    gold_root = project_root / "data" / "gold" / "tlc_annual_2024_v1"
    q2_root = project_root / "data" / "gold" / "nyc_mobility_services_q2_2024"
    gold_zone = gold_root / "fact_tlc_zone_daily_2024.parquet"
    if not project_root.exists() or not gold_zone.is_file():
        raise FileNotFoundError(f"Required annual TLC Gold input not found: {gold_zone}")

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_root = Path(args.output_dir).resolve() if args.output_dir else (
        project_root / "data" / "exports" / "visualization" / args.target / run_id
    )
    if output_root.exists() and any(output_root.iterdir()):
        raise FileExistsError(f"Output directory already exists and is not empty: {output_root}")
    output_root.mkdir(parents=True, exist_ok=True)

    try:
        import duckdb  # type: ignore
    except ImportError as exc:
        raise RuntimeError("DuckDB is required. Run this script with the project .venv Python that already has DuckDB installed.") from exc

    duck = duckdb.connect(database=":memory:")
    sqlite_conn: sqlite3.Connection | None = None
    sqlite_path: Path | None = None
    if args.target == "metabase":
        sqlite_path = output_root / "nyc_mobility_analytics.db"
        sqlite_conn = sqlite3.connect(str(sqlite_path))
        sqlite_conn.execute("PRAGMA journal_mode=DELETE")
        sqlite_conn.execute("PRAGMA synchronous=NORMAL")

    output_records: list[dict[str, Any]] = []
    source_records: list[dict[str, Any]] = []
    optional_skips: list[dict[str, str]] = []
    lookup_info: dict[str, Any] = {}

    def emit(table_name: str, query: str, file_name: str | None = None) -> int:
        csv_name = file_name or f"{table_name}.csv"
        csv_path = output_root / csv_name
        rows = export_query(duck, query, csv_path, sqlite_conn, table_name if sqlite_conn else None)
        output_records.append({
            "table_name": table_name,
            "file": csv_name,
            "rows": rows,
            "bytes": csv_path.stat().st_size,
            "sha256": sha256(csv_path),
        })
        return rows

    try:
        source_records.append({"role": "annual_tlc_zone_gold", "path": str(gold_zone), "sha256": sha256(gold_zone), "bytes": gold_zone.stat().st_size})
        queries, lookup_info = create_zone_queries(gold_zone, q2_root, duck)
        if lookup_info.get("available") and lookup_info.get("path"):
            dim_source = Path(lookup_info["path"])
            source_records.append({"role": "q2_zone_dimension_lookup", "path": str(dim_source), "sha256": sha256(dim_source), "bytes": dim_source.stat().st_size})
        for table_name, query in queries.items():
            emit(table_name, query)

        # Preserve audited annual daily/hourly/payment facts as their own tool-ready tables.
        optional_gold = {
            "tlc_daily_fact_2024": gold_root / "fact_tlc_daily_2024.parquet",
            "tlc_hourly_fact_2024": gold_root / "fact_tlc_hourly_2024.parquet",
            "tlc_payment_daily_fact_2024": gold_root / "fact_tlc_payment_daily_2024.parquet",
        }
        for table_name, path in optional_gold.items():
            if path.exists():
                source_records.append({"role": table_name, "path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size})
                emit(table_name, f"SELECT * FROM read_parquet({sql_path(path)})")
            else:
                optional_skips.append({"item": table_name, "reason": f"Optional Gold file not found: {path}"})

        # Q2 local Gold facts are included as a separate, explicitly scoped family.
        q2_fact_names = (
            "fact_tlc_daily", "fact_tlc_zone_daily", "fact_311_daily_borough", "fact_weather_daily"
        )
        for table_name in q2_fact_names:
            path = q2_root / f"{table_name}.parquet"
            if path.exists():
                source_records.append({"role": f"q2_{table_name}", "path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size})
                emit(f"q2_{table_name}", f"SELECT * FROM read_parquet({sql_path(path)})")
            else:
                optional_skips.append({"item": f"q2_{table_name}", "reason": f"Optional Q2 fact not found: {path}"})

        # Add the latest A/B simulation diagnostics if the completed run is present.
        ab_root = project_root / "analytics" / "experimentation" / "ab_testing" / "reports" / "ab_testing"
        if ab_root.exists():
            run_dirs = sorted([p for p in ab_root.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)
            latest = next((p for p in run_dirs if (p / "power_curve.csv").exists()), None)
            if latest:
                for candidate in ("power_curve.csv", "experiment_assignments.csv", "group_summary.csv"):
                    path = latest / candidate
                    if path.exists():
                        # CSVs are read with DuckDB; this is a simulation output, never a live experiment.
                        table = f"ab_{Path(candidate).stem}"
                        query = f"SELECT * FROM read_csv_auto({sql_path(path)}, header=true, sample_size=-1)"
                        emit(table, query, f"ab_{Path(candidate).stem}.csv")
                        source_records.append({"role": f"ab_simulation_{candidate}", "path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size, "status": "SIMULATION_ONLY_NOT_LIVE_EXPERIMENT"})

        if sqlite_conn:
            sqlite_conn.execute("CREATE INDEX IF NOT EXISTS idx_tlc_zone_day_date ON tlc_zone_day_2024(calendar_date)")
            sqlite_conn.execute("CREATE INDEX IF NOT EXISTS idx_tlc_zone_day_zone ON tlc_zone_day_2024(pickup_location_id)")
            sqlite_conn.execute("CREATE INDEX IF NOT EXISTS idx_tlc_daily_date ON tlc_daily_kpi_2024(calendar_date)")
            sqlite_conn.commit()
            sqlite_conn.close()
            sqlite_conn = None
            output_records.append({
                "table_name": "metabase_sqlite_database",
                "file": sqlite_path.name,
                "rows": None,
                "bytes": sqlite_path.stat().st_size,
                "sha256": sha256(sqlite_path),
            })

        # Validate source/aggregate controls without modifying any source.
        control = duck.execute(
            f"SELECT COUNT(*) AS rows, COUNT(DISTINCT pickup_location_id) AS zones, "
            f"COUNT(DISTINCT calendar_date) AS days, SUM(trip_count) AS trips "
            f"FROM read_parquet({sql_path(gold_zone)})"
        ).fetchone()
        quality = {
            "status": "PASS" if (int(control[0]) == EXPECTED_GOLD_ROWS and int(control[1]) == EXPECTED_ZONES and int(control[2]) == EXPECTED_DAYS and int(control[3]) == EXPECTED_GOLD_TRIPS) else "REVIEW_REQUIRED",
            "source_rows": int(control[0]),
            "pickup_zone_count_including_null_bucket": int(control[1]),
            "calendar_days": int(control[2]),
            "trip_count_sum": int(control[3]),
            "expected_rows": EXPECTED_GOLD_ROWS,
            "expected_zones": EXPECTED_ZONES,
            "expected_days": EXPECTED_DAYS,
            "expected_trip_count_sum": EXPECTED_GOLD_TRIPS,
            "source_zero_fill_audit": "PASS; see documentation/validation/gold_zero_fill_audit_20261223T210112Z/",
            "limitations": [
                "The 263 pickup-zone count is the documented Gold universe; null pickup-location grouping is retained separately if present.",
                "No geographic polygon is inferred from pickup_location_id. Use the official TLC taxi-zone geometry and join on LocationID for spatial maps.",
                "The Q2 city-service and weather tables, when present, cover Q2 2024 only.",
                "A/B files are synthetic simulation diagnostics, not live field experiment results."
            ]
        }
        (output_root / "input_quality.json").write_text(json.dumps(quality, indent=2), encoding="utf-8")
        if quality["status"] != "PASS":
            raise RuntimeError(f"Gold source control did not match expected audited counts: {quality}")

        def portable_manifest_path(value):
            if value is None:
                return None
            resolved = Path(value).resolve()
            try:
                return resolved.relative_to(project_root.resolve()).as_posix()
            except ValueError:
                return f"external://{resolved.name}"

        def portable_manifest_value(value):
            if isinstance(value, dict):
                return {
                    key: portable_manifest_value(item)
                    for key, item in value.items()
                }
            if isinstance(value, list):
                return [portable_manifest_value(item) for item in value]
            if not isinstance(value, str):
                return value

            candidate = Path(value)
            if candidate.is_absolute():
                return portable_manifest_path(candidate)

            normalized = value
            root_native = str(project_root.resolve())
            root_posix = project_root.resolve().as_posix()

            for prefix in dict.fromkeys((root_native, root_posix)):
                if prefix in normalized:
                    normalized = normalized.replace(prefix + "\\", "")
                    normalized = normalized.replace(prefix + "/", "")
                    normalized = normalized.replace(prefix, ".")
                    normalized = normalized.replace("\\", "/")

            return normalized

        manifest = {
            "package_version": PACKAGE_VERSION,
            "platform_target": args.target,
            "run_id_utc": run_id,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "manifest_path_convention": "Filesystem paths are relative to project_root; external inputs use external://<filename>.",
            "project_root": ".",
            "output_directory": portable_manifest_path(output_root),
            "status": "PASS",
            "sources": portable_manifest_value(source_records),
            "optional_sources_skipped": portable_manifest_value(optional_skips),
            "zone_lookup": portable_manifest_value(lookup_info),
            "input_quality": portable_manifest_value(quality),
            "outputs": portable_manifest_value(output_records),
            "metabase_sqlite": portable_manifest_path(sqlite_path) if sqlite_path else None,
            "cost_and_privacy": {
                "cloud_upload_performed": False,
                "bigquery_accessed": False,
                "source_gold_modified": False,
                "source_silver_modified": False,
                "public_publication_performed": False,
            }
        }
        (output_root / "export_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"VISUALIZATION DATA PREPARATION: PASS")
        print(f"Platform: {args.target}")
        print(f"Gold rows/zones/days/trips: {quality['source_rows']:,}/{quality['pickup_zone_count_including_null_bucket']}/{quality['calendar_days']}/{quality['trip_count_sum']:,}")
        print(f"Exports: {len(output_records)}")
        print(f"Output: {output_root}")
        if sqlite_path:
            print(f"Metabase SQLite: {sqlite_path}")
        print("Gold/Silver/BigQuery/Snowflake: no writes; no external service connected.")
        return 0
    finally:
        if sqlite_conn is not None:
            sqlite_conn.close()
        duck.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
