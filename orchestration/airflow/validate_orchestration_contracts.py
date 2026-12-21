"""Validate NYC Airflow DAG orchestration contracts without importing Airflow.

This is a static/local contract check. It does not execute ETL, dbt, or Airflow.
"""
from __future__ import annotations

import argparse
import ast
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DAGS_DIR = ROOT / "orchestration" / "airflow" / "dags"

DAG_SPECS = {
    "nyc_tlc_incremental_pipeline.py": {
        "dag_id": "nyc_tlc_annual_incremental_silver",
        "builder": "nyc_tlc_annual_incremental_silver",
        "tasks": [
            "validate_bronze_inventory",
            "run_incremental_silver_etl",
            "generate_monitoring_report",
            "validate_monitoring_report",
        ],
        "edges": [
            ("validate_bronze_inventory", "run_incremental_silver_etl"),
            ("run_incremental_silver_etl", "generate_monitoring_report"),
            ("generate_monitoring_report", "validate_monitoring_report"),
        ],
        "required_literals": [
            "scripts/etl/tlc_incremental_pipeline.py",
            "scripts/monitoring/generate_pipeline_monitoring.py",
            "yellow_trips_2024_incremental_v1",
        ],
        "retries": 2,
    },
    "nyc_city_intelligence_dbt.py": {
        "dag_id": "nyc_q2_2024_city_intelligence_dbt",
        "builder": "nyc_q2_2024_city_intelligence_dbt",
        "tasks": [
            "validate_gold_sources",
            "validate_dbt_source_portability",
            "run_dbt_build",
        ],
        "edges": [
            ("validate_gold_sources", "validate_dbt_source_portability"),
            ("validate_dbt_source_portability", "run_dbt_build"),
        ],
        "required_literals": [
            "data/gold/nyc_mobility_services_q2_2024",
            "dbt/models/sources.yml",
            "dbt_project.yml",
            "DBT_PROFILES_DIR",
            "DBT_EXECUTABLE",
            "NYC_GOLD_ROOT",
            '"build"',
        ],
        "retries": 1,
    },
}


def _decorator_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id
    return None


def _call_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        return node.func.id
    return None


def _find_builder(tree: ast.Module, dag_id: str) -> ast.FunctionDef | None:
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call) or _decorator_name(decorator.func) != "dag":
                continue
            for keyword in decorator.keywords:
                if keyword.arg == "dag_id" and isinstance(keyword.value, ast.Constant):
                    if keyword.value.value == dag_id:
                        return node  # type: ignore[return-value]
    return None


def _task_graph(builder: ast.FunctionDef) -> tuple[list[str], list[tuple[str, str]]]:
    task_names: list[str] = []
    for node in builder.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
            _decorator_name(decorator) == "task" for decorator in node.decorator_list
        ):
            task_names.append(node.name)

    output_variables: dict[str, str] = {}
    edges: list[tuple[str, str]] = []

    # Inspect only the DAG builder's direct statements. Do not execute task bodies.
    for node in builder.body:
        call: ast.Call | None = None
        target_variable: str | None = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target_variable = node.targets[0].id
            if isinstance(node.value, ast.Call):
                call = node.value
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            call = node.value

        if call is None:
            continue
        task_name = _call_name(call)
        if task_name not in task_names:
            continue

        if target_variable:
            output_variables[target_variable] = task_name

        for argument in call.args:
            if isinstance(argument, ast.Name) and argument.id in output_variables:
                edges.append((output_variables[argument.id], task_name))

    return task_names, edges


def _check_schedule_and_retries(source: str, retries: int) -> list[str]:
    errors: list[str] = []
    for literal in ("schedule=None", "catchup=False", "max_active_runs=1"):
        if literal not in source:
            errors.append(f"Missing DAG setting: {literal}")
    if not re.search(rf'["\']retries["\']\s*:\s*{retries}\b', source):
        errors.append(f"Expected default retry count {retries} not found")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate NYC Airflow orchestration contracts."
    )
    parser.add_argument(
        "--skip-gold-inventory",
        action="store_true",
        help=(
            "Skip local Gold Parquet presence checks when generated "
            "data is unavailable, such as in GitHub Actions."
        ),
    )
    args = parser.parse_args()

    failures: list[str] = []
    print("ORCHESTRATION CONTRACT VALIDATION (STATIC; NO TASK EXECUTION)")
    print(f"Project root: {ROOT}")

    common_files = [
        ROOT / "scripts/etl/tlc_incremental_pipeline.py",
        ROOT / "scripts/monitoring/generate_pipeline_monitoring.py",
        ROOT / "dbt/dbt_project.yml",
        ROOT / "dbt/models/sources.yml",
    ]
    for path in common_files:
        ok = path.is_file()
        print(f"{'PASS' if ok else 'FAIL'} | required project file | {path.relative_to(ROOT)}")
        if not ok:
            failures.append(f"Missing required project file: {path}")

    if args.skip_gold_inventory:
        print(
            "SKIP | Q2 Gold source inventory | "
            "generated Parquet files are excluded from CI checkout"
        )
    else:
        gold_dir = ROOT / "data/gold/nyc_mobility_services_q2_2024"
        gold_files = (
            "dim_date.parquet",
            "dim_zone.parquet",
            "dim_borough.parquet",
            "fact_tlc_daily.parquet",
            "fact_tlc_zone_daily.parquet",
            "fact_311_daily_borough.parquet",
            "fact_weather_daily.parquet",
        )
        missing_gold = [
            name for name in gold_files
            if not (gold_dir / name).is_file()
        ]
        print(
            f"{'PASS' if not missing_gold else 'FAIL'} | "
            f"Q2 Gold source inventory | "
            f"{len(gold_files) - len(missing_gold)}/{len(gold_files)}"
        )
        if missing_gold:
            failures.append(f"Missing Q2 Gold sources: {missing_gold}")

    for filename, spec in DAG_SPECS.items():
        path = DAGS_DIR / filename
        if not path.is_file():
            failures.append(f"Missing DAG file: {path}")
            print(f"FAIL | {filename} | missing")
            continue

        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError as exc:
            failures.append(f"Syntax error in {filename}: {exc}")
            print(f"FAIL | {filename} | syntax")
            continue

        builder = _find_builder(tree, spec["dag_id"])
        if builder is None or builder.name != spec["builder"]:
            failures.append(f"DAG builder not found or mismatched in {filename}")
            print(f"FAIL | {filename} | builder")
            continue

        tasks, edges = _task_graph(builder)
        expected_tasks = spec["tasks"]
        expected_edges = spec["edges"]
        checks = {
            "Airflow 3 SDK import": "from airflow.sdk import dag, task" in source,
            "task set": tasks == expected_tasks,
            "dependency graph": edges == expected_edges,
            "schedule/retries": not _check_schedule_and_retries(source, spec["retries"]),
            "required command/path contracts": all(value in source for value in spec["required_literals"]),
        }
        for check, passed in checks.items():
            print(f"{'PASS' if passed else 'FAIL'} | {filename} | {check}")
            if not passed:
                failures.append(f"{filename}: {check} failed; tasks={tasks}; edges={edges}")

    print("\nNO ETL OR DBT COMMAND WAS EXECUTED.")
    print("NO SOURCE, MANIFEST, RUN LOG, OR WAREHOUSE FILE WAS MODIFIED.")
    print("\nORCHESTRATION CONTRACT VALIDATION:", "PASS" if not failures else "FAIL")
    if failures:
        for failure in failures:
            print("-", failure)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
