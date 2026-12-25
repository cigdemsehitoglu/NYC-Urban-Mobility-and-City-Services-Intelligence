from __future__ import annotations

import ast
import csv
import getpass
import json
import math
import os
import re
import sys
import time

from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path.cwd()
SOURCE = ROOT / "scripts/cloud_warehouse/snowflake/06_upload_gold_to_snowflake.py"
KEY = ROOT / ".secrets/snowflake/nyc_dbt_rsa_key.p8"

PROJECT = "nyc-mobility-intel-2026"
LOCATION = "europe-west6"
WAREHOUSE = "NYC_TRANSFORM_WH"

MARTS = {
    "mart_borough_311_service": {
        "snowflake": "MART_BOROUGH_311_SERVICE",
        "bigquery": "mart_borough_311_service",
        "keys": ["DATE_KEY", "BOROUGH_KEY"],
        "expected_rows": 545,
    },
    "mart_daily_mobility_weather": {
        "snowflake": "MART_DAILY_MOBILITY_WEATHER",
        "bigquery": "mart_daily_mobility_weather",
        "keys": ["DATE_KEY"],
        "expected_rows": 91,
    },
    "mart_zone_activity_quarterly": {
        "snowflake": "MART_ZONE_ACTIVITY_QUARTERLY",
        "bigquery": "mart_zone_activity_quarterly",
        "keys": ["ZONE_ID"],
        "expected_rows": 261,
    },
}


def resolve_connection_expression(node, assignments, seen=None):
    seen = seen or set()

    if isinstance(node, ast.Constant):
        return node.value

    if isinstance(node, ast.Name):
        if node.id in seen or node.id not in assignments:
            raise ValueError("Cannot safely resolve Snowflake connection setting.")
        return resolve_connection_expression(
            assignments[node.id], assignments, seen | {node.id}
        )

    if isinstance(node, ast.Call):
        fn = dotted(node.func)

        if fn in ("os.getenv", "getenv", "os.environ.get"):
            env_name = ast.literal_eval(node.args[0])
            default = (
                resolve_connection_expression(node.args[1], assignments, seen)
                if len(node.args) > 1 else None
            )
            result = os.environ.get(env_name, default)
            if result is None:
                raise ValueError("A required Snowflake environment setting is missing.")
            return result

    raise ValueError("Unsupported Snowflake connection expression.")


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return dotted(node.value) + "." + node.attr
    return ""


def load_snowflake_account_user():
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
    except ImportError:
        pass

    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
    assignments = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assignments[target.id] = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            assignments[node.target.id] = node.value

    candidates = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and dotted(n.func).endswith("connect")
        and {"account", "user"}.issubset({k.arg for k in n.keywords})
    ]

    if not candidates:
        raise RuntimeError("Existing Snowflake connection configuration was not found.")

    kwargs = {kw.arg: kw.value for kw in candidates[-1].keywords}

    account = resolve_connection_expression(kwargs["account"], assignments)
    user = resolve_connection_expression(kwargs["user"], assignments)

    return account, user


def logical_sf_type(raw):
    value = str(raw).upper().strip()
    base = value.split("(")[0].strip()

    if base in {"NUMBER", "DECIMAL", "NUMERIC", "FIXED"}:
        match = re.search(r"\(\s*\d+\s*,\s*(\d+)\s*\)", value)
        if match and int(match.group(1)) > 0:
            return "DECIMAL"
        return "INTEGER"

    mapping = {
        "INT": "INTEGER",
        "INTEGER": "INTEGER",
        "BIGINT": "INTEGER",
        "SMALLINT": "INTEGER",
        "FLOAT": "FLOAT",
        "FLOAT4": "FLOAT",
        "FLOAT8": "FLOAT",
        "DOUBLE": "FLOAT",
        "DOUBLE PRECISION": "FLOAT",
        "REAL": "FLOAT",
        "VARCHAR": "STRING",
        "CHAR": "STRING",
        "CHARACTER": "STRING",
        "STRING": "STRING",
        "TEXT": "STRING",
        "BOOLEAN": "BOOLEAN",
        "BOOL": "BOOLEAN",
        "DATE": "DATE",
        "TIME": "TIME",
        "TIMESTAMP_NTZ": "DATETIME",
        "TIMESTAMP_LTZ": "TIMESTAMP",
        "TIMESTAMP_TZ": "TIMESTAMP",
        "BINARY": "BYTES",
        "VARIANT": "VARIANT",
        "OBJECT": "OBJECT",
        "ARRAY": "ARRAY",
    }
    return mapping.get(base, base)


