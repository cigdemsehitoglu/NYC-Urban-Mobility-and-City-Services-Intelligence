"""Static validation for Airflow DAG source files without installing Airflow."""

from __future__ import annotations

import ast
from pathlib import Path

DAGS_DIR = Path(__file__).resolve().parent / "dags"
EXPECTED = {
    "nyc_tlc_incremental_pipeline.py": "nyc_tlc_annual_incremental_silver",
    "nyc_city_intelligence_dbt.py": "nyc_q2_2024_city_intelligence_dbt",
}


def main() -> int:
    failures: list[str] = []

    for filename, dag_id in EXPECTED.items():
        path = DAGS_DIR / filename
        if not path.is_file():
            failures.append(f"Missing DAG file: {path}")
            continue

        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError as exc:
            failures.append(f"Syntax error in {filename}: {exc}")
            continue

        if "from airflow.sdk import dag, task" not in source:
            failures.append(f"Airflow 3 public SDK import missing in {filename}")
        if f'dag_id="{dag_id}"' not in source:
            failures.append(f"Expected DAG ID not found in {filename}: {dag_id}")
        if "schedule=None" not in source or "catchup=False" not in source:
            failures.append(f"Manual, non-catchup scheduling settings missing in {filename}")

        task_functions = [
            node.name for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any(
                (isinstance(decorator, ast.Name) and decorator.id == "task")
                or (
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Name)
                    and decorator.func.id == "task"
                )
                for decorator in node.decorator_list
            )
        ]
        if not task_functions:
            failures.append(f"No TaskFlow @task functions found in {filename}")
        else:
            print(f"PASS | {filename} | dag_id={dag_id} | tasks={len(task_functions)}")

    if failures:
        for failure in failures:
            print(f"FAIL | {failure}")
        return 1

    print("AIRFLOW DAG STATIC VALIDATION: PASS")
    print("Note: This does not replace Airflow DagBag parsing or a runtime DAG test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