def logical_bq_type(raw):
    value = str(raw).upper()
    mapping = {
        "INT64": "INTEGER",
        "INTEGER": "INTEGER",
        "FLOAT64": "FLOAT",
        "FLOAT": "FLOAT",
        "NUMERIC": "DECIMAL",
        "BIGNUMERIC": "DECIMAL",
        "DECIMAL": "DECIMAL",
        "STRING": "STRING",
        "BOOL": "BOOLEAN",
        "BOOLEAN": "BOOLEAN",
        "DATE": "DATE",
        "TIME": "TIME",
        "DATETIME": "DATETIME",
        "TIMESTAMP": "TIMESTAMP",
        "BYTES": "BYTES",
        "RECORD": "STRUCT",
        "STRUCT": "STRUCT",
        "JSON": "JSON",
    }
    return mapping.get(value, value)


def canonical_key_value(value):
    if value is None:
        return ("NULL", "")

    if isinstance(value, bool):
        return ("BOOLEAN", str(value))

    if isinstance(value, (int, Decimal)):
        return ("NUMBER", str(Decimal(str(value)).normalize()))

    if isinstance(value, float):
        if math.isnan(value):
            return ("FLOAT", "NaN")
        return ("NUMBER", str(Decimal(str(value)).normalize()))

    if isinstance(value, datetime):
        return ("DATETIME", value.isoformat())

    if isinstance(value, date):
        return ("DATE", value.isoformat())

    return (type(value).__name__, str(value))


def values_equal(left, right):
    if left is None or right is None:
        return left is None and right is None

    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right

    numeric = (int, float, Decimal)
    if isinstance(left, numeric) and isinstance(right, numeric):
        if isinstance(left, float) or isinstance(right, float):
            return math.isclose(
                float(left), float(right),
                rel_tol=1e-9, abs_tol=1e-9
            )
        return Decimal(str(left)) == Decimal(str(right))

    if isinstance(left, datetime) and isinstance(right, datetime):
        left_aware = left.tzinfo is not None and left.utcoffset() is not None
        right_aware = right.tzinfo is not None and right.utcoffset() is not None
        if left_aware != right_aware:
            return False
        if left_aware:
            return left.astimezone(timezone.utc) == right.astimezone(timezone.utc)
        return left == right

    if type(left) is not type(right):
        return False

    if isinstance(left, (date, str, bytes, int)):
        return left == right

    if isinstance(left, (list, tuple)):
        return (
            len(left) == len(right)
            and all(values_equal(a, b) for a, b in zip(left, right))
        )

    if isinstance(left, dict):
        if set(left) != set(right):
            return False
        return all(values_equal(left[k], right[k]) for k in left)

    return left == right


def index_rows(rows, keys):
    index = {}
    duplicates = 0

    for row in rows:
        key = tuple(canonical_key_value(row.get(k.lower())) for k in keys)
        if key in index:
            duplicates += 1
        else:
            index[key] = row

    return index, duplicates


def compare_mart(name, config, sf_rows, sf_columns, sf_types,
                 bq_rows, bq_fields, sf_metrics, bq_metrics):

    sf_columns_lower = [c.lower() for c in sf_columns]
    bq_columns_lower = [f.name.lower() for f in bq_fields]

    sf_set = set(sf_columns_lower)
    bq_set = set(bq_columns_lower)
    shared = sorted(sf_set & bq_set)

    sf_index, sf_duplicates = index_rows(sf_rows, config["keys"])
    bq_index, bq_duplicates = index_rows(bq_rows, config["keys"])

    sf_keys = set(sf_index)
    bq_keys = set(bq_index)

    missing_in_bq = sf_keys - bq_keys
    missing_in_sf = bq_keys - sf_keys

    mismatch_by_column = {}

    for key in sf_keys & bq_keys:
        sf_row = sf_index[key]
        bq_row = bq_index[key]

        for column in shared:
            if not values_equal(sf_row.get(column), bq_row.get(column)):
                mismatch_by_column[column] = mismatch_by_column.get(column, 0) + 1

    bq_type_map = {
        f.name.lower(): logical_bq_type(f.field_type)
        for f in bq_fields
    }

    type_issues = []
    nullability_issues = []

    for column in shared:
        sf_type = logical_sf_type(sf_types[column]["type"])
        bq_type = bq_type_map[column]

        if sf_type != bq_type:
            type_issues.append({
                "column": column,
                "snowflake_type": sf_types[column]["type"],
                "snowflake_logical_type": sf_type,
                "bigquery_type": bq_type,
            })

        sf_nullable = sf_types[column]["nullable"]
        bq_nullable = next(
            f.mode.upper() != "REQUIRED"
            for f in bq_fields if f.name.lower() == column
        )

        if sf_nullable != bq_nullable:
            nullability_issues.append(column)

    schema_names_match = sf_set == bq_set
    schema_types_match = len(type_issues) == 0

    data_match = (
        not missing_in_bq
        and not missing_in_sf
        and sf_duplicates == 0
        and bq_duplicates == 0
        and not mismatch_by_column
        and schema_names_match
    )

    expected_rows_match = (
        len(sf_rows) == config["expected_rows"]
        and len(bq_rows) == config["expected_rows"]
    )

    status = (
        "PASS"
        if data_match and schema_types_match and expected_rows_match
        else "FAIL"
    )

    return {
        "mart": name,
        "status": status,
        "expected_rows": config["expected_rows"],
        "snowflake_rows": len(sf_rows),
        "bigquery_rows": len(bq_rows),
        "snowflake_columns": sf_columns_lower,
        "bigquery_columns": bq_columns_lower,
        "column_names_match": schema_names_match,
        "column_order_match": sf_columns_lower == bq_columns_lower,
        "logical_types_match": schema_types_match,
        "type_issues": type_issues,
        "nullability_differences": nullability_issues,
        "snowflake_duplicate_keys": sf_duplicates,
        "bigquery_duplicate_keys": bq_duplicates,
        "missing_keys_in_bigquery": len(missing_in_bq),
        "missing_keys_in_snowflake": len(missing_in_sf),
        "value_mismatches_by_column": mismatch_by_column,
        "value_mismatch_cells": sum(mismatch_by_column.values()),
        "missing_key_examples_in_bigquery": [repr(k) for k in list(missing_in_bq)[:5]],
        "missing_key_examples_in_snowflake": [repr(k) for k in list(missing_in_sf)[:5]],
        "snowflake_query": sf_metrics,
        "bigquery_query": bq_metrics,
    }


def main():
    if not SOURCE.is_file() or not KEY.is_file():
        raise FileNotFoundError("Snowflake source configuration or DBT key missing.")

    from google.cloud import bigquery
    import snowflake.connector

    account, user = load_snowflake_account_user()

    bq_client = bigquery.Client(project=PROJECT, location=LOCATION)
    bq_data = {}

    print("=== BIGQUERY READ-ONLY QUERIES ===")

    # Read BigQuery first. If this fails, Snowflake warehouse will not be resumed.
    for name, config in MARTS.items():
        table_id = f"{PROJECT}.dbt_marts.{config['bigquery']}"
        table = bq_client.get_table(table_id)

        keys_sql = ", ".join(k.lower() for k in config["keys"])
        sql = f"SELECT * FROM `{table_id}` ORDER BY {keys_sql}"

        job_config = bigquery.QueryJobConfig(
            use_query_cache=False,
            maximum_bytes_billed=100_000_000,
        )

        started = time.perf_counter()
        job = bq_client.query(
            sql,
            job_config=job_config,
            location=LOCATION,
        )
        result = job.result()
        rows = [dict(row.items()) for row in result]
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

        bq_data[name] = {
            "rows": [{k.lower(): v for k, v in row.items()} for row in rows],
            "fields": table.schema,
            "metrics": {
                "job_id": job.job_id,
                "elapsed_ms_including_fetch": elapsed_ms,
                "job_execution_ms": (
                    round((job.ended - job.started).total_seconds() * 1000, 2)
                    if job.ended and job.started else None
                ),
                "bytes_processed": job.total_bytes_processed,
                "bytes_billed": job.total_bytes_billed,
                "slot_ms": job.slot_millis,
                "table_metadata_rows": table.num_rows,
            },
        }

        print(
            f"{name}: {len(rows)} rows | "
            f"{job.total_bytes_billed or 0:,} bytes billed"
        )

    bq_client.close()

    password = getpass.getpass(
        "\nDBT private-key passphrase (hidden): "
    )

    print("\n=== SNOWFLAKE READ-ONLY QUERIES ===")
    print("Warehouse will use NYC_TRANSFORM_WH (X-Small).")

    conn = None
    sf_data = {}

    try:
        conn = snowflake.connector.connect(
            account=account,
            user=user,
            authenticator="SNOWFLAKE_JWT",
            private_key_file=str(KEY),
            private_key_password=password,
            role="NYC_DBT_ROLE",
            warehouse=WAREHOUSE,
            database="NYC_MOBILITY",
            schema="DBT_MARTS",
            application="NYC_MOBILITY_READONLY_RECONCILIATION",
            login_timeout=30,
            network_timeout=30,
            server_session_keep_alive=False,
            enable_server_session_keep_alive_auto_detection=False,
        )

        cur = conn.cursor()

        cur.execute("""
            SELECT CURRENT_ROLE(),
                   CURRENT_DATABASE(),
                   CURRENT_SCHEMA(),
                   CURRENT_WAREHOUSE(),
                   CURRENT_SECONDARY_ROLES()
        """)
        session = cur.fetchone()

        if session[0] != "NYC_DBT_ROLE":
            raise RuntimeError("Unexpected Snowflake role; stopping.")

        print(
            f"Session verified: role={session[0]}, "
            f"warehouse={session[3]}, secondary_roles={session[4]}"
        )

        for name, config in MARTS.items():
            table = f"NYC_MOBILITY.DBT_MARTS.{config['snowflake']}"
            order_by = ", ".join(config["keys"])
            sql = f"SELECT * FROM {table} ORDER BY {order_by}"

            started = time.perf_counter()
            cur.execute(sql)
            sf_query_id = cur.sfqid
            sf_columns = [description[0].lower() for description in cur.description]
            raw_rows = cur.fetchall()
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

            rows = [
                {column: value for column, value in zip(sf_columns, row)}
                for row in raw_rows
            ]

            cur.execute(f"DESCRIBE TABLE {table}")
            description_rows = cur.fetchall()

            sf_types = {}
            for row in description_rows:
                column = str(row[0]).lower()
                data_type = str(row[1])
                nullable = str(row[3]).upper() == "Y"
                sf_types[column] = {
                    "type": data_type,
                    "nullable": nullable,
                }

            sf_data[name] = {
                "rows": rows,
                "columns": sf_columns,
                "types": sf_types,
                "metrics": {
                    "query_id": sf_query_id,
                    "client_elapsed_ms_including_fetch": elapsed_ms,
                    "warehouse": WAREHOUSE,
                },
            }

            print(f"{name}: {len(rows)} rows | query_id={sf_query_id}")

        cur.close()

    finally:
        if conn is not None:
            conn.close()

    print("\n=== MART RECONCILIATION ===")

    results = []

    for name, config in MARTS.items():
        comparison = compare_mart(
            name=name,
            config=config,
            sf_rows=sf_data[name]["rows"],
            sf_columns=sf_data[name]["columns"],
            sf_types=sf_data[name]["types"],
            bq_rows=bq_data[name]["rows"],
            bq_fields=bq_data[name]["fields"],
            sf_metrics=sf_data[name]["metrics"],
            bq_metrics=bq_data[name]["metrics"],
        )

        results.append(comparison)

        print(
            f"{name}: {comparison['status']} | "
            f"Snowflake={comparison['snowflake_rows']} | "
            f"BigQuery={comparison['bigquery_rows']} | "
            f"value_mismatch_cells={comparison['value_mismatch_cells']} | "
            f"missing_keys={comparison['missing_keys_in_bigquery'] + comparison['missing_keys_in_snowflake']}"
        )

    overall = "PASS" if all(r["status"] == "PASS" for r in results) else "FAIL"

    report_dir = ROOT / "reports/cloud_warehouse/reconciliation"
    report_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    json_path = report_dir / f"mart_reconciliation_{timestamp}.json"
    csv_path = report_dir / f"mart_reconciliation_{timestamp}.csv"

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": "NYC Urban Mobility & City Services Intelligence",
        "overall_status": overall,
        "snowflake": {
            "database": "NYC_MOBILITY",
            "schema": "DBT_MARTS",
            "role": "NYC_DBT_ROLE",
            "warehouse": WAREHOUSE,
        },
        "bigquery": {
            "project": PROJECT,
            "dataset": "dbt_marts",
            "location": LOCATION,
        },
        "comparison_method": {
            "grain_keys": {k: v["keys"] for k, v in MARTS.items()},
            "float_rel_tol": 1e-9,
            "float_abs_tol": 1e-9,
            "row_order_independent": True,
            "writes_performed": False,
            "note": (
                "Snowflake elapsed time includes client fetch. "
                "BigQuery metrics include query-job statistics. "
                "These timings are not a fully controlled benchmark. "
                "Snowflake query IDs are retained for separate query-history "
                "and warehouse-credit analysis."
            ),
        },
        "mart_results": results,
    }

    json_path.write_text(
        json.dumps(report, indent=2, default=str),
        encoding="utf-8",
    )

    csv_fields = [
        "mart", "status", "expected_rows",
        "snowflake_rows", "bigquery_rows",
        "column_names_match", "logical_types_match",
        "snowflake_duplicate_keys", "bigquery_duplicate_keys",
        "missing_keys_in_bigquery", "missing_keys_in_snowflake",
        "value_mismatch_cells",
        "snowflake_elapsed_ms",
        "bigquery_elapsed_ms",
        "bigquery_bytes_processed",
        "bigquery_bytes_billed",
        "snowflake_query_id",
        "bigquery_job_id",
    ]

    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields)
        writer.writeheader()

        for r in results:
            writer.writerow({
                "mart": r["mart"],
                "status": r["status"],
                "expected_rows": r["expected_rows"],
                "snowflake_rows": r["snowflake_rows"],
                "bigquery_rows": r["bigquery_rows"],
                "column_names_match": r["column_names_match"],
                "logical_types_match": r["logical_types_match"],
                "snowflake_duplicate_keys": r["snowflake_duplicate_keys"],
                "bigquery_duplicate_keys": r["bigquery_duplicate_keys"],
                "missing_keys_in_bigquery": r["missing_keys_in_bigquery"],
                "missing_keys_in_snowflake": r["missing_keys_in_snowflake"],
                "value_mismatch_cells": r["value_mismatch_cells"],
                "snowflake_elapsed_ms": r["snowflake_query"]["client_elapsed_ms_including_fetch"],
                "bigquery_elapsed_ms": r["bigquery_query"]["elapsed_ms_including_fetch"],
                "bigquery_bytes_processed": r["bigquery_query"]["bytes_processed"],
                "bigquery_bytes_billed": r["bigquery_query"]["bytes_billed"],
                "snowflake_query_id": r["snowflake_query"]["query_id"],
                "bigquery_job_id": r["bigquery_query"]["job_id"],
            })

    print("\n=== FINAL RESULT ===")
    print("Overall status:", overall)
    print("JSON:", json_path)
    print("CSV:", csv_path)
    print("Snowflake writes: NONE")
    print("BigQuery writes: NONE")

    if overall != "PASS":
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\nRECONCILIATION FAILED")
        print(f"{type(exc).__name__}: {exc}")
        sys.exit(1)